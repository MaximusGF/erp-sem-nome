# Projetos e obras (Atlas ERP-0232 a ERP-0243)

Módulo `backend/app/modules/projetos`, frente do Claude 2. Telas em `frontend/src/pages/projetos.tsx`, rotas da API
em `/api/projetos/...`, testes em `backend/tests/test_projetos.py`.

| Arquivo | Conteúdo |
|---|---|
| `service.py` | parâmetros, projeto e ciclo, EAP e cronograma (caminho crítico), marcos, alocação, apontamento, custos e portfólio |
| `operacoes.py` | despesas, consumo de material, requisição de compra e medição |
| `governanca.py` | mudança de escopo, riscos, entrega e aceite, encerramento |
| `importacao.py` | carga de projetos e da EAP por CSV |

## 1. Custo do projeto

Não há saldo gravado: `service.custos` recalcula a partir dos documentos.

| Categoria | Realizado | Comprometido |
|---|---|---|
| Mão de obra | apontamentos aprovados (horas × taxa) | — |
| Despesas | despesas lançadas | despesas aprovadas |
| Materiais | consumos baixados (custo médio do estoque) | — |
| Compras | ordens de compra recebidas/encerradas das requisições do projeto | ordens em aberto e requisições aprovadas sem ordem |

Disponível = orçamento − realizado − comprometido. Aprovar despesa e requisitar compra recusam valor acima do
disponível ("registre uma mudança de escopo"), salvo o parâmetro `permite_estouro_orcamento`. O avanço físico é o
maior entre a última medição aprovada e o avanço da EAP ponderado pelo custo previsto das folhas.

## 2. Telas

| Tela | Rota | O que faz |
|---|---|---|
| ERP-0232 Portfólio | `/projetos/portfolio` | por projeto e no total: orçamento, custo, comprometido, desvio, avanço, receita, faturado, margem, riscos altos e atraso |
| ERP-0233 Cadastro do projeto | `/projetos/cadastro` | identificação, cliente ou área, patrocinador, gerente, orçamento, valor contratado, centro de custo, almoxarifado da obra e equipe; custos por categoria e por atividade; requisição de compra |
| ERP-0234 EAP | `/projetos/eap` | atividades hierárquicas com entregável, esforço, custo e dependências FS/SS/FF/SF com defasagem; iniciar, avançar, concluir |
| ERP-0235 Cronograma e marcos | `/projetos/cronograma` | datas cedo/tarde, folga, caminho crítico, atrasos; marcos com critério de aceite e evidência |
| ERP-0236 Alocação de recursos | `/projetos/alocacoes` | horas por semana, taxa de custo, disponibilidade e conflito com outras alocações |
| ERP-0237 Apontamento de horas | `/projetos/apontamentos` | horas por tarefa e colaborador com eventos; enviar, aprovar, reprovar, estornar |
| ERP-0238 Despesas | `/projetos/despesas` | despesa com itens; aprovar (compromete) e lançar (título a pagar e apropriação) |
| Consumo de material | `/projetos/consumos` | baixa de material da obra no estoque e estorno |
| ERP-0239 Medição | `/projetos/medicoes` | itens por serviço com boletim (contratado, acumulado, saldo); fiscal aprova; faturar gera título a receber |
| ERP-0240 Mudança de escopo | `/projetos/mudancas` | itens de impacto em custo e prazo, análise de impacto e aprovação |
| ERP-0241 Riscos e impedimentos | `/projetos/riscos` | probabilidade × impacto, plano de ação com evidência, tratamento e mitigação |
| ERP-0242 Entrega e aceite | `/projetos/entregas` | checkpoints com evidência, aceite com termo assinado ou ressalva, recusa e termo de entrega |
| ERP-0243 Encerramento | `/projetos/encerramento` | pendências bloqueantes, resultado final, lições aprendidas e aprovação |
| Parâmetros e importação | `/projetos/parametros` | contas, naturezas, prazo de faturamento, capacidade semanal, limite de risco alto, taxa padrão; importação CSV |

