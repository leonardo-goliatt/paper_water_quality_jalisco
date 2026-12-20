# Jalisco — pipeline socioambiental

Refatoração da pasta `socioambiental` sobre o commit
`4b7b2f0a329fa88d318460b21390fe8d9e90e439` (19/12/2026), incorporando chuva contra sazonalidade, turbidez nas mesmas linhas e correlações de acessibilidade como etapas declaradas do perfil full.
Os demais diretórios do repositório não são alterados. A proposta preserva os
experimentos e separa a aquisição, integração, modelagem, validação, equidade
e mapeamento. Não faz downloads automaticamente em uma rodada analítica.

## Instalação e primeira execução

A partir da raiz **do repositório**:

```bash
python --version                 # versão da referência: 3.12.16
python -m venv .venv
source .venv/bin/activate
python -m pip install -r socioambiental/requirements.txt
python socioambiental/tests/verify_environment.py
python socioambiental/run_all.py --list
python socioambiental/run_all.py --profile core --dry-run
python socioambiental/run_all.py --profile core --run-id paper-core
```

Use o ambiente numérico congelado; `requirements-acquisition.txt` inclui
dependências geoespaciais opcionais com pins **propostos e ainda não validados**
em uma instalação limpa. A resolução pública dos pins numéricos também deve
ser confirmada pelo teste em máquina limpa. Se um pin não resolver, não altere
silenciosamente: registre sua substituição e compare os testes dourados.

### Outros perfis

```bash
# Análises ampliadas, reexecutadas e registradas em nova rodada
python socioambiental/run_all.py --profile full --run-id paper-full
# Somente teste de fluxo: menos réplicas de bootstrap/permutação, não publicável
python socioambiental/run_all.py --profile full --quick --run-id smoke-full
# Uma etapa mais todas as dependências (nova rodada)
python socioambiental/run_all.py --only rain --run-id rain
# Mapas exploratórios (cache de basemap necessário para professional_map/heatmap)
python socioambiental/run_all.py --profile maps --run-id maps
# Se necessário, permita download de basemap explicitamente
python socioambiental/run_all.py --profile maps --allow-network --run-id maps-net
# Aquisição externa: faça numa cópia/snapshot, nunca sobre a única versão preservada
python socioambiental/run_all.py --profile acquire --allow-network --run-id sources
# Forçar atualização externa: somente se uma nova versão for realmente desejada
python socioambiental/run_all.py --profile acquire --allow-network --refresh-sources --snapshot-backed-up --run-id sources-new
```

Não existe reaproveitamento por presença de arquivo de saída. Um `run-id` já
existente é recusado e os erros interrompem a execução com o caminho do log.
`--only` resolve dependências automaticamente; não mistura previsões de rodadas.
Ao cancelar/falhar, preserve o manifesto para diagnóstico e use outro ID.
O perfil `core` não necessita cache remoto nem pacotes geoespaciais.
`full` não inclui mapas nem downloads; diferentes janelas API exigem cache NASA.
As análises históricas acopladas aos extratores de fontes ainda ficam nos
diretórios de camada e não são saídas oficiais da rodada. Em caso de atualização
das fontes, reconstrua as camadas relacionadas juntas e audite QA/cobertura.

### Sensibilidade de boosting: HGB, XGBoost e LightGBM

O modelo principal do paper segue sendo o HistGradientBoosting. A etapa
`boosting_sensitivity` compara HGB, XGBoost e LightGBM nos mesmos folds,
features, pré-processamento e capacidade aproximada, nas configurações
probe, probe+dynamic e probe+full_reduced e nos dois cenários de
transferência. Ela fica fora do perfil full porque pede dependências
opcionais:

```bash
python -m pip install -r socioambiental/requirements-sensitivity.txt
python socioambiental/run_all.py --only boosting_sensitivity --run-id boosting
```

Saídas em `boosting_sensitivity/` dentro da rodada: métricas por fold,
médias macro, deltas pareados por fold contra o HGB e metadados com
versões e parâmetros. Material de suplemento, sem trocar o modelo principal.

## Organização

| Caminho | Papel |
|---|---|
| `scripts/01_hydroclimate/` | NASA POWER e ERA5-Land |
| `scripts/02_landscape/` | MODIS e WorldCover |
| `scripts/03_pressure/` | atividades antrópicas, solo e VIIRS |
| `scripts/04_social/` | CONAPO/INEGI |
| `scripts/05_accessibility/` | infraestrutura, acesso territorial e relevo |
| `scripts/06_integration/` | base oficial e verificação de aliases |
| `scripts/07_modeling/` | ablação, baselines sazonais e OOF |
| `scripts/08_validation/` | bootstrap, transferência, importância, seleção de sensores, QC, chuva, chuva contra sazonalidade, turbidez nas mesmas linhas e acessibilidade |
| `scripts/09_equity/` | vulnerabilidade, fronteira, placebos |
| `scripts/10_mapping/` | mapas descritivos/extrapolação suplementar |
| `pipeline/` | contrato, caminhos, modelos, DAG e proveniência |
| `tests/` | testes do contrato, referência dourada e verificação ambiental |
| `archive/2026-12-19/` | código obsoleto arquivado com justificativa |
| `runs/<id>/` | resultados isolados de cada rodada (ignorado pelo Git) |

`MIGRATION.tsv` relaciona cada script original à nova localização. A antiga
pasta `final` e o material de `audit` **não são o novo pipeline**. Os diretórios
originais com CSVs, caches e relatórios permanecem em suas localizações por
compatibilidade. Os insumos necessários são explicitamente enumerados em
`pipeline/provenance.py`, incluindo oito tabelas de entrada; a integração gera
o próprio `station_pressure_all` logicamente a partir das duas tabelas de pressão
e solo/luz noturna, sem depender da fusão histórica.

