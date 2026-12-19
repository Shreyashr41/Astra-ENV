# ASTRA — Dataset Manifest (`DATASET_MANIFEST.md`)

- **Schema Version:** `1.0.0`
- **Generated At:** `2026-12-19T09:40:51.265900+00:00`
- **Canonical JSON:** `data/dataset_manifest.json`

## Dataset Overview

| Dataset ID | Title | License | Status | Expected Size | Downloaded Size | Artifacts |
| :--- | :--- | :--- | :--- | :--- | :--- | ---: |
| `esa` | ESA Anomaly Dataset (ESA-ADB) | `CC-BY-3.0-IGO` | `not_downloaded` | unknown | 0 B | 0 |
| `ops_sat_ad` | OPS-SAT-AD Spacecraft Telemetry Anomaly Dataset | `CC-BY-4.0` | `not_downloaded` | unknown | 0 B | 0 |
| `nasa_smap_msl` | NASA SMAP & MSL Spacecraft Telemetry Anomaly Dataset (Telemanom) | `Caltech/JPL BSD-style / Apache-2.0` | `not_downloaded` | unknown | 0 B | 0 |

---

## `esa` — ESA Anomaly Dataset (ESA-ADB)

- **Source URL:** https://zenodo.org/records/12528696
- **License:** `CC-BY-3.0-IGO`
- **Status:** `not_downloaded`
- **Expected Total Size:** unknown
- **Downloaded Size:** 0 B
- **Last Discovered:** `never`
- **Last Updated:** `never`

**Notes:**
- Zenodo record metadata has license=null; fallback license CC-BY-3.0-IGO from esa/anomaly-dataset.
- Benchmark reference repository: https://github.com/kplabs-pl/ESA-ADB (MIT).

_No artifacts downloaded or recorded yet (`not_downloaded`)._

---

## `ops_sat_ad` — OPS-SAT-AD Spacecraft Telemetry Anomaly Dataset

- **Source URL:** https://zenodo.org/records/12588359
- **License:** `CC-BY-4.0`
- **Status:** `not_downloaded`
- **Expected Total Size:** unknown
- **Downloaded Size:** 0 B
- **Last Discovered:** `never`
- **Last Updated:** `never`

**Notes:**
- Zenodo HEAD on CSVs may omit Content-Length; rely on Zenodo record JSON for expected_bytes/md5 and send Accept-Encoding: identity.
- GitHub repo kplabs-pl/OPS-SAT-AD hosts benchmark/loader code (MIT) and redirects data downloads to Zenodo.

_No artifacts downloaded or recorded yet (`not_downloaded`)._

---

## `nasa_smap_msl` — NASA SMAP & MSL Spacecraft Telemetry Anomaly Dataset (Telemanom)

- **Source URL:** https://www.kaggle.com/datasets/patrickfleith/nasa-anomaly-detection-dataset-smap-msl
- **License:** `Caltech/JPL BSD-style / Apache-2.0`
- **Status:** `not_downloaded`
- **Expected Total Size:** unknown
- **Downloaded Size:** 0 B
- **Last Discovered:** `never`
- **Last Updated:** `never`

**Notes:**
- Original khundman/telemanom S3 links return 403; active telemetry archive mirror is Kaggle patrickfleith/nasa-anomaly-detection-dataset-smap-msl.
- labeled_anomalies.csv from khundman/telemanom contains a duplicate P-2 chan_id row; never collapse rows by chan_id dict key.

_No artifacts downloaded or recorded yet (`not_downloaded`)._
