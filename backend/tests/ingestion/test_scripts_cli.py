from __future__ import annotations

import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import httpx
import pytest

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SCRIPTS_DIR = _REPO_ROOT / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

import discover_datasets  # noqa: E402
import download_dataset  # noqa: E402
import generate_inventory  # noqa: E402
import verify_datasets  # noqa: E402
from app.ingestion.config import IngestionSettings  # noqa: E402
from app.ingestion.manifest import ManifestManager  # noqa: E402
from app.ingestion.models import ArtifactStatus, DatasetId  # noqa: E402


def _make_mock_zip_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("data/train/P-1.npy", b"train-data")
        zf.writestr("data/test/P-1.npy", b"test-data")
    return buf.getvalue()


def _build_mock_transport() -> tuple[httpx.MockTransport, dict[str, bytes]]:
    seg_bytes = b"segment,timestamp,value\n1,0,0.5\n"
    ds_bytes = b"timestamp,c1\n0,1.0\n"
    labels_bytes = b"chan_id,spacecraft\nP-2,SMAP\nP-2,MSL\n"
    nasa_zip_bytes = _make_mock_zip_bytes()

    payloads = {
        "segments.csv": seg_bytes,
        "dataset.csv": ds_bytes,
        "labeled_anomalies.csv": labels_bytes,
        "nasa.zip": nasa_zip_bytes,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://zenodo.org/api/records/12528696":
            return httpx.Response(
                200,
                json={
                    "metadata": {"title": "ESA Anomaly Dataset", "license": None},
                    "files": [
                        {
                            "key": "ESA-Mission1.zip",
                            "size": 3776246054,
                            "checksum": "md5:80750189d171f5f398fb3d96c49df12b",
                            "links": {
                                "self": "https://zenodo.org/api/records/12528696/files/ESA-Mission1.zip/content"
                            },
                        }
                    ],
                },
            )
        if url == "https://raw.githubusercontent.com/esa/anomaly-dataset/main/LICENSE":
            return httpx.Response(200, text="CC-BY-3.0-IGO")
        if url == "https://zenodo.org/api/records/12588359":
            return httpx.Response(
                200,
                json={
                    "metadata": {"title": "OPS-SAT-AD", "license": {"id": "cc-by-4.0"}},
                    "files": [
                        {
                            "key": "segments.csv",
                            "size": len(seg_bytes),
                            "checksum": f"md5:{hashlib.md5(seg_bytes).hexdigest()}",
                            "links": {
                                "self": "https://zenodo.org/api/records/12588359/files/segments.csv/content"
                            },
                        },
                        {
                            "key": "dataset.csv",
                            "size": len(ds_bytes),
                            "checksum": f"md5:{hashlib.md5(ds_bytes).hexdigest()}",
                            "links": {
                                "self": "https://zenodo.org/api/records/12588359/files/dataset.csv/content"
                            },
                        },
                    ],
                },
            )
        if url == "https://zenodo.org/api/records/12588359/files/segments.csv/content":
            return httpx.Response(200, headers={"Content-Length": str(len(seg_bytes))}, content=seg_bytes)
        if url == "https://zenodo.org/api/records/12588359/files/dataset.csv/content":
            return httpx.Response(200, headers={"Content-Length": str(len(ds_bytes))}, content=ds_bytes)
        if url == "https://raw.githubusercontent.com/khundman/telemanom/master/labeled_anomalies.csv":
            if request.method == "HEAD":
                return httpx.Response(200, headers={"Content-Length": str(len(labels_bytes))})
            return httpx.Response(200, headers={"Content-Length": str(len(labels_bytes))}, content=labels_bytes)
        if url == "https://raw.githubusercontent.com/khundman/telemanom/master/LICENSE.txt":
            return httpx.Response(200, text="Caltech/JPL BSD")
        if url == "https://www.kaggle.com/api/v1/datasets/view/patrickfleith/nasa-anomaly-detection-dataset-smap-msl":
            return httpx.Response(
                200,
                json={"title": "NASA SMAP/MSL", "licenseName": "Apache 2.0", "totalBytes": 272154634},
            )
        if url.startswith("https://www.kaggle.com/api/v1/datasets/list/"):
            return httpx.Response(200, json={"datasetFiles": [{"name": "P-1.npy", "totalBytes": 10}]})
        if url == "https://www.kaggle.com/api/v1/datasets/download/patrickfleith/nasa-anomaly-detection-dataset-smap-msl":
            if request.method == "HEAD":
                return httpx.Response(404)
            return httpx.Response(
                302,
                headers={"Location": "https://storage.googleapis.com/mock/nasa.zip?X-Goog-Signature=SECRET"},
            )
        if url.startswith("https://storage.googleapis.com/mock/nasa.zip"):
            if request.headers.get("Range") == "bytes=0-0":
                return httpx.Response(
                    206,
                    headers={"Content-Range": f"bytes 0-0/{len(nasa_zip_bytes)}"},
                    content=nasa_zip_bytes[:1],
                )
            return httpx.Response(
                200,
                headers={"Content-Length": str(len(nasa_zip_bytes))},
                content=nasa_zip_bytes,
            )
        return httpx.Response(404)

    return httpx.MockTransport(handler), payloads


def test_cli_discover_download_verify_and_inventory(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for ds in DatasetId:
        d = tmp_path / "data" / "raw" / ds.value
        d.mkdir(parents=True, exist_ok=True)
        (d / ".gitkeep").write_text("", encoding="utf-8")

    settings = IngestionSettings(project_root=tmp_path)
    transport, _ = _build_mock_transport()

    with httpx.Client(transport=transport) as client:
        # 1. Discover all in JSON
        rc = discover_datasets.main(["--dataset", "all", "--json"], settings=settings, client=client)
        assert rc == 0
        captured = capsys.readouterr()
        discovered = json.loads(captured.out)
        assert {item["dataset_id"] for item in discovered} == {"esa", "ops_sat_ad", "nasa_smap_msl"}

        # 2. ESA large download guard (>1 GiB) without --confirm-large
        rc_guard = download_dataset.main(["--dataset", "esa"], settings=settings, client=client)
        assert rc_guard == 2
        capsys.readouterr()

        # 3. ESA --dry-run bypasses large download guard and downloads nothing
        rc_dry = download_dataset.main(["--dataset", "esa", "--dry-run"], settings=settings, client=client)
        assert rc_dry == 0
        capsys.readouterr()
        assert not (tmp_path / "data" / "raw" / "esa" / "ESA-Mission1.zip").exists()

        # 4. Download OPS-SAT-AD
        rc_ops = download_dataset.main(["--dataset", "ops_sat_ad"], settings=settings, client=client)
        assert rc_ops == 0
        capsys.readouterr()
        assert (tmp_path / "data" / "raw" / "ops_sat_ad" / "segments.csv").is_file()
        assert (tmp_path / "data" / "raw" / "ops_sat_ad" / "dataset.csv").is_file()

        # 5. Download & safely extract NASA SMAP/MSL
        rc_nasa = download_dataset.main(
            ["--dataset", "nasa_smap_msl", "--extract-nasa"],
            settings=settings,
            client=client,
        )
        assert rc_nasa == 0
        capsys.readouterr()
        assert (tmp_path / "data" / "raw" / "nasa_smap_msl" / "labeled_anomalies.csv").is_file()
        assert (
            tmp_path / "data" / "raw" / "nasa_smap_msl" / "extracted" / "data" / "train" / "P-1.npy"
        ).is_file()

    # 6. Verify OPS-SAT-AD strictly (passes) vs all strictly (ESA not downloaded -> 1)
    assert verify_datasets.main(["--dataset", "ops_sat_ad", "--strict"], settings=settings) == 0
    capsys.readouterr()
    assert verify_datasets.main(["--dataset", "all", "--strict"], settings=settings) == 1
    capsys.readouterr()

    # 7. Generate inventory outputs
    rc_inv = generate_inventory.main(["--verify"], settings=settings)
    assert rc_inv == 0
    capsys.readouterr()
    assert (tmp_path / "data" / "dataset_manifest.json").is_file()
    assert (tmp_path / "data" / "DATASET_MANIFEST.md").is_file()


def test_cli_subset_esa_download_reports_partial_and_strict_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for ds in DatasetId:
        d = tmp_path / "data" / "raw" / ds.value
        d.mkdir(parents=True, exist_ok=True)
        (d / ".gitkeep").write_text("", encoding="utf-8")

    def _zip_payload(name: str) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr(f"{name}.csv", b"t,v\n1,2\n")
        return buf.getvalue()

    zip1 = _zip_payload("m1")
    zip2 = _zip_payload("m2")
    zip3 = _zip_payload("m3")

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://zenodo.org/api/records/12528696":
            return httpx.Response(
                200,
                json={
                    "metadata": {"title": "ESA Anomaly Dataset", "license": None},
                    "files": [
                        {
                            "key": "ESA-Mission1.zip",
                            "size": len(zip1),
                            "checksum": f"md5:{hashlib.md5(zip1).hexdigest()}",
                            "links": {
                                "self": "https://zenodo.org/api/records/12528696/files/ESA-Mission1.zip/content"
                            },
                        },
                        {
                            "key": "ESA-Mission2.zip",
                            "size": len(zip2),
                            "checksum": f"md5:{hashlib.md5(zip2).hexdigest()}",
                            "links": {
                                "self": "https://zenodo.org/api/records/12528696/files/ESA-Mission2.zip/content"
                            },
                        },
                        {
                            "key": "ESA-Mission3.zip",
                            "size": len(zip3),
                            "checksum": f"md5:{hashlib.md5(zip3).hexdigest()}",
                            "links": {
                                "self": "https://zenodo.org/api/records/12528696/files/ESA-Mission3.zip/content"
                            },
                        },
                    ],
                },
            )
        if url == "https://raw.githubusercontent.com/esa/anomaly-dataset/main/LICENSE":
            return httpx.Response(200, text="CC-BY-3.0-IGO")
        if url.endswith("/ESA-Mission1.zip/content"):
            return httpx.Response(200, headers={"Content-Length": str(len(zip1))}, content=zip1)
        return httpx.Response(404)

    settings = IngestionSettings(project_root=tmp_path)

    # Empty --files must be rejected by argparse (nargs="+")
    with pytest.raises(SystemExit) as exc_info:
        download_dataset.main(["--dataset", "esa", "--files"], settings=settings)
    assert exc_info.value.code == 2
    capsys.readouterr()

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        rc = download_dataset.main(
            ["--dataset", "esa", "--files", "ESA-Mission1.zip"],
            settings=settings,
            client=client,
        )
    assert rc == 0
    capsys.readouterr()

    # Strict verify must return 1 (PARTIAL, not VERIFIED) because Mission2 & Mission3 are REMOTE_ONLY
    rc_verify = verify_datasets.main(["--dataset", "esa", "--strict", "--json"], settings=settings)
    assert rc_verify == 1
    report = json.loads(capsys.readouterr().out)
    esa_report = report["datasets"]["esa"]
    assert esa_report["status"] == "partial"
    assert esa_report["missing_expected_artifacts"] == ["ESA-Mission2.zip", "ESA-Mission3.zip"]


def test_cli_extracted_nasa_duplicate_basename_passes_strict_verify(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for ds in DatasetId:
        d = tmp_path / "data" / "raw" / ds.value
        d.mkdir(parents=True, exist_ok=True)
        (d / ".gitkeep").write_text("", encoding="utf-8")

    top_labels = b"chan_id,spacecraft\nP-2,SMAP\nP-2,MSL\n"
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("data/train/P-1.npy", b"train-data")
        zf.writestr("data/labeled_anomalies.csv", b"chan_id,spacecraft\nDIFF,BYTES_INSIDE_ZIP_ARCHIVE\n")
    nasa_zip_bytes = zip_buf.getvalue()

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://raw.githubusercontent.com/khundman/telemanom/master/labeled_anomalies.csv":
            return httpx.Response(200, headers={"Content-Length": str(len(top_labels))}, content=top_labels)
        if url == "https://raw.githubusercontent.com/khundman/telemanom/master/LICENSE.txt":
            return httpx.Response(200, text="BSD")
        if url.startswith("https://www.kaggle.com/api/v1/datasets/view/"):
            return httpx.Response(200, json={"title": "NASA SMAP/MSL", "licenseName": "Apache 2.0"})
        if url.startswith("https://www.kaggle.com/api/v1/datasets/list/"):
            return httpx.Response(200, json={"datasetFiles": []})
        if url.startswith("https://www.kaggle.com/api/v1/datasets/download/"):
            if request.method == "HEAD":
                return httpx.Response(404)
            return httpx.Response(
                302,
                headers={"Location": "https://storage.googleapis.com/mock/nasa.zip"},
            )
        if url == "https://storage.googleapis.com/mock/nasa.zip":
            if request.headers.get("Range") == "bytes=0-0":
                return httpx.Response(
                    206,
                    headers={"Content-Range": f"bytes 0-0/{len(nasa_zip_bytes)}"},
                    content=nasa_zip_bytes[:1],
                )
            return httpx.Response(200, headers={"Content-Length": str(len(nasa_zip_bytes))}, content=nasa_zip_bytes)
        return httpx.Response(404)

    settings = IngestionSettings(project_root=tmp_path)
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        rc = download_dataset.main(
            ["--dataset", "nasa_smap_msl", "--extract-nasa"],
            settings=settings,
            client=client,
        )
    assert rc == 0
    capsys.readouterr()

    assert (tmp_path / "data" / "raw" / "nasa_smap_msl" / "extracted" / "data" / "labeled_anomalies.csv").is_file()
    rc_verify = verify_datasets.main(["--dataset", "nasa_smap_msl", "--strict", "--json"], settings=settings)
    assert rc_verify == 0
    report = json.loads(capsys.readouterr().out)
    assert report["datasets"]["nasa_smap_msl"]["status"] == "verified"


def test_cli_partial_batch_failure_persists_completed_artifact_and_corrupted_fails_without_strict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for ds in DatasetId:
        d = tmp_path / "data" / "raw" / ds.value
        d.mkdir(parents=True, exist_ok=True)
        (d / ".gitkeep").write_text("", encoding="utf-8")

    seg_bytes = b"segment,timestamp,value\n1,0,0.5\n"
    ds_bytes = b"timestamp,c1\n0,1.0\n"

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://zenodo.org/api/records/12588359":
            return httpx.Response(
                200,
                json={
                    "metadata": {"title": "OPS-SAT-AD", "license": {"id": "cc-by-4.0"}},
                    "files": [
                        {
                            "key": "segments.csv",
                            "size": len(seg_bytes),
                            "checksum": f"md5:{hashlib.md5(seg_bytes).hexdigest()}",
                            "links": {
                                "self": "https://zenodo.org/api/records/12588359/files/segments.csv/content"
                            },
                        },
                        {
                            "key": "dataset.csv",
                            "size": len(ds_bytes),
                            "checksum": f"md5:{hashlib.md5(ds_bytes).hexdigest()}",
                            "links": {
                                "self": "https://zenodo.org/api/records/12588359/files/dataset.csv/content"
                            },
                        },
                    ],
                },
            )
        if url.endswith("/segments.csv/content"):
            return httpx.Response(200, headers={"Content-Length": str(len(seg_bytes))}, content=seg_bytes)
        if url.endswith("/dataset.csv/content"):
            return httpx.Response(404)
        return httpx.Response(404)

    settings = IngestionSettings(project_root=tmp_path)
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        rc = download_dataset.main(["--dataset", "ops_sat_ad"], settings=settings, client=client)
    assert rc == 1
    capsys.readouterr()

    mgr = ManifestManager(settings)
    manifest = mgr.load()
    ops_entry = manifest.datasets[DatasetId.OPS_SAT_AD]
    assert ops_entry.status == ArtifactStatus.PARTIAL
    by_name = {a.name: a for a in ops_entry.artifacts}
    assert by_name["segments.csv"].status == ArtifactStatus.VERIFIED
    assert by_name["segments.csv"].verified is True
    assert by_name["dataset.csv"].status == ArtifactStatus.REMOTE_ONLY

    # Tamper segments.csv on disk -> verify_datasets WITHOUT --strict must return 1
    (tmp_path / "data" / "raw" / "ops_sat_ad" / "segments.csv").write_bytes(b"TAMPERED")
    rc_corrupt = verify_datasets.main(["--dataset", "ops_sat_ad"], settings=settings)
    assert rc_corrupt == 1
    capsys.readouterr()

