# Arquitetura e integração dos módulos

Como os módulos do ERP se ligam, quais regras cada um aplica e de onde vêm essas regras.
Nada aqui foi extraído de binário da TOTVS: o que é "estilo RM" é a **organização** (coligada/filial,
tipos de movimento, eventos contábeis, perfis por sistema); as regras vêm da legislação e da TDN pública.

## Princípios

- **Camadas:** `models.py` (tabelas) · `schemas.py` (entrada/saída + validação) · `service.py` (regras de
  negócio, lançam `RegraNegocio` → HTTP 422) · `router.py` (HTTP + permissão). Os serviços **não** dão commit;
  quem confirma a transação é a rota, então uma operação composta grava tudo ou nada.
- **Escopo:** quase tudo é por **coligada** (empresa) e, quando fiscal/operacional, por **filial**. O contexto
  (`Contexto`) resolve coligada e filiais permitidas do usuário a cada requisição, pelos cabeçalhos
  `X-Coligada-Id` / `X-Filial-Id`.
- **Segurança primeiro:** toda rota exige uma ação (`consultar`, `incluir`, `baixar`, `estornar`, …) sobre um
  **recurso** de um **sistema** (módulo). O admin tem tudo; os demais, só o que o perfil liberar.

O catálogo funcional de referência (telas, campos, regras e as conexões propostas entre setores) está em
[atlas-erp.md](atlas-erp.md) e no menu **Atlas do ERP**. Este documento descreve o que **está implementado**;
o Atlas descreve o que a arquitetura de referência prevê e o quanto disso já existe.

Os módulos transversais (workflow/alçadas, integrações e API pública, central de importações, central
bancária) e o portal do solicitante têm documento próprio: [modulos-transversais.md](modulos-transversais.md).
Eles são serviços compartilhados — quem precisa de aprovação, de carga de dados ou de pagamento bancário
chama esses módulos em vez de resolver por conta própria.

## Mapa de ligação entre módulos

```
            ┌─────────────┐
            │  CADASTROS  │  parceiros, produtos, condições, naturezas, vendedores
            └──────┬──────┘   (compartilhados ou exclusivos da coligada)
                   │ usados por
      ┌────────────┼───────────────────────────────┐
      ▼            ▼                                 ▼
┌──────────┐ ┌──────────┐                     ┌──────────┐
│ MOVIMENTOS│ │  FISCAL  │ regras de tributação│  FOLHA   │
│ compras/  │─▶ (calcula impostos por item)    │  (RH)    │
│ vendas/   │ └──────────┘                     └────┬─────┘
│ estoque   │                                       │ ao fechar
│          ─┼──▶ ESTOQUE (custo médio, kardex)      │
│          ─┼──▶ FINANCEIRO (gera títulos)          │
│          ─┼──▶ CONTÁBIL (eventos contábeis)       │
│          ─┼──▶ FISCAL (livros, apuração, NF-e)    │
└──────────┘                                        ▼
      ▲                                       ┌──────────┐
      │ depreciação/baixa                     │ CONTÁBIL │ ◀── FINANCEIRO (provisão e baixa)
┌──────────┐                                  │ partidas │ ◀── PATRIMÔNIO (depreciação/baixa de bem)
│PATRIMÔNIO│──────────────────────────────────▶ dobradas │ ◀── FOLHA (despesa de pessoal)
└──────────┘                                  └──────────┘
```

A integração é sempre **pela camada de serviço**, nunca por acesso direto a tabelas de outro módulo:

| Origem | Chama | Para quê |
|---|---|---|
| `movimentos.service.concluir` | `estoque.service.entrada/saida` | baixa/entrada de estoque por custo médio |
| | `financeiro.service.gerar_titulos` | gera as parcelas a pagar/receber da nota |
| | `financeiro.service.compensar` | devolução abate os títulos em aberto |
| | `contabil.service.contabilizar_eventos` | lança a contabilidade conforme os eventos do tipo de movimento |
| | `fiscal.service.resolver_regra` + `calculo.calcular` | CFOP/CST, ICMS/ST/DIFAL, IPI, PIS/COFINS por item |
| `financeiro.service.baixar` | `contabil.service.lancar` | contabiliza o recebimento/pagamento |
| `patrimonio.service.calcular/baixar` | `contabil.service.lancar` | depreciação e baixa do bem |
| `folha.service.fechar_folha` | `contabil.service.lancar` | despesa de salários, INSS, FGTS |
| `fiscal.service.apurar` | lê `movimentos` concluídos | débitos (saídas) × créditos (entradas) do período |
| `portal.service.enviar` | `estoque` (consulta) + `workflow.abrir` | consulta saldo item a item e submete à alçada |
| `portal.service.gerar_requisicao/gerar_titulo` | `compras.salvar/submeter`, `financeiro.criar_titulo` | solicitação aprovada vira requisição ou título |
| `bancario.service.importar_retorno` | `financeiro.baixar` | **somente** na confirmação de liquidação do banco |
| `integracoes.inbound` | `financeiro.criar_titulo`, `compras.salvar` | documentos de sistemas externos, com idempotência |
| `importacao.service.executar` | serviço de domínio de cada entidade | carga passa pelas mesmas regras de uma digitação |
| qualquer módulo | `integracoes.publicar` | evento de saída no outbox, na mesma transação do documento |

