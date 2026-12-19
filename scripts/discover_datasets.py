from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

import httpx

_REPO_ROOT = Path(__file__).resolve().parents[1]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.ingestion.config import IngestionSettings, redact_url  # noqa: E402
from app.ingestion.manifest import ManifestManager  # noqa: E402
from app.ingestion.models import DatasetDiscoveryResult, DatasetId, IngestionError  # noqa: E402
from app.ingestion.sources import create_source_adapter  # noqa: E402


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Discover remote ASTRA satellite telemetry dataset metadata without downloading payloads."
    )
    parser.add_argument(
        "--dataset",
        choices=["all", *[d.value for d in DatasetId]],
        default="all",
        help="Target dataset to discover (default: all).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit discovery results as machine-readable JSON.",
    )
    parser.add_argument(
        "--save-manifest",
        action="store_true",
        help="Persist discovered metadata into data/dataset_manifest.json and data/DATASET_MANIFEST.md.",
    )
    return parser.parse_args(argv)


def _format_human(results: list[DatasetDiscoveryResult]) -> str:
    lines: list[str] = []
    for res in results:
        total_str = (
            f"{res.total_expected_bytes:,} B ({res.total_expected_bytes / (1024**3):.2f} GiB)"
            if res.total_expected_bytes is not None
            else "unknown"
        )
        lines.append(f"=== {res.dataset_id.value} | {res.title} ===")
        lines.append(f"  Source:   {res.source_url}")
        lines.append(f"  License:  {res.license or 'unknown'}")
        lines.append(f"  Expected: {total_str}")
        lines.append(f"  Artifacts ({len(res.artifacts)}):")
        for art in res.artifacts:
            size_label = f"{art.expected_bytes:,} B" if art.expected_bytes is not None else "unknown size"
            chk_label = (
                f"{art.checksum_type}:{art.checksum_value}"
                if art.checksum_type and art.checksum_value
                else "no-checksum"
            )
            lines.append(
                f"    - {art.name} [{art.source_kind}] | {size_label} | {chk_label} | {redact_url(art.download_url)}"
            )
        if res.notes:
            lines.append("  Notes:")
            for note in res.notes:
                lines.append(f"    * {note}")
        lines.append("")
    return "\n".join(lines)


def main(
    argv: Sequence[str] | None = None,
    settings: IngestionSettings | None = None,
    client: httpx.Client | None = None,
) -> int:
    args = _parse_args(argv)
    cfg = settings or IngestionSettings()
    target_ids = list(DatasetId) if args.dataset == "all" else [DatasetId(args.dataset)]

    results: list[DatasetDiscoveryResult] = []
    try:
        for dataset_id in target_ids:
            with create_source_adapter(dataset_id, settings=cfg, client=client) as adapter:
                results.append(adapter.discover())
    except IngestionError as exc:
        print(f"Discovery failed: {exc}", file=sys.stderr)
        return 1

    if args.save_manifest:
        mgr = ManifestManager(cfg)
        manifest = mgr.load()
        for res in results:
            mgr.update_from_discovery(manifest, res)
        mgr.save(manifest)

    if args.json:
        payload = [r.model_dump(mode="json") for r in results]
        print(json.dumps(payload, indent=2))
    else:
        print(_format_human(results))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
