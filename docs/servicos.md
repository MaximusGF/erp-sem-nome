# Serviços e assistência técnica — chamados, OS, agenda, garantia e faturamento

Arquivos em `backend/app/modules/servicos` (`models.py`, `service.py`, `router.py`); tela em
`frontend/src/pages/servicos.tsx`; testes em `backend/tests/test_servicos.py`. Cobre as telas do Atlas ERP-0279 a
ERP-0290 (a ERP-0286, aceite, já existia na formalização; aqui o aceite também fecha a OS).

Fluxo: chamado (SLA por prioridade) → triagem técnica → orçamento ou OS em garantia → agenda do técnico → execução
com checklist e consumo de peças → aceite do cliente (gera a garantia) → faturamento (NFS-e ou recibo).

| Tela | Menu | API (`/api/servicos/...`) | Permissão |
|---|---|---|---|
| Catálogo de serviços (ERP-0279) | Serviços → Catálogo de serviços | `catalogo`, `checklists` | `SRV_CATALOGO` |
| Chamados de assistência (ERP-0280) | Serviços → Chamados (kanban) | `chamados`, `chamados/kanban`, `chamados/{id}/mover`, `chamados/{id}/eventos` | `SRV_CHAMADOS` |
| Triagem técnica (ERP-0281) | Serviços → Triagem técnica | `triagens`, `triagens/{id}/concluir` | `SRV_CHAMADOS` |
| Orçamento de serviços (ERP-0282) | Serviços → Orçamentos de serviço | `orcamentos` (`enviar`, `aprovar`, `reprovar`, `cancelar`) | `SRV_ORCAMENTOS` |
| Ordem de serviço (ERP-0283) | Serviços → Ordens de serviço (kanban) | `ordens` (`agendar`, `iniciar`, `atividades/{id}`, `consumir`, `devolver-material`, `aceitar`, `cancelar`) | `SRV_ORDENS` |
| Agenda de técnicos (ERP-0284) | Serviços → Agenda de técnicos | `tecnicos`, `tecnicos/{id}/disponibilidade`, `visitas`, `visitas/{id}/cancelar` | `SRV_AGENDA` |
| Execução e checklist (ERP-0285) | Serviços → Execução e checklist | `execucoes`, `execucoes/{id}/concluir` | `SRV_ORDENS` |
| Faturamento de serviços (ERP-0287) | Serviços → Faturamento de serviços | `faturamentos`, `faturamentos/pendentes`, `faturamentos/{id}/emitir`, `faturamentos/{id}/cancelar` | `SRV_FATURAMENTO` |
| Garantias de serviços (ERP-0288) | Serviços → Garantias | `garantias`, `garantias/elegibilidade`, `garantias/{id}/ocorrencias`, `.../decidir`, `garantias/{id}/cancelar` | `SRV_GARANTIAS` |
| SLA e escalonamento (ERP-0289) | Serviços → SLA e escalonamento | `sla/politicas`, `sla/painel`, `sla/verificar`, `sla/simular`, `chamados/{id}/escalonar` | `SRV_SLA` |
| Portal atendimento cliente (ERP-0290) | Serviços → Portal de atendimento (visão do atendimento); acesso do cliente em `/portal-cliente/chamados` | `portal/{cliente_id}`, `portal/{cliente_id}/chamados`; externo: `/api/portal-cliente/chamados` | `SRV_PORTAL`; externo: conta do portal do cliente |

Tabelas (prefixo `srv_`): `catalogo`, `catalogo_componentes`, `checklists`, `sla_politicas`, `chamados`,
`chamado_eventos`, `escalonamentos`, `triagens`, `triagem_criterios`, `orcamentos`, `orcamento_itens`, `tecnicos`,
`visitas`, `ordens`, `os_atividades`, `os_materiais`, `execucoes`, `execucao_itens`, `faturamentos`,
`faturamento_itens`, `garantias`, `garantia_ocorrencias`.

## Regras

- **Catálogo:** código único por coligada; categoria controlada; cTribNac com 6 dígitos (LC 116), NBS com 9; ISS
  entre 2% e 5%. Componentes de material (custo do produto) e mão de obra; o preço base não pode ficar abaixo do
  custo dos componentes. Serviço já usado em chamado, orçamento ou OS não se exclui: inative.
