#!/usr/bin/env python3
"""Baselines, capture ceiling and campaign-block bootstrap for the Jalisco ablation.

Lives in socioambiental/, next to final/04_final_socioenvironmental_ablation.py
(or pass --script04). Reads final/analytic_table_all_layers.csv (written by
04) and re-uses its PROBES,
configs() and model() so folds, eligibility and hyperparameters are identical.

What it adds over 04
  1. y is rebuilt from cf as a guard: rows with missing cf stay missing and
     leave eligibility. Script 04 already does this and already applies pH
     domain QC in [0,14] (one stored pH of 848 excluded; probe4 3,647,
     core5 3,169) with LogisticRegression(C=1). Optional --qc additionally
     applies the filter of 01 (ph in [0,14], ec>0, do>=0, cf>0); the audit
     rerun in audit/results uses --qc. Official outputs in out06 (commit
     c6cf960) predate the pH QC and single-source V correction and are
     preserved; audit rerun values are reported alongside in audit/README.
  2. Baselines: random, antecedent rain, turbidity only, ph+do+turb logistic,
     station historical rate (known-station scenario only), probe, probe+dynamic,
     probe+full_reduced (ph+do+turb logistic imputes turbidity where absent,
     notably Rio Verde in probe4; read that baseline with that caveat),
     context_only_full.
  3. Capture ceiling: min(1, frac*n/events) per fold; capture is also reported
     normalised as (capture - frac) / (ceiling - frac).
  4. Block bootstrap (resample campaigns = held-out body x date) for every
     metric and for paired differences between methods.

Usage
  python 06_baselines_block_bootstrap.py --table final/analytic_table_all_layers.csv --out out06 --B 500
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
from pipeline.contract import read_official, read_oof
from pipeline.modeling import capture as expected_capture
from pipeline import modeling as canonical_modeling
import argparse, importlib.util, math, sys, warnings
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score, average_precision_score

warnings.filterwarnings("ignore")
FRAC = 0.30


def load04(path):
    spec = importlib.util.spec_from_file_location("m04", path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def capture(y, s, frac=FRAC):
    k = max(1, int(math.ceil(frac * len(y))))
    ev = y.sum()
    return expected_capture(y,s,frac)


def ceiling(y, frac=FRAC):
    k = max(1, int(math.ceil(frac * len(y)))); ev = y.sum()
    return float(min(ev, k) / ev) if ev else np.nan


def metrics(y, s):
    if y.min() == y.max():
        return dict(auc=np.nan, ap=np.nan, capture30=np.nan, ceiling30=np.nan, capture_norm=np.nan)
    cap, ce = capture(y, s), ceiling(y)
    norm = (cap - FRAC) / (ce - FRAC) if ce - FRAC > 1e-9 else np.nan
    return dict(auc=roc_auc_score(y, s), ap=average_precision_score(y, s), capture30=cap, ceiling30=ce, capture_norm=norm)


def signed_score(tr, te, col):
    """Univariate baseline; direction learned on the training fold only."""
    a = tr[[col, "y"]].dropna()
    sign = 1.0 if spearmanr(a[col], a["y"])[0] >= 0 else -1.0
    v = te[col].astype(float)
    return (sign * v.fillna(a[col].median())).to_numpy()


def build_folds(df, cols, scenario):
    elig = df[df.y.notna() & df[cols].notna().all(axis=1)]
    for body in sorted(elig.body.unique()):
        if scenario == "body_new":
            tr, te = elig[elig.body != body], elig[elig.body == body]
        elif scenario == "body_new_future":
            tr = elig[(elig.body != body) & (elig.date < "2022-01-01")]
            te = elig[(elig.body == body) & (elig.date >= "2022-01-01")]
        elif scenario == "station_known_future":  # same stations seen before 2022
            tr = elig[(elig.body == body) & (elig.date < "2022-01-01")]
            te = elig[(elig.body == body) & (elig.date >= "2022-01-01")]
            te = te[te.station.isin(tr.station.unique())]
        if len(te) < 20 or te.y.nunique() < 2 or tr.y.nunique() < 2:
            continue
        yield body, tr, te


def main():
    ap_ = argparse.ArgumentParser()
    ap_.add_argument("--table", default=str(TABLE))
    ap_.add_argument("--script04", default=None)
    ap_.add_argument("--out", default=str(RUN/"out06"))
    ap_.add_argument("--B", type=int, default=500)
    ap_.add_argument("--qc", action="store_true")
    ap_.add_argument("--seed", type=int, default=7)
    a = ap_.parse_args()
    out = Path(a.out); out.mkdir(exist_ok=True, parents=True)
    m04 = load04(a.script04) if a.script04 else canonical_modeling
    rng = np.random.default_rng(a.seed)

    df = read_official(a.table)
    df["y"] = np.where(df["cf"].notna(), (df["cf"] > 10000).astype(float), np.nan)
    if a.qc:
        ok = df.ph.between(0, 14) & (df.ec > 0) & (df.do >= 0) & (df.cf > 0)
        df = df[ok].copy()
    df = df.reset_index(drop=True)
    print("rows", len(df), "y missing", int(df.y.isna().sum()))

    scores, rows = {}, []   # scores[(probe,scenario,method)] = list of (body, idx_test, y, s)
    for probe, base in m04.PROBES.items():
        cfgs = m04.configs(probe)
        for scenario in ["body_new", "body_new_future", "station_known_future"]:
            for body, tr, te in build_folds(df, base, scenario):
                y = te.y.astype(int).to_numpy()
                meths = {}
                meths["random"] = rng.random(len(te))
                meths["rain_api30"] = signed_score(tr, te, "precip_api30")
                meths["rain_7d"] = signed_score(tr, te, "precip_sum_7d")
                if "turb_log1p" in base:
                    meths["turbidity_only"] = signed_score(tr, te, "turb_log1p")
                if scenario == "station_known_future":
                    rate = tr.groupby("station").y.mean()
                    meths["station_hist_rate"] = te.station.map(rate).fillna(tr.y.mean()).to_numpy()
                for cfg in ["month_only","hydroclimate_only","probe", "probe+dynamic", "probe+dynamic+landscape", "probe+full_reduced", "context_only_full"]:
                    cols = cfgs[cfg]
                    for mname in ["logistic", "hgb"]:
                        mdl = m04.model(mname)
                        mdl.fit(tr[cols].astype(float), tr.y.astype(int))
                        meths[f"{cfg}|{mname}"] = mdl.predict_proba(te[cols].astype(float))[:, 1]
                if all(c in df.columns for c in ["ph", "do", "turb_log1p"]):
                    cols = ["ph", "do", "turb_log1p"]
                    mdl = m04.model("logistic"); mdl.fit(tr[cols].astype(float), tr.y.astype(int))
                    meths["ph_do_turb_logit"] = mdl.predict_proba(te[cols].astype(float))[:, 1]
                for meth, s in meths.items():
                    r = dict(probe=probe, scenario=scenario, held_body=body, method=meth, n_test=len(te), prevalence=y.mean(), **metrics(y, s))
                    rows.append(r)
                    scores.setdefault((probe, scenario, meth), []).append((body, te.index.to_numpy(), y, np.asarray(s, float), te.date.to_numpy()))
    per = pd.DataFrame(rows); per.to_csv(out / "baselines_per_fold.csv", index=False)

    # ---- block bootstrap (blocks = campaign = held-out body x date) ----
    def fold_blocks(dates):
        u, inv = np.unique(dates, return_inverse=True)
        return [np.where(inv == i)[0] for i in range(len(u))]

    # shared block draws across methods => paired differences are valid
    keys_by_cell = {}
    for (probe, scenario, meth) in scores:
        keys_by_cell.setdefault((probe, scenario), []).append(meth)
    macro, deltas = [], []
    pairs = [("probe+full_reduced|hgb", "context_only_full|hgb"), ("probe+full_reduced|logistic", "context_only_full|logistic"), ("probe|hgb", "random"), ("probe|logistic", "rain_api30"), ("probe+dynamic|hgb", "probe|hgb"),
             ("probe+dynamic|hgb", "context_only_full|hgb"), ("probe+dynamic|logistic", "probe|logistic"),
             ("probe+dynamic|hgb", "rain_api30"), ("probe+dynamic|hgb", "turbidity_only"),
             ("probe+dynamic|hgb", "ph_do_turb_logit"), ("probe+dynamic|hgb", "station_hist_rate")]
    for (probe, scenario), meths in keys_by_cell.items():
        ref = scores[(probe, scenario, meths[0])]
        # blocks must be identical across methods (same rows, same order)
        fb = [fold_blocks(t[4]) for t in ref]
        draws = []
        for _ in range(a.B):
            draws.append([rng.integers(0, len(b), len(b)) for b in fb])
        res = {}
        for meth in meths:
            tuples = scores[(probe, scenario, meth)]
            arr = {k: [] for k in ["auc", "ap", "capture30", "capture_norm"]}
            for dr in draws:
                vals = {k: [] for k in arr}
                for (body, idx, y, s, d), blocks, pick in zip(tuples, fb, dr):
                    sel = np.concatenate([blocks[i] for i in pick]); mt = metrics(y[sel], s[sel])
                    for k in vals: vals[k].append(mt[k])
                for k in arr: arr[k].append(np.nanmean(vals[k]))
            res[meth] = {k: np.array(v) for k, v in arr.items()}
            pt = per[(per.probe == probe) & (per.scenario == scenario) & (per.method == meth)]
            row = dict(probe=probe, scenario=scenario, method=meth, folds=len(pt))
            for k in ["auc", "ap", "capture30", "capture_norm"]:
                row[k] = pt[k].mean(); row[k + "_lo"], row[k + "_hi"] = np.nanpercentile(res[meth][k], [2.5, 97.5])
            row["ceiling30"] = pt["ceiling30"].mean()
            macro.append(row)
        for A, Bm in pairs:
            if A in res and Bm in res:
                for k in ["auc", "capture_norm"]:
                    dlt = res[A][k] - res[Bm][k]
                    deltas.append(dict(probe=probe, scenario=scenario, A=A, B=Bm, metric=k, delta=float(np.nanmean(dlt)),
                                       lo=float(np.nanpercentile(dlt, 2.5)), hi=float(np.nanpercentile(dlt, 97.5)),
                                       p_A_le_B=float((dlt <= 0).mean())))
    pd.DataFrame(macro).to_csv(out / "baselines_macro_ci.csv", index=False)
    pd.DataFrame(deltas).to_csv(out / "paired_delta_ci.csv", index=False)
    print(pd.DataFrame(macro).round(3).to_string(index=False))
    print(pd.DataFrame(deltas).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
