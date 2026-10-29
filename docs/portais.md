# Portais externos — portal do cliente (e-commerce) e portal de fornecedores

Arquivos em `backend/app/modules/portal_cliente` (`models.py`, `contas.py`, `service.py`, `router.py`) e
`backend/app/modules/portal_fornecedor` (`models.py`, `service.py`, `router.py`); telas em
`frontend/src/pages/portal_externo.tsx` (base comum), `portal_cliente.tsx`, `portal_fornecedor.tsx` e `portais.tsx`
(retaguarda interna); testes em `backend/tests/test_portais.py`. Cobre as telas do Atlas ERP-0055 a ERP-0062 (portal
de fornecedores), ERP-0291 a ERP-0301 (portal do cliente e e-commerce) e o acesso externo da ERP-0290 (chamados).

O portal interno do solicitante (`/portal`, módulo `portal`) é outra coisa e não mudou.

## Identidade externa

- **Conta** (`ptl_contas`): de um parceiro (cliente ou fornecedor), não de um usuário interno. Tipo `CLIENTE` ou
  `FORNECEDOR`, e-mail único por tipo, coligada (empresa vendedora/contratante) e filial de atendimento.
- **Ciclo:** `CONVIDADO → ATIVO ⇄ BLOQUEADO`.
  - O convite é um link com token de 256 bits, válido por 7 dias. Só o SHA-256 fica no banco; o link é mostrado uma
    vez à retaguarda.
  - A ativação exige aceitar os termos e uma senha que cumpra a política de senhas do sistema.
  - Redefinir apaga a senha, derruba as sessões e emite outro convite.
  - Bloquear derruba as sessões.
  - Senha errada repetida bloqueia a conta temporariamente, pelos parâmetros da política de senhas.
- **Sessão:** usa o mesmo JWT de `app/security.py` (`emitir_token`/`ler_token`), mas com escopo `PORTAL_CLIENTE` ou
  `PORTAL_FORNECEDOR`. A sessão fica em `ptl_sessoes` (revogável, com expiração e inatividade da política).
  - As rotas internas recusam os escopos externos com 403, antes de procurar a sessão.
  - Cada portal só aceita o próprio escopo (`contas.exigir_portal`): o token interno e o do outro portal dão 403.
- **Isolamento:** toda consulta do portal filtra pelo parceiro da conta e pelas filiais da coligada da conta. Registro
  de outro parceiro responde 404. A trilha de auditoria grava a requisição como `portal-<tipo>:<e-mail>`.
- **Retaguarda:** usuários internos administram as contas em `/api/portais/contas` (convidar, alterar, bloquear,
  desbloquear, redefinir), com permissão `PTL_CONTAS`.

| Recurso | Uso |
|---|---|
| `PTL_CONTAS` | contas externas, autocadastro e alterações cadastrais (`bloquear`, `redefinir`, `aprovar`) |
| `PTL_CLIENTE` | configuração do e-commerce, cupons, pedidos do portal, devoluções e avaliações (`aprovar`, `responder`) |
| `PTL_FORNECEDOR` | documentos enviados, esclarecimentos de RFQ e ocorrências (`aprovar`, `responder`) |

## Portal do cliente (`/portal-cliente`, API `/api/portal-cliente`)