- **Checklist configurável:** critérios OK/NOK ou medição com faixa (mínimo/máximo e unidade), obrigatoriedade e
  evidência exigida por item. O serviço do catálogo aponta o checklist padrão.
- **SLA:** política por coligada, opcionalmente de um cliente (contrato). Uma regra por prioridade (crítica, alta,
  média, baixa), com primeira resposta ≤ resolução e prioridade mais alta nunca com prazo maior que a mais baixa.
  - Prazos em horas úteis: expediente da política e dias úteis da filial pelo calendário corporativo
    (`corporativo.service.nao_uteis`: fins de semana, feriados nacionais, estaduais, municipais e da filial).
    A política 24×7 conta horas corridas.
  - Sem política, vale o padrão: crítica 1/8 h, alta 4/16 h, média 8/40 h, baixa 16/80 h, 08–18 h em dias úteis.
  - O relógio para enquanto o chamado aguarda o cliente; ao retomar, a pausa (em horas úteis) empurra o prazo de
    resolução.
  - Escalonamento: níveis com percentual crescente do prazo de resolução consumido. `sla/verificar` escala cada
    chamado aberto ao maior nível atingido, uma vez por nível, com evento no chamado; escalonamento manual sobe um
    nível com motivo.
- **Chamados:** número por filial; cliente da coligada; nota fiscal de origem precisa ser venda concluída do mesmo
  cliente e conter o produto informado; formalização (assistência da venda IJP) do mesmo cliente. Abertura retroativa
  até 30 dias.
  - Kanban: `ABERTO → EM_TRIAGEM → EM_ATENDIMENTO ⇄ AGUARDANDO_CLIENTE → RESOLVIDO → ENCERRADO`, cancelamento em
    aberto/triagem/aguardando; reabertura de resolvido volta para atendimento. Transição fora do mapa dá 422.
  - Resolver ou cancelar exige texto e nenhuma OS em aberto. Sair de `ABERTO` ou registrar resposta marca a primeira
    resposta.
- **Triagem:** critérios (padrão: produto identificado, prazo de garantia, mau uso, peças disponíveis) com resultado
  obrigatório antes de concluir. Elegibilidade de garantia: garantia vigente do cliente por série, produto ou serviço;
  ou garantia legal de 90 dias (CDC, art. 26) a partir da NF de origem.
  - Garantia: exige elegibilidade e nenhum mau uso; gera OS `GARANTIA` sem cobrança e ocorrência coberta na garantia.
  - Orçamento: gera o orçamento com o serviço do chamado e as peças; o chamado aguarda o cliente (SLA pausado).
  - Improcedente: exige justificativa e resolve o chamado.
- **Orçamento:** itens de serviço (preço do catálogo, horas pela unidade de cobrança) e de material (preço de venda);
  desconto até o subtotal; ISS estimado pelos serviços, proporcional ao desconto. Rascunho → enviado (validade futura)
  → aprovado (gera a OS com atividades e materiais; o chamado volta ao atendimento) ou reprovado com motivo. Aprovar
  depois da validade dá 422.
- **Ordem de serviço:** tipos avulsa, contrato, orçamento e garantia; local de estoque da filial.
  - Agendar confere a disponibilidade dos materiais no local (`estoque.quantidade_disponivel`) e cria a visita do
    técnico; reagendar cancela a visita anterior.
  - Iniciar abre a execução com o checklist; apontamento de horas por atividade.
  - Consumo de peças: `estoque.saida` pelo custo médio; devolução de peça não aplicada: `estoque.entrada` pelo custo
    do consumo, limitada ao consumido líquido.
  - Aceite: responsável e assinatura do cliente; cria a garantia pelo prazo do serviço (se > 0 e fora de garantia) e
    resolve o chamado. OS em garantia encerra no aceite.
  - Cancelamento: com motivo, devolve ao estoque tudo o que foi consumido e cancela as visitas.
- **Agenda de técnicos:** visita dentro da jornada, no mesmo dia, com deslocamento antes do início também dentro da
  jornada; dia útil da filial (fim de semana só para quem atende); UF na região do técnico; categoria do serviço nas
  habilidades; sem sobreposição com outra visita agendada, considerando o deslocamento das duas. A disponibilidade
  mostra as janelas livres do dia.
