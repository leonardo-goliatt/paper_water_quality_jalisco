# Protocolo metodológico – versão exploratória

## Questão
Quanto a informação físico-química de cinco medições contemporâneas, temperatura, pH, oxigênio dissolvido, condutividade elétrica e turbidez permite identificar amostras de elevada contaminação fecal, transferir modelos para novos ambientes, adaptar o modelo com poucos rótulos e priorizar análises sob um orçamento de amostragem limitado?

## Escopo e estimandos

Unidade de análise: registro estação–data. Desfecho primário: I(CF > 10.000), condicionado à validação das unidades NMP/100 mL e do limiar ambiental. Desfechos secundários: I(CF > 1.000) e log10(CF). A classe negativa não equivale a água segura. As entradas são simultâneas, não predição do futuro com antecedência.

Protocolo principal: **body_time**, treinamento em outros corpos até 31/12/2021, teste em corpo inteiramente excluído a partir de 01/01/2022. Comparações principais de desempenho discriminativo (AUC-ROC/AP), calibração (Brier) e eficiência (recall a orçamento nominal de 50%, RF de referência, versus seleção aleatória com mesma cota). Reportar resultados por corpo e média não ponderada de corpos. Comparações adicionais com outros modelos, esquemas, limiares, orçamento e valores de k são exploratórias. A escolha do alvo e do RF de referência se baseou no piloto anterior; não se trata de pré-registro independente.

## Dados
Quatro CSV ambientais inicialmente, quinto opcional. Verificar os arquivos integrais na origem e recuperar o dicionário de unidades e estações. Conferir unidades, datas, duplicatas, censura e valores suspeitos. O código para se houver duplicata de estação–data em vez de selecionar arbitrariamente. Excluir observações sem uma das cinco entradas primárias, alvo positivo, data ou código de estação. Excluir pH fora de [0,14], condutividade não positiva, OD e turbidez negativos; documentar o valor excluído. Outras anomalias plausíveis ou unidades suspeitas devem ser adjudicadas por especialista, não cortadas a posteriori. Para classificação, exclusão de CF=0 é conservadora e vinculada à avaliação conjunta de log10; avaliar método original/LOD se zeros existirem. No conjunto inicial não foram detectados CF=0.

## Partições
1. Aleatória única: 80/20, seed 42 (referência ilustrativa).
2. Estação: GroupKFold, 5 folds.
3. Mês-calendário (ano–mês): GroupKFold, 5 folds que mantêm campanhas/mês intactos, não é previsão futura nem depende da identificação original de campanhas.
4. Temporal: até 2021 vs 2022+ (corpos conhecidos).
5. Corpo hídrico: leave-one-body-out (todos os períodos de outros corpos podem entrar no treino).
6. Corpo+tempo: leave-one-body-out E treinamento exclusivamente até 2021.

Dentro do treino externo, separar ajuste de calibração. Para temporal/corpo+tempo reservar aproximadamente 20% dos últimos meses distintos do treino; nos demais, GroupShuffleSplit por estação (por mês se a partição externa for campanha). Os conjuntos de ajuste, calibração e teste não se sobrepõem. Para o ajuste de hiperparâmetros dos modelos convencionais, usar 3 folds internos por grupos, ou TimeSeriesSplit por meses para protocolos temporais. Seleção pelo menor Brier interno médio. Sem busca no teste. RF e HGB classificadores usam hiperparâmetro escolhido pelo desfecho de classificação também na regressão auxiliar; Ridge fixo. Escala e transformação em treino apenas; log10 de condutividade e log1p de turbidez; sem clipping de escores fora de domínio.

Os rios de Jalisco podem ser hidrologicamente relacionados. Quatro corpos excluídos não equivalem a quatro bacias independentes, e os folds podem compartilhar treino. Não reportar testes paramétricos ingênuos sobre folds.

## Modelos e calibração
- Referência: prevalência suavizada e mediana log10 no ajuste.
- Logística/Ridge, RF, HistGradientBoosting.
- GMR: GMM conjunto em X escalonado e log10(CF) padronizado; K=1..6, BIC no ajuste, covariância completa regularizada. Para cada componente, condicional gaussiana via complemento de Schur; média/quartis da mistura e P(CF > L). Quantis nativos por bisseção.
- GMM-MoE: GMM em X exclusivamente, K por BIC; especialistas logística e Ridge com responsabilidades como pesos; mistura das saídas.
- Calibração sigmoide sobre logit(p) no conjunto reservado, regressão logística regularizada. Se constante/uma classe, identidade explícita. O coeficiente pode ser negativo; reportar resultados p bruta e calibrada (não escolher pelo teste), parâmetros e dependência da prevalência do conjunto de calibração.
- Limiar de decisão de 0,5 ilustrativo; segundo ponto de operação, maior probabilidade observada em positivos de calibração que atende sensibilidade aparente >=90%. Reportar sensibilidade real no teste; não há garantia de cobertura/sensibilidade em outro corpo.
- Regressão: intervalos simétricos em log10 via quantil finito de resíduo absoluto da calibração (split conformal); resultados nativos GMR também. Garantia teórica depende de intercambiabilidade, que é improvável entre corpos/períodos. Reportar cobertura EMPÍRICA e largura. 10^MAE(log10 CF) = média geométrica do erro multiplicativo absoluto.
- Domínio: GMM em X do ajuste, escore de log-densidade negativo; flag acima do percentil 95 no conjunto de calibração. Não é detector garantido de falhas. Entropia binária, associação de escores com erros, Brier por domínio, curva de retenção versus risco.

