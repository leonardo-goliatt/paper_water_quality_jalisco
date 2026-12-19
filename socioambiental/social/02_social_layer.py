#!/usr/bin/env python3
"""Build Jalisco social layer from CONAPO/IIEG shapes and INEGI Census 2020.

Outputs station-level point/buffer social features and merges them to the
climate analytic table by rounded latitude/longitude. Raw downloads are kept
in social/raw. Buffer population for AGEB polygons uses areal interpolation
(uniform population inside each AGEB). Locality buffers allocate the whole
locality population when its CONAPO point falls inside the buffer.
"""
from pathlib import Path
import argparse, hashlib, io, json, math, time, zipfile
import numpy as np
import pandas as pd
import urllib.request
import shapefile
from pyproj import Transformer
from shapely.geometry import Point, shape
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[1]
SOCIAL = ROOT / "social"
RAW = SOCIAL / "raw"
SOURCES = {
    "conapo_ageb_shape.zip": "https://iieg.gob.mx/ns/wp-content/uploads/2023/12/IMAGBEUrb2020.zip",
    "conapo_locality_points_shape.zip": "https://iieg.gob.mx/ns/wp-content/uploads/2023/12/IMLocPuntoJAL2020.zip",
    "conapo_locality_areas_shape.zip": "https://iieg.gob.mx/ns/wp-content/uploads/2023/12/IMLocAreaJAL2020.zip",
    "inegi_ageb_14_cpv2020_csv.zip": "https://www.inegi.org.mx/contenidos/programas/ccpv/2020/datosabiertos/ageb_manzana/ageb_mza_urbana_14_cpv2020_csv.zip",
    "inegi_iter_14_cpv2020_csv.zip": "https://www.inegi.org.mx/contenidos/programas/ccpv/2020/datosabiertos/iter/iter_14_cpv2020_csv.zip",
}
# Local filenames used during first execution; canonical names above on rerun.
ALIASES = {
    "conapo_ageb_shape.zip": "IMAGBEUrb2020.zip",
    "conapo_locality_points_shape.zip": "IMLocPuntoJAL2020.zip",
    "conapo_locality_areas_shape.zip": "IMLocAreaJAL2020.zip",
    "inegi_ageb_14_cpv2020_csv.zip": "ageb_mza_urbana_14_cpv2020_csv.zip",
    "inegi_iter_14_cpv2020_csv.zip": "iter_14_cpv2020_csv.zip",
}
BUFFERS_M = [1000, 3000, 5000, 10000]
TO_M = Transformer.from_crs("EPSG:4326", "EPSG:6372", always_xy=True)

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def ensure_sources(force=False):
    RAW.mkdir(parents=True, exist_ok=True)
    manifest = []
    for canonical, url in SOURCES.items():
        path = RAW / canonical
        alias = RAW / ALIASES[canonical]
        if not force and not path.exists() and alias.exists():
            path = alias
        if force or not path.exists():
            last=None
            for attempt in range(5):
                try:
                    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
                    with urllib.request.urlopen(req, timeout=180) as r:
                        path.write_bytes(r.read())
                    break
                except Exception as e:
                    last=e; print(f"download retry {attempt+1}/5 {canonical}: {e}",flush=True); time.sleep(5*(attempt+1))
            else:
                outputs=[SOCIAL/"stations_social.csv",SOCIAL/"social_summary.json"]
                if all(x.exists() for x in outputs):
                    print(f"WARNING download failed for {canonical}; existing social outputs found, keeping them and skipping rebuild.")
                    raise SystemExit(0)
                raise last
        manifest.append({"file": path.name, "url": url, "bytes": path.stat().st_size, "sha256": sha256(path)})
    return manifest

def read_shape_zip(path):
    with zipfile.ZipFile(path) as z:
        shp = [n for n in z.namelist() if n.lower().endswith(".shp")][0]
        base = shp[:-4]
        reader = shapefile.Reader(
            shp=io.BytesIO(z.read(base + ".shp")),
            dbf=io.BytesIO(z.read(base + ".dbf")),
            shx=io.BytesIO(z.read(base + ".shx")),
            encoding="utf-8",
        )
        rows = []
        for rec, shp_rec in zip(reader.records(), reader.shapes()):
            row = rec.as_dict()
            row["geometry"] = shape(shp_rec.__geo_interface__)
            rows.append(row)
    return pd.DataFrame(rows)

