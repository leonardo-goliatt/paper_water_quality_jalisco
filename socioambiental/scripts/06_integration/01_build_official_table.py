#!/usr/bin/env python3
"""Join frozen source tables, apply canonical correction, and seal official CSV."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, TABLE, output
from pipeline.contract import write_official
from pipeline.modeling import LAYERS
import json
import numpy as np
import pandas as pd
def key(df,lat='lat',lon='lon'):
    return list(zip(df[lat].round(6),df[lon].round(6)))

def load():
    base=pd.read_csv(ROOT/'analytic_table_climate.csv',parse_dates=['date'],dtype={'station':str})
    base.insert(0,'row_id',range(len(base)))
    if base.duplicated(['station','date']).any():
        raise ValueError('ERA5/MODIS layer keys (station,date) not unique in climate input')
    df=base.copy()
    for name,rel,prefix in [('era5','era5/analytic_table_era5.csv',('era_',)),
                            ('landscape','landscape/analytic_table_landscape.csv',('ndvi_','evi_','lst_','lc_'))]:
        layer=pd.read_csv(ROOT/rel,parse_dates=['date'],dtype={'station':str})
        keys=['station','date']
        if layer.duplicated(keys).any():
            raise ValueError(f'Duplicate {name} keys')
        check=base[keys].merge(layer[keys],on=keys,how='outer',indicator=True,validate='one_to_one')
        if not check['_merge'].eq('both').all():
            raise ValueError(f'{name} station/date keys do not match climate observations')
        cols=[c for c in layer if c.startswith(prefix)]
        df=df.merge(layer[keys+cols],on=keys,how='left',validate='one_to_one',sort=False)
    # station layers
    social=pd.read_csv(ROOT/'social/stations_social.csv'); social['_k']=key(social)
    infra=pd.read_csv(ROOT/'infrastructure_terrain/station_features.csv'); infra['_k']=key(infra,'latitud','longitud')
    pressure=pd.read_csv(ROOT/'pressure/station_pressure_features.csv',dtype={'Clave':str})
    soil=pd.read_csv(ROOT/'pressure/station_soil_nightlights.csv',dtype={'Clave':str})
    extra=[c for c in soil if c!='Clave' and c not in pressure]
    pressure=pressure.merge(soil[['Clave']+extra],on='Clave',how='left',validate='one_to_one')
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
    # Canonical outcome and measurement QC, applied even to old cached snapshots.
    df['cf']=pd.to_numeric(df['cf'],errors='coerce')
    df['y']=(df.cf>10000).astype(float).where(df.cf.notna())
    for c,minimum,strict in [('ec',0,True),('do',0,False),('turb',0,False)]:
        v=pd.to_numeric(df[c],errors='coerce'); df[c]=v.where(v>minimum if strict else v>=minimum)
    df['ec_log']=np.log10(df.ec); df['turb_log1p']=np.log1p(df.turb)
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

def main():
    df=load()
    info=write_official(df,TABLE)
    groups=['nasa','era5','modis','landcover','social','pressure','infrastructure','terrain']
    coverage=[]
    for k in groups:
        cols=LAYERS[k]
        coverage.append(dict(layer=k,n_features=len(cols),mean_nonmissing=float(df[cols].notna().mean().mean()),min_nonmissing=float(df[cols].notna().mean().min()),features=';'.join(cols)))
    pd.DataFrame(coverage).to_csv(output('final')/'layer_coverage.csv',index=False)
    print(json.dumps({k:info[k] for k in ['rows','missing_outcome','eligible','sha256']},indent=2))
if __name__=='__main__': main()
