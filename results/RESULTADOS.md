# Resultados exploratórios do estudo de Jalisco

**Não é validação operacional ou certificação sanitária.** Limiar CF>10,000 na unidade presumida NMP/100 mL; confirmar metadados da versão, limites analíticos e procedência. O conjunto contém medições potencialmente obtidas em campo; não comprova uso de sensores de baixo custo. Os modelos estimam condições contemporâneas, não antecipam eventos futuros em tempo real.

## População analítica
| body | n_raw | n_core4 | n_core | stations_core | n_turbidity | fraction_gt_10000 |
| --- | --- | --- | --- | --- | --- | --- |
| cajititlan | 713.000 | 665.000 | 665.000 | 12.000 | 665.000 | 0.183 |
| santiago | 1962.000 | 1754.000 | 1726.000 | 13.000 | 1726.000 | 0.764 |
| verde | 484.000 | 432.000 | 0.000 | 0.000 | 0.000 | NA |
| zapotlan | 543.000 | 520.000 | 520.000 | 12.000 | 520.000 | 0.165 |
| zula_lerma | 279.000 | 276.000 | 258.000 | 7.000 | 258.000 | 0.717 |

Registros originais: **3981**. Casos completos: **3169**. Corpos hídricos na análise primária de cinco variáveis: **4**. Río Verde fica fora por ausência completa de turbidez, sem imputação. Esta análise exclui resultados CF não positivos e pH fora de 0–14; não corrige unidades suspeitas automaticamente. Consulte auditorias e manifestos.

## Classificação: Random Forest (média simples dos folds)

| scheme | folds | auc | ap | brier | sensitivity | specificity |
| --- | --- | --- | --- | --- | --- | --- |
| random | 1.000 | 0.877 | 0.899 | 0.142 | 0.850 | 0.760 |
| station | 5.000 | 0.856 | 0.843 | 0.172 | 0.853 | 0.696 |
| campaign | 5.000 | 0.865 | 0.879 | 0.149 | 0.841 | 0.728 |
| temporal | 1.000 | 0.885 | 0.923 | 0.138 | 0.836 | 0.739 |
| body | 4.000 | 0.659 | 0.581 | 0.208 | 0.581 | 0.570 |
| body_time | 4.000 | 0.677 | 0.619 | 0.208 | 0.581 | 0.537 |

Resultados após calibração sigmoide em subconjunto reservado do treino, se aplicável. A seleção de hiperparâmetros é interna ao subconjunto de ajuste; o teste não participa. A ROC-AUC é discriminação; não é sensibilidade, acurácia ou garantia de segurança. Quatro corpos hídricos com turbidez não representam validação externa independente ampla. Consulte resultados por corpo e métricas brutas em classification_metrics.csv.

### Efeito da calibração (mesmo ponto de corte de 0,5)

| scheme | mode | brier | sensitivity | specificity |
| --- | --- | --- | --- | --- |
| body | cal_0.5 | 0.208 | 0.581 | 0.570 |
| body | raw_0.5 | 0.198 | 0.539 | 0.567 |
| body_time | cal_0.5 | 0.208 | 0.581 | 0.537 |
| body_time | raw_0.5 | 0.243 | 0.391 | 0.710 |
| campaign | cal_0.5 | 0.149 | 0.841 | 0.728 |
| campaign | raw_0.5 | 0.148 | 0.819 | 0.748 |
| random | cal_0.5 | 0.142 | 0.850 | 0.760 |
| random | raw_0.5 | 0.141 | 0.824 | 0.785 |
| station | cal_0.5 | 0.172 | 0.853 | 0.696 |
| station | raw_0.5 | 0.170 | 0.815 | 0.728 |
| temporal | cal_0.5 | 0.138 | 0.836 | 0.739 |
| temporal | raw_0.5 | 0.141 | 0.780 | 0.794 |

A calibração pode piorar a qualidade probabilística sob mudança de distribuição; por isso o resultado bruto também é mantido. Não escolher retroativamente a forma bruta/calibrada pelo melhor teste. Um esquema de calibração por grupos pode ter prevalência diferente do grupo-alvo.

### Limiar escolhido para sensibilidade aparente de 90% na calibração

