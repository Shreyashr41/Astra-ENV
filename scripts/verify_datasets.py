from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

_REPO_ROOT = Path(__file__).resolve().parents[1]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.ingestion.config import IngestionSettings  # noqa: E402
from app.ingestion.inventory import DatasetInventoryService  # noqa: E402
from app.ingestion.models import ArtifactStatus, DatasetId  # noqa: E402


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify integrity and completeness of locally acquired ASTRA datasets."
    )
    parser.add_argument(
        "--dataset",
        choices=["all", *[d.value for d in DatasetId]],
        default="all",
        help="Target dataset to verify (default: all).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail with non-zero exit code if any dataset is not_downloaded, partial, or missing expected files.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit verification report as JSON.",
    )
    return parser.parse_args(argv)


def main(
    argv: Sequence[str] | None = None,
    settings: IngestionSettings | None = None,
) -> int:
    args = _parse_args(argv)
    cfg = settings or IngestionSettings()
    target_ids = list(DatasetId) if args.dataset == "all" else [DatasetId(args.dataset)]

    service = DatasetInventoryService(settings=cfg)
    report = service.scan_all(verify_integrity=True, datasets=target_ids)

    has_corruption = False
    has_incomplete = False

    for entry in report.datasets.values():
        if entry.status == ArtifactStatus.CORRUPTED:
            has_corruption = True
        if entry.status in (ArtifactStatus.NOT_DOWNLOADED, ArtifactStatus.PARTIAL, ArtifactStatus.MISSING):
            has_incomplete = True

    if args.json:
        print(report.model_dump_json(indent=2))
    else:
        for dataset_id, entry in report.datasets.items():
            print(
                f"[{dataset_id.value}] status={entry.status.value} "
                f"files={entry.file_count} partials={entry.partial_count} "
                f"bytes={entry.total_bytes:,}"
            )
            for f in entry.files:
                print(
                    f"  - {f.name}: status={f.status.value} size={f.size_bytes:,} B "
                    f"manifest={f.manifest_match}"
                )
                if f.zip_inspection:
                    print(
                        f"    zip: valid={f.zip_inspection.is_valid_zip} "
                        f"members={f.zip_inspection.member_count}"
                    )
                if f.csv_headers is not None:
                    print(
                        f"    csv: rows={f.csv_row_count} cols={len(f.csv_headers)}"
                    )
                for note in f.notes:
                    print(f"    ! {note}")
            for note in entry.notes:
                print(f"  * {note}")

    if has_corruption:
        return 1
    if args.strict and has_incomplete:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
