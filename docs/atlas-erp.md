# Atlas do ERP — catálogo funcional de telas, campos e regras

O Atlas é a especificação de referência do ERP dentro do próprio ERP: **415 telas**, **9.330 ocorrências de
campo**, **422 subformulários**, **1.824 abas** e **3.658 campos ligados a outra entidade**, mais os cadernos
de submódulos, matriz de regras, conexões entre setores, importações, integração bancária, APIs e padrões de
tela. Fica em `Atlas do ERP` no menu e em `/api/atlas/*`.

Para que serve: antes de construir uma tela, o Atlas diz quais abas ela tem, quais campos são obrigatórios,
condicionais ou calculados, de que entidade cada campo vem, que efeito ele produz e o que precisa ser validado
no backend. Depois de construir, registra a decisão da equipe (situação, responsável, prioridade, observação) e
mostra o que falta.

## De onde vêm os dados

| Arquivo em `backend/app/modules/atlas/dados/` | Origem | Conteúdo |
|---|---|---|
| `telas.json` | `Atlas_ERP_Contrato_Campos_Part_1..4.xlsx` | contrato de campos: 18 colunas por ocorrência, em 415 telas |
| `submodulos.json` | briefing de engenharia reversa | inventário de submódulos, processos e operações por área |
| `regras.json` | briefing | matriz entidade · estado · ação · condições · efeito; matriz de operações; invariantes; estrutura de uma regra |
| `conexoes.json` | briefing | conexões entre setores, fluxo da necessidade ao pagamento, encadeamento documental, camadas, fases |
| `importacoes.json` | briefing | catálogo de importações, assistente, abas, importação de usuários e de lançamentos |
| `bancario.json` | briefing | formas de conexão com bancos, estados, fluxo de automação, submódulos |
| `integracoes.json` | briefing | submódulos, rotas, contrato JSON, fluxo de recepção, regras de idempotência, arquitetura |
| `telas_padrao.json` | briefing | padrão de especificação, tipos de tela, portal do solicitante, central de compras, Order-to-Cash |

O catálogo é **dado de referência versionado**, não tabela de negócio: carrega do JSON uma vez por processo
(`catalogo.py`), com os textos repetidos normalizados em vocabulários — é o que mantém `telas.json` em 669 KB
em vez de ~4 MB. A única tabela é `atlas_anotacoes`, com a decisão da equipe por tela.

Para regerar depois de atualizar as planilhas:

```bash
cd backend && .venv/Scripts/python tools/gerar_catalogo_atlas.py "../Atlas_ERP_Contrato_Campos_Part_*.xlsx"
```

## As 18 colunas de cada campo

`id`, `tela_id`, `dominio`, `tela`, `aba`, `subformulario`, `campo`, `campo_api_sugerido`, `controle`,
`sql_sugerido`, `obrigatoriedade`, `condicao`, `validacao`, `entidade`, `chave_relacao`, `efeito`,
`nivel_evidencia`, `fonte_contextual`.

Distribuição das 9.330 ocorrências:

- **Obrigatoriedade** — 3.509 obrigatórios, 2.430 obrigatórios se aplicável, 2.207 condicionais,
  1.095 calculados/automáticos, 89 opcionais.
- **Controle** — 3.606 texto/contextual, 1.810 busca relacional, 1.296 lista controlada, 1.087 número/moeda,
  888 calendário, 204 texto multilinha, 175 texto com validação, 141 caixa de seleção, 123 upload.
- **Tipo SQL sugerido** — 3.781 `VARCHAR(255)`, 1.810 `UUID/FK`, 1.296 `VARCHAR(80)`, 1.087 `NUMERIC(18,4)`,
  888 `DATE/TIMESTAMPTZ`, 204 `TEXT`, 141 `BOOLEAN`, 123 `TEXT (URI/hash)`.
