#!/usr/bin/env python3
"""Auditoria estatistica do paper Jalisco (experimentos).
Base numerica: ~/workspace/jalisco_nan_fix/run/socioambiental/final/
  analytic_table_all_layers.csv (3981 linhas, 797 colunas)
Definicoes de camadas, sondas, configs e modelos copiadas de
  jalisco_nan_fix/run/socioambiental/final/04_final_socioenvironmental_ablation.py
Sem download, sem edicao de documento, sem push.
Seeds: HGB random_state=42 (original); bootstrap rng seed=20261219, B=5000.
"""
import json, math, os, warnings
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')  # cota de CPU da VM: HGB multithread degrada ordens de magnitude
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
warnings.filterwarnings('ignore')

import argparse
_ap = argparse.ArgumentParser()
_ap.add_argument('--table', default=str(Path(__file__).resolve().parents[1]/'final'/'analytic_table_all_layers.csv'),
                 help='analytic_table_all_layers.csv (corrected table)')
_ap.add_argument('--out', default=str(Path(__file__).resolve().parent/'results'))
_args = _ap.parse_args()
BASE = Path(_args.table).resolve().parent
TABLE = Path(_args.table)
OUT = Path(_args.out); OUT.mkdir(parents=True, exist_ok=True)
B_BOOT = 5000
SEED_BOOT = 20261219
FRAC = 0.30

