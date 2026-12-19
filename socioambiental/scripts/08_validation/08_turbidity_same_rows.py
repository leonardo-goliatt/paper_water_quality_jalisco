#!/usr/bin/env python3
"""Turbidity value on exactly the same rows: probe4 vs core5, paired.

Question: how much does the turbidity sensor buy, and how much can
antecedent hydroclimate information compensate for its absence in a
low-cost monitoring network?

Design: the 3,169 core5-eligible rows (outcome observed, pH in [0, 14],
all five probe variables observed; four bodies, Rio Verde excluded
because turbidity is entirely absent there). Probe4 and core5 models are
trained and tested on identical rows in leave-one-body-out folds, so the
only difference within a configuration is the turbidity column.

Configurations (context added to the probe):
  probe_only        no context (logistic and HGB)
  hydro_reduced     month + NASA POWER reduced + ERA5 reduced (canonical modeling
                    layers; 13 context variables)
  dynamic           canonical probe+dynamic context (month, NASA, ERA5,
                    MODIS; 18 context variables), the configuration
                    behind the external "probe + hydroclimate" row
  full_reduced      canonical probe+full_reduced context (month, NASA,
                    ERA5, landscape, social, pressure, infrastructure
                    and terrain; 57 context variables)
  full_expanded     block importance blocks (expanded 26-variable hydroclimate
                    plus MODIS QA, WorldCover, social, pressure,
                    infrastructure/terrain, calendar; 72 context
                    variables). This is the context of the earlier
                    same-rows contrast (+0.006 macro AUC), included so
                    the two full-context numbers can be reconciled:
                    they differ by context definition, not by rows or
                    metric (macro AUC, mean of per-body AUCs, both).

Metrics: macro AUC and normalised capture at a 30% within-body budget,
(capture - 0.30) / (ceiling - 0.30) with ceiling = min(1, 0.30*n/events)
per body, macro-averaged (canonical capture definition). Paired differences
(core5 minus probe4, compensation contrasts, difference-in-differences)
get campaign (body x date) block-bootstrap 95% intervals with trained
models fixed, conditional on the four available bodies.

Usage:
  python socioambiental/run_all.py --only turbidity_same_rows
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
from pipeline.contract import read_official, read_oof
from pipeline.modeling import LAYERS, PROBES, model as make_probe_model
import argparse, importlib.util, json, math, warnings
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
FRAC = 0.30

def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

B08 = _load_module("b08", Path(__file__).resolve().parent / "03_block_importance.py")
L = LAYERS
CONTEXTS = {
    "probe_only": [],
    "hydro_reduced": L["month"] + L["nasa"] + L["era5"],
    "dynamic": L["month"] + L["nasa"] + L["era5"] + L["modis"],
    "full_reduced": (L["month"] + L["nasa"] + L["era5"] + L["landscape"]
                     + L["social"] + L["pressure"] + L["infra_terrain"]),
    "full_expanded": [c for k, v in B08.BLOCKS.items() if k != "probe" for c in v],
}
CONFIGS = [("logistic", "probe_only"), ("hgb", "probe_only"),
           ("hgb", "hydro_reduced"), ("hgb", "dynamic"),
           ("hgb", "full_reduced"),
           ("hgb", "full_expanded")]

def load(table):
    df = read_official(table)
    cf = pd.to_numeric(df["cf"], errors="coerce")
    df["y"] = (cf > 10000).astype(float).where(cf.notna())
    ph = pd.to_numeric(df["ph"], errors="coerce")
    df.loc[ph.notna() & ~ph.between(0, 14), "ph"] = np.nan
    if "vulnerability_5km" not in df:
        src = "soc_locality_area_buffer5km_imn_popweighted"
        df["vulnerability_5km"] = 1 - pd.to_numeric(
            df[src] if src in df else df["vulnerability_imn_5km"], errors="coerce")
    core5 = PROBES["core5"]
    elig = df[df["y"].notna() & df["ph"].between(0, 14)
              & df[core5].notna().all(axis=1)].copy()
    return elig.reset_index(drop=True)

def capture_norm(y, p):
    k = max(1, int(math.ceil(FRAC * len(y)))); ev = y.sum()
    if ev == 0: return np.nan
    cap = y[np.argsort(-p, kind="stable")[:k]].sum() / ev
    ceiling = min(ev, k) / ev
    return float((cap - FRAC) / (ceiling - FRAC)) if ceiling - FRAC > 1e-9 else np.nan

def macro_metric(y, p, body, fn):
    vals = [fn(y[body == b], p[body == b]) for b in np.unique(body)]
    vals = [v for v in vals if np.isfinite(v)]
    return float(np.mean(vals)) if vals else np.nan

def run(elig, B=1000, seed=42):
    scores = {}   # (model, context, probe) -> oof frame aligned to elig order
    per_body = []
    for mname, ctx_name in CONFIGS:
        ctx = [c for c in CONTEXTS[ctx_name] if c in elig.columns]
        for probe in ["probe4", "core5"]:
            cols = PROBES[probe] + ctx
            oof = pd.DataFrame({"body": elig.body.values, "date": elig.date.values,
                                "y": elig.y.astype(int).values, "p": np.nan})
            for body in sorted(elig.body.unique()):
                tr = elig[elig.body != body]; te = elig[elig.body == body]
                mod = make_probe_model(mname)
                mod.fit(tr[cols].astype(float), tr.y.astype(int))
                oof.loc[te.index, "p"] = mod.predict_proba(te[cols].astype(float))[:, 1]
                yb, pb = te.y.astype(int).values, oof.loc[te.index, "p"].values
                per_body.append(dict(model=mname, context=ctx_name, probe=probe,
                                     body=body, n_test=len(te),
                                     auc=B08.auc(yb, pb),
                                     capture_norm=capture_norm(yb, pb)))
            scores[(mname, ctx_name, probe)] = oof
            print(mname, ctx_name, probe, "macro AUC",
                  round(macro_metric(oof.y.values, oof.p.values, oof.body.values, B08.auc), 4),
                  flush=True)
    y = elig.y.astype(int).values; body = elig.body.values
    campaigns = elig.groupby(["body", "date"]).indices
    keys = list(campaigns)
    rng = np.random.default_rng(seed)
    boot = [np.concatenate([campaigns[keys[i]] for i in
             rng.choice(len(keys), size=len(keys), replace=True)]) for _ in range(B)]
    # metric vectors per score column, point + bootstrap
    def metric_vec(oof):
        p = oof.p.values
        auc_pt = macro_metric(y, p, body, B08.auc)
        cap_pt = macro_metric(y, p, body, capture_norm)
        auc_bs = np.array([macro_metric(y[i], p[i], body[i], B08.auc) for i in boot])
        cap_bs = np.array([macro_metric(y[i], p[i], body[i], capture_norm) for i in boot])
        return auc_pt, cap_pt, auc_bs, cap_bs
    vec = {k: metric_vec(v) for k, v in scores.items()}
    q = lambda v: (float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5)))
    rows = []
    for (mname, ctx_name) in CONFIGS:
        a4, c4, a4b, c4b = vec[(mname, ctx_name, "probe4")]
        a5, c5, a5b, c5b = vec[(mname, ctx_name, "core5")]
        dlo, dhi = q(a5b - a4b); clo, chi = q(c5b - c4b)
        rows.append(dict(model=mname, context=ctx_name,
                         n_context_vars=len([c for c in CONTEXTS[ctx_name] if c in elig.columns]),
                         probe4_macro_auc=a4, core5_macro_auc=a5,
                         delta_auc=a5 - a4, delta_auc_lo=dlo, delta_auc_hi=dhi,
                         probe4_capture_norm=c4, core5_capture_norm=c5,
                         delta_capture_norm=c5 - c4,
                         delta_capture_lo=clo, delta_capture_hi=chi))
    # compensation contrasts (HGB): can context replace the sensor?
    def contrast(name, hi_key, lo_key):
        ah, ch, ahb, chb = vec[hi_key]; al, cl, alb, clb = vec[lo_key]
        dlo, dhi = q(ahb - alb); clo, chi = q(chb - clb)
        return dict(contrast=name, hi="_".join(hi_key), lo="_".join(lo_key),
                    delta_auc=ah - al, delta_auc_lo=dlo, delta_auc_hi=dhi,
                    delta_capture_norm=ch - cl,
                    delta_capture_lo=clo, delta_capture_hi=chi)
    comp = [
        contrast("probe4+hydro vs core5 probe-only (hydroclimate replaces turbidity?)",
                 ("hgb", "hydro_reduced", "probe4"), ("hgb", "probe_only", "core5")),
        contrast("probe4+dynamic vs core5 probe-only",
                 ("hgb", "dynamic", "probe4"), ("hgb", "probe_only", "core5")),
        contrast("probe4+full_reduced vs core5+hydro",
                 ("hgb", "full_reduced", "probe4"), ("hgb", "hydro_reduced", "core5")),
        contrast("hydro gain within probe4 (hydro - probe only)",
                 ("hgb", "hydro_reduced", "probe4"), ("hgb", "probe_only", "probe4")),
        contrast("full_reduced gain within probe4 (full - probe only)",
                 ("hgb", "full_reduced", "probe4"), ("hgb", "probe_only", "probe4")),
    ]
    # difference-in-differences: turbidity gain shrinkage as context grows
    for ctx_name in ["hydro_reduced", "dynamic", "full_reduced", "full_expanded"]:
        _, _, a4b, c4b = vec[("hgb", ctx_name, "probe4")]
        _, _, a5b, c5b = vec[("hgb", ctx_name, "core5")]
        _, _, b4b, d4b = vec[("hgb", "probe_only", "probe4")]
        _, _, b5b, d5b = vec[("hgb", "probe_only", "core5")]
        did_auc = (a5b - a4b) - (b5b - b4b); did_cap = (c5b - c4b) - (d5b - d4b)
        dlo, dhi = q(did_auc); clo, chi = q(did_cap)
        comp.append(dict(
            contrast=f"turbidity gain change probe-only -> {ctx_name} (DiD)",
            hi=f"hgb_{ctx_name}_core5-probe4", lo="hgb_probe_only_core5-probe4",
            delta_auc=float(np.nanmean(did_auc)), delta_auc_lo=dlo, delta_auc_hi=dhi,
            delta_capture_norm=float(np.nanmean(did_cap)),
            delta_capture_lo=clo, delta_capture_hi=chi))
    return pd.DataFrame(rows), pd.DataFrame(comp), pd.DataFrame(per_body)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", default=str(TABLE))
    ap.add_argument("--out", default=None)
    ap.add_argument("--B", type=int, default=1000)
    args = ap.parse_args()
    elig = load(args.table)
    print("rows", len(elig), "bodies", elig.groupby("body").size().to_dict(), flush=True)
    assert len(elig) == 3169, len(elig)
    tab, comp, per_body = run(elig, B=args.B)
    out = Path(args.out) if args.out else output("turbidity_same_rows"); out.mkdir(parents=True, exist_ok=True)
    tab.to_csv(out / "turbidity_same_rows.csv", index=False)
    comp.to_csv(out / "turbidity_compensation_contrasts.csv", index=False)
    per_body.to_csv(out / "turbidity_per_body.csv", index=False)
    meta = dict(n=int(len(elig)), bodies=sorted(elig.body.unique().tolist()),
                bootstrap_B=args.B, scenario="body_new",
                note=("Same 3,169 core5-eligible rows for probe4 and core5; "
                      "macro AUC and normalised capture (30% within-body "
                      "budget); campaign block bootstrap, models fixed, "
                      "conditional on the four bodies. full_reduced = "
                      "script 04 context; full_expanded = block importance blocks."))
    (out / "turbidity_same_rows_meta.json").write_text(json.dumps(meta, indent=2))
    pd.set_option("display.width", 200)
    print(tab.round(3).to_string(index=False))
    print(comp.round(3).to_string(index=False))
    print("done", out)

if __name__ == "__main__":
    main()
