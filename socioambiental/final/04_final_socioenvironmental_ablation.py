#!/usr/bin/env python3
"""Final Jalisco socioenvironmental layer join, ablation and justice allocation.
Inputs are the layer analytic/station tables produced by previous scripts.
No external download. Imputation/scaling are fitted inside each training fold.
"""
from pathlib import Path
import json, math, warnings
import numpy as np, pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
warnings.filterwarnings('ignore')
ROOT=Path(__file__).resolve().parents[1]; OUT=Path(__file__).resolve().parent

def key(df,lat='lat',lon='lon'):
    return list(zip(df[lat].round(6),df[lon].round(6)))

def load():
    base=pd.read_csv(ROOT/'analytic_table_climate.csv',parse_dates=['date'])
    base.insert(0,'row_id',range(len(base)))
    era=pd.read_csv(ROOT/'era5/analytic_table_era5.csv')
    land=pd.read_csv(ROOT/'landscape/analytic_table_landscape.csv')
    for name,d in [('era5',era),('landscape',land)]:
        assert len(d)==len(base)
        assert (d['station'].astype(str).values==base['station'].astype(str).values).all(),name
        assert (pd.to_datetime(d['date']).values==base['date'].values).all(),name
    df=base.copy()
    df=pd.concat([df,era[[c for c in era.columns if c.startswith('era_')]]],axis=1)
    landcols=[c for c in land.columns if c.startswith(('ndvi_','evi_','lst_','lc_'))]
    df=pd.concat([df,land[landcols]],axis=1)
    # station layers
    social=pd.read_csv(ROOT/'social/stations_social.csv'); social['_k']=key(social)
    infra=pd.read_csv(ROOT/'infrastructure_terrain/station_features.csv'); infra['_k']=key(infra,'latitud','longitud')
    pressure=pd.read_csv(ROOT/'pressure/station_pressure_all.csv')
    df['_k']=key(df)
    for prefix,tab,drop in [
        ('soc_',social,['lat','lon','station_keys','station_names','bodies','n_aliases']),
        ('inf_',infra,['station_coord_id','Clave','Descripción','Cuenca','latitud','longitud','claves','descriptions','n_aliases'])]:
        cols=[c for c in tab.columns if c not in drop and c!='_k']
        tab=tab[['_k']+cols].copy(); tab.columns=['_k']+[prefix+c for c in cols]
        df=df.merge(tab,on='_k',how='left',validate='many_to_one')
    pcols=[c for c in pressure.columns if c not in ['Clave','Descripción','Cuenca','lat','lon']]
    p=pressure[['Clave']+pcols].copy(); p.columns=['station']+['prs_'+c for c in pcols]
    p['station']=p['station'].astype(str); df['station']=df['station'].astype(str)
    df=df.merge(p,on='station',how='left',validate='many_to_one')
    # pH domain QC: values outside [0, 14] (one stored 848, Zapotlan LZ-04
    # 2014-10-03) are invalid measurements, set missing so probe eligibility
    # excludes the row. Defensible eligibility: probe4 3,647, core5 3,169.
    _ph=pd.to_numeric(df['ph'],errors='coerce')
    df['ph_out_of_domain']=(_ph.notna() & ~_ph.between(0,14))
    df.loc[df['ph_out_of_domain'],'ph']=np.nan
    print('pH outside [0,14] set missing:',int(df['ph_out_of_domain'].sum()),flush=True)
    # Justice/context composites. Population (a count, same unit) may fall back
    # across sources with a flag; IMN may not (see single-source note below).
    # CONAPO IMN near 0 = greater marginalization, near 1 = lower; vulnerability V = 1 - IMN.
    # A stored zero population with no census coverage is missing, never a real zero:
    # coverage flags decide when present, otherwise zero is treated as no coverage.
    def fallback_with_source(pairs, positive=False):
        s=pd.Series(np.nan,index=df.index,dtype=float); src=pd.Series(pd.NA,index=df.index,dtype='string')
        for c,label in pairs:
            if c not in df: continue
            v=pd.to_numeric(df[c],errors='coerce')
            cov_col=c.rsplit('_population',1)[0]+'_has_coverage' if '_population' in c else None
            if cov_col and cov_col in df:
                covered=df[cov_col].astype('boolean').fillna(False).astype(bool)
                valid=v.notna() & covered
            else:
                valid=v.notna() & (v>0 if positive else True)
            take=s.isna() & valid; s.loc[take]=v.loc[take]; src.loc[take]=label
        return s,src
    # Vulnerability V = 1 - IMN from a SINGLE CONAPO source (locality-area,
    # 5 km, population-weighted). AGEB and locality IMN are different indices
    # (indicators, universes, grade cutoffs); a fallback AGEB -> locality mix
    # placed all 9 no-AGEB stations at the top of V by scale construction
    # (AGEB V 0.046-0.076 vs locality-area V 0.103-0.207, disjoint ranges).
    # Locality-area covers all 50 inventory coordinates, so no fallback is
    # needed; a missing value would stay missing, never borrow another scale.
    imn=pd.to_numeric(df['soc_locality_area_buffer5km_imn_popweighted'],errors='coerce')
    df['imn_5km_source']=pd.Series('locality_area',index=df.index,dtype='string').where(imn.notna())
    df['imn_5km']=imn; df['vulnerability_5km']=1-imn
    df['population_5km'],df['population_5km_source']=fallback_with_source([('soc_ageb_buffer5km_population_areal','ageb'),('soc_locality_area_buffer5km_population_areal','locality_area'),('soc_locality_buffer5km_population_centroid','locality_points')],positive=True)
    # Population x V is a marginalization-adjusted weight, not a count of vulnerable inhabitants.
    df['marginalization_adjusted_population_weight_5km']=df['population_5km']*df['vulnerability_5km']
    df['log1p_population_5km']=np.log1p(df['population_5km'].clip(lower=0))
    df['log1p_marginalization_adjusted_population_weight_5km']=np.log1p(df['marginalization_adjusted_population_weight_5km'].clip(lower=0))
    # log transforms for skewed nonnegative context variables used below
    skewed=['prs_repda_discharge_n_3km','prs_repda_discharge_n_10km','prs_repda_discharge_nearest_km',
    'prs_ptar_operating_n_10km','prs_ptar_out_n_10km','prs_ptar_operating_operating_lps_sum_10km',
    'prs_repda_surface_n_10km','prs_repda_groundwater_n_10km','prs_hydrorivers_upland_skm','prs_hydrorivers_dis_av_cms',
    'prs_sih_dam_nearest_km','prs_viirs_2023_mean_5km','inf_road_nearest_m','inf_major_road_nearest_m',
    'inf_settlement_nearest_m','inf_wastewater_nearest_m','inf_drinking_water_nearest_m','inf_health_nearest_m',
    'soc_nearest_locality_distance_m']
    for c in skewed:
        if c in df: df['log1p_'+c]=np.log1p(pd.to_numeric(df[c],errors='coerce').clip(lower=0))
    return df

