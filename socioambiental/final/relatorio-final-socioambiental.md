# Jalisco socioambiental: junção final, ablação e justiça

Data: 18/12/2026. Sem push.

## Tabela única

- `analytic_table_all_layers.csv`: 3.981 coletas, 742 colunas, uma linha por coleta.
- Camadas juntadas: sonda e alvo, NASA POWER, ERA5-Land, MODIS, ESA WorldCover, CONAPO e INEGI, pressão REPDA, PTAR, HydroRIVERS, VIIRS e solo, infraestrutura OSM e terreno SRTM-30.
- Junção temporal NASA, ERA5 e MODIS conferida por estação e data, com ordem idêntica à tabela climática.
- Social e infraestrutura juntados por coordenada arredondada em 6 casas. Pressão juntada por código de estação.
- Cobertura de presença por camada na tabela: 100% das coletas com algum valor social, infraestrutura, pressão, ERA5, MODIS e WorldCover. Variáveis individuais têm ausências, tratadas por imputação mediana dentro do treino.
- Elegíveis com alvo observado e sonda completa: probe4 3.648 coletas em cinco corpos; core5 3.170 coletas em quatro corpos. Coliformes ausentes são 75 de 3.981 registros e permanecem ausentes no alvo, nunca viram negativos. Antes da correção, 64 casos probe4 e 52 core5 sem coliformes entravam como negativos.
- Alvo: coliformes fecais acima de 10.000 NMP/100 ml.

## Desenho

- Conjuntos reduzidos por camada, definidos no script e em `final_results.json`: mês, NASA, ERA5, MODIS, WorldCover, social, pressão, infraestrutura e terreno.
- Combinações: sonda com cada camada, sonda dinâmica com mês, NASA, ERA5 e MODIS, dinâmica com paisagem completa, contexto estático, conjunto completo reduzido, contexto sem sonda, só social e só pressão.
- Modelos: regressão logística regularizada com padronização e HistGradientBoosting.
- Validação: corpo novo, deixando um corpo inteiro fora; corpo novo e futuro, treino em outros corpos até 2021 e teste no corpo retido desde 2022.
- Imputação e padronização ajustadas só no treino de cada fold.
- Métricas macro por corpo: AUC, AP, Brier e captura de eventos com 30% das coletas de cada fold.
- Justiça: orçamento de 30% dentro de cada corpo retido, vulnerabilidade V = 1 - IMN CONAPO no buffer de 5 km, pois IMN perto de 0 indica maior marginalização. Tercis, ranking e peso populacional ajustado pela marginalização, população vezes V, usam V. Esse peso não é contagem de habitantes vulneráveis. População zero sem cobertura censitária é ausente e usa a próxima fonte, com flag de origem: 9 estações sem AGEB no buffer de 5 km, 4 no Río Verde, 3 no Río Santiago e 2 no Río Zula-Lerma.
- Fronteira: escore de alocação com peso alpha no percentil de risco e peso 1-alpha no percentil de vulnerabilidade dentro do corpo.

## Resultado central

Resultado central provisório, após a rodada MODIS com QA do item 2.5: contexto dinâmico e paisagem compram transferência. A representação das variáveis sociais e de pressão, nas configurações e condições testadas, não favoreceu a transferência espacial. Mais variáveis nem sempre melhoram generalização, contribuição candidata do trabalho. Vulnerabilidade funciona na alocação e na auditoria de justiça.

### Corpo novo, AUC macro HGB

| Feature set | probe4, 5 water bodies | core5, 4 water bodies |
|---|---:|---:|
| Probe only | 0.648 | 0.660 |
| Probe + NASA POWER | 0.690 | 0.693 |
| Probe + ERA5 | 0.702 | 0.686 |
| Probe + MODIS | 0.712 | 0.703 |
| Probe + WorldCover | 0.679 | 0.699 |
| Probe + social | 0.614 | 0.660 |
| Probe + pressure | 0.660 | 0.635 |
| Probe + infrastructure and terrain | 0.650 | 0.696 |
| Probe + dynamic context | 0.739 | 0.712 |
| Dynamic context + landscape | 0.750 | 0.730 |
| Full reduced context | 0.753 | 0.745 |
| Context only | 0.730 | 0.723 |

