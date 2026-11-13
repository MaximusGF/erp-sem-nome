# Logística e transportes — frete, ordens, roteiros, romaneio, rastreio, POD e custos

Arquivos em `backend/app/modules/logistica` (`models.py`, `service.py`, `router.py`); tela em
`frontend/src/pages/logistica.tsx`; testes em `backend/tests/test_logistica.py`. Cobre as telas do Atlas ERP-0080 a
ERP-0091.

Fluxo: tabela de frete → contratação cotada e contratada → ordem de transporte com as NF/pedidos (paradas) →
roteirização ou consolidação (opcionais) → romaneio conferido → despacho → rastreio e ocorrências → comprovante de
entrega (POD) → custo do frete (CT-e) conferido, rateado e provisionado a pagar → indicadores.

| Tela | Menu | API (`/api/logistica/...`) | Permissão |
|---|---|---|---|
| Painel logístico (ERP-0080) | Logística → Painel logístico | `GET painel` | `LOG_INDICADORES` |
| Contratação de frete (ERP-0081) | Logística → Contratação de frete | `tabelas-frete` (`simular`), `contratacoes` (`cotar`, `cotacoes`, `contratar`, `cancelar`) | `LOG_FRETES` |
| Ordens de transporte (ERP-0082) | Logística → Ordens de transporte | `ordens` (`documentos`, `paradas/{id}`, `sequencia`, `documentos-fiscais`, `despachar`, `cancelar`), `saldo-entrega/{movimento}` | `LOG_TRANSPORTES` |
| Roteirização (ERP-0083) | Logística → Roteirização | `roteiros` (`otimizar`, `aprovar`, `gerar-ordem`, `cancelar`) | `LOG_TRANSPORTES` |
| Romaneio de carga (ERP-0084) | Logística → Romaneio de carga | `romaneios` (`conferir`, `fechar`, `expedir`, `cancelar`) | `LOG_TRANSPORTES` |
| Rastreamento de cargas (ERP-0085) | Logística → Rastreamento de cargas | `GET rastreamento?codigo=`, `ordens/{id}/eventos` | `LOG_TRANSPORTES` |
| Containers (ERP-0086) | Logística → Containers | `containers` (`cargas`, `status`, `eventos`) | `LOG_CONTAINERS` |
| Consolidação de cargas (ERP-0087) | Logística → Consolidação de cargas | `consolidacoes` (`pedidos`, `fechar`, `programar`, `cancelar`) | `LOG_TRANSPORTES` |
| Ocorrências de transporte (ERP-0088) | Logística → Ocorrências de transporte | `ocorrencias` (`acoes`, `acoes/{id}/concluir`, `resolver`, `cancelar`) | `LOG_ENTREGAS` |
| Comprovante de entrega POD (ERP-0089) | Logística → Comprovantes de entrega | `entregas`, `paradas/{id}/comprovante`, `comprovantes`, `comprovantes/{id}/verificar` | `LOG_ENTREGAS` |
| Fretes e custos logísticos (ERP-0090) | Logística → Fretes e custos | `custos` (`aprovar`, `cancelar`) | `LOG_CUSTOS` |
| Indicadores de entrega (ERP-0091) | Logística → Indicadores de entrega | `GET indicadores?inicio&fim&transportadora_id&canal` | `LOG_INDICADORES` |

Tabelas (prefixo `log_`): `tabelas_frete`, `tabela_faixas`, `contratacoes`, `cotacoes`, `ordens`, `paradas`,
`entrega_itens`, `eventos`, `comprovantes`, `roteiros`, `roteiro_paradas`, `romaneios`, `volumes`, `containers`,
`container_cargas`, `consolidacoes`, `consolidacao_itens`, `ocorrencias`, `ocorrencia_acoes`, `custos`,
`custo_rateios`.