## Regimes descritivos
GMM de todos os casos elegíveis (somente exploração, não reutilizado em predições externas). Perfil por grupo, BIC, distribuição de CF/locais, responsabilidades. Bootstrap de estações, reescalonamento e mesmo K, ARI contra clusterização original; o número de componentes não é comprovado como número de regimes reais. Interpretação limnológica deve ser independente dos desfechos.

## Adaptação
Para cada corpo-alvo, treino fonte com outros corpos exclusivamente até 2021. Teste fixo de todas as amostras elegíveis de 2022+. Escolher k registros mais recentes do corpo-alvo até 2021, empates por código de estação. Não usar CF para seleção; não usar qualquer dado de teste. As quantidades k não são números mínimos indicados para o novo rio e podem não incluir ambas as classes. Classificadores logístico e RF com parâmetros fixos (C=1 e leaf=10), sem busca no teste; diferente do protocolo principal, usa toda a fonte pré-corte. Comparar fonte sem adaptação, local apenas, pool ponderado (25% da massa de peso atribuída aos locais), correção penalizada do intercepto de log-odds da fonte. Na situação de uma classe, predição constante suavizada. Correção de intercepto preserva ordenação: não se espera alterar AUC, mas pode alterar Brier/sensibilidade. Todos os k compartilham o teste; reportar também desempenho por corpo. Médias por k que perdem corpos não são diretamente comparáveis; plot usa corpos comuns. Não alegar que k "ótimo" foi descoberto sem teste prospectivo independente.

## Priorização de ensaios (simulação retrospectiva)
Atributo de população: amostras históricas elegíveis e já coletadas. Dado orçamento nominal b, alocar exatamente round(b*N) ensaios em estratos corpo–mês por maior resto proporcional ao número de candidatos, desempate com seed, sem consultar resultados. Um estrato pode ter cota zero. Não é simulação de uma rede em tempo real e utiliza os tamanhos retrospectivos dos lotes. Ordenação:
- aleatória uniforme no estrato (20 repetições);
- maior p prevista (desempates estáveis independentes dos rótulos);
- maior entropia binária;
- híbrida: floor(0,7*cota), mínimo 1, por risco; floor(0,15*cota) por entropia + flag OOD; restante aleatório sem reposição (20 repetições). Cotas pequenas podem não permitir auditoria.
- limite oracular: min(cota, n positivos do estrato), somente limite teórico retrospectivo. Não é modelo disponível.
Reportar recall, precisão, eventos perdidos, fracionamento real, limite oracular e expectativa analítica da seleção aleatória. Averiguar se o limite de recall é baixo quando a prevalência é elevada. Também testar risco vs aleatória após adaptação (probabilidades brutas), para o mesmo teste futuro e estratos. Custos financeiros e tempo de ensaio não modelados. Sem substituir exames compulsórios nem liberar água por resultado virtual.

## Incerteza estatística
Métricas de classificação e regressão por fold, prevalência e n, média simples e SD de AUC quando >1 fold. ROC-AUC indefinida se uma classe; manter NA, não converter a zero. AP dependente de prevalência. Bootstrap de 250 repetições por estações, estratificado por corpo, para métricas pooled do teste temporal e corpo+tempo. Intervalos percentis **condicionais** às estações/corpos observados e às predições fixas; não incluem toda a incerteza de ajuste nem correlação temporal entre estações. No cenário de apenas quatro corpos, não extrapolar intervalos para todos os rios. Simulações aleatórias/híbridas são replicações de política, não replicações independentes de rios. Reportar limites e variação por corpo; futuros conjuntos independentes serão necessários para inferência confirmatória.

## Análise de sensibilidade
Limiar CF>1000 em temporal, corpo, corpo+tempo. A análise primária usa cinco entradas em casos completos. Comparar três entradas (sem OD e sem turbidez) vs quatro (com OD) e quatro vs cinco (com turbidez) nos mesmos casos completos de cinco variáveis. Não imputar turbidez inteira para Verde, que fica fora da análise primária por ausência completa desse sensor. Evitar comparar AUC de base completa com AUC da base reduzida como efeito marginal de sensor.

## Relevância para Saúde Única
Coliformes fecais constituem um indicador microbiológico de perigo ambiental, não uma confirmação de patógenos, atribuição humana/animal ou doença. Exposição e vulnerabilidade humana/animal requerem dados de usos, tratamento, saneamento e população; não fazem parte deste artigo. A futura etapa UFCAT deve comparar instrumentos acessíveis a padrões analíticos e coletar amostras simultâneas, incluindo meteorologia/hidrologia se disponíveis.