- **Entidades** mais referenciadas: `Calendario` (510), `Empresa` (440), `Filial` (298), `PedidoCompra` (256),
  `DocumentoNegocio` (218), `Parceiro` (197), `Moeda` (147), `Produto` (142), `CentroCusto` (130).

**Nível de evidência** é a coluna que impede tratar proposta como fato: 9.282 campos são *modelo proposto, não
validado como campo nativo* e 48 são *nome/aba inspirados na captura de texto fornecida* (as abas
Identificação, Valores, Integração bancária, Integração fiscal, Integração folha, Dados adicionais, Anexos e
Processos do lançamento financeiro do RM). Tipos, máscaras e obrigatoriedades precisam de homologação do
Financeiro, Fiscal, Contábil, RH e Segurança antes de virar regra.

## Cobertura: o que destas 415 telas já existe

`cobertura.py` mapeia tela do Atlas → rota do sistema. `implementado` = a tela existe com o essencial da sua
função; `parcial` = há rota que cobre parte dela, com a lacuna anotada; o resto é `nao_iniciado`.

| Domínio | Telas | Campos | Implementado | Parcial | Não iniciado |
|---|---:|---:|---:|---:|---:|
| Financeiro | 24 | 750 | 5 | 9 | 10 |
| RH, DP e folha | 23 | 537 | 6 | 3 | 14 |
| Fiscal brasileiro | 22 | 597 | 6 | 4 | 12 |
| Compras e suprimentos | 18 | 465 | 1 | 7 | 10 |
| Comercial, CRM e vendas | 17 | 398 | 5 | 9 | 3 |
| Estoque e WMS | 17 | 421 | 2 | 7 | 8 |
| Bancário e pagamentos | 16 | 399 | 10 | 6 | 0 |
| Contabilidade | 16 | 359 | 8 | 3 | 5 |
| Importação migração e saneamento | 16 | 361 | 13 | 3 | 0 |
| Administração técnica | 15 | 251 | 1 | 1 | 13 |
| Integrações APIs e eventos | 15 | 294 | 7 | 6 | 2 |
| Produção e MRP | 14 | 295 | 0 | 0 | 14 |
| Segurança e identidades | 14 | 250 | 4 | 3 | 7 |
| BI analytics e inteligência | 13 | 247 | 2 | 1 | 10 |
| Cadastros mestres | 13 | 309 | 7 | 6 | 0 |
| Logística e transportes | 12 | 272 | 0 | 2 | 10 |
| Patrimônio e ativo imobilizado | 12 | 287 | 2 | 3 | 7 |
| Portal do solicitante | 12 | 290 | 10 | 2 | 0 |
| Projetos e obras | 12 | 258 | 0 | 5 | 7 |
| Serviços e assistência técnica | 12 | 245 | 1 | 3 | 8 |
| Workflow BPM e aprovações | 12 | 246 | 7 | 4 | 1 |
| Administração corporativa | 11 | 253 | 3 | 3 | 5 |
| Portal do cliente e e-commerce | 11 | 207 | 0 | 0 | 11 |
| Qualidade e conformidade | 11 | 220 | 0 | 0 | 11 |
| Contratos e jurídico | 10 | 215 | 0 | 4 | 6 |
| Controladoria e orçamento | 10 | 220 | 1 | 0 | 9 |
| LGPD governança e compliance | 10 | 173 | 0 | 0 | 10 |
| Manutenção e facilities | 10 | 194 | 0 | 0 | 10 |
| Gestão documental e assinaturas | 9 | 162 | 0 | 0 | 9 |
| Portal de fornecedores | 8 | 155 | 0 | 0 | 8 |
| **Total** | **415** | **9330** | **101** | **94** | **220** |

