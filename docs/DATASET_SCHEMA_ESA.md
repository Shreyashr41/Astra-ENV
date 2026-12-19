# ESA Mission 1 Dataset Schema

## Root CSV files

| Filename | Relative path | Format | Columns | Column names | Dtypes | Rows |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| channels.csv | data/ESA-Mission1/channels.csv | CSV | 5 | Channel, Subsystem, Physical Unit, Group, Target | Channel: str, Subsystem: str, Physical Unit: str, Group: int64, Target: str | 76 |
| labels.csv | data/ESA-Mission1/labels.csv | CSV | 4 | ID, Channel, StartTime, EndTime | ID: str, Channel: str, StartTime: str, EndTime: str | 3589 |
| anomaly_types.csv | data/ESA-Mission1/anomaly_types.csv | CSV | 7 | ID, Class, Subclass, Category, Dimensionality, Locality, Length | ID: str, Class: str, Subclass: str, Category: str, Dimensionality: str, Locality: str, Length: str | 200 |
| telecommands.csv | data/ESA-Mission1/telecommands.csv | CSV | 2 | Telecommand, Priority | Telecommand: str, Priority: int64 | 698 |

## `channels.csv` metadata

- Rows: 76
- Target=YES: 58
- Target=NO: 18
- Subsystems: 4
- Groups: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18]

## All 76 telemetry channel ZIP files

