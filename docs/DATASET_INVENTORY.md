# Dataset Inventory

## Scope and manifest status

This inventory is observed locally from `data/`. Status and manifest values are checked against `data/dataset_manifest.json` and `data/DATASET_MANIFEST.md`.

| Dataset | Local path | Artifact files | Bytes | Human size | Manifest status | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| ESA Mission 1 | data/ESA-Mission1 | 778 | 3776362882 | 3.52 GiB | `partial` | pre-extracted; Missions 2 & 3 excluded |
| OPS-SAT-AD | data/raw/ops_sat_ad | 2 | 18478514 | 17.62 MiB | `verified` | segments.csv + dataset.csv (excluding 1 `.gitkeep`) |
| NASA SMAP/MSL | data/raw/nasa_smap_msl | 414 | 358162601 | 341.57 MiB | `verified` | labels, archive, extracted data (excluding 1 `.gitkeep`) |
| **Total dataset artifacts** | `data/` | **1,194** | 4153003997 | 3.87 GiB | — | excludes `.gitkeep` placeholders and tracking files |

ESA Mission 1 is locally pre-extracted at `data/ESA-Mission1/`. ESA Missions 2 and 3 are excluded.

## Placeholder and tracking files (separate from dataset artifacts)

- **Dataset artifact files (excluding `.gitkeep` and tracking files):** 1,194 (ESA `778`, OPS-SAT-AD `2`, NASA `414`)
- **`.gitkeep` placeholders:** 3 zero-byte files under `data/raw/{esa,ops_sat_ad,nasa_smap_msl}/.gitkeep` (6 `.gitkeep` files total under `data/`, including 5-byte placeholders at `data/raw/.gitkeep`, `data/processed/.gitkeep`, and `data/samples/.gitkeep`)
- **Manifest and inspection tracking files at `data/` root:** 4 (`dataset_manifest.json`, `DATASET_MANIFEST.md`, `inspection_report.json`, `inspection_report.md`)

## Full `data/` directory breakdown (all files)

- Total files under `data/`: 1204
- Total bytes under `data/`: 4153888202 (3.87 GiB)
- Empty files (0 B): 3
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
- Total ESA artifact files: 778
- Total ESA bytes: 3776362882 (3.52 GiB)

## OPS-SAT-AD

- `data/raw/ops_sat_ad/segments.csv`: 17,970,946 B
- `data/raw/ops_sat_ad/dataset.csv`: 507,568 B
- Artifact files: 2 (plus 1 zero-byte `.gitkeep`)
- Manifest status: `verified`

## NASA SMAP/MSL

- Top-level `labeled_anomalies.csv`: 3,956 B
- Kaggle ZIP: 86,004,011 B
- Downloaded/verified manifest total: 86,007,967 B
- Extracted on-disk total: 358,162,601 B (341.57 MiB)
- Extracted `train/*.npy`: 82
- Extracted `test/*.npy`: 82
- Artifact files: 414 (plus 1 zero-byte `.gitkeep`)
- Legacy `2018-05-19_15.00.10/` output tree (247 files) is retained under `extracted/data/data/`

## Manifest cross-check

| Dataset | Manifest status | Downloaded bytes | Expected bytes |
| :--- | :--- | :--- | :--- |
| ESA | partial | 3776362882 | unknown |
| OPS-SAT-AD | verified | 18478514 | 18478514 |
| NASA SMAP/MSL | verified | 86007967 | 86007967 |
