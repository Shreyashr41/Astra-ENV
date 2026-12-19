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
| duration | int64 | telemetry |
| len | int64 | telemetry |
| mean | float64 | telemetry |
| var | float64 | telemetry |
| std | float64 | telemetry |
| kurtosis | float64 | telemetry |
| skew | float64 | telemetry |
| n_peaks | int64 | telemetry |
| smooth10_n_peaks | int64 | telemetry |
| smooth20_n_peaks | int64 | telemetry |
| diff_peaks | int64 | telemetry |
| diff2_peaks | int64 | telemetry |
| diff_var | float64 | telemetry |
| diff2_var | float64 | telemetry |
| gaps_squared | int64 | telemetry |
| len_weighted | int64 | telemetry |
| var_div_duration | float64 | telemetry |
| var_div_len | float64 | telemetry |

## Splits and sampling

- `segments.csv` train/anomaly values: {"anomaly": {"0": 203229, "1": 100264}, "train": {"0": 78315, "1": 225178}}
- `dataset.csv` train rows: 1594
- `dataset.csv` anomaly rows: 434
- Verified 1-second timestamps in `segments.csv`; timestamp strings end in `Z` and the observed `sampling` values are `1`.

## Paper-vs-file discrepancies

- The file uses column `anomaly`, not `label`.
- Numeric `segment`, `sampling`, `train`, and `anomaly` columns are identifiers/split labels, not telemetry channels.
- `value` is the raw telemetry measurement; `dataset.csv` numeric summary columns are engineered segment features, not raw telemetry streams.
