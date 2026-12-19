# Cross-Dataset Comparison

## Evidence classification

- **Observed locally:** values, schemas, counts, sizes, and file layouts read from the local data and inspection report.
- **From upstream documentation:** license/source metadata and known dataset purpose only where already present in the manifest.
- **Assumptions / Module 5 mapping notes:** recommended mapping choices, clearly separated from observed facts.

| Dataset name | Mission/source | File formats | Verified telemetry channel count | Timestamp availability | Sampling characteristics | Label availability | Annotation format | Dataset size (B) | Important structural differences | Limitations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| ESA Mission 1 | ESA/ESA-ADB | Root CSV + 76/698 ZIP/pickle archives | 76 telemetry channels | Timezone-naive `DatetimeIndex` | Irregular/mission timestamp samples | labels.csv + anomaly_types.csv | ID, Channel, StartTime/EndTime, Class/Subclass | 3,776,362,882 B on disk | 76 target/non-target channels; 698 one-hot telecommand indicators | Partial; Missions 2/3 excluded |
| OPS-SAT-AD | OPSSAT-AD / Zenodo | CSV | 9 channel streams | UTC `Z` timestamp column | `sampling=1` and `5` observed; multi-rate with gaps/duplicates | `anomaly` and `train` columns (`segments.csv` also has `label`) | Column flags and 2,123 engineered segment rows | 18,478,514 B | Raw 303,493-row multi-rate stream plus 23-column engineered `dataset.csv` | Paper/file `label` vs `anomaly` difference (`segments.csv` has both; `dataset.csv` has `anomaly` only) |
| NASA SMAP/MSL | SMAP/MSL / Kaggle mirror | .npy + label CSV + extracted legacy artifacts | 82 channels (81 labeled + T-10 across 164 train/test `.npy` files) | No timestamps in arrays | Source-array row sequence; no timestamp sampling | `labeled_anomalies.csv` (82 rows, 81 unique `chan_id`s) | Channel ID, spacecraft, anomaly intervals, class | 86,007,967 B verified manifest / 358,162,601 B on disk | SMAP 25 columns; MSL 55 columns; duplicate SMAP P-2 rows and unlabeled T-10 | Pre-scaled arrays; 247 legacy outputs in separate tree |

## Structural analysis

- ESA provides channel archives plus explicit channel target metadata and interval labels.
- OPS-SAT-AD provides a raw multi-rate 1s/5s stream (`segments.csv`) and a separate engineered segment-feature table (`dataset.csv`).
- NASA provides fixed-width array matrices and interval annotations keyed by channel ID; no time column exists.

## Module 5 mapping notes

- ESA mapping: channel archives are telemetry streams; `Target=YES/NO` is metadata and must govern target selection.
- OPS-SAT-AD mapping: `value` is telemetry, `segment`/`channel` are identifiers, `train`/`anomaly`/`label` are split/label columns, and `dataset.csv` engineered columns remain `engineered_feature` metadata.
- NASA mapping: column 0 is scalar telemetry and columns 1..N-1 are command indicators; channel IDs come from filenames and label rows.
- No cleaning, normalization, resampling, imputation, duplicate removal, or ML work is included by this inspection module.
