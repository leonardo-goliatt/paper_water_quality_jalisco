#!/usr/bin/env python3
"""Generate paper figures and figures_data.json from experiment tables."""
import argparse, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.titlesize':11,'axes.labelsize':10,'legend.fontsize':8,'figure.dpi':200,'savefig.dpi':300,'axes.spines.top':False,'axes.spines.right':False})
COLORS={'Logistic/Ridge':'#0072B2','RF':'#E69F00','HGB':'#009E73','GMM-MoE':'#CC79A7','GMR':'#D55E00','Prevalence':'#999999'}
BODY={'cajititlan':'Cajititlán','zapotlan':'Zapotlán','santiago':'Santiago','zula_lerma':'Zula-Lerma','verde':'Río Verde'}
SCHEME={'random':'Random','station':'New station','campaign':'New campaign','temporal':'Future years','body':'New body','body_time':'New body + future'}

def save(fig,out,name):
    for ext in ['png','pdf']:
        fig.savefig(out/f'{name}.{ext}',bbox_inches='tight')
    plt.close(fig)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--results',type=Path,default=Path('results_core5_full'));ap.add_argument('--cheap',type=Path,default=Path('/home/hatch/workspace/paper_water_quality_jalisco_figdata/results_cheap_sensors.csv'));ap.add_argument('--out',type=Path,default=Path('paper_figures'));a=ap.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    required=a.results/'tables'/'table_02_classification_macro.csv'
    if not required.exists():
        candidates=[Path('results'),Path('results_core5_full'),Path('results_core5')]
        found=[c for c in candidates if (c/'tables'/'table_02_classification_macro.csv').exists()]
        if found:
            print(f'Using complete results from {found[0]}')
            a.results=found[0]
        else:
            raise SystemExit(
                f'Missing {required}. Run the full experiment first:\n'
                '  rm -rf results\n'
                '  python run_experiments.py\n'
                '  python validate_results.py --results results\n'
                '  python make_paper_figures.py --results results --cheap results_cheap_sensors.csv'
            )
    T=a.results/'tables';data={}
    flow=pd.read_csv(a.results/'sample_flow.csv');cls=pd.read_csv(T/'table_02_classification_macro.csv');cheap=pd.read_csv(a.cheap);adapt=pd.read_csv(T/'table_06_adaptation_macro.csv');budget=pd.read_csv(T/'table_07_budget_macro.csv');cal=pd.read_csv(T/'table_12_raw_vs_calibrated.csv');reg=pd.read_csv(T/'table_04_regression_macro.csv')
    # Fig1 prevalence
    f=flow[flow.n_core>0].copy();f['label']=f.body.map(BODY)
    fig,ax=plt.subplots(1,2,figsize=(8.5,3.4),gridspec_kw={'width_ratios':[1,1.25]})
    ax[0].barh(f.label,f.n_core,color='#0072B2');ax[0].set_xlabel('Complete core5 cases');ax[0].set_title('A. Eligible cases')
    for i,v in enumerate(f.n_core):ax[0].text(v+25,i,f'{v:,}',va='center')
    ax[0].set_xlim(0,f.n_core.max()*1.18)
    ax[1].barh(f.label,100*f.fraction_gt_10000,color='#D55E00');ax[1].set_xlabel('Fecal coliforms > 10,000 MPN/100 mL (%)');ax[1].set_title('B. Event prevalence');ax[1].set_xlim(0,88)
    for i,v in enumerate(100*f.fraction_gt_10000):ax[1].text(v+1.5,i,f'{v:.1f}%',va='center')
    fig.tight_layout();save(fig,a.out,'fig01_sample_and_prevalence');data['fig01']=f.to_dict('records')
    # Fig2 transfer gap
    schemes=['random','station','campaign','temporal','body','body_time'];models=['Logistic/Ridge','RF','HGB','GMM-MoE']
    fig,ax=plt.subplots(figsize=(8.5,4.2));x=np.arange(len(schemes));w=.19
    for j,m in enumerate(models):
        d=cls[(cls.model==m)].set_index('scheme').reindex(schemes);ax.bar(x+(j-1.5)*w,d.auc,w,label=m,color=COLORS[m]);ax.errorbar(x+(j-1.5)*w,d.auc,yerr=d.auc_sd.fillna(0),fmt='none',ecolor='black',elinewidth=.7,capsize=2)
    ax.axhline(.5,color='black',ls='--',lw=1);ax.set_xticks(x,[SCHEME[s] for s in schemes]);ax.set_ylabel('Macro AUC');ax.set_ylim(.42,.96);ax.legend(ncol=2,frameon=False);ax.set_title('Transfer gap across validation designs (core5)')
    fig.tight_layout();save(fig,a.out,'fig02_transfer_gap');data['fig02']=cls[cls.model.isin(models)&cls.scheme.isin(schemes)].to_dict('records')
    # Fig3 cheap subsets logistic
    order=['temp+EC','temp+pH+EC','EC+turbidity','DO+turbidity','core4_no_turbidity','core4_no_DO','EC+DO+turbidity','pH+DO+turbidity','core5']
    labels={'temp+EC':'Temp+EC','temp+pH+EC':'Temp+pH+EC','EC+turbidity':'EC+Turb','DO+turbidity':'DO+Turb','core4_no_turbidity':'Core4, no turbidity','core4_no_DO':'Core4, no DO','EC+DO+turbidity':'EC+DO+Turb','pH+DO+turbidity':'pH+DO+Turb','core5':'Core5'}
    macro=cheap[cheap.model=='Logistic'].groupby(['scheme','sensor_set'])[['auc','ap','brier','capture30']].mean().reset_index()
    fig,ax=plt.subplots(1,2,figsize=(9,4.4),sharey=True);y=np.arange(len(order))
    for axx,scheme,title in zip(ax,['body','body_time'],['A. New body','B. New body + future years']):
        d=macro[macro.scheme==scheme].set_index('sensor_set').reindex(order);cols=['#D55E00' if s=='pH+DO+turbidity' else '#0072B2' if s=='core5' else '#BDBDBD' for s in order]
        axx.barh(y,d.auc,color=cols);axx.axvline(.5,color='black',ls='--',lw=1);axx.set_yticks(y,[labels[s] for s in order]);axx.set_xlabel('Macro AUC, logistic regression');axx.set_title(title);axx.set_xlim(.38,.84)
        for i,v in enumerate(d.auc):axx.text(v+.008,i,f'{v:.3f}',va='center',fontsize=8)
    fig.tight_layout();save(fig,a.out,'fig03_cheap_sensor_subsets');data['fig03']=macro.to_dict('records')
    # Fig4 adaptation
    fig,ax=plt.subplots(1,2,figsize=(9,4),sharex=True)
    for model in ['Logistic/Ridge','RF']:
        for method,ls in [('source_only','--'),('local_intercept','-'),('pooled_weighted','-.'),('local_only',':')]:
            d=adapt[(adapt.model==model)&(adapt.method==method)].sort_values('k')
            if len(d):ax[0].plot(d.k,d.auc,marker='o',ls=ls,color=COLORS[model],label=f'{model}: {method}');ax[1].plot(d.k,d.brier,marker='o',ls=ls,color=COLORS[model])
    ax[0].set_ylabel('Macro AUC');ax[0].set_title('A. Ranking');ax[1].set_ylabel('Macro Brier score');ax[1].set_title('B. Probability error')
    for axx in ax:axx.set_xlabel('Recent local samples');axx.grid(alpha=.2)
    ax[0].legend(frameon=False,fontsize=7);fig.tight_layout();save(fig,a.out,'fig04_local_adaptation');data['fig04']=adapt.to_dict('records')
    # Fig5 budget
    fig,ax=plt.subplots(figsize=(8.5,4.4))
    for model in models:
        d=budget[(budget.scheme=='body_time')&(budget.model==model)&(budget.strategy=='risk')].sort_values('fraction')
        if len(d):ax.plot(100*d.fraction,100*d.recall,marker='o',color=COLORS[model],label=model)
    d=budget[(budget.scheme=='body_time')&(budget.strategy=='random')].groupby('fraction').recall.mean()
    ax.plot(100*d.index,100*d.values,color='black',ls='--',label='Random selection')
    ax.set_xlabel('Laboratory analyses selected (%)');ax.set_ylabel('Critical events captured (%)');ax.set_title('Laboratory prioritization in a new body and future years');ax.grid(alpha=.2);ax.legend(frameon=False)
    fig.tight_layout();save(fig,a.out,'fig05_laboratory_budget');data['fig05']=budget[budget.scheme=='body_time'].to_dict('records')
    # Fig6 calibration + regression
    fig,ax=plt.subplots(1,2,figsize=(9,4.2))
    for scheme,marker in [('body','o'),('body_time','s')]:
        d=cal[(cal.scheme==scheme)&cal.model.isin(models)]
        piv=d.pivot(index='model',columns='mode',values='brier')
        if {'raw_0.5','cal_0.5'}.issubset(piv.columns):
            for m in piv.index:ax[0].plot([0,1],[piv.loc[m,'raw_0.5'],piv.loc[m,'cal_0.5']],marker=marker,color=COLORS.get(m,'gray'),label=f'{m}, {SCHEME[scheme]}')
    ax[0].set_xticks([0,1],['Raw','Donor-calibrated']);ax[0].set_ylabel('Macro Brier score');ax[0].set_title('A. Calibration under transfer');ax[0].grid(alpha=.2);ax[0].legend(frameon=False,fontsize=7)
    d=reg[reg.scheme.isin(['temporal','body','body_time'])]
    for m in d.model.unique():
        dd=d[d.model==m].set_index('scheme').reindex(['temporal','body','body_time']);ax[1].plot(['Future','New body','New body + future'],dd.r2_log,marker='o',label=m,color=COLORS.get(m,'gray'))
    ax[1].axhline(0,color='black',ls='--',lw=1);ax[1].set_ylabel(r'$R^2$ for $\log_{10}$ fecal coliforms');ax[1].set_title('B. Concentration regression');ax[1].grid(alpha=.2);ax[1].legend(frameon=False,fontsize=7)
    fig.tight_layout();save(fig,a.out,'fig06_calibration_and_regression');data['fig06']={'calibration':cal.to_dict('records'),'regression':reg.to_dict('records')}
    (a.out/'figures_data.json').write_text(json.dumps({'source_results':str(a.results),'source_cheap':str(a.cheap),'figures':data},indent=2,ensure_ascii=False,default=str))
    print(f'Figures and JSON saved to {a.out.resolve()}')
if __name__=='__main__':main()
