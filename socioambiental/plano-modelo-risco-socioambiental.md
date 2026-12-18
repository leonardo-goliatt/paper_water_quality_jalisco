# Jalisco: modelo de risco socioambiental da qualidade da água

Data: 18/12/2026. Estado: desenho de trabalho, sem coleta externa nova executada.

## Ideia central

Usar latitude, longitude e data de cada coleta em Jalisco para juntar quatro camadas:

1. sonda barata de campo;
2. clima e hidrologia defasados;
3. paisagem e uso do solo por sensoriamento remoto;
4. exposição e vulnerabilidade social no entorno da estação.

O produto final é um escore de prioridade para coleta laboratorial e alerta, com probabilidade de contaminação fecal, população exposta estimada, vulnerabilidade local e incerteza. A pergunta científica é de alocação sob escassez: onde medir primeiro para detectar contaminação sem deixar comunidades vulneráveis invisíveis?

## Base já disponível

- 3.981 registros ambientais em cinco corpos: Cajititlán, Zapotlán, Río Santiago, Río Verde e Río Zula-Lerma.
- 55 registros em `sitios.csv`, 50 coordenadas únicas, zero coordenada ausente e 5 linhas com coordenada repetida por alias de estação.
- Coliformes fecais observados em 3.906 registros.
- Período geral: 2009 a 2024, com Río Zula-Lerma começando em 2020.
- Sonda primária atual: temperatura, pH, oxigênio dissolvido, condutividade elétrica e turbidez. Río Verde carece de turbidez.
- Alvo principal proposto: probabilidade de coliformes fecais acima de 10.000 NMP/100 ml.
- Alvos secundários: acima de 1.000 NMP/100 ml, log10 da concentração, DBO, DQO, fósforo total e sólidos suspensos.

## Camadas externas propostas

### Clima e hidrologia

- NASA POWER diário por ponto: precipitação, temperatura, umidade relativa, vento, radiação solar e pressão.
- ERA5-Land horário ou diário: precipitação, escoamento superficial e total, umidade do solo, evapotranspiração, temperatura e vento. Resolução espacial perto de 9 a 11 km.
- CHIRPS diário como sensibilidade para precipitação.
- Janelas defasadas obrigatórias: 1, 3, 7, 14, 30 e 90 dias antes da coleta. Chuva do dia da coleta entra só em análise de nowcast com hora conhecida. Forecast usa previsão disponível antes do evento.
- Variáveis derivadas: chuva acumulada, chuva máxima diária, dias secos anteriores, índice de precipitação antecedente, escoamento acumulado, umidade do solo média e anomalia sazonal.

### MODIS e paisagem

- MOD13Q1: NDVI e EVI, 250 m, composto de 16 dias.
- MOD11A2: temperatura da superfície, 1 km, composto de 8 dias.
- MOD16A2: evapotranspiração, 500 m, composto de 8 dias, se a cobertura e a qualidade permitirem.
- MCD12Q1 ou ESA WorldCover: frações de agricultura, área urbana, vegetação, água e solo exposto.
- Buffers ao redor da estação: 500 m, 1 km, 3 km, 5 km e 10 km.
- Para rios, buffer circular é aproximação inicial. A versão forte usa área de contribuição a montante com HydroBASINS, HydroRIVERS e modelo digital de elevação.
- Variáveis derivadas: NDVI médio e mínimo no buffer, fração urbana, fração agrícola, área impermeável estimada, distância a área urbana, distância a estrada, distância a lançamento conhecido quando houver cadastro confiável.

### Socioeconômico e exposição

- CONAPO 2020: índice e grau de marginación por AGEB urbana, localidade, colônia e município.
- INEGI Censo 2020 por AGEB e localidade: população, domicílios, água encanada, drenagem, sanitário, superlotação, escolaridade, renda aproximada por indicadores censitários e acesso a serviços.
- IIEG Jalisco: camadas estaduais de marginación por AGEB, localidade e colônia em shapefile ou KML.
- WorldPop ou GHSL: população em grade para buffers e área de contribuição.
- Variáveis derivadas: população em 1, 3, 5 e 10 km, população vulnerável estimada, percentual sem drenagem, percentual sem água encanada, índice de marginación ponderado por população, distância a localidade, densidade populacional e razão entre população a montante e população local.
- Uso da água por estação segue como dado a levantar: abastecimento, irrigação, pesca, recreação, dessedentação e uso industrial. Sem uso da água, exposição é proxy populacional.

## Desenho do modelo

### Conjuntos de variáveis para ablação

1. `probe5`: sonda barata.
2. `probe5_climate`: sonda mais NASA POWER e ERA5-Land defasados.
3. `probe5_landscape`: sonda mais MODIS e uso do solo.
4. `probe5_social`: sonda mais exposição e vulnerabilidade.
5. `full_context`: sonda, clima, paisagem e social.
6. `context_only`: clima, paisagem e social, sem sonda, para medir teto de mapa de risco sem coleta de campo.
7. `social_only`: vulnerabilidade e exposição, como baseline de justiça e alocação.

