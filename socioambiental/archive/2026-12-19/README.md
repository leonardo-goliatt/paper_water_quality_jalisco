# Aposentadoria — 2026-12-19

Base de migração: aca1067a4c8c65f0e47b8129e42392e9e14ec675.

- `run_all.py.txt`: orquestrador anterior. Aposentado porque ignorava scripts recentes,
  reutilizava resultados por existência de arquivo e não validava dependências.
- `08_justice_climate_heat_map.py.txt`: mapa alternativo antigo. Aposentado porque
  escrevia o mesmo CSV que o mapa socioambiental mais recente. Não executar.
- Todos os outros scripts originais foram remanejados conforme `../../MIGRATION.tsv`,
  e não descartados. A análise final foi dividida em integração, modelagem e
  fronteira de equidade; configurações comuns estão em `pipeline/modeling.py`.

Resultados e relatórios históricos permanecem **no local original** no Git para
não duplicar dados e caches volumosos. Não são resultados do pipeline reorganizado.
Toda rodada nova usa `runs/<id>/`; nenhum CSV gerado antigo de final/audit/out06/out07
é consumido como resultado de modelagem oficial. As tabelas de camadas congeladas
são insumos, explicitamente listados e hasheados.
