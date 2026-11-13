# Compras e suprimentos — ciclo procure-to-pay

Arquivos em `backend/app/modules/compras`:

| Arquivo | Conteúdo |
|---|---|
| `models.py` | Requisição, alçadas, cotação/proposta e ordem de compra (tabelas originais, com colunas novas) |
| `models_p2p.py` | Categorias, triagem, votos de aprovação, RFQ, negociação, itens da OC, follow-up, custos adicionais, recebimento, nota do fornecedor, divergências, devolução, contratos, emergenciais, homologação, avaliação, savings, metas e eventos |
| `service.py` | Requisição, alçadas com quórum e substituto, cotação, escolha, emissão da OC (uma por fornecedor adjudicado) e cancelamento |
| `sourcing.py` | Triagem, consolidação, RFQ, propostas, mapa comparativo, negociação, adjudicação, contratos, catálogo e emergenciais |
| `execucao.py` | Confirmação e follow-up da OC, encerramento de saldo, custos adicionais, recebimento físico, nota em três vias, divergências e devolução |
| `gestao.py` | Homologação, avaliação, savings, painel e visão P2P |
| `router.py` / `router_p2p.py` | Rotas `/api/compras/...` |

Telas em `frontend/src/pages/compras.tsx` (requisições e alçadas), `compras_sourcing.tsx`, `compras_execucao.tsx` e
`compras_comum.tsx` (componentes compartilhados). Testes em `backend/tests/test_compras.py` e
`backend/tests/test_compras_p2p.py`.

## Telas

| Atlas | Tela | Menu (Compras →) | API | Permissão |
|---|---|---|---|---|
| ERP-0037 | Painel de compras | Painel de compras | `GET /compras/painel`, `GET/PUT /compras/metas` | `CMP_PAINEL` |
| ERP-0038 | Fila de requisições | Fila de requisições | `GET /compras/fila`, `PUT /fila/{id}/atribuir`, `POST /fila/consolidar` | `CMP_TRIAGEM` |
| ERP-0039 | Triagem e validação | Triagem e validação | `GET/POST /compras/triagem/{id}` | `CMP_TRIAGEM` |
| — | Categorias de compra | Categorias de compra | `/compras/categorias` | `CMP_CATEGORIAS` |
| ERP-0040 | Solicitação de cotação (RFQ) | Solicitação de cotação | `/compras/rfqs` (`enviar`, `cancelar`) | `CMP_RFQ` |
| ERP-0041 | Propostas recebidas | Propostas recebidas | `/compras/propostas`, `POST /rfqs/{id}/propostas`, `declinar`, `desclassificar` | `CMP_RFQ` |
| ERP-0042 | Mapa comparativo | Mapa comparativo | `GET /rfqs/{id}/mapa`, `POST /rfqs/{id}/adjudicar` | `CMP_RFQ` |
| ERP-0043 | Negociação e rodadas | Negociação e rodadas | `POST /rfqs/{id}/rodadas`, `/contrapropostas`, `GET /negociacoes` | `CMP_RFQ` |
| ERP-0044 | Aprovação da compra | Aprovação da compra | `GET /compras/aprovacoes`, `POST /requisicoes/{id}/aprovar|reprovar` | `CMP_COTACOES` (aprovar) |
| ERP-0045 | Pedido de compra | Requisições de compra | `POST /requisicoes/{id}/ordem` | `CMP_COTACOES` (emitir) |
| ERP-0046 | Acompanhamento de OCs | Acompanhamento de OCs | `/compras/ordens` (`confirmar`, `followups`, `encerrar-saldo`, `custos`) | `CMP_ORDENS` |
| ERP-0047 | Compras por contrato | Compras por contrato | `/compras/contratos` (`ativar`, `situacao`, `reajustar`, `liberar`), `GET /compras/catalogo`, `POST /rfqs/{id}/contrato` | `CMP_CONTRATOS` |
| ERP-0048 | Compras emergenciais | Compras emergenciais | `/compras/emergenciais` (`decidir`, `emitir`) | `CMP_EMERGENCIAIS` |
| ERP-0049 | Conferência de recebimento | Conferência de recebimento | `/compras/recebimentos` (`aceitar`, `estornar`) | `CMP_RECEBIMENTOS` |
| ERP-0050 | Gestão de divergências | Notas do fornecedor; Gestão de divergências | `/compras/notas` (`reconferir`, `liberar`, `cancelar`), `/compras/divergencias` (`decidir`) | `CMP_NOTAS` |
| ERP-0051 | Devolução ao fornecedor | Devolução ao fornecedor | `/compras/devolucoes` (`inspecionar`, `autorizar`, `expedir`, `cancelar`) | `CMP_DEVOLUCOES` |
| ERP-0052 | Homologação de fornecedores | Homologação de fornecedores | `/compras/homologacoes` (`aprovar`, `situacao`) | `CMP_HOMOLOGACAO` |
| ERP-0053 | Avaliação de fornecedores | Avaliação de fornecedores | `/compras/avaliacoes` (`previa`, `concluir`) | `CMP_AVALIACAO` |
| ERP-0054 | Savings e resultados | Savings e resultados | `/compras/savings` (`reapurar`, `validar`) | `CMP_SAVINGS` |
| — | Visão P2P | Visão P2P | `GET /compras/p2p/{requisicao_id}` | `CMP_COTACOES` |
| — | Compras compartilhadas | Compras compartilhadas | `/compras/compartilhadas` (`candidatas`, `recebimentos`, `cancelar`) | `CMP_COMPARTILHADAS` |

