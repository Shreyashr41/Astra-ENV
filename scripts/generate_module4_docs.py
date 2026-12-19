from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

_ROOT = Path(__file__).resolve().parents[1]
_BACKEND = _ROOT / "backend"
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.ingestion.inspector import inspect_directory, format_bytes  # noqa: E402


DOCS = _ROOT / "docs"
REPORT = json.loads((_ROOT / "data" / "inspection_report.json").read_text(encoding="utf-8"))
MANIFEST = json.loads((_ROOT / "data" / "dataset_manifest.json").read_text(encoding="utf-8"))
ESA = REPORT["datasets"]["esa"]
OPS = REPORT["datasets"]["ops_sat_ad"]
NASA = REPORT["datasets"]["nasa_smap_msl"]


def md_table(headers: list[str], rows: list[list[object]], align: list[str] | None = None) -> str:
    align = align or [":---"] * len(headers)
    out = ["| " + " | ".join(headers) + " |", "| " + " | ".join(align) + " |"]
    for row in rows:
        out.append("| " + " | ".join("" if value is None else str(value) for value in row) + " |")
    return "\n".join(out)


def write_inventory() -> None:
    data_inventory = inspect_directory(_ROOT / "data").model_dump(mode="json")
    esa_inventory = inspect_directory(_ROOT / "data" / "ESA-Mission1").model_dump(mode="json")
    ops_inventory = inspect_directory(_ROOT / "data" / "raw" / "ops_sat_ad").model_dump(mode="json")
    nasa_inventory = inspect_directory(_ROOT / "data" / "raw" / "nasa_smap_msl").model_dump(mode="json")

    esa_artifacts = [f for f in esa_inventory["files"] if f["name"] != ".gitkeep"]
    ops_artifacts = [f for f in ops_inventory["files"] if f["name"] != ".gitkeep"]
    nasa_artifacts = [f for f in nasa_inventory["files"] if f["name"] != ".gitkeep"]
    total_artifact_files = len(esa_artifacts) + len(ops_artifacts) + len(nasa_artifacts)
    total_artifact_bytes = (
        sum(f["size_bytes"] for f in esa_artifacts)
        + sum(f["size_bytes"] for f in ops_artifacts)
        + sum(f["size_bytes"] for f in nasa_artifacts)
    )

    gitkeep_files = [f for f in data_inventory["files"] if f["name"] == ".gitkeep"]
    raw_dataset_gitkeeps = [
        f
        for f in gitkeep_files
        if f["relative_path"]
        in {
            "data/raw/esa/.gitkeep",
            "data/raw/ops_sat_ad/.gitkeep",
            "data/raw/nasa_smap_msl/.gitkeep",
            "raw/esa/.gitkeep",
            "raw/ops_sat_ad/.gitkeep",
            "raw/nasa_smap_msl/.gitkeep",
        }
    ]
    tracking_names = {
        "dataset_manifest.json",
        "DATASET_MANIFEST.md",
        "inspection_report.json",
        "inspection_report.md",
    }
    tracking_files = [f for f in data_inventory["files"] if f["relative_path"] in tracking_names]

    rows = [
        ["ESA Mission 1", "data/ESA-Mission1", len(esa_artifacts), esa_inventory["total_bytes"], esa_inventory["human_size"], "`partial`", "pre-extracted; Missions 2 & 3 excluded"],
        ["OPS-SAT-AD", "data/raw/ops_sat_ad", len(ops_artifacts), ops_inventory["total_bytes"], ops_inventory["human_size"], "`verified`", "segments.csv + dataset.csv (excluding 1 `.gitkeep`)"],
        ["NASA SMAP/MSL", "data/raw/nasa_smap_msl", len(nasa_artifacts), nasa_inventory["total_bytes"], nasa_inventory["human_size"], "`verified`", "labels, archive, extracted data (excluding 1 `.gitkeep`)"],
        ["**Total dataset artifacts**", "`data/`", f"**{total_artifact_files:,}**", total_artifact_bytes, format_bytes(total_artifact_bytes), "—", "excludes `.gitkeep` placeholders and tracking files"],
    ]
    format_rows = [[name, str(count)] for name, count in sorted(data_inventory["format_counts"].items())]

    text = [
        "# Dataset Inventory",
        "",
        "## Scope and manifest status",
        "",
        "This inventory is observed locally from `data/`. Status and manifest values are checked against "
        "`data/dataset_manifest.json` and `data/DATASET_MANIFEST.md`.",
        "",
        md_table(["Dataset", "Local path", "Artifact files", "Bytes", "Human size", "Manifest status", "Notes"], rows),
        "",
        "ESA Mission 1 is locally pre-extracted at `data/ESA-Mission1/`. ESA Missions 2 and 3 are excluded.",
        "",
        "## Placeholder and tracking files (separate from dataset artifacts)",
        "",
        f"- **Dataset artifact files (excluding `.gitkeep` and tracking files):** {total_artifact_files:,} "
        f"(ESA `{len(esa_artifacts)}`, OPS-SAT-AD `{len(ops_artifacts)}`, NASA `{len(nasa_artifacts)}`)",
        f"- **`.gitkeep` placeholders:** {data_inventory['empty_file_count']} zero-byte files under `data/raw/{{esa,ops_sat_ad,nasa_smap_msl}}/.gitkeep` "
        f"({len(gitkeep_files)} `.gitkeep` files total under `data/`, including 5-byte placeholders at `data/raw/.gitkeep`, `data/processed/.gitkeep`, and `data/samples/.gitkeep`)",
        f"- **Manifest and inspection tracking files at `data/` root:** {len(tracking_files)} "
        f"(`dataset_manifest.json`, `DATASET_MANIFEST.md`, `inspection_report.json`, `inspection_report.md`)",
        "",
        "## Full `data/` directory breakdown (all files)",
        "",
        f"- Total files under `data/`: {data_inventory['file_count']}",
        f"- Total bytes under `data/`: {data_inventory['total_bytes']} ({data_inventory['human_size']})",
        f"- Empty files (0 B): {data_inventory['empty_file_count']}",
        f"- Non-empty files: {data_inventory['non_empty_file_count']}",
        "",
        md_table(["Format", "Count"], format_rows),
        "",
        "## ESA Mission 1 directory layout",
        "",
        "- Root metadata CSVs: 4",
        "- Telemetry channel ZIP archives: 76",
        "- Telecommand ZIP archives: 698",
        f"- Total ESA artifact files: {len(esa_artifacts)}",
        f"- Total ESA bytes: {esa_inventory['total_bytes']} ({esa_inventory['human_size']})",
        "",
        "## OPS-SAT-AD",
        "",
        "- `data/raw/ops_sat_ad/segments.csv`: 17,970,946 B",
        "- `data/raw/ops_sat_ad/dataset.csv`: 507,568 B",
        f"- Artifact files: {len(ops_artifacts)} (plus 1 zero-byte `.gitkeep`)",
        "- Manifest status: `verified`",
        "",
        "## NASA SMAP/MSL",
        "",
        "- Top-level `labeled_anomalies.csv`: 3,956 B",
        "- Kaggle ZIP: 86,004,011 B",
        "- Downloaded/verified manifest total: 86,007,967 B",
        f"- Extracted on-disk total: {nasa_inventory['total_bytes']:,} B ({nasa_inventory['human_size']})",
        "- Extracted `train/*.npy`: 82",
        "- Extracted `test/*.npy`: 82",
        f"- Artifact files: {len(nasa_artifacts)} (plus 1 zero-byte `.gitkeep`)",
        "- Legacy `2018-05-19_15.00.10/` output tree (247 files) is retained under `extracted/data/data/`",
        "",
        "## Manifest cross-check",
        "",
        md_table(
            ["Dataset", "Manifest status", "Downloaded bytes", "Expected bytes"],
            [
                ["ESA", MANIFEST["datasets"]["esa"]["status"], str(MANIFEST["datasets"]["esa"]["downloaded_bytes"]), "unknown"],
                ["OPS-SAT-AD", MANIFEST["datasets"]["ops_sat_ad"]["status"], str(MANIFEST["datasets"]["ops_sat_ad"]["downloaded_bytes"]), str(MANIFEST["datasets"]["ops_sat_ad"]["expected_total_bytes"])],
                ["NASA SMAP/MSL", MANIFEST["datasets"]["nasa_smap_msl"]["status"], str(MANIFEST["datasets"]["nasa_smap_msl"]["downloaded_bytes"]), str(MANIFEST["datasets"]["nasa_smap_msl"]["expected_total_bytes"])],
            ],
        ),
    ]
    (DOCS / "DATASET_INVENTORY.md").write_text("\n".join(text) + "\n", encoding="utf-8")