LAYERS={
 'month':['month_sin','month_cos'],
 'nasa':['precip_sum_3d','precip_sum_7d','precip_sum_30d','precip_api30','dry_days_before'],
 'era5':['era_precip_sum_3d','era_precip_sum_7d','era_precip_sum_30d','era_precip_api30','era_soil_7_28_mean_7d','era_precip_minus_et0_30d'],
 'modis':['ndvi_mean90_3000m','evi_mean90_3000m','lst_day_c_mean90_3000m','lst_night_c_mean90_3000m','ndvi_latest_3000m'],
 'landcover':['lc_crop_3000m','lc_built_3000m','lc_tree_3000m','lc_water_3000m','lc_grass_3000m','lc_bare_3000m'],
 'social':['vulnerability_5km','log1p_population_5km','soc_ageb_buffer5km_pct_no_water_popweighted','soc_ageb_buffer5km_pct_no_drainage_toilet_popweighted','soc_ageb_buffer5km_pct_no_health_popweighted','soc_ageb_buffer5km_pct_no_basic_education_popweighted','log1p_soc_nearest_locality_distance_m'],
 'pressure':['log1p_prs_repda_discharge_n_3km','log1p_prs_repda_discharge_n_10km','log1p_prs_repda_discharge_nearest_km','log1p_prs_ptar_operating_n_10km','log1p_prs_ptar_out_n_10km','log1p_prs_ptar_operating_operating_lps_sum_10km','log1p_prs_repda_surface_n_10km','log1p_prs_repda_groundwater_n_10km','log1p_prs_hydrorivers_upland_skm','log1p_prs_hydrorivers_dis_av_cms','prs_hydrorivers_ord_stra','log1p_prs_viirs_2023_mean_5km'],
 'infrastructure':['inf_road_density_km_km2_3000m','log1p_inf_major_road_nearest_m','log1p_inf_settlement_nearest_m','inf_settlement_count_5000m','log1p_inf_wastewater_nearest_m','inf_wastewater_count_5000m','inf_industrial_area_fraction_3000m','inf_urban_landuse_area_fraction_3000m','log1p_inf_drinking_water_nearest_m','log1p_inf_health_nearest_m'],
 'terrain':['inf_srtm30_elevation_m','inf_srtm30_slope_deg_90m','inf_srtm30_relief_1000m','inf_srtm30_elev_std_1000m'],
}
LAYERS['landscape']=LAYERS['modis']+LAYERS['landcover']
LAYERS['infra_terrain']=LAYERS['infrastructure']+LAYERS['terrain']
PROBES={'probe4':['temp','ph','do','ec_log'],'core5':['temp','ph','do','ec_log','turb_log1p']}

