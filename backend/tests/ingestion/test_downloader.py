from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from app.ingestion.config import IngestionSettings
from app.ingestion.downloader import StreamingDownloader
from app.ingestion.models import (
    ArtifactStatus,
    DatasetId,
    DownloadError,
    InsufficientDiskSpaceError,
    IntegrityVerificationError,
    RemoteArtifact,
    ResumeMismatchError,
)


def _md5_hex(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def test_streaming_download_atomic_promote_and_gitkeep_preserved(tmp_path: Path) -> None:
    payload = b"timestamp,value\n2026-01-01T00:00:00Z,1.25\n"
    dest_dir = tmp_path / "data" / "raw" / "ops_sat_ad"
    dest_dir.mkdir(parents=True, exist_ok=True)
    gitkeep = dest_dir / ".gitkeep"
    gitkeep.write_text("", encoding="utf-8")

    seen_accept_encoding: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_accept_encoding.append(request.headers.get("Accept-Encoding"))
        return httpx.Response(
            200,
            headers={"Content-Length": str(len(payload)), "ETag": '"etag-v1"'},
            content=payload,
        )

    settings = IngestionSettings(project_root=tmp_path, chunk_size_bytes=8)
    artifact = RemoteArtifact(
        dataset_id=DatasetId.OPS_SAT_AD,
        name="dataset.csv",
        download_url="https://zenodo.org/api/records/12588359/files/dataset.csv/content",
        expected_bytes=len(payload),
        checksum_type="md5",
        checksum_value=_md5_hex(payload),
    )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        downloader = StreamingDownloader(settings=settings, client=client, sleep_fn=lambda _: None)
        record = downloader.download_artifact(artifact, dest_dir=dest_dir)

    assert seen_accept_encoding == ["identity"]
    assert record.status == ArtifactStatus.VERIFIED
    assert record.verified is True
    assert record.actual_bytes == len(payload)
    assert (dest_dir / "dataset.csv").read_bytes() == payload
    assert not (dest_dir / "dataset.csv.part").exists()
    assert not (dest_dir / "dataset.csv.part.meta.json").exists()
    assert gitkeep.exists()


def test_resume_from_part_206_and_duplicate_skip(tmp_path: Path) -> None:
    full_payload = b"0123456789ABCDEF"
    dest_dir = tmp_path / "data" / "raw" / "ops_sat_ad"
    dest_dir.mkdir(parents=True, exist_ok=True)

    part_path = dest_dir / "segments.csv.part"
    part_path.write_bytes(full_payload[:6])
    meta_path = dest_dir / "segments.csv.part.meta.json"
    meta_path.write_text('{"etag": "\\"etag-seg\\""}', encoding="utf-8")

    request_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal request_count
        request_count += 1
        assert request.headers.get("Range") == "bytes=6-"
        return httpx.Response(
            206,
            headers={
                "Content-Range": f"bytes 6-{len(full_payload) - 1}/{len(full_payload)}",
                "ETag": '"etag-seg"',
            },
            content=full_payload[6:],
        )

    settings = IngestionSettings(project_root=tmp_path, chunk_size_bytes=4)
    artifact = RemoteArtifact(
        dataset_id=DatasetId.OPS_SAT_AD,
        name="segments.csv",
        download_url="https://zenodo.org/api/records/12588359/files/segments.csv/content",
        expected_bytes=len(full_payload),
        checksum_type="md5",
        checksum_value=_md5_hex(full_payload),
        etag='"etag-seg"',
    )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        downloader = StreamingDownloader(settings=settings, client=client, sleep_fn=lambda _: None)
        resumed_rec = downloader.download_artifact(artifact, dest_dir=dest_dir)
        # Second call should skip without hitting HTTP
        skipped_rec = downloader.download_artifact(artifact, dest_dir=dest_dir)

    assert request_count == 1
    assert resumed_rec.resumed is True
    assert resumed_rec.verified is True
    assert (dest_dir / "segments.csv").read_bytes() == full_payload
    assert skipped_rec.skipped_existing is True
    assert skipped_rec.verified is True


def test_etag_mismatch_restarts_from_zero(tmp_path: Path) -> None:
    new_payload = b"NEW_REMOTE_ARCHIVE_CONTENT"
    dest_dir = tmp_path / "data" / "raw" / "esa"
    dest_dir.mkdir(parents=True, exist_ok=True)
    (dest_dir / "ESA-Mission1.zip.part").write_bytes(b"OLD_PART")
    (dest_dir / "ESA-Mission1.zip.part.meta.json").write_text(
        '{"etag": "\\"old-etag\\""}', encoding="utf-8"
    )

    seen_ranges: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        rng = request.headers.get("Range")
        seen_ranges.append(rng)
        if rng is not None:
            return httpx.Response(
                206,
                headers={
                    "Content-Range": f"bytes 8-{len(new_payload) - 1}/{len(new_payload)}",
                    "ETag": '"new-etag"',
                },
                content=new_payload[8:],
            )
        return httpx.Response(200, headers={"ETag": '"new-etag"'}, content=new_payload)

    settings = IngestionSettings(project_root=tmp_path)
    artifact = RemoteArtifact(
        dataset_id=DatasetId.ESA,
        name="ESA-Mission1.zip",
        download_url="https://zenodo.org/api/records/12528696/files/ESA-Mission1.zip/content",
        expected_bytes=len(new_payload),
        checksum_type="md5",
        checksum_value=_md5_hex(new_payload),
    )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        downloader = StreamingDownloader(settings=settings, client=client, sleep_fn=lambda _: None)
        record = downloader.download_artifact(artifact, dest_dir=dest_dir)

    assert seen_ranges == ["bytes=8-", None]
    assert record.resumed is False
    assert (dest_dir / "ESA-Mission1.zip").read_bytes() == new_payload


def test_416_completed_part_promotes_and_invalid_416_raises(tmp_path: Path) -> None:
    payload = b"COMPLETE_PAYLOAD"
    dest_dir = tmp_path / "data" / "raw" / "ops_sat_ad"
    dest_dir.mkdir(parents=True, exist_ok=True)
    (dest_dir / "file.csv.part").write_bytes(payload)

    def handler_416_ok(request: httpx.Request) -> httpx.Response:
        return httpx.Response(416, headers={"Content-Range": f"bytes */{len(payload)}"})

    # Omit expected_bytes in artifact so it tests the 416 path directly
    artifact = RemoteArtifact(
        dataset_id=DatasetId.OPS_SAT_AD,
        name="file.csv",
        download_url="https://example.org/file.csv",
        expected_bytes=None,
        checksum_type="md5",
        checksum_value=_md5_hex(payload),
    )
    settings = IngestionSettings(project_root=tmp_path)
    with httpx.Client(transport=httpx.MockTransport(handler_416_ok)) as client:
        downloader = StreamingDownloader(settings=settings, client=client, sleep_fn=lambda _: None)
        record = downloader.download_artifact(artifact, dest_dir=dest_dir)

    assert record.resumed is True
    assert record.verified is True
    assert (dest_dir / "file.csv").read_bytes() == payload

    # Now test invalid 416 mismatch
    (dest_dir / "bad.csv.part").write_bytes(b"short")
    bad_art = RemoteArtifact(
        dataset_id=DatasetId.OPS_SAT_AD,
        name="bad.csv",
        download_url="https://example.org/bad.csv",
        expected_bytes=999,
    )

    def handler_416_bad(request: httpx.Request) -> httpx.Response:
        return httpx.Response(416, headers={"Content-Range": "bytes */999"})

    with httpx.Client(transport=httpx.MockTransport(handler_416_bad)) as client:
        downloader = StreamingDownloader(settings=settings, client=client, sleep_fn=lambda _: None)
        with pytest.raises(ResumeMismatchError):
            downloader.download_artifact(bad_art, dest_dir=dest_dir)


def test_retries_on_429_503_transport_and_signed_url_redaction(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    from app.ingestion.config import get_acquisition_logger

    payload = b"SMAP_MSL_ZIP_BYTES"
    dest_dir = tmp_path / "data" / "raw" / "nasa_smap_msl"
    gcs_attempt = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal gcs_attempt
        url = str(request.url)
        if "kaggle.com/api/v1/datasets/download" in url:
            return httpx.Response(
                302,
                headers={
                    "Location": "https://storage.googleapis.com/bucket/nasa.zip?X-Goog-Signature=SUPER_SECRET_SIG_999"
                },
            )
        gcs_attempt += 1
        if gcs_attempt == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        if gcs_attempt == 2:
            return httpx.Response(503)
        if gcs_attempt == 3:
            raise httpx.RemoteProtocolError("simulated stream drop", request=request)
        return httpx.Response(200, headers={"Content-Length": str(len(payload))}, content=payload)

    logger = get_acquisition_logger("astra.test.downloader")
    logger.propagate = True
    settings = IngestionSettings(project_root=tmp_path, max_retries=5, retry_backoff_base_seconds=0.01)
    artifact = RemoteArtifact(
        dataset_id=DatasetId.NASA_SMAP_MSL,
        name="nasa-anomaly-detection-dataset-smap-msl.zip",
        download_url="https://www.kaggle.com/api/v1/datasets/download/patrickfleith/nasa-anomaly-detection-dataset-smap-msl",
        expected_bytes=len(payload),
        checksum_type="md5",
        checksum_value=_md5_hex(payload),
    )

    with caplog.at_level(logging.INFO):
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            downloader = StreamingDownloader(
                settings=settings,
                client=client,
                logger=logger,
                sleep_fn=lambda _: None,
            )
            record = downloader.download_artifact(artifact, dest_dir=dest_dir)

    assert gcs_attempt == 4
    assert record.verified is True
    assert "SUPER_SECRET_SIG_999" not in caplog.text
    assert "SUPER_SECRET_SIG_999" not in record.download_url
    assert "<redacted>" in caplog.text


def test_insufficient_disk_space_aborts_before_http(tmp_path: Path) -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, content=b"abc")

    def tiny_disk(_: Path) -> SimpleNamespace:
        return SimpleNamespace(total=1000, used=900, free=100)

    settings = IngestionSettings(project_root=tmp_path, disk_space_margin=1.15)
    artifact = RemoteArtifact(
        dataset_id=DatasetId.ESA,
        name="ESA-Mission1.zip",
        download_url="https://example.org/ESA-Mission1.zip",
        expected_bytes=100,
    )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        downloader = StreamingDownloader(settings=settings, client=client, disk_usage_fn=tiny_disk)
        with pytest.raises(InsufficientDiskSpaceError):
            downloader.download_artifact(artifact, dest_dir=tmp_path / "data" / "raw" / "esa")

    assert called is False


def test_post_download_checksum_failure_keeps_part_not_promoted(tmp_path: Path) -> None:
    dest_dir = tmp_path / "data" / "raw" / "ops_sat_ad"
    payload = b"corrupt-content"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=payload)

    settings = IngestionSettings(project_root=tmp_path)
    artifact = RemoteArtifact(
        dataset_id=DatasetId.OPS_SAT_AD,
        name="dataset.csv",
        download_url="https://example.org/dataset.csv",
        expected_bytes=len(payload),
        checksum_type="md5",
        checksum_value="00000000000000000000000000000000",
    )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        downloader = StreamingDownloader(settings=settings, client=client)
        with pytest.raises(IntegrityVerificationError):
            downloader.download_artifact(artifact, dest_dir=dest_dir)

    assert not (dest_dir / "dataset.csv").exists()
    assert (dest_dir / "dataset.csv.part").exists()