def project_geom(geom):
    from shapely.ops import transform
    return transform(lambda x, y, z=None: TO_M.transform(x, y), geom)

def num(s):
    return pd.to_numeric(pd.Series(s).replace({"*": np.nan, "N/D": np.nan, "": np.nan}), errors="coerce")

def weighted(values, weights):
    v = np.asarray(values, dtype=float); w = np.asarray(weights, dtype=float)
    ok = np.isfinite(v) & np.isfinite(w) & (w > 0)
    return float(np.sum(v[ok] * w[ok]) / np.sum(w[ok])) if ok.any() else np.nan

def read_inegi(zip_path, marker, usecols):
    with zipfile.ZipFile(zip_path) as z:
        name = [n for n in z.namelist() if marker in n and n.endswith(".csv")][0]
        raw = z.read(name)
        for enc in ("utf-8-sig", "latin1"):
            try:
                return pd.read_csv(io.BytesIO(raw), usecols=usecols, dtype=str, low_memory=False, encoding=enc)
            except (UnicodeDecodeError, ValueError):
                continue
        raise RuntimeError(f"Could not read {name}")

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--force',action='store_true',help='download again even if outputs/cache exist'); args=ap.parse_args()
    outputs=[SOCIAL/"stations_social.csv",SOCIAL/"social_summary.json",SOCIAL/"source_manifest.json"]
    if not args.force and all(x.exists() for x in outputs):
        print("Social outputs already present; skipping download and rebuild. Use --force to download again.")
        return
    manifest = ensure_sources(force=args.force)
    paths = {k: (RAW / k if (RAW / k).exists() else RAW / ALIASES[k]) for k in SOURCES}

    stations = pd.read_csv(ROOT / "stations_inventory.csv")
    stations["lat_key"] = stations["latitud"].round(6)
    stations["lon_key"] = stations["longitud"].round(6)
    uniq = stations.groupby(["lat_key", "lon_key"], as_index=False).agg(
        station_keys=("Clave", lambda x: ";".join(map(str, x))),
        station_names=("Descripción", lambda x: ";".join(map(str, x))),
        bodies=("Cuenca", lambda x: ";".join(sorted(set(map(str, x))))),
        n_aliases=("Clave", "count"),
    ).rename(columns={"lat_key": "lat", "lon_key": "lon"})
    assert len(uniq) == 50, len(uniq)

    ageb = read_shape_zip(paths["conapo_ageb_shape.zip"])
    loc_area = read_shape_zip(paths["conapo_locality_areas_shape.zip"])
    loc_pt = read_shape_zip(paths["conapo_locality_points_shape.zip"])
    for df in [ageb, loc_area, loc_pt]:
        df["geom_m"] = df["geometry"].map(project_geom)
    for c in ["POB_TOTAL", "P6A14NAE", "SBASC", "PSDSS", "OVSDE", "OVSEE", "OVSAE", "OVPT", "OVHAC", "IM_2020", "IMN_2020"]:
        if c in ageb: ageb[c] = num(ageb[c])
    for df in [loc_area, loc_pt]:
        for c in ["IM_2020", "IMN_2020"]: df[c] = num(df[c])

    inegi_cols = ["ENTIDAD", "MUN", "NOM_MUN", "LOC", "NOM_LOC", "AGEB", "MZA", "POBTOT", "P15YM_AN", "P15YM_SE", "GRAPROES", "PSINDER", "TVIVPARHAB", "VPH_AGUADV", "VPH_AGUAFV", "VPH_EXCSA", "VPH_DRENAJ", "VPH_NODREN", "VPH_C_SERV", "VPH_NDEAED", "VPH_SINCINT"]
    inegi_ageb = read_inegi(paths["inegi_ageb_14_cpv2020_csv.zip"], "conjunto_de_datos_ageb", inegi_cols)
    inegi_ageb = inegi_ageb[(inegi_ageb.MZA == "000") & (inegi_ageb.AGEB != "0000")].copy()
    inegi_ageb["CVEGEO"] = inegi_ageb.ENTIDAD.str.zfill(2) + inegi_ageb.MUN.str.zfill(3) + inegi_ageb.LOC.str.zfill(4) + inegi_ageb.AGEB.str.zfill(4)
    for c in inegi_cols[8:]: inegi_ageb[c] = num(inegi_ageb[c])
    ageb = ageb.merge(inegi_ageb.drop(columns=["ENTIDAD", "MUN", "NOM_MUN", "LOC", "NOM_LOC", "AGEB", "MZA"]), on="CVEGEO", how="left", suffixes=("", "_inegi"))

    iter_cols = ["ENTIDAD", "MUN", "NOM_MUN", "LOC", "NOM_LOC", "POBTOT", "P15YM_AN", "P15YM_SE", "GRAPROES", "PSINDER", "TVIVPARHAB", "VPH_AGUADV", "VPH_AGUAFV", "VPH_EXCSA", "VPH_DRENAJ", "VPH_NODREN", "VPH_C_SERV", "VPH_NDEAED", "VPH_SINCINT"]
    iter_loc = read_inegi(paths["inegi_iter_14_cpv2020_csv.zip"], "conjunto_de_datos_iter", iter_cols)
    iter_loc = iter_loc[~iter_loc.LOC.isin(["0000", "9998", "9999"])].copy()
    iter_loc["CVENUEVE"] = iter_loc.ENTIDAD.str.zfill(2) + iter_loc.MUN.str.zfill(3) + iter_loc.LOC.str.zfill(4)
    for c in iter_cols[5:]: iter_loc[c] = num(iter_loc[c])
    loc_pt = loc_pt.merge(iter_loc.drop(columns=["ENTIDAD", "MUN", "NOM_MUN", "LOC", "NOM_LOC"]), on="CVENUEVE", how="left")
    loc_area = loc_area.merge(iter_loc.drop(columns=["ENTIDAD", "MUN", "NOM_MUN", "LOC", "NOM_LOC"]), left_on="CVEGEO", right_on="CVENUEVE", how="left")

    ageb_tree = STRtree(ageb.geom_m.tolist())
    loc_area_tree = STRtree(loc_area.geom_m.tolist())
    loc_pt_tree = STRtree(loc_pt.geom_m.tolist())

    out = []
    for _, st in uniq.iterrows():
        x, y = TO_M.transform(st.lon, st.lat)
        pt = Point(x, y)
        row = st.to_dict()

        # Point-in-polygon and nearest AGEB / locality area.
        for prefix, df, tree in [("ageb", ageb, ageb_tree), ("locality_area", loc_area, loc_area_tree)]:
            cand = tree.query(pt, predicate="intersects")
            hit = None
            for idx in cand:
                if df.geom_m.iloc[idx].covers(pt):
                    hit = idx; break
            nearest_idx = tree.nearest(pt)
            nearest = df.iloc[nearest_idx]
            row[f"{prefix}_point_match"] = bool(hit is not None)
            row[f"{prefix}_nearest_distance_m"] = float(nearest.geom_m.distance(pt))
            src = df.iloc[hit] if hit is not None else nearest
            row[f"{prefix}_cvegeo"] = src.get("CVEGEO")
            row[f"{prefix}_municipality"] = src.get("NOM_MUN")
            row[f"{prefix}_locality"] = src.get("NOM_LOC")
            row[f"{prefix}_im2020"] = src.get("IM_2020")
            row[f"{prefix}_imn2020"] = src.get("IMN_2020")
            row[f"{prefix}_gm2020"] = src.get("GM_2020")
            if prefix == "ageb":
                row["ageb_population"] = src.get("POB_TOTAL")
                row["ageb_pct_no_water"] = src.get("OVSAE")
                row["ageb_pct_no_drainage_toilet"] = src.get("OVSDE")
                row["ageb_pct_no_health_coverage"] = src.get("PSDSS")
                row["ageb_pct_no_basic_education"] = src.get("SBASC")
                row["ageb_inegi_population"] = src.get("POBTOT")
                row["ageb_inegi_households"] = src.get("TVIVPARHAB")
                row["ageb_inegi_pct_households_no_water"] = 100 * src.get("VPH_AGUAFV", np.nan) / src.get("TVIVPARHAB", np.nan) if pd.notna(src.get("TVIVPARHAB")) and src.get("TVIVPARHAB") else np.nan
                row["ageb_inegi_pct_households_no_drainage"] = 100 * src.get("VPH_NODREN", np.nan) / src.get("TVIVPARHAB", np.nan) if pd.notna(src.get("TVIVPARHAB")) and src.get("TVIVPARHAB") else np.nan

        # Nearest locality point with ITER variables.
        nidx = loc_pt_tree.nearest(pt)
        near = loc_pt.iloc[nidx]
        row.update({
            "nearest_locality_cvegeo": near.CVENUEVE,
            "nearest_locality_name": near.NOM_LOC,
            "nearest_locality_municipality": near.NOM_MUN,
            "nearest_locality_distance_m": float(near.geom_m.distance(pt)),
            "nearest_locality_im2020": near.IM_2020,
            "nearest_locality_imn2020": near.IMN_2020,
            "nearest_locality_gm2020": near.GM_2020,
            "nearest_locality_population": near.POBTOT,
            "nearest_locality_pct_households_no_water": 100 * near.VPH_AGUAFV / near.TVIVPARHAB if pd.notna(near.TVIVPARHAB) and near.TVIVPARHAB else np.nan,
            "nearest_locality_pct_households_no_drainage": 100 * near.VPH_NODREN / near.TVIVPARHAB if pd.notna(near.TVIVPARHAB) and near.TVIVPARHAB else np.nan,
        })

        # Buffers: AGEB areal interpolation + locality centroid allocation.
        for radius in BUFFERS_M:
            km = radius // 1000
            buf = pt.buffer(radius)
            idxs = ageb_tree.query(buf, predicate="intersects")
            pops, imns, nowater, nodrain, health, educ = [], [], [], [], [], []
            hh, hh_nowater, hh_nodrain = [], [], []
            for idx in idxs:
                g = ageb.geom_m.iloc[idx]
                frac = g.intersection(buf).area / g.area if g.area else 0
                if frac <= 0: continue
                pop_alloc = ageb.POB_TOTAL.iloc[idx] * frac
                pops.append(pop_alloc); imns.append(ageb.IMN_2020.iloc[idx])
                nowater.append(ageb.OVSAE.iloc[idx]); nodrain.append(ageb.OVSDE.iloc[idx])
                health.append(ageb.PSDSS.iloc[idx]); educ.append(ageb.SBASC.iloc[idx])
                hh_alloc = ageb.TVIVPARHAB.iloc[idx] * frac if pd.notna(ageb.TVIVPARHAB.iloc[idx]) else np.nan
                hh.append(hh_alloc)
                hh_nowater.append(ageb.VPH_AGUAFV.iloc[idx] * frac if pd.notna(ageb.VPH_AGUAFV.iloc[idx]) else np.nan)
                hh_nodrain.append(ageb.VPH_NODREN.iloc[idx] * frac if pd.notna(ageb.VPH_NODREN.iloc[idx]) else np.nan)
            pop = float(np.nansum(pops)) if pops else np.nan  # no AGEB coverage is missing, not zero population
            row[f"ageb_buffer{km}km_has_coverage"] = bool(pops)
            row[f"ageb_buffer{km}km_population_areal"] = pop
            row[f"ageb_buffer{km}km_imn_popweighted"] = weighted(imns, pops)
            row[f"ageb_buffer{km}km_pct_no_water_popweighted"] = weighted(nowater, pops)
            row[f"ageb_buffer{km}km_pct_no_drainage_toilet_popweighted"] = weighted(nodrain, pops)
            row[f"ageb_buffer{km}km_pct_no_health_popweighted"] = weighted(health, pops)
            row[f"ageb_buffer{km}km_pct_no_basic_education_popweighted"] = weighted(educ, pops)
            row[f"ageb_buffer{km}km_households_areal"] = float(np.nansum(hh)) if hh else np.nan
            row[f"ageb_buffer{km}km_pct_households_no_water"] = 100 * np.nansum(hh_nowater) / np.nansum(hh) if hh and np.nansum(hh) else np.nan
            row[f"ageb_buffer{km}km_pct_households_no_drainage"] = 100 * np.nansum(hh_nodrain) / np.nansum(hh) if hh and np.nansum(hh) else np.nan
            row[f"ageb_buffer{km}km_marginalization_adjusted_population_weight"] = pop * (1 - row[f"ageb_buffer{km}km_imn_popweighted"]) if np.isfinite(pop) and np.isfinite(row[f"ageb_buffer{km}km_imn_popweighted"]) else np.nan

            lidx = loc_pt_tree.query(buf, predicate="intersects")
            sub = loc_pt.iloc[lidx]
            lpop = sub.POBTOT.fillna(0).to_numpy(dtype=float)
            row[f"locality_buffer{km}km_n_localities"] = int(len(sub))
            row[f"locality_buffer{km}km_has_coverage"] = bool(len(sub))
            row[f"locality_buffer{km}km_population_centroid"] = float(lpop.sum()) if len(sub) else np.nan
            row[f"locality_buffer{km}km_imn_popweighted"] = weighted(sub.IMN_2020, lpop)
            row[f"locality_buffer{km}km_households"] = float(sub.TVIVPARHAB.fillna(0).sum())
            row[f"locality_buffer{km}km_pct_households_no_water"] = 100 * sub.VPH_AGUAFV.fillna(0).sum() / sub.TVIVPARHAB.fillna(0).sum() if sub.TVIVPARHAB.fillna(0).sum() else np.nan
            row[f"locality_buffer{km}km_pct_households_no_drainage"] = 100 * sub.VPH_NODREN.fillna(0).sum() / sub.TVIVPARHAB.fillna(0).sum() if sub.TVIVPARHAB.fillna(0).sum() else np.nan
            row[f"locality_buffer{km}km_marginalization_adjusted_population_weight"] = float(lpop.sum() * (1 - row[f"locality_buffer{km}km_imn_popweighted"])) if len(sub) and np.isfinite(row[f"locality_buffer{km}km_imn_popweighted"]) else np.nan

            # Locality-area polygons, including urban localities absent from point layer.
            aidx = loc_area_tree.query(buf, predicate="intersects")
            apops, aimns, ahh, ahh_nowater, ahh_nodrain = [], [], [], [], []
            for idx in aidx:
                g = loc_area.geom_m.iloc[idx]
                frac = g.intersection(buf).area / g.area if g.area else 0
                if frac <= 0: continue
                apops.append(loc_area.POBTOT.iloc[idx] * frac if pd.notna(loc_area.POBTOT.iloc[idx]) else np.nan)
                aimns.append(loc_area.IMN_2020.iloc[idx])
                ahh.append(loc_area.TVIVPARHAB.iloc[idx] * frac if pd.notna(loc_area.TVIVPARHAB.iloc[idx]) else np.nan)
                ahh_nowater.append(loc_area.VPH_AGUAFV.iloc[idx] * frac if pd.notna(loc_area.VPH_AGUAFV.iloc[idx]) else np.nan)
                ahh_nodrain.append(loc_area.VPH_NODREN.iloc[idx] * frac if pd.notna(loc_area.VPH_NODREN.iloc[idx]) else np.nan)
            apop = float(np.nansum(apops)) if apops else np.nan  # no locality-area coverage is missing
            row[f"locality_area_buffer{km}km_has_coverage"] = bool(apops)
            row[f"locality_area_buffer{km}km_population_areal"] = apop
            row[f"locality_area_buffer{km}km_imn_popweighted"] = weighted(aimns, apops)
            row[f"locality_area_buffer{km}km_households_areal"] = float(np.nansum(ahh)) if ahh else np.nan
            row[f"locality_area_buffer{km}km_pct_households_no_water"] = 100 * np.nansum(ahh_nowater) / np.nansum(ahh) if ahh and np.nansum(ahh) else np.nan
            row[f"locality_area_buffer{km}km_pct_households_no_drainage"] = 100 * np.nansum(ahh_nodrain) / np.nansum(ahh) if ahh and np.nansum(ahh) else np.nan
            row[f"locality_area_buffer{km}km_marginalization_adjusted_population_weight"] = apop * (1 - row[f"locality_area_buffer{km}km_imn_popweighted"]) if np.isfinite(apop) and np.isfinite(row[f"locality_area_buffer{km}km_imn_popweighted"]) else np.nan
        out.append(row)

    social = pd.DataFrame(out)
    social.to_csv(SOCIAL / "stations_social.csv", index=False)

    analytic = pd.read_csv(ROOT / "analytic_table_climate.csv")
    analytic["lat_key"] = analytic.lat.round(6); analytic["lon_key"] = analytic.lon.round(6)
    merged = analytic.merge(social, left_on=["lat_key", "lon_key"], right_on=["lat", "lon"], how="left", suffixes=("", "_social"))
    merged.to_csv(SOCIAL / "analytic_table_climate_social.csv", index=False)

    # Justice-ready observed burden summaries. These are descriptive, not model scores.
    # CONAPO IMN near 0 means greater marginalization; vulnerability V = 1 - IMN.
    # Single-source V: locality-area IMN only. AGEB and locality IMN are
    # different indices; fallback mixing put all 9 no-AGEB stations at the
    # top of V by scale. Locality-area covers all 50 coordinates at 5 km.
    _imn = pd.to_numeric(merged["locality_area_buffer5km_imn_popweighted"], errors="coerce")
    merged["vulnerability_5km"] = 1 - _imn
    merged["vulnerability_5km_source"] = pd.Series("locality_area", index=merged.index, dtype="string").where(_imn.notna())
    # Recompute outcome from cf: cached analytic tables may store y=0 where
    # fecal coliforms are missing; missing must stay missing, never negative.
    if "cf" in merged:
        merged["y"] = (pd.to_numeric(merged["cf"], errors="coerce") > 10000).astype(float).where(pd.to_numeric(merged["cf"], errors="coerce").notna())
    merged["vulnerability_tercile_5km"] = pd.qcut(merged["vulnerability_5km"], 3, labels=["lower", "middle", "higher"], duplicates="drop")
    burden = merged.groupby("vulnerability_tercile_5km", observed=True).agg(
        samples=("y", "count"), events=("y", "sum"), prevalence=("y", "mean"),
        stations=("station_keys", "nunique"),
        population_5km_station_mean=("locality_area_buffer5km_population_areal", "mean"),
        marginalization_adjusted_population_weight_5km_station_mean=("locality_area_buffer5km_marginalization_adjusted_population_weight", "mean"),
    ).reset_index()
    burden.to_csv(SOCIAL / "justice_observed_burden_by_vulnerability_tercile.csv", index=False)

    summary = {
        "sources": manifest,
        "source_pages": [
            "https://iieg.gob.mx/ns/?page_id=881",
            "https://www.datos.gob.mx/dataset/indices_marginacion",
            "https://www.inegi.org.mx/programas/ccpv/2020/",
        ],
        "stations_unique_coordinates": int(len(social)),
        "analytic_rows": int(len(analytic)),
        "analytic_rows_matched_social": int(merged.station_keys.notna().sum()),
        "ageb_point_matches": int(social.ageb_point_match.sum()),
        "locality_area_point_matches": int(social.locality_area_point_match.sum()),
        "nearest_ageb_distance_m_median": float(social.ageb_nearest_distance_m.median()),
        "nearest_locality_distance_m_median": float(social.nearest_locality_distance_m.median()),
        "buffers_m": BUFFERS_M,
        "buffer_methods": {
            "ageb": "areal interpolation of CONAPO AGEB polygons; population and households allocated by intersected polygon area fraction",
            "locality": "centroid allocation of CONAPO locality points joined to INEGI ITER; whole locality included when point is inside buffer",
        },
        "justice_metrics_prepared": [
            "population_buffer5km and marginalization_adjusted_population_weight_buffer5km (population x (1-IMN), a weight, not a headcount) as exposure weights",
            "observed event prevalence and burden by vulnerability tercile",
            "population-weighted and vulnerable-population-weighted capture once model probabilities are supplied",
            "missed events and minimum coverage by vulnerability tercile and water body",
            "laboratory cost to target sensitivity by vulnerability group",
        ],
        "limits": [
            "CONAPO AGEB layer covers urban AGEB polygons; water sampling points often fall outside inhabited polygons, so nearest AGEB and buffers are context, not residence of exposed users.",
            "Circular buffers ignore upstream contributing area, flow direction, lake tributaries and actual water use.",
            "Social variables are Census 2020 structural context applied to samples from 2009-2024; temporal claims need 2010/2020 harmonization or a restricted-period sensitivity analysis.",
            "Areal interpolation assumes uniform population inside AGEB polygons; locality centroid allocation can include or exclude whole localities at buffer edges.",
            "Vulnerability should enter prioritization and fairness evaluation; using it as a direct contamination predictor requires ablation and group-wise harm checks.",
        ],
    }
    (SOCIAL / "social_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    (SOCIAL / "source_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    print(json.dumps(summary, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
