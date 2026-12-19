from __future__ import annotations

import io
import json
import stat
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
    inspect_esa_mission1,
    inspect_json,
    inspect_labeled_anomalies,
    inspect_nasa_smap_msl,
    inspect_npy_header,
    inspect_ops_sat_ad,
    inspect_parquet,
    inspect_zipped_dataframe,
)
from app.ingestion.integrity import validate_archive_member_path
from app.ingestion.manifest import ManifestManager
from app.ingestion.models import ArtifactStatus, DatasetId, DatasetManifest, DatasetManifestEntry, UnsafeArchivePathError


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

    result = inspect_csv(csv_path, chunksize=2, root=tmp_path)

    assert result.relative_path == "segments.csv"
    assert result.row_count == 4
    assert result.column_count == 7
    assert result.null_counts["value"] == 0
    assert result.column_roles["segment"] == "identifier"
    assert result.column_roles["timestamp"] == "timestamp"
    assert result.column_roles["channel"] == "identifier"
    assert result.column_roles["anomaly"] == "label"
    assert result.column_roles["train"] == "label"
    assert result.column_roles["value"] == "telemetry"
    assert result.column_roles["mean"] == "engineered_feature"
    assert classify_column_role("num_values", "int64") == "metadata"
    assert classify_column_role("channel_1", "float32") == "telemetry"
    assert classify_column_role("telemetry", "float64") == "telemetry"
    assert classify_column_role("Length", "object") == "label"

    engineered_cols = [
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
    ]
    for col in engineered_cols:
        assert classify_column_role(col, "float64") == "engineered_feature", col


def test_parquet_metadata_only_schema(tmp_path: Path) -> None:
    path = tmp_path / "table.parquet"
    table = pa.table({"timestamp": ["2022-01-01Z", "2022-01-02Z"], "value": [1.5, 2.5], "segment": [1, 2]})
    pq.write_table(table, path)

    result = inspect_parquet(path, root=tmp_path)

    assert result.relative_path == "table.parquet"
    assert result.num_rows == 2
    assert result.num_row_groups >= 1
    assert set(result.column_names) == {"timestamp", "value", "segment"}
    assert result.schema_arrow is not None


def test_json_object_and_array_metadata(tmp_path: Path) -> None:
    obj = tmp_path / "object.json"
    arr = tmp_path / "array.json"
    obj.write_text(json.dumps({"id": "A", "nested": {"ok": True}, "values": [1, 2]}), encoding="utf-8")
    arr.write_text(json.dumps([{"id": "A", "value": 1}, {"id": "B", "value": 2}]), encoding="utf-8")

    obj_result = inspect_json(obj, root=tmp_path)
    arr_result = inspect_json(arr, root=tmp_path)

    assert obj_result.relative_path == "object.json"
    assert obj_result.top_level_keys == ["id", "nested", "values"]
    assert obj_result.record_count is None
    assert arr_result.record_count == 2
    assert arr_result.top_level_keys == ["id", "value"]


def test_json_oversized_truncated_does_not_crash(tmp_path: Path) -> None:
    big = tmp_path / "oversized.json"
    big.write_text(json.dumps({"id": "A", "payload": "x" * 200}), encoding="utf-8")

    result = inspect_json(big, max_bytes=20, root=tmp_path)

    assert result.truncated is True
    assert result.top_level_type == "truncated_partial"
    assert result.top_level_keys == []
    assert result.nested_key_types == {}
    assert result.record_count is None
    assert result.relative_path == "oversized.json"


def test_npy_header_and_labeled_anomalies_duplicates(tmp_path: Path) -> None:
    npy_path = tmp_path / "P-1.npy"
    np.save(npy_path, np.ones((123, 25), dtype=np.float64))

    header = inspect_npy_header(npy_path, root=tmp_path)
    assert header.relative_path == "P-1.npy"
    assert header.shape == (123, 25)
    assert header.dtype == "float64"
    assert header.row_count == 123
    assert header.column_count == 25

    data_root = tmp_path / "data"
    (data_root / "train").mkdir(parents=True)
    (data_root / "test").mkdir(parents=True)
    np.save(data_root / "train" / "P-1.npy", np.ones((5, 25)))
    np.save(data_root / "train" / "P-2.npy", np.ones((5, 25)))
    np.save(data_root / "test" / "T-10.npy", np.ones((5, 55)))

    labels = tmp_path / "labeled_anomalies.csv"
    labels.write_text(
        "chan_id,spacecraft,anomaly_sequences,class,num_values\n"
        'P-1,SMAP,"[[1, 2]]",[point],100\n'
        'P-2,SMAP,"[[5350, 6575]]",[point],8209\n'
        'P-2,SMAP,"[[5300, 6420]]",[point],8209\n',
        encoding="utf-8",
    )
    result = inspect_labeled_anomalies(labels, dataset_root=data_root, root=tmp_path)
    assert result.relative_path == "labeled_anomalies.csv"
    assert result.record_count == 3
    assert result.duplicate_chan_ids["P-2"] == 2
    assert result.unlabeled_chan_ids == ["T-10"]


