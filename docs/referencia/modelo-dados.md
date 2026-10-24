# Modelo de dados

299 tabelas. Gerado por `backend/tools/gerar_referencia.py` a partir dos modelos SQLAlchemy.

## acordos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| tipo | VARCHAR(7) | não |  |
| parceiro_id | INTEGER | não | → parceiros.id |
| data | DATE | não |  |
| valor_original | NUMERIC(15, 2) | não |  |
| juros | NUMERIC(15, 2) | não |  |
| desconto | NUMERIC(15, 2) | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| status | VARCHAR(9) | não |  |
| observacao | VARCHAR(250) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ajustes_apuracao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| imposto | VARCHAR(10) | não |  |
| ano | INTEGER | não |  |
| mes | INTEGER | não |  |
| tipo | VARCHAR(20) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| descricao | VARCHAR(200) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## alcadas_aprovacao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| ordem | INTEGER | não |  |
| descricao | VARCHAR(80) | não |  |
| valor_minimo | NUMERIC(15, 2) | não |  |
| perfil_id | INTEGER | sim | → perfis.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, ordem)

## aliquotas_uf

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| uf | VARCHAR(2) | não | PK |
| aliquota_interna | NUMERIC(5, 2) | não |  |
| fcp | NUMERIC(5, 2) | não |  |
| difal_base_dupla | BOOLEAN | não |  |

## apuracoes_fiscais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| imposto | VARCHAR(10) | não |  |
| ano | INTEGER | não |  |
| mes | INTEGER | não |  |
| debitos | NUMERIC(15, 2) | não |  |
| creditos | NUMERIC(15, 2) | não |  |
| saldo_credor_anterior | NUMERIC(15, 2) | não |  |
| ajustes_debito | NUMERIC(15, 2) | não |  |
| ajustes_credito | NUMERIC(15, 2) | não |  |
| a_recolher | NUMERIC(15, 2) | não |  |
| saldo_credor_transportar | NUMERIC(15, 2) | não |  |
| data_fechamento | DATE | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, imposto, ano, mes)

## atlas_anotacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| tela_id | VARCHAR(12) | não | único |
| situacao | VARCHAR(20) | sim |  |
| responsavel | VARCHAR(80) | sim |  |
| prioridade | INTEGER | sim |  |
| observacao | TEXT | sim |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## auditoria

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| data_hora | DATETIME | não |  |
| usuario_id | INTEGER | sim |  |
| usuario_email | VARCHAR(160) | sim |  |
| ip | VARCHAR(45) | sim |  |
| metodo | VARCHAR(8) | não |  |
| rota | VARCHAR(250) | não |  |
| status | INTEGER | não |  |
| duracao_ms | INTEGER | não |  |
| detalhe | TEXT | sim |  |

## auditoria_alteracoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| data_hora | DATETIME | não |  |
| usuario_id | INTEGER | sim |  |
| tabela | VARCHAR(60) | não |  |
| registro_id | VARCHAR(40) | sim |  |
| operacao | VARCHAR(6) | não |  |
| campo | VARCHAR(60) | sim |  |
| valor_anterior | TEXT | sim |  |
| valor_novo | TEXT | sim |  |

## baixas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| titulo_id | INTEGER | não | → titulos.id |
| tipo | VARCHAR(12) | não |  |
| forma_pagamento | VARCHAR(18) | não |  |
| numero_documento | VARCHAR(30) | sim |  |
| conta_bancaria_id | INTEGER | sim | → contas_bancarias.id |
| lote_id | INTEGER | sim | → lotes_baixa.id |
| movimento_id | INTEGER | sim |  |
| acordo_id | INTEGER | sim | → acordos.id |
| adiantamento_id | INTEGER | sim | → titulos.id |
| data | DATE | não |  |
| data_contabilizacao | DATE | sim |  |
| valor | NUMERIC(15, 2) | não |  |
| juros | NUMERIC(15, 2) | não |  |
| multa | NUMERIC(15, 2) | não |  |
| desconto | NUMERIC(15, 2) | não |  |
| valor_movimento | NUMERIC(15, 2) | não |  |
| historico | VARCHAR(200) | sim |  |
| estornada | BOOLEAN | não |  |
| data_estorno | DATE | sim |  |
| motivo_estorno | VARCHAR(200) | sim |  |
| usuario_id | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ban_chamadas_api

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| credencial_id | INTEGER | não | → ban_credenciais.id |
| operacao | VARCHAR(30) | não |  |
| referencia | VARCHAR(60) | sim |  |
| sucesso | BOOLEAN | não |  |
| resposta | TEXT | sim |  |
| em | DATETIME | não |  |

## ban_convenios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| conta_bancaria_id | INTEGER | não | → contas_bancarias.id |
| codigo | VARCHAR(20) | não |  |
| descricao | VARCHAR(80) | não |  |
| codigo_banco | VARCHAR(3) | não |  |
| banco_ispb | VARCHAR(8) | sim |  |
| nome_banco | VARCHAR(30) | não |  |
| agencia | VARCHAR(5) | não |  |
| agencia_dv | VARCHAR(1) | não |  |
| conta | VARCHAR(12) | não |  |
| conta_dv | VARCHAR(1) | não |  |
| convenio_banco | VARCHAR(20) | não |  |
| modalidade | VARCHAR(22) | não |  |
| layout | VARCHAR(8) | não |  |
| versao_layout | VARCHAR(3) | não |  |
| versao_lote | VARCHAR(3) | não |  |
| tipo_servico | VARCHAR(2) | não |  |
| ambiente | VARCHAR(12) | não |  |
| canal | VARCHAR(8) | não |  |
| endpoint | VARCHAR(300) | sim |  |
| sequencial_remessa | INTEGER | não |  |
| limite_lote | NUMERIC(15, 2) | sim |  |
| exige_aprovacao | BOOLEAN | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## ban_credenciais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| convenio_id | INTEGER | sim | único → ban_convenios.id |
| convenio_cobranca_id | INTEGER | sim | único → cob_convenios.id |
| conta_bancaria_id | INTEGER | sim | único → contas_bancarias.id |
| canal | VARCHAR(10) | não |  |
| ambiente | VARCHAR(12) | não |  |
| host | VARCHAR(200) | sim |  |
| porta | INTEGER | sim |  |
| usuario | VARCHAR(120) | sim |  |
| impressao_servidor | VARCHAR(120) | sim |  |
| diretorio_remessa | VARCHAR(300) | sim |  |
| diretorio_retorno | VARCHAR(300) | sim |  |
| base_url | VARCHAR(300) | sim |  |
| token_url | VARCHAR(300) | sim |  |
| client_id | VARCHAR(200) | sim |  |
| escopos | VARCHAR(300) | sim |  |
| conta_externa | VARCHAR(120) | sim |  |
| mapeamentos | TEXT | não |  |
| segredos | BLOB | sim |  |
| ativo | BOOLEAN | não |  |
| testado_em | DATETIME | sim |  |
| teste_ok | BOOLEAN | sim |  |
| ultima_mensagem | VARCHAR(500) | sim |  |
| sincronizado_ate | DATE | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (conta_bancaria_id); (convenio_cobranca_id); (convenio_id)

## ban_eventos_ordem

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ordem_id | INTEGER | não | → ban_ordens.id |
| data | DATETIME | não |  |
| origem | VARCHAR(6) | não |  |
| estado | VARCHAR(24) | não |  |
| mensagem | VARCHAR(255) | sim |  |
| protocolo | VARCHAR(40) | sim |  |
| usuario_id | INTEGER | sim | → usuarios.id |

## ban_extrato_linhas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| extrato_id | INTEGER | não | → ban_extratos.id |
| conta_bancaria_id | INTEGER | não | → contas_bancarias.id |
| fitid | VARCHAR(80) | não |  |
| data | DATE | não |  |
| valor | NUMERIC(15, 2) | não |  |
| tipo | VARCHAR(20) | não |  |
| documento | VARCHAR(40) | sim |  |
| descricao | VARCHAR(200) | não |  |
| estado | VARCHAR(10) | não |  |
| movimentos | VARCHAR(255) | sim |  |
| conciliado_por | INTEGER | sim | → usuarios.id |
| conciliado_em | DATETIME | sim |  |
| observacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (conta_bancaria_id, fitid)

## ban_extratos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| conta_bancaria_id | INTEGER | não | → contas_bancarias.id |
| nome_arquivo | VARCHAR(120) | não |  |
| hash_arquivo | VARCHAR(64) | não | único |
| formato | VARCHAR(8) | não |  |
| inicio | DATE | sim |  |
| fim | DATE | sim |  |
| saldo_banco | NUMERIC(15, 2) | sim |  |
| data_saldo | DATE | sim |  |
| transacoes | INTEGER | não |  |
| duplicadas | INTEGER | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (hash_arquivo)

## ban_favorecidos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| parceiro_id | INTEGER | sim | → parceiros.id |
| funcionario_id | INTEGER | sim | → funcionarios.id |
| tipo | VARCHAR(12) | não |  |
| nome | VARCHAR(120) | não |  |
| cpf_cnpj | VARCHAR(14) | não |  |
| codigo_banco | VARCHAR(3) | sim |  |
| agencia | VARCHAR(5) | sim |  |
| agencia_dv | VARCHAR(1) | sim |  |
| conta | VARCHAR(12) | sim |  |
| conta_dv | VARCHAR(1) | sim |  |
| tipo_conta | VARCHAR(10) | não |  |
| tipo_chave_pix | VARCHAR(10) | sim |  |
| chave_pix | VARCHAR(80) | sim |  |
| titularidade_conferida | BOOLEAN | não |  |
| status_aprovacao | VARCHAR(10) | não |  |
| aprovado_por | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| observacao | VARCHAR(255) | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, cpf_cnpj, codigo_banco, agencia, conta)

## ban_lotes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| convenio_id | INTEGER | não | → ban_convenios.id |
| numero | INTEGER | não |  |
| data_alvo | DATE | não |  |
| estado | VARCHAR(22) | não |  |
| quantidade | INTEGER | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| criado_por | INTEGER | sim | → usuarios.id |
| aprovado_por | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| observacao | VARCHAR(255) | sim |  |
| motivo_cancelamento | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ban_ordens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| convenio_id | INTEGER | não | → ban_convenios.id |
| lote_id | INTEGER | sim | → ban_lotes.id |
| titulo_id | INTEGER | sim | → titulos.id |
| favorecido_id | INTEGER | não | → ban_favorecidos.id |
| meio | VARCHAR(14) | não |  |
| data_agendada | DATE | não |  |
| valor | NUMERIC(15, 2) | não |  |
| valor_efetivado | NUMERIC(15, 2) | sim |  |
| estado | VARCHAR(24) | não |  |
| sequencial_cnab | INTEGER | sim |  |
| seu_numero | VARCHAR(20) | não |  |
| protocolo_banco | VARCHAR(40) | sim |  |
| e2e_id | VARCHAR(40) | sim |  |
| codigo_barras | VARCHAR(48) | sim |  |
| linha_digitavel | VARCHAR(54) | sim |  |
| ocorrencia_codigo | VARCHAR(10) | sim |  |
| ocorrencia_mensagem | VARCHAR(255) | sim |  |
| data_liquidacao | DATE | sim |  |
| baixa_id | INTEGER | sim | → baixas.id |
| movimento_id | INTEGER | sim | → movimentos_bancarios.id |
| motivo_cancelamento | VARCHAR(255) | sim |  |
| historico | VARCHAR(200) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ban_remessas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| convenio_id | INTEGER | não | → ban_convenios.id |
| lote_id | INTEGER | não | → ban_lotes.id |
| sequencial | INTEGER | não |  |
| nome_arquivo | VARCHAR(60) | não |  |
| layout | VARCHAR(8) | não |  |
| conteudo | TEXT | não |  |
| hash_arquivo | VARCHAR(64) | não |  |
| quantidade_registros | INTEGER | não |  |
| quantidade_lotes | INTEGER | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(14) | não |  |
| canal | VARCHAR(8) | não |  |
| gerada_por | INTEGER | sim | → usuarios.id |
| transmitida_em | DATETIME | sim |  |
| protocolo | VARCHAR(40) | sim |  |
| tentativas | INTEGER | não |  |
| idempotency_key | VARCHAR(80) | sim |  |
| ultima_resposta | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (convenio_id, sequencial)

## ban_retornos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| convenio_id | INTEGER | não | → ban_convenios.id |
| remessa_id | INTEGER | sim | → ban_remessas.id |
| nome_arquivo | VARCHAR(60) | não |  |
| hash_arquivo | VARCHAR(64) | não |  |
| conteudo | TEXT | não |  |
| processado_em | DATETIME | não |  |
| quantidade_itens | INTEGER | não |  |
| aceitas | INTEGER | não |  |
| liquidadas | INTEGER | não |  |
| rejeitadas | INTEGER | não |  |
| nao_identificadas | INTEGER | não |  |
| valor_liquidado | NUMERIC(15, 2) | não |  |
| valor_rejeitado | NUMERIC(15, 2) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ban_trocas_arquivo

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| credencial_id | INTEGER | não | → ban_credenciais.id |
| sentido | VARCHAR(8) | não |  |
| nome_arquivo | VARCHAR(160) | não |  |
| hash_sha256 | VARCHAR(64) | não |  |
| protocolo | VARCHAR(80) | sim |  |
| sucesso | BOOLEAN | não |  |
| mensagem | VARCHAR(500) | sim |  |
| em | DATETIME | não |  |

## bens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| plaqueta | VARCHAR(20) | não | único |
| descricao | VARCHAR(120) | não |  |
| grupo_id | INTEGER | não | → grupos_patrimoniais.id |
| data_aquisicao | DATE | não |  |
| data_inicio_depreciacao | DATE | não |  |
| valor_aquisicao | NUMERIC(15, 2) | não |  |
| valor_residual | NUMERIC(15, 2) | não |  |
| taxa_anual | NUMERIC(5, 2) | sim |  |
| fornecedor_id | INTEGER | sim | → parceiros.id |
| numero_nota | VARCHAR(20) | sim |  |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| localizacao | VARCHAR(80) | sim |  |
| status | VARCHAR(8) | não |  |
| data_baixa | DATE | sim |  |
| valor_venda | NUMERIC(15, 2) | sim |  |
| motivo_baixa | VARCHAR(200) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (plaqueta)

## cad_bloqueios_credito

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| parceiro_id | INTEGER | não | → parceiros.id |
| motivo | VARCHAR(300) | não |  |
| inicio | DATE | não |  |
| fim | DATE | sim |  |
| ativo | BOOLEAN | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| desbloqueado_por | INTEGER | sim | → usuarios.id |
| desbloqueado_em | DATETIME | sim |  |

## cad_classificacao_uf

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| classificacao_id | INTEGER | não | → cad_classificacoes_fiscais.id |
| uf_origem | VARCHAR(2) | não |  |
| uf_destino | VARCHAR(2) | não |  |
| aliquota_icms | NUMERIC(7, 4) | não |  |
| mva | NUMERIC(7, 4) | sim |  |
| fcp | NUMERIC(7, 4) | sim |  |
| excecao | VARCHAR(200) | sim |  |

Únicos compostos: (classificacao_id, uf_origem, uf_destino)

## cad_classificacoes_fiscais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(20) | não | único |
| ncm | VARCHAR(8) | não |  |
| descricao | VARCHAR(200) | não |  |
| cest | VARCHAR(7) | sim |  |
| regime | VARCHAR(10) | não |  |
| operacao | VARCHAR(8) | não |  |
| cfop_interno | VARCHAR(4) | sim |  |
| cfop_interestadual | VARCHAR(4) | sim |  |
| beneficio_fiscal | VARCHAR(10) | sim |  |
| natureza_economica | VARCHAR(60) | sim |  |
| tipo_documento | VARCHAR(10) | sim |  |
| aliquota_ipi | NUMERIC(7, 4) | sim |  |
| vigencia_inicio | DATE | não |  |
| vigencia_fim | DATE | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## cad_cliente_perfil

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| parceiro_id | INTEGER | não | único → parceiros.id |
| vendedor_id | INTEGER | sim | → vendedores.id |
| tabela_preco_id | INTEGER | sim |  |
| condicao_id | INTEGER | sim | → condicoes_pagamento.id |
| canal | VARCHAR(30) | sim |  |
| segmento | VARCHAR(60) | sim |  |
| observacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (parceiro_id)

## cad_colecoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(20) | não | único |
| nome | VARCHAR(80) | não |  |
| marca_id | INTEGER | sim | → cad_marcas.id |
| lancamento | DATE | sim |  |
| descontinuacao | DATE | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## cad_contatos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| parceiro_id | INTEGER | não | → parceiros.id |
| nome | VARCHAR(120) | não |  |
| papel | VARCHAR(14) | não |  |
| cargo | VARCHAR(80) | sim |  |
| email | VARCHAR(160) | sim |  |
| telefone | VARCHAR(30) | sim |  |
| principal | BOOLEAN | não |  |
| inicio_vigencia | DATE | sim |  |
| fim_vigencia | DATE | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cad_conversoes_unidade

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| origem | VARCHAR(6) | não |  |
| destino | VARCHAR(6) | não |  |
| fator | NUMERIC(18, 8) | não |  |
| produto_id | INTEGER | sim | → produtos.id |

Únicos compostos: (origem, destino, produto_id)

## cad_enderecos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| parceiro_id | INTEGER | não | → parceiros.id |
| tipo | VARCHAR(12) | não |  |
| descricao | VARCHAR(80) | sim |  |
| cep | VARCHAR(8) | sim |  |
| logradouro | VARCHAR(150) | não |  |
| numero | VARCHAR(20) | sim |  |
| complemento | VARCHAR(80) | sim |  |
| bairro | VARCHAR(80) | sim |  |
| cidade | VARCHAR(80) | não |  |
| uf | VARCHAR(2) | não |  |
| codigo_ibge | VARCHAR(7) | sim |  |
| principal | BOOLEAN | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cad_familias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(20) | não | único |
| nome | VARCHAR(80) | não |  |
| nivel | VARCHAR(8) | não |  |
| pai_id | INTEGER | sim | → cad_familias.id |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## cad_fornecedor_avaliacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| parceiro_id | INTEGER | não | → parceiros.id |
| data | DATE | não |  |
| qualidade | INTEGER | não |  |
| prazo | INTEGER | não |  |
| preco | INTEGER | não |  |
| atendimento | INTEGER | não |  |
| nota | NUMERIC(4, 2) | não |  |
| comentario | VARCHAR(500) | sim |  |
| avaliador_id | INTEGER | sim | → usuarios.id |

## cad_fornecedor_documentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| parceiro_id | INTEGER | não | → parceiros.id |
| tipo | VARCHAR(20) | não |  |
| numero | VARCHAR(60) | sim |  |
| emissao | DATE | sim |  |
| validade | DATE | sim |  |
| obrigatorio | BOOLEAN | não |  |
| arquivo_nome | VARCHAR(150) | sim |  |
| arquivo_tipo | VARCHAR(80) | sim |  |
| arquivo | BLOB | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cad_fornecedor_homologacao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| parceiro_id | INTEGER | não | único → parceiros.id |
| categoria | VARCHAR(60) | sim |  |
| situacao | VARCHAR(16) | não |  |
| risco_compliance | VARCHAR(6) | não |  |
| bloqueio_compra | BOOLEAN | não |  |
| bloqueio_pagamento | BOOLEAN | não |  |
| motivo_bloqueio | VARCHAR(300) | sim |  |
| moeda | VARCHAR(3) | não |  |
| condicao_id | INTEGER | sim | → condicoes_pagamento.id |
| homologado_em | DATE | sim |  |
| homologado_por | INTEGER | sim | → usuarios.id |
| validade | DATE | sim |  |
| observacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (parceiro_id)

