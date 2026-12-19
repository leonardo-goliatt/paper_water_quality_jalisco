"""Cheap sensor subsets and nested selection on the core5 QC cohort.

Inputs: official table from integration. Universe: core5 eligible rows
with pH in [0, 14]. Outputs inside the run directory: subset tables,
nested selection, threshold sensitivity, campaign recalibration pilot and
nowcast equation coefficients for the sensor selection universe.
"""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
from pipeline.contract import read_official, read_oof
import pandas as pd, numpy as np, json, math, warnings; warnings.filterwarnings('ignore')
from pathlib import Path
from sklearn.pipeline import make_pipeline, Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
from scipy.optimize import minimize_scalar
import argparse
_ap=argparse.ArgumentParser(); _ap.add_argument('--table',default=str(TABLE)); _ap.add_argument('--out',default=str(RUN/'audit')); _args=_ap.parse_args()
OUT=Path(_args.out); OUT.mkdir(parents=True,exist_ok=True)
d=read_official(_args.table)
d['y']=(d.cf>10000).astype(float).where(d.cf.notna())
# single-source vulnerability (locality-area IMN); AGEB/locality scales never mix
if 'soc_locality_area_buffer5km_imn_popweighted' in d: d['vulnerability_5km']=1-pd.to_numeric(d['soc_locality_area_buffer5km_imn_popweighted'],errors='coerce')
core=['temp','ph','do','ec_log','turb_log1p']
e=d[d.y.notna()&d[core].notna().all(1)&d.ph.between(0,14)].copy()  # core5, pH domain QC, n=3169
print('core5',len(e),e.groupby('body').size().to_dict())
def cap(y,p,f=.3):
 k=max(1,int(math.ceil(f*len(y)))); return float(y[np.argsort(-p)[:k]].sum()/y.sum())
def met(y,p): return dict(auc=roc_auc_score(y,p),ap=average_precision_score(y,p),brier=brier_score_loss(y,p),capture30=cap(y,p))
def logit_model(): return make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=1000))
def hgb(): return HistGradientBoostingClassifier(max_iter=120,learning_rate=.06,max_leaf_nodes=15,random_state=42)
def rf(): return RandomForestClassifier(n_estimators=100,min_samples_leaf=5,n_jobs=2,random_state=42)
SETS={"temp+EC":['temp','ec_log'],"EC+turbidity":['ec_log','turb_log1p'],"DO+turbidity":['do','turb_log1p'],
"temp+pH+EC":['temp','ph','ec_log'],"temp+EC+turbidity":['temp','ec_log','turb_log1p'],
"pH+DO+turbidity":['ph','do','turb_log1p'],"EC+DO+turbidity":['ec_log','do','turb_log1p'],
"core4_no_turbidity":['temp','ph','do','ec_log'],"core4_no_DO":['temp','ph','ec_log','turb_log1p'],"core5":core}
MODELS={'Logistic':logit_model,'RF':rf,'HGB':hgb}
rows=[]
for scheme in ['body','body_time']:
 for sname,cols in SETS.items():
  for mname,mk in MODELS.items():
   for body in sorted(e.body.unique()):
    if scheme=='body': tr=e[e.body!=body]; te=e[e.body==body]
    else: tr=e[(e.body!=body)&(e.date<'2022-01-01')]; te=e[(e.body==body)&(e.date>='2022-01-01')]
    m=mk(); m.fit(tr[cols],tr.y); p=m.predict_proba(te[cols])[:,1]
    rows.append(dict(scheme=scheme,sensor_set=sname,model=mname,held_body=body,n_train=len(tr),n_test=len(te),prevalence=te.y.mean(),**met(te.y.values,p)))
cheap=pd.DataFrame(rows); cheap.to_csv(OUT/'cheap_subsets_corrected_per_fold.csv',index=False)
macro=cheap.groupby(['scheme','sensor_set','model'],as_index=False).agg(folds=('held_body','nunique'),n_test=('n_test','sum'),auc=('auc','mean'),ap=('ap','mean'),brier=('brier','mean'),capture30=('capture30','mean'),auc_sd=('auc','std'))
macro.to_csv(OUT/'cheap_subsets_corrected_macro.csv',index=False)
print(macro.sort_values(['scheme','auc'],ascending=[True,False]).to_string())

