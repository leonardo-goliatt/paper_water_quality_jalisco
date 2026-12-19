#!/usr/bin/env python3
"""Sample SoilGrids 2.0 and VIIRS annual night lights at station coordinates.

Run with GDAL_HTTP_UNSAFESSL=YES in this VM because the local proxy presents a
certificate chain GDAL rejects. Values are stored with source scale factors
applied where documented by the provider.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
import argparse, json, math, sys
from pathlib import Path
import numpy as np
import pandas as pd
import rasterio
from rasterio.warp import transform
from rasterio.windows import from_bounds

BASE = ROOT / "pressure"
_args=argparse.ArgumentParser(); _args.add_argument('--force',action='store_true',help='download again even if outputs exist'); _args=_args.parse_args()
_outputs=[BASE/"station_soil_nightlights.csv",BASE/"soil_nightlights_summary.json"]
if not _args.force and all(x.exists() for x in _outputs):
    print("Soil/nightlights outputs already present; skipping download and rebuild. Use --force to download again."); sys.exit(0)
stations = pd.read_csv(BASE.parent / "stations_inventory.csv").rename(
    columns={"latitud": "lat", "longitud": "lon"})
unique = stations.drop_duplicates(["lat", "lon"]).copy()
out = unique[["lat", "lon"]].copy()
status = {}

# SoilGrids properties, 0-5 cm mean. d_factor from REST metadata.
soil = {"clay": 10, "sand": 10, "silt": 10, "phh2o": 10, "soc": 10, "nitrogen": 100}
for prop, factor in soil.items():
    url = f"https://files.isric.org/soilgrids/latest/data/{prop}/{prop}_0-5cm_mean.vrt"
    try:
        with rasterio.open(url) as ds:
            xs, ys = transform("EPSG:4326", ds.crs, unique.lon.tolist(), unique.lat.tolist())
            vals = np.array([v[0] for v in ds.sample(zip(xs, ys))], dtype=float)
            vals[vals == -32768] = np.nan
            out[f"soil_{prop}_0_5cm"] = vals / factor
        status[f"soil_{prop}"] = {"ok": True, "n_valid": int(np.isfinite(vals).sum()), "url": url}
    except Exception as e:
        status[f"soil_{prop}"] = {"ok": False, "error": str(e), "url": url}

# VIIRS annual composites via OpenGeoHub Zenodo COGs. Stored scale is 0-2000
# for original 0-200 radiance scale, so divide by 10.
for year in [2013, 2018, 2023]:
    name = f"nightlights.average_viirs.v21_m_500m_s_{year}0101_{year}1231_go_epsg4326_v20250904.tif"
    url = f"https://zenodo.org/api/records/17057876/files/{name}/content"
    try:
        point, means, maxs = [], {1: [], 3: [], 5: [], 10: []}, {1: [], 3: [], 5: [], 10: []}
        with rasterio.open("/vsicurl/" + url) as ds:
            point = np.array([v[0] for v in ds.sample(zip(unique.lon, unique.lat))], dtype=float)
            point[point == -32768] = np.nan
            for _, s in unique.iterrows():
                for b in means:
                    dlat = b / 111.32
                    dlon = b / (111.32 * math.cos(math.radians(s.lat)))
                    win = from_bounds(s.lon-dlon, s.lat-dlat, s.lon+dlon, s.lat+dlat, ds.transform)
                    arr = ds.read(1, window=win).astype(float)
                    arr[arr == -32768] = np.nan
                    # circular mask in pixel coordinates
                    yy, xx = np.mgrid[0:arr.shape[0], 0:arr.shape[1]]
                    cy, cx = (arr.shape[0]-1)/2, (arr.shape[1]-1)/2
                    mask = ((yy-cy)/max(cy, 1))**2 + ((xx-cx)/max(cx, 1))**2 <= 1
                    vals = arr[mask]
                    means[b].append(np.nanmean(vals) if np.isfinite(vals).any() else np.nan)
                    maxs[b].append(np.nanmax(vals) if np.isfinite(vals).any() else np.nan)
        out[f"viirs_{year}_point"] = point / 10.0
        for b in means:
            out[f"viirs_{year}_mean_{b}km"] = np.array(means[b]) / 10.0
            out[f"viirs_{year}_max_{b}km"] = np.array(maxs[b]) / 10.0
        status[f"viirs_{year}"] = {"ok": True, "n_valid_point": int(np.isfinite(point).sum()),
                                   "url": url, "record": "https://zenodo.org/records/17057876"}
    except Exception as e:
        status[f"viirs_{year}"] = {"ok": False, "error": str(e), "url": url}

merged = stations.merge(out, on=["lat", "lon"], how="left")
merged.to_csv(BASE / "station_soil_nightlights.csv", index=False)
(BASE / "soil_nightlights_summary.json").write_text(json.dumps(
    {"stations_rows": int(len(stations)), "unique_coordinates": int(len(unique)),
     "layers": status, "feature_columns": [c for c in out.columns if c not in ["lat", "lon"]]},
    ensure_ascii=False, indent=2))
print(json.dumps(status, ensure_ascii=False, indent=2))
_failed=[k for k,v in status.items() if not v.get("ok")]
if _failed:
    raise SystemExit(f"Mandatory soil/nightlights layers failed: {_failed}. Summary written; outputs must not be treated as a complete snapshot.")

# Keep the joined table used downstream in sync when pressure features exist.
_pressure=BASE/"station_pressure_features.csv"
if _pressure.exists():
    _pressure_df=pd.read_csv(_pressure,low_memory=False)
    _extra=[c for c in merged.columns if c not in _pressure_df.columns]
    _pressure_df.merge(merged[["Clave"]+_extra],on="Clave",how="left").to_csv(BASE/"station_pressure_all.csv",index=False)
