# Camada social de Jalisco: CONAPO 2020 e INEGI Censo 2020

## Resultado

A camada social foi construída para as 50 coordenadas únicas de `stations_inventory.csv` e juntada às 3.981 coletas da tabela climática. Todas as coletas receberam variáveis sociais. Nenhum push foi feito.

Arquivos principais:

- `02_social_layer.py`: script reprodutível de download, junção espacial, buffers e junção analítica.
- `stations_social.csv`: uma linha por coordenada única, com aliases das estações.
- `analytic_table_climate_social.csv`: tabela climática com variáveis sociais repetidas por estação.
- `justice_observed_burden_by_vulnerability_tercile.csv`: carga observada de eventos por tercil de vulnerabilidade no buffer de 5 km.
- `social_summary.json`: cobertura, métodos, limites e métricas de justiça preparadas.
- `source_manifest.json`: URLs, tamanhos e hashes SHA256 dos arquivos brutos.
- `feature_dictionary_social.json`: dicionário resumido das variáveis geradas.
- `raw/`: arquivos oficiais baixados.

## Fontes

A API CKAN de `datos.gob.mx` retornou HTTP 403 nas tentativas de consulta ao conjunto `indices_marginacion`. Os arquivos CONAPO foram baixados do IIEG Jalisco, órgão estadual que republica as camadas oficiais para Jalisco. Os arquivos INEGI foram baixados diretamente do INEGI.

Fontes usadas:

- CONAPO marginación urbana por AGEB, Jalisco: `IMAGBEUrb2020.zip`.
- CONAPO marginación por localidade em pontos, Jalisco: `IMLocPuntoJAL2020.zip`.
- CONAPO marginación por localidade em áreas, Jalisco: `IMLocAreaJAL2020.zip`.
- INEGI Censo 2020 por AGEB e manzana urbana, Jalisco: `ageb_mza_urbana_14_cpv2020_csv.zip`.
- INEGI Censo 2020 ITER por localidade, Jalisco: `iter_14_cpv2020_csv.zip`.

Páginas de referência:

- https://iieg.gob.mx/ns/?page_id=881
- https://www.datos.gob.mx/dataset/indices_marginacion
- https://www.inegi.org.mx/programas/ccpv/2020/

## Cobertura espacial

- Coordenadas únicas: 50.
- Coletas juntadas: 3.981 de 3.981.
- Ponto dentro de AGEB urbana: 4 de 50 coordenadas.
- Ponto dentro de área de localidade: 4 de 50 coordenadas.
- Distância mediana até a AGEB urbana mais próxima: 1,87 km.
- Distância mediana até o ponto de localidade mais próximo: 1,79 km.

A baixa cobertura por ponto é esperada. Muitas estações ficam dentro de lago ou rio, fora de polígonos habitados. Para essas estações, AGEB mais próxima e buffers descrevem contexto territorial próximo. Eles não identificam usuários reais da água.

## Buffers

Buffers circulares de 1 km, 3 km, 5 km e 10 km foram calculados de três formas complementares:

1. AGEB urbana CONAPO com interpolação areal. População e domicílios de cada AGEB foram alocados pela fração da área do polígono dentro do buffer. Marginación e percentuais de carência foram ponderados pela população alocada.
2. Área de localidade CONAPO com população INEGI ITER e interpolação areal. Essa camada cobre localidades urbanas ausentes da camada de pontos e é a melhor estimativa populacional ampla entre as três.
3. Ponto de localidade CONAPO com população INEGI ITER por alocação do centroide. A localidade inteira entra quando o ponto cai dentro do buffer. Essa camada representa localidades pequenas e serve como sensibilidade.

As três populações não devem ser somadas. AGEB urbana está contida em localidades urbanas. Ponto de localidade e área de localidade também se sobrepõem.

População mediana estimada no buffer de 5 km, por corpo:

| Corpo | Coordenadas | AGEB areal | Localidade área areal | Localidade ponto |
|---|---:|---:|---:|---:|
| Laguna de Cajititlán | 10 | 18.153 | 21.558 | 161 |
| Laguna de Zapotlán | 14 | 27.085 | 29.961 | 16 |
| Río Santiago | 13 | 54.840 | 71.655 | 321 |
| Río Verde | 6 | 0 | 692 | 114 |
| Río Zula-Lerma | 7 | 8.177 | 13.253 | 453 |

