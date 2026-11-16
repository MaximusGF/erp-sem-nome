# Central de Formalizações e Carteira de Vendas — Grupo IJP

Implementação do briefing da Central Comercial multimarca: acima das vendas existe o **dossiê comercial do
projeto**; abaixo dele, **uma formalização por marca e por empresa emitente**. O cliente tem experiência
única (One Stop Shop) e as obrigações jurídicas, fiscais e financeiras continuam separadas por empresa.

Código em `backend/app/modules/formalizacao/`, telas em `Comercial IJP` no menu, 19 testes em
`backend/tests/test_formalizacao.py`.

## 1. Estrutura

```
DossiêProjeto (IJP-2026-00001)  cliente + obra + arquiteto + especificadores + ambientes
├── Ambiente (Cozinha, Sala, Suíte, Varanda)
├── Formalização A — PORTOBELLO   (empresa X, contrato próprio, títulos próprios)
├── Formalização B — BONTEMPO     (empresa Y, contrato no Focco, títulos no Focco)
├── Formalização C — ARTEFACTO
└── Formalização D — SMART DESIGN
```

| Tabela | O que guarda |
|---|---|
| `cml_marcas` | marca, fluxo operacional, empresa emitente padrão e as exigências que sobrescrevem o fluxo |
| `cml_lojas` | ponto de venda, ligado à filial (CNPJ) |
| `cml_dossies` / `cml_ambientes` / `cml_dossie_especificadores` | o projeto do cliente, seus ambientes e quem especifica |
| `cml_orcamentos_externos` | o orçamento como veio do Salesforce/Focco, por versão, com o payload original |
| `cml_formalizacoes` / `cml_formalizacao_itens` | a venda de uma marca, com itens por ambiente, preços, custo e margem |
| `cml_participantes` / `cml_politicas_comissao` | quem participa da venda e a política de comissão por marca e papel |
| `cml_medicoes` / `cml_revisoes_tecnicas` | medição em obra e revisão de ambiente (fluxo dos planejados) |
| `cml_execucoes` | entrega, montagem, instalação, retirada e assistência, com aceite do cliente |
| `cml_pendencias` | a fila de cada setor: quem tem a bola, o que falta e a próxima ação |
| `cml_documentos` | contrato, título, pedido, NF-e e orçamento — **com o sistema dono de cada um** |
| `cml_eventos` | trilha da formalização: estado anterior, ação, estado posterior, setor e autor |

## 2. Fluxo por linha de negócio

`fluxos.py` traz a matriz do briefing. Cada marca aponta para um fluxo e pode sobrescrever qualquer
exigência no cadastro (`GET /api/comercial/marcas/{id}/fluxo` mostra o resultado efetivo).

| Fluxo | Caminho principal | Exige |
|---|---|---|
| **REVESTIMENTO** (Portobello) | orçamento → formalização → conferência de m²/caixas/lotes/tonalidades → disponibilidade ou encomenda → faturamento → entrega | conferência de embalagem, lote e tonalidade |
| **PLANEJADOS** (Bontempo) | projeto → ambientes → orçamento → contrato → liberação comercial → liberação financeira → **revisão técnica** → pedido à fábrica → entrega e montagem | ambientes, medição, revisão técnica, montagem, entrada antes da compra |
| **MOBILIARIO** (Artefacto) | peça → orçamento → formalização → reserva/exposição/encomenda → entrega → aceite | mostruário permitido |
| **DECORACAO** (Smart Design) | produto → orçamento → formalização → estoque ou encomenda → medição/instalação quando aplicável | mostruário permitido |
| **METAIS** (Vallvé) | especificação → compatibilidade e quantidade → formalização → compra ou reserva → entrega | — |
| **SOB_MEDIDA** (Hunter Douglas) | visita e medição → dimensões e acionamento → orçamento → formalização → encomenda → instalação → aceite | medição, medidas por item aprovadas, instalação, entrada antes da compra |

## 3. A regra que muda a arquitetura

> Contrato assinado **não** vira pedido à fábrica automaticamente.

Em `service.liberar_producao`, a liberação só passa com **todas** estas condições, cada uma com o seu
responsável e a sua pendência:

1. liberação comercial registrada (parecer e autor);
2. liberação financeira registrada — com crédito analisado pelo serviço do Financeiro;
3. assinatura do contrato;
4. revisão técnica de **todos** os ambientes aprovada, quando a marca exige;
5. medição aprovada, quando a marca exige;
6. entrada recebida, quando o fluxo exige (baixa no título nosso **ou** conferência do financeiro, porque
   em marcas que operam no Focco o título é de lá).