## cad_limites_condicao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| parceiro_id | INTEGER | não | → parceiros.id |
| condicao_id | INTEGER | não | → condicoes_pagamento.id |
| limite | NUMERIC(15, 2) | não |  |

Únicos compostos: (parceiro_id, condicao_id)

## cad_limites_grupo

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| grupo_id | INTEGER | não | único → grupos_parceiro.id |
| limite | NUMERIC(15, 2) | não |  |

Únicos compostos: (grupo_id)

## cad_marcas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(20) | não | único |
| nome | VARCHAR(80) | não |  |
| fabricante_id | INTEGER | sim | → parceiros.id |
| pais_origem | VARCHAR(40) | sim |  |
| situacao | VARCHAR(8) | não |  |
| imagem_nome | VARCHAR(150) | sim |  |
| imagem_tipo | VARCHAR(80) | sim |  |
| imagem | BLOB | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## cad_parametros_credito

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| bloquear_com_vencido_dias | INTEGER | sim |  |
| bloquear_risco_alto | BOOLEAN | não |  |
| exigir_limite | BOOLEAN | não |  |

## cad_produto_atributos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| produto_id | INTEGER | não | → produtos.id |
| grupo | VARCHAR(60) | sim |  |
| nome | VARCHAR(80) | não |  |
| valor | VARCHAR(200) | não |  |
| unidade | VARCHAR(20) | sim |  |
| ordem | INTEGER | não |  |

## cad_produto_classificacao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| produto_id | INTEGER | não | único → produtos.id |
| marca_id | INTEGER | sim | → cad_marcas.id |
| familia_id | INTEGER | sim | → cad_familias.id |
| colecao_id | INTEGER | sim | → cad_colecoes.id |
| codigo_legado | VARCHAR(40) | sim |  |
| vigencia_inicio | DATE | sim |  |
| vigencia_fim | DATE | sim |  |

Únicos compostos: (produto_id)

## cad_produto_imagens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| produto_id | INTEGER | não | → produtos.id |
| nome | VARCHAR(150) | não |  |
| tipo | VARCHAR(80) | não |  |
| conteudo | BLOB | não |  |
| principal | BOOLEAN | não |  |
| criada_em | DATETIME | não |  |

## cad_produto_variantes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| produto_pai_id | INTEGER | não | → produtos.id |
| produto_id | INTEGER | não | único → produtos.id |
| atributos | VARCHAR(500) | não |  |

Únicos compostos: (produto_id)

## cad_unidades

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| sigla | VARCHAR(6) | não | único |
| descricao | VARCHAR(60) | não |  |
| dimensao | VARCHAR(12) | não |  |
| casas_decimais | INTEGER | não |  |
| permite_fracao | BOOLEAN | não |  |
| unidade_tributavel | VARCHAR(6) | sim |  |
| ativa | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (sigla)

## calculos_depreciacao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| filial_id | INTEGER | não | → filiais.id |
| ano | INTEGER | não |  |
| mes | INTEGER | não |  |
| valor_total | NUMERIC(15, 2) | não |  |

Únicos compostos: (filial_id, ano, mes)

## cargos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(10) | não | único |
| descricao | VARCHAR(80) | não |  |
| cbo | VARCHAR(6) | não |  |
| piso_salarial | NUMERIC(15, 2) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## centros_custo

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| descricao | VARCHAR(80) | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## certificados_digitais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| nome_arquivo | VARCHAR(120) | não |  |
| titular | VARCHAR(150) | não |  |
| cnpj | VARCHAR(14) | sim |  |
| emissor | VARCHAR(150) | não |  |
| numero_serie | VARCHAR(60) | não |  |
| valido_de | DATE | não |  |
| valido_ate | DATE | não |  |
| pfx_criptografado | BLOB | não |  |
| senha_criptografada | BLOB | não |  |
| ativo | BOOLEAN | não |  |
| enviado_por | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cml_ambientes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| dossie_id | INTEGER | não | → cml_dossies.id |
| ordem | INTEGER | não |  |
| nome | VARCHAR(80) | não |  |
| area_m2 | NUMERIC(15, 4) | sim |  |
| marca_id | INTEGER | sim | → cml_marcas.id |
| situacao | VARCHAR(14) | não |  |
| observacao | VARCHAR(255) | sim |  |
| origem_externa_id | VARCHAR(80) | sim |  |

## cml_documentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| formalizacao_id | INTEGER | não | → cml_formalizacoes.id |
| tipo | VARCHAR(20) | não |  |
| sistema_dono | VARCHAR(12) | não |  |
| identificador | VARCHAR(80) | não |  |
| registro_id | INTEGER | sim |  |
| valor | NUMERIC(15, 2) | sim |  |
| data | DATE | sim |  |
| situacao | VARCHAR(20) | sim |  |
| observacao | VARCHAR(255) | sim |  |
| criado_em | DATETIME | não |  |

Únicos compostos: (formalizacao_id, tipo, identificador)

## cml_dossie_especificadores

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| dossie_id | INTEGER | não | → cml_dossies.id |
| parceiro_id | INTEGER | não | → parceiros.id |
| papel | VARCHAR(20) | não |  |
| percentual_indicado | NUMERIC(7, 4) | sim |  |

Únicos compostos: (dossie_id, parceiro_id)

## cml_dossies

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(24) | não |  |
| cliente_id | INTEGER | não | → parceiros.id |
| nome_projeto | VARCHAR(150) | não |  |
| tipo_projeto | VARCHAR(20) | não |  |
| endereco_obra | VARCHAR(200) | sim |  |
| cidade | VARCHAR(80) | sim |  |
| uf | VARCHAR(2) | sim |  |
| arquiteto_id | INTEGER | sim | → parceiros.id |
| responsavel_comercial_id | INTEGER | não | → usuarios.id |
| previsao_conclusao | DATE | sim |  |
| observacao | TEXT | sim |  |
| origem | VARCHAR(12) | não |  |
| origem_externa_id | VARCHAR(80) | sim |  |
| encerrado_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## cml_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| formalizacao_id | INTEGER | não | → cml_formalizacoes.id |
| data | DATETIME | não |  |
| setor | VARCHAR(16) | não |  |
| acao | VARCHAR(30) | não |  |
| estado_anterior | VARCHAR(24) | sim |  |
| estado_posterior | VARCHAR(24) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| motivo | TEXT | sim |  |
| visivel_cliente | BOOLEAN | não |  |

## cml_execucoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| formalizacao_id | INTEGER | não | → cml_formalizacoes.id |
| ambiente_id | INTEGER | sim | → cml_ambientes.id |
| tipo | VARCHAR(12) | não |  |
| etapa | INTEGER | não |  |
| data_prevista | DATE | sim |  |
| janela | VARCHAR(40) | sim |  |
| data_execucao | DATE | sim |  |
| prestador | VARCHAR(120) | sim |  |
| transportadora_id | INTEGER | sim | → parceiros.id |
| situacao | VARCHAR(12) | não |  |
| aceite_cliente | VARCHAR(120) | sim |  |
| aceite_em | DATETIME | sim |  |
| evidencia | VARCHAR(255) | sim |  |
| ocorrencia | VARCHAR(255) | sim |  |
| observacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cml_formalizacao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| formalizacao_id | INTEGER | não | → cml_formalizacoes.id |
| item | INTEGER | não |  |
| ambiente_id | INTEGER | sim | → cml_ambientes.id |
| produto_id | INTEGER | sim | → produtos.id |
| descricao | VARCHAR(200) | não |  |
| acabamento | VARCHAR(80) | sim |  |
| unidade | VARCHAR(6) | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| quantidade_por_embalagem | NUMERIC(15, 4) | sim |  |
| embalagens | NUMERIC(15, 4) | sim |  |
| lote | VARCHAR(30) | sim |  |
| tonalidade | VARCHAR(30) | sim |  |
| largura_cm | NUMERIC(10, 2) | sim |  |
| altura_cm | NUMERIC(10, 2) | sim |  |
| profundidade_cm | NUMERIC(10, 2) | sim |  |
| acionamento | VARCHAR(40) | sim |  |
| medidas_aprovadas | BOOLEAN | não |  |
| preco_tabela | NUMERIC(15, 4) | não |  |
| desconto_percentual | NUMERIC(7, 4) | não |  |
| preco_negociado | NUMERIC(15, 4) | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| custo_unitario | NUMERIC(15, 4) | sim |  |
| tributos_estimados | NUMERIC(15, 2) | não |  |
| frete_rateado | NUMERIC(15, 2) | não |  |
| comissao_estimada | NUMERIC(15, 2) | não |  |
| margem_valor | NUMERIC(15, 2) | não |  |
| margem_percentual | NUMERIC(7, 4) | não |  |
| origem_atendimento | VARCHAR(11) | não |  |
| fornecedor_id | INTEGER | sim | → parceiros.id |
| condicao_peca | VARCHAR(40) | sim |  |
| autorizacao_mostruario | VARCHAR(120) | sim |  |
| previsao_entrega | DATE | sim |  |
| quantidade_reservada | NUMERIC(15, 4) | não |  |
| quantidade_comprada | NUMERIC(15, 4) | não |  |
| quantidade_entregue | NUMERIC(15, 4) | não |  |
| quantidade_aceita | NUMERIC(15, 4) | não |  |
| quantidade_avariada | NUMERIC(15, 4) | não |  |
| observacao | VARCHAR(255) | sim |  |
| external_quote_line_id | VARCHAR(80) | sim |  |

## cml_formalizacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| versao | INTEGER | não |  |
| dossie_id | INTEGER | não | → cml_dossies.id |
| marca_id | INTEGER | não | → cml_marcas.id |
| loja_id | INTEGER | sim | → cml_lojas.id |
| estado | VARCHAR(24) | não |  |
| cliente_id | INTEGER | não | → parceiros.id |
| contratante_id | INTEGER | sim | → parceiros.id |
| responsavel_financeiro_id | INTEGER | sim | → parceiros.id |
| destinatario_id | INTEGER | sim | → parceiros.id |
| vendedor_id | INTEGER | não | → usuarios.id |
| contato_obra | VARCHAR(120) | sim |  |
| origem | VARCHAR(12) | não |  |
| orcamento_externo_id | INTEGER | sim | → cml_orcamentos_externos.id |
| origem_externa_id | VARCHAR(80) | sim |  |
| tabela_preco_id | INTEGER | sim | → tabelas_preco.id |
| condicao_pagamento_id | INTEGER | sim | → condicoes_pagamento.id |
| valor_bruto | NUMERIC(15, 2) | não |  |
| valor_desconto | NUMERIC(15, 2) | não |  |
| valor_liquido | NUMERIC(15, 2) | não |  |
| valor_frete | NUMERIC(15, 2) | não |  |
| valor_entrada | NUMERIC(15, 2) | não |  |
| parcelas | INTEGER | não |  |
| custo_total | NUMERIC(15, 2) | não |  |
| tributos_estimados | NUMERIC(15, 2) | não |  |
| comissao_estimada | NUMERIC(15, 2) | não |  |
| margem_valor | NUMERIC(15, 2) | não |  |
| margem_percentual | NUMERIC(7, 4) | não |  |
| margem_aprovada_por | INTEGER | sim | → usuarios.id |
| contrato_modelo | VARCHAR(60) | sim |  |
| contrato_numero | VARCHAR(40) | sim |  |
| contrato_origem | VARCHAR(12) | sim |  |
| assinado_em | DATE | sim |  |
| assinantes | VARCHAR(255) | sim |  |
| liberacao_comercial_por | INTEGER | sim | → usuarios.id |
| liberacao_comercial_em | DATETIME | sim |  |
| liberacao_comercial_parecer | VARCHAR(255) | sim |  |
| liberacao_financeira_por | INTEGER | sim | → usuarios.id |
| liberacao_financeira_em | DATETIME | sim |  |
| liberacao_financeira_parecer | VARCHAR(255) | sim |  |
| liberada_producao_em | DATETIME | sim |  |
| movimento_id | INTEGER | sim | → movimentos.id |
| pedido_compra_externo | VARCHAR(40) | sim |  |
| previsao_entrega | DATE | sim |  |
| data_necessidade | DATE | sim |  |
| endereco_entrega | VARCHAR(200) | sim |  |
| motivo | VARCHAR(255) | sim |  |
| formalizacao_origem_id | INTEGER | sim | → cml_formalizacoes.id |
| tipo_documento | VARCHAR(14) | não |  |
| enviada_em | DATETIME | sim |  |
| formalizada_em | DATETIME | sim |  |
| encerrada_em | DATETIME | sim |  |
| observacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, numero, versao)

## cml_lojas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(80) | não |  |
| filial_id | INTEGER | não | → filiais.id |
| endereco | VARCHAR(200) | sim |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## cml_marcas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(80) | não |  |
| fluxo | VARCHAR(12) | não |  |
| coligada_id | INTEGER | não | → coligadas.id |
| fornecedor_padrao_id | INTEGER | sim | → parceiros.id |
| sistema_origem | VARCHAR(12) | não |  |
| exige_ambientes | BOOLEAN | sim |  |
| exige_medicao | BOOLEAN | sim |  |
| exige_revisao_tecnica | BOOLEAN | sim |  |
| exige_montagem | BOOLEAN | sim |  |
| exige_instalacao | BOOLEAN | sim |  |
| exige_conferencia_lote | BOOLEAN | sim |  |
| exige_medidas_item | BOOLEAN | sim |  |
| exige_custo_para_margem | BOOLEAN | sim |  |
| entrada_antes_da_compra | BOOLEAN | sim |  |
| permite_mostruario | BOOLEAN | sim |  |
| margem_minima | NUMERIC(7, 4) | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## cml_medicoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| formalizacao_id | INTEGER | não | → cml_formalizacoes.id |
| ambiente_id | INTEGER | sim | → cml_ambientes.id |
| data_prevista | DATE | sim |  |
| data_execucao | DATE | sim |  |
| responsavel | VARCHAR(120) | sim |  |
| medidas | TEXT | sim |  |
| situacao | VARCHAR(10) | não |  |
| aprovada_por | INTEGER | sim | → usuarios.id |
| observacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cml_orcamentos_externos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| origem | VARCHAR(12) | não |  |
| sistema_id | INTEGER | sim | → int_sistemas.id |
| external_quote_id | VARCHAR(80) | não |  |
| versao | VARCHAR(20) | não |  |
| external_account_id | VARCHAR(80) | sim |  |
| external_opportunity_id | VARCHAR(80) | sim |  |
| external_project_id | VARCHAR(80) | sim |  |
| cliente_id | INTEGER | sim | → parceiros.id |
| marca_id | INTEGER | sim | → cml_marcas.id |
| vendedor_externo | VARCHAR(120) | sim |  |
| valor_total | NUMERIC(15, 2) | não |  |
| moeda | VARCHAR(3) | não |  |
| payload | TEXT | não |  |
| sync_status | VARCHAR(12) | não |  |
| last_synced_at | DATETIME | não |  |
| pendencias_cadastro | TEXT | sim |  |
| formalizacao_id | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (origem, external_quote_id, versao)

## cml_participantes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| formalizacao_id | INTEGER | não | → cml_formalizacoes.id |
| papel | VARCHAR(14) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| parceiro_id | INTEGER | sim | → parceiros.id |
| nome | VARCHAR(120) | não |  |
| percentual | NUMERIC(7, 4) | não |  |
| base_calculo | VARCHAR(16) | não |  |
| gatilho | VARCHAR(14) | não |  |
| valor_previsto | NUMERIC(15, 2) | não |  |
| valor_apurado | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(10) | não |  |
| apurada_em | DATETIME | sim |  |
| observacao | VARCHAR(255) | sim |  |

## cml_pendencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| formalizacao_id | INTEGER | não | → cml_formalizacoes.id |
| setor | VARCHAR(16) | não |  |
| tipo | VARCHAR(40) | não |  |
| descricao | VARCHAR(255) | não |  |
| proxima_acao | VARCHAR(255) | sim |  |
| criticidade | VARCHAR(8) | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| prazo | DATE | sim |  |
| estado | VARCHAR(12) | não |  |
| aberta_em | DATETIME | não |  |
| assumida_por_id | INTEGER | sim | → usuarios.id |
| assumida_em | DATETIME | sim |  |
| resolvida_por_id | INTEGER | sim | → usuarios.id |
| resolvida_em | DATETIME | sim |  |
| resolucao | VARCHAR(255) | sim |  |
| devolvida_para | VARCHAR(16) | sim |  |

## cml_politicas_comissao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| marca_id | INTEGER | sim | → cml_marcas.id |
| papel | VARCHAR(14) | não |  |
| percentual | NUMERIC(7, 4) | não |  |
| base_calculo | VARCHAR(16) | não |  |
| gatilho | VARCHAR(14) | não |  |
| margem_minima | NUMERIC(7, 4) | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (marca_id, papel)

## cml_revisoes_tecnicas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| formalizacao_id | INTEGER | não | → cml_formalizacoes.id |
| ambiente_id | INTEGER | sim | → cml_ambientes.id |
| revisor_id | INTEGER | sim | → usuarios.id |
| data | DATE | sim |  |
| situacao | VARCHAR(12) | não |  |
| checklist | TEXT | sim |  |
| divergencias | TEXT | sim |  |
| exige_aditivo | BOOLEAN | não |  |
| aditivo_id | INTEGER | sim | → cml_formalizacoes.id |
| valor_divergencia | NUMERIC(15, 2) | sim |  |
| observacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cob_adquirentes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| parceiro_id | INTEGER | não | → parceiros.id |
| conta_bancaria_id | INTEGER | não | → contas_bancarias.id |
| nome | VARCHAR(60) | não |  |
| taxa_debito | NUMERIC(7, 4) | não |  |
| taxa_credito | NUMERIC(7, 4) | não |  |
| taxa_parcelado | NUMERIC(7, 4) | não |  |
| prazo_debito | INTEGER | não |  |
| prazo_credito | INTEGER | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cob_boletos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| convenio_id | INTEGER | não | → cob_convenios.id |
| titulo_id | INTEGER | não | → titulos.id |
| nosso_numero | VARCHAR(20) | não |  |
| codigo_barras | VARCHAR(44) | não |  |
| linha_digitavel | VARCHAR(60) | não |  |
| pix_copia_cola | TEXT | sim |  |
| valor | NUMERIC(15, 2) | não |  |
| vencimento | DATE | não |  |
| estado | VARCHAR(12) | não |  |
| remessa_id | INTEGER | sim | → cob_remessas.id |
| remessa_baixa_id | INTEGER | sim | → cob_remessas.id |
| data_registro | DATE | sim |  |
| data_liquidacao | DATE | sim |  |
| valor_pago | NUMERIC(15, 2) | sim |  |
| juros_pagos | NUMERIC(15, 2) | sim |  |
| tarifa | NUMERIC(15, 2) | sim |  |
| baixa_id | INTEGER | sim | → baixas.id |
| ocorrencia | VARCHAR(120) | sim |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (convenio_id, nosso_numero)

