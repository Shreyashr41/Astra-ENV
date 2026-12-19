from __future__ import annotations

import json
import logging
import re
import time
from abc import ABC, abstractmethod
from collections.abc import Callable
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from typing import Any

import httpx

from app.ingestion.config import IngestionSettings, get_acquisition_logger, redact_url
from app.ingestion.models import (
    DatasetDiscoveryResult,
    DatasetId,
    DiscoveryError,
    RateLimitError,
)

_CONTENT_RANGE_RE = re.compile(r"^bytes\s+(?:\d+-\d+|\*)/(\d+|\*)$", re.IGNORECASE)
_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class HTMLMetadataParser(HTMLParser):
    """Stdlib html.parser extractor for <title>, <meta>, JSON-LD blocks, and <a href> links."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title: str | None = None
        self.meta: dict[str, str] = {}
        self.json_ld_blocks: list[Any] = []
        self.links: list[tuple[str, str]] = []

        self._in_title = False
        self._title_parts: list[str] = []
        self._in_json_ld = False
        self._json_ld_parts: list[str] = []
        self._current_href: str | None = None
        self._link_text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if tag_lower == "title":
            self._in_title = True
            self._title_parts = []
        elif tag_lower == "meta":
            key = attr_map.get("name") or attr_map.get("property")
            content = attr_map.get("content")
            if key and content is not None:
                self.meta[key.strip()] = content.strip()
        elif tag_lower == "script":
            script_type = attr_map.get("type", "").lower().split(";")[0].strip()
            if script_type == "application/ld+json":
                self._in_json_ld = True
                self._json_ld_parts = []
        elif tag_lower == "a":
            href = attr_map.get("href")
            if href:
                self._current_href = href
                self._link_text_parts = []

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_parts.append(data)
        if self._in_json_ld:
            self._json_ld_parts.append(data)
        if self._current_href is not None:
            self._link_text_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        if tag_lower == "title" and self._in_title:
            self._in_title = False
            title_text = "".join(self._title_parts).strip()
            if title_text and not self.title:
                self.title = title_text
        elif tag_lower == "script" and self._in_json_ld:
            self._in_json_ld = False
            raw_json = "".join(self._json_ld_parts).strip()
            if raw_json:
                try:
                    parsed = json.loads(raw_json)
                    self.json_ld_blocks.append(parsed)
                except json.JSONDecodeError:
                    pass
        elif tag_lower == "a" and self._current_href is not None:
            link_text = " ".join("".join(self._link_text_parts).split())
            self.links.append((self._current_href, link_text))
            self._current_href = None
            self._link_text_parts = []


def parse_content_range_total(content_range: str | None) -> int | None:
    if not content_range:
        return None
    match = _CONTENT_RANGE_RE.match(content_range.strip())
    if not match:
        return None
    total_str = match.group(1)
    if total_str == "*":
        return None
    return int(total_str)


def parse_retry_after(header_value: str | None) -> float | None:
    if not header_value:
        return None
    raw = header_value.strip()
    try:
        seconds = float(raw)
        return max(0.0, seconds)
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(raw)
        delta = dt.timestamp() - time.time()
        return max(0.0, delta)
    except (TypeError, ValueError):
        return None


def probe_download_headers(
    client: httpx.Client,
    url: str,
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Probe content metadata via HEAD, falling back to Range: bytes=0-0 when HEAD lacks size or fails."""
    base_headers = {"Accept-Encoding": "identity"}
    if headers:
        base_headers.update(headers)

    head_resp: httpx.Response | None = None
    try:
        head_resp = client.head(url, headers=base_headers, follow_redirects=True)
    except httpx.HTTPError:
        head_resp = None

    if head_resp is not None and 200 <= head_resp.status_code < 300:
        content_length_raw = head_resp.headers.get("Content-Length")
        content_length = int(content_length_raw) if content_length_raw and content_length_raw.isdigit() else None
        if content_length is not None:
            return {
                "status_code": head_resp.status_code,
                "final_url": str(head_resp.url),
                "content_length": content_length,
                "etag": head_resp.headers.get("ETag"),
                "accept_ranges": head_resp.headers.get("Accept-Ranges"),
                "content_type": head_resp.headers.get("Content-Type"),
                "content_range": head_resp.headers.get("Content-Range"),
                "probe_method": "HEAD",
            }

    # Fallback when HEAD returns 404/405/501 or omits Content-Length (e.g., Zenodo CSVs or Kaggle signed redirect)
    range_headers = dict(base_headers)
    range_headers["Range"] = "bytes=0-0"

    with client.stream("GET", url, headers=range_headers, follow_redirects=True) as get_resp:
        content_range = get_resp.headers.get("Content-Range")
        total_from_range = parse_content_range_total(content_range)
        content_length_raw = get_resp.headers.get("Content-Length")
        content_length = (
            total_from_range
            if total_from_range is not None
            else (
                int(content_length_raw)
                if get_resp.status_code == 200 and content_length_raw and content_length_raw.isdigit()
                else None
            )
        )
        return {
            "status_code": get_resp.status_code,
            "final_url": str(get_resp.url),
            "content_length": content_length,
            "etag": get_resp.headers.get("ETag") or (head_resp.headers.get("ETag") if head_resp else None),
            "accept_ranges": get_resp.headers.get("Accept-Ranges")
            or ("bytes" if get_resp.status_code == 206 else None),
            "content_type": get_resp.headers.get("Content-Type"),
            "content_range": content_range,
            "probe_method": "RANGE_GET",
        }