- **Execução e checklist:** chegada e saída (saída depois), procedimentos obrigatórios; medição fora da faixa reprova o
  item automaticamente; item obrigatório pendente, sem evidência exigida ou reprovado impede concluir. As horas da
  execução são rateadas nas atividades sem apontamento.
- **Faturamento:** só OS aceita e fora de garantia, uma vez por OS (enquanto não cancelado).
  - Itens: do orçamento aprovado (com o desconto) ou das atividades (hora realizada × preço, ou quantidade × preço) e
    dos materiais cobráveis consumidos.
  - Município do ISS: o do cliente em instalação/montagem (LC 116, art. 3º), senão o da filial.
  - Retenções sugeridas para tomador PJ: IRRF 1,5% e PIS/COFINS/CSLL 4,65%, cada grupo dispensado abaixo de R$ 10;
    INSS 11% na cessão de mão de obra; ISS retido conforme o catálogo. Ajustáveis no rascunho.
  - NFS-e: `fiscal.documentos_service.criar_nfse` e `emitir_nfse` — o título a receber nasce na autorização, pelo
    Fiscal. Rejeição deixa o faturamento `REJEITADO` para nova tentativa.
  - Recibo: exige condição de pagamento; `financeiro.service.gerar_titulos` gera as parcelas (origem `SERVICOS`).
  - Cancelamento (justificativa ≥ 15 caracteres): NFS-e pelo evento de cancelamento do Fiscal; recibo cancela os
    títulos sem baixa e estorna a contabilização. A OS volta a `ACEITA`.
- **Garantias:** criadas no aceite ou manualmente (serviço ou produto, cobertura obrigatória). Situação calculada:
  futura, vigente, expirada, cancelada. Ocorrência fora da vigência já nasce não coberta; cobrir ocorrência de
  garantia expirada dá 422; negar exige justificativa; cancelar exige decidir as ocorrências em análise.
- **Portal:** visão por cliente com chamados, garantias vigentes, visitas futuras e títulos a receber em aberto da
  filial; abre chamado pelo canal `PORTAL` com o mesmo SLA.
- **Acesso externo do cliente (ERP-0290):** pelo portal do cliente (`docs/portais.md`), o cliente entra com a conta
  externa (escopo `PORTAL_CLIENTE`) e:
  - abre chamado pelo `service.abrir_chamado` (canal `PORTAL`, filial da conta);
  - vê só os próprios chamados e os eventos, exceto escalonamentos;
  - responde: o evento vai com o nome do cliente e, se o chamado aguardava o cliente, volta ao atendimento
    (`mover_chamado`);
  - confirma a solução (encerra) ou reabre com motivo quando o chamado está resolvido.

  Avaliação com nota baixa e pedido de reagendamento de entrega também abrem chamado por aqui.

## Lacunas

- Portal do cliente: o login externo está no portal do cliente (`docs/portais.md`). Avisos por e-mail ou SMS ao
  cliente sobre o chamado ainda não existem; o cliente acompanha pelo portal.
- Retenções são sugestão parametrizada no código; não usam as regras de retenção do Fiscal (que são para pagamentos).
- Assinatura do aceite é texto/imagem informada, sem certificado digital.
- A verificação de SLA é sob demanda (`sla/verificar`); falta agendar a rotina no agendador.

## V10 (pacote C2): assistência técnica, pós-venda e promessas

Para o usuário:

- **Chamado**: escolha o motivo (catálogo fixo) e use "Buscar pela série" para preencher cliente, produto e nota
  (garantia, passaporte do produto ou chamado anterior). Abaixo aparecem as soluções que já resolveram o mesmo produto.
  Chamado do mesmo item/série em até 90 dias nasce **reincidente**, ligado ao anterior, e a triagem mostra o histórico.
  Reabrir um chamado resolvido conta como reabertura.
- **Pré-visita** (OS > "Pré-visita, agenda, kit e relatório"): serviço marcado com "Exige pré-visita" só agenda com a
  última versão aprovada (acesso, elevador, cliente presente, obra apta). "Não" exige descrever a pendência; cada
  registro é uma versão.
- **Agenda sugerida**: lista técnicos aptos (habilidade, região, jornada, sem conflito) e janelas livres nos próximos dias;
  "Agendar" aplica a janela.