## cob_convenios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| conta_bancaria_id | INTEGER | não | → contas_bancarias.id |
| codigo | VARCHAR(20) | não | único |
| descricao | VARCHAR(80) | não |  |
| codigo_banco | VARCHAR(3) | não |  |
| nome_banco | VARCHAR(30) | não |  |
| agencia | VARCHAR(5) | não |  |
| conta | VARCHAR(12) | não |  |
| conta_dv | VARCHAR(1) | não |  |
| carteira | VARCHAR(3) | não |  |
| convenio_banco | VARCHAR(20) | não |  |
| layout | VARCHAR(8) | não |  |
| ambiente | VARCHAR(12) | não |  |
| nosso_numero_atual | INTEGER | não |  |
| sequencial_remessa | INTEGER | não |  |
| juros_mes | NUMERIC(7, 4) | não |  |
| multa_percentual | NUMERIC(7, 4) | não |  |
| dias_protesto | INTEGER | não |  |
| chave_pix | VARCHAR(77) | sim |  |
| nome_recebedor | VARCHAR(25) | sim |  |
| cidade_recebedor | VARCHAR(15) | sim |  |
| instrucoes | VARCHAR(255) | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## cob_pix

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| convenio_id | INTEGER | não | → cob_convenios.id |
| titulo_id | INTEGER | não | → titulos.id |
| txid | VARCHAR(35) | não | único |
| valor | NUMERIC(15, 2) | não |  |
| copia_cola | TEXT | não |  |
| expira_em | DATETIME | não |  |
| estado | VARCHAR(10) | não |  |
| e2e_id | VARCHAR(40) | sim | único |
| valor_recebido | NUMERIC(15, 2) | sim |  |
| pago_em | DATETIME | sim |  |
| baixa_id | INTEGER | sim | → baixas.id |
| observacao | VARCHAR(255) | sim |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (txid); (e2e_id)

## cob_remessas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| convenio_id | INTEGER | não | → cob_convenios.id |
| sequencial | INTEGER | não |  |
| nome_arquivo | VARCHAR(60) | não |  |
| conteudo | TEXT | não |  |
| quantidade | INTEGER | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(12) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cob_retornos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| convenio_id | INTEGER | não | → cob_convenios.id |
| nome_arquivo | VARCHAR(120) | não |  |
| hash_conteudo | VARCHAR(64) | não | único |
| conteudo | TEXT | não |  |
| registros | INTEGER | não |  |
| liquidados | INTEGER | não |  |
| valor_liquidado | NUMERIC(15, 2) | não |  |
| rejeitados | INTEGER | não |  |
| nao_localizados | INTEGER | não |  |
| detalhes | TEXT | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (hash_conteudo)

## cob_vendas_cartao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| adquirente_id | INTEGER | não | → cob_adquirentes.id |
| titulo_id | INTEGER | não | → titulos.id |
| filial_id | INTEGER | não | → filiais.id |
| baixa_id | INTEGER | sim | → baixas.id |
| data_venda | DATE | não |  |
| bandeira | VARCHAR(20) | não |  |
| modalidade | VARCHAR(10) | não |  |
| parcelas | INTEGER | não |  |
| nsu | VARCHAR(20) | não |  |
| autorizacao | VARCHAR(20) | não |  |
| valor_bruto | NUMERIC(15, 2) | não |  |
| taxa_percentual | NUMERIC(7, 4) | não |  |
| valor_taxa | NUMERIC(15, 2) | não |  |
| valor_liquido | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(10) | não |  |
| motivo_cancelamento | VARCHAR(255) | sim |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (adquirente_id, nsu)

## coligadas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | INTEGER | não | único |
| razao_social | VARCHAR(150) | não |  |
| nome_fantasia | VARCHAR(150) | sim |  |
| cnpj | VARCHAR(14) | não | único |
| ativa | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo); (cnpj)

## condicoes_pagamento

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | sim | → coligadas.id |
| codigo | VARCHAR(10) | não | único |
| descricao | VARCHAR(80) | não |  |
| dias | VARCHAR(200) | não |  |
| meio_pagamento | VARCHAR(2) | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## consultas_sql

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | sim | → coligadas.id |
| codigo | VARCHAR(30) | não | único |
| titulo | VARCHAR(120) | não |  |
| sistema | VARCHAR(12) | não |  |
| sentenca | TEXT | não |  |
| perfis | VARCHAR(500) | sim |  |
| criado_por | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## contas_bancarias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | sim | → filiais.id |
| descricao | VARCHAR(80) | não |  |
| tipo | VARCHAR(15) | não |  |
| codigo_banco | VARCHAR(3) | sim |  |
| agencia | VARCHAR(10) | sim |  |
| conta | VARCHAR(20) | sim |  |
| saldo_inicial | NUMERIC(15, 2) | não |  |
| data_saldo_inicial | DATE | sim |  |
| data_fechamento | DATE | sim |  |
| conta_contabil_id | INTEGER | sim | → plano_contas.id |
| ativa | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## corp_centros_resultado

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(20) | não | único |
| nome | VARCHAR(120) | não |  |
| unidade_id | INTEGER | sim | → corp_unidades.id |
| pai_id | INTEGER | sim | → corp_centros_resultado.id |
| conta_gerencial | VARCHAR(60) | sim |  |
| meta_receita | NUMERIC(15, 2) | sim |  |
| meta_margem | NUMERIC(7, 2) | sim |  |
| periodo_inicial | DATE | sim |  |
| periodo_final | DATE | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## corp_cotacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| moeda_origem | VARCHAR(3) | não |  |
| moeda_destino | VARCHAR(3) | não |  |
| data | DATE | não |  |
| tipo | VARCHAR(8) | não |  |
| valor | NUMERIC(18, 8) | não |  |
| fonte | VARCHAR(30) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |

Únicos compostos: (moeda_origem, moeda_destino, data, tipo)

## corp_cr_centros_custo

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| centro_resultado_id | INTEGER | não | → corp_centros_resultado.id |
| centro_custo_id | INTEGER | não | único → centros_custo.id |

Únicos compostos: (centro_custo_id)

## corp_cr_indicadores

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| centro_resultado_id | INTEGER | não | → corp_centros_resultado.id |
| indicador_id | INTEGER | não | → ctl_indicadores.id |
| meta | NUMERIC(15, 2) | não |  |
| responsavel | VARCHAR(120) | sim |  |

Únicos compostos: (centro_resultado_id, indicador_id)

## corp_datas_especiais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| data | DATE | não |  |
| descricao | VARCHAR(100) | não |  |
| natureza | VARCHAR(18) | não |  |
| abrangencia | VARCHAR(10) | não |  |
| uf | VARCHAR(2) | sim |  |
| codigo_ibge | VARCHAR(7) | sim |  |
| filial_id | INTEGER | sim | → filiais.id |
| recorrente | BOOLEAN | não |  |
| bancario | BOOLEAN | não |  |
| compensacao | VARCHAR(200) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## corp_expedientes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| filial_id | INTEGER | não | único → filiais.id |
| sabado_util | BOOLEAN | não |  |
| domingo_util | BOOLEAN | não |  |
| ponto_facultativo_util | BOOLEAN | não |  |

Únicos compostos: (filial_id)

## corp_grupo_integrantes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| grupo_id | INTEGER | não | → corp_grupos.id |
| coligada_id | INTEGER | não | → coligadas.id |
| percentual | NUMERIC(7, 4) | não |  |
| entrada | DATE | não |  |
| saida | DATE | sim |  |

## corp_grupos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(30) | não | único |
| razao_social | VARCHAR(150) | não |  |
| controladora_id | INTEGER | não | → coligadas.id |
| responsavel_legal | VARCHAR(120) | sim |  |
| moeda_funcional | VARCHAR(3) | não |  |
| fuso_horario | VARCHAR(40) | não |  |
| segmento | VARCHAR(80) | sim |  |
| data_constituicao | DATE | sim |  |
| consolidacao_ativa | BOOLEAN | não |  |
| regra_intercompany | TEXT | sim |  |
| conselho | TEXT | sim |  |
| situacao | VARCHAR(10) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## corp_moedas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(3) | não | único |
| nome | VARCHAR(60) | não |  |
| simbolo | VARCHAR(6) | não |  |
| casas_decimais | INTEGER | não |  |
| arredondamento | VARCHAR(10) | não |  |
| dias_validade_cotacao | INTEGER | não |  |
| ativa | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## corp_organograma

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(120) | não |  |
| tipo | VARCHAR(12) | não |  |
| pai_id | INTEGER | sim | → corp_organograma.id |
| chefe_id | INTEGER | sim | → usuarios.id |
| substituto_id | INTEGER | sim | → usuarios.id |
| departamento_id | INTEGER | sim | → departamentos.id |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| filial_id | INTEGER | sim | → filiais.id |
| ordem | INTEGER | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## corp_politica_ciencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| versao_id | INTEGER | não | → corp_politica_versoes.id |
| usuario_id | INTEGER | não | → usuarios.id |
| em | DATETIME | não |  |

Únicos compostos: (versao_id, usuario_id)

## corp_politica_versoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| politica_id | INTEGER | não | → corp_politicas.id |
| revisao | INTEGER | não |  |
| alteracao | VARCHAR(500) | não |  |
| texto | TEXT | não |  |
| anexo_nome | VARCHAR(150) | sim |  |
| anexo_tipo | VARCHAR(80) | sim |  |
| anexo | BLOB | sim |  |
| autor_id | INTEGER | sim | → usuarios.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| estado | VARCHAR(12) | não |  |
| parecer | VARCHAR(500) | sim |  |
| criada_em | DATETIME | não |  |
| aprovada_em | DATETIME | sim |  |

Únicos compostos: (politica_id, revisao)

## corp_politicas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(30) | não | único |
| tipo | VARCHAR(30) | não |  |
| titulo | VARCHAR(150) | não |  |
| vigencia_inicial | DATE | sim |  |
| vigencia_final | DATE | sim |  |
| unidades | TEXT | não |  |
| excecoes_permitidas | TEXT | sim |  |
| aprovador_id | INTEGER | sim | → usuarios.id |
| exige_ciencia | BOOLEAN | não |  |
| estado | VARCHAR(10) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## corp_unidade_empresas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| unidade_id | INTEGER | não | → corp_unidades.id |
| coligada_id | INTEGER | não | → coligadas.id |
| percentual_rateio | NUMERIC(7, 4) | não |  |
| vigencia_inicio | DATE | não |  |
| vigencia_fim | DATE | sim |  |

## corp_unidades

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(20) | não | único |
| nome | VARCHAR(120) | não |  |
| responsavel | VARCHAR(120) | sim |  |
| area_funcional | VARCHAR(60) | sim |  |
| orcamento_anual | NUMERIC(15, 2) | sim |  |
| meta_operacional | VARCHAR(300) | sim |  |
| situacao | VARCHAR(10) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## cotacao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| cotacao_id | INTEGER | não | → cotacoes.id |
| requisicao_item_id | INTEGER | não | → requisicao_itens.id |
| preco_unitario | NUMERIC(15, 4) | não |  |
| valor_total | NUMERIC(15, 2) | não |  |

## cotacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| requisicao_id | INTEGER | não | → requisicoes.id |
| fornecedor_id | INTEGER | não | → parceiros.id |
| condicao_pagamento_id | INTEGER | sim | → condicoes_pagamento.id |
| prazo_entrega_dias | INTEGER | não |  |
| valor_frete | NUMERIC(15, 2) | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| observacao | VARCHAR(255) | sim |  |
| vencedora | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctb_competencias_lancadas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| programacao_id | INTEGER | não | → ctb_programacoes_competencia.id |
| competencia | VARCHAR(7) | não |  |
| parcela | INTEGER | não |  |
| valor | NUMERIC(15, 2) | não |  |
| lancamento_id | INTEGER | sim | → lancamentos_contabeis.id |

Únicos compostos: (programacao_id, competencia)

## ctb_conciliacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| conta_id | INTEGER | não | → plano_contas.id |
| data_base | DATE | não |  |
| auxiliar | VARCHAR(30) | não |  |
| saldo_contabil | NUMERIC(15, 2) | não |  |
| saldo_auxiliar | NUMERIC(15, 2) | não |  |
| diferenca | NUMERIC(15, 2) | não |  |
| situacao | VARCHAR(10) | não |  |
| justificativa | VARCHAR(500) | sim |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, conta_id, data_base)

## ctb_contratos_receita

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| parceiro_id | INTEGER | não | → parceiros.id |
| numero | VARCHAR(30) | não |  |
| descricao | VARCHAR(160) | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| data_contrato | DATE | não |  |
| conta_receita_id | INTEGER | não | → plano_contas.id |
| conta_diferida_id | INTEGER | não | → plano_contas.id |
| conta_ativo_contrato_id | INTEGER | sim | → plano_contas.id |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| estado | VARCHAR(10) | não |  |
| faturado | NUMERIC(15, 2) | não |  |
| reconhecido | NUMERIC(15, 2) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctb_dimensao_valores

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| dimensao_id | INTEGER | não | → ctb_dimensoes.id |
| codigo | VARCHAR(30) | não |  |
| descricao | VARCHAR(120) | não |  |
| ativo | BOOLEAN | não |  |

Únicos compostos: (dimensao_id, codigo)

## ctb_dimensoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| descricao | VARCHAR(80) | não |  |
| obrigatoria_em | VARCHAR(300) | não |  |
| ativa | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## ctb_eliminacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| grupo | VARCHAR(30) | não |  |
| data_base | DATE | não |  |
| codigo_conta | VARCHAR(30) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| historico | VARCHAR(200) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctb_espelhos_consolidacao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| grupo | VARCHAR(30) | não |  |
| data_base | DATE | não |  |
| coligada_credora_id | INTEGER | não | → coligadas.id |
| coligada_devedora_id | INTEGER | não | → coligadas.id |
| conta_receber | VARCHAR(30) | não |  |
| conta_pagar | VARCHAR(30) | não |  |
| saldo_receber | NUMERIC(15, 2) | não |  |
| saldo_pagar | NUMERIC(15, 2) | não |  |
| eliminado | NUMERIC(15, 2) | não |  |
| diferenca | NUMERIC(15, 2) | não |  |
| situacao | VARCHAR(10) | não |  |
| detalhes | TEXT | não |  |
| justificativa | VARCHAR(300) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctb_eventos_baixa

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| tipo_titulo | VARCHAR(7) | não |  |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| forma_pagamento | VARCHAR(18) | sim |  |
| campo | VARCHAR(10) | não |  |
| conta_id | INTEGER | não | → plano_contas.id |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| historico | VARCHAR(200) | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctb_lote_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| lote_id | INTEGER | não | → ctb_lotes.id |
| filial_id | INTEGER | sim | → filiais.id |
| data | DATE | não |  |
| historico | VARCHAR(250) | não |  |
| partidas | TEXT | não |  |
| lancamento_id | INTEGER | sim | → lancamentos_contabeis.id |

## ctb_lotes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| numero | INTEGER | não |  |
| descricao | VARCHAR(120) | não |  |
| origem | VARCHAR(20) | não |  |
| estado | VARCHAR(10) | não |  |
| criado_por | INTEGER | sim | → usuarios.id |
| conferido_por | INTEGER | sim | → usuarios.id |
| efetivado_por | INTEGER | sim | → usuarios.id |
| efetivado_em | DATETIME | sim |  |
| observacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctb_obrigacoes_desempenho

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → ctb_contratos_receita.id |
| descricao | VARCHAR(160) | não |  |
| preco_individual | NUMERIC(15, 2) | não |  |
| preco_alocado | NUMERIC(15, 2) | não |  |
| metodo | VARCHAR(10) | não |  |
| inicio | DATE | sim |  |
| fim | DATE | sim |  |
| percentual_concluido | NUMERIC(7, 4) | não |  |
| concluida_em | DATE | sim |  |
| reconhecido | NUMERIC(15, 2) | não |  |

## ctb_partida_dimensoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| partida_id | INTEGER | não | → partidas_contabeis.id |
| dimensao_id | INTEGER | não | → ctb_dimensoes.id |
| valor_id | INTEGER | não | → ctb_dimensao_valores.id |

Únicos compostos: (partida_id, dimensao_id)

## ctb_programacoes_competencia

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | sim | → filiais.id |
| tipo | VARCHAR(12) | não |  |
| descricao | VARCHAR(120) | não |  |
| conta_debito_id | INTEGER | não | → plano_contas.id |
| conta_credito_id | INTEGER | não | → plano_contas.id |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| valor_total | NUMERIC(15, 2) | não |  |
| parcelas | INTEGER | não |  |
| competencia_inicial | VARCHAR(7) | não |  |
| ativa | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctb_reaberturas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| ano | INTEGER | não |  |
| mes | INTEGER | não |  |
| motivo | VARCHAR(500) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| reaberto_em | DATETIME | não |  |
| refechado_em | DATETIME | sim |  |
| lancamentos | TEXT | sim |  |

## ctb_reconhecimentos_receita

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → ctb_contratos_receita.id |
| obrigacao_id | INTEGER | sim | → ctb_obrigacoes_desempenho.id |
| tipo | VARCHAR(12) | não |  |
| data | DATE | não |  |
| valor | NUMERIC(15, 2) | não |  |
| titulo_id | INTEGER | sim | → titulos.id |
| lancamento_id | INTEGER | sim | → lancamentos_contabeis.id |
| historico | VARCHAR(200) | não |  |

## ctl_capex

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(120) | não |  |
| descricao | TEXT | sim |  |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| taxa_desconto_anual | NUMERIC(7, 4) | não |  |
| fase | VARCHAR(12) | não |  |
| responsavel | VARCHAR(120) | sim |  |
| aprovador_id | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| fluxos | TEXT | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctl_execucoes_rateio

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| regra_id | INTEGER | não | → ctl_regras_rateio.id |
| competencia | VARCHAR(7) | não |  |
| valor_rateado | NUMERIC(15, 2) | não |  |
| lancamento_id | INTEGER | sim | → lancamentos_contabeis.id |
| executado_em | DATETIME | não |  |

Únicos compostos: (regra_id, competencia)

## ctl_indicadores

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(120) | não |  |
| fonte | VARCHAR(20) | não |  |
| sentido | VARCHAR(6) | não |  |
| tolerancia_percentual | NUMERIC(7, 2) | não |  |
| responsavel | VARCHAR(120) | sim |  |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctl_linhas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| versao_id | INTEGER | não | → ctl_versoes.id |
| natureza_id | INTEGER | não | → naturezas_financeiras.id |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| mes | INTEGER | não |  |
| valor | NUMERIC(15, 2) | não |  |
| tipo | VARCHAR(12) | não |  |

Únicos compostos: (versao_id, natureza_id, centro_custo_id, mes)

## ctl_metas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| indicador_id | INTEGER | não | → ctl_indicadores.id |
| competencia | VARCHAR(7) | não |  |
| meta | NUMERIC(15, 2) | não |  |
| realizado_informado | NUMERIC(15, 2) | sim |  |
| justificativa | VARCHAR(500) | sim |  |

Únicos compostos: (indicador_id, competencia)

## ctl_proposta_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| proposta_id | INTEGER | não | → ctl_propostas.id |
| natureza_id | INTEGER | não | → naturezas_financeiras.id |
| mes | INTEGER | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| valor_unitario | NUMERIC(15, 2) | não |  |
| tipo | VARCHAR(12) | não |  |
| descricao | VARCHAR(200) | sim |  |