### Modelos

- Regressão logística regularizada como modelo principal interpretável.
- Random Forest e HistGradientBoosting como contraste flexível.
- GAM ou modelo aditivo com splines para curvas de chuva antecedente, turbidez, NDVI e marginación.
- GMM ou regimes apenas se vencerem o simples em transferência espacial.
- Calibração local por intercepto com campanhas locais pareadas.
- Incerteza por bootstrap de estações e corpos, intervalo de probabilidade e bandeira de fora de domínio.

### Validação

- Corpo hídrico novo: deixar um corpo inteiro fora.
- Corpo novo e futuro: treino em outros corpos até 2021, teste no corpo retido desde 2022.
- Estação nova dentro de corpo conhecido.
- Campanha nova.
- Ano futuro.
- Bloco espacial por distância, para reduzir vazamento por estações vizinhas.
- Sensibilidade temporal do dado social: CONAPO e INEGI 2020 aplicados a coletas de 2009 a 2024 medem contexto estrutural. Alegação temporal forte pede censos 2010 e 2020 interpolados ou análise restrita a 2018 a 2024.

### Métricas científicas e de justiça

- AUC, AP, Brier, calibração, sensibilidade, especificidade e taxa de alerta.
- Captura de eventos com 10%, 20%, 30% e 50% do orçamento laboratorial.
- Eventos detectados por análise.
- Eventos perdidos por corpo, estação e faixa de vulnerabilidade.
- Detecção ponderada por população exposta.
- Detecção ponderada por população vulnerável.
- Cobertura mínima por comunidade ou faixa de marginación.
- Custo laboratorial para atingir sensibilidade mínima em cada faixa social.
- Fronteira eficiência-equidade: ranking por risco puro, ranking por exposição, ranking por vulnerabilidade e alocação com cobertura mínima.

## Produto operacional

O celular recebe sonda, coordenadas e data. O sistema devolve:

- probabilidade calibrada de evento fecal crítico;
- faixa verde, amarela ou vermelha;
- prioridade de coleta laboratorial;
- população e vulnerabilidade no entorno;
- motivo principal do escore em linguagem simples;
- aviso de fora de domínio quando clima, paisagem ou sonda fogem do treino.

A decisão de alerta usa custo assimétrico. Em comunidade vulnerável, falso negativo pesa mais. O limiar operacional pode variar por uso da água e vulnerabilidade, com taxa de falso alarme reportada junto.

## Riscos e cuidados

- Coordenada de estação em lago e rio representa ponto de coleta. População no buffer circular pode incluir margem oposta e área sem relação hidrológica.
- Rio pede área a montante. Lago pede bacia de contribuição e entradas tributárias.
- Dado social de 2020 aplicado a 2009 cria anacronismo. Tratar como contexto estrutural ou montar série 2010 e 2020.
- MODIS em estação de rio estreito mistura água, margem, agricultura e cidade. Buffer e frações de uso do solo são mais honestos que pixel central.
- ERA5-Land tem grade grossa para microbacia. NASA POWER também é grade. Chuva local extrema pode escapar.
- Vulnerabilidade como entrada do modelo de contaminação pode virar profecia de estigma. Uso seguro: vulnerabilidade entra na priorização, na avaliação de justiça e como contexto, com ablação mostrando ganho e dano por grupo.
- Cinco corpos geram poucos folds espaciais. Resultado precisa heterogeneidade por corpo e intervalo honesto.

## Plano de execução

1. Harmonizar estações e aliases, fechar tabela estação, corpo, latitude, longitude e período.
2. Baixar NASA POWER diário para 50 coordenadas únicas, 2009 a 2024, com cache e manifesto.
3. Baixar ERA5-Land para caixa de Jalisco e extrair séries por estação.
4. Extrair MOD13Q1, MOD11A2 e uso do solo em buffers.
5. Baixar CONAPO e INEGI 2020, juntar por AGEB, localidade e buffer populacional.
6. Montar tabela analítica por coleta com defasagens e proveniência de cada variável.
7. Rodar ablações e validações espaciais e temporais.
8. Rodar alocação laboratorial com métricas de justiça.
9. Gerar mapa de risco, figura de fronteira eficiência-equidade e protótipo de celular.

## Fontes iniciais

- CONAPO, Índices de marginación 2020: http://www.gob.mx/conapo/documentos/indices-de-marginacion-2020-284372
- IIEG Jalisco, distribuição territorial e camadas AGEB e marginación: https://iieg.gob.mx/ns/?page_id=881
- INEGI, Censo 2020 por AGEB e manzana urbana, nota de variáveis de água e drenagem: https://inegi.org.mx/contenidos/programas/ccpv/2020/doc/Nota_reemplazo_microdatos_ageb_16_marzo.pdf
- MODIS ORNL, produtos e resoluções: https://modis.ornl.gov/sites?id=us_virginia_neon_scbi
- ERA5-Land, variáveis e resolução: https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_HOURLY