Cancelar/estornar o documento de origem **estorna em cascata** o que ele gerou (estoque, títulos, contabilidade),
sempre na data escolhida — nunca apagando lançamento, sempre lançando o inverso.

## Regras por módulo e fonte

| Módulo | Regras implementadas | Fonte (pública) |
|---|---|---|
| **Core / Segurança** | coligadas, filiais (raiz de CNPJ), perfis por sistema, supervisor por sistema/coligada, política de senha, bloqueio por tentativas, sessões, auditoria de acesso e de alteração | TDN "Perfil", "Gerenciar permissões", "Coligadas"; boas práticas |
| **Cadastros** | CPF/CNPJ (inclusive alfanumérico), IE por UF, NCM, GTIN; cliente/fornecedor único; escopo por coligada | RFB (IN 2.229/2024), SEFAZ (NT indIEDest) |
| **Movimentos** | tipos de movimento com efeitos (estoque/financeiro/fiscal), aprovação, faturamento parcial, devolução, cancelamento com prazo de NF-e | TDN "Tipos de Movimento"; MOC NF-e |
| **Fiscal** | ICMS (4/7/12% interestadual), ICMS-ST com MVA ajustada, DIFAL base única/dupla + FCP, IPI, PIS/COFINS sem ICMS na base, CSOSN do Simples, livros, apuração, NF-e 4.00 | Res. Senado 13/2012 e 22/1989, Conv. 142/2018, EC 87/2015, LC 190/2022, RE 574.706, MOC NF-e |
| **Estoque** | custo médio ponderado móvel, kardex, locais, transferência, estoque mínimo | CPC 16 |
| **Financeiro** | pagar/receber unificado, previsão de baixa, baixa parcial com juros/multa/desconto, estorno em data escolhida, acordos, adiantamentos, lote, fechamento de caixa, extrato com compensação, fluxo de caixa | TDN "Baixa do Lançamento", "Parâmetros do Financeiro", "Novo Fluxo de Caixa" |
| **Contábil** | plano de contas, partidas dobradas, períodos sequenciais, integração por eventos, balancete/razão/DRE/balanço, apuração do resultado, orçado × realizado | CPC/CFC, SPED ECD |
| **Patrimônio** | depreciação linear mensal (pro rata), baixa por valor contábil | IN RFB 1.700 (anexo III) |
| **RH / Folha** | INSS/IRRF 2026 (Lei 15.270/2025), DSR, HE, adicionais, 13º, férias (CLT 130/134/137/143/145), rescisões | CLT, tabelas INSS/IRRF, eSocial |
| **Consultas SQL** | sentenças só-leitura (validador + transação READ ONLY + usuário de banco só-leitura opcional), parâmetros `:x` e variáveis `:$CODCOLIGADA` | TDN "Propriedades da Consulta SQL" |
| **Cubos** | fatos × dimensões × medidas (faturamento, pedidos, compras, devoluções, recebimentos/pagamentos, contábil, orçamento, estoque) | Modelo do TOTVS Analytics (dados da própria empresa) |

## O usuário não altera o sistema

- Não há acesso a código nem ao esquema do banco pela aplicação.
- As **Consultas SQL** recusam qualquer comando que não seja `SELECT`/`WITH` (bloqueia INSERT/UPDATE/DELETE/DDL,
  tabelas de segurança, funções perigosas) e rodam em transação READ ONLY; em produção, com um usuário de banco
  que só tem SELECT nas tabelas de negócio.
- Toda alteração de dado é registrada (quem, quando, valor anterior × novo) em `auditoria_alteracoes`.

Fontes completas em `docs/fontes-documentacao.md` (a fazer) e o diagnóstico da pasta do RM em `docs/rea/`.

## Entregas por setor (07/12/2026)

Os 12 módulos de negócio têm o mesmo núcleo de entregas, em `app/modules/entregas`. O fluxo é pedido → gestor imediato → triagem → gestor do setor → quadro → entrega com checklist → aceite. O que muda por setor é a configuração: tipos de pedido, campos, prazos e checklists.

Os recursos usam o prefixo do módulo, como `FIN_ENTREGAS` e `FIN_ENT_ATENDER`. Por isso a regra de módulo em uso vale sozinha: um setor desligado não recebe pedido nem encaminhamento, e o que já existe continua consultável.

O módulo TI tem o fluxo próprio, em `app/modules/ti_projetos`. Detalhes em [entregas-por-modulo.md](entregas-por-modulo.md) e [engenharia-sistemas.md](engenharia-sistemas.md).
