# Jalisco: mapa lat/lon profissional do índice de vulnerabilidade socioambiental hídrica

Data: 18/12/2026. Sem push.

## Produto

Mapa principal das 50 coordenadas únicas, inset México com Jalisco destacado e retângulo da janela principal, legenda por corpo hídrico, cor e tamanho pelo índice de vulnerabilidade socioambiental hídrica, graticule lat/lon WGS84, escala gráfica, norte e zooms das lagunas de Cajititlán e Zapotlán com códigos das estações.

Janela principal: longitude -104,22 a -102,22; latitude 19,58 a 21,78. Projeção Web Mercator para alinhar o basemap, com graticule e rótulos em graus decimais.

## Fontes e atribuição

- Dados das estações e índice: `../justice_map/justice_index_stations.csv`.
- Basemap: Esri World Light Gray Base e Reference. Atribuição no rodapé: Esri, HERE, Garmin, FAO, NOAA, USGS, © OpenStreetMap contributors.
- Inset: GeoJSON público de estados do México em `angelnmara/geojson`, arquivo `mexicoHigh.json`, com Jalisco destacado.
- Tiles e limites ficam em cache local para reprodutibilidade. O script baixa de novo se o cache estiver vazio.

## Leitura cartográfica

Forma separa corpo hídrico. Cor e tamanho repetem o índice para leitura rápida em impressão e tela. Rótulos no mapa principal ficam restritos às estações de maior prioridade e aos corpos. Zooms mostram códigos completos dos lagos, onde o agrupamento espacial exige ampliação.

Índice = 100 × (0,35 risco + 0,25 população exposta + 0,25 vulnerabilidade + 0,15 déficit de cobertura), com componentes em percentis entre as 50 coordenadas. Risco segue observado, conforme relatório do índice de vulnerabilidade socioambiental hídrica.

## Arquivos

- `jalisco_justice_index_professional_map.png`: PNG em 300 dpi.
- `jalisco_justice_index_professional_map.pdf`: PDF com símbolos, textos e graticule vetoriais e basemap raster incorporado.
- `06_professional_latlon_map.py`: script reprodutível.
- `cache/`: tiles Esri e GeoJSON do inset.

## Limites

Basemap é contexto cartográfico atual. Ele não representa uso do solo histórico das coletas. Escala gráfica usa correção local de latitude para Web Mercator. Inset usa limite estadual simplificado. Índice carrega pesos normativos e percentis relativos às 50 coordenadas, com leitura completa no relatório do índice de vulnerabilidade socioambiental hídrica.
