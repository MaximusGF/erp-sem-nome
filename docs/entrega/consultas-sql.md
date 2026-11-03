# Consultas SQL prontas para os usuários

Consultas para a tela **Análise → Consultas SQL**, organizadas por módulo. **Todas foram executadas no banco do sistema em 03/11/2026**, pela mesma validação e execução da tela, e rodaram sem erro. Copie, cole em **Nova consulta** (ou edite uma existente), salve e execute.

## Como a tela funciona

| Regra | O que significa |
|---|---|
| Só leitura | Aceita `SELECT` e `WITH ... SELECT`. `INSERT`, `UPDATE`, `DELETE`, `DROP` e afins são recusados |
| Um comando por vez | `;` separando dois comandos é recusado |
| Sem catálogo do banco | `information_schema` e tabelas de sistema do banco são recusadas |
| Tabelas protegidas | Usuários, acessos, sessões, senhas, certificados, chaves de API, integrações e auditoria não podem ser lidas |
| Limite | Até 20.000 linhas e 30 segundos por execução |
| Parâmetros | `:nome` vira um campo para o usuário preencher na execução (ex.: `:inicio`, `:codigo`) |
| Variáveis da sessão | `:$CODCOLIGADA` (id da empresa ativa no topo), `:$CODFILIAL` (id da filial ativa), `:$CODUSUARIO` (id do usuário) |

**Dicas para não dar erro:**

- Use apelidos curtos nas tabelas (`t`, `pa`, `f`) e sempre prefixe as colunas (`t.saldo`), para evitar coluna ambígua.
- Datas em parâmetro: compare com `CAST(:inicio AS DATE)`.
- Texto: `LOWER(p.nome) LIKE LOWER(:nome)` e informe o valor com `%`, por exemplo `%silva%`.
- Não use como apelido palavras de comando (`into`, `set`, `do`, `lock`, `call`): a tela recusa.
- Valores de situação são em maiúsculas e sem acento: `ABERTO`, `PARCIAL`, `BAIXADO`, `CANCELADO`, `VIGENTE`, `ATIVO`.
- Editou o SQL? Clique em **Salvar** antes de **Executar**.

## Listar as tabelas do sistema

O catálogo do banco é bloqueado por segurança. Para listar as tabelas e colunas que você pode consultar, use as visões do Dicionário de dados (disponíveis a partir da atualização que traz o dicionário; também aparecem no painel lateral da tela):

```sql
SELECT modulo, tabela, descricao, colunas
FROM vw_dicionario_tabelas
ORDER BY modulo, tabela
```

```sql
SELECT tabela, coluna, tipo, descricao, referencia
FROM vw_dicionario_colunas
WHERE modulo = :modulo
ORDER BY tabela, coluna
```

Enquanto o dicionário não estiver no ar, a lista completa está em `docs/referencia/modelo-dados.md`.

## Estrutura

### 1. Empresas e filiais

```sql
SELECT c.codigo AS cod_empresa, c.razao_social AS empresa, f.codigo AS cod_filial, f.nome_fantasia AS filial,
       f.cnpj, f.cidade, f.uf, f.ativa
FROM filiais f
JOIN coligadas c ON c.id = f.coligada_id
ORDER BY c.codigo, f.codigo
```

Colunas do resultado: cod_empresa, empresa, cod_filial, filial, cnpj, cidade, uf, ativa.

### 2. Filiais da empresa ativa

```sql
SELECT f.codigo, f.nome_fantasia, f.cnpj, f.cidade, f.uf
FROM filiais f
WHERE f.coligada_id = :$CODCOLIGADA
ORDER BY f.codigo
```

Colunas do resultado: codigo, nome_fantasia, cnpj, cidade, uf.

### 3. Perfis de acesso cadastrados

```sql
SELECT p.sistema, p.codigo, p.nome, p.ativo
FROM perfis p
ORDER BY p.sistema, p.codigo
```

Colunas do resultado: sistema, codigo, nome, ativo.

## Cadastros

### 4. Clientes e fornecedores

```sql
SELECT p.nome, p.cpf_cnpj, p.cidade, p.uf, p.eh_cliente, p.eh_fornecedor, p.limite_credito, p.bloqueado
FROM parceiros p
WHERE p.ativo
ORDER BY p.nome
```

