# NASA SMAP/MSL Dataset Schema

## `labeled_anomalies.csv`

- Relative path: `data/raw/nasa_smap_msl/labeled_anomalies.csv`
- Format: CSV
- Record count: 82 rows covering 81 unique `chan_id`s (54 unique SMAP + 27 unique MSL, plus duplicate SMAP `P-2`)
- Column count: 5
- Column names: chan_id, spacecraft, anomaly_sequences, class, num_values
- Dtypes: chan_id: str, spacecraft: str, anomaly_sequences: str, class: str, num_values: int64
- Duplicate `P-2` rows: 2
- Unlabeled channel `T-10`: present (55 columns in `train/` and `test/`)
- **Observed `P-2` truth:** both `P-2` rows have `spacecraft == SMAP` (line 19: spacecraft=SMAP, anomaly_sequences=[[5350, 6575]], class=[point], num_values=8209; line 53: spacecraft=SMAP, anomaly_sequences=[[5300, 6420]], class=[point], num_values=8209) and must be kept distinct rather than deduplicated by `chan_id`.
- `train/` and `test/` contain 82 `.npy` files each (the 81 labeled `chan_id`s plus unlabeled `T-10`, which has 55 columns).
- `class` values use unquoted/upstream textual forms such as `[contextual, contextual]`.

## All 164 telemetry `.npy` files

- Train files: 82
- Test files: 82
- SMAP-shaped 25-column files: 108
- MSL-shaped 55-column files: 56
- Exact layout: column `0` is scalar telemetry; columns `1..N-1` are one-hot command features.
- No timestamps are stored in these arrays.

| Split | Relative path | Rows | Columns | Dtype | Column 0 | Columns 1..N-1 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/A-1.npy | 2880 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/A-2.npy | 2648 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/A-3.npy | 2736 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/A-4.npy | 2690 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/A-5.npy | 705 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/A-6.npy | 682 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/A-7.npy | 2879 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/A-8.npy | 762 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/A-9.npy | 762 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/B-1.npy | 2435 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/C-1.npy | 2158 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/C-2.npy | 764 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/D-1.npy | 2849 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/D-11.npy | 2611 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/D-12.npy | 312 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/D-13.npy | 1490 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/D-14.npy | 3675 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/D-15.npy | 2074 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/D-16.npy | 1451 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/D-2.npy | 2880 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/D-3.npy | 2880 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/D-4.npy | 2833 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/D-5.npy | 2561 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/D-6.npy | 2594 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/D-7.npy | 2583 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/D-8.npy | 2602 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/D-9.npy | 2583 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/E-1.npy | 2880 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/E-10.npy | 2880 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/E-11.npy | 2880 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/E-12.npy | 2880 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/E-13.npy | 2880 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/E-2.npy | 2880 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/E-3.npy | 2880 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/E-4.npy | 2880 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/E-5.npy | 2880 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/E-6.npy | 2880 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/E-7.npy | 2769 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/E-8.npy | 2880 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/E-9.npy | 2880 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/F-1.npy | 2869 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/F-2.npy | 2861 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/F-3.npy | 2880 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/F-4.npy | 2244 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/F-5.npy | 2598 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/F-7.npy | 2511 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/F-8.npy | 3342 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/G-1.npy | 2820 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/G-2.npy | 2478 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/G-3.npy | 2624 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/G-4.npy | 2551 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/G-6.npy | 2881 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/G-7.npy | 2446 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/M-1.npy | 2209 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/M-2.npy | 2208 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/M-3.npy | 2037 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/M-4.npy | 2076 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/M-5.npy | 2032 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/M-6.npy | 1565 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/M-7.npy | 1587 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/P-1.npy | 2872 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/P-10.npy | 4308 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/P-11.npy | 3969 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/P-14.npy | 2880 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/P-15.npy | 3682 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/P-2.npy | 2821 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/P-3.npy | 2855 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/P-4.npy | 2609 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/P-7.npy | 2853 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/R-1.npy | 2874 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/S-1.npy | 2818 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/S-2.npy | 926 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/T-1.npy | 2875 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/T-10.npy | 425 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/T-12.npy | 1145 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/T-13.npy | 1145 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/T-2.npy | 2855 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/T-3.npy | 2876 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/T-4.npy | 2272 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/T-5.npy | 2272 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/T-8.npy | 748 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| train | data/raw/nasa_smap_msl/extracted/data/data/train/T-9.npy | 439 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/A-1.npy | 8640 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/A-2.npy | 7914 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/A-3.npy | 8205 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/A-4.npy | 8080 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/A-5.npy | 4693 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/A-6.npy | 4453 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/A-7.npy | 8631 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/A-8.npy | 8375 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/A-9.npy | 8434 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/B-1.npy | 8044 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/C-1.npy | 2264 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/C-2.npy | 2051 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/D-1.npy | 8509 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/D-11.npy | 7431 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/D-12.npy | 7918 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/D-13.npy | 7663 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/D-14.npy | 2625 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/D-15.npy | 2158 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/D-16.npy | 2191 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/D-2.npy | 8595 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/D-3.npy | 8640 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/D-4.npy | 8473 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/D-5.npy | 7628 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/D-6.npy | 7884 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/D-7.npy | 7642 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/D-8.npy | 7874 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/D-9.npy | 7406 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/E-1.npy | 8516 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/E-10.npy | 8505 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/E-11.npy | 8514 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/E-12.npy | 8512 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/E-13.npy | 8640 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/E-2.npy | 8532 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/E-3.npy | 8307 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/E-4.npy | 8354 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/E-5.npy | 8294 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/E-6.npy | 8300 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/E-7.npy | 8310 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/E-8.npy | 8532 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/E-9.npy | 8302 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/F-1.npy | 8584 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/F-2.npy | 8626 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/F-3.npy | 8376 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/F-4.npy | 3422 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/F-5.npy | 3922 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/F-7.npy | 5054 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/F-8.npy | 2487 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/G-1.npy | 8469 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/G-2.npy | 7361 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/G-3.npy | 7907 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/G-4.npy | 7632 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/G-6.npy | 8640 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/G-7.npy | 8029 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/M-1.npy | 2277 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/M-2.npy | 2277 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/M-3.npy | 2127 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/M-4.npy | 2038 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/M-5.npy | 2303 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/M-6.npy | 2049 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/M-7.npy | 2156 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/P-1.npy | 8505 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/P-10.npy | 6100 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/P-11.npy | 3535 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/P-14.npy | 6100 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/P-15.npy | 2856 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/P-2.npy | 8209 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/P-3.npy | 8493 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/P-4.npy | 7783 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/P-7.npy | 8071 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/R-1.npy | 7244 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/S-1.npy | 7331 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/S-2.npy | 1827 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/T-1.npy | 8612 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/T-10.npy | 670 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/T-12.npy | 2430 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/T-13.npy | 2430 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/T-2.npy | 8625 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/T-3.npy | 8579 | 25 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/T-4.npy | 2217 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/T-5.npy | 2218 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/T-8.npy | 1519 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |
| test | data/raw/nasa_smap_msl/extracted/data/data/test/T-9.npy | 1096 | 55 | float64 | col 0 scalar telemetry | cols 1..N-1 one-hot command features |