def configs(probe):
    b=PROBES[probe]; out={'probe':b}
    for k in ['month','nasa','era5','modis','landcover','landscape','social','pressure','infrastructure','terrain','infra_terrain']:
        out['probe+'+k]=b+LAYERS[k]
    out.update({
      'probe+nasa+era5':b+LAYERS['nasa']+LAYERS['era5'],
      'probe+dynamic':b+LAYERS['month']+LAYERS['nasa']+LAYERS['era5']+LAYERS['modis'],
      'probe+dynamic+landscape':b+LAYERS['month']+LAYERS['nasa']+LAYERS['era5']+LAYERS['landscape'],
      'probe+static_context':b+LAYERS['landcover']+LAYERS['social']+LAYERS['pressure']+LAYERS['infra_terrain'],
      'probe+full_reduced':b+LAYERS['month']+LAYERS['nasa']+LAYERS['era5']+LAYERS['landscape']+LAYERS['social']+LAYERS['pressure']+LAYERS['infra_terrain'],
      'context_only_full':LAYERS['month']+LAYERS['nasa']+LAYERS['era5']+LAYERS['landscape']+LAYERS['social']+LAYERS['pressure']+LAYERS['infra_terrain'],
      'social_only':LAYERS['social'],
      'pressure_only':LAYERS['pressure'],
    })
    return out

def model(name):
    if name=='logistic': return Pipeline([('imp',SimpleImputer(strategy='median')),('sc',StandardScaler()),('clf',LogisticRegression(C=1,max_iter=500))])
    return Pipeline([('imp',SimpleImputer(strategy='median')),('clf',HistGradientBoostingClassifier(max_iter=100,learning_rate=.08,max_leaf_nodes=15,min_samples_leaf=20,l2_regularization=.1,max_bins=128,random_state=42))])

def capture(y,p,frac=.3):
    k=max(1,int(math.ceil(frac*len(y)))); idx=np.argsort(-p)[:k]
    return float(y[idx].sum()/y.sum()) if y.sum() else np.nan

DF=None
def one(task):
    probe,scenario,body,cfg,cols,mname,tr_idx,te_idx=task; df=DF; tr=df.loc[tr_idx]; te=df.loc[te_idx]
    m=model(mname); m.fit(tr[cols].astype(float),tr.y.astype(int)); p=m.predict_proba(te[cols].astype(float))[:,1]; y=te.y.astype(int).values
    row=dict(probe=probe,scenario=scenario,held_body=body,config=cfg,model=mname,n_train=len(tr),n_test=len(te),prevalence=y.mean(),n_features=len(cols),auc=roc_auc_score(y,p),ap=average_precision_score(y,p),brier=brier_score_loss(y,p),capture30=capture(y,p))
    q=None
    if cfg in ['probe','probe+nasa','probe+dynamic','probe+full_reduced','context_only_full']:
        q=te[['row_id','date','station','body','y','vulnerability_5km','population_5km','marginalization_adjusted_population_weight_5km']].copy();q['probe']=probe;q['scenario']=scenario;q['config']=cfg;q['model']=mname;q['p']=p
    return row,q

