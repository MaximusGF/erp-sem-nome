# BI analytics e inteligência

Arquivos em `backend/app/modules/bi`:

- `metricas.py` — catálogo de métricas (valor e documentos de origem);
- `expressoes.py` — fórmulas dos KPIs e cron dos agendamentos, validados sem `eval`;
- `previsao.py` — métodos de previsão;
- `service.py` — painel, KPIs, relatórios, aging, margem, caixa e dashboards;
- `inteligencia.py` — previsão, anomalias, alertas, agendamentos e auditoria;
- `router.py` e `models.py`.

A interface fica em `frontend/src/pages/bi.tsx`. Cobre as telas do Atlas ERP-0384 a ERP-0396; as telas ERP-0386 (cubos)
e ERP-0387 (consultas SQL) continuam no módulo `consultas` e são reaproveitadas pelo construtor.

## Princípios

- **Leitura apenas.** Os números são calculados na hora, por consultas sobre as tabelas dos módulos ou pelos
  serviços deles:
  - `contabil.service.dre`;
  - `financeiro.service.saldos_contas` e `encargos`;
  - `tesouraria.service.fluxo_projetado`;
  - `consultas.cubos.consultar`.

  As tabelas `bi_*` guardam só definições (indicadores, relatórios, dashboards, regras, alertas, agendas) e
  resultados (execuções, previsões, anomalias, inconsistências).
- **Isolamento.** Toda consulta filtra pela coligada ativa e pelas filiais permitidas (`ctx.filiais_ids`). A
  filial selecionada no topo restringe o recorte.
- **Permissão em dois níveis.**
  - A tela exige o seu recurso `BI_*`.
  - Cada métrica exige também a consulta do módulo de origem (ex.: faturamento → `MOV_VENDA`).
  - Sem ela, a métrica some do painel e o KPI fica `SEM_PERMISSAO`.
- **Rotinas com o contexto do dono.** Agendamentos e alertas rodam no agendador com as permissões e filiais de
  quem os criou (`inteligencia.contexto_de`). Se ele perde o acesso, a execução falha e fica registrada.

## Telas

| Tela | Menu | API | Permissão |
|---|---|---|---|
| ERP-0384 Home executiva | BI → Painel executivo | `GET /api/bi/executivo`, `GET /bi/metricas`, `GET /bi/metricas/{codigo}/documentos`, `/serie` | `BI_PAINEL` |
| KPIs, metas e desvios | BI → Indicadores e desvios | `/api/bi/indicadores` (CRUD), `/desvios`, `/testar`, `/padrao`, `/{id}/rastreio`, `/{id}/historico` | `BI_INDICADORES` |
| ERP-0385 Construtor de relatórios | BI → Construtor de relatórios | `/api/bi/datasets`, `/api/bi/relatorios` (CRUD), `/previa`, `/{id}/executar`, `/{id}/exportar` | `BI_RELATORIOS` |
| ERP-0388 Dashboards configuráveis | BI → Dashboards | `/api/bi/dashboards` (CRUD), `/{id}/dados` | `BI_DASHBOARDS` |
| ERP-0389 Aging | BI → Aging gerencial | `GET /api/bi/aging` | `BI_AGING` + `FIN_TITULOS` |
| ERP-0390 Margem e rentabilidade | BI → Margem e rentabilidade | `GET /api/bi/margem`, `/margem/filtros` | `BI_MARGEM` + `MOV_VENDA` |
| ERP-0391 Projeção de fluxo de caixa | BI → Projeção de caixa | `POST /api/bi/fluxo/projecao` | `BI_FLUXO` + `FIN_FLUXO` |
| ERP-0392 Previsão estatística | BI → Previsão estatística | `/api/bi/previsoes` (CRUD), `/{id}/recalcular` | `BI_PREVISOES` |
| ERP-0393 Detecção de anomalias | BI → Detecção de anomalias | `/api/bi/anomalias/regras` (CRUD), `/{id}/executar`; `/api/bi/anomalias`, `/{id}/revisar`, `/{id}/decidir` | `BI_ANOMALIAS` |
| ERP-0394 Alertas gerenciais | BI → Alertas gerenciais | `/api/bi/alertas` (CRUD), `/{id}/avaliar`, `/alertas/notificacoes`, `/notificacoes/{id}/reconhecer` | `BI_ALERTAS` |
| ERP-0395 Relatórios agendados | BI → Relatórios agendados | `/api/bi/agendamentos` (CRUD), `/{id}/executar`; `/api/bi/execucoes`, `/{id}/arquivo?token=` | `BI_AGENDADOS` |
| ERP-0396 Auditoria de dados | BI → Auditoria de dados | `/api/bi/auditoria/regras`, `/api/bi/auditorias`, `/{id}`, `/api/bi/inconsistencias/{id}/tratar` | `BI_AUDITORIA` |

