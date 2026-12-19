#!/usr/bin/env python3
"""Grouped permutation importance by socio-environmental block (no SHAP).

A single model is trained per held-out water body on all curated blocks
(the reduced layer definitions of 04_final_socioenvironmental_ablation.py,
with NASA POWER split into antecedent rain and remaining climate). Each
block is permuted jointly in the held-out body (rows shuffled together,
preserving within-block correlation), and the drop in macro AUC and in
normalized 30%-budget capture is measured. Confidence intervals come from
a campaign (body x date) block bootstrap over the pooled out-of-fold rows.
Variable-level permutation is reported only inside the rain and probe
blocks. Correlated variables share credit; block importance is the main
reading, variable ranking is descriptive.
"""
import argparse, json, math, time, warnings
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
warnings.filterwarnings('ignore')
ROOT = Path(__file__).resolve().parent

BLOCKS = {
 'probe': [],  # filled per probe set
 'rain_nasa': ['precip_sum_1d','precip_sum_3d','precip_sum_7d','precip_sum_14d',
               'precip_sum_30d','precip_sum_90d','precip_max_7d','precip_max_30d',
               'precip_api30','dry_days_before'],
 'climate_nasa': ['t2m_mean_7d','t2m_mean_30d','rh2m_mean_7d','rh2m_mean_30d',
                  'ws2m_mean_7d','ws2m_mean_30d','rad_mean_7d','rad_mean_30d',
                  'ps_mean_7d','ps_mean_30d'],
 'era5': ['era_precip_sum_3d','era_precip_sum_7d','era_precip_sum_30d','era_precip_api30',
          'era_soil_7_28_mean_7d','era_precip_minus_et0_30d'],
 'modis_qa': ['ndvi_mean90_3000m','evi_mean90_3000m','lst_day_c_mean90_3000m',
              'lst_night_c_mean90_3000m','ndvi_latest_3000m'],
 'worldcover': ['lc_crop_3000m','lc_built_3000m','lc_tree_3000m','lc_water_3000m',
                'lc_grass_3000m','lc_bare_3000m'],
 'social': ['vulnerability_5km','log1p_population_5km',
            'soc_ageb_buffer5km_pct_no_water_popweighted',
            'soc_ageb_buffer5km_pct_no_drainage_toilet_popweighted',
            'soc_ageb_buffer5km_pct_no_health_popweighted',
            'soc_ageb_buffer5km_pct_no_basic_education_popweighted',
            'log1p_soc_nearest_locality_distance_m'],
 'pressure': ['log1p_prs_repda_discharge_n_3km','log1p_prs_repda_discharge_n_10km',
              'log1p_prs_repda_discharge_nearest_km','log1p_prs_ptar_operating_n_10km',
              'log1p_prs_ptar_out_n_10km','log1p_prs_ptar_operating_operating_lps_sum_10km',
              'log1p_prs_repda_surface_n_10km','log1p_prs_repda_groundwater_n_10km',
              'log1p_prs_hydrorivers_upland_skm','log1p_prs_hydrorivers_dis_av_cms',
              'prs_hydrorivers_ord_stra','log1p_prs_viirs_2023_mean_5km'],
 'infrastructure_terrain': ['inf_road_density_km_km2_3000m','log1p_inf_major_road_nearest_m',
              'log1p_inf_settlement_nearest_m','inf_settlement_count_5000m',
              'log1p_inf_wastewater_nearest_m','inf_wastewater_count_5000m',
              'inf_industrial_area_fraction_3000m','inf_urban_landuse_area_fraction_3000m',
              'log1p_inf_drinking_water_nearest_m','log1p_inf_health_nearest_m',
              'inf_srtm30_elevation_m','inf_srtm30_slope_deg_90m',
              'inf_srtm30_relief_1000m','inf_srtm30_elev_std_1000m'],
 'calendar': ['month_sin','month_cos'],
}
LABELS = {'probe':'Probe','rain_nasa':'Antecedent rain (NASA POWER)',
 'climate_nasa':'Remaining climate (NASA POWER)','era5':'ERA5',
 'modis_qa':'MODIS with QA','worldcover':'ESA WorldCover land cover',
 'social':'Social (CONAPO/INEGI)','pressure':'Anthropogenic pressure',
 'infrastructure_terrain':'Infrastructure and terrain (OSM/SRTM)',
 'calendar':'Calendar month'}
