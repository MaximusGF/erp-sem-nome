# Manutenção e facilities (Atlas ERP-0269 a ERP-0278)

Módulo `backend/app/modules/manutencao`, frente do Claude 2. Telas em `frontend/src/pages/manutencao.tsx`, rotas da API
em `/api/manutencao/...`, testes em `backend/tests/test_manutencao.py`. Tabelas com prefixo `man_`.

| Arquivo | Conteúdo |
|---|---|
| `models.py` | parâmetros, trilha, equipamento e peças compatíveis, plano e tarefas, solicitação e evidências, OS (operações e peças previstas), apontamento e consumo, parada e eventos, peças do almoxarifado, contrato (equipamentos, chamados e medições), inspeção e itens |
| `service.py` | regras de cada tela, calendário, geração das preventivas, indicadores e a leitura para o patrimônio |
| `router.py`, `schemas.py` | rotas, entradas e a rotina agendada `gerar_preventivas_manutencao` |

## 1. Ciclo

```
plano preventivo ─(gerar)─┐
solicitação ─(aprovar)─(gerar OS)─┤
                                  ├→ OS ABERTA ─(liberar: reserva peças)→ PLANEJADA ─(iniciar)→ EM_EXECUCAO
                                  │      apontamentos: check-in/out + consumo de peças (baixa e despesa)
                                  └────────────────────────────────────────────(concluir)→ CONCLUIDA
```

- **Equipamento**: `ATIVO`, `EM_MANUTENCAO` (OS em execução), `PARADO` (parada aberta) e `INATIVO`. A situação volta
  sozinha no fim da OS ou da parada.
- **OS**: `ABERTA → PLANEJADA → EM_EXECUCAO → CONCLUIDA`, ou `CANCELADA` (a em execução só sem apontamento registrado).
- **Custo real** da OS = peças consumidas (custo médio do estoque) + horas apontadas × custo da hora técnica (parâmetro)
  + serviço de terceiro.

## 2. Telas

| Tela | Rota | O que faz |
|---|---|---|
| ERP-0269 Equipamentos | `/manutencao/equipamentos` | cadastro ligado (opcional) ao bem patrimonial, com descrição, localização, centro de custo e série propagados do bem; criticidade, garantia (alerta), manual, responsável, peças compatíveis com quantidade ideal e lead time; situação calculada (OS abertas, próxima preventiva, parada); inativação e reativação |
| ERP-0270 Planos preventivos | `/manutencao/planos` | **calendário mensal** (padrão de tela calendário) com preventivas previstas pela periodicidade, OS, paradas, inspeções, fim de garantia e de contrato; plano com tarefas, checklist e materiais; ativar, suspender, reprogramar e encerrar; geração das OS preventivas (botão e rotina diária) |
| ERP-0271 Solicitação | `/manutencao/solicitacoes` | solicitante, local, equipamento, defeito, impacto, prioridade, prazo e evidências; aprovar (abre a parada se o equipamento está parado), rejeitar, cancelar e gerar a OS |
| ERP-0272 Ordem de manutenção | `/manutencao/ordens` | tipo, equipe, prioridade, janela prevista, custo estimado, contrato ou terceiro avulso, operações e peças previstas; liberação com reserva das peças no estoque; cancelamento devolve a reserva |
| ERP-0273 Execução da OS | `/manutencao/execucao` | fila do técnico; iniciar (equipamento e bem em manutenção); apontamento com check-in/out, diagnóstico, serviço, horas, foto e consumos (produto, lote, quantidade, depósito); estorno do apontamento; conclusão com o resultado de cada operação |
| ERP-0274 Paradas | `/manutencao/paradas` | parada não planejada (falha) ou planejada, início/fim, causa, impacto, produção perdida, responsável, OS e eventos com tempo; encerrar e cancelar |
| ERP-0275 Peças e ferramentas | `/manutencao/pecas` | item por local com mínimo; físico, disponível, reservado pelas OS e custo médio vindos do estoque; saídas por OS; reposição pela requisição de compra |
| ERP-0276 Contratos | `/manutencao/contratos` | prestador, escopo, unidades e equipamentos cobertos, periodicidade, modalidade (fixo, por chamado, misto), SLA de resposta e de solução, vigência; chamados com prazo pelo SLA; medição da competência com glosa e título a pagar |
| ERP-0277 Inspeção de facilities | `/manutencao/inspecoes` | unidade, local, equipamento (opcional), checklist com critérios, técnico e data; resultado por item com foto, risco detectado e plano de adequação |
| ERP-0278 Indicadores | `/manutencao/indicadores` | MTBF, MTTR, disponibilidade, falhas, backlog (OS e horas), preventivas vencidas, % preventiva e custo (peças, mão de obra, terceiros, contratos), no total e por equipamento |
| Parâmetros | `/manutencao/parametros` | custo da hora técnica, conta de despesa, conta de estoque (vazio: a do estoque), natureza dos títulos, antecedência da preventiva e alerta de garantia |