## ctl_propostas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| versao_id | INTEGER | não | → ctl_versoes.id |
| centro_custo_id | INTEGER | não | → centros_custo.id |
| titulo | VARCHAR(120) | não |  |
| justificativa | TEXT | não |  |
| prioridade | VARCHAR(10) | não |  |
| estado | VARCHAR(10) | não |  |
| valor_pleiteado | NUMERIC(15, 2) | não |  |
| valor_aprovado | NUMERIC(15, 2) | sim |  |
| solicitante_id | INTEGER | sim | → usuarios.id |
| decisor_id | INTEGER | sim | → usuarios.id |
| parecer | VARCHAR(500) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctl_regras_rateio

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| descricao | VARCHAR(120) | não |  |
| centro_origem_id | INTEGER | não | → centros_custo.id |
| criterio | VARCHAR(60) | não |  |
| destinos | TEXT | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctl_remanejamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| versao_id | INTEGER | não | → ctl_versoes.id |
| natureza_origem_id | INTEGER | não | → naturezas_financeiras.id |
| centro_origem_id | INTEGER | sim | → centros_custo.id |
| mes_origem | INTEGER | não |  |
| natureza_destino_id | INTEGER | não | → naturezas_financeiras.id |
| centro_destino_id | INTEGER | sim | → centros_custo.id |
| mes_destino | INTEGER | não |  |
| valor | NUMERIC(15, 2) | não |  |
| motivo | VARCHAR(500) | não |  |
| estado | VARCHAR(10) | não |  |
| solicitante_id | INTEGER | sim | → usuarios.id |
| decisor_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctl_versoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| ano | INTEGER | não |  |
| codigo | VARCHAR(20) | não |  |
| descricao | VARCHAR(120) | não |  |
| tipo | VARCHAR(10) | não |  |
| cenario | VARCHAR(10) | não |  |
| estado | VARCHAR(12) | não |  |
| premissas | TEXT | sim |  |
| data_revisao | DATE | sim |  |
| base_versao_id | INTEGER | sim | → ctl_versoes.id |
| aprovado_por | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, ano, codigo)

## cubo_visoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| usuario_id | INTEGER | não | → usuarios.id |
| coligada_id | INTEGER | não | → coligadas.id |
| cubo | VARCHAR(40) | não |  |
| nome | VARCHAR(80) | não |  |
| configuracao | TEXT | não |  |
| compartilhada | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## departamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(10) | não | único |
| descricao | VARCHAR(80) | não |  |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## depreciacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| bem_id | INTEGER | não | → bens.id |
| calculo_id | INTEGER | não | → calculos_depreciacao.id |
| ano | INTEGER | não |  |
| mes | INTEGER | não |  |
| valor | NUMERIC(15, 2) | não |  |

Únicos compostos: (bem_id, ano, mes)

## doc_acessos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| documento_id | INTEGER | não | → doc_documentos.id |
| usuario_id | INTEGER | não | → usuarios.id |
| papel | VARCHAR(10) | não |  |

Únicos compostos: (documento_id, usuario_id)

## doc_documentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| proprietario_id | INTEGER | não | → usuarios.id |
| titulo | VARCHAR(180) | não |  |
| tipo | VARCHAR(60) | não |  |
| area | VARCHAR(80) | não |  |
| tags | VARCHAR(255) | não |  |
| classificacao | VARCHAR(12) | não |  |
| estado | VARCHAR(16) | não |  |
| versao_atual | INTEGER | não |  |
| versao_publicada | INTEGER | sim |  |
| validade | DATE | sim |  |
| reter_ate | DATE | não |  |
| base_retencao | VARCHAR(255) | não |  |
| legal_hold | BOOLEAN | não |  |
| descarte_solicitado_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## doc_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| documento_id | INTEGER | não | → doc_documentos.id |
| usuario_id | INTEGER | não | → usuarios.id |
| acao | VARCHAR(35) | não |  |
| versao | INTEGER | não |  |
| mensagem | TEXT | não |  |
| data | DATETIME | não |  |

## doc_versoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| documento_id | INTEGER | não | → doc_documentos.id |
| numero | INTEGER | não |  |
| nome | VARCHAR(180) | não |  |
| mime | VARCHAR(100) | não |  |
| tamanho | INTEGER | não |  |
| sha256 | VARCHAR(64) | não |  |
| conteudo | BLOB | sim |  |
| motivo | VARCHAR(255) | não |  |
| editor_id | INTEGER | não | → usuarios.id |
| criado_em | DATETIME | não |  |
| aprovado_por | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |

Únicos compostos: (documento_id, numero)

## eventos_contabeis

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| tipo_movimento_id | INTEGER | não | → tipos_movimento.id |
| sequencia | INTEGER | não |  |
| campo | VARCHAR(15) | não |  |
| conta_debito_id | INTEGER | sim | → plano_contas.id |
| debito_parametro | VARCHAR(40) | sim |  |
| conta_credito_id | INTEGER | sim | → plano_contas.id |
| credito_parametro | VARCHAR(40) | sim |  |
| historico | VARCHAR(200) | não |  |

## eventos_folha

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(4) | não | único |
| descricao | VARCHAR(80) | não |  |
| tipo | VARCHAR(11) | não |  |
| forma | VARCHAR(10) | não |  |
| fator | NUMERIC(7, 4) | não |  |
| incide_inss | BOOLEAN | não |  |
| incide_irrf | BOOLEAN | não |  |
| incide_fgts | BOOLEAN | não |  |
| incide_dsr | BOOLEAN | não |  |
| sistema | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## eventos_nfe

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| movimento_id | INTEGER | sim | → movimentos.id |
| chave | VARCHAR(44) | não |  |
| tipo_evento | VARCHAR(6) | não |  |
| descricao | VARCHAR(60) | não |  |
| sequencia | INTEGER | não |  |
| justificativa | VARCHAR(1000) | sim |  |
| cstat | VARCHAR(4) | sim |  |
| motivo | VARCHAR(255) | sim |  |
| protocolo | VARCHAR(20) | sim |  |
| ambiente | INTEGER | não |  |
| data_registro | DATETIME | sim |  |
| xml | TEXT | sim |  |
| enviado_por | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## faixas_inss

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| vigencia | DATE | não |  |
| ate | NUMERIC(15, 2) | não |  |
| aliquota | NUMERIC(5, 2) | não |  |

## faixas_irrf

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| vigencia | DATE | não |  |
| ate | NUMERIC(15, 2) | sim |  |
| aliquota | NUMERIC(5, 2) | não |  |
| deducao | NUMERIC(15, 2) | não |  |

## feriados

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| data | DATE | não | único |
| descricao | VARCHAR(80) | não |  |

Únicos compostos: (data)

## ferias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| funcionario_id | INTEGER | não | → funcionarios.id |
| aquisitivo_inicio | DATE | não |  |
| aquisitivo_fim | DATE | não |  |
| inicio_gozo | DATE | não |  |
| dias | INTEGER | não |  |
| abono_dias | INTEGER | não |  |
| faltas_periodo | INTEGER | não |  |
| data_pagamento | DATE | não |  |
| em_dobro | BOOLEAN | não |  |
| status | VARCHAR(9) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## fg_cobranca

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| titulo_id | INTEGER | não | → titulos.id |
| data | DATE | não |  |
| tipo | VARCHAR(12) | não |  |
| descricao | VARCHAR(255) | não |  |
| contato | VARCHAR(120) | sim |  |
| valor_prometido | NUMERIC(15, 2) | sim |  |
| data_promessa | DATE | sim |  |
| proxima_acao | DATE | sim |  |
| acordo_id | INTEGER | sim | → acordos.id |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## fg_emprestimos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| credor_id | INTEGER | não | → parceiros.id |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| conta_bancaria_id | INTEGER | sim | → contas_bancarias.id |
| contrato | VARCHAR(30) | não |  |
| descricao | VARCHAR(120) | não |  |
| sistema | VARCHAR(5) | não |  |
| indice_correcao | VARCHAR(20) | sim |  |
| garantias | VARCHAR(255) | sim |  |
| valor_principal | NUMERIC(15, 2) | não |  |
| taxa_mensal | NUMERIC(9, 6) | não |  |
| parcelas | INTEGER | não |  |
| data_contratacao | DATE | não |  |
| primeiro_vencimento | DATE | não |  |
| estado | VARCHAR(10) | não |  |
| movimento_entrada_id | INTEGER | sim | → movimentos_bancarios.id |
| usuario_id | INTEGER | sim | → usuarios.id |
| motivo_cancelamento | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## fg_encontros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| parceiro_id | INTEGER | não | → parceiros.id |
| receber_id | INTEGER | não | → titulos.id |
| pagar_id | INTEGER | não | → titulos.id |
| baixa_receber_id | INTEGER | sim | → baixas.id |
| baixa_pagar_id | INTEGER | sim | → baixas.id |
| data | DATE | não |  |
| valor | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(10) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| motivo_estorno | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## fg_prestacao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| prestacao_id | INTEGER | não | → fg_prestacoes.id |
| data | DATE | não |  |
| descricao | VARCHAR(200) | não |  |
| categoria | VARCHAR(30) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| comprovante | VARCHAR(255) | não |  |

## fg_prestacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| adiantamento_id | INTEGER | não | → titulos.id |
| responsavel_id | INTEGER | não | → usuarios.id |
| estado | VARCHAR(10) | não |  |
| valor_adiantado | NUMERIC(15, 2) | não |  |
| valor_gasto | NUMERIC(15, 2) | não |  |
| valor_compensado | NUMERIC(15, 2) | não |  |
| saldo_devolver | NUMERIC(15, 2) | não |  |
| saldo_reembolsar | NUMERIC(15, 2) | não |  |
| titulo_despesa_id | INTEGER | sim | → titulos.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| motivo_reprovacao | VARCHAR(255) | sim |  |
| observacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## fg_programacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| titulo_id | INTEGER | não | → titulos.id |
| filial_id | INTEGER | não | → filiais.id |
| conta_bancaria_id | INTEGER | não | → contas_bancarias.id |
| data_programada | DATE | não |  |
| valor | NUMERIC(15, 2) | não |  |
| forma_pagamento | VARCHAR(20) | não |  |
| prioridade | INTEGER | não |  |
| estado | VARCHAR(12) | não |  |
| versao | INTEGER | não |  |
| substituida_por_id | INTEGER | sim | → fg_programacoes.id |
| baixa_id | INTEGER | sim | → baixas.id |
| usuario_id | INTEGER | sim | → usuarios.id |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## fg_recorrentes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| tipo | VARCHAR(7) | não |  |
| parceiro_id | INTEGER | não | → parceiros.id |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| descricao | VARCHAR(120) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| dia_vencimento | INTEGER | não |  |
| periodicidade | VARCHAR(10) | não |  |
| regra_feriado | VARCHAR(10) | não |  |
| indexador | VARCHAR(20) | sim |  |
| inicio | DATE | não |  |
| fim | DATE | sim |  |
| ativa | BOOLEAN | não |  |
| ultima_competencia | VARCHAR(7) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## fg_solicitacoes_aprovacao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| tipo | VARCHAR(12) | não |  |
| descricao | VARCHAR(200) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| dados | TEXT | não |  |
| justificativa | VARCHAR(255) | não |  |
| estado | VARCHAR(10) | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| decisor_id | INTEGER | sim | → usuarios.id |
| motivo_decisao | VARCHAR(255) | sim |  |
| resultado | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## filiais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(4) | não |  |
| razao_social | VARCHAR(150) | não |  |
| nome_fantasia | VARCHAR(150) | sim |  |
| cnpj | VARCHAR(14) | não | único |
| inscricao_estadual | VARCHAR(20) | sim |  |
| inscricao_municipal | VARCHAR(20) | sim |  |
| crt | INTEGER | não |  |
| regime_pis_cofins | VARCHAR(15) | não |  |
| contribuinte_ipi | BOOLEAN | não |  |
| cep | VARCHAR(8) | sim |  |
| logradouro | VARCHAR(150) | sim |  |
| numero | VARCHAR(20) | sim |  |
| complemento | VARCHAR(80) | sim |  |
| bairro | VARCHAR(80) | sim |  |
| cidade | VARCHAR(80) | não |  |
| uf | VARCHAR(2) | não |  |
| codigo_ibge | VARCHAR(7) | não |  |
| telefone | VARCHAR(30) | sim |  |
| email | VARCHAR(160) | sim |  |
| ambiente_nfe | INTEGER | não |  |
| ativa | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo); (cnpj)

## fis_classificacao_reforma

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ncm_prefixo | VARCHAR(8) | não |  |
| cst | VARCHAR(3) | não |  |
| cclass_trib | VARCHAR(6) | não |  |
| reducao_percentual | NUMERIC(7, 4) | não |  |
| descricao | VARCHAR(160) | não |  |
| vigencia_inicio | DATE | não |  |
| vigencia_fim | DATE | sim |  |

Únicos compostos: (ncm_prefixo, vigencia_inicio)

## fis_config_nfce

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | único → filiais.id |
| tipo_movimento_id | INTEGER | não | → tipos_movimento.id |
| condicao_id | INTEGER | não | → condicoes_pagamento.id |
| conta_caixa_id | INTEGER | não | → contas_bancarias.id |
| parceiro_consumidor_id | INTEGER | não | → parceiros.id |
| csc_id | VARCHAR(6) | não |  |
| csc | BLOB | não |  |
| versao_qrcode | VARCHAR(1) | não |  |
| url_qrcode | VARCHAR(200) | não |  |
| url_consulta | VARCHAR(200) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id)

## fis_controle_nsu

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | PK → filiais.id |
| ultimo_nsu | VARCHAR(15) | não |  |
| ultima_consulta | DATETIME | sim |  |
| ultimo_status | VARCHAR(120) | sim |  |

## fis_cte

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| serie | VARCHAR(3) | não |  |
| numero | INTEGER | não |  |
| cfop | VARCHAR(4) | não |  |
| natureza_operacao | VARCHAR(60) | não |  |
| tipo_servico | INTEGER | não |  |
| remetente_id | INTEGER | não | → parceiros.id |
| destinatario_id | INTEGER | não | → parceiros.id |
| tomador | INTEGER | não |  |
| municipio_inicio | VARCHAR(7) | não |  |
| uf_inicio | VARCHAR(2) | não |  |
| municipio_fim | VARCHAR(7) | não |  |
| uf_fim | VARCHAR(2) | não |  |
| valor_prestacao | NUMERIC(15, 2) | não |  |
| valor_receber | NUMERIC(15, 2) | não |  |
| componentes | TEXT | não |  |
| cst_icms | VARCHAR(2) | não |  |
| aliquota_icms | NUMERIC(5, 2) | não |  |
| valor_icms | NUMERIC(15, 2) | não |  |
| valor_carga | NUMERIC(15, 2) | não |  |
| produto_predominante | VARCHAR(60) | não |  |
| peso_kg | NUMERIC(15, 4) | não |  |
| documentos | TEXT | não |  |
| rntrc | VARCHAR(8) | não |  |
| placa | VARCHAR(7) | sim |  |
| titulo_id | INTEGER | sim | → titulos.id |
| estado | VARCHAR(12) | não |  |
| chave | VARCHAR(50) | sim | único |
| protocolo | VARCHAR(30) | sim |  |
| cstat | VARCHAR(5) | sim |  |
| motivo | VARCHAR(255) | sim |  |
| xml | TEXT | sim |  |
| xml_autorizado | TEXT | sim |  |
| autorizado_em | DATETIME | sim |  |
| usuario_id | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (chave); (filial_id, serie, numero)

## fis_documentos_recebidos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| chave | VARCHAR(44) | não |  |
| nsu | VARCHAR(15) | sim |  |
| origem | VARCHAR(12) | não |  |
| cnpj_emitente | VARCHAR(14) | não |  |
| nome_emitente | VARCHAR(150) | sim |  |
| ie_emitente | VARCHAR(20) | sim |  |
| data_emissao | DATE | sim |  |
| valor | NUMERIC(15, 2) | sim |  |
| situacao_sefaz | VARCHAR(10) | não |  |
| xml | TEXT | sim |  |
| manifestacao | VARCHAR(14) | não |  |
| data_manifestacao | DATETIME | sim |  |
| protocolo_manifestacao | VARCHAR(20) | sim |  |
| justificativa | VARCHAR(255) | sim |  |
| movimento_id | INTEGER | sim | → movimentos.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, chave)

## fis_entradas_xml

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| chave | VARCHAR(44) | não | único |
| emitente_cnpj | VARCHAR(14) | não |  |
| emitente_nome | VARCHAR(150) | não |  |
| parceiro_id | INTEGER | sim | → parceiros.id |
| numero | INTEGER | não |  |
| serie | VARCHAR(3) | não |  |
| emissao | DATE | não |  |
| valor | NUMERIC(15, 2) | não |  |
| origem | VARCHAR(10) | não |  |
| xml | TEXT | não |  |
| estado | VARCHAR(12) | não |  |
| classificacao | TEXT | não |  |
| pendencias | TEXT | não |  |
| regra_id | INTEGER | sim | → fis_regras_entrada.id |
| movimento_id | INTEGER | sim | → movimentos.id |
| motivo | VARCHAR(300) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (chave)

## fis_eventos_documento

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| documento | VARCHAR(10) | não |  |
| documento_id | INTEGER | não |  |
| tipo_evento | VARCHAR(8) | não |  |
| descricao | VARCHAR(60) | não |  |
| justificativa | VARCHAR(255) | sim |  |
| cstat | VARCHAR(5) | sim |  |
| protocolo | VARCHAR(30) | sim |  |
| xml | TEXT | sim |  |
| em | DATETIME | não |  |
| usuario_id | INTEGER | sim |  |

## fis_imposto_seletivo

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ncm_prefixo | VARCHAR(8) | não |  |
| descricao | VARCHAR(120) | não |  |
| aliquota | NUMERIC(7, 4) | não |  |
| cclass_trib | VARCHAR(6) | não |  |
| vigencia_inicio | DATE | não |  |
| vigencia_fim | DATE | sim |  |

## fis_mdfe

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| serie | VARCHAR(3) | não |  |
| numero | INTEGER | não |  |
| tipo_emitente | INTEGER | não |  |
| uf_inicio | VARCHAR(2) | não |  |
| uf_fim | VARCHAR(2) | não |  |
| percurso | TEXT | não |  |
| carregamento | TEXT | não |  |
| descarregamento | TEXT | não |  |
| placa | VARCHAR(7) | não |  |
| renavam | VARCHAR(11) | sim |  |
| tara_kg | INTEGER | não |  |
| uf_veiculo | VARCHAR(2) | não |  |
| tipo_rodado | VARCHAR(2) | não |  |
| tipo_carroceria | VARCHAR(2) | não |  |
| condutores | TEXT | não |  |
| rntrc | VARCHAR(8) | sim |  |
| valor_carga | NUMERIC(15, 2) | não |  |
| peso_kg | NUMERIC(15, 4) | não |  |
| encerrado_em | DATE | sim |  |
| municipio_encerramento | VARCHAR(7) | sim |  |
| estado | VARCHAR(12) | não |  |
| chave | VARCHAR(50) | sim | único |
| protocolo | VARCHAR(30) | sim |  |
| cstat | VARCHAR(5) | sim |  |
| motivo | VARCHAR(255) | sim |  |
| xml | TEXT | sim |  |
| xml_autorizado | TEXT | sim |  |
| autorizado_em | DATETIME | sim |  |
| usuario_id | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, serie, numero); (chave)

## fis_nfce_pagamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| movimento_id | INTEGER | não | → movimentos.id |
| forma | VARCHAR(2) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| troco | NUMERIC(15, 2) | não |  |
| bandeira | VARCHAR(2) | sim |  |
| autorizacao | VARCHAR(20) | sim |  |

## fis_nfce_vendas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| movimento_id | INTEGER | não | único → movimentos.id |
| pdv | VARCHAR(20) | não |  |
| cpf_cnpj | VARCHAR(14) | sim |  |
| nome | VARCHAR(150) | sim |  |
| contingencia | BOOLEAN | não |  |
| justificativa_contingencia | VARCHAR(256) | sim |  |
| contingencia_em | DATETIME | sim |  |

Únicos compostos: (movimento_id)