Integrações (sempre pelo serviço ou leitura do outro módulo): pedidos/NF de venda e ordens de compra (`movimentos`,
leitura), CT-e e MDF-e (`fiscal`, leitura do documento próprio ou chave do documento da transportadora), dias úteis
(`corporativo.service.nao_uteis`), títulos (`financeiro.service.criar_titulo`, cancelamento por
`cancelar_titulos_da_origem` e estorno contábil por `contabil.service.estornar_origem`).

## Regras

- **Tabela de frete:** por transportadora (fornecedor ativo), modal, UF de origem/destino (vazio = qualquer) e
  vigência. Faixas de peso crescentes, valor nunca menor que o da faixa anterior.
  - Peso taxado = maior entre o real e o cubado (m³ × fator de cubagem, padrão 300 kg/m³).
  - Frete peso pela faixa; acima da última, excedente por kg.
  - Soma ad valorem e GRIS (% do valor da mercadoria), pedágio por fração de 100 kg e valor por km.
  - Respeita o frete mínimo (componente "complemento mínimo").
- **Contratação:** fracionada ou aérea exige volume; carga perigosa ou acima de R$ 50.000,00 exige seguro com apólice.
  - Cotar refaz as cotações de todas as tabelas vigentes na data de coleta; sem tabela, só cotação manual.
  - Contratar fora do menor preço exige justificativa. A data prevista soma o prazo em dias úteis da filial.
  - Alterar os dados descarta as cotações por tabela. Cancelar exige que não haja ordem ativa.
- **Ordem de transporte:** nasce da contratação (transportadora, frete previsto e prazo) ou avulsa (frota própria).
  Código de rastreio único. Placa no padrão antigo ou Mercosul; CPF do motorista validado.
  - Paradas a partir de NF/pedido de venda da filial, com destinatário e endereço do cliente, peso pelo peso bruto
    do produto e valor proporcional.
  - **Saldo a entregar por item** = quantidade − devolvida − comprometida (pendente em ordem ativa conta inteiro;
    entregue conta o aceito). Entrega parcial: informa-se a quantidade por item, limitada ao saldo; o recusado ou
    avariado no POD volta ao saldo.
  - Despachar exige entregas, veículo e motorista, peso dentro da capacidade, romaneio conferido (se houver) e, com
    frota própria e destino em outra UF, MDF-e vinculado. Gera o evento de saída.
  - CT-e/MDF-e: o documento próprio precisa estar autorizado na mesma filial; a chave de terceiro é validada
    (44 dígitos, modelo 57/58, dígito verificador).
  - Só ordem aberta é cancelada (libera o saldo e cancela o romaneio).
- **Roteirização:** paradas a partir dos pedidos, com coordenadas, janela e volume; peso pelo saldo a entregar.
  - Peso e volume não podem passar da capacidade do veículo.
  - Sequência pelo vizinho mais próximo com janelas: a cada passo, entre as paradas atendíveis dentro da janela, a de
    início de atendimento mais cedo; sem nenhuma viável, a mais próxima, marcada fora da janela. Distância por
    haversine × 1,3; tempo pela velocidade média mais o tempo por parada; retorno ao CD opcional.
  - Aprovar com parada fora da janela exige justificativa. A ordem gerada mantém a sequência.
- **Romaneio:** um ativo por ordem aberta; volumes etiquetados por parada. Conferência por etiqueta (bipagem), sem
  repetição. Fechar exige todos os volumes conferidos, conferente, assinatura e lacre. Expedir despacha a ordem.
- **Rastreamento:** eventos em ordem cronológica, sem data futura, só para ordem em trânsito; a entrega só é
  registrada pelo POD. Atualiza última posição e previsão de chegada.
- **Containers:** código ISO 6346 com dígito verificador; capacidade padrão pelo tipo (20DC, 40DC, 40HC, 20RF, 40RF);
  ETA não anterior ao ETD.
  - Carga (OC do mesmo fornecedor, SKU, peso pelo cadastro) só em container planejado e dentro da capacidade de peso
    e volume; ocupação percentual calculada.
  - Ciclo planejado → embarcado (com carga) → em trânsito → no porto → liberado (exige DI/DUIMP) → recebido; cada
    passo grava evento de tracking.
