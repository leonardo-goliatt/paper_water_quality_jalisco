#!/usr/bin/env python3
"""First extraction of pressure/context layers for Jalisco stations.

Outputs station-level aggregates only. Raw public catalogs are cached under raw/.
No holder names or tax IDs are requested from REPDA.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
import argparse, io, json, math, os, re, subprocess, sys, time, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import requests

BASE = ROOT / "pressure"
RAW = BASE / "raw"
RAW.mkdir(parents=True, exist_ok=True)
STATIONS = BASE.parent / "stations_inventory.csv"
HEADERS = {"User-Agent": "Mozilla/5.0 (research extraction; Jalisco water quality)"}
BBOX = (-104.35, 19.45, -102.05, 21.85)  # lonmin, latmin, lonmax, latmax
BUFFERS_KM = [1, 3, 5, 10, 25]
STATUS = {}
_args=argparse.ArgumentParser(); _args.add_argument('--force',action='store_true',help='download again even if outputs exist'); _args=_args.parse_args()
_outputs=[BASE/"station_pressure_features.csv",BASE/"unique_coordinate_pressure_features.csv",BASE/"extraction_summary.json"]
if not _args.force and all(x.exists() for x in _outputs):
    print("Pressure outputs already present; skipping download and rebuild. Use --force to download again."); sys.exit(0)

def get(url, **kw):
    last = None
    for attempt in range(4):
        try:
            r = requests.get(url, headers=HEADERS, timeout=kw.pop("timeout", 90), **kw)
            r.raise_for_status()
            return r
        except Exception as e:
            last = e
            time.sleep(2 * (attempt + 1))
    raise last

def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, [lat1, lon1, lat2, lon2])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = np.sin(dlat/2)**2 + np.cos(lat1)*np.cos(lat2)*np.sin(dlon/2)**2
    return 6371.0088 * 2 * np.arcsin(np.sqrt(a))

def point_aggregates(st, pts, prefix, value_cols=None):
    """st unique stations; pts DataFrame with lat/lon. Returns dict by coord key."""
    value_cols = value_cols or []
    out = {}
    if pts.empty:
        return out
    plat = pts["lat"].to_numpy(float); plon = pts["lon"].to_numpy(float)
    vals = {c: pd.to_numeric(pts[c], errors="coerce").fillna(0).to_numpy(float) for c in value_cols}
    for _, s in st.iterrows():
        d = haversine_km(s.lat, s.lon, plat, plon)
        rec = {f"{prefix}_nearest_km": float(np.min(d))}
        for b in BUFFERS_KM:
            m = d <= b
            rec[f"{prefix}_n_{b}km"] = int(m.sum())
            for c in value_cols:
                rec[f"{prefix}_{c}_sum_{b}km"] = float(vals[c][m].sum())
        out[(round(s.lat, 8), round(s.lon, 8))] = rec
    return out

def merge_records(st, records):
    rows = []
    for _, s in st.iterrows():
        r = records.get((round(s.lat, 8), round(s.lon, 8)), {})
        rows.append(r)
    return pd.DataFrame(rows, index=st.index)

stations = pd.read_csv(STATIONS)
stations = stations.rename(columns={"latitude": "lat", "longitude": "lon",
                                    "latitud": "lat", "longitud": "lon"})
unique = stations.drop_duplicates(["lat", "lon"]).copy()
features = unique[["lat", "lon"]].copy()

# ---------- CONAGUA REPDA ----------
repda_specs = {
    "repda_discharge": (0, "FID,LONDEC,LATDEC,VOLDESC,VOLEXTRAN,VOLCONAN,VOLDESAN,TIP_DESC,PROC_DESC,RECE_DESC,ULT_MODIF",
                        ["VOLDESC", "VOLDESAN"]),
    "repda_groundwater": (1, "FID,LONDEC,LATDEC,VOLEXTANUA,VOL_CONS,USO_SUB,ULT_MODIF",
                          ["VOLEXTANUA", "VOL_CONS"]),
    "repda_surface": (2, "FID,LONDEC,LATDEC,VOLEXTANUA,VOL_CONS,USO_SUP,ULT_MODIF",
                      ["VOLEXTANUA", "VOL_CONS"]),
}
for prefix, (layer, fields, value_cols) in repda_specs.items():
    try:
        url = f"https://sigagis.conagua.gob.mx/ArcGIS/rest/services/LocREPDA1/MapServer/{layer}/query"
        params = {"where": "1=1", "geometry": ",".join(map(str, BBOX)),
                  "geometryType": "esriGeometryEnvelope", "inSR": 4326,
                  "spatialRel": "esriSpatialRelIntersects", "outFields": fields,
                  "returnGeometry": "false", "f": "json"}
        # ArcGIS 10.05 service ignores resultOffset; paginate by FID cursor.
        rows = []
        last_fid = -1
        while True:
            page_params = dict(params, where=f"FID>{last_fid}", orderByFields="FID")
            data = get(url, params=page_params).json()
            page = [f["attributes"] for f in data.get("features", [])]
            if not page:
                break
            rows.extend(page)
            new_last = max(int(r["FID"]) for r in page)
            if len(page) < 1000 or new_last == last_fid:
                break
            last_fid = new_last
        df = pd.DataFrame(rows).rename(columns={"LATDEC": "lat", "LONDEC": "lon"})
        df = df.dropna(subset=["lat", "lon"])
        df = df[(df.lon.between(BBOX[0], BBOX[2])) & (df.lat.between(BBOX[1], BBOX[3]))]
        df.to_csv(RAW / f"{prefix}_bbox.csv", index=False)
        agg = merge_records(unique, point_aggregates(unique, df, prefix, value_cols))
        features = pd.concat([features, agg], axis=1)
        # use/type composition inside 10 km for the two abstraction layers and discharge type
        type_col = {"repda_discharge": "TIP_DESC", "repda_groundwater": "USO_SUB", "repda_surface": "USO_SUP"}[prefix]
        comp = []
        for _, s in unique.iterrows():
            d = haversine_km(s.lat, s.lon, df.lat.to_numpy(float), df.lon.to_numpy(float))
            sub = df[d <= 10]
            top = sub[type_col].fillna("").astype(str).str.strip().replace("", "SEM_TIPO").value_counts()
            comp.append({f"{prefix}_top_type_10km": top.index[0] if len(top) else "",
                         f"{prefix}_top_type_n_10km": int(top.iloc[0]) if len(top) else 0})
        features = pd.concat([features, pd.DataFrame(comp, index=unique.index)], axis=1)
        STATUS[prefix] = {"ok": True, "n_bbox": int(len(df)), "url": url,
                          "note": "Permitted points in bbox; volumes as published, units/dictionary to confirm before modelling."}
    except Exception as e:
        STATUS[prefix] = {"ok": False, "error": str(e)}

# ---------- CEA Jalisco PTAR inventory PDF ----------
try:
    url = "https://www.ceajalisco.gob.mx/doc/INVENTARIO%20JULIO%202026_PAGINA-CEAJ.pdf"
    pdf = RAW / "cea_jalisco_ptar_inventario_julio_2026.pdf"
    if not pdf.exists():
        pdf.write_bytes(get(url).content)
    txt = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], text=True)
    (RAW / "cea_jalisco_ptar_inventario_julio_2026.txt").write_text(txt)
    pat = re.compile(r"^\s*(\d+)\s+(.*?)\s+(\d{1,2})\s+(\d{1,2})\s+(\.?\d+(?:\.\d+)?)\s+(\d{2,3})\s+(\d{1,2})\s+(\.?\d+(?:\.\d+)?)\s+.*?(\d+(?:\.\d+)?)\s+(EN OPERACIÓN|FUERA DE OPERACIÓN)\s+(\d+(?:\.\d+)?)\s*$")
    rows = []
    for line in txt.splitlines():
        m = pat.match(line)
        if not m:
            continue
        no, nameblock, lag, lam, las, log_, lom, los, design, status, oper = m.groups()
        lat = int(lag) + int(lam)/60 + float(las)/3600
        lon = -(int(log_) + int(lom)/60 + float(los)/3600)
        rows.append({"no": int(no), "nameblock": re.sub(r"\s+", " ", nameblock).strip(),
                     "lat": lat, "lon": lon, "design_lps": float(design),
                     "status": status, "operating_lps": float(oper)})
    ptar = pd.DataFrame(rows)
    ptar.to_csv(RAW / "cea_jalisco_ptar_parsed.csv", index=False)
    for label, sub in [("ptar_all", ptar), ("ptar_operating", ptar[ptar.status.str.startswith("EN")]),
                       ("ptar_out", ptar[ptar.status.str.startswith("FUERA")])]:
        agg = merge_records(unique, point_aggregates(unique, sub, label, ["design_lps", "operating_lps"]))
        features = pd.concat([features, agg], axis=1)
    STATUS["cea_ptar"] = {"ok": True, "n_parsed": int(len(ptar)),
                          "n_operating": int((ptar.status.str.startswith("EN")).sum()),
                          "url": url, "note": "State inventory dated July 2026 in filename; after sampling period, use as context/sensitivity."}
except Exception as e:
    STATUS["cea_ptar"] = {"ok": False, "error": str(e)}

# ---------- SIH dam and hydrometric catalogs ----------
sih_specs = {
    "sih_dam": "https://sih.conagua.gob.mx/basedatos/Presas/0_Catalogo_de_presas.csv",
    "sih_hydro_station": "https://sih.conagua.gob.mx/basedatos/Hidros/0_Catalogo%20de%20estaciones%20hidrometricas.csv",
}
for prefix, url in sih_specs.items():
    try:
        raw = get(url).content
        (RAW / f"{prefix}_catalog.csv").write_bytes(raw)
        df = pd.read_csv(io.BytesIO(raw), encoding="latin1")
        cols = {c.strip().lower(): c for c in df.columns}
        latc = next(c for k, c in cols.items() if "latitud" in k)
        lonc = next(c for k, c in cols.items() if "longitud" in k)
        namec = next((c for k, c in cols.items() if "nombre" in k), df.columns[2])
        keyc = next((c for k, c in cols.items() if "clave" in k), df.columns[1])
        pts = pd.DataFrame({"lat": pd.to_numeric(df[latc], errors="coerce"),
                            "lon": pd.to_numeric(df[lonc], errors="coerce"),
                            "name": df[namec].astype(str), "key": df[keyc].astype(str)}).dropna()
        agg = merge_records(unique, point_aggregates(unique, pts, prefix))
        nearest = []
        for _, s in unique.iterrows():
            d = haversine_km(s.lat, s.lon, pts.lat.to_numpy(float), pts.lon.to_numpy(float))
            j = int(np.argmin(d))
            nearest.append({f"{prefix}_nearest_name": pts.iloc[j]["name"],
                            f"{prefix}_nearest_key": pts.iloc[j]["key"]})
        features = pd.concat([features, agg, pd.DataFrame(nearest, index=unique.index)], axis=1)
        STATUS[prefix] = {"ok": True, "n_catalog": int(len(pts)), "url": url,
                          "note": "Catalog proximity only; historical series per key not yet extracted."}
    except Exception as e:
        STATUS[prefix] = {"ok": False, "error": str(e), "url": url}

# ---------- Elevation and local slope, Open-Meteo ----------
try:
    def elevations(coords):
        out = []
        for i in range(0, len(coords), 100):
            chunk = coords[i:i+100]
            r = get("https://api.open-meteo.com/v1/elevation",
                    params={"latitude": ",".join(f"{a:.6f}" for a, b in chunk),
                            "longitude": ",".join(f"{b:.6f}" for a, b in chunk)})
            out.extend(r.json()["elevation"])
        return np.array(out, dtype=float)
    coords = list(zip(unique.lat, unique.lon))
    elev = elevations(coords)
    dlat = 0.5 / 111.32
    dlon = 0.5 / (111.32 * np.cos(np.radians(unique.lat.to_numpy(float))))
    north = elevations([(a + dlat, b) for a, b in coords])
    south = elevations([(a - dlat, b) for a, b in coords])
    east = elevations([(a, b + d) for (a, b), d in zip(coords, dlon)])
    west = elevations([(a, b - d) for (a, b), d in zip(coords, dlon)])
    grad = np.sqrt(((north-south)/1000.0)**2 + ((east-west)/1000.0)**2)
    features["elevation_m"] = elev
    features["slope_500m_deg"] = np.degrees(np.arctan(grad))
    features["relief_500m_m"] = np.maximum.reduce([north, south, east, west, elev]) - np.minimum.reduce([north, south, east, west, elev])
    STATUS["elevation"] = {"ok": True, "n": int(len(elev)), "url": "https://api.open-meteo.com/v1/elevation",
                           "note": "Copernicus DEM via Open-Meteo; slope from cardinal offsets at 500 m."}
except Exception as e:
    STATUS["elevation"] = {"ok": False, "error": str(e)}

# ---------- HydroRIVERS nearest reach ----------
try:
    import shapefile  # pyshp, in jalisco venv
    url = "https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_na_shp.zip"
    zpath = RAW / "HydroRIVERS_v10_na_shp.zip"
    if not zpath.exists():
        with requests.get(url, headers=HEADERS, stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(zpath, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
    with zipfile.ZipFile(zpath) as z:
        shp_name = [n for n in z.namelist() if n.lower().endswith(".shp")][0]
        stem = shp_name[:-4]
        reader = shapefile.Reader(shp=io.BytesIO(z.read(stem + ".shp")),
                                  dbf=io.BytesIO(z.read(stem + ".dbf")),
                                  shx=io.BytesIO(z.read(stem + ".shx")))
    fields = [f[0] for f in reader.fields[1:]]
    reaches = []
    for sr in reader.iterShapeRecords():
        rec = dict(zip(fields, sr.record))
        pts = sr.shape.points
        if not pts:
            continue
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        if max(xs) < BBOX[0] or min(xs) > BBOX[2] or max(ys) < BBOX[1] or min(ys) > BBOX[3]:
            continue
        reaches.append((rec, pts))
    def seg_dist_km(lat, lon, a, b):
        # local equirectangular projection around station
        kx = 111.32 * math.cos(math.radians(lat)); ky = 110.57
        ax, ay = (a[0]-lon)*kx, (a[1]-lat)*ky
        bx, by = (b[0]-lon)*kx, (b[1]-lat)*ky
        dx, dy = bx-ax, by-ay
        t = 0 if dx == dy == 0 else max(0, min(1, -(ax*dx+ay*dy)/(dx*dx+dy*dy)))
        return math.hypot(ax+t*dx, ay+t*dy)
    rows = []
    for _, s in unique.iterrows():
        best = None
        len_by_buffer = {b: 0.0 for b in BUFFERS_KM}
        for rec, pts in reaches:
            dmin = min(seg_dist_km(s.lat, s.lon, pts[i], pts[i+1]) for i in range(len(pts)-1)) if len(pts) > 1 else 1e9
            length = float(rec.get("LENGTH_KM") or 0)
            for b in BUFFERS_KM:
                if dmin <= b:
                    len_by_buffer[b] += length
            if best is None or dmin < best[0]:
                best = (dmin, rec)
        dmin, rec = best
        row = {"hydrorivers_nearest_km": dmin,
               "hydrorivers_id": rec.get("HYRIV_ID"),
               "hydrorivers_next_down": rec.get("NEXT_DOWN"),
               "hydrorivers_upland_skm": rec.get("UPLAND_SKM"),
               "hydrorivers_dis_av_cms": rec.get("DIS_AV_CMS"),
               "hydrorivers_ord_stra": rec.get("ORD_STRA"),
               "hydrorivers_length_km": rec.get("LENGTH_KM")}
        for b in BUFFERS_KM:
            row[f"hydrorivers_reach_length_sum_{b}km"] = len_by_buffer[b]
        rows.append(row)
    features = pd.concat([features, pd.DataFrame(rows, index=unique.index)], axis=1)
    STATUS["hydrorivers"] = {"ok": True, "n_reaches_bbox": int(len(reaches)), "url": url,
                             "note": "Nearest reach can be wrong for lake stations; upland area is reach attribute, not station catchment delineation."}
except Exception as e:
    STATUS["hydrorivers"] = {"ok": False, "error": str(e)}

# ---------- SEMARNAT mining concessions, polygon centroids ----------
try:
    url = "https://geomaticasig1.semarnat.gob.mx/arcgis/rest/services/aps/Diagnostico_Lerma_Santiago/MapServer/19/query"
    # Service rejects pagination and ignores returnCentroid; 526 polygons in
    # bbox fit one response. Represent each polygon by its bbox centre.
    params = {"where": "1=1", "geometry": ",".join(map(str, BBOX)),
              "geometryType": "esriGeometryEnvelope", "inSR": 4326,
              "spatialRel": "esriSpatialRelIntersects",
              "outFields": "FID,Titulo,Lote,Municipio,Estado,Superficie",
              "returnGeometry": "true", "outSR": 4326, "f": "json"}
    data = get(url, params=params).json()
    rows = []
    for f in data.get("features", []):
        a = dict(f.get("attributes", {}))
        rings = (f.get("geometry") or {}).get("rings") or []
        pts = [p for ring in rings for p in ring]
        if pts:
            a["lon"] = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2
            a["lat"] = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
        rows.append(a)
    mining = pd.DataFrame(rows).dropna(subset=["lat", "lon"])
    mining["Superficie"] = pd.to_numeric(mining["Superficie"], errors="coerce")
    mining.to_csv(RAW / "semarnat_mining_concessions_bbox.csv", index=False)
    agg = merge_records(unique, point_aggregates(unique, mining, "mining_concession", ["Superficie"]))
    features = pd.concat([features, agg], axis=1)
    STATUS["mining_concessions"] = {"ok": True, "n_bbox": int(len(mining)), "url": url,
                                    "note": "Concesiones mineras vigentes 2024 polygons represented by bbox centre; concession is not proof of active extraction."}
except Exception as e:
    STATUS["mining_concessions"] = {"ok": False, "error": str(e)}

# ---------- OpenStreetMap via Overpass mirrors ----------
try:
    bbox = f"{BBOX[1]},{BBOX[0]},{BBOX[3]},{BBOX[2]}"
    query = f"""[out:json][timeout:120];