class DatasetSourceAdapter(ABC):
    """Abstract base adapter for remote dataset metadata discovery."""

    def __init__(
        self,
        settings: IngestionSettings | None = None,
        client: httpx.Client | None = None,
        logger: logging.Logger | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.settings = settings or IngestionSettings()
        self._owns_client = client is None
        self.client = client or httpx.Client(
            timeout=httpx.Timeout(**self.settings.http_timeout()),
            headers={"User-Agent": self.settings.user_agent},
            follow_redirects=True,
        )
        self.logger = logger or get_acquisition_logger()
        self._sleep = sleep_fn

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def __enter__(self) -> DatasetSourceAdapter:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    @property
    @abstractmethod
    def dataset_id(self) -> DatasetId:
        """Canonical dataset identifier."""

    @abstractmethod
    def discover(self) -> DatasetDiscoveryResult:
        """Discover remote dataset artifacts, sizes, checksums, and license metadata."""

    def _request_with_retry(
        self,
        method: str,
        url: str,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        follow_redirects: bool = True,
    ) -> httpx.Response:
        safe_url = redact_url(url)
        last_exc: Exception | None = None

        for attempt in range(self.settings.max_retries + 1):
            try:
                response = self.client.request(
                    method,
                    url,
                    headers=headers,
                    params=params,
                    follow_redirects=follow_redirects,
                )
            except httpx.TransportError as exc:
                last_exc = exc
                if attempt >= self.settings.max_retries:
                    raise DiscoveryError(f"Transport failure requesting {safe_url}: {exc}") from exc
                delay = min(
                    self.settings.retry_backoff_max_seconds,
                    self.settings.retry_backoff_base_seconds * (2**attempt),
                )
                self.logger.warning(
                    "Discovery transport error on %s (attempt %d/%d): %s; retrying in %.2fs",
                    safe_url,
                    attempt + 1,
                    self.settings.max_retries + 1,
                    exc,
                    delay,
                )
                self._sleep(delay)
                continue

            if response.status_code == 429:
                retry_after = parse_retry_after(response.headers.get("Retry-After"))
                if attempt >= self.settings.max_retries:
                    raise RateLimitError(
                        f"Rate limited (HTTP 429) requesting {safe_url}",
                        retry_after=retry_after,
                    )
                delay = min(
                    self.settings.retry_backoff_max_seconds,
                    retry_after
                    if retry_after is not None
                    else self.settings.retry_backoff_base_seconds * (2**attempt),
                )
                self.logger.warning(
                    "Rate limited (429) on %s (attempt %d/%d); sleeping %.2fs",
                    safe_url,
                    attempt + 1,
                    self.settings.max_retries + 1,
                    delay,
                )
                self._sleep(delay)
                continue

            if response.status_code in _RETRYABLE_STATUS_CODES:
                if attempt >= self.settings.max_retries:
                    raise DiscoveryError(
                        f"HTTP {response.status_code} requesting {safe_url} after retries"
                    )
                delay = min(
                    self.settings.retry_backoff_max_seconds,
                    self.settings.retry_backoff_base_seconds * (2**attempt),
                )
                self.logger.warning(
                    "Retryable HTTP %d on %s (attempt %d/%d); retrying in %.2fs",
                    response.status_code,
                    safe_url,
                    attempt + 1,
                    self.settings.max_retries + 1,
                    delay,
                )
                self._sleep(delay)
                continue

            return response

        raise DiscoveryError(f"Exhausted retries requesting {safe_url}: {last_exc}")