## 3. Regras principais

- **Equipamento**:
  - código único na filial; bem patrimonial da mesma filial, ativo e ligado a um só equipamento;
  - sem bem, descrição e localização são obrigatórias;
  - criticidade A exige fabricante, modelo e manual técnico; fabricante exige modelo;
  - fim da garantia não antes da aquisição do bem;
  - peça compatível controla estoque, não se repete e, com quantidade ideal, exige o lead time;
  - não inativa com OS em aberto, plano ativo ou parada aberta; o bem não se troca com OS em execução.
- **Plano**:
  - etapas únicas e a soma dos tempos das tarefas igual ao tempo padrão;
  - materiais estimados obrigatórios quando o equipamento tem peças compatíveis;
  - próxima execução não no passado (inclusive para ativar);
  - só rascunho ou suspenso se altera; não encerra com OS em aberto;
  - a geração cria uma OS por plano (nunca duas em aberto), com as tarefas como operações, e avança a próxima execução.
- **Solicitação**:
  - prazo não anterior à abertura; emergência exige impacto; equipamento parado exige foto;
  - uma solicitação em aberto por equipamento;
  - a aprovação de equipamento parado abre a parada (ligada à OS gerada).
- **OS**:
  - fim previsto depois do início; a solicitação de origem precisa estar aprovada, sem OS e do mesmo equipamento;
  - contrato vigente e cobrindo o equipamento; contrato e terceiro avulso não se somam;
  - terceiro exige fornecedor, valor e vencimento; custo estimado obrigatório com terceiro ou contrato;
  - liberar exige operação e reserva as peças (o estoque recusa saldo insuficiente);
  - iniciar recusa equipamento inativo, outra OS em execução no equipamento, bem baixado ou bem na manutenção
    patrimonial (ERP-0229) em execução;
  - concluir exige todas as operações com resultado (cancelada com observação), ao menos uma concluída e um
    apontamento registrado.
- **Apontamento**: check-out depois do check-in e não no futuro; check-in não antes do início da execução; horas não
  passam do intervalo; equipamento crítico exige foto; produto com lote exige o lote. Qualquer recusa (inclusive do
  estoque) desfaz o apontamento inteiro.
- **Parada**: início e fim não futuros; sem sobreposição com outra parada do equipamento; eventos dentro do período e
  com soma de tempos até a duração; equipamento crítico em parada não planejada exige a produção perdida.
- **Peças**: peça de reposição exige o equipamento; um item por local e produto; a reposição só sai com o disponível
  abaixo do mínimo e sem outra requisição em andamento (quantidade: a informada, a de reposição ou o que falta).
- **Contrato**: fim da vigência depois do início; SLA de solução ≥ resposta; fixo/misto exige valor fixo e por
  chamado/misto exige valor por chamado; um contrato vigente por equipamento no mesmo período; chamado só em contrato
  vigente, dentro da vigência e com ticket único; medição única por competência, dentro da vigência, com glosa até o
  valor medido; cancelar a medição cancela o título (recusa se já baixado) e devolve os chamados.
- **Inspeção**: critérios únicos; não conclui com data futura; não conformidade exige foto e a classificação do risco;
  risco médio ou maior exige o plano de adequação; risco alto ou crítico em equipamento abre a solicitação (ou se liga
  à que já está aberta).
- **Indicadores**: período de até um ano, com fim não anterior ao início.

## 4. Integrações (pelo serviço do outro módulo)

