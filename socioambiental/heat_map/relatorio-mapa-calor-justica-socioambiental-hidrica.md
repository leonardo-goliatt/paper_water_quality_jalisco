# Mapa de calor de justiça socioambiental hídrica, Jalisco

Superfície contínua sobreposta ao basemap profissional Esri/OSM com alpha, estações marcadas por corpo hídrico, hachura e contorno onde incerteza composta é maior ou igual a 0,55, escala, norte, graticule lat/lon, legenda, inset México/Jalisco e zooms de Cajititlán e Zapotlán.

Índice de vulnerabilidade socioambiental hídrica = 100 x (0,35 risco contínuo em percentil na grade + 0,25 população exposta + 0,25 vulnerabilidade + 0,15 déficit de cobertura). Risco vem de `continuous_map/grid_continuous_risk.csv`, modelo context-only extrapolado das estações. Componentes sociais vêm de `justice_map/justice_index_stations.csv`, interpolados à grade por IDW das 8 estações mais próximas.

Limite: superfície é hipótese de priorização. Contexto sem sonda transfere mal entre corpos, componentes sociais interpolados suavizam fronteiras reais e buffer circular ignora montante e jusante. Hachura marca onde a leitura pede coleta nova antes de decisão.
