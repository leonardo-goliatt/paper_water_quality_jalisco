"""Produce journal-oriented figures, numerical tables and a cautious results brief."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from .data import NAMES
from .models import MODELS
from .metrics import reliability

SCHEMES=["random","station","campaign","temporal","body","body_time"]
SLABEL={"random":"Random","station":"Station-held-out","campaign":"Month-held-out",
        "temporal":"Future period","body":"Body-held-out","body_time":"New body + future"}
COLORS={"Prevalence":"#8c8c8c","Logistic/Ridge":"#4C78A8","RF":"#E07B39","HGB":"#3B9279",
        "GMR":"#8C65AF","GMM-MoE":"#C04D60"}
METHOD_COLORS={"source_only":"#333333","local_only":"#8C65AF","pooled_weighted":"#3B9279",
               "local_intercept":"#E07B39"}
POLICY_COLORS={"random":"#777777","risk":"#3B9279","uncertainty":"#8C65AF",
               "hybrid":"#E07B39","oracle_bound":"#333333"}

def save(fig,figdir,name):
    fig.savefig(figdir/f"{name}.png",dpi=220,bbox_inches="tight",facecolor="white")
    fig.savefig(figdir/f"{name}.pdf",bbox_inches="tight",facecolor="white")
    plt.close(fig)
def label_body(x):return NAMES.get(x,x)
def md(df,digits=3):
    if df.empty:return "*No eligible results.*"
    x=df.copy()
    for c in x.select_dtypes(include="number"):
        x[c]=x[c].map(lambda v:f"{v:.{digits}f}" if np.isfinite(v) else "NA")
    x=x.fillna("NA")
    return "| "+" | ".join(map(str,x.columns))+" |\n| "+" | ".join(["---"]*len(x.columns))+" |\n"+"\n".join("| "+" | ".join(map(str,row))+" |" for row in x.to_numpy())
def macro_table(c,cols):
    g=c.groupby(["scheme","model"],sort=False)
    return g.agg(folds=("fold","nunique"),**{metric:(metric,"mean") for metric in cols},
                 auc_sd=("auc","std")).reset_index()

def build_report(out,cfg):
    out=Path(out); figs=out/"figures";tbl=out/"tables"
    figs.mkdir(exist_ok=True);tbl.mkdir(exist_ok=True)
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,
                         "axes.labelsize":10,"axes.titlesize":11,"pdf.fonttype":42,
                         "axes.grid":False,"figure.dpi":120})
    primary=cfg["primary_threshold"]
    c=pd.read_csv(out/"classification_metrics.csv")
    r=pd.read_csv(out/"regression_metrics.csv")
    u=pd.read_csv(out/"uncertainty_metrics.csv")
    p=pd.read_csv(out/"predictions.csv.gz",parse_dates=["date"])
    sel=(c.feature_set=="core5")&(c.class_cut==primary)
    cp=c[sel&(c["mode"]=="cal_0.5")].copy()
    op=c[sel&(c["mode"]=="cal_target90")].copy()
    rp=r[(r.feature_set=="core5")&(r.class_cut==primary)].copy()
    pp=p[(p.feature_set=="core5")&(p.class_cut==primary)]
    audit=pd.read_csv(out/"sample_flow.csv")
    ad=pd.read_csv(out/"adaptation_metrics.csv")
    budget=pd.read_csv(out/"budget_metrics.csv")
    regimes=pd.read_csv(out/"regime_profiles.csv")
    st=pd.read_csv(out/"regime_stability.csv")
    cm=macro_table(cp,["auc","ap","brier","ece","sensitivity","specificity"])
    om=macro_table(op,["auc","brier","sensitivity","specificity","ppv"])
    rm=rp.groupby(["scheme","model"])[["r2_log","mae_log","rmse_log","coverage90","interval_width_log",
                                       "native_coverage90","native_width_log"]].mean().reset_index()
    # Avoid pooling repeated random simulations as distinct folds: average repeats first.
    bm=budget.groupby(["scheme","fold","model","fraction","strategy"])[["recall","precision","actual_fraction",
              "expected_random_recall","oracle_recall","n_analyzed","events_found","events_missed"]].mean().reset_index()
    bsum=bm.groupby(["scheme","model","fraction","strategy"])[["recall","precision","actual_fraction",
              "expected_random_recall","oracle_recall"]].mean().reset_index()
    am=ad.groupby(["model","method","k"]).agg(bodies=("body","nunique"),auc=("auc","mean"),brier=("brier","mean"),
                                              ap=("ap","mean"),sensitivity=("sensitivity","mean"),
                                              specificity=("specificity","mean")).reset_index()
    for name,d in [("table_01_sample_flow",audit),("table_02_classification_macro",cm),("table_03_operating_point_macro",om),
                   ("table_04_regression_macro",rm),("table_05_transfer_by_body",cp[cp.scheme.isin(["body","body_time"])]),
                   ("table_06_adaptation_macro",am),("table_07_budget_macro",bsum),
                   ("table_08_uncertainty",u[(u.feature_set=="core5")&(u.class_cut==primary)]),
                   ("table_09_sensor_threshold_sensitivity",c[(c["mode"]=="cal_0.5")&(~sel)]),
                   ("table_10_regime_profiles",regimes)]:
        d.to_csv(tbl/f"{name}.csv",index=False)
    cir=c[sel & c["mode"].isin(["raw_0.5","cal_0.5"])]
    rawcal=cir.groupby(["scheme","model","mode"])[["auc","ap","brier","ece","sensitivity","specificity"]].mean().reset_index()
    rawcal.to_csv(tbl/"table_12_raw_vs_calibrated.csv",index=False)
    integrated=pd.DataFrame()
    if (out/"adapted_budget_metrics.csv").exists():
        ab=pd.read_csv(out/"adapted_budget_metrics.csv")
        abr=ab.groupby(["body","model","method","k","fraction","strategy"])[["recall","precision","actual_fraction"]].mean().reset_index()
        integrated=abr.groupby(["model","method","k","fraction","strategy"]).agg(
            bodies=("body","nunique"),recall=("recall","mean"),precision=("precision","mean"),
            actual_fraction=("actual_fraction","mean")).reset_index()
        integrated.to_csv(tbl/"table_13_adaptation_and_budget.csv",index=False)
        g=integrated[(integrated.model=="RF")&(integrated.strategy=="risk")&(integrated.fraction==.5)]
        if not g.empty:
            fig,ax=plt.subplots(figsize=(7.6,4.0))
            maxb=int(g.bodies.max());base=g[g.method=="source_only"]
            if len(base):ax.axhline(base.recall.iloc[0]*100,ls="--",color="#333333",label="Source only (k=0)")
            for method in ["local_only","pooled_weighted","local_intercept"]:
                v=g[(g.method==method)&(g.bodies==maxb)].sort_values("k")
                ax.plot(v.k,v.recall*100,"o-",label=method.replace("_"," "),color=METHOD_COLORS[method])
            ax.set(xlabel="Local labelled observations (k)",ylabel="High-CF events detected (%)",
                   title="RF: local adaptation and 50% analysis budget",ylim=(0,100))
            ax.legend(frameon=False,fontsize=9);fig.tight_layout();save(fig,figs,"fig10_adaptation_budget")
    # Matched sensor ablation rows (same fold, same subset).
    matched=[]
    for a,b,label in [("core4_no_do","core4","add DO"),("core4","core5","add turbidity")]:
        left=c[(c.feature_set==a)&(c.class_cut==primary)&(c["mode"]=="cal_0.5")]
        right=c[(c.feature_set==b)&(c.class_cut==primary)&(c["mode"]=="cal_0.5")]
        m=left.merge(right,on=["scheme","fold","model","class_cut","n_test"],suffixes=("_base","_added"))
        if not m.empty:
            m["comparison"]=label;m["delta_auc"]=m.auc_added-m.auc_base;m["delta_brier"]=m.brier_added-m.brier_base
            matched.append(m[["comparison","scheme","fold","model","n_test","auc_base","auc_added","delta_auc","brier_base","brier_added","delta_brier"]])
    if matched:pd.concat(matched,ignore_index=True).to_csv(tbl/"table_11_matched_sensor_ablation.csv",index=False)
    # 01: Prevalence and number of eligible observations by body
    fig,ax=plt.subplots(1,2,figsize=(10,3.3))
    bodies=[label_body(x) for x in audit.body]; xx=np.arange(len(bodies))
    ax[0].bar(xx,audit.n_raw,color="#B8C9D4",label="Original")
    ax[0].bar(xx,audit.n_core,color="#346B88",label="Eligible")
    ax[0].set_ylabel("Observations");ax[0].set_xticks(xx,bodies,rotation=23,ha="right");ax[0].legend(frameon=False)
    ax[1].bar(xx,audit.fraction_gt_10000*100,color="#B45F46")
    for i,v in enumerate(audit.fraction_gt_10000):ax[1].text(i,v*100+1,f"{v:.0%}",ha="center",fontsize=9)
    ax[1].set_ylim(0,108);ax[1].set_ylabel("CF > 10,000 (%)");ax[1].set_xticks(xx,bodies,rotation=23,ha="right")
    ax[0].set_title("Coverage of historical observations");ax[1].set_title("Differences in contamination prevalence")
    fig.tight_layout();save(fig,figs,"fig01_data_coverage")
    # 02: time series of monthly medians by body. No interpolation across gaps.
    # Use unique observations from station-held-out (or temporal smoke-test set).
    q=pp[(pp.scheme=="station")&(pp.model=="RF")]
    if q.empty:q=pp[(pp.scheme=="temporal")&(pp.model=="RF")]
    if not q.empty:
        fig,axes=plt.subplots(len(bodies),1,figsize=(10,2.0*len(bodies)),sharex=True)
        for ax,(body,g) in zip(np.atleast_1d(axes),q.groupby("body",sort=True)):
            s=g.groupby(g.date.dt.to_period("M")).cf.median()
            ax.scatter(s.index.to_timestamp(),s,c="#346B88",s=12,alpha=.75)
            ax.axhline(primary,color="#BD6048",ls="--",lw=1)
            ax.set_yscale("log");ax.set_ylabel(label_body(body))
        axes[-1].set_xlabel("Date");fig.supylabel("Monthly median CF (log scale; unit provisional)",x=.01)
        fig.tight_layout(rect=(.04,0,1,1));save(fig,figs,"fig02_temporal_patterns")
    # 03: model × validation protocol AUC
    models=[m for m in MODELS if m in cm.model.unique()]
    schemes=[s for s in SCHEMES if s in cm.scheme.unique()]
    z=cm.pivot(index="model",columns="scheme",values="auc").reindex(index=models,columns=schemes)
    fig,ax=plt.subplots(figsize=(10,4.3));im=ax.imshow(z,cmap="RdYlGn",vmin=.4,vmax=.9,aspect="auto")
    for i in range(len(z)):
        for j in range(len(z.columns)):
            v=z.iloc[i,j];ax.text(j,i,f"{v:.2f}" if np.isfinite(v) else "NA",ha="center",va="center",color="#202020",fontsize=11)
    ax.set_xticks(range(len(schemes)),[SLABEL[s] for s in schemes],rotation=22,ha="right")
    ax.set_yticks(range(len(models)),models);ax.set_title("AUC-ROC by validation protocol (unweighted fold mean)")
    fig.colorbar(im,ax=ax,label="AUC-ROC",shrink=.8);fig.tight_layout();save(fig,figs,"fig03_transfer_auc")
    # 04: calibrated discrimination and actual calibration (pooled holdout)
    selected=[s for s in ["temporal","body_time"] if s in schemes]
    fig,axes=plt.subplots(1,len(selected),figsize=(5.2*len(selected),4.3),squeeze=False)
    for ax,sch in zip(axes[0],selected):
        ax.plot([0,1],[0,1],ls="--",color="#999999",lw=1,label="Perfect")
        for name in ["Logistic/Ridge","RF","HGB","GMR","GMM-MoE"]:
            g=pp[(pp.scheme==sch)&(pp.model==name)]
            if g.empty:continue
            rel=pd.DataFrame(reliability(g.y.to_numpy(),g.p_cal.to_numpy()))
            ax.plot(rel.mean_p,rel.observed,"o-",color=COLORS[name],label=name,ms=4)
        ax.set(xlim=(0,1),ylim=(0,1),xlabel="Predicted probability",ylabel="Observed event fraction",title=SLABEL[sch])
    axes[0,-1].legend(frameon=False,fontsize=8,loc="upper left")
    fig.tight_layout();save(fig,figs,"fig04_probability_calibration")
    # 05: descriptive GMM regimes, median physical values with interpretable labels
    columns=["temperature","ph","do","ec"]
    m=regimes[columns].to_numpy();z=(m-m.mean(0))/np.maximum(m.std(0),1e-8)
    fig,ax=plt.subplots(figsize=(7.8,3.8));im=ax.imshow(z,cmap="coolwarm",vmin=-2,vmax=2,aspect="auto")
    for i in range(len(z)):
        for j in range(4):ax.text(j,i,f"{m[i,j]:.1f}",ha="center",va="center",fontsize=10)
    ax.set_xticks(np.arange(4),["Temperature","pH","Dissolved O₂","Conductivity"])
    ax.set_yticks(np.arange(len(z)),[f"R{int(k)} (n={int(n)}; {v:.0%} high CF)" for k,n,v in regimes[["regime","n","fraction_above"]].to_numpy()])
    ax.set_title("Exploratory regimes: median values (colour = relative median)")
    fig.colorbar(im,ax=ax,label="Standardized across regimes",shrink=.85)
    fig.tight_layout();save(fig,figs,"fig05_regimes")
    # 06: adaptation curves per model; body means only if k is common to every body.
    if not am.empty:
        fig,axes=plt.subplots(len(cfg["adapt_models"]),2,figsize=(10,3.3*len(cfg["adapt_models"])),squeeze=False)
        for i,model in enumerate(cfg["adapt_models"]):
            a=am[am.model==model]
            for j,metric in enumerate(["auc","brier"]):
                ax=axes[i,j]
                base=a[a.method=="source_only"]
                if len(base):ax.axhline(base[metric].iloc[0],color=METHOD_COLORS["source_only"],ls="--",label="Source only (k=0)")
                maxb=int(a.bodies.max()) if len(a) else 0
                for method in ["local_only","pooled_weighted","local_intercept"]:
                    v=a[(a.method==method)&(a.bodies==maxb)].sort_values("k")
                    ax.plot(v.k,v[metric],"o-",color=METHOD_COLORS[method],label=method.replace("_"," "),ms=4)
                ax.set_xlabel("Local labelled observations (k)");ax.set_ylabel("AUC-ROC" if metric=="auc" else "Brier score ↓")
                ax.set_title(f"{model}: common target bodies")
        axes[0,0].legend(frameon=False,fontsize=8)
        fig.tight_layout();save(fig,figs,"fig06_local_adaptation")
    # 07: Budget curve under equal within-body/month allocations, fixed RF chosen a priori.
    choices=[s for s in ["temporal","body_time"] if s in bsum.scheme.unique()]
    if choices:
        fig,axes=plt.subplots(1,len(choices),figsize=(5.2*len(choices),4.1),squeeze=False)
        for ax,sch in zip(axes[0],choices):
            for strategy in POLICY_COLORS:
                g=bsum[(bsum.scheme==sch)&(bsum.model=="RF")&(bsum.strategy==strategy)].sort_values("fraction")
                ax.plot(g.actual_fraction*100,g.recall*100,"o-",color=POLICY_COLORS[strategy],
                        ls="--" if strategy=="oracle_bound" else "-",label=strategy.replace("_"," "),ms=4)
            ax.set(xlim=(0,102),ylim=(0,105),xlabel="Samples analysed (%)",ylabel="High-CF events detected (%)",title=SLABEL[sch])
        axes[0,0].legend(frameon=False,fontsize=8,loc="upper left")
        fig.tight_layout();save(fig,figs,"fig07_monitoring_budget")
    # 08: selective risk (retaining low-uncertainty predictions)
    s=pd.read_csv(out/"selective_risk.csv")
    s=s[(s.feature_set=="core5")&(s.class_cut==primary)&(s.model=="RF")&s.scheme.isin(selected)]
    fig,axes=plt.subplots(1,len(selected),figsize=(5.1*len(selected),3.7),squeeze=False)
    for ax,sch in zip(axes[0],selected):
        for strategy,col in [("entropy","#3B9279"),("low_density","#8C65AF")]:
            v=s[(s.scheme==sch)&(s.strategy==strategy)].groupby("requested_coverage")[["coverage","brier"]].mean().reset_index()
            ax.plot(v.coverage*100,v.brier,"o-",label=strategy.replace("_"," "),color=col)
        ax.set(xlabel="Retained predictions (%)",ylabel="Brier score ↓",title=SLABEL[sch])
    axes[0,0].legend(frameon=False);fig.tight_layout();save(fig,figs,"fig08_uncertainty_selective_risk")
    # 09: per-body performance (the fold average must not hide outliers).
    g=cp[(cp.model=="RF")&cp.scheme.isin(["body","body_time"])]
    if not g.empty:
        fig,axes=plt.subplots(1,2,figsize=(10,3.8))
        for ax,metric,ylabel in zip(axes,["auc","sensitivity"],["AUC-ROC","Sensitivity at p ≥ 0.5"]):
            piv=g.pivot(index="fold",columns="scheme",values=metric).reindex(audit.body)
            pos=np.arange(len(piv))
            for i,col in enumerate(piv.columns):ax.bar(pos+(i-(len(piv.columns)-1)/2)*.36,piv[col],width=.34,label=SLABEL[col])
            ax.set_xticks(pos,[label_body(b) for b in piv.index],rotation=20,ha="right")
            ax.set_ylim(0,1.06);ax.set_ylabel(ylabel)
            if metric=="auc":ax.axhline(.5,color="#888888",ls="--",lw=1)
        axes[0].legend(frameon=False,fontsize=8);fig.tight_layout();save(fig,figs,"fig09_body_specific_RF")
    rawcal_rf=rawcal[rawcal.model=="RF"][["scheme","mode","brier","sensitivity","specificity"]]
    integrated_rf=integrated[(integrated.model=="RF")&(integrated.strategy=="risk")&
                              (integrated.fraction==.5)&(integrated.k.isin([0,20,50,100]))][
                              ["method","k","bodies","recall","precision"]] if not integrated.empty else pd.DataFrame()
    rf=cm[cm.model=="RF"][["scheme","folds","auc","ap","brier","sensitivity","specificity"]]
    rf_budget=bsum[(bsum.model=="RF")&(bsum.fraction==.5)&(bsum.strategy.isin(["random","risk","hybrid","oracle_bound"]))][["scheme","strategy","actual_fraction","recall","precision"]]
    adapt_summary=am[(am.model=="RF") & am.k.isin([0,5,20,50,100])][["method","k","bodies","auc","brier"]]
    rr=rm[(rm.model=="GMR")][["scheme","r2_log","mae_log","coverage90","interval_width_log","native_coverage90","native_width_log"]]
    opactual=om[om.model=="RF"][["scheme","sensitivity","specificity","brier"]]
    summary=f"""# Resultados exploratórios do estudo de Jalisco

