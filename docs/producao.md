# Produção e MRP (Atlas ERP-0244 a ERP-0257)

Módulo `backend/app/modules/producao`, frente do Claude 2. Telas em `frontend/src/pages/producao.tsx`, rotas da API
em `/api/producao/...`, testes em `backend/tests/test_producao.py`.

| Arquivo | Conteúdo |
|---|---|
| `service.py` | parâmetros, trilha (`prd_eventos`), validações comuns e contabilização |
| `engenharia.py` | centros de trabalho, ficha técnica (BOM) com versões e explosão, roteiro, roll-up e custo padrão |
| `planejamento.py` | parâmetros de planejamento por produto, plano mestre (MPS) e MRP |
| `execucao.py` | ordem de produção, requisição de materiais, apontamento, paradas, inspeção em processo, entrada do acabado |
| `custeio.py` | custeio real × padrão, custos adicionais e rateio, retrabalho, encerramento com variação e painel |

## 1. Fluxo da ordem de produção

`PLANEJADA → FIRME → LIBERADA → EM_PROCESSO → CONCLUIDA → ENCERRADA` (ou `CANCELADA`).

| Passo | O que acontece |
|---|---|
| Salvar | explode a ficha ativa vigente nos componentes e o roteiro ativo nas operações (horas previstas) |
| Firmar | congela o custo padrão: o vigente aprovado do produto ou o roll-up da ficha e do roteiro da OP |
| Liberar | reserva os componentes no almoxarifado pela rotina de reservas do estoque (`wms.criar_reserva`); parcial reserva só o disponível |
| Requisição / apontamento | baixa do estoque consumindo a reserva da própria OP; a OP passa a em processo |
| Entrada | o apontado na última operação entra no depósito do acabado pelo custo padrão; a OP conclui quando a quantidade total entra |
| Encerramento | custo real × padrão absorvido; a diferença é a variação; a reserva restante é liberada |

Cancelar só sem consumo nem apontamento. Estornos (requisição, apontamento, entrada) devolvem o estoque pelo mesmo custo
e estornam o lançamento contábil; com a OP encerrada, é preciso reabrir antes.

## 2. Contabilização (quando as contas estão em Parâmetros da produção)

| Documento | Lançamento |
|---|---|
| Requisição de materiais | D produção em elaboração / C materiais (devolução: o inverso) |
| Apontamento | D elaboração / C materiais (consumo real), C mão de obra aplicada, C indiretos aplicados |
| Custo adicional | D elaboração / C conta de contrapartida informada |
| Entrada do acabado | D acabados / C elaboração, pelo custo padrão |
| Retrabalho | D elaboração (OP aberta) ou variação (OP encerrada) / C mão de obra; sucata D variação / C acabados |
| Encerramento | variação desfavorável D variação / C elaboração; favorável o inverso |

Sem a conta, o documento movimenta o estoque e não contabiliza (mesma regra do estoque).

## 3. Telas

| Tela | Rota | O que faz |
|---|---|---|
| ERP-0244 Painel | `/producao/painel` | ordens por situação, abertas, atrasadas, quantidade boa, sucata %, eficiência (horas padrão ÷ apontadas), paradas por motivo, custo industrial, capacidade × carga e disponibilidade por centro |
| Centros de trabalho | `/producao/centros` | horas/dia × recursos × eficiência nos dias da semana; custo MO e CIF por hora |
| ERP-0245 Ficha técnica | `/producao/fichas` | componentes com coeficiente, perda e substituto; rascunho → ativa (a anterior fica obsoleta); nova versão; explosão multinível |
| ERP-0246 Roteiro | `/producao/roteiros` | operações por centro com setup e ciclo; ponto de controle exige inspeção aprovada |
| ERP-0247 MRP | `/producao/mrp` | necessidade bruta − disponível − recebimentos + segurança, por nível, com lote (L4L, fixo, mínimo, múltiplo) e lead time; converte em OP planejada e requisição de compra |
| ERP-0248 MPS | `/producao/mps` | semanas com demanda prevista e confirmada (pedidos), a fabricar, estoque projetado, carga × capacidade do gargalo; firmar recusa carga acima da capacidade |
| ERP-0249 Ordem de produção | `/producao/ordens` | ciclo acima, componentes (previsto, reservado, consumido, custo real) e operações |
| ERP-0250 Requisição de materiais | `/producao/requisicoes` | requisição e devolução; acima do previsto além da tolerância exige justificativa |
| ERP-0251 Apontamento | `/producao/apontamentos` | horas líquidas, boa, refugo (com justificativa), horas máquina, consumo real; não passa da quantidade da operação anterior |
| ERP-0252 Paradas e perdas | `/producao/paradas` | motivo, categoria, ocorrências (soma ≤ duração), custo pelo centro, encerramento e tratativa |
| ERP-0253 Inspeção em processo | `/producao/inspecoes` | medições × limites; reprovada exige evidência |
| ERP-0254 Entrada do acabado | `/producao/entradas` | lote e validade quando o produto controla; estorno |
| ERP-0255 Custeio industrial | `/producao/custeio` | custo padrão (roll-up → aprovação), custeio da OP por natureza e por material, custos adicionais diretos e rateio por horas ou quantidade |
| ERP-0256 Retrabalho | `/producao/retrabalhos` | solicitação, aprovação pelo aprovador designado (outro usuário), etapas com horas, conclusão com recuperado + sucata |
| ERP-0257 Encerramento | `/producao/encerramento` | prévia, pendências, fechamento com variação e reabertura |
| Parâmetros | `/producao/parametros` | contas da contabilização e tolerâncias de consumo e produção |

