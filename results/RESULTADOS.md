# Resultados exploratórios do estudo de Jalisco

**Não é validação operacional ou certificação sanitária.** Limiar CF>10,000 na unidade presumida NMP/100 mL; confirmar metadados da versão, limites analíticos e procedência. O conjunto contém medições potencialmente obtidas em campo; não comprova uso de sensores de baixo custo. Os modelos estimam condições contemporâneas, não antecipam eventos futuros em tempo real.

## População analítica
| body | n_raw | n_core | stations_core | n_turbidity | fraction_gt_10000 |
| --- | --- | --- | --- | --- | --- |
| cajititlan | 713.000 | 665.000 | 12.000 | 665.000 | 0.183 |
| santiago | 1962.000 | 1754.000 | 13.000 | 1726.000 | 0.767 |
| verde | 484.000 | 432.000 | 6.000 | 0.000 | 0.269 |
| zapotlan | 543.000 | 520.000 | 12.000 | 520.000 | 0.165 |
| zula_lerma | 279.000 | 276.000 | 7.000 | 258.000 | 0.736 |

Registros originais: **3981**. Casos completos: **3647**. Corpos hídricos: **5**. Esta análise exclui resultados CF não positivos e pH fora de 0–14; não corrige unidades suspeitas automaticamente. Consulte auditorias e manifestos.

## Classificação: Random Forest (média simples dos folds)

| scheme | folds | auc | ap | brier | sensitivity | specificity |
| --- | --- | --- | --- | --- | --- | --- |
| random | 1.000 | 0.853 | 0.849 | 0.158 | 0.822 | 0.739 |
| station | 5.000 | 0.837 | 0.825 | 0.188 | 0.847 | 0.641 |
| campaign | 5.000 | 0.847 | 0.845 | 0.161 | 0.833 | 0.710 |
| temporal | 1.000 | 0.849 | 0.878 | 0.162 | 0.817 | 0.704 |
| body | 5.000 | 0.635 | 0.541 | 0.198 | 0.511 | 0.610 |
| body_time | 5.000 | 0.626 | 0.588 | 0.218 | 0.463 | 0.640 |

Resultados após calibração sigmoide em subconjunto reservado do treino, se aplicável. A seleção de hiperparâmetros é interna ao subconjunto de ajuste; o teste não participa. A ROC-AUC é discriminação; não é sensibilidade, acurácia ou garantia de segurança. Quatro (ou cinco) corpos hídricos não representam validação externa independente ampla. Consulte resultados por corpo e métricas brutas em classification_metrics.csv.

### Efeito da calibração (mesmo ponto de corte de 0,5)

| scheme | mode | brier | sensitivity | specificity |
| --- | --- | --- | --- | --- |
| body | cal_0.5 | 0.198 | 0.511 | 0.610 |
| body | raw_0.5 | 0.194 | 0.507 | 0.604 |
| body_time | cal_0.5 | 0.218 | 0.463 | 0.640 |
| body_time | raw_0.5 | 0.229 | 0.418 | 0.657 |
| campaign | cal_0.5 | 0.161 | 0.833 | 0.710 |
| campaign | raw_0.5 | 0.159 | 0.801 | 0.743 |
| random | cal_0.5 | 0.158 | 0.822 | 0.739 |
| random | raw_0.5 | 0.156 | 0.769 | 0.777 |
| station | cal_0.5 | 0.188 | 0.847 | 0.641 |
| station | raw_0.5 | 0.180 | 0.745 | 0.749 |
| temporal | cal_0.5 | 0.162 | 0.817 | 0.704 |
| temporal | raw_0.5 | 0.163 | 0.792 | 0.737 |

A calibração pode piorar a qualidade probabilística sob mudança de distribuição; por isso o resultado bruto também é mantido. Não escolher retroativamente a forma bruta/calibrada pelo melhor teste. Um esquema de calibração por grupos pode ter prevalência diferente do grupo-alvo.

### Limiar escolhido para sensibilidade aparente de 90% na calibração