def test_downloader_rejects_http_url_and_302_http_redirect_downgrade(tmp_path: Path) -> None:
    dest_dir = tmp_path / "data" / "raw" / "ops_sat_ad"
    seen_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        if str(request.url) == "https://zenodo.org/api/records/12588359/files/dataset.csv/content":
            return httpx.Response(
                302,
                headers={"Location": "http://insecure.mirror.example/dataset.csv"},
            )
        return httpx.Response(200, content=b"evil-http-payload")

    settings = IngestionSettings(project_root=tmp_path)

    # Internally constructed client should have HTTPS request hook attached
    with StreamingDownloader(settings=settings) as internal_dl:
        assert len(internal_dl.client.event_hooks["request"]) >= 1

    # 1) Direct http:// URL rejected before HTTP request and without creating files
    http_artifact = RemoteArtifact(
        dataset_id=DatasetId.OPS_SAT_AD,
        name="plain.csv",
        download_url="http://zenodo.org/plain.csv",
        expected_bytes=17,
    )
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        downloader = StreamingDownloader(settings=settings, client=client, sleep_fn=lambda _: None)
        with pytest.raises(DownloadError):
            downloader.download_artifact(http_artifact, dest_dir=dest_dir)
    assert seen_urls == []
    assert not (dest_dir / "plain.csv").exists()
    assert not (dest_dir / "plain.csv.part").exists()

    # 2) https:// -> 302 -> http:// rejected immediately before downloading payload bytes
    redirect_artifact = RemoteArtifact(
        dataset_id=DatasetId.OPS_SAT_AD,
        name="dataset.csv",
        download_url="https://zenodo.org/api/records/12588359/files/dataset.csv/content",
        expected_bytes=17,
    )
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        downloader = StreamingDownloader(settings=settings, client=client, sleep_fn=lambda _: None)
        with pytest.raises(DownloadError):
            downloader.download_artifact(redirect_artifact, dest_dir=dest_dir)

    assert seen_urls == ["https://zenodo.org/api/records/12588359/files/dataset.csv/content"]
    assert not (dest_dir / "dataset.csv").exists()
    assert not (dest_dir / "dataset.csv.part").exists()
    assert not (dest_dir / "dataset.csv.part.meta.json").exists()