- **Kit**: OS de garantia/orçamento aprovado reserva as peças sozinha (a reserva some do disponível para outras OS) e a
  falta vira requisição de compra no Compras. Técnico com local de estoque (veículo) retira o kit; o consumo baixa do kit;
  **o aceite recusa enquanto o kit tiver saldo** (consuma ou devolva). Troca de peça exige motivo e fica na conciliação.
- **Relatório da OS**: rascunho montado do que já foi registrado; o técnico revisa e salva (versões) e baixa o PDF.
  A voz hoje é simulada (provedor de fala não contratado).
- **Campo sem rede**: a entrada fica na fila do aparelho e é reenviada quando a rede volta, sem duplicar (chave por ação).
- **Pós-venda** (Serviços > Pós-venda e planejamento): pesquisa de satisfação (nasce no aceite; nota 1 ou 2 exige comentário
  e vira evento no chamado), indicador de reincidência e as tarefas de planejamento abertas pela liberação técnica da
  Engenharia (uma para Serviços e uma para Logística).

Para quem desenvolve:

- Código novo em `backend/app/modules/servicos/v10.py` (chamado), `v10_os.py` (OS) e `reacoes.py` (liberação técnica).
- Tabelas novas: `srv_previsitas`, `srv_pesquisas_satisfacao`, `srv_relatorios_os`, `srv_tarefas_liberacao`,
  `srv_acoes_offline`. Colunas novas: `srv_chamados` (motivo_codigo, reincidente, chamado_anterior_id, reaberturas),
  `srv_catalogo.exige_previsita`, `srv_tecnicos.local_id`, `srv_ordens.requisicao_falta_id`, `srv_os_materiais`
  (quantidade_kit, quantidade_retirada_kit, substitui_produto_id, motivo_substituicao).
- Reserva do kit: `est_reservas` com `origem_tipo=SERVICO_OS` e `documento_id` da OS; `disponibilidade_materiais` soma a
  reserva da própria OS; `consumir` baixa primeiro o kit e depois o local da OS consumindo a reserva; `cancelar_os`
  devolve o kit e libera a reserva.
- Regra de negócio alterada (pedida pelo item V10-SER-04): `aceitar_os` recusa se algum material ainda tem saldo no kit.
- Fila offline: `frontend/src/filaOffline.ts` (IndexedDB) e `public/sw-campo.js` (escopo `/servicos/campo`); o servidor
  executa cada `chave` uma vez em `POST /servicos/ordens/{id}/acoes-offline`.
- Limites: transcrição de voz real, mapa/distância real para o deslocamento e envio de e-mail da pesquisa dependem de
  contratação; hoje a pesquisa é respondida pela equipe interna e o deslocamento é o padrão do técnico.
- A rotina de SLA continua sob demanda (não alterada aqui).

### V10 (pacote C2): promessas de entrega e riscos de prazo (IJP Intelligence)

- **Riscos de prazo na rotina** (`detectar_riscos`, diária): além do prazo vencido, entra o sinal "vence em 3 dias". O risco
  nasce uma vez por compromisso (`chave_deteccao`) e o executor e o responsável comercial do dossiê recebem o aviso no sino.
- **Promessa viva** (`recalcular_promessas`, diária): recalcula as promessas já prometidas e ainda em aberto; guarda a foto
  de cada versão (`int_promessas_versoes`, `GET /inteligencia/promessas/{id}/versoes`); quando a nova estimativa passa da data
  prometida (por exemplo, a OC atrasou) abre risco de SUPRIMENTO uma única vez e avisa o vendedor. A data prometida
  nunca muda sozinha.
- **Aviso de mudança de prazo ao cliente**: ao aprovar uma nova data prometida (com o motivo digitado na tela), se já havia
  data, grava o comunicado (`int_comunicados_prazo`, canais PORTAL e EMAIL registrados, sem envio real de e-mail). No portal do cliente,
  "Prazos prometidos" mostra os marcos por item com a origem da informação e pede ciência: Estou ciente, Concordo ou
  Não concordo (esta exige comentário e avisa o vendedor). A tela da Inteligência lista os avisos e as respostas.
- Falta contratar: servidor de e-mail/WhatsApp para o envio real do aviso.
