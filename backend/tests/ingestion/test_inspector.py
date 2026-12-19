from __future__ import annotations

import json
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from app.ingestion.inspector import (
    classify_column_role,
    inspect_csv,
    inspect_directory,
    inspect_json,
    inspect_labeled_anomalies,
    inspect_npy_header,
    inspect_parquet,
    inspect_zipped_dataframe,
)
from app.ingestion.integrity import validate_archive_member_path
from app.ingestion.models import UnsafeArchivePathError


def test_directory_inventory_formats_csv_json_parquet_npy_zip(tmp_path: Path) -> None:
    (tmp_path / "nested").mkdir()
    (tmp_path / "table.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    (tmp_path / "nested" / "data.json").write_text('{"a": 1}', encoding="utf-8")
    pd.DataFrame({"a": [1, 2]}).to_parquet(tmp_path / "table.parquet")
    np.save(tmp_path / "array.npy", np.array([[1.0, 2.0], [3.0, 4.0]]))
    with zipfile.ZipFile(tmp_path / "archive.zip", "w") as zf:
        zf.writestr("inside.txt", "x")

    report = inspect_directory(tmp_path)

    assert report.file_count == 5
    assert report.total_bytes == sum(p.stat().st_size for p in tmp_path.rglob("*") if p.is_file())
    assert report.format_counts["csv"] == 1
    assert report.format_counts["json"] == 1
    assert report.format_counts["parquet"] == 1
    assert report.format_counts["npy"] == 1
    assert report.format_counts["zip"] == 1


def test_csv_chunked_schema_roles_do_not_misclassify_numeric_ids_labels(tmp_path: Path) -> None:
    csv_path = tmp_path / "segments.csv"
    pd.DataFrame(
        {
            "segment": [1, 1, 2, 2],
            "timestamp": ["2022-01-01T00:00:00Z", "2022-01-01T00:00:01Z"] * 2,
            "channel": ["CADC0872"] * 4,
            "value": [1.1, 1.2, 2.1, 2.2],
            "anomaly": [0, 0, 1, 1],
            "train": [1, 1, 0, 0],
            "mean": [1.0, 1.0, 2.0, 2.0],
        }
    ).to_csv(csv_path, index=False)

    result = inspect_csv(csv_path, chunksize=2)

    assert result.row_count == 4
    assert result.column_count == 7
    assert result.null_counts["value"] == 0
    assert result.column_roles["segment"] == "identifier"
    assert result.column_roles["timestamp"] == "timestamp"
    assert result.column_roles["channel"] == "identifier"
    assert result.column_roles["anomaly"] == "label"
    assert result.column_roles["train"] == "label"
    assert result.column_roles["value"] == "telemetry"
    assert classify_column_role("num_values", "int64") == "identifier"


def test_parquet_metadata_only_schema(tmp_path: Path) -> None:
    path = tmp_path / "table.parquet"
    table = pa.table({"timestamp": ["2022-01-01Z", "2022-01-02Z"], "value": [1.5, 2.5], "segment": [1, 2]})
    pq.write_table(table, path)

    result = inspect_parquet(path)

    assert result.num_rows == 2
    assert result.num_row_groups >= 1
    assert set(result.column_names) == {"timestamp", "value", "segment"}
    assert result.schema_arrow is not None


def test_json_object_and_array_metadata(tmp_path: Path) -> None:
    obj = tmp_path / "object.json"
    arr = tmp_path / "array.json"
    obj.write_text(json.dumps({"id": "A", "nested": {"ok": True}, "values": [1, 2]}), encoding="utf-8")
    arr.write_text(json.dumps([{"id": "A", "value": 1}, {"id": "B", "value": 2}]), encoding="utf-8")

    obj_result = inspect_json(obj)
    arr_result = inspect_json(arr)

    assert obj_result.top_level_keys == ["id", "nested", "values"]
    assert obj_result.record_count is None
    assert arr_result.record_count == 2
    assert arr_result.top_level_keys == ["id", "value"]


def test_npy_header_and_labeled_anomalies_duplicates(tmp_path: Path) -> None:
    npy_path = tmp_path / "P-1.npy"
    np.save(npy_path, np.ones((123, 25), dtype=np.float64))

    header = inspect_npy_header(npy_path)
    assert header.shape == (123, 25)
    assert header.dtype == "float64"
    assert header.row_count == 123
    assert header.column_count == 25

    labels = tmp_path / "labeled_anomalies.csv"
    labels.write_text(
        "chan_id,spacecraft,anomaly_sequences,class,num_values\n"
        "P-1,SMAP,\"[[1, 2]]\",[point],100\n"
        "P-2,SMAP,\"[[3, 4]]\",[contextual],200\n"
        "P-2,MSL,\"[[5, 6]]\",[contextual],300\n",
        encoding="utf-8",
    )
    result = inspect_labeled_anomalies(labels)
    assert result.record_count == 3
    assert result.duplicate_chan_ids["P-2"] == 2
    assert result.unlabeled_chan_ids == []


def test_zipped_dataframe_schema_and_zip_slip(tmp_path: Path) -> None:
    frame = pd.DataFrame({"timestamp": pd.date_range("2024-01-01", periods=3, freq="s"), "value": [1.0, 2.0, 3.0]})
    archive = tmp_path / "sample.zip"
    import io

    buffer = io.BytesIO()
    frame.to_pickle(buffer)
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("payload.pkl", buffer.getvalue())

    result = inspect_zipped_dataframe(archive)
    assert result.member_count == 1
    assert result.columns == ["timestamp", "value"]
    assert result.row_count == 3

    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as zf:
        zf.writestr("../../escape.pkl", buffer.getvalue())
    with pytest.raises(UnsafeArchivePathError):
        inspect_zipped_dataframe(evil)
    with pytest.raises(UnsafeArchivePathError):
        validate_archive_member_path("../outside.pkl", tmp_path)


def test_inspect_cli_json(tmp_path: Path) -> None:
    (tmp_path / "data.csv").write_text("segment,value\n1,2\n", encoding="utf-8")
    repo_root = Path(__file__).resolve().parents[3]
    script = repo_root / "scripts" / "inspect_datasets.py"
    completed = subprocess.run(
        [
            str(repo_root / "backend" / ".venv" / "Scripts" / "python.exe"),
            str(script),
            "--root",
            str(tmp_path),
            "--json",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["directory"]["file_count"] == 1