## Fluxo

```
portal (solicitação) → requisição → alçadas → triagem → RFQ → propostas → mapa → negociação → adjudicação
  → OC (uma por fornecedor) → confirmação/follow-up → recebimento físico (estoque) → nota do fornecedor
  → três vias → título a pagar → savings
```

Atalhos do mesmo fluxo: cotação direta na requisição (sem RFQ), liberação de contrato vigente (sem cotação) e
compra emergencial (aprovação extraordinária).

## Regras

- **Requisição:** além dos campos originais tem prioridade, tipo de necessidade (material, serviço, ativo),
  modalidade (spot, contrato, emergencial), categoria, centro de custo, natureza e comprador.
  - A categoria preenche o comprador.
  - A solicitação do portal (`portal.service.gerar_requisicao`) e a integração de entrada continuam criando e
    submetendo requisições pelo mesmo serviço.
- **Alçadas (ERP-0044):** os níveis seguem por faixa de valor (release strategy).
  - Quórum maior que 1 é **aprovação paralela**: o nível só passa com esse número de aprovadores distintos;
    o mesmo usuário não vota duas vezes.
  - Decidem o aprovador, o perfil da alçada, o **substituto** cadastrado na alçada (até a data informada) e quem
    tem **delegação vigente** do workflow (`workflow.service.delegacao_vigente`). O voto guarda quem foi
    substituído.
  - Reprovação exige motivo. O solicitante não aprova a própria requisição.
- **Triagem (ERP-0039):** só para requisição aprovada; checklist obrigatório e critério reprovado exige
  observação.
  - *Comprar*: segue para RFQ/cotação. Com orçamento insuficiente na versão aprovada da Controladoria
    (`controladoria.service.disponivel`, natureza × centro × mês da necessidade), exige justificativa.
  - *Atender pelo estoque*: baixa no estoque (`estoque.service.saida`) o que houver no local; o restante segue
    para compra. Tudo atendido → requisição `ATENDIDA`.
  - *Contrato*: exige contrato vigente que cubra todos os itens; a requisição passa a modalidade contrato.
  - *Devolver*: volta ao rascunho com motivo; a aprovação recomeça.
- **Consolidação (ERP-0038):** duas ou mais requisições aprovadas, da filial, sem cotação, modalidade spot e da
  mesma categoria viram uma nova requisição aprovada com os itens somados por produto; as de origem ficam
  `CONSOLIDADA` e aparecem na visão P2P.
- **RFQ (ERP-0040):** uma RFQ ativa por requisição; pesos de preço, prazo e qualidade somam 100.
  - Enviar exige o mínimo de convidados da categoria, e-mail em cada convite e fornecedor apto
    (`cadastros.mestres.fornecedor_apto`). Categoria que exige homologação só aceita fornecedor homologado nela.
- **Propostas (ERP-0041):** só de convidado, até o prazo de resposta, na moeda da RFQ, com validade futura;
  uma por fornecedor e rodada. Frete é alocado por valor nos itens.
