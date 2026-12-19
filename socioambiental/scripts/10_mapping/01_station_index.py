"""Station priority index map from risk, population, vulnerability and monitoring.

Inputs: official table and social/stations_social.csv. Population fallback
order matches integration: AGEB areal, locality-area areal, locality
centroid, with source recorded per station. Outputs inside the run
directory under justice_map.
"""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
from pipeline.contract import read_official, read_oof
import pandas as pd, numpy as np, json
from pathlib import Path
import warnings; warnings.filterwarnings('ignore',message='Unable to import Axes3D.*')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
base=ROOT; out=output('justice_map')
a=read_official(TABLE)
# Recompute outcome from cf: cached tables may store y=0 where fecal
# coliforms are missing; missing stays missing, never a negative.
if 'cf' in a:
 _cf=pd.to_numeric(a['cf'],errors='coerce'); a['y']=(_cf>10000).astype(float).where(_cf.notna())
s=pd.read_csv(base/'social/stations_social.csv')
# observed risk per coordinate, shrinkage to body prevalence with prior strength 20
g=a.groupby(['lat','lon','body']).agg(n=('y','count'),events=('y','sum'),first_date=('date','min'),last_date=('date','max'),campaigns=('date','nunique')).reset_index()
body=a.groupby('body').y.mean().rename('body_prevalence'); g=g.join(body,on='body')
g['risk_raw']=g.events/g.n
g['risk_shrunk']=(g.events+20*g.body_prevalence)/(g.n+20)
g['years']=(g.last_date-g.first_date).dt.days/365.25+1/12
g['samples_per_year']=g.n/g.years
g['recency_years']=(a.date.max()-g.last_date).dt.days/365.25
# merge social (round coords)
for d in [g,s]:
 d['lat_r']=d.lat.round(6); d['lon_r']=d.lon.round(6)
m=s.merge(g,on=['lat_r','lon_r'],how='left',suffixes=('','_g'))
# two inventory coordinates have no analytic samples: body prevalence risk, maximal monitoring deficit
m['body']=m['body'].fillna(m['bodies'])
for c in ['n','events','campaigns']: m[c]=m[c].fillna(0)
m['samples_per_year']=m['samples_per_year'].fillna(0); m['recency_years']=m['recency_years'].fillna(m['recency_years'].max()+1)
_bp=a.groupby('body').y.mean().to_dict()
_bp.update({'Laguna de Cajititlán':_bp.get('cajititlan'),'Laguna de Zapotlán':_bp.get('zapotlan'),'Río Santiago':_bp.get('santiago'),'Río Verde':_bp.get('verde'),'Río Zula-Lerma':_bp.get('zula_lerma')})
m['body_prevalence']=m['body_prevalence'].fillna(m['bodies'].map(_bp)); m['risk_shrunk']=m['risk_shrunk'].fillna(m['body_prevalence']); m['risk_raw']=m['risk_raw'].fillna(m['body_prevalence'])
assert len(m)==50, len(m)
# Zero stored population without census coverage is missing; explicit source order with flag.
def _pop(col,cov):
 v=pd.to_numeric(m[col],errors='coerce')
 return v.where(m[cov].astype('boolean').fillna(False).astype(bool)) if cov in m else v.where(v>0)
_pops=[(_pop('ageb_buffer5km_population_areal','ageb_buffer5km_has_coverage'),'ageb'),(_pop('locality_area_buffer5km_population_areal','locality_area_buffer5km_has_coverage'),'locality_area'),(_pop('locality_buffer5km_population_centroid','locality_buffer5km_has_coverage'),'locality_points')]  # same fallback order as integration
m['population_5km']=_pops[0][0].fillna(_pops[1][0]).fillna(_pops[2][0])
m['population_5km_source']=np.select([_pops[0][0].notna(),_pops[1][0].notna(),_pops[2][0].notna()],[x[1] for x in _pops],default=pd.NA)
# vulnerability: 1-IMN (IMN near 1 = lower marginalization) + deprivation, percentile ranks
def pct(x): return x.rank(pct=True)
# Single-source V (locality-area IMN, all 50 coordinates). No AGEB/locality
# fallback: the two IMN scales are different indices and mixing them puts
# no-AGEB stations at the top of V by construction.
_imn=pd.to_numeric(m['locality_area_buffer5km_imn_popweighted'],errors='coerce')
m['vulnerability_source']=pd.Series('locality_area',index=m.index,dtype='string').where(_imn.notna())
m['vuln_marginacion_raw']=1-_imn  # V = 1 - IMN; IMN near 0 = greater marginalization
m['vuln_no_water_raw']=m['locality_area_buffer5km_pct_households_no_water']
m['vuln_no_drainage_raw']=m['locality_area_buffer5km_pct_households_no_drainage']
for c in ['vuln_marginacion_raw','vuln_no_water_raw','vuln_no_drainage_raw']:
 m[c+'_pct']=pct(m[c].fillna(m[c].median()))
