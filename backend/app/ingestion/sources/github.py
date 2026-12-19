from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

import httpx

from app.ingestion.config import IngestionSettings, get_acquisition_logger
from app.ingestion.models import DiscoveryError
from app.ingestion.sources.base import HTMLMetadataParser, probe_download_headers


class GitHubSourceAdapter:
    """GitHub source helper prioritizing raw.githubusercontent.com and HTML fallback over unauthenticated API."""

    RAW_URL_TEMPLATE = "https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"
    API_REPO_TEMPLATE = "https://api.github.com/repos/{owner}/{repo}"
    HTML_REPO_TEMPLATE = "https://github.com/{owner}/{repo}"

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

    def __enter__(self) -> GitHubSourceAdapter:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    @classmethod
    def raw_file_url(cls, owner: str, repo: str, branch: str, path: str) -> str:
        clean_path = path.lstrip("/")
        return cls.RAW_URL_TEMPLATE.format(owner=owner, repo=repo, branch=branch, path=clean_path)

    def fetch_raw_text(self, owner: str, repo: str, branch: str, path: str) -> str:
        url = self.raw_file_url(owner, repo, branch, path)
        resp = self.client.get(url, headers={"Accept-Encoding": "identity"}, follow_redirects=True)
        if resp.status_code != 200:
            raise DiscoveryError(f"Failed to fetch raw GitHub file {url}: HTTP {resp.status_code}")
        return resp.text

    def probe_raw_file(self, owner: str, repo: str, branch: str, path: str) -> dict[str, Any]:
        url = self.raw_file_url(owner, repo, branch, path)
        info = probe_download_headers(self.client, url)
        info["raw_url"] = url
        return info

    def scrape_repo_html(self, owner: str, repo: str) -> dict[str, Any]:
        html_url = self.HTML_REPO_TEMPLATE.format(owner=owner, repo=repo)
        resp = self.client.get(html_url, follow_redirects=True)
        if resp.status_code != 200:
            raise DiscoveryError(f"Failed to fetch GitHub HTML page {html_url}: HTTP {resp.status_code}")

        parser = HTMLMetadataParser()
        parser.feed(resp.text)
        parser.close()

        description = parser.meta.get("description") or parser.meta.get("og:description")
        title = parser.meta.get("og:title") or parser.title or f"{owner}/{repo}"
        return {
            "full_name": f"{owner}/{repo}",
            "title": title,
            "description": description,
            "html_url": html_url,
            "source": "github_html_fallback",
            "links_count": len(parser.links),
        }

    def fetch_repo_metadata(
        self,
        owner: str,
        repo: str,
        allow_unauthenticated_api: bool = False,
    ) -> dict[str, Any]:
        """Fetch repo metadata, using api.github.com only with token (or explicit opt-in) and HTML fallback on 403/429."""
        if self.settings.github_token or allow_unauthenticated_api:
            api_url = self.API_REPO_TEMPLATE.format(owner=owner, repo=repo)
            headers = {
                "Accept": "application/vnd.github+json",
                "User-Agent": self.settings.user_agent,
            }
            if self.settings.github_token:
                headers["Authorization"] = f"Bearer {self.settings.github_token}"

            try:
                resp = self.client.get(api_url, headers=headers, follow_redirects=True)
                if resp.status_code == 200:
                    data = resp.json()
                    license_info = data.get("license") or {}
                    return {
                        "full_name": data.get("full_name", f"{owner}/{repo}"),
                        "title": data.get("name", repo),
                        "description": data.get("description"),
                        "default_branch": data.get("default_branch"),
                        "license": license_info.get("spdx_id") or license_info.get("name"),
                        "html_url": data.get("html_url", self.HTML_REPO_TEMPLATE.format(owner=owner, repo=repo)),
                        "source": "github_api",
                    }
                if resp.status_code in (403, 429):
                    self.logger.warning(
                        "GitHub API rate-limited (%d) for %s/%s; falling back to HTML metadata parser.",
                        resp.status_code,
                        owner,
                        repo,
                    )
                else:
                    self.logger.warning(
                        "GitHub API returned HTTP %d for %s/%s; falling back to HTML metadata parser.",
                        resp.status_code,
                        owner,
                        repo,
                    )
            except (httpx.HTTPError, ValueError) as exc:
                self.logger.warning(
                    "GitHub API error for %s/%s (%s); falling back to HTML metadata parser.",
                    owner,
                    repo,
                    exc,
                )

        return self.scrape_repo_html(owner, repo)