Colunas do resultado: nome, cpf_cnpj, cidade, uf, eh_cliente, eh_fornecedor, limite_credito, bloqueado.

### 5. Clientes por UF

```sql
SELECT p.uf, COUNT(*) AS clientes
FROM parceiros p
WHERE p.eh_cliente AND p.ativo
GROUP BY p.uf
ORDER BY clientes DESC
```

Colunas do resultado: uf, clientes.

### 6. Parceiro por parte do nome (parâmetro)

```sql
SELECT p.nome, p.cpf_cnpj, p.email, p.telefone
FROM parceiros p
WHERE LOWER(p.nome) LIKE LOWER(:nome)
ORDER BY p.nome
```

Parâmetros na execução: `nome` (ex.: `%a%`)

Colunas do resultado: nome, cpf_cnpj, email, telefone.

### 7. Produtos com preço e custo

```sql
SELECT pr.codigo, pr.descricao, pr.unidade, pr.ncm, pr.preco_venda, pr.custo,
       pr.preco_venda - pr.custo AS margem_unitaria
FROM produtos pr
WHERE pr.ativo
ORDER BY pr.codigo
```

Colunas do resultado: codigo, descricao, unidade, ncm, preco_venda, custo, margem_unitaria.

## Financeiro

### 8. Títulos em aberto com empresa, filial e parceiro

```sql
SELECT c.razao_social AS empresa, f.nome_fantasia AS filial, t.tipo, t.prefixo, t.numero, t.parcela,
       pa.nome AS parceiro, t.emissao, t.vencimento, t.data_previsao_baixa, t.valor, t.saldo, t.status
FROM titulos t
JOIN filiais f    ON f.id = t.filial_id
JOIN coligadas c  ON c.id = f.coligada_id
JOIN parceiros pa ON pa.id = t.parceiro_id
WHERE t.saldo > 0 AND t.status <> 'CANCELADO'
ORDER BY t.vencimento
```

Colunas do resultado: empresa, filial, tipo, prefixo, numero, parcela, parceiro, emissao, vencimento, data_previsao_baixa, valor, saldo, status.

### 9. Saldo a pagar e a receber por empresa

```sql
SELECT c.razao_social AS empresa, t.tipo, COUNT(*) AS titulos, SUM(t.saldo) AS saldo_em_aberto
FROM titulos t
JOIN filiais f   ON f.id = t.filial_id
JOIN coligadas c ON c.id = f.coligada_id
WHERE t.saldo > 0 AND t.status <> 'CANCELADO'
GROUP BY c.razao_social, t.tipo
ORDER BY c.razao_social, t.tipo
```

Colunas do resultado: empresa, tipo, titulos, saldo_em_aberto.

### 10. Títulos vencidos (empresa ativa)

```sql
SELECT t.tipo, t.numero, t.parcela, pa.nome AS parceiro, t.vencimento,
       CURRENT_DATE - t.vencimento AS dias_atraso, t.saldo
FROM titulos t
JOIN filiais f    ON f.id = t.filial_id
JOIN parceiros pa ON pa.id = t.parceiro_id
WHERE f.coligada_id = :$CODCOLIGADA AND t.saldo > 0 AND t.status <> 'CANCELADO' AND t.vencimento < CURRENT_DATE
ORDER BY dias_atraso DESC
```

Colunas do resultado: tipo, numero, parcela, parceiro, vencimento, dias_atraso, saldo.

### 11. Aging do contas a receber por faixa

```sql
SELECT CASE
         WHEN t.vencimento >= CURRENT_DATE THEN '1 - a vencer'
         WHEN CURRENT_DATE - t.vencimento <= 30 THEN '2 - até 30 dias'
         WHEN CURRENT_DATE - t.vencimento <= 60 THEN '3 - 31 a 60 dias'
         WHEN CURRENT_DATE - t.vencimento <= 90 THEN '4 - 61 a 90 dias'
         ELSE '5 - acima de 90 dias' END AS faixa,
       COUNT(*) AS titulos, SUM(t.saldo) AS saldo
FROM titulos t
WHERE t.tipo = 'RECEBER' AND t.saldo > 0 AND t.status <> 'CANCELADO'
GROUP BY 1
ORDER BY 1
```

