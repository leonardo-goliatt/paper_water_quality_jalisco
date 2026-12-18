# Jalisco socioambiental: camada climatica NASA POWER executada

Data: 18/12/2026. Estado: primeira camada externa baixada, juntada e testada. Sem push ao GitHub.

## O que foi feito

- NASA POWER diario baixado para as 50 coordenadas unicas de estacao, de 01/11/2008 a 29/02/2024, com cache local e hash por arquivo.
- Variaveis da fonte: precipitacao corrigida, temperatura a 2 m, umidade relativa, vento, radiacao solar e pressao.
- Defasagens montadas com dias estritamente anteriores a coleta: chuva acumulada em 1, 3, 7, 14, 30 e 90 dias, chuva maxima em 7 e 30 dias, indice de precipitacao antecedente de 30 dias, dias secos anteriores e medias de 7 e 30 dias das demais variaveis.
- Juncao completa: 3.981 coletas, zero coleta sem coordenada.
- Tabela analitica salva em `analytic_table_climate.csv`, resultados em `climate_ablation_results.json`, `climate_ablation_macro.csv`, `climate_ablation_per_fold.csv` e `climate_reduced_ablation.csv`, script reprodutivel em `01_nasa_power_climate_ablation.py`, tudo em `~/workspace/jalisco_socioambiental/`.

## Resultado central

Clima ajuda, com desenho certo. O conjunto climatico completo, com 19 variaveis colineares, machuca a regressao logistica em corpo novo e futuro. O conjunto reduzido, centrado em chuva antecedente, ajuda a sonda nos dois recortes.

### Quatro corpos com turbidez, 3.169 casos

Corpo novo, AUC macro:

- sonda core5, logistica: 0,696
- core5 mais chuva antecedente, logistica: 0,702, captura com 30% do orcamento 45,6%
- core5 mais clima reduzido, logistica: 0,707
- minimo pH, OD e turbidez, logistica: 0,705
- minimo mais clima reduzido, logistica: 0,709
- core5, HGB: 0,662, subindo para 0,699 com chuva antecedente

Corpo novo e futuro, AUC macro:

- core5, logistica: 0,747, subindo para 0,758 com chuva antecedente e 0,760 com clima reduzido
- minimo, logistica: 0,771, subindo para 0,778 com mes do ano
- core5, HGB: 0,702, subindo para 0,747 com chuva antecedente
- clima completo machuca a logistica: core5 cai para 0,715 e minimo cai para 0,727

Temporal desde 2022: clima reduzido leva HGB core5 de 0,880 para 0,895.

### Cinco corpos sem turbidez, 3.647 casos, Rio Verde incluido

Corpo novo, AUC macro:

- probe4, HGB: 0,649, subindo para 0,704 com chuva antecedente e 0,730 com clima completo
- probe4, logistica: 0,641, subindo para 0,682 com clima reduzido

Corpo novo e futuro, AUC macro:

- probe4, HGB: 0,641, subindo para 0,714 com chuva antecedente ou clima completo
- probe4, logistica: 0,652, subindo para 0,685 com clima reduzido e 0,702 com mes do ano

## Leitura cientifica

1. Chuva antecedente carrega sinal real de transferencia. O ganho aparece em corpo novo e em corpo novo e futuro, com validacao que exclui o corpo inteiro do treino.
2. Sazonalidade simples, mes do ano em seno e cosseno, ja entrega parte do ganho. Chuva antecedente entrega ganho adicional, principalmente no HGB e no recorte com Rio Verde.
3. Clima completo em logistica e armadilha de colinearidade e de regime. O conjunto reduzido e o desenho defensavel para o artigo.
4. O ganho climatico e maior sem turbidez. Clima compensa parte da informacao que a turbidez ja carrega na sonda. Com turbidez presente, o ganho fica menor e concentrado em rios.
5. Por corpo, clima ajuda Santiago de forma consistente e machuca lagos em algumas configuracoes completas. Heterogeneidade por corpo precisa entrar na figura e na discussao.
6. Brier segue alto em corpo novo nas configuracoes com clima. Ordenacao melhora, calibracao segue pedindo intercepto local.

## Limites

- NASA POWER e grade de reanalise. Chuva local extrema e escoamento de microbacia escapam.
- Defasagem usa dia anterior a coleta. Alerta futuro pede previsao de chuva e vazao, etapa separada.
- Cinco corpos geram poucos folds espaciais. Ganho macro precisa leitura por corpo.
- Camadas MODIS, uso do solo e social seguem pendentes. Vulnerabilidade ainda nao entrou no modelo.

## Proxima etapa recomendada

Camada social com CONAPO marginacion 2020 e INEGI Censo 2020 por AGEB e localidade, juntada por coordenada e buffer, com vulnerabilidade na priorizacao e nas metricas de justica. Em paralelo, MODIS e uso do solo em buffers de 500 m a 10 km testam a camada de paisagem.