m['component_vulnerability']=m[['vuln_marginacion_raw_pct','vuln_no_water_raw_pct','vuln_no_drainage_raw_pct']].mean(axis=1)
m['component_risk']=pct(m.risk_shrunk)
m['component_population']=pct(np.log1p(m.population_5km))
# monitoring deficit: low samples/year + old last sample + few campaigns
m['component_monitoring_deficit']=(pct(-m.samples_per_year)+pct(m.recency_years)+pct(-m.campaigns))/3
for c in ['component_vulnerability','component_risk','component_population','component_monitoring_deficit']: m[c]=m[c].fillna(m[c].median())
weights={'component_risk':.35,'component_population':.25,'component_vulnerability':.25,'component_monitoring_deficit':.15}
m['justice_priority_index']=sum(m[k]*w for k,w in weights.items())*100
# sensitivity scenarios
scen={'equal':[.25,.25,.25,.25],'risk_heavy':[.55,.15,.15,.15],'equity_heavy':[.2,.2,.45,.15],'population_heavy':[.25,.45,.15,.15],'monitoring_heavy':[.25,.2,.2,.35]}
cols=list(weights)
for name,w in scen.items():
 m['index_'+name]=sum(m[c]*wi for c,wi in zip(cols,w))*100
 m['rank_'+name]=m['index_'+name].rank(ascending=False,method='min').astype(int)
m['rank']=m.justice_priority_index.rank(ascending=False,method='min').astype(int)
m=m.sort_values('rank')
keep=['rank','station_keys','station_names','bodies','lat','lon','n','events','risk_raw','risk_shrunk','body_prevalence','population_5km','population_5km_source','vulnerability_source','vuln_marginacion_raw','vuln_no_water_raw','vuln_no_drainage_raw','samples_per_year','campaigns','first_date','last_date','recency_years']+cols+['justice_priority_index']+[c for c in m if c.startswith(('index_','rank_'))]
m[keep].to_csv(out/'justice_index_stations.csv',index=False)
body_sum=m.groupby('bodies').agg(stations=('rank','size'),median_index=('justice_priority_index','median'),mean_index=('justice_priority_index','mean'),median_risk=('risk_shrunk','median'),median_population_5km=('population_5km','median'),median_vulnerability=('component_vulnerability','median'),median_monitoring_deficit=('component_monitoring_deficit','median')).reset_index().sort_values('median_index',ascending=False)
body_sum.to_csv(out/'justice_index_by_body.csv',index=False)
# sensitivity correlations
sens=pd.DataFrame({k:m['index_'+k].corr(m.justice_priority_index,method='spearman') for k in scen},index=['spearman_vs_base']).T
sens['top10_overlap']=[len(set(m.nsmallest(10,'rank_'+k).station_keys)&set(m.nsmallest(10,'rank').station_keys)) for k in scen]
sens.to_csv(out/'weight_sensitivity.csv')
# map: overview + insets by body using scatter, size population, color index
fig,axes=plt.subplots(2,3,figsize=(15,9)); axes=axes.ravel()
def plot(ax,d,title):
 sc=ax.scatter(d.lon,d.lat,c=d.justice_priority_index,s=60+420*np.sqrt(d.population_5km.fillna(0))/np.sqrt(m.population_5km.max()),cmap='YlOrRd',vmin=0,vmax=100,edgecolor='black',linewidth=.5)
 for _,r in d.nsmallest(min(3,len(d)),'rank').iterrows(): ax.annotate(str(int(r['rank'])),(r.lon,r.lat),fontsize=7,xytext=(3,3),textcoords='offset points')
 ax.set_title(title,fontsize=10); ax.set_xlabel('Longitude'); ax.set_ylabel('Latitude'); ax.grid(alpha=.25); ax.ticklabel_format(useOffset=False)
 return sc
