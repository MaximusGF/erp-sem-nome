# ERP

ERP próprio, modular, organizado como a linha RM (TOTVS Backoffice): tipos de movimento parametrizáveis,
regras de tributação, eventos de integração contábil e eventos de folha. Backend Python (FastAPI + SQLAlchemy +
PostgreSQL), frontend React (Vite + TypeScript).

> As regras vêm da **legislação e das práticas contábeis** (públicas), não do código da TOTVS. Valores de
> exemplo da carga de demonstração (MVA, regras fiscais) precisam ser conferidos com a contabilidade.

## Como rodar

```bash
docker compose up -d --build
```

- Sistema: http://localhost:8080 — `admin@erp.local` / `admin123`
- API (Swagger): http://localhost:8080/api/docs
- `SEED_DEMO=true` (padrão) cria uma empresa fictícia completa na primeira subida.
- Mudou o esquema? Ainda não há migrações. Em banco de testes, recrie com `docker compose down -v`
  (apaga os dados). Em banco que você quer preservar, acrescente o que falta sem perder nada:
  `docker compose exec backend python tools/sincronizar_esquema.py` mostra as diferenças e
  `--aplicar` executa só adições (cria tabela nova e `ADD COLUMN`; nunca remove nem troca tipo).
- Rede com inspeção HTTPS (antivírus/proxy): coloque o certificado raiz em `certs/*.crt`.

Testes: `cd backend && .venv/Scripts/python -m pytest` (SQLite). Para PostgreSQL, defina `TEST_DATABASE_URL`.

## Módulos do RM x este ERP