def run(df):
    global DF; DF=df; tasks=[]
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
    res=Parallel(n_jobs=3,backend='loky',verbose=10)(delayed(one)(t) for t in tasks)
    return pd.DataFrame([r for r,q in res]),pd.concat([q for r,q in res if q is not None],ignore_index=True)

def justice(pred):
    out=[]; frontier=[]
    for (probe,scenario,cfg,mname),g in pred.groupby(['probe','scenario','config','model']):
        g=g.dropna(subset=['vulnerability_5km']).copy()
        if len(g)<50: continue
        # descriptive terciles over evaluated rows of single-source V; allocation
        # ranks p and V by percentile within body (transductive batch rule, declared)
        g['vulnerability_tertile']=pd.qcut(g.vulnerability_5km,3,labels=['low','middle','high'],duplicates='drop')
        # within held-body 30% budget, the operationally comparable allocation
        for alpha in [1,.75,.5,.25,0]:
            selected=np.zeros(len(g),bool)
            # percentile ranks within body
            pr=g.groupby('body')['p'].rank(pct=True); vr=g.groupby('body')['vulnerability_5km'].rank(pct=True)
            score=alpha*pr+(1-alpha)*vr
            for body,idx in g.groupby('body').groups.items():
                pos=np.where(g.index.isin(idx))[0]; k=max(1,int(math.ceil(.3*len(pos))))
                chosen=pos[np.argsort(-score.iloc[pos].values)[:k]]; selected[chosen]=True
            gg=g.copy(); gg['selected']=selected
            ev=gg.y.sum(); cap=gg.loc[selected,'y'].sum()/ev if ev else np.nan
            popw=np.nansum(gg.loc[selected,'y']*gg.loc[selected,'population_5km'])/np.nansum(gg.y*gg.population_5km)
            vulw=np.nansum(gg.loc[selected,'y']*gg.loc[selected,'marginalization_adjusted_population_weight_5km'])/np.nansum(gg.y*gg.marginalization_adjusted_population_weight_5km)
            by={}
            for t in ['low','middle','high']:
                s=gg[gg.vulnerability_tertile==t]; by[t]=dict(selection_rate=float(s.selected.mean()),event_capture=float(s.loc[s.selected,'y'].sum()/s.y.sum()) if s.y.sum() else np.nan,missed_events=int(s.loc[~s.selected,'y'].sum()),events=int(s.y.sum()),n=int(len(s)))
            frontier.append(dict(probe=probe,scenario=scenario,config=cfg,model=mname,alpha_risk=alpha,n=len(gg),capture30_within_body=cap,population_weighted_capture=popw,marginalization_adjusted_population_weighted_capture=vulw,
                high_vuln_capture=by['high']['event_capture'],high_vuln_selection_rate=by['high']['selection_rate'],low_vuln_capture=by['low']['event_capture'],
                low_vuln_selection_rate=by['low']['selection_rate'],middle_vuln_capture=by['middle']['event_capture'],middle_vuln_selection_rate=by['middle']['selection_rate'],
                min_tertile_selection_rate=min(by[t]['selection_rate'] for t in by),
                selection_gap_max_min=max(by[t]['selection_rate'] for t in by)-min(by[t]['selection_rate'] for t in by)))
            if alpha==1:
                for t,v in by.items(): out.append(dict(probe=probe,scenario=scenario,config=cfg,model=mname,vulnerability_tertile=t,**v,overall_capture30=cap,population_weighted_capture=popw,marginalization_adjusted_population_weighted_capture=vulw))
    return pd.DataFrame(out),pd.DataFrame(frontier)