- **Mapa (ERP-0042):** preço líquido = itens + IPI + frete − crédito de ICMS (se a RFQ recupera ICMS), trazido a
  valor presente pela taxa mensal e pelo prazo médio da condição de pagamento.
  - Pontuação = peso preço × (menor ÷ próprio) + peso prazo × (menor prazo ÷ próprio) + peso qualidade × nota.
  - A nota de qualidade vem da última avaliação concluída em compras, senão do índice do cadastro, senão 60.
  - Proposta expirada ou de fornecedor bloqueado aparece, mas não pontua.
- **Adjudicação:** justificativa obrigatória; se não for a melhor pontuação, mínimo de 30 caracteres.
  - Pode ser por proposta ou **por item** (divide a requisição: uma OC por fornecedor).
  - A escolha e a emissão **revalidam** a validade da proposta (cotação expirada) e o bloqueio do fornecedor.
  - Proposta mais de 10% acima do valor aprovado exige reabrir a requisição para nova aprovação.
- **Negociação (ERP-0043):** nova rodada só com quem respondeu, até o máximo de rodadas.
  - A contraproposta substitui a anterior e não pode ficar mais cara. O histórico guarda preço inicial,
    anterior, atual e redução.
- **Source-to-contract:** RFQ adjudicada a um único fornecedor vira contrato em rascunho com os preços vencedores.
- **OC (ERP-0045/0046):** itens com dimensões independentes: pedida, recebida, aceita, rejeitada, faturada,
  devolvida e encerrada. Saldo pendente = pedida − aceita − encerrada.
  - `gerar_titulo` verdadeiro mantém o fluxo simples (título na emissão, sem três vias). Falso: o título sai da
    nota conferida, o que evita obrigação em dobro.
  - Em moeda estrangeira a OC guarda a taxa de câmbio (informada ou `corporativo.service.taxa`); título e custo
    de estoque saem em reais.
  - Confirmação do fornecedor com data prometida, ou recusa com motivo (cancela título da emissão).
  - Follow-up: contato, atraso, reprogramação (exige nova previsão) e escalonamento (exige responsável).
  - **Encerramento de saldo:** justificativa obrigatória, sem recebimento fictício; recebimento em conferência
    bloqueia; o título da emissão é reajustado (`financeiro.service.reajustar_valor`) ou cancelado.
- **Custos adicionais:** frete, seguro, imposto de importação, despesa aduaneira etc., rateados por valor ou
  quantidade no custo de entrada; com prestador informado geram título a pagar (`CUSTO_COMPRA`). Só antes do
  primeiro recebimento aceito.
- **Recebimento (ERP-0049):** pré-recebimento em conferência (nada no estoque).
  - Por item: quantidade enviada (nota/romaneio), entregue, aceita, rejeitada (= entregue − aceita), lote e
    motivo da avaria (obrigatório quando há rejeição).
  - Aceita não passa do saldo pendente mais a tolerância da categoria, descontado o que já está em conferência.
  - Chave de idempotência repetida devolve o mesmo recebimento.
  - O **aceite** lança `estoque.service.entrada` só do aceito, uma única vez (aceitar de novo dá 422), pelo custo
    preço × câmbio + IPI + frete e custos rateados. Gera divergências de quantidade (falta/sobra) e avaria.
  - Estorno: devolve pela saída com o mesmo custo; bloqueado se o item já foi faturado em nota liberada ou tem
    devolução.
- **Nota do fornecedor e três vias (ERP-0050):** digitada ou importada da fila de XML do Fiscal
  (`fiscal.importacao.ler_xml`, itens casados por produto).
  - Recusa duplicidade (fornecedor + número + série, ou chave), chave inválida, chave de outro CNPJ ou com outro
    número, e total que não fecha com itens + IPI + frete.
  - Entrada em dobro: a NF-e registrada numa OC não é escriturada na fila do Fiscal com tipo que movimenta
    estoque ou financeiro (o estoque sai do aceite do recebimento e o título da liberação); e a NF-e já
    escriturada no Fiscal com esses efeitos não é registrada na OC sem cancelar o movimento.
  - Conferência por item: quantidade faturada × aceita ainda não faturada; preço × OC (tolerância da categoria);
    alíquotas de IPI e ICMS × OC.
  - Cada diferença vira divergência com tratamento proposto e decisão (aceitar, recusar, devolver, cobrar o
    fornecedor). Faturamento acima do recebido não se aceita.
  - **Liberar** só nota conferida: reconfere, soma a dimensão faturada e gera o título a pagar
    (`financeiro.service.gerar_titulos`, origem `NOTA_COMPRA`). Cancelar estorna o título (sem baixa).