(
  nwr["man_made"="wastewater_plant"]({bbox});
  nwr["landuse"="industrial"]({bbox});
  nwr["landuse"="quarry"]({bbox});
  nwr["landuse"="landfill"]({bbox});
  nwr["industrial"]({bbox});
);
out center tags;"""
    data = None; used = None
    for mirror in ["https://overpass.kumi.systems/api/interpreter"]:
        try:
            r = requests.post(mirror, data={"data": query}, headers=HEADERS, timeout=60)
            r.raise_for_status(); data = r.json(); used = mirror; break
        except Exception:
            continue
    if data is None:
        raise RuntimeError("all Overpass mirrors failed or at capacity")
    (RAW / "osm_pressure_features.json").write_text(json.dumps(data))
    rows = []
    for el in data.get("elements", []):
        lat = el.get("lat", el.get("center", {}).get("lat"))
        lon = el.get("lon", el.get("center", {}).get("lon"))
        if lat is None:
            continue
        tags = el.get("tags", {})
        kind = ("wastewater" if tags.get("man_made") == "wastewater_plant" else
                tags.get("landuse") or "industrial_tag")
        rows.append({"lat": lat, "lon": lon, "kind": kind, "name": tags.get("name", "")})
    osm = pd.DataFrame(rows)
    osm.to_csv(RAW / "osm_pressure_features.csv", index=False)
    for kind in ["wastewater", "industrial", "quarry", "landfill"]:
        sub = osm[osm.kind == kind]
        agg = merge_records(unique, point_aggregates(unique, sub, f"osm_{kind}"))
        features = pd.concat([features, agg], axis=1)
    STATUS["osm"] = {"ok": True, "n": int(len(osm)), "counts": osm.kind.value_counts().to_dict(),
                     "url": used, "note": "OSM completeness varies; absence is not evidence of absence."}
except Exception as e:
    STATUS["osm"] = {"ok": False, "error": str(e)}

# Roads separately: length of major roads approximated by segment midpoints in buffer.
try:
    bbox = f"{BBOX[1]},{BBOX[0]},{BBOX[3]},{BBOX[2]}"
    query = f"""[out:json][timeout:120];
