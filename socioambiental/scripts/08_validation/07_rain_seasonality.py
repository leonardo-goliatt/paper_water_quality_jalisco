#!/usr/bin/env python3
"""Rain signal versus seasonality: climatology, anomalies, nested windows.

Strengthens script 09 against the critique that antecedent rain may partly
capture the seasonal cycle. All predictive comparisons are leave-one-body-out
(LOBO) with macro AUC across held bodies and campaign (body x date) block
bootstrap intervals, conditional on the five available bodies.

Models (logistic unless a raw score):
  month_climatology   training-body exceedance rate by calendar month (score)
  rain_climatology    training-body mean API30 rain by calendar month (score)
  month_only          sin/cos of month
  rain_raw            API30 antecedent rain (score, no fitting)
  rain_logistic       log1p API30
  rain_plus_month     log1p API30 + sin/cos month
  anomaly             API30 minus training month climatology (score)
  anomaly_plus_month  standardized anomaly + sin/cos month
  rain_quintile_month within-training quintile dummies of API30 + sin/cos
  rain_spline_month   piecewise-linear log1p API30 (train quartile knots)
                      + sin/cos month

Nested window selection: outer LOBO; inside the four training bodies, inner
LOBO selects the antecedent window (1, 3, 7, 14, 30, 90 days, decay-weighted
API rebuilt from the NASA POWER cache when present, accumulated sums from the
analytic table otherwise) by inner macro AUC of the raw rain score. The held
body is never used for selection. Fixed 30-day, fixed 90-day and oracle
(best on held body, upper bound only) are reported for contrast.

Station influence: per-station rain-only AUC and the change in held-body AUC
when each station of the held body is dropped.

Descriptive adjusted model: logistic with body and month fixed effects plus
within-body rain quintile dummies; odds ratios with campaign bootstrap.
This is associational, not causal.

Upstream contributing-area rain is NOT computed: rain is the NASA POWER
0.5-degree grid value at the station coordinate, with no HydroBASINS
delineation or flow routing. Declared as a limitation in the meta file.

Outcome recomputed from cf; missing cf excluded; pH outside [0, 14]
excluded, matching the rain response stage (n = 3,903). Inputs: official table from integration and the NASA POWER cache. Outputs: seasonality model, paired difference, nested window, station influence and adjusted odds ratio tables, figure in PNG and PDF, and meta JSON, all inside the run directory.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
from pipeline.contract import read_official, read_oof
import argparse, json
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BODIES = ["verde", "zula_lerma", "zapotlan", "cajititlan", "santiago"]
LABELS = {"verde": "Río Verde", "zula_lerma": "Río Zula-Lerma",
          "zapotlan": "Zapotlán", "cajititlan": "Cajititlán",
          "santiago": "Río Santiago"}
WINDOWS = [1, 3, 7, 14, 30, 90]
RNG = np.random.default_rng(42)
B = 500


def load(table):
    d = read_official(table)
    d["y"] = (d["cf"] > 10000).astype(float).where(d["cf"].notna())
    d = d[d["y"].notna() & d["ph"].between(0, 14)].copy()
    d["date"] = pd.to_datetime(d["date"])
    d["month"] = d["date"].dt.month
    d["campaign"] = d["body"] + "|" + d["date"].astype(str)
    d["month_sin"] = np.sin(2 * np.pi * d["month"] / 12)
    d["month_cos"] = np.cos(2 * np.pi * d["month"] / 12)
    return d.reset_index(drop=True)


def api_from_cache(d, cache):
    """Decay-weighted API windows from NASA POWER daily cache (as script 09)."""
    if not cache or not Path(cache).exists():
        return d, False
    series = {}
    for p in Path(cache).glob("power_*.json"):
        parts = p.stem.split("_")
        lat, lon = float(parts[1]), float(parts[2])
        doc = json.loads(p.read_text())
        par = doc["properties"]["parameter"]["PRECTOTCORR"]
        s = pd.Series(par)
        s.index = pd.to_datetime(s.index, format="%Y%m%d")
        series[(round(lat, 6), round(lon, 6))] = s.replace(-999.0, np.nan).sort_index()
    if not series:
        return d, False
    for w in WINDOWS:
        weights = 0.9 ** np.arange(w)
        vals = np.full(len(d), np.nan)
        for (lat, lon), idx in d.groupby([d["lat"].round(6), d["lon"].round(6)]).groups.items():
            s = series.get((lat, lon))
            if s is None:
                continue
            arr, sdates = s.to_numpy(), s.index
            pos = sdates.searchsorted(d.loc[idx, "date"])
            for j, p in zip(idx, pos):
                seg = arr[max(0, p - w):p][::-1]
                if len(seg) == w and np.isfinite(seg).mean() >= 0.8:
                    vals[j] = np.nansum(seg * weights)
        d[f"precip_api{w}d"] = vals
    return d, True


def fit_logit(Xtr, ytr, Xte):
    mu, sd = np.nanmean(Xtr, 0), np.nanstd(Xtr, 0)
    sd[sd == 0] = 1.0
    Ztr = np.nan_to_num((Xtr - mu) / sd)
    Zte = np.nan_to_num((Xte - mu) / sd)
    m = LogisticRegression(C=1.0, max_iter=1000).fit(Ztr, ytr)
    return m.predict_proba(Zte)[:, 1]


def design(d, name, tr):
    """Feature matrix for fitted models; tr = training frame (for knots)."""
    rain = np.log1p(d["precip_api30"].to_numpy(float))
    ms, mc = d["month_sin"].to_numpy(), d["month_cos"].to_numpy()
    if name == "month_only":
        return np.c_[ms, mc]
    if name == "rain_logistic":
        return rain.reshape(-1, 1)
    if name == "rain_plus_month":
        return np.c_[rain, ms, mc]
    if name == "anomaly_plus_month":
        return np.c_[d["anom_std"].to_numpy(float), ms, mc]
    if name == "rain_quintile_month":
        qs = np.nanquantile(np.log1p(tr["precip_api30"]), [0.2, 0.4, 0.6, 0.8])
        q = np.digitize(rain, qs)
        dum = np.zeros((len(d), 4))
        for k in range(1, 5):
            dum[:, k - 1] = (q == k)
        return np.c_[dum, ms, mc]
    if name == "rain_spline_month":
        knots = np.nanquantile(np.log1p(tr["precip_api30"]), [0.25, 0.5, 0.75])
        hinge = [rain] + [np.maximum(rain - k, 0) for k in knots]
        return np.c_[np.column_stack(hinge), ms, mc]
    raise ValueError(name)


FITTED = ["month_only", "rain_logistic", "rain_plus_month",
          "anomaly_plus_month", "rain_quintile_month", "rain_spline_month"]
SCORES = ["month_climatology", "rain_climatology", "rain_raw", "anomaly"]


def lobo_predictions(d):
    """Out-of-fold scores for every model, climatology from training bodies."""
    preds = {m: np.full(len(d), np.nan) for m in FITTED + SCORES}
    for held in BODIES:
        tr = d[d.body != held]
        te = d[d.body == held]
        ti, ei = tr.index.to_numpy(), te.index.to_numpy()
        # climatologies estimated on training bodies only
        y_by_month = tr.groupby("month")["y"].mean()
        rain_by_month = tr.groupby("month")["precip_api30"].mean()
        rain_sd_month = tr.groupby("month")["precip_api30"].std()
        for frame, idx in [(tr, ti), (te, ei)]:
            frame_anom = frame["precip_api30"] - frame["month"].map(rain_by_month)
            d.loc[idx, "anom"] = frame_anom.to_numpy()
            d.loc[idx, "anom_std"] = (frame_anom / frame["month"].map(rain_sd_month)).to_numpy()
        tr, te = d.loc[ti], d.loc[ei]
        preds["month_climatology"][ei] = te["month"].map(y_by_month).to_numpy()
        preds["rain_climatology"][ei] = te["month"].map(rain_by_month).to_numpy()
        preds["rain_raw"][ei] = te["precip_api30"].to_numpy()
        preds["anomaly"][ei] = te["anom"].to_numpy()
        for name in FITTED:
            preds[name][ei] = fit_logit(design(tr, name, tr), tr["y"].to_numpy(),
                                        design(te, name, tr))
    return preds


def macro_auc(d, score, idx=None):
    vals = []
    for b in BODIES:
        g = d[d.body == b]
        s = score[g.index.to_numpy()]
        m = np.isfinite(s)
        if len(np.unique(g["y"].to_numpy()[m])) == 2:
            vals.append(roc_auc_score(g["y"].to_numpy()[m], s[m]))
    return float(np.mean(vals)), vals


def bootstrap(d, preds):
    """Campaign block bootstrap of macro AUC and paired differences."""
    camps = {b: [g.index.to_numpy() for _, g in d[d.body == b].groupby("campaign")]
             for b in BODIES}
    y = d["y"].to_numpy()
    names = list(preds)
    boot = {m: [] for m in names}
    for _ in range(B):
        for b in BODIES:
            pick = RNG.integers(0, len(camps[b]), size=len(camps[b]))
            ii = np.concatenate([camps[b][i] for i in pick])
            for m in names:
                s = preds[m][ii]
                ok = np.isfinite(s)
                boot[m].append(roc_auc_score(y[ii][ok], s[ok])
                               if len(np.unique(y[ii][ok])) == 2 else np.nan)
    # boot[m] holds B x 5 per-body AUCs in fold order; reshape to macro
    macro = {m: np.nanmean(np.array(boot[m]).reshape(B, len(BODIES)), axis=1)
             for m in names}
    return macro


def nested_windows(d, kind):
    """Outer LOBO, inner LOBO window selection on training bodies only."""
    cols = {w: (f"precip_api{w}d" if kind == "api" else f"precip_sum_{w}d")
            for w in WINDOWS}
    rows, chosen_score = [], np.full(len(d), np.nan)
    fixed = {w: np.full(len(d), np.nan) for w in (30, 90)}
    oracle = np.full(len(d), np.nan)
    for held in BODIES:
        train_bodies = [b for b in BODIES if b != held]
        inner = {}
        for w, col in cols.items():
            aucs = []
            for inner_held in train_bodies:
                g = d[(d.body == inner_held) & d[col].notna()]
                aucs.append(roc_auc_score(g["y"], g[col]))
            inner[w] = float(np.mean(aucs))
        best = max(inner, key=inner.get)
        te = d[d.body == held]
        ei = te.index.to_numpy()
        chosen_score[ei] = te[cols[best]].to_numpy()
        for w in (30, 90):
            fixed[w][ei] = te[cols[w]].to_numpy()
        held_aucs = {w: roc_auc_score(te[te[cols[w]].notna()]["y"],
                                      te[te[cols[w]].notna()][cols[w]])
                     for w in WINDOWS}
        oracle_w = max(held_aucs, key=held_aucs.get)
        oracle[ei] = te[cols[oracle_w]].to_numpy()
        rows.append(dict(held_body=held, selected_window=best,
                         inner_macro_auc=inner[best],
                         inner_auc_by_window=json.dumps({str(k): round(v, 4)
                                                         for k, v in inner.items()}),
                         held_auc_selected=held_aucs[best],
                         held_auc_30=held_aucs[30], held_auc_90=held_aucs[90],
                         oracle_window=oracle_w, held_auc_oracle=held_aucs[oracle_w]))
    return pd.DataFrame(rows), chosen_score, fixed, oracle


def station_influence(d):
    rows = []
    for (b, st), g in d.groupby(["body", "station"]):
        gg = g[g["precip_api30"].notna()]
        auc = (roc_auc_score(gg["y"], gg["precip_api30"])
               if len(gg) >= 20 and gg["y"].nunique() == 2 else np.nan)
        body_g = d[(d.body == b) & d["precip_api30"].notna()]
        full = roc_auc_score(body_g["y"], body_g["precip_api30"])
        rest = body_g[body_g.station != st]
        dropped = (roc_auc_score(rest["y"], rest["precip_api30"])
                   if rest["y"].nunique() == 2 else np.nan)
        rows.append(dict(body=b, station=st, n=len(g), prevalence=float(g["y"].mean()),
                         rain_auc_station=auc, body_auc_full=full,
                         body_auc_without_station=dropped,
                         delta_drop=dropped - full))
    return pd.DataFrame(rows)


def adjusted_quintile_or(d):
    """Body + month fixed effects, within-body rain quintiles (descriptive)."""
    dd = d.copy()
    dd["q"] = np.nan
    for b, g in dd.groupby("body"):
        dd.loc[g.index, "q"] = pd.qcut(g["precip_sum_30d"].rank(method="first"),
                                       5, labels=[1, 2, 3, 4, 5]).astype(float)
    def design_adj(frame):
        parts = [np.ones((len(frame), 1))]
        for b in BODIES[1:]:
            parts.append((frame.body == b).to_numpy(float).reshape(-1, 1))
        for mo in range(2, 13):
            parts.append((frame.month == mo).to_numpy(float).reshape(-1, 1))
        for q in range(2, 6):
            parts.append((frame.q == q).to_numpy(float).reshape(-1, 1))
        return np.hstack(parts)
    X, y = design_adj(dd), dd["y"].to_numpy()
    def coefs(Xx, yy):
        m = LogisticRegression(C=1000.0, max_iter=2000).fit(Xx, yy)
        return m.coef_[0]
    base = coefs(X, y)
    q_coefs = base[-4:]
    camps = [g.index.to_numpy() for _, g in dd.groupby("campaign")]
    # campaign indices are positions in dd (reset index upstream)
    pos = {idx: i for i, idx in enumerate(dd.index)}
    camp_pos = [np.array([pos[i] for i in c]) for c in camps]
    boots = []
    for _ in range(300):
        pick = RNG.integers(0, len(camp_pos), size=len(camp_pos))
        ii = np.concatenate([camp_pos[i] for i in pick])
        try:
            boots.append(coefs(X[ii], y[ii])[-4:])
        except Exception:
            pass
    boots = np.array(boots)
    rows = [dict(quintile=1, odds_ratio=1.0, lo=1.0, hi=1.0)]
    for k, q in enumerate(range(2, 6)):
        rows.append(dict(quintile=q, odds_ratio=float(np.exp(q_coefs[k])),
                         lo=float(np.exp(np.percentile(boots[:, k], 2.5))),
                         hi=float(np.exp(np.percentile(boots[:, k], 97.5)))))
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", default=str(TABLE))
    ap.add_argument("--cache", default=str(ROOT / "nasa_power_cache"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--B", type=int, default=500, help="campaign bootstrap repetitions")
    args = ap.parse_args()
    global B; B = args.B
    out = Path(args.out) if args.out else output("rain_seasonality"); out.mkdir(parents=True, exist_ok=True)
    d = load(args.table)
    d, have_api = api_from_cache(d, args.cache)
    kind = "api" if have_api else "sum"
    print("rows", len(d), "window kind", kind,
          d.groupby("body").size().to_dict())

    preds = lobo_predictions(d)
    macro_boot = bootstrap(d, preds)
    rows = []
    for name, score in preds.items():
        macro, per = macro_auc(d, score)
        lo, hi = np.nanpercentile(macro_boot[name], [2.5, 97.5])
        rows.append(dict(model=name, macro_auc=macro, lo=float(lo), hi=float(hi),
                         **{f"auc_{b}": per[i] for i, b in enumerate(BODIES)}))
        print(name, round(macro, 3), round(float(lo), 3), round(float(hi), 3),
              [round(v, 3) for v in per])
    models = pd.DataFrame(rows)
    # paired differences against rain_raw and month_climatology
    diffs = []
    for ref in ["rain_raw", "month_climatology"]:
        for name in preds:
            if name == ref:
                continue
            delta = macro_boot[name] - macro_boot[ref]
            diffs.append(dict(model=name, reference=ref,
                              delta_macro_auc=float(np.nanmean(delta)),
                              lo=float(np.nanpercentile(delta, 2.5)),
                              hi=float(np.nanpercentile(delta, 97.5))))
    models.to_csv(out / "seasonality_models_lobo.csv", index=False)
    pd.DataFrame(diffs).to_csv(out / "seasonality_paired_differences.csv", index=False)

    nest, chosen, fixed, oracle = nested_windows(d, kind)
    nest.to_csv(out / "nested_window_selection.csv", index=False)
    print(nest.to_string())
    for label, score in [("nested_selected", chosen), ("fixed_30", fixed[30]),
                         ("fixed_90", fixed[90]), ("oracle", oracle)]:
        macro, per = macro_auc(d, score)
        print(label, round(macro, 3), [round(v, 3) for v in per])

    stations = station_influence(d)
    stations.to_csv(out / "station_influence.csv", index=False)
    valid = stations.dropna(subset=["rain_auc_station"])
    print("stations with AUC", len(valid), "median", round(valid.rain_auc_station.median(), 3),
          "share>0.5", round(float((valid.rain_auc_station > 0.5).mean()), 3),
          "max |delta drop|", round(float(stations.delta_drop.abs().max()), 3))

    ors = adjusted_quintile_or(d)
    ors.to_csv(out / "adjusted_quintile_odds_ratios.csv", index=False)
    print(ors.to_string())

    # Figure: model comparison with intervals
    order = ["month_climatology", "rain_climatology", "month_only", "rain_raw",
             "anomaly", "rain_logistic", "rain_plus_month",
             "anomaly_plus_month", "rain_quintile_month", "rain_spline_month"]
    labels = {"month_climatology": "Month climatology (exceedance)",
              "rain_climatology": "Rain climatology by month",
              "month_only": "Month only (sin/cos)",
              "rain_raw": "Antecedent rain API30 (raw)",
              "anomaly": "Rain anomaly vs month climatology",
              "rain_logistic": "Rain log1p (logistic)",
              "rain_plus_month": "Rain + month",
              "anomaly_plus_month": "Anomaly + month",
              "rain_quintile_month": "Rain quintiles + month",
              "rain_spline_month": "Rain spline + month"}
    mm = models.set_index("model").loc[order]
    fig, ax = plt.subplots(figsize=(8.5, 5.4))
    ypos = np.arange(len(order))[::-1]
    colors = ["#b2182b" if m in ("month_climatology", "rain_climatology", "month_only")
              else "#2166ac" for m in order]
    ax.errorbar(mm.macro_auc, ypos,
                xerr=[mm.macro_auc - mm.lo, mm.hi - mm.macro_auc],
                fmt="o", capsize=3, color="#333333", ecolor="#999999")
    for x, yv, c in zip(mm.macro_auc, ypos, colors):
        ax.plot(x, yv, "o", color=c, ms=7)
        ax.annotate(f"{x:.3f}", (x, yv + 0.28), ha="center", fontsize=8.5)
    ax.axvline(0.5, color="#999999", lw=1, ls="--")
    ax.set_yticks(ypos); ax.set_yticklabels([labels[m] for m in order], fontsize=9)
    ax.set_xlabel("Leave-one-body-out macro AUC (campaign bootstrap 95% CI)")
    ax.set_title("Antecedent rain signal beyond seasonality")
    ax.grid(axis="x", alpha=.3)
    fig.tight_layout()
    fig.savefig(out / "rain_seasonality_models.png", dpi=300)
    fig.savefig(out / "rain_seasonality_models.pdf")

    meta = dict(rows=int(len(d)), bootstrap_B=B, window_kind=kind,
                note=("LOBO macro AUC; climatologies and knots from training "
                      "bodies only; nested window selection inside training "
                      "bodies; intervals conditional on the five bodies."),
                limitation_upstream=("Rain is the NASA POWER 0.5-degree grid "
                                     "value at the station coordinate. No "
                                     "HydroBASINS contributing-area delineation "
                                     "or flow routing; upstream accumulated "
                                     "rain remains untested."))
    (out / "rain_seasonality_meta.json").write_text(json.dumps(meta, indent=2))
    print("done", out)


if __name__ == "__main__":
    main()