**Não é validação operacional ou certificação sanitária.** Limiar CF>{primary:,} na unidade presumida NMP/100 mL; confirmar metadados da versão, limites analíticos e procedência. O conjunto contém medições potencialmente obtidas em campo; não comprova uso de sensores de baixo custo. Os modelos estimam condições contemporâneas, não antecipam eventos futuros em tempo real.

## População analítica
{md(audit[["body","n_raw","n_core4","n_core","stations_core","n_turbidity","fraction_gt_10000"]])}

Registros originais: **{int(audit.n_raw.sum())}**. Casos completos: **{int(audit.n_core.sum())}**. Corpos hídricos na análise primária de cinco variáveis: **{int((audit.n_core>0).sum())}**. Río Verde fica fora por ausência completa de turbidez, sem imputação. Esta análise exclui resultados CF não positivos e pH fora de 0–14; não corrige unidades suspeitas automaticamente. Consulte auditorias e manifestos.

## Classificação: Random Forest (média simples dos folds)

{md(rf)}

Resultados após calibração sigmoide em subconjunto reservado do treino, se aplicável. A seleção de hiperparâmetros é interna ao subconjunto de ajuste; o teste não participa. A ROC-AUC é discriminação; não é sensibilidade, acurácia ou garantia de segurança. Quatro corpos hídricos com turbidez não representam validação externa independente ampla. Consulte resultados por corpo e métricas brutas em classification_metrics.csv.