## 3. Regras principais

- **Projeto:** `PLANEJAMENTO → EM_ANDAMENTO ⇄ SUSPENSO → ENCERRADO` (ou `CANCELADO`). Obra exige local de
  execução; exige cliente ou área solicitante. Iniciar exige centro de custo e EAP. Iniciado, orçamento e fim só
  mudam por mudança de escopo aprovada. Projeto com custo não se cancela (encerra-se).
- **EAP:** custo das raízes ≤ orçamento; das filhas ≤ mãe. Datas dentro do projeto e respeitando as dependências;
  ciclo recusado. Iniciar respeita FS/SS, concluir respeita FF e subatividades. Avanço não regride; 100% só concluindo.
- **Marco:** atingido só com a atividade vinculada concluída e evidência.
- **Alocação:** soma das semanas = horas previstas; confirmar recusa semana acima da capacidade do colaborador
  somando todas as alocações confirmadas da coligada.
- **Apontamento:** colaborador da equipe ou alocado, tarefa folha em execução, até 24 h/dia, sem data futura;
  eventos somam as horas. Aprovação por outro usuário; apropria no contábil se `conta_custo_id` e
  `conta_mao_obra_id` estiverem parametrizadas.
- **Despesa:** fornecedor obrigatório para material, serviço, equipamento e terceiros; documento fiscal para
  material e serviço de fornecedor. Aprovação segregada.
- **Medição:** acumulado por serviço ≤ contratado; físico não regride; acumulado ≤ valor contratado do projeto.
  Enviar exige evidência; só o fiscal responsável aprova (e não pode ser quem lançou); faturar exige cliente.
- **Mudança de escopo:** aprovar exige a aprovação do patrocinador registrada e outro usuário; recusa se o
  orçamento novo ficar abaixo de realizado + comprometido (margem negativa só alerta).
- **Risco:** tratar exige ação no plano; mitigar exige todas as ações concluídas, cada uma com evidência.
- **Entrega:** registrar exige evidência em todo checkpoint; aceite exige termo assinado; checkpoint não conforme
  ou pendente só com ressalva descrita; recusada volta com nova versão.
- **Encerramento:** aprovador é outro usuário; aprovação recusa com pendências (atividades, horas, despesas,
  consumos, medições, entregas, riscos, mudanças ou custo comprometido). Aprovado, encerra o projeto e as
  alocações confirmadas.

## 4. Integrações (pelo serviço do outro módulo)

| Para | Chamada |
|---|---|
| Compras | `compras.service.salvar` / `submeter` (requisição com o centro de custo do projeto) e `ordens_da_requisicao` |
| Estoque | `estoque.service.baixar` no consumo e o estorno |
| Financeiro | `financeiro.service.gerar_titulos` (a pagar na despesa, a receber na medição) |
| Contábil | `contabil.service.lancar` (horas, despesa, consumo e receita da medição) quando as contas estão parametrizadas |
| Contratos | `contrato_id` só como referência (leitura no boletim) |

## 5. Permissões

Grupo `PROJETOS` em `seguranca/recursos.py`: `PRJ_PORTFOLIO`, `PRJ_PARAMETROS`, `PRJ_PROJETOS` (iniciar,
suspender, cancelar), `PRJ_EAP` (executar, cancelar), `PRJ_CRONOGRAMA` (atingir, cancelar), `PRJ_ALOCACOES`
(confirmar, encerrar, cancelar), `PRJ_APONTAMENTOS` (enviar, aprovar, reprovar, estornar), `PRJ_DESPESAS` (aprovar,
lancar, cancelar), `PRJ_CONSUMOS` (baixar, estornar, cancelar), `PRJ_REQUISICOES`, `PRJ_MEDICOES` (enviar, aprovar,
reprovar, faturar, cancelar), `PRJ_MUDANCAS` (submeter, aprovar, reprovar, cancelar), `PRJ_RISCOS` (tratar,
encerrar), `PRJ_ENTREGAS` (registrar, aceitar, recusar, cancelar), `PRJ_ENCERRAMENTO` (submeter, aprovar,
reprovar) e `PRJ_IMPORTACAO` (executar).