PROBES = {'probe4':['temp','ph','do','ec_log'],
          'core5':['temp','ph','do','ec_log','turb_log1p']}

def make_model(name):
    if name == 'logistic':
        return Pipeline([('imp',SimpleImputer(strategy='median')),('sc',StandardScaler()),
                         ('clf',LogisticRegression(C=1,max_iter=500))])
    return Pipeline([('imp',SimpleImputer(strategy='median')),
        ('clf',HistGradientBoostingClassifier(max_iter=100,learning_rate=.08,
            max_leaf_nodes=15,min_samples_leaf=20,l2_regularization=.1,
            max_bins=128,random_state=42))])

def capture_norm(y, p, frac=.3):
    k = max(1, int(math.ceil(frac*len(y))))
    cap = y[np.argsort(-p)[:k]].sum()/y.sum() if y.sum() else np.nan
    oracle = min(1.0, k/max(y.sum(),1))
    return (cap-frac)/(oracle-frac) if oracle > frac else np.nan

def macro(y, p, body):
    aucs, caps = [], []
    for b in np.unique(body):
        m = body == b
        if len(np.unique(y[m])) < 2: continue
        aucs.append(roc_auc_score(y[m], p[m])); caps.append(capture_norm(y[m], p[m]))
    return float(np.mean(aucs)), float(np.mean(caps))

def load(path):
    df = pd.read_csv(path, low_memory=False, parse_dates=['date'])
    cf = pd.to_numeric(df['cf'], errors='coerce')
    df['y'] = (cf > 10000).astype(float).where(cf.notna())  # missing outcome stays missing
    ph = pd.to_numeric(df['ph'], errors='coerce')
    df.loc[ph.notna() & ~ph.between(0,14), 'ph'] = np.nan
    if 'vulnerability_5km' not in df:
        src = 'soc_locality_area_buffer5km_imn_popweighted'
        df['vulnerability_5km'] = 1 - pd.to_numeric(
            df[src] if src in df else df['vulnerability_imn_5km'], errors='coerce')
    return df

def run(df, models, repeats, B, seed=42):
    rng = np.random.default_rng(seed)
    rows, var_rows = [], []
    for probe, pcols in PROBES.items():
        blocks = dict(BLOCKS); blocks['probe'] = pcols
        blocks = {k:[c for c in v if c in df.columns] for k,v in blocks.items()}
        allcols = [c for v in blocks.values() for c in v]
        elig = df[df['y'].notna() & df['ph'].between(0,14)
                  & df[pcols].notna().all(axis=1)].copy()
        for scenario in ['body_new','body_new_future']:
            for mname in models:
                oof = []  # pooled held-out rows with base and permuted predictions
                for body in sorted(elig.body.unique()):
                    if scenario == 'body_new':
                        tr, te = elig[elig.body!=body], elig[elig.body==body]
                    else:
                        tr = elig[(elig.body!=body)&(elig.date<'2022-01-01')]
                        te = elig[(elig.body==body)&(elig.date>='2022-01-01')]
                    if len(te) < 20 or te.y.nunique() < 2: continue
                    m = make_model(mname)
                    m.fit(tr[allcols].astype(float), tr.y.astype(int))
                    X = te[allcols].astype(float).copy()
                    rec = pd.DataFrame({'body':te.body.values,'date':te.date.values,
                                        'y':te.y.astype(int).values,
                                        'p_base':m.predict_proba(X)[:,1]})
                    for bname, cols in blocks.items():
                        ps = []
                        for _ in range(repeats):
                            Xp = X.copy()
                            Xp[cols] = Xp[cols].values[rng.permutation(len(Xp))]
                            ps.append(m.predict_proba(Xp)[:,1])
                        rec['p_'+bname] = np.mean(ps, axis=0)
                    for v in blocks['rain_nasa'] + pcols:
                        ps = []
                        for _ in range(repeats):
                            Xp = X.copy()
                            Xp[v] = Xp[v].values[rng.permutation(len(Xp))]
                            ps.append(m.predict_proba(Xp)[:,1])
                        rec['pv_'+v] = np.mean(ps, axis=0)
                    oof.append(rec)
                o = pd.concat(oof, ignore_index=True)
                y, body = o.y.values, o.body.values
                base_auc, base_cap = macro(y, o.p_base.values, body)
                campaigns = o.groupby(['body','date']).indices
                camp_keys = list(campaigns)
                boot_idx = []
                for _ in range(B):
                    pick = rng.choice(len(camp_keys), size=len(camp_keys), replace=True)
                    boot_idx.append(np.concatenate([campaigns[camp_keys[i]] for i in pick]))
                def summarize(pcol):
                    d_auc = base_auc - macro(y, o[pcol].values, body)[0]
                    d_cap = base_cap - macro(y, o[pcol].values, body)[1]
                    ba, bc = [], []
                    for idx in boot_idx:
                        a0,c0 = macro(y[idx], o.p_base.values[idx], body[idx])
                        a1,c1 = macro(y[idx], o[pcol].values[idx], body[idx])
                        ba.append(a0-a1); bc.append(c0-c1)
                    q = lambda v: (float(np.percentile(v,2.5)), float(np.percentile(v,97.5)))
                    return d_auc, q(ba), d_cap, q(bc)
                for bname, cols in blocks.items():
                    d_auc,(lo,hi),d_cap,(clo,chi) = summarize('p_'+bname)
                    rows.append(dict(probe=probe,scenario=scenario,model=mname,block=bname,
                        block_label=LABELS[bname],n_vars=len(cols),n_test=len(o),
                        base_auc=base_auc,base_capture_norm=base_cap,
                        delta_auc=d_auc,delta_auc_lo=lo,delta_auc_hi=hi,
                        delta_capture_norm=d_cap,delta_capture_lo=clo,delta_capture_hi=chi))
                for v in blocks['rain_nasa'] + pcols:
                    d_auc,(lo,hi),d_cap,(clo,chi) = summarize('pv_'+v)
                    var_rows.append(dict(probe=probe,scenario=scenario,model=mname,
                        block='rain_nasa' if v in blocks['rain_nasa'] else 'probe',
                        variable=v,delta_auc=d_auc,delta_auc_lo=lo,delta_auc_hi=hi,
                        delta_capture_norm=d_cap,delta_capture_lo=clo,delta_capture_hi=chi))
                print(probe, scenario, mname, 'base AUC', round(base_auc,3), flush=True)
    return pd.DataFrame(rows), pd.DataFrame(var_rows)