def write_esa() -> None:
    channels_csv = pd.read_csv(_ROOT / "data" / "ESA-Mission1" / "channels.csv")
    labels_csv = pd.read_csv(_ROOT / "data" / "ESA-Mission1" / "labels.csv")
    anomaly_csv = pd.read_csv(_ROOT / "data" / "ESA-Mission1" / "anomaly_types.csv")
    telecommands_csv = pd.read_csv(_ROOT / "data" / "ESA-Mission1" / "telecommands.csv")
    channel_meta = {row["Channel"]: row for _, row in channels_csv.iterrows()}
    label_counts = labels_csv["Channel"].value_counts().to_dict()
    anomaly_nulls = ESA["root_csvs"]["anomaly_types.csv"]["null_counts"]
    comm_gap_count = int((anomaly_csv["Category"] == "Communication Gap").sum())
    rows: list[list[object]] = []
    for item in ESA["channels"]:
        name = Path(item["relative_path"]).stem
        meta = channel_meta.get(name)
        rel = item["relative_path"]
        dtype = item["dtypes"].get(name, "")
        label_count = label_counts.get(name, 0)
        rows.append([
            name,
            rel,
            "ZIP/pickle",
            1,
            name,
            dtype,
            item["row_count"],
            item["min_ts"],
            item["max_ts"],
            "DatetimeIndex",
            "timezone-naive",
            "monotonic, 0 duplicate timestamps",
            meta["Subsystem"] if meta is not None else "",
            meta["Physical Unit"] if meta is not None else "",
            meta["Group"] if meta is not None else "",
            meta["Target"] if meta is not None else "",
            label_count,
        ])

    root_rows = []
    for name, item in ESA["root_csvs"].items():
        root_rows.append([name, item["relative_path"], "CSV", item["column_count"], ", ".join(item["columns"]), ", ".join(f"{k}: {v}" for k, v in item["dtypes"].items()), item["row_count"]])

    text = [
        "# ESA Mission 1 Dataset Schema",
        "",
        "## Root CSV files",
        "",
        md_table(["Filename", "Relative path", "Format", "Columns", "Column names", "Dtypes", "Rows"], root_rows),
        "",
        "## `channels.csv` metadata",
        "",
        f"- Rows: {len(channels_csv)}",
        f"- Target=YES: {int((channels_csv['Target'] == 'YES').sum())}",
        f"- Target=NO: {int((channels_csv['Target'] == 'NO').sum())}",
        f"- Subsystems: {len(channels_csv['Subsystem'].unique())}",
        f"- Groups: {sorted(int(v) for v in channels_csv['Group'].unique())}",
        "",
        "## All 76 telemetry channel ZIP files",
        "",
        md_table(
            ["Channel", "Relative path", "Format", "Column count", "Column name", "Dtype", "Rows", "Min timestamp", "Max timestamp", "Index", "Timezone", "Index checks", "Subsystem", "Physical unit", "Group", "Target", "Label rows"],
            rows,
        ),
        "",
        "All 76 archives contain a timezone-naive `DatetimeIndex`; no archive has duplicate timestamps and every index is monotonically increasing.",
        f"Combined telemetry record count: {sum(item['row_count'] for item in ESA['channels'])}.",
        "",
        "## Label and annotation relationship",
        "",
        f"- `labels.csv`: {len(labels_csv)} rows",
        f"- `anomaly_types.csv`: {len(anomaly_csv)} rows",
        f"- `anomaly_types.csv` null counts: `Dimensionality`: {anomaly_nulls['Dimensionality']} nulls, `Locality`: {anomaly_nulls['Locality']} nulls, `Length`: {anomaly_nulls['Length']} nulls (all {comm_gap_count} `Communication Gap` events).",
        "- `labels.csv` links `Channel` to `ID`; `StartTime` and `EndTime` are `Z`-suffixed label timestamps.",
        "- `anomaly_types.csv` links `ID` to `Class`, `Subclass`, `Category`, `Dimensionality`, `Locality`, and `Length`.",
        "- The channel table's `Target=YES/NO` flag is separate from the anomaly label relationship.",
        "",
        "## Telecommand schema",
        "",
        f"- Telecommand ZIP archives inspected: {ESA['telecommand_count']}",
        f"- Telecommand distinct structural schemas: {ESA['telecommand_distinct_schema_count']}",
        f"- Telecommand root CSV rows: {len(telecommands_csv)}",
        f"- Root CSV columns: {', '.join(telecommands_csv.columns)}",
        f"- Sequential inspection time: {ESA['telecommand_inspection_seconds']} seconds",
        "- Each telecommand archive is represented by an independently named one-column series (for example `telecommand_1` through `telecommand_698`).",
        "- Observed telecommand values are one-hot indicator data: `uint8` dtype with a timezone-naive `DatetimeIndex`.",
        "- No telecommand archive inspection returned an unsafe path or pickle opcode error.",
        "- `telecommands.csv` contains `Telecommand` and `Priority`; Priority is an integer metadata column.",
        "- Metadata caveats are dataset-level: communication-gap and rare-event annotations are not channel CSV telemetry columns, and channel metadata with `Target=NO` must not be inferred as target telemetry.",
        "",
        f"All {ESA['telecommand_count']} telecommand archives share 1 structural schema (1-column `uint8` + timezone-naive `DatetimeIndex`), differing only in indicator column name (`telecommand_1`..`telecommand_698`).",
    ]
    (DOCS / "DATASET_SCHEMA_ESA.md").write_text("\n".join(text) + "\n", encoding="utf-8")


