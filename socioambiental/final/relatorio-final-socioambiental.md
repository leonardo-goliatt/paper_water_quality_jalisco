# Jalisco socioambiental: junção final, ablação e justiça

Data: 18/12/2026. Sem push.

## Tabela única

- `analytic_table_all_layers.csv`: 3.981 coletas, 742 colunas, uma linha por coleta.
- Camadas juntadas: sonda e alvo, NASA POWER, ERA5-Land, MODIS, ESA WorldCover, CONAPO e INEGI, pressão REPDA, PTAR, HydroRIVERS, VIIRS e solo, infraestrutura OSM e terreno SRTM-30.
- Junção temporal NASA, ERA5 e MODIS conferida por estação e data, com ordem idêntica à tabela climática.
- Social e infraestrutura juntados por coordenada arredondada em 6 casas. Pressão juntada por código de estação.
- Cobertura de presença por camada na tabela: 100% das coletas com algum valor social, infraestrutura, pressão, ERA5, MODIS e WorldCover. Variáveis individuais têm ausências, tratadas por imputação mediana dentro do treino.
- Elegíveis com alvo e sonda completa: probe4 3.712 coletas em cinco corpos; core5 3.222 coletas em quatro corpos. Estes números diferem da rodada principal anterior porque esta tabela climática preserva casos antes de QC fino adicional.
- Alvo: coliformes fecais acima de 10.000 NMP/100 ml.

## Desenho

- Conjuntos reduzidos por camada, definidos no script e em `final_results.json`: mês, NASA, ERA5, MODIS, WorldCover, social, pressão, infraestrutura e terreno.
- Combinações: sonda com cada camada, sonda dinâmica com mês, NASA, ERA5 e MODIS, dinâmica com paisagem completa, contexto estático, conjunto completo reduzido, contexto sem sonda, só social e só pressão.
- Modelos: regressão logística regularizada com padronização e HistGradientBoosting.
- Validação: corpo novo, deixando um corpo inteiro fora; corpo novo e futuro, treino em outros corpos até 2021 e teste no corpo retido desde 2022.
- Imputação e padronização ajustadas só no treino de cada fold.
- Métricas macro por corpo: AUC, AP, Brier e captura de eventos com 30% das coletas de cada fold.
- Justiça: orçamento de 30% dentro de cada corpo retido, tercis descritivos de marginación normalizada no buffer de 5 km, captura por tercil, eventos perdidos, captura ponderada por população e por população vulnerável proxy.
- Fronteira: escore de alocação com peso alpha no percentil de risco e peso 1-alpha no percentil de vulnerabilidade dentro do corpo.

## Resultado central

Contexto dinâmico e paisagem compram transferência. Social e pressão como entrada direta machucam a ordenação em corpo novo. Vulnerabilidade funciona melhor na alocação e na auditoria de justiça.

### Corpo novo, AUC macro HGB

| Feature set | probe4, 5 water bodies | core5, 4 water bodies |
|---|---:|---:|
| Probe only | 0.652 | 0.665 |
| Probe + NASA POWER | 0.693 | 0.698 |
| Probe + ERA5 | 0.707 | 0.684 |
| Probe + MODIS | 0.715 | 0.719 |
| Probe + WorldCover | 0.672 | 0.671 |
| Probe + social | 0.603 | 0.638 |
| Probe + pressure | 0.629 | 0.634 |
| Probe + infrastructure and terrain | 0.643 | 0.723 |
| Probe + dynamic context | 0.736 | 0.731 |
| Dynamic context + landscape | 0.764 | 0.729 |
| Full reduced context | 0.753 | 0.736 |
| Context only | 0.729 | 0.725 |

Logística confirma parte do padrão. Em core5 corpo novo, dinâmica com paisagem chega a AUC 0,731 e captura30 0,480. Em probe4 corpo novo, dinâmica com paisagem logística fica em AUC 0,719, atrás do HGB 0,764.

### Corpo novo e futuro, AUC macro HGB

| Feature set | probe4 | core5 |
|---|---:|---:|
| Probe only | 0.626 | 0.718 |
| Probe + dynamic context | 0.764 | 0.764 |
| Dynamic context + landscape | 0.785 | 0.773 |
| Full reduced context | 0.780 | 0.781 |
| Context only | 0.754 | 0.783 |

A leitura temporal pede cautela. O teste futuro tem 809 coletas probe4 e 612 core5, poucos corpos e prevalências distintas. Contexto estático recente pode reconhecer regime do corpo retido em anos próximos das fontes estáticas.

## Justiça e fronteira

Referência: core5, corpo novo, sonda dinâmica, HGB, orçamento de 30% dentro de cada corpo.

- Ranking só por risco: captura geral de eventos 0,393; captura no tercil alto de vulnerabilidade 0,387; captura ponderada por população 0,427; captura ponderada por população vulnerável proxy 0,426.
- Por tercil com ranking só por risco: captura 0,447 no baixo, 0,353 no médio e 0,387 no alto. Eventos perdidos: 296, 398 e 344.
- Alpha 0,75, com 75% do peso no risco e 25% na vulnerabilidade: captura geral 0,389; captura no tercil alto 0,483; captura ponderada por população 0,450. Custo de eficiência perto de 0,4 ponto percentual compra ganho de 9,6 pontos no tercil alto.
- Alpha 0,50: captura geral 0,363; captura no tercil alto 0,690. A alocação concentra estações vulneráveis e a captura no tercil baixo cai para 0,028.
- Alpha 0,25: captura geral 0,351; captura no tercil alto 0,909.
- Só vulnerabilidade: captura geral 0,335; captura no tercil alto 0,968.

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
2. Social fora da entrada principal de contaminação. Vulnerabilidade entra na alocação com alpha perto de 0,75, na cobertura mínima e na auditoria por grupo.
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
