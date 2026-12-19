# Dataset Inventory

## Scope and manifest status

This inventory is observed locally from `data/`. Status and manifest values are checked against `data/dataset_manifest.json` and `data/DATASET_MANIFEST.md`.

| Dataset | Local path | Files | Bytes | Human size | Manifest status | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| ESA Mission 1 | data/ESA-Mission1 | 778 | 3776362882 | 3.52 GiB | `partial` | pre-extracted; Missions 2 & 3 excluded |
| OPS-SAT-AD | data/raw/ops_sat_ad | 3 | 18478514 | 17.62 MiB | `verified` | segments.csv + dataset.csv |
| NASA SMAP/MSL | data/raw/nasa_smap_msl | 415 | 358162601 | 341.57 MiB | `verified` | labels, archive, extracted data |

ESA Mission 1 is locally pre-extracted at `data/ESA-Mission1/`. ESA Missions 2 and 3 are excluded.

## `data/` format breakdown

- Total files: 1204
- Total bytes: 4164485038 (3.88 GiB)
- Empty files: 3
- Non-empty files: 1201

| Format | Count |
| :--- | :--- |
| csv | 8 |
| hdf5 | 82 |
| json | 2 |
| npy | 328 |
| unknown | 9 |
| zip | 775 |

## ESA Mission 1 directory layout

- Root metadata CSVs: 4
- Telemetry channel ZIP archives: 76
- Telecommand ZIP archives: 698
- Total ESA files: 778
- Total ESA bytes: 3776362882 (3.52 GiB)

## OPS-SAT-AD

- `data/raw/ops_sat_ad/segments.csv`: 17,970,946 B
- `data/raw/ops_sat_ad/dataset.csv`: 507,568 B
- Manifest status: `verified`

## NASA SMAP/MSL

- Top-level `labeled_anomalies.csv`: 3,956 B
- Kaggle ZIP: 86,004,011 B
- Downloaded/verified manifest total: 86,007,967 B
- Extracted `train/*.npy`: 82
- Extracted `test/*.npy`: 82
- Legacy `2018-05-19_15.00.10/` output tree is retained under `extracted/data/data/`

## Manifest cross-check

| Dataset | Manifest status | Downloaded bytes | Expected bytes |
| :--- | :--- | :--- | :--- |
| ESA | partial | 3776362882 | unknown |
| OPS-SAT-AD | verified | 18478514 | 18478514 |
| NASA SMAP/MSL | verified | 86007967 | 86007967 |
