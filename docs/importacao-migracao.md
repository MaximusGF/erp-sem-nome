# Central de importações: entidades de migração, conectores, agendamento, aprovação e pendências

Arquivos em `backend/app/modules/importacao`:

| Arquivo | Conteúdo |
|---|---|
| `entidades_extra.py` | Entidades novas |
| `extra.py` | Conectores, agendamento, aprovação e pendências |
| `extra_router.py` | Rotas, em `/api/importacao` |
| `extra_models.py` | Tabelas |

Calendário de obrigações, em `backend/app/modules/fiscal`:

- `obrigacoes.py`;
- rotas em `apuracao_router.py`, em `/api/fiscal/obrigacoes-acessorias`.

Menu: Integrações → Central de importações e telas vizinhas; Fiscal → Obrigações acessórias.

## Entidades de migração

As entidades novas seguem as mesmas regras das já existentes:

- passam pelas regras do domínio;
- cada linha tem o seu estado;
- a reversão compensa sem apagar histórico.

| Entidade | O que faz | Reversão |
|---|---|---|
| `FILIAIS` | Filial da coligada. O CNPJ precisa ter a raiz da coligada; deduplica pelo CNPJ | inativa |
| `PLANO_CONTAS` | Conta na ordem do arquivo (a superior antes da subconta). Tipo S/A, natureza D/C e regras de estrutura do plano | exclui; com movimento ou subconta, inativa |
| `CENTROS_CUSTO` | Centro de custo por código | inativa |
| `SALDOS_CONTABEIS` (abertura) | Um lançamento por conta contra a contrapartida, na data de corte | estorno |
| `REGRAS_FISCAIS` | Regra de tributação com a validação da tela (CFOP × operação, CST × alíquotas) | desativa |
| `OBRIGACOES` | Obrigação acessória da filial (prazo pelo dia e pelos meses após a competência) | exclui; com entrega, desativa |
| `PROCESSOS` | Nível de alçada (processo, sequência, faixa de valor, perfil ou aprovador) | desativa o nível |
| `CONFIGURACOES` | Ver abaixo | devolve o valor anterior |
| `HISTORICO_LEGADO` | Registro do sistema antigo, só para consulta. Colunas extras vão para os detalhes | exclui |
| `MARCACOES_PONTO` | Marcação do relógio (ver abaixo) | exclui |
| `NFE_ENTRADA` | XML avulso ou ZIP (ver abaixo) | cancela o movimento e rejeita a entrada |
| `PERFIS` | Uma linha por perfil × recurso. As ações são conferidas no catálogo de recursos e somadas às existentes (a carga nunca tira acesso) | devolve as ações anteriores; permissão nova é retirada |
| `FOLHA_HISTORICA` (histórica) | Holerite de mês já encerrado, achado por matrícula ou CPF. Confere líquido = proventos − descontos; não recalcula | exclui |
| `FERIAS_RESCISOES` (histórica) | `evento` FERIAS (período aquisitivo de até 12 meses, gozo + abono até 30 dias) ou RESCISAO (marca o funcionário como demitido) | exclui; a rescisão reativa o funcionário |
| `PRECOS` | Preço por tabela e produto (SKU). Cria a tabela se não existir; altera preço só com "atualizar existentes" | devolve o preço anterior; preço novo é retirado |
| `FORNECEDORES` | Parceiro como fornecedor; um cliente já cadastrado ganha o papel de fornecedor | exclui o que a carga criou |
| `COMPRAS_HISTORICO`, `VENDAS_HISTORICO`, `ORCAMENTOS_HISTORICO` (histórica) | Documento do sistema antigo guardado para consulta pelo CPF/CNPJ do parceiro. Não gera OC, movimento nem título | exclui |
| `CONTRATOS` | Contrato assinado no sistema antigo, sem minuta nem fluxo de aprovação. No modo operacional entra **vigente** (recusa o que já venceu); no histórico entra **encerrado** (recusa o que está em vigor). O já faturado lá (`valor_faturado` até a competência `faturado_ate`) vira uma parcela faturada sem título, e o cronograma gera só o saldo. Valida tipo, vigência, reajuste (12 meses no mínimo) e contraparte cadastrada | exclui; bloqueada se o contrato já tem título, aditivo, medição ou outro movimento no ERP |

- **`CONFIGURACOES`:** grava três tipos de parâmetro:
  - `CONTABIL`: parâmetro → conta;
  - `FINANCEIRO`: qualquer parâmetro financeiro, com o tipo conferido;
  - `FISCAL_UF`: alíquota interna e FCP da UF.