def write_ops() -> None:
    seg = OPS["segments"]
    dataset = OPS["dataset"]
    seg_rows = [[name, seg["dtypes"][name], seg["column_roles"][name]] for name in seg["columns"]]
    dataset_rows = [[name, dataset["dtypes"][name], dataset["column_roles"][name]] for name in dataset["columns"]]
    seg_sampling = OPS["segment_sampling_counts"]
    seg_labels = OPS["segment_label_counts"]
    ds_sampling = OPS["dataset_sampling_rates"]
    ds_splits = OPS["dataset_split_counts"]

    text = [
        "# OPS-SAT-AD Dataset Schema",
        "",
        "## `segments.csv`",
        "",
        f"- Relative path: `{seg['relative_path']}`",
        "- Format: CSV",
        f"- Column count: {seg['column_count']}",
        f"- Record count: {seg['row_count']}",
        f"- Min timestamp: {seg['min_timestamp']}",
        f"- Max timestamp: {seg['max_timestamp']}",
        f"- Verified channels: {', '.join(OPS['verified_channels'])}",
        f"- Distinct segment count: {OPS['distinct_segment_count']}",
        f"- Sampling rates observed: {', '.join(OPS['sampling_rates'])}",
        "",
        md_table(["Column", "Dtype", "Classification"], seg_rows),
        "",
        "## `dataset.csv`",
        "",
        f"- Relative path: `{dataset['relative_path']}`",
        "- Format: CSV",
        f"- Column count: {dataset['column_count']}",
        f"- Record count: {dataset['row_count']}",
        "",
        md_table(["Column", "Dtype", "Classification"], dataset_rows),
        "",
        "## Splits and sampling",
        "",
        f"- `segments.csv` sampling counts: `sampling=1` ({seg_sampling.get('1', 0):,} rows) and `sampling=5` ({seg_sampling.get('5', 0):,} rows), with `Z`-suffixed UTC timestamps (multi-rate stream, not 1-second-only).",
        f"- `segments.csv` `label` counts: `a2` ({seg_labels.get('a2', 0):,}), `a3` ({seg_labels.get('a3', 0):,}), `a4` ({seg_labels.get('a4', 0):,}), `anomaly` ({seg_labels.get('anomaly', 0):,}).",
        f"- `segments.csv` train/anomaly values: {json.dumps(OPS['segment_row_split_counts'], sort_keys=True)}",
        f"- `dataset.csv` sampling counts: `sampling=5` ({ds_sampling.get('5', 0):,} rows) and `sampling=1` ({ds_sampling.get('1', 0):,} rows).",
        f"- `dataset.csv` `train` counts: {ds_splits['train'].get('1', 0):,} train (`1`) / {ds_splits['train'].get('0', 0):,} test (`0`).",
        f"- `dataset.csv` `anomaly` counts: {ds_splits['anomaly'].get('1', 0):,} anomaly (`1`) / {ds_splits['anomaly'].get('0', 0):,} nominal (`0`).",
        f"- `dataset.csv` 2x2 `train` x `anomaly` crosstab: `train_1_anomaly_0`={ds_splits['crosstab'].get('train_1_anomaly_0', 0):,}, "
        f"`train_1_anomaly_1`={ds_splits['crosstab'].get('train_1_anomaly_1', 0):,}, "
        f"`train_0_anomaly_0`={ds_splits['crosstab'].get('train_0_anomaly_0', 0):,}, "
        f"`train_0_anomaly_1`={ds_splits['crosstab'].get('train_0_anomaly_1', 0):,}.",
        "",
        "## Paper-vs-file discrepancies",
        "",
        "- `segments.csv` contains **both** string `label` (`a2`, `a3`, `a4`, `anomaly`) and binary `anomaly` (`0`/`1`), whereas `dataset.csv` uses binary `anomaly` (`0`/`1`) without `label`.",
        "- Numeric `segment`, `sampling`, `train`, and `anomaly` columns are identifiers/metadata/split labels, not telemetry channels.",
        "- `value` in `segments.csv` is the raw telemetry measurement; `dataset.csv` columns `duration` through `var_div_len` are `engineered_feature` summary columns, not raw telemetry streams.",
    ]
    (DOCS / "DATASET_SCHEMA_OPS_SAT_AD.md").write_text("\n".join(text) + "\n", encoding="utf-8")


