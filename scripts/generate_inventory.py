from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

_REPO_ROOT = Path(__file__).resolve().parents[1]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.ingestion.config import IngestionSettings  # noqa: E402
from app.ingestion.inventory import DatasetInventoryService  # noqa: E402
from app.ingestion.manifest import ManifestManager  # noqa: E402


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Scan local data/raw/* inventory and generate dataset_manifest.json and DATASET_MANIFEST.md."
    )
    parser.add_argument(
        "--output-md",
        type=Path,
        default=None,
        help="Optional output path for DATASET_MANIFEST.md.",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=None,
        help="Optional output path for dataset_manifest.json.",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Compute SHA-256/MD5 and run ZIP CRC checks on local files during scan.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print generated inventory report as JSON to stdout.",
    )
    return parser.parse_args(argv)


def main(
    argv: Sequence[str] | None = None,
    settings: IngestionSettings | None = None,
) -> int:
    args = _parse_args(argv)
    cfg = settings or IngestionSettings()
    manifest_mgr = ManifestManager(cfg)
    inventory_svc = DatasetInventoryService(settings=cfg, manifest_manager=manifest_mgr)

    manifest = manifest_mgr.load()
    report = inventory_svc.scan_all(verify_integrity=args.verify, manifest=manifest)
    manifest_mgr.sync_from_inventory(manifest, report)
    json_path, md_path = manifest_mgr.save(
        manifest,
        json_path=args.output_json,
        md_path=args.output_md,
    )

    if args.json:
        print(report.model_dump_json(indent=2))
    else:
        print(f"Generated manifest JSON: {json_path}")
        print(f"Generated manifest MD:   {md_path}")
        for dataset_id, entry in report.datasets.items():
            print(
                f"  - {dataset_id.value}: status={entry.status.value}, "
                f"files={entry.file_count}, partials={entry.partial_count}, bytes={entry.total_bytes:,}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
