#!/usr/bin/env python3
"""Boosting implementation sensitivity: HGB against XGBoost and LightGBM.

Question: do the transfer results depend on the boosting implementation,
holding folds, features, preprocessing and approximate capacity fixed?
Inputs: official table under contract, read through read_official(TABLE).
Universe: same eligibility as the canonical ablation. Outcome observed,
pH in [0, 14] and complete probe columns, for probe4 and core5.
Design: scenarios body_new and body_new_future with the ablation fold
rules. One water body is held out. The future scenario trains on other
bodies before 2022 and tests on the held body from 2022 onward. Folds
with fewer than 20 test rows or a single test class are skipped and
recorded in the metadata. Configurations probe, probe+dynamic and
probe+full_reduced come from pipeline.modeling.configs. A missing
configuration column is an error, never a silent drop.
Models: hgb identical to pipeline.modeling.model('hgb'), plus XGBoost
and LightGBM with matched iterations, learning rate, leaf budget and
L2 penalty. Median imputation inside each fold for all three.
Outputs: per-fold metrics, macro means, paired fold deltas against hgb
and metadata with versions and parameters, in boosting_sensitivity/.
This is a sensitivity analysis for the supplement. The primary model
of the paper remains HGB. Optional dependencies live in
requirements-sensitivity.txt and stay out of the core environment.
"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    import xgboost
    from xgboost import XGBClassifier
    import lightgbm
    from lightgbm import LGBMClassifier
except ImportError as exc:
    raise SystemExit(
        "Missing optional dependency for the boosting sensitivity stage: "
        f"{exc.name}. Install it in the project venv with: "
        "python -m pip install -r socioambiental/requirements-sensitivity.txt"
    ) from exc

from pipeline.paths import TABLE, output
from pipeline.contract import read_official, sha256
from pipeline.modeling import PROBES, configs, model, capture
import numpy as np
import pandas as pd
import sklearn
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss

CONFIGS = ["probe", "probe+dynamic", "probe+full_reduced"]
SCENARIOS = ["body_new", "body_new_future"]
PARAMS = {
    "hgb": dict(max_iter=100, learning_rate=.08, max_leaf_nodes=15,
                min_samples_leaf=20, l2_regularization=.1, max_bins=128,
                random_state=42),
    "xgboost": dict(n_estimators=100, learning_rate=.08, max_depth=4,
                    min_child_weight=20, reg_lambda=.1, max_bin=128,
                    tree_method="hist", random_state=42, n_jobs=1),
    "lightgbm": dict(n_estimators=100, learning_rate=.08, num_leaves=15,
                     min_child_samples=20, reg_lambda=.1, max_bins=128,
                     random_state=42, n_jobs=1, deterministic=True,
                     force_row_wise=True, verbose=-1),
}


def make_model(name):
    if name == "hgb":
        return model("hgb")
    clf = XGBClassifier(**PARAMS[name]) if name == "xgboost" else LGBMClassifier(**PARAMS[name])
    return Pipeline([("imp", SimpleImputer(strategy="median")), ("clf", clf)])


def folds(df):
    skipped = []
    for probe, basecols in PROBES.items():
        elig = df[df["y"].notna() & df["ph"].between(0, 14) & df[basecols].notna().all(axis=1)]
        cfgs = configs(probe)
        for cfg in CONFIGS:
            missing = [c for c in cfgs[cfg] if c not in df.columns]
            if missing:
                raise ValueError(f"Configuration {cfg} for {probe} misses columns: {missing}")
        for scenario in SCENARIOS:
            for body in sorted(elig.body.unique()):
                if scenario == "body_new":
                    tr = elig[elig.body != body]; te = elig[elig.body == body]
                else:
                    tr = elig[(elig.body != body) & (elig.date < "2022-01-01")]
                    te = elig[(elig.body == body) & (elig.date >= "2022-01-01")]
                if len(te) < 20 or te.y.nunique() < 2:
                    skipped.append(dict(probe=probe, scenario=scenario, held_body=body,
                                        n_test=int(len(te)), reason="fewer than 20 test rows or single test class"))
                    continue
                for cfg in CONFIGS:
                    yield probe, scenario, body, cfg, cfgs[cfg], tr, te
    return skipped


def run(df):
    rows = []
    gen = folds(df)
    while True:
        try:
            probe, scenario, body, cfg, cols, tr, te = next(gen)
        except StopIteration as stop:
            skipped = stop.value or []
            break
        y = te.y.astype(int).values
        for name in PARAMS:
            m = make_model(name)
            m.fit(tr[cols].astype(float), tr.y.astype(int))
            p = m.predict_proba(te[cols].astype(float))[:, 1]
            rows.append(dict(probe=probe, scenario=scenario, held_body=body, config=cfg,
                             model=name, n_train=len(tr), n_test=len(te),
                             prevalence=float(y.mean()), n_features=len(cols),
                             auc=roc_auc_score(y, p), ap=average_precision_score(y, p),
                             brier=brier_score_loss(y, p), capture30=capture(y, p)))
            print(probe, scenario, body, cfg, name, round(rows[-1]["auc"], 4), flush=True)
    return pd.DataFrame(rows), skipped


def macro(per):
    out = per.groupby(["probe", "scenario", "config", "model"], as_index=False).agg(
        folds=("held_body", "nunique"), n_test=("n_test", "sum"),
        auc_mean=("auc", "mean"), auc_sd=("auc", "std"),
        ap_mean=("ap", "mean"), ap_sd=("ap", "std"),
        brier_mean=("brier", "mean"), brier_sd=("brier", "std"),
        capture30_mean=("capture30", "mean"), capture30_sd=("capture30", "std"),
        n_features=("n_features", "first"))
    order = {name: i for i, name in enumerate(PARAMS)}
    out["model_order"] = out.model.map(order)
    out = out.sort_values(["probe", "scenario", "config", "model_order"]).drop(columns="model_order")
    return out.reset_index(drop=True)


def paired(per):
    rows = []
    keys = ["probe", "scenario", "held_body", "config"]
    wide = per.set_index(keys + ["model"])
    for name in ["xgboost", "lightgbm"]:
        for (probe, scenario, cfg), grp in per[per.model == name].groupby(["probe", "scenario", "config"]):
            deltas = []
            for _, r in grp.iterrows():
                base = wide.loc[(probe, scenario, r.held_body, cfg, "hgb")]
                deltas.append((r.auc - base.auc, r.capture30 - base.capture30))
            d = pd.DataFrame(deltas, columns=["auc", "capture30"])
            rows.append(dict(probe=probe, scenario=scenario, config=cfg,
                             contrast=f"{name} - hgb", folds=len(d),
                             auc_delta_mean=d.auc.mean(), auc_delta_sd=d.auc.std(),
                             capture30_delta_mean=d.capture30.mean(),
                             capture30_delta_sd=d.capture30.std()))
    return pd.DataFrame(rows)


def main():
    df = read_official(TABLE)
    OUT = output("boosting_sensitivity")
    per, skipped = run(df)
    mac = macro(per)
    pai = paired(per)
    per.to_csv(OUT / "boosting_sensitivity_per_fold.csv", index=False)
    mac.to_csv(OUT / "boosting_sensitivity_macro.csv", index=False)
    pai.to_csv(OUT / "boosting_sensitivity_paired_deltas.csv", index=False)
    meta = dict(
        purpose="Sensitivity of transfer results to the boosting implementation. Primary model remains HGB.",
        table_sha256=sha256(TABLE),
        eligible={p: int((df.y.notna() & df.ph.between(0, 14) & df[c].notna().all(axis=1)).sum())
                  for p, c in PROBES.items()},
        scenarios=SCENARIOS, configurations=CONFIGS,
        parameters=PARAMS,
        versions=dict(python=sys.version.split()[0], sklearn=sklearn.__version__,
                      xgboost=xgboost.__version__, lightgbm=lightgbm.__version__,
                      numpy=np.__version__, pandas=pd.__version__),
        skipped_folds=skipped,
    )
    (OUT / "boosting_sensitivity_meta.json").write_text(json.dumps(meta, indent=2, default=str))
    print(mac.to_string(index=False))
    print(pai.to_string(index=False))


if __name__ == "__main__":
    main()
