# Jalisco: camada MODIS e uso do solo

Data: 18/12/2026. Estado: executada localmente, sem push.

## Fontes e método

- MOD13Q1 Collection 6.1, Terra: NDVI e EVI.
- MOD11A2 Collection 6.1, Terra: LST diurna e noturna em °C.
- Acesso pelos COGs públicos espelhados no Microsoft Planetary Computer, com assinatura SAS anônima. Credencial Earthdata ficou dispensada.
- Uso e cobertura: ESA WorldCover 2021 v200, COGs públicos AWS, frações calculadas com decimação para cerca de 50 m.
- Estações: 50 coordenadas únicas.
- Buffers circulares: 500 m, 1 km, 3 km, 5 km e 10 km.
- MODIS temporal: âncora mensal, último composto terminando em cada mês e tile. Para cada coleta, entram só compostos com fim estritamente anterior à data da coleta. Variáveis por coleta: último composto anterior e média dos compostos anteriores dentro de 90 dias.
- NDVI e EVI foram lidos em meia resolução, cerca de 463 m, para viabilizar a extração. Buffer de 500 m fica aproximado.
- LST foi lida na resolução nativa de 1 km. Buffer de 500 m representa poucos pixels e pede cautela.

## Cobertura

- Tabela analítica: 3.981 coletas, 156 colunas, junção completa.
- Série MODIS por buffer: 36.800 linhas, 368 itens MOD13Q1 e 368 itens MOD11A2, quatro bandas.
- NDVI e EVI defasados: cobertura de 100% nas coletas, lag médio de 16,1 dias, máximo de 32 dias.
- LST defasada: cobertura de 100% para existência de composto anterior, lag médio de 15,3 dias, máximo de 32 dias.
- Valores válidos no último composto: LST diurna 91,9% em 500 m e 98,1% em 1 km. LST noturna 82,6% em 500 m, 88,7% em 1 km e 93,9% em 10 km.
- Fração válida média nos compostos de 90 dias: NDVI perto de 99%, EVI perto de 100%, LST diurna perto de 97%, LST noturna perto de 89%.
- Uso do solo: 50 estações, frações somando 1 em todos os buffers.

## Ablação inicial

Métrica principal: AUC macro. Conjuntos de paisagem usam NDVI, EVI, LST diurna e noturna em 1, 3 e 10 km, último composto e média de 90 dias, mais frações de árvore, agricultura, urbano, água, gramínea e solo exposto em 1, 3 e 10 km.

### Quatro corpos com turbidez, core5

Corpo novo:

- core5 HGB: AUC 0,662
- core5 mais clima HGB: 0,688
- core5 mais paisagem HGB: 0,694
- core5 mais clima e paisagem HGB: 0,711
- paisagem sozinha logística: 0,678

Corpo novo e futuro:

- core5 HGB: 0,710
- core5 mais clima HGB: 0,752
- core5 mais paisagem HGB: 0,755
- core5 mais clima e paisagem HGB: 0,766
- core5 mais paisagem logística: 0,779
- paisagem sozinha logística: 0,758

Temporal desde 2022:

- core5 HGB: 0,883
- core5 mais clima e paisagem HGB: 0,926
- paisagem sozinha HGB: 0,924

### Cinco corpos sem turbidez, probe4

Corpo novo:

- probe4 HGB: 0,648
- paisagem sozinha HGB: 0,669
- probe4 mais clima e paisagem HGB: 0,724

Corpo novo e futuro:

- probe4 HGB: 0,656
- paisagem sozinha HGB: 0,723
- probe4 mais clima e paisagem HGB: 0,763

## Leitura

Paisagem carrega sinal forte de regime e lugar. O ganho temporal grande, com paisagem sozinha perto do modelo completo, sugere reconhecimento de estação e corpo por contexto estático. Em corpo novo o ganho segue real e menor, então a camada ajuda transferência sem resolver calibração. Brier piora em várias configurações com paisagem, especialmente logística, indicando ordenação melhor com probabilidade mal calibrada. Intercepto local segue necessário.

Uso do solo de 2021 aplicado a coletas de 2009 a 2024 mede contexto estrutural recente. Alegação causal ou temporal pede mapas históricos, por exemplo MCD12Q1 anual, e sensibilidade restrita a anos próximos de 2021.

Buffer circular mistura margem oposta, área urbana sem drenagem para o ponto e tributários distintos. Versão forte usa área de contribuição a montante para rios e bacia de drenagem para lagos.

## Arquivos

- `02_modis_landcover_ablation.py`: script reprodutível com cache retomável.
- `stations_unique.csv`: 50 coordenadas únicas.
- `modis_buffer_timeseries.csv`: estatísticas MODIS por item, banda, estação e buffer.
- `landcover_buffer_fractions.csv`: frações ESA WorldCover por estação e buffer.
- `analytic_table_landscape.csv`: coletas com clima, MODIS defasado e uso do solo.
- `landscape_ablation_macro.csv` e `landscape_ablation_per_fold.csv`: ablação.
- `landscape_results.json`: cobertura, fontes e resultados macro.
- `cache/`: estatísticas por item MODIS para retomada.

## Limites

- Âncora mensal MODIS perde variação de 8 e 16 dias dentro do mês.
- NDVI e EVI em meia resolução enfraquecem buffer de 500 m.
- LST noturna tem mais nuvem e ausência.
- ESA WorldCover 2021 é estático e posterior a grande parte das coletas.
- Imputação mediana da ablação inicial foi global por conjunto, detalhe pequeno e otimista. Versão do artigo deve imputar dentro do treino.
- Cinco corpos geram poucos folds espaciais. Heterogeneidade por corpo está no CSV por fold.
