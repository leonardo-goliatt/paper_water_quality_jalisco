"""Camada ERA5/ERA5-Land via Open-Meteo para Jalisco, sem credencial CDS.

Acesso usado (publico, sem chave): Open-Meteo Historical Weather API.
- models=era5_land (0,1 grau): temperature_2m horaria e umidade do solo
  0-7, 7-28 e 28-100 cm, agregadas a medias diarias UTC.
- models=era5 (0,25 grau): precipitation_sum, wind_speed_10m_mean/max e
  et0_fao_evapotranspiration diarios. No Open-Meteo, precipitation,
  wind_speed_10m e et0 retornam nulos com models=era5_land; runoff e
  evapotranspiration retornam nulos nos dois modelos. Runoff e evaporacao
  real do ERA5-Land ficam pendentes de CDS/GEE com credencial.
Defasagens usam dias estritamente anteriores a coleta.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
import argparse, hashlib, json, time, urllib.parse, urllib.request
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

BASE = ROOT / "era5"
CACHE = BASE / "cache"; CACHE.mkdir(exist_ok=True)
START, END = "2008-11-01", "2024-02-29"
WINDOWS = (1, 3, 7, 14, 30, 90)
API = "https://archive-api.open-meteo.com/v1/archive?"

def fetch(name, params, force=False):
    path = CACHE / name
    if not force and path.exists() and path.stat().st_size > 1000:
        return json.loads(path.read_text()), path
    url = API + urllib.parse.urlencode(params)
    for attempt in range(8):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "jalisco-era5-research/1.0"})
            with urllib.request.urlopen(req, timeout=300) as r:
                data = r.read()
            doc = json.loads(data)
            path.write_bytes(data)
            return doc, path
        except Exception as e:
            print("retry", name, attempt, repr(e), flush=True)
            if attempt == 7: raise
            wait=60*(2**attempt) if "429" in str(e) else 15*(attempt+1)
            print("waiting",wait,"seconds",flush=True); time.sleep(wait)

def as_list(doc):
    return doc if isinstance(doc, list) else [doc]

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--force',action='store_true',help='download again even if outputs/cache exist'); args=ap.parse_args()
    if not args.force and (BASE/"analytic_table_era5.csv").exists():
        print("ERA5 analytic table already present; skipping download and rebuild. Use --force to download again."); return
    stations = pd.read_csv(ROOT / "stations_inventory.csv", dtype={"Clave": str})
    coords = sorted(set(zip(stations.latitud, stations.longitud)))
    print("coordenadas unicas", len(coords), flush=True)
    daily_by_coord, land_by_coord, grid_rows, cache_files = {}, {}, [], []

    # ERA5 diario: precipitacao, vento, ET0, temperatura (contraste)
    for i in range(0, len(coords), 2):
        batch = coords[i:i+2]
        doc, path = fetch(f"era5_daily_pair{i//2}.json", force=args.force, params={
            "latitude": ",".join(str(c[0]) for c in batch),
            "longitude": ",".join(str(c[1]) for c in batch),
            "start_date": START, "end_date": END,
            "daily": "precipitation_sum,temperature_2m_mean,wind_speed_10m_mean,wind_speed_10m_max,et0_fao_evapotranspiration",
            "models": "era5", "timezone": "UTC", "cell_selection": "nearest"})
        cache_files.append(path)
        for coord, item in zip(batch, as_list(doc)):
            d = pd.DataFrame(item["daily"]); d["date"] = pd.to_datetime(d.pop("time"))
            daily_by_coord[coord] = d
            grid_rows.append({"lat": coord[0], "lon": coord[1], "source": "era5",
                              "grid_lat": item["latitude"], "grid_lon": item["longitude"],
                              "elevation_m": item.get("elevation")})
        print("era5 daily pair", i//2, "ok", flush=True); time.sleep(3)

    # ERA5-Land horario em blocos de 5 coordenadas x 4 anos
    year_blocks = [(2008,2011),(2012,2015),(2016,2019),(2020,2024)]
    land_parts = {c: [] for c in coords}
    for i in range(0, len(coords), 5):
        batch = coords[i:i+5]
        for y0, y1 in year_blocks:
            doc, path = fetch(f"era5land_hourly_batch{i//5}_{y0}_{y1}.json", force=args.force, params={
                "latitude": ",".join(str(c[0]) for c in batch),
                "longitude": ",".join(str(c[1]) for c in batch),
                "start_date": max(START, f"{y0}-01-01"), "end_date": min(END, f"{y1}-12-31"),
                "hourly": "temperature_2m,soil_moisture_0_to_7cm,soil_moisture_7_to_28cm,soil_moisture_28_to_100cm",
                "models": "era5_land", "timezone": "UTC", "cell_selection": "nearest"})
            cache_files.append(path)
            for coord, item in zip(batch, as_list(doc)):
                h = pd.DataFrame(item["hourly"])
                h["date"] = pd.to_datetime(h.pop("time")).dt.normalize()
                agg = h.groupby("date", as_index=False).mean(numeric_only=True)
                land_parts[coord].append(agg)
                if y0 == 2008:
                    grid_rows.append({"lat": coord[0], "lon": coord[1], "source": "era5_land",
                                      "grid_lat": item["latitude"], "grid_lon": item["longitude"],
                                      "elevation_m": item.get("elevation")})
            print("era5land batch", i//5, y0, y1, "ok", flush=True)
    for coord, parts in land_parts.items():
        land_by_coord[coord] = (pd.concat(parts).drop_duplicates("date")
                                .sort_values("date").reset_index(drop=True))

    # Series diarias unificadas por coordenada
    series = {}
    coverage = []
    for coord in coords:
        d = daily_by_coord[coord].merge(land_by_coord[coord], on="date", how="outer",
                                        suffixes=("_era5", "_land")).sort_values("date")
        d = d.set_index("date").reindex(pd.date_range(START, END, freq="D")).reset_index(names="date")
        series[coord] = d
        coverage.append({"lat": coord[0], "lon": coord[1], "days": len(d),
                         **{c: int(d[c].notna().sum()) for c in d.columns if c != "date"}})
    pd.DataFrame(grid_rows).to_csv(BASE / "era5_grid_cells.csv", index=False)
    pd.DataFrame(coverage).to_csv(BASE / "era5_coverage_by_coordinate.csv", index=False)

    MIN_WINDOW_COVERAGE=0.8
    def _window(seg,w,fn):
        seg=np.asarray(seg,dtype=float)
        return float(fn(seg[np.isfinite(seg)])) if len(seg)>=w and np.isfinite(seg).mean()>=MIN_WINDOW_COVERAGE else np.nan
    def features(coord, when):
        s = series[coord]
        idx = s["date"].searchsorted(when)
        out = {}
        precip = s["precipitation_sum"].to_numpy(dtype=float)
        for w in WINDOWS:
            seg = precip[max(0, idx-w):idx]
            out[f"era_precip_sum_{w}d"] = _window(seg,w,np.sum)
            out[f"era_precip_coverage_{w}d"] = float(np.isfinite(seg).mean()) if len(seg)==w else np.nan
        for w in (7, 30):
            seg = precip[max(0, idx-w):idx]
            out[f"era_precip_max_{w}d"] = _window(seg,w,np.max)
        seg30 = precip[max(0, idx-30):idx][::-1]
        out["era_precip_api30"] = float(np.nansum(seg30 * 0.9**np.arange(len(seg30)))) if len(seg30)==30 and np.isfinite(seg30).mean()>=MIN_WINDOW_COVERAGE else np.nan
        dry = 0
        for v in precip[max(0, idx-90):idx][::-1]:
            if np.isnan(v) or v >= 1.0: break
            dry += 1
        out["era_dry_days_before"] = float(dry)
        mean_vars = {
            "temperature_2m": "era_land_t2m", "soil_moisture_0_to_7cm": "era_soil_0_7",
            "soil_moisture_7_to_28cm": "era_soil_7_28", "soil_moisture_28_to_100cm": "era_soil_28_100",
            "wind_speed_10m_mean": "era_wind_mean", "wind_speed_10m_max": "era_wind_max",
            "et0_fao_evapotranspiration": "era_et0"}
        for col, name in mean_vars.items():
            arr = s[col].to_numpy(dtype=float)
            for w in WINDOWS:
                seg = arr[max(0, idx-w):idx]
                out[f"{name}_mean_{w}d"] = _window(seg,w,np.mean)
        # somas de ET0 nas janelas hidrologicas
        et0 = s["et0_fao_evapotranspiration"].to_numpy(dtype=float)
        for w in WINDOWS:
            seg = et0[max(0, idx-w):idx]
            out[f"era_et0_sum_{w}d"] = _window(seg,w,np.sum)
        # balanco simples chuva menos ET0 (proxy, nao e runoff)
        for w in (7, 30, 90):
            out[f"era_precip_minus_et0_{w}d"] = out[f"era_precip_sum_{w}d"] - out[f"era_et0_sum_{w}d"]
        return out

    d = pd.read_csv(ROOT / "analytic_table_climate.csv", parse_dates=["date"])
    feats = [features((r.lat, r.lon), r.date) if pd.notna(r.lat) else {} for r in d.itertuples()]
    era = pd.DataFrame(feats)
    out = pd.concat([d.reset_index(drop=True), era], axis=1)
    out.to_csv(BASE / "analytic_table_era5.csv", index=False)
    era_cols = list(era.columns)
    print("linhas", len(out), "features era", len(era_cols),
          "nulos era", int(era.isna().sum().sum()), flush=True)

    # Conjuntos: sonda, NASA reduzido (definicao do relatorio climatico), ERA reduzido, combinado
    nasa_reduced = ["precip_sum_1d","precip_sum_3d","precip_sum_7d","precip_sum_14d",
                    "precip_sum_30d","precip_sum_90d","precip_max_7d","precip_max_30d",
                    "precip_api30","dry_days_before","t2m_mean_7d","t2m_mean_30d",
                    "ws2m_mean_7d","ws2m_mean_30d"]
    # confere contra climate_reduced_ablation: precip = so chuva; reduced = chuva+temp+vento
    era_precip = [c for c in era_cols if c.startswith("era_precip") or c == "era_dry_days_before"]
    era_reduced = era_precip + [f"era_land_t2m_mean_{w}d" for w in (7,30)] + \
                  [f"era_wind_mean_mean_{w}d" for w in (7,30)] + \
                  [f"era_soil_0_7_mean_{w}d" for w in (1,7,30)] + \
                  [f"era_soil_7_28_mean_{w}d" for w in (7,30)] + \
                  [f"era_et0_sum_{w}d" for w in (7,30)]
    probe5 = ["temp","ph","do","ec_log","turb_log1p"]
    probe4 = ["temp","ph","do","ec_log"]
    def sets(probe, tag):
        return {tag: probe,
                f"{tag}_nasa_precip": probe + nasa_reduced[:10],
                f"{tag}_nasa_reduced": probe + nasa_reduced,
                f"{tag}_era_precip": probe + era_precip,
                f"{tag}_era_reduced": probe + era_reduced,
                f"{tag}_nasa_era_reduced": probe + nasa_reduced + era_reduced,
                f"{tag}_era_full": probe + era_cols,
                "era_reduced_only": era_reduced}
    models = {
        "logistica": lambda: make_pipeline(StandardScaler(), LogisticRegression(C=1, max_iter=1000)),
        "HGB": lambda: HistGradientBoostingClassifier(max_iter=120, learning_rate=0.06,
                                                      max_leaf_nodes=15, random_state=42)}
    def run(frame, setdict, label):
        rows, folds = [], []
        for scheme in ["body", "body_time"]:
            fold_list = []
            for b in sorted(frame.body.unique()):
                if scheme == "body":
                    te = frame.body == b; tr = frame.body != b
                else:
                    te = (frame.body == b) & (frame.date >= "2022-01-01")
                    tr = (frame.body != b) & (frame.date < "2022-01-01")
                fold_list.append((b, tr, te))
            for sname, cols in setdict.items():
                for mname, mk in models.items():
                    vals = []
                    for fold, tr, te in fold_list:
                        m = mk(); m.fit(frame.loc[tr, cols], frame.loc[tr, "y"])
                        p = m.predict_proba(frame.loc[te, cols])[:, 1]
                        y = frame.loc[te, "y"].to_numpy()
                        k = max(1, int(round(0.3 * len(y))))
                        cap = y[np.argsort(-p)[:k]].sum() / y.sum() if y.sum() else np.nan
                        v = [roc_auc_score(y,p), average_precision_score(y,p),
                             brier_score_loss(y,p), cap]
                        vals.append(v)
                        folds.append({"base":label,"scheme":scheme,"set":sname,"model":mname,
                                      "fold":fold,"n_test":int(te.sum()),"prevalence":float(y.mean()),
                                      "auc":v[0],"ap":v[1],"brier":v[2],"capture30":v[3]})
                    rows.append({"base":label,"scheme":scheme,"set":sname,"model":mname,
                                 **dict(zip(["auc","ap","brier","capture30"], np.mean(vals,axis=0)))})
        return rows, folds

    qc = (out.ph.between(0,14)) & (out.ec > 0) & (out.do >= 0) & (out.cf > 0) & out.lat.notna()
    need = probe5 + nasa_reduced + era_cols + ["y","date"]
    core5 = out[qc & (out.turb >= 0)].dropna(subset=need).copy()
    core4 = out[qc].dropna(subset=probe4 + nasa_reduced + era_cols + ["y","date"]).copy()
    print("core5", len(core5), core5.body.value_counts().to_dict())
    print("core4", len(core4), core4.body.value_counts().to_dict())
    rows, folds = [], []
    for frame, sd, label in [(core5, sets(probe5,"probe5"), "core5_4corpos"),
                             (core4, sets(probe4,"probe4"), "probe4_5corpos")]:
        r, f = run(frame, sd, label); rows += r; folds += f
    res = pd.DataFrame(rows)
    res.to_csv(BASE / "era5_ablation_macro.csv", index=False)
    pd.DataFrame(folds).to_csv(BASE / "era5_ablation_per_fold.csv", index=False)
    manifest = {
        "access": "Open-Meteo Historical Weather API, public, no API key; CDS not used (no local credential)",
        "api": API.rstrip("?"), "start": START, "end": END,
        "unique_coordinates": len(coords), "samples_joined": int(len(out)),
        "era5_land_variables": ["temperature_2m hourly", "soil_moisture_0_to_7cm",
                                "soil_moisture_7_to_28cm", "soil_moisture_28_to_100cm"],
        "era5_variables": ["precipitation_sum", "temperature_2m_mean", "wind_speed_10m_mean",
                           "wind_speed_10m_max", "et0_fao_evapotranspiration"],
        "unavailable_via_this_route": ["runoff", "actual evaporation/evapotranspiration",
                                       "ERA5-Land precipitation/wind/ET0 in Open-Meteo (nulls)"],
        "lag_rule": "windows end the day before collection; collection day excluded; UTC days",
        "windows_days": list(WINDOWS), "era_features": era_cols,
        "nasa_reduced_features": nasa_reduced, "era_reduced_features": era_reduced,
        "core5_n": int(len(core5)), "probe4_n": int(len(core4)),
        "cache_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in cache_files},
        "results": res.round(4).to_dict("records")}
    (BASE / "era5_ablation_results.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    print(res.round(3).to_string(index=False))

if __name__ == "__main__":
    main()