LAYERS = {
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
LAYERS['landscape'] = LAYERS['modis'] + LAYERS['landcover']
LAYERS['infra_terrain'] = LAYERS['infrastructure'] + LAYERS['terrain']
PROBES = {'probe4':['temp','ph','do','ec_log'], 'core5':['temp','ph','do','ec_log','turb_log1p']}
LAKES = ['cajititlan','zapotlan']
RIVERS = ['santiago','zula_lerma','verde']  # verde sem turbidez: ausente no core5

def configs(probe):
    b = PROBES[probe]
    dyn = LAYERS['month']+LAYERS['nasa']+LAYERS['era5']+LAYERS['modis']
    dyn_land = LAYERS['month']+LAYERS['nasa']+LAYERS['era5']+LAYERS['landscape']
    ctx = LAYERS['month']+LAYERS['nasa']+LAYERS['era5']+LAYERS['landscape']+LAYERS['social']+LAYERS['pressure']+LAYERS['infra_terrain']
    return {
      'probe': b,
      'probe+modis': b+LAYERS['modis'],
      'probe+landscape': b+LAYERS['landscape'],
      'probe+dynamic': b+dyn,
      'probe+dynamic+landscape': b+dyn_land,
      'probe+full_reduced': b+ctx,
      'context_only_full': ctx,
      'dynamic_context_only': dyn,
      'dynamic_landscape_context_only': dyn_land,
    }

def make_model(name):
    if name == 'logistic':
        return Pipeline([('imp',SimpleImputer(strategy='median')),('sc',StandardScaler()),
                         ('clf',LogisticRegression(C=1,max_iter=500))])
    return Pipeline([('imp',SimpleImputer(strategy='median')),
                     ('clf',HistGradientBoostingClassifier(max_iter=100,learning_rate=.08,max_leaf_nodes=15,
                      min_samples_leaf=20,l2_regularization=.1,max_bins=128,random_state=42))])

def capture_expected(y, score, frac=FRAC):
    """Captura esperada com orcamento ceil(frac*n), desempate aleatorio em empates de score.
    score NaN tratado como -inf (ultimo, empatado entre si)."""
    y = np.asarray(y, float); s = np.asarray(score, float).copy()
    s = np.where(np.isnan(s), -np.inf, s)
    n = len(y); k = max(1, int(math.ceil(frac*n)))
    if y.sum() == 0: return np.nan
    thr = np.sort(s)[::-1][k-1]
    definite = s > thr; tie = s == thr
    r = k - definite.sum()
    captured = y[definite].sum() + (r * y[tie].mean() if tie.sum() else 0.0)
    return float(captured / y.sum())

def auc_safe(y, p):
    y = np.asarray(y); 
    if len(np.unique(y)) < 2: return np.nan
    return float(roc_auc_score(y, p))

# ---------- carga ----------
df = pd.read_csv(TABLE, low_memory=False, parse_dates=['date'])
# Corrections applied here regardless of table vintage: outcome from cf,
# pH domain QC [0,14] (stored 848 excluded), single-source vulnerability
# V = 1 - locality-area IMN (AGEB/locality IMN scales must never mix).
df['y'] = (pd.to_numeric(df['cf'], errors='coerce') > 10000).astype(float).where(pd.to_numeric(df['cf'], errors='coerce').notna())
df.loc[~pd.to_numeric(df['ph'], errors='coerce').between(0, 14), 'ph'] = np.nan
df['vulnerability_5km'] = 1 - pd.to_numeric(df['soc_locality_area_buffer5km_imn_popweighted'], errors='coerce')
df['imn_5km_source'] = 'locality_area'
df['station'] = df['station'].astype(str)
assert len(df) == 3981, len(df)
elig = {}
for probe, cols in PROBES.items():
    e = df[df['y'].notna() & df[cols].notna().all(axis=1)].copy()
    elig[probe] = e
    print(probe, 'elegiveis', len(e), sorted(e.body.unique()))
assert len(elig['probe4']) == 3647 and len(elig['core5']) == 3169, (len(elig['probe4']), len(elig['core5']))
assert int(df['y'].isna().sum()) == 75

# ---------- 1. refit LOBO, predicoes por fold ----------
pred_rows = []   # uma linha por observacao de teste x config x modelo
fold_rows = []
for probe in PROBES:
    e = elig[probe]
    for scenario in ['body_new','body_new_future']:
        for body in sorted(e.body.unique()):
            if scenario == 'body_new':
                tr, te = e[e.body != body], e[e.body == body]
            else:
                tr = e[(e.body != body) & (e.date < '2022-01-01')]
                te = e[(e.body == body) & (e.date >= '2022-01-01')]
            for cfg, cols in configs(probe).items():
                cols = [c for c in cols if c in df.columns]
                for mname in ['hgb','logistic']:
                    m = make_model(mname)
                    m.fit(tr[cols].astype(float), tr.y.astype(int))
                    p = m.predict_proba(te[cols].astype(float))[:,1]
                    fold_rows.append(dict(probe=probe, scenario=scenario, held_body=body, config=cfg,
                        model=mname, n_train=len(tr), n_test=len(te), prevalence=float(te.y.mean()),
                        n_features=len(cols), auc=auc_safe(te.y, p),
                        capture30=capture_expected(te.y.values, p)))
                    q = te[['row_id','date','station','body','y','vulnerability_5km','population_5km']].copy()
                    q['probe']=probe; q['scenario']=scenario; q['config']=cfg; q['model']=mname; q['p']=p
                    pred_rows.append(q)
    print('refit', probe, 'ok')
pred = pd.concat(pred_rows, ignore_index=True)
folds = pd.DataFrame(fold_rows)
folds.to_csv(OUT/'01_auc_por_fold.csv', index=False)
# OOF predictions (19 MB) are not versioned; summarized CSV/JSON are.
# pred.to_csv(OUT/'01_predicoes_oof_refit.csv', index=False)

# verificacao contra ablation_per_fold corrigida
_ref_path = BASE/'ablation_per_fold.csv'
if _ref_path.exists():
    ref = pd.read_csv(_ref_path)
    chk = folds.merge(ref, on=['probe','scenario','held_body','config','model'],
                      suffixes=('_refit','_arquivo'), how='inner')
    maxdiff_auc = float((chk.auc_refit-chk.auc_arquivo).abs().max()) if len(chk) else None
else:
    chk = folds.iloc[0:0]; maxdiff_auc = None
maxdiff_cap = float((chk.capture30-chk['capture30_y'] if 'capture30_y' in chk else chk.capture30*0).abs().max()) if False else None
print('verificacao refit vs arquivo: pares', len(chk), 'max |dAUC|', maxdiff_auc)

# ---------- 1b. bootstrap em bloco por campanha (corpo-data) ----------
def campaign_auc_matrix(y, p, camp):
    """Matriz A[a,b] = soma do kernel AUC entre positivos da campanha a e negativos da b."""
    camps, inv = np.unique(camp, return_inverse=True)
    C = len(camps)
    pos = y == 1; neg = ~pos
    P = np.bincount(inv[pos], minlength=C).astype(float)
    N = np.bincount(inv[neg], minlength=C).astype(float)
    A = np.zeros((C,C))
    pp, pn = p[pos], p[neg]; cp, cn = inv[pos], inv[neg]
    # ordena negativos por p para contagem rapida com empates
    order = np.argsort(pn); pn_s = pn[order]; cn_s = cn[order]
    for i in range(len(pp)):
        lo = np.searchsorted(pn_s, pp[i], side='left')
        hi = np.searchsorted(pn_s, pp[i], side='right')
        if lo > 0:
            A[cp[i]] += np.bincount(cn_s[:lo], minlength=C)
        if hi > lo:
            A[cp[i]] += 0.5*np.bincount(cn_s[lo:hi], minlength=C)
    return camps, A, P, N

def boot_aucs(y, p, camp, rng, B=B_BOOT):
    camps, A, P, N = campaign_auc_matrix(y, p, camp)
    C = len(camps)
    W = rng.multinomial(C, np.full(C, 1.0/C), size=B).astype(float)
    num = np.sum((W @ A) * W, axis=1)
    den = (W @ P) * (W @ N)
    with np.errstate(invalid='ignore', divide='ignore'):
        aucs = np.where(den > 0, num/np.where(den==0,1,den), np.nan)
    return aucs, C

COMPARISONS = [
    ('sonda_sobre_contexto_completo', 'probe+full_reduced', 'context_only_full'),
    ('paisagem_sobre_dinamica_com_sonda', 'probe+dynamic+landscape', 'probe+dynamic'),
    ('paisagem_sobre_dinamica_sem_sonda', 'dynamic_landscape_context_only', 'dynamic_context_only'),
    ('sonda_sobre_dinamica_paisagem', 'probe+dynamic+landscape', 'dynamic_landscape_context_only'),
    ('contexto_sobre_sonda', 'probe+full_reduced', 'probe'),
    ('landscape_sobre_modis_com_sonda', 'probe+landscape', 'probe+modis'),
]
rng = np.random.default_rng(SEED_BOOT)
gain_rows, gain_fold_rows = [], []
for probe in PROBES:
    for scenario in ['body_new','body_new_future']:
        for mname in ['hgb','logistic']:
            sub = pred[(pred.probe==probe)&(pred.scenario==scenario)&(pred.model==mname)]
            bodies = sorted(sub.body.unique())
            # predicoes alinhadas por row_id dentro de cada corpo
            piv = {}
            for cfg, g in sub.groupby('config'):
                piv[cfg] = g.set_index('row_id').sort_index()
            base = piv['probe']
            camp_all = (base.body.astype(str)+'|'+pd.to_datetime(base.date).dt.strftime('%Y-%m-%d')).values
            for comp, cfg_hi, cfg_lo in COMPARISONS:
                deltas_boot_per_body, deltas_point = [], []
                for body in bodies:
                    mask = (base.body.values == body)
                    y = base.y.values[mask].astype(int)
                    camp = camp_all[mask]
                    p_hi = piv[cfg_hi].loc[base.index[mask], 'p'].values
                    p_lo = piv[cfg_lo].loc[base.index[mask], 'p'].values
                    # mesmo rng sequencial, mas pesos precisam ser os mesmos p/ hi e lo:
                    # boot_aucs sorteia W internamente; para parear, recria com sub-seed por fold
                    sub_seed = int(rng.integers(0, 2**31-1))
                    a_hi, C = boot_aucs(y, p_hi, camp, np.random.default_rng(sub_seed))
                    a_lo, _ = boot_aucs(y, p_lo, camp, np.random.default_rng(sub_seed))
                    d = a_hi - a_lo
                    deltas_boot_per_body.append(d)
                    point = auc_safe(y, p_hi) - auc_safe(y, p_lo)
                    deltas_point.append(point)
                    gain_fold_rows.append(dict(comparacao=comp, probe=probe, scenario=scenario, model=mname,
                        held_body=body, n_test=int(mask.sum()), n_campanhas=int(C),
                        auc_hi=auc_safe(y,p_hi), auc_lo=auc_safe(y,p_lo), delta=point,
                        ci95_low=float(np.nanpercentile(d,2.5)), ci95_high=float(np.nanpercentile(d,97.5)),
                        p_delta_le_0=float(np.nanmean(d <= 0))))
                D = np.vstack(deltas_boot_per_body)          # folds x B
                macro_boot = np.nanmean(D, axis=0)
                gain_rows.append(dict(comparacao=comp, config_hi=cfg_hi, config_lo=cfg_lo,
                    probe=probe, scenario=scenario, model=mname, folds=len(bodies),
                    delta_macro=float(np.mean(deltas_point)),
                    ci95_low=float(np.nanpercentile(macro_boot,2.5)),
                    ci95_high=float(np.nanpercentile(macro_boot,97.5)),
                    p_delta_le_0=float(np.nanmean(macro_boot <= 0)),
                    boot_sd=float(np.nanstd(macro_boot)), B=B_BOOT, seed=SEED_BOOT))
        print('bootstrap', probe, scenario, 'ok')
gains = pd.DataFrame(gain_rows); gains.to_csv(OUT/'01_ganhos_bootstrap.csv', index=False)
gain_folds = pd.DataFrame(gain_fold_rows); gain_folds.to_csv(OUT/'01_ganhos_por_fold.csv', index=False)
print(gains[gains.model=='hgb'].to_string(index=False))

# ---------- 2. transferencia entre regimes e LOSO ----------
def fit_predict(tr, te, cols, mname):
    m = make_model(mname); m.fit(tr[cols].astype(float), tr.y.astype(int))
    return m.predict_proba(te[cols].astype(float))[:,1]

regime_rows = []
REGIME_CFGS = ['probe','context_only_full','probe+dynamic+landscape','probe+full_reduced']
for probe in PROBES:
    e = elig[probe]
    rivers = [r for r in RIVERS if r in e.body.unique()]
    tasks = [
        ('lago_para_rio', LAKES, rivers),
        ('rio_para_lago', rivers, LAKES),
        ('loso_lerma_santiago', [b for b in sorted(e.body.unique()) if b not in ('santiago','zula_lerma')],
         ['santiago','zula_lerma']),
    ]
    for direction, train_bodies, test_bodies in tasks:
        tr = e[e.body.isin(train_bodies)]; te_all = e[e.body.isin(test_bodies)]
        for cfg in REGIME_CFGS:
            cols = [c for c in configs(probe)[cfg] if c in df.columns]
            for mname in ['hgb','logistic']:
                p_all = fit_predict(tr, te_all, cols, mname)
                te_all = te_all.assign(_p=p_all)
                aucs, caps = [], []
                for body in test_bodies:
                    te = te_all[te_all.body==body]
                    a = auc_safe(te.y, te._p); c = capture_expected(te.y.values, te._p.values)
                    aucs.append(a); caps.append(c)
                    regime_rows.append(dict(direcao=direction, probe=probe, config=cfg, model=mname,
                        train_bodies='+'.join(train_bodies), test_body=body, n_train=len(tr),
                        n_test=len(te), prevalence=float(te.y.mean()), auc=a, capture30=c))
                regime_rows.append(dict(direcao=direction, probe=probe, config=cfg, model=mname,
                    train_bodies='+'.join(train_bodies), test_body='MACRO', n_train=len(tr),
                    n_test=len(te_all), prevalence=float(te_all.y.mean()),
                    auc=float(np.mean(aucs)), capture30=float(np.mean(caps))))
                regime_rows.append(dict(direcao=direction, probe=probe, config=cfg, model=mname,
                    train_bodies='+'.join(train_bodies), test_body='POOLED', n_train=len(tr),
                    n_test=len(te_all), prevalence=float(te_all.y.mean()),
                    auc=auc_safe(te_all.y, te_all._p),
                    capture30=capture_expected(te_all.y.values, te_all._p.values)))
regime = pd.DataFrame(regime_rows)
regime.to_csv(OUT/'02_transferencia_regime_loso.csv', index=False)
print(regime[(regime.model=='hgb')&(regime.test_body.isin(['MACRO','POOLED']))].to_string(index=False))

# ---------- 3. captura 30%: baselines ----------
def station_history_scores(te, past, prior_rate, alpha_smooth=10.0, raw=False):
    """Taxa historica por estacao usando somente `past` (treino/passado)."""
    g = past.groupby('station')['y'].agg(['sum','count'])
    scores, covered = [], 0
    for st in te.station:
        if st in g.index and g.loc[st,'count'] > 0:
            ev, n = g.loc[st,'sum'], g.loc[st,'count']; covered += 1
            scores.append(ev/n if raw else (ev + alpha_smooth*prior_rate)/(n + alpha_smooth))
        else:
            scores.append(prior_rate)
    return np.array(scores, float), covered/len(te)

cap_fold_rows = []
for probe in PROBES:
    e = elig[probe]
    for scenario in ['body_new','body_new_future','known_body_future']:
        bodies = sorted(e.body.unique())
        for body in bodies:
            if scenario == 'body_new':
                tr, te = e[e.body != body], e[e.body == body]
                past_station = tr  # estacoes do corpo retido ausentes por construcao
            elif scenario == 'body_new_future':
                tr = e[(e.body != body) & (e.date < '2022-01-01')]
                te = e[(e.body == body) & (e.date >= '2022-01-01')]
                past_station = e[(e.body == body) & (e.date < '2022-01-01')]
            else:  # known_body_future: treino todos os corpos antes de 2022
                tr = e[e.date < '2022-01-01']
                te = e[(e.body == body) & (e.date >= '2022-01-01')]
                past_station = e[(e.body == body) & (e.date < '2022-01-01')]
            prior = float(tr.y.mean())
            k = max(1, int(math.ceil(FRAC*len(te))))
            methods = {}
            methods['aleatorio_esperado'] = (np.zeros(len(te)), 1.0)  # captura esperada = k/n via empate total
            methods['chuva_api30_nasa'] = (te['precip_api30'].values, 1.0)
            methods['chuva_soma7d_nasa'] = (te['precip_sum_7d'].values, 1.0)
            methods['chuva_api30_era5'] = (te['era_precip_api30'].values, 1.0)
            if probe == 'core5':
                methods['turbidez'] = (te['turb_log1p'].values, 1.0)
            # historico da estacao
            if scenario == 'body_new':
                methods['taxa_historica_estacao'] = (np.full(len(te), np.nan), 0.0)
            else:
                s, cov = station_history_scores(te, past_station, prior)
                methods['taxa_historica_estacao'] = (s, cov)
                s_raw, _ = station_history_scores(te, past_station, prior, raw=True)
                methods['taxa_historica_estacao_bruta'] = (s_raw, cov)
                past_all_y = df[(df.body==body) & (df.date < '2022-01-01') & df.y.notna()]
                s_all, cov_all = station_history_scores(te, past_all_y, prior)
                methods['taxa_historica_estacao_todo_y'] = (s_all, cov_all)
            methods['oraculo'] = (te.y.values.astype(float), 1.0)
            # modelos (refit LOBO para body_new/future; fit proprio p/ known_body_future)
            if scenario in ('body_new','body_new_future'):
                sub = pred[(pred.probe==probe)&(pred.scenario==scenario)&(pred.model=='hgb')&(pred.body==body)]
                for cfg, label in [('probe','modelo_sonda_hgb'),('context_only_full','modelo_contexto_hgb'),
                                   ('probe+dynamic+landscape','modelo_dinamica_paisagem_hgb'),
                                   ('probe+full_reduced','modelo_completo_hgb')]:
                    g = sub[sub.config==cfg].set_index('row_id')
                    methods[label] = (g.loc[te.row_id,'p'].values, 1.0)
            else:
                for cfg, label in [('probe','modelo_sonda_hgb'),('context_only_full','modelo_contexto_hgb'),
                                   ('probe+full_reduced','modelo_completo_hgb')]:
                    cols = [c for c in configs(probe)[cfg] if c in df.columns]
                    methods[label] = (fit_predict(tr, te, cols, 'hgb'), 1.0)
            for method, (score, cov) in methods.items():
                cap = np.nan if np.all(np.isnan(score)) else capture_expected(te.y.values, score)
                cap_fold_rows.append(dict(probe=probe, scenario=scenario, held_body=body, method=method,
                    n_test=len(te), events=int(te.y.sum()), prevalence=float(te.y.mean()),
                    budget_k=k, random_expected=k/len(te), capture30=cap, coverage=float(cov),
                    captured_events_equiv=(cap*te.y.sum() if pd.notna(cap) else np.nan)))
cap_folds = pd.DataFrame(cap_fold_rows)
cap_folds.to_csv(OUT/'03_captura_por_fold.csv', index=False)
cap_macro = (cap_folds.groupby(['probe','scenario','method'], as_index=False)
    .agg(folds=('held_body','nunique'), n_test=('n_test','sum'), events=('events','sum'),
         capture30_macro=('capture30','mean'), random_expected_macro=('random_expected','mean'),
         coverage_mean=('coverage','mean'),
         captured_pooled=('captured_events_equiv','sum')))
cap_macro['capture30_pooled'] = cap_macro.captured_pooled/cap_macro.events
cap_macro['lift_macro_vs_aleatorio'] = cap_macro.capture30_macro/cap_macro.random_expected_macro
cap_macro['lift_pooled_vs_aleatorio'] = cap_macro.capture30_pooled/FRAC
cap_macro = cap_macro.drop(columns=['captured_pooled'])
cap_macro.to_csv(OUT/'03_captura_baselines.csv', index=False)
print(cap_macro.to_string(index=False))

# ---------- 4. equidade ----------
corr_rows = []
for probe in PROBES:
    for scenario in ['body_new','body_new_future']:
        for cfg in ['probe','context_only_full','probe+full_reduced']:
            g = pred[(pred.probe==probe)&(pred.scenario==scenario)&(pred.model=='hgb')&(pred.config==cfg)].copy()
            v, y, p = g.vulnerability_5km.values, g.y.values.astype(float), g.p.values
            def pear(a,b): return float(np.corrcoef(a,b)[0,1])
            def spear(a,b): return float(stats.spearmanr(a,b).statistic)
            # dentro do corpo: desmedia por corpo (Pearson) e postos dentro do corpo (Spearman)
            gd = g.copy()
            for c in ['vulnerability_5km','y','p']:
                gd[c+'_dm'] = gd[c] - gd.groupby('body')[c].transform('mean')
                gd[c+'_rk'] = gd.groupby('body')[c].rank(pct=True)
            st = g.groupby(['body','station']).agg(v=('vulnerability_5km','first'),
                    y_rate=('y','mean'), p_mean=('p','mean'), n=('y','size')).reset_index()
            corr_rows.append(dict(probe=probe, scenario=scenario, config=cfg, model='hgb', n=len(g),
                n_stations=int(g.groupby(['body','station']).ngroups),
                v_mean=float(v.mean()), v_sd=float(v.std()), v_min=float(v.min()), v_max=float(v.max()),
                pearson_v_y=pear(v,y), spearman_v_y=spear(v,y),
                pearson_v_p=pear(v,p), spearman_v_p=spear(v,p),
                pearson_v_y_dentro_corpo=pear(gd.vulnerability_5km_dm, gd.y_dm),
                spearman_v_y_dentro_corpo=pear(gd.vulnerability_5km_rk, gd.y_rk),
                pearson_v_p_dentro_corpo=pear(gd.vulnerability_5km_dm, gd.p_dm),
                spearman_v_p_dentro_corpo=pear(gd.vulnerability_5km_rk, gd.p_rk),
                pearson_v_yrate_estacao=pear(st.v, st.y_rate),
                spearman_v_yrate_estacao=spear(st.v, st.y_rate),
                pearson_v_pmean_estacao=pear(st.v, st.p_mean),
                spearman_v_pmean_estacao=spear(st.v, st.p_mean)))
            for body, gb in g.groupby('body'):
                if gb.vulnerability_5km.nunique() > 1:
                    corr_rows.append(dict(probe=probe, scenario=scenario, config=cfg, model='hgb',
                        n=len(gb), n_stations=int(gb.station.nunique()),
                        v_mean=float(gb.vulnerability_5km.mean()), v_sd=float(gb.vulnerability_5km.std()),
                        v_min=float(gb.vulnerability_5km.min()), v_max=float(gb.vulnerability_5km.max()),
                        pearson_v_y=pear(gb.vulnerability_5km, gb.y.astype(float)),
                        spearman_v_y=spear(gb.vulnerability_5km, gb.y.astype(float)),
                        pearson_v_p=pear(gb.vulnerability_5km, gb.p),
                        spearman_v_p=spear(gb.vulnerability_5km, gb.p),
                        escopo_corpo=body))
corr = pd.DataFrame(corr_rows)
if 'escopo_corpo' not in corr: corr['escopo_corpo'] = np.nan
corr['escopo_corpo'] = corr['escopo_corpo'].fillna('TODOS')
corr.to_csv(OUT/'04_equidade_correlacoes.csv', index=False)
print(corr[corr.escopo_corpo=='TODOS'].to_string(index=False))

def allocation_metrics(g, selected):
    g = g.copy(); g['sel'] = selected
    out = dict(n=len(g), events=int(g.y.sum()), selected=int(selected.sum()),
               capture_overall=float(g.loc[g.sel,'y'].sum()/g.y.sum()))
    rates = {}
    for t in ['low','middle','high']:
        s = g[g.tertile==t]
        out[f'capture_{t}'] = float(s.loc[s.sel,'y'].sum()/s.y.sum()) if s.y.sum() else np.nan
        out[f'selection_rate_{t}'] = float(s.sel.mean()) if len(s) else np.nan
        out[f'n_{t}'] = int(len(s)); out[f'events_{t}'] = int(s.y.sum())
        rates[t] = out[f'selection_rate_{t}']
    out['min_coverage_tertile'] = float(np.nanmin(list(rates.values())))
    out['max_min_gap_tertile'] = float(np.nanmax(list(rates.values()))-np.nanmin(list(rates.values())))
    out['min_capture_tertile'] = float(np.nanmin([out['capture_low'],out['capture_middle'],out['capture_high']]))
    # cobertura por corpo
    by_body = g.groupby('body')['sel'].mean()
    out['min_coverage_body'] = float(by_body.min()); out['max_min_gap_body'] = float(by_body.max()-by_body.min())
    return out

alloc_rows, cell_rows = [], []
for probe in PROBES:
    for scenario in ['body_new','body_new_future']:
        g = pred[(pred.probe==probe)&(pred.scenario==scenario)&(pred.model=='hgb')&
                 (pred.config=='probe+full_reduced')].copy().reset_index(drop=True)
        g['tertile'] = pd.qcut(g.vulnerability_5km, 3, labels=['low','middle','high'], duplicates='drop')
        if scenario == 'body_new':
            for (body,t), s in g.groupby(['body','tertile'], observed=True):
                cell_rows.append(dict(probe=probe, body=body, tertile=str(t), n=len(s),
                    events=int(s.y.sum()), prevalence=float(s.y.mean()),
                    v_min=float(s.vulnerability_5km.min()), v_max=float(s.vulnerability_5km.max())))
        pr_body = g.groupby('body')['p'].rank(pct=True)
        vr_body = g.groupby('body')['vulnerability_5km'].rank(pct=True)
        pr_global = g['p'].rank(pct=True); vr_global = g['vulnerability_5km'].rank(pct=True)
        def minmax(s):
            lo, hi = s.min(), s.max(); return (s-lo)/(hi-lo) if hi > lo else s*0
        p_mm_body = g.groupby('body')['p'].transform(minmax)
        v_mm_body = g.groupby('body')['vulnerability_5km'].transform(minmax)
        score_sets = {}
        for alpha in [1.0,0.75,0.5,0.25,0.0]:
            score_sets[f'alpha{alpha:.2f}_posto_dentro_corpo'] = alpha*pr_body + (1-alpha)*vr_body
        for alpha in [0.75,0.5]:
            score_sets[f'alpha{alpha:.2f}_posto_global'] = alpha*pr_global + (1-alpha)*vr_global
            score_sets[f'alpha{alpha:.2f}_minmax_dentro_corpo'] = alpha*p_mm_body + (1-alpha)*v_mm_body
            score_sets[f'alpha{alpha:.2f}_bruto_p_v'] = alpha*g['p'] + (1-alpha)*g['vulnerability_5km']
        def topk_within_body(score):
            sel = np.zeros(len(g), bool)
            order = np.lexsort((g.row_id.values, -g.p.values, -np.asarray(score, float)))
            rank_pos = np.empty(len(g), int); rank_pos[order] = np.arange(len(g))
            for body, idx in g.groupby('body').groups.items():
                idx = np.array(sorted(idx)); k = max(1, int(math.ceil(FRAC*len(idx))))
                chosen = idx[np.argsort(rank_pos[idx])[:k]]; sel[chosen] = True
            return sel
        for name, score in score_sets.items():
            alloc_rows.append(dict(probe=probe, scenario=scenario, config='probe+full_reduced',
                model='hgb', metodo=name, **allocation_metrics(g, topk_within_body(score.values))))
        # cobertura igual estratificada corpo x tercil (max-min de cobertura), mesmo orcamento por corpo
        def stratified_equal():
            sel = np.zeros(len(g), bool)
            for body, idx in g.groupby('body').groups.items():
                idx = np.array(sorted(idx)); K = max(1, int(math.ceil(FRAC*len(idx))))
                cells = []
                for t, cidx in g.loc[idx].groupby('tertile', observed=True).groups.items():
                    cidx = np.array(sorted(cidx))
                    cidx = cidx[np.argsort(-g.p.values[cidx])]
                    cells.append([t, cidx, int(math.floor(FRAC*len(cidx))), FRAC*len(cidx)-math.floor(FRAC*len(cidx))])
                total = sum(c[2] for c in cells)
                for c in sorted(cells, key=lambda c: -c[3]):
                    if total >= K: break
                    if c[2] < len(c[1]): c[2] += 1; total += 1
                for t, cidx, kk, _ in cells:
                    sel[cidx[:kk]] = True
            return sel
        alloc_rows.append(dict(probe=probe, scenario=scenario, config='probe+full_reduced', model='hgb',
            metodo='cobertura_igual_corpo_tercil_maxmin', **allocation_metrics(g, stratified_equal())))
        # piso de cobertura q por celula corpo x tercil, restante por p
        for q in [0.15,0.20,0.25]:
            sel = np.zeros(len(g), bool)
            for body, idx in g.groupby('body').groups.items():
                idx = np.array(sorted(idx)); K = max(1, int(math.ceil(FRAC*len(idx))))
                chosen = []
                for t, cidx in g.loc[idx].groupby('tertile', observed=True).groups.items():
                    cidx = np.array(sorted(cidx)); cidx = cidx[np.argsort(-g.p.values[cidx])]
                    chosen.extend(cidx[:int(math.ceil(q*len(cidx)))].tolist())
                chosen = list(dict.fromkeys(chosen))
                if len(chosen) > K:  # mantem os de maior p entre os do piso
                    chosen = sorted(chosen, key=lambda i: -g.p.values[i])[:K]
                rest = [i for i in idx[np.argsort(-g.p.values[idx])] if i not in set(chosen)]
                chosen.extend(rest[:K-len(chosen)])
                sel[np.array(chosen, int)] = True
            alloc_rows.append(dict(probe=probe, scenario=scenario, config='probe+full_reduced', model='hgb',
                metodo=f'piso_cobertura_{q:.2f}_corpo_tercil', **allocation_metrics(g, sel)))
alloc = pd.DataFrame(alloc_rows); alloc.to_csv(OUT/'04_equidade_alocacoes.csv', index=False)
cells = pd.DataFrame(cell_rows); cells.to_csv(OUT/'04_equidade_celulas_corpo_tercil.csv', index=False)
print(alloc.to_string(index=False))
print(cells.to_string(index=False))

summary = dict(
  base=str(BASE), rows=int(len(df)), columns=int(len(df.columns)),
  eligible={k:int(len(v)) for k,v in elig.items()}, y_missing=int(df.y.isna().sum()),
  refit_check_pairs=int(len(chk)), refit_max_abs_auc_diff=maxdiff_auc,
  bootstrap=dict(B=B_BOOT, seed=SEED_BOOT, block='body-date campaign, resampled within held body, paired configs, macro mean across bodies'),
  gains_hgb=gains[gains.model=='hgb'].to_dict('records'),
)
(OUT/'resultados.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=str))
print('DONE')