### Efeito da calibração (mesmo ponto de corte de 0,5)

{md(rawcal_rf)}

A calibração pode piorar a qualidade probabilística sob mudança de distribuição; por isso o resultado bruto também é mantido. Não escolher retroativamente a forma bruta/calibrada pelo melhor teste. Um esquema de calibração por grupos pode ter prevalência diferente do grupo-alvo.

### Limiar escolhido para sensibilidade aparente de 90% na calibração

{md(opactual)}

O limiar opera no teste sem ajuste; a sensibilidade-alvo de treinamento/calibração não garante a mesma sensibilidade em novos ambientes.

## GMR: regressão e intervalos (log10 CF)

{md(rr)}

A cobertura nominal de 90% não constitui garantia sob mudança de distribuição ou dependência de observações. Largura dos intervalos em unidades log10; avaliar utilidade prática, não apenas cobertura. Resultados por modelo e regime nas tabelas.

## Adaptação local: RF

{md(adapt_summary)}

Teste fixo após {cfg["cutoff"]}. Amostras locais anteriores são selecionadas do período mais recente sem observar rótulos para seleção. A comparação entre diferentes k é justa somente quando mantém os mesmos corpos-alvo (figura 06). Este protocolo utiliza classificadores RF/logísticos com hiperparâmetros fixos; não usa ajuste com resultados de teste. Não é demonstração de transferência México–Brasil.

