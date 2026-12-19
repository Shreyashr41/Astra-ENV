from __future__ import annotations

import json
import logging
import math
import os
import random
import re
import shutil
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from app.ingestion.config import (
    IngestionSettings,
    get_acquisition_logger,
    redact_url,
    suppress_httpx_info_logging,
    validate_https_url,
)
from app.ingestion.integrity import validate_archive_member_path, verify_file_integrity
from app.ingestion.models import (
    ArtifactStatus,
    DownloadError,
    DownloadedArtifactRecord,
    InsufficientDiskSpaceError,
    IntegrityVerificationError,
    RateLimitError,
    RemoteArtifact,
    ResumeMismatchError,
    utc_now,
)
from app.ingestion.sources.base import (
    enforce_https_redirects,
    make_https_request_hook,
    parse_content_range_total,
    parse_retry_after,
    validate_response_https,
)

_RANGE_RESP_RE = re.compile(r"^bytes\s+(\d+)-(\d+)/(\d+|\*)$", re.IGNORECASE)
_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class StreamingDownloader:
    """Resumable, disk-aware, checksum-verified HTTP streaming downloader."""

    def __init__(
        self,
        settings: IngestionSettings | None = None,
        client: httpx.Client | None = None,
        logger: logging.Logger | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        disk_usage_fn: Callable[[Path], Any] = shutil.disk_usage,
    ) -> None:
        suppress_httpx_info_logging()
        self.settings = settings or IngestionSettings()
        self._owns_client = client is None
        self.client = client or httpx.Client(
            timeout=httpx.Timeout(**self.settings.http_timeout()),
            headers={"User-Agent": self.settings.user_agent},
            follow_redirects=True,
            event_hooks={"request": [make_https_request_hook(error_cls=DownloadError)]},
        )
        self.logger = logger or get_acquisition_logger()
        self._sleep = sleep_fn
        self._disk_usage = disk_usage_fn

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def __enter__(self) -> StreamingDownloader:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def check_disk_space(self, target_dir: Path, required_bytes: int | None) -> None:
        if required_bytes is None or required_bytes <= 0:
            return
        target_dir.mkdir(parents=True, exist_ok=True)
        usage = self._disk_usage(target_dir)
        needed_with_margin = math.ceil(required_bytes * self.settings.disk_space_margin)
        if usage.free < needed_with_margin:
            raise InsufficientDiskSpaceError(
                f"Insufficient disk space in {target_dir}: free={usage.free:,} B, "
                f"required_with_margin={needed_with_margin:,} B "
                f"(payload={required_bytes:,} B * {self.settings.disk_space_margin:.2f})"
            )

    def _backoff_delay(self, attempt: int, retry_after: float | None = None) -> float:
        if retry_after is not None:
            return min(self.settings.retry_backoff_max_seconds, max(0.0, retry_after))
        exp = min(
            self.settings.retry_backoff_max_seconds,
            self.settings.retry_backoff_base_seconds * (2**attempt),
        )
        jitter = random.uniform(0.0, 0.25 * self.settings.retry_backoff_base_seconds)
        return min(self.settings.retry_backoff_max_seconds, exp + jitter)

    @staticmethod
    def _read_part_meta(meta_path: Path) -> dict[str, Any]:
        if not meta_path.is_file():
            return {}
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    @staticmethod
    def _write_part_meta(meta_path: Path, payload: dict[str, Any]) -> None:
        tmp_path = meta_path.with_name(f"{meta_path.name}.tmp")
        tmp_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        os.replace(tmp_path, meta_path)

    @staticmethod
    def _cleanup_partial(part_path: Path, meta_path: Path) -> None:
        for path in (part_path, meta_path, meta_path.with_name(f"{meta_path.name}.tmp")):
            if path.exists():
                path.unlink()

    def _promote_verified_part(
        self,
        artifact: RemoteArtifact,
        part_path: Path,
        meta_path: Path,
        final_path: Path,
        expected_bytes: int | None,
        etag: str | None,
        resumed: bool,
    ) -> DownloadedArtifactRecord:
        verification = verify_file_integrity(
            part_path,
            expected_bytes=expected_bytes,
            checksum_type=artifact.checksum_type,
            checksum_value=artifact.checksum_value,
            chunk_size=self.settings.chunk_size_bytes,
        )
        os.replace(part_path, final_path)
        if meta_path.exists():
            meta_path.unlink()

        rel_local = self._relative_to_root(final_path)
        return DownloadedArtifactRecord(
            dataset_id=artifact.dataset_id,
            name=artifact.name,
            local_path=rel_local,
            download_url=redact_url(artifact.download_url),
            expected_bytes=expected_bytes,
            actual_bytes=verification["actual_bytes"],
            sha256=verification["sha256"],
            md5=verification["md5"],
            expected_checksum_type=artifact.checksum_type,
            expected_checksum_value=artifact.checksum_value,
            etag=etag,
            status=ArtifactStatus.VERIFIED,
            verified=True,
            resumed=resumed,
            skipped_existing=False,
            downloaded_at=utc_now(),
        )

    def _relative_to_root(self, path: Path) -> str:
        try:
            return path.resolve().relative_to(self.settings.project_root.resolve()).as_posix()
        except ValueError:
            return path.as_posix()

    def download_artifact(
        self,
        artifact: RemoteArtifact,
        dest_dir: Path,
        force: bool = False,
    ) -> DownloadedArtifactRecord:
        validate_https_url(artifact.download_url, error_cls=DownloadError)
        dest_dir.mkdir(parents=True, exist_ok=True)
        final_path = validate_archive_member_path(artifact.name, dest_dir)
        final_path.parent.mkdir(parents=True, exist_ok=True)

        part_path = final_path.with_name(f"{final_path.name}.part")
        meta_path = final_path.with_name(f"{final_path.name}.part.meta.json")
        safe_url = redact_url(artifact.download_url)

        if final_path.is_file() and not force:
            try:
                existing = verify_file_integrity(
                    final_path,
                    expected_bytes=artifact.expected_bytes,
                    checksum_type=artifact.checksum_type,
                    checksum_value=artifact.checksum_value,
                    chunk_size=self.settings.chunk_size_bytes,
                )
                self.logger.info(
                    "Skipping already-verified artifact %s (%d B)",
                    final_path.name,
                    existing["actual_bytes"],
                )
                return DownloadedArtifactRecord(
                    dataset_id=artifact.dataset_id,
                    name=artifact.name,
                    local_path=self._relative_to_root(final_path),
                    download_url=safe_url,
                    expected_bytes=artifact.expected_bytes,
                    actual_bytes=existing["actual_bytes"],
                    sha256=existing["sha256"],
                    md5=existing["md5"],
                    expected_checksum_type=artifact.checksum_type,
                    expected_checksum_value=artifact.checksum_value,
                    etag=artifact.etag,
                    status=ArtifactStatus.VERIFIED,
                    verified=True,
                    resumed=False,
                    skipped_existing=True,
                    downloaded_at=utc_now(),
                )
            except IntegrityVerificationError as exc:
                self.logger.warning(
                    "Existing file %s failed verification (%s); re-downloading.",
                    final_path.name,
                    exc,
                )

        if force:
            self._cleanup_partial(part_path, meta_path)

        restarted_on_mismatch = False
        attempt = 0

        while True:
            part_meta = self._read_part_meta(meta_path)
            resume_offset = part_path.stat().st_size if part_path.is_file() else 0

            if artifact.expected_bytes is not None and resume_offset > artifact.expected_bytes:
                self.logger.warning(
                    "Partial file %s (%d B) exceeds expected size (%d B); restarting from 0.",
                    part_path.name,
                    resume_offset,
                    artifact.expected_bytes,
                )
                self._cleanup_partial(part_path, meta_path)
                resume_offset = 0
                part_meta = {}

            if artifact.expected_bytes is not None and resume_offset == artifact.expected_bytes and resume_offset > 0:
                try:
                    self.logger.info(
                        "Completed .part file found for %s (%d B); verifying before promotion.",
                        artifact.name,
                        resume_offset,
                    )
                    return self._promote_verified_part(
                        artifact=artifact,
                        part_path=part_path,
                        meta_path=meta_path,
                        final_path=final_path,
                        expected_bytes=artifact.expected_bytes,
                        etag=part_meta.get("etag") or artifact.etag,
                        resumed=True,
                    )
                except IntegrityVerificationError as exc:
                    self.logger.warning(
                        "Completed .part file for %s failed integrity check (%s); restarting from 0.",
                        artifact.name,
                        exc,
                    )
                    self._cleanup_partial(part_path, meta_path)
                    resume_offset = 0
                    part_meta = {}

            remaining_preflight = (
                max(0, artifact.expected_bytes - resume_offset)
                if artifact.expected_bytes is not None
                else None
            )
            self.check_disk_space(dest_dir, remaining_preflight)

            req_headers = {"Accept-Encoding": "identity"}
            if resume_offset > 0:
                req_headers["Range"] = f"bytes={resume_offset}-"

            try:
                with enforce_https_redirects(self.client, error_cls=DownloadError):
                    with self.client.stream(
                        "GET",
                        artifact.download_url,
                        headers=req_headers,
                        follow_redirects=True,
                    ) as response:
                        validate_response_https(response, error_cls=DownloadError)
                        status = response.status_code
                        redacted_final_url = redact_url(str(response.url))

                        if status == 429:
                            retry_after = parse_retry_after(response.headers.get("Retry-After"))
                            if attempt >= self.settings.max_retries:
                                raise RateLimitError(
                                    f"Rate limited (HTTP 429) downloading {artifact.name} from {safe_url}",
                                    retry_after=retry_after,
                                )
                            delay = self._backoff_delay(attempt, retry_after=retry_after)
                            self.logger.warning(
                                "HTTP 429 downloading %s from %s (attempt %d/%d); sleeping %.2fs",
                                artifact.name,
                                safe_url,
                                attempt + 1,
                                self.settings.max_retries + 1,
                                delay,
                            )
                            attempt += 1
                            self._sleep(delay)
                            continue

                        if status in _RETRYABLE_STATUS_CODES:
                            if attempt >= self.settings.max_retries:
                                raise DownloadError(
                                    f"HTTP {status} downloading {artifact.name} from {safe_url} after retries"
                                )
                            delay = self._backoff_delay(attempt)
                            self.logger.warning(
                                "HTTP %d downloading %s from %s (attempt %d/%d); retrying in %.2fs",
                                status,
                                artifact.name,
                                safe_url,
                                attempt + 1,
                                self.settings.max_retries + 1,
                                delay,
                            )
                            attempt += 1
                            self._sleep(delay)
                            continue

                        if status == 416:
                            total_from_range = parse_content_range_total(response.headers.get("Content-Range"))
                            expected_total = artifact.expected_bytes or total_from_range
                            if part_path.is_file() and expected_total is not None and resume_offset == expected_total:
                                self.logger.info(
                                    "Server returned 416 for %s matching completed size %d B; verifying .part.",
                                    artifact.name,
                                    resume_offset,
                                )
                                return self._promote_verified_part(
                                    artifact=artifact,
                                    part_path=part_path,
                                    meta_path=meta_path,
                                    final_path=final_path,
                                    expected_bytes=expected_total,
                                    etag=part_meta.get("etag") or response.headers.get("ETag") or artifact.etag,
                                    resumed=True,
                                )
                            self._cleanup_partial(part_path, meta_path)
                            raise ResumeMismatchError(
                                f"HTTP 416 Range Not Satisfiable for {artifact.name} at offset {resume_offset}"
                            )

                        if status not in (200, 206):
                            raise DownloadError(
                                f"Unexpected HTTP {status} downloading {artifact.name} from {redacted_final_url}"
                            )

                        resp_etag = response.headers.get("ETag")
                        stored_etag = part_meta.get("etag") or artifact.etag
                        resumed = False
                        effective_expected_bytes = artifact.expected_bytes

                        if status == 206:
                            if resume_offset == 0:
                                raise ResumeMismatchError(
                                    f"Received HTTP 206 Partial Content for {artifact.name} without a Range request"
                                )
                            if stored_etag and resp_etag and resp_etag != stored_etag:
                                if restarted_on_mismatch:
                                    raise ResumeMismatchError(
                                        f"Repeated ETag mismatch on resume for {artifact.name}: "
                                        f"expected {stored_etag}, got {resp_etag}"
                                    )
                                self.logger.warning(
                                    "ETag mismatch resuming %s (stored=%s, server=%s); restarting from byte 0.",
                                    artifact.name,
                                    stored_etag,
                                    resp_etag,
                                )
                                self._cleanup_partial(part_path, meta_path)
                                restarted_on_mismatch = True
                                continue

                            content_range = response.headers.get("Content-Range", "")
                            range_match = _RANGE_RESP_RE.match(content_range.strip())
                            if not range_match:
                                raise ResumeMismatchError(
                                    f"Missing or invalid Content-Range header on 206 response for {artifact.name}: {content_range!r}"
                                )
                            range_start = int(range_match.group(1))
                            range_total_raw = range_match.group(3)
                            if range_start != resume_offset:
                                raise ResumeMismatchError(
                                    f"Content-Range start {range_start} != local offset {resume_offset} for {artifact.name}"
                                )
                            if effective_expected_bytes is None and range_total_raw != "*":
                                effective_expected_bytes = int(range_total_raw)
                            resumed = True
                        else:
                            # status == 200
                            if resume_offset > 0:
                                self.logger.info(
                                    "Server ignored Range header for %s (returned 200); restarting from byte 0.",
                                    artifact.name,
                                )
                                resume_offset = 0
                            content_len_raw = response.headers.get("Content-Length")
                            if (
                                effective_expected_bytes is None
                                and content_len_raw
                                and content_len_raw.isdigit()
                            ):
                                effective_expected_bytes = int(content_len_raw)

                        # Re-check disk space if expected size was discovered from headers
                        if remaining_preflight is None and effective_expected_bytes is not None:
                            self.check_disk_space(dest_dir, max(0, effective_expected_bytes - resume_offset))

                        active_etag = (resp_etag or stored_etag) if resumed else (resp_etag or artifact.etag)
                        self._write_part_meta(
                            meta_path,
                            {
                                "dataset_id": artifact.dataset_id.value,
                                "name": artifact.name,
                                "url": safe_url,
                                "etag": active_etag,
                                "expected_bytes": effective_expected_bytes,
                                "updated_at": utc_now().isoformat(),
                            },
                        )

                        file_mode = "ab" if resumed else "wb"
                        bytes_written = 0
                        self.logger.info(
                            "%s %s from %s (offset=%d B, expected=%s B)",
                            "Resuming" if resumed else "Downloading",
                            artifact.name,
                            redacted_final_url,
                            resume_offset,
                            f"{effective_expected_bytes:,}" if effective_expected_bytes is not None else "unknown",
                        )

                        with part_path.open(file_mode) as handle:
                            for chunk in response.iter_bytes(chunk_size=self.settings.chunk_size_bytes):
                                if chunk:
                                    handle.write(chunk)
                                    bytes_written += len(chunk)
                            handle.flush()

                        return self._promote_verified_part(
                            artifact=artifact,
                            part_path=part_path,
                            meta_path=meta_path,
                            final_path=final_path,
                            expected_bytes=effective_expected_bytes,
                            etag=active_etag,
                            resumed=resumed,
                        )

            except httpx.TransportError as exc:
                if attempt >= self.settings.max_retries:
                    raise DownloadError(
                        f"Transport error downloading {artifact.name} from {safe_url}: {exc}"
                    ) from exc
                delay = self._backoff_delay(attempt)
                self.logger.warning(
                    "Transport error downloading %s from %s (attempt %d/%d): %s; retrying in %.2fs",
                    artifact.name,
                    safe_url,
                    attempt + 1,
                    self.settings.max_retries + 1,
                    exc,
                    delay,
                )
                attempt += 1
                self._sleep(delay)
                continue
            except httpx.HTTPError as exc:
                raise DownloadError(
                    f"HTTP error downloading {artifact.name} from {safe_url}: {exc}"
                ) from exc
