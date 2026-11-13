# Estoque e WMS (Atlas ERP-0063 a ERP-0079)

Módulo `backend/app/modules/estoque`, frente do Claude 2. Telas em `frontend/src/pages/estoque_wms.tsx`,
rotas da API em `/api/estoque/...`, testes em `backend/tests/test_estoque_wms.py`.

## 1. Como o saldo é montado

O saldo físico continua em `saldos_estoque` (produto × local) e o custo médio no `kardex`. O WMS acrescenta,
por cima, sem mudar as assinaturas usadas por movimentos, compras, portal e importação:

| Conceito | Onde | Regra |
|---|---|---|
| Posição | `est_posicoes` | saldo por endereço × lote; o que não está em posição é "não endereçado" |
| Reservado | `est_reservas` / itens | reservas ativas e não vencidas; vencida deixa de bloquear e a rotina `expirar_reservas_estoque` a encerra |
| Bloqueado | lote em quarentena, bloqueado ou vencido; endereço bloqueado | não pode ser consumido |
| Disponível | `service.quantidade_disponivel` | físico − reservado − bloqueado |
| ATP | `service.disponivel_a_prometer` | disponível + transferências em trânsito para o local + saldo pendente das OCs abertas com entrega prevista até a data |

`service.saida` (e `baixar`) recusa consumir saldo reservado por outro documento ("Estoque reservado"),
consome a reserva do próprio pedido (a nota faturada consome a reserva do pedido de origem) e baixa as
posições na ordem expedição → FEFO → não endereçado. O estorno de uma saída devolve as mesmas posições.

## 2. Telas

| Tela | Rota | O que faz |
|---|---|---|
| ERP-0063 Painel | `/estoque/painel` | saldo, reservado, bloqueado, validade a vencer, abaixo do mínimo, trânsito, pendências |
| ERP-0064 Saldos | `/estoque/saldos` | físico, reservado, bloqueado e disponível por local |
| ERP-0065 Entrada de materiais | `/estoque/entradas` | avulsa ou do recebimento aceito em compras (sem lançar duas vezes); conferência cega; lote/série; armazenagem com sugestão de endereço |
| ERP-0066 Requisição de consumo | `/estoque/requisicoes` | aprovação por outro usuário, reserva, baixa por centro de custo com lançamento contábil, estorno |
| ERP-0067 Transferência interna | `/estoque/movimentos` | por movimento; entre endereços em `/estoque/enderecos` |
| ERP-0068 Reservas | `/estoque/reservas` | parcial, prioridade, expiração, liberação com motivo |
| ERP-0069 Conferência física | `/estoque/conferencias` | contagem cega, divergência, recontagem, aceite segregado |
| ERP-0070 Endereçamento | `/estoque/enderecos` | zona/rua/nível/posição, capacidade, bloqueio, movimentação |
| ERP-0071 Picking | `/estoque/separacao` | sugestão FEFO, coleta por endereço, divergência |
| ERP-0072 Packing e expedição | `/estoque/expedicao` | volumes, fechamento, expedição com baixa, ocorrências e entrega |
| — Transferência entre filiais | `/estoque/transferencias-filiais` | autorização, trânsito contábil, conferência e falta no recebimento |
| ERP-0073 Inventário | `/estoque/inventarios` | rotativo ou geral, contagem, recontagem fora da tolerância |
| ERP-0074 Ajuste | `/estoque/ajustes` | aprovado por usuário diferente de quem contou, com lançamento de perdas/sobras |
| ERP-0075 Lotes | `/estoque/lotes` | validade, situação, rastreio da origem (fornecedor/recebimento) ao destino |
| ERP-0076 Séries | `/estoque/series` | série única por produto, situação, garantia |
| ERP-0077 Qualidade | `/estoque/qualidade` | plano de inspeção; quarentena bloqueia o disponível até a decisão |
| ERP-0078 Reposição | `/estoque/reposicao` | mínimo/máximo e ponto de pedido; sugestão vira requisição de compra |
| ERP-0079 Valorização | `/estoque/valorizacao` | valor por local; reavaliação de custo aprovada e contabilizada |
| — Consignação | `/estoque/consignacoes` | recebida e enviada: remessa, retorno, faturamento do vendido, compra/uso, devolução e saldo por parceiro |

