"""Continuous risk surface, exploratory supplement only.

Inputs: official table from integration. Outputs inside the run directory
under continuous_map, including summary.json with the feature list.
Territorial probability language requires separate validation.
"""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
from pipeline.contract import read_official, read_oof
from pathlib import Path
import pandas as pd, numpy as np, json, os
import warnings; warnings.filterwarnings('ignore',message='Unable to import Axes3D.*')
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
from scipy.spatial import cKDTree
base=str(RUN); out=base+'/continuous_map'; os.makedirs(out,exist_ok=True)
d=read_official(TABLE)
# Recompute the outcome from cf: analytic tables built before the missing-outcome
# fix store y=0 where cf is missing, and cached layer tables are not rebuilt
# without --force. Missing cf must stay missing, never a negative.
d['cf']=pd.to_numeric(d['cf'],errors='coerce')
d['y']=(d['cf']>10000).astype(float).where(d['cf'].notna())
assert d.y.isna().equals(d.cf.isna())
d=d[d.y.notna()].copy()
# context features: static/buffer/climate/landscape, exclude probe/target/ids/date/station/body/lat/lon and lag QA
exclude={'row_id','temp','ph','do','ec','turb','cf','date','station','body','lat','lon','y','ec_log','turb_log1p','ph_out_of_domain'}
feats=[]
for c in d.columns:
 if c in exclude or not pd.api.types.is_numeric_dtype(d[c]): continue
 if any(k in c for k in ['lag_days','valid90','nearest_name','grid_n']): continue
 if d[c].notna().mean()<0.7 or d[c].nunique(dropna=True)<5: continue
 feats.append(c)
# reduce: prefer 5km/30d/mean90 and core climate; cap by variance/correlation greedy
pref=[c for c in feats if any(k in c for k in ['5000m','_30d','mean90_5000','precip_sum_30','era_precip_sum_30','month_'])]
feats=list(dict.fromkeys(pref+feats))[:45]
X=d[feats].replace([np.inf,-np.inf],np.nan); y=d.y.astype(int)
def models():
 return {
 'logistic':make_pipeline(SimpleImputer(strategy='median'),StandardScaler(),LogisticRegression(C=0.1,max_iter=1000)),
 'hgb':make_pipeline(SimpleImputer(strategy='median'),HistGradientBoostingClassifier(max_iter=150,learning_rate=.05,max_leaf_nodes=15,random_state=42)),
 'rf':make_pipeline(SimpleImputer(strategy='median'),RandomForestClassifier(n_estimators=120,min_samples_leaf=5,n_jobs=-1,random_state=42))}
# honest validation leave-one-body-out and spatial blocks (lat/lon clusters via rounded 0.5deg)
rows=[]; preds={}
for scheme,groups in [('leave_one_body_out',d.body),('spatial_block_1deg',d.lat.round().astype(str)+'_'+d.lon.round().astype(str))]:
 for name in (models() if scheme=='leave_one_body_out' else {k:v for k,v in models().items() if k!='rf'}):
  p=np.full(len(d),np.nan)
  for g in groups.unique():
   te=groups.values==g; tr=~te
   if y[tr].nunique()<2 or te.sum()<20: continue
   m=models()[name]; m.fit(X[tr],y[tr]); p[te]=m.predict_proba(X[te])[:,1]
  ok=~np.isnan(p); preds[(scheme,name)]=p
  rows.append(dict(scheme=scheme,model=name,n=int(ok.sum()),auc=roc_auc_score(y[ok],p[ok]),ap=average_precision_score(y[ok],p[ok]),brier=brier_score_loss(y[ok],p[ok])))
