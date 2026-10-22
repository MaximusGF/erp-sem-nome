/* =====================================================================
   LEVANTAMENTO DO RM DA EMPRESA (somente leitura)
   Rode cada bloco em Consultas SQL do RM (ou no SQL Server Management Studio),
   exporte o resultado para Excel/CSV e salve na pasta docs/levantamento/.
   Nenhum bloco altera dados; nenhum traz dados pessoais de clientes ou funcionários.
   Sintaxe SQL Server. Se o banco for Oracle, troque INFORMATION_SCHEMA por ALL_TAB_COLUMNS.
   ===================================================================== */

/* 1. Tabelas do RM com quantidade de linhas (mostra quais módulos a empresa usa) */
SELECT t.name AS tabela, SUM(p.rows) AS linhas
FROM sys.tables t JOIN sys.partitions p ON p.object_id = t.object_id AND p.index_id IN (0, 1)
GROUP BY t.name HAVING SUM(p.rows) > 0
ORDER BY t.name;

/* 2. Colunas das tabelas centrais de cada módulo */
SELECT TABLE_NAME, ORDINAL_POSITION, COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH, IS_NULLABLE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME IN (
  -- Financeiro
  'FLAN','FLANBAIXA','FXCX','FCXA','FTDO','FCFO','FBORDERO','FACORDO','FCHEQUE','FLANRATCCU','FPARAM',
  -- Estoque, compras e faturamento
  'TMOV','TITMMOV','TTMV','TPRD','TPRODUTO','TLOC','TCPG','TTRBMOV','TMOVRAT',
  -- Contábil
  'CCONTA','CLANCAMENTO','CPARTIDA','CPERIODO','CHISTORICO',
  -- Fiscal
  'DCFOP','DTRIBUTACAO','DLAF',
  -- Folha / RH
  'PFUNC','PEVENTO','PFFINANC','PSECAO','PFUNCAO',
  -- Segurança e estrutura
  'GCOLIGADA','GFILIAL','GUSUARIO','GPERFIL','GPERMIS','GUSRPERFIL','GSISTEMA','GCONSSQL'
)
ORDER BY TABLE_NAME, ORDINAL_POSITION;

/* 3. Status usados nos lançamentos financeiros e nas baixas */
SELECT PAGREC, STATUSLAN, COUNT(*) AS qtde FROM FLAN GROUP BY PAGREC, STATUSLAN ORDER BY 1, 2;
SELECT STATUS, COUNT(*) AS qtde FROM FLANBAIXA GROUP BY STATUS;
SELECT COMPENSADO, COUNT(*) AS qtde FROM FXCX GROUP BY COMPENSADO;

/* 4. Parametrização (cadastros de configuração, sem dados pessoais) */
SELECT * FROM FTDO;                                   -- tipos de documento
SELECT * FROM TTMV;                                   -- tipos de movimento e seus parâmetros
SELECT CODCOLIGADA, CODCXA, DESCRICAO FROM FCXA;      -- contas/caixas (sem saldo)
SELECT CODCOLIGADA, CODSISTEMA, CODPERFIL, NOME FROM GPERFIL;  -- perfis de acesso
SELECT CODSISTEMA, NOMESISTEMA FROM GSISTEMA;         -- módulos
SELECT CODCOLIGADA, NOMEFANTASIA FROM GCOLIGADA;      -- coligadas
SELECT CODCOLIGADA, CODFILIAL, NOMEFANTASIA FROM GFILIAL;
SELECT CODCOLSENTENCA, CODSENTENCA, TITULO FROM GCONSSQL;      -- consultas SQL existentes (títulos)
