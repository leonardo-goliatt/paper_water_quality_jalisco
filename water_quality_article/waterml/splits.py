"""Outer splits and disjoint fitting/calibration splits."""
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, train_test_split, TimeSeriesSplit

def outer_splits(d,cfg,schemes=None):
    ids=np.arange(len(d))
    seed=cfg["seed"]; cutoff=pd.Timestamp(cfg["cutoff"])
    schemes=schemes or cfg["schemes"]
    if "random" in schemes:
        a,b=train_test_split(ids,test_size=.2,random_state=seed)
        yield "random","random",a,b
    for name,group in [("station","station"),("campaign","campaign")]:
        if name in schemes:
            n=min(cfg["outer_folds"],d[group].nunique())
            if n>=2:
                for i,(a,b) in enumerate(GroupKFold(n).split(ids,groups=d[group])):
                    yield name,str(i+1),a,b
    if "temporal" in schemes:
        yield "temporal",cfg["cutoff"],ids[d.date<cutoff],ids[d.date>=cutoff]
    for name in ["body","body_time"]:
        if name not in schemes: continue
        for b in sorted(d.body.unique()):
            a=d.body!=b; t=d.body==b
            if name=="body_time": a &= d.date<cutoff; t &= d.date>=cutoff
            if a.sum() and t.sum():
                yield name,b,ids[a],ids[t]

def assert_outer(d,scheme,tr,te):
    if not len(tr) or not len(te) or set(tr)&set(te): raise ValueError(f"Invalid {scheme} split")
    if scheme in ("station","campaign"):
        if set(d.iloc[tr][scheme])&set(d.iloc[te][scheme]): raise AssertionError("group overlap")
    if scheme in ("body","body_time"):
        if set(d.body.iloc[tr])&set(d.body.iloc[te]): raise AssertionError("body overlap")
    if scheme in ("temporal","body_time") and d.date.iloc[tr].max()>=d.date.iloc[te].min():
        raise AssertionError("time overlap")

def calibration_split(d,tr,scheme,cfg):
    """Independent holdout for calibration; fit+tune excludes every calibration row."""
    dt=d.iloc[tr]
    if scheme in ("temporal","body_time"):
        months=sorted(dt.campaign.unique()); n=max(1,int(np.ceil(len(months)*cfg["cal_fraction"])))
        cal=dt.campaign.isin(months[-n:]).to_numpy()
        fit,cal=tr[~cal],tr[cal]
    else:
        field="campaign" if scheme=="campaign" else "station"
        g=dt[field]
        if g.nunique()<2: raise ValueError("Too few groups for calibration")
        a,b=next(GroupShuffleSplit(n_splits=1,test_size=cfg["cal_fraction"],
                                   random_state=cfg["seed"]).split(tr,groups=g))
        fit,cal=tr[a],tr[b]
    if not len(fit) or not len(cal) or set(fit)&set(cal): raise ValueError("Invalid calibration split")
    return fit,cal

def inner_splits(d,fit,scheme,nfold):
    dt=d.iloc[fit]
    if scheme in ("temporal","body_time"):
        months=np.array(sorted(dt.campaign.unique()))
        n=min(nfold,len(months)-1)
        if n<2: return
        for a,b in TimeSeriesSplit(n_splits=n).split(months):
            yield fit[dt.campaign.isin(months[a]).to_numpy()],fit[dt.campaign.isin(months[b]).to_numpy()]
    else:
        field="campaign" if scheme=="campaign" else "station"
        n=min(nfold,dt[field].nunique())
        if n<2: return
        for a,b in GroupKFold(n_splits=n).split(fit,groups=dt[field]):
            yield fit[a],fit[b]