| Tela | Rota | API | Integração |
|---|---|---|---|
| Área do cliente (ERP-0291) | `/portal-cliente` | `area` | pedidos, entregas, títulos, chamados, créditos e notificações calculadas |
| Cadastro e onboarding (ERP-0292) | `/portal-cliente/cadastro`, `/cadastre-se` | `cadastro`, `cadastro/enderecos`, `cadastro/alteracoes`, `auth/cadastro` | `cadastros.mestres.salvar_endereco`; alteração fiscal aprovada grava no parceiro |
| Catálogo online (ERP-0293) | `/portal-cliente/catalogo` | `catalogo` | preço por `movimentos.service.preco_sugerido`; estoque por `estoque.service.quantidade_disponivel` |
| Produto detalhado (ERP-0294) | `/portal-cliente/catalogo/:id` | `catalogo/{id}`, `catalogo/{id}/imagem` | ficha e variantes por `mestres.ficha_produto`; frete por `logistica.service.tabelas_vigentes`/`calcular_frete` |
| Carrinho (ERP-0295) | `/portal-cliente/carrinho` | `carrinho`, `carrinho/itens`, `carrinho/cupom`, `carrinho/entrega` | tributos estimados por `fiscal.gestao.simular` |
| Checkout e pagamento (ERP-0296) | `/portal-cliente/carrinho` | `checkout`, `checkout/condicoes`, `checkout/meios`, `pagamentos/webhook/{gateway}` | pedido de venda por `movimentos.service.salvar`; crédito por `mestres.motivos_credito`; adiantamento por `financeiro.criar_titulo`; Pix e boleto por `cobranca.service`; cartão pelo gateway (`gateway.py`) |
| Meus pedidos (ERP-0297) | `/portal-cliente/pedidos` | `pedidos`, `pedidos/{id}/cancelar`, `notas`, `notas/{id}/danfe`, `notas/{id}/xml` | cancelamento por `movimentos.service.cancelar`; DANFE por `fiscal.danfe.gerar` |
| Devolução (ERP-0298) | `/portal-cliente/devolucoes` | `devolucoes`, `devolucoes/{id}/cancelar` | aprovação gera a devolução por `movimentos.service.devolver` |
| Pagamentos e faturas (ERP-0299) | `/portal-cliente/pagamentos` | `titulos`, `titulos/{id}/segunda-via`, `titulos/{id}/pix` | `cobranca.service.emitir_boleto` e `criar_cobranca_pix` |
| Minhas entregas (ERP-0300) | `/portal-cliente/entregas` | `entregas`, `entregas/{id}`, `entregas/{id}/reagendar` | leitura de ordens, paradas, eventos e POD; `logistica.service.verificar_pod` |
| Avaliações e atendimento (ERP-0301) | `/portal-cliente/avaliacoes` | `avaliacoes`, `avaliacoes/{id}/respostas` | nota baixa abre chamado por `servicos.service.abrir_chamado` |
| Portal de atendimento (ERP-0290) | `/portal-cliente/chamados` | `chamados`, `chamados/{id}/mensagens`, `chamados/{id}/solucao` | `servicos.service.abrir_chamado`, `evento`, `mover_chamado` |

### Regras

- **Preço:** a política de preço é, nesta ordem, a tabela do perfil comercial do cliente (`cad_cliente_perfil`), a
  tabela padrão do portal e o preço de venda do produto. Produto sem preço não aparece no catálogo.
- **Prazo de entrega:** o da configuração com estoque na filial do portal; sem estoque, o prazo sem estoque.
- **Carrinho:** um aberto por conta; o preço é sempre o atual.
  - O cupom é por coligada, com percentual (até 50%), validade e compra mínima, e entra como desconto por item no
    pedido.
  - O frete é a menor cotação das tabelas de frete vigentes da UF da filial até a UF de entrega.
- **Checkout:**
  - Exige aceitar os termos, uma condição aceita pelo portal e o pedido mínimo.
  - Cartão exige o token do meio de pagamento; número de cartão é recusado (o portal nunca guarda PAN nem o token).
  - O pedido nasce pelo tipo configurado (padrão: o pedido de venda com faturamento, `2.1.01`) e fica em aberto para a
    aprovação comercial.