def test_nasa_smap_msl_excludes_train_test_from_legacy_files(tmp_path: Path) -> None:
    nasa_root = tmp_path / "data" / "raw" / "nasa_smap_msl"
    data_dir = nasa_root / "extracted" / "data" / "data"
    (data_dir / "train").mkdir(parents=True)
    (data_dir / "test").mkdir(parents=True)
    legacy_dir = data_dir / "2018-05-19_15.00.10" / "models"
    legacy_dir.mkdir(parents=True)

    np.save(data_dir / "train" / "P-1.npy", np.ones((10, 25)))
    np.save(data_dir / "test" / "P-1.npy", np.ones((12, 25)))
    (legacy_dir / "P-1.h5").write_bytes(b"h5")
    (data_dir / "2018-05-19_15.00.10" / "params.log").write_text("ok", encoding="utf-8")

    (nasa_root / "labeled_anomalies.csv").write_text(
        'chan_id,spacecraft,anomaly_sequences,class,num_values\nP-1,SMAP,"[[1, 2]]",[point],12\n',
        encoding="utf-8",
    )

    report = inspect_nasa_smap_msl(nasa_root, project_root=tmp_path)
    assert report["npy_file_count"] == 2
    assert report["legacy_2018_output_files"] == [
        "data/raw/nasa_smap_msl/extracted/data/data/2018-05-19_15.00.10/models/P-1.h5",
        "data/raw/nasa_smap_msl/extracted/data/data/2018-05-19_15.00.10/params.log",
    ]