### Consignação (`consignacao.py`, API `/api/estoque/consignacoes`, permissão `EST_CONSIGNACAO`)

Cada operação gera o documento fiscal por `movimentos.service.salvar` + `concluir`, com o tipo de movimento da
configuração (`GET/PUT /consignacoes/config`). Sem configuração, vale o tipo padrão pelo código (`CSG-REM`,
`CSG-RET`, `CSG-VEN`, `CSG-ENT`, `CSG-DEV`, `CSG-CMP`, na carga de demonstração).

- **Tipo conferido:** o tipo precisa ter o efeito de estoque, financeiro e fiscal da operação.
- **CFOP conferido:** o CFOP do item tem de ser da operação. Ele sai do próprio tipo ou da regra fiscal ligada ao
  tipo; na demonstração, a remessa e o retorno destacam e creditam ICMS por regra fiscal.

| Sentido | Operação | Rota | CFOP | Estoque e financeiro |
|---|---|---|---|---|
| Enviada (nosso estoque no cliente) | remessa | `POST /consignacoes` | 5917/6917 | sai do local de origem e entra no local `CSG-TERC` ("em poder de terceiros", criado por filial) pelo custo médio; continua no estoque valorizado |
| | retorno | `POST /{id}/retorno` | 1918/2918 | volta de `CSG-TERC` ao local de origem pelo custo da remessa |
| | faturamento do vendido | `POST /{id}/faturamento` | 5111–5114 / 6111–6114 | NF de venda saindo de `CSG-TERC`, com título a receber pela condição da consignação |
| Recebida (estoque do fornecedor conosco) | entrada | `POST /consignacoes` com `documento` | 1917/2917 | só o controle da consignação: **não** entra no estoque valorizado |
| | uso ou compra | `POST /{id}/compra` (`consumir` = uso) | 1111/1113 / 2111/2113 | a NF de venda do consignante entra no estoque com custo e título a pagar; no uso, já sai como consumo |
| | devolução | `POST /{id}/devolucao` | 5918/6918 | NF nossa; nada a baixar |

- **Regras:**
  - A enviada é para cliente e a recebida, para fornecedor.
  - O local é físico, nunca o `CSG-TERC`.
  - Nenhuma operação passa do saldo do item (consignado − devolvido − faturado). Com saldo zero, a consignação
    fica `ENCERRADA`.
  - Faturar ou comprar exige a condição de pagamento da consignação.
  - Entrada e compra exigem a NF do consignante (número, série e chave).
- **Saldo por parceiro:** `GET /consignacoes/saldos?tipo=ENVIADA|RECEBIDA` traz parceiro × produto, com quantidade
  e valor pelo preço da consignação.
- **Tabelas:** `est_consignacao_config`, `est_consignacoes`, `est_consignacao_itens`, `est_consignacao_eventos`.
  Nenhuma coluna nova em tabela existente; os tipos `CSG-*` e as duas regras fiscais são dados da carga.

## 3. Parâmetros

`PUT /api/estoque/parametros` por coligada: contas de estoque, perdas, sobras, trânsito, reavaliação e
consumo; tolerância do inventário; dias de alerta de validade; dias padrão da reserva. Controles por produto
(lote, validade, série, inspeção, garantia) em `/api/estoque/produtos-wms/{produto_id}`.

## 4. Interface para outros módulos

| Para | Chame |
|---|---|
| Entrada/saída com custo médio | `estoque.service.entrada(...)`, `saida(...)` (assinaturas mantidas) |
| Saldo que pode ser consumido | `estoque.service.quantidade_disponivel(db, produto_id, local_id)` |
| Disponível a prometer (comercial) | `estoque.service.disponivel_a_prometer(db, produto_id, local_id, data=None)` → `{fisico, reservado, bloqueado, disponivel, em_transito, compras_previstas, atp}`; rota `GET /api/estoque/disponivel-a-prometer?produto_id=&local_id=&data=` |
| Reservar | `POST /api/estoque/reservas` com `movimento_id` do pedido |

## 5. Permissões