def figure(tab, out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    d = tab[(tab.scenario=='body_new')&(tab.model=='hgb')].copy()
    fig, axes = plt.subplots(1,2,figsize=(11,4.6),sharex=True)
    for ax, probe in zip(axes, ['probe4','core5']):
        s = d[d.probe==probe].sort_values('delta_auc')
        ax.barh(s.block_label, s.delta_auc, color='#2c7fb8')
        ax.errorbar(s.delta_auc, s.block_label,
                    xerr=[s.delta_auc-s.delta_auc_lo, s.delta_auc_hi-s.delta_auc],
                    fmt='none', ecolor='black', capsize=3, lw=1)
        ax.axvline(0, color='black', lw=.8)
        ax.set_title(f'{probe}: transfer to a new water body')
        ax.set_xlabel('Drop in macro AUC when the block is permuted')
    fig.suptitle('Grouped permutation importance by socio-environmental block (HGB)')
    fig.tight_layout(); fig.savefig(out, dpi=300); plt.close(fig)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--table', default=str(ROOT/'final/analytic_table_all_layers.csv'))
    ap.add_argument('--out', default=str(ROOT/'block_importance'))
    ap.add_argument('--repeats', type=int, default=10)
    ap.add_argument('--B', type=int, default=200)
    ap.add_argument('--models', default='hgb,logistic')
    a = ap.parse_args(); t0 = time.time()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    df = load(a.table)
    tab, var = run(df, a.models.split(','), a.repeats, a.B)
    tab = tab.sort_values(['probe','scenario','model','delta_auc'], ascending=[1,1,1,0])
    tab.to_csv(out/'block_importance.csv', index=False)
    var.sort_values(['probe','scenario','model','delta_auc'], ascending=[1,1,1,0]) \
       .to_csv(out/'variable_importance_rain_probe.csv', index=False)
    figure(tab, out/'block_importance.png')
    meta = dict(repeats=a.repeats, bootstrap_B=a.B, seconds=round(time.time()-t0,1),
                note='Joint block permutation in held-out body; campaign bootstrap CI; no SHAP.')
    (out/'block_importance_meta.json').write_text(json.dumps(meta, indent=2))
    print(tab[(tab.scenario=='body_new')].to_string(index=False))
    print('seconds', meta['seconds'])

if __name__ == '__main__':
    main()