- **Consolidação:** pedidos com o mesmo destino (UF e cidade), dentro da capacidade; pelo menos dois pedidos para
  fechar. O custo total é rateado por peso, valor ou volume (sobra de centavos no maior). Programar gera a ordem com as
  quantidades consolidadas.
- **Ocorrências:** só para ordem despachada; avaria exige foto. Impacto em horas empurra a previsão da ordem e das
  entregas pendentes e grava evento. Ações com responsável e prazo; resolver exige solução e todas as ações
  concluídas. Prejuízo com cobrança da transportadora gera título a receber contra ela (origem `LOGISTICA`).
- **Comprovante (POD):** só para entrega pendente em ordem em trânsito; data entre a saída e agora.
  - Recebedor com CPF/CNPJ válido; assinatura desenhada ou imagem do canhoto obrigatória.
  - Geolocalização só com consentimento do recebedor (LGPD).
  - Conferência por item: entregue até o programado, aceito até o entregue; aceitar menos que o programado exige
    ocorrência ou ressalva. Situação: entregue, entregue parcial ou recusada; com todas as entregas finalizadas, a ordem
    conclui (entregue ou entregue parcial).
  - Selo: SHA-256 do conteúdo (itens, recebedor, datas, hash das imagens) e HMAC com a chave do servidor; o
    comprovante não é alterado e `verificar` recalcula o selo.
- **Custo do frete:** CT-e da transportadora da ordem (chave validada, sem duplicidade entre custos ativos), vinculado
  a ordem ou consolidação. Total = frete + ad valorem + pedágio + seguro + despesa adicional.
  - Divergência contra o previsto (contratação ou consolidação); acima da tolerância exige justificativa e outro
    aprovador (quem lançou não aprova).
  - Rateio entre os pedidos da ordem por peso ou valor.
  - Aprovar gera o título a pagar com natureza e centro de custo. Cancelar só sem baixa: cancela o título e estorna a
    contabilização.
- **Indicadores:** entregas com previsão no período (filtro por transportadora e canal frota própria/terceiros):
  finalizadas, no prazo (entregue até a previsão), OTIF (no prazo e completa), avarias, devoluções/parciais, custo de
  frete do período e custo por kg entregue; séries mensais e ranking por transportadora. Período até 24 meses.
- **Painel:** entregas programadas e atrasadas, containers embarcados/em trânsito/no porto, OTIF e custo do mês,
  ocorrências abertas e lista das atrasadas.

## Transportadoras, rotas e trânsito (claude-1 — fechamento)

Arquivos `models_rotas.py`, `rotas.py` e `router_rotas.py`; tela `/logistica/rotas` (`frontend/src/pages/logistica_rotas.tsx`);
permissão `LOG_ROTAS`; testes em `backend/tests/test_logistica_rotas.py`.

| API (`/api/logistica/...`) | O que faz |
|---|---|
| `transportadoras` (GET, POST, PUT `{id}`) | Cadastro logístico da transportadora (o parceiro fornecedor): RNTRC (obrigatório no rodoviário), modais, apólice e validade do seguro, ativa |
| `rotas` (GET, POST, PUT `{id}`) | Rota da filial de origem para outra filial (transferência) ou para UF/cidade (entregas): transportadora padrão (vazio = frota própria), modal, prazo em dias úteis e distância |
| `GET transito` | Painel de trânsito (permissão `LOG_TRANSPORTES`): transferências entre filiais e expedições do estoque e ordens de transporte em trânsito, com rota, transportadora, previsão e atraso |

- **Integração com o estoque:** o estoque chama `rotas.rota_valida`, `transportadora_da_rota`,
  `validar_transportadora` e `previsao`. A logística lê o estoque por `estoque.service.em_transito`.