Divergência na revisão que exige contrato complementar trava a liberação até o aditivo existir
(`exige_aditivo` → `aditivo_id`), exatamente como a documentação do Focco descreve.

### Pedido ao fornecedor (depois da liberação)

`POST /api/comercial/formalizacoes/{id}/pedido-fornecedor` (aba Fluxo, "Pedido ao fornecedor / fábrica"), por
item e quantidade, nos estados `LIBERADA` a `EM_MONTAGEM`. A quantidade não passa do pendente de compra do item.

- **No ERP** (`sistema_dono = ERP`): vira uma **ordem de compra de verdade** pelo Compras, com
  `compras.service.emitir_pedido_direto`.
  - O fornecedor é o informado ou o do item; a condição de pagamento é obrigatória.
  - O preço é o informado ou o custo unitário do item. O prazo vem da previsão.
  - A requisição nasce aprovada com a aprovação herdada da origem ("Aprovada na origem", com o número e o id da
    formalização na justificativa), porque a venda já passou pelas liberações. Vêm em seguida a cotação do
    fornecedor da venda, a escolha e a OC sem título na emissão.
  - A OC segue o fluxo normal: confirmação, recebimento, nota em três vias e título.
  - O fornecedor passa pela mesma checagem do Compras (ativo, apto, sem bloqueio).
  - A formalização guarda o vínculo `PEDIDO_COMPRA` com o número da OC, o `registro_id` e o valor. A resposta traz
    `ordem_compra_id` e `ordem_compra_numero`.
- **Em outro sistema** (Focco, portal do fornecedor): continua só o vínculo, e o número do pedido é obrigatório.
- **Cancelamento:** cancelar a formalização com OC do ERP abre a pendência `CANCELAR_OC` para o setor COMPRAS.
  Cancelar a OC tem custo com o fornecedor, então quem decide é o Compras.

## 4. Matriz de validações (seção 6.1 do briefing)

`GET /api/comercial/formalizacoes/{id}/validar` devolve bloqueios e avisos:

| Condição | O que o sistema faz |
|---|---|
| Orçamento externo importado | preserva identificador, versão, itens e valores; o payload original fica intacto |
| Alteração de orçamento já aprovado | a formalização aprovada não aceita edição: exige aditivo (nova versão vinculada) |
| Item sem custo | bloqueia a aprovação da margem quando a marca exige custo |
| Venda de revestimento | quantidade tem de fechar caixa; lote e tonalidade viram aviso se faltarem |
| Venda de planejados | exige ambiente por item, medição aprovada e revisão técnica antes da fábrica |
| Venda sob medida | exige largura, altura e medidas aprovadas; acionamento vira aviso |
| Venda com múltiplos CNPJs | uma formalização por empresa emitente, agrupadas pelo dossiê |
| Venda de mostruário | exige condição da peça e autorização; marca que não permite recusa de saída |
| Compra dependente de entrada | liberação financeira e produção barram sem a entrada confirmada |
| Pedido de fábrica já enviado | cancelamento exige autorização explícita (multa, frete, produção) |
| Entrega parcial | atualiza somente o entregue/aceito e mantém o saldo por item |
| Comissão com venda cancelada | estorna todos os participantes e zera o apurado |
| Alteração de projeto após contrato | gera aditivo com recálculo de totais, margem e comissão |
| Documento financeiro já existente | vincula com o dono (`FOCCO`/`SALESFORCE`) e recusa criar um segundo |
| Margem abaixo da mínima | bloqueia até alguém aprovar a exceção, que fica registrada com justificativa |

## 5. Integração com Salesforce e Focco Lojas

A Central **não** substitui os sistemas: recebe a negociação, reconcilia e acompanha.

```
POST /api/comercial/orcamentos-externos              importa a versão como veio
POST /api/comercial/orcamentos-externos/sincronizar  nova versão: diz se exige aditivo
POST /api/comercial/orcamentos-externos/{id}/rascunho "criar rascunho a partir do orçamento"
GET  /api/comercial/formalizacoes/{id}/divergencias   confere formalização × versão importada
```

Reconciliação em três camadas: o orçamento é único por (origem, id externo, versão); cliente e produto são
resolvidos por `int_referencias_externas` antes de qualquer criação (e o vínculo é aprendido na primeira
importação); contrato e título que já existem na origem entram como `cml_documentos` com `sistema_dono`.