O ganho probe4 de 0,648 para 0,750 com dinâmica e paisagem QA, delta 0,102, e para 0,753 no contexto completo reduzido, substitui o ganho anterior de 0,652 para 0,764 após a correção do alvo.

### Corpo novo e futuro, AUC macro HGB

| Feature set | probe4 | core5 |
|---|---:|---:|
| Probe only | 0.651 | 0.711 |
| Probe + dynamic context | 0.766 | 0.773 |
| Dynamic context + landscape | 0.781 | 0.754 |
| Full reduced context | 0.773 | 0.780 |
| Context only | 0.741 | 0.795 |

A leitura temporal pede cautela. O teste futuro tem 612 coletas core5, poucos corpos e prevalências distintas. Contexto estático recente pode reconhecer regime do corpo retido em anos próximos das fontes estáticas.

## Justiça e fronteira

Referência: core5, corpo novo, sonda dinâmica, HGB, orçamento de 30% dentro de cada corpo.

- Ranking só por risco: captura geral de eventos 0,387; captura no tercil alto verdadeiro de vulnerabilidade 0,458; captura ponderada por população 0,400; captura ponderada pelo peso populacional ajustado pela marginalização 0,412.
- Por tercil com ranking só por risco: captura 0,362 no baixo e 0,458 no alto.
- Alpha 0,75, com 75% do peso no risco e 25% na vulnerabilidade: captura geral 0,378; captura no tercil alto 0,555; captura ponderada por população 0,360. Custo de eficiência de 0,9 ponto percentual compra ganho de 9,7 pontos no tercil alto verdadeiro. Equidade quase de graça se mantém, com custo um pouco maior que o estimado antes da correção de orientação.
- Alpha 0,50: captura geral 0,347; captura no tercil alto 0,746. A alocação concentra estações vulneráveis e a captura no tercil baixo cai para 0,068.
- Alpha 0,25: captura geral 0,286; captura no tercil alto 0,845.
- Só vulnerabilidade: captura geral 0,273; captura no tercil alto 0,864.

A fronteira mostra troca real. Alpha perto de 0,75 é o ponto operacional defensável nesta rodada. Pesos iguais já sacrificam cobertura dos demais grupos de forma extrema, porque vulnerabilidade é estática por estação e empates de percentil concentram a seleção.

## Vazamento e contexto estático

- NASA, ERA5 e MODIS usam janelas anteriores à coleta segundo os scripts das camadas. Forecast operacional futuro ainda pede previsão meteorológica e hidrológica, porque reanálise defasada mede nowcast retrospectivo.
- CONAPO e INEGI são de 2020, WorldCover de 2021, VIIRS principal de 2023, PTAR de inventário de 2026 e OSM atual. Aplicados a coletas de 2009 a 2024, medem contexto estrutural recente e podem reconhecer regime de corpo e estação. Ganho de contexto estático e de contexto sem sonda carrega risco de anacronismo.
- Terreno SRTM é estável e fisicamente defensável como contexto. Ainda assim, elevação, declividade e relevo podem funcionar como impressão digital de corpo entre apenas quatro ou cinco corpos.
- Buffers circulares misturam montante, jusante, margem oposta e áreas sem drenagem para a estação. Pressão REPDA e PTAR em buffer ignora direção do fluxo.
- REPDA registra permissão formal. Volume permitido difere de carga real lançada. Contagem e distância foram priorizadas. Volume REPDA ficou fora do conjunto reduzido de pressão.
- Social em buffer descreve território próximo. Usuário real da água, uso recreativo, pesca, irrigação e captação seguem sem identificação direta.
- Cinco corpos geram poucos folds. AUC macro tem heterogeneidade grande por corpo, registrada em `ablation_per_fold.csv`. Seleção do melhor conjunto nesta tabela é exploratória e pede validação externa ou pré-declaração antes de alegação fechada.
- Brier segue alto em vários conjuntos com contexto, especialmente logística com social, pressão e infraestrutura. Ordenação melhora em alguns desenhos, calibração de probabilidade pede intercepto local e validação prospectiva.

