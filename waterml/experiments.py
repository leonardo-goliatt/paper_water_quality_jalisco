"""Run outer validation and sensor/threshold sensitivity experiments."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import adjusted_rand_score
from .data import CORE,feature_matrix
from .splits import outer_splits,assert_outer,calibration_split,inner_splits
from .models import (MODELS,fit_gmm,select_hp,fit_predict,probability_calibration,
                     conformal_radius,threshold_for_sensitivity,entropy,hp_grid)
from .metrics import (classify_metrics,regression_metrics,uncertainty_metrics,
                      selective_curve,reliability,stratified_station_bootstrap)

def experiment_specs(d,cfg):
    yield "core4",d,CORE,cfg["primary_threshold"],cfg["schemes"],cfg["models"],True
    if cfg["sensitivity"]:
        for t in cfg["secondary_thresholds"]:
            yield "core4",d,CORE,t,["temporal","body","body_time"],cfg["models"],True
        # Matched-case sensor ablations. Four vs five use exactly the same test samples.
        sm=["temporal","body_time"]
        names=["Logistic/Ridge","RF","HGB"]
        yield "core3_matched",d,["temperature","ph","ec"],cfg["primary_threshold"],sm,names,True
        td=d[d.turbidity.notna()].reset_index(drop=True)
        # Acknowledge lack of Verde, never impute an entire missing sensor.
        if td.body.nunique()>=2:
            yield "matched4_turb",td,CORE,cfg["primary_threshold"],sm,names,True
            yield "matched5_turb",td,CORE+["turbidity"],cfg["primary_threshold"],sm,names,True

def run_validation(d,cfg,out):
    out=Path(out)
    classifiers=[];regressions=[];preds=[];tuning=[];bic=[];split_rows=[]
    reliability_rows=[];uncert=[];selective=[];calibration=[];membership=[]
    for feature_set,df,features,threshold,schemes,names,tune in experiment_specs(d,cfg):
        X=feature_matrix(df,features)
        y=(df.cf.to_numpy()>threshold).astype(int)
        z=np.log10(df.cf.to_numpy())
        for scheme,fold,tr,te in outer_splits(df,cfg,schemes):
            assert_outer(df,scheme,tr,te)
            fit,cal=calibration_split(df,tr,scheme,cfg)
            assert not set(te)&(set(fit)|set(cal))
            base=dict(feature_set=feature_set,class_cut=threshold,scheme=scheme,fold=fold,
                      n_train=len(tr),n_fit=len(fit),n_cal=len(cal),n_test=len(te))
            split_rows.append(dict(**base,fit_bodies=";".join(sorted(df.body.iloc[fit].unique())),
                                   test_bodies=";".join(sorted(df.body.iloc[te].unique())),
                                   fit_max_date=df.date.iloc[fit].max(),cal_min_date=df.date.iloc[cal].min(),
                                   cal_max_date=df.date.iloc[cal].max(),test_min_date=df.date.iloc[te].min(),
                                   test_max_date=df.date.iloc[te].max(),
                                   fit_positive=int(y[fit].sum()),cal_positive=int(y[cal].sum()),
                                   test_positive=int(y[te].sum()),
                                   fit_stations=df.station.iloc[fit].nunique(),test_stations=df.station.iloc[te].nunique()))
            for label,idx in [("fit",fit),("calibration",cal),("test",te)]:
                a=df.iloc[idx][["case_id","body","station","date"]].copy()
                for k,v in base.items(): a[k]=v
                a["partition"]=label;membership.append(a)
            sc=StandardScaler().fit(X[fit]);xf,xc,xt=(sc.transform(X[q]) for q in [fit,cal,te])
            domain,tab=fit_gmm(xf,cfg)
            for row in tab: bic.append(dict(**base,space="X",**row,selected=row["k"]==domain.n_components))
            # Negative log-density score; cutoff derived from calibration X only.
            nll_cal=-domain.score_samples(xc);nll_test=-domain.score_samples(xt)
            ood_cut=float(np.quantile(nll_cal,1-cfg["ood_fraction"]))
            ood=nll_test>ood_cut
            inner=list(inner_splits(df,fit,scheme,cfg["inner_folds"])) if tune and cfg["tune"] else []
            for name in names:
                if name in ("Logistic/Ridge","RF","HGB"):
                    hp,grid=select_hp(name,X,y,inner,cfg) if inner else (hp_grid(name,cfg,False)[0],[])
                    for h,s in grid: tuning.append(dict(**base,model=name,param=h,brier_inner=s,selected=h==hp))
                else: hp=None
                pc,pt,gtab=fit_predict(name,xf,y[fit],z[fit],xc,xt,hp,cfg,domain,threshold)
                if gtab:
                    selected=min(gtab,key=lambda r:r["bic"])["k"]
                    for r in gtab: bic.append(dict(**base,space="XY",**r,selected=r["k"]==selected))
                pcal_train,pcal,method,intercept,slope=probability_calibration(pc["p"],y[cal],pt["p"])
                op=threshold_for_sensitivity(y[cal],pcal_train,cfg["target_sensitivity"])
                radius=conformal_radius(z[cal],pc["reg"],cfg["interval_coverage"])
                lo=pt["reg"]-radius;hi=pt["reg"]+radius
                calibration.append(dict(**base,model=name,method=method,intercept=intercept,slope=slope,
                    selection_threshold=op,cal_positive=int(y[cal].sum()),
                    apparent_cal_sensitivity=(pcal_train[y[cal]==1]>=op).mean() if y[cal].sum() else np.nan,
                    conformal_radius=radius,ood_nll_cut=ood_cut,K_X=domain.n_components,
                    hyperparameter=hp))
                for mode,pp,t in [("raw_0.5",pt["p"],.5),("cal_0.5",pcal,.5),("cal_target90",pcal,op)]:
                    classifiers.append(dict(**base,model=name,mode=mode,**classify_metrics(y[te],pp,t)))
                regressions.append(dict(**base,model=name,**regression_metrics(z[te],pt["reg"],lo,hi,
                                       pt.get("native_lo"),pt.get("native_hi"))))
                en=entropy(pcal)
                uncert.append(dict(**base,model=name,**uncertainty_metrics(y[te],pcal,en,nll_test,ood)))
                for r in selective_curve(y[te],pcal,en,nll_test,cfg["retention"]):
                    selective.append(dict(**base,model=name,**r))
                for r in reliability(y[te],pcal):
                    reliability_rows.append(dict(**base,model=name,**r))
                a=df.iloc[te][["case_id","body","station","date","campaign","cf"]].copy()
                for k,v in base.items(): a[k]=v
                a=a.assign(model=name,y=y[te],p_raw=pt["p"],p_cal=pcal,p_cut=op,
                           entropy=en,ood_nll=nll_test,ood_flag=ood,ood_cut=ood_cut,
                           pred_log=pt["reg"],true_log=z[te],interval_lo=lo,interval_hi=hi)
                for col in ["native_lo","native_hi","pred_sd"]: a[col]=pt.get(col,np.nan)
                preds.append(a)
            print(f"{feature_set} CF>{threshold} {scheme}/{fold}: fit {len(fit)}, cal {len(cal)}, test {len(te)}",flush=True)
    tables={"classification_metrics":classifiers,"regression_metrics":regressions,
            "hyperparameter_inner_cv":tuning,"gmm_bic":bic,"split_summary":split_rows,
            "reliability_bins":reliability_rows,"uncertainty_metrics":uncert,
            "selective_risk":selective,"calibration_parameters":calibration}
    for key,val in tables.items(): pd.DataFrame(val).to_csv(out/f"{key}.csv",index=False)
    pred=pd.concat(preds,ignore_index=True)
    pred.to_csv(out/"predictions.csv.gz",index=False,compression="gzip")
    pd.concat(membership,ignore_index=True).to_csv(out/"split_membership.csv.gz",index=False,compression="gzip")
    stratified_station_bootstrap(pred,cfg).to_csv(out/"station_bootstrap.csv",index=False)
    return pred

def regimes(d,cfg,out):
    """Full-data exploratory clustering only (never fed back into outer models)."""
    X=feature_matrix(d,CORE);sc=StandardScaler().fit(X);Z=sc.transform(X)
    g,tab=fit_gmm(Z,cfg);r=g.predict_proba(Z);lab=r.argmax(1)
    p=d[["case_id","body","station","date","cf"]+CORE].copy()
    p["regime"]=lab+1;p["max_responsibility"]=r.max(1)
    for k in range(r.shape[1]): p[f"r_{k+1}"]=r[:,k]
    p.to_csv(Path(out)/"regime_assignments.csv",index=False)
    pd.DataFrame(tab).assign(selected=lambda x:x.k==g.n_components).to_csv(Path(out)/"regime_bic_descriptive.csv",index=False)
    prof=p.groupby("regime").agg(n=("cf","size"),stations=("station","nunique"),
          temperature=("temperature","median"),ph=("ph","median"),do=("do","median"),ec=("ec","median"),
          cf_median=("cf","median"),cf_q90=("cf",lambda x:x.quantile(.9)),
          fraction_above=("cf",lambda x:(x>cfg["primary_threshold"]).mean()),
          median_responsibility=("max_responsibility","median")).reset_index()
    prof.to_csv(Path(out)/"regime_profiles.csv",index=False)
    pd.crosstab(p.regime,p.body).to_csv(Path(out)/"regime_by_body.csv")
    # Fixed-K station-bootstrap stability relative to descriptive full-sample clustering.
    rng=np.random.default_rng(cfg["seed"]); rows=[]
    groups=[a.index.to_numpy() for _,a in d.groupby("station")]
    from sklearn.mixture import GaussianMixture
    for i in range(cfg["regime_bootstrap"]):
        ii=np.concatenate([groups[j] for j in rng.integers(0,len(groups),len(groups))])
        ss=StandardScaler().fit(X[ii])
        gg=GaussianMixture(g.n_components,reg_covar=cfg["gmm_reg"],n_init=cfg["gmm_n_init"],
                           random_state=cfg["seed"]+i,max_iter=250).fit(ss.transform(X[ii]))
        rows.append(dict(rep=i+1,k=g.n_components,ari=adjusted_rand_score(lab,gg.predict(ss.transform(X))),
                         converged=gg.converged_))
    pd.DataFrame(rows).to_csv(Path(out)/"regime_stability.csv",index=False)