def write_nasa() -> None:
    npy = NASA["npy_files"]
    shape_counts = Counter((tuple(item["shape"]), item["dtype"]) for item in npy)
    split_counts = Counter(item["split"] for item in npy)
    smap = [item for item in npy if item["shape"][1] == 25]
    msl = [item for item in npy if item["shape"][1] == 55]
    rows = [
        [
            item["split"],
            item["relative_path"],
            item["shape"][0],
            item["shape"][1],
            item["dtype"],
            "col 0 scalar telemetry",
            "cols 1..N-1 one-hot command features",
        ]
        for item in npy
    ]

    label = NASA["labels"]
    labels_df = pd.read_csv(_ROOT / "data" / "raw" / "nasa_smap_msl" / "labeled_anomalies.csv")
    unique_by_spacecraft = labels_df.groupby("spacecraft")["chan_id"].nunique().to_dict()
    p2_matches = labels_df[labels_df["chan_id"] == "P-2"]
    p2_details = "; ".join(
        f"line {int(idx) + 2}: spacecraft={row['spacecraft']}, anomaly_sequences={row['anomaly_sequences']}, class={row['class']}, num_values={row['num_values']}"
        for idx, row in p2_matches.iterrows()
    )

    legacy_files = NASA["legacy_2018_output_files"]
    h5_count = sum(1 for p in legacy_files if p.endswith(".h5"))
    smoothed_count = sum(1 for p in legacy_files if "/smoothed_errors/" in p and p.endswith(".npy"))
    yhat_count = sum(1 for p in legacy_files if "/y_hat/" in p and p.endswith(".npy"))
    log_count = sum(1 for p in legacy_files if p.endswith(".log"))

    text = [
        "# NASA SMAP/MSL Dataset Schema",
        "",
        "## `labeled_anomalies.csv`",
        "",
        f"- Relative path: `{label['relative_path']}`",
        "- Format: CSV",
        f"- Record count: {label['record_count']} rows covering {len(label['labeled_chan_ids'])} unique `chan_id`s "
        f"({unique_by_spacecraft.get('SMAP', 0)} unique SMAP + {unique_by_spacecraft.get('MSL', 0)} unique MSL, plus duplicate SMAP `P-2`)",
        f"- Column count: {label['column_count']}",
        f"- Column names: {', '.join(label['columns'])}",
        f"- Dtypes: {', '.join(f'{k}: {v}' for k, v in label['dtypes'].items())}",
        f"- Duplicate `P-2` rows: {label['duplicate_chan_ids'].get('P-2', 0)}",
        f"- Unlabeled channel `T-10`: {'present' if 'T-10' in label['unlabeled_chan_ids'] else 'absent'} (55 columns in `train/` and `test/`)",
        f"- **Observed `P-2` truth:** both `P-2` rows have `spacecraft == SMAP` ({p2_details}) and must be kept distinct rather than deduplicated by `chan_id`.",
        "- `train/` and `test/` contain 82 `.npy` files each (the 81 labeled `chan_id`s plus unlabeled `T-10`, which has 55 columns).",
        "- `class` values use unquoted/upstream textual forms such as `[contextual, contextual]`.",
        "",
        "## All 164 telemetry `.npy` files",
        "",
        f"- Train files: {split_counts['train']}",
        f"- Test files: {split_counts['test']}",
        f"- SMAP-shaped 25-column files: {len(smap)}",
        f"- MSL-shaped 55-column files: {len(msl)}",
        "- Exact layout: column `0` is scalar telemetry; columns `1..N-1` are one-hot command features.",
        "- No timestamps are stored in these arrays.",
        "",
        md_table(["Split", "Relative path", "Rows", "Columns", "Dtype", "Column 0", "Columns 1..N-1"], rows),
        "",
        "## Shape verification",
        "",
        md_table(
            ["Shape", "Dtype", "File count"],
            [[list(shape), dtype, str(count)] for (shape, dtype), count in sorted(shape_counts.items(), key=lambda x: str(x[0]))],
        ),
        "",
        "## Legacy extracted outputs",
        "",
        "- Legacy output directory: `data/raw/nasa_smap_msl/extracted/data/data/2018-05-19_15.00.10/`",
        f"- Legacy/non-primary files observed: {len(legacy_files)} ({h5_count} `.h5` models + {smoothed_count} `smoothed_errors/*.npy` + {yhat_count} `y_hat/*.npy` + {log_count} `params.log`)",
        "- This directory contains model `.h5` files and derived output artifacts; it is separate from the 164 primary `train/test/*.npy` arrays.",
        "",
        "## Caveats",
        "",
        "- The upstream source arrays are pre-scaled; this module does not alter or infer normalization.",
        "- The `.npy` shapes and dtypes above were read from headers only, with no full-array allocation.",
    ]
    (DOCS / "DATASET_SCHEMA_NASA_SMAP_MSL.md").write_text("\n".join(text) + "\n", encoding="utf-8")