## 4. Regras do custeio, retrabalho e encerramento

- **Custo real** = materiais baixados (líquido de devoluções/estornos) + MO e CIF dos apontamentos ativos + custos
  adicionais ativos + retrabalhos concluídos. **Padrão absorvido** = soma das entradas ativas. **Variação** = real −
  absorvido.
- **Custo adicional** só em OP liberada, em processo ou concluída. **Rateio** distribui pelo total de horas apontadas ou
  pela quantidade boa apontada de cada OP; a última linha recebe o arredondamento; recusa se as OPs não têm base.
- **Retrabalho**: quantidade ≤ produzido pela OP − o que já está em retrabalho aberto; aprovador diferente do
  solicitante e só ele decide; conclusão exige resultado em todas as etapas, inspeção final quando marcada, recuperado +
  sucata = quantidade e, com inspeção reprovada, recuperado zero. A sucata é baixada do estoque.
- **Encerramento**: impedem apontado sem entrada, requisição aberta, inspeção pendente, parada aberta e retrabalho
  aberto; OP sem produto acabado se cancela em vez de encerrar; saldo aberto exige a pendência `SALDO_ABERTO`.
  Reabrir estorna o lançamento da variação e volta a OP para concluída/em processo (a reserva liberada não é refeita).

## 5. Integrações (pelo serviço do outro módulo)

| Para | Chamada |
|---|---|
| Estoque | `estoque.service.baixar` / `entrada` / `quantidade_disponivel` / `disponivel_a_prometer` / `custo_medio`; `wms.criar_reserva` / `liberar_reserva` / `obter_ou_criar_lote`; `nucleo.adicionar` / `restaurar` (lote e endereço) |
| Compras | `compras.service.salvar` (requisição de compra das necessidades do MRP) |
| Contábil | `contabil.service.lancar`, `estornar_origem`, `conta_da_coligada` |

## 6. Permissões

Grupo `PRODUCAO` em `seguranca/recursos.py`: `PRD_PAINEL`, `PRD_PARAMETROS`, `PRD_CENTROS`, `PRD_FICHAS` e
`PRD_ROTEIROS` (CRUD + ativar), `PRD_CUSTEIO` (incluir, alterar, aprovar, estornar), `PRD_MRP` (alterar, calcular,
converter, cancelar), `PRD_MPS` (firmar, encerrar, cancelar), `PRD_ORDENS` (firmar, liberar, concluir, cancelar),
`PRD_REQUISICOES` (atender, cancelar, estornar), `PRD_APONTAMENTOS` (estornar), `PRD_PARADAS` (encerrar, tratar,
cancelar), `PRD_INSPECOES` (registrar, cancelar), `PRD_ENTRADAS` (estornar), `PRD_RETRABALHO` (aprovar, executar,
cancelar) e `PRD_ENCERRAMENTO` (encerrar, reabrir).

## 7. O que fica de fora

- A inspeção em processo é própria da produção (`prd_inspecoes`); não abre não conformidade automaticamente no módulo
  de qualidade.
- O retrabalho não gera uma OP de retrabalho separada: as etapas são apontadas no próprio documento.
- O sequenciamento fino (APS) não é feito: a carga é comparada à capacidade por período, sem programação por hora.

## V10 — pacote B (fábrica)

Para o usuário:
- **Inspeção em processo**: reprovada, abre uma não conformidade na Qualidade, suspende a OP e bloqueia os lotes que a OP
  já entregou ao estoque; uma nova inspeção aprovada devolve a OP e libera só os lotes bloqueados por esse motivo (AUT-029).
- **Amostragem**: em `PUT /api/producao/planos-amostragem` o produto recebe criticidade (baixa 5%, média 10%, alta 25%,
  crítica 100% da OP) e amostra mínima; inspeção com amostra menor é recusada (422). Produto sem plano não muda.
- **Refugo acima de 5%** abre inspeção pendente e retém a OP; **série** no apontamento (`numero_serie`) é única por
  produto entre apontamentos ativos, repetida dá 422; estornar libera a série (V10-PROD-03).
- **Posto de trabalho** (`/producao/posto`): fila, QR, iniciar, pausar, retomar, concluir com hora do servidor; abaixo, a
  **sequência do centro** (propor, aceitar) e o impedimento informado pelo operador (AUT-027, AUT-028, V10-PROD-02).
- Parada por quebra abre solicitação na Manutenção e interdita o centro (V10-PROD-05); OP concluída avisa o projeto (F22);
  ECO publicada gera nova versão da ficha (F08); MRP marca excesso de capacidade e roda simulação noturna (AUT-026).

Para o dev: `producao/qualidade_v10.py`, `amostragem_v10.py`, `posto_v10.py`, `sequencia_v10.py`, `mrp_v10.py`,
`eco_v10.py`, `manutencao_v10.py`; o bloqueio de lote reutiliza `estoque.wms.situacao_lote`. Testes: `tests/test_v10_B_*.py`.
