# Jalisco: mapa do índice de vulnerabilidade socioambiental hídrica

Data: 18/12/2026. Sem push.

## Pergunta

Onde priorizar monitoramento laboratorial para detectar contaminação fecal sem deixar comunidades vulneráveis invisíveis?

## Fórmula

Índice de prioridade de justiça = 100 × (0,35 risco + 0,25 população exposta + 0,25 vulnerabilidade + 0,15 déficit de cobertura).

Cada componente é percentil entre as 50 coordenadas únicas, de 0 a 1. Valor maior indica maior prioridade.

- Risco: prevalência observada de coliformes fecais acima de 10.000 NMP/100 ml por coordenada, encolhida para a prevalência do corpo com força prévia de 20 coletas. Predições finais ainda não estavam disponíveis, então o risco é observado e declarado.
- População exposta: população estimada em buffer de 5 km por interpolação areal de áreas de localidade CONAPO com população INEGI ITER, em log antes do percentil.
- Vulnerabilidade: média dos percentis de marginación CONAPO invertida, percentual de domicílios sem água encanada e percentual sem drenagem no buffer de 5 km.
- Déficit de cobertura: média dos percentis de baixa frequência de coleta, coleta antiga e poucas campanhas. Duas coordenadas do inventário sem coletas na tabela analítica recebem risco pela prevalência do corpo e déficit máximo.

## Leitura

Santiago domina o topo porque combina prevalência alta e população grande no entorno. Cajititlán entra no topo por vulnerabilidade e déficit de cobertura, mesmo com risco menor. Zapotlán sobe quando o peso de monitoramento aumenta. O índice separa prioridade de monitoramento de probabilidade de contaminação: comunidade vulnerável com cobertura fraca pode merecer coleta antes de estação já bem medida.

## Sensibilidade de pesos

- Pesos iguais: Spearman 0,89 contra base, 8 das 10 primeiras estações preservadas.
- Risco pesado: Spearman 0,94, 9 de 10 preservadas.
- Equidade pesada: Spearman 0,84, 3 de 10 preservadas. O topo muda de verdade quando vulnerabilidade manda.
- População pesada: Spearman 0,75, 9 de 10 preservadas.
- Monitoramento pesado: Spearman 0,77, 5 de 10 preservadas.

## Limites

- Buffer circular de 5 km cruza margem oposta e área sem relação hidrológica. Área de contribuição a montante é a próxima versão.
- População no buffer é exposição territorial proxy. Uso real da água segue sem levantamento por estação.
- Dados sociais são de 2020 e coletas vão de 2009 a 2024. Leitura defensável é contexto estrutural.
- Risco observado mistura período, frequência e protocolo de coleta. Predição do modelo final deve substituir prevalência observada quando estiver pronta.
- Percentil apaga distância absoluta entre estações. CSV guarda componentes brutos e normalizados para auditoria.
- Índice é ferramenta de priorização. Ele não mede dano individual, causalidade ou responsabilidade por contaminação.

## Arquivos

- `justice_index_components_map.png` e `.pdf`: mapas separados de risco, população, vulnerabilidade, déficit e índice final, mesma escala geográfica.
- `justice_index_map.png` e `.pdf`: mapa geral e por corpo.
- `justice_index_top15_components.png` e `.pdf`: contribuições empilhadas das 15 primeiras estações.
- `justice_index_stations.csv`: componentes brutos, normalizados, índice, ranking e cenários de pesos.
- `justice_index_by_body.csv`: resumo por corpo.
- `weight_sensitivity.csv`: sensibilidade de pesos.
- `05_justice_index_map.py`: script reprodutível.
