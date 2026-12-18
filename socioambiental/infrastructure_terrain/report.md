# Jalisco: infraestrutura, acesso e terreno

Gerado em 2026-12-18T16:20:16.565868+00:00. Sem push.

## Cobertura

- 50 coordenadas únicas, 55 rótulos de estação (aliases compartilham a linha).
- OSM via Overpass, pool de endpoints: https://overpass-api.de/api/interpreter, https://lz4.overpass-api.de/api/interpreter, https://z.overpass-api.de/api/interpreter, https://overpass.private.coffee/api/interpreter, https://overpass.kumi.systems/api/interpreter, https://overpass.openstreetmap.fr/api/interpreter; execução final leu o cache bruto.
- Timestamp da base OSM retornado: 2026-07-24T11:04:51Z, 2026-12-18T15:52:50Z, 2026-12-18T15:53:51Z, 2026-12-18T15:54:51Z, 2026-12-18T15:55:50Z, 2026-12-18T15:56:50Z, 2026-12-18T15:57:50Z, 2026-12-18T15:58:51Z, 2026-12-18T15:59:50Z, 2026-12-18T16:00:49Z, 2026-12-18T16:01:49Z, 2026-12-18T16:02:50Z, 2026-12-18T16:04:47Z, 2026-12-18T16:05:48Z, 2026-12-18T16:06:51Z, 2026-12-18T16:07:51Z, 2026-12-18T16:10:48Z, 2026-12-18T16:11:51Z.
- Terreno: SRTM 30 m via OpenTopoData (`srtm30m`), grade de 250 a 1000 m e cruz de 30/90 m para declividade e aspecto.

## Categorias OSM: estações com elemento dentro do raio de busca

| categoria | raio (m) | estações | mediana da distância ao mais próximo (m) |
|---|---:|---:|---:|
| road | 5000 | 50/50 | 126 |
| major_road | 5000 | 45/50 | 740 |
| bridge | 10000 | 50/50 | 894 |
| hospital | 10000 | 42/50 | 4413 |
| health | 10000 | 43/50 | 2916 |
| school | 10000 | 50/50 | 1290 |
| wastewater | 10000 | 37/50 | 3996 |
| water_works | 10000 | 4/50 | 6608 |
| industrial | 5000 | 26/50 | 4170 |
| urban_landuse | 5000 | 43/50 | 1354 |
| settlement | 10000 | 49/50 | 1486 |
| water_body | 5000 | 44/50 | 0 |
| waterway | 5000 | 50/50 | 136 |
| drinking_water | 10000 | 9/50 | 9216 |
| public_transport | 10000 | 39/50 | 3686 |
| railway_station | 10000 | 11/50 | 8184 |
| dam | 10000 | 20/50 | 9317 |
| landfill | 10000 | 10/50 | 7157 |
| mining | 10000 | 7/50 | 11921 |

## Terreno por corpo hídrico (medianas)

| corpo | elevação SRTM (m) | declividade 90 m (graus) | relevo 1 km (m) | distância a estrada (m) | distância a povoado (m) |
|---|---:|---:|---:|---:|---:|
| Laguna de Cajititlán | 1548 | 0.4 | 30 | 465 | 874 |
| Laguna de Zapotlán | 1498 | 0.0 | 8 | 544 | 2384 |
| Río Santiago | 1510 | 2.1 | 80 | 13 | 885 |
| Río Verde | 1534 | 4.7 | 156 | 7 | 2754 |
| Río Zula-Lerma | 1530 | 0.7 | 24 | 2 | 1167 |

## Arquivos

- `03_infrastructure_terrain.py`: script reprodutível, com a consulta Overpass completa.
- `station_features.csv`: uma linha por coordenada única.
- `features_by_clave.csv`: uma linha por rótulo de estação, pronta para juntar por `Clave`.
- `osm_category_summary.csv`, `metadata.json`, `cache/` com respostas brutas OSM e amostras SRTM.

## Limites

- OSM é retrato atual. Infraestrutura de hoje aplicada a coletas de 2009 a 2024 mede contexto de acesso e pressão atual, com anacronismo declarado.
- Completude do OSM varia entre cidade e zona rural. Ausência de hospital, escola ou estação de tratamento no OSM pode ser ausência de mapeamento.
- Distância é euclidiana até a geometria. Tempo de viagem pede rede viária e roteamento, etapa separada.
- Distância à margem é proxy: elemento de água ou curso d'água OSM mais próximo. Estação dentro de polígono de água recebe zero.
- SRTM é modelo de superfície de 2000, com ruído em água, vegetação e área urbana. Declividade de estação em lago ou rio mede entorno amostrado, com leitura de contexto.
- Frações de área urbana, industrial e água são estimativas em grade de 100 m dentro do círculo. Comprimento de estrada usa subsegmentos de 50 m.
- `nearest_m` vazio significa nenhum elemento encontrado. Valor acima do raio nominal vem da caixa de bacia dos lagos e fica marcado em `*_nearest_censored_*`.
- Espelhos Overpass retornaram timestamps de base distintos, incluindo um de 2026-07-24. A camada mistura retratos OSM próximos, com datas em `metadata.json`.
