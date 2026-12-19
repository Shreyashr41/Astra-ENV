from __future__ import annotations

import json
import pytest
import httpx

from app.ingestion.config import IngestionSettings, validate_https_url
from app.ingestion.models import DatasetId, DiscoveryError, RateLimitError
from app.ingestion.sources.base import probe_download_headers
from app.ingestion.sources.github import GitHubSourceAdapter
from app.ingestion.sources.nasa import NasaTelemanomSourceAdapter
from app.ingestion.sources.zenodo import ZenodoSourceAdapter


def test_zenodo_esa_discovery_with_null_license_fallback() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == "https://zenodo.org/api/records/12528696":
            return httpx.Response(
                200,
                json={
                    "doi": "10.5281/zenodo.12528696",
                    "links": {"self_html": "https://zenodo.org/records/12528696"},
                    "metadata": {"title": "ESA Anomaly Dataset", "license": None},
                    "files": [
                        {
                            "id": "f1",
                            "key": "ESA-Mission1.zip",
                            "size": 3776246054,
                            "checksum": "md5:80750189d171f5f398fb3d96c49df12b",
                            "links": {
                                "self": "https://zenodo.org/api/records/12528696/files/ESA-Mission1.zip/content"
                            },
                        },
                        {
                            "id": "f2",
                            "key": "ESA-Mission2.zip",
                            "size": 4098539912,
                            "checksum": "md5:0b7505b7f0731ca037ee889ca2a520ce",
                            "links": {
                                "self": "https://zenodo.org/api/records/12528696/files/ESA-Mission2.zip/content"
                            },
                        },
                        {
                            "id": "f3",
                            "key": "ESA-Mission3.zip",
                            "size": 3734403447,
                            "checksum": "md5:34b8a8857e2242fb1f00b368b421595",
                            "links": {
                                "self": "https://zenodo.org/api/records/12528696/files/ESA-Mission3.zip/content"
                            },
                        },
                    ],
                },
            )
        if str(request.url) == "https://raw.githubusercontent.com/esa/anomaly-dataset/main/LICENSE":
            return httpx.Response(200, text="Creative Commons Attribution 3.0 IGO (CC-BY-3.0-IGO)\n")
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = ZenodoSourceAdapter(DatasetId.ESA, client=client, sleep_fn=lambda _: None)
        result = adapter.discover()

    assert result.dataset_id == DatasetId.ESA
    assert result.license == "CC-BY-3.0-IGO"
    assert len(result.artifacts) == 3
    assert result.total_expected_bytes == 3776246054 + 4098539912 + 3734403447
    assert result.artifacts[0].checksum_type == "md5"
    assert result.artifacts[0].checksum_value == "80750189d171f5f398fb3d96c49df12b"
    assert any("license=null" in note for note in result.notes)


def test_zenodo_ops_sat_discovery_and_range_probe_fallback() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == "https://zenodo.org/api/records/12588359":
            return httpx.Response(
                200,
                headers={"X-RateLimit-Remaining": "59"},
                json={
                    "metadata": {"title": "OPS-SAT-AD", "license": {"id": "cc-by-4.0"}},
                    "files": [
                        {
                            "key": "segments.csv",
                            "size": 17970946,
                            "checksum": "md5:1f4b6ffd0359efac96a6698ff557e0f9",
                            "links": {
                                "self": "https://zenodo.org/api/records/12588359/files/segments.csv/content"
                            },
                        },
                        {
                            "key": "dataset.csv",
                            "size": 507568,
                            "checksum": "md5:c12fb83863afa4463dec07303a20bb14",
                            "links": {
                                "self": "https://zenodo.org/api/records/12588359/files/dataset.csv/content"
                            },
                        },
                    ],
                },
            )
        if str(request.url) == "https://zenodo.org/api/records/12588359/files/segments.csv/content":
            if request.method == "HEAD":
                # Zenodo HEAD on CSV omits Content-Length and returns weak ETag
                return httpx.Response(200, headers={"ETag": 'W/"md5:1f4b6ffd0359efac96a6698ff557e0f9"'})
            if request.method == "GET" and request.headers.get("Range") == "bytes=0-0":
                return httpx.Response(
                    206,
                    headers={
                        "Content-Range": "bytes 0-0/17970946",
                        "Content-Length": "1",
                        "ETag": 'W/"md5:1f4b6ffd0359efac96a6698ff557e0f9"',
                    },
                    content=b"s",
                )
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = ZenodoSourceAdapter(DatasetId.OPS_SAT_AD, client=client, sleep_fn=lambda _: None)
        result = adapter.discover()
        probe = probe_download_headers(client, result.artifacts[0].download_url)

    assert result.license == "cc-by-4.0"
    assert result.total_expected_bytes == 17970946 + 507568
    assert probe["probe_method"] == "RANGE_GET"
    assert probe["content_length"] == 17970946
    assert probe["status_code"] == 206