def write_comparison() -> None:
    esa_bytes = MANIFEST["datasets"]["esa"]["downloaded_bytes"]
    ops_bytes = MANIFEST["datasets"]["ops_sat_ad"]["downloaded_bytes"]
    nasa_manifest_bytes = MANIFEST["datasets"]["nasa_smap_msl"]["downloaded_bytes"]
    nasa_disk_bytes = inspect_directory(_ROOT / "data" / "raw" / "nasa_smap_msl").total_bytes
    rows = [
        ["ESA Mission 1", "ESA/ESA-ADB", "Root CSV + 76/698 ZIP/pickle archives", "76 telemetry channels", "Timezone-naive `DatetimeIndex`", "Irregular/mission timestamp samples", "labels.csv + anomaly_types.csv", "ID, Channel, StartTime/EndTime, Class/Subclass", f"{esa_bytes:,} B on disk", "76 target/non-target channels; 698 one-hot telecommand indicators", "Partial; Missions 2/3 excluded"],
        ["OPS-SAT-AD", "OPSSAT-AD / Zenodo", "CSV", "9 channel streams", "UTC `Z` timestamp column", "`sampling=1` and `5` observed; multi-rate with gaps/duplicates", "`anomaly` and `train` columns (`segments.csv` also has `label`)", "Column flags and 2,123 engineered segment rows", f"{ops_bytes:,} B", "Raw 303,493-row multi-rate stream plus 23-column engineered `dataset.csv`", "Paper/file `label` vs `anomaly` difference (`segments.csv` has both; `dataset.csv` has `anomaly` only)"],
        ["NASA SMAP/MSL", "SMAP/MSL / Kaggle mirror", ".npy + label CSV + extracted legacy artifacts", "82 channels (81 labeled + T-10 across 164 train/test `.npy` files)", "No timestamps in arrays", "Source-array row sequence; no timestamp sampling", "`labeled_anomalies.csv` (82 rows, 81 unique `chan_id`s)", "Channel ID, spacecraft, anomaly intervals, class", f"{nasa_manifest_bytes:,} B verified manifest / {nasa_disk_bytes:,} B on disk", "SMAP 25 columns; MSL 55 columns; duplicate SMAP P-2 rows and unlabeled T-10", "Pre-scaled arrays; 247 legacy outputs in separate tree"],
    ]
    text = [
        "# Cross-Dataset Comparison",
        "",
        "## Evidence classification",
        "",
        "- **Observed locally:** values, schemas, counts, sizes, and file layouts read from the local data and inspection report.",
        "- **From upstream documentation:** license/source metadata and known dataset purpose only where already present in the manifest.",
        "- **Assumptions / Module 5 mapping notes:** recommended mapping choices, clearly separated from observed facts.",
        "",
        md_table(
            ["Dataset name", "Mission/source", "File formats", "Verified telemetry channel count", "Timestamp availability", "Sampling characteristics", "Label availability", "Annotation format", "Dataset size (B)", "Important structural differences", "Limitations"],
            rows,
        ),
        "",
        "## Structural analysis",
        "",
        "- ESA provides channel archives plus explicit channel target metadata and interval labels.",
        "- OPS-SAT-AD provides a raw multi-rate 1s/5s stream (`segments.csv`) and a separate engineered segment-feature table (`dataset.csv`).",
        "- NASA provides fixed-width array matrices and interval annotations keyed by channel ID; no time column exists.",
        "",
        "## Module 5 mapping notes",
        "",
        "- ESA mapping: channel archives are telemetry streams; `Target=YES/NO` is metadata and must govern target selection.",
        "- OPS-SAT-AD mapping: `value` is telemetry, `segment`/`channel` are identifiers, `train`/`anomaly`/`label` are split/label columns, and `dataset.csv` engineered columns remain `engineered_feature` metadata.",
        "- NASA mapping: column 0 is scalar telemetry and columns 1..N-1 are command indicators; channel IDs come from filenames and label rows.",
        "- No cleaning, normalization, resampling, imputation, duplicate removal, or ML work is included by this inspection module.",
    ]
    (DOCS / "DATASET_COMPARISON.md").write_text("\n".join(text) + "\n", encoding="utf-8")


def main() -> int:
    DOCS.mkdir(parents=True, exist_ok=True)
    write_inventory()
    write_esa()
    write_ops()
    write_nasa()
    write_comparison()
    print("Generated 5 Module 4 documentation files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