def test_zipped_dataframe_schema_zip_slip_symlink_and_spoofed_size(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    frame = pd.DataFrame({"timestamp": pd.date_range("2024-01-01", periods=3, freq="s"), "value": [1.0, 2.0, 3.0]})
    archive = tmp_path / "sample.zip"

    buffer = io.BytesIO()
    frame.to_pickle(buffer)
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("payload.pkl", buffer.getvalue())

    result = inspect_zipped_dataframe(archive, root=tmp_path)
    assert result.relative_path == "sample.zip"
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

    # Symlink detection in inspect_zipped_dataframe
    sym_zip = tmp_path / "symlink.zip"
    with zipfile.ZipFile(sym_zip, "w") as zf:
        zinfo = zipfile.ZipInfo("link.pkl")
        zinfo.create_system = 3
        zinfo.external_attr = (stat.S_IFLNK | 0o777) << 16
        zf.writestr(zinfo, "/etc/passwd")
    with pytest.raises(UnsafeArchivePathError):
        inspect_zipped_dataframe(sym_zip)

    # Spoofed member.file_size: member header lies (file_size=10), but stream yields > max_member_bytes
    spoof_zip = tmp_path / "spoof.zip"
    with zipfile.ZipFile(spoof_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("payload.pkl", buffer.getvalue())

    read_sizes: list[int] = []

    class _BoundedStream:
        def __init__(self, data: bytes) -> None:
            self._stream = io.BytesIO(data)

        def __enter__(self) -> _BoundedStream:
            return self

        def __exit__(self, *args: object) -> None:
            self._stream.close()

        def read(self, size: int = -1) -> bytes:
            read_sizes.append(size)
            return self._stream.read(size)

    orig_infolist = zipfile.ZipFile.infolist
    orig_open = zipfile.ZipFile.open

    def _spoof_infolist(self: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
        infos = orig_infolist(self)
        for info in infos:
            info.file_size = 10  # Spoofed small header size
        return infos

    def _spoof_open(self: zipfile.ZipFile, name: str | zipfile.ZipInfo, mode: str = "r", pwd: bytes | None = None):
        if Path(self.filename or "").name == "spoof.zip":
            return _BoundedStream(buffer.getvalue())
        return orig_open(self, name, mode, pwd)

    monkeypatch.setattr(zipfile.ZipFile, "infolist", _spoof_infolist)
    monkeypatch.setattr(zipfile.ZipFile, "open", _spoof_open)

    with pytest.raises(ValueError, match="No unambiguous pandas DataFrame"):
        inspect_zipped_dataframe(spoof_zip, max_member_bytes=50)
    assert read_sizes == [51]


def test_esa_mission1_propagates_unsafe_archive_and_structural_telecommand_schema(tmp_path: Path) -> None:
    esa_root = tmp_path / "data" / "ESA-Mission1"
    (esa_root / "channels").mkdir(parents=True)
    (esa_root / "telecommands").mkdir(parents=True)

    for idx in (1, 2):
        df = pd.DataFrame(
            {f"telecommand_{idx}": pd.Series([0, 1], dtype="uint8")},
            index=pd.date_range("2024-01-01", periods=2, freq="s"),
        )
        buf = io.BytesIO()
        df.to_pickle(buf)
        with zipfile.ZipFile(esa_root / "telecommands" / f"telecommand_{idx}.zip", "w") as zf:
            zf.writestr(f"telecommand_{idx}.pkl", buf.getvalue())

    report = inspect_esa_mission1(esa_root, project_root=tmp_path)
    assert report["telecommand_count"] == 2
    assert report["telecommand_distinct_schema_count"] == 1
    assert report["telecommands"][0]["relative_path"] == "data/ESA-Mission1/telecommands/telecommand_1.zip"

    # Symlink in channel zip must propagate UnsafeArchivePathError, not be swallowed
    with zipfile.ZipFile(esa_root / "channels" / "channel_evil.zip", "w") as zf:
        zinfo = zipfile.ZipInfo("link.pkl")
        zinfo.create_system = 3
        zinfo.external_attr = (stat.S_IFLNK | 0o777) << 16
        zf.writestr(zinfo, "/etc/hosts")

    with pytest.raises(UnsafeArchivePathError):
        inspect_esa_mission1(esa_root, project_root=tmp_path)


def test_ops_sat_ad_split_crosstab_and_sampling(tmp_path: Path) -> None:
    ops_root = tmp_path / "data" / "raw" / "ops_sat_ad"
    ops_root.mkdir(parents=True)
    pd.DataFrame(
        {
            "channel": ["CADC0872", "CADC0872", "CADC0873"],
            "timestamp": ["2022-01-01T00:00:00Z", "2022-01-01T00:00:05Z", "2022-01-01T00:00:06Z"],
            "value": [1.0, 2.0, 3.0],
            "label": ["a2", "anomaly", "a3"],
            "sampling": [1, 5, 1],
            "anomaly": [0, 1, 0],
            "segment": [1, 2, 3],
            "train": [1, 0, 1],
        }
    ).to_csv(ops_root / "segments.csv", index=False)
    pd.DataFrame(
        {
            "segment": [1, 2, 3],
            "anomaly": [0, 1, 1],
            "train": [1, 1, 0],
            "channel": ["CADC0872", "CADC0872", "CADC0873"],
            "sampling": [1, 5, 5],
            "mean": [1.0, 2.0, 3.0],
            "var_div_len": [0.1, 0.2, 0.3],
        }
    ).to_csv(ops_root / "dataset.csv", index=False)

    report = inspect_ops_sat_ad(ops_root, project_root=tmp_path)
    assert report["segments"]["relative_path"] == "data/raw/ops_sat_ad/segments.csv"
    assert report["dataset"]["column_roles"]["mean"] == "engineered_feature"
    assert report["dataset"]["column_roles"]["var_div_len"] == "engineered_feature"
    assert report["segment_label_counts"] == {"a2": 1, "a3": 1, "anomaly": 1}
    assert report["dataset_sampling_rates"] == {"1": 1, "5": 2}
    assert report["dataset_split_counts"] == {
        "train": {"0": 1, "1": 2},
        "anomaly": {"0": 1, "1": 2},
        "crosstab": {"train_0_anomaly_1": 1, "train_1_anomaly_0": 1, "train_1_anomaly_1": 1},
    }


def test_manifest_render_markdown_partial_with_empty_artifacts() -> None:
    mgr = ManifestManager()
    manifest = DatasetManifest(
        datasets={
            DatasetId.ESA: DatasetManifestEntry(
                dataset_id=DatasetId.ESA,
                title="ESA Anomaly Dataset",
                source_url="https://zenodo.org/records/12528696",
                status=ArtifactStatus.PARTIAL,
                downloaded_bytes=12345,
                artifacts=[],
                notes=["Using pre-extracted ESA Mission 1; Missions 2 & 3 excluded."],
            )
        }
    )
    rendered = mgr.render_markdown(manifest)
    assert "_No artifacts downloaded or recorded yet (`not_downloaded`)._" not in rendered.split("## `ops_sat_ad`")[0]
    assert "status: `partial`" in rendered
    assert "Using pre-extracted ESA Mission 1" in rendered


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
