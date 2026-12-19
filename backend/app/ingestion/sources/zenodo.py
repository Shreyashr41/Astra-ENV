from __future__ import annotations

from collections.abc import Callable
import logging
import time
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
from app.ingestion.sources.base import DatasetSourceAdapter, InsecureUrlDiscoveryError


class ZenodoSourceAdapter(DatasetSourceAdapter):
    """Discovery adapter for Zenodo dataset records (ESA-ADB 12528696, OPS-SAT-AD 12588359)."""

    ZENODO_API_TEMPLATE = "https://zenodo.org/api/records/{record_id}"

    def __init__(
        self,
        dataset_id: DatasetId,
        settings: IngestionSettings | None = None,
        client: httpx.Client | None = None,
        logger: logging.Logger | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        super().__init__(settings=settings, client=client, logger=logger, sleep_fn=sleep_fn)
        if dataset_id not in DATASET_SPECS or not DATASET_SPECS[dataset_id].zenodo_record_id:
            raise ValueError(f"Dataset {dataset_id} is not configured with a Zenodo record ID")
        self._dataset_id = dataset_id
        self.spec = DATASET_SPECS[dataset_id]
        self.record_id = str(self.spec.zenodo_record_id)

    @property
    def dataset_id(self) -> DatasetId:
        return self._dataset_id

    def _resolve_license(self, metadata: dict[str, Any], notes: list[str]) -> str:
        raw_license = metadata.get("license")
        if isinstance(raw_license, dict):
            license_id = raw_license.get("id") or raw_license.get("title")
            if isinstance(license_id, str) and license_id.strip():
                return license_id.strip()
        elif isinstance(raw_license, str) and raw_license.strip():
            return raw_license.strip()

        notes.append(
            f"Zenodo record {self.record_id} returned license=null; applying fallback license {self.spec.fallback_license}."
        )
        if self.spec.license_url:
            validate_https_url(self.spec.license_url, error_cls=InsecureUrlDiscoveryError)
            try:
                resp = self._request_with_retry("GET", self.spec.license_url)
                if resp.status_code == 200 and resp.text.strip():
                    first_line = resp.text.strip().splitlines()[0].strip()
                    notes.append(f"Verified upstream LICENSE text ({first_line[:80]}) from {self.spec.license_url}.")
            except InsecureUrlDiscoveryError:
                raise
            except (DiscoveryError, RateLimitError, httpx.HTTPError):
                notes.append(
                    f"Could not fetch external LICENSE URL {self.spec.license_url}; using configured fallback {self.spec.fallback_license}."
                )
        return self.spec.fallback_license

    @staticmethod
    def _parse_checksum(raw_checksum: str | None) -> tuple[str | None, str | None]:
        if not raw_checksum or ":" not in raw_checksum:
            return None, None
        algo, digest = raw_checksum.split(":", 1)
        algo_norm = algo.strip().lower()
        if algo_norm in ("md5", "sha256"):
            return algo_norm, digest.strip().lower()
        return None, None

    def discover(self) -> DatasetDiscoveryResult:
        api_url = self.ZENODO_API_TEMPLATE.format(record_id=self.record_id)
        response = self._request_with_retry(
            "GET",
            api_url,
            headers={"Accept": "application/json"},
        )
        if response.status_code != 200:
            raise DiscoveryError(
                f"Zenodo record API {api_url} returned HTTP {response.status_code}"
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise DiscoveryError(f"Invalid JSON returned from Zenodo API {api_url}: {exc}") from exc

        metadata = payload.get("metadata") or {}
        title = metadata.get("title") or self.spec.title
        notes = list(self.spec.default_notes)
        resolved_license = self._resolve_license(metadata, notes)

        rate_limit_info: dict[str, str] = {}
        for header_name in ("X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset"):
            if header_name in response.headers:
                rate_limit_info[header_name] = response.headers[header_name]

        files_data = payload.get("files") or []
        artifacts: list[RemoteArtifact] = []
        for entry in files_data:
            filename = entry.get("key")
            links = entry.get("links") or {}
            download_url = links.get("self") or (
                f"https://zenodo.org/api/records/{self.record_id}/files/{filename}/content"
                if filename
                else None
            )
            if not filename or not download_url:
                continue
            validate_https_url(download_url, error_cls=InsecureUrlDiscoveryError)

            checksum_type, checksum_value = self._parse_checksum(entry.get("checksum"))
            size_val = entry.get("size")
            expected_bytes = int(size_val) if size_val is not None else None

            artifacts.append(
                RemoteArtifact(
                    dataset_id=self._dataset_id,
                    name=filename,
                    download_url=download_url,
                    expected_bytes=expected_bytes,
                    checksum_type=checksum_type,  # type: ignore[arg-type]
                    checksum_value=checksum_value,
                    source_kind="zenodo",
                    metadata={
                        "zenodo_record_id": self.record_id,
                        "file_id": entry.get("id"),
                    },
                )
            )

        total_bytes = sum(a.expected_bytes for a in artifacts if a.expected_bytes is not None)
        source_url = (payload.get("links") or {}).get("self_html") or self.spec.source_url
        validate_https_url(source_url, error_cls=InsecureUrlDiscoveryError)

        return DatasetDiscoveryResult(
            dataset_id=self._dataset_id,
            title=title,
            source_url=source_url,
            license=resolved_license,
            total_expected_bytes=total_bytes if artifacts else None,
            artifacts=artifacts,
            notes=notes,
            source_metadata={
                "zenodo_record_id": self.record_id,
                "doi": payload.get("doi"),
                "rate_limit": rate_limit_info,
                "github_references": list(self.spec.github_repos),
            },
        )
