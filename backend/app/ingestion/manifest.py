from __future__ import annotations

import os
from pathlib import Path

from app.ingestion.config import DATASET_SPECS, IngestionSettings, redact_url
from app.ingestion.models import (
    ArtifactStatus,
    DatasetDiscoveryResult,
    DatasetId,
    DatasetManifest,
    DatasetManifestEntry,
    DownloadedArtifactRecord,
    InventoryReport,
    utc_now,
)


def _format_bytes(num_bytes: int | None) -> str:
    if num_bytes is None:
        return "unknown"
    if num_bytes == 0:
        return "0 B"
    units = ("B", "KiB", "MiB", "GiB", "TiB")
    value = float(num_bytes)
    idx = 0
    while value >= 1024.0 and idx < len(units) - 1:
        value /= 1024.0
        idx += 1
    if idx == 0:
        return f"{int(value)} B"
    return f"{value:.2f} {units[idx]} ({num_bytes:,} B)"


class ManifestManager:
    """Manages atomic persistence of data/dataset_manifest.json and data/DATASET_MANIFEST.md."""

    def __init__(self, settings: IngestionSettings | None = None) -> None:
        self.settings = settings or IngestionSettings()

    @staticmethod
    def _default_entry(dataset_id: DatasetId) -> DatasetManifestEntry:
        spec = DATASET_SPECS[dataset_id]
        return DatasetManifestEntry(
            dataset_id=dataset_id,
            title=spec.title,
            source_url=spec.source_url,
            license=spec.fallback_license,
            status=ArtifactStatus.NOT_DOWNLOADED,
            notes=list(spec.default_notes),
        )

    def ensure_defaults(self, manifest: DatasetManifest) -> DatasetManifest:
        if not manifest.project_root:
            manifest.project_root = self.settings.project_root.as_posix()
        for dataset_id in DatasetId:
            if dataset_id not in manifest.datasets:
                manifest.datasets[dataset_id] = self._default_entry(dataset_id)
        return manifest

    def load(self, json_path: Path | None = None) -> DatasetManifest:
        target = json_path or self.settings.resolved_manifest_json_path
        if target.is_file():
            raw = target.read_text(encoding="utf-8")
            manifest = DatasetManifest.model_validate_json(raw)
            return self.ensure_defaults(manifest)
        manifest = DatasetManifest(project_root=self.settings.project_root.as_posix())
        return self.ensure_defaults(manifest)

    @staticmethod
    def _recompute_entry_status(entry: DatasetManifestEntry) -> None:
        downloaded_artifacts = [
            a
            for a in entry.artifacts
            if a.status in (ArtifactStatus.DOWNLOADED, ArtifactStatus.VERIFIED)
        ]
        entry.downloaded_bytes = sum(a.actual_bytes for a in downloaded_artifacts)

        if not entry.artifacts:
            entry.status = ArtifactStatus.NOT_DOWNLOADED
            return

        statuses = {a.status for a in entry.artifacts}
        if ArtifactStatus.CORRUPTED in statuses:
            entry.status = ArtifactStatus.CORRUPTED
        elif all(s == ArtifactStatus.VERIFIED for s in statuses):
            entry.status = ArtifactStatus.VERIFIED
        elif all(s in (ArtifactStatus.DOWNLOADED, ArtifactStatus.VERIFIED) for s in statuses):
            entry.status = ArtifactStatus.DOWNLOADED
        elif any(
            s in (ArtifactStatus.DOWNLOADED, ArtifactStatus.VERIFIED, ArtifactStatus.PARTIAL)
            for s in statuses
        ):
            entry.status = ArtifactStatus.PARTIAL
        else:
            entry.status = ArtifactStatus.NOT_DOWNLOADED

    def update_from_discovery(
        self,
        manifest: DatasetManifest,
        discovery: DatasetDiscoveryResult,
    ) -> DatasetManifest:
        self.ensure_defaults(manifest)
        entry = manifest.datasets[discovery.dataset_id]
        entry.title = discovery.title
        entry.source_url = discovery.source_url
        entry.license = discovery.license
        entry.expected_total_bytes = discovery.total_expected_bytes
        entry.last_discovered_at = discovery.discovered_at
        entry.last_updated_at = utc_now()
        entry.notes = list(discovery.notes)

        existing_by_name = {a.name: a for a in entry.artifacts}
        merged: list[DownloadedArtifactRecord] = []

        for remote in discovery.artifacts:
            existing = existing_by_name.get(remote.name)
            rel_path = (
                (self.settings.dataset_raw_dir(discovery.dataset_id) / remote.name)
                .resolve()
                .relative_to(self.settings.project_root.resolve())
                .as_posix()
                if self._is_under_root(self.settings.dataset_raw_dir(discovery.dataset_id) / remote.name)
                else f"data/raw/{discovery.dataset_id.value}/{remote.name}"
            )
            if existing is not None:
                existing.download_url = redact_url(remote.download_url)
                existing.expected_bytes = remote.expected_bytes
                existing.expected_checksum_type = remote.checksum_type
                existing.expected_checksum_value = remote.checksum_value
                existing.etag = remote.etag or existing.etag
                merged.append(existing)
            else:
                merged.append(
                    DownloadedArtifactRecord(
                        dataset_id=discovery.dataset_id,
                        name=remote.name,
                        local_path=rel_path,
                        download_url=redact_url(remote.download_url),
                        expected_bytes=remote.expected_bytes,
                        actual_bytes=0,
                        expected_checksum_type=remote.checksum_type,
                        expected_checksum_value=remote.checksum_value,
                        etag=remote.etag,
                        status=ArtifactStatus.REMOTE_ONLY,
                        verified=False,
                    )
                )

        # Preserve any local-only tracked records not in remote list
        discovered_names = {r.name for r in discovery.artifacts}
        for name, existing in existing_by_name.items():
            if name not in discovered_names:
                merged.append(existing)

        entry.artifacts = merged
        self._recompute_entry_status(entry)
        return manifest

    def update_from_downloads(
        self,
        manifest: DatasetManifest,
        dataset_id: DatasetId,
        records: list[DownloadedArtifactRecord],
    ) -> DatasetManifest:
        self.ensure_defaults(manifest)
        entry = manifest.datasets[dataset_id]
        by_name = {a.name: a for a in entry.artifacts}
        for rec in records:
            by_name[rec.name] = rec
        entry.artifacts = list(by_name.values())
        entry.last_updated_at = utc_now()
        self._recompute_entry_status(entry)
        return manifest

    def sync_from_inventory(
        self,
        manifest: DatasetManifest,
        inventory: InventoryReport,
    ) -> DatasetManifest:
        self.ensure_defaults(manifest)
        for dataset_id, inv_entry in inventory.datasets.items():
            entry = manifest.datasets[dataset_id]
            if not entry.artifacts and inv_entry.file_count == 0 and inv_entry.partial_count == 0:
                entry.status = ArtifactStatus.NOT_DOWNLOADED
                entry.downloaded_bytes = 0
                continue

            local_by_name = {f.name: f for f in inv_entry.files if not f.is_partial}
            for rec in entry.artifacts:
                local_file = local_by_name.get(rec.name)
                if local_file is None:
                    if rec.status in (ArtifactStatus.DOWNLOADED, ArtifactStatus.VERIFIED):
                        rec.status = ArtifactStatus.MISSING
                        rec.verified = False
                        rec.actual_bytes = 0
                else:
                    rec.actual_bytes = local_file.size_bytes
                    if local_file.sha256:
                        rec.sha256 = local_file.sha256
                    if local_file.md5:
                        rec.md5 = local_file.md5
                    if local_file.status in (ArtifactStatus.VERIFIED, ArtifactStatus.CORRUPTED):
                        rec.status = local_file.status
                        rec.verified = local_file.status == ArtifactStatus.VERIFIED
                    elif local_file.status == ArtifactStatus.DOWNLOADED and rec.status in (
                        ArtifactStatus.REMOTE_ONLY,
                        ArtifactStatus.NOT_DOWNLOADED,
                        ArtifactStatus.MISSING,
                    ):
                        rec.status = ArtifactStatus.DOWNLOADED
                        rec.verified = False

            self._recompute_entry_status(entry)
            if inv_entry.partial_count > 0 and entry.status == ArtifactStatus.NOT_DOWNLOADED:
                entry.status = ArtifactStatus.PARTIAL
            if (
                dataset_id == DatasetId.ESA
                and inv_entry.directory.endswith("data/ESA-Mission1")
            ):
                entry.status = ArtifactStatus.PARTIAL
                entry.downloaded_bytes = inv_entry.total_bytes
                exclusion_note = (
                    "Using pre-extracted ESA Mission 1; Missions 2 & 3 excluded "
                    "per user instruction."
                )
                if exclusion_note not in entry.notes:
                    entry.notes.append(exclusion_note)
            entry.last_updated_at = utc_now()
        return manifest

    def _is_under_root(self, path: Path) -> bool:
        try:
            path.resolve().relative_to(self.settings.project_root.resolve())
            return True
        except ValueError:
            return False

    def render_markdown(self, manifest: DatasetManifest) -> str:
        lines: list[str] = [
            "# ASTRA — Dataset Manifest (`DATASET_MANIFEST.md`)",
            "",
            f"- **Schema Version:** `{manifest.schema_version}`",
            f"- **Generated At:** `{manifest.generated_at.isoformat()}`",
            "- **Canonical JSON:** `data/dataset_manifest.json`",
            "",
            "## Dataset Overview",
            "",
            "| Dataset ID | Title | License | Status | Expected Size | Downloaded Size | Artifacts |",
            "| :--- | :--- | :--- | :--- | :--- | :--- | ---: |",
        ]

        for dataset_id in DatasetId:
            entry = manifest.datasets.get(dataset_id) or self._default_entry(dataset_id)
            lines.append(
                "| `{id}` | {title} | `{lic}` | `{status}` | {exp} | {dl} | {count} |".format(
                    id=entry.dataset_id.value,
                    title=entry.title,
                    lic=entry.license or "unknown",
                    status=entry.status.value,
                    exp=_format_bytes(entry.expected_total_bytes),
                    dl=_format_bytes(entry.downloaded_bytes),
                    count=len(entry.artifacts),
                )
            )

        for dataset_id in DatasetId:
            entry = manifest.datasets.get(dataset_id) or self._default_entry(dataset_id)
            lines.extend(
                [
                    "",
                    f"---",
                    "",
                    f"## `{entry.dataset_id.value}` — {entry.title}",
                    "",
                    f"- **Source URL:** {entry.source_url}",
                    f"- **License:** `{entry.license or 'unknown'}`",
                    f"- **Status:** `{entry.status.value}`",
                    f"- **Expected Total Size:** {_format_bytes(entry.expected_total_bytes)}",
                    f"- **Downloaded Size:** {_format_bytes(entry.downloaded_bytes)}",
                    f"- **Last Discovered:** `{entry.last_discovered_at.isoformat() if entry.last_discovered_at else 'never'}`",
                    f"- **Last Updated:** `{entry.last_updated_at.isoformat() if entry.last_updated_at else 'never'}`",
                ]
            )

            if entry.notes:
                lines.append("")
                lines.append("**Notes:**")
                for note in entry.notes:
                    lines.append(f"- {note}")

            lines.append("")
            if entry.artifacts:
                lines.extend(
                    [
                        "| Artifact | Status | Expected Bytes | Actual Bytes | Checksum | Verified |",
                        "| :--- | :--- | ---: | ---: | :--- | :--- |",
                    ]
                )
                for art in entry.artifacts:
                    checksum_desc = (
                        f"`{art.expected_checksum_type}:{art.expected_checksum_value}`"
                        if art.expected_checksum_type and art.expected_checksum_value
                        else (f"`sha256:{art.sha256[:12]}...`" if art.sha256 else "—")
                    )
                    lines.append(
                        "| `{name}` | `{status}` | {exp} | {act} | {chk} | `{ver}` |".format(
                            name=art.name,
                            status=art.status.value,
                            exp=f"{art.expected_bytes:,}" if art.expected_bytes is not None else "unknown",
                            act=f"{art.actual_bytes:,}",
                            chk=checksum_desc,
                            ver="yes" if art.verified else "no",
                        )
                    )
            elif entry.status == ArtifactStatus.NOT_DOWNLOADED:
                lines.append("_No artifacts downloaded or recorded yet (`not_downloaded`)._")
            else:
                suffix = f" ({'; '.join(entry.notes)})" if entry.notes else ""
                lines.append(
                    f"_Pre-extracted local dataset recorded (status: `{entry.status.value}`; no remote download artifacts recorded)._{suffix}"
                )

        lines.append("")
        return "\n".join(lines)

    def save(
        self,
        manifest: DatasetManifest,
        json_path: Path | None = None,
        md_path: Path | None = None,
    ) -> tuple[Path, Path]:
        self.ensure_defaults(manifest)
        manifest.generated_at = utc_now()

        target_json = json_path or self.settings.resolved_manifest_json_path
        target_md = md_path or self.settings.resolved_manifest_md_path
        target_json.parent.mkdir(parents=True, exist_ok=True)
        target_md.parent.mkdir(parents=True, exist_ok=True)

        json_tmp = target_json.with_name(f"{target_json.name}.tmp")
        json_tmp.write_text(manifest.model_dump_json(indent=2) + "\n", encoding="utf-8")
        os.replace(json_tmp, target_json)

        md_tmp = target_md.with_name(f"{target_md.name}.tmp")
        md_tmp.write_text(self.render_markdown(manifest), encoding="utf-8")
        os.replace(md_tmp, target_md)

        return target_json, target_md