sc=plot(axes[0],m,'All stations (labels: top ranks)')
for ax,(b,d) in zip(axes[1:],m.groupby('bodies')): plot(ax,d,b)
fig.colorbar(sc,ax=axes,label='Socio-environmental water vulnerability index (0-100)',shrink=.85)
fig.suptitle('Jalisco socio-environmental water vulnerability index by station\nColor = index; size = population within 5 km; higher values indicate monitoring priority',fontsize=13)
fig.tight_layout(rect=[0,0,.94,.94])
fig.savefig(out/'justice_index_map.png',dpi=220); fig.savefig(out/'justice_index_map.pdf')
# component chart top 15 stacked contributions
top=m.head(15).iloc[::-1]
fig,ax=plt.subplots(figsize=(11,7)); left=np.zeros(len(top))
labels={'component_risk':'Risk 35%','component_population':'Population 25%','component_vulnerability':'Vulnerability 25%','component_monitoring_deficit':'Monitoring deficit 15%'}
for c,w in weights.items():
 v=top[c]*w*100; ax.barh(top.station_keys+' | '+top.bodies.str.replace('Laguna de ','').str.replace('Río ',''),v,left=left,label=labels[c]); left+=v
ax.set_xlabel('Index points'); ax.legend(ncol=2); ax.grid(axis='x',alpha=.25); ax.set_title('Top 15 socio-environmental water vulnerability stations: component contributions')
fig.tight_layout(); fig.savefig(out/'justice_index_top15_components.png',dpi=220); fig.savefig(out/'justice_index_top15_components.pdf')
summary={'stations':len(m),'samples':int(m.n.sum()),'events':int(m.events.sum()),'weights':weights,'top10':m.head(10)[['rank','station_keys','bodies','justice_priority_index']].to_dict('records'),'sensitivity':sens.reset_index().to_dict('records')}
(out/'justice_index_summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False,default=str))
print(m.head(15)[['rank','station_keys','bodies','risk_shrunk','population_5km','component_vulnerability','component_monitoring_deficit','justice_priority_index']].to_string(index=False))
print(body_sum); print(sens)
# component multipanel, identical geographic extent
fig,axes=plt.subplots(2,3,figsize=(16,10)); axes=axes.ravel()
panels=[('component_risk','Risk component\nobserved prevalence, shrunk','Reds'),('component_population','Exposed population component\nlog population, 5 km','Blues'),('component_vulnerability','Vulnerability component\nCONAPO/INEGI','Purples'),('component_monitoring_deficit','Monitoring deficit component\nfrequency, recency, campaigns','Oranges'),('justice_priority_index','Final socio-environmental water vulnerability index\n0-100','YlOrRd')]
extent=(m.lon.min()-.08,m.lon.max()+.08,m.lat.min()-.08,m.lat.max()+.08)
for ax,(col,title,cmap) in zip(axes,panels):
 vals=m[col]/100 if col=='justice_priority_index' else m[col]
 sc=ax.scatter(m.lon,m.lat,c=vals,s=90,cmap=cmap,vmin=0,vmax=1,edgecolor='black',linewidth=.5)
 ax.set_xlim(extent[0],extent[1]); ax.set_ylim(extent[2],extent[3]); ax.set_title(title); ax.set_xlabel('Longitude'); ax.set_ylabel('Latitude'); ax.grid(alpha=.25); ax.ticklabel_format(useOffset=False)
 fig.colorbar(sc,ax=ax,shrink=.8,label='Percentile component' if col!='justice_priority_index' else 'Index / 100')
axes[5].axis('off'); axes[5].text(0,.75,'Weights\nRisk 35%\nPopulation 25%\nVulnerability 25%\nMonitoring deficit 15%\n\nEach component is a percentile\nrank across 50 coordinates.\nHigher value = higher priority.',fontsize=13,va='top')
fig.suptitle('Jalisco socio-environmental water vulnerability index: components and final index',fontsize=15)
fig.tight_layout(rect=[0,0,1,.96]); fig.savefig(out/'justice_index_components_map.png',dpi=220); fig.savefig(out/'justice_index_components_map.pdf')