- **`MARCACOES_PONTO`:**
  - **Origem:** AFD do relógio (Portaria 671/2021 ou 1510/2009, detectado sozinho) ou planilha.
  - **Funcionário:** achado pelo CPF, PIS ou matrícula.
  - **Duplicidade:** a mesma marcação não entra duas vezes.
  - **Jornada:** a apuração (horas extras, banco de horas) é da folha, na lane B.
- **`NFE_ENTRADA`:**
  - Cada nota entra na fila de entrada fiscal.
  - É escriturada quando não tem pendência; com pendência, fica na fila.
  - Recusa XML destinado a outra filial.

Também mudou:

- **Correção:** a reversão de `LANCAMENTOS` agora estorna de fato. Antes ela não achava o lançamento, porque faltava
  a origem.
- **Reversão de atualizações:** cargas que atualizam registros (configurações) também são revertidas.

## Conectores e agendamentos — permissão `IMP_CONECTORES`

Os conectores trazem as linhas direto do sistema antigo, sem arquivo:

- **Banco legado:**
  - DSN do SQLAlchemy, guardado cifrado.
  - Só aceita uma instrução SELECT/WITH, sem comandos de alteração.
  - Roda em transação somente leitura (PostgreSQL, SQLite, MySQL) e com limite de linhas.
  - Drivers no container: PostgreSQL, SQLite, Oracle (`oracledb`, modo thin, sem Oracle Client), SQL Server
    (`pymssql`) e MySQL/MariaDB (`pymysql`).
  - DSN de exemplo:
    - Oracle: `oracle+oracledb://usuario:senha@host:1521/?service_name=ORCL`;
    - SQL Server: `mssql+pymssql://usuario:senha@host:1433/banco`;
    - MySQL/MariaDB: `mysql+pymysql://usuario:senha@host:3306/banco`.
- **API:**
  - GET com cabeçalhos guardados cifrados (token).
  - A lista vem do caminho informado no JSON (ex.: `dados.itens`), com paginação pela URL da próxima página (até
    50 páginas).

**Mapeamento:** as colunas da origem são mapeadas para os campos do ERP como no arquivo.

**Testar:** mostra as colunas e as 20 primeiras linhas sem criar carga.

**Executar:**

- cria a carga e valida;
- com **executar automático**, a carga sem pendência e sem aprovação exigida já entra.

**Agendamento:**

- frequência horária, diária (hora) ou semanal (dia e hora);
- a rotina `importacoes_agendadas` do agendador roda os conectores vencidos em nome de quem configurou;
- cada rodada fica no histórico do conector.

## Aprovação da carga — permissão `IMP_CARGAS` (ação `aprovar`)

- **Regra:** por entidade (ou todas), com valor e/ou quantidade mínima de linhas. A carga que cai na regra só executa
  aprovada.
- **Segregação:** quem carregou ou pediu não aprova. A regra pode restringir o aprovador a um perfil.
- **Rejeição:** exige motivo.
- **Validade:** a aprovação vale para as linhas aprovadas (checksum). Se a carga for revalidada com outros dados, é
  preciso aprovar de novo.

## Pendências e de-para

- **Pendências:** linhas com erro nas cargas abertas, agrupadas pela causa, com o campo e o valor sugeridos para o
  de-para.
- **De-para:**
  - troca o valor da origem pelo do ERP (código de natureza, cliente, conta...) na entidade, ou em todas;
  - vale nas próximas cargas;
  - revalida as cargas abertas.
- **Correção de linha:** edita os dados de uma linha e revalida a carga.

## Obrigações acessórias — permissão `FIS_OBRIGACOES`

- **Cadastro:** código, esfera e periodicidade (mensal, trimestral, anual), dia do prazo e meses após a competência.
  A anual tem o mês do prazo.
- **Dia inexistente:** um dia que não existe no mês vira o último dia (31 em junho → 30).
- **Calendário:** prazo de cada competência e situação: a entregar, vence hoje, vencida, entregue ou entregue com
  atraso.
- **Entrega:** registrada com recibo.
- **Malha fiscal:** a obrigação vencida sem entrega aparece na malha.

Testes:

- `backend/tests/test_importacao_extra.py`;
- `backend/tests/test_importacao.py`;
- `backend/tests/test_apuracao_fiscal.py`, no trecho das obrigações.
