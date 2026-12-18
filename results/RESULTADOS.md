# Resultados exploratórios do estudo de Jalisco

**Não é validação operacional ou certificação sanitária.** Limiar CF>10,000 na unidade presumida NMP/100 mL; confirmar metadados da versão, limites analíticos e procedência. O conjunto contém medições potencialmente obtidas em campo; não comprova uso de sensores de baixo custo. Os modelos estimam condições contemporâneas, não antecipam eventos futuros em tempo real.

## População analítica
| body | n_raw | n_core | stations_core | n_turbidity | fraction_gt_10000 |
| --- | --- | --- | --- | --- | --- |
| santiago | 1962.000 | 1754.000 | 13.000 | 1726.000 | 0.767 |
| verde | 484.000 | 432.000 | 6.000 | 0.000 | 0.269 |
| zapotlan | 543.000 | 520.000 | 12.000 | 520.000 | 0.165 |
| zula_lerma | 279.000 | 276.000 | 7.000 | 258.000 | 0.736 |

Registros originais: **3268**. Casos completos: **2982**. Corpos hídricos: **4**. Esta análise exclui resultados CF não positivos e pH fora de 0–14; não corrige unidades suspeitas automaticamente. Consulte auditorias e manifestos.

## Classificação: Random Forest (média simples dos folds)

| scheme | folds | auc | ap | brier | sensitivity | specificity |
| --- | --- | --- | --- | --- | --- | --- |
| random | 1.000 | 0.849 | 0.905 | 0.164 | 0.797 | 0.731 |
| station | 5.000 | 0.785 | 0.798 | 0.273 | 0.274 | 0.875 |
| campaign | 5.000 | 0.823 | 0.855 | 0.170 | 0.871 | 0.590 |
| temporal | 1.000 | 0.834 | 0.896 | 0.166 | 0.861 | 0.598 |
| body | 4.000 | 0.604 | 0.573 | 0.232 | 0.631 | 0.474 |
| body_time | 4.000 | 0.605 | 0.629 | 0.244 | 0.564 | 0.543 |

Resultados após calibração sigmoide em subconjunto reservado do treino, se aplicável. A seleção de hiperparâmetros é interna ao subconjunto de ajuste; o teste não participa. A ROC-AUC é discriminação; não é sensibilidade, acurácia ou garantia de segurança. Quatro (ou cinco) corpos hídricos não representam validação externa independente ampla. Consulte resultados por corpo e métricas brutas em classification_metrics.csv.

### Efeito da calibração (mesmo ponto de corte de 0,5)

| scheme | mode | brier | sensitivity | specificity |
| --- | --- | --- | --- | --- |
| body | cal_0.5 | 0.232 | 0.631 | 0.474 |
| body | raw_0.5 | 0.204 | 0.561 | 0.546 |
| body_time | cal_0.5 | 0.244 | 0.564 | 0.543 |
| body_time | raw_0.5 | 0.261 | 0.492 | 0.592 |
| campaign | cal_0.5 | 0.170 | 0.871 | 0.590 |
| campaign | raw_0.5 | 0.168 | 0.841 | 0.644 |
| random | cal_0.5 | 0.164 | 0.797 | 0.731 |
| random | raw_0.5 | 0.148 | 0.868 | 0.646 |
| station | cal_0.5 | 0.273 | 0.274 | 0.875 |
| station | raw_0.5 | 0.185 | 0.883 | 0.557 |
| temporal | cal_0.5 | 0.166 | 0.861 | 0.598 |
| temporal | raw_0.5 | 0.167 | 0.836 | 0.641 |

A calibração pode piorar a qualidade probabilística sob mudança de distribuição; por isso o resultado bruto também é mantido. Não escolher retroativamente a forma bruta/calibrada pelo melhor teste. Um esquema de calibração por grupos pode ter prevalência diferente do grupo-alvo.

### Limiar escolhido para sensibilidade aparente de 90% na calibração

| scheme | sensitivity | specificity | brier |
| --- | --- | --- | --- |
| random | 0.927 | 0.528 | 0.164 |
| station | 0.958 | 0.335 | 0.273 |
| campaign | 0.899 | 0.533 | 0.170 |
| temporal | 0.822 | 0.653 | 0.166 |
| body | 0.696 | 0.404 | 0.232 |
| body_time | 0.605 | 0.530 | 0.244 |