- **Expedição do estoque** (`rota_id` no packing):
  - A rota precisa sair da filial e atender a UF do cliente.
  - A transportadora vem da rota; outra transportadora é recusada.
  - No despacho, a transportadora com cadastro precisa estar ativa e com o seguro em dia, e
    `previsao_entrega` = hoje + prazo da rota em dias úteis.
- **Transferência entre filiais** (`rota_id` na solicitação):
  - A rota tem de ligar a filial de origem à de destino, e a transportadora vem dela.
  - Na expedição, o seguro e o modal da transportadora são conferidos, e `previsao_chegada` = envio + prazo.
- Transportadora sem cadastro logístico continua aceita como antes (só o parceiro fornecedor). O cadastro passa a
  valer quando existe.

Tabelas novas: `log_transportadoras`, `log_rotas`. Colunas novas (anuláveis) em tabelas existentes:
`est_expedicoes.rota_id`, `est_expedicoes.previsao_entrega`, `est_transferencias.rota_id`,
`est_transferencias.previsao_chegada`.

## Lacunas

- Distâncias estimadas (linha reta × 1,3); sem API de mapas nem de rastreio das transportadoras (EDI/OCOREN).
- Roteirização heurística (vizinho mais próximo com janelas), sem otimização exata nem multi-veículo.
- A assinatura do POD é selo do servidor (SHA-256/HMAC), não certificado ICP-Brasil do recebedor.
- O POD não baixa a nota de venda nem gera devolução fiscal do recusado: o saldo volta para nova entrega e a
  devolução segue pelo módulo fiscal/movimentos.
- **Rotas:**
  - A rota não gera ordem de transporte nem calcula frete. O frete continua nas tabelas de frete e na
    contratação.
  - O trânsito das expedições usa a previsão da rota; sem rota, a previsão fica vazia.
  - A ordem de transporte da logística ainda não tem campo de rota.

## V10 (pacote A2)

**Aviso de embarque vira carga do container (V10-LOG-01).** No portal do fornecedor, o aviso de embarque aceita
`container_codigo` (ISO 6346), `container_tipo`, `booking` e `previsao_estimada`. O sistema cria ou associa o container
da logística e lança a carga do pedido (uma vez por aviso, peso rateado pelo saldo; recusa peso acima da capacidade,
container de outro fornecedor ou booking desconhecido). A ETA passa a ter **fonte** (`ARMADOR`, `TRANSPORTADORA`, `GPS`,
`AVISO_FORNECEDOR`, `MANUAL`, `ESTIMADA`) e **confiança**; sem fonte ou `ESTIMADA`, a tela e a API mostram "estimada".
Mudou a ETA do container (aviso ou `PUT /logistica/containers/{id}` com `eta_fonte`): o evento `container_eta_changed`
reprograma a data prometida das OCs do container (com follow-up) e avisa Compras e quem consulta Promessas, apontando
as promessas que ficaram antes da nova ETA. Dev: `logistica/service.py` (`atualizar_eta_container`,
`associar_aviso_container`), reações em `logistica/reacoes.py` e `compras/reacoes.py`. Falta contratar: API de
armador/transportadora ou rastreador GPS para eventos automáticos.

**Agenda de entrega (V10-LOG-02).** Menu Logística > Agenda de entrega (`LOG_AGENDA`; `logistica/agenda.py`, tabelas
`log_agenda_equipes` e `log_agendamentos`). Fluxo: cadastrar equipe (jornada, tamanho do slot, kg por dia) -> o pedido
liberado recebe propostas de slot pela capacidade e ocupação -> reservar (recusa slot ocupado, capacidade do dia e obra
não apta no checklist da engenharia) -> o cliente confirma (informando quem recebe) ou pede outra janela, pelo portal
(Agenda de entrega) ou registrado por telefone/e-mail -> só entrega confirmada entra no roteiro, como parada com a janela
do slot; a aptidão é rechecada na inclusão. API: `/api/logistica/agenda`, `/api/portal-cliente/agenda-entregas`.

