from __future__ import annotations

import json
import logging
import re
import time
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin

import httpx

from app.ingestion.config import (
    IngestionSettings,
    get_acquisition_logger,
    redact_url,
    suppress_httpx_info_logging,
    validate_https_url,
)
from app.ingestion.models import (
    DatasetDiscoveryResult,
    DatasetId,
    DiscoveryError,
    IngestionError,
    RateLimitError,
)

_CONTENT_RANGE_RE = re.compile(r"^bytes\s+(?:\d+-\d+|\*)/(\d+|\*)$", re.IGNORECASE)
_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class InsecureUrlDiscoveryError(DiscoveryError):
    """Raised when discovery encounters a non-HTTPS or invalid URL or redirect target."""


def make_https_request_hook(
    error_cls: type[IngestionError] = InsecureUrlDiscoveryError,
) -> Callable[[httpx.Request], None]:
    def _enforce_https_hook(request: httpx.Request) -> None:
        validate_https_url(str(request.url), error_cls=error_cls)

    return _enforce_https_hook


def validate_response_https(
    response: httpx.Response,
    error_cls: type[IngestionError] = InsecureUrlDiscoveryError,
) -> None:
    for hop in getattr(response, "history", ()):
        validate_https_url(str(hop.url), error_cls=error_cls)
        location = hop.headers.get("Location")
        if location:
            validate_https_url(urljoin(str(hop.url), location), error_cls=error_cls)
    validate_https_url(str(response.url), error_cls=error_cls)
    if getattr(response, "is_redirect", False):
        location = response.headers.get("Location")
        if location:
            validate_https_url(urljoin(str(response.url), location), error_cls=error_cls)


@contextmanager
def enforce_https_redirects(
    client: httpx.Client,
    error_cls: type[IngestionError] = InsecureUrlDiscoveryError,
) -> Iterator[None]:
    event_hooks = getattr(client, "event_hooks", None)
    if isinstance(event_hooks, dict) and isinstance(event_hooks.get("request"), list):
        hook = make_https_request_hook(error_cls=error_cls)
        event_hooks["request"].append(hook)
        try:
            yield
        finally:
            try:
                event_hooks["request"].remove(hook)
            except ValueError:
                pass
    else:
        yield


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
    validate_https_url(url, error_cls=InsecureUrlDiscoveryError)
    base_headers = {"Accept-Encoding": "identity"}
    if headers:
        base_headers.update(headers)

    head_resp: httpx.Response | None = None
    try:
        with enforce_https_redirects(client, error_cls=InsecureUrlDiscoveryError):
            head_resp = client.head(url, headers=base_headers, follow_redirects=True)
        validate_response_https(head_resp, error_cls=InsecureUrlDiscoveryError)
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

    with enforce_https_redirects(client, error_cls=InsecureUrlDiscoveryError):
        with client.stream("GET", url, headers=range_headers, follow_redirects=True) as get_resp:
            validate_response_https(get_resp, error_cls=InsecureUrlDiscoveryError)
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


def request_with_retry(
    client: httpx.Client,
    method: str,
    url: str,
    *,
    settings: IngestionSettings,
    logger: logging.Logger,
    sleep_fn: Callable[[float], None],
    headers: dict[str, str] | None = None,
    params: dict[str, Any] | None = None,
    follow_redirects: bool = True,
) -> httpx.Response:
    """Execute an HTTPS-enforced HTTP request with retries on 429, 5xx, and transport errors."""
    validate_https_url(url, error_cls=InsecureUrlDiscoveryError)
    safe_url = redact_url(url)
    last_exc: Exception | None = None

    for attempt in range(settings.max_retries + 1):
        try:
            with enforce_https_redirects(client, error_cls=InsecureUrlDiscoveryError):
                response = client.request(
                    method,
                    url,
                    headers=headers,
                    params=params,
                    follow_redirects=follow_redirects,
                )
            validate_response_https(response, error_cls=InsecureUrlDiscoveryError)
        except httpx.TransportError as exc:
            last_exc = exc
            if attempt >= settings.max_retries:
                raise DiscoveryError(f"Transport failure requesting {safe_url}: {exc}") from exc
            delay = min(
                settings.retry_backoff_max_seconds,
                settings.retry_backoff_base_seconds * (2**attempt),
            )
            logger.warning(
                "Discovery transport error on %s (attempt %d/%d): %s; retrying in %.2fs",
                safe_url,
                attempt + 1,
                settings.max_retries + 1,
                exc,
                delay,
            )
            sleep_fn(delay)
            continue
        except httpx.HTTPError as exc:
            raise DiscoveryError(f"HTTP failure requesting {safe_url}: {exc}") from exc

        if response.status_code == 429:
            retry_after = parse_retry_after(response.headers.get("Retry-After"))
            if attempt >= settings.max_retries:
                raise RateLimitError(
                    f"Rate limited (HTTP 429) requesting {safe_url}",
                    retry_after=retry_after,
                )
            delay = min(
                settings.retry_backoff_max_seconds,
                retry_after
                if retry_after is not None
                else settings.retry_backoff_base_seconds * (2**attempt),
            )
            logger.warning(
                "Rate limited (429) on %s (attempt %d/%d); sleeping %.2fs",
                safe_url,
                attempt + 1,
                settings.max_retries + 1,
                delay,
            )
            sleep_fn(delay)
            continue

        if response.status_code in _RETRYABLE_STATUS_CODES:
            if attempt >= settings.max_retries:
                raise DiscoveryError(
                    f"HTTP {response.status_code} requesting {safe_url} after retries"
                )
            delay = min(
                settings.retry_backoff_max_seconds,
                settings.retry_backoff_base_seconds * (2**attempt),
            )
            logger.warning(
                "Retryable HTTP %d on %s (attempt %d/%d); retrying in %.2fs",
                response.status_code,
                safe_url,
                attempt + 1,
                settings.max_retries + 1,
                delay,
            )
            sleep_fn(delay)
            continue

        return response

    raise DiscoveryError(f"Exhausted retries requesting {safe_url}: {last_exc}")


class DatasetSourceAdapter(ABC):
    """Abstract base adapter for remote dataset metadata discovery."""

    def __init__(
        self,
        settings: IngestionSettings | None = None,
        client: httpx.Client | None = None,
        logger: logging.Logger | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        suppress_httpx_info_logging()
        self.settings = settings or IngestionSettings()
        self._owns_client = client is None
        self.client = client or httpx.Client(
            timeout=httpx.Timeout(**self.settings.http_timeout()),
            headers={"User-Agent": self.settings.user_agent},
            follow_redirects=True,
            event_hooks={"request": [make_https_request_hook(error_cls=InsecureUrlDiscoveryError)]},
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
        return request_with_retry(
            self.client,
            method,
            url,
            settings=self.settings,
            logger=self.logger,
            sleep_fn=self._sleep,
            headers=headers,
            params=params,
            follow_redirects=follow_redirects,
        )
