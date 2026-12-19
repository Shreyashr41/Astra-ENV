from __future__ import annotations

import hashlib
import stat
import zipfile
from pathlib import Path

import pytest

from app.ingestion.config import IngestionSettings
from app.ingestion.integrity import (
    compute_file_hashes,
    inspect_zip_archive,
    safe_extract_zip,
    validate_archive_member_path,
    verify_file_integrity,
)
from app.ingestion.inventory import DatasetInventoryService
from app.ingestion.manifest import ManifestManager
from app.ingestion.models import (
    ArtifactStatus,
    DatasetDiscoveryResult,
    DatasetId,
    DownloadedArtifactRecord,
    IntegrityVerificationError,
    RemoteArtifact,
    UnsafeArchivePathError,
)


def test_streaming_hashes_and_verify_integrity(tmp_path: Path) -> None:
    target = tmp_path / "sample.bin"
    payload = b"ASTRA-TELEMETRY-PAYLOAD" * 100
    target.write_bytes(payload)

    sha256_hex, md5_hex, size_b = compute_file_hashes(target, chunk_size=64)
    assert size_b == len(payload)
    assert sha256_hex == hashlib.sha256(payload).hexdigest()
    assert md5_hex == hashlib.md5(payload).hexdigest()

    res = verify_file_integrity(
        target,
        expected_bytes=len(payload),
        checksum_type="md5",
        checksum_value=f"md5:{md5_hex.upper()}",
    )
    assert res["verified"] is True

    with pytest.raises(IntegrityVerificationError):
        verify_file_integrity(target, expected_bytes=len(payload) + 1)

    with pytest.raises(IntegrityVerificationError):
        verify_file_integrity(target, checksum_type="sha256", checksum_value="deadbeef")