def test_zenodo_rate_limit_retries_then_raises() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(429, headers={"Retry-After": "0"})

    settings = IngestionSettings(max_retries=2, retry_backoff_base_seconds=0.01)
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = ZenodoSourceAdapter(
            DatasetId.ESA,
            settings=settings,
            client=client,
            sleep_fn=lambda _: None,
        )
        with pytest.raises(RateLimitError):
            adapter.discover()

    assert calls == 3


def test_github_adapter_raw_priority_token_and_403_html_fallback() -> None:
    seen_auth: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://raw.githubusercontent.com/khundman/telemanom/master/labeled_anomalies.csv":
            return httpx.Response(200, text="chan_id,spacecraft\nP-2,MSL\nP-2,MSL\n")
        if url == "https://api.github.com/repos/kplabs-pl/OPS-SAT-AD":
            seen_auth.append(request.headers.get("Authorization"))
            if request.headers.get("Authorization") == "Bearer secret-tok":
                return httpx.Response(
                    200,
                    json={
                        "full_name": "kplabs-pl/OPS-SAT-AD",
                        "name": "OPS-SAT-AD",
                        "license": {"spdx_id": "MIT"},
                        "default_branch": "main",
                    },
                )
            return httpx.Response(403, headers={"X-RateLimit-Remaining": "0"})
        if url == "https://github.com/kplabs-pl/OPS-SAT-AD":
            html = (
                "<html><head><title>GitHub - kplabs-pl/OPS-SAT-AD</title>"
                '<meta name="description" content="OPS-SAT benchmark repo">'
                "</head><body><a href='/kplabs-pl/OPS-SAT-AD/releases'>Releases</a></body></html>"
            )
            return httpx.Response(200, text=html)
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        # 1) Raw priority + 403 -> HTML fallback
        gh_no_token = GitHubSourceAdapter(settings=IngestionSettings(github_token=None), client=client)
        raw_text = gh_no_token.fetch_raw_text("khundman", "telemanom", "master", "labeled_anomalies.csv")
        assert "P-2,MSL" in raw_text

        fallback_meta = gh_no_token.fetch_repo_metadata(
            "kplabs-pl",
            "OPS-SAT-AD",
            allow_unauthenticated_api=True,
        )
        assert fallback_meta["source"] == "github_html_fallback"
        assert fallback_meta["description"] == "OPS-SAT benchmark repo"

        # 2) Configured ASTRA_GITHUB_TOKEN -> authenticated API call
        gh_with_token = GitHubSourceAdapter(
            settings=IngestionSettings(github_token="secret-tok"),
            client=client,
        )
        api_meta = gh_with_token.fetch_repo_metadata("kplabs-pl", "OPS-SAT-AD")
        assert api_meta["source"] == "github_api"
        assert api_meta["license"] == "MIT"
        assert "Bearer secret-tok" in seen_auth


