# Jalisco: infrastructure, access, and terrain

Generated at 2026-12-18T20:26:20.519639+00:00.

## Coverage

- 50 unique coordinates and 55 station labels (aliases share a row).
- OSM via Overpass, endpoint pool: https://overpass-api.de/api/interpreter, https://lz4.overpass-api.de/api/interpreter, https://z.overpass-api.de/api/interpreter, https://overpass.private.coffee/api/interpreter, https://overpass.kumi.systems/api/interpreter, https://overpass.openstreetmap.fr/api/interpreter; the final run read the raw cache.
- Returned OSM database timestamp: 2026-12-18T19:52:33Z, 2026-12-18T19:53:34Z, 2026-12-18T19:55:35Z, 2026-12-18T19:57:36Z, 2026-12-18T20:00:38Z, 2026-12-18T20:01:43Z, 2026-12-18T20:02:48Z, 2026-12-18T20:03:49Z, 2026-12-18T20:04:51Z, 2026-12-18T20:05:51Z, 2026-12-18T20:07:51Z, 2026-12-18T20:08:50Z, 2026-12-18T20:09:49Z, 2026-12-18T20:11:51Z, 2026-12-18T20:12:50Z, 2026-12-18T20:13:49Z, 2026-12-18T20:14:55Z, 2026-12-18T20:15:58Z, 2026-12-18T20:17:02Z, 2026-12-18T20:18:05Z, 2026-12-18T20:19:04Z, 2026-12-18T20:20:06Z, 2026-12-18T20:21:06Z, 2026-12-18T20:22:05Z, 2026-12-18T20:23:06Z, 2026-12-18T20:24:06Z.
- Terrain: SRTM 30 m via OpenTopoData (`srtm30m`), a 250-1000 m grid, and a 30/90 m cross for slope and aspect.

## OSM categories: stations with a feature inside the search radius

| Category | Radius (m) | Stations | Median distance to nearest feature (m) |
|---|---:|---:|---:|
| road | 5000 | 50/50 | 126 |
| major_road | 5000 | 45/50 | 740 |
| bridge | 10000 | 50/50 | 894 |
| hospital | 10000 | 42/50 | 4413 |
| health | 10000 | 43/50 | 2916 |
| school | 10000 | 50/50 | 1290 |
| wastewater | 10000 | 37/50 | 3996 |
| water_works | 10000 | 4/50 | 6608 |
| industrial | 5000 | 26/50 | 4170 |
| urban_landuse | 5000 | 43/50 | 1354 |
| settlement | 10000 | 49/50 | 1486 |
| water_body | 5000 | 44/50 | 0 |
| waterway | 5000 | 50/50 | 136 |
| drinking_water | 10000 | 9/50 | 9216 |
| public_transport | 10000 | 39/50 | 3686 |
| railway_station | 10000 | 11/50 | 8184 |
| dam | 10000 | 20/50 | 9317 |
| landfill | 10000 | 10/50 | 7157 |
| mining | 10000 | 7/50 | 11921 |

## Terrain by water body (medians)

| Water body | SRTM elevation (m) | 90 m slope (degrees) | 1 km relief (m) | Distance to road (m) | Distance to settlement (m) |
|---|---:|---:|---:|---:|---:|
| Laguna de Cajititlán | 1548 | 0.4 | 30 | 465 | 874 |
| Laguna de Zapotlán | 1498 | 0.0 | 8 | 544 | 2384 |
| Río Santiago | 1510 | 2.1 | 80 | 13 | 885 |
| Río Verde | 1534 | 4.7 | 156 | 7 | 2754 |
| Río Zula-Lerma | 1530 | 0.7 | 24 | 2 | 1167 |

## Files

- `03_infrastructure_terrain.py`: reproducible script with the full Overpass query.
- `station_features.csv`: one row per unique coordinate.
- `features_by_clave.csv`: one row per station label, ready to join by the source key `Clave`.
- `osm_category_summary.csv`, `metadata.json`, and `cache/` with raw OSM responses and SRTM samples.

## Limitations

- OSM is a current snapshot. Present-day infrastructure applied to 2009-2024 samples measures current access and pressure context, with declared anachronism.
- OSM completeness varies between urban and rural areas. Absence of a hospital, school, or treatment plant in OSM may reflect missing mapping.
- Distance is Euclidean to the geometry. Travel time requires a road network and routing, a separate step.
- Distance to shore is a proxy: the nearest OSM water feature or watercourse. A station inside a water polygon receives zero.
- SRTM is a 2000 surface model, with noise over water, vegetation, and urban areas. Slope at a lake or river station measures the sampled surroundings and should be read as context.
- Urban, industrial, and water area fractions are 100 m grid estimates inside the circle. Road length uses 50 m subsegments.
- An empty `nearest_m` means no feature was found. A value above the nominal radius comes from the lake-basin bounding box and is flagged in `*_nearest_censored_*`.
- Overpass mirrors returned different database timestamps, including one from 2026-07-24. The layer mixes nearby OSM snapshots, with dates in `metadata.json`.
