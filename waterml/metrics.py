"""Metrics in probability and log10 concentration units."""
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import (roc_auc_score,average_precision_score,brier_score_loss,
                             log_loss,confusion_matrix,r2_score,mean_absolute_error,
                             root_mean_squared_error)
from .models import clipped

def safe_auc(y,p):
    return roc_auc_score(y,p) if len(np.unique(y))==2 else np.nan

def reliability(y,p,bins=10):
    idx=np.minimum(np.floor(np.clip(p,0,1)*bins).astype(int),bins-1)
    out=[]
    for i in range(bins):
        mask=idx==i
        if mask.any(): out.append(dict(bin=i,n=int(mask.sum()),mean_p=p[mask].mean(),
                                       observed=y[mask].mean()))
    return out

def classify_metrics(y,p,cut=.5):
    y=np.asarray(y,int);p=np.asarray(p,float)
    pr=p>=cut
    tn,fp,fn,tp=confusion_matrix(y,pr,labels=[0,1]).ravel()
    div=lambda a,b:a/b if b else np.nan
    rel=reliability(y,p)
    return dict(n=len(y),positives=int(y.sum()),prevalence=y.mean(),
        auc=safe_auc(y,p),ap=average_precision_score(y,p) if y.sum() else np.nan,
        brier=brier_score_loss(y,p),log_loss=log_loss(y,clipped(p),labels=[0,1]),
        ece=sum(r["n"]*abs(r["mean_p"]-r["observed"]) for r in rel)/len(y),
        sensitivity=div(tp,tp+fn),specificity=div(tn,tn+fp),ppv=div(tp,tp+fp),npv=div(tn,tn+fn),
        tp=int(tp),fp=int(fp),tn=int(tn),fn=int(fn),threshold=cut)

def regression_metrics(y,p,lo,hi,nlo=None,nhi=None):
    out=dict(n=len(y),r2_log=r2_score(y,p) if len(y)>1 else np.nan,
             mae_log=mean_absolute_error(y,p),rmse_log=root_mean_squared_error(y,p),
             abs_fold_error_geo=10**mean_absolute_error(y,p),
             coverage90=((y>=lo)&(y<=hi)).mean(),interval_width_log=np.mean(hi-lo))
    if nlo is not None:
        out.update(native_coverage90=((y>=nlo)&(y<=nhi)).mean(),
                   native_width_log=np.mean(nhi-nlo))
    return out

def uncertainty_metrics(y,p,entropy,ood_score,ood_flag):
    err=np.abs(y-p)
    hard=(p>=.5)!=y
    def rho(x,z):
        return spearmanr(x,z).statistic if np.std(x)>0 and np.std(z)>0 else np.nan
    return dict(n=len(y),ood_fraction=ood_flag.mean(),
                spearman_ood_abs_error=rho(ood_score,err),
                spearman_entropy_abs_error=rho(entropy,err),
                auc_ood_hard_error=safe_auc(hard,ood_score),
                auc_entropy_hard_error=safe_auc(hard,entropy),
                brier_in_domain=np.mean((y[~ood_flag]-p[~ood_flag])**2) if (~ood_flag).any() else np.nan,
                brier_ood=np.mean((y[ood_flag]-p[ood_flag])**2) if ood_flag.any() else np.nan)

def selective_curve(y,p,entropy,ood_score,coverages):
    err=(y-p)**2
    out=[]
    for policy,score in [("entropy",entropy),("low_density",ood_score)]:
        order=np.argsort(score,kind="stable")
        for frac in coverages:
            n=max(1,int(np.ceil(len(y)*frac))); ids=order[:n]
            out.append(dict(strategy=policy,coverage=n/len(y),requested_coverage=frac,
                            n_retained=n,brier=err[ids].mean(),
                            hard_error=((p[ids]>=.5)!=y[ids]).mean()))
    return out

def stratified_station_bootstrap(pred,cfg):
    """Conditional on observed bodies; resample station clusters within body.
    Does not account for cross-station temporal dependence, nor uncertainty of fitting.
    """
    rng=np.random.default_rng(cfg["seed"]); rows=[]
    subset=pred[(pred.feature_set=="core5")&(pred.class_cut==cfg["primary_threshold"])&
                pred.scheme.isin(["temporal","body_time"])&
                pred.model.isin(["Logistic/Ridge","RF","HGB","GMR","GMM-MoE"])]
    for (sch,model),d in subset.groupby(["scheme","model"]):
        # Pooled predictions are unique per case for temporal and body_time.
        d=d.reset_index(drop=True)
        if d.case_id.duplicated().any(): raise AssertionError("Duplicated out-of-test case")
        y=d.y.to_numpy();p=d.p_cal.to_numpy()
        groups=[]
        for b,db in d.groupby("body"):
            groups.append([g.index.to_numpy() for _,g in db.groupby("station")])
        draws=[]
        for _ in range(cfg["bootstrap_reps"]):
            ix=np.concatenate([a for gs in groups for a in [gs[j] for j in rng.integers(0,len(gs),len(gs))]])
            yy=y[ix]; pp=p[ix]
            draws.append([safe_auc(yy,pp),np.mean((yy-pp)**2),
                          average_precision_score(yy,pp) if yy.sum() else np.nan])
        draws=np.array(draws)
        for j,(name,point) in enumerate([("auc",safe_auc(y,p)),("brier",np.mean((y-p)**2)),
                                         ("ap",average_precision_score(y,p) if y.sum() else np.nan)]):
            rows.append(dict(scheme=sch,model=model,metric=name,point=point,
                             lo=np.nanquantile(draws[:,j],.025),hi=np.nanquantile(draws[:,j],.975),
                             n=len(y),stations=d.station.nunique(),reps=cfg["bootstrap_reps"],
                             scope="pooled_conditional_on_observed_bodies"))
    return pd.DataFrame(rows)