## Shape verification

| Shape | Dtype | File count |
| :--- | :--- | :--- |
| [1096, 55] | float64 | 1 |
| [1145, 55] | float64 | 2 |
| [1451, 55] | float64 | 1 |
| [1490, 25] | float64 | 1 |
| [1519, 55] | float64 | 1 |
| [1565, 55] | float64 | 1 |
| [1587, 55] | float64 | 1 |
| [1827, 55] | float64 | 1 |
| [2032, 55] | float64 | 1 |
| [2037, 55] | float64 | 1 |
| [2038, 55] | float64 | 1 |
| [2049, 55] | float64 | 1 |
| [2051, 55] | float64 | 1 |
| [2074, 55] | float64 | 1 |
| [2076, 55] | float64 | 1 |
| [2127, 55] | float64 | 1 |
| [2156, 55] | float64 | 1 |
| [2158, 55] | float64 | 2 |
| [2191, 55] | float64 | 1 |
| [2208, 55] | float64 | 1 |
| [2209, 55] | float64 | 1 |
| [2217, 55] | float64 | 1 |
| [2218, 55] | float64 | 1 |
| [2244, 55] | float64 | 1 |
| [2264, 55] | float64 | 1 |
| [2272, 55] | float64 | 2 |
| [2277, 55] | float64 | 2 |
| [2303, 55] | float64 | 1 |
| [2430, 55] | float64 | 2 |
| [2435, 25] | float64 | 1 |
| [2446, 25] | float64 | 1 |
| [2478, 25] | float64 | 1 |
| [2487, 55] | float64 | 1 |
| [2511, 55] | float64 | 1 |
| [2551, 25] | float64 | 1 |
| [2561, 25] | float64 | 1 |
| [2583, 25] | float64 | 2 |
| [2594, 25] | float64 | 1 |
| [2598, 55] | float64 | 1 |
| [2602, 25] | float64 | 1 |
| [2609, 25] | float64 | 1 |
| [2611, 25] | float64 | 1 |
| [2624, 25] | float64 | 1 |
| [2625, 55] | float64 | 1 |
| [2648, 25] | float64 | 1 |
| [2690, 25] | float64 | 1 |
| [2736, 25] | float64 | 1 |
| [2769, 25] | float64 | 1 |
| [2818, 25] | float64 | 1 |
| [2820, 25] | float64 | 1 |
| [2821, 25] | float64 | 1 |
| [2833, 25] | float64 | 1 |
| [2849, 25] | float64 | 1 |
| [2853, 25] | float64 | 1 |
| [2855, 25] | float64 | 2 |
| [2856, 55] | float64 | 1 |
| [2861, 25] | float64 | 1 |
| [2869, 25] | float64 | 1 |
| [2872, 25] | float64 | 1 |
| [2874, 25] | float64 | 1 |
| [2875, 25] | float64 | 1 |
| [2876, 25] | float64 | 1 |
| [2879, 25] | float64 | 1 |
| [2880, 25] | float64 | 16 |
| [2880, 55] | float64 | 1 |
| [2881, 25] | float64 | 1 |
| [312, 25] | float64 | 1 |
| [3342, 55] | float64 | 1 |
| [3422, 55] | float64 | 1 |
| [3535, 55] | float64 | 1 |
| [3675, 55] | float64 | 1 |
| [3682, 55] | float64 | 1 |
| [3922, 55] | float64 | 1 |
| [3969, 55] | float64 | 1 |
| [425, 55] | float64 | 1 |
| [4308, 55] | float64 | 1 |
| [439, 55] | float64 | 1 |
| [4453, 25] | float64 | 1 |
| [4693, 25] | float64 | 1 |
| [5054, 55] | float64 | 1 |
| [6100, 55] | float64 | 2 |
| [670, 55] | float64 | 1 |
| [682, 25] | float64 | 1 |
| [705, 25] | float64 | 1 |
| [7244, 25] | float64 | 1 |
| [7331, 25] | float64 | 1 |
| [7361, 25] | float64 | 1 |
| [7406, 25] | float64 | 1 |
| [7431, 25] | float64 | 1 |
| [748, 55] | float64 | 1 |
| [762, 25] | float64 | 2 |
| [7628, 25] | float64 | 1 |
| [7632, 25] | float64 | 1 |
| [764, 55] | float64 | 1 |
| [7642, 25] | float64 | 1 |
| [7663, 25] | float64 | 1 |
| [7783, 25] | float64 | 1 |
| [7874, 25] | float64 | 1 |
| [7884, 25] | float64 | 1 |
| [7907, 25] | float64 | 1 |
| [7914, 25] | float64 | 1 |
| [7918, 25] | float64 | 1 |
| [8029, 25] | float64 | 1 |
| [8044, 25] | float64 | 1 |
| [8071, 25] | float64 | 1 |
| [8080, 25] | float64 | 1 |
| [8205, 25] | float64 | 1 |
| [8209, 25] | float64 | 1 |
| [8294, 25] | float64 | 1 |
| [8300, 25] | float64 | 1 |
| [8302, 25] | float64 | 1 |
| [8307, 25] | float64 | 1 |
| [8310, 25] | float64 | 1 |
| [8354, 25] | float64 | 1 |
| [8375, 25] | float64 | 1 |
| [8376, 25] | float64 | 1 |
| [8434, 25] | float64 | 1 |
| [8469, 25] | float64 | 1 |
| [8473, 25] | float64 | 1 |
| [8493, 25] | float64 | 1 |
| [8505, 25] | float64 | 2 |
| [8509, 25] | float64 | 1 |
| [8512, 25] | float64 | 1 |
| [8514, 25] | float64 | 1 |
| [8516, 25] | float64 | 1 |
| [8532, 25] | float64 | 2 |
| [8579, 25] | float64 | 1 |
| [8584, 25] | float64 | 1 |
| [8595, 25] | float64 | 1 |
| [8612, 25] | float64 | 1 |
| [8625, 25] | float64 | 1 |
| [8626, 25] | float64 | 1 |
| [8631, 25] | float64 | 1 |
| [8640, 25] | float64 | 4 |
| [926, 55] | float64 | 1 |

## Legacy extracted outputs

- Legacy output directory: `data/raw/nasa_smap_msl/extracted/data/data/2018-05-19_15.00.10/`
- Legacy/non-primary files observed: 247 (82 `.h5` models + 82 `smoothed_errors/*.npy` + 82 `y_hat/*.npy` + 1 `params.log`)
- This directory contains model `.h5` files and derived output artifacts; it is separate from the 164 primary `train/test/*.npy` arrays.

## Caveats

- The upstream source arrays are pre-scaled; this module does not alter or infer normalization.
- The `.npy` shapes and dtypes above were read from headers only, with no full-array allocation.