A tela inicial (`/`) ganhou o atalho para o painel executivo.

## Catálogo de indicadores (métricas)

**Fluxo** soma o período escolhido e tem série mensal (serve para gráfico de linha e previsão). **Posição** é a
fotografia atual (ou na data de corte), sem série. Todas filtram pelas filiais do contexto.

| Código | Módulo | Tipo | Fórmula | Fonte | Permissão |
|---|---|---|---|---|---|
| `FATURAMENTO` | Vendas | fluxo | Σ valor total das notas de venda concluídas (sem devolução), pela emissão | `movimentos` | `MOV_VENDA` |
| `DEVOLUCOES` | Vendas | fluxo | Σ valor total das devoluções de clientes concluídas | `movimentos` | `MOV_VENDA` |
| `RECEITA_LIQUIDA` | Vendas | fluxo | Σ (bruto − desconto − ICMS − PIS − COFINS) dos itens das notas de venda | `movimento_itens` | `MOV_VENDA` |
| `CMV` | Vendas | fluxo | Σ quantidade × custo unitário dos itens | `movimento_itens` | `MOV_VENDA` |
| `MARGEM_BRUTA` | Vendas | fluxo | receita líquida − CMV, por item | `movimento_itens` | `MOV_VENDA` |
| `TICKET_MEDIO` | Vendas | fluxo | faturamento ÷ nº de notas | `movimentos` | `MOV_VENDA` |
| `PEDIDOS_ABERTOS` | Vendas | posição | pedidos aberto / aprovado / atendido parcial | `movimentos` | `MOV_VENDA` |
| `CARTEIRA_PEDIDOS` | Vendas | posição | Σ (quantidade − atendida) × preço dos pedidos em aberto | `movimento_itens` | `MOV_VENDA` |
| `ATRASOS_ENTREGA` | Vendas | posição | pedidos em aberto com data de entrega anterior a hoje | `movimentos` | `MOV_VENDA` |
| `IMPOSTOS_VENDAS` | Fiscal | fluxo | Σ ICMS + PIS + COFINS + IPI + ICMS-ST das notas de venda | `movimento_itens` | `MOV_VENDA` |
| `PIPELINE` | Comercial | posição | Σ valor estimado das oportunidades abertas | `crm_oportunidades` | `CRM_OPORTUNIDADES` |
| `PIPELINE_PONDERADO` | Comercial | posição | Σ valor × probabilidade | `crm_oportunidades` | `CRM_OPORTUNIDADES` |
| `TAXA_CONVERSAO` | Comercial | fluxo | ganhas ÷ (ganhas + perdidas) fechadas no período × 100 | `crm_oportunidades` | `CRM_OPORTUNIDADES` |
| `CONTAS_RECEBER` / `CONTAS_PAGAR` | Financeiro | posição | Σ saldo dos títulos abertos/parciais, sem adiantamentos | `titulos` | `FIN_TITULOS` |
| `RECEBER_VENCIDO` | Financeiro | posição | Σ saldo a receber com vencimento anterior a hoje | `titulos` | `FIN_TITULOS` |
| `INADIMPLENCIA` | Financeiro | posição | a receber vencido ÷ a receber em aberto × 100 | `titulos` | `FIN_TITULOS` |
| `RECEBIMENTOS` / `PAGAMENTOS` | Financeiro | fluxo | Σ principal das baixas não estornadas, pela data da baixa | `baixas` | `FIN_TITULOS` |
| `CAIXA_DISPONIVEL` | Financeiro | posição | Σ saldo compensado das contas ativas da coligada | `financeiro.saldos_contas` | `FIN_CONTAS` |
| `RECEITA_DRE` | Contábil | fluxo | linha Receita bruta da DRE | `contabil.dre` | `CTB_RELATORIOS` |
| `RESULTADO_OPERACIONAL` / `RESULTADO_LIQUIDO` | Contábil | fluxo | linhas da DRE | `contabil.dre` | `CTB_RELATORIOS` |
| `EBITDA` | Contábil | fluxo | resultado operacional + depreciação/amortização/exaustão (contas de despesa operacional com esses termos na descrição) | `contabil.dre` | `CTB_RELATORIOS` |
| `ESTOQUE_VALOR` | Estoque | posição | Σ quantidade × custo médio | `saldos_estoque` | `EST_CONSULTAS` |
| `GIRO_ESTOQUE` | Estoque | fluxo | CMV do período ÷ estoque atual | itens + saldos | `EST_CONSULTAS` + `MOV_VENDA` |
| `COBERTURA_ESTOQUE` | Estoque | fluxo | estoque atual ÷ (CMV ÷ dias do período), em dias | itens + saldos | `EST_CONSULTAS` + `MOV_VENDA` |
| `COMPRAS` | Compras | fluxo | Σ valor total das notas de compra concluídas, pela entrada | `movimentos` | `MOV_COMPRA` |
| `SAVING` | Compras | fluxo | Σ saving realizado apurado no período, sem os contestados | `cmp_savings` | `CMP_SAVINGS` |
| `HEADCOUNT` | RH | posição | admitidos até o fim do período e não desligados até ele | `funcionarios` | `RH_FUNCIONARIOS` |
| `TURNOVER` | RH | fluxo | ((admissões + desligamentos) ÷ 2) ÷ headcount médio (início e fim) × 100 | `funcionarios` | `RH_FUNCIONARIOS` |
| `SLA_CUMPRIDO` | Serviços | fluxo | resolvidos no prazo ÷ resolvidos com prazo no período × 100 | `srv_chamados` | `SRV_CHAMADOS` |
| `CHAMADOS_ABERTOS` | Serviços | posição | chamados não resolvidos/encerrados/cancelados | `srv_chamados` | `SRV_CHAMADOS` |
| `CONTRATOS_VIGENTES` | Contratos | posição | Σ valor atual dos contratos de receita vigentes | `ctr_contratos` | `CTR_CONTRATOS` |
| `CONTRATOS_A_VENCER` | Contratos | fluxo | vigentes com fim de vigência no período | `ctr_contratos` | `CTR_CONTRATOS` |

