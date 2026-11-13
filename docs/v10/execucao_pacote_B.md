# V10 — execução do pacote B (fábrica e obra)

Branch `v10-b`. Os itens AUT-032, AUT-033, AUT-034, AUT-035, V10-PROJ-04 e V10-PROJ-05 passaram para o worktree `v10-b2`.

| id | situação | o que mudou | arquivos | testes | commit |
|---|---|---|---|---|---|
| V10-PROD-05 | FEITO | Parada por QUEBRA na Produção (com `equipamento_id`) abre uma solicitação de manutenção ligada, uma vez; centro com equipamento interditado recusa apontamento até a OS ser concluída | `producao/manutencao_v10.py`, `producao/execucao.py`, `producao/models.py` (`prd_paradas.equipamento_id`, `solicitacao_manutencao_id`) | `test_v10_B_parada_manutencao.py` | c01b5f3 |
| F28 | FEITO | Confirmar alocação exige elegibilidade ao requisito de competência aberto do projeto ou justificativa do gestor (só sim/não, sem nível) | `projetos/service.py`, `projetos/router.py`, `projetos/schemas.py` | `test_v10_B_alocacao_competencia.py` | 2f20083 |
| AUT-081 | FEITO | Ao concluir as ações a CAPA grava `data_verificacao_prevista` (14 dias se grave, 1 dia nos demais), avisa verificadores elegíveis e a rotina `cobrar_eficacia_capa` cobra uma vez por dia | `qualidade/eficacia_v10.py`, `qualidade/models.py`, `qualidade/service.py`, `agendador.py` | `test_v10_B_eficacia_capa.py` | 09801e0 |
| AUT-031 / V10-PROJ-01 | FEITO | Formalização liberada abre o contrato de engenharia (cliente, arquiteto, endereço, ambientes copiados de `cml_ambientes`), idempotente; ação manual `POST /api/engenharia/contratos/do-dossie` recusa segundo contrato do mesmo dossiê | `engenharia/formalizacao_v10.py`, `engenharia/reacoes.py`, `engenharia/router.py`, `engenharia/models.py`, `formalizacao/router.py` | `test_v10_B_engenharia_do_dossie.py` | d9c0a84 |
| AUT-015 / F11 / F29 | FEITO | Rotina diária `detectar_reincidencia`: 3 chamados do mesmo produto em 30 dias abrem 1 NC (a 4ª entra na mesma), NC de fornecimento quando há fornecedor, e chamado após CAPA eficaz reabre a CAPA | `qualidade/reincidencia_v10.py`, `agendador.py` | `test_v10_B_reincidencia.py` | 1bb38f4 |
| AUT-030 / V10-SUP-01 | FEITO | Leitura de contador por equipamento; plano com gatilho por uso gera 1 OS; leitura menor recusada; 3 paradas em 30 dias geram OS preditiva (rotina `manutencao_incidentes`) | `manutencao/gatilhos_v10.py`, `manutencao/models.py`, `manutencao/service.py`, `manutencao/router.py` | `test_v10_B_manutencao_uso.py` | 63998aa |
| AUT-029 | PARCIAL | Inspeção reprovada abre 1 NC e suspende a OP; nova inspeção aprovada devolve o estado anterior. Falta regra de amostragem por produto/criticidade e bloqueio de lote (a OP só tem lote na entrada) | `producao/qualidade_v10.py`, `producao/execucao.py` | `test_v10_B_inspecao_nc.py` | ver log |
| V10-PROD-03 | PARCIAL | Refugo acima de 5% abre inspeção pendente e retém a OP; componente fora da ficha já era recusado. Falta série única (apontamento sem campo de série) | `producao/qualidade_v10.py` | `test_v10_B_inspecao_nc.py` | ver log |
| F22 | FEITO | OP com `projeto_id` opcional; ao concluir publica `workorder.completed`; Projetos registra no histórico e avisa o gerente | `producao/qualidade_v10.py`, `projetos/reacoes.py` | `test_v10_B_op_projeto.py` | ver log |
| F08 | FEITO | ECO publicada gera nova versão (rascunho) da ficha com a vigência da ECO e lista as OPs abertas na versão anterior, notificando a Produção; OP existente mantém a ficha | `producao/eco_v10.py`, `expansao/definicoes_gestao.py` | `test_v10_B_eco_ficha.py` | ver log |
| AUT-026 | FEITO | MRP grava ficha usada, marca recomendação acima da capacidade líquida do centro, opção `considerar_formalizacoes`, rotina noturna `mrp_simulacao` sem converter | `producao/mrp_v10.py`, `producao/planejamento.py`, `agendador.py` | `test_v10_B_mrp.py` | dd3cc25 |
| AUT-028 / V10-PROD-02 | FEITO (API + tela) | Terminal do posto `/producao/posto`: fila, QR da OP, iniciar, pausar (abre parada com motivo), retomar, concluir com hora do servidor e chave idempotente. Leitura de QR por câmera não incluída (digitação/leitor USB) | `producao/posto_v10.py`, `producao/router.py`, `frontend/src/pages/producao_posto.tsx` | `test_v10_B_posto.py` | ver log |
| AUT-027 | PARCIAL | Proposta de sequência por centro (prazo, setup agrupado, sem material/impedimento no fim com motivo), aceite grava e publica evento, impedimento do operador. Sem tela própria; sem otimização além da regra EDD+setup | `producao/sequencia_v10.py`, `producao/router.py` | `test_v10_B_posto.py` | ver log |

## Depende de contratação externa
- AUT-030: sensores/IoT de vibração (a entrada hoje é a leitura registrada manualmente ou importada).
- AUT-028: leitor de QR por câmera/coletor no chão de fábrica.

## Arquivos compartilhados tocados
`backend/app/agendador.py` (bloco `claude-2 — V10 pacote B`: rotinas `cobrar_eficacia_capa`, `detectar_reincidencia`, `manutencao_incidentes`, `mrp_simulacao`), `frontend/src/App.tsx` e `frontend/src/navegacao.ts` (rota `/producao/posto`).