## fis_nfe_complementar

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| movimento_origem_id | INTEGER | não | → movimentos.id |
| chave_referenciada | VARCHAR(44) | não |  |
| tipo | VARCHAR(8) | não |  |
| serie | VARCHAR(3) | não |  |
| numero | INTEGER | não |  |
| cfop | VARCHAR(4) | não |  |
| descricao | VARCHAR(120) | não |  |
| valor_produtos | NUMERIC(15, 2) | não |  |
| bc_icms | NUMERIC(15, 2) | não |  |
| valor_icms | NUMERIC(15, 2) | não |  |
| valor_ipi | NUMERIC(15, 2) | não |  |
| valor_icms_st | NUMERIC(15, 2) | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| justificativa | VARCHAR(500) | não |  |
| titulo_id | INTEGER | sim | → titulos.id |
| estado | VARCHAR(12) | não |  |
| chave | VARCHAR(50) | sim | único |
| protocolo | VARCHAR(30) | sim |  |
| cstat | VARCHAR(5) | sim |  |
| motivo | VARCHAR(255) | sim |  |
| xml | TEXT | sim |  |
| xml_autorizado | TEXT | sim |  |
| autorizado_em | DATETIME | sim |  |
| usuario_id | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (chave)

## fis_nfse

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| serie | VARCHAR(5) | não |  |
| numero_dps | INTEGER | não |  |
| competencia | DATE | não |  |
| tomador_id | INTEGER | não | → parceiros.id |
| municipio_prestacao | VARCHAR(7) | não |  |
| codigo_tributacao_nacional | VARCHAR(6) | não |  |
| codigo_tributacao_municipal | VARCHAR(3) | sim |  |
| codigo_nbs | VARCHAR(9) | sim |  |
| discriminacao | TEXT | não |  |
| regime_especial | INTEGER | não |  |
| valor_servico | NUMERIC(15, 2) | não |  |
| deducoes | NUMERIC(15, 2) | não |  |
| desconto_incondicionado | NUMERIC(15, 2) | não |  |
| desconto_condicionado | NUMERIC(15, 2) | não |  |
| base_iss | NUMERIC(15, 2) | não |  |
| aliquota_iss | NUMERIC(5, 2) | não |  |
| valor_iss | NUMERIC(15, 2) | não |  |
| iss_retido | BOOLEAN | não |  |
| retencao_pis | NUMERIC(15, 2) | não |  |
| retencao_cofins | NUMERIC(15, 2) | não |  |
| retencao_csll | NUMERIC(15, 2) | não |  |
| retencao_irrf | NUMERIC(15, 2) | não |  |
| retencao_inss | NUMERIC(15, 2) | não |  |
| valor_liquido | NUMERIC(15, 2) | não |  |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| vencimento | DATE | sim |  |
| titulo_id | INTEGER | sim | → titulos.id |
| numero_nfse | VARCHAR(15) | sim |  |
| estado | VARCHAR(12) | não |  |
| chave | VARCHAR(50) | sim | único |
| protocolo | VARCHAR(30) | sim |  |
| cstat | VARCHAR(5) | sim |  |
| motivo | VARCHAR(255) | sim |  |
| xml | TEXT | sim |  |
| xml_autorizado | TEXT | sim |  |
| autorizado_em | DATETIME | sim |  |
| usuario_id | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, serie, numero_dps); (chave)

## fis_obrigacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| codigo | VARCHAR(20) | não |  |
| descricao | VARCHAR(120) | não |  |
| esfera | VARCHAR(9) | não |  |
| periodicidade | VARCHAR(10) | não |  |
| dia_vencimento | INTEGER | não |  |
| meses_apos | INTEGER | não |  |
| mes_vencimento | INTEGER | sim |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, codigo)

## fis_obrigacoes_entregas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| obrigacao_id | INTEGER | não | → fis_obrigacoes.id |
| competencia | VARCHAR(7) | não |  |
| prazo | DATE | não |  |
| entregue_em | DATE | sim |  |
| recibo | VARCHAR(80) | sim |  |
| observacao | VARCHAR(300) | sim |  |
| usuario_id | INTEGER | sim |  |

Únicos compostos: (obrigacao_id, competencia)

## fis_parametros_reforma

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| ano | INTEGER | não | único |
| aliquota_cbs | NUMERIC(7, 4) | não |  |
| aliquota_ibs_uf | NUMERIC(7, 4) | não |  |
| aliquota_ibs_mun | NUMERIC(7, 4) | não |  |
| informar_no_xml | BOOLEAN | não |  |
| cst_padrao | VARCHAR(3) | não |  |
| cclass_trib_padrao | VARCHAR(6) | não |  |
| imposto_seletivo_ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (ano)

## fis_regras_entrada

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| descricao | VARCHAR(120) | não |  |
| parceiro_id | INTEGER | sim | → parceiros.id |
| cfop_origem | VARCHAR(4) | sim |  |
| tipo_movimento_id | INTEGER | não | → tipos_movimento.id |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| condicao_id | INTEGER | sim | → condicoes_pagamento.id |
| natureza_base_credito | VARCHAR(2) | sim |  |
| escriturar_automatico | BOOLEAN | não |  |
| prioridade | INTEGER | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## fis_regras_retencao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| tributo | VARCHAR(6) | não |  |
| descricao | VARCHAR(120) | não |  |
| aliquota | NUMERIC(7, 4) | não |  |
| valor_minimo | NUMERIC(15, 2) | não |  |
| codigo_receita | VARCHAR(10) | sim |  |
| codigo_reinf | VARCHAR(9) | sim |  |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| orgao_parceiro_id | INTEGER | não | → parceiros.id |
| natureza_recolhimento_id | INTEGER | sim | → naturezas_financeiras.id |
| dia_vencimento | INTEGER | não |  |
| antecipa_dia_util | BOOLEAN | não |  |
| somente_pj | BOOLEAN | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## fis_reinf_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| lote_id | INTEGER | não | → fis_reinf_lotes.id |
| evento | VARCHAR(8) | não |  |
| id_evento | VARCHAR(36) | não | único |
| referencia | VARCHAR(150) | sim |  |
| valor_retido | NUMERIC(15, 2) | não |  |
| xml_assinado | TEXT | não |  |
| estado | VARCHAR(12) | não |  |
| recibo | VARCHAR(60) | sim |  |
| ocorrencias | TEXT | sim |  |
| recibo_retificado | VARCHAR(60) | sim |  |

Únicos compostos: (id_evento)

## fis_reinf_lotes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| competencia | VARCHAR(7) | não |  |
| protocolo | VARCHAR(60) | sim |  |
| estado | VARCHAR(12) | não |  |
| xml_lote | TEXT | não |  |
| retorno | TEXT | sim |  |
| enviado_em | DATETIME | sim |  |
| retificacao | BOOLEAN | não |  |
| usuario_id | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## fis_remessas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| movimento_id | INTEGER | não | único → movimentos.id |
| parceiro_id | INTEGER | não | → parceiros.id |
| tipo | VARCHAR(16) | não |  |
| sentido | VARCHAR(8) | não |  |
| chave | VARCHAR(44) | sim |  |
| data | DATE | não |  |
| prazo | DATE | sim |  |
| itens | TEXT | não |  |
| retornos | TEXT | não |  |
| estado | VARCHAR(10) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (movimento_id)

## fis_retencoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| titulo_id | INTEGER | não | → titulos.id |
| regra_id | INTEGER | não | → fis_regras_retencao.id |
| tributo | VARCHAR(6) | não |  |
| competencia | VARCHAR(7) | não |  |
| base | NUMERIC(15, 2) | não |  |
| aliquota | NUMERIC(7, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| dispensada | BOOLEAN | não |  |
| codigo_receita | VARCHAR(10) | sim |  |
| titulo_recolhimento_id | INTEGER | sim | → titulos.id |
| baixa_id | INTEGER | sim | → baixas.id |
| estornada | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## folhas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| ano | INTEGER | não |  |
| mes | INTEGER | não |  |
| tipo | VARCHAR(12) | não |  |
| status | VARCHAR(7) | não |  |
| data_pagamento | DATE | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, ano, mes, tipo)

## funcionarios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| matricula | VARCHAR(10) | não |  |
| nome | VARCHAR(120) | não |  |
| cpf | VARCHAR(11) | não | único |
| pis | VARCHAR(11) | não |  |
| data_nascimento | DATE | não |  |
| sexo | VARCHAR(1) | não |  |
| data_admissao | DATE | não |  |
| tipo_contrato | VARCHAR(15) | não |  |
| data_fim_experiencia | DATE | sim |  |
| cargo_id | INTEGER | não | → cargos.id |
| departamento_id | INTEGER | não | → departamentos.id |
| tipo_salario | VARCHAR(10) | não |  |
| salario | NUMERIC(15, 2) | não |  |
| horas_mensais | INTEGER | não |  |
| dependentes_irrf | INTEGER | não |  |
| vale_transporte | NUMERIC(15, 2) | não |  |
| percentual_adiantamento | NUMERIC(5, 2) | não |  |
| insalubridade_grau | INTEGER | não |  |
| periculosidade | BOOLEAN | não |  |
| banco | VARCHAR(3) | sim |  |
| agencia | VARCHAR(10) | sim |  |
| conta | VARCHAR(20) | sim |  |
| saldo_fgts_anterior | NUMERIC(15, 2) | não |  |
| situacao | VARCHAR(8) | não |  |
| data_demissao | DATE | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (cpf); (filial_id, matricula)

## grupos_estoque

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(10) | não | único |
| descricao | VARCHAR(80) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## grupos_parceiro

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(10) | não | único |
| descricao | VARCHAR(80) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## grupos_patrimoniais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(10) | não |  |
| descricao | VARCHAR(80) | não |  |
| taxa_anual | NUMERIC(5, 2) | não |  |
| conta_ativo_id | INTEGER | sim | → plano_contas.id |
| conta_depreciacao_acumulada_id | INTEGER | sim | → plano_contas.id |
| conta_despesa_id | INTEGER | sim | → plano_contas.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## historicos_padrao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(10) | não |  |
| texto | VARCHAR(200) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## holerite_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| holerite_id | INTEGER | não | → holerites.id |
| codigo | VARCHAR(4) | não |  |
| descricao | VARCHAR(80) | não |  |
| tipo | VARCHAR(11) | não |  |
| referencia | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |

## holerites

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| funcionario_id | INTEGER | não | → funcionarios.id |
| tipo | VARCHAR(12) | não |  |
| ano | INTEGER | não |  |
| mes | INTEGER | não |  |
| folha_id | INTEGER | sim | → folhas.id |
| ferias_id | INTEGER | sim | → ferias.id |
| rescisao_id | INTEGER | sim | → rescisoes.id |
| proventos | NUMERIC(15, 2) | não |  |
| descontos | NUMERIC(15, 2) | não |  |
| liquido | NUMERIC(15, 2) | não |  |
| base_inss | NUMERIC(15, 2) | não |  |
| base_irrf | NUMERIC(15, 2) | não |  |
| base_fgts | NUMERIC(15, 2) | não |  |
| inss | NUMERIC(15, 2) | não |  |
| irrf | NUMERIC(15, 2) | não |  |
| fgts | NUMERIC(15, 2) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## imp_aprovacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| job_id | INTEGER | não | único → imp_jobs.id |
| regra_id | INTEGER | sim | → imp_regras_aprovacao.id |
| estado | VARCHAR(10) | não |  |
| solicitado_por | INTEGER | sim | → usuarios.id |
| solicitado_em | DATETIME | não |  |
| decidido_por | INTEGER | sim | → usuarios.id |
| decidido_em | DATETIME | sim |  |
| comentario | VARCHAR(300) | sim |  |
| checksum_aprovado | VARCHAR(64) | sim |  |

Únicos compostos: (job_id)

## imp_conector_execucoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| conector_id | INTEGER | não | → imp_conectores.id |
| origem | VARCHAR(8) | não |  |
| inicio | DATETIME | não |  |
| fim | DATETIME | sim |  |
| linhas | INTEGER | não |  |
| job_id | INTEGER | sim | → imp_jobs.id |
| sucesso | BOOLEAN | não |  |
| mensagem | TEXT | sim |  |

## imp_conectores

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | sim | → filiais.id |
| nome | VARCHAR(80) | não |  |
| tipo | VARCHAR(5) | não |  |
| entidade | VARCHAR(30) | não |  |
| modo | VARCHAR(12) | não |  |
| sistema_id | INTEGER | sim | → int_sistemas.id |
| endereco_cifrado | BLOB | não |  |
| consulta | TEXT | sim |  |
| cabecalhos_cifrados | BLOB | sim |  |
| campo_proxima_pagina | VARCHAR(80) | sim |  |
| mapeamento | TEXT | sim |  |
| padroes | TEXT | sim |  |
| limite_linhas | INTEGER | não |  |
| executar_automatico | BOOLEAN | não |  |
| atualizar_existentes | BOOLEAN | não |  |
| frequencia | VARCHAR(8) | não |  |
| hora | INTEGER | não |  |
| dia_semana | INTEGER | não |  |
| proxima_execucao | DATETIME | sim |  |
| ativo | BOOLEAN | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, nome)

## imp_de_para

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| entidade | VARCHAR(30) | não |  |
| campo | VARCHAR(60) | não |  |
| valor_origem | VARCHAR(200) | não |  |
| valor_destino | VARCHAR(200) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, entidade, campo, valor_origem)

## imp_historico_legado

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| sistema | VARCHAR(40) | não |  |
| entidade | VARCHAR(40) | não |  |
| chave_externa | VARCHAR(80) | não |  |
| referencia | VARCHAR(80) | sim |  |
| data | DATE | sim |  |
| descricao | VARCHAR(300) | não |  |
| valor | NUMERIC(15, 2) | sim |  |
| dados | TEXT | não |  |
| job_id | INTEGER | sim | → imp_jobs.id |

Únicos compostos: (coligada_id, sistema, entidade, chave_externa)

## imp_jobs

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | sim | → filiais.id |
| entidade | VARCHAR(30) | não |  |
| modo | VARCHAR(12) | não |  |
| sistema_id | INTEGER | sim | → int_sistemas.id |
| arquivo_nome | VARCHAR(200) | não |  |
| formato | VARCHAR(6) | não |  |
| checksum | VARCHAR(64) | não |  |
| tamanho_bytes | INTEGER | não |  |
| idempotency_key | VARCHAR(80) | não |  |
| competencia | DATE | sim |  |
| mapeamento | TEXT | sim |  |
| estado | VARCHAR(12) | não |  |
| total_linhas | INTEGER | não |  |
| validas | INTEGER | não |  |
| invalidas | INTEGER | não |  |
| criadas | INTEGER | não |  |
| atualizadas | INTEGER | não |  |
| ignoradas | INTEGER | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| erro | TEXT | sim |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| executado_em | DATETIME | sim |  |
| revertido_em | DATETIME | sim |  |
| motivo_reversao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, idempotency_key)

## imp_linhas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| job_id | INTEGER | não | → imp_jobs.id |
| numero | INTEGER | não |  |
| dados | TEXT | não |  |
| chave_externa | VARCHAR(80) | sim |  |
| estado | VARCHAR(10) | não |  |
| erros | TEXT | sim |  |
| registro_id | INTEGER | sim |  |
| registro_tipo | VARCHAR(30) | sim |  |
| valor | NUMERIC(15, 2) | sim |  |
| observacao | VARCHAR(255) | sim |  |

## imp_marcacoes_ponto

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| filial_id | INTEGER | não | → filiais.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| data_hora | DATETIME | não |  |
| nsr | VARCHAR(9) | sim |  |
| rep | VARCHAR(17) | sim |  |
| origem | VARCHAR(5) | não |  |
| job_id | INTEGER | sim | → imp_jobs.id |

Únicos compostos: (funcionario_id, data_hora)

## imp_modelos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| entidade | VARCHAR(30) | não |  |
| nome | VARCHAR(80) | não |  |
| versao | INTEGER | não |  |
| mapeamento | TEXT | não |  |
| transformacoes | TEXT | sim |  |
| valores_padrao | TEXT | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (entidade, nome)

## imp_regras_aprovacao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| entidade | VARCHAR(30) | não |  |
| valor_minimo | NUMERIC(15, 2) | não |  |
| linhas_minimas | INTEGER | não |  |
| perfil_id | INTEGER | sim | → perfis.id |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## int_chaves_api

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| sistema_id | INTEGER | não | → int_sistemas.id |
| nome | VARCHAR(80) | não |  |
| prefixo | VARCHAR(12) | não | único |
| segredo_hash | VARCHAR(200) | não |  |
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | sim | → filiais.id |
| escopos | VARCHAR(300) | não |  |
| ip_allowlist | VARCHAR(300) | sim |  |
| vigencia_inicio | DATE | sim |  |
| vigencia_fim | DATE | sim |  |
| limite_por_minuto | INTEGER | não |  |
| ultimo_uso | DATETIME | sim |  |
| ativa | BOOLEAN | não |  |
| revogada_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## int_entregas_webhook

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| evento_id | INTEGER | não | → int_eventos_saida.id |
| assinatura_id | INTEGER | não | → int_webhooks.id |
| tentativa | INTEGER | não |  |
| data | DATETIME | não |  |
| sucesso | BOOLEAN | não |  |
| http_status | INTEGER | sim |  |
| resposta | TEXT | sim |  |
| assinatura_hmac | VARCHAR(80) | sim |  |

## int_eventos_saida

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| tipo | VARCHAR(50) | não |  |
| chave_agregado | VARCHAR(80) | não |  |
| payload | TEXT | não |  |
| estado | VARCHAR(12) | não |  |
| tentativas | INTEGER | não |  |
| proxima_tentativa | DATETIME | sim |  |
| ultima_resposta | TEXT | sim |  |
| criado_em | DATETIME | não |  |
| entregue_em | DATETIME | sim |  |

## int_mapeamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| sistema_id | INTEGER | não | → int_sistemas.id |
| entidade | VARCHAR(30) | não |  |
| campo_origem | VARCHAR(120) | sim |  |
| campo_destino | VARCHAR(80) | não |  |
| transformacao | VARCHAR(12) | não |  |
| parametro | VARCHAR(500) | sim |  |
| obrigatorio | BOOLEAN | não |  |
| ordem | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (sistema_id, entidade, campo_destino)

## int_operacao_pendencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| operacao_id | INTEGER | não | → int_operacoes.id |
| pendencia_id | INTEGER | não | → int_pendencias_cadastrais.id |

Únicos compostos: (operacao_id, pendencia_id)

## int_operacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| sistema_id | INTEGER | não | → int_sistemas.id |
| chave_id | INTEGER | sim | → int_chaves_api.id |
| coligada_id | INTEGER | não | → coligadas.id |
| tipo | VARCHAR(25) | não |  |
| idempotency_key | VARCHAR(80) | não |  |
| external_id | VARCHAR(80) | sim |  |
| correlation_id | VARCHAR(40) | não |  |
| payload_hash | VARCHAR(64) | não |  |
| payload | TEXT | não |  |
| estado | VARCHAR(10) | não |  |
| documento_tipo | VARCHAR(40) | sim |  |
| documento_id | INTEGER | sim |  |
| documento_ids | VARCHAR(300) | sim |  |
| resultado | TEXT | sim |  |
| erro | TEXT | sim |  |
| tentativas | INTEGER | não |  |
| duracao_ms | INTEGER | sim |  |
| recebida_em | DATETIME | não |  |
| concluida_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (sistema_id, idempotency_key)

## int_pendencias_cadastrais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| sistema_id | INTEGER | não | → int_sistemas.id |
| coligada_id | INTEGER | não | → coligadas.id |
| entidade | VARCHAR(30) | não |  |
| id_externo | VARCHAR(80) | não |  |
| mensagem | VARCHAR(300) | não |  |
| sugestao | TEXT | não |  |
| estado | VARCHAR(10) | não |  |
| registro_id | INTEGER | sim |  |
| resolvido_por | INTEGER | sim | → usuarios.id |
| resolvido_em | DATETIME | sim |  |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (sistema_id, entidade, id_externo)