| Para | Chamada |
|---|---|
| Patrimônio | equipamento → `bens` (leitura); `patrimonio.gestao.situacao_uso_manutencao` põe e tira o bem de manutenção; `patrimonio.integracoes` (`proximas_manutencoes`, `manutencoes_do_bem`, `uso_externo`, `manutencao_em_execucao`) leva as OS à ficha e ao painel do bem, impede o estorno da aquisição de bem com equipamento e a baixa de bem com OS em execução |
| Estoque | `estoque.wms.criar_reserva`/`liberar_reserva` (peças da OS), `estoque.service.baixar` (consumo, com a reserva da OS), `entrada` + `nucleo.restaurar` (estorno), `quantidade_disponivel`, `quantidade_fisica`, `custo_medio`, `nucleo.controles` (lote) |
| Compras | `compras.service.salvar` e `submeter` (requisição de reposição com centro de custo do equipamento) |
| Contábil | `contabil.service.lancar` (consumo: D despesa de manutenção com o centro de custo do equipamento / C estoque), `estornar_origem` |
| Financeiro | `financeiro.service.gerar_titulos` (terceiro da OS, origem `MAN_OS`; medição do contrato, origem `MAN_CONTRATO`), `cancelar_titulos_da_origem` |

## 5. Permissões

Sistema `MANUTENCAO` em `seguranca/recursos.py` (bloco `# claude-2 — manutenção e facilities`): `MAN_PARAMETROS`,
`MAN_EQUIPAMENTOS` (inativar), `MAN_PLANOS` (ativar, suspender, encerrar, gerar), `MAN_SOLICITACOES` (aprovar, rejeitar,
cancelar), `MAN_ORDENS` (liberar, concluir, cancelar), `MAN_EXECUCAO` (executar, estornar), `MAN_PARADAS` (encerrar,
cancelar), `MAN_PECAS` (requisitar), `MAN_CONTRATOS` (ativar, encerrar, cancelar, medir), `MAN_INSPECOES` (concluir,
cancelar) e `MAN_INDICADORES`.

## 6. Tabelas

Novas: `man_parametros`, `man_eventos`, `man_equipamentos`, `man_equipamento_pecas`, `man_planos`, `man_plano_tarefas`,
`man_solicitacoes`, `man_solicitacao_evidencias`, `man_ordens`, `man_ordem_operacoes`, `man_ordem_pecas`,
`man_apontamentos`, `man_consumos`, `man_paradas`, `man_parada_eventos`, `man_pecas`, `man_contratos`,
`man_contrato_equipamentos`, `man_contrato_chamados`, `man_contrato_medicoes`, `man_inspecoes`, `man_inspecao_itens`.
Nenhuma coluna nova em tabela existente.

## 7. Lacunas conhecidas

- **Arquivos**: foto, evidência e manual técnico guardam o nome ou a referência do arquivo, sem upload para a gestão
  documental.
- **Ferramentas**: o empréstimo e a devolução de ferramenta (com responsável) não são controlados; a ferramenta só tem
  mínimo, saldo e reposição como a peça.
- **Mão de obra**: o custo da hora é único por coligada (sem custo por técnico ou por funcionário da folha) e não é
  contabilizado (já está na folha).
- **Serviço de terceiro**: o título a pagar usa a provisão padrão do financeiro; não há lançamento próprio na despesa
  de manutenção nem nota fiscal de serviço vinculada.
- **Contrato**: a medição é por competência mensal, mesmo com periodicidade trimestral ou anual (o valor fixo é o
  da medição); a glosa por chamado fora do SLA é informada, não calculada.
- **Transferência do bem**: o equipamento não acompanha a transferência do bem patrimonial entre filiais; refaça o
  cadastro na filial de destino.
- **Calendário**: mostra e navega; a remarcação é pela ação "Reprogramar" do plano ou pela alteração da OS, sem
  arrastar no calendário.
- **Manutenção patrimonial (ERP-0229)**: continua no patrimônio para o bem sem equipamento; as duas não rodam juntas
  no mesmo bem (a execução de uma recusa a outra).

## V10 — pacote B

- **Contador por equipamento**: a leitura (horímetro) é registrada; plano com gatilho por uso gera 1 OS preventiva;
  leitura menor que a anterior é recusada (AUT-030).
- **Incidentes**: 3 paradas do equipamento em 30 dias geram OS preditiva (rotina `manutencao_incidentes`, V10-SUP-01).
- Parada por quebra na Produção abre solicitação ligada ao equipamento e o centro fica interditado para apontamento até
  a OS ser concluída (V10-PROD-05). Sensores de vibração dependem de contratação; hoje a leitura é manual ou importada.
- Dev: `manutencao/gatilhos_v10.py`, `producao/manutencao_v10.py`; testes `test_v10_B_manutencao_uso.py`, `test_v10_B_parada_manutencao.py`.
