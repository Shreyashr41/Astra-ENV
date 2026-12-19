from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

import httpx

_REPO_ROOT = Path(__file__).resolve().parents[1]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.ingestion.config import IngestionSettings, redact_url  # noqa: E402
from app.ingestion.downloader import StreamingDownloader  # noqa: E402
from app.ingestion.integrity import safe_extract_zip  # noqa: E402
from app.ingestion.manifest import ManifestManager  # noqa: E402
from app.ingestion.models import DatasetId, IngestionError, RemoteArtifact  # noqa: E402
from app.ingestion.sources import create_source_adapter  # noqa: E402


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download and verify ASTRA satellite telemetry dataset artifacts safely."
    )
    parser.add_argument(
        "--dataset",
        required=True,
        choices=[d.value for d in DatasetId],
        help="Target dataset to download.",
    )
    parser.add_argument(
        "--files",
        nargs="+",
        default=None,
        help="Optional subset of artifact filenames to download.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download even if an existing verified file is present.",
    )
    parser.add_argument(
        "--extract-nasa",
        action="store_true",
        help="Safely extract the downloaded NASA SMAP/MSL ZIP archive into extracted/.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Resolve metadata and print planned downloads without downloading bytes.",
    )
    parser.add_argument(
        "--confirm-large",
        action="store_true",
        help="Explicitly confirm downloads exceeding 1 GiB total size.",
    )
    return parser.parse_args(argv)


def _select_artifacts(
    artifacts: list[RemoteArtifact],
    requested_files: list[str] | None,
) -> list[RemoteArtifact]:
    if not requested_files:
        return artifacts
    requested_set = set(requested_files)
    by_name = {a.name: a for a in artifacts}
    unknown = sorted(requested_set - set(by_name))
    if unknown:
        available = ", ".join(sorted(by_name))
        raise ValueError(f"Unknown artifact name(s): {', '.join(unknown)}. Available: {available}")
    return [a for a in artifacts if a.name in requested_set]


def _persist_manifest(
    cfg: IngestionSettings,
    dataset_id: DatasetId,
    discovery: object,
    records: list,
) -> None:
    manifest_mgr = ManifestManager(cfg)
    manifest = manifest_mgr.load()
    manifest_mgr.update_from_discovery(manifest, discovery)  # type: ignore[arg-type]
    if records:
        manifest_mgr.update_from_downloads(manifest, dataset_id, records)
    manifest_mgr.save(manifest)


def main(
    argv: Sequence[str] | None = None,
    settings: IngestionSettings | None = None,
    client: httpx.Client | None = None,
) -> int:
    args = _parse_args(argv)
    cfg = settings or IngestionSettings()
    dataset_id = DatasetId(args.dataset)

    try:
        with create_source_adapter(dataset_id, settings=cfg, client=client) as adapter:
            discovery = adapter.discover()
    except IngestionError as exc:
        print(f"Discovery failed for {dataset_id.value}: {exc}", file=sys.stderr)
        return 1

    try:
        selected = _select_artifacts(discovery.artifacts, args.files)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    total_planned_bytes = sum(a.expected_bytes or 0 for a in selected)
    dest_dir = cfg.dataset_raw_dir(dataset_id)

    if args.dry_run:
        print(f"[DRY-RUN] Dataset: {dataset_id.value} -> {dest_dir}")
        print(f"[DRY-RUN] Planned artifacts ({len(selected)}), known bytes: {total_planned_bytes:,} B")
        for art in selected:
            sz = f"{art.expected_bytes:,} B" if art.expected_bytes is not None else "unknown"
            print(f"  - {art.name} ({sz}) <- {redact_url(art.download_url)}")
        return 0

    if total_planned_bytes > cfg.large_download_threshold_bytes and not args.confirm_large:
        gib = total_planned_bytes / (1024**3)
        print(
            f"Refusing large download ({gib:.2f} GiB / {total_planned_bytes:,} B > 1 GiB) "
            f"for {dataset_id.value} without --confirm-large (or use --dry-run).",
            file=sys.stderr,
        )
        return 2

    records = []
    try:
        with StreamingDownloader(settings=cfg, client=client) as downloader:
            for art in selected:
                record = downloader.download_artifact(art, dest_dir=dest_dir, force=args.force)
                records.append(record)
                state = "skipped (verified)" if record.skipped_existing else (
                    "resumed & verified" if record.resumed else "downloaded & verified"
                )
                print(f"[{dataset_id.value}] {record.name}: {state} ({record.actual_bytes:,} B)")
    except IngestionError as exc:
        _persist_manifest(cfg, dataset_id, discovery, records)
        print(f"Download failed for {dataset_id.value}: {exc}", file=sys.stderr)
        return 1

    if args.extract_nasa and dataset_id == DatasetId.NASA_SMAP_MSL:
        for rec in records:
            if rec.name.lower().endswith(".zip"):
                zip_path = dest_dir / rec.name
                extract_dir = dest_dir / "extracted"
                try:
                    extracted = safe_extract_zip(
                        zip_path,
                        extract_dir,
                        overwrite=args.force,
                        chunk_size=cfg.chunk_size_bytes,
                    )
                    print(f"[{dataset_id.value}] Extracted {len(extracted)} file(s) to {extract_dir}")
                except IngestionError as exc:
                    _persist_manifest(cfg, dataset_id, discovery, records)
                    print(f"Extraction failed for {rec.name}: {exc}", file=sys.stderr)
                    return 1

    _persist_manifest(cfg, dataset_id, discovery, records)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