# Nested selection: outer LOBO (body) and body_time; inner LOBO among source bodies (pre2022 for body_time), logistic only and logistic+HGB pool
nrows=[]
for scheme in ['body','body_time']:
 for pool_name,pool in [('logistic_only',['Logistic'])]:
  for body in sorted(e.body.unique()):
   if scheme=='body': src=e[e.body!=body]; te=e[e.body==body]
   else: src=e[(e.body!=body)&(e.date<'2022-01-01')]; te=e[(e.body==body)&(e.date>='2022-01-01')]
   scores={}
   for sname,cols in SETS.items():
    for mname in pool:
     aucs=[]
     for ib in sorted(src.body.unique()):
      itr=src[src.body!=ib]; ite=src[src.body==ib]
      # inner LOBO among source bodies only; for body_time src is pre-2022,
      # so inner selection never sees the outer future test period.
      m=MODELS[mname](); m.fit(itr[cols],itr.y); p=m.predict_proba(ite[cols])[:,1]; aucs.append(roc_auc_score(ite.y,p))
     scores[(sname,mname)]=np.mean(aucs)
   (bs,bm),bsc=max(scores.items(),key=lambda kv:kv[1])
   m=MODELS[bm](); m.fit(src[SETS[bs]],src.y); p=m.predict_proba(te[SETS[bs]])[:,1]
   # fixed comparators
   comp={}
   for sname in ['pH+DO+turbidity','core5']:
    mm=logit_model(); mm.fit(src[SETS[sname]],src.y); pp=mm.predict_proba(te[SETS[sname]])[:,1]; comp[sname]=met(te.y.values,pp)
   nrows.append(dict(scheme=scheme,pool=pool_name,held_body=body,selected_set=bs,selected_model=bm,inner_auc=bsc,
     trio_inner_auc=scores[('pH+DO+turbidity','Logistic')],core5_inner_auc=scores[('core5','Logistic')],
     **{f'nested_{k}':v for k,v in met(te.y.values,p).items()},
     **{f'trio_logistic_{k}':v for k,v in comp['pH+DO+turbidity'].items()},
     **{f'core5_logistic_{k}':v for k,v in comp['core5'].items()}))
nested=pd.DataFrame(nrows); nested.to_csv(OUT/'nested_sensor_selection_qc3169.csv',index=False)
print('\nNESTED'); print(nested.to_string())
print(nested.groupby(['scheme','pool'])[['nested_auc','trio_logistic_auc','core5_logistic_auc','nested_brier','trio_logistic_brier','core5_logistic_brier']].mean())

# Threshold sensitivity
trows=[]; prev=[]
for thr in [1000,10000,100000]:
 for body,g in e.groupby('body'):
  prev.append(dict(threshold=thr,body=body,n=len(g),positives=int((g.cf>thr).sum()),prevalence=float((g.cf>thr).mean())))
 prev.append(dict(threshold=thr,body='ALL_core5',n=len(e),positives=int((e.cf>thr).sum()),prevalence=float((e.cf>thr).mean())))
 for scheme in ['body','body_time']:
  for sname,cols in [('pH+DO+turbidity',SETS['pH+DO+turbidity']),('core5',core)]:
   for mname,mk in [('Logistic',logit_model),('HGB',hgb)]:
    for body in sorted(e.body.unique()):
     yall=(e.cf>thr).astype(int)
     if scheme=='body': trm=e.body!=body; tem=e.body==body
     else: trm=(e.body!=body)&(e.date<'2022-01-01'); tem=(e.body==body)&(e.date>='2022-01-01')
     tr,te=e[trm],e[tem]; ytr,yte=yall[trm],yall[tem]
     m=mk(); m.fit(tr[cols],ytr); p=m.predict_proba(te[cols])[:,1]
     trows.append(dict(threshold=thr,scheme=scheme,sensor_set=sname,model=mname,held_body=body,n_test=len(te),prevalence=yte.mean(),**met(yte.values,p)))
pd.DataFrame(prev).to_csv(OUT/'threshold_prevalence.csv',index=False)
thr=pd.DataFrame(trows); thr.to_csv(OUT/'threshold_sensitivity_per_fold.csv',index=False)
print('\nPREV'); print(pd.DataFrame(prev).to_string())
print(thr.groupby(['threshold','scheme','sensor_set','model'])[['auc','ap','brier','capture30','prevalence']].mean().round(4).to_string())

# Campaign recalibration pilot: source other bodies pre2022, test held 2022+, local = most recent k distinct dates (campaigns) in held body pre2022
def sigmoid(z): return 1/(1+np.exp(-z))
def intercept_shift(logit_p,y):
 # penalized (weak N(0,2^2) prior on shift) intercept-only recalibration
 def nll(a):
  p=sigmoid(logit_p+a); p=np.clip(p,1e-9,1-1e-9)
  return -np.sum(y*np.log(p)+(1-y)*np.log(1-p))+a*a/(2*4)
 return minimize_scalar(nll,bounds=(-6,6),method='bounded').x