Colunas do resultado: faixa, titulos, saldo.

### 12. Previsão de caixa por mês (pela previsão de baixa)

```sql
SELECT TO_CHAR(t.data_previsao_baixa, 'YYYY-MM') AS mes,
       SUM(CASE WHEN t.tipo = 'RECEBER' THEN t.saldo ELSE 0 END) AS entradas,
       SUM(CASE WHEN t.tipo = 'PAGAR' THEN t.saldo ELSE 0 END) AS saidas,
       SUM(CASE WHEN t.tipo = 'RECEBER' THEN t.saldo ELSE -t.saldo END) AS saldo_do_mes
FROM titulos t
WHERE t.saldo > 0 AND t.status <> 'CANCELADO'
GROUP BY 1
ORDER BY 1
```

Colunas do resultado: mes, entradas, saidas, saldo_do_mes.

### 13. Baixas do período (parâmetros de data)

```sql
SELECT b.data, t.tipo, t.numero, pa.nome AS parceiro, b.valor, b.juros, b.multa, b.desconto,
       b.valor_movimento, cb.descricao AS conta
FROM baixas b
JOIN titulos t          ON t.id = b.titulo_id
JOIN parceiros pa       ON pa.id = t.parceiro_id
JOIN contas_bancarias cb ON cb.id = b.conta_bancaria_id
WHERE NOT b.estornada AND b.data BETWEEN CAST(:inicio AS DATE) AND CAST(:fim AS DATE)
ORDER BY b.data
```

Parâmetros na execução: `inicio` (ex.: `2026-01-01`), `fim` (ex.: `2026-12-31`)

Colunas do resultado: data, tipo, numero, parceiro, valor, juros, multa, desconto, valor_movimento, conta.

### 14. Despesa por natureza financeira

```sql
SELECT n.codigo, n.descricao, COUNT(*) AS titulos, SUM(t.valor) AS valor_total
FROM titulos t
JOIN naturezas_financeiras n ON n.id = t.natureza_id
WHERE t.tipo = 'PAGAR' AND t.status <> 'CANCELADO'
GROUP BY n.codigo, n.descricao
ORDER BY valor_total DESC
```

Colunas do resultado: codigo, descricao, titulos, valor_total.

## Vendas e compras

### 15. Notas e pedidos com tipo de movimento

```sql
SELECT m.data_emissao, tm.codigo AS tipo, tm.descricao AS tipo_descricao, m.numero, m.serie,
       pa.nome AS parceiro, m.status, m.valor_total
FROM movimentos m
JOIN tipos_movimento tm ON tm.id = m.tipo_id
LEFT JOIN parceiros pa  ON pa.id = m.parceiro_id
ORDER BY m.data_emissao DESC, m.id DESC
```

Colunas do resultado: data_emissao, tipo, tipo_descricao, numero, serie, parceiro, status, valor_total.

### 16. Faturamento por mês (notas de venda concluídas)

```sql
SELECT TO_CHAR(m.data_emissao, 'YYYY-MM') AS mes, COUNT(*) AS notas, SUM(m.valor_total) AS faturamento,
       SUM(m.valor_icms) AS icms
FROM movimentos m
JOIN tipos_movimento tm ON tm.id = m.tipo_id
WHERE tm.classe = 'VENDA' AND tm.efeito_fiscal = 'SAIDA' AND m.status = 'CONCLUIDO'
GROUP BY 1
ORDER BY 1
```

Colunas do resultado: mes, notas, faturamento, icms.

### 17. Produtos mais vendidos

```sql
SELECT pr.codigo, pr.descricao, SUM(i.quantidade) AS quantidade, SUM(i.valor_total) AS valor
FROM movimento_itens i
JOIN movimentos m       ON m.id = i.movimento_id
JOIN tipos_movimento tm ON tm.id = m.tipo_id
JOIN produtos pr        ON pr.id = i.produto_id
WHERE tm.classe = 'VENDA' AND tm.efeito_fiscal = 'SAIDA' AND m.status = 'CONCLUIDO'
GROUP BY pr.codigo, pr.descricao
ORDER BY valor DESC
```

