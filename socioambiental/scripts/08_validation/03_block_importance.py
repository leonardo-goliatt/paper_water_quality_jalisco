#!/usr/bin/env python3
"""Model dependence by block vs paired ablation gain (no SHAP).

For each held-out water body (body_new), one HGB model is trained on all
blocks. Dependence = drop in macro AUC when a block is permuted jointly
in the held-out body (30 repeats, mean and SD). Paired ablation gain =
macro AUC of the full model minus a model retrained without that block
on the same folds. NASA rain, ERA5 and remaining NASA climate are one
antecedent hydroclimate block, since correlated blocks substitute for
each other. Configurations: probe4 on five bodies (primary), probe4 on
the four core5 bodies on exactly the same rows as core5 (turbidity
observed, n=3,169), and core5 on those rows, so the probe4/core5
contrast isolates turbidity alone. Full configuration is
probe+full_reduced: probe plus all blocks below. Sample: outcome
observed, probe complete, pH in [0,14] (one row, LZ-04 pH=848,
excluded; n=3,647 probe4 five bodies, not the pre-QC 3,648).
Metric: macro AUC (mean of per-body AUCs) for base, points and
intervals alike; pooled AUC reported only as a transparency column.
Intervals: campaign (body x date) block bootstrap of the macro
statistic with trained models fixed, conditional on the available
bodies; per-body points and leave-one-body ranges show training-body
heterogeneity. Dependence
measures what the trained model uses, not a real-world effect.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
from pipeline.contract import read_official, read_oof
import argparse, json, time, warnings
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.pipeline import Pipeline
warnings.filterwarnings('ignore')

BLOCKS = {
 'hydroclimate': ['precip_sum_1d','precip_sum_3d','precip_sum_7d','precip_sum_14d',
   'precip_sum_30d','precip_sum_90d','precip_max_7d','precip_max_30d','precip_api30',
   'dry_days_before','t2m_mean_7d','t2m_mean_30d','rh2m_mean_7d','rh2m_mean_30d',
   'ws2m_mean_7d','ws2m_mean_30d','rad_mean_7d','rad_mean_30d','ps_mean_7d','ps_mean_30d',
   'era_precip_sum_3d','era_precip_sum_7d','era_precip_sum_30d','era_precip_api30',
   'era_soil_7_28_mean_7d','era_precip_minus_et0_30d'],
 'probe': [],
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
ORDER = list(BLOCKS)  # fixed order, declared in the caption
LABELS = {'hydroclimate':'Antecedent hydroclimate\n(NASA + ERA5)','probe':'Probe',
 'modis_qa':'MODIS with QA','worldcover':'WorldCover land cover',
 'social':'Social (CONAPO/INEGI)','pressure':'Anthropogenic pressure',
 'infrastructure_terrain':'Infrastructure + terrain\n(OSM/SRTM)','calendar':'Calendar month'}
CONFIGS = {  # name: (probe columns, restrict to core5 bodies)
 'probe4_5bodies': (['temp','ph','do','ec_log'], False),
 'probe4_4bodies': (['temp','ph','do','ec_log'], True),
 'core5_4bodies': (['temp','ph','do','ec_log','turb_log1p'], True)}

def make_model():
    return Pipeline([('imp',SimpleImputer(strategy='median')),
        ('clf',HistGradientBoostingClassifier(max_iter=100,learning_rate=.08,
            max_leaf_nodes=15,min_samples_leaf=20,l2_regularization=.1,
            max_bins=128,random_state=42))])

def auc(y, p):
    y = np.asarray(y); p = np.asarray(p, dtype=float)
    pos, neg = p[y==1], p[y==0]
    if len(pos)==0 or len(neg)==0: return np.nan
    order = np.argsort(np.concatenate([pos,neg]), kind='mergesort')
    ranks = np.empty(len(order)); ranks[order] = np.arange(1, len(order)+1)
    # average ranks for ties
    vals = np.concatenate([pos,neg])[order]
    i = 0
    while i < len(vals):
        j = i
        while j+1 < len(vals) and vals[j+1]==vals[i]: j += 1
        if j > i: ranks[order[i:j+1]] = ranks[order[i:j+1]].mean()
        i = j+1
    return (ranks[:len(pos)].sum() - len(pos)*(len(pos)+1)/2) / (len(pos)*len(neg))

def macro(y, p, body):
    vals = [auc(y[body==b], p[body==b]) for b in np.unique(body)]
    vals = [v for v in vals if np.isfinite(v)]
    return float(np.mean(vals)) if vals else np.nan

def load(path):
    df = read_official(path)
    cf = pd.to_numeric(df['cf'], errors='coerce')
    df['y'] = (cf > 10000).astype(float).where(cf.notna())
    ph = pd.to_numeric(df['ph'], errors='coerce')
    df.loc[ph.notna() & ~ph.between(0,14), 'ph'] = np.nan
    if 'vulnerability_5km' not in df:
        src = 'soc_locality_area_buffer5km_imn_popweighted'
        df['vulnerability_5km'] = 1 - pd.to_numeric(
            df[src] if src in df else df['vulnerability_imn_5km'], errors='coerce')
    return df

def run(df, repeats=30, B=200, seed=42):
    rng = np.random.default_rng(seed)
    core5_bodies = sorted(df[df['turb_log1p'].notna()].body.unique()) \
        if 'turb_log1p' in df else []
    rows, body_rows = [], []
    for cfg, (pcols, restrict) in CONFIGS.items():
        blocks = {k:[c for c in v if c in df.columns] for k,v in BLOCKS.items()}
        blocks['probe'] = pcols
        allcols = [c for v in blocks.values() for c in v]
        elig = df[df['y'].notna() & df['ph'].between(0,14)
                  & df[pcols].notna().all(axis=1)].copy()
        if restrict:  # same rows as core5: turbidity observed
            elig = elig[elig.body.isin(core5_bodies)
                        & elig['turb_log1p'].notna()]
        oof = []
        for body in sorted(elig.body.unique()):
            tr, te = elig[elig.body!=body], elig[elig.body==body]
            m = make_model(); m.fit(tr[allcols].astype(float), tr.y.astype(int))
            X = te[allcols].astype(float).copy()
            rec = pd.DataFrame({'body':te.body.values,'date':te.date.values,
                                'y':te.y.astype(int).values,
                                'p_base':m.predict_proba(X)[:,1]})
            base_b = auc(rec.y, rec.p_base)
            for bname in ORDER:
                cols = blocks[bname]
                drops, ps = [], []
                for _ in range(repeats):
                    Xp = X.copy()
                    Xp[cols] = Xp[cols].values[rng.permutation(len(Xp))]
                    p = m.predict_proba(Xp)[:,1]; ps.append(p)
                    drops.append(base_b - auc(rec.y, p))
                rec['p_perm_'+bname] = np.mean(ps, axis=0)
                keep = [c for c in allcols if c not in cols]
                mw = make_model(); mw.fit(tr[keep].astype(float), tr.y.astype(int))
                pw = mw.predict_proba(te[keep].astype(float))[:,1]
                rec['p_without_'+bname] = pw
                body_rows.append(dict(config=cfg, body=body, block=bname,
                    n_test=len(te), base_auc_body=base_b,
                    dependence_body=float(np.mean(drops)),
                    dependence_body_sd=float(np.std(drops)),
                    ablation_gain_body=float(base_b - auc(rec.y, pw))))
            oof.append(rec)
            print(cfg, body, 'n', len(te), flush=True)
        o = pd.concat(oof, ignore_index=True)
        y, body = o.y.values, o.body.values
        base = macro(y, o.p_base.values, body)
        campaigns = o.groupby(['body','date']).indices
        keys = list(campaigns)
        boot = [np.concatenate([campaigns[keys[i]] for i in
                rng.choice(len(keys), size=len(keys), replace=True)])
                for _ in range(B)]
        for bname in ORDER:
            dep = base - macro(y, o['p_perm_'+bname].values, body)
            gain = base - macro(y, o['p_without_'+bname].values, body)
            bd, bg = [], []
            for idx in boot:
                b0 = macro(y[idx], o.p_base.values[idx], body[idx])
                bd.append(b0 - macro(y[idx], o['p_perm_'+bname].values[idx], body[idx]))
                bg.append(b0 - macro(y[idx], o['p_without_'+bname].values[idx], body[idx]))
            q = lambda v: (float(np.percentile(v,2.5)), float(np.percentile(v,97.5)))
            dlo,dhi = q(bd); glo,ghi = q(bg)
            sds = [r['dependence_body_sd'] for r in body_rows
                   if r['config']==cfg and r['block']==bname]
            deps_b = [r['dependence_body'] for r in body_rows
                      if r['config']==cfg and r['block']==bname]
            gains_b = [r['ablation_gain_body'] for r in body_rows
                       if r['config']==cfg and r['block']==bname]
            rows.append(dict(config=cfg, scenario='body_new', model='hgb', block=bname,
                block_label=LABELS[bname].replace('\n',' '),
                n_vars=len(blocks[bname]), n_test=len(o), n_bodies=o.body.nunique(),
                base_auc=base, base_auc_pooled=auc(y, o.p_base.values),
                dependence=dep, dependence_lo=dlo, dependence_hi=dhi,
                dependence_repeat_sd=float(np.mean(sds)),
                dependence_body_min=float(np.min(deps_b)),
                dependence_body_max=float(np.max(deps_b)),
                ablation_gain=gain, ablation_gain_lo=glo, ablation_gain_hi=ghi,
                ablation_gain_body_min=float(np.min(gains_b)),
                ablation_gain_body_max=float(np.max(gains_b))))
    return pd.DataFrame(rows), pd.DataFrame(body_rows)

def figure(tab, body_tab, out):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    titles = {'probe4_5bodies':'probe4, five bodies (primary)',
              'probe4_4bodies':'probe4, four bodies, core5 rows',
              'core5_4bodies':'core5, four bodies, same rows'}
    body_names = {'verde':'Rio Verde','santiago':'Rio Santiago',
                  'cajititlan':'Cajititlan','zapotlan':'Zapotlan',
                  'zula_lerma':'Zula-Lerma','zula':'Zula-Lerma'}
    pos_c, neg_c = '#0b7a6e', '#d95f02'
    XLIM = (-0.075, 0.12)
    fig, axes = plt.subplots(1,3,figsize=(14,5.8),sharex=True,sharey=True)
    ypos = np.arange(len(ORDER))[::-1]
    for ax, cfg in zip(axes, CONFIGS):
        d = tab[tab.config==cfg].set_index('block')
        for i, b in enumerate(ORDER):
            r = d.loc[b]; yv = ypos[i]
            for val, lo, hi, dy, marker in [
                    (r.dependence, r.dependence_lo, r.dependence_hi, .18, 'o'),
                    (r.ablation_gain, r.ablation_gain_lo, r.ablation_gain_hi, -.18, '^')]:
                c = pos_c if val >= 0 else neg_c
                ax.errorbar(val, yv+dy, xerr=[[val-lo],[hi-val]], fmt=marker, ms=6,
                            color=c, ecolor=c, capsize=2.5, lw=1.2, zorder=4)
                # value label clear of whisker and per-body points
                lx = min(hi, XLIM[1]-0.012) if val>=0 else max(lo, XLIM[0]+0.012)
                ax.annotate(f'{val:.3f}', (lx, yv+dy),
                            xytext=(7 if val>=0 else -7,0), textcoords='offset points',
                            ha='left' if val>=0 else 'right', va='center', fontsize=7,
                            bbox=dict(boxstyle='round,pad=0.15', fc='white', ec='none', alpha=.75),
                            zorder=5)
            bp = body_tab[(body_tab.config==cfg)&(body_tab.block==b)]
            for col, dy, marker in [('dependence_body',.18,'o'),
                                    ('ablation_gain_body',-.18,'^')]:
                clipped = []
                for _, br in bp.iterrows():
                    val = br[col]
                    if XLIM[0] <= val <= XLIM[1]:
                        ax.scatter([val],[yv+dy], s=16, marker=marker, color='0.45',
                                   alpha=.6, zorder=2, linewidths=0)
                    else:
                        clipped.append((val, br.body))
                if clipped:  # label only the largest clipped extreme
                    val, body = max(clipped)
                    ax.annotate(f"{body_names.get(body, body)} {val:.3f}",
                        xy=(XLIM[1]-0.002, yv+dy), xytext=(XLIM[1]-0.038, yv+dy+( -0.55 if i==0 else 0.42)),
                        fontsize=7.5, ha='center',
                        arrowprops=dict(arrowstyle='->', color='0.3', lw=1),
                        bbox=dict(boxstyle='round,pad=0.2', fc='white', ec='0.7', alpha=.95),
                        zorder=6)
        ax.axvline(0, color='black', lw=.8)
        ax.set_xlim(*XLIM)
        ax.set_title(f"{titles[cfg]}" + chr(10) + f"n={int(d.n_test.iloc[0]):,}, base macro AUC "
                     f"{d.base_auc.iloc[0]:.3f}", fontsize=10)
        ax.set_xlabel('Macro AUC difference', fontsize=9); ax.grid(axis='x', alpha=.25)
    axes[0].set_yticks(ypos); axes[0].set_yticklabels([LABELS[b] for b in ORDER], fontsize=9)
    fig.suptitle('Model dependence concentrates on antecedent hydroclimate,' + chr(10) +
                 'but the ablation gain is moderate and depends on the body set',
                 fontsize=13, fontweight='bold')
    handles = [Line2D([],[],marker='o',color=pos_c,ls='none',label='Dependence (permutation drop)'),
               Line2D([],[],marker='^',color=pos_c,ls='none',label='Paired ablation gain (full minus retrained without block)'),
               Line2D([],[],marker='o',color='0.45',ls='none',ms=4,label='One held-out body (circle dependence, triangle gain)'),
               Line2D([],[],marker='o',color=neg_c,ls='none',label='Negative dependence'),
               Line2D([],[],marker='^',color=neg_c,ls='none',label='Negative ablation gain')]
    fig.legend(handles=handles, loc='lower center', ncol=2, fontsize=8.5, frameon=False,
               bbox_to_anchor=(.5,-.04))
    fig.text(.5,-.10,'HGB, full = probe+full_reduced, body_new (leave-one-body-out), '
             '30 permutation repeats (mean shown). Points, base and whiskers all use macro AUC '
             '(mean of per-body AUCs). Whiskers: campaign-block bootstrap 95% intervals with '
             'trained models fixed, conditional on the available bodies; grey marks show each '
             'held-out body. Axis clipped at 0.12; arrow marks the clipped extreme. '
             'Fixed block order. Dependence is what the trained model uses, not a causal effect.',
             ha='center', fontsize=8, wrap=True)
    fig.tight_layout(rect=[0,.08,1,.92]); fig.savefig(out, dpi=300, bbox_inches='tight')
    plt.close(fig)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--table', default=str(TABLE))
    ap.add_argument('--out', default=None)
    ap.add_argument('--repeats', type=int, default=30)
    ap.add_argument('--B', type=int, default=200)
    ap.add_argument('--figure-only', action='store_true',
                    help='redraw figure from existing CSVs in --out')
    a = ap.parse_args(); t0 = time.time()
    out = Path(a.out) if a.out else output('block_importance'); out.mkdir(parents=True, exist_ok=True)
    if a.figure_only:
        tab = pd.read_csv(out/'block_dependence_ablation.csv')
        body_tab = pd.read_csv(out/'block_dependence_by_body.csv')
        figure(tab, body_tab, out/'block_dependence_ablation.png')
        print('figure redrawn from CSVs'); return
    tab, body_tab = run(load(a.table), a.repeats, a.B)
    tab.to_csv(out/'block_dependence_ablation.csv', index=False)
    body_tab.to_csv(out/'block_dependence_by_body.csv', index=False)
    figure(tab, body_tab, out/'block_dependence_ablation.png')
    meta = dict(table=str(a.table), repeats=a.repeats, bootstrap_B=a.B, seconds=round(time.time()-t0,1),
        note='Hydroclimate grouped; probe4 five bodies n=3647 primary (pH QC), probe4/core5 same 3169 rows; '
             'dependence vs paired ablation gain, macro AUC throughout, conditional intervals, '
             'per-body points for both, axis clipped 0.12; no SHAP.')
    (out/'block_dependence_meta.json').write_text(json.dumps(meta, indent=2))
    print(tab.to_string(index=False)); print('seconds', meta['seconds'])

if __name__ == '__main__':
    main()