def test_nasa_discovery_kaggle_api_pagination_and_302_probe() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://raw.githubusercontent.com/khundman/telemanom/master/labeled_anomalies.csv":
            return httpx.Response(200, headers={"Content-Length": "3956"}, content=b"x")
        if url == "https://raw.githubusercontent.com/khundman/telemanom/master/LICENSE.txt":
            return httpx.Response(200, text="Copyright Caltech / JPL")
        if url == "https://www.kaggle.com/api/v1/datasets/view/patrickfleith/nasa-anomaly-detection-dataset-smap-msl":
            return httpx.Response(
                200,
                json={
                    "title": "NASA Anomaly Detection Dataset SMAP/MSL",
                    "licenseName": "Apache 2.0",
                    "totalBytes": 272154634,
                },
            )
        if url.startswith("https://www.kaggle.com/api/v1/datasets/list/patrickfleith/nasa-anomaly-detection-dataset-smap-msl"):
            token = request.url.params.get("pageToken")
            if not token:
                return httpx.Response(
                    200,
                    json={
                        "datasetFiles": [{"name": f"f{i}.npy", "totalBytes": 100} for i in range(200)],
                        "nextPageToken": "page-2",
                    },
                )
            return httpx.Response(
                200,
                json={
                    "datasetFiles": [{"name": f"f{i}.npy", "totalBytes": 100} for i in range(212)],
                    "nextPageToken": None,
                },
            )
        if url == "https://www.kaggle.com/api/v1/datasets/download/patrickfleith/nasa-anomaly-detection-dataset-smap-msl":
            if request.method == "HEAD":
                return httpx.Response(404)
            return httpx.Response(
                302,
                headers={
                    "Location": "https://storage.googleapis.com/kaggle-data-sets/nasa.zip?X-Goog-Signature=abc123"
                },
            )
        if url.startswith("https://storage.googleapis.com/kaggle-data-sets/nasa.zip"):
            return httpx.Response(
                206,
                headers={"Content-Range": "bytes 0-0/86004011", "ETag": '"gcs-etag-1"'},
                content=b"P",
            )
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = NasaTelemanomSourceAdapter(client=client, sleep_fn=lambda _: None)
        result = adapter.discover()

    assert result.dataset_id == DatasetId.NASA_SMAP_MSL
    assert result.license == "Apache 2.0"
    assert result.source_metadata["listed_file_count"] == 412
    assert result.source_metadata["uncompressed_total_bytes"] == 272154634
    assert len(result.artifacts) == 2
    labels_art, zip_art = result.artifacts
    assert labels_art.name == "labeled_anomalies.csv"
    assert labels_art.expected_bytes == 3956
    assert zip_art.name == "nasa-anomaly-detection-dataset-smap-msl.zip"
    assert zip_art.expected_bytes == 86004011
    assert zip_art.etag == '"gcs-etag-1"'


def test_nasa_discovery_kaggle_html_jsonld_fallback() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://raw.githubusercontent.com/khundman/telemanom/master/labeled_anomalies.csv":
            return httpx.Response(200, headers={"Content-Length": "3956"}, content=b"x")
        if url == "https://raw.githubusercontent.com/khundman/telemanom/master/LICENSE.txt":
            return httpx.Response(404)
        if url.startswith("https://www.kaggle.com/api/v1/datasets/view/"):
            return httpx.Response(500)
        if url == "https://www.kaggle.com/datasets/patrickfleith/nasa-anomaly-detection-dataset-smap-msl":
            ld_json = json.dumps(
                {
                    "@context": "https://schema.org",
                    "@type": "Dataset",
                    "name": "NASA SMAP/MSL Fallback Title",
                    "license": "https://opensource.org/licenses/Apache-2.0",
                    "distribution": [{"contentSize": "86004011"}],
                }
            )
            html = f'<html><head><script type="application/ld+json">{ld_json}</script></head></html>'
            return httpx.Response(200, text=html)
        return httpx.Response(404)

    settings = IngestionSettings(max_retries=0)
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = NasaTelemanomSourceAdapter(settings=settings, client=client, sleep_fn=lambda _: None)
        result = adapter.discover()

    assert result.title == "NASA SMAP/MSL Fallback Title"
    assert result.source_metadata["kaggle_source_kind"] == "kaggle_html"
    assert result.artifacts[1].source_kind == "kaggle_html"
    assert result.artifacts[1].expected_bytes == 86004011