Colunas do resultado: codigo, descricao, quantidade, valor.

### 18. Vendas por vendedor

```sql
SELECT v.nome AS vendedor, COUNT(*) AS notas, SUM(m.valor_total) AS total
FROM movimentos m
JOIN tipos_movimento tm ON tm.id = m.tipo_id
JOIN vendedores v       ON v.id = m.vendedor_id
WHERE tm.classe = 'VENDA' AND m.status = 'CONCLUIDO'
GROUP BY v.nome
ORDER BY total DESC
```

Colunas do resultado: vendedor, notas, total.

### 19. Requisições de compra e situação

```sql
SELECT r.numero, r.titulo, r.setor, r.status, r.prioridade, r.valor_estimado, r.data_necessidade
FROM requisicoes r
ORDER BY r.id DESC
```

Colunas do resultado: numero, titulo, setor, status, prioridade, valor_estimado, data_necessidade.

### 20. Ordens de compra por fornecedor

```sql
SELECT pa.nome AS fornecedor, COUNT(*) AS ordens, SUM(oc.valor_total) AS total, MAX(oc.data_emissao) AS ultima
FROM ordens_compra oc
JOIN parceiros pa ON pa.id = oc.fornecedor_id
GROUP BY pa.nome
ORDER BY total DESC
```

Colunas do resultado: fornecedor, ordens, total, ultima.

## Estoque

### 21. Saldo de estoque por produto e local

```sql
SELECT pr.codigo, pr.descricao, l.codigo AS local, s.quantidade, s.custo_medio,
       s.quantidade * s.custo_medio AS valor_estoque
FROM saldos_estoque s
JOIN produtos pr       ON pr.id = s.produto_id
JOIN locais_estoque l  ON l.id = s.local_id
ORDER BY valor_estoque DESC
```

Colunas do resultado: codigo, descricao, local, quantidade, custo_medio, valor_estoque.

### 22. Produtos abaixo do estoque mínimo

```sql
SELECT pr.codigo, pr.descricao, pr.estoque_minimo, COALESCE(SUM(s.quantidade), 0) AS saldo
FROM produtos pr
LEFT JOIN saldos_estoque s ON s.produto_id = pr.id
WHERE pr.controla_estoque AND pr.ativo
GROUP BY pr.codigo, pr.descricao, pr.estoque_minimo
HAVING COALESCE(SUM(s.quantidade), 0) < pr.estoque_minimo
ORDER BY pr.codigo
```

Colunas do resultado: codigo, descricao, estoque_minimo, saldo.

### 23. Kardex de um produto (parâmetro)

```sql
SELECT k.data, k.tipo, k.quantidade, k.custo_unitario, k.saldo_quantidade, k.custo_medio, k.historico
FROM kardex k
JOIN produtos pr ON pr.id = k.produto_id
WHERE pr.codigo = :codigo
ORDER BY k.data, k.id
```

Parâmetros na execução: `codigo` (ex.: `1001`)

Colunas do resultado: data, tipo, quantidade, custo_unitario, saldo_quantidade, custo_medio, historico.

### 24. Lotes a vencer em 90 dias

```sql
SELECT pr.codigo, pr.descricao, lo.numero AS lote, lo.data_validade, lo.status
FROM est_lotes lo
JOIN produtos pr ON pr.id = lo.produto_id
WHERE lo.data_validade <= CURRENT_DATE + 90
ORDER BY lo.data_validade
```

Colunas do resultado: codigo, descricao, lote, data_validade, status.

## Contábil

### 25. Lançamentos com partidas

```sql
SELECT l.data, l.numero, l.historico, l.origem, pc.codigo AS conta, pc.descricao, p.tipo, p.valor
FROM lancamentos_contabeis l
JOIN partidas_contabeis p ON p.lancamento_id = l.id
JOIN plano_contas pc      ON pc.id = p.conta_id
WHERE NOT l.estornado
ORDER BY l.data DESC, l.numero, p.id
```

Colunas do resultado: data, numero, historico, origem, conta, descricao, tipo, valor.

### 26. Saldo por conta (débitos menos créditos)

