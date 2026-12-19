#!/usr/bin/env python3
"""Descriptive rain–exceedance association by body and antecedent window scan.

Exceedance (fecal coliforms > 10,000 MPN/100 mL) by within-body quintile of
30-day accumulated antecedent rain, rain-only AUC per body, and AUC for
antecedent windows of 1, 3, 7, 14, 30 and 90 days (accumulated sum and
decay-weighted API with 0.9 daily decay, rebuilt from the NASA POWER cache
when available). Confidence intervals from a campaign (body x date) block
bootstrap. Outcome recomputed from cf; missing cf excluded. pH outside
[0, 14] excluded, matching the defensible eligible set.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
from pipeline.contract import read_official, read_oof
import argparse, json
from pathlib import Path
import numpy as np, pandas as pd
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
    d["campaign"] = d["body"] + "|" + d["date"].astype(str)
    return d.reset_index(drop=True)

def api_from_cache(d, cache):
    """Decay-weighted API for each window from NASA POWER daily cache."""
    if not cache or not Path(cache).exists():
        return d
    series = {}
    for p in Path(cache).glob("power_*.json"):
        parts = p.stem.split("_")
        lat, lon = float(parts[1]), float(parts[2])
        doc = json.loads(p.read_text())
        par = doc["properties"]["parameter"]["PRECTOTCORR"]
        s = pd.Series(par)
        s.index = pd.to_datetime(s.index, format="%Y%m%d")
        series[(round(lat, 6), round(lon, 6))] = s.replace(-999.0, np.nan).sort_index()
    dates = pd.to_datetime(d["date"])
    for w in WINDOWS:
        weights = 0.9 ** np.arange(w)
        vals = np.full(len(d), np.nan)
        for (lat, lon), idx in d.groupby([d["lat"].round(6), d["lon"].round(6)]).groups.items():
            s = series.get((lat, lon))
            if s is None:
                continue
            arr = s.to_numpy(); sdates = s.index
            pos = sdates.searchsorted(dates.loc[idx])
            for j, p in zip(idx, pos):
                seg = arr[max(0, p - w):p][::-1]
                if len(seg) == w and np.isfinite(seg).mean() >= 0.8:
                    vals[j] = np.nansum(seg * weights)
        if w==30 and "precip_api30" in d:
            vals=np.where(np.isfinite(vals),vals,d["precip_api30"].to_numpy())
        d[f"precip_api{w}d"] = vals
    return d

def boot_ci(d, stat, bodies=None):
    """Campaign block bootstrap within each body."""
    camps = {b: d[d.body == b]["campaign"].unique() for b in (bodies or BODIES)}
    by_camp = {c: g for c, g in d.groupby("campaign")}
    out = []
    for _ in range(B):
        parts = []
        for b, cs in camps.items():
            pick = RNG.choice(cs, size=len(cs), replace=True)
            parts.extend(by_camp[c] for c in pick)
        bd = pd.concat(parts, ignore_index=True)
        try:
            out.append(stat(bd))
        except Exception:
            pass
    out = np.array([o for o in out if np.isfinite(o)])
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", default=str(TABLE))
    ap.add_argument("--cache", default=str(ROOT / "nasa_power_cache"))
    ap.add_argument("--B",type=int,default=500)
    ap.add_argument("--out", default=str(RUN / "rain_dose_response"))
    args = ap.parse_args()
    global B
    B=args.B
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    d = load(args.table)
    # API windows: precip_api30 exists; rebuild others if cache present
    if Path(args.cache).exists():
        d = api_from_cache(d, args.cache)
    d = d.rename(columns={"precip_api30": "precip_api30d"}) if "precip_api30d" not in d else d
    print("rows", len(d), d.groupby("body").size().to_dict())

    # Quintiles within body, 30-day accumulated rain
    d["q"] = np.nan
    for b, g in d.groupby("body"):
        d.loc[g.index, "q"] = pd.qcut(g["precip_sum_30d"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(float)
    rows = []
    for b in BODIES:
        g = d[d.body == b]
        for q in range(1, 6):
            gg = g[g.q == q]
            agg = gg.groupby("campaign")["y"].agg(["sum", "count"])
            idx = RNG.integers(0, len(agg), size=(B, len(agg)))
            rates = agg["sum"].to_numpy()[idx].sum(1) / agg["count"].to_numpy()[idx].sum(1)
            lo, hi = float(np.percentile(rates, 2.5)), float(np.percentile(rates, 97.5))
            rows.append(dict(body=b, body_label=LABELS[b], quintile=q, n=len(gg),
                             rain30_median=float(gg["precip_sum_30d"].median()),
                             exceedance=float(gg["y"].mean()), lo=lo, hi=hi))
    quint = pd.DataFrame(rows)
    quint.to_csv(out / "rain_quintiles_by_body.csv", index=False)
    print(quint.to_string())

    # Rain-only AUC per body and macro, per window
    wrows = []
    for kind in ["sum", "api"]:
        for w in WINDOWS:
            col = f"precip_sum_{w}d" if kind == "sum" else f"precip_api{w}d"
            if col not in d or d[col].notna().sum() < 100:
                continue
            per = {}
            for b in BODIES:
                g = d[(d.body == b) & d[col].notna()]
                per[b] = roc_auc_score(g["y"], g[col]) if g["y"].nunique() == 2 else np.nan
            macro = float(np.nanmean(list(per.values())))
            def stat(bd, col=col):
                vals = []
                for b in BODIES:
                    g = bd[(bd.body == b) & bd[col].notna()]
                    if g["y"].nunique() == 2:
                        vals.append(roc_auc_score(g["y"], g[col]))
                return float(np.mean(vals))
            camps = {b: [g.index.to_numpy() for _, g in d[d.body == b].groupby("campaign")] for b in BODIES}
            yv, xv, bv = d["y"].to_numpy(), d[col].to_numpy(), d["body"].to_numpy()
            vals = []
            for _ in range(B):
                aucs = []
                for b in BODIES:
                    pick = RNG.integers(0, len(camps[b]), size=len(camps[b]))
                    ii = np.concatenate([camps[b][i] for i in pick])
                    m = np.isfinite(xv[ii])
                    if len(np.unique(yv[ii][m])) == 2:
                        aucs.append(roc_auc_score(yv[ii][m], xv[ii][m]))
                vals.append(float(np.mean(aucs)))
            lo, hi = float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))
            wrows.append(dict(kind=kind, window_days=w, macro_auc=macro, lo=lo, hi=hi,
                              **{f"auc_{b}": per[b] for b in BODIES}))
            print(kind, w, round(macro, 3), round(lo, 3), round(hi, 3),
                  {b: round(per[b], 3) for b in BODIES})
    win = pd.DataFrame(wrows)
    win.to_csv(out / "rain_windows_auc.csv", index=False)

    # Figure dose-response
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    colors = {"verde": "#1b7837", "zula_lerma": "#762a83", "zapotlan": "#2166ac",
              "cajititlan": "#4393c3", "santiago": "#b2182b"}
    for b in BODIES:
        g = quint[quint.body == b]
        ax.errorbar(g.quintile, 100 * g.exceedance,
                    yerr=[100 * (g.exceedance - g.lo), 100 * (g.hi - g.exceedance)],
                    marker="o", capsize=3, lw=2, color=colors[b], label=LABELS[b])
        ax.annotate(f"{100*g.exceedance.iloc[0]:.0f}%→{100*g.exceedance.iloc[-1]:.0f}%",
                    (5.08, 100 * g.exceedance.iloc[-1]), color=colors[b], fontsize=9, va="center")
    ax.set_xticks(range(1, 6)); ax.set_xticklabels(["Q1\ndriest", "Q2", "Q3", "Q4", "Q5\nwettest"])
    ax.set_xlabel("Within-body quintile of 30-day accumulated antecedent rain (NASA POWER)")
    ax.set_ylabel("Fecal coliform exceedance > 10,000 MPN/100 mL (%)")
    ax.set_title("Rain dose-response differs by water body")
    ax.set_ylim(0, 105); ax.set_xlim(0.8, 5.7); ax.grid(alpha=.3)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    fig.tight_layout()
    fig.savefig(out / "rain_dose_response_by_body.png", dpi=300)
    fig.savefig(out / "rain_dose_response_by_body.pdf")
    meta = dict(rows=int(len(d)), bootstrap_B=B,
                note="Campaign (body x date) block bootstrap; quintile thresholds fixed from full sample.")
    (out / "rain_dose_response_meta.json").write_text(json.dumps(meta, indent=2))
    print("done", out)

if __name__ == "__main__":
    main()