def test_validate_https_url_and_source_https_redirect_rejection() -> None:
    assert validate_https_url("https://zenodo.org/records/12528696") == "https://zenodo.org/records/12528696"
    for bad in ("", "   ", "http://zenodo.org/file.zip", "ftp://zenodo.org/file.zip", "https:///no-host"):
        with pytest.raises(DiscoveryError):
            validate_https_url(bad)

    seen_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        if str(request.url) == "https://zenodo.org/api/records/12588359":
            return httpx.Response(
                302,
                headers={"Location": "http://insecure.zenodo.org/api/records/12588359"},
            )
        if str(request.url) == "https://example.org/probe-downgrade":
            return httpx.Response(
                302,
                headers={"Location": "http://insecure.example.org/payload.csv"},
            )
        return httpx.Response(200, content=b"should-never-reach-http")

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = ZenodoSourceAdapter(DatasetId.OPS_SAT_AD, client=client, sleep_fn=lambda _: None)
        with pytest.raises(DiscoveryError):
            adapter.discover()

        with pytest.raises(DiscoveryError):
            probe_download_headers(client, "http://example.org/plain-http.csv")

        with pytest.raises(DiscoveryError):
            probe_download_headers(client, "https://example.org/probe-downgrade")

    assert all(url.startswith("https://") for url in seen_urls)


def test_zenodo_rejects_http_links_and_retries_license_url() -> None:
    license_attempts = 0
    sleep_calls: list[float] = []

    def handler_bad_link(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "links": {"self_html": "http://zenodo.org/records/12588359"},
                "metadata": {"title": "OPS-SAT-AD", "license": {"id": "cc-by-4.0"}},
                "files": [],
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handler_bad_link)) as client:
        adapter = ZenodoSourceAdapter(DatasetId.OPS_SAT_AD, client=client, sleep_fn=lambda _: None)
        with pytest.raises(DiscoveryError):
            adapter.discover()

    def handler_bad_file_link(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "links": {"self_html": "https://zenodo.org/records/12588359"},
                "metadata": {"title": "OPS-SAT-AD", "license": {"id": "cc-by-4.0"}},
                "files": [
                    {
                        "key": "segments.csv",
                        "size": 10,
                        "links": {"self": "http://zenodo.org/files/segments.csv"},
                    }
                ],
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handler_bad_file_link)) as client:
        adapter = ZenodoSourceAdapter(DatasetId.OPS_SAT_AD, client=client, sleep_fn=lambda _: None)
        with pytest.raises(DiscoveryError):
            adapter.discover()

    def handler_license_retry(request: httpx.Request) -> httpx.Response:
        nonlocal license_attempts
        url = str(request.url)
        if url == "https://zenodo.org/api/records/12528696":
            return httpx.Response(
                200,
                json={"metadata": {"title": "ESA", "license": None}, "files": []},
            )
        if url == "https://raw.githubusercontent.com/esa/anomaly-dataset/main/LICENSE":
            license_attempts += 1
            if license_attempts == 1:
                return httpx.Response(503)
            return httpx.Response(200, text="CC-BY-3.0-IGO\n")
        return httpx.Response(404)

    settings = IngestionSettings(max_retries=2, retry_backoff_base_seconds=0.01)
    with httpx.Client(transport=httpx.MockTransport(handler_license_retry)) as client:
        adapter = ZenodoSourceAdapter(
            DatasetId.ESA,
            settings=settings,
            client=client,
            sleep_fn=sleep_calls.append,
        )
        result = adapter.discover()

    assert license_attempts == 2
    assert len(sleep_calls) == 1
    assert any("Verified upstream LICENSE text" in note for note in result.notes)