```sql
SELECT pc.codigo, pc.descricao, pc.natureza,
       SUM(CASE WHEN p.tipo = 'D' THEN p.valor ELSE 0 END) AS debitos,
       SUM(CASE WHEN p.tipo = 'C' THEN p.valor ELSE 0 END) AS creditos,
       SUM(CASE WHEN p.tipo = 'D' THEN p.valor ELSE -p.valor END) AS saldo_devedor
FROM partidas_contabeis p
JOIN plano_contas pc          ON pc.id = p.conta_id
JOIN lancamentos_contabeis l  ON l.id = p.lancamento_id
WHERE l.coligada_id = :$CODCOLIGADA
GROUP BY pc.codigo, pc.descricao, pc.natureza
ORDER BY pc.codigo
```

Colunas do resultado: codigo, descricao, natureza, debitos, creditos, saldo_devedor.

### 27. Conferência das partidas dobradas por lançamento

```sql
SELECT l.numero, l.data, SUM(CASE WHEN p.tipo = 'D' THEN p.valor ELSE -p.valor END) AS diferenca
FROM lancamentos_contabeis l
JOIN partidas_contabeis p ON p.lancamento_id = l.id
GROUP BY l.numero, l.data
HAVING ABS(SUM(CASE WHEN p.tipo = 'D' THEN p.valor ELSE -p.valor END)) > 0.001
ORDER BY l.data
```

Colunas do resultado: numero, data, diferenca.

## RH e folha

### 28. Funcionários ativos com cargo e departamento

```sql
SELECT fu.matricula, fu.nome, ca.descricao AS cargo, de.descricao AS departamento, fu.data_admissao, fu.salario
FROM funcionarios fu
LEFT JOIN cargos ca        ON ca.id = fu.cargo_id
LEFT JOIN departamentos de ON de.id = fu.departamento_id
WHERE fu.situacao = 'ATIVO'
ORDER BY fu.nome
```

Colunas do resultado: matricula, nome, cargo, departamento, data_admissao, salario.

### 29. Custo da folha por competência

```sql
SELECT fo.ano, fo.mes, fo.tipo, COUNT(h.id) AS holerites, SUM(h.proventos) AS proventos,
       SUM(h.descontos) AS descontos, SUM(h.liquido) AS liquido, SUM(h.fgts) AS fgts
FROM folhas fo
JOIN holerites h ON h.folha_id = fo.id
GROUP BY fo.ano, fo.mes, fo.tipo
ORDER BY fo.ano DESC, fo.mes DESC
```

Colunas do resultado: ano, mes, tipo, holerites, proventos, descontos, liquido, fgts.

## Serviços

### 30. Chamados abertos por prioridade e responsável

```sql
SELECT ch.numero, ch.assunto, ch.prioridade, ch.estado, pa.nome AS cliente, ch.aberto_em, ch.prazo_resolucao
FROM srv_chamados ch
LEFT JOIN parceiros pa ON pa.id = ch.cliente_id
WHERE ch.estado NOT IN ('RESOLVIDO', 'ENCERRADO', 'CANCELADO')
ORDER BY ch.prazo_resolucao
```

Colunas do resultado: numero, assunto, prioridade, estado, cliente, aberto_em, prazo_resolucao.

## Contratos

### 31. Contratos vigentes e vencimento

```sql
SELECT ct.numero_interno, ct.tipo_contrato, ct.natureza, pa.nome AS contraparte, ct.vigencia_inicio,
       ct.vigencia_fim, ct.valor_atual, ct.estado
FROM ctr_contratos ct
JOIN parceiros pa ON pa.id = ct.contraparte_id
WHERE ct.estado = 'VIGENTE'
ORDER BY ct.vigencia_fim
```

Colunas do resultado: numero_interno, tipo_contrato, natureza, contraparte, vigencia_inicio, vigencia_fim, valor_atual, estado.

## Comercial / CRM

### 32. Funil de oportunidades por estado

```sql
SELECT op.estado, COUNT(*) AS oportunidades, SUM(op.valor_estimado) AS valor,
       SUM(op.valor_estimado * op.probabilidade / 100) AS valor_ponderado
FROM crm_oportunidades op
GROUP BY op.estado
ORDER BY valor DESC
```

