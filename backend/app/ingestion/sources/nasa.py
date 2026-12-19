from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from typing import Any

import httpx

from app.ingestion.config import DATASET_SPECS, IngestionSettings, validate_https_url
from app.ingestion.models import (
    DatasetDiscoveryResult,
    DatasetId,
    DiscoveryError,
    RateLimitError,
    RemoteArtifact,
)
from app.ingestion.sources.base import (
    DatasetSourceAdapter,
    HTMLMetadataParser,
    InsecureUrlDiscoveryError,
    probe_download_headers,
)
from app.ingestion.sources.github import GitHubSourceAdapter

_SIZE_STR_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([KMGTP]?B)\s*$", re.IGNORECASE)


def _parse_jsonld_size(raw_size: Any) -> int | None:
    if isinstance(raw_size, int):
        return raw_size
    if isinstance(raw_size, float):
        return int(raw_size)
    if not isinstance(raw_size, str):
        return None
    stripped = raw_size.strip()
    if stripped.isdigit():
        return int(stripped)
    match = _SIZE_STR_RE.match(stripped)
    if not match:
        return None
    value = float(match.group(1))
    unit = match.group(2).upper()
    multipliers = {
        "B": 1,
        "KB": 1000,
        "MB": 1000**2,
        "GB": 1000**3,
        "TB": 1000**4,
    }
    mult = multipliers.get(unit)
    return int(value * mult) if mult else None


