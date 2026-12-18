"""Fixed-budget retrospective batch allocation; no real-world safety/cost claims."""
from pathlib import Path
import numpy as np
import pandas as pd

def quotas(groups,fraction,seed):
    """Proportional allocations by body/campaign; exactly round(f*N), no outcomes used."""
    sizes=np.array([len(g) for g in groups]); ideal=sizes*fraction
    q=np.floor(ideal).astype(int)
    budget=int(np.round(sizes.sum()*fraction))
    rng=np.random.default_rng(seed)
    # largest remainders, random tie-break independent of labels
    order=np.lexsort((rng.random(len(sizes)),-(ideal-q)))
    q[order[:budget-q.sum()]]+=1
    assert q.sum()==budget and np.all(q<=sizes)
    return q

def chosen(ids,b,p,en,ood,strategy,rng):
    if b<=0:return np.array([],int)
    if b>=len(ids):return ids
    def rank(i,score):return i[np.argsort(-score[i],kind="stable")]
    if strategy=="random":return rng.choice(ids,b,replace=False)
    if strategy=="risk":return rank(ids,p)[:b]
    if strategy=="uncertainty":return rank(ids,en)[:b]
    # 70% risk, up to 15% uncertainty/OOD, remainder random audit;
    # small batch quotas permit no guaranteed audit (explicitly reported).
    nr=max(1,int(np.floor(.7*b))); nu=int(np.floor(.15*b))
    rr=rank(ids,p)[:nr];remain=np.setdiff1d(ids,rr)
    uu=rank(remain,en+ood.astype(float))[:nu];remain=np.setdiff1d(remain,uu)
    audit=rng.choice(remain,b-nr-nu,replace=False)
    return np.r_[rr,uu,audit]

def policy_metrics(d,base,cfg,pcol,entropy_col=None,ood_col=None,strategies=None):
    d=d.sort_values(["body","campaign","case_id"]).reset_index(drop=True)
    groups=[g.index.to_numpy() for _,g in d.groupby(["body","campaign"],sort=True)]
    y=d.y.to_numpy(int);p=d[pcol].to_numpy(float)
    en=d[entropy_col].to_numpy(float) if entropy_col else -(np.clip(p,1e-6,1)*np.log2(np.clip(p,1e-6,1))+np.clip(1-p,1e-6,1)*np.log2(np.clip(1-p,1e-6,1)))
    ood=d[ood_col].to_numpy(bool) if ood_col else np.zeros(len(d),bool)
    rows=[]
    for fraction in cfg["budget_fractions"]:
        q=quotas(groups,fraction,cfg["seed"])
        n_tested=q.sum();positives=y.sum()
        if not n_tested: continue
        max_found=sum(min(b,y[g].sum()) for g,b in zip(groups,q))
        expected=sum(b*y[g].mean() for g,b in zip(groups,q))
        for strategy in (strategies or ["random","risk","uncertainty","hybrid","oracle_bound"]):
            reps=cfg["budget_repeats"] if strategy in ("random","hybrid") else 1
            for rep in range(reps):
                if strategy=="oracle_bound": found=max_found
                else:
                    rng=np.random.default_rng(cfg["seed"]+rep)
                    ix=np.concatenate([chosen(g,b,p,en,ood,strategy,rng) for g,b in zip(groups,q)])
                    assert len(ix)==n_tested and len(np.unique(ix))==n_tested
                    found=int(y[ix].sum())
                rows.append(dict(**base,strategy=strategy,fraction=fraction,rep=rep,
                  n_candidates=len(d),n_analyzed=n_tested,actual_fraction=n_tested/len(d),
                  positive_events=positives,events_found=found,events_missed=positives-found,
                  recall=found/positives if positives else np.nan,precision=found/n_tested,
                  expected_random_recall=expected/positives if positives else np.nan,
                  oracle_recall=max_found/positives if positives else np.nan,
                  campaign_groups=len(groups),groups_with_zero_quota=int((q==0).sum())))
    return rows

def run_budget(pred,cfg,out):
    sub=pred[(pred.feature_set=="core4")&(pred.class_cut==cfg["primary_threshold"])&
             pred.scheme.isin(cfg["budget_schemes"])&pred.model.isin(cfg["budget_models"])]
    rows=[]
    for (scheme,fold,model),d in sub.groupby(["scheme","fold","model"]):
        rows.extend(policy_metrics(d,dict(scheme=scheme,fold=fold,model=model),cfg,"p_cal","entropy","ood_flag"))
    df=pd.DataFrame(rows);df.to_csv(Path(out)/"budget_metrics.csv",index=False)
    return df


def run_adapted_budget(adapt_predictions,cfg,out):
    """Evaluate jointly the local adaptation and the fixed-budget ranking.
    Raw probabilities from adaptation models; no density scores available in this experiment.
    """
    rows=[]
    for (body,model,method,k),d in adapt_predictions.groupby(["body","model","method","k"]):
        rows.extend(policy_metrics(d,dict(body=body,model=model,method=method,k=k),cfg,"p",
                                   strategies=["random","risk","oracle_bound"]))
    df=pd.DataFrame(rows)
    df.to_csv(Path(out)/"adapted_budget_metrics.csv",index=False)
    return df
