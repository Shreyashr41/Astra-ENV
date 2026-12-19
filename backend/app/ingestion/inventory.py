from __future__ import annotations

import csv
from pathlib import Path

from app.ingestion.config import IngestionSettings
from app.ingestion.integrity import inspect_zip_archive, verify_file_integrity
from app.ingestion.manifest import ManifestManager
from app.ingestion.models import (
    ArtifactStatus,
    DatasetId,
    DatasetInventoryEntry,
    DatasetManifest,
    DatasetManifestEntry,
    IntegrityVerificationError,
    InventoryReport,
    LocalFileSummary,
)


class DatasetInventoryService:
    """Scans data/raw/* directories, inspects ZIP/CSV payloads safely, and cross-checks the manifest."""

    def __init__(
        self,
        settings: IngestionSettings | None = None,
        manifest_manager: ManifestManager | None = None,
    ) -> None:
        self.settings = settings or IngestionSettings()
        self.manifest_manager = manifest_manager or ManifestManager(self.settings)

    @staticmethod
    def inspect_csv_stream(csv_path: Path) -> tuple[list[str], int]:
        """Stream a CSV file to extract headers and exact row count without collapsing duplicate keys."""
        headers: list[str] = []
        row_count = 0
        with csv_path.open("r", encoding="utf-8-sig", errors="replace", newline="") as handle:
            reader = csv.reader(handle)
            for idx, row in enumerate(reader):
                if idx == 0:
                    headers = list(row)
                else:
                    row_count += 1
        return headers, row_count

    def _relative_to_root(self, path: Path) -> str:
        try:
            return path.resolve().relative_to(self.settings.project_root.resolve()).as_posix()
        except ValueError:
            return path.as_posix()

    def scan_dataset(
        self,
        dataset_id: DatasetId,
        manifest_entry: DatasetManifestEntry | None = None,
        verify_integrity: bool = False,
    ) -> DatasetInventoryEntry:
        dataset_dir = self.settings.dataset_raw_dir(dataset_id)
        notes: list[str] = []

        if dataset_id == DatasetId.ESA:
            raw_downloads = (
                sorted(
                    p
                    for p in dataset_dir.rglob("*")
                    if p.is_file()
                    and p.name != ".gitkeep"
                    and not p.name.endswith(".tmp")
                    and not p.name.endswith(".part.meta.json")
                )
                if dataset_dir.exists()
                else []
            )
            raw_downloads = [p for p in raw_downloads if not p.name.endswith(".part")]
            esa_local_dir = self.settings.resolved_esa_local_dir
            if not raw_downloads and esa_local_dir is not None and esa_local_dir.is_dir():
                all_paths = sorted(p for p in esa_local_dir.rglob("*") if p.is_file())
                files = [
                    LocalFileSummary(
                        name=p.relative_to(esa_local_dir).as_posix(),
                        relative_path=self._relative_to_root(p),
                        size_bytes=p.stat().st_size,
                        status=ArtifactStatus.DOWNLOADED,
                    )
                    for p in all_paths
                ]
                total_bytes = sum(f.size_bytes for f in files)
                notes.append(
                    "Using pre-extracted ESA Mission 1 from data/ESA-Mission1; "
                    "Missions 2 & 3 excluded per user instruction."
                )
                return DatasetInventoryEntry(
                    dataset_id=dataset_id,
                    directory=self._relative_to_root(esa_local_dir),
                    status=ArtifactStatus.PARTIAL,
                    file_count=len(files),
                    total_bytes=total_bytes,
                    files=files,
                    missing_expected_artifacts=["ESA-Mission2.zip", "ESA-Mission3.zip"],
                    notes=notes,
                )

        if not dataset_dir.exists():
            notes.append(f"Raw dataset directory does not exist yet: {dataset_dir}")
            return DatasetInventoryEntry(
                dataset_id=dataset_id,
                directory=self._relative_to_root(dataset_dir),
                status=ArtifactStatus.NOT_DOWNLOADED,
                notes=notes,
            )

        manifest_by_name = {a.name: a for a in manifest_entry.artifacts} if manifest_entry else {}
        files: list[LocalFileSummary] = []
        partial_count = 0
        complete_count = 0
        total_bytes = 0

        all_paths = sorted(p for p in dataset_dir.rglob("*") if p.is_file())
        for file_path in all_paths:
            if file_path.name == ".gitkeep":
                continue
            if file_path.name.endswith(".part.meta.json") or file_path.name.endswith(".tmp"):
                continue

            rel_in_dataset = file_path.relative_to(dataset_dir).as_posix()
            size_bytes = file_path.stat().st_size
            total_bytes += size_bytes

            if file_path.name.endswith(".part"):
                partial_count += 1
                meta_sibling = file_path.with_name(f"{file_path.name}.meta.json")
                files.append(
                    LocalFileSummary(
                        name=rel_in_dataset,
                        relative_path=self._relative_to_root(file_path),
                        size_bytes=size_bytes,
                        is_partial=True,
                        has_part_meta=meta_sibling.is_file(),
                        manifest_match="partial",
                        status=ArtifactStatus.PARTIAL,
                        notes=["Incomplete .part download present; resume or clean up before use."],
                    )
                )
                continue

            complete_count += 1
            file_notes: list[str] = []
            zip_inspection = None
            csv_headers: list[str] | None = None
            csv_row_count: int | None = None

            if file_path.suffix.lower() == ".zip":
                zip_inspection = inspect_zip_archive(
                    file_path,
                    dest_dir=dataset_dir,
                    run_testzip=verify_integrity,
                )
                if not zip_inspection.is_valid_zip and zip_inspection.error:
                    file_notes.append(zip_inspection.error)
            elif file_path.suffix.lower() == ".csv":
                csv_headers, csv_row_count = self.inspect_csv_stream(file_path)

            manifest_rec = manifest_by_name.get(rel_in_dataset)
            sha256_hex: str | None = None
            md5_hex: str | None = None
            manifest_match = "untracked"
            status = ArtifactStatus.DOWNLOADED

            if verify_integrity:
                expected_bytes = manifest_rec.expected_bytes if manifest_rec else None
                chk_type = manifest_rec.expected_checksum_type if manifest_rec else None
                chk_val = manifest_rec.expected_checksum_value if manifest_rec else None
                if not chk_val and manifest_rec and manifest_rec.sha256:
                    chk_type = "sha256"
                    chk_val = manifest_rec.sha256

                try:
                    ver = verify_file_integrity(
                        file_path,
                        expected_bytes=expected_bytes,
                        checksum_type=chk_type,
                        checksum_value=chk_val,
                        chunk_size=self.settings.chunk_size_bytes,
                    )
                    sha256_hex = ver["sha256"]
                    md5_hex = ver["md5"]
                    if zip_inspection is not None and not zip_inspection.is_valid_zip:
                        status = ArtifactStatus.CORRUPTED
                        manifest_match = "zip_corrupt"
                    else:
                        status = ArtifactStatus.VERIFIED
                        manifest_match = "matched" if manifest_rec else "untracked_verified"
                except IntegrityVerificationError as exc:
                    status = ArtifactStatus.CORRUPTED
                    manifest_match = "checksum_or_size_mismatch"
                    file_notes.append(str(exc))
            else:
                if manifest_rec is not None:
                    if manifest_rec.expected_bytes is not None and size_bytes != manifest_rec.expected_bytes:
                        manifest_match = "size_mismatch"
                        status = ArtifactStatus.CORRUPTED
                        file_notes.append(
                            f"Size mismatch vs manifest: expected {manifest_rec.expected_bytes} B, got {size_bytes} B"
                        )
                    elif zip_inspection is not None and not zip_inspection.is_valid_zip:
                        manifest_match = "zip_corrupt"
                        status = ArtifactStatus.CORRUPTED
                    else:
                        manifest_match = "matched"
                        status = ArtifactStatus.VERIFIED if manifest_rec.verified else ArtifactStatus.DOWNLOADED
                elif zip_inspection is not None and not zip_inspection.is_valid_zip:
                    status = ArtifactStatus.CORRUPTED

            files.append(
                LocalFileSummary(
                    name=rel_in_dataset,
                    relative_path=self._relative_to_root(file_path),
                    size_bytes=size_bytes,
                    is_partial=False,
                    has_part_meta=False,
                    sha256=sha256_hex,
                    md5=md5_hex,
                    csv_headers=csv_headers,
                    csv_row_count=csv_row_count,
                    zip_inspection=zip_inspection,
                    manifest_match=manifest_match,
                    status=status,
                    notes=file_notes,
                )
            )

        local_names = {f.name for f in files if not f.is_partial}
        missing_expected: list[str] = []
        if manifest_entry is not None:
            for rec in manifest_entry.artifacts:
                if rec.name not in local_names and rec.status in (
                    ArtifactStatus.DOWNLOADED,
                    ArtifactStatus.VERIFIED,
                    ArtifactStatus.MISSING,
                    ArtifactStatus.REMOTE_ONLY,
                ):
                    missing_expected.append(rec.name)

        file_statuses = {f.status for f in files}
        if ArtifactStatus.CORRUPTED in file_statuses:
            dataset_status = ArtifactStatus.CORRUPTED
        elif complete_count == 0 and partial_count == 0:
            dataset_status = ArtifactStatus.NOT_DOWNLOADED
        elif partial_count > 0 or missing_expected:
            dataset_status = ArtifactStatus.PARTIAL
        elif verify_integrity and all(s == ArtifactStatus.VERIFIED for s in file_statuses):
            dataset_status = ArtifactStatus.VERIFIED
        else:
            dataset_status = (
                ArtifactStatus.VERIFIED
                if file_statuses and all(s == ArtifactStatus.VERIFIED for s in file_statuses)
                else ArtifactStatus.DOWNLOADED
            )

        if partial_count > 0:
            notes.append(f"Detected {partial_count} incomplete .part file(s) in {dataset_id.value}.")
        if missing_expected:
            notes.append(f"Missing expected manifest artifact(s): {', '.join(missing_expected)}")

        return DatasetInventoryEntry(
            dataset_id=dataset_id,
            directory=self._relative_to_root(dataset_dir),
            status=dataset_status,
            file_count=complete_count,
            partial_count=partial_count,
            total_bytes=total_bytes,
            files=files,
            missing_expected_artifacts=missing_expected,
            notes=notes,
        )

    def scan_all(
        self,
        verify_integrity: bool = False,
        datasets: list[DatasetId] | None = None,
        manifest: DatasetManifest | None = None,
    ) -> InventoryReport:
        loaded_manifest = manifest or self.manifest_manager.load()
        target_datasets = datasets or list(DatasetId)

        entries: dict[DatasetId, DatasetInventoryEntry] = {}
        warnings: list[str] = []

        for dataset_id in target_datasets:
            entry = self.scan_dataset(
                dataset_id=dataset_id,
                manifest_entry=loaded_manifest.datasets.get(dataset_id),
                verify_integrity=verify_integrity,
            )
            entries[dataset_id] = entry
            warnings.extend(entry.notes)

        return InventoryReport(
            raw_root=self._relative_to_root(self.settings.resolved_raw_dir),
            manifest_path=self._relative_to_root(self.settings.resolved_manifest_json_path),
            datasets=entries,
            warnings=warnings,
        )
