# OPS-SAT-AD Dataset Schema

## `segments.csv`

- Relative path: `data/raw/ops_sat_ad/segments.csv`
- Format: CSV
- Column count: 8
- Record count: 303493
- Min timestamp: 2022-01-04T20:00:50+00:00
- Max timestamp: 2022-06-02T15:10:42+00:00
- Verified channels: CADC0872, CADC0873, CADC0874, CADC0884, CADC0886, CADC0888, CADC0890, CADC0892, CADC0894
- Distinct segment count: 2123
- Sampling rates observed: 1, 5

| Column | Dtype | Classification |
| :--- | :--- | :--- |
| channel | str | identifier |
| timestamp | str | timestamp |
| value | float64 | telemetry |
| label | str | label |
| sampling | int64 | metadata |
| anomaly | int64 | label |
| segment | int64 | identifier |
| train | int64 | label |

## `dataset.csv`

- Relative path: `data/raw/ops_sat_ad/dataset.csv`
- Format: CSV
- Column count: 23
- Record count: 2123

| Column | Dtype | Classification |
| :--- | :--- | :--- |
| segment | int64 | identifier |
| anomaly | int64 | label |
| train | int64 | label |
| channel | str | identifier |
| sampling | int64 | metadata |
| duration | int64 | engineered_feature |
| len | int64 | engineered_feature |
| mean | float64 | engineered_feature |
| var | float64 | engineered_feature |
| std | float64 | engineered_feature |
| kurtosis | float64 | engineered_feature |
| skew | float64 | engineered_feature |
| n_peaks | int64 | engineered_feature |
| smooth10_n_peaks | int64 | engineered_feature |
| smooth20_n_peaks | int64 | engineered_feature |
| diff_peaks | int64 | engineered_feature |
| diff2_peaks | int64 | engineered_feature |
| diff_var | float64 | engineered_feature |
| diff2_var | float64 | engineered_feature |
| gaps_squared | int64 | engineered_feature |
| len_weighted | int64 | engineered_feature |
| var_div_duration | float64 | engineered_feature |
| var_div_len | float64 | engineered_feature |

## Splits and sampling

- `segments.csv` sampling counts: `sampling=1` (237,165 rows) and `sampling=5` (66,328 rows), with `Z`-suffixed UTC timestamps (multi-rate stream, not 1-second-only).
- `segments.csv` `label` counts: `a2` (75,272), `a3` (106,930), `a4` (21,027), `anomaly` (100,264).
- `segments.csv` train/anomaly values: {"anomaly": {"0": 203229, "1": 100264}, "train": {"0": 78315, "1": 225178}}
- `dataset.csv` sampling counts: `sampling=5` (1,330 rows) and `sampling=1` (793 rows).
- `dataset.csv` `train` counts: 1,594 train (`1`) / 529 test (`0`).
- `dataset.csv` `anomaly` counts: 434 anomaly (`1`) / 1,689 nominal (`0`).
- `dataset.csv` 2x2 `train` x `anomaly` crosstab: `train_1_anomaly_0`=1,273, `train_1_anomaly_1`=321, `train_0_anomaly_0`=416, `train_0_anomaly_1`=113.

## Paper-vs-file discrepancies

- `segments.csv` contains **both** string `label` (`a2`, `a3`, `a4`, `anomaly`) and binary `anomaly` (`0`/`1`), whereas `dataset.csv` uses binary `anomaly` (`0`/`1`) without `label`.
- Numeric `segment`, `sampling`, `train`, and `anomaly` columns are identifiers/metadata/split labels, not telemetry channels.
- `value` in `segments.csv` is the raw telemetry measurement; `dataset.csv` columns `duration` through `var_div_len` are `engineered_feature` summary columns, not raw telemetry streams.
