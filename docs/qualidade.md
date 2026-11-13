# Qualidade e conformidade (Atlas ERP-0258 a ERP-0268)

Módulo `backend/app/modules/qualidade`, frente do Claude 2. Telas em `frontend/src/pages/qualidade.tsx`,
rotas da API em `/api/qualidade/...`, testes em `backend/tests/test_qualidade.py`.

## 1. Como a qualidade se liga ao estoque

A qualidade não escreve nas tabelas do estoque. Ela bloqueia e libera lotes por `estoque.wms.situacao_lote` e lê o
saldo do lote por `wms.localizacao_lote`. Lote bloqueado sai do disponível (`quantidade_disponivel`) e não pode ser
consumido.

| Documento | Bloqueia o lote | Libera o lote |
|---|---|---|
| Inspeção em estoque (`bloquear_lote`) | ao iniciar | aprovada, cancelada ou reprovada → a quarentena assume |
| Quarentena | ao criar, item a item | na decisão: `LIBERAR` solta; `RETRABALHAR`, `DEVOLVER` e `SUCATEAR` mantêm bloqueado |
| NC com `bloqueio_estoque` | abre a quarentena do lote | pela quarentena |

O lote só volta a `LIBERADO` quando nenhum outro documento da qualidade ainda o retém (`soltar_lote`).

A inspeção de recebimento (ERP-0259) é a mesma da quarentena de recebimento do estoque (`est_inspecoes`). Medição e
decisão ficam em Estoque → Qualidade de recebimento; a qualidade mostra a inspeção pelo pedido, recebimento,
nota e fornecedor e abre a não conformidade do lote rejeitado ou liberado com desvio.

## 2. Telas

| Tela | Rota | O que faz |
|---|---|---|
| Painel | `/qualidade/painel` | NC abertas por severidade, CAPA vencidas, quarentenas retidas, inspeções, reclamações atrasadas, instrumentos vencidos, custo da não qualidade do mês |
| ERP-0258 Plano de controle | `/qualidade/planos` | produto ou processo, norma, etapa, característica, método, amostra, critério de aceite, frequência e parâmetros com limites; `RASCUNHO → VIGENTE` com aprovação por outro usuário; a revisão cria a versão seguinte e torna a anterior `OBSOLETO` |
| ERP-0259 Inspeção de recebimento | `/qualidade/recebimento` | pedido, recebimento, NF, fornecedor, SKU, lote, quantidade recebida e inspecionada, defeitos e critérios; NC do lote reprovado |
| ERP-0260 Inspeção em estoque | `/qualidade/inspecoes` | tipos `ESTOQUE`, `PROCESSO` e `FINAL`; `ABERTA → EM_INSPECAO → APROVADA/REPROVADA`; amostra fora do limite do plano é não conforme; o número de amostras precisa atingir o plano; reprovada abre NC e quarentena |
| ERP-0261 Não conformidades | `/qualidade/nao-conformidades` | origem, severidade, produto/lote ou serviço, responsável, evidências; `ABERTA → EM_ANALISE → EM_TRATAMENTO → ENCERRADA` |
| ERP-0262 Quarentena e liberação | `/qualidade/quarentenas` | local, motivo, documento da qualidade e itens retidos por lote; decisão por item com laudo, autorizada por quem não reteve |
| ERP-0263 CAPA | `/qualidade/capas` | corretiva (de NC analisada) ou preventiva; causa raiz e método; ações com responsável, prazo e evidência; `ABERTA → EM_EXECUCAO → EM_VERIFICACAO → ENCERRADA` |
| ERP-0264 Auditorias internas | `/qualidade/auditorias` | programa, norma, processo, auditor e auditado; achados durante a execução; `PLANEJADA → EM_EXECUCAO → CONCLUIDA → ENCERRADA` |
| ERP-0265 Homologação de fornecedores | `/qualidade/homologacoes` | critérios com peso e nota (0 a 10), pontuação ponderada, decisão com validade |
| ERP-0266 Certificações e calibrações | `/qualidade/calibracoes` | instrumentos com tolerância e periodicidade; calibração por pontos (desvio calculado); efetivar aprova ou reprova |
| ERP-0267 Reclamações e garantia | `/qualidade/reclamacoes` | cliente, produto, NF de venda, lote/série, severidade e evidências; `ABERTA → EM_ANALISE → RESPONDIDA → ENCERRADA` |
| ERP-0268 Indicadores e melhorias | `/qualidade/indicadores` | métrica, meta e sentido; apuração mensal com variação, resultado e custo da não qualidade; plano de melhoria |

## 3. Regras principais

- **NC:** crítica com lote exige bloqueio do estoque; origem `FORNECEDOR` exige fornecedor e `CLIENTE` exige
  cliente. O encerramento exige análise (causa provável), nenhuma CAPA em andamento, ao menos uma evidência,
  CAPA encerrada e eficaz quando a severidade é alta ou crítica, e a quarentena da NC já decidida.
