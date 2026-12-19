#!/usr/bin/env python3
"""Retrospective within-body efficiency/equity frontier, not a per-campaign policy."""
import sys, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from pipeline.paths import TABLE, OOF, output
from pipeline.contract import read_oof, read_official
import numpy as np
import pandas as pd
OUT=output('final')
def justice(pred):
    out=[]; frontier=[]
    for (probe,scenario,cfg,mname),g in pred.groupby(['probe','scenario','config','model']):
        g=g.dropna(subset=['vulnerability_5km']).copy()
        if len(g)<50: continue
        # Define terciles on distinct body-coordinate sites, not repeated observations.
        # Ranking is a retrospective, within-held-body batch decision.
        st=g.groupby(['body','site'],as_index=False).agg(V=('vulnerability_5km','first'))
        st['vulnerability_tertile']=pd.qcut(st.V.rank(method='first'),3,labels=['low','middle','high'])
        g=g.merge(st[['body','site','vulnerability_tertile']],on=['body','site'],validate='many_to_one')
        # Ceil(30% of each held-body cohort), not a per-campaign budget.
        for alpha in [1,.75,.5,.25,0]:
            selected=np.zeros(len(g),bool)
            # percentile ranks within body
            pr=g.groupby('body')['p'].rank(pct=True); vr=g.groupby('body')['vulnerability_5km'].rank(pct=True)
            score=alpha*pr+(1-alpha)*vr
            for body,idx in g.groupby('body').groups.items():
                pos=np.where(g.index.isin(idx))[0]; k=max(1,int(math.ceil(.3*len(pos))))
                chosen=pos[np.argsort(-score.iloc[pos].values,kind="stable")[:k]]; selected[chosen]=True
            gg=g.copy(); gg['selected']=selected
            ev=gg.y.sum(); cap=gg.loc[selected,'y'].sum()/ev if ev else np.nan
            popw=np.nansum(gg.loc[selected,'y']*gg.loc[selected,'population_5km'])/np.nansum(gg.y*gg.population_5km)
            vulw=np.nansum(gg.loc[selected,'y']*gg.loc[selected,'marginalization_adjusted_population_weight_5km'])/np.nansum(gg.y*gg.marginalization_adjusted_population_weight_5km)
            by={}
            for t in ['low','middle','high']:
                s=gg[gg.vulnerability_tertile==t]; by[t]=dict(selection_rate=float(s.selected.mean()),event_capture=float(s.loc[s.selected,'y'].sum()/s.y.sum()) if s.y.sum() else np.nan,missed_events=int(s.loc[~s.selected,'y'].sum()),events=int(s.y.sum()),n=int(len(s)))
            frontier.append(dict(probe=probe,scenario=scenario,config=cfg,model=mname,alpha_risk=alpha,n=len(gg),n_selected=int(selected.sum()),actual_selection_fraction=float(selected.mean()),capture30_within_body=cap,population_weighted_capture=popw,marginalization_adjusted_population_weighted_capture=vulw,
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
    except Exception as e: raise RuntimeError('Figure generation failed') from e


def main():
    pred=read_oof(OOF,TABLE)
    coord=read_official(TABLE).set_index('row_id').loc[pred.row_id,['lat','lon']].round(6)
    pred['site']=[f'{lat:.6f}|{lon:.6f}' for lat,lon in coord.to_numpy()]
    macro=pd.read_csv(OUT/'ablation_macro.csv')
    just,front=justice(pred)
    just.to_csv(OUT/'justice_by_vulnerability.csv',index=False)
    front.to_csv(OUT/'efficiency_equity_frontier.csv',index=False)
    figure(macro,front)
if __name__=='__main__': main()