| Channel | Relative path | Format | Column count | Column name | Dtype | Rows | Min timestamp | Max timestamp | Index | Timezone | Index checks | Subsystem | Physical unit | Group | Target | Label rows |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| channel_1 | data/ESA-Mission1/channels/channel_1.zip | ZIP/pickle | 1 | channel_1 | float32 | 10513336 | 2000-01-01T00:00:02.805000 | 2013-12-31T23:59:56.109000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_1 | 1 | NO | 0 |
| channel_10 | data/ESA-Mission1/channels/channel_10.zip | ZIP/pickle | 1 | channel_10 | float32 | 3589376 | 2000-01-01T00:01:51.549000 | 2013-12-31T23:59:32.106000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_2 | 2 | NO | 0 |
| channel_11 | data/ESA-Mission1/channels/channel_11.zip | ZIP/pickle | 1 | channel_11 | float32 | 3589376 | 2000-01-01T00:01:51.549000 | 2013-12-31T23:59:32.106000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_2 | 2 | NO | 0 |
| channel_12 | data/ESA-Mission1/channels/channel_12.zip | ZIP/pickle | 1 | channel_12 | float32 | 14258506 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 3 | YES | 40 |
| channel_13 | data/ESA-Mission1/channels/channel_13.zip | ZIP/pickle | 1 | channel_13 | float32 | 14258506 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 3 | YES | 41 |
| channel_14 | data/ESA-Mission1/channels/channel_14.zip | ZIP/pickle | 1 | channel_14 | float32 | 5272893 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 4 | YES | 96 |
| channel_15 | data/ESA-Mission1/channels/channel_15.zip | ZIP/pickle | 1 | channel_15 | float32 | 5272893 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 7 | YES | 52 |
| channel_16 | data/ESA-Mission1/channels/channel_16.zip | ZIP/pickle | 1 | channel_16 | float32 | 5272893 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 6 | YES | 38 |
| channel_17 | data/ESA-Mission1/channels/channel_17.zip | ZIP/pickle | 1 | channel_17 | float32 | 14258506 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 5 | YES | 42 |
| channel_18 | data/ESA-Mission1/channels/channel_18.zip | ZIP/pickle | 1 | channel_18 | float32 | 14258506 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 5 | YES | 42 |
| channel_19 | data/ESA-Mission1/channels/channel_19.zip | ZIP/pickle | 1 | channel_19 | float32 | 14258506 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 3 | YES | 42 |
| channel_2 | data/ESA-Mission1/channels/channel_2.zip | ZIP/pickle | 1 | channel_2 | float32 | 10513336 | 2000-01-01T00:00:02.805000 | 2013-12-31T23:59:56.109000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_1 | 1 | NO | 0 |
| channel_20 | data/ESA-Mission1/channels/channel_20.zip | ZIP/pickle | 1 | channel_20 | float32 | 14258506 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 3 | YES | 42 |
| channel_21 | data/ESA-Mission1/channels/channel_21.zip | ZIP/pickle | 1 | channel_21 | float32 | 5272893 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 4 | YES | 96 |
| channel_22 | data/ESA-Mission1/channels/channel_22.zip | ZIP/pickle | 1 | channel_22 | float32 | 5272893 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 7 | YES | 56 |
| channel_23 | data/ESA-Mission1/channels/channel_23.zip | ZIP/pickle | 1 | channel_23 | float32 | 5272893 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 7 | YES | 52 |
| channel_24 | data/ESA-Mission1/channels/channel_24.zip | ZIP/pickle | 1 | channel_24 | float32 | 5272893 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 6 | YES | 39 |
| channel_25 | data/ESA-Mission1/channels/channel_25.zip | ZIP/pickle | 1 | channel_25 | float32 | 14258506 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 5 | YES | 42 |
| channel_26 | data/ESA-Mission1/channels/channel_26.zip | ZIP/pickle | 1 | channel_26 | float32 | 14258506 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 5 | YES | 43 |
| channel_27 | data/ESA-Mission1/channels/channel_27.zip | ZIP/pickle | 1 | channel_27 | float32 | 14258506 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 3 | YES | 43 |
| channel_28 | data/ESA-Mission1/channels/channel_28.zip | ZIP/pickle | 1 | channel_28 | float32 | 14258506 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 3 | YES | 42 |
| channel_29 | data/ESA-Mission1/channels/channel_29.zip | ZIP/pickle | 1 | channel_29 | float32 | 5272893 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 4 | YES | 95 |
| channel_3 | data/ESA-Mission1/channels/channel_3.zip | ZIP/pickle | 1 | channel_3 | float32 | 10513336 | 2000-01-01T00:00:02.805000 | 2013-12-31T23:59:56.109000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_1 | 1 | NO | 0 |
| channel_30 | data/ESA-Mission1/channels/channel_30.zip | ZIP/pickle | 1 | channel_30 | float32 | 5272893 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 4 | YES | 49 |
| channel_31 | data/ESA-Mission1/channels/channel_31.zip | ZIP/pickle | 1 | channel_31 | float32 | 5272893 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 7 | YES | 55 |
| channel_32 | data/ESA-Mission1/channels/channel_32.zip | ZIP/pickle | 1 | channel_32 | float32 | 5272893 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 6 | YES | 41 |
| channel_33 | data/ESA-Mission1/channels/channel_33.zip | ZIP/pickle | 1 | channel_33 | float32 | 5272893 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 6 | YES | 40 |
| channel_34 | data/ESA-Mission1/channels/channel_34.zip | ZIP/pickle | 1 | channel_34 | float32 | 14258506 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 5 | YES | 42 |
| channel_35 | data/ESA-Mission1/channels/channel_35.zip | ZIP/pickle | 1 | channel_35 | float32 | 14258506 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 5 | YES | 41 |
| channel_36 | data/ESA-Mission1/channels/channel_36.zip | ZIP/pickle | 1 | channel_36 | float32 | 14258506 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 3 | YES | 42 |
| channel_37 | data/ESA-Mission1/channels/channel_37.zip | ZIP/pickle | 1 | channel_37 | float32 | 14258506 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 3 | YES | 43 |
| channel_38 | data/ESA-Mission1/channels/channel_38.zip | ZIP/pickle | 1 | channel_38 | float32 | 5272893 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 4 | YES | 50 |
| channel_39 | data/ESA-Mission1/channels/channel_39.zip | ZIP/pickle | 1 | channel_39 | float32 | 5272893 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 7 | YES | 55 |
| channel_4 | data/ESA-Mission1/channels/channel_4.zip | ZIP/pickle | 1 | channel_4 | float32 | 3589376 | 2000-01-01T00:01:51.549000 | 2013-12-31T23:59:32.106000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_2 | 2 | NO | 0 |
| channel_40 | data/ESA-Mission1/channels/channel_40.zip | ZIP/pickle | 1 | channel_40 | float32 | 5272893 | 2000-01-01T00:00:06.633000 | 2013-12-31T23:59:59.937000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 6 | YES | 39 |
| channel_41 | data/ESA-Mission1/channels/channel_41.zip | ZIP/pickle | 1 | channel_41 | float32 | 15381169 | 2000-01-01T00:00:16.353000 | 2013-12-31T23:59:39.657000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_5 | physical_unit_4 | 8 | YES | 212 |
| channel_42 | data/ESA-Mission1/channels/channel_42.zip | ZIP/pickle | 1 | channel_42 | float32 | 15381169 | 2000-01-01T00:00:16.353000 | 2013-12-31T23:59:39.657000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_5 | physical_unit_4 | 8 | YES | 211 |
| channel_43 | data/ESA-Mission1/channels/channel_43.zip | ZIP/pickle | 1 | channel_43 | float32 | 15381169 | 2000-01-01T00:00:16.353000 | 2013-12-31T23:59:39.657000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_5 | physical_unit_4 | 8 | YES | 211 |
| channel_44 | data/ESA-Mission1/channels/channel_44.zip | ZIP/pickle | 1 | channel_44 | float32 | 15381169 | 2000-01-01T00:00:16.353000 | 2013-12-31T23:59:39.657000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_5 | physical_unit_4 | 8 | YES | 210 |
| channel_45 | data/ESA-Mission1/channels/channel_45.zip | ZIP/pickle | 1 | channel_45 | float32 | 15381169 | 2000-01-01T00:00:16.353000 | 2013-12-31T23:59:39.657000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_5 | physical_unit_4 | 8 | YES | 208 |
| channel_46 | data/ESA-Mission1/channels/channel_46.zip | ZIP/pickle | 1 | channel_46 | float32 | 15381169 | 2000-01-01T00:00:16.353000 | 2013-12-31T23:59:39.657000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_5 | physical_unit_4 | 8 | YES | 203 |
| channel_47 | data/ESA-Mission1/channels/channel_47.zip | ZIP/pickle | 1 | channel_47 | float32 | 14644745 | 2000-01-01T00:00:16.353000 | 2013-12-31T23:59:39.657000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 9 | YES | 86 |
| channel_48 | data/ESA-Mission1/channels/channel_48.zip | ZIP/pickle | 1 | channel_48 | float32 | 14644745 | 2000-01-01T00:00:16.353000 | 2013-12-31T23:59:39.657000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 9 | YES | 87 |
| channel_49 | data/ESA-Mission1/channels/channel_49.zip | ZIP/pickle | 1 | channel_49 | float32 | 14644745 | 2000-01-01T00:00:16.353000 | 2013-12-31T23:59:39.657000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 9 | YES | 84 |
| channel_5 | data/ESA-Mission1/channels/channel_5.zip | ZIP/pickle | 1 | channel_5 | float32 | 3589376 | 2000-01-01T00:01:51.549000 | 2013-12-31T23:59:32.106000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_2 | 2 | NO | 0 |
| channel_50 | data/ESA-Mission1/channels/channel_50.zip | ZIP/pickle | 1 | channel_50 | float32 | 4974682 | 2000-01-01T00:00:58.731000 | 2013-12-31T23:59:22.032000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 10 | YES | 81 |
| channel_51 | data/ESA-Mission1/channels/channel_51.zip | ZIP/pickle | 1 | channel_51 | float32 | 4974682 | 2000-01-01T00:00:58.731000 | 2013-12-31T23:59:22.032000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 10 | YES | 82 |
| channel_52 | data/ESA-Mission1/channels/channel_52.zip | ZIP/pickle | 1 | channel_52 | float32 | 4974682 | 2000-01-01T00:00:58.731000 | 2013-12-31T23:59:22.032000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 10 | YES | 83 |
| channel_53 | data/ESA-Mission1/channels/channel_53.zip | ZIP/pickle | 1 | channel_53 | float32 | 14639410 | 2000-01-01T00:00:23.847000 | 2013-12-31T23:59:47.151000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_3 | physical_unit_5 | 11 | NO | 0 |
| channel_54 | data/ESA-Mission1/channels/channel_54.zip | ZIP/pickle | 1 | channel_54 | float32 | 14639410 | 2000-01-01T00:00:23.847000 | 2013-12-31T23:59:47.151000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_3 | physical_unit_5 | 12 | NO | 0 |
| channel_55 | data/ESA-Mission1/channels/channel_55.zip | ZIP/pickle | 1 | channel_55 | float32 | 14639410 | 2000-01-01T00:00:23.847000 | 2013-12-31T23:59:47.151000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_3 | physical_unit_5 | 11 | NO | 0 |
| channel_56 | data/ESA-Mission1/channels/channel_56.zip | ZIP/pickle | 1 | channel_56 | float32 | 14639410 | 2000-01-01T00:00:23.847000 | 2013-12-31T23:59:47.151000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_3 | physical_unit_5 | 12 | NO | 0 |
| channel_57 | data/ESA-Mission1/channels/channel_57.zip | ZIP/pickle | 1 | channel_57 | float32 | 14639410 | 2000-01-01T00:00:23.847000 | 2013-12-31T23:59:47.151000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 13 | YES | 32 |
| channel_58 | data/ESA-Mission1/channels/channel_58.zip | ZIP/pickle | 1 | channel_58 | float32 | 14639410 | 2000-01-01T00:00:23.847000 | 2013-12-31T23:59:47.151000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 13 | YES | 32 |
| channel_59 | data/ESA-Mission1/channels/channel_59.zip | ZIP/pickle | 1 | channel_59 | float32 | 14639410 | 2000-01-01T00:00:23.847000 | 2013-12-31T23:59:47.151000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 13 | YES | 32 |
| channel_6 | data/ESA-Mission1/channels/channel_6.zip | ZIP/pickle | 1 | channel_6 | float32 | 3589376 | 2000-01-01T00:01:51.549000 | 2013-12-31T23:59:32.106000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_2 | 2 | NO | 0 |
| channel_60 | data/ESA-Mission1/channels/channel_60.zip | ZIP/pickle | 1 | channel_60 | float32 | 14639410 | 2000-01-01T00:00:23.847000 | 2013-12-31T23:59:47.151000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 13 | YES | 31 |
| channel_61 | data/ESA-Mission1/channels/channel_61.zip | ZIP/pickle | 1 | channel_61 | float32 | 487448 | 2000-01-01T00:06:45.177000 | 2013-12-31T23:57:38.481000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_6 | 14 | YES | 5 |
| channel_62 | data/ESA-Mission1/channels/channel_62.zip | ZIP/pickle | 1 | channel_62 | float32 | 487448 | 2000-01-01T00:06:45.177000 | 2013-12-31T23:57:38.481000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_6 | 14 | YES | 5 |
| channel_63 | data/ESA-Mission1/channels/channel_63.zip | ZIP/pickle | 1 | channel_63 | float32 | 487448 | 2000-01-01T00:06:45.177000 | 2013-12-31T23:57:38.481000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_6 | 14 | YES | 5 |
| channel_64 | data/ESA-Mission1/channels/channel_64.zip | ZIP/pickle | 1 | channel_64 | float32 | 4810995 | 2000-01-01T00:02:24.552000 | 2013-12-31T23:59:17.856000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 15 | YES | 7 |
| channel_65 | data/ESA-Mission1/channels/channel_65.zip | ZIP/pickle | 1 | channel_65 | float32 | 4810995 | 2000-01-01T00:02:24.552000 | 2013-12-31T23:59:17.856000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 15 | YES | 8 |
| channel_66 | data/ESA-Mission1/channels/channel_66.zip | ZIP/pickle | 1 | channel_66 | float32 | 4810995 | 2000-01-01T00:02:24.552000 | 2013-12-31T23:59:17.856000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_6 | physical_unit_3 | 16 | YES | 16 |
| channel_67 | data/ESA-Mission1/channels/channel_67.zip | ZIP/pickle | 1 | channel_67 | float32 | 4810995 | 2000-01-01T00:02:24.552000 | 2013-12-31T23:59:17.856000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_5 | 17 | NO | 0 |
| channel_68 | data/ESA-Mission1/channels/channel_68.zip | ZIP/pickle | 1 | channel_68 | float32 | 4810995 | 2000-01-01T00:02:24.552000 | 2013-12-31T23:59:17.856000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_5 | 17 | NO | 0 |
| channel_69 | data/ESA-Mission1/channels/channel_69.zip | ZIP/pickle | 1 | channel_69 | float32 | 4810995 | 2000-01-01T00:02:24.552000 | 2013-12-31T23:59:17.856000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_5 | 17 | NO | 0 |
| channel_7 | data/ESA-Mission1/channels/channel_7.zip | ZIP/pickle | 1 | channel_7 | float32 | 3589376 | 2000-01-01T00:01:51.549000 | 2013-12-31T23:59:32.106000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_2 | 2 | NO | 0 |
| channel_70 | data/ESA-Mission1/channels/channel_70.zip | ZIP/pickle | 1 | channel_70 | float32 | 14670328 | 2000-01-01T00:00:05.463000 | 2013-12-31T23:59:58.767000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_3 | physical_unit_4 | 18 | YES | 27 |
| channel_71 | data/ESA-Mission1/channels/channel_71.zip | ZIP/pickle | 1 | channel_71 | float32 | 14666814 | 2000-01-01T00:00:19.344000 | 2013-12-31T23:59:42.648000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_3 | physical_unit_4 | 18 | YES | 26 |
| channel_72 | data/ESA-Mission1/channels/channel_72.zip | ZIP/pickle | 1 | channel_72 | float32 | 14668450 | 2000-01-01T00:00:03.219000 | 2013-12-31T23:59:56.523000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_3 | physical_unit_4 | 18 | YES | 28 |
| channel_73 | data/ESA-Mission1/channels/channel_73.zip | ZIP/pickle | 1 | channel_73 | float32 | 14669336 | 2000-01-01T00:00:17.094000 | 2013-12-31T23:59:40.398000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_3 | physical_unit_4 | 18 | YES | 35 |
| channel_74 | data/ESA-Mission1/channels/channel_74.zip | ZIP/pickle | 1 | channel_74 | float32 | 19286353 | 2000-01-01T00:00:00.969000 | 2013-12-31T23:59:54.273000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_3 | physical_unit_4 | 18 | YES | 34 |
| channel_75 | data/ESA-Mission1/channels/channel_75.zip | ZIP/pickle | 1 | channel_75 | float32 | 14667583 | 2000-01-01T00:00:14.847000 | 2013-12-31T23:59:38.151000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_3 | physical_unit_4 | 18 | YES | 35 |
| channel_76 | data/ESA-Mission1/channels/channel_76.zip | ZIP/pickle | 1 | channel_76 | float32 | 14671647 | 2000-01-01T00:00:28.722000 | 2013-12-31T23:59:52.023000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_3 | physical_unit_4 | 18 | YES | 33 |
| channel_8 | data/ESA-Mission1/channels/channel_8.zip | ZIP/pickle | 1 | channel_8 | float32 | 3589376 | 2000-01-01T00:01:51.549000 | 2013-12-31T23:59:32.106000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_2 | 2 | NO | 0 |
| channel_9 | data/ESA-Mission1/channels/channel_9.zip | ZIP/pickle | 1 | channel_9 | float32 | 3589376 | 2000-01-01T00:01:51.549000 | 2013-12-31T23:59:32.106000 | DatetimeIndex | timezone-naive | monotonic, 0 duplicate timestamps | subsystem_1 | physical_unit_2 | 2 | NO | 0 |

