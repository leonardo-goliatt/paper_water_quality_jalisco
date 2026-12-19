# Política de proveniência temporal e espacial

O manifesto de rodada registra o hash real dos CSVs de entrada e metadados legados
(se disponíveis), o horário UTC de conferência, o commit e os arquivos executados.
Não equivale a uma certificação de aquisição remota. Data desconhecida = null;
o horário de leitura do arquivo local nunca substitui a data de aquisição externa.

| Fonte | Cobertura/versão conhecida | Restrição de interpretação |
|---|---|---|
| Dados limnológicos Zenodo (v1.1.0) | observações 2009–2024 | manter checagem de hash bruto e DOI; desfecho cf > 10.000, não critério universal de potabilidade |
| NASA POWER | 2008–2024; série diária conforme parâmetros | covariáveis anteriores à coleta; auditar cobertura |
| ERA5/ERA5-Land via Open-Meteo | séries diárias/horárias históricas | conservar cache e registrar versão/fonte do produto |
| MODIS | séries históricas | confirmar bandas QA e cobertura; a tabela armazenada de referência não comprova QA novo |
| WorldCover | 2021 | snapshot posterior a parte das coletas |
| CONAPO/INEGI | Censo 2020 | IMN localidade-área, nunca misturar com AGEB |
| VIIRS | 2023 | snapshot contemporâneo, não tratar como conhecido em anos anteriores |
| PTAR/REPDA, OSM, infraestrutura | inventários históricos variados, parte de 2026 | não demonstram exposição histórica nem ausência de serviços |
| SRTM/SoilGrids | produto e escala registrados nos scripts | verificar versão e cobertura; distância euclidiana não é acessibilidade por rede |

Para aceitar uma nova aquisição: conservar bytes/cache bruto quando permitido;
preencher datas de acesso reais, versão temporal e URL/identificador estável,
hash de cada arquivo e parâmetros (CRS, resolução, buffer, janelas, QA). Uma
rodada de aquisição registra intervalo de execução e metadados; completar
informações de fonte que os extratores legados não reportam. Não rodar
`--refresh-sources` sobre o único snapshot preservado. Conservar snapshot
anterior em armazenamento versionado, não no ZIP de código. Não certificar um
experimento retrospectivo como previsão prospectiva com covariáveis futuras.
