# Roteiro para escrita do primeiro artigo

## Título provisório
**Probabilistic Virtual Sensors for Microbial Water Contamination Detection: Spatial Transferability, Predictive Uncertainty, and Laboratory Monitoring Optimization**

Alternativa mais centrada no achado principal:
**How transferable are physicochemical virtual sensors for fecal contamination monitoring? A retrospective multi-waterbody assessment in Jalisco, Mexico**

## Abstract
1. Problema: monitoramento laboratorial de CF e potenciais limitações de cobertura.
2. Lacuna: desempenho em novos corpos e futuro, calibração/decisão, não apenas precisão aleatória.
3. Método: informar n efetivo, cinco variáveis, incluindo turbidez, classificadores convencionais e GMM/GMR, seis validações, adaptação local, simulação estratificada de orçamento.
4. Resultados: extrair números de RESULTADOS.md, tabelas 02, 05, 06, 07, 12 e 13; reportar desempenho do cenário mais exigente e comparação com ambiente conhecido. Não confundir AUC com acurácia ou sensibilidade.
5. Conclusão: limites da transferência, possibilidade e limitações de adaptação e priorização. Sem prometer substituição de exames.

## 1. Introduction
- Importância da contaminação microbiológica superficial.
- Limitações de cobertura e interesse de medições de campo.
- Literatura de virtual sensors, modelos de contaminação fecal, generalização espacial.
- Oportunidade metodológica: testar mudança de ambiente/período e valor das análises locais sob orçamento fixo.
- Objetivo e hipóteses exploratórias.

## 2. Materials and Methods
2.1. Study region and data provenance — artigo do dataset, licença e versão exata, mapa de estações após recuperar coordenadas.
2.2. Data quality and eligibility — Tabela 01 e auditorias, unidades e censura.
2.3. Target definition and predictors — limiares CONAGUA condicionados às unidades; logs; fato de que são potenciais sensores, não hardware comprovado.
2.4. Models and internal training — baseline, logística/Ridge, RF, HGB, GMR e MoE; reproduzir especificações em PROTOCOL.md e config_used.json.
2.5. Spatial and temporal validation — partir de split_summary e split_membership; fit/cal/test.
2.6. Predictive uncertainty — probabilidade, calibração, densidade e entropia; cobertura dos intervalos.
2.7. Local adaptation — k, testes fixos, métodos e peso de 25%.
2.8. Monitoring simulation — orçamento, estratos, políticas e referência oracular.
2.9. Statistical analysis — métricas, macro-fold, bootstrap condicional, limites inferenciais.
2.10. Reproducibility — código, ambiente, hashes, licença, sem acesso de teste durante ajuste.

## 3. Results
| Subseção | Tabela | Figura |
|---|---|---|
| 3.1. Data and contamination patterns | 01, auditoria | fig01, fig02 |
| 3.2. Spatial/temporal transferability | 02, 03, 05, station_bootstrap.csv | fig03, fig09 |
| 3.3. Calibration and uncertainty | 04, 08, 12 | fig04, fig08 |
| 3.4. Environmental regimes | 10 e regime_stability.csv | fig05 |
| 3.5. Local adaptation | 06 e adaptation_metrics.csv | fig06 |
| 3.6. Monitoring efficiency | 07, 13, budget_metrics.csv | fig07, fig10 |
| 3.7. Sensitivity analyses | 09, 11 | suplemento/tabulação |

O mapa de localização exige o arquivo de coordenadas original (não fornecido). O código opcional plot_sites.py desenha pontos dos metadados que forem fornecidos, sem inventar coordenadas.

## 4. Discussion
- Comparar com estudos de contaminação fecal e sensores virtuais (distinguir equivalência de CF vs E. coli).
- Discutir mudança de prevalência e relações ambientais; evitar atribuir mecanismos causais somente pela importância preditiva.
- Quantificar se calibração/AD realmente ajuda; reportar falhas e resultados nulos.
- Examinar adaptação sem selecionar apenas k que funcionou. Curvas pequenas podem refletir classe única, seleção temporal e variabilidade de amostras.
- Explicar que orçamento limitado por campanha pode impor teto de recall, mesmo para oráculo.
- Esclarecer aplicabilidade a laboratório e futuro projeto UFCAT, sob validação prospectiva.
- Limitações: quatro corpos com turbidez na análise primária, relacionados entre si, monitoramento não contínuo, unidade/LOD/metadata, autocorrelação, ausência de exposição e vulnerabilidade, hipóteses pós-piloto.

## 5. Conclusions
Escrever apenas o que os números sustentam. O artigo não certifica potabilidade nem estima risco individual de doença. Estabelecer como a futura coleta externa poderá validar o sensor virtual com instrumentos de baixo custo, análises de referência e informações climáticas.

## Suplemento recomendado
- Configuração utilizada, fingerprint dos arquivos, tabelas completas e código;
- Tabelas de BIC, hiperparâmetros internos, calibração e pertença aos splits;
- Métricas brutas/calibradas e desempenho por corpo, limiar e k;
- Protocolo de análise de metadados/LOD e análise de sensibilidade adicional;
- Política de disponibilização de dados conforme licença da versão e revisão institucional.

## Critérios antes da submissão
- [ ] Confirmar a versão/data citation e unidade original dos alvos e entradas.
- [ ] Investigar valores suspeitos e limites de quantificação com especialista em limnologia/microbiologia.
- [ ] Recuperar metadados geográficos e verificar corpos/estações.
- [ ] Revisão bibliográfica específica de transferência, calibração e amostragem adaptativa; não presumir ineditismo.
- [ ] Definir plano de inferência e validação externa confirmatória.
- [ ] Discutir contribuição/autoria/licenças com os colegas.