- **CAPA:** corretiva só para NC já analisada (a NC passa a `EM_TRATAMENTO`); prazo das ações até a data limite;
  concluídas as ações (cada uma com evidência), vai para verificação. A eficácia é verificada por quem não é o
  dono; ineficaz volta para execução com nova ação obrigatória.
- **Auditoria:** achado `NC_MENOR` ou `NC_MAIOR` abre NC com origem `AUDITORIA` na conclusão; só se encerra com
  essas NC encerradas ou canceladas.
- **Homologação:** uma avaliação em aberto por fornecedor e categoria; pesos somam 100 e nota abaixo de 5 exige
  evidência; criticidade alta exige certificação com validade e documentos legais; matéria-prima ou criticidade
  alta exige avaliação de capacidade. 70 ou mais homologa; 50 a 69 homologa com condição; abaixo de 50 reprova. Condicional e
  reprovação exigem justificativa. Validade de 12 meses (criticidade alta) ou 24 meses. A decisão atualiza a
  situação do fornecedor no cadastro (`cadastros.mestres`), que compras consulta.
- **Calibração:** efetivar exige certificado. Todos os desvios dentro da tolerância do instrumento aprovam e
  renovam a validade (próxima validade informada ou execução + periodicidade); qualquer desvio fora reprova e
  bloqueia o instrumento. Instrumento vencido ou bloqueado não é aceito na inspeção.
- **Reclamação:** prazo de resposta pela severidade (crítica 1 dia, alta 3, média 5, baixa 10). Procedente exige
  evidência e abre NC com origem `CLIENTE`; improcedente só se responde como improcedente. Sem aceite do cliente,
  volta para análise.
- **Indicadores:** métricas `NC_REGISTRADAS`, `CUSTO_NAO_QUALIDADE` (custo das NC + reclamações),
  `TAXA_REJEICAO_RECEBIMENTO`, `RECLAMACOES`, `CAPA_NO_PRAZO`, `CALIBRACOES_VENCIDAS` ou `MANUAL`. Competência
  `NAO_ATINGIDO` fica pendente de plano de melhoria, que pode abrir uma CAPA preventiva.
- Todo documento grava eventos (`qua_eventos`) mostrados na trilha de cada tela.

## 4. Interface para outros módulos

| Função (`qualidade.service`) | Uso |
|---|---|
| `abrir_nao_conformidade(db, filial, ...)` | outro módulo registra NC (produção, serviços) |
| `criar_inspecao(db, filial, InspecaoIn, usuario_id)` | produção abre inspeção `PROCESSO` ou `FINAL` |
| `instrumento_apto(...)` | manutenção e produção conferem se o instrumento está calibrado |
| `fornecedor_homologado(...)` | compras confere a homologação vigente |

## 5. Permissões

Grupo `QUALIDADE` em `seguranca/recursos.py`: `QUA_PAINEL`, `QUA_PLANOS` (aprovar, revisar), `QUA_INSPECOES`
(inspecionar, concluir, cancelar), `QUA_NC` (analisar, encerrar, cancelar), `QUA_QUARENTENA` (decidir,
cancelar), `QUA_CAPA` (executar, verificar, cancelar), `QUA_AUDITORIAS` (executar, concluir, encerrar,
cancelar), `QUA_HOMOLOGACAO` (avaliar, suspender), `QUA_CALIBRACAO` (efetivar, bloquear), `QUA_RECLAMACOES`
(analisar, responder, encerrar, cancelar) e `QUA_INDICADORES` (apurar). A inspeção de recebimento usa
`EST_QUALIDADE`, do estoque.

## 6. O que fica de fora

- Evidências, laudos e certificados são referências (nome do arquivo ou documento), sem upload; o arquivo fica
  na gestão documental.
- Não há geração de título financeiro para custo de reclamação ou devolução: o custo é registrado e entra no
  indicador de custo da não qualidade.

## V10 — pacote B

- Inspeção de produção reprovada abre 1 NC (origem processo, uma por inspeção) e bloqueia o lote da OP (AUT-029).
- Ao concluir as ações da CAPA, grava `data_verificacao_prevista` (14 dias se grave, 1 dia nos demais), avisa os
  verificadores elegíveis; a rotina `cobrar_eficacia_capa` cobra uma vez por dia (AUT-081).
- Rotina diária `detectar_reincidencia`: 3 chamados do mesmo produto em 30 dias abrem 1 NC (a 4ª entra na mesma), NC de
  fornecimento quando há fornecedor, e chamado após CAPA eficaz reabre a CAPA (AUT-015, F11, F29).
- Dev: `qualidade/eficacia_v10.py`, `qualidade/reincidencia_v10.py`; testes `test_v10_B_eficacia_capa.py`, `test_v10_B_reincidencia.py`.