## Contrato da observação oficial

A base canônica de cada rodada é `runs/<id>/final/analytic_table_all_layers.csv`.
Seu sidecar `.contract.json` registra versão, hash SHA-256, esquema completo,
tipos lógicos, número de linhas e elegibilidade. Campos obrigatórios e domínios
são definidos em `pipeline/contract.py` e `pipeline/modeling.py`.
Chave única: **body, station, date**; `row_id` é identificador sequencial estável
na ordem do CSV daquela rodada. A fusão ERA5/MODIS respeita a chave
`station,date` validada como única; as camadas territoriais usam coordenadas
arredondadas a seis casas ou código da estação, com cardinalidade validada.

Desfecho: `cf > 10000`; `cf` ausente implica `y` ausente. pH fora de [0,14],
OD negativo, condutividade não positiva e turbidez negativa são inválidos; seus
valores se tornam ausentes. O V primário utiliza somente IMN localidade-área
(1 − IMN). OOF tem contrato próprio vinculando hash da base e hash das previsões.
Um CSV antigo fora do contrato é recusado; execute a integração em vez de
editar o CSV/sidecar à mão.

Os conceitos de vulnerabilidade e pressão ambiental não são sinônimos.
Todas as variáveis de acesso existentes são preservadas na base. Distâncias
euclidianas e censura/ausência OSM não certificam acesso aos serviços.
População ajustada por marginalização não é contagem de expostos.

## Proveniência, registro de resultados e golden tests

- `manifest.json`: commit real, status Git, hashes do código e insumos, metadados
  externos disponíveis, versões, sementes, comandos, logs, status das etapas
  e hashes das saídas. Metadata histórica sem data de aquisição permanece null;
  ver `SOURCE_POLICY.md`.
- `MANUSCRIPT_REGISTRY.csv`: catálogo estático das figuras e tabelas por estágio,
  entradas e comando. `runs/<id>/artifact_registry.csv` é o catálogo de **artefatos
  efetivamente produzidos** com comando, script, entradas e hash.
- `tests/golden_reference.json`: números congelados calculados na base corrigida
  deste snapshot. A rodada `core` verifica contagens, AUC antecedente bruta
  (API30), AUC e captura macro HGB, e placebo mecânico/fixo. Tolerâncias
  específicas registradas; jamais atualizadas automaticamente. O hash exato
  da tabela de referência também é comparado para sinalizar diferenças de bytes.
- `figure_captions.md`: legendas sem números legados; resolva os valores
  diretamente no registro da rodada aceita.
- O pipeline não declara automaticamente prontidão para publicação: os resultados
  de bootstrap são condicionais às amostras/corpos avaliados, os dados de
  snapshots contemporâneos não comprovam previsão histórica prospectiva e
  os mapas contínuos são exploratórios sem máscara hídrica.

## Aceite em máquina limpa

Em outra máquina com a versão Python declarada e os insumos congelados:

```bash
bash socioambiental/ci/verify_clean.sh clean-validation
```

Aceite mínimo: instalação sem conflito, `verify_environment.py` aprovado,
`manifest.json` completo, seis testes de contrato e golden PASS, ausência de
artefatos órfãos. Para o artigo, execute também o perfil full sem --quick,
confira QA temporal, fontes, metadados e intervalos; os mapas exigem validação
separada. A reexecução em máquina nova é **critério pendente**, não uma
certificação já realizada nesta entrega.

## Limitações e mudanças científicas intencionais

- Desfecho legado ausente corrigido, QC único, chaves e hash centralizados.
- AUC/captura comparadas sem tratamento indevido de ausência como negativo;
  captura principal usa desempate aleatório esperado, não ordem da linha.
- Contraste quatro corpos Probe4/Core5 em importância por bloco usa os mesmos
  3.169 registros; as curvas globais por sondas continuam com universos distintos.
- Dependência por permutação é a média dos drops por repetição, não AUC de
  probabilidades médias; bootstrap estratificado por corpo.
- Placebo avaliado tanto em grupos redefinidos quanto no grupo vulnerável real
  fixo. Tercis definidos em coordenadas de corpo; orçamento retrospectivo
  arredondado por corpo e não por campanha. Não é política prospectiva.
- Experimentos de auditoria anteriores foram incluídos como etapas de validação,
  mas conservam hipóteses/algoritmos específicos. Os scripts de aquisição e
  mapeamento profissional não foram reexecutados remotamente. Não há garantia
  de cobertura, disponibilidade de APIs, QA MODIS ou harmonia temporal até
  validação externa. Reorganização não elimina essas limitações metodológicas.

## Testes nos dois lugares

Os testes moram em dois lugares, cada um com seu objeto. Em
`socioambiental/tests/` ficam o contrato do pipeline, a referência dourada e a
verificação de ambiente, executados como etapas do perfil core e por
`python socioambiental/tests/verify_environment.py`. Na raiz do repositório,
`tests/` guarda o pacote `waterml` e as regressões científicas dos scripts de
auditoria, executados da raiz com `python -m unittest discover -s tests`.
O README da raiz aponta para os dois conjuntos.

## Aquisição protegida

Camada obrigatória que falha em pressão, solo, luzes noturnas ou social faz a
etapa falhar com código diferente de zero. Saída parcial nunca é registrada
como snapshot completo. `--refresh-sources` exige `--snapshot-backed-up`,
confirmando que o snapshot atual foi copiado antes da sobrescrita no lugar.
O binário de sistema `pdftotext` (poppler-utils) é exigido pela camada de
pressão e está declarado em `requirements-acquisition.txt`. O perfil maps usa
`requests`, incluído em `requirements.txt`.