| Linha RM | Aqui | Implementado | Ainda não |
|---|---|---|---|
| **Nucleus** — estoque, compras e faturamento | Movimentos, Estoque, Compras, Vendas | Tipos de movimento com efeitos de estoque/financeiro/fiscal; pedido → aprovação (crédito, bloqueio por atraso, desconto máx. do vendedor) → faturamento parcial; recebimento de pedido de compra com nota do fornecedor (chave validada, nota duplicada barrada); devoluções com tributos proporcionais e compensação de títulos; custo médio ponderado; kardex; transferências e ajustes; tabelas de preço com vigência; importação de XML de NF-e | Cotação de compras, solicitação de compras, comissões, lotes/validade, inventário por contagem |
| **Liber** — fiscal | Fiscal | Regras de tributação por tipo/NCM/UF/grupo/contribuinte; ICMS (alíquotas interestaduais 4/7/12%), ICMS-ST com MVA ajustada, DIFAL base única/dupla + FCP, IPI, PIS/COFINS cumulativo e não cumulativo sem ICMS na base, CSOSN do Simples, IBS/CBS 2026 informativos; livros de entradas e saídas; apuração com saldo credor, ajustes e fechamento que bloqueia o período. **NF-e completa**: chave com DV, XML 4.00, assinatura XMLDSig com o A1 da filial, transmissão à SEFAZ (AM próprio / SVRS), autorização com `nfeProc`, cancelamento (110111), carta de correção (110110), inutilização de faixa, consulta e status do serviço, DANFE em PDF e monitor de NF-e | ZFM/SUFRAMA (desoneração, `vICMSDeson`/`motDesICMS`), SPED EFD ICMS/IPI e Contribuições, EFD-Reinf, GIA, NFS-e, NFC-e, manifestação do destinatário (DF-e) |
| **Fluxus** — financeiro | Financeiro | Títulos a pagar/receber, baixa parcial com juros/multa/desconto, estorno, contas bancárias, transferências, conciliação manual, fluxo de caixa, provisão contábil por natureza | Boletos/CNAB de cobrança, PIX cobrança, conciliação por OFX, DDA |
| **Saldus** — contábil | Contábil | Plano de contas com regras de estrutura, partidas dobradas, centros de custo, períodos com fechamento sequencial, integração automática (eventos por tipo de movimento + parâmetros), balancete, razão, DRE, balanço, apuração do resultado, orçado x realizado | SPED ECD/ECF, LALUR, consolidação, conversão de moeda |
| **Pat** — patrimônio (o módulo de BI/cubos do RM é o RM.Bis, outra coisa) | Patrimônio | Grupos com taxa e contas, depreciação linear mensal sequencial (pro rata no 1º mês) com estorno, baixa por valor contábil | CIAP, reavaliação/impairment, transferências entre filiais |
| **Labore** — folha | RH / Folha | INSS 2026 progressivo, IRRF 2026 com desconto simplificado e redução da Lei 15.270/2025, DSR, HE, adicional noturno, insalubridade/periculosidade, VT 6%, adiantamento, 13º (1ª e 2ª parcela), férias (art. 130, 134, 137, 143, 145 da CLT), rescisões (6 tipos, aviso proporcional, multa FGTS, art. 477/479), contabilização | eSocial, DCTFWeb/FGTS Digital, pensão alimentícia, consignado, contribuição sindical, PLR, salário-família |
| **Vitae** (RH), **Chronus** (ponto), **SST** | — | — | Cargos e salários, treinamento, recrutamento, ponto eletrônico, saúde e segurança |
| Gestão de contratos, Projetos e obras (Solum), Manutenção | — | — | Não iniciados |
| **Transversais** — workflow, integrações, importações | Aprovações, Integrações, Importações | Motor de alçadas em sequência com SLA, segregação de funções, delegação, escalonamento, exceção autorizada e trilha; API pública v1 com chave por empresa, idempotência, conflito 409, outbox transacional, webhooks com HMAC, dead-letter e monitor; central de importações com oito entidades, mapeamento, simulação, execução linha a linha, reversão e reconciliação | Designer de formulários, notificação por e-mail/push, versionamento de APIs, teste de contratos, conector de banco legado |
| **Bancário** — pagamentos | Bancário | Convênios, favorecidos com aprovação e titularidade, fábrica de pagamentos, lote com autorização, CNAB 240 completo (header/lote/segmentos A e B/trailers), transmissão, retorno com ocorrências, liquidação que baixa o título, conciliação com o extrato, monitor e reprocessamento de rejeitadas | API bancária (OAuth/mTLS), Pix API com E2E, pagamento de boleto por código de barras, Open Finance |
| **Comercial IJP** — formalização multimarca | Comercial IJP | Dossiê de projeto (One Stop Shop) com ambientes, arquiteto e especificadores; formalização por marca e empresa emitente; fluxo próprio por linha de negócio (revestimento, planejados, mobiliário, decoração, metais, sob medida); conferência, aprovação comercial e financeira, contrato, assinatura, revisão técnica de ambientes, liberação de produção, pedido ao fornecedor, reserva, pedido de venda, entrega por etapa com aceite, assistência, comissões por política e painel de pendências entre setores; importação de orçamentos do Salesforce/Focco sem redigitação e sem duplicar contrato ou título | Conectores que leem direto do Salesforce/Focco (hoje por payload), orçamento próprio com versões, reajuste e renovação de contrato |
| **Portal do solicitante** | Portal | Solicitação de compra, despesa, pagamento e reembolso; catálogo com saldo; consulta de estoque no envio; alçada; geração de requisição, título ou atendimento pelo estoque; linha do tempo até o pagamento; confirmação de recebimento com divergência | Carrinho persistente, ficha técnica e variantes no catálogo |
| PDV / NFC-e (varejo) | — | Tipo de movimento aceita modelo 65 | Frente de caixa |

## Novidades de dezembro de 2026

| Data | Entrega | Documento |
|---|---|---|
| 07/12 | Entregas por setor: os 12 setores recebem pedidos com triagem, aprovação, quadro, checklist e aceite com nota | [docs/entregas-por-modulo.md](docs/entregas-por-modulo.md) |
| 07/12 | Vigilância e logs: toda requisição registrada, erros com rastro, bloqueio de IP por enxurrada ou varredura e aviso aos administradores | [docs/vigilancia-e-logs.md](docs/vigilancia-e-logs.md) |
| 07/12 | Papéis da Engenharia de Sistemas: todo colaborador abre demanda; projeto só com aprovação do gestor de TI | [docs/engenharia-sistemas.md](docs/engenharia-sistemas.md) |
| 04/12 | Engenharia de Sistemas (módulo TI): demandas, triagem, ITSM, ágil, qualidade e releases | [docs/engenharia-sistemas.md](docs/engenharia-sistemas.md) |

## Modelo de dados (entidades e relacionamentos)

[docs/modelo-dados/](docs/modelo-dados/README.md) traz o modelo completo, gerado do código: 995 tabelas, 12.450
colunas e 2.721 chaves estrangeiras em 31 grupos. Há um diagrama ER por módulo, as ligações entre módulos, o
dicionário de cada tabela (coluna, tipo, obrigatória, chave, padrão e descrição) e um visualizador interativo
(`docs/modelo-dados/visualizador.html`). Depois de mudar um modelo, regere com
`python tools/gerar_modelo_dados.py` (de `backend/`).