### Rastreio até o documento

`GET /api/bi/metricas/{codigo}/documentos` devolve:

- o valor;
- a lista de documentos do mesmo filtro, com data, parceiro, valor e link:
  - nota/pedido → `/movimentos/{id}`;
  - título → ficha do título;
  - oportunidade, lançamento, saldo, saving, funcionário, chamado ou contrato → a tela de origem;
- `confere`: nas métricas aditivas, se a soma dos documentos reproduz o número.

Os KPIs rastreiam por componente: cada métrica da fórmula, com os seus documentos.

## KPIs com metas e desvios

- **Fórmula:** expressão sobre os códigos do catálogo, com números, `+ − * /`, parênteses e `abs`, `min`, `max`
  (ex.: `MARGEM_BRUTA / RECEITA_LIQUIDA * 100`).
  - A árvore sintática é conferida nó a nó; qualquer outra construção é recusada.
  - Divisão por zero dá "sem valor", não erro.
- **Desvio:** valor − meta, e % sobre |meta|.
  - Situação OK se não há desvio desfavorável (pelo sentido "maior é melhor" ou "menor é melhor").
  - ATENÇÃO até a tolerância; CRÍTICO além dela. É a mesma regra dos indicadores da Controladoria.
- **Histórico:** mês a mês contra a meta. Só existe para KPIs feitos de métricas de fluxo.
- **Indicadores padrão:** "Carregar indicadores padrão" cria dez KPIs (margem %, devolução %, inadimplência,
  cobertura de caixa, margem EBITDA, giro, conversão, SLA, turnover, faturamento). Não duplica se rodar de novo.

## Construtor de relatórios e relatórios prontos

- **Consulta:** escolhe o dataset (um cubo de `consultas.cubos`), os campos (agrupamentos) e as métricas
  (medidas), mais filtros, ordenação, limite e período.
  - Filtro: campo, operador (`= != in contem > >= < <=`), valor e tipo. No `in`, os valores vão separados por `;`.
  - A execução usa `cubos.consultar`, com as filiais do usuário e a permissão do cubo.
- **Relatórios prontos:** AGING, MARGEM, FLUXO, INDICADORES e EXECUTIVO, com parâmetros guardados. Cada tela
  pronta tem "Salvar como modelo".
- **Exportação:** xlsx, pdf ou csv, por `consultas.exportacao`. Só quando o relatório marca "exportação
  autorizada".

## Telas financeiras e de vendas

- **Aging:**
  - Saldo na data de corte = valor − baixas não estornadas até o corte. Por isso a data de corte é histórica de
    verdade.
  - Ficam de fora os títulos cancelados, em acordo e os adiantamentos.
  - Faixas: de 1 a 8 limites crescentes.
  - Encargos por `financeiro.encargos`: juros pro rata, multa após carência e desconto de antecipação.
