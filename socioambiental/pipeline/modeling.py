"""Canonical configurations and estimator definitions (fold-local preprocessing)."""
import math
import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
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
      'month_only':LAYERS['month'],
      'hydroclimate_only':LAYERS['month']+LAYERS['nasa']+LAYERS['era5'],
      'social_only':LAYERS['social'],
      'pressure_only':LAYERS['pressure'],
    })
    return out

def model(name):
    if name=='logistic': return Pipeline([('imp',SimpleImputer(strategy='median')),('sc',StandardScaler()),('clf',LogisticRegression(C=1,max_iter=500))])
    return Pipeline([('imp',SimpleImputer(strategy='median')),('clf',HistGradientBoostingClassifier(max_iter=100,learning_rate=.08,max_leaf_nodes=15,min_samples_leaf=20,l2_regularization=.1,max_bins=128,random_state=42))])

def capture(y,p,frac=.3):
    """Expected capture with uniform random tie-breaking; retrospective per-fold ceil budget."""
    y=np.asarray(y,float); p=np.asarray(p,float)
    if not len(y) or not y.sum(): return np.nan
    k=min(len(y),max(1,int(math.ceil(frac*len(y)))))
    s=np.where(np.isnan(p),-np.inf,p)
    threshold=np.sort(s)[::-1][k-1]
    above=s>threshold; tied=s==threshold
    return float((y[above].sum()+(k-above.sum())*y[tied].mean())/y.sum())