- **Devolução (ERP-0051):** solicitada → inspecionada (por quem não solicitou) → autorizada (RMA do fornecedor)
  → expedida com a NF de retorno.
  - Quantidade limitada ao aceito e não devolvido; sai do estoque pelo custo de entrada.
  - Tratamento *crédito* gera título a receber do fornecedor (`DEVOLUCAO_COMPRA`); *reposição* devolve a
    quantidade ao saldo pendente da OC.
- **Contratos (ERP-0047):** rascunho → vigente (fornecedor apto e homologado se a categoria exigir) →
  suspenso/encerrado com motivo.
  - Reajuste só com índice previsto e depois da data de reajuste; guarda histórico.
  - Liberação: requisição aprovada atendida pelos preços do contrato, dentro do saldo com tolerância; gera
    cotação do tipo contrato, escolha e OC sem título (três vias).
  - O catálogo corporativo lista os itens dos contratos vigentes.
- **Emergencial (ERP-0048):** justificativa de 30 caracteres ou mais, risco de interrupção e motivo quando a
  cotação é dispensada.
  - A requisição não passa pelas alçadas comuns. A aprovação extraordinária exige outro usuário (inclusive
    administrador) e ao menos uma evidência.
  - O fornecedor bloqueado continua bloqueado. A OC sai sem título (três vias).
  - Toda ação fica na trilha de auditoria (`cmp_eventos`).
- **Homologação (ERP-0052):** por fornecedor × categoria; os documentos exigidos vêm da categoria.
  - Aprovar exige todos válidos (arquivo e validade futura), dados bancários confirmados, qualidade ≥ 60 quando
    informada e parecer fundamentado para risco alto.
  - A validade da homologação é a menor validade dos documentos.
  - Se o cadastro mestre do fornecedor estiver em homologação, é homologado pelo serviço dele.
- **Avaliação (ERP-0053):** métricas apuradas no período.
  - Entrega no prazo: recebimentos aceitos até a data prometida.
  - Qualidade: aceito ÷ entregue.
  - Reincidência: 100 − 20 por divergência.
  - Preço competitivo: menor proposta ÷ a do fornecedor nas RFQs adjudicadas.
  - Pesos padrão 30/40/20/10; nota manual exige evidência; nota < 70 exige plano de ação.
  - Concluir grava a avaliação no cadastro (`cadastros.mestres.avaliar_fornecedor`) e, com nota < 60, pode
    suspender as homologações.
- **Savings (ERP-0054):** por OC.
  - Referência = 1ª proposta do fornecedor vencedor na RFQ (ou o valor estimado).
  - Negociado = (referência − acordado) × quantidade; realizado = (referência − preço faturado) × faturado.
  - Preço histórico = última OC do produto. Validação por quem não emitiu a OC.
- **Painel (ERP-0037):** requisições em fila, cotações abertas, OCs não atendidas, entregas atrasadas, savings
  validados no período, aprovações pendentes, valor contratado e comprado, com metas por período.
- **Visão P2P:** solicitação do portal, requisições consolidadas, aprovações, RFQs, OCs, recebimentos, notas,
  divergências, devoluções, títulos (OC, nota e devolução), dimensões por item e linha do tempo dos eventos.
- **Compras compartilhadas** (`compartilhada.py`): uma compra para várias filiais da mesma coligada.
  - **Criação:** a filial ativa (compradora) junta requisições aprovadas de duas ou mais filiais. Valem as regras
    da consolidação: aprovadas, sem cotação, spot e da mesma categoria. As de uma só filial usam a consolidação da
    fila.
    - Nasce uma requisição consolidada aprovada na compradora, e as de origem ficam `CONSOLIDADA`.
    - A distribuição guarda produto × filial, com o local de estoque (da própria filial) e a data de entrega.
  - **Compra:** cotação ou RFQ e OC pelo fluxo normal sobre a consolidada. É uma RFQ e uma OC por fornecedor,
    emitidas na compradora; a tela mostra a quantidade de cada filial.
  - **Recebimento por filial:** a filial de destino registra o recebimento da sua parte
    (`execucao.registrar_recebimento` com `filial_destino_id`). Recebimento, local e estoque são dela, e o aceite é o
    de sempre. A quantidade aceita não passa do destinado à filial menos o já recebido ou em conferência.
  - **Custo:** cada filial recebe pelo custo unitário da OC (preço × câmbio + IPI + frete e custos rateados), então
    o custo fica na filial que estocou.
  - **Título por filial:** ao liberar a nota, `execucao.liberar_nota` gera um título a pagar em cada filial. O
    valor de cada item da nota é rateado pela quantidade aceita na filial (sem recebimento, pela distribuição).
    - O número do título leva o código da filial (`4401-01`), porque o número é único por fornecedor.
    - O rateio fica em `cmp_compartilhada_rateios`.
  - **Cancelamento:** só antes da OC. Cancela a consolidada e devolve as requisições de origem à fila, aprovadas.