- **Pagamento no checkout** (`pagamentos.py`):
  - `checkout/meios` diz o que a loja oferece. Sem gateway configurado, o cartão não aparece e o pedido segue com
    Pix ou boleto.
  - Pix, boleto à vista e cartão geram um **título de adiantamento do cliente** (prefixo `PTL`, origem `PORTAL`,
    `origem_id` = pedido do portal) no valor do pedido. É esse título que se cobra; o cliente o vê em Pagamentos.
  - **Pix:** com um convênio de cobrança com chave Pix (o do portal ou o primeiro ativo), sai a cobrança Pix por
    `cobranca.service.criar_cobranca_pix`, válida por 24 h. Com credencial de API no convênio, vai ao PSP pelo padrão
    do Bacen. O webhook do PSP (`/api/cobranca/pix/webhook`) baixa o título; o mesmo endToEndId não baixa duas vezes.
  - **Boleto:** condição à vista emite o boleto na hora (`cobranca.service.emitir_boleto`, vencimento em 3 dias, com
    Pix no boleto se o convênio tiver chave). Condição a prazo segue como antes: o título sai da NF e a 2ª via vem
    da cobrança.
  - Sem convênio, Pix e boleto também ficam para depois do faturamento (`status_pagamento = APOS_NF`).
  - **Cartão:** cobrança no gateway da coligada com o token, as parcelas (até o máximo configurado) e a bandeira. A
    `referencia` `PTL-<pedido>` é a chave de idempotência.
    - Aprovado: o adiantamento é baixado na conta de liquidação do gateway.
    - Em análise: o pedido nasce com o pagamento `PENDENTE`, e a confirmação vem pelo webhook.
    - Recusado: 422 com o motivo da operadora. Nada é gravado e o carrinho continua.
  - **Webhook do gateway** (`POST /api/portal-cliente/pagamentos/webhook/{gateway_id}`, público):
    - Mercado Pago confere o `x-signature` (HMAC-SHA256 de `id:<data.id>;request-id:<x-request-id>;ts:<ts>;` com o
      segredo).
    - Asaas confere o cabeçalho `asaas-access-token`.
    - Assinatura inválida ou pagamento desconhecido dá 422 sem efeito.
    - O estado é sempre relido na API do gateway. Pagamento já confirmado responde "já processado" e não baixa de
      novo; estorno no gateway marca `ESTORNADO`.
  - **Faturamento:** o adiantamento pago compensa os títulos da NF do pedido (`financeiro.compensar_adiantamento`,
    contábil adiantamento de clientes contra clientes). Isso acontece na confirmação (se a NF já existe), na rotina
    `portal_pagamentos` do agendador ou em "Conferir e compensar" (`/portais/pagamentos`).
  - **Cancelamento pelo cliente** (pedido em aberto): retira a cobrança Pix, pede a baixa do boleto e cancela o
    adiantamento. Pedido já pago não cancela pelo portal; cartão em análise espera a resposta.
  - **Antifraude:** pedido a prazo no boleto passa pelos mesmos motivos de bloqueio de crédito do ERP. Entrega em UF
    diferente da do cadastro também conta. Se houver motivo, o pedido vai para `REVISAO` (visível em
    `/portais/ecommerce`), mas não é barrado.
- **Pedidos:** o cliente vê os pedidos de venda dele (do portal ou do ERP).
  - Pagamento vem dos títulos das NFs geradas: `EM_ABERTO`, `PARCIAL`, `VENCIDO`, `PAGO`.
  - Entrega vem das paradas de entrega das NFs: `AGUARDANDO_FATURAMENTO`, `AGUARDANDO_EXPEDICAO`, `PROGRAMADA`,
    `EM_TRANSITO`, `ENTREGUE`.
  - Cancelamento só com o pedido em aberto (antes da aprovação).
- **Notas:** NF de saída concluída do cliente, com DANFE e XML.
- **2ª via:** devolve o boleto ativo; sem boleto, emite pelo convênio do portal (ou o primeiro convênio ativo da
  coligada). Título vencido segue a regra da cobrança: prorrogar antes.
- **Devolução:**
  - Até N dias da NF (configuração, padrão 30), por item.
  - A quantidade não passa do saldo vendido menos o já devolvido e o que está em análise.
  - A retaguarda inspeciona item a item; os itens aprovados geram a devolução de venda (estoque e fiscal). Recusa total
    exige parecer.
- **Entregas:** reagendar só com a ordem ainda aberta e a parada pendente. O pedido vira chamado para a logística; o
  portal não altera a ordem.
- **Chamados (ERP-0290):**
  - O cliente abre pelo canal `PORTAL`, com o mesmo SLA, e vê os eventos, exceto escalonamentos internos.
  - Responder um chamado que aguarda o cliente o devolve ao atendimento.
  - Em chamado resolvido, o cliente confirma (encerra) ou reabre com motivo.
- **Avaliação:**
  - Uma por pedido ou chamado; chamado só depois de resolvido.
  - Nota ≤ 2 exige comentário. Com categoria de problema, abre chamado de prioridade alta.
- **Autocadastro:**
  - A página pública valida CPF/CNPJ e aceite dos termos, e recusa um segundo cadastro em análise.
  - A retaguarda aprova: cria o parceiro cliente (ou reaproveita pelo CPF/CNPJ) e a conta com convite.
