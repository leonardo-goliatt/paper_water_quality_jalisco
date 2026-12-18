#!/usr/bin/env python3
"""Independent checks of saved outputs: no fitting, no metric-selection."""
import argparse
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd

def validate(out):
    out=Path(out);checks={}
    def check(name,condition):
        ok=bool(condition);checks[name]=ok
        if not ok: raise AssertionError(name)
    cfg=json.loads((out/"config_used.json").read_text())
    m=pd.read_csv(out/"split_membership.csv.gz",parse_dates=["date"])
    p=pd.read_csv(out/"predictions.csv.gz",parse_dates=["date"])
    keys=["feature_set","class_cut","scheme","fold"]
    # read keys from pandas to avoid implicit conversion of fold IDs
    summaries=pd.read_csv(out/"split_summary.csv")
    check("all_split_keys_documented",len(m.groupby(keys))==len(summaries))
    for k,g in m.groupby(keys):
        label="/".join(map(str,k))
        fit=g[g.partition=="fit"];cal=g[g.partition=="calibration"];test=g[g.partition=="test"]
        a,b,c=set(fit.case_id),set(cal.case_id),set(test.case_id)
        check("nonoverlap/"+label,not(a&b or a&c or b&c) and len(a)==len(fit) and len(b)==len(cal) and len(c)==len(test))
        if k[2] in ["station","campaign"]:  # month grouping reconstructed from dates
            f="station" if k[2]=="station" else "_month"
            if f=="_month":
                train_groups=set(pd.concat([fit,cal]).date.dt.to_period("M"))
                test_groups=set(test.date.dt.to_period("M"))
            else:
                train_groups=set(pd.concat([fit,cal])[f]);test_groups=set(test[f])
            check("blocked/"+label,not(train_groups&test_groups))
        if k[2] in ["body","body_time"]:
            check("body_blocked/"+label,not(set(pd.concat([fit,cal]).body)&set(test.body)))
        if k[2] in ["temporal","body_time"]:
            check("future_test/"+label,pd.concat([fit,cal]).date.max()<test.date.min())
            check("fit_before_calibration/"+label,fit.date.max()<cal.date.min())
        # Each evaluated model has exactly the distinct documented test keys.
        pp=p[(p.feature_set==k[0])&(p.class_cut==k[1])&(p.scheme==k[2])&(p.fold==k[3])]
        check("predictions_exist/"+label,not pp.empty)
        for model,mg in pp.groupby("model"):
            check("test_membership/"+label+"/"+model,set(mg.case_id)==c and len(mg)==len(c))
    for col in ["p_raw","p_cal"]:
        check("valid_probabilities/"+col,p[col].between(0,1).all() & p[col].notna().all())
    check("targets_match_threshold",(p.y==(p.cf>p.class_cut)).all())
    check("log_target_matches",np.allclose(p.true_log,np.log10(p.cf)))
    check("intervals_ordered",(p.interval_lo<=p.interval_hi).all())
    native=p[p.model=="GMR"]
    check("native_gmr_intervals_ordered",(native.native_lo<=native.native_hi).all())
    for file,key in [("budget_metrics.csv",["scheme","fold","model","fraction"]),
                     ("adapted_budget_metrics.csv",["body","model","method","k","fraction"])]:
        if not (out/file).exists():continue
        df=pd.read_csv(out/file)
        check("same_budget/"+file,(df.groupby(key).n_analyzed.nunique()==1).all())
        check("recall_bounded_by_oracle/"+file,((df.recall<=df.oracle_recall+1e-10)|df.recall.isna()).all())
        check("counts_conserve/"+file,((df.events_found+df.events_missed==df.positive_events)&(df.events_found<=df.n_analyzed)).all())
        check("exact_nominal_budget/"+file,(df.n_analyzed==np.round(df.n_candidates*df.fraction)).all())
    a=pd.read_csv(out/"adaptation_predictions.csv.gz",parse_dates=["date"])
    l=pd.read_csv(out/"adaptation_sample_membership.csv",parse_dates=["date"])
    cutoff=pd.Timestamp(cfg["cutoff"])
    check("all_adaptation_labels_pre_cutoff",(l.date<cutoff).all())
    check("all_adaptation_test_post_cutoff",(a.date>=cutoff).all())
    check("adaptation_probabilities_valid",a.p.between(0,1).all())
    for b,g in a.groupby("body"):
        cases=set(g.case_id)
        for q,h in g.groupby(["model","method","k"]):
            check("fixed_adaptation_test/"+b+"/"+"/".join(map(str,q)),set(h.case_id)==cases and len(h)==len(cases))
    # Verify numerical experiment sources match the repo being delivered.
    meta=json.loads((out/"run_metadata.json").read_text())
    root=Path(__file__).resolve().parent
    for rel,sha in meta["source_sha256"].items():
        check("source_sha256/"+rel,hashlib.sha256((root/rel).read_bytes()).hexdigest()==sha)
    for fig in sorted((out/"figures").glob("*.png")):
        check("vector_pair/"+fig.stem,(fig.with_suffix(".pdf")).stat().st_size>0)
    summary={"passed":sum(checks.values()),"failed":len(checks)-sum(checks.values()),
             "status":"PASS","checks":checks,
             "scope":"Data and pipeline invariants only; not independent statistical or field validation."}
    (out/"validation_checks.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(f"{summary['passed']} checks passed; {summary['failed']} failures.")
    return summary
if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results",type=Path,default=Path("results"))
    a=ap.parse_args();validate(a.results)