def test_nasa_dual_failure_and_http_redirect_not_masked() -> None:
    def handler_both_fail(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://raw.githubusercontent.com/khundman/telemanom/master/labeled_anomalies.csv":
            return httpx.Response(200, headers={"Content-Length": "100"}, content=b"x")
        if url == "https://raw.githubusercontent.com/khundman/telemanom/master/LICENSE.txt":
            return httpx.Response(200, text="BSD")
        if url.startswith("https://www.kaggle.com/api/v1/datasets/view/"):
            return httpx.Response(500)
        if url == "https://www.kaggle.com/datasets/patrickfleith/nasa-anomaly-detection-dataset-smap-msl":
            return httpx.Response(404)
        return httpx.Response(404)

    settings = IngestionSettings(max_retries=0)
    with httpx.Client(transport=httpx.MockTransport(handler_both_fail)) as client:
        adapter = NasaTelemanomSourceAdapter(settings=settings, client=client, sleep_fn=lambda _: None)
        with pytest.raises(DiscoveryError):
            adapter.discover()

    def handler_kaggle_redirect_downgrade(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://raw.githubusercontent.com/khundman/telemanom/master/labeled_anomalies.csv":
            return httpx.Response(200, headers={"Content-Length": "100"}, content=b"x")
        if url == "https://raw.githubusercontent.com/khundman/telemanom/master/LICENSE.txt":
            return httpx.Response(200, text="BSD")
        if url.startswith("https://www.kaggle.com/api/v1/datasets/view/"):
            return httpx.Response(200, json={"title": "NASA", "licenseName": "Apache 2.0"})
        if url.startswith("https://www.kaggle.com/api/v1/datasets/list/"):
            return httpx.Response(200, json={"datasetFiles": []})
        if url.startswith("https://www.kaggle.com/api/v1/datasets/download/"):
            return httpx.Response(302, headers={"Location": "http://insecure.storage.example/nasa.zip"})
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler_kaggle_redirect_downgrade)) as client:
        adapter = NasaTelemanomSourceAdapter(settings=settings, client=client, sleep_fn=lambda _: None)
        with pytest.raises(DiscoveryError):
            adapter.discover()


def test_github_adapter_retry_and_error_wrapping() -> None:
    raw_attempts = 0
    html_attempts = 0
    sleep_calls: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal raw_attempts, html_attempts
        url = str(request.url)
        if url == "https://raw.githubusercontent.com/org/repo/main/ok.txt":
            raw_attempts += 1
            if raw_attempts == 1:
                raise httpx.ConnectError("transient network drop", request=request)
            return httpx.Response(200, text="hello-github")
        if url == "https://raw.githubusercontent.com/org/repo/main/ratelimit.txt":
            return httpx.Response(429, headers={"Retry-After": "0"})
        if url == "https://raw.githubusercontent.com/org/repo/main/servererr.txt":
            return httpx.Response(503)
        if url == "https://raw.githubusercontent.com/org/repo/main/toomany.txt":
            raise httpx.TooManyRedirects("loop", request=request)
        if url == "https://api.github.com/repos/org/repo":
            return httpx.Response(503)
        if url == "https://github.com/org/repo":
            html_attempts += 1
            if html_attempts == 1:
                return httpx.Response(502)
            return httpx.Response(
                200,
                text="<html><head><title>org/repo</title></head><body></body></html>",
            )
        if url == "https://github.com/org/broken":
            raise httpx.ReadTimeout("timed out", request=request)
        return httpx.Response(404)

    settings = IngestionSettings(max_retries=1, retry_backoff_base_seconds=0.01)
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        gh = GitHubSourceAdapter(settings=settings, client=client, sleep_fn=sleep_calls.append)

        assert gh.fetch_raw_text("org", "repo", "main", "ok.txt") == "hello-github"
        assert raw_attempts == 2

        with pytest.raises(RateLimitError):
            gh.fetch_raw_text("org", "repo", "main", "ratelimit.txt")

        with pytest.raises(DiscoveryError):
            gh.fetch_raw_text("org", "repo", "main", "servererr.txt")

        with pytest.raises(DiscoveryError):
            gh.fetch_raw_text("org", "repo", "main", "toomany.txt")

        meta = gh.fetch_repo_metadata("org", "repo", allow_unauthenticated_api=True)
        assert meta["source"] == "github_html_fallback"
        assert html_attempts == 2

        with pytest.raises(DiscoveryError):
            gh.scrape_repo_html("org", "broken")

    assert len(sleep_calls) >= 4

