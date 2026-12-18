# Crítica da proposta Jalisco com coliformes fecais

Data: 18/12/2026

## Veredito

A pergunta de priorização laboratorial é forte. A proposta de Saúde Única está adiantada em relação aos dados e ao desenho amostral conhecido da UFCat.
O experimento preliminar reproduz em linhas gerais. O ponto fraco central é a ausência de baselines históricos por estação.

## Correção de base

Os arquivos enviados para a análise externa somam quatro bases ambientais e uma base de fitoplâncton de Cajititlán.
A base completa tem cinco bases ambientais: 3.981 linhas e 50 estações.
Cajititlán ambiental tem 713 linhas e 12 estações. O fitoplâncton de Cajititlán tem 315 linhas e 5 estações.
Temperatura, pH, oxigênio dissolvido e condutividade existem nas cinco bases ambientais.
Turbidez existe em quatro bases e falta em Río Verde.

## Replicação do piloto

Quatro corpos usados no texto externo, probe4, coliformes fecais acima de 10.000, n igual a 2.982, prevalência de 58,7%.

| Validação | Random Forest AUC replicada |
|---|---:|
| Aleatória estratificada | 0,825 |
| Estação fora, média dos folds | 0,796 |
| Temporal 2022 a 2024 | 0,840 |
| Corpo fora, média | 0,611 |

Com Cajititlán ambiental incluído, n igual a 3.647, prevalência de 51,3%, AUC temporal de 0,850 e AUC média com corpo fora de 0,637.

Orçamento temporal com metade das amostras: captura de 69,4% dos eventos e precisão de 85,0%.
Orçamento de 20%: captura de 32,0% dos eventos.
Orçamento de 10%: captura de 16,1% dos eventos e precisão de 98,5%.

## Baseline que muda a leitura

No teste temporal 2022 a 2024:

| Regra | AUC | Captura com 50% do orçamento |
|---|---:|---:|
| Prevalência histórica da estação | 0,894 | 74,6% |
| Random Forest probe4 | 0,840 | 69,4% |
| Prevalência histórica do corpo hídrico | 0,812 | 67,0% |
| Oxigênio dissolvido baixo | 0,811 | 65,8% |

A AUC agrupada carrega identidade e prevalência do corpo. Santiago tem prevalência de 76,7%. Zapotlán tem 16,5%. Cajititlán tem 18,3%.
Dentro de cada corpo no teste temporal, o Random Forest fica entre AUC 0,620 e 0,787.

A pergunta publicável vira: a sonda supera histórico da estação, regra simples de oxigênio e prevalência do corpo, em corpo novo e depois de ancoragem local curta?

## Censura analítica

Arsênio igual a 0,0025 concentra 90,6% de Zapotlán, 66,8% de Cajititlán, 65,9% de Zula-Lerma, 39,7% de Santiago e 27,4% de Verde.
Chumbo igual a 0,0025 concentra 53,8% da base completa.
Mercúrio igual a 0,0005 concentra 71,3%.
Nitrogênio amoniacal igual a 0,5 concentra 29,4%.
SST igual a 7 concentra 11,4%.

Metais pedem modelo censurado ou ordinal. Regressão comum trata limite analítico como concentração medida.

## Limites da proposta

1. Coliformes fecais e E. coli são alvos distintos. O ensaio da UFCat segue [a confirmar].
2. Chuva, vazão e turbidez provavelmente carregam parte central do evento microbiológico. Probe4 exclui turbidez por harmonização, e a ablação probe5 precisa entrar.
3. Vulnerabilidade populacional exige uso da água, exposição e território. Proximidade geográfica entrega hipótese de exposição.
4. Três artigos dependem de coleta brasileira, dados censitários e validação prospectiva ainda fora do desenho conhecido.
5. GMM precisa vencer histórico da estação, regra simples, Random Forest e ancoragem por viés em corpo fora. Regime latente sozinho entrega interpretação fraca.
6. Saúde Única pede parceiro sanitário, desfecho ou exposição medida e decisão operacional definida.

## Desenho defensável

Experimento seguinte, cinco corpos, alvo de excedência de coliformes fecais:

1. Probe4 contra probe5, com Verde como configuração sem turbidez.
2. Baselines: prevalência do corpo, prevalência da estação, oxigênio dissolvido, regra linear simples, Random Forest, GMR e GMM com especialistas.
3. Validações: campanha nova, estação nova, ano futuro e corpo novo.
4. Ancoragem local por campanhas, com curva de captura e AUC por orçamento.
5. Métricas por corpo: AUC, AP, sensibilidade com orçamento fixo, captura de eventos, calibração e custo por evento detectado.
6. Chuva defasada e contexto de bacia em ablação separada.
7. Incerteza só entra na decisão se melhorar captura ou reduzir falso negativo contra os baselines.

## Relação com o experimento 20

O experimento 20 segue como teste dos dois lagos com clorofilas e ancoragem.
A linha de coliformes vira experimento 21 nas cinco bacias, com pergunta de priorização laboratorial e baselines históricos.
A escolha entre manter clorofilas como centro ou pivotar para coliformes depende do resultado completo do 20 e dos parâmetros reais da UFCat.
