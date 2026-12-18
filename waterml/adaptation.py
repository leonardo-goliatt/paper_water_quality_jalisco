"""Retrospective few-label transfer learning with a fixed future target test set."""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import expit,logit
from sklearn.preprocessing import StandardScaler
from .data import CORE,feature_matrix
from .models import classifier,clipped,hp_grid
from .metrics import classify_metrics

def intercept_fit(p,y):
    """Regularized log-odds intercept; remains defined with one-class local labels."""
    l=logit(clipped(p))
    objective=lambda a:np.sum(np.logaddexp(0,l+a)-y*(l+a))+.5*a*a
    return float(minimize_scalar(objective,bounds=(-15,15),method="bounded").x)

def run_adaptation(d,cfg,out):
    X=feature_matrix(d,CORE);y=(d.cf.to_numpy()>cfg["primary_threshold"]).astype(int)
    cutoff=pd.Timestamp(cfg["cutoff"]); ids=np.arange(len(d))
    rows=[];preds=[];samples=[]
    for body in sorted(d.body.unique()):
        source=ids[(d.body!=body)&(d.date<cutoff)]
        local=ids[(d.body==body)&(d.date<cutoff)]
        test=ids[(d.body==body)&(d.date>=cutoff)]
        if not len(source) or not len(local) or not len(test): continue
        # Same untouched future test data for every k. Choose newest past rows;
        # stable station code breaks date ties without observing CF.
        order=d.iloc[local].sort_values(["date","station"],ascending=[False,True]).index.to_numpy()
        assert d.date.iloc[source].max()<d.date.iloc[test].min() and d.date.iloc[local].max()<d.date.iloc[test].min()
        for name in cfg["adapt_models"]:
            h=hp_grid(name,cfg,False)[0]
            sc=StandardScaler().fit(X[source])
            m=classifier(name,sc.transform(X[source]),y[source],h,cfg)
            psource=m.predict_proba(sc.transform(X[test]))[:,1]
            for k in cfg["adapt_k"]:
                if k>len(order): continue
                loc=order[:k]
                variants={"source_only":psource} if k==0 else {}
                if k:
                    s=StandardScaler().fit(X[loc])
                    ml=classifier(name,s.transform(X[loc]),y[loc],h,cfg)
                    variants["local_only"]=ml.predict_proba(s.transform(X[test]))[:,1]
                    ix=np.r_[source,loc]
                    # Local observations get fixed 25% total training weight, not tuned on test.
                    share=cfg["local_weight_share"]
                    weights=np.r_[np.ones(len(source)),np.full(k,len(source)*share/((1-share)*k))]
                    sp=StandardScaler().fit(X[ix])
                    mp=classifier(name,sp.transform(X[ix]),y[ix],h,cfg,weights)
                    variants["pooled_weighted"]=mp.predict_proba(sp.transform(X[test]))[:,1]
                    pp=m.predict_proba(sc.transform(X[loc]))[:,1]
                    a=intercept_fit(pp,y[loc])
                    variants["local_intercept"]=expit(logit(clipped(psource))+a)
                    if name==cfg["adapt_models"][0]:
                        samples.extend(dict(body=body,k=k,case_id=d.case_id.iloc[i],date=d.date.iloc[i],
                                            station=d.station.iloc[i],observed=y[i]) for i in loc)
                for method,p in variants.items():
                    meta=dict(body=body,model=name,method=method,k=k,n_source=len(source),
                              n_local_pos=int(y[loc].sum()),n_local_available=len(local),n_test=len(test),
                              cutoff=cfg["cutoff"])
                    rows.append(dict(**meta,**classify_metrics(y[test],p)))
                    a=d.iloc[test][["case_id","body","station","date","campaign","cf"]].copy()
                    for key,val in meta.items(): a[key]=val
                    a["y"]=y[test];a["p"]=p;preds.append(a)
            print(f"adaptation {body}/{name}: local available {len(local)}, test {len(test)}",flush=True)
    res=pd.DataFrame(rows);res.to_csv(Path(out)/"adaptation_metrics.csv",index=False)
    pd.DataFrame(samples).to_csv(Path(out)/"adaptation_sample_membership.csv",index=False)
    if preds: pd.concat(preds,ignore_index=True).to_csv(Path(out)/"adaptation_predictions.csv.gz",index=False,compression="gzip")
    return res
