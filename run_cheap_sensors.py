#!/usr/bin/env python3
"""Compare cheap field-sensor subsets for fecal-coliform nowcasting.

Usage:
    python run_cheap_sensors.py --data-dir data/raw --out results_cheap_sensors.csv
"""
from pathlib import Path
import argparse
import tempfile
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from waterml.data import CORE, feature_matrix, read_data

SETS = {
    "temp+EC": ["temperature", "ec"],
    "EC+turbidity": ["ec", "turbidity"],
    "DO+turbidity": ["do", "turbidity"],
    "temp+pH+EC": ["temperature", "ph", "ec"],
    "temp+EC+turbidity": ["temperature", "ec", "turbidity"],
    "pH+DO+turbidity": ["ph", "do", "turbidity"],
    "EC+DO+turbidity": ["ec", "do", "turbidity"],
    "core4_no_turbidity": ["temperature", "ph", "do", "ec"],
    "core4_no_DO": ["temperature", "ph", "ec", "turbidity"],
    "core5": CORE,
}
MODELS = {
    "Logistic": lambda: make_pipeline(
        StandardScaler(), LogisticRegression(C=1.0, max_iter=1000)
    ),
    "RF": lambda: RandomForestClassifier(
        n_estimators=300, min_samples_leaf=5, n_jobs=2, random_state=42
    ),
    "HGB": lambda: HistGradientBoostingClassifier(
        max_iter=120, learning_rate=0.06, max_leaf_nodes=15, random_state=42
    ),
}

def capture_at_budget(y, p, fraction=0.30):
    k = max(1, int(round(fraction * len(y))))
    selected = np.argsort(-p)[:k]
    return float(y[selected].sum() / y.sum()) if y.sum() else np.nan

def folds(data, scheme):
    cutoff = pd.Timestamp("2022-01-01")
    if scheme == "temporal":
        yield "2022+", data.date < cutoff, data.date >= cutoff
        return
    for body in sorted(data.body.unique()):
        if scheme == "body":
            yield body, data.body != body, data.body == body
        elif scheme == "body_time":
            yield body, (data.body != body) & (data.date < cutoff), (data.body == body) & (data.date >= cutoff)
        else:
            raise ValueError(scheme)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--out", type=Path, default=Path("results_cheap_sensors.csv"))
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        data = read_data(args.data_dir, tmp)
    print(f"Eligible cases: {len(data)}, bodies: {data.body.nunique()}, stations: {data.station.nunique()}", flush=True)
    assert data.cf.notna().all(), "missing fecal coliforms must be excluded before labelling"
    y_all = (data.cf > 10000).astype(float).where(data.cf.notna()).astype(int).to_numpy()
    rows = []
    for scheme in ["body", "body_time", "temporal"]:
        scheme_folds = list(folds(data, scheme))
        for set_name, features in SETS.items():
            X = feature_matrix(data, features)
            for model_name, make_model in MODELS.items():
                fold_rows = []
                for fold, train_mask, test_mask in scheme_folds:
                    train = np.flatnonzero(train_mask.to_numpy())
                    test = np.flatnonzero(test_mask.to_numpy())
                    model = make_model()
                    model.fit(X[train], y_all[train])
                    p = model.predict_proba(X[test])[:, 1]
                    y = y_all[test]
                    fold_rows.append({
                        "scheme": scheme, "fold": fold, "sensor_set": set_name,
                        "features": "+".join(features), "model": model_name,
                        "n_train": len(train), "n_test": len(test),
                        "prevalence": y.mean(), "auc": roc_auc_score(y, p),
                        "ap": average_precision_score(y, p),
                        "brier": brier_score_loss(y, p),
                        "capture30": capture_at_budget(y, p),
                    })
                rows.extend(fold_rows)
                macro = pd.DataFrame(fold_rows)[["auc", "ap", "brier", "capture30"]].mean()
                print(
                    f"{scheme:9s} {set_name:20s} {model_name:8s} "
                    f"AUC {macro.auc:.3f} AP {macro.ap:.3f} Brier {macro.brier:.3f} "
                    f"capture30 {macro.capture30:.3f}", flush=True,
                )
    result = pd.DataFrame(rows)
    result.to_csv(args.out, index=False)
    print(f"Saved: {args.out.resolve()}", flush=True)

if __name__ == "__main__":
    main()