O limiar opera no teste sem ajuste; a sensibilidade-alvo de treinamento/calibração não garante a mesma sensibilidade em novos ambientes.

## GMR: regressão e intervalos (log10 CF)

| scheme | r2_log | mae_log | coverage90 | interval_width_log | native_coverage90 | native_width_log |
| --- | --- | --- | --- | --- | --- | --- |
| body | -0.235 | 1.222 | 0.881 | 5.188 | 0.827 | 4.400 |
| body_time | -0.722 | 1.466 | 0.824 | 5.347 | 0.746 | 4.226 |
| campaign | 0.365 | 1.131 | 0.888 | 4.619 | 0.891 | 4.637 |
| random | 0.371 | 1.139 | 0.905 | 4.878 | 0.879 | 4.682 |
| station | 0.191 | 1.212 | 0.953 | 6.471 | 0.829 | 4.254 |
| temporal | 0.313 | 1.230 | 0.915 | 5.239 | 0.849 | 4.455 |

A cobertura nominal de 90% não constitui garantia sob mudança de distribuição ou dependência de observações. Largura dos intervalos em unidades log10; avaliar utilidade prática, não apenas cobertura. Resultados por modelo e regime nas tabelas.

## Adaptação local: RF

| method | k | bodies | auc | brier |
| --- | --- | --- | --- | --- |
| local_intercept | 5.000 | 4.000 | 0.625 | 0.178 |
| local_intercept | 20.000 | 4.000 | 0.625 | 0.193 |
| local_intercept | 50.000 | 4.000 | 0.625 | 0.177 |
| local_intercept | 100.000 | 4.000 | 0.625 | 0.177 |
| local_only | 5.000 | 4.000 | 0.500 | 0.191 |
| local_only | 20.000 | 4.000 | 0.500 | 0.174 |
| local_only | 50.000 | 4.000 | 0.635 | 0.150 |
| local_only | 100.000 | 4.000 | 0.629 | 0.151 |
| pooled_weighted | 5.000 | 4.000 | 0.666 | 0.182 |
| pooled_weighted | 20.000 | 4.000 | 0.697 | 0.179 |
| pooled_weighted | 50.000 | 4.000 | 0.668 | 0.180 |
| pooled_weighted | 100.000 | 4.000 | 0.654 | 0.184 |
| source_only | 0.000 | 4.000 | 0.625 | 0.214 |

Teste fixo após 2022-01-01. Amostras locais anteriores são selecionadas do período mais recente sem observar rótulos para seleção. A comparação entre diferentes k é justa somente quando mantém os mesmos corpos-alvo (figura 06). Este protocolo utiliza classificadores RF/logísticos com hiperparâmetros fixos; não usa ajuste com resultados de teste. Não é demonstração de transferência México–Brasil.

## Simulação de orçamento: RF, fração nominal de 50%

| scheme | strategy | actual_fraction | recall | precision |
| --- | --- | --- | --- | --- |
| body | hybrid | 0.500 | 0.507 | 0.483 |
| body | oracle_bound | 0.500 | 0.735 | 0.653 |
| body | random | 0.500 | 0.496 | 0.480 |
| body | risk | 0.500 | 0.543 | 0.503 |
| body_time | hybrid | 0.501 | 0.559 | 0.513 |
| body_time | oracle_bound | 0.501 | 0.761 | 0.658 |
| body_time | random | 0.501 | 0.506 | 0.498 |
| body_time | risk | 0.501 | 0.572 | 0.509 |
| temporal | hybrid | 0.500 | 0.519 | 0.636 |
| temporal | oracle_bound | 0.500 | 0.628 | 0.769 |
| temporal | random | 0.500 | 0.497 | 0.609 |
| temporal | risk | 0.500 | 0.550 | 0.674 |

