# Camadas adicionais de pressão para Jalisco

Data da extração: 18/12/2026. Base espacial: 55 linhas de estação e 50 coordenadas únicas de `stations_inventory.csv`. Buffers circulares de 1, 3, 5, 10 e 25 km. Sem push.

## Resultado direto

A camada mais promissora para a próxima ablação é pressão de esgoto e uso da água: descargas permitidas REPDA, plantas de tratamento em operação e fora de operação, captações superficiais e subterrâneas. A segunda é contexto hidrológico: trecho HydroRIVERS mais próximo, área a montante, vazão média de longo prazo, ordem do rio, distância a barragem e distância a estação hidrométrica. Solo pontual ficou fraco por cobertura. Luzes noturnas entraram completas e servem como proxy urbano, com escala anual pedindo cuidado.

## Extraído

| Camada | Fonte | Registros usados | Saída por estação |
|---|---|---:|---|
| Descargas permitidas | CONAGUA REPDA, camada 0 | 959 no bbox | distância ao ponto mais próximo, contagem e soma de volumes em buffers, tipo dominante em 10 km |
| Captações subterrâneas | CONAGUA REPDA, camada 1 | 20.530 no bbox | distância, contagem, soma de volumes em buffers, uso dominante em 10 km |
| Captações superficiais | CONAGUA REPDA, camada 2 | 6.567 no bbox | distância, contagem, soma de volumes em buffers, uso dominante em 10 km |
| Plantas de tratamento | CEA Jalisco, inventário de julho de 2026 | 229 plantas parseadas, 142 em operação | distância, contagem e vazão de projeto e operação em buffers, separando operação e fora de operação |
| Barragens | CONAGUA SIH, catálogo de presas | 210 no catálogo | distância, contagem em buffers, nome da mais próxima |
| Estações hidrométricas | CONAGUA SIH, catálogo hidros | 1.189 no catálogo | distância, contagem em buffers, nome e chave da mais próxima |
| Rede hidrográfica | HydroRIVERS v1.0 | 3.209 trechos no bbox | trecho mais próximo, área a montante, vazão média, ordem, comprimento e soma de comprimento em buffers |
| Concessões minerárias | SEMARNAT, Diagnóstico Lerma-Santiago, camada 19 | 526 polígonos no bbox | distância ao centro da caixa envolvente, contagem e superfície somada em buffers |
| Elevação e declividade | Copernicus DEM via Open-Meteo | 50 coordenadas | elevação, declividade com offsets de 500 m e relevo local |
| Solo | SoilGrids 2.0 | 25 de 50 coordenadas válidas no ponto | argila, areia, silte, pH, carbono orgânico e nitrogênio em 0 a 5 cm |
| Luzes noturnas | VIIRS VNL via OpenGeoHub, Zenodo 17057876 | 50 coordenadas, anos 2013, 2018 e 2023 | ponto e média e máximo em buffers de 1, 3, 5 e 10 km |

## Leitura por corpo, medianas em 10 km salvo indicação

| Corpo | Descargas REPDA | Distância à descarga, km | PTAR em operação, lps somados | PTAR fora de operação | Captações superficiais | Captações subterrâneas | Área a montante HydroRIVERS, km2 | Vazão média HydroRIVERS, m3/s | VIIRS 2023 média 5 km |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Cajititlán | 17 | 2,08 | 277 | 3 | 12 | 294 | 176 | 0,73 | 0,47 |
| Zapotlán | 6 | 4,68 | 204 | 0 | 12 | 334 | 140 | 0,59 | 0,27 |
| Río Santiago | 11 | 1,75 | 90 | 1 | 11 | 126 | 46.449 | 98,74 | 0,76 |
| Río Verde | 4 | 6,25 | 1,5 | 0,5 | 31 | 83 | 18.639 | 21,14 | 0,03 |
| Río Zula-Lerma | 10 | 3,24 | 60 | 0 | 11 | 197 | 910 | 2,36 | 0,19 |

A leitura separa bem os regimes. Santiago e Verde carregam área a montante e vazão média de outra ordem. Cajititlán combina descarga permitida perto, PTAR em operação somando vazão alta e PTAR fora de operação no entorno. Zapotlán tem captação subterrânea densa no buffer. VIIRS separa Santiago e Cajititlán de Verde.

## Cautelas que mudam o uso no modelo

