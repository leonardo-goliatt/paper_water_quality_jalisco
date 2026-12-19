"""Camada climatica NASA POWER para Jalisco e ablacao sonda contra sonda mais clima.

Baixa serie diaria por coordenada unica de estacao, monta defasagens de chuva
e clima anteriores a data da coleta, junta as coletas core5 e probe4 e compara
conjuntos de variaveis em corpo novo, corpo novo e futuro e temporal.
Saidas em JSON e CSV ao lado deste script. Sem push.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
import argparse
import hashlib
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

BASE = ROOT
RAW = ROOT.parent / "data/raw"
CACHE = BASE / "nasa_power_cache"
CACHE.mkdir(exist_ok=True)
PARAMS = ["PRECTOTCORR", "T2M", "RH2M", "WS2M", "ALLSKY_SFC_SW_DWN", "PS"]
START, END = "20081101", "20240229"


def fetch(coord, force=False):
    lat, lon = coord
    name = f"power_{lat:.6f}_{lon:.6f}.json"
    path = CACHE / name
    if not force and path.exists() and path.stat().st_size > 1000:
        return path
    url = (
        "https://power.larc.nasa.gov/api/temporal/daily/point?parameters="
        + ",".join(PARAMS)
        + f"&community=RE&longitude={lon}&latitude={lat}&start={START}&end={END}&format=JSON"
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                data = r.read()
            json.loads(data)
            path.write_bytes(data)
            return path
        except Exception:
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))


def load_series(path):
    doc = json.loads(path.read_text())
    par = doc["properties"]["parameter"]
    dates = pd.to_datetime(sorted(par[PARAMS[0]].keys()), format="%Y%m%d")
    df = pd.DataFrame({"date": dates})
    for p in PARAMS:
        s = pd.Series(par[p])
        s.index = pd.to_datetime(s.index, format="%Y%m%d")
        df[p] = df["date"].map(s)
    df = df.replace(-999.0, np.nan).sort_values("date").reset_index(drop=True)
    return df


MIN_WINDOW_COVERAGE = 0.8

def _window(seg, w, fn):
    """NaN below 80% daily coverage; all-missing never becomes zero rain."""
    seg=np.asarray(seg,dtype=float)
    if len(seg)<w or np.isfinite(seg).mean()<MIN_WINDOW_COVERAGE: return np.nan
    return float(fn(seg[np.isfinite(seg)]))

def climate_features(series, when):
    """Defasagens usando dias estritamente anteriores a coleta."""
    idx = series["date"].searchsorted(when)  # primeiro dia >= coleta
    out = {}
    precip = series["PRECTOTCORR"].to_numpy()
    for w in (1, 3, 7, 14, 30, 90):
        seg = precip[max(0, idx - w):idx]
        out[f"precip_sum_{w}d"] = _window(seg,w,np.sum)
        out[f"precip_coverage_{w}d"] = float(np.isfinite(seg).mean()) if len(seg)==w else np.nan
    for w in (7, 30):
        seg = precip[max(0, idx - w):idx]
        out[f"precip_max_{w}d"] = _window(seg,w,np.max)
    seg30 = precip[max(0, idx - 30):idx][::-1]
    weights = 0.9 ** np.arange(len(seg30))
    out["precip_api30"] = float(np.nansum(seg30 * weights)) if len(seg30)==30 and np.isfinite(seg30).mean()>=MIN_WINDOW_COVERAGE else np.nan
    dry = 0
    for v in precip[max(0, idx - 90):idx][::-1]:
        if np.isnan(v) or v >= 1.0:
            break
        dry += 1
    out["dry_days_before"] = float(dry)
    for col, name in [("T2M", "t2m"), ("RH2M", "rh2m"), ("WS2M", "ws2m"),
                      ("ALLSKY_SFC_SW_DWN", "rad"), ("PS", "ps")]:
        arr = series[col].to_numpy()
        for w in (7, 30):
            seg = arr[max(0, idx - w):idx]
            out[f"{name}_mean_{w}d"] = _window(seg,w,np.mean)
    return out


def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--force',action='store_true',help='download again even if outputs/cache exist'); args=ap.parse_args()
    outputs=[BASE/'analytic_table_climate.csv',BASE/'climate_ablation_results.json']
    if not args.force and all(x.exists() for x in outputs):
        print('Climate outputs already present; skipping download and rebuild. Use --force to download again.'); return
    stations = pd.read_csv(BASE / "stations_inventory.csv", dtype={"Clave": str})
    stations["Clave"] = stations["Clave"].astype(str).str.strip()
    coords = sorted(set(zip(stations["latitud"], stations["longitud"])))
    print(f"coordenadas unicas: {len(coords)}")
    with ThreadPoolExecutor(max_workers=5) as ex:
        paths = list(ex.map(lambda c: fetch(c, force=args.force), coords))
    series_by_coord = {c: load_series(p) for c, p in zip(coords, paths)}
    coord_of = {r.Clave: (r.latitud, r.longitud) for r in stations.itertuples()}
    body_of = {r.Clave: r.Cuenca for r in stations.itertuples()}

    files = {"cajititlan": "caji", "zapotlan": "zapo", "santiago": "santi",
             "zula_lerma": "lerma", "verde": "verde"}
    cols = {"Temperatura": "temp", "pH": "ph", "Oxígeno disuelto": "do",
            "Conductividad": "ec", "Turbiedad": "turb",
            "Coliformes fecales": "cf", "fecha": "date", "est": "station"}
    frames = []
    for body, prefix in files.items():
        d = pd.read_csv(RAW / f"{prefix}_amb_tidy.csv")
        d = d.rename(columns=cols)
        for c in cols.values():
            if c not in d:
                d[c] = np.nan
        d = d[list(cols.values())].copy()
        d["body"] = body
        frames.append(d)
    d = pd.concat(frames, ignore_index=True)
    d["date"] = pd.to_datetime(d["date"], errors="coerce")
    d["station"] = d["station"].astype(str).str.strip()
    for c in ["temp", "ph", "do", "ec", "turb", "cf"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["lat"] = d["station"].map(lambda s: coord_of.get(s, (np.nan, np.nan))[0])
    d["lon"] = d["station"].map(lambda s: coord_of.get(s, (np.nan, np.nan))[1])
    print("linhas:", len(d), "sem coordenada:", int(d["lat"].isna().sum()),
          d.loc[d["lat"].isna(), "station"].unique()[:10])

    feats = []
    for r in d.itertuples():
        if pd.isna(r.lat) or pd.isna(r.date):
            feats.append({})
        else:
            feats.append(climate_features(series_by_coord[(r.lat, r.lon)], r.date))
    clim = pd.DataFrame(feats)
    d = pd.concat([d.reset_index(drop=True), clim], axis=1)
    d["month_sin"] = np.sin(2 * np.pi * d["date"].dt.month / 12)
    d["month_cos"] = np.cos(2 * np.pi * d["date"].dt.month / 12)
    d["ec_log"] = np.log10(d["ec"].where(d["ec"] > 0))
    d["turb_log1p"] = np.log1p(d["turb"].where(d["turb"] >= 0))
    d["y"] = (d["cf"] > 10000).astype(float).where(d["cf"].notna())
    assert d["y"].isna().equals(d["cf"].isna())
    d.to_csv(BASE / "analytic_table_climate.csv", index=False)

    climate_cols = list(clim.columns)
    probe5 = ["temp", "ph", "do", "ec_log", "turb_log1p"]
    min3 = ["ph", "do", "turb_log1p"]
    probe4 = ["temp", "ph", "do", "ec_log"]
    sets5 = {
        "probe5": probe5,
        "min3_ph_do_turb": min3,
        "probe5_month": probe5 + ["month_sin", "month_cos"],
        "probe5_climate": probe5 + climate_cols,
        "min3_climate": min3 + climate_cols,
        "climate_only": climate_cols,
    }
    sets4 = {"probe4": probe4, "probe4_climate": probe4 + climate_cols,
             "climate_only": climate_cols}
    models = {
        "logistica": lambda: make_pipeline(StandardScaler(), LogisticRegression(C=1, max_iter=1000)),
        "RF": lambda: RandomForestClassifier(n_estimators=300, min_samples_leaf=5, n_jobs=2, random_state=42),
        "HGB": lambda: HistGradientBoostingClassifier(max_iter=120, learning_rate=0.06, max_leaf_nodes=15, random_state=42),
    }

    def run(frame, sets, label):
        rows, per_fold = [], []
        for scheme in ["body", "body_time", "temporal"]:
            folds = []
            if scheme == "temporal":
                folds = [("2022+", frame["date"] < "2022-01-01", frame["date"] >= "2022-01-01")]
            else:
                for b in sorted(frame["body"].unique()):
                    if scheme == "body":
                        te = frame["body"] == b
                        tr = frame["body"] != b
                    else:
                        te = (frame["body"] == b) & (frame["date"] >= "2022-01-01")
                        tr = (frame["body"] != b) & (frame["date"] < "2022-01-01")
                    folds.append((b, tr, te))
            for sname, feats_ in sets.items():
                for mname, mk in models.items():
                    vals = []
                    for fold, tr, te in folds:
                        m = mk()
                        m.fit(frame.loc[tr, feats_], frame.loc[tr, "y"])
                        p = m.predict_proba(frame.loc[te, feats_])[:, 1]
                        y = frame.loc[te, "y"].to_numpy()
                        k = max(1, int(round(0.3 * len(y))))
                        cap = y[np.argsort(-p)[:k]].sum() / y.sum() if y.sum() else np.nan
                        v = [roc_auc_score(y, p), average_precision_score(y, p),
                             brier_score_loss(y, p), cap]
                        vals.append(v)
                        per_fold.append({"base": label, "scheme": scheme, "set": sname,
                                         "model": mname, "fold": fold, "n_test": int(te.sum()),
                                         "prevalence": float(y.mean()), "auc": v[0], "ap": v[1],
                                         "brier": v[2], "capture30": v[3]})
                    rows.append({"base": label, "scheme": scheme, "set": sname, "model": mname,
                                 **dict(zip(["auc", "ap", "brier", "capture30"],
                                            np.mean(vals, axis=0)))})
        return rows, per_fold

    qc = (d["ph"].between(0, 14)) & (d["ec"] > 0) & (d["do"] >= 0) & (d["cf"] > 0) & d["lat"].notna()
    core5 = d[qc & (d["turb"] >= 0)].dropna(subset=probe5 + climate_cols + ["y", "date"]).copy()
    core4 = d[qc].dropna(subset=probe4 + climate_cols + ["y", "date"]).copy()
    print("core5:", len(core5), core5["body"].value_counts().to_dict())
    print("core4:", len(core4), core4["body"].value_counts().to_dict())

    rows, folds = [], []
    for frame, sets, label in [(core5, sets5, "core5_4corpos"), (core4, sets4, "probe4_5corpos")]:
        r, f = run(frame, sets, label)
        rows += r
        folds += f
    res = pd.DataFrame(rows)
    res.to_csv(BASE / "climate_ablation_macro.csv", index=False)
    pd.DataFrame(folds).to_csv(BASE / "climate_ablation_per_fold.csv", index=False)
    manifest = {
        "source": "NASA POWER daily point API, community RE",
        "parameters": PARAMS, "start": START, "end": END,
        "unique_coordinates": len(coords),
        "cache_files": len(paths),
        "cache_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        "climate_features": climate_cols,
        "lag_rule": "windows end the day before collection; collection day excluded",
        "core5_n": int(len(core5)), "core5_bodies": core5["body"].value_counts().to_dict(),
        "probe4_n": int(len(core4)), "probe4_bodies": core4["body"].value_counts().to_dict(),
        "target": "fecal coliforms > 10000 MPN/100 ml",
        "results": res.round(4).to_dict("records"),
    }
    (BASE / "climate_ablation_results.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False))
    print(res.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