A política de cada cenário tem o mesmo número de exames, com cotas proporcionais por corpo/mês e arredondamento. Os resultados são médias dos folds (e das repetições de políticas estocásticas), não economia monetária; o limite oracular usa os rótulos exclusivamente PARA DESCREVER o máximo teórico, nunca como política disponível. Um evento não encontrado é uma amostra acima do limiar que não teria sido confirmada pela política simulada. A política híbrida pode incluir auditoria aleatória; não equivale a autorização de redução de testes obrigatórios.

## Integração da adaptação local e do orçamento (RF, 50% de amostras)

| method | k | bodies | recall | precision |
| --- | --- | --- | --- | --- |
| local_intercept | 20.000 | 4.000 | 0.560 | 0.514 |
| local_intercept | 50.000 | 4.000 | 0.560 | 0.514 |
| local_intercept | 100.000 | 4.000 | 0.560 | 0.514 |
| local_only | 20.000 | 4.000 | 0.483 | 0.514 |
| local_only | 50.000 | 4.000 | 0.493 | 0.506 |
| local_only | 100.000 | 4.000 | 0.512 | 0.506 |
| pooled_weighted | 20.000 | 4.000 | 0.541 | 0.527 |
| pooled_weighted | 50.000 | 4.000 | 0.548 | 0.523 |
| pooled_weighted | 100.000 | 4.000 | 0.520 | 0.510 |
| source_only | 0.000 | 4.000 | 0.560 | 0.514 |

Seleção baseada no risco previsto depois da adaptação; o teste futuro permanece fixo e as cotas por mês/corpo são idênticas. O cenário não cobre custos de sensores, manutenção, transporte ou laboratório, nem comprova uso em tempo real.

## Regimes (exploratórios, todos os dados)

| regime | n | stations | temperature | ph | do | ec | cf_median | cf_q90 | fraction_above | median_responsibility |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1.000 | 333.000 | 25.000 | 24.600 | 8.890 | 7.340 | 1030.000 | 930.000 | 46000.000 | 0.213 | 0.839 |
| 2.000 | 30.000 | 15.000 | 15.000 | 7.650 | 5.195 | 682.000 | 9250.000 | 1230000.000 | 0.500 | 0.703 |
| 3.000 | 1015.000 | 38.000 | 21.100 | 8.040 | 5.930 | 1056.000 | 11000.000 | 2400000.000 | 0.507 | 0.798 |
| 4.000 | 810.000 | 26.000 | 22.700 | 7.435 | 1.500 | 936.150 | 460000.000 | 23100000.000 | 0.849 | 0.870 |
| 5.000 | 106.000 | 22.000 | 23.050 | 7.500 | 4.635 | 90.850 | 82500.000 | 1100000.000 | 0.745 | 1.000 |
| 6.000 | 688.000 | 33.000 | 23.900 | 7.800 | 6.595 | 505.000 | 20500.000 | 1500000.000 | 0.555 | 0.894 |

ARI mediano da estabilidade de K fixo via bootstrap de estações: **0.429**. GMM descritivo de todos os dados não é utilizado no treinamento dos modelos avaliados. Os agrupamentos não são categorias sanitárias.

## Figuras

Cada figura está disponível em PNG (visualização) e PDF (vetorial para preparação editorial). O mapa de estações depende do arquivo original de coordenadas, não fornecido.

## Limitações críticas e próximas etapas

- Verificar unidade, data dictionary, licença/versão e possíveis censuras dos resultados de coliformes; confirmar pH e demais valores suspeitos nas fontes.
- Não atribuir causalidade, origem humana/animal dos coliformes, exposição individual, potabilidade ou risco de adoecimento. O objetivo é priorização de vigilância de perigo ambiental.
- A amostragem histórica é irregular e agrupada; as médias de folds não são observações independentes, e o bootstrap de estações é condicional aos corpos e ignora parte da dependência temporal.
- O protocolo de adaptação e orçamento é retrospectivo; requer validação prospectiva em sensores reais, orçamento e logística locais antes de qualquer uso.
- As hipóteses e configurações foram formuladas depois de um piloto com estes dados: interpretar como estudo exploratório, reservar novos dados para confirmação. Não há dados meteorológicos nem coordenadas neste pacote.
- Não escolher modelos apenas pela maior AUC observada. Considerar calibração, erros críticos, generalização, intervalo de incerteza, curva de orçamento e comparações com baselines.