## int_referencias_externas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| sistema_id | INTEGER | não | → int_sistemas.id |
| entidade | VARCHAR(30) | não |  |
| id_externo | VARCHAR(80) | não |  |
| registro_id | INTEGER | não |  |
| criado_em | DATETIME | não |  |

Únicos compostos: (sistema_id, entidade, id_externo)

## int_sistemas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(30) | não | único |
| nome | VARCHAR(120) | não |  |
| tipo | VARCHAR(20) | não |  |
| responsavel | VARCHAR(120) | sim |  |
| observacao | TEXT | sim |  |
| segredo_webhook | VARCHAR(120) | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## int_spans

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| trace_id | VARCHAR(32) | não |  |
| span_id | VARCHAR(16) | não |  |
| parent_span_id | VARCHAR(16) | sim |  |
| nome | VARCHAR(200) | não |  |
| tipo | VARCHAR(14) | não |  |
| inicio | DATETIME | não |  |
| fim | DATETIME | sim |  |
| duracao_ms | INTEGER | sim |  |
| status | VARCHAR(5) | não |  |
| atributos | TEXT | não |  |
| referencia | VARCHAR(60) | sim |  |

## int_versoes_api

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| metodo | VARCHAR(7) | não |  |
| rota | VARCHAR(200) | não |  |
| versao | VARCHAR(10) | não |  |
| estado | VARCHAR(12) | não |  |
| desligar_em | DATE | sim |  |
| substituta | VARCHAR(200) | sim |  |
| observacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (metodo, rota)

## int_webhooks

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| sistema_id | INTEGER | não | → int_sistemas.id |
| url | VARCHAR(300) | não |  |
| eventos | VARCHAR(300) | não |  |
| segredo | VARCHAR(120) | não |  |
| timeout_segundos | INTEGER | não |  |
| max_tentativas | INTEGER | não |  |
| ativa | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## int_webhooks_recebidos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| sistema_id | INTEGER | não | → int_sistemas.id |
| evento_externo_id | VARCHAR(80) | não |  |
| tipo | VARCHAR(50) | não |  |
| assinatura_valida | BOOLEAN | não |  |
| payload | TEXT | não |  |
| recebido_em | DATETIME | não |  |
| processado_em | DATETIME | sim |  |
| estado | VARCHAR(12) | não |  |
| efeito | TEXT | sim |  |
| valor | NUMERIC(15, 2) | sim |  |

Únicos compostos: (sistema_id, evento_externo_id)

## inutilizacoes_nfe

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| ano | INTEGER | não |  |
| modelo | VARCHAR(2) | não |  |
| serie | INTEGER | não |  |
| numero_inicial | INTEGER | não |  |
| numero_final | INTEGER | não |  |
| justificativa | VARCHAR(255) | não |  |
| cstat | VARCHAR(4) | sim |  |
| motivo | VARCHAR(255) | sim |  |
| protocolo | VARCHAR(20) | sim |  |
| ambiente | INTEGER | não |  |
| xml | TEXT | sim |  |
| enviado_por | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## itens_tabela_preco

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| tabela_id | INTEGER | não | → tabelas_preco.id |
| produto_id | INTEGER | não | → produtos.id |
| preco | NUMERIC(15, 4) | não |  |

Únicos compostos: (tabela_id, produto_id)

## kardex

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| produto_id | INTEGER | não | → produtos.id |
| local_id | INTEGER | não | → locais_estoque.id |
| data | DATE | não |  |
| tipo | VARCHAR(1) | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| custo_unitario | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| saldo_quantidade | NUMERIC(15, 4) | não |  |
| custo_medio | NUMERIC(15, 4) | não |  |
| movimento_id | INTEGER | sim |  |
| movimento_item_id | INTEGER | sim |  |
| estorno | BOOLEAN | não |  |
| historico | VARCHAR(200) | não |  |

## lancamentos_contabeis

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | sim | → filiais.id |
| numero | INTEGER | não |  |
| data | DATE | não |  |
| historico | VARCHAR(250) | não |  |
| origem | VARCHAR(20) | não |  |
| origem_id | INTEGER | sim |  |
| estornado | BOOLEAN | não |  |
| estorno_de_id | INTEGER | sim | → lancamentos_contabeis.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## lancamentos_folha

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| funcionario_id | INTEGER | não | → funcionarios.id |
| ano | INTEGER | não |  |
| mes | INTEGER | não |  |
| evento_id | INTEGER | não | → eventos_folha.id |
| referencia | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (funcionario_id, ano, mes, evento_id)

## lgpd_consentimentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| tratamento_id | INTEGER | não | → lgpd_tratamentos.id |
| titular_identificado | VARCHAR(180) | não |  |
| finalidade | TEXT | não |  |
| versao_aviso | VARCHAR(80) | não |  |
| meio_captura | VARCHAR(100) | não |  |
| evidencia | VARCHAR(500) | não |  |
| data_consentimento | DATETIME | sim |  |
| data_revogacao | DATETIME | sim |  |
| chave_vigente | VARCHAR(64) | sim | único |
| estado | VARCHAR(20) | não |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (chave_vigente)

## lgpd_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| entidade | VARCHAR(30) | não |  |
| entidade_id | INTEGER | não |  |
| acao | VARCHAR(30) | não |  |
| estado_anterior | VARCHAR(20) | sim |  |
| estado_posterior | VARCHAR(20) | não |  |
| versao | INTEGER | não |  |
| usuario_id | INTEGER | não | → usuarios.id |
| ocorrido_em | DATETIME | não |  |
| motivo | TEXT | não |  |
| evidencia | VARCHAR(500) | sim |  |

## lgpd_incidentes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| tratamento_id | INTEGER | não | → lgpd_tratamentos.id |
| incidente | VARCHAR(200) | não |  |
| data_ciencia | DATE | não |  |
| tipo_exposicao | VARCHAR(160) | não |  |
| titulares_potencialmente_afetados | INTEGER | sim |  |
| risco_relevante | TEXT | não |  |
| medidas_contencao | TEXT | não |  |
| avaliacao_comunicacao | TEXT | não |  |
| evidencia | VARCHAR(500) | não |  |
| estado | VARCHAR(20) | não |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## lgpd_solicitacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| tratamento_id | INTEGER | não | → lgpd_tratamentos.id |
| protocolo | VARCHAR(40) | não | único |
| titular_identificado | VARCHAR(180) | não |  |
| tipo_solicitacao | VARCHAR(30) | não |  |
| canal | VARCHAR(100) | não |  |
| descricao | TEXT | não |  |
| data_recebimento | DATE | não |  |
| prazo_resposta | DATE | sim |  |
| sistema_envolvido | VARCHAR(100) | não |  |
| identidade_validada | BOOLEAN | não |  |
| evidencia_identidade | VARCHAR(500) | sim |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| providencias | JSON | não |  |
| resultado | TEXT | sim |  |
| evidencia_resposta | VARCHAR(500) | sim |  |
| encerrada_em | DATETIME | sim |  |
| estado | VARCHAR(20) | não |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (protocolo)

## lgpd_tratamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| processo_tratamento | VARCHAR(180) | não |  |
| area_responsavel | VARCHAR(120) | não |  |
| classificacao_risco | VARCHAR(15) | não |  |
| data_revisao | DATE | sim |  |
| sistema | VARCHAR(100) | não |  |
| categoria_titulares | VARCHAR(255) | não |  |
| categoria_dados | TEXT | não |  |
| finalidade | TEXT | não |  |
| base_legal | VARCHAR(255) | não |  |
| compartilhamentos | TEXT | não |  |
| medidas_protecao | TEXT | não |  |
| retencao | TEXT | não |  |
| campos_pessoais | JSON | não |  |
| estado | VARCHAR(20) | não |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## locais_estoque

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| codigo | VARCHAR(10) | não |  |
| descricao | VARCHAR(80) | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, codigo)

## lotes_baixa

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| usuario_id | INTEGER | sim |  |
| quantidade | INTEGER | não |  |
| valor_total | NUMERIC(15, 2) | não |  |

## movimento_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| movimento_id | INTEGER | não | → movimentos.id |
| item | INTEGER | não |  |
| produto_id | INTEGER | não | → produtos.id |
| item_origem_id | INTEGER | sim | → movimento_itens.id |
| quantidade | NUMERIC(15, 4) | não |  |
| quantidade_atendida | NUMERIC(15, 4) | não |  |
| quantidade_devolvida | NUMERIC(15, 4) | não |  |
| preco_unitario | NUMERIC(15, 4) | não |  |
| valor_bruto | NUMERIC(15, 2) | não |  |
| desconto_percentual | NUMERIC(5, 2) | não |  |
| valor_desconto | NUMERIC(15, 2) | não |  |
| valor_frete | NUMERIC(15, 2) | não |  |
| valor_seguro | NUMERIC(15, 2) | não |  |
| valor_outras | NUMERIC(15, 2) | não |  |
| cfop | VARCHAR(4) | sim |  |
| cst_icms | VARCHAR(3) | sim |  |
| origem | INTEGER | não |  |
| bc_icms | NUMERIC(15, 2) | não |  |
| aliq_icms | NUMERIC(5, 2) | não |  |
| red_bc_icms | NUMERIC(5, 2) | não |  |
| valor_icms | NUMERIC(15, 2) | não |  |
| credito_icms | NUMERIC(15, 2) | não |  |
| valor_icms_desonerado | NUMERIC(15, 2) | não |  |
| motivo_desoneracao | VARCHAR(2) | sim |  |
| mva_st | NUMERIC(7, 2) | não |  |
| bc_icms_st | NUMERIC(15, 2) | não |  |
| aliq_icms_st | NUMERIC(5, 2) | não |  |
| valor_icms_st | NUMERIC(15, 2) | não |  |
| cst_ipi | VARCHAR(2) | sim |  |
| bc_ipi | NUMERIC(15, 2) | não |  |
| aliq_ipi | NUMERIC(5, 2) | não |  |
| valor_ipi | NUMERIC(15, 2) | não |  |
| cst_pis | VARCHAR(2) | sim |  |
| bc_pis | NUMERIC(15, 2) | não |  |
| aliq_pis | NUMERIC(5, 2) | não |  |
| valor_pis | NUMERIC(15, 2) | não |  |
| cst_cofins | VARCHAR(2) | sim |  |
| bc_cofins | NUMERIC(15, 2) | não |  |
| aliq_cofins | NUMERIC(5, 2) | não |  |
| valor_cofins | NUMERIC(15, 2) | não |  |
| credito_pis_cofins | BOOLEAN | não |  |
| bc_difal | NUMERIC(15, 2) | não |  |
| aliq_interna_destino | NUMERIC(5, 2) | não |  |
| valor_difal | NUMERIC(15, 2) | não |  |
| valor_fcp_destino | NUMERIC(15, 2) | não |  |
| valor_cred_sn | NUMERIC(15, 2) | não |  |
| bc_ibs_cbs | NUMERIC(15, 2) | não |  |
| valor_cbs | NUMERIC(15, 2) | não |  |
| valor_ibs | NUMERIC(15, 2) | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| custo_unitario | NUMERIC(15, 4) | não |  |

## movimentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| tipo_id | INTEGER | não | → tipos_movimento.id |
| numero | INTEGER | sim |  |
| serie | VARCHAR(3) | sim |  |
| chave_acesso | VARCHAR(44) | sim |  |
| data_emissao | DATE | não |  |
| data_entrada_saida | DATE | não |  |
| parceiro_id | INTEGER | sim | → parceiros.id |
| vendedor_id | INTEGER | sim | → vendedores.id |
| condicao_pagamento_id | INTEGER | sim | → condicoes_pagamento.id |
| tabela_preco_id | INTEGER | sim | → tabelas_preco.id |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| local_id | INTEGER | sim | → locais_estoque.id |
| local_destino_id | INTEGER | sim | → locais_estoque.id |
| movimento_origem_id | INTEGER | sim | → movimentos.id |
| modalidade_frete | INTEGER | não |  |
| status | VARCHAR(16) | não |  |
| observacao | TEXT | sim |  |
| valor_produtos | NUMERIC(15, 2) | não |  |
| valor_desconto | NUMERIC(15, 2) | não |  |
| valor_frete | NUMERIC(15, 2) | não |  |
| valor_seguro | NUMERIC(15, 2) | não |  |
| valor_outras | NUMERIC(15, 2) | não |  |
| bc_icms | NUMERIC(15, 2) | não |  |
| valor_icms | NUMERIC(15, 2) | não |  |
| bc_icms_st | NUMERIC(15, 2) | não |  |
| valor_icms_st | NUMERIC(15, 2) | não |  |
| valor_ipi | NUMERIC(15, 2) | não |  |
| valor_pis | NUMERIC(15, 2) | não |  |
| valor_cofins | NUMERIC(15, 2) | não |  |
| valor_difal | NUMERIC(15, 2) | não |  |
| valor_fcp_destino | NUMERIC(15, 2) | não |  |
| valor_cbs | NUMERIC(15, 2) | não |  |
| valor_ibs | NUMERIC(15, 2) | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| valor_custo | NUMERIC(15, 2) | não |  |
| xml_nfe | TEXT | sim |  |
| status_nfe | VARCHAR(15) | não |  |
| protocolo_nfe | VARCHAR(20) | sim |  |
| cstat_nfe | VARCHAR(4) | sim |  |
| motivo_nfe | VARCHAR(255) | sim |  |
| data_autorizacao | DATETIME | sim |  |
| xml_autorizado | TEXT | sim |  |
| protocolo_cancelamento | VARCHAR(20) | sim |  |
| data_conclusao | DATETIME | sim |  |
| data_cancelamento | DATETIME | sim |  |
| motivo_cancelamento | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## movimentos_bancarios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| conta_bancaria_id | INTEGER | não | → contas_bancarias.id |
| data | DATE | não |  |
| tipo | VARCHAR(7) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| historico | VARCHAR(200) | não |  |
| numero_documento | VARCHAR(30) | sim |  |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| origem | VARCHAR(15) | não |  |
| baixa_id | INTEGER | sim | → baixas.id |
| lote_id | INTEGER | sim | → lotes_baixa.id |
| estorno_de_id | INTEGER | sim | → movimentos_bancarios.id |
| estornado | BOOLEAN | não |  |
| compensado | BOOLEAN | não |  |
| data_compensacao | DATE | sim |  |
| conciliado | BOOLEAN | não |  |
| usuario_id | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## naturezas_financeiras

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | sim | → coligadas.id |
| codigo | VARCHAR(15) | não | único |
| descricao | VARCHAR(80) | não |  |
| tipo | VARCHAR(7) | não |  |
| conta_contabil_id | INTEGER | sim | → plano_contas.id |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## orcamentos_contabeis

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| conta_id | INTEGER | não | → plano_contas.id |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| ano | INTEGER | não |  |
| mes | INTEGER | não |  |
| valor | NUMERIC(15, 2) | não |  |

Únicos compostos: (coligada_id, conta_id, centro_custo_id, ano, mes)

## ordens_compra

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| requisicao_id | INTEGER | não | → requisicoes.id |
| cotacao_id | INTEGER | não | → cotacoes.id |
| fornecedor_id | INTEGER | não | → parceiros.id |
| condicao_pagamento_id | INTEGER | sim | → condicoes_pagamento.id |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| data_emissao | DATE | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| status | VARCHAR(12) | não |  |
| emitida_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## parametros_contabeis

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | PK → coligadas.id |
| chave | VARCHAR(40) | não | PK |
| conta_id | INTEGER | não | → plano_contas.id |

## parametros_financeiros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | PK → coligadas.id |
| juros_mes_padrao | NUMERIC(7, 4) | não |  |
| multa_padrao | NUMERIC(7, 4) | não |  |
| dias_carencia_padrao | INTEGER | não |  |
| calcula_encargos | BOOLEAN | não |  |
| fluxo_por_previsao | BOOLEAN | não |  |
| contabiliza_baixa_por | VARCHAR(12) | não |  |
| permite_baixa_futura | BOOLEAN | não |  |
| exige_natureza | BOOLEAN | não |  |
| aprova_estorno | BOOLEAN | não |  |
| aprova_acordo | BOOLEAN | não |  |
| aprova_baixa_lote | BOOLEAN | não |  |
| aprova_titulo_acima | NUMERIC(15, 2) | sim |  |
| bloquear_duplicidade | BOOLEAN | não |  |

## parametros_folha

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| vigencia | DATE | não | único |
| salario_minimo | NUMERIC(15, 2) | não |  |
| deducao_dependente | NUMERIC(15, 2) | não |  |
| desconto_simplificado | NUMERIC(15, 2) | não |  |
| reducao_limite_isencao | NUMERIC(15, 2) | não |  |
| reducao_limite_final | NUMERIC(15, 2) | não |  |
| reducao_maxima | NUMERIC(15, 2) | não |  |
| reducao_a | NUMERIC(15, 6) | não |  |
| reducao_b | NUMERIC(15, 6) | não |  |
| irrf_minimo_retencao | NUMERIC(15, 2) | não |  |
| fgts_aliquota | NUMERIC(5, 2) | não |  |
| fgts_aprendiz | NUMERIC(5, 2) | não |  |
| inss_patronal | NUMERIC(5, 2) | não |  |
| rat | NUMERIC(5, 2) | não |  |
| terceiros | NUMERIC(5, 2) | não |  |

Únicos compostos: (vigencia)

## parceiros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | sim | → coligadas.id |
| tipo_pessoa | VARCHAR(1) | não |  |
| cpf_cnpj | VARCHAR(14) | não | único |
| nome | VARCHAR(150) | não |  |
| nome_fantasia | VARCHAR(150) | sim |  |
| contribuinte_icms | INTEGER | não |  |
| inscricao_estadual | VARCHAR(20) | sim |  |
| inscricao_suframa | VARCHAR(9) | sim |  |
| consumidor_final | BOOLEAN | não |  |
| email | VARCHAR(160) | sim |  |
| telefone | VARCHAR(30) | sim |  |
| cep | VARCHAR(8) | sim |  |
| logradouro | VARCHAR(150) | sim |  |
| numero | VARCHAR(20) | sim |  |
| complemento | VARCHAR(80) | sim |  |
| bairro | VARCHAR(80) | sim |  |
| cidade | VARCHAR(80) | sim |  |
| uf | VARCHAR(2) | não |  |
| codigo_ibge | VARCHAR(7) | sim |  |
| grupo_id | INTEGER | sim | → grupos_parceiro.id |
| regiao_id | INTEGER | sim | → regioes.id |
| eh_cliente | BOOLEAN | não |  |
| eh_fornecedor | BOOLEAN | não |  |
| limite_credito | NUMERIC(15, 2) | não |  |
| dias_tolerancia_atraso | INTEGER | não |  |
| bloqueado | BOOLEAN | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## partidas_contabeis

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| lancamento_id | INTEGER | não | → lancamentos_contabeis.id |
| conta_id | INTEGER | não | → plano_contas.id |
| tipo | VARCHAR(1) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| historico | VARCHAR(250) | sim |  |

## perfil_permissoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| perfil_id | INTEGER | não | → perfis.id |
| recurso | VARCHAR(30) | não |  |
| acoes | VARCHAR(300) | não |  |

Únicos compostos: (perfil_id, recurso)

## perfis

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| sistema | VARCHAR(12) | não |  |
| codigo | VARCHAR(15) | não |  |
| nome | VARCHAR(80) | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (sistema, codigo)