| scheme | sensitivity | specificity | brier |
| --- | --- | --- | --- |
| random | 0.913 | 0.542 | 0.142 |
| station | 0.878 | 0.666 | 0.172 |
| campaign | 0.902 | 0.631 | 0.149 |
| temporal | 0.808 | 0.755 | 0.138 |
| body | 0.637 | 0.466 | 0.208 |
| body_time | 0.598 | 0.510 | 0.208 |

O limiar opera no teste sem ajuste; a sensibilidade-alvo de treinamento/calibração não garante a mesma sensibilidade em novos ambientes.

## GMR: regressão e intervalos (log10 CF)

| scheme | r2_log | mae_log | coverage90 | interval_width_log | native_coverage90 | native_width_log |
| --- | --- | --- | --- | --- | --- | --- |
| body | -0.215 | 1.222 | 0.805 | 4.305 | 0.836 | 4.479 |
| body_time | -0.477 | 1.350 | 0.835 | 5.111 | 0.788 | 4.578 |
| campaign | 0.456 | 1.065 | 0.891 | 4.360 | 0.891 | 4.336 |
| random | 0.505 | 1.019 | 0.923 | 4.652 | 0.893 | 4.289 |
| station | 0.317 | 1.175 | 0.890 | 4.881 | 0.833 | 4.164 |
| temporal | 0.421 | 1.129 | 0.940 | 5.267 | 0.858 | 4.215 |

A cobertura nominal de 90% não constitui garantia sob mudança de distribuição ou dependência de observações. Largura dos intervalos em unidades log10; avaliar utilidade prática, não apenas cobertura. Resultados por modelo e regime nas tabelas.

## Adaptação local: RF

| method | k | bodies | auc | brier |
| --- | --- | --- | --- | --- |
| local_intercept | 5.000 | 4.000 | 0.699 | 0.166 |
| local_intercept | 20.000 | 4.000 | 0.699 | 0.174 |
| local_intercept | 50.000 | 4.000 | 0.699 | 0.163 |
| local_intercept | 100.000 | 4.000 | 0.699 | 0.164 |
| local_only | 5.000 | 4.000 | 0.500 | 0.183 |
| local_only | 20.000 | 4.000 | 0.500 | 0.176 |
| local_only | 50.000 | 4.000 | 0.728 | 0.146 |
| local_only | 100.000 | 4.000 | 0.717 | 0.143 |
| pooled_weighted | 5.000 | 4.000 | 0.687 | 0.180 |
| pooled_weighted | 20.000 | 4.000 | 0.711 | 0.169 |
| pooled_weighted | 50.000 | 4.000 | 0.733 | 0.157 |
| pooled_weighted | 100.000 | 4.000 | 0.721 | 0.158 |
| source_only | 0.000 | 4.000 | 0.699 | 0.192 |

Teste fixo após 2022-01-01. Amostras locais anteriores são selecionadas do período mais recente sem observar rótulos para seleção. A comparação entre diferentes k é justa somente quando mantém os mesmos corpos-alvo (figura 06). Este protocolo utiliza classificadores RF/logísticos com hiperparâmetros fixos; não usa ajuste com resultados de teste. Não é demonstração de transferência México–Brasil.

## Simulação de orçamento: RF, fração nominal de 50%

| scheme | strategy | actual_fraction | recall | precision |
| --- | --- | --- | --- | --- |
| body | hybrid | 0.500 | 0.567 | 0.486 |
| body | oracle_bound | 0.500 | 0.795 | 0.640 |
| body | random | 0.500 | 0.500 | 0.458 |
| body | risk | 0.500 | 0.596 | 0.505 |
| body_time | hybrid | 0.499 | 0.525 | 0.502 |
| body_time | oracle_bound | 0.499 | 0.786 | 0.655 |
| body_time | random | 0.499 | 0.504 | 0.480 |
| body_time | risk | 0.499 | 0.554 | 0.508 |
| temporal | hybrid | 0.500 | 0.538 | 0.631 |
| temporal | oracle_bound | 0.500 | 0.652 | 0.765 |
| temporal | random | 0.500 | 0.507 | 0.595 |
| temporal | risk | 0.500 | 0.574 | 0.673 |

