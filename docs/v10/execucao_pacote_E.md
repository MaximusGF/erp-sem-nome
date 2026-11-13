# V10 pacote E — execução

| id | situação | o que mudou | arquivos | testes | commit |
|---|---|---|---|---|---|
| Rotinas no agendador (riscos, reposição, vencimentos de contratos, provisões, conciliação, assinaturas) | FEITO | 6 rotinas registradas, guarda diária | app/agendador.py, app/rotinas_v10_e.py | test_v10_E_rotinas, test_v10_E_documentos | 4ffedfd, 929b20f |
| AUT-053 / AUT-046 / AUT-085 (parte rotina) | FEITO (parcial em 085: sem geração de obrigações a partir de cláusulas) | provisões em lote ABERTO; conciliação só de candidato único | contabil/gestao.py, bancario/conciliacao.py | test_v10_E_rotinas | 4ffedfd |
| V10-FIN-04, AUT-048 | FEITO | disputa suspende régua/encargos; fila por score | tesouraria/disputa.py | test_v10_E_disputa | 009ea94 |
| V10-BI-02 | FEITO (modo compacto <480px em 49569fe) | cache por escopo + snapshot_time + fonte_parcial | bi/cache.py | test_v10_E_bi_cache | fc0ea53 |
| AUT-003 | PARCIAL | GET /api/workflow/caixa com provedores (pendências, formalização, PDI, engenharia); falta crédito/compras | workflow/caixa.py | test_v10_E_caixa_bi | 719b89c |
| AUT-072, V10-BI-03, F18 | FEITO | alerta cria tarefa, encerra ao normalizar, falso positivo, ação corretiva | bi/inteligencia.py, bi/router.py | test_v10_E_caixa_bi | 719b89c |
| AUT-054, 066, 067, 069, 070, V10-DOC-01/02/04 | FEITO (sem OCR) | origem, dossiê, classificação, duplicidade, QR /api/p/{codigo}, ciência, convite e prazos; sem OCR | documentos/v10.py | test_v10_E_documentos | 929b20f |
| F27 | FEITO | int_incidentes, INDETERMINADO, consulta ao destino (simulada) | integracoes/incidentes.py | test_v10_E_incidentes | 929b20f |
| V10-DOC-04 (telas), AUT-054 (tela) | FEITO | componente ProcedimentoVigente em OS de serviço, apontamento, OS de manutenção, equipamento, recebimento; QR do equipamento; comprovantes no lançamento contábil | components/ProcedimentoVigente.tsx, pages/servicos, producao, manutencao, compras_execucao, contabil | tsc | 75b4506 |
| AUT-066 (tela), F27 (tela), QR /p/:codigo | FEITO | classificação de documentos (regras + fila), incidentes de integração, abertura por QR com feedback; GET/PUT de regras | pages/v10_pacote_e.tsx, documentos/v10.py, App.tsx, navegacao.ts | test_v10_E_documentos (regras) | 0fb1aec |
| V10-BI-02 (compacto), V10-BI-03 (tela) | FEITO | painel compacto <480px; falso positivo e revisão de limite nos alertas; notificações devolvem falso_positivo | pages/bi.tsx, styles.css, bi/router.py | tsc | 49569fe |
| docs V10 | FEITO | seções V10 em documentos, bi, contabil-gestao, financeiro-gestao, plataforma, fluxos-integracao | docs/*.md | - | 49569fe, 0fb1aec |