A camada de pontos de localidade subestima população urbana. Ela não deve ser usada sozinha como exposição populacional.

## Variáveis

Variáveis de ponto e vizinhança:

- código, município e localidade da AGEB ou área de localidade;
- distância até AGEB, área de localidade e ponto de localidade mais próximos;
- `IM_2020`, índice de marginación CONAPO;
- `IMN_2020`, índice normalizado de marginación;
- `GM_2020`, grau de marginación;
- população CONAPO da AGEB;
- percentuais CONAPO sem água encanada, sem drenagem nem sanitário, sem cobertura de saúde e sem educação básica;
- população e domicílios INEGI;
- percentuais INEGI de domicílios sem água encanada e sem drenagem.

Variáveis de buffer, para 1 km, 3 km, 5 km e 10 km:

- população estimada;
- marginación normalizada ponderada por população;
- domicílios estimados;
- percentual de domicílios sem água encanada;
- percentual de domicílios sem drenagem;
- população vulnerável proxy, calculada como população estimada multiplicada pela marginación normalizada ponderada;
- percentuais CONAPO ponderados por população na camada AGEB.

## Carga observada por vulnerabilidade

O tercil usa marginación normalizada ponderada no buffer AGEB de 5 km, com preenchimento pela área de localidade e depois pelo ponto de localidade quando a camada AGEB não cobre o buffer. A tabela é descritiva. Ela mistura corpo hídrico, frequência de coleta e vulnerabilidade territorial.

| Tercil | Coletas | Eventos acima de 10.000 | Prevalência | Coordenadas | População média localidade área 5 km |
|---|---:|---:|---:|---:|---:|
| Menor | 1.426 | 676 | 47,4% | 17 | 25.985 |
| Médio | 1.318 | 554 | 42,0% | 16 | 23.064 |
| Maior | 1.237 | 788 | 63,7% | 15 | 74.107 |

A leitura segura é estreita: estações em territórios de maior marginación no entorno de 5 km concentram prevalência observada maior nesta amostra. Corpo hídrico confunde a comparação. Santiago e Zula-Lerma têm prevalência alta e entorno urbano denso. A análise de justiça precisa estratificar por corpo e usar orçamento laboratorial explícito.

## Métricas de justiça preparadas

Com probabilidades do modelo e orçamento laboratorial, a tabela permite calcular:

- captura de eventos ponderada por população no buffer de 5 km;
- captura ponderada por população vulnerável proxy;
- eventos perdidos por tercil de vulnerabilidade e por corpo;
- cobertura mínima por tercil, corpo e estação;
- custo laboratorial para atingir sensibilidade alvo em cada tercil;
- fronteira entre eficiência total e cobertura mínima dos grupos vulneráveis;
- comparação entre ranking por probabilidade, ranking por probabilidade vezes população, ranking por probabilidade vezes população vulnerável e alocação proporcional.

## Limites

- Buffer circular cruza margem oposta, cidade sem relação hidrológica e área a jusante. Rio pede área de contribuição a montante. Lago pede bacia tributária.
- Interpolação areal assume população uniforme dentro da AGEB ou da localidade.
- Alocação por centroide inclui ou exclui localidades inteiras perto da borda do buffer.
- Variáveis sociais são de 2020 e foram aplicadas a coletas de 2009 a 2024. O uso defensável é contexto estrutural. Análise temporal pede harmonização 2010 e 2020 ou sensibilidade restrita a anos próximos de 2020.
- Marginación descreve território. Ela não mede exposição individual, uso recreativo, pesca, irrigação, abastecimento ou contato com a água.
- Vulnerabilidade deve entrar em priorização, alocação e avaliação de justiça. Uso como preditor direto de contaminação pede ablação separada e checagem de dano por grupo.
- A camada AGEB cobre áreas urbanas. Río Verde tem população AGEB mediana zero no buffer de 5 km, embora localidades rurais existam no entorno.

## Reprodução

Dependências Python: `pandas`, `numpy`, `shapely`, `pyproj` e `pyshp`.

Comando:

```bash
cd ~/workspace/jalisco_socioambiental/social
.venv/bin/python 02_social_layer.py
```

O script baixa as fontes oficiais quando os arquivos brutos estão ausentes, registra hashes e regenera os CSV e JSON.