val=pd.DataFrame(rows); val.to_csv(out+'/validation_context_only.csv',index=False)
# station aggregate features for grid interpolation
st=d.groupby(['lat','lon','body'],as_index=False).agg(n=('y','count'),prevalence=('y','mean'),**{f:(f,'mean') for f in feats})
st.to_csv(out+'/station_context_features.csv',index=False)
# grid
lat=np.arange(d.lat.min()-.15,d.lat.max()+.151,.025); lon=np.arange(d.lon.min()-.15,d.lon.max()+.151,.025)
LO,LA=np.meshgrid(lon,lat); grid=pd.DataFrame({'lat':LA.ravel(),'lon':LO.ravel()})
# IDW interpolate station context features (scaled coords km approx)
coords=np.c_[st.lon*104,st.lat*111]; gcoords=np.c_[grid.lon*104,grid.lat*111]
tree=cKDTree(coords); dist,idx=tree.query(gcoords,k=min(8,len(st)))
w=1/(dist+2)**2; w=w/w.sum(1,keepdims=True)
G=np.zeros((len(grid),len(feats)))
vals=st[feats].fillna(st[feats].median()).values
for j in range(len(feats)): G[:,j]=np.sum(vals[idx,j]*w,axis=1)
grid[feats]=G; grid['dist_nearest_station_km']=dist[:,0]; grid['nearest_body']=st.body.values[idx[:,0]]; grid['nearest_station_prevalence']=st.prevalence.values[idx[:,0]]
# train ensemble all samples, predict grid; uncertainty = ensemble sd
ps=[]
for name,m in models().items(): m.fit(X,y); p=m.predict_proba(grid[feats])[:,1]; grid['pred_'+name]=p; ps.append(p)
grid['risk_context_only']=np.mean(ps,axis=0); grid['uncertainty_ensemble_sd']=np.std(ps,axis=0)
grid['mask_50km']=grid.dist_nearest_station_km<=50
grid['risk_masked']=np.where(grid.mask_50km,grid.risk_context_only,np.nan)
grid['semicontinuous_nearest_station_risk']=np.where(grid.mask_50km,grid.nearest_station_prevalence,np.nan)
# uncertainty composite 0-1: distance, ensemble disagreement, OOD feature distance, inverse collection density; floor for measurement/temporal variability
mu=X.median(); sd=X.std().replace(0,1)
Zs=((st[feats].fillna(mu)-mu)/sd).values; Zg=((grid[feats]-mu)/sd).values
ood=np.sqrt(np.mean((Zg[:,None,:]-Zs[None,:,:])**2,axis=2)).min(axis=1) if len(grid)<20000 else np.sqrt(np.mean(Zg**2,axis=1))
grid['ood_feature_distance']=ood
grid['collection_density_idw']=np.sum(st.n.values[idx]*w,axis=1)
def pct(a): return pd.Series(a).rank(pct=True).values
grid['unc_distance']=1-np.exp(-grid.dist_nearest_station_km/50)
grid['unc_ensemble']=np.clip(grid.uncertainty_ensemble_sd*2,0,1)
grid['unc_ood']=pct(ood)
grid['unc_density']=1-pct(np.log1p(grid.collection_density_idw))
grid['uncertainty_0_1']=np.clip(.05+.95*(.35*grid.unc_distance+.25*grid.unc_ensemble+.25*grid.unc_ood+.15*grid.unc_density),0,1)
grid['support_class']=pd.cut(grid.uncertainty_0_1,[0,.35,.6,.8,1],labels=['supported','moderate','weak','extrapolation_no_support'])
grid.to_csv(out+'/grid_continuous_risk.csv',index=False)
# maps
def mapplot(col,title,file,cmap='viridis',vmin=None,vmax=None,colorbar_label=None):
 fig,ax=plt.subplots(figsize=(10,8)); z=grid[col].values.reshape(LA.shape)
 im=ax.pcolormesh(LO,LA,z,shading='auto',cmap=cmap,vmin=vmin,vmax=vmax)
 ax.scatter(st.lon,st.lat,s=18,c='white',edgecolors='black',linewidths=.5,label='Stations')
 for b,g in st.groupby('body'): ax.scatter(g.lon,g.lat,s=8,label=b)
 ax.set_xlabel('Longitude');ax.set_ylabel('Latitude');ax.set_title(title);ax.legend(fontsize=7,loc='best');cb=fig.colorbar(im,ax=ax); cb.set_label(colorbar_label or title)
 fig.tight_layout();fig.savefig(out+'/'+file+'.png',dpi=300);fig.savefig(out+'/'+file+'.pdf');plt.close(fig)
mapplot('risk_masked','Continuous context-only fecal risk (masked >50 km from station)','map_continuous_risk','turbo',0,1,'Predicted probability of fecal coliforms >10,000 MPN/100 mL')
mapplot('uncertainty_ensemble_sd','Ensemble uncertainty (SD across models)','map_uncertainty','magma',colorbar_label='Standard deviation across models')
mapplot('dist_nearest_station_km','Distance to nearest station','map_distance_station','cividis',colorbar_label='Distance (km)')
mapplot('semicontinuous_nearest_station_risk','Semi-continuous nearest-station prevalence (Voronoi)','map_semicontinuous','turbo',0,1,'Observed prevalence at nearest station')
mapplot('risk_context_only','Continuous context-only risk: full-window extrapolation','map_continuous_risk_full_window','turbo',0,1,'Predicted probability of fecal coliforms >10,000 MPN/100 mL')
mapplot('uncertainty_0_1','Composite uncertainty (floor: measurement and temporal variability)','map_uncertainty_composite','magma',0,1,'Composite uncertainty (0-1)')
# uncertainty panel
fig,axs=plt.subplots(2,3,figsize=(15,10))
for ax,col,title in zip(axs.ravel(),['unc_distance','unc_ensemble','unc_ood','unc_density','uncertainty_0_1','dist_nearest_station_km'],['Distance to station','Ensemble disagreement','Out-of-domain features','Low collection density','Composite uncertainty 0-1','Distance to nearest station']):
 im=ax.pcolormesh(LO,LA,grid[col].values.reshape(LA.shape),shading='auto',cmap='magma',vmin=0,vmax=1 if col!='dist_nearest_station_km' else None);ax.scatter(st.lon,st.lat,s=10,c='white',edgecolors='black',linewidths=.4);ax.set_title(title);ax.set_xlabel('Longitude');ax.set_ylabel('Latitude');cb=fig.colorbar(im,ax=ax); cb.set_label('Distance (km)' if col=='dist_nearest_station_km' else 'Uncertainty component (0-1)')
fig.suptitle('Uncertainty components for the continuous risk surface',fontsize=15)
fig.tight_layout(rect=[0,0,1,.96]);fig.savefig(out+'/map_uncertainty_panel.png',dpi=300);fig.savefig(out+'/map_uncertainty_panel.pdf');plt.close(fig)
summary={'grid':[len(lat),len(lon),len(grid)],'features':feats,'validation':val.to_dict('records'),'masked_fraction':float(grid.mask_50km.mean()),'risk_range_masked':[float(grid.risk_masked.min()),float(grid.risk_masked.max())]}
json.dump(summary,open(out+'/summary.json','w'),indent=2)
print(val);print(summary['grid'],summary['masked_fraction'],summary['risk_range_masked'])
