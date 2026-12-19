"""QC sensitivity, campaign recalibration and context ensemble.

Inputs: official table from integration. Universes are declared per
output, including the pH 848 sensitivity cohort. Outputs inside the run
directory: QC sensitivity, recalibration pilot, ensemble LOBO table and
nowcast equation coefficients for the QC recalibration universe.
"""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
from pipeline.contract import read_official, read_oof
import warnings; warnings.filterwarnings('ignore')
import pandas as pd, numpy as np, json, math
from pathlib import Path
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
from scipy.optimize import minimize, minimize_scalar
import argparse
_ap=argparse.ArgumentParser(); _ap.add_argument('--table',default=str(TABLE)); _ap.add_argument('--out',default=str(RUN/'audit')); _args=_ap.parse_args()
OUT=Path(_args.out); OUT.mkdir(parents=True,exist_ok=True)
d=read_official(_args.table)
d['y']=(d.cf>10000).astype(float).where(d.cf.notna())
# single-source vulnerability (locality-area IMN); AGEB/locality scales never mix
if 'soc_locality_area_buffer5km_imn_popweighted' in d: d['vulnerability_5km']=1-pd.to_numeric(d['soc_locality_area_buffer5km_imn_popweighted'],errors='coerce')
core=['temp','ph','do','ec_log','turb_log1p']; trio=['ph','do','turb_log1p']
def cap(y,p):
 k=max(1,int(math.ceil(.3*len(y)))); return float(y[np.argsort(-p)[:k]].sum()/y.sum())
def met(y,p): return dict(auc=roc_auc_score(y,p),ap=average_precision_score(y,p),brier=brier_score_loss(y,p),capture30=cap(y,p))
def lm(): return make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=1000))
# QC sensitivity: as-is 3170 vs ph in [0,14] 3169, trio/core5 logistic+HGB
rows=[]
# Reconstruct the stored invalid value so the sensitivity is reproducible
# even on a table that already carries the pH QC (ph set missing).
_d848=d.copy(); _m=(_d848.station.astype(str)=='LZ-04')&(_d848.date==pd.Timestamp('2014-10-03')); _d848.loc[_m,'ph']=848
for label,e in [('as_is_3170',_d848[_d848.y.notna()&_d848[core].notna().all(1)]),
                ('qc_ph_3169',d[d.y.notna()&d[core].notna().all(1)&d.ph.between(0,14)]),
                ('ph848_to_8.48_3170',_d848[_d848.y.notna()&_d848[core].notna().all(1)].assign(ph=lambda x:x.ph.replace(848,8.48)))]:
 for scheme in ['body','body_time']:
  for sname,cols in [('trio',trio),('core5',core)]:
   for mname,mk in [('Logistic',lm),('HGB',lambda:HistGradientBoostingClassifier(max_iter=120,learning_rate=.06,max_leaf_nodes=15,random_state=42))]:
    fr=[]
    for body in sorted(e.body.unique()):
     tr=e[(e.body!=body)] if scheme=='body' else e[(e.body!=body)&(e.date<'2022-01-01')]
     te=e[e.body==body] if scheme=='body' else e[(e.body==body)&(e.date>='2022-01-01')]
     m=mk(); m.fit(tr[cols],tr.y); p=m.predict_proba(te[cols])[:,1]
     fr.append(dict(dataset=label,n=len(e),scheme=scheme,sensor_set=sname,model=mname,held_body=body,n_test=len(te),**met(te.y.values,p)))
    rows+=fr
qc=pd.DataFrame(rows); qc.to_csv(OUT/'qc_ph848_sensitivity_per_fold.csv',index=False)
print(qc.groupby(['dataset','scheme','sensor_set','model'])[['auc','ap','brier','capture30']].mean().round(4).to_string())

e=d[d.y.notna()&d[core].notna().all(1)&d.ph.between(0,14)].copy()  # QC for campaign/equation
print('QC core5',len(e),e.groupby('body').size().to_dict())
def sigmoid(z): return 1/(1+np.exp(-z))
def logit(p): p=np.clip(p,1e-9,1-1e-9); return np.log(p/(1-p))
def shift_fit(l,y):
 f=lambda a:-np.sum(y*np.log(sigmoid(l+a))+(1-y)*np.log(1-sigmoid(l+a)))+a*a/8
 return minimize_scalar(f,bounds=(-6,6),method='bounded').x
def platt_fit(l,y):
 # penalized slope+intercept, prior slope~N(1,1), intercept~N(0,2); works one-class
 def f(ab):
  a,b=ab; p=np.clip(sigmoid(a+b*l),1e-9,1-1e-9)
  return -np.sum(y*np.log(p)+(1-y)*np.log(1-p))+a*a/8+(b-1)**2/2
 r=minimize(f,[0,1],method='Nelder-Mead'); return r.x