def test_custom_logger_still_suppresses_httpx_info_logging(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    payload = b"ok"
    dest_dir = tmp_path / "data" / "raw" / "nasa_smap_msl"

    def handler(request: httpx.Request) -> httpx.Response:
        if "kaggle.com" in str(request.url):
            return httpx.Response(
                302,
                headers={"Location": "https://storage.googleapis.com/bucket/nasa.zip?X-Goog-Signature=LEAK_TEST"},
            )
        return httpx.Response(200, headers={"Content-Length": str(len(payload))}, content=payload)

    httpx_logger = logging.getLogger("httpx")
    prev_level = httpx_logger.level
    httpx_logger.setLevel(logging.INFO)
    custom_logger = logging.getLogger("astra.custom.test")

    try:
        with caplog.at_level(logging.INFO):
            with httpx.Client(transport=httpx.MockTransport(handler)) as client:
                downloader = StreamingDownloader(
                    settings=IngestionSettings(project_root=tmp_path),
                    client=client,
                    logger=custom_logger,
                )
                assert logging.getLogger("httpx").level >= logging.WARNING
                art = RemoteArtifact(
                    dataset_id=DatasetId.NASA_SMAP_MSL,
                    name="nasa.zip",
                    download_url="https://www.kaggle.com/api/v1/datasets/download/a/b",
                    expected_bytes=len(payload),
                )
                downloader.download_artifact(art, dest_dir=dest_dir)
        assert "LEAK_TEST" not in caplog.text
    finally:
        httpx_logger.setLevel(prev_level)


def test_midstream_transport_error_resumes_via_range(tmp_path: Path) -> None:
    full_payload = b"HEADER_PART|TAIL_PART_COMPLETE"
    split_at = 12
    dest_dir = tmp_path / "data" / "raw" / "ops_sat_ad"
    seen_ranges: list[str | None] = []

    class _DroppingStream(httpx.SyncByteStream):
        def __init__(self, req: httpx.Request) -> None:
            self._req = req

        def __iter__(self):
            yield full_payload[:split_at]
            raise httpx.ReadError("simulated mid-stream socket reset", request=self._req)

    def handler(request: httpx.Request) -> httpx.Response:
        rng = request.headers.get("Range")
        seen_ranges.append(rng)
        if rng is None:
            return httpx.Response(
                200,
                headers={"Content-Length": str(len(full_payload)), "ETag": '"etag-stream"'},
                stream=_DroppingStream(request),
            )
        assert rng == f"bytes={split_at}-"
        return httpx.Response(
            206,
            headers={
                "Content-Range": f"bytes {split_at}-{len(full_payload) - 1}/{len(full_payload)}",
                "ETag": '"etag-stream"',
            },
            content=full_payload[split_at:],
        )

    settings = IngestionSettings(project_root=tmp_path, chunk_size_bytes=4, max_retries=2)
    artifact = RemoteArtifact(
        dataset_id=DatasetId.OPS_SAT_AD,
        name="segments.csv",
        download_url="https://zenodo.org/api/records/12588359/files/segments.csv/content",
        expected_bytes=len(full_payload),
        checksum_type="md5",
        checksum_value=_md5_hex(full_payload),
    )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        downloader = StreamingDownloader(settings=settings, client=client, sleep_fn=lambda _: None)
        record = downloader.download_artifact(artifact, dest_dir=dest_dir)

    assert seen_ranges == [None, f"bytes={split_at}-"]
    assert record.resumed is True
    assert record.verified is True
    assert (dest_dir / "segments.csv").read_bytes() == full_payload


def test_200_ignoring_range_clears_stale_etag(tmp_path: Path) -> None:
    new_payload = b"FRESH_200_PAYLOAD_DATA"
    dest_dir = tmp_path / "data" / "raw" / "ops_sat_ad"
    dest_dir.mkdir(parents=True, exist_ok=True)
    (dest_dir / "dataset.csv.part").write_bytes(b"STALE_PART")
    (dest_dir / "dataset.csv.part.meta.json").write_text('{"etag": "\\"stale-etag\\""}', encoding="utf-8")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("Range") == "bytes=10-"
        # Server ignores Range and omits ETag
        return httpx.Response(200, headers={"Content-Length": str(len(new_payload))}, content=new_payload)

    settings = IngestionSettings(project_root=tmp_path)
    artifact = RemoteArtifact(
        dataset_id=DatasetId.OPS_SAT_AD,
        name="dataset.csv",
        download_url="https://zenodo.org/api/records/12588359/files/dataset.csv/content",
        expected_bytes=len(new_payload),
        checksum_type="md5",
        checksum_value=_md5_hex(new_payload),
        etag=None,
    )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        downloader = StreamingDownloader(settings=settings, client=client, sleep_fn=lambda _: None)
        record = downloader.download_artifact(artifact, dest_dir=dest_dir)

    assert record.resumed is False
    assert record.etag is None
    assert (dest_dir / "dataset.csv").read_bytes() == new_payload


def test_preexisting_complete_part_valid_promotion_and_corrupt_recovery(tmp_path: Path) -> None:
    payload = b"EXACT_COMPLETE_BYTES"
    dest_dir = tmp_path / "data" / "raw" / "ops_sat_ad"
    dest_dir.mkdir(parents=True, exist_ok=True)

    # 1) Valid pre-existing complete .part promotes with zero HTTP calls
    (dest_dir / "valid.csv.part").write_bytes(payload)
    http_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal http_calls
        http_calls += 1
        return httpx.Response(200, headers={"Content-Length": str(len(payload))}, content=payload)

    settings = IngestionSettings(project_root=tmp_path)
    valid_art = RemoteArtifact(
        dataset_id=DatasetId.OPS_SAT_AD,
        name="valid.csv",
        download_url="https://example.org/valid.csv",
        expected_bytes=len(payload),
        checksum_type="md5",
        checksum_value=_md5_hex(payload),
    )
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        downloader = StreamingDownloader(settings=settings, client=client, sleep_fn=lambda _: None)
        promoted = downloader.download_artifact(valid_art, dest_dir=dest_dir)

    assert http_calls == 0
    assert promoted.resumed is True
    assert promoted.verified is True
    assert (dest_dir / "valid.csv").read_bytes() == payload

    # 2) Corrupt pre-existing complete .part (same length, bad checksum) restarts and re-downloads
    corrupt_same_len = b"X" * len(payload)
    (dest_dir / "corrupt.csv.part").write_bytes(corrupt_same_len)
    corrupt_art = RemoteArtifact(
        dataset_id=DatasetId.OPS_SAT_AD,
        name="corrupt.csv",
        download_url="https://example.org/corrupt.csv",
        expected_bytes=len(payload),
        checksum_type="md5",
        checksum_value=_md5_hex(payload),
    )
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        downloader = StreamingDownloader(settings=settings, client=client, sleep_fn=lambda _: None)
        recovered = downloader.download_artifact(corrupt_art, dest_dir=dest_dir)

    assert http_calls == 1
    assert recovered.resumed is False
    assert recovered.verified is True
    assert (dest_dir / "corrupt.csv").read_bytes() == payload