## periodos_contabeis

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| ano | INTEGER | não |  |
| mes | INTEGER | não |  |
| fechado | BOOLEAN | não |  |

Únicos compostos: (coligada_id, ano, mes)

## plano_contas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(30) | não |  |
| descricao | VARCHAR(120) | não |  |
| tipo | VARCHAR(10) | não |  |
| natureza | VARCHAR(8) | não |  |
| grupo | VARCHAR(20) | não |  |
| grupo_dre | VARCHAR(25) | sim |  |
| codigo_referencial | VARCHAR(30) | sim |  |
| exige_centro_custo | BOOLEAN | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## plt_parametros_alteracoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| secao | VARCHAR(20) | não |  |
| chave | VARCHAR(60) | não |  |
| valor_anterior | TEXT | sim |  |
| valor_novo | TEXT | sim |  |
| motivo | VARCHAR(300) | sim |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| data_hora | DATETIME | não |  |

## plt_regras

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(30) | não |  |
| descricao | VARCHAR(160) | não |  |
| evento | VARCHAR(30) | não |  |
| condicoes | TEXT | não |  |
| combinacao | VARCHAR(7) | não |  |
| acao | VARCHAR(16) | não |  |
| mensagem | VARCHAR(300) | não |  |
| prioridade | INTEGER | não |  |
| vigencia_inicio | DATE | sim |  |
| vigencia_fim | DATE | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## plt_regras_execucoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| regra_id | INTEGER | não | → plt_regras.id |
| evento | VARCHAR(30) | não |  |
| acao | VARCHAR(16) | não |  |
| contexto | TEXT | não |  |
| usuario_id | INTEGER | sim |  |
| data_hora | DATETIME | não |  |

## plt_tabela_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| tabela_id | INTEGER | não | → plt_tabelas.id |
| chave | VARCHAR(40) | não |  |
| descricao | VARCHAR(300) | não |  |
| valores | TEXT | não |  |
| vigencia_inicio | DATE | não |  |
| vigencia_fim | DATE | sim |  |
| ativo | BOOLEAN | não |  |

Únicos compostos: (tabela_id, chave, vigencia_inicio)

## plt_tabelas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(30) | não | único |
| descricao | VARCHAR(160) | não |  |
| colunas | TEXT | não |  |
| sistema | BOOLEAN | não |  |
| fonte | VARCHAR(160) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## politica_senha

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| tamanho_minimo | INTEGER | não |  |
| exige_maiuscula | BOOLEAN | não |  |
| exige_minuscula | BOOLEAN | não |  |
| exige_numero | BOOLEAN | não |  |
| exige_especial | BOOLEAN | não |  |
| validade_dias | INTEGER | não |  |
| historico | INTEGER | não |  |
| tentativas | INTEGER | não |  |
| bloqueio_minutos | INTEGER | não |  |
| sessao_minutos | INTEGER | não |  |
| inatividade_minutos | INTEGER | não |  |

## por_carrinho_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| usuario_id | INTEGER | não | → usuarios.id |
| coligada_id | INTEGER | não | → coligadas.id |
| produto_id | INTEGER | sim | → produtos.id |
| descricao | VARCHAR(200) | sim |  |
| unidade | VARCHAR(6) | sim |  |
| quantidade | NUMERIC(15, 4) | não |  |
| valor_estimado | NUMERIC(15, 2) | não |  |
| observacao | VARCHAR(255) | sim |  |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## por_recebimentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| solicitacao_id | INTEGER | não | → por_solicitacoes.id |
| item_id | INTEGER | sim | → por_solicitacao_itens.id |
| data_recebimento | DATE | não |  |
| quantidade_entregue | NUMERIC(15, 4) | não |  |
| quantidade_aceita | NUMERIC(15, 4) | não |  |
| quantidade_avariada | NUMERIC(15, 4) | não |  |
| resultado | VARCHAR(12) | não |  |
| observacao_divergencia | VARCHAR(255) | sim |  |
| evidencia | VARCHAR(255) | sim |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## por_solicitacao_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| solicitacao_id | INTEGER | não | → por_solicitacoes.id |
| data | DATETIME | não |  |
| estado | VARCHAR(24) | não |  |
| etapa | VARCHAR(60) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| mensagem | VARCHAR(255) | sim |  |
| visivel_solicitante | BOOLEAN | não |  |

## por_solicitacao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| solicitacao_id | INTEGER | não | → por_solicitacoes.id |
| item | INTEGER | não |  |
| produto_id | INTEGER | sim | → produtos.id |
| descricao | VARCHAR(200) | não |  |
| unidade | VARCHAR(6) | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| valor_estimado | NUMERIC(15, 2) | não |  |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| data_necessidade | DATE | sim |  |
| marca_preferida | VARCHAR(60) | sim |  |
| aceita_substituto | BOOLEAN | não |  |
| observacao | VARCHAR(255) | sim |  |
| saldo_disponivel | NUMERIC(15, 4) | sim |  |
| quantidade_recebida | NUMERIC(15, 4) | não |  |
| quantidade_aceita | NUMERIC(15, 4) | não |  |
| quantidade_avariada | NUMERIC(15, 4) | não |  |

## por_solicitacao_rateios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| solicitacao_id | INTEGER | não | → por_solicitacoes.id |
| centro_custo_id | INTEGER | não | → centros_custo.id |
| percentual | NUMERIC(7, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |

## por_solicitacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| tipo | VARCHAR(10) | não |  |
| estado | VARCHAR(14) | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| departamento_id | INTEGER | sim | → departamentos.id |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| titulo | VARCHAR(150) | não |  |
| justificativa | TEXT | não |  |
| prioridade | VARCHAR(11) | não |  |
| motivo_urgencia | VARCHAR(255) | sim |  |
| risco_nao_atendimento | VARCHAR(255) | sim |  |
| data_necessidade | DATE | sim |  |
| endereco_entrega | VARCHAR(200) | sim |  |
| local_entrega_id | INTEGER | sim | → locais_estoque.id |
| fornecedor_sugerido_id | INTEGER | sim | → parceiros.id |
| favorecido_nome | VARCHAR(120) | sim |  |
| favorecido_documento | VARCHAR(14) | sim |  |
| documento_numero | VARCHAR(30) | sim |  |
| vencimento | DATE | sim |  |
| data_ocorrencia | DATE | sim |  |
| comprovante | VARCHAR(255) | sim |  |
| valor_estimado | NUMERIC(15, 2) | não |  |
| valor_aprovado | NUMERIC(15, 2) | sim |  |
| moeda | VARCHAR(3) | não |  |
| requisicao_id | INTEGER | sim | → requisicoes.id |
| titulo_financeiro_id | INTEGER | sim | → titulos.id |
| atendida_por_estoque | BOOLEAN | não |  |
| observacao | TEXT | sim |  |
| motivo_recusa | VARCHAR(255) | sim |  |
| enviada_em | DATETIME | sim |  |
| encerrada_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, numero)

## produtos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | sim | → coligadas.id |
| codigo | VARCHAR(30) | não | único |
| descricao | VARCHAR(120) | não |  |
| tipo | VARCHAR(10) | não |  |
| grupo_id | INTEGER | sim | → grupos_estoque.id |
| unidade | VARCHAR(6) | não |  |
| ncm | VARCHAR(8) | sim |  |
| cest | VARCHAR(7) | sim |  |
| origem | INTEGER | não |  |
| gtin | VARCHAR(14) | sim |  |
| peso_liquido | NUMERIC(15, 4) | não |  |
| peso_bruto | NUMERIC(15, 4) | não |  |
| preco_venda | NUMERIC(15, 2) | não |  |
| custo | NUMERIC(15, 4) | não |  |
| controla_estoque | BOOLEAN | não |  |
| estoque_minimo | NUMERIC(15, 4) | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## produtos_fornecedor

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| parceiro_id | INTEGER | não | → parceiros.id |
| codigo_fornecedor | VARCHAR(60) | não |  |
| produto_id | INTEGER | não | → produtos.id |
| fator_conversao | NUMERIC(15, 6) | não |  |

Únicos compostos: (parceiro_id, codigo_fornecedor)

## regioes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(10) | não | único |
| descricao | VARCHAR(80) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## regras_fiscais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| descricao | VARCHAR(120) | não |  |
| operacao | VARCHAR(7) | não |  |
| prioridade | INTEGER | não |  |
| tipo_movimento_id | INTEGER | sim | → tipos_movimento.id |
| uf_destino | VARCHAR(2) | sim |  |
| ncm_prefixo | VARCHAR(8) | sim |  |
| grupo_estoque_id | INTEGER | sim | → grupos_estoque.id |
| contribuinte | INTEGER | sim |  |
| cfop_interno | VARCHAR(4) | não |  |
| cfop_interestadual | VARCHAR(4) | não |  |
| cst_icms | VARCHAR(3) | não |  |
| aliq_icms | NUMERIC(5, 2) | sim |  |
| red_bc_icms | NUMERIC(5, 2) | não |  |
| mva_st | NUMERIC(7, 2) | não |  |
| aliq_icms_st | NUMERIC(5, 2) | sim |  |
| red_bc_st | NUMERIC(5, 2) | não |  |
| ajusta_mva | BOOLEAN | não |  |
| cst_ipi | VARCHAR(2) | sim |  |
| aliq_ipi | NUMERIC(5, 2) | não |  |
| cst_pis | VARCHAR(2) | sim |  |
| aliq_pis | NUMERIC(5, 2) | sim |  |
| cst_cofins | VARCHAR(2) | sim |  |
| aliq_cofins | NUMERIC(5, 2) | sim |  |
| credita_icms | BOOLEAN | não |  |
| credita_pis_cofins | BOOLEAN | não |  |
| p_cred_sn | NUMERIC(5, 2) | não |  |
| desonera_icms | BOOLEAN | não |  |
| motivo_desoneracao | VARCHAR(2) | sim |  |
| exige_suframa | BOOLEAN | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## requisicao_aprovacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| requisicao_id | INTEGER | não | → requisicoes.id |
| ordem | INTEGER | não |  |
| descricao | VARCHAR(80) | não |  |
| decisao | VARCHAR(10) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| data_hora | DATETIME | sim |  |
| observacao | VARCHAR(255) | sim |  |

## requisicao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| requisicao_id | INTEGER | não | → requisicoes.id |
| item | INTEGER | não |  |
| produto_id | INTEGER | sim | → produtos.id |
| descricao | VARCHAR(200) | não |  |
| unidade | VARCHAR(6) | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| valor_estimado | NUMERIC(15, 2) | não |  |

## requisicoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| titulo | VARCHAR(150) | não |  |
| setor | VARCHAR(80) | sim |  |
| categoria | VARCHAR(80) | sim |  |
| justificativa | TEXT | sim |  |
| urgente | BOOLEAN | não |  |
| data_necessidade | DATE | sim |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| status | VARCHAR(16) | não |  |
| nivel_atual | INTEGER | não |  |
| valor_estimado | NUMERIC(15, 2) | não |  |
| cotacao_vencedora_id | INTEGER | sim |  |
| ordem_compra_id | INTEGER | sim |  |
| observacao | TEXT | sim |  |
| motivo_reprovacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rescisoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| funcionario_id | INTEGER | não | único → funcionarios.id |
| data_desligamento | DATE | não |  |
| tipo | VARCHAR(20) | não |  |
| aviso | VARCHAR(13) | não |  |
| dias_aviso | INTEGER | não |  |
| data_projetada | DATE | não |  |
| data_pagamento | DATE | não |  |
| data_limite_pagamento | DATE | não |  |
| saldo_fgts | NUMERIC(15, 2) | não |  |
| multa_fgts | NUMERIC(15, 2) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (funcionario_id)

## rh_controle_folha

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| folha_id | INTEGER | não | → folhas.id |
| usuario_id | INTEGER | não | → usuarios.id |
| acao | VARCHAR(20) | não |  |
| motivo | TEXT | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_identidades

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| funcionario_id | INTEGER | não | único → funcionarios.id |
| usuario_id | INTEGER | não | único → usuarios.id |
| vinculado_por_id | INTEGER | não | → usuarios.id |
| motivo | TEXT | não |  |
| status | VARCHAR(12) | não |  |
| revogado_em | DATETIME | sim |  |
| revogado_por_id | INTEGER | sim | → usuarios.id |
| motivo_revogacao | TEXT | sim |  |
| acessos_revogados | JSON | não |  |
| sessoes_revogadas | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (funcionario_id); (usuario_id)

## rh_movimentacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| funcionario_id | INTEGER | não | → funcionarios.id |
| filial_origem_id | INTEGER | não | → filiais.id |
| tipo | VARCHAR(20) | não |  |
| vigencia | DATE | não |  |
| motivo | TEXT | não |  |
| anterior | JSON | não |  |
| novo | JSON | não |  |
| status | VARCHAR(12) | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| aplicado_por_id | INTEGER | sim | → usuarios.id |
| aplicado_em | DATETIME | sim |  |
| cancelado_por_id | INTEGER | sim | → usuarios.id |
| cancelamento_motivo | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## saldos_estoque

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| produto_id | INTEGER | não | → produtos.id |
| local_id | INTEGER | não | → locais_estoque.id |
| quantidade | NUMERIC(15, 4) | não |  |
| custo_medio | NUMERIC(15, 4) | não |  |

Únicos compostos: (produto_id, local_id)

## senha_historico

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| usuario_id | INTEGER | não | → usuarios.id |
| senha_hash | VARCHAR(200) | não |  |
| criada_em | DATETIME | não |  |

## sequencias_config

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| escopo | VARCHAR(40) | não | único |
| descricao | VARCHAR(120) | sim |  |
| prefixo | VARCHAR(10) | não |  |
| sufixo | VARCHAR(10) | não |  |
| tamanho | INTEGER | não |  |
| reinicio | VARCHAR(7) | não |  |

Únicos compostos: (escopo)

## sequencias_documento

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| escopo | VARCHAR(40) | não | único |
| ultimo | INTEGER | não |  |

Únicos compostos: (escopo)

## sequencias_reservas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| escopo | VARCHAR(40) | não |  |
| inicio | INTEGER | não |  |
| fim | INTEGER | não |  |
| motivo | VARCHAR(200) | não |  |
| expira_em | DATE | sim |  |
| cancelada | BOOLEAN | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| criada_em | DATETIME | não |  |

## sessoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| jti | VARCHAR(40) | não | único |
| usuario_id | INTEGER | não | → usuarios.id |
| escopo | VARCHAR(12) | não |  |
| criada_em | DATETIME | não |  |
| expira_em | DATETIME | não |  |
| ultimo_uso | DATETIME | não |  |
| ip | VARCHAR(45) | sim |  |
| revogada | BOOLEAN | não |  |

Únicos compostos: (jti)

## tabelas_preco

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(10) | não | único |
| descricao | VARCHAR(80) | não |  |
| vigencia_inicio | DATE | sim |  |
| vigencia_fim | DATE | sim |  |
| ativa | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## tes_ajustes_cambiais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| titulo_id | INTEGER | não | → titulos.id |
| data | DATE | não |  |
| motivo | VARCHAR(14) | não |  |
| taxa_anterior | NUMERIC(18, 8) | não |  |
| taxa_nova | NUMERIC(18, 8) | não |  |
| saldo_moeda | NUMERIC(15, 2) | não |  |
| variacao | NUMERIC(15, 2) | não |  |
| lancamento_id | INTEGER | sim | → lancamentos_contabeis.id |

## tes_aplicacao_movimentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| aplicacao_id | INTEGER | não | → tes_aplicacoes.id |
| tipo | VARCHAR(12) | não |  |
| data | DATE | não |  |
| competencia | VARCHAR(7) | sim |  |
| valor | NUMERIC(15, 2) | não |  |
| movimento_bancario_id | INTEGER | sim | → movimentos_bancarios.id |
| detalhe | VARCHAR(200) | sim |  |

## tes_aplicacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| conta_origem_id | INTEGER | não | → contas_bancarias.id |
| conta_aplicacao_id | INTEGER | não | → contas_bancarias.id |
| instituicao_id | INTEGER | sim | → parceiros.id |
| produto | VARCHAR(12) | não |  |
| descricao | VARCHAR(120) | não |  |
| indexador | VARCHAR(10) | não |  |
| percentual_indexador | NUMERIC(7, 3) | não |  |
| taxa_pre_anual | NUMERIC(7, 4) | não |  |
| isento_ir | BOOLEAN | não |  |
| data_aplicacao | DATE | não |  |
| vencimento | DATE | sim |  |
| liquidez_diaria | BOOLEAN | não |  |
| valor_aplicado | NUMERIC(15, 2) | não |  |
| saldo_bruto | NUMERIC(15, 2) | não |  |
| principal_remanescente | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(10) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## tes_config_pos_fixado

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| emprestimo_id | INTEGER | não | único → fg_emprestimos.id |
| indice | VARCHAR(10) | não |  |
| percentual_indice | NUMERIC(7, 3) | não |  |

Únicos compostos: (emprestimo_id)

## tes_config_reajuste

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| recorrente_id | INTEGER | não | único → fg_recorrentes.id |
| indice | VARCHAR(10) | não |  |
| mes_reajuste | INTEGER | não |  |
| percentual_adicional | NUMERIC(7, 4) | não |  |
| piso_zero | BOOLEAN | não |  |

Únicos compostos: (recorrente_id)

## tes_contratos_cambio

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| numero | VARCHAR(30) | não |  |
| tipo | VARCHAR(12) | não |  |
| banco_id | INTEGER | sim | → parceiros.id |
| titulo_id | INTEGER | sim | → titulos.id |
| conta_bancaria_id | INTEGER | não | → contas_bancarias.id |
| moeda | VARCHAR(3) | não |  |
| valor_moeda | NUMERIC(15, 2) | não |  |
| taxa | NUMERIC(18, 8) | não |  |
| data_contratacao | DATE | não |  |
| data_liquidacao_prevista | DATE | não |  |
| iof | NUMERIC(15, 2) | não |  |
| tarifa | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(10) | não |  |
| data_liquidacao | DATE | sim |  |
| baixa_id | INTEGER | sim | → baixas.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## tes_correcoes_emprestimo

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| emprestimo_id | INTEGER | não | → fg_emprestimos.id |
| competencia | VARCHAR(7) | não |  |
| indice | VARCHAR(10) | não |  |
| percentual_aplicado | NUMERIC(10, 6) | não |  |
| saldo_antes | NUMERIC(15, 2) | não |  |
| saldo_depois | NUMERIC(15, 2) | não |  |
| parcelas_recalculadas | INTEGER | não |  |
| criada_em | DATETIME | não |  |

Únicos compostos: (emprestimo_id, competencia)

## tes_cronograma_emprestimo

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| emprestimo_id | INTEGER | não | → fg_emprestimos.id |
| parcela | INTEGER | não |  |
| vencimento | DATE | não |  |
| amortizacao | NUMERIC(15, 2) | não |  |
| juros | NUMERIC(15, 2) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| titulo_id | INTEGER | sim | → titulos.id |

Únicos compostos: (emprestimo_id, parcela)

## tes_fechamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| data_ate | DATE | não |  |
| estado | VARCHAR(10) | não |  |
| pendencias | TEXT | não |  |
| justificativa | VARCHAR(500) | sim |  |
| usuario_id | INTEGER | sim |  |
| fechado_em | DATETIME | não |  |
| reaberto_por | INTEGER | sim |  |
| reaberto_em | DATETIME | sim |  |
| motivo_reabertura | VARCHAR(500) | sim |  |