def figure(macro,front):
    try:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        sel=['probe','probe+nasa','probe+era5','probe+landscape','probe+social','probe+pressure','probe+infra_terrain','probe+dynamic','probe+full_reduced','context_only_full']
        d=macro[(macro.scenario=='body_new')&macro.config.isin(sel)]
        fig,axes=plt.subplots(1,3,figsize=(15,5),constrained_layout=True)
        for ax,probe in zip(axes[:2],['probe4','core5']):
            x=d[d.probe==probe].pivot(index='config',columns='model',values='auc').reindex(sel)
            labels={'probe':'Probe only','probe+nasa':'Probe + NASA POWER','probe+era5':'Probe + ERA5','probe+landscape':'Probe + landscape','probe+social':'Probe + social','probe+pressure':'Probe + pressure','probe+infra_terrain':'Probe + infrastructure/terrain','probe+dynamic':'Probe + dynamic context','probe+full_reduced':'Probe + full reduced context','context_only_full':'Context only'}
            x.index=[labels.get(i,i) for i in x.index]; x.columns=[str(c).upper() if str(c)=='hgb' else str(c).title() for c in x.columns]
            x.plot.bar(ax=ax); ax.set_title(probe+' transfer to a new water body'); ax.set_xlabel('Feature set'); ax.set_ylabel('Mean AUC across held-out water bodies'); ax.set_ylim(.45,.85); ax.tick_params(axis='x',rotation=55,labelsize=7); ax.legend(title='Model',fontsize=8)
        f=front[(front.probe=='core5')&(front.scenario=='body_new')&(front.config=='probe+dynamic')&(front.model=='hgb')].sort_values('alpha_risk')
        if len(f): axes[2].plot(f.high_vuln_capture,f.capture30_within_body,'o-'); 
        for _,r in f.iterrows(): axes[2].annotate(str(r.alpha_risk),(r.high_vuln_capture,r.capture30_within_body),fontsize=8)
        axes[2].set_xlabel('Event capture in the high-vulnerability tertile');axes[2].set_ylabel('Overall event capture with a 30% budget');axes[2].set_title('Efficiency-equity frontier\ncore5 dynamic HGB; labels show alpha (risk weight)')
        fig.suptitle('Socio-environmental feature ablation and equitable allocation',fontsize=14)
        fig.savefig(OUT/'final_ablation_frontier.png',dpi=200); fig.savefig(OUT/'final_ablation_frontier.pdf')
    except Exception as e: print('figure failed',e)

def main():
    df=load(); df.to_csv(OUT/'analytic_table_all_layers.csv',index=False)
    coverage=[]
    groups={'nasa':LAYERS['nasa'],'era5':LAYERS['era5'],'modis':LAYERS['modis'],'landcover':LAYERS['landcover'],'social':LAYERS['social'],'pressure':LAYERS['pressure'],'infrastructure':LAYERS['infrastructure'],'terrain':LAYERS['terrain']}
    for k,cols in groups.items():
        coverage.append(dict(layer=k,n_features=len(cols),mean_nonmissing=float(df[cols].notna().mean().mean()),min_nonmissing=float(df[cols].notna().mean().min()),features=';'.join(cols)))
    pd.DataFrame(coverage).to_csv(OUT/'layer_coverage.csv',index=False)
    per,pred=run(df); per.to_csv(OUT/'ablation_per_fold.csv',index=False); pred.to_csv(OUT/'oof_predictions_selected_configs.csv',index=False)
    macro=per.groupby(['probe','scenario','config','model'],as_index=False).agg(folds=('held_body','nunique'),n_test=('n_test','sum'),auc=('auc','mean'),ap=('ap','mean'),brier=('brier','mean'),capture30=('capture30','mean'),auc_sd=('auc','std'),n_features=('n_features','first'))
    macro=macro.sort_values(['probe','scenario','model','auc'],ascending=[True,True,True,False]); macro.to_csv(OUT/'ablation_macro.csv',index=False)
    just,front=justice(pred); just.to_csv(OUT/'justice_by_vulnerability.csv',index=False); front.to_csv(OUT/'efficiency_equity_frontier.csv',index=False)
    figure(macro,front)
    summary=dict(rows=int(len(df)),columns=int(len(df.columns)),bodies=sorted(df.body.unique().tolist()),date_min=str(df.date.min().date()),date_max=str(df.date.max().date()),
      eligible={p:int((df.y.notna()&df['ph'].between(0,14)&df[c].notna().all(axis=1)).sum()) for p,c in PROBES.items()},ph_out_of_domain_excluded=int(df['ph_out_of_domain'].sum()),vulnerability_source='locality_area IMN 5km single source, V=1-IMN',layers={k:v for k,v in LAYERS.items()},coverage=coverage,
      best_macro=macro.sort_values('auc',ascending=False).head(20).to_dict('records'))
    (OUT/'final_results.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False,default=str))
    print(macro.to_string(index=False)); print('\nFRONTIER core5 dynamic hgb'); print(front[(front.probe=='core5')&(front.config=='probe+dynamic')].to_string(index=False))
if __name__=='__main__': main()