## Atlas do ERP (catálogo funcional)

Menu **Atlas do ERP** (`/atlas/telas`, `/atlas/campos`, `/atlas/regras`): a especificação de referência dentro
do sistema — 415 telas, 9.330 ocorrências de campo com obrigatoriedade, condição, validação, entidade de
origem e efeito, mais a matriz de regras por entidade/estado/ação/efeito, conexões entre setores, catálogo de
importações, integração bancária, contratos de API e padrões de tela. Cada tela do catálogo mostra se já
existe no sistema (101 implementadas, 94 parciais, 220 não iniciadas) e aceita a decisão da equipe
(situação, responsável, prioridade). Detalhes e como regerar a partir das planilhas: [docs/atlas-erp.md](docs/atlas-erp.md).

## Estrutura

```
backend/app/
  common.py              # validadores (CPF, CNPJ alfanumérico, PIS, IE, GTIN, CFOP, chave NF-e), calendário
  modules/<módulo>/      # models.py, schemas.py, service.py (regras), router.py (HTTP)
  modules/fiscal/calculo.py, modules/folha/calculo.py   # motores de cálculo puros (testados isoladamente)
  modules/atlas/          # catálogo funcional: dados/*.json (referência), catalogo.py, cobertura.py
  modules/workflow/       # alçadas, tarefas, delegação, escalonamento e trilha (usado pelos demais)
  modules/integracoes/    # sistemas externos, chaves de API, idempotência, outbox e webhooks
  modules/importacao/     # central de cargas: entidades, mapeamento, simulação e reversão
  modules/bancario/       # convênios, favorecidos, lotes, CNAB 240, retornos e conciliação
  modules/portal/         # solicitações do colaborador e acompanhamento até o pagamento
  modules/formalizacao/   # Central de Formalizações IJP: dossiê, marcas/fluxos, carteira e pendências
  tools/gerar_catalogo_atlas.py    # regera dados/telas.json a partir das planilhas do contrato de campos
  tools/sincronizar_esquema.py     # acrescenta tabelas/colunas novas em banco já em uso (só adição)
  tools/seed_comercial_ijp.py      # cria marcas, loja, políticas de comissão e um dossiê de exemplo
  tools/demo_formalizacao_ijp.py   # cria 3 formalizações em estágios diferentes, para teste manual
frontend/src/
  components/Cadastro.tsx   # tela genérica de cadastro dirigida por configuração
  pages/                    # telas por módulo
```

Regras de negócio ficam em `service.py` e lançam `RegraNegocio` (HTTP 422). Serviços não fazem commit; a rota
confirma a transação, então operações compostas (ex.: faturar = nota + estoque + títulos + contabilidade + NF-e)
gravam tudo ou nada. A filial de trabalho vem do cabeçalho `X-Filial-Id`.

## Próximos passos técnicos

- Migrações com Alembic (hoje as tabelas são criadas com `create_all`)
- O que falta por tela está medido no Atlas. As camadas transversais já estão de pé (workflow/alçadas,
  importações, integrações/APIs, central bancária e portal do solicitante — ver
  [docs/modulos-transversais.md](docs/modulos-transversais.md)); o que segue do zero são os módulos
  operacionais: produção/MRP, logística, projetos, serviços, qualidade, manutenção, contratos, portais de
  cliente e fornecedor, gestão documental e LGPD
- Migrar a aprovação de Compras (hoje com motor próprio) para o motor de workflow, eliminando a duplicação
- Conectores de leitura do Salesforce e do Focco Lojas (hoje a entrada é por payload normalizado) — depende
  de licença e API liberada na instalação do grupo; ver [docs/comercial-ijp.md](docs/comercial-ijp.md)
- Layout CNAB por banco/convênio e canal de transmissão (SFTP/API) precisam de homologação com a instituição
- Perfis de acesso por módulo e auditoria de alterações
- eSocial; SPED (EFD ICMS/IPI, Contribuições, ECD/ECF); ZFM/SUFRAMA
- NF-e: a mensageria está pronta. `FISCAL_SEFAZ_MODO=SIMULADO` (padrão) assina de verdade e
  devolve a autorização localmente; `REAL` envia aos webservices da SEFAZ com TLS mútuo.
  Ajuste também `FISCAL_AMBIENTE` (2 homologação, 1 produção).