Campos externos guardados: `external_quote_id`, `versao`, `external_account_id`,
`external_opportunity_id`, `external_project_id`, `external_quote_line_id` por item, `sync_status`
(`SINCRONIZADO`/`PENDENTE`/`DIVERGENTE`/`ERRO`) e `last_synced_at`.

Quando falta cadastro, o orçamento fica `PENDENTE` com a lista do que falta e abre pendência para o setor
CADASTRO — o vendedor não redigita nada.

## 6. Pendências entre setores

`GET /api/comercial/pendencias?setor=&marca_id=&criticidade=` é o painel do briefing: formalização, marca,
setor responsável, pendência, próxima ação, criticidade, prazo e atraso. Cada pendência tem histórico de
quem assumiu, quando, o que decidiu e para quem devolveu (`POST /pendencias/{id}/assumir` e `/resolver`,
com `devolver_para`). Pendência repetida não duplica: o sistema atualiza a descrição e **eleva** a
criticidade quando o novo motivo é mais grave.

Setores: COMERCIAL, FINANCEIRO, CREDITO, ESTOQUE, COMPRAS, FISCAL, REVISAO_TECNICA, LOGISTICA, MONTAGEM,
POS_VENDA, CADASTRO, INTEGRACAO.

## 7. Comissões

`cml_politicas_comissao` define percentual, base (`VALOR_LIQUIDO` ou `MARGEM`) e gatilho (`FORMALIZACAO`,
`RECEBIMENTO` ou `ENTREGA`) por marca e papel. Os participantes são montados a partir da política, do
vendedor e dos especificadores do dossiê. A apuração por recebimento usa o valor efetivamente recebido nos
títulos vinculados. Cancelamento e distrato estornam.

## 8. Permissões

| Recurso | Sistema | Ações |
|---|---|---|
| `CML_ESTRUTURA` | COMERCIAL | CRUD de marcas, lojas e políticas de comissão |
| `CML_DOSSIES` | COMERCIAL | CRUD dos dossiês de projeto |
| `CML_FORMALIZACOES` | COMERCIAL | consultar, incluir, alterar, enviar, conferir, aprovar, liberar, revisar, faturar, importar, cancelar |
| `CML_PENDENCIAS` | COMERCIAL | consultar, incluir, alterar |

As ações são separadas de propósito: quem confere não é necessariamente quem aprova, e quem aprova no
comercial não é quem libera no financeiro.

## 9. O que ainda depende de decisão interna do grupo

O briefing já alertava, e o código reflete isso: nada foi presumido sobre a instalação real.

1. **Quem é dono de cada dado.** `sistema_dono` existe em cada documento, mas a tabela oficial
   (quem cria título, quem cria pedido, quem apura comissão) precisa ser definida pelos gestores.
2. **Conectores reais.** A entrada é por payload normalizado (`POST /orcamentos-externos`). Ler direto do
   Salesforce (REST/Bulk) e do Focco depende de licença, API liberada e credencial — não há chamada externa
   implementada, de propósito.
3. **Fluxos por marca.** A matriz é um modelo por categoria; cada marca precisa confirmar etapas,
   documentos, prazos e alçadas.
4. **Políticas de comissão e margem mínima** da demonstração são exemplo (2,5% vendedor, 3% arquiteto,
   margens de 12% a 22%).
5. **Contratos e documentos fiscais por empresa**: o modelo separa por coligada/filial, mas os modelos de
   contrato e a emissão por CNPJ precisam ser homologados com o jurídico e a contabilidade.

## 10. Lacunas conhecidas

- **OC do pedido ao fornecedor:**
  - O recebimento da OC no Compras não atualiza sozinho a `quantidade_entregue` do item da formalização; a
    entrega ao cliente segue pela execução.
  - O cancelamento da formalização não cancela a OC: abre a pendência para o Compras.
  - A OC sai sem RFQ e sem as alçadas de compra, porque a aprovação vem da venda. Se o grupo quiser alçada de
    compra também aqui, a requisição pode passar a nascer em rascunho e seguir o fluxo normal.

## V10 (pacote C)

- **Formalizar a partir do orçamento aceito do CRM (AUT-008).** `POST /api/crm/orcamentos/{id}/formalizar` (permissões: alterar orçamento e incluir formalização) cria o rascunho da formalização (origem `CRM`, `orcamento_crm_id`, `hash_orcamento`), com dossiê próprio do orçamento, itens e preços da versão aceita, participantes e vínculo do documento. Recusa orçamento que não esteja ACEITO e versão já formalizada. A Central segue com as validações e alçadas de sempre.
- Limite conhecido: as pendências derivadas da liberação continuam sendo tarefas (não viram requisição/reserva automática).
