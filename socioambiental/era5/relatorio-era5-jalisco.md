# Jalisco socioambiental: camada ERA5 e ERA5-Land executada

Data: 18/12/2026. Estado: camada baixada, juntada e testada localmente. Sem push.

## Acesso usado

O CDS oficial exige conta e token, e nao ha credencial local disponivel. A rota usada foi a Open-Meteo Historical Weather API, publica e sem chave:

- `models=era5_land`, grade de 0,1 grau: temperatura do ar a 2 m horaria e umidade do solo em 0 a 7 cm, 7 a 28 cm e 28 a 100 cm, agregadas a medias diarias UTC.
- `models=era5`, grade de 0,25 grau: precipitacao diaria, vento medio e maximo a 10 m, temperatura media e evapotranspiracao de referencia ET0 FAO.
- Teste direto na API mostrou precipitacao, vento e ET0 nulos com `models=era5_land`, e `runoff` e `evapotranspiration` nulos nos dois modelos. Escoamento e evaporacao real do ERA5-Land seguem pendentes de CDS ou Earth Engine com credencial. O balanco chuva menos ET0 entrou como proxy declarado, com nome proprio, sem ser chamado de runoff.

## Cobertura

- 50 coordenadas unicas de estacao, 01/11/2008 a 29/02/2024, 5.599 dias por coordenada, zero dia faltando em todas as variaveis baixadas.
- As 50 coordenadas caem em 25 celulas ERA5-Land e 17 celulas ERA5. Estacoes vizinhas compartilham celula, limite espacial real da camada.
- Juncao completa: 3.981 coletas, 61 variaveis ERA defasadas, zero nulo.
- Defasagens de 1, 3, 7, 14, 30 e 90 dias, sempre terminando no dia anterior a coleta. Precipitacao e ET0 em soma, solo, temperatura e vento em media, mais chuva maxima, indice de precipitacao antecedente, dias secos e chuva menos ET0.
- Chuva ERA e NASA concordam mais em janela longa: correlacao 0,55 em 1 dia, 0,85 em 7 dias, 0,91 em 30 dias e 0,93 em 90 dias nas coletas.

## Ablacao

Mesma regua da camada climatica: alvo coliformes fecais acima de 10.000 NMP/100 ml, logistica e HGB, corpo novo e corpo novo e futuro desde 2022. Recortes: core5 com turbidez, 3.169 casos em 4 corpos; probe4 sem turbidez, 3.647 casos em 5 corpos com Rio Verde. O conjunto `nasa_precip` reproduz o bloco de chuva antecedente ja reportado. O conjunto `nasa_reduced` aqui e esse bloco mais temperatura e vento NASA de 7 e 30 dias, definicao declarada no script e no JSON. O conjunto `era_reduced` e chuva ERA mais temperatura ERA5-Land, vento, umidade do solo superficial e profunda e ET0.

### Quatro corpos com turbidez, AUC macro

Corpo novo:

- sonda core5: logistica 0,696, HGB 0,662
- core5 mais chuva NASA: logistica 0,702, HGB 0,699
- core5 mais chuva ERA: logistica 0,696, HGB 0,685
- core5 mais ERA reduzido: logistica 0,676, HGB 0,684
- core5 mais NASA e ERA reduzidos: logistica 0,683, HGB 0,683

Corpo novo e futuro:

- sonda core5: logistica 0,747, HGB 0,702
- core5 mais chuva NASA: logistica 0,758, HGB 0,747
- core5 mais chuva ERA: logistica 0,753, HGB 0,709
- core5 mais ERA reduzido: logistica 0,713, HGB 0,704
- core5 mais NASA e ERA reduzidos: logistica 0,717, HGB 0,713

### Cinco corpos sem turbidez, AUC macro

Corpo novo:

- sonda probe4: logistica 0,641, HGB 0,649
- probe4 mais chuva NASA: logistica 0,675, HGB 0,704
- probe4 mais chuva ERA: logistica 0,684, HGB 0,687
- probe4 mais ERA reduzido: logistica 0,675, HGB 0,710
- probe4 mais NASA e ERA reduzidos: logistica 0,681, HGB 0,714, captura com 30% do orcamento 48,3% no HGB

Corpo novo e futuro:

- sonda probe4: logistica 0,652, HGB 0,641
- probe4 mais chuva NASA: logistica 0,680, HGB 0,714
- probe4 mais chuva ERA: logistica 0,701, HGB 0,701
- probe4 mais ERA reduzido: logistica 0,686, HGB 0,720
- probe4 mais NASA e ERA reduzidos: logistica 0,678, HGB 0,728, captura com 30% do orcamento 52,8% no HGB, melhor resultado do recorte

## Leitura cientifica

1. Com turbidez na sonda, chuva NASA segue vencendo chuva ERA. ERA reduzido, com solo, vento e ET0, machuca a logistica nos dois esquemas e fica atras do bloco de chuva simples.
2. Sem turbidez e com Rio Verde, ERA ganha espaco. Chuva ERA vence chuva NASA na logistica em corpo novo e em corpo novo e futuro. ERA reduzido empata com NASA reduzido no HGB futuro, 0,720 contra 0,720.
3. Combinar NASA e ERA reduzidos ajuda so no recorte de cinco corpos com HGB. No recorte core5, combinar machuca.
4. Umidade do solo, vento e ET0, do jeito que entraram, compram pouco. O sinal util da camada e chuva antecedente, igual ao NASA POWER. Solo pode render mais como anomalia sazonal ou interacao com chuva, teste futuro declarado.
5. Brier segue alto em corpo novo. Ordenacao melhora, calibracao segue pedindo intercepto local.

## Arquivos

- `02_era5_land_ablation.py`: script reprodutivel, baixa com cache, junta e roda a ablacao.
- `analytic_table_era5.csv`: 3.981 coletas com sonda, NASA e 61 variaveis ERA.
- `era5_ablation_macro.csv` e `era5_ablation_per_fold.csv`: resultados macro e por corpo retido.
- `era5_ablation_results.json`: manifesto com acesso, variaveis, definicoes de conjuntos, hashes do cache e resultados.
- `era5_coverage_by_coordinate.csv` e `era5_grid_cells.csv`: cobertura e celula de grade por coordenada.
- `cache/`: respostas brutas da API, cerca de 280 MB, regeneraveis pelo script.

## Limites e proxima etapa

- Precipitacao, vento e ET0 vieram do ERA5 de 0,25 grau, grade mais grossa que o ERA5-Land. Temperatura e solo vieram do ERA5-Land de 0,1 grau.
- Runoff e evaporacao real pedem CDS com token ou Earth Engine com conta. Com credencial, a troca e direta no script e o desenho de defasagem fica igual.
- Dias UTC contra data local da coleta geram deslocamento de ate um dia na borda da janela. A regra de excluir o dia da coleta protege contra vazamento.
