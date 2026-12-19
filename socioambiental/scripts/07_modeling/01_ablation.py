#!/usr/bin/env python3
"""Canonical model ablation and held-out predictions; no external download."""
import sys, os, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, TABLE, OOF, output
from pipeline.contract import read_official, write_oof, sha256
from pipeline.modeling import PROBES, LAYERS, configs, model, capture
import pandas as pd
import numpy as np
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
def one(task,df):
    probe,scenario,body,cfg,cols,mname,tr_idx,te_idx=task; tr=df.loc[tr_idx]; te=df.loc[te_idx]
    m=model(mname); m.fit(tr[cols].astype(float),tr.y.astype(int)); p=m.predict_proba(te[cols].astype(float))[:,1]; y=te.y.astype(int).values
    row=dict(probe=probe,scenario=scenario,held_body=body,config=cfg,model=mname,n_train=len(tr),n_test=len(te),prevalence=y.mean(),n_features=len(cols),auc=roc_auc_score(y,p),ap=average_precision_score(y,p),brier=brier_score_loss(y,p),capture30=capture(y,p))
    q=None
    if cfg in ['probe','probe+nasa','probe+dynamic','probe+full_reduced','context_only_full','probe+dynamic+landscape']:
        q=te[['row_id','date','station','body','y','vulnerability_5km','population_5km','marginalization_adjusted_population_weight_5km']].copy();q['probe']=probe;q['scenario']=scenario;q['config']=cfg;q['model']=mname;q['p']=p
    return row,q

def run(df):
    tasks=[]
    for probe,basecols in PROBES.items():
        elig=df[df['y'].notna() & df['ph'].between(0,14) & df[basecols].notna().all(axis=1)]
        for scenario in ['body_new','body_new_future']:
            for body in sorted(elig.body.unique()):
                if scenario=='body_new': tr=elig[elig.body!=body]; te=elig[elig.body==body]
                else: tr=elig[(elig.body!=body)&(elig.date<'2022-01-01')]; te=elig[(elig.body==body)&(elig.date>='2022-01-01')]
                if len(te)<20 or te.y.nunique()<2: continue
                for cfg,cols in configs(probe).items():
                    cols=[c for c in cols if c in df.columns]
                    for mname in ['logistic','hgb']: tasks.append((probe,scenario,body,cfg,cols,mname,tr.index.tolist(),te.index.tolist()))
    print('tasks',len(tasks),flush=True)
    from joblib import Parallel,delayed
    res=Parallel(n_jobs=int(os.environ.get('JALISCO_JOBS','2')),backend='loky',verbose=5)(delayed(one)(t,df) for t in tasks)
    return pd.DataFrame([r for r,q in res]),pd.concat([q for r,q in res if q is not None],ignore_index=True)

def main():
    df=read_official(TABLE); OUT=output('final')
    per,pred=run(df)
    per.to_csv(OUT/'ablation_per_fold.csv',index=False)
    write_oof(pred,OOF,TABLE)
    macro=per.groupby(['probe','scenario','config','model'],as_index=False).agg(folds=('held_body','nunique'),n_test=('n_test','sum'),auc=('auc','mean'),ap=('ap','mean'),brier=('brier','mean'),capture30=('capture30','mean'),auc_sd=('auc','std'),n_features=('n_features','first'))
    macro=macro.sort_values(['probe','scenario','model','auc'],ascending=[True,True,True,False])
    macro.to_csv(OUT/'ablation_macro.csv',index=False)
    summary=dict(rows=len(df),columns=len(df.columns),eligible={p:int((df.y.notna()&df[c].notna().all(axis=1)).sum()) for p,c in PROBES.items()},table_sha256=sha256(TABLE),best_macro=macro.sort_values('auc',ascending=False).head(20).to_dict('records'))
    (OUT/'final_results.json').write_text(json.dumps(summary,indent=2,default=str))
    print(macro.to_string(index=False))
if __name__=='__main__': main()