| scheme | sensitivity | specificity | brier |
| --- | --- | --- | --- |
| random | 0.832 | 0.731 | 0.158 |
| station | 0.881 | 0.590 | 0.188 |
| campaign | 0.909 | 0.560 | 0.161 |
| temporal | 0.799 | 0.729 | 0.162 |
| body | 0.625 | 0.486 | 0.198 |
| body_time | 0.564 | 0.563 | 0.218 |

O limiar opera no teste sem ajuste; a sensibilidade-alvo de treinamento/calibração não garante a mesma sensibilidade em novos ambientes.

## GMR: regressão e intervalos (log10 CF)

| scheme | r2_log | mae_log | coverage90 | interval_width_log | native_coverage90 | native_width_log |
| --- | --- | --- | --- | --- | --- | --- |
| body | -0.147 | 1.164 | 0.849 | 4.512 | 0.850 | 4.481 |
| body_time | -0.456 | 1.287 | 0.860 | 5.207 | 0.805 | 4.292 |
| campaign | 0.396 | 1.107 | 0.900 | 4.714 | 0.886 | 4.541 |
| random | 0.405 | 1.138 | 0.875 | 4.491 | 0.884 | 4.628 |
| station | 0.250 | 1.207 | 0.878 | 4.851 | 0.839 | 4.440 |
| temporal | 0.371 | 1.166 | 0.919 | 5.182 | 0.868 | 4.524 |

A cobertura nominal de 90% não constitui garantia sob mudança de distribuição ou dependência de observações. Largura dos intervalos em unidades log10; avaliar utilidade prática, não apenas cobertura. Resultados por modelo e regime nas tabelas.

## Adaptação local: RF

| method | k | bodies | auc | brier |
| --- | --- | --- | --- | --- |
| local_intercept | 5.000 | 5.000 | 0.642 | 0.172 |
| local_intercept | 20.000 | 5.000 | 0.642 | 0.183 |
| local_intercept | 50.000 | 5.000 | 0.642 | 0.170 |
| local_intercept | 100.000 | 5.000 | 0.642 | 0.171 |
| local_only | 5.000 | 5.000 | 0.500 | 0.187 |
| local_only | 20.000 | 5.000 | 0.500 | 0.173 |
| local_only | 50.000 | 5.000 | 0.640 | 0.152 |
| local_only | 100.000 | 5.000 | 0.645 | 0.151 |
| pooled_weighted | 5.000 | 5.000 | 0.661 | 0.177 |
| pooled_weighted | 20.000 | 5.000 | 0.691 | 0.173 |
| pooled_weighted | 50.000 | 5.000 | 0.687 | 0.167 |
| pooled_weighted | 100.000 | 5.000 | 0.675 | 0.172 |
| source_only | 0.000 | 5.000 | 0.642 | 0.196 |

Teste fixo após 2022-01-01. Amostras locais anteriores são selecionadas do período mais recente sem observar rótulos para seleção. A comparação entre diferentes k é justa somente quando mantém os mesmos corpos-alvo (figura 06). Este protocolo utiliza classificadores RF/logísticos com hiperparâmetros fixos; não usa ajuste com resultados de teste. Não é demonstração de transferência México–Brasil.

## Simulação de orçamento: RF, fração nominal de 50%

| scheme | strategy | actual_fraction | recall | precision |
| --- | --- | --- | --- | --- |
| body | hybrid | 0.500 | 0.542 | 0.437 |
| body | oracle_bound | 0.500 | 0.777 | 0.591 |
| body | random | 0.500 | 0.497 | 0.421 |
| body | risk | 0.500 | 0.549 | 0.441 |
| body_time | hybrid | 0.501 | 0.523 | 0.447 |
| body_time | oracle_bound | 0.501 | 0.788 | 0.604 |
| body_time | random | 0.501 | 0.503 | 0.441 |
| body_time | risk | 0.501 | 0.558 | 0.453 |
| temporal | hybrid | 0.500 | 0.523 | 0.572 |
| temporal | oracle_bound | 0.500 | 0.650 | 0.712 |
| temporal | random | 0.500 | 0.501 | 0.549 |
| temporal | risk | 0.500 | 0.558 | 0.612 |

