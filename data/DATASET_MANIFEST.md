# ASTRA — Dataset Manifest (`DATASET_MANIFEST.md`)

- **Schema Version:** `1.0.0`
- **Generated At:** `2026-12-19T10:48:08.696818+00:00`
- **Canonical JSON:** `data/dataset_manifest.json`

## Dataset Overview

| Dataset ID | Title | License | Status | Expected Size | Downloaded Size | Artifacts |
| :--- | :--- | :--- | :--- | :--- | :--- | ---: |
| `esa` | ESA Anomaly Dataset (ESA-ADB) | `CC-BY-3.0-IGO` | `partial` | unknown | 3.52 GiB (3,776,362,882 B) | 0 |
| `ops_sat_ad` | OPSSAT-AD - anomaly detection dataset for satellite telemetry | `cc-by-4.0` | `verified` | 17.62 MiB (18,478,514 B) | 17.62 MiB (18,478,514 B) | 2 |
| `nasa_smap_msl` | NASA Anomaly Detection Dataset SMAP & MSL | `Data files © Original Authors` | `verified` | 82.02 MiB (86,007,967 B) | 82.02 MiB (86,007,967 B) | 2 |

---

## `esa` — ESA Anomaly Dataset (ESA-ADB)

- **Source URL:** https://zenodo.org/records/12528696
- **License:** `CC-BY-3.0-IGO`
- **Status:** `partial`
- **Expected Total Size:** unknown
- **Downloaded Size:** 3.52 GiB (3,776,362,882 B)
- **Last Discovered:** `never`
- **Last Updated:** `2026-12-19T10:48:08.696539+00:00`

**Notes:**
- Zenodo record metadata has license=null; fallback license CC-BY-3.0-IGO from esa/anomaly-dataset.
- Benchmark reference repository: https://github.com/kplabs-pl/ESA-ADB (MIT).
- Using pre-extracted ESA Mission 1; Missions 2 & 3 excluded per user instruction.

_Pre-extracted local dataset recorded (status: `partial`; no remote download artifacts recorded)._ (Zenodo record metadata has license=null; fallback license CC-BY-3.0-IGO from esa/anomaly-dataset.; Benchmark reference repository: https://github.com/kplabs-pl/ESA-ADB (MIT).; Using pre-extracted ESA Mission 1; Missions 2 & 3 excluded per user instruction.)

---

## `ops_sat_ad` — OPSSAT-AD - anomaly detection dataset for satellite telemetry

- **Source URL:** https://zenodo.org/records/12588359
- **License:** `cc-by-4.0`
- **Status:** `verified`
- **Expected Total Size:** 17.62 MiB (18,478,514 B)
- **Downloaded Size:** 17.62 MiB (18,478,514 B)
- **Last Discovered:** `2026-12-19T10:12:01.569010+00:00`
- **Last Updated:** `2026-12-19T10:48:08.696646+00:00`

**Notes:**
- Zenodo HEAD on CSVs may omit Content-Length; rely on Zenodo record JSON for expected_bytes/md5 and send Accept-Encoding: identity.
- GitHub repo kplabs-pl/OPS-SAT-AD hosts benchmark/loader code (MIT) and redirects data downloads to Zenodo.

| Artifact | Status | Expected Bytes | Actual Bytes | Checksum | Verified |
| :--- | :--- | ---: | ---: | :--- | :--- |
| `segments.csv` | `verified` | 17,970,946 | 17,970,946 | `md5:1f4b6ffd0359efac96a6698ff557e0f9` | `yes` |
| `dataset.csv` | `verified` | 507,568 | 507,568 | `md5:c12fb83863afa4463dec07303a20bb14` | `yes` |

---

## `nasa_smap_msl` — NASA Anomaly Detection Dataset SMAP & MSL

- **Source URL:** https://www.kaggle.com/datasets/patrickfleith/nasa-anomaly-detection-dataset-smap-msl
- **License:** `Data files © Original Authors`
- **Status:** `verified`
- **Expected Total Size:** 82.02 MiB (86,007,967 B)
- **Downloaded Size:** 82.02 MiB (86,007,967 B)
- **Last Discovered:** `2026-12-19T10:12:32.966583+00:00`
- **Last Updated:** `2026-12-19T10:48:08.696802+00:00`

**Notes:**
- Original khundman/telemanom S3 links return 403; active telemetry archive mirror is Kaggle patrickfleith/nasa-anomaly-detection-dataset-smap-msl.
- labeled_anomalies.csv from khundman/telemanom contains a duplicate P-2 chan_id row; never collapse rows by chan_id dict key.
- Detected upstream telemanom LICENSE.txt header: Copyright Assertion.

| Artifact | Status | Expected Bytes | Actual Bytes | Checksum | Verified |
| :--- | :--- | ---: | ---: | :--- | :--- |
| `labeled_anomalies.csv` | `verified` | 3,956 | 3,956 | `sha256:057ce2d6c887...` | `yes` |
| `nasa-anomaly-detection-dataset-smap-msl.zip` | `verified` | 86,004,011 | 86,004,011 | `sha256:6084d3ee3906...` | `yes` |
