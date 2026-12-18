# Artigo Jalisco coliformes: desenho revisado

Data: 18/12/2026

## Veredito

A delimitação do primeiro artigo está correta: dados mexicanos, perigo microbiológico, transferibilidade, incerteza, adaptação local e priorização laboratorial.
O desenho precisa de cinco corpos, turbidez como ablação central, baselines históricos e orçamento de adaptação em campanhas.

## Correções obrigatórias

1. Incluir Cajititlán ambiental: 713 registros e 12 estações. Total ambiental: 3.981 registros e 50 estações.
2. Probe4 é a configuração comum. Probe5 acrescenta turbidez em quatro corpos e trata Río Verde como sensor ausente.
3. Validação aleatória entra como teto otimista. Campanha nova, estação nova, ano futuro e corpo novo carregam a inferência.
4. Baselines obrigatórios: prevalência do corpo, prevalência histórica da estação, oxigênio dissolvido baixo, regressão logística simples e seleção estratificada.
5. Adaptação local usa campanhas inteiras. Amostras soltas da mesma data vazam estado hidrológico e inflacionam a curva.
6. Incerteza precisa melhorar captura, falso negativo ou calibração contra baseline. Densidade GMM sozinha entrega diagnóstico fraco.
7. Licença e versão precisam fechar na fonte exata dos arquivos até 2024 antes da submissão.

## Piloto de adaptação rodado em 18/12/2026

Cinco corpos, deixar um corpo fora, alvo coliformes fecais acima de 10.000, campanhas locais sorteadas para calibração, avaliação nas campanhas restantes, 20 repetições.
Verde em probe5 usa turbidez imputada pela mediana do treino, representando sensor ausente.

| Configuração | AUC mediana corpo fora | AP mediana | Brier zero-shot | Captura com 30% do orçamento |
|---|---:|---:|---:|---:|
| Random Forest probe4 | 0,632 | 0,461 | 0,200 | 42,0% |
| Random Forest probe5 | 0,679 | 0,529 | 0,209 | 44,3% |
| Regressão logística probe5 | 0,708 | 0,431 | 0,177 | 43,2% |

Turbidez compra transferência. Regressão logística ordena melhor em corpo novo. Random Forest entrega AP maior.

Calibração local com 5 campanhas, mediana de 22,5 amostras:

| Estratégia | AUC | Brier | Captura com 30% |
|---|---:|---:|---:|
| Random Forest probe5 zero-shot | 0,682 | 0,207 | 44,4% |
| Recalibração de intercepto | 0,682 | 0,192 | 44,4% |
| Platt | 0,647 | 0,184 | 38,3% |
| Prevalência local constante | 0,500 | 0,185 | 30,0% |

Leitura: poucas campanhas locais compram calibração de probabilidade. Ordenação segue vindo da sonda e do modelo doador.
Platt com poucas campanhas pode deformar a ordenação e reduzir captura.

Por corpo, Random Forest probe5 zero-shot: Verde AUC 0,741, Zula-Lerma 0,711, Cajititlán 0,679, Santiago 0,622 e Zapotlán 0,574.
A média esconde dois regimes difíceis, Santiago e Zapotlán.

## Hipóteses revisadas

H1: sonda supera prevalência histórica da estação, prevalência do corpo e regra de oxigênio em campanha nova e ano futuro.
H2: corpo novo reduz AUC e calibração, com heterogeneidade entre lagos e rios.
H3: turbidez melhora transferência para corpo novo contra probe4.
H4: calibração local curta melhora Brier e decisão por limiar, com ganho pequeno ou nulo em AUC.
H5: priorização por risco captura mais eventos que seleção aleatória e estratificada no mesmo orçamento, e o ganho precisa sobreviver aos baselines históricos.
H6: incerteza só entra na política final se melhorar captura ou reduzir falso negativo contra risco puro.

## Experimento 21 proposto

1. Cinco corpos, QC físico declarado, log de condutividade e turbidez.
2. Alvo principal: probabilidade de coliformes fecais acima de 10.000. Sensibilidade: acima de 1.000 e regressão em log.
3. Conjuntos: probe4, probe5, probe5 com mês, probe5 com chuva defasada em ablação separada.
4. Modelos: baselines históricos, regra de oxigênio, regressão logística, Random Forest, HistGradientBoosting, GMR e GMM com especialistas.
5. Validações: campanha nova, estação nova, ano futuro, corpo novo e corpo novo com anos futuros.
6. Adaptação: 0, 1, 2, 3, 5, 8, 12 e 20 campanhas locais. Estratégias: zero-shot, prevalência local, intercepto, Platt regularizado, refit ponderado, modelo local e mistura.
7. Priorização: orçamentos de 10%, 20%, 30% e 50%. Estratégias: aleatória, estratificada, risco, incerteza, híbrida e histórico da estação.
8. Métricas por corpo e macro: AUC, AP, Brier, calibração, captura, falso negativo, precisão e eventos por análise.
9. Figuras centrais: queda por validação, curva de adaptação em campanhas e curva de captura por orçamento.

## Título de trabalho

Probabilistic virtual sensors for fecal contamination detection: spatial transfer, local calibration, and laboratory prioritization across five Mexican water bodies

## Periódicos

Environmental Modelling & Software e Ecological Informatics encaixam no método.
Journal of Environmental Management pede decisão e custo mais fechados.
Water Research pede revisão de novidade e ganho claro contra baselines fortes.