## Recomendação científica

1. Modelo principal de risco: sonda core5 ou probe4 com mês, chuva NASA, ERA5 reduzido e MODIS defasado. Acrescentar WorldCover como sensibilidade de paisagem estática.
2. Representação social atual fora da entrada principal de contaminação, nas condições testadas. Vulnerabilidade entra na alocação com alpha perto de 0,75, na cobertura mínima e na auditoria por grupo.
3. Pressão e infraestrutura como análise de mecanismo e sensibilidade, com versão a montante antes de alegação forte.
4. Terreno como contexto físico declarado, com ablação separada e leitura de impressão digital de corpo.
5. Próxima validação: corpo externo ou campanhas prospectivas, calibração local por intercepto, área de contribuição a montante e uso da água por estação.

## Arquivos

- `04_final_socioenvironmental_ablation.py`: junção, ablação, justiça e figura.
- `analytic_table_all_layers.csv`: tabela única por coleta.
- `ablation_macro.csv` e `ablation_per_fold.csv`: métricas.
- `oof_predictions_selected_configs.csv`: previsões fora do corpo para configurações selecionadas.
- `justice_by_vulnerability.csv`: justiça por tercil.
- `efficiency_equity_frontier.csv`: fronteira alpha.
- `layer_coverage.csv`: cobertura e variáveis reduzidas por camada.
- `final_results.json`: metadados, conjuntos e melhores resultados.
- `final_ablation_frontier.png` e `.pdf`: figura.

## Atualização de auditoria, 19/12/2026

Os números acima são a geração anterior. Correções e rerodada completa em
`socioambiental/audit/` (README e `results/final_rerun_*`), sem sobrescrever
as saídas empurradas por Leo em 595c0d1, que divergem: elegíveis 3.712/3.222
e 745 colunas lá, contra 3.647/3.169 e 798 colunas na tabela corrigida.

- QC de pH em [0, 14]: um pH armazenado de 848 (LZ-04, 03/10/2014) sai da
  elegibilidade. Probe4 3.647, core5 3.169.
- Vulnerabilidade de fonte única: V = 1 - IMN de localidade-área em 5 km
  para as 50 coordenadas. A mistura AGEB/localidade colocava as 9 estações
  sem AGEB no topo de V por escala. Tercis, alpha e índice recalculados.
- Corpo novo HGB corrigido: sonda 0,654/0,664, dinâmica e paisagem
  0,754/0,726, completo reduzido 0,754/0,751, contexto sem sonda
  0,727/0,723 (probe4/core5). Futuro: sonda 0,631/0,707, dinâmica e
  paisagem 0,792/0,756, completo 0,772/0,774, contexto 0,745/0,781.
- Fronteira no modelo completo HGB, alpha 0,75 em postos dentro do corpo:
  captura geral 0,411 para 0,413 e tercil alto 0,323 para 0,419 no probe4;
  0,397 para 0,406 e 0,295 para 0,400 no core5, com queda no tercil baixo.
  Alpha 0,50 desloca forte e derruba captura geral e do tercil baixo.
  Piso de cobertura 0,25 e max-min em `audit/results/04_equidade_alocacoes.csv`.
- Infraestrutura não melhora transferência em nenhum recorte; terreno só
  no HGB; WorldCover isolado ajuda em corpo novo. Alegação de ganho de
  infraestrutura retirada.