`EST_PAINEL`, `EST_PARAMETROS`, `EST_ENDERECOS`, `EST_LOTES`, `EST_SERIES`, `EST_RESERVAS`, `EST_ENTRADAS`,
`EST_REQUISICOES`, `EST_CONFERENCIAS`, `EST_SEPARACAO`, `EST_EXPEDICAO`, `EST_TRANSFERENCIAS`,
`EST_INVENTARIO`, `EST_AJUSTES`, `EST_QUALIDADE`, `EST_REPOSICAO`, `EST_VALORIZACAO` (bloco `# claude-2` em
`seguranca/recursos.py`). O ATP usa `EST_CONSULTAS`.

## 6. O que fica de fora

- **Consignação:**
  - **Bases existentes:** os tipos `CSG-*` só existem na carga de demonstração. Em uma base existente, cadastre os
    tipos de movimento (com CFOP no tipo ou numa regra fiscal) e aponte-os na configuração.
  - **Retorno simbólico:** o retorno simbólico do vendido (5919/1919) não é emitido.
  - **ICMS e contábil:** a NF de venda do consignado (5114) e a devolução (5918) saem com o CFOP do tipo, sem
    cálculo de ICMS. A contabilização dos tipos `CSG-*` depende dos eventos contábeis de cada tipo, que a carga
    não traz.
  - **Saldo:** o local `CSG-TERC` é um por filial. O saldo por cliente é o controle da consignação, não um local
    por parceiro.
  - **Custo médio:** o retorno volta pelo custo da remessa, que pode diferir do custo médio do local `CSG-TERC`
    quando há várias remessas.
- MRP (necessidade por estrutura de produto) fica em Produção e MRP.

## V10 — pacote A (suprimento)

- **Reserva comercial (AUT-025):** a reserva entra no disponível e reservar trava o saldo.
- **Reposição automática (AUT-016):** `GET/PUT /api/estoque/reposicao/automatica` liga a rotina `v10a_reposicao_diaria` por filial com teto de valor. Uma vez por dia ela calcula a reposição e gera uma requisição de compra em RASCUNHO com o que cabe no teto; o excedente fica PENDENTE com o motivo, para decisão manual. Nunca emite OC. Código: `modules/estoque/reposicao_v10.py`.
- **Endereçamento e leitura (V10-EST-02, AUT-022):** classe de armazenagem do produto x classes do endereço, sequência de rota e confirmação por leitura na movimentação dirigida (`/estoque/movimentacao-dirigida`).
- **Inventário cíclico (AUT-023, V10-EST-03):** plano semanal por risco (`/estoque/inventarios/ciclico/*`) e conferência dos movimentos feitos após o congelamento. Tela: Estoque > Inventário cíclico.
- **Tonalidade e amostra (V10-EST-05):** tonalidade/calibre no lote, separação num só tom, calibre divergente bloqueia o lote e amostra de showroom reserva o saldo.
- **Ondas (AUT-024, V10-EST-04):** onda por rota, tarefas por operador com coleta por leitura e dupla conferência do volume no packing. Tela: Estoque > Ondas de separação.
- **Recebimento por leitura (AUT-021, V10-EST-01, F21):** bipagem de GTIN/volume na conferência cega (`/estoque/conferencias/{id}/bipar`), entrada prevista pelo aviso de embarque (`/estoque/entradas-previstas`), evento `stock.receipt.accepted`. Tela: Estoque > Recebimento com leitura de código. O campo aceita leitor USB (teclado-cunha, termina com Enter) e a câmera do celular quando o navegador tem `BarcodeDetector`; sem isso, digitação. Componente `components/LeitorCodigo.tsx`.
- **Agenda de doca (AUT-021):** `/estoque/agenda-doca`. Janela por doca para fornecedor/OC; janela sobreposta na mesma doca é recusada (422); estados AGENDADA, CHEGOU, CONCLUIDA, CANCELADA; chegada marca NO_PRAZO/ANTECIPADA/ATRASADA. Tabela `est_agenda_doca_v10`.
- **Para dev:** módulos `estoque/*_v10.py`; telas em `frontend/src/pages/estoque_v10.tsx`.

