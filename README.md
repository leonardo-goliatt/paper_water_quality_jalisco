# Sensores virtuais para contaminação microbiológica da água
## Transferibilidade espacial, incerteza e priorização laboratorial — Jalisco, México

Repositório de pesquisa retrospectiva, concebido para fundamentar o primeiro artigo do projeto de qualidade da água com a UFCAT. Implementa e compara sensores virtuais baseados em variáveis potencialmente mensuráveis em campo.

**Não é um sistema de potabilidade, alerta em tempo real ou autorização para substituir testes laboratoriais.** Os arquivos originais não comprovam medições feitas com sensores de baixo custo; o custo e a validade física dos sensores devem ser investigados na futura etapa brasileira. As hipóteses foram desenvolvidas após o piloto inicial, portanto este estudo é exploratório.

## 1. Instalação e execução

Python 3.12 (ambiente utilizado nos experimentos: Python 3.12.16). No Linux/macOS:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows (PowerShell):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Copie os arquivos fornecidos para `data/raw/` mantendo seus nomes e abra o terminal no diretório que contém `run_experiments.py`:

```text
data/raw/
├── santi_amb_tidy.csv
├── lerma_amb_tidy.csv
├── verde_amb_tidy.csv
├── zapo_amb_tidy.csv
└── caji_amb_tidy.csv       (opcional; não fornecido inicialmente)
```

O arquivo `caji_fito_tidy.csv` contém fitoplâncton, não os pares sensor/coliformes necessários ao artigo, e **não** é utilizado. Os cinco CSV ambientais originais não são redistribuídos neste repositório; use as cópias que recebeu, verifique a proveniência e a licença da versão exata. O pipeline gera os hashes SHA-256 de todos os arquivos efetivamente usados.

### Testes e execução reduzida (diagnóstico)

```bash
python -m unittest discover -s tests -v
python run_experiments.py --data-dir data/raw --out-dir results_smoke --config configs/smoke.json
python validate_results.py --results results_smoke
```

A configuração reduzida **não é** a configuração para os números do artigo.

### Experimentos completos

```bash
python run_experiments.py --data-dir data/raw --out-dir results --config configs/article.json
python validate_results.py --results results
```

Caso necessário, use `--data-dir /caminho/para/os/arquivos`. Cada execução exige uma pasta de saída nova/vazia de propósito, evitando misturar resultados de configurações diferentes. Para reconstruir as figuras a partir das saídas numéricas:

```bash
python run_experiments.py --out-dir results --report-only
```

A versão completa roda automaticamente as seis validações, os dois limiares, as ablações de sensores, o GMM descritivo, a adaptação local, a simulação de orçamento e as figuras. O tempo depende de CPU/BLAS; o arquivo `run_metadata.json` informa o tempo de uma execução e as versões utilizadas. O número de árvores/iterações e candidatos internos é explicitado em `configs/article.json`. Resultados em ambientes com versões diferentes podem variar ligeiramente.

## 2. O que é avaliado?

| Experimento | Desfecho | Comparação |
|---|---|---|
| Classificação probabilística | CF > 10.000 e secundariamente CF > 1.000 | Prevalência, regressão logística, RF, HGB, GMR e GMM-MoE |
| Regressão | log10(CF) | Mediana, Ridge, RF, HGB, GMR, mistura de especialistas |
| Transferência | Estação, mês, corpo hídrico, tempo, corpo+tempo | Sem contato com a partição de teste |
| Calibração e incerteza | AUC/AP, Brier, ECE, sensibilidade/especificidade, cobertura, densidade e entropia | Probabilidades brutas vs calibração sigmoide; erro por fração retida |
| Sensores | Cinco variáveis primárias, incluindo turbidez | 3 vs 4 entradas, 4 vs 5 nos mesmos casos |
| Regimes | GMM em X, BIC e estabilidade | Perfil físico-químico e distribuição de CF por grupo (descritivo) |
| Adaptação | k = 0, 5, 10, 20, 30, 50, 100 análises anteriores à data de corte | Modelo fonte, modelo local, treinamento ponderado e intercepto local |
| Orçamento | 10%, 25%, 50%, 75%, 100% das amostras | Aleatória, risco, incerteza, híbrida e limite oracular; também após adaptação |

O limiar de 10.000 é uma categoria de contaminação superficial da CONAGUA, **condicionado à confirmação da unidade NMP/100 mL**. Não é critério universal de segurança para consumo.

A avaliação principal é a validação **body_time**, na qual o corpo hídrico-alvo não aparece no treinamento e o teste é posterior ao corte de 2022. A divisão aleatória é apenas uma referência. Os modelos são ajustados em um subconjunto de treino, com seleção interna de hiperparâmetros para os modelos convencionais; a calibração usa outro subconjunto de treino. Nunca há seleção de limiar ou ajuste no teste. A adaptação tem um protocolo separado com hiperparâmetros fixos e teste posterior comum.

## 3. Estrutura