- **Margem de contribuição:**
  - Fórmula: receita líquida − CMV − frete − comissão.
  - A comissão é a apurada no comercial para a nota (`crm_comissoes`, origem NOTA). Sem apuração, estima pelo
    percentual do vendedor sobre bruto − desconto (marcada com `*`).
  - O frete destacado na nota é tratado como custo de entrega (CIF).
  - Agrupa por SKU, marca (classificação do produto), canal (equipe comercial do vendedor), vendedor, cliente
    ou nota.
- **Projeção de caixa:**
  - Base em `tesouraria.fluxo_projetado`: títulos pela previsão de baixa, pedidos aprovados pela condição de
    pagamento e recorrências.
  - As entradas são multiplicadas pela probabilidade de recebimento. Padrão: otimista 100%; realista
    100% − inadimplência atual; pessimista 100% − 2 × inadimplência.
  - Saldo inicial: as contas da coligada (ou a conta escolhida) até a véspera.
  - Os dias abaixo do saldo mínimo viram alerta.

## Previsão (método)

Sem bibliotecas de ML; todo número pode ser refeito à mão.

1. **Série:** a métrica de fluxo mês a mês, nos últimos *janela* meses completos (o mês corrente fica fora).
   Conta-se a partir do primeiro mês com movimento.
2. **Métodos:**

   | Método | Exige | Como prevê |
   |---|---|---|
   | Média móvel | 3 meses | média dos últimos 3 meses, igual em todo o horizonte |
   | Tendência linear | 4 meses | reta de mínimos quadrados y = a + b·t, projetada |
   | Sazonal | 13 meses | a mesma reta + efeito aditivo do mês do calendário (média de y − reta dos meses de mesmo número, centrada em zero) |

3. **Intervalo:** previsto ± z·σ, com z = 1,2816 (80%), 1,6449 (90%) ou 1,96 (95%) e σ o desvio dos resíduos
   (n − 2 graus de liberdade nos métodos com reta).
   - Na reta, σ é ampliado por √(1 + 1/n + (t − t̄)²/Sxx).
   - Na média móvel, por √h.
   - Com histórico não negativo, a previsão e o limite inferior não descem de zero.
4. **Validação:** MAPE fora da amostra. Para cada um dos últimos meses (até 3, sem descer do mínimo do método),
   ajusta-se com os meses anteriores e prevê-se um passo à frente. Sem histórico para isso, o MAPE é dentro da
   amostra, e a tela diz qual dos dois foi usado.
5. **Previsto × realizado:** os meses previstos que já fecharam são comparados com o realizado, dizendo se caíram
   dentro do intervalo.
6. **Versão do conjunto de dados:** fica guardada com as filiais do escopo. "Recalcular" refaz com os dados
   atuais.

## Anomalias, alertas e agendamentos

- **Anomalias:** regras por processo (pagamentos, recebimentos, vendas, compras) numa janela de dias.
  - **Z-score:** sinaliza o documento cujo valor fica a k desvios-padrão (população) acima da média da janela.
    Exige 5 documentos; k vai de 1 a 10.
  - **Duplicidade:** mesmo parceiro e mesmo valor a até N dias (0 a 30).
  - Rodar de novo não duplica alerta. O responsável é avisado.
  - O alerta vai de aberto para em revisão e depois para encerrado, com decisão (procedente/improcedente) e
    justificativa obrigatória.
- **Alertas gerenciais:**
  - Gatilho: métrica ou KPI, operador e limite numa janela (mês atual, últimos 30 dias…).
  - Ao disparar, abre uma notificação e avisa os destinatários pelo serviço de notificações (sino; e-mail quando
    o SMTP está configurado).
  - Disparos seguidos não repetem o aviso.
  - Sem reconhecimento após N horas, escala para o usuário indicado.
  - Quando a condição deixa de valer, a notificação fica resolvida.
  - A rotina `bi_alertas` do agendador avalia os alertas ativos no máximo a cada 15 minutos.
- **Relatórios agendados:**
  - Periodicidade diária, semanal, mensal ou cron de 5 campos, no fuso escolhido (fusos brasileiros com
    deslocamento fixo).
  - A rotina `bi_relatorios_agendados` gera o arquivo das agendas vencidas, guarda a execução com um token e
    avisa os destinatários com o link `/bi/agendados?execucao=ID`.
  - O download exige login, a permissão, o token, estar dentro da validade e ser destinatário.
  - Falha vira execução ERRO e avisa o dono.
  - Destinatários precisam de acesso à coligada e de consulta em `BI_AGENDADOS`.