- **Alterações cadastrais:**
  - Contato (e-mail, telefone) e consentimento de marketing valem na hora.
  - Nome/razão, IE e endereço fiscal vão para `ptl_alteracoes_cadastro` e só valem aprovados (IE conferida pela UF).
  - Uma alteração pendente por parceiro.

## Portal de fornecedores (`/portal-fornecedor`, API `/api/portal-fornecedor`)

O Compras é de outra frente: o portal **não escreve** nas tabelas dele, só chama as funções existentes.

| Tela | Rota | API | Integração |
|---|---|---|---|
| Cadastro e onboarding (ERP-0055) | `/portal-fornecedor/cadastro` | `cadastro`, `cadastro/alteracoes`, `documentos` | documento aprovado entra em `cad_fornecedor_documentos`; homologação lida de `cad_fornecedor_homologacao` e `cmp_homologacoes` |
| RFQs recebidas (ERP-0056) | `/portal-fornecedor/rfqs` | `rfqs`, `rfqs/{id}`, `rfqs/{id}/declinar`, `rfqs/{id}/esclarecimentos` | `compras.sourcing.declinar` |
| Enviar proposta (ERP-0057) | `/portal-fornecedor/rfqs` | `rfqs/{id}/proposta` | `compras.sourcing.registrar_proposta` |
| Pedidos recebidos (ERP-0058) | `/portal-fornecedor/pedidos` | `pedidos`, `pedidos/{id}`, `pedidos/{id}/confirmar` | `compras.execucao.confirmar` |
| Confirmar entrega (ERP-0059) | `/portal-fornecedor/pedidos` | `pedidos/{id}/embarques` | `compras.execucao.registrar_followup` |
| Documentos e NF-e (ERP-0060) | `/portal-fornecedor/notas` | `notas`, `notas/{id}/xml`, `notas/{id}/danfe` | `compras.execucao.registrar_nota` (três vias) |
| Ocorrências (ERP-0061) | `/portal-fornecedor/ocorrencias` | `ocorrencias`, `ocorrencias/{id}/mensagens` | `execucao.registrar_followup` na OC em aberto |
| Consulta de pagamentos (ERP-0062) | `/portal-fornecedor/pagamentos` | `pagamentos` | leitura de títulos a pagar, baixas, nota e OC de origem |

### Regras

- **RFQ:** o fornecedor vê as RFQs em que foi convidado (fora de rascunho) nas filiais da coligada da conta.
  - A proposta passa pela mesma validação da proposta digitada no Compras: RFQ enviada, prazo, moeda, validade, todos
    os itens e uma proposta por rodada.
  - O desconto (%) é aplicado ao preço unitário antes do registro.
  - Esclarecimentos ficam em `ptl_mensagens`; a retaguarda responde em `/portais/fornecedores`.
- **OC:** confirmação exige a data prometida; recusa exige motivo (regra do Compras).
- **Aviso de embarque:**
  - Só com a OC confirmada e em aberto.
  - A expedição não pode ser futura nem anterior à OC, e a chegada não pode ser antes da expedição.
  - As chaves de CT-e e NF-e são validadas; a NF-e tem de ser do CNPJ do fornecedor.
  - A quantidade de volumes e o peso precisam fechar com os volumes detalhados (tolerância de 0,5 kg).
  - O aviso vira follow-up da OC; se a previsão mudar, é reprogramação, e a data prometida passa a ser a nova.
- **Nota:** chave, número, série, emissão, itens da OC e total entram na conferência em três vias do Compras
  (duplicidade, CNPJ da chave e total são regras de lá). XML e DANFE enviados ficam guardados em
  `ptl_notas_enviadas`. A situação de integração é a situação da nota no Compras.
- **Ocorrência:** atraso exige a nova data e reprograma a OC. As demais registram contato no follow-up (OC em
  aberto). A retaguarda conversa e resolve.
- **Cadastro:**
  - Contato, segmento, representante, declaração de conflito (com descrição, se houver) e aceite do NDA valem na hora.
  - Razão social, IE e dados bancários só por alteração aprovada (proteção contra troca de conta). A conta e o Pix
    aparecem mascarados.
- **Documentos:** até 5 MB, com SHA-256; documento vencido ou com emissão futura é recusado. Aprovado na retaguarda,
  vira documento do cadastro do fornecedor com o arquivo.