All 76 archives contain a timezone-naive `DatetimeIndex`; no archive has duplicate timestamps and every index is monotonically increasing.
Combined telemetry record count: 744856895.

## Label and annotation relationship

- `labels.csv`: 3589 rows
- `anomaly_types.csv`: 200 rows
- `anomaly_types.csv` null counts: `Dimensionality`: 4 nulls, `Locality`: 4 nulls, `Length`: 4 nulls (all 4 `Communication Gap` events).
- `labels.csv` links `Channel` to `ID`; `StartTime` and `EndTime` are `Z`-suffixed label timestamps.
- `anomaly_types.csv` links `ID` to `Class`, `Subclass`, `Category`, `Dimensionality`, `Locality`, and `Length`.
- The channel table's `Target=YES/NO` flag is separate from the anomaly label relationship.

## Telecommand schema

- Telecommand ZIP archives inspected: 698
- Telecommand distinct structural schemas: 1
- Telecommand root CSV rows: 698
- Root CSV columns: Telecommand, Priority
- Sequential inspection time: 40.215525 seconds
- Each telecommand archive is represented by an independently named one-column series (for example `telecommand_1` through `telecommand_698`).
- Observed telecommand values are one-hot indicator data: `uint8` dtype with a timezone-naive `DatetimeIndex`.
- No telecommand archive inspection returned an unsafe path or pickle opcode error.
- `telecommands.csv` contains `Telecommand` and `Priority`; Priority is an integer metadata column.
- Metadata caveats are dataset-level: communication-gap and rare-event annotations are not channel CSV telemetry columns, and channel metadata with `Target=NO` must not be inferred as target telemetry.

All 698 telecommand archives share 1 structural schema (1-column `uint8` + timezone-naive `DatetimeIndex`), differing only in indicator column name (`telecommand_1`..`telecommand_698`).