## tes_fechamentos_diarios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| conta_bancaria_id | INTEGER | não | → contas_bancarias.id |
| data | DATE | não |  |
| saldo_sistema | NUMERIC(15, 2) | não |  |
| saldo_informado | NUMERIC(15, 2) | sim |  |
| diferenca | NUMERIC(15, 2) | não |  |
| pendencias | TEXT | não |  |
| justificativa | VARCHAR(500) | sim |  |
| usuario_id | INTEGER | sim |  |
| fechado_em | DATETIME | não |  |

Únicos compostos: (conta_bancaria_id, data)

## tes_garantias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| sentido | VARCHAR(9) | não |  |
| tipo | VARCHAR(16) | não |  |
| descricao | VARCHAR(200) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| parceiro_id | INTEGER | sim | → parceiros.id |
| emprestimo_id | INTEGER | sim | → fg_emprestimos.id |
| aplicacao_id | INTEGER | sim | → tes_aplicacoes.id |
| contrato | VARCHAR(60) | sim |  |
| inicio | DATE | não |  |
| vencimento | DATE | sim |  |
| custo_anual | NUMERIC(7, 4) | sim |  |
| estado | VARCHAR(10) | não |  |
| observacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## tes_indices

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| codigo | VARCHAR(10) | não |  |
| competencia | VARCHAR(7) | não |  |
| percentual | NUMERIC(10, 6) | não |  |
| fonte | VARCHAR(20) | não |  |

Únicos compostos: (codigo, competencia)

## tes_intercompany

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_pagadora_id | INTEGER | não | → coligadas.id |
| conta_bancaria_id | INTEGER | não | → contas_bancarias.id |
| titulo_id | INTEGER | não | → titulos.id |
| valor | NUMERIC(15, 2) | não |  |
| data | DATE | não |  |
| titulo_receber_id | INTEGER | sim | → titulos.id |
| titulo_pagar_id | INTEGER | sim | → titulos.id |
| movimento_id | INTEGER | sim | → movimentos_bancarios.id |
| estado | VARCHAR(10) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## tes_operacao_titulos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| operacao_id | INTEGER | não | → tes_operacoes_recebiveis.id |
| titulo_id | INTEGER | não | → titulos.id |
| valor_face | NUMERIC(15, 2) | não |  |
| desagio | NUMERIC(15, 2) | não |  |
| dias | INTEGER | não |  |
| estado | VARCHAR(10) | não |  |

## tes_operacoes_recebiveis

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| tipo | VARCHAR(12) | não |  |
| contraparte_id | INTEGER | não | → parceiros.id |
| conta_bancaria_id | INTEGER | não | → contas_bancarias.id |
| data | DATE | não |  |
| taxa_mensal | NUMERIC(9, 6) | não |  |
| valor_face | NUMERIC(15, 2) | não |  |
| desagio | NUMERIC(15, 2) | não |  |
| tarifas | NUMERIC(15, 2) | não |  |
| valor_liquido | NUMERIC(15, 2) | não |  |
| coobrigacao | BOOLEAN | não |  |
| estado | VARCHAR(10) | não |  |
| titulo_passivo_id | INTEGER | sim | → titulos.id |
| movimento_id | INTEGER | sim | → movimentos_bancarios.id |
| lancamento_id | INTEGER | sim | → lancamentos_contabeis.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## tes_pooling

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| descricao | VARCHAR(120) | não |  |
| conta_master_id | INTEGER | não | → contas_bancarias.id |
| participantes | TEXT | não |  |
| ativa | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## tes_pooling_execucoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| regra_id | INTEGER | não | → tes_pooling.id |
| data | DATE | não |  |
| transferencias | TEXT | não |  |
| total_concentrado | NUMERIC(15, 2) | não |  |
| total_coberto | NUMERIC(15, 2) | não |  |
| executada_em | DATETIME | não |  |

Únicos compostos: (regra_id, data)

## tes_reajustes_recorrente

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| recorrente_id | INTEGER | não | → fg_recorrentes.id |
| competencia | VARCHAR(7) | não |  |
| indice | VARCHAR(10) | não |  |
| percentual_acumulado | NUMERIC(10, 6) | não |  |
| valor_antes | NUMERIC(15, 2) | não |  |
| valor_depois | NUMERIC(15, 2) | não |  |
| criada_em | DATETIME | não |  |

Únicos compostos: (recorrente_id, competencia)

## tes_regua_etapas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| regua_id | INTEGER | não | → tes_reguas.id |
| dias | INTEGER | não |  |
| acao | VARCHAR(16) | não |  |
| mensagem | TEXT | não |  |

## tes_regua_execucoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| etapa_id | INTEGER | não | → tes_regua_etapas.id |
| titulo_id | INTEGER | não | → titulos.id |
| data | DATE | não |  |
| resultado | VARCHAR(200) | não |  |
| ocorrencia_id | INTEGER | sim |  |

Únicos compostos: (etapa_id, titulo_id)

## tes_reguas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| descricao | VARCHAR(120) | não |  |
| ativa | BOOLEAN | não |  |
| valor_minimo | NUMERIC(15, 2) | não |  |
| grupo_parceiro_id | INTEGER | sim | → grupos_parceiro.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## tes_titulos_moeda

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| titulo_id | INTEGER | não | único → titulos.id |
| moeda | VARCHAR(3) | não |  |
| valor_moeda | NUMERIC(15, 2) | não |  |
| taxa_emissao | NUMERIC(18, 8) | não |  |
| taxa_atual | NUMERIC(18, 8) | não |  |

Únicos compostos: (titulo_id)

## tipos_documento

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(10) | não | único |
| descricao | VARCHAR(80) | não |  |
| aplicacao | VARCHAR(7) | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## tipos_movimento

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(10) | não | único |
| descricao | VARCHAR(80) | não |  |
| classe | VARCHAR(8) | não |  |
| tipo_parceiro | VARCHAR(10) | não |  |
| efeito_estoque | VARCHAR(13) | não |  |
| efeito_financeiro | VARCHAR(7) | não |  |
| efeito_fiscal | VARCHAR(7) | não |  |
| emite_nfe | BOOLEAN | não |  |
| modelo | VARCHAR(2) | não |  |
| serie | VARCHAR(3) | não |  |
| documento_terceiro | BOOLEAN | não |  |
| calcula_impostos | BOOLEAN | não |  |
| devolucao | BOOLEAN | não |  |
| tipo_origem_devolucao_id | INTEGER | sim | → tipos_movimento.id |
| tipo_destino_id | INTEGER | sim | → tipos_movimento.id |
| exige_aprovacao | BOOLEAN | não |  |
| verifica_credito | BOOLEAN | não |  |
| permite_estoque_negativo | BOOLEAN | não |  |
| usa_preco | VARCHAR(5) | não |  |
| natureza_operacao | VARCHAR(60) | não |  |
| cfop_interno | VARCHAR(4) | sim |  |
| cfop_interestadual | VARCHAR(4) | sim |  |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## titulo_alertas_duplicidade

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| titulo_id | INTEGER | não | → titulos.id |
| semelhante_id | INTEGER | não | → titulos.id |
| motivo | VARCHAR(120) | não |  |
| resolvido | BOOLEAN | não |  |
| resolucao | VARCHAR(200) | sim |  |
| criado_em | DATETIME | não |  |

## titulo_anexos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| titulo_id | INTEGER | não | → titulos.id |
| tipo | VARCHAR(20) | não |  |
| nome | VARCHAR(150) | não |  |
| conteudo_tipo | VARCHAR(80) | sim |  |
| hash_sha256 | VARCHAR(64) | não |  |
| tamanho | INTEGER | não |  |
| conteudo | BLOB | não |  |
| usuario_id | INTEGER | sim |  |
| criado_em | DATETIME | não |  |

## titulo_complementos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| titulo_id | INTEGER | não | único → titulos.id |
| codigo_barras | VARCHAR(44) | sim |  |
| linha_digitavel | VARCHAR(48) | sim |  |
| pix_copia_cola | VARCHAR(500) | sim |  |
| pix_e2e_id | VARCHAR(40) | sim |  |
| instrucao_bancaria | VARCHAR(30) | sim |  |
| autenticacao_bancaria | VARCHAR(60) | sim |  |
| codigo_retorno_bancario | VARCHAR(10) | sim |  |
| remessa_externa | VARCHAR(40) | sim |  |
| classificacao_fiscal | VARCHAR(40) | sim |  |
| natureza_receita | VARCHAR(10) | sim |  |
| classificacao_pagamento | VARCHAR(40) | sim |  |
| funcionario_id | INTEGER | sim |  |
| tomador | VARCHAR(120) | sim |  |
| cei_obra | VARCHAR(14) | sim |  |
| contrato | VARCHAR(40) | sim |  |
| tipo_contabil | VARCHAR(30) | sim |  |
| reembolsavel | BOOLEAN | não |  |
| vendedor_id | INTEGER | sim | → vendedores.id |
| departamento | VARCHAR(60) | sim |  |
| competencia | VARCHAR(7) | sim |  |
| moeda | VARCHAR(3) | não |  |
| indexador | VARCHAR(10) | sim |  |
| data_opcional | DATE | sim |  |
| alfa_opcional | VARCHAR(60) | sim |  |
| tabela_opcional | VARCHAR(30) | sim |  |
| data_baixa_externa | DATE | sim |  |
| lcdpr_classificacao | VARCHAR(3) | sim |  |
| lcdpr_participante | VARCHAR(14) | sim |  |
| lcdpr_tipo_lancamento | VARCHAR(1) | sim |  |
| lcdpr_modalidade | VARCHAR(2) | sim |  |

Únicos compostos: (titulo_id)

## titulo_rateios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| titulo_id | INTEGER | não | → titulos.id |
| centro_custo_id | INTEGER | não | → centros_custo.id |
| percentual | NUMERIC(7, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |

## titulo_relacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| origem_id | INTEGER | não | → titulos.id |
| destino_id | INTEGER | não | → titulos.id |
| tipo | VARCHAR(14) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| criada_em | DATETIME | não |  |
| usuario_id | INTEGER | sim |  |

## titulo_versoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| titulo_id | INTEGER | não | → titulos.id |
| versao | INTEGER | não |  |
| operacao | VARCHAR(20) | não |  |
| motivo | VARCHAR(250) | sim |  |
| dados | TEXT | não |  |
| usuario_id | INTEGER | sim |  |
| criada_em | DATETIME | não |  |

## titulos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| tipo | VARCHAR(7) | não |  |
| tipo_documento_id | INTEGER | sim | → tipos_documento.id |
| prefixo | VARCHAR(5) | não |  |
| numero | VARCHAR(20) | não |  |
| parcela | INTEGER | não |  |
| numero_bancario | VARCHAR(30) | sim |  |
| parceiro_id | INTEGER | não | → parceiros.id |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| conta_prevista_id | INTEGER | sim | → contas_bancarias.id |
| emissao | DATE | não |  |
| vencimento | DATE | não |  |
| data_previsao_baixa | DATE | não |  |
| data_baixa | DATE | sim |  |
| valor | NUMERIC(15, 2) | não |  |
| saldo | NUMERIC(15, 2) | não |  |
| valor_baixado | NUMERIC(15, 2) | não |  |
| juros_baixados | NUMERIC(15, 2) | não |  |
| multa_baixada | NUMERIC(15, 2) | não |  |
| desconto_baixado | NUMERIC(15, 2) | não |  |
| juros_mes | NUMERIC(7, 4) | não |  |
| multa_percentual | NUMERIC(7, 4) | não |  |
| dias_carencia | INTEGER | não |  |
| desconto_antecipacao | NUMERIC(15, 2) | não |  |
| data_limite_desconto | DATE | sim |  |
| adiantamento | BOOLEAN | não |  |
| status | VARCHAR(9) | não |  |
| origem | VARCHAR(20) | não |  |
| origem_id | INTEGER | sim |  |
| acordo_id | INTEGER | sim | → acordos.id |
| historico | VARCHAR(200) | sim |  |
| data_cancelamento | DATE | sim |  |
| motivo_cancelamento | VARCHAR(200) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (tipo, prefixo, numero, parcela, parceiro_id)

## usuario_acessos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| usuario_id | INTEGER | não | → usuarios.id |
| coligada_id | INTEGER | não | → coligadas.id |
| sistema | VARCHAR(12) | não |  |
| perfil_id | INTEGER | sim | → perfis.id |
| supervisor | BOOLEAN | não |  |

Únicos compostos: (usuario_id, coligada_id, sistema)

## usuario_filiais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| usuario_id | INTEGER | não | → usuarios.id |
| filial_id | INTEGER | não | → filiais.id |

Únicos compostos: (usuario_id, filial_id)

## usuarios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| nome | VARCHAR(120) | não |  |
| email | VARCHAR(160) | não | único |
| senha_hash | VARCHAR(200) | não |  |
| ativo | BOOLEAN | não |  |
| admin | BOOLEAN | não |  |
| trocar_senha | BOOLEAN | não |  |
| senha_alterada_em | DATETIME | sim |  |
| tentativas_falhas | INTEGER | não |  |
| bloqueado_ate | DATETIME | sim |  |
| acesso_inicio | DATE | sim |  |
| acesso_fim | DATE | sim |  |
| ultimo_acesso | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## vendedores

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | sim | → coligadas.id |
| nome | VARCHAR(120) | não |  |
| email | VARCHAR(160) | sim |  |
| comissao_percentual | NUMERIC(5, 2) | não |  |
| desconto_maximo | NUMERIC(5, 2) | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## wkf_delegacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| usuario_origem_id | INTEGER | não | → usuarios.id |
| substituto_id | INTEGER | não | → usuarios.id |
| processo_id | INTEGER | sim | → wkf_processos.id |
| inicio | DATE | não |  |
| fim | DATE | não |  |
| limite_valor | NUMERIC(15, 2) | sim |  |
| justificativa | VARCHAR(255) | não |  |
| ativa | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## wkf_documentos_fluxo

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| processo_id | INTEGER | não | → wkf_processos.id |
| coligada_id | INTEGER | não | → coligadas.id |
| documento_tipo | VARCHAR(40) | não |  |
| documento_id | INTEGER | não |  |
| estado | VARCHAR(30) | não |  |
| contexto | TEXT | não |  |
| prazo | DATETIME | sim |  |
| encerrado | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (documento_tipo, documento_id, processo_id)

## wkf_estados

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| processo_id | INTEGER | não | → wkf_processos.id |
| codigo | VARCHAR(30) | não |  |
| nome | VARCHAR(80) | não |  |
| tipo | VARCHAR(14) | não |  |
| responsavel_perfil_id | INTEGER | sim | → perfis.id |
| sla_horas | INTEGER | sim |  |
| x | INTEGER | não |  |
| y | INTEGER | não |  |

Únicos compostos: (processo_id, codigo)

## wkf_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| instancia_id | INTEGER | não | → wkf_instancias.id |
| tarefa_id | INTEGER | sim |  |
| data | DATETIME | não |  |
| estado_anterior | VARCHAR(14) | sim |  |
| acao | VARCHAR(20) | não |  |
| estado_posterior | VARCHAR(14) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| motivo | TEXT | sim |  |

## wkf_excecoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| regra | VARCHAR(60) | não |  |
| documento_tipo | VARCHAR(40) | sim |  |
| documento_id | INTEGER | sim |  |
| justificativa | TEXT | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| validade | DATE | não |  |
| limite_valor | NUMERIC(15, 2) | sim |  |
| evidencia | VARCHAR(255) | sim |  |
| usada_em | DATETIME | sim |  |
| revogada | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## wkf_execucoes_rotina

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| rotina | VARCHAR(40) | não |  |
| inicio | DATETIME | não |  |
| fim | DATETIME | sim |  |
| sucesso | BOOLEAN | não |  |
| origem | VARCHAR(10) | não |  |
| resultado | TEXT | sim |  |

## wkf_formularios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(30) | não |  |
| versao | INTEGER | não |  |
| nome | VARCHAR(120) | não |  |
| descricao | VARCHAR(255) | sim |  |
| campos | TEXT | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo, versao)

## wkf_instancias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| processo_id | INTEGER | não | → wkf_processos.id |
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | sim | → filiais.id |
| documento_tipo | VARCHAR(40) | não |  |
| documento_id | INTEGER | não |  |
| documento_numero | VARCHAR(30) | sim |  |
| descricao | VARCHAR(200) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| estado | VARCHAR(14) | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| sequencia_atual | INTEGER | não |  |
| aberta_em | DATETIME | não |  |
| encerrada_em | DATETIME | sim |  |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## wkf_niveis_alcada

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| processo_id | INTEGER | não | → wkf_processos.id |
| coligada_id | INTEGER | não | → coligadas.id |
| sequencia | INTEGER | não |  |
| descricao | VARCHAR(80) | não |  |
| perfil_id | INTEGER | sim | → perfis.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| valor_minimo | NUMERIC(15, 2) | não |  |
| valor_limite | NUMERIC(15, 2) | sim |  |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| sla_horas | INTEGER | sim |  |
| ativo | BOOLEAN | não |  |

Únicos compostos: (processo_id, coligada_id, sequencia)

## wkf_notificacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| usuario_id | INTEGER | não | → usuarios.id |
| tipo | VARCHAR(30) | não |  |
| titulo | VARCHAR(150) | não |  |
| mensagem | VARCHAR(500) | não |  |
| link | VARCHAR(200) | sim |  |
| criada_em | DATETIME | não |  |
| lida_em | DATETIME | sim |  |
| email_enviado | BOOLEAN | não |  |
| chave | VARCHAR(80) | sim |  |

## wkf_passos_fluxo

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| documento_fluxo_id | INTEGER | não | → wkf_documentos_fluxo.id |
| data | DATETIME | não |  |
| origem | VARCHAR(30) | sim |  |
| destino | VARCHAR(30) | não |  |
| acao | VARCHAR(40) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| motivo | TEXT | sim |  |
| resposta_formulario_id | INTEGER | sim | → wkf_respostas_formulario.id |

## wkf_processos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(30) | não |  |
| versao | INTEGER | não |  |
| descricao | VARCHAR(120) | não |  |
| entidade | VARCHAR(40) | não |  |
| exige_motivo_rejeicao | BOOLEAN | não |  |
| segregacao_solicitante | BOOLEAN | não |  |
| sla_horas_padrao | INTEGER | não |  |
| escalonar_no_vencimento | BOOLEAN | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo, versao)

## wkf_respostas_formulario

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| formulario_id | INTEGER | não | → wkf_formularios.id |
| documento_tipo | VARCHAR(40) | sim |  |
| documento_id | INTEGER | sim |  |
| dados | TEXT | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## wkf_tarefas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| instancia_id | INTEGER | não | → wkf_instancias.id |
| nivel_id | INTEGER | sim | → wkf_niveis_alcada.id |
| sequencia | INTEGER | não |  |
| descricao | VARCHAR(80) | não |  |
| perfil_id | INTEGER | sim | → perfis.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| estado | VARCHAR(10) | não |  |
| prazo | DATETIME | sim |  |
| decidido_em | DATETIME | sim |  |
| decidido_por_id | INTEGER | sim | → usuarios.id |
| por_delegacao_de_id | INTEGER | sim | → usuarios.id |
| comentario | VARCHAR(255) | sim |  |
| escalonada_de_id | INTEGER | sim | → wkf_tarefas.id |

## wkf_transicoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| processo_id | INTEGER | não | → wkf_processos.id |
| origem | VARCHAR(30) | não |  |
| destino | VARCHAR(30) | não |  |
| acao | VARCHAR(40) | não |  |
| condicao | VARCHAR(255) | sim |  |
| perfil_id | INTEGER | sim | → perfis.id |
| exige_motivo | BOOLEAN | não |  |
| formulario_id | INTEGER | sim | → wkf_formularios.id |

