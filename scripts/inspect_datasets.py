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

from app.ingestion.inspector import (  # noqa: E402
    inspect_all_datasets,
    inspect_directory,
)


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Memory-safe inventory and schema inspection for ASTRA datasets."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=_REPO_ROOT,
        help="Project root (default: repository root).",
    )
    parser.add_argument("--json", action="store_true", help="Print the JSON report to stdout.")
    parser.add_argument("--output-json", type=Path, default=None, help="Optional JSON report path.")
    parser.add_argument("--output-md", type=Path, default=None, help="Optional Markdown summary path.")
    return parser.parse_args(argv)


def _markdown_summary(report: dict) -> str:
    directory = report["directory"]
    lines = [
        "# ASTRA Dataset Inspection Report",
        "",
        f"- Root: `{directory['root']}`",
        f"- Files: {directory['file_count']}",
        f"- Total bytes: {directory['total_bytes']}",
        f"- Human size: {directory['human_size']}",
        "",
        "## Format counts",
        "",
        "| Format | Count |",
        "| :--- | ---: |",
    ]
    for name, count in directory["format_counts"].items():
        lines.append(f"| `{name}` | {count} |")

    for dataset_name, dataset_report in report["datasets"].items():
        if dataset_report is None:
            continue
        lines.extend(["", f"## {dataset_name}", ""])
        if dataset_name == "esa":
            lines.append(f"- Channel archives: {dataset_report['channel_count']}")
            lines.append(f"- Telecommand archives: {dataset_report['telecommand_count']}")
            lines.append(
                f"- Telecommand distinct schemas: {dataset_report['telecommand_distinct_schema_count']}"
            )
        elif dataset_name == "ops_sat_ad":
            segments = dataset_report["segments"]
            lines.append(f"- segments.csv rows: {segments['row_count'] if segments else 'missing'}")
            dataset = dataset_report["dataset"]
            lines.append(f"- dataset.csv rows: {dataset['row_count'] if dataset else 'missing'}")
            lines.append(f"- Verified channels: {len(dataset_report['verified_channels'])}")
        elif dataset_name == "nasa_smap_msl":
            lines.append(f"- NPY files: {dataset_report['npy_file_count']}")
            if dataset_report["labels"]:
                lines.append(f"- labeled_anomalies.csv rows: {dataset_report['labels']['record_count']}")
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    root = args.root.resolve()
    directory_target = root / "data" if (root / "data").is_dir() else root
    report = {
        "directory": inspect_directory(directory_target).model_dump(mode="json"),
        "datasets": inspect_all_datasets(root),
    }
    encoded = json.dumps(report, indent=2, ensure_ascii=False)

    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(encoded + "\n", encoding="utf-8")
    if args.output_md:
        args.output_md.parent.mkdir(parents=True, exist_ok=True)
        args.output_md.write_text(_markdown_summary(report), encoding="utf-8")
    if args.json:
        print(encoded)
    else:
        directory = report["directory"]
        print(
            f"Root={root} files={directory['file_count']} "
            f"bytes={directory['total_bytes']} human={directory['human_size']}"
        )
        for name, dataset_report in report["datasets"].items():
            if dataset_report is not None:
                print(f"- {name}: inspected")
        if args.output_json:
            print(f"JSON report: {args.output_json}")
        if args.output_md:
            print(f"Markdown summary: {args.output_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