## 6. O que fica de fora

- Evidências, termos e laudos são referências (nome do arquivo); o arquivo fica na gestão documental.
- O cronograma é tabular (datas, folga, caminho crítico); não há gráfico de Gantt.
- A formalização comercial IJP (dossiês e formalizações em `/comercial/...`) continua no módulo do Claude 1 e não
  é ligada automaticamente a um projeto.

## V10 — pacote B

- **Alocação** (F28): confirmar exige elegibilidade ao requisito de competência aberto do projeto ou justificativa do
  gestor; só sim/não, sem nível.
- **OP concluída** (F22): a OP pode ter `projeto_id`; ao concluir publica `workorder.completed` e o projeto registra no
  histórico e avisa o gerente (`projetos/reacoes.py`).
- Dev: testes `test_v10_B_alocacao_competencia.py`, `test_v10_B_op_projeto.py`.

## V10 — pacote B2 (planejamento, eventos e aceite)

**Para o usuário**
- **Atraso empurra as sucessoras (V10-PROJ-04).** Ao concluir uma atividade depois do fim previsto, ou ao replanejá-la
  para uma data posterior, as atividades que dependem dela (FS, SS, FF, SF, com a defasagem) e ainda não começaram
  têm início e fim previstos deslocados em cascata, mantendo a duração. A linha de base **não muda** (a comparação
  mostra o desvio). O gerente do projeto recebe um aviso por replanejamento, com as atividades deslocadas e a equipe
  alocada nelas. Nunca antecipa datas nem mexe em atividade já iniciada.
- **Documento de origem (AUT-035).** Na EAP, a atividade pode apontar o documento de onde vem a data (ordem de compra,
  ordem de serviço, ambiente da engenharia). Quando a OC é reprogramada pelo fornecedor, a atividade vinculada
  desloca em **modo estimativa** ("previsão estimada") e a propagação às sucessoras avisa o gerente uma vez. OS
  concluída, revisão técnica liberada e entrega técnica aceita registram o fato na trilha da atividade e avisam o
  gerente para confirmar o avanço (o avanço real continua sendo um ato humano). Compromissos do dossiê cuja origem é uma
  OC acompanham a nova previsão (o prazo original/baseline fica, então o deslize aparece).
- **Aceite com ressalva (V10-PROJ-05).** Em "Entrega e aceite", o aceite com ressalva aceita uma lista de ressalvas com
  prazo; cada uma vira um **chamado no pós-venda** do cliente do projeto. A ressalva fica aberta até ser marcada como
  resolvida; ressalva aberta **sem chamado** (projeto sem cliente, por exemplo) bloqueia o encerramento — o botão
  "Abrir chamado" tenta de novo. Termo não assinado mantém a entrega pendente (já era assim).

**Para quem desenvolve**
- `projetos/service.py`: `propagar_atraso(db, projeto, atv, motivo, estimativa=False)`; chamado por `concluir_atividade`,
  `salvar_atividade` (replanejamento) e pela reação a `supplier_eta_changed`.
- `projetos/reacoes.py` e `inteligencia/reacoes.py` (motor `integracoes/reacoes.py`): idempotentes pela data já
  alcançada e pelo `chave` do aviso.
- Colunas novas em `prj_atividades`: `origem_tipo`, `origem_id`, `previsao_estimada`. Tabela nova
  `prj_entrega_ressalvas`. Rotas: `POST /projetos/entregas/ressalvas/{id}/transferir|resolver`; `AceiteIn.ressalvas`.
- Aceite antigo só com texto em `pendencias` continua valendo e gera uma ressalva única (prazo de 30 dias).
- Testes: `backend/tests/test_v10_B2_projetos.py`.