- **Pedido direto de outra origem** (`service.emitir_pedido_direto`): é usado pelo pedido ao fornecedor da
  formalização do Comercial IJP.
  - A requisição nasce aprovada ("Aprovada na origem", com a origem na justificativa), com a cotação do
    fornecedor definido na venda.
  - Seguem a escolha da vencedora e a OC sem título na emissão (três vias).
  - O fornecedor passa pela mesma validação do Compras e a condição de pagamento é obrigatória.

## Integração

| Para | Chamada |
|---|---|
| Estoque | `estoque.service.entrada/saida/quantidade_disponivel/validar_local` (aceite, estorno, triagem, devolução) |
| Financeiro | `gerar_titulos`, `titulos_da_origem`, `cancelar_titulos_da_origem`, `reajustar_valor` |
| Fiscal | `fiscal.importacao.ler_xml` sobre a fila `fis_entradas_xml` (só leitura) |
| Cadastros mestres | `fornecedor_apto`, `homologacao`, `mudar_situacao_fornecedor`, `avaliar_fornecedor`, `indice_fornecedor` |
| Workflow | `delegacao_vigente` (substituição na alçada) |
| Controladoria | `disponivel` (verificação de orçamento na triagem) |
| Corporativo | `taxa` (câmbio da OC) |

Atenção: o recebimento físico já lança o estoque. Se a mesma NF-e também for escriturada pela fila do Fiscal,
use um tipo de movimento que não movimente estoque nem gere título, ou rejeite a entrada da fila.

## Esquema

Tabelas novas: `cmp_categorias`, `cmp_triagem_checklist`, `cmp_aprovacao_votos`, `cmp_rfqs`,
`cmp_rfq_convidados`, `cmp_negociacoes`, `cmp_oc_itens`, `cmp_oc_followups`, `cmp_custos_adicionais`,
`cmp_recebimentos`, `cmp_recebimento_itens`, `cmp_notas`, `cmp_nota_itens`, `cmp_divergencias`,
`cmp_devolucoes`, `cmp_devolucao_itens`, `cmp_contratos`, `cmp_contrato_itens`, `cmp_contrato_liberacoes`,
`cmp_contrato_reajustes`, `cmp_emergenciais`, `cmp_emergencial_evidencias`, `cmp_homologacoes`,
`cmp_homologacao_documentos`, `cmp_avaliacoes`, `cmp_avaliacao_metricas`, `cmp_savings`, `cmp_saving_itens`,
`cmp_metas`, `cmp_eventos`, `cmp_compartilhadas`, `cmp_compartilhada_itens`, `cmp_compartilhada_rateios`.

Colunas novas em tabelas existentes (rodar `tools/sincronizar_esquema.py --aplicar` no banco do Docker):

- `alcadas_aprovacao`: `quorum`, `substituto_id`, `substituto_ate`.
- `requisicoes`: `prioridade`, `tipo_necessidade`, `modalidade`, `categoria_id`, `centro_custo_id`,
  `natureza_id`, `comprador_id`, `triagem`, `decisao_triagem`, `triado_por`, `triado_em`, `motivo_devolucao`,
  `alternativa_atendimento`, `consolidada_em_id`, `contrato_id`.
- `requisicao_itens`: `quantidade_atendida_estoque`, `origem_requisicao_id`.
- `cotacoes`: `rfq_id`, `rodada`, `tipo`, `situacao`, `validade`, `moeda`, `forma_pagamento`,
  `condicoes_garantia`, `arquivo_nome`, `valor_ipi`, `valor_icms`.
