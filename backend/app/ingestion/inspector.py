from __future__ import annotations

import gc
import io
import json
import os
import pickletools
import statistics
import time
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from app.ingestion.integrity import validate_archive_member_path
from app.ingestion.models import (
    CSVInspectionResult,
    DirectoryInventory,
    FileInventoryEntry,
    JSONInspectionResult,
    NumpyHeaderResult,
    NumpyLabelInspection,
    ParquetInspectionResult,
    UnsafeArchivePathError,
    ZippedDataFrameResult,
)


FORMAT_BY_EXTENSION = {
    ".csv": "csv",
    ".parquet": "parquet",
    ".pq": "parquet",
    ".json": "json",
    ".jsonl": "jsonl",
    ".zip": "zip",
    ".npy": "npy",
    ".npz": "npz",
    ".h5": "hdf5",
    ".hdf5": "hdf5",
    ".pkl": "pickle",
    ".pickle": "pickle",
    ".txt": "text",
}


def format_bytes(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    value = float(size_bytes)
    units = ("KiB", "MiB", "GiB", "TiB")
    unit = "B"
    for unit in units:
        value /= 1024
        if abs(value) < 1024:
            break
    return f"{value:.2f} {unit}"


def detect_format(path: Path) -> str:
    return FORMAT_BY_EXTENSION.get(path.suffix.lower(), "unknown")


def _relative_path(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def inspect_directory(root: Path) -> DirectoryInventory:
    root = root.resolve()
    files: list[FileInventoryEntry] = []
    format_counts: Counter[str] = Counter()
    extension_counts: Counter[str] = Counter()
    empty_count = 0

    for path in sorted((p for p in root.rglob("*") if p.is_file()), key=lambda p: p.as_posix()):
        size = path.stat().st_size
        ext = path.suffix.lower() or "(none)"
        file_format = detect_format(path)
        if size == 0:
            empty_count += 1
        format_counts[file_format] += 1
        extension_counts[ext] += 1
        files.append(
            FileInventoryEntry(
                name=path.name,
                relative_path=_relative_path(path, root),
                size_bytes=size,
                human_size=format_bytes(size),
                extension=ext,
                format=file_format,
                is_empty=size == 0,
            )
        )

    total = sum(item.size_bytes for item in files)
    return DirectoryInventory(
        root=str(root),
        file_count=len(files),
        total_bytes=total,
        human_size=format_bytes(total),
        empty_file_count=empty_count,
        non_empty_file_count=len(files) - empty_count,
        format_counts=dict(sorted(format_counts.items())),
        extension_counts=dict(sorted(extension_counts.items())),
        files=files,
    )


TIMESTAMP_NAMES = ("timestamp", "time", "starttime", "endtime", "datetime", "date")
IDENTIFIER_NAMES = (
    "segment",
    "channel",
    "chan_id",
    "chanid",
    "id",
    "telecommand",
    "label_id",
    "channel_id",
)
LABEL_NAMES = (
    "anomaly",
    "train",
    "label",
    "class",
    "subclass",
    "category",
    "dimensionality",
    "locality",
    "length",
    "anomaly_sequences",
)
METADATA_NAMES = (
    "spacecraft",
    "subsystem",
    "physical unit",
    "physical_unit",
    "group",
    "target",
    "priority",
    "num_values",
)
ENGINEERED_FEATURE_NAMES = (
    "duration",
    "len",
    "mean",
    "var",
    "std",
    "kurtosis",
    "skew",
    "n_peaks",
    "smooth10_n_peaks",
    "smooth20_n_peaks",
    "diff_peaks",
    "diff2_peaks",
    "diff_var",
    "diff2_var",
    "gaps_squared",
    "len_weighted",
    "var_div_duration",
    "var_div_len",
)
ENGINEERED_FEATURE_TOKENS = (
    "duration",
    "len",
    "mean",
    "var",
    "std",
    "kurtosis",
    "skew",
    "peak",
    "smooth",
    "diff",
    "gap",
    "weighted",
)
TELEMETRY_NAMES = (
    "value",
    "telemetry",
)


def classify_column_role(name: str, dtype: str = "", values: Iterable[Any] | None = None) -> str:
    normalized = name.strip().lower().replace("-", "_").replace(" ", "_")
    if normalized.startswith("telecommand_"):
        return "telecommand_indicator"
    if any(token == normalized or normalized.startswith(token) for token in TIMESTAMP_NAMES):
        return "timestamp"
    if normalized in IDENTIFIER_NAMES or normalized.endswith("_id"):
        return "identifier"
    if normalized.startswith("channel_"):
        return "telemetry"
    if normalized in LABEL_NAMES or normalized.startswith("anomaly") or normalized.endswith("_flag"):
        return "label"
    if normalized in METADATA_NAMES:
        return "metadata"
    if normalized in ENGINEERED_FEATURE_NAMES or any(
        token in normalized for token in ENGINEERED_FEATURE_TOKENS
    ):
        return "engineered_feature"
    if any(token in normalized for token in TELEMETRY_NAMES):
        return "telemetry"
    dtype_lower = dtype.lower()
    if dtype_lower.startswith(("datetime", "timestamp")):
        return "timestamp"
    if dtype_lower.startswith(("object", "string", "category")):
        return "metadata"
    return "metadata"


def _normalize_count_key(value: Any) -> str:
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    if isinstance(value, (float, np.floating)) and float(value).is_integer():
        return str(int(value))
    return str(value)


def _inspect_csv_stream(
    path: Path,
    chunksize: int = 50_000,
    root: Path | None = None,
    count_columns: tuple[str, ...] = (),
    crosstab_cols: tuple[str, str] | None = None,
) -> tuple[CSVInspectionResult, dict[str, dict[str, int]], dict[str, int]]:
    path = path.resolve()
    null_counts: Counter[str] = Counter()
    dtypes: dict[str, str] = {}
    columns: list[str] = []
    row_count = 0
    min_timestamp: str | None = None
    max_timestamp: str | None = None
    channels: set[str] = set()
    segments: set[int | str] = set()
    col_value_counters: dict[str, Counter[str]] = {col: Counter() for col in count_columns}
    crosstab_counter: Counter[str] = Counter()

    for chunk in pd.read_csv(path, chunksize=chunksize, encoding="utf-8-sig", low_memory=False):
        if not columns:
            columns = list(chunk.columns)
            dtypes = {str(name): str(dtype) for name, dtype in chunk.dtypes.items()}
        row_count += len(chunk)
        for name in columns:
            null_counts[str(name)] += int(chunk[name].isna().sum())
            role = classify_column_role(name, str(chunk[name].dtype))
            if role == "identifier" and name.lower() in ("channel", "chan_id"):
                channels.update(str(value) for value in chunk[name].dropna().unique())
            elif role == "identifier" and name.lower() == "segment":
                segments.update(
                    int(value) if str(value).replace(".", "", 1).isdigit() and float(value).is_integer() else str(value)
                    for value in chunk[name].dropna().unique()
                )
            elif role == "timestamp":
                parsed = pd.to_datetime(chunk[name], errors="coerce", utc=True)
                if parsed.notna().any():
                    lo = parsed.min()
                    hi = parsed.max()
                    lo_text = lo.isoformat()
                    hi_text = hi.isoformat()
                    min_timestamp = lo_text if min_timestamp is None or lo_text < min_timestamp else min_timestamp
                    max_timestamp = hi_text if max_timestamp is None or hi_text > max_timestamp else max_timestamp

        for col in count_columns:
            if col in chunk:
                for key, count in chunk[col].dropna().value_counts().items():
                    col_value_counters[col][_normalize_count_key(key)] += int(count)

        if crosstab_cols is not None:
            col_a, col_b = crosstab_cols
            if col_a in chunk and col_b in chunk:
                grouped = chunk.dropna(subset=[col_a, col_b]).groupby([col_a, col_b]).size()
                for (val_a, val_b), count in grouped.items():
                    key = f"{col_a}_{_normalize_count_key(val_a)}_{col_b}_{_normalize_count_key(val_b)}"
                    crosstab_counter[key] += int(count)

    roles = {name: classify_column_role(name, dtypes.get(name, "")) for name in columns}
    rel_path = _relative_path(path, root) if root is not None else path.as_posix()
    result = CSVInspectionResult(
        path=str(path),
        relative_path=rel_path,
        column_count=len(columns),
        columns=columns,
        dtypes=dtypes,
        null_counts={name: int(null_counts[name]) for name in columns},
        row_count=row_count,
        column_roles=roles,
        min_timestamp=min_timestamp,
        max_timestamp=max_timestamp,
        distinct_channels=sorted(channels),
        distinct_segments=sorted(segments, key=lambda value: str(value)),
    )
    counts_dict = {
        col: {k: int(v) for k, v in sorted(counter.items())}
        for col, counter in col_value_counters.items()
    }
    crosstab_dict = {k: int(v) for k, v in sorted(crosstab_counter.items())}
    return result, counts_dict, crosstab_dict


def inspect_csv(path: Path, chunksize: int = 50_000, root: Path | None = None) -> CSVInspectionResult:
    result, _, _ = _inspect_csv_stream(path, chunksize=chunksize, root=root)
    return result


def inspect_parquet(path: Path, root: Path | None = None) -> ParquetInspectionResult:
    path = path.resolve()
    parquet_file = pq.ParquetFile(path)
    schema = parquet_file.schema_arrow
    dtypes = {field.name: str(field.type) for field in schema}
    rel_path = _relative_path(path, root) if root is not None else path.as_posix()
    return ParquetInspectionResult(
        path=str(path),
        relative_path=rel_path,
        num_rows=int(parquet_file.metadata.num_rows),
        num_row_groups=int(parquet_file.num_row_groups),
        column_names=list(schema.names),
        dtypes=dtypes,
        schema_arrow=str(schema),
    )


def inspect_json(
    path: Path,
    max_bytes: int = 64 * 1024 * 1024,
    root: Path | None = None,
) -> JSONInspectionResult:
    path = path.resolve()
    size = path.stat().st_size
    truncated = size > max_bytes
    rel_path = _relative_path(path, root) if root is not None else path.as_posix()
    with path.open("rb") as handle:
        if truncated:
            raw_text = handle.read(max_bytes).decode("utf-8-sig", errors="replace")
            try:
                payload = json.loads(raw_text)
            except json.JSONDecodeError:
                return JSONInspectionResult(
                    path=str(path),
                    relative_path=rel_path,
                    top_level_type="truncated_partial",
                    top_level_keys=[],
                    nested_key_types={},
                    record_count=None,
                    truncated=True,
                )
        else:
            payload = json.loads(handle.read().decode("utf-8-sig"))

    if isinstance(payload, dict):
        top_type = "object"
        keys = list(payload.keys())
        nested: dict[str, str] = {str(key): type(value).__name__ for key, value in payload.items()}
        record_count = None
    elif isinstance(payload, list):
        top_type = "array"
        key_types: dict[str, set[str]] = {}
        for record in payload[:10_000] if len(payload) > 10_000 else payload:
            if isinstance(record, dict):
                for key, value in record.items():
                    key_types.setdefault(str(key), set()).add(type(value).__name__)
        keys = sorted(key_types)
        nested = {key: "|".join(sorted(types)) for key, types in sorted(key_types.items())}
        record_count = len(payload)
    else:
        top_type = type(payload).__name__
        keys = []
        nested = {}
        record_count = None

    return JSONInspectionResult(
        path=str(path),
        relative_path=rel_path,
        top_level_type=top_type,
        top_level_keys=keys,
        nested_key_types=nested,
        record_count=record_count,
        truncated=truncated,
    )


def inspect_npy_header(path: Path, root: Path | None = None) -> NumpyHeaderResult:
    path = path.resolve()
    with path.open("rb") as handle:
        version = np.lib.format.read_magic(handle)
        if hasattr(np.lib.format, "read_array_header_1_0") and version == (1, 0):
            shape, fortran, dtype = np.lib.format.read_array_header_1_0(handle)
        elif version == (2, 0) and hasattr(np.lib.format, "read_array_header_2_0"):
            shape, fortran, dtype = np.lib.format.read_array_header_2_0(handle)
        elif hasattr(np.lib.format, "read_array_header"):
            shape, fortran, dtype = np.lib.format.read_array_header(handle, version)
        elif version == (1, 0) and hasattr(np.lib.format, "_read_array_header_1_0"):
            shape, fortran, dtype = np.lib.format._read_array_header_1_0(handle)
        else:
            shape, fortran, dtype = np.lib.format._read_array_header(handle, version)
    shape_tuple = tuple(int(value) for value in shape)
    row_count = shape_tuple[0] if shape_tuple else None
    column_count = shape_tuple[1] if len(shape_tuple) >= 2 else None
    rel_path = _relative_path(path, root) if root is not None else path.as_posix()
    return NumpyHeaderResult(
        path=str(path),
        relative_path=rel_path,
        shape=shape_tuple,
        dtype=str(dtype),
        row_count=row_count,
        column_count=column_count,
        fortran_order=bool(fortran),
    )


def inspect_labeled_anomalies(
    path: Path,
    dataset_root: Path | None = None,
    root: Path | None = None,
) -> NumpyLabelInspection:
    path = path.resolve()
    frame = pd.read_csv(path)
    duplicates = Counter(str(value) for value in frame["chan_id"].dropna()) if "chan_id" in frame else Counter()
    duplicate_counts = {chan_id: count for chan_id, count in duplicates.items() if count > 1}
    labeled_ids = set(str(value) for value in frame["chan_id"].dropna()) if "chan_id" in frame else set()
    unlabeled: list[str] = []
    if dataset_root is not None:
        found_ids: set[str] = set()
        for split in ("train", "test"):
            split_dir = dataset_root / split
            if split_dir.is_dir():
                found_ids.update(npy_path.stem for npy_path in split_dir.glob("*.npy"))
        unlabeled = sorted(found_ids - labeled_ids)

    rel_path = _relative_path(path, root) if root is not None else path.as_posix()
    return NumpyLabelInspection(
        path=str(path),
        relative_path=rel_path,
        record_count=len(frame),
        column_count=len(frame.columns),
        columns=list(frame.columns),
        dtypes={str(name): str(dtype) for name, dtype in frame.dtypes.items()},
        duplicate_chan_ids=duplicate_counts,
        unlabeled_chan_ids=unlabeled,
        labeled_chan_ids=sorted(labeled_ids),
    )


def _verify_pickle_payload(payload: bytes) -> None:
    if not payload.startswith((b"\x80", b"c", b"(")):
        raise ValueError("Unrecognized pickle payload prefix")
    saw_stop = False
    for opcode, _arg, _pos in pickletools.genops(payload):
        if opcode.name == "STOP":
            saw_stop = True
            break
    if not saw_stop:
        raise ValueError("Pickle payload has no STOP opcode")


def inspect_zipped_dataframe(
    archive_path: Path,
    max_member_bytes: int = 512 * 1024 * 1024,
    root: Path | None = None,
) -> ZippedDataFrameResult:
    archive_path = archive_path.resolve()
    with zipfile.ZipFile(archive_path, "r") as zf:
        members = zf.infolist()
        unsafe: list[str] = []
        for member in members:
            if (member.external_attr >> 16) & 0o170000 == 0o120000:
                unsafe.append(member.filename)
                continue
            try:
                validate_archive_member_path(member.filename, archive_path.parent)
            except UnsafeArchivePathError:
                unsafe.append(member.filename)
        if unsafe:
            raise UnsafeArchivePathError(f"Unsafe archive paths detected: {unsafe}")

        sample_members = [member.filename for member in members[:20]]
        frame: pd.DataFrame | None = None
        selected_member: str | None = None
        for member in members:
            if member.is_dir():
                continue
            if member.file_size > max_member_bytes:
                continue
            with zf.open(member, "r") as handle:
                payload = handle.read(max_member_bytes + 1)
            if not payload or len(payload) > max_member_bytes:
                continue
            try:
                _verify_pickle_payload(payload)
                candidate = pd.read_pickle(io.BytesIO(payload))
            except (ValueError, EOFError, pickletools.PickleException, ModuleNotFoundError, ImportError):
                continue
            if isinstance(candidate, pd.DataFrame):
                frame = candidate
                selected_member = member.filename
                break

    if frame is None:
        raise ValueError("No unambiguous pandas DataFrame member found in ZIP archive")

    index_type = type(frame.index).__name__
    index_tz = str(frame.index.tz) if isinstance(frame.index, pd.DatetimeIndex) and frame.index.tz is not None else None
    min_ts = None
    max_ts = None
    if isinstance(frame.index, pd.DatetimeIndex):
        min_ts = frame.index.min().isoformat() if len(frame.index) else None
        max_ts = frame.index.max().isoformat() if len(frame.index) else None

    duplicate_count = int(frame.index.duplicated().sum()) if len(frame) else 0
    null_counts = {str(name): int(frame[name].isna().sum()) for name in frame.columns}
    numeric = [str(name) for name in frame.select_dtypes(include=[np.number]).columns]
    categorical = [
        str(name) for name in frame.select_dtypes(include=["object", "category", "string", "bool"]).columns
    ]
    roles = {str(name): classify_column_role(str(name), str(frame[name].dtype)) for name in frame.columns}
    rel_path = _relative_path(archive_path, root) if root is not None else archive_path.as_posix()
    result = ZippedDataFrameResult(
        archive_path=str(archive_path),
        relative_path=rel_path,
        member_count=len(members),
        sample_members=sample_members,
        columns=[str(name) for name in frame.columns],
        dtypes={str(name): str(dtype) for name, dtype in frame.dtypes.items()},
        row_count=len(frame),
        column_roles=roles,
        index_type=index_type,
        index_tz=index_tz,
        min_ts=min_ts,
        max_ts=max_ts,
        is_monotonic_increasing=bool(frame.index.is_monotonic_increasing),
        duplicate_timestamps=duplicate_count,
        null_counts=null_counts,
        numeric_columns=numeric,
        categorical_columns=categorical,
        unsafe_members=unsafe,
    )
    del frame
    gc.collect()
    return result


def inspect_ops_sat_ad(root: Path, project_root: Path | None = None) -> dict[str, Any]:
    root = root.resolve()
    rel_root = project_root.resolve() if project_root is not None else root
    segments_path = root / "segments.csv"
    dataset_path = root / "dataset.csv"

    segments: CSVInspectionResult | None = None
    sampling_rates: list[str] = []
    segment_sampling_counts: dict[str, int] = {}
    segment_label_counts: dict[str, int] = {}
    channels: list[str] = []
    distinct_segment_count = 0
    train_counts: dict[str, int] = {}
    anomaly_counts: dict[str, int] = {}
    if segments_path.is_file():
        segments, seg_counts, _ = _inspect_csv_stream(
            segments_path,
            root=rel_root,
            count_columns=("sampling", "train", "anomaly", "label"),
        )
        channels = segments.distinct_channels
        distinct_segment_count = len(segments.distinct_segments)
        segment_sampling_counts = seg_counts.get("sampling", {})
        sampling_rates = sorted(segment_sampling_counts.keys())
        segment_label_counts = seg_counts.get("label", {})
        train_counts = seg_counts.get("train", {})
        anomaly_counts = seg_counts.get("anomaly", {})

    dataset: CSVInspectionResult | None = None
    dataset_sampling_rates: dict[str, int] = {}
    dataset_split_counts: dict[str, Any] = {
        "train": {},
        "anomaly": {},
        "crosstab": {},
    }
    if dataset_path.is_file():
        dataset, ds_counts, ds_crosstab = _inspect_csv_stream(
            dataset_path,
            root=rel_root,
            count_columns=("sampling", "train", "anomaly"),
            crosstab_cols=("train", "anomaly"),
        )
        dataset_sampling_rates = ds_counts.get("sampling", {})
        dataset_split_counts = {
            "train": ds_counts.get("train", {}),
            "anomaly": ds_counts.get("anomaly", {}),
            "crosstab": ds_crosstab,
        }

    return {
        "segments": segments.model_dump(mode="json") if segments else None,
        "dataset": dataset.model_dump(mode="json") if dataset else None,
        "verified_channels": channels,
        "distinct_segment_count": distinct_segment_count,
        "sampling_rates": sampling_rates,
        "segment_sampling_counts": segment_sampling_counts,
        "segment_label_counts": segment_label_counts,
        "segment_row_split_counts": {
            "train": train_counts,
            "anomaly": anomaly_counts,
        },
        "dataset_sampling_rates": dataset_sampling_rates,
        "dataset_split_counts": dataset_split_counts,
    }


def inspect_nasa_smap_msl(root: Path, project_root: Path | None = None) -> dict[str, Any]:
    root = root.resolve()
    rel_root = project_root.resolve() if project_root is not None else root
    extracted = root / "extracted"
    labels_path = root / "labeled_anomalies.csv"
    if not labels_path.is_file():
        labels_path = extracted / "labeled_anomalies.csv"
    source_data_root = extracted / "data" / "data"
    labels = (
        inspect_labeled_anomalies(labels_path, source_data_root, root=rel_root)
        if labels_path.is_file()
        else None
    )

    npy_files: list[dict[str, Any]] = []
    split_dirs: list[tuple[str, Path]] = []
    for split in ("train", "test"):
        split_root = source_data_root / split
        if split_root.is_dir():
            split_dirs.append((split, split_root))
    for split, split_root in split_dirs:
        for npy_path in sorted(split_root.glob("*.npy")):
            header = inspect_npy_header(npy_path, root=rel_root)
            item = header.model_dump(mode="json")
            item["split"] = split
            npy_files.append(item)

    legacy_root = extracted / "data" / "data" / "2018-05-19_15.00.10"
    legacy_files = (
        [_relative_path(path, rel_root) for path in sorted(legacy_root.rglob("*")) if path.is_file()]
        if legacy_root.is_dir()
        else []
    )
    return {
        "labels": labels.model_dump(mode="json") if labels else None,
        "npy_file_count": len(npy_files),
        "npy_files": npy_files,
        "legacy_2018_output_files": legacy_files,
    }


def inspect_esa_mission1(root: Path, project_root: Path | None = None) -> dict[str, Any]:
    root = root.resolve()
    rel_root = project_root.resolve() if project_root is not None else root
    root_csv_names = ("channels.csv", "labels.csv", "anomaly_types.csv", "telecommands.csv")
    root_csvs = {
        name: inspect_csv(root / name, root=rel_root).model_dump(mode="json")
        for name in root_csv_names
        if (root / name).is_file()
    }

    channels: list[dict[str, Any]] = []
    channels_dir = root / "channels"
    if channels_dir.is_dir():
        for archive_path in sorted(channels_dir.glob("*.zip")):
            started = time.perf_counter()
            try:
                inspection = inspect_zipped_dataframe(archive_path, root=rel_root)
                item = inspection.model_dump(mode="json")
                item["inspection_seconds"] = round(time.perf_counter() - started, 6)
                item["error"] = None
            except UnsafeArchivePathError:
                raise
            except Exception as exc:
                item = {
                    "archive_path": str(archive_path),
                    "relative_path": _relative_path(archive_path, rel_root),
                    "inspection_seconds": round(time.perf_counter() - started, 6),
                    "error": f"{type(exc).__name__}: {exc}",
                }
            channels.append(item)

    telecommands_dir = root / "telecommands"
    telecommand_archives: list[dict[str, Any]] = []
    telecommand_schema_set: set[str] = set()
    telecommand_started = time.perf_counter()
    if telecommands_dir.is_dir():
        for archive_path in sorted(telecommands_dir.glob("*.zip")):
            started = time.perf_counter()
            try:
                inspection = inspect_zipped_dataframe(archive_path, root=rel_root)
                schema_signature = json.dumps(
                    {
                        "dtypes": sorted(inspection.dtypes.values()),
                        "index_type": inspection.index_type,
                        "index_tz": inspection.index_tz,
                    },
                    sort_keys=True,
                )
                telecommand_schema_set.add(schema_signature)
                item = {
                    "relative_path": _relative_path(archive_path, rel_root),
                    "member_count": inspection.member_count,
                    "row_count": inspection.row_count,
                    "columns": inspection.columns,
                    "dtypes": inspection.dtypes,
                    "inspection_seconds": round(time.perf_counter() - started, 6),
                    "error": None,
                }
            except UnsafeArchivePathError:
                raise
            except Exception as exc:
                item = {
                    "relative_path": _relative_path(archive_path, rel_root),
                    "member_count": 0,
                    "row_count": None,
                    "columns": [],
                    "dtypes": {},
                    "inspection_seconds": round(time.perf_counter() - started, 6),
                    "error": f"{type(exc).__name__}: {exc}",
                }
            telecommand_archives.append(item)

    return {
        "root_csvs": root_csvs,
        "channel_count": len(channels),
        "channels": channels,
        "telecommand_count": len(telecommand_archives),
        "telecommand_inspection_seconds": round(time.perf_counter() - telecommand_started, 6),
        "telecommand_distinct_schema_count": len(telecommand_schema_set),
        "telecommands": telecommand_archives,
    }


def inspect_all_datasets(project_root: Path) -> dict[str, Any]:
    project_root = project_root.resolve()
    return {
        "esa": inspect_esa_mission1(project_root / "data" / "ESA-Mission1", project_root=project_root)
        if (project_root / "data" / "ESA-Mission1").is_dir()
        else None,
        "ops_sat_ad": inspect_ops_sat_ad(project_root / "data" / "raw" / "ops_sat_ad", project_root=project_root)
        if (project_root / "data" / "raw" / "ops_sat_ad").is_dir()
        else None,
        "nasa_smap_msl": inspect_nasa_smap_msl(project_root / "data" / "raw" / "nasa_smap_msl", project_root=project_root)
        if (project_root / "data" / "raw" / "nasa_smap_msl").is_dir()
        else None,
    }