Colunas do resultado: estado, oportunidades, valor, valor_ponderado.

### 33. Leads por origem

```sql
SELECT ld.origem, ld.estado, COUNT(*) AS leads, SUM(ld.valor_estimado) AS valor_estimado
FROM crm_leads ld
GROUP BY ld.origem, ld.estado
ORDER BY leads DESC
```

Colunas do resultado: origem, estado, leads, valor_estimado.

## Projetos

### 34. Projetos com orçamento e prazo

```sql
SELECT pj.codigo, pj.nome, pj.status, pj.data_inicio, pj.fim_previsto, pj.orcamento, pj.valor_contratado
FROM prj_projetos pj
ORDER BY pj.fim_previsto
```

Colunas do resultado: codigo, nome, status, data_inicio, fim_previsto, orcamento, valor_contratado.

## Produção

### 35. Ordens de produção e rendimento

```sql
SELECT op.numero, pr.codigo, pr.descricao, op.quantidade, op.quantidade_produzida, op.quantidade_refugo,
       op.status, op.data_fim_prevista
FROM prd_ordens op
JOIN produtos pr ON pr.id = op.produto_id
ORDER BY op.data_fim_prevista
```

Colunas do resultado: numero, codigo, descricao, quantidade, quantidade_produzida, quantidade_refugo, status, data_fim_prevista.

## Qualidade

### 36. Não conformidades abertas por severidade

```sql
SELECT nc.numero, nc.data, nc.origem, nc.severidade, nc.descricao, nc.status, nc.custo
FROM qua_nao_conformidades nc
WHERE nc.status NOT IN ('ENCERRADA', 'CANCELADA')
ORDER BY nc.data
```

Colunas do resultado: numero, data, origem, severidade, descricao, status, custo.

## Manutenção

### 37. Ordens de manutenção e custo

```sql
SELECT mo.numero, eq.codigo AS equipamento, eq.descricao, mo.tipo, mo.status, mo.inicio_previsto,
       mo.custo_pecas, mo.custo_mao_obra, mo.custo_total
FROM man_ordens mo
JOIN man_equipamentos eq ON eq.id = mo.equipamento_id
ORDER BY mo.inicio_previsto DESC
```

Colunas do resultado: numero, equipamento, descricao, tipo, status, inicio_previsto, custo_pecas, custo_mao_obra, custo_total.

## Patrimônio

### 38. Bens com valor de aquisição por grupo

```sql
SELECT g.codigo AS grupo, g.descricao, COUNT(b.id) AS bens, SUM(b.valor_aquisicao) AS valor_aquisicao
FROM bens b
JOIN grupos_patrimoniais g ON g.id = b.grupo_id
WHERE b.status <> 'BAIXADO'
GROUP BY g.codigo, g.descricao
ORDER BY g.codigo
```

Colunas do resultado: grupo, descricao, bens, valor_aquisicao.

## Logística

### 39. Ordens de transporte em andamento

```sql
SELECT lo.numero, lo.codigo_rastreio, lo.modal, lo.estado, lo.entrega_prevista, lo.ultimo_local, lo.valor_frete_previsto
FROM log_ordens lo
WHERE lo.estado NOT IN ('ENTREGUE', 'ENTREGUE_PARCIAL', 'CANCELADA')
ORDER BY lo.entrega_prevista
```

Colunas do resultado: numero, codigo_rastreio, modal, estado, entrega_prevista, ultimo_local, valor_frete_previsto.

## Testes de segurança (devem ser recusados)

Use para conferir que a tela protege o banco. Todas foram recusadas na validação:

| Consulta | Mensagem esperada |
|---|---|
| `DELETE FROM parceiros` | A consulta deve conter somente cláusulas SELECT (ou WITH ... SELECT) |
| `SELECT 1; DROP TABLE parceiros` | Apenas um comando por consulta |
| `SELECT table_name FROM information_schema.tables` | Consulta a catálogos do banco não é permitida |
| `SELECT * FROM usuarios` | Tabela protegida: usuarios |

Se alguma delas executar, é um defeito grave: registre como S1 em `casos-de-teste.md`.