crows=[]
for sname,cols in [('trio',trio),('core5',core)]:
 for body in sorted(e.body.unique()):
  src=e[(e.body!=body)&(e.date<'2022-01-01')]; locall=e[(e.body==body)&(e.date<'2022-01-01')]; te=e[(e.body==body)&(e.date>='2022-01-01')]
  m=lm(); m.fit(src[cols],src.y); lte=logit(m.predict_proba(te[cols])[:,1]); dates=sorted(locall.date.unique())
  for k in [0,1,2,3,5,10]:
   if k==0:
    crows.append(dict(sensor_set=sname,held_body=body,method='source_only',k_campaigns=0,n_local=0,local_prevalence=np.nan,shift=0,slope=1,n_test=len(te),prevalence=te.y.mean(),**met(te.y.values,sigmoid(lte)))); continue
   loc=locall[locall.date.isin(dates[-k:])]; lloc=logit(m.predict_proba(loc[cols])[:,1]); sh=shift_fit(lloc,loc.y.values)
   crows.append(dict(sensor_set=sname,held_body=body,method='intercept_only',k_campaigns=k,n_local=len(loc),local_prevalence=loc.y.mean(),shift=sh,slope=1,n_test=len(te),prevalence=te.y.mean(),**met(te.y.values,sigmoid(lte+sh))))
   a,b=platt_fit(lloc,loc.y.values)
   crows.append(dict(sensor_set=sname,held_body=body,method='slope_intercept_penalized',k_campaigns=k,n_local=len(loc),local_prevalence=loc.y.mean(),shift=a,slope=b,n_test=len(te),prevalence=te.y.mean(),**met(te.y.values,sigmoid(a+b*lte))))
camp=pd.DataFrame(crows); camp.to_csv(OUT/'campaign_recalibration_pilot_qc3169.csv',index=False)
print('\nCAMPAIGN QC macro'); print(camp.groupby(['sensor_set','method','k_campaigns'])[['n_local','auc','ap','brier','capture30']].mean().round(4).to_string())
print(camp[camp.method=='intercept_only'].round(4).to_string())

eq={}
for label,ee in [('qc3169',e),('as_is3170',_d848[_d848.y.notna()&_d848[core].notna().all(1)])]:
 for sname,cols in [('trio',trio),('core5',core)]:
  m=lm(); m.fit(ee[cols],ee.y); sc=m.named_steps['standardscaler']; lr=m.named_steps['logisticregression']
  cz=lr.coef_[0]
  eq[f'{label}_{sname}']=dict(n=len(ee),bodies=sorted(ee.body.unique()),prevalence=float(ee.y.mean()),features=cols,
   mean={c:float(v) for c,v in zip(cols,sc.mean_)},sd={c:float(v) for c,v in zip(cols,sc.scale_)},
   coef_z={c:float(v) for c,v in zip(cols,cz)},intercept_z=float(lr.intercept_[0]),
   coef_raw={c:float(v) for c,v in zip(cols,cz/sc.scale_)},
   intercept_raw=float(lr.intercept_[0]-np.sum(cz*sc.mean_/sc.scale_)),
   in_sample=met(ee.y.values,m.predict_proba(ee[cols])[:,1]))
json.dump(eq,open(OUT/'nowcast_equation_coefficients_qc_recalibration.json','w'),indent=2)
print('\nEQ'); print(json.dumps(eq,indent=2))

# Ensemble map LOBO: replicate 45 feats, per-model + mean ensemble, pooled + per fold
dd=d[d.y.notna()].copy()
exclude={'row_id','temp','ph','do','ec','turb','cf','date','station','body','lat','lon','y','ec_log','turb_log1p','ph_out_of_domain'}
feats=[c for c in dd.columns if c not in exclude and pd.api.types.is_numeric_dtype(dd[c])
       and not any(k in c for k in ['lag_days','valid90','nearest_name','grid_n'])
       and dd[c].notna().mean()>=0.7 and dd[c].nunique(dropna=True)>=5]
pref=[c for c in feats if any(k in c for k in ['5000m','_30d','mean90_5000','precip_sum_30','era_precip_sum_30','month_'])]
feats=list(dict.fromkeys(pref+feats))[:45]
def models():
 return {'logistic':make_pipeline(SimpleImputer(strategy='median'),StandardScaler(),LogisticRegression(C=0.1,max_iter=1000)),
 'hgb':make_pipeline(SimpleImputer(strategy='median'),HistGradientBoostingClassifier(max_iter=150,learning_rate=.05,max_leaf_nodes=15,random_state=42)),
 'rf':make_pipeline(SimpleImputer(strategy='median'),RandomForestClassifier(n_estimators=120,min_samples_leaf=5,n_jobs=2,random_state=42))}
X=dd[feats].replace([np.inf,-np.inf],np.nan); y=dd.y.astype(int).values
preds={k:np.full(len(dd),np.nan) for k in ['logistic','hgb','rf']}
for body in sorted(dd.body.unique()):
 te=(dd.body==body).values; tr=~te
 for name,m in models().items():
  m.fit(X[tr],y[tr]); preds[name][te]=m.predict_proba(X[te])[:,1]
preds['ensemble_mean']=np.mean([preds[k] for k in ['logistic','hgb','rf']],axis=0)
erows=[]
for name,p in preds.items():
 erows.append(dict(scope='pooled',held_body='ALL',model=name,n=len(y),prevalence=y.mean(),**met(y,p)))
 for body in sorted(dd.body.unique()):
  te=(dd.body==body).values; erows.append(dict(scope='per_fold',held_body=body,model=name,n=int(te.sum()),prevalence=y[te].mean(),**met(y[te],p[te])))
ens=pd.DataFrame(erows); ens.to_csv(OUT/'ensemble_map_lobo.csv',index=False)
print('\nENSEMBLE'); print(ens.round(4).to_string())
print('macro',ens[ens.scope=='per_fold'].groupby('model')[['auc','ap','brier','capture30']].mean().round(4).to_string())
