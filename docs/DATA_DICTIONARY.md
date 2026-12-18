# Dicionário mínimo e auditabilidade

**Unidades originais a confirmar:** este arquivo não substitui o dicionário de unidades publicado com a base.

| CSV original | Nome interno | Uso |
|---|---|---|
| Temperatura | temperature | Entrada (temperatura da água; unidade a verificar) |
| pH | ph | Entrada, escala pH |
| Oxígeno disuelto | do | Entrada (concentração OD; unidade a verificar) |
| Conductividad | ec | Entrada, log10; unidade a verificar |
| Turbiedad | turbidity | Entrada primária, log1p; unidade a verificar |
| Coliformes fecales | cf | Alvo, unidade presumida NMP/100 mL; confirmar laboratório e LOD |
| fecha | date | Data de coleta |
| est | site_code | Identificador local da estação |
| arquivo original | body | Identificador do corpo hídrico |
| body:site_code | station | Grupo espacial (chave global) |
| station/data | case_id | Chave de observação (uma por estação/data, protocolo inicial) |
| ano–mês derivado | campaign | Agrupamento de mês-calendário; aproximação de campanha |

Os demais parâmetros laboratoriais não são utilizados como preditores. Não incluir coliformes totais, DBO, DQO ou nutrientes no conjunto básico porque não são equivalentes às medições de sensor propostas. Não são usadas coordenadas como entradas (ausentes). Nenhuma variável socioeconômica está disponível.

`predictions.csv.gz`: 
- feature_set: core5 (primary: temperature, pH, dissolved oxygen, electrical conductivity, turbidity), core4 and core4_no_do (matched ablations).
- class_cut: limiar numérico aplicado a cf; y=1 se cf>class_cut.
- scheme/fold: partição externa específica.
- p_raw/p_cal: probabilidade bruta/sigmoide calibrada (ou identidade).
- p_cut: corte de probabilidade escolhido na calibração (alvo aparente de 90%).
- entropy: entropia binária da probabilidade calibrada (bits).
- ood_nll/ood_cut/ood_flag: densidade negativa no GMM em X e limiar (alto escore = baixa densidade).
- pred_log/true_log: log10(CF), previsão e observação.
- interval_lo/interval_hi: intervalo conformal de resíduo absoluto em log10.
- native_lo/native_hi/pred_sd: distribuição condicional GMR, quando disponível.
- n_train/n_fit/n_cal/n_test: contagens da partição.

`sample_flow.csv`, `variable_audit.csv` e `flagged_values.csv` registram elegibilidade, missing e valores rejeitados. `input_manifest.csv` identifica por SHA-256 cada arquivo bruto.

Antes de publicar, recuperar o arquivo de unidades e de metadados dos pontos do repositório https://doi.org/10.5281/zenodo.7901678. Confirmar a licença da versão EXATA dos CSV até 2024, a escala das medições, possíveis códigos de não-detecção, alterações de métodos no tempo e anomalias. Para mapa opcional, criar `data/sites_metadata.csv` usando `data/sites_metadata.example.csv`; body deve usar santiago, zula_lerma, verde, zapotlan ou cajititlan, site_code deve corresponder à estação real. Não há coordenadas fictícias.