way["highway"~"^(motorway|trunk|primary|secondary|tertiary)$"]({bbox});
out geom;"""
    data = None; used = None
    for mirror in ["https://overpass.kumi.systems/api/interpreter"]:
        try:
            r = requests.post(mirror, data={"data": query}, headers=HEADERS, timeout=60)
            r.raise_for_status(); data = r.json(); used = mirror; break
        except Exception:
            continue
    if data is None:
        raise RuntimeError("all Overpass mirrors failed or at capacity")
    segs = []
    for el in data.get("elements", []):
        geom = el.get("geometry", [])
        for a, b in zip(geom, geom[1:]):
            length = float(haversine_km(a["lat"], a["lon"], b["lat"], b["lon"]))
            segs.append({"lat": (a["lat"]+b["lat"])/2, "lon": (a["lon"]+b["lon"])/2, "length_km": length})
    segdf = pd.DataFrame(segs)
    agg = merge_records(unique, point_aggregates(unique, segdf, "osm_major_road", ["length_km"]))
    features = pd.concat([features, agg], axis=1)
    STATUS["osm_roads"] = {"ok": True, "n_segments": int(len(segdf)), "url": used,
                           "note": "Major roads only; segment assigned to buffer by midpoint."}
except Exception as e:
    STATUS["osm_roads"] = {"ok": False, "error": str(e)}

# Map unique-coordinate features back to all 55 inventory rows.
merged = stations.merge(features, on=["lat", "lon"], how="left", suffixes=("", "_feat"))
merged.to_csv(BASE / "station_pressure_features.csv", index=False)
features_out = unique.merge(features, on=["lat", "lon"], how="left", suffixes=("", "_feat"))
features_out.to_csv(BASE / "unique_coordinate_pressure_features.csv", index=False)
summary = {
    "stations_rows": int(len(stations)),
    "unique_coordinates": int(len(unique)),
    "bbox_lon_lat": BBOX,
    "buffers_km": BUFFERS_KM,
    "layers": STATUS,
    "feature_columns": [c for c in merged.columns if c not in stations.columns],
}
(BASE / "extraction_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
print(json.dumps(summary, ensure_ascii=False, indent=2))
_failed=[k for k,v in STATUS.items() if not v.get("ok")]
if _failed:
    raise SystemExit(f"Mandatory pressure layers failed: {_failed}. Summary written to extraction_summary.json; outputs must not be treated as a complete snapshot.")

# Keep the joined table used downstream in sync when soil/nightlights exist.
_soil=BASE/"station_soil_nightlights.csv"
if _soil.exists():
    _soil_df=pd.read_csv(_soil,low_memory=False)
    _extra=[c for c in _soil_df.columns if c not in merged.columns]
    merged.merge(_soil_df[["Clave"]+_extra],on="Clave",how="left").to_csv(BASE/"station_pressure_all.csv",index=False)