A política de cada cenário tem o mesmo número de exames, com cotas proporcionais por corpo/mês e arredondamento. Os resultados são médias dos folds (e das repetições de políticas estocásticas), não economia monetária; o limite oracular usa os rótulos exclusivamente PARA DESCREVER o máximo teórico, nunca como política disponível. Um evento não encontrado é uma amostra acima do limiar que não teria sido confirmada pela política simulada. A política híbrida pode incluir auditoria aleatória; não equivale a autorização de redução de testes obrigatórios.

## Integração da adaptação local e do orçamento (RF, 50% de amostras)

| method | k | bodies | recall | precision |
| --- | --- | --- | --- | --- |
| local_intercept | 20.000 | 5.000 | 0.542 | 0.455 |
| local_intercept | 50.000 | 5.000 | 0.542 | 0.455 |
| local_intercept | 100.000 | 5.000 | 0.542 | 0.455 |
| local_only | 20.000 | 5.000 | 0.550 | 0.482 |
| local_only | 50.000 | 5.000 | 0.508 | 0.454 |
| local_only | 100.000 | 5.000 | 0.538 | 0.460 |
| pooled_weighted | 20.000 | 5.000 | 0.510 | 0.461 |
| pooled_weighted | 50.000 | 5.000 | 0.572 | 0.475 |
| pooled_weighted | 100.000 | 5.000 | 0.584 | 0.477 |
| source_only | 0.000 | 5.000 | 0.542 | 0.455 |

Seleção baseada no risco previsto depois da adaptação; o teste futuro permanece fixo e as cotas por mês/corpo são idênticas. O cenário não cobre custos de sensores, manutenção, transporte ou laboratório, nem comprova uso em tempo real.

## Regimes (exploratórios, todos os dados)

| regime | n | stations | temperature | ph | do | ec | cf_median | cf_q90 | fraction_above | median_responsibility |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1.000 | 120.000 | 22.000 | 22.700 | 7.470 | 4.280 | 107.850 | 93000.000 | 1100000.000 | 0.792 | 0.993 |
| 2.000 | 868.000 | 28.000 | 22.700 | 7.470 | 1.550 | 983.000 | 460000.000 | 16800000.000 | 0.846 | 0.866 |
| 3.000 | 969.000 | 50.000 | 21.000 | 8.110 | 6.090 | 1041.000 | 9000.000 | 2400000.000 | 0.473 | 0.690 |
| 4.000 | 73.000 | 20.000 | 16.000 | 7.100 | 6.190 | 422.000 | 46000.000 | 1100000.000 | 0.671 | 0.656 |
| 5.000 | 714.000 | 40.000 | 24.000 | 7.885 | 6.600 | 544.500 | 15000.000 | 1500000.000 | 0.532 | 0.823 |
| 6.000 | 903.000 | 36.000 | 24.000 | 9.100 | 8.100 | 944.000 | 430.000 | 46000.000 | 0.173 | 0.835 |

ARI mediano da estabilidade de K fixo via bootstrap de estações: **0.492**. GMM descritivo de todos os dados não é utilizado no treinamento dos modelos avaliados. Os agrupamentos não são categorias sanitárias.

## Figuras

Cada figura está disponível em PNG (visualização) e PDF (vetorial para preparação editorial). O mapa de estações depende do arquivo original de coordenadas, não fornecido.

## Limitações críticas e próximas etapas

- Verificar unidade, data dictionary, licença/versão e possíveis censuras dos resultados de coliformes; confirmar pH e demais valores suspeitos nas fontes.
- Não atribuir causalidade, origem humana/animal dos coliformes, exposição individual, potabilidade ou risco de adoecimento. O objetivo é priorização de vigilância de perigo ambiental.
- A amostragem histórica é irregular e agrupada; as médias de folds não são observações independentes, e o bootstrap de estações é condicional aos corpos e ignora parte da dependência temporal.
- O protocolo de adaptação e orçamento é retrospectivo; requer validação prospectiva em sensores reais, orçamento e logística locais antes de qualquer uso.
- As hipóteses e configurações foram formuladas depois de um piloto com estes dados: interpretar como estudo exploratório, reservar novos dados para confirmação. Não há dados meteorológicos nem coordenadas neste pacote.
- Não escolher modelos apenas pela maior AUC observada. Considerar calibração, erros críticos, generalização, intervalo de incerteza, curva de orçamento e comparações com baselines.