```text
run_experiments.py              execução integral
validate_results.py             verificações pós-execução
waterml/
  data.py                       auditoria, elegibilidade, transformação
  splits.py                     validações externas e internas
  models.py                     modelos, GMR, GMM, calibração, intervalos
  experiments.py                validações, ablação, regimes
  metrics.py                    métricas, bootstrap de estações, risco seletivo
  adaptation.py                 transferência e poucos rótulos locais
  budget.py                     simulação estratificada por corpo/mês
  reporting.py                  tabelas, gráficos e síntese automática
configs/article.json            configuração integral
configs/smoke.json              configuração rápida
tests/test_pipeline.py          testes com dados sintéticos
docs/PROTOCOL.md                protocolo metodológico detalhado
docs/MANUSCRIPT_OUTLINE.md       roteiro do manuscrito e figuras
docs/DATA_DICTIONARY.md          dicionário e cuidados de procedência
data/sites_metadata.example.csv modelo de metadados geográficos
plot_sites.py                   mapa de pontos opcional após obter coordenadas
```

As ideias de regimes ambientais, GMR, mistura de especialistas e domínio de aplicabilidade aproveitam os conceitos dos scripts originais fornecidos (`gmm_chla.py`, `gmm_regimes.py` e `read_data.py`), com nova implementação para Jalisco.

## 4. Saídas

- **RESULTADOS.md**: resumo automático em português, resultados reais e limitações;
- **tables/**: tabelas numeradas para manuscrito, incluindo resultados calibrados vs brutos, adaptação, orçamento e ablações;
- **figures/**: cada figura em PNG e PDF vetorial;
- **classification_metrics.csv**, **regression_metrics.csv**, **calibration_parameters.csv**, **uncertainty_metrics.csv**, **selective_risk.csv**, **station_bootstrap.csv**: avaliação quantitativa;
- **predictions.csv.gz**: predições por observação, configuração, modelo e partição, com alvo conhecido, probabilidade bruta/calibrada, log10(CF) e intervalos;
- **split_membership.csv.gz**, **split_summary.csv**, **hyperparameter_inner_cv.csv**, **gmm_bic.csv**: rastreabilidade de partições e ajuste;
- **adaptation_metrics.csv**, **adaptation_predictions.csv.gz**, **adaptation_sample_membership.csv**: adaptação supervisionada;
- **budget_metrics.csv**, **adapted_budget_metrics.csv**: resultado da seleção simulada;
- **regime_profiles.csv**, **regime_stability.csv**, **regime_assignments.csv**, **regime_bic_descriptive.csv**, **regime_by_body.csv**: agrupamento exploratório;
- **input_manifest.csv**, **variable_audit.csv**, **flagged_values.csv**, **eligibility.csv**, **sample_flow.csv**, **config_used.json**, **run_metadata.json**: auditoria e reprodutibilidade;
- **validation_checks.json**: verificações independentes do resultado.

Não compartilhe a tabela de predições por observação publicamente até confirmar a licença e a procedência dos arquivos originais; ela inclui o resultado observado de CF e identificadores ambientais.

## 5. GitHub

1. Crie um repositório novo (pode começar privado).
2. Extraia esta pasta fora do ZIP; confira que os CSV estão excluídos pelo `.gitignore`.
3. No diretório raiz:

```bash
git init
git add .
git status
git commit -m "Initial reproducible water-quality experiments"
git branch -M main
git remote add origin <URL_DO_SEU_REPOSITORIO>
git push -u origin main
```

Não foi aplicada uma licença ao código em seu nome: alinhe primeiro a titularidade e a licença de software com os coautores/instituições. A licença dos dados é distinta da licença do código. O workflow de GitHub Actions roda testes unitários sintéticos, sem baixar dados.

## 6. Fontes metodológicas e de dados

- Camarena-Orozco et al. (2024), *Exploring Jalisco's water quality: A comprehensive web tool for limnological and phytoplankton data*, Geoscience Data Journal. DOI [10.1002/gdj3.277](https://doi.org/10.1002/gdj3.277); coleção [10.5281/zenodo.7901678](https://doi.org/10.5281/zenodo.7901678). A versão de 2023 [10.5281/zenodo.7901679](https://doi.org/10.5281/zenodo.7901679) informa CC BY 4.0; a versão dos arquivos até 2024 precisa ser confirmada.
- [CEA Jalisco — dados abertos](https://www.ceajalisco.gob.mx/contenido/datos_abiertos/).
- [CONAGUA — Generalidades de los indicadores de calidad del agua (2025)](https://www.gob.mx/cms/uploads/attachment/file/1015915/Generalidades_Indicadores_de_calidad_del_agua_15082025.pdf).
- Roberts et al. (2017), *Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure*. DOI [10.1111/ecog.02881](https://doi.org/10.1111/ecog.02881).
- Ali et al., *Near real-time and next-day prediction for Escherichia coli (E. coli) concentrations in highly urbanized watersheds*, Water Research. DOI [10.1016/j.watres.2025.125030](https://doi.org/10.1016/j.watres.2025.125030). Estudo diferente em desfecho, cenário e dados; não é evidência de originalidade da presente proposta.

## 7. O que precisa ser resolvido antes da submissão

Confirmar a versão exata e o dicionário analítico, possível censura/limites laboratoriais, amostragens faltantes, unidades e métodos; recuperar coordenadas e turbidez para Río Verde ou manter esse corpo fora da análise primária de cinco variáveis. O estudo não demonstra causalidade, exposição humana, origem dos microrganismos, potabilidade, economia monetária ou modelos em tempo real. Reservar dados externos/futuros para validação confirmatória, especialmente no Brasil, e avaliar erro dos sensores reais.