1. REPDA registra permissão e volume publicado. Permissão prova existência formal do ponto. Carga real, operação atual e lançamento efetivo pedem outra fonte. Confirmar dicionário e unidade de `VOLDESC`, `VOLDESAN`, `VOLEXTANUA` e `VOL_CONS` antes de usar soma de volume como variável. Contagem e distância já são utilizáveis com ressalva declarada.
2. O inventário CEA tem julho de 2026 no nome do arquivo, posterior às coletas até 2024. Uso correto: contexto espacial e análise de sensibilidade. Uso em treino histórico pede versão antiga ou data de entrada em operação por planta.
3. Buffer circular ignora direção do fluxo. Descarga a jusante entra igual a descarga a montante. Próxima versão deve cruzar REPDA e PTAR com grafo HydroRIVERS e HydroBASINS, somando pressão só a montante do trecho da estação. Em lago, somar na bacia contribuinte.
4. Trecho HydroRIVERS mais próximo pode ser tributário errado em estação de lago. Área a montante e vazão média são atributos do trecho escolhido. Conferir estações de Cajititlán e Zapotlán no mapa antes de publicar.
5. Catálogo SIH entrega proximidade e chave. Vazão e nível históricos ainda faltam. A chave da estação mais próxima já está na tabela e permite baixar a série por estação. Pareamento correto pede mesmo rio e posição a montante ou jusante conhecida.
6. Concessão minerária prova direito mineral. Extração ativa, rejeito e drenagem pedem outra camada. Polígono entrou pelo centro da caixa envolvente, aproximação grosseira para concessão grande.
7. Solo pontual validou 25 de 50 coordenadas. Falha concentra em lago, com máscara de água. Próxima versão deve amostrar média de solo válido em buffer terrestre de 1 e 3 km, ou usar fração de argila da bacia contribuinte.
8. VIIRS 2023 veio em nível bem menor que 2013 e 2018 nestes arquivos, fator perto de 7 nas medianas por estação. Comparar nível entre anos fica suspenso até confirmar escala e versão. Dentro de cada ano, ranking e log seguem utilizáveis.
9. DENUE, SIAP agrícola e pecuário, estradas OSM e séries SIH ficaram inventariados sem extração completa nesta rodada. Overpass recusou as consultas por capacidade. DENUE pede baixar o arquivo de Jalisco e filtrar SCIAN industrial, agroindustrial, pecuário e de saneamento, ponderando por estrato de pessoal. SIAP pede junção municipal anual com defasagem.

## Prioridade para a próxima ablação

1. `pressure_sewage`: contagem REPDA de descargas em 3 e 10 km, distância à descarga, PTAR em operação e fora de operação em 10 km, vazão de operação somada em 10 km.
2. `pressure_water_use`: captações superficiais e subterrâneas em 10 km, com uso dominante como categoria ou frações por uso agrícola, público urbano e industrial.
3. `hydro_context`: log da área a montante, log da vazão média HydroRIVERS, ordem do rio, distância a barragem e a estação hidrométrica.
4. `urban_proxy`: log de VIIRS 2023 média em 5 km, com ano fixo declarado.
5. `terrain`: elevação e declividade.
6. Solo só depois da versão em buffer terrestre. Mineração só como sensibilidade, com concessão declarada como direito mineral.

## Arquivos

- `station_pressure_all.csv`: 55 estações, 182 colunas, pressão, hidrologia, terreno, solo e luzes noturnas.
- `station_pressure_features.csv`: saída do script 01.
- `station_soil_nightlights.csv`: saída do script 02.
- `unique_coordinate_pressure_features.csv`: 50 coordenadas únicas.
- `extraction_summary.json` e `soil_nightlights_summary.json`: cobertura e estado por camada.
- `inventario-fontes.csv`: fontes, URLs, cobertura, uso e cautela.
- `01_extract_pressure_layers.py` e `02_extract_soil_nightlights.py`: scripts reprodutíveis.
- `raw/`: catálogos e pontos brutos baixados, incluindo HydroRIVERS de 64 MB.

## Fontes principais

- CONAGUA REPDA: https://sigagis.conagua.gob.mx/ArcGIS/rest/services/LocREPDA1/MapServer
- CEA Jalisco PTAR: https://www.ceajalisco.gob.mx/doc/INVENTARIO%20JULIO%202026_PAGINA-CEAJ.pdf
- CONAGUA SIH presas: https://sih.conagua.gob.mx/presas.html
- CONAGUA SIH hidros: https://sih.conagua.gob.mx/hidros.html
- HydroRIVERS: https://www.hydrosheds.org/products/hydrorivers
- SEMARNAT concessões: https://geomaticasig1.semarnat.gob.mx/arcgis/rest/services/aps/Diagnostico_Lerma_Santiago/MapServer/19
- SoilGrids: https://rest.isric.org/soilgrids/v2.0/properties/query
- VIIRS Zenodo: https://zenodo.org/records/17057876
- INEGI DENUE: https://www.inegi.org.mx/app/descarga/?ti=6
- SIAP dados abertos: https://nube.agricultura.gob.mx/datosAbiertos/Agricola.php