class NasaTelemanomSourceAdapter(DatasetSourceAdapter):
    """Discovery adapter combining khundman/telemanom (GitHub raw) and Kaggle SMAP/MSL mirror."""

    KAGGLE_VIEW_TEMPLATE = "https://www.kaggle.com/api/v1/datasets/view/{owner}/{dataset}"
    KAGGLE_LIST_TEMPLATE = "https://www.kaggle.com/api/v1/datasets/list/{owner}/{dataset}"
    KAGGLE_DOWNLOAD_TEMPLATE = "https://www.kaggle.com/api/v1/datasets/download/{owner}/{dataset}"
    KAGGLE_HTML_TEMPLATE = "https://www.kaggle.com/datasets/{owner}/{dataset}"

    def __init__(
        self,
        settings: IngestionSettings | None = None,
        client: httpx.Client | None = None,
        logger: logging.Logger | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        super().__init__(settings=settings, client=client, logger=logger, sleep_fn=sleep_fn)
        self.spec = DATASET_SPECS[DatasetId.NASA_SMAP_MSL]
        self.github = GitHubSourceAdapter(
            settings=self.settings,
            client=self.client,
            logger=self.logger,
            sleep_fn=self._sleep,
        )

    @property
    def dataset_id(self) -> DatasetId:
        return DatasetId.NASA_SMAP_MSL

    def _discover_github_labels(self, notes: list[str]) -> tuple[RemoteArtifact, str | None]:
        owner = self.spec.github_owner or "khundman"
        repo = self.spec.github_repo or "telemanom"
        branch = self.spec.github_branch or "master"

        raw_labels_url = GitHubSourceAdapter.raw_file_url(owner, repo, branch, "labeled_anomalies.csv")
        validate_https_url(raw_labels_url, error_cls=InsecureUrlDiscoveryError)
        expected_bytes: int | None = None
        etag: str | None = None
        try:
            probe = self.github.probe_raw_file(owner, repo, branch, "labeled_anomalies.csv")
            if 200 <= int(probe.get("status_code", 0)) < 300:
                expected_bytes = probe.get("content_length")
                etag = probe.get("etag")
        except InsecureUrlDiscoveryError:
            raise
        except httpx.HTTPError as exc:
            notes.append(f"Could not probe raw GitHub labeled_anomalies.csv headers ({exc}); proceeding with URL.")

        license_text_snippet: str | None = None
        try:
            license_txt = self.github.fetch_raw_text(owner, repo, branch, "LICENSE.txt")
            if license_txt.strip():
                license_text_snippet = license_txt.strip().splitlines()[0].strip()
        except InsecureUrlDiscoveryError:
            raise
        except (DiscoveryError, RateLimitError, httpx.HTTPError):
            pass

        artifact = RemoteArtifact(
            dataset_id=DatasetId.NASA_SMAP_MSL,
            name="labeled_anomalies.csv",
            download_url=raw_labels_url,
            expected_bytes=expected_bytes,
            etag=etag,
            content_type="text/csv",
            source_kind="github_raw",
            metadata={"owner": owner, "repo": repo, "branch": branch},
        )
        return artifact, license_text_snippet

    def _discover_kaggle_api(self, owner: str, dataset: str) -> dict[str, Any]:
        view_url = self.KAGGLE_VIEW_TEMPLATE.format(owner=owner, dataset=dataset)
        view_resp = self._request_with_retry("GET", view_url, headers={"Accept": "application/json"})
        if view_resp.status_code != 200:
            raise DiscoveryError(f"Kaggle view API returned HTTP {view_resp.status_code}")

        try:
            view_data = view_resp.json()
        except ValueError as exc:
            raise DiscoveryError(f"Invalid JSON from Kaggle view API: {exc}") from exc

        list_url = self.KAGGLE_LIST_TEMPLATE.format(owner=owner, dataset=dataset)
        listed_files: list[dict[str, Any]] = []
        seen_tokens: set[str] = set()
        page_token: str | None = None
        max_pages = 50

        for _ in range(max_pages):
            params: dict[str, Any] = {"pageSize": 200}
            if page_token:
                params["pageToken"] = page_token
            list_resp = self._request_with_retry(
                "GET",
                list_url,
                headers={"Accept": "application/json"},
                params=params,
            )
            if list_resp.status_code != 200:
                raise DiscoveryError(f"Kaggle file list API returned HTTP {list_resp.status_code}")
            try:
                page_data = list_resp.json()
            except ValueError as exc:
                raise DiscoveryError(f"Invalid JSON from Kaggle file list API: {exc}") from exc

            files_batch = page_data.get("datasetFiles") or []
            listed_files.extend(files_batch)
            next_token = page_data.get("nextPageToken")
            if not next_token or next_token in seen_tokens:
                break
            seen_tokens.add(next_token)
            page_token = next_token

        download_url = self.KAGGLE_DOWNLOAD_TEMPLATE.format(owner=owner, dataset=dataset)
        validate_https_url(download_url, error_cls=InsecureUrlDiscoveryError)
        zip_expected_bytes: int | None = None
        zip_etag: str | None = None
        probe_method: str | None = None

        try:
            probe = probe_download_headers(self.client, download_url)
            if 200 <= int(probe.get("status_code", 0)) < 300:
                zip_expected_bytes = probe.get("content_length")
                zip_etag = probe.get("etag")
                probe_method = probe.get("probe_method")
        except InsecureUrlDiscoveryError:
            raise
        except httpx.HTTPError:
            pass

        return {
            "source_kind": "kaggle_api",
            "title": view_data.get("title") or self.spec.title,
            "license": view_data.get("licenseName"),
            "uncompressed_total_bytes": view_data.get("totalBytes"),
            "listed_file_count": len(listed_files),
            "listed_files_total_bytes": sum(int(f.get("totalBytes", 0) or 0) for f in listed_files),
            "download_url": download_url,
            "zip_expected_bytes": zip_expected_bytes,
            "zip_etag": zip_etag,
            "probe_method": probe_method,
        }

    def _discover_kaggle_html_fallback(self, owner: str, dataset: str) -> dict[str, Any]:
        html_url = self.KAGGLE_HTML_TEMPLATE.format(owner=owner, dataset=dataset)
        resp = self._request_with_retry("GET", html_url)
        if resp.status_code != 200:
            raise DiscoveryError(f"Kaggle HTML fallback {html_url} returned HTTP {resp.status_code}")

        parser = HTMLMetadataParser()
        parser.feed(resp.text)
        parser.close()

        dataset_ld: dict[str, Any] = {}
        for block in parser.json_ld_blocks:
            candidates = block if isinstance(block, list) else [block]
            for item in candidates:
                if isinstance(item, dict) and item.get("@type") == "Dataset":
                    dataset_ld = item
                    break
            if dataset_ld:
                break

        if not dataset_ld and not parser.title:
            raise DiscoveryError("Kaggle HTML fallback found neither Dataset JSON-LD nor page title")

        download_url = self.KAGGLE_DOWNLOAD_TEMPLATE.format(owner=owner, dataset=dataset)
        validate_https_url(download_url, error_cls=InsecureUrlDiscoveryError)
        zip_expected_bytes: int | None = None
        distribution = dataset_ld.get("distribution")
        if isinstance(distribution, list) and distribution:
            first_dist = distribution[0] if isinstance(distribution[0], dict) else {}
            zip_expected_bytes = _parse_jsonld_size(first_dist.get("contentSize"))
        elif isinstance(distribution, dict):
            zip_expected_bytes = _parse_jsonld_size(distribution.get("contentSize"))

        license_val = dataset_ld.get("license")
        if isinstance(license_val, dict):
            license_val = license_val.get("name") or license_val.get("url")

        return {
            "source_kind": "kaggle_html",
            "title": dataset_ld.get("name") or parser.title or self.spec.title,
            "license": license_val,
            "uncompressed_total_bytes": None,
            "listed_file_count": None,
            "listed_files_total_bytes": None,
            "download_url": download_url,
            "zip_expected_bytes": zip_expected_bytes,
            "zip_etag": None,
            "probe_method": "JSON_LD",
        }

    def discover(self) -> DatasetDiscoveryResult:
        validate_https_url(self.spec.source_url, error_cls=InsecureUrlDiscoveryError)
        notes = list(self.spec.default_notes)
        labels_artifact, license_snippet = self._discover_github_labels(notes)
        if license_snippet:
            notes.append(f"Detected upstream telemanom LICENSE.txt header: {license_snippet[:80]}.")

        kaggle_owner = self.spec.kaggle_owner or "patrickfleith"
        kaggle_dataset = self.spec.kaggle_dataset or "nasa-anomaly-detection-dataset-smap-msl"

        try:
            kaggle_info = self._discover_kaggle_api(kaggle_owner, kaggle_dataset)
        except InsecureUrlDiscoveryError:
            raise
        except (DiscoveryError, RateLimitError, httpx.HTTPError) as exc:
            notes.append(f"Kaggle API discovery failed ({exc}); falling back to Kaggle HTML JSON-LD parser.")
            kaggle_info = self._discover_kaggle_html_fallback(kaggle_owner, kaggle_dataset)

        archive_artifact = RemoteArtifact(
            dataset_id=DatasetId.NASA_SMAP_MSL,
            name=f"{kaggle_dataset}.zip",
            download_url=kaggle_info["download_url"],
            expected_bytes=kaggle_info.get("zip_expected_bytes"),
            etag=kaggle_info.get("zip_etag"),
            content_type="application/zip",
            source_kind=kaggle_info["source_kind"],
            metadata={
                "kaggle_owner": kaggle_owner,
                "kaggle_dataset": kaggle_dataset,
                "uncompressed_total_bytes": kaggle_info.get("uncompressed_total_bytes"),
                "listed_file_count": kaggle_info.get("listed_file_count"),
                "probe_method": kaggle_info.get("probe_method"),
            },
        )

        artifacts = [labels_artifact, archive_artifact]
        known_sizes = [a.expected_bytes for a in artifacts if a.expected_bytes is not None]
        total_expected_bytes = sum(known_sizes) if len(known_sizes) == len(artifacts) else (
            sum(known_sizes) if known_sizes else None
        )

        resolved_license = kaggle_info.get("license") or self.spec.fallback_license
        return DatasetDiscoveryResult(
            dataset_id=DatasetId.NASA_SMAP_MSL,
            title=kaggle_info.get("title") or self.spec.title,
            source_url=self.spec.source_url,
            license=resolved_license,
            total_expected_bytes=total_expected_bytes,
            artifacts=artifacts,
            notes=notes,
            source_metadata={
                "kaggle_source_kind": kaggle_info["source_kind"],
                "uncompressed_total_bytes": kaggle_info.get("uncompressed_total_bytes"),
                "listed_file_count": kaggle_info.get("listed_file_count"),
                "listed_files_total_bytes": kaggle_info.get("listed_files_total_bytes"),
                "github_repo": f"{self.spec.github_owner}/{self.spec.github_repo}",
            },
        )