- `cotacao_itens`: `aliquota_ipi`, `aliquota_icms`, `frete_alocado`, `adjudicado`.
- `ordens_compra`: `confirmacao`, `confirmada_em`, `data_prometida`, `local_id`, `modalidade`, `contrato_id`,
  `moeda`, `taxa_cambio`, `valor_frete`, `valor_ipi`, `motivo_encerramento`, `titulo_na_emissao`.

OCs emitidas antes desta versão não têm itens em `cmp_oc_itens`: seguem no fluxo antigo (título na emissão).
As compras compartilhadas não criaram coluna em tabela existente: o recebimento da filial de destino usa o
`filial_id` que `cmp_recebimentos` já tinha.

## Lacunas conhecidas

- **Compra compartilhada:**
  - **Fiscal:** a NF do fornecedor é emitida para o CNPJ da compradora. Se o fornecedor entregar direto nas
    outras filiais, a nota fiscal de cada filial é tema do Fiscal; o ERP só rateia o título e o estoque.
  - **Títulos:** o rateio vale para títulos gerados na liberação da nota (fluxo de três vias). A OC com título na
    emissão (`gerar_titulo`) gera o título só na compradora.
  - **Recebimento:** a tolerância de recebimento da categoria vale para a OC inteira, não por filial.
- Envio real do convite da RFQ por e-mail e portal do fornecedor para responder a proposta: a proposta é
  registrada pelo comprador.
- A NF de devolução é informada (número/chave); a emissão fica no módulo Fiscal.
- Importação: preços (`PRECOS`), fornecedores (`FORNECEDORES`) e histórico de pedidos (`COMPRAS_HISTORICO`)
  entram pela central de importações; pedidos antigos ficam só para consulta, não viram OC.

## V10 — pacote A (suprimento)

- **Confirmação da OC (AUT-018):** parâmetro `horas_sla_confirmacao` por coligada (padrão 48 h; `GET/PUT /api/compras/parametros-confirmacao`). A rotina `v10a_cobrar_confirmacoes` cobra, no máximo uma vez por dia, a OC emitida sem resposta do fornecedor (follow-up COBRANCA, aviso ao comprador e mensagem no portal). O fornecedor propõe nova data pelo portal (`POST /portal-fornecedor/pedidos/{id}/propor-data`) e a OC só muda quando o comprador aceita (`POST /compras/ordens/{id}/propostas-data/{pid}/decidir`); a recusa exige motivo. Código: `modules/compras/confirmacao_v10.py`.
- **Reprogramação (AUT-009/F13):** reprogramar a OC recalcula as promessas em proposta e avisa donos e solicitante.
- **Fornecedor (AUT-020/F05):** scorecard mensal automático, indicador de resposta e reavaliação periódica.
- **Requisição:** coluna `origem` (ex.: `SUGESTAO:12,13`) para o rastreio inverso da reposição (AUT-016).
- **Confirmação por linha e remessas (V10-CPR-03):** `GET /compras/ordens/{id}/linhas`, `POST .../confirmacao-linhas` e `.../remessas`; ETA com fonte (estimado não é firme e não move a previsão). O **aviso de embarque** do fornecedor publica `supplier_shipment_notice` e a reação `compras_remessa_do_aviso` cria sozinha a remessa firme (fonte TRANSPORTADORA) com o saldo ainda não coberto; reprocessar não duplica. Tela: Compras > Remessas e previsão de entrega (inclui o prazo de confirmação e as datas propostas pelo fornecedor).
- **Devolução com reposição (V10-CPR-05):** autorizar abre follow-up com prazo, avisa solicitante/comprador e **recalcula o ATP das promessas** do mesmo produto/local (`inteligencia.reacoes.recalcular_por_produtos`, o mesmo recálculo do AUT-009); a data prometida ao cliente não muda sozinha.
- **Recebimento provisório sem NF (AUT-021):** `POST /compras/recebimentos/{id}/provisorio` marca a conferência; `aceitar` é recusado (422) até `POST .../nota` informar a nota, portanto sem entrada no estoque e sem lançamento financeiro. Lista: `GET /compras/recebimentos-provisorios`. Tela: Compras > Recebimentos provisórios.
- **Sourcing e piloto (V10-CPR-01/04):** `criteria_version` na RFQ invalida propostas e reconvida; piloto de fornecedor com teto e nº de OCs.