A política de cada cenário tem o mesmo número de exames, com cotas proporcionais por corpo/mês e arredondamento. Os resultados são médias dos folds (e das repetições de políticas estocásticas), não economia monetária; o limite oracular usa os rótulos exclusivamente PARA DESCREVER o máximo teórico, nunca como política disponível. Um evento não encontrado é uma amostra acima do limiar que não teria sido confirmada pela política simulada. A política híbrida pode incluir auditoria aleatória; não equivale a autorização de redução de testes obrigatórios.

## Integração da adaptação local e do orçamento (RF, 50% de amostras)

| method | k | bodies | recall | precision |
| --- | --- | --- | --- | --- |
| local_intercept | 20.000 | 4.000 | 0.579 | 0.519 |
| local_intercept | 50.000 | 4.000 | 0.579 | 0.519 |
| local_intercept | 100.000 | 4.000 | 0.579 | 0.519 |
| local_only | 20.000 | 4.000 | 0.575 | 0.539 |
| local_only | 50.000 | 4.000 | 0.606 | 0.553 |
| local_only | 100.000 | 4.000 | 0.610 | 0.559 |
| pooled_weighted | 20.000 | 4.000 | 0.585 | 0.536 |
| pooled_weighted | 50.000 | 4.000 | 0.628 | 0.545 |
| pooled_weighted | 100.000 | 4.000 | 0.629 | 0.547 |
| source_only | 0.000 | 4.000 | 0.579 | 0.519 |

Seleção baseada no risco previsto depois da adaptação; o teste futuro permanece fixo e as cotas por mês/corpo são idênticas. O cenário não cobre custos de sensores, manutenção, transporte ou laboratório, nem comprova uso em tempo real.

## Regimes (exploratórios, todos os dados)

| regime | n | stations | temperature | ph | do | ec | turbidity | cf_median | cf_q90 | fraction_above | median_responsibility |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1.000 | 645.000 | 23.000 | 23.000 | 7.500 | 1.220 | 1078.000 | 33.000 | 930000.000 | 24000000.000 | 0.867 | 0.926 |
| 2.000 | 871.000 | 30.000 | 24.000 | 9.100 | 8.190 | 948.000 | 65.000 | 460.000 | 46000.000 | 0.187 | 0.994 |
| 3.000 | 477.000 | 27.000 | 24.000 | 7.500 | 5.460 | 443.000 | 50.000 | 46000.000 | 4120000.000 | 0.688 | 0.994 |
| 4.000 | 708.000 | 40.000 | 23.550 | 8.100 | 6.135 | 1000.000 | 13.000 | 9300.000 | 2400000.000 | 0.494 | 0.917 |
| 5.000 | 395.000 | 22.000 | 18.000 | 7.540 | 4.700 | 1003.000 | 4.000 | 24000.000 | 2400000.000 | 0.648 | 0.868 |
| 6.000 | 73.000 | 14.000 | 24.000 | 7.530 | 4.520 | 58.400 | 24.000 | 93000.000 | 1100000.000 | 0.753 | 1.000 |

ARI mediano da estabilidade de K fixo via bootstrap de estações: **0.568**. GMM descritivo de todos os dados não é utilizado no treinamento dos modelos avaliados. Os agrupamentos não são categorias sanitárias.

## Figuras

Cada figura está disponível em PNG (visualização) e PDF (vetorial para preparação editorial). O mapa de estações depende do arquivo original de coordenadas, não fornecido.

## Limitações críticas e próximas etapas

- Verificar unidade, data dictionary, licença/versão e possíveis censuras dos resultados de coliformes; confirmar pH e demais valores suspeitos nas fontes.
- Não atribuir causalidade, origem humana/animal dos coliformes, exposição individual, potabilidade ou risco de adoecimento. O objetivo é priorização de vigilância de perigo ambiental.
- A amostragem histórica é irregular e agrupada; as médias de folds não são observações independentes, e o bootstrap de estações é condicional aos corpos e ignora parte da dependência temporal.
- O protocolo de adaptação e orçamento é retrospectivo; requer validação prospectiva em sensores reais, orçamento e logística locais antes de qualquer uso.
- As hipóteses e configurações foram formuladas depois de um piloto com estes dados: interpretar como estudo exploratório, reservar novos dados para confirmação. Não há dados meteorológicos nem coordenadas neste pacote.
- Não escolher modelos apenas pela maior AUC observada. Considerar calibração, erros críticos, generalização, intervalo de incerteza, curva de orçamento e comparações com baselines.