## Auditoria de dados

| Entidade | Regra | Confere |
|---|---|---|
| TITULOS | SALDO_TITULO | saldo = valor − baixas não estornadas |
| TITULOS | STATUS_TITULO | situação coerente com o saldo |
| TITULOS | VENCIMENTO_EMISSAO | vencimento não anterior à emissão |
| TITULOS | TITULO_ORFAO | título em aberto de movimento cancelado ou inexistente |
| MOVIMENTOS | TOTAL_PRODUTOS | total de produtos = soma dos itens |
| MOVIMENTOS | NOTA_SEM_TITULO | nota concluída com efeito financeiro tem títulos |
| CONTABIL | PARTIDAS_DOBRADAS | débitos = créditos em cada lançamento |
| ESTOQUE | SALDO_NEGATIVO | saldo de estoque não negativo |
| PARCEIROS | DOCUMENTO_INVALIDO | CPF/CNPJ com dígitos verificadores válidos |

Cada execução guarda:

- o momento da leitura (`origem_dataset`);
- os registros analisados e inválidos;
- a divergência monetária (Σ |diferença|);
- as inconsistências: documento com link, campo, encontrado, esperado e diferença.

Tratar exige descrição. Com todas tratadas, a auditoria fica TRATADA.

## Tabelas

`bi_indicadores`, `bi_relatorios`, `bi_dashboards`, `bi_dashboard_cards`, `bi_agendamentos`, `bi_execucoes`,
`bi_alertas`, `bi_alerta_notificacoes`, `bi_regras_anomalia`, `bi_anomalias`, `bi_previsoes`,
`bi_previsao_pontos`, `bi_auditorias`, `bi_inconsistencias`.

Nenhuma coluna foi acrescentada a tabelas existentes.

## Testes

`backend/tests/test_bi.py`. Cada tela tem um caminho feliz conferido contra dados criados no teste e uma
recusa de regra (422):

- painel e rastreio do faturamento até a nota, com isolamento por filial e permissão;
- KPI de margem % com fórmula inválida;
- construtor com total do cubo e campo fora do dataset;
- dashboard com medidor e linha de posição;
- aging com corte histórico, encargos e faixas fora de ordem;
- margem por nota e agrupamento inválido;
- projeção com probabilidade e horizonte > 365;
- previsão linear exata e histórico insuficiente;
- anomalias (z-score, duplicidade, decisão) e sensibilidade inválida;
- alerta com escalonamento e resolução, e indicador desconhecido;
- agendamento com a rotina, o arquivo protegido e cron inválido;
- auditoria de saldo corrompido com tratamento e regra de outra entidade; as regras não acusam nada nos dados de
  demonstração.

## Lacunas conhecidas

- **Métricas de posição** (saldo a receber, estoque, pipeline, headcount fora do RH) são a foto atual: não há
  série histórica nem previsão para elas. O aging é a exceção: reconstrói o saldo na data de corte pelas baixas.
- **Metas:** cada KPI tem uma meta só, válida para qualquer período. Metas por competência ficam nos indicadores
  da Controladoria (`/controladoria/indicadores`).
- **Margem:**
  - não desconta devoluções (elas aparecem na métrica `DEVOLUCOES`);
  - o frete é o destacado na nota, não o custo real do conhecimento de transporte;
  - o canal vem da equipe comercial do vendedor; venda sem vendedor fica "(sem canal)".
- **EBITDA:** identifica depreciação e amortização pela descrição da conta. Falta um campo no plano de contas.
- **Fusos:** deslocamento fixo (o Brasil não tem horário de verão desde 2019). Fusos fora do Brasil, só UTC.
- **E-mail:** sai pelo serviço de notificações, só com SMTP configurado. O arquivo não vai anexo: o destinatário
  baixa pelo link protegido.
- **Anomalias:** z-score sobre a janela inteira do processo, não por parceiro. Sem modelos de ML.
- **Dashboards:** a grade é por posição e largura; não há arrastar e soltar. O compartilhamento por perfil usa
  ids de perfis.
- **Auditoria:** regras fixas no código. Não há editor de regras novas pela tela.

## V10

Pacote E. O painel executivo, abaixo de 480 px, entra em modo compacto (só indicadores, sem gráfico; V10-BI-02). Em Alertas gerenciais, cada notificação ganha "Falso positivo" (pede o motivo, encerra o alerta e a tarefa ligada) e um aviso lista os alertas com falsos positivos repetidos como candidatos a revisão do limite. A rota `GET /bi/alertas/notificacoes` passou a devolver `falso_positivo`.