crows=[]
for sname,cols in [('pH+DO+turbidity',SETS['pH+DO+turbidity']),('core5',core)]:
 for body in sorted(e.body.unique()):
  src=e[(e.body!=body)&(e.date<'2022-01-01')]; local_all=e[(e.body==body)&(e.date<'2022-01-01')]; te=e[(e.body==body)&(e.date>='2022-01-01')]
  m=logit_model(); m.fit(src[cols],src.y)
  p_te=m.predict_proba(te[cols])[:,1]; logit_te=np.log(np.clip(p_te,1e-9,1-1e-9)/(1-np.clip(p_te,1e-9,1-1e-9)))
  dates=sorted(local_all.date.unique())
  for k in [0,1,2,3,5,10]:
   if k==0:
    loc=local_all.iloc[0:0]; p=p_te; shift=0.0; slope=np.nan
    crows.append(dict(sensor_set=sname,held_body=body,k_campaigns=k,n_local=0,local_prevalence=np.nan,shift=0,n_test=len(te),prevalence=te.y.mean(),method='source_only',**met(te.y.values,p)))
    continue
   loc=local_all[local_all.date.isin(dates[-k:])]
   p_loc=m.predict_proba(loc[cols])[:,1]; logit_loc=np.log(np.clip(p_loc,1e-9,1-1e-9)/(1-np.clip(p_loc,1e-9,1-1e-9)))
   shift=intercept_shift(logit_loc,loc.y.values)
   crows.append(dict(sensor_set=sname,held_body=body,k_campaigns=k,n_local=len(loc),local_prevalence=loc.y.mean(),shift=shift,n_test=len(te),prevalence=te.y.mean(),method='intercept_only',**met(te.y.values,sigmoid(logit_te+shift))))
   # slope+intercept sensitivity (Platt on logit, C=1)
   if loc.y.nunique()<2:
    # one-class local campaigns: Platt slope unidentified, keep intercept shift
    crows.append(dict(sensor_set=sname,held_body=body,k_campaigns=k,n_local=len(loc),local_prevalence=loc.y.mean(),shift=float(shift),slope=1.0,n_test=len(te),prevalence=te.y.mean(),method='slope_intercept_one_class_fallback',**met(te.y.values,sigmoid(logit_te+shift))))
   else:
    pl=LogisticRegression(C=1,max_iter=1000); pl.fit(logit_loc.reshape(-1,1),loc.y)
    p2=pl.predict_proba(logit_te.reshape(-1,1))[:,1]
    crows.append(dict(sensor_set=sname,held_body=body,k_campaigns=k,n_local=len(loc),local_prevalence=loc.y.mean(),shift=float(pl.intercept_[0]),slope=float(pl.coef_[0][0]),n_test=len(te),prevalence=te.y.mean(),method='slope_intercept',**met(te.y.values,p2)))
camp=pd.DataFrame(crows); camp.to_csv(OUT/'campaign_recalibration_pilot_platt.csv',index=False)
print('\nCAMPAIGN macro'); print(camp.groupby(['sensor_set','method','k_campaigns'])[['n_local','auc','ap','brier','capture30']].mean().round(4).to_string())
print(camp[camp.method!='slope_intercept'].to_string())

# Equation: logistic trio + core5 fit on all core5 QC (3169), standardized and raw-unit coefficients
eq={}
for sname,cols in [('pH+DO+turbidity',SETS['pH+DO+turbidity']),('core5',core)]:
 m=logit_model(); m.fit(e[cols],e.y); sc=m.named_steps['standardscaler']; lr=m.named_steps['logisticregression']
 coef_z=lr.coef_[0]; coef_raw=coef_z/sc.scale_; intercept_raw=lr.intercept_[0]-np.sum(coef_z*sc.mean_/sc.scale_)
 eq[sname]=dict(n=len(e),bodies=sorted(e.body.unique()),prevalence=float(e.y.mean()),features=cols,
   mean={c:float(v) for c,v in zip(cols,sc.mean_)},sd={c:float(v) for c,v in zip(cols,sc.scale_)},
   coef_z={c:float(v) for c,v in zip(cols,coef_z)},intercept_z=float(lr.intercept_[0]),
   coef_raw={c:float(v) for c,v in zip(cols,coef_raw)},intercept_raw=float(intercept_raw),
   in_sample=met(e.y.values,m.predict_proba(e[cols])[:,1]))
json.dump(eq,open(OUT/'nowcast_equation_coefficients_sensor_selection_core5.json','w'),indent=2)
print('\nEQUATION'); print(json.dumps(eq,indent=2))