def test_zip_inspection_corruption_and_zip_slip_rejection(tmp_path: Path) -> None:
    valid_zip = tmp_path / "valid.zip"
    with zipfile.ZipFile(valid_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("data/train/P-1.npy", b"numpy-payload-1")
        zf.writestr("data/test/P-2.npy", b"numpy-payload-2")

    valid_res = inspect_zip_archive(valid_zip, run_testzip=True)
    assert valid_res.is_valid_zip is True
    assert valid_res.member_count == 2
    assert valid_res.corrupt_member is None
    assert valid_res.unsafe_members == []

    extract_dir = tmp_path / "out"
    extracted = safe_extract_zip(valid_zip, extract_dir)
    assert len(extracted) == 2
    assert (extract_dir / "data" / "train" / "P-1.npy").read_bytes() == b"numpy-payload-1"

    # Zip-Slip traversal check
    with pytest.raises(UnsafeArchivePathError):
        validate_archive_member_path("../outside.txt", extract_dir)
    with pytest.raises(UnsafeArchivePathError):
        validate_archive_member_path("/etc/passwd", extract_dir)
    with pytest.raises(UnsafeArchivePathError):
        validate_archive_member_path(r"C:\Windows\System32\evil.dll", extract_dir)

    evil_zip = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../../escape.txt", b"boom")

    evil_info = inspect_zip_archive(evil_zip, dest_dir=extract_dir, run_testzip=True)
    assert evil_info.is_valid_zip is False
    assert "../../escape.txt" in evil_info.unsafe_members

    with pytest.raises(UnsafeArchivePathError):
        safe_extract_zip(evil_zip, extract_dir)

    # Symlink rejection check
    sym_zip = tmp_path / "symlink.zip"
    with zipfile.ZipFile(sym_zip, "w") as zf:
        zinfo = zipfile.ZipInfo("link.txt")
        zinfo.create_system = 3
        zinfo.external_attr = (stat.S_IFLNK | 0o777) << 16
        zf.writestr(zinfo, "/etc/hosts")

    with pytest.raises(UnsafeArchivePathError):
        safe_extract_zip(sym_zip, extract_dir)

    # Corrupt CRC check via byte tampering inside compressed stream
    corrupt_zip = tmp_path / "corrupt.zip"
    raw_bytes = bytearray(valid_zip.read_bytes())
    # Corrupt payload bytes near offset 40 (inside first local file compressed data)
    raw_bytes[42] ^= 0xFF
    corrupt_zip.write_bytes(bytes(raw_bytes))
    corrupt_res = inspect_zip_archive(corrupt_zip, run_testzip=True)
    assert corrupt_res.is_valid_zip is False


def test_manifest_roundtrip_and_inventory_with_duplicate_p2(tmp_path: Path) -> None:
    for ds in DatasetId:
        d = tmp_path / "data" / "raw" / ds.value
        d.mkdir(parents=True, exist_ok=True)
        (d / ".gitkeep").write_text("", encoding="utf-8")

    # Create NASA labeled_anomalies.csv with duplicate P-2 row and a .part file in ESA
    nasa_dir = tmp_path / "data" / "raw" / "nasa_smap_msl"
    csv_path = nasa_dir / "labeled_anomalies.csv"
    csv_content = (
        "chan_id,spacecraft,anomaly_sequences,class,num_values\n"
        "P-1,SMAP,\"[[10, 20]]\",[point],1000\n"
        "P-2,SMAP,\"[[30, 40]]\",[contextual],2000\n"
        "P-2,MSL,\"[[50, 60]]\",[point],3000\n"
    )
    csv_path.write_text(csv_content, encoding="utf-8")
    csv_bytes = csv_path.read_bytes()

    esa_dir = tmp_path / "data" / "raw" / "esa"
    (esa_dir / "ESA-Mission1.zip.part").write_bytes(b"partial-bytes")
    (esa_dir / "ESA-Mission1.zip.part.meta.json").write_text("{}", encoding="utf-8")

    settings = IngestionSettings(project_root=tmp_path)
    mgr = ManifestManager(settings)
    manifest = mgr.load()

    discovery = DatasetDiscoveryResult(
        dataset_id=DatasetId.NASA_SMAP_MSL,
        title="NASA SMAP/MSL",
        source_url="https://example.org/nasa",
        license="Apache-2.0",
        total_expected_bytes=len(csv_bytes),
        artifacts=[
            RemoteArtifact(
                dataset_id=DatasetId.NASA_SMAP_MSL,
                name="labeled_anomalies.csv",
                download_url="https://raw.githubusercontent.com/khundman/telemanom/master/labeled_anomalies.csv",
                expected_bytes=len(csv_bytes),
            )
        ],
    )
    mgr.update_from_discovery(manifest, discovery)
    mgr.update_from_downloads(
        manifest,
        DatasetId.NASA_SMAP_MSL,
        [
            DownloadedArtifactRecord(
                dataset_id=DatasetId.NASA_SMAP_MSL,
                name="labeled_anomalies.csv",
                local_path="data/raw/nasa_smap_msl/labeled_anomalies.csv",
                download_url="https://raw.githubusercontent.com/khundman/telemanom/master/labeled_anomalies.csv",
                expected_bytes=len(csv_bytes),
                actual_bytes=len(csv_bytes),
                sha256=hashlib.sha256(csv_bytes).hexdigest(),
                md5=hashlib.md5(csv_bytes).hexdigest(),
                status=ArtifactStatus.VERIFIED,
                verified=True,
            )
        ],
    )
    json_path, md_path = mgr.save(manifest)
    assert json_path.is_file()
    assert md_path.is_file()

    reloaded = mgr.load()
    assert reloaded.datasets[DatasetId.NASA_SMAP_MSL].status == ArtifactStatus.VERIFIED

    inv = DatasetInventoryService(settings=settings, manifest_manager=mgr)
    report = inv.scan_all(verify_integrity=True)

    esa_inv = report.datasets[DatasetId.ESA]
    assert esa_inv.partial_count == 1
    assert esa_inv.status == ArtifactStatus.PARTIAL
    assert esa_inv.files[0].has_part_meta is True

    ops_inv = report.datasets[DatasetId.OPS_SAT_AD]
    assert ops_inv.status == ArtifactStatus.NOT_DOWNLOADED
    assert ops_inv.file_count == 0  # .gitkeep ignored

    nasa_inv = report.datasets[DatasetId.NASA_SMAP_MSL]
    assert nasa_inv.status == ArtifactStatus.VERIFIED
    assert nasa_inv.files[0].csv_headers == [
        "chan_id",
        "spacecraft",
        "anomaly_sequences",
        "class",
        "num_values",
    ]
    # Duplicate P-2 rows preserved (3 rows, not collapsed to 2)
    assert nasa_inv.files[0].csv_row_count == 3


def test_inventory_remote_only_not_downloaded_vs_partial_and_extracted_no_collision(tmp_path: Path) -> None:
    for ds in DatasetId:
        d = tmp_path / "data" / "raw" / ds.value
        d.mkdir(parents=True, exist_ok=True)
        (d / ".gitkeep").write_text("", encoding="utf-8")

    settings = IngestionSettings(project_root=tmp_path)
    mgr = ManifestManager(settings)
    manifest = mgr.load()

    # ESA has 3 discovered artifacts, none downloaded yet -> scan_dataset must report NOT_DOWNLOADED
    esa_discovery = DatasetDiscoveryResult(
        dataset_id=DatasetId.ESA,
        title="ESA Anomaly Dataset",
        source_url="https://zenodo.org/records/12528696",
        artifacts=[
            RemoteArtifact(
                dataset_id=DatasetId.ESA,
                name="ESA-Mission1.zip",
                download_url="https://zenodo.org/api/records/12528696/files/ESA-Mission1.zip/content",
                expected_bytes=100,
            ),
            RemoteArtifact(
                dataset_id=DatasetId.ESA,
                name="ESA-Mission2.zip",
                download_url="https://zenodo.org/api/records/12528696/files/ESA-Mission2.zip/content",
                expected_bytes=200,
            ),
            RemoteArtifact(
                dataset_id=DatasetId.ESA,
                name="ESA-Mission3.zip",
                download_url="https://zenodo.org/api/records/12528696/files/ESA-Mission3.zip/content",
                expected_bytes=300,
            ),
        ],
    )
    mgr.update_from_discovery(manifest, esa_discovery)
    inv = DatasetInventoryService(settings=settings, manifest_manager=mgr)

    esa_undownloaded = inv.scan_dataset(DatasetId.ESA, manifest.datasets[DatasetId.ESA], verify_integrity=True)
    assert esa_undownloaded.status == ArtifactStatus.NOT_DOWNLOADED
    assert len(esa_undownloaded.missing_expected_artifacts) == 3

    # Download 1 of 3 ESA files -> must report PARTIAL, NOT VERIFIED
    esa_zip_1 = tmp_path / "data" / "raw" / "esa" / "ESA-Mission1.zip"
    with zipfile.ZipFile(esa_zip_1, "w") as zf:
        zf.writestr("telemetry.csv", b"t,v\n1,2\n")
    zip1_bytes = esa_zip_1.read_bytes()
    manifest.datasets[DatasetId.ESA].artifacts[0].expected_bytes = len(zip1_bytes)
    manifest.datasets[DatasetId.ESA].artifacts[0].status = ArtifactStatus.VERIFIED
    manifest.datasets[DatasetId.ESA].artifacts[0].verified = True

    esa_partial = inv.scan_dataset(DatasetId.ESA, manifest.datasets[DatasetId.ESA], verify_integrity=True)
    assert esa_partial.status == ArtifactStatus.PARTIAL
    assert esa_partial.missing_expected_artifacts == ["ESA-Mission2.zip", "ESA-Mission3.zip"]

    # NASA: top-level labeled_anomalies.csv vs extracted/data/labeled_anomalies.csv with different bytes
    nasa_dir = tmp_path / "data" / "raw" / "nasa_smap_msl"
    top_labels = nasa_dir / "labeled_anomalies.csv"
    top_bytes = b"chan_id,spacecraft\nP-1,SMAP\n"
    top_labels.write_bytes(top_bytes)

    extracted_labels = nasa_dir / "extracted" / "data" / "labeled_anomalies.csv"
    extracted_labels.parent.mkdir(parents=True, exist_ok=True)
    extracted_labels.write_bytes(b"chan_id,spacecraft\nDIFFERENT,CONTENT_AND_SIZE\n")

    mgr.update_from_downloads(
        manifest,
        DatasetId.NASA_SMAP_MSL,
        [
            DownloadedArtifactRecord(
                dataset_id=DatasetId.NASA_SMAP_MSL,
                name="labeled_anomalies.csv",
                local_path="data/raw/nasa_smap_msl/labeled_anomalies.csv",
                download_url="https://raw.githubusercontent.com/khundman/telemanom/master/labeled_anomalies.csv",
                expected_bytes=len(top_bytes),
                actual_bytes=len(top_bytes),
                sha256=hashlib.sha256(top_bytes).hexdigest(),
                md5=hashlib.md5(top_bytes).hexdigest(),
                expected_checksum_type="sha256",
                expected_checksum_value=hashlib.sha256(top_bytes).hexdigest(),
                status=ArtifactStatus.VERIFIED,
                verified=True,
            )
        ],
    )

    nasa_inv = inv.scan_dataset(DatasetId.NASA_SMAP_MSL, manifest.datasets[DatasetId.NASA_SMAP_MSL], verify_integrity=True)
    assert nasa_inv.status == ArtifactStatus.VERIFIED
    by_rel = {f.name: f for f in nasa_inv.files}
    assert by_rel["labeled_anomalies.csv"].manifest_match == "matched"
    assert by_rel["extracted/data/labeled_anomalies.csv"].manifest_match == "untracked_verified"
    assert by_rel["extracted/data/labeled_anomalies.csv"].status == ArtifactStatus.VERIFIED


def test_inventory_recognizes_preextracted_esa_mission1(tmp_path: Path) -> None:
    esa_local = tmp_path / "data" / "ESA-Mission1"
    (esa_local / "telecommands").mkdir(parents=True)
    (esa_local / "telecommands" / "telecommand_1.zip").write_bytes(b"local-pickle-archive")

    settings = IngestionSettings(project_root=tmp_path, esa_local_dir=esa_local)
    mgr = ManifestManager(settings)
    manifest = mgr.load()
    inv = DatasetInventoryService(settings=settings, manifest_manager=mgr)

    report = inv.scan_all(verify_integrity=False, manifest=manifest)
    esa_entry = report.datasets[DatasetId.ESA]

    assert esa_entry.status == ArtifactStatus.PARTIAL
    assert esa_entry.directory == "data/ESA-Mission1"
    assert esa_entry.file_count == 1
    assert esa_entry.total_bytes == len(b"local-pickle-archive")
    assert any("Missions 2 & 3 excluded" in note for note in esa_entry.notes)


def test_sync_from_inventory_updates_remote_only_and_missing_to_downloaded_without_verify(tmp_path: Path) -> None:
    for ds in DatasetId:
        d = tmp_path / "data" / "raw" / ds.value
        d.mkdir(parents=True, exist_ok=True)
        (d / ".gitkeep").write_text("", encoding="utf-8")

    ops_dir = tmp_path / "data" / "raw" / "ops_sat_ad"
    seg_bytes = b"seg,val\n1,2\n"
    ds_bytes = b"t,c\n0,1\n"
    (ops_dir / "segments.csv").write_bytes(seg_bytes)
    (ops_dir / "dataset.csv").write_bytes(ds_bytes)

    settings = IngestionSettings(project_root=tmp_path)
    mgr = ManifestManager(settings)
    manifest = mgr.load()
    mgr.update_from_discovery(
        manifest,
        DatasetDiscoveryResult(
            dataset_id=DatasetId.OPS_SAT_AD,
            title="OPS-SAT-AD",
            source_url="https://zenodo.org/records/12588359",
            artifacts=[
                RemoteArtifact(
                    dataset_id=DatasetId.OPS_SAT_AD,
                    name="segments.csv",
                    download_url="https://zenodo.org/api/records/12588359/files/segments.csv/content",
                    expected_bytes=len(seg_bytes),
                ),
                RemoteArtifact(
                    dataset_id=DatasetId.OPS_SAT_AD,
                    name="dataset.csv",
                    download_url="https://zenodo.org/api/records/12588359/files/dataset.csv/content",
                    expected_bytes=len(ds_bytes),
                ),
            ],
        ),
    )
    # Force one to MISSING and keep the other as REMOTE_ONLY
    manifest.datasets[DatasetId.OPS_SAT_AD].artifacts[0].status = ArtifactStatus.REMOTE_ONLY
    manifest.datasets[DatasetId.OPS_SAT_AD].artifacts[1].status = ArtifactStatus.MISSING

    inv = DatasetInventoryService(settings=settings, manifest_manager=mgr)
    report = inv.scan_all(verify_integrity=False, manifest=manifest)
    mgr.sync_from_inventory(manifest, report)

    ops_entry = manifest.datasets[DatasetId.OPS_SAT_AD]
    assert ops_entry.status == ArtifactStatus.DOWNLOADED
    for art in ops_entry.artifacts:
        assert art.status == ArtifactStatus.DOWNLOADED
        assert art.verified is False
        assert art.actual_bytes > 0