- **Pagamentos:** títulos a pagar do fornecedor, com nota/OC de origem, valor pago e baixas. O aviso de bloqueio vem
  do bloqueio de pagamento da homologação ou da nota em divergência.

## Retaguarda (`/portais/...`, menu "Portais externos")

- `/portais/contas`: contas dos portais, com convite, bloqueio e redefinição.
- `/portais/cadastros`: autocadastros e alterações cadastrais.
- `/portais/ecommerce`: configuração (filial, tipo do pedido, tabela padrão, convênio, condições, pedido mínimo,
  prazos), cupons e pedidos do portal com o antifraude.
- `/portais/pagamentos` (`PTL_PAGAMENTOS`): gateway de cartão e pagamentos do checkout.
  - Gateway: provedor `MERCADO_PAGO` ou `ASAAS`, ambiente, URL base (padrão: `https://api.mercadopago.com` e
    `https://api-sandbox.asaas.com/v3`), chave pública, access token e segredo do webhook (cifrados, nunca voltam),
    conta de liquidação e parcelas máximas. A tela mostra a URL do webhook a cadastrar no gateway.
  - Pagamentos: lista com situação, compensação na NF e a ação "Conferir e compensar".
- `/portais/devolucoes`: inspeção e decisão das devoluções.
- `/portais/avaliacoes`: respostas às avaliações.
- `/portais/fornecedores`: documentos, esclarecimentos de RFQ e ocorrências.

## Tabelas (prefixo `ptl_`)

- `contas`, `sessoes`, `alteracoes_cadastro`;
- `config`, `pre_cadastros`, `cupons`;
- `carrinhos`, `carrinho_itens`, `pedidos`;
- `devolucoes`, `devolucao_itens`;
- `avaliacoes`, `avaliacao_respostas`;
- `fornecedor_perfis`, `documentos`, `mensagens`;
- `avisos_embarque`, `aviso_volumes`, `notas_enviadas`, `ocorrencias`;
- `gateways`, `pagamentos` (checkout, ERP-0296).

Nenhuma coluna nova em tabela existente. A cobrança aceita agora o parâmetro `aceita_adiantamento` em
`emitir_boleto` e `criar_cobranca_pix`; ele só é usado pelo checkout.

## Lacunas conhecidas

- **Gateway de cartão:** exige uma conta Mercado Pago ou Asaas, com credenciais de teste para o sandbox e de produção
  depois da homologação. Cadastre o access token, o segredo do webhook e a URL do webhook no painel do gateway.
  - **Tokenização:** a tela de checkout recebe o token pronto. O SDK do gateway (MercadoPago.js ou a tokenização do
    Asaas) não está embutido no portal.
  - **Taxas e repasse:** a baixa entra pelo valor bruto na conta de liquidação. A taxa do gateway e o repasse
    entram pela conciliação.
  - **Estorno e chargeback:** marcam o pagamento como `ESTORNADO`, mas a devolução do adiantamento é manual.
  - **Captura:** não há pré-autorização com captura posterior.
- **Pagamento antecipado cancelado pela retaguarda:** cancelar o pedido em `movimentos` não cancela o adiantamento do
  checkout; trate-o no financeiro.
- **Antifraude:** só as regras de crédito do ERP e a divergência de UF; não há serviço externo de score.
- **Reembolso da devolução:** a devolução gera o movimento de devolução de venda (estoque e fiscal). O crédito, estorno
  ou troca preferido pelo cliente segue manual no financeiro.
- **Reagendamento de entrega:** chega à logística como chamado; o portal não altera a ordem de transporte (o módulo
  `logistica` é de outra frente).
- **Notificações:** são calculadas na leitura da área do cliente. Não há envio de e-mail, SMS ou push, e o link do
  convite é entregue pela retaguarda.
- **Proposta por item:** o prazo de entrega é da proposta inteira (o Compras não tem prazo por item).
- **NF-e do fornecedor:** os itens são informados no portal. O XML enviado é guardado, mas não entra na fila de
  entradas do Fiscal nem é lido automaticamente; o DANFE é o PDF do próprio fornecedor.
- **Arquivos de fotos** (devolução, ocorrência): só URLs; não há upload de imagem nessas telas.
- **Autocadastro de fornecedor:** não há. A retaguarda convida o fornecedor já cadastrado.