## Simulação de orçamento: RF, fração nominal de 50%

{md(rf_budget)}

A política de cada cenário tem o mesmo número de exames, com cotas proporcionais por corpo/mês e arredondamento. Os resultados são médias dos folds (e das repetições de políticas estocásticas), não economia monetária; o limite oracular usa os rótulos exclusivamente PARA DESCREVER o máximo teórico, nunca como política disponível. Um evento não encontrado é uma amostra acima do limiar que não teria sido confirmada pela política simulada. A política híbrida pode incluir auditoria aleatória; não equivale a autorização de redução de testes obrigatórios.

## Integração da adaptação local e do orçamento (RF, 50% de amostras)

{md(integrated_rf)}

Seleção baseada no risco previsto depois da adaptação; o teste futuro permanece fixo e as cotas por mês/corpo são idênticas. O cenário não cobre custos de sensores, manutenção, transporte ou laboratório, nem comprova uso em tempo real.

## Regimes (exploratórios, todos os dados)

{md(regimes)}

ARI mediano da estabilidade de K fixo via bootstrap de estações: **{st.ari.median():.3f}**. GMM descritivo de todos os dados não é utilizado no treinamento dos modelos avaliados. Os agrupamentos não são categorias sanitárias.

## Figuras

Cada figura está disponível em PNG (visualização) e PDF (vetorial para preparação editorial). O mapa de estações depende do arquivo original de coordenadas, não fornecido.

## Limitações críticas e próximas etapas

- Verificar unidade, data dictionary, licença/versão e possíveis censuras dos resultados de coliformes; confirmar pH e demais valores suspeitos nas fontes.
- Não atribuir causalidade, origem humana/animal dos coliformes, exposição individual, potabilidade ou risco de adoecimento. O objetivo é priorização de vigilância de perigo ambiental.
- A amostragem histórica é irregular e agrupada; as médias de folds não são observações independentes, e o bootstrap de estações é condicional aos corpos e ignora parte da dependência temporal.
- O protocolo de adaptação e orçamento é retrospectivo; requer validação prospectiva em sensores reais, orçamento e logística locais antes de qualquer uso.
- As hipóteses e configurações foram formuladas depois de um piloto com estes dados: interpretar como estudo exploratório, reservar novos dados para confirmação. Não há dados meteorológicos nem coordenadas neste pacote.
- Não escolher modelos apenas pela maior AUC observada. Considerar calibração, erros críticos, generalização, intervalo de incerteza, curva de orçamento e comparações com baselines.
"""
    (out/"RESULTADOS.md").write_text(summary,encoding="utf-8")