Leitura: com os módulos transversais e a Central de Formalizações IJP, **Bancário, Importação/migração e
Portal do solicitante não têm nenhuma tela zerada**; Workflow ficou com 1 e Integrações com 2. Comercial,
Projetos, Serviços, Logística e Contratos avançaram pela Central (ver
[comercial-ijp.md](comercial-ijp.md)). O que segue inteiro do zero: produção/MRP, qualidade, manutenção,
portal do cliente/e-commerce, portal de fornecedores, gestão documental, LGPD, e boa parte de administração
técnica, BI e controladoria.


## Telas do Atlas no sistema

| Rota | O que faz |
|---|---|
| `/atlas/telas` | KPIs de cobertura, filtro por domínio/situação/campo e as 415 telas; ao abrir uma tela, as abas viram chips, os campos do modelo viram formulário (com `*`, `(cond.)`, `(calc.)`) e as grades viram tabela de colunas. Clicar num campo abre as 18 colunas de especificação. No fim, a decisão da equipe. |
| `/atlas/campos` | Busca no contrato de campos inteiro, filtrando por domínio, obrigatoriedade, controle e entidade — para achar onde um campo se repete e reutilizar a mesma entidade e regra. |
| `/atlas/regras` | Os cadernos de referência: matriz de regras, conexões entre setores, submódulos, importações, integração bancária, APIs e padrões de tela. |

## API

| Rota | Descrição |
|---|---|
| `GET /api/atlas/resumo` | totais, distribuições, cobertura e tamanho de cada caderno |
| `GET /api/atlas/dominios` | 30 domínios com telas, campos e cobertura |
| `GET /api/atlas/telas?dominio=&situacao=&q=` | lista de telas (ordenada por prioridade anotada) |
| `GET /api/atlas/telas/{tela_id}` | tela com campos agrupados por aba/subformulário, distribuições e fontes |
| `GET /api/atlas/campos?q=&dominio=&obrigatoriedade=&controle=&entidade=&limite=` | busca no contrato de campos |
| `GET /api/atlas/entidades` | entidades referenciadas, com ocorrências e nº de telas |
| `GET /api/atlas/referencias[/{nome}]` | cadernos do briefing |
| `GET /api/atlas/exportar?formato=xlsx\|csv\|pdf&dominio=&tela_id=&obrigatoriedade=` | contrato de campos filtrado |
| `PUT/DELETE /api/atlas/telas/{tela_id}/anotacao` | decisão da equipe sobre a tela |

Permissão: recurso `ATLAS` no sistema `GLOBAIS`, ações `consultar`, `alterar` (anotar) e `exportar`.

## Como usar para construir

1. Escolher a tela no Atlas e anotar situação, responsável e prioridade — a lista passa a ordenar por isso.
2. Ler as abas e os campos: o que é `Obrigatório` entra como `NOT NULL`/validação de schema; `Condicional`
   entra como regra em `service.py` (a condição está na própria linha); `Calculado/automático` **não** é campo
   de entrada — é cálculo no servidor, com sobrescrita manual bloqueada.
3. Ver a coluna `entidade`/`chave_relacao`: `UUID/FK` vira relacionamento de verdade; `Atributo do documento`
   fica no próprio agregado.
4. Ver `efeito`: ele diz se o campo publica evento para outro módulo — é o que liga a tela às integrações de
   `conexoes.json`.
5. Conferir a transição correspondente em `regras.json → transicoes` e escrever os casos de teste a partir de
   `operacoes` (as 23 perguntas por entidade) e dos `invariantes`.

## Limites

O catálogo é uma arquitetura de referência construída a partir de documentação pública de ERPs abertos
(ERPNext/Frappe, Odoo, iDempiere, OFBiz, OCA Brasil) e de padrões de ERP, **não** uma extração de campos
nativos de sistema proprietário. Os números de campo são ocorrências em telas, não atributos exclusivos de
banco: campos compartilhados aparecem em várias telas e, na implementação, devem reutilizar a mesma entidade.
Layouts bancários (CNAB por banco e convênio), leiautes fiscais e de eSocial e obrigatoriedades legais
precisam ser confirmados nas fontes oficiais vigentes antes de virar código.
