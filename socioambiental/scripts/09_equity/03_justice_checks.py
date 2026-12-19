#!/usr/bin/env python3
"""Checks on the efficiency-equity frontier of 04 (reads its OOF predictions).

Input : final/oof_predictions_selected_configs.csv (columns: body, station, y, p,
        vulnerability_5km, population_5km, probe, scenario, config, model).
        Official output in out07 (commit c6cf960) predates the single-source
        V correction; in the corrected table vulnerability_5km is
        V = 1 - locality-area IMN for all 50 coordinates and eligibility
        carries pH domain QC from 04 (core5 n=3,169). Terciles here and in the new frontier are defined on distinct body-coordinate sites.
Tests :
  A. corr(V, y) and corr(V, p) at row and station level (is V informative about risk?)
  B. global terciles defined on distinct body-coordinate sites (not rows)
  C. placebo: permute coordinate-level V within body; compare the 'high tercile capture'
     gain both on recomputed groups (mechanical) and fixed real groups (policy specificity).
  D. max-min coverage allocation: smallest budget share per tercile that guarantees
     a minimum selection rate, as an alternative to a weighted score.
  --flip tests V = 1 - IMN (or the opposite) without touching the other scripts.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
from pipeline.contract import read_official, read_oof
import argparse, math
import numpy as np, pandas as pd
from scipy.stats import spearmanr

def alloc(g, alpha, v, frac=.3):
    pr = g.groupby("body")["p"].rank(pct=True)
    vr = g.assign(_v=v).groupby("body")["_v"].rank(pct=True)
    score = alpha * pr + (1 - alpha) * vr
    sel = np.zeros(len(g), bool); pos_all = np.arange(len(g))
    for body, idx in g.groupby("body").indices.items():
        k = max(1, int(math.ceil(frac * len(idx))))
        sel[idx[np.argsort(-score.iloc[idx].values, kind="stable")[:k]]] = True
    return sel

def tercile_capture(g, sel, terc):
    out = {}
    for t in ["low", "middle", "high"]:
        m = terc == t
        ev = g.y[m].sum(); out[t] = g.y[m & sel].sum() / ev if ev else np.nan
    return out, g.y[sel].sum() / g.y.sum()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--oof", default=str(OOF))
    ap.add_argument("--probe", default="core5"); ap.add_argument("--scenario", default="body_new")
    ap.add_argument("--config", default="probe+dynamic"); ap.add_argument("--model", default="hgb")
    ap.add_argument("--alpha", type=float, default=.75); ap.add_argument("--perm", type=int, default=500)
    ap.add_argument("--flip", action="store_true", help="use -V (tests the opposite IMN orientation)")
    ap.add_argument("--out", default=str(RUN/"out07")); a = ap.parse_args()
    from pathlib import Path; Path(a.out).mkdir(exist_ok=True, parents=True)
    d = read_oof(a.oof,TABLE)
    VCOL = "vulnerability_5km" if "vulnerability_5km" in d.columns else "vulnerability_imn_5km"
    g = d[(d.probe == a.probe) & (d.scenario == a.scenario) & (d.config == a.config) & (d.model == a.model)].dropna(subset=[VCOL]).reset_index(drop=True)
    canonical=read_official(TABLE).set_index('row_id')
    coord=canonical.loc[g.row_id,['lat','lon']].round(6)
    g["site"]=[f"{lat:.6f}|{lon:.6f}" for lat,lon in coord.to_numpy()]
    sign = -1.0 if a.flip else 1.0
    g["V"] = sign * g[VCOL]
    rng = np.random.default_rng(3)
    lines = []
    # A
    st = g.groupby(["body", "site"]).agg(V=("V", "first"), y=("y", "mean"), p=("p", "mean"), n=("y", "size")).reset_index()
    lines.append(f"A. row-level spearman(V,y)={spearmanr(g.V, g.y)[0]:.3f}  spearman(V,p)={spearmanr(g.V, g.p)[0]:.3f}")
    lines.append(f"   station-level spearman(V,prev)={spearmanr(st.V, st.y)[0]:.3f}  spearman(V,mean p)={spearmanr(st.V, st.p)[0]:.3f}  (n distinct body-coordinate sites={len(st)})")
    for b, s in st.groupby("body"):
        if len(s) > 4: lines.append(f"   within {b}: spearman(V,prev)={spearmanr(s.V, s.y)[0]:.3f} (n={len(s)})")
    # B terciles on stations
    st["terc_global"] = pd.qcut(st.V.rank(method="first"), 3, labels=["low", "middle", "high"])
    g = g.merge(st[["body", "site", "terc_global"]], on=["body", "site"], how="left")
    comp = pd.crosstab(g.body, g.terc_global)
    lines.append("B. rows per body x station-level global tercile (mix of bodies drives tercile selection rates):\n" + comp.to_string())
    # C placebo: permute V across stations within body, RECOMPUTE the terciles from the permuted V
    # (selection and evaluation groups must come from the same variable, as in the real analysis)
    def high_gain(vcol, terc):
        base_sel = alloc(g, 1.0, g[vcol]); w_sel = alloc(g, a.alpha, g[vcol])
        c1, o1 = tercile_capture(g, base_sel, terc); c2, o2 = tercile_capture(g, w_sel, terc)
        return c2["high"] - c1["high"], o2 - o1
    real_gain, real_cost = high_gain("V", g.terc_global)
    gains, costs, fixed_gains = [], [], []
    for _ in range(a.perm):
        pm = st.groupby("body")["V"].transform(lambda x: rng.permutation(x.values))
        vp = dict(zip(zip(st.body, st.site), pm)); g["Vp"] = [vp[k] for k in zip(g.body, g.site)]
        stp = st.assign(Vp=pm.values)
        stp["tp"] = pd.qcut(stp.Vp.rank(method="first"), 3, labels=["low", "middle", "high"])
        tp = pd.Series([dict(zip(zip(stp.body, stp.site), stp.tp))[k] for k in zip(g.body, g.site)], index=g.index)
        gn, ct = high_gain("Vp", tp); gains.append(gn); costs.append(ct)
        fixed_gains.append(high_gain("Vp",g.terc_global)[0])
    gains, costs = np.array(gains), np.array(costs)
    lines.append(f"C. alpha={a.alpha}: real gain in high tercile = {real_gain:+.3f}, overall cost = {real_cost:+.3f}")
    lines.append(f"   placebo (V permuted across stations within body, terciles recomputed): mean gain {gains.mean():+.3f}, 95% [{np.percentile(gains,2.5):+.3f}, {np.percentile(gains,97.5):+.3f}]; mean cost {costs.mean():+.3f}  p(placebo>=real)={(gains>=real_gain).mean():.3f}")
    fixed=np.asarray(fixed_gains)
    lines.append(f"   fixed-reference placebo (actual high tercile unchanged): mean gain {fixed.mean():+.3f}, 95% [{np.percentile(fixed,2.5):+.3f}, {np.percentile(fixed,97.5):+.3f}]; p(placebo>=real)={(fixed>=real_gain).mean():.3f}")
    # D coverage-constrained
    rows = []
    for floor in [0.0, .1, .2, .3]:
        sc = g.groupby("body").p.rank(pct=True).to_numpy()
        sel = np.zeros(len(g), bool)
        for body, idx in g.groupby("body").indices.items():
            k = max(1, int(math.ceil(.3 * len(idx)))); chosen = []
            for t in ["low", "middle", "high"]:
                ti = idx[(g.terc_global.iloc[idx] == t).to_numpy()]
                kk = int(math.floor(floor * len(ti))); chosen += list(ti[np.argsort(-sc[ti], kind="stable")[:kk]])
            cs = set(chosen); rest = np.array([i for i in idx if i not in cs])
            chosen += list(rest[np.argsort(-sc[rest], kind="stable")[:max(0, k - len(chosen))]]); sel[chosen] = True
        c, o = tercile_capture(g, sel, g.terc_global)
        rows.append(dict(min_share_per_tercile=floor, overall=o, **{f"cap_{k}": v for k, v in c.items()}))
    lines.append("D. coverage-constrained allocation (risk ranking inside each tercile):\n" + pd.DataFrame(rows).round(3).to_string(index=False))
    import json
    meta=dict(probe=a.probe,scenario=a.scenario,config=a.config,model=a.model,alpha=a.alpha,permutations=a.perm,seed=3,
              real_gain=float(real_gain),real_cost=float(real_cost),mechanical_placebo_mean=float(gains.mean()),
              fixed_placebo_mean=float(fixed.mean()),fixed_placebo_ge_real=float((fixed>=real_gain).mean()),
              mechanical_placebo_ge_real=float((gains>=real_gain).mean()),n_sites=len(st),n_rows=len(g))
    (Path(a.out) / "justice_checks.json").write_text(json.dumps(meta,indent=2))
    txt = "\n".join(lines); print(txt); (Path(a.out) / "justice_checks.txt").write_text(txt)

if __name__ == "__main__":
    main()
