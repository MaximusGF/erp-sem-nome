# Modelo de dados

889 tabelas. Gerado por `backend/tools/gerar_referencia.py` a partir dos modelos SQLAlchemy.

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

## adm_casos_teste

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| suite_id | INTEGER | não | → adm_suites_teste.id |
| codigo | VARCHAR(20) | não |  |
| passos | TEXT | não |  |
| esperado | TEXT | não |  |
| realizado | TEXT | sim |  |
| resultado | VARCHAR(8) | não |  |

## adm_config_logs

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| servico | VARCHAR(60) | não | único |
| nivel_log | VARCHAR(8) | não |  |
| mascaramento_pii | BOOLEAN | não |  |
| destino | VARCHAR(10) | não |  |
| retencao | INTEGER | não |  |
| responsavel | VARCHAR(120) | sim |  |
| ambiente | VARCHAR(12) | não |  |
| aplicado_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (servico)

## adm_configuracao_valores

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| configuracao_id | INTEGER | não | → adm_configuracoes.id |
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | sim | → filiais.id |
| valor | TEXT | não |  |
| vigencia_inicio | DATE | não |  |
| vigencia_fim | DATE | sim |  |
| motivo | VARCHAR(300) | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (configuracao_id, coligada_id, filial_id, vigencia_inicio)

## adm_configuracao_versoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| configuracao_id | INTEGER | não | → adm_configuracoes.id |
| numero | INTEGER | não |  |
| escopo_ref | VARCHAR(20) | não |  |
| valor_anterior | TEXT | sim |  |
| valor_novo | TEXT | sim |  |
| autor_id | INTEGER | sim | → usuarios.id |
| data | DATETIME | não |  |
| motivo | VARCHAR(300) | não |  |

## adm_configuracoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| chave | VARCHAR(80) | não | único |
| descricao | VARCHAR(255) | não |  |
| modulo | VARCHAR(30) | não |  |
| tipo | VARCHAR(10) | não |  |
| opcoes | VARCHAR(500) | sim |  |
| escopo | VARCHAR(8) | não |  |
| valor_atual | TEXT | sim |  |
| valor_padrao | TEXT | sim |  |
| vigencia_inicio | DATE | sim |  |
| alcada_alteracao | VARCHAR(12) | não |  |
| permite_sobrescrever | BOOLEAN | não |  |
| ambiente | VARCHAR(12) | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (chave)

## adm_execucao_tratativas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| execucao_id | INTEGER | não | → wkf_execucoes_rotina.id |
| status | VARCHAR(12) | não |  |
| observacao | TEXT | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| resolvido_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## adm_execucoes_backup

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| plano_id | INTEGER | não | → adm_planos_backup.id |
| inicio | DATETIME | não |  |
| fim | DATETIME | sim |  |
| status | VARCHAR(18) | não |  |
| arquivo | VARCHAR(400) | sim |  |
| tamanho | INTEGER | sim |  |
| sha256 | VARCHAR(64) | sim |  |
| comando | TEXT | sim |  |
| mensagem | TEXT | sim |  |
| origem | VARCHAR(8) | não |  |

## adm_extensoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(40) | não | único |
| nome | VARCHAR(120) | não |  |
| tipo | VARCHAR(12) | não |  |
| versao | VARCHAR(20) | não |  |
| versao_minima_erp | VARCHAR(20) | não |  |
| fornecedor | VARCHAR(120) | não |  |
| hash_pacote | VARCHAR(64) | sim |  |
| licenca_tipo | VARCHAR(12) | não |  |
| licenca_chave_hash | VARCHAR(64) | sim |  |
| licenca_validade | DATE | sim |  |
| usuarios_max | INTEGER | sim |  |
| status | VARCHAR(10) | não |  |
| ativada_em | DATETIME | sim |  |
| observacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## adm_feature_alvos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| flag_id | INTEGER | não | → adm_feature_flags.id |
| grupo | VARCHAR(20) | não |  |
| coligada_id | INTEGER | sim | → coligadas.id |
| habilitado | BOOLEAN | não |  |

## adm_feature_flags

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| chave_feature | VARCHAR(60) | não | único |
| descricao | VARCHAR(255) | não |  |
| modulos_afetados | VARCHAR(200) | não |  |
| valor_habilitada | BOOLEAN | não |  |
| percentual_rollout | INTEGER | não |  |
| data_vigencia_inicio | DATE | sim |  |
| data_vigencia_fim | DATE | sim |  |
| ambiente | VARCHAR(12) | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| status | VARCHAR(10) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (chave_feature)

## adm_filas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| nome_fila | VARCHAR(40) | não | único |
| origem | VARCHAR(20) | não |  |
| prioridade | INTEGER | não |  |
| consumidor | VARCHAR(40) | sim |  |
| dlq_configurada | BOOLEAN | não |  |
| max_tentativas | INTEGER | não |  |
| retencao | INTEGER | não |  |
| alerta_limite | INTEGER | não |  |
| ambiente | VARCHAR(12) | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (nome_fila)

## adm_incidentes_ti

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| numero | VARCHAR(20) | não | único |
| titulo | VARCHAR(150) | não |  |
| descricao | TEXT | não |  |
| item_configuracao_id | INTEGER | sim | → adm_itens_configuracao.id |
| impacto | INTEGER | não |  |
| urgencia | INTEGER | não |  |
| prioridade | VARCHAR(2) | não |  |
| prazo | DATETIME | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| problema_id | INTEGER | sim | → adm_problemas.id |
| status | VARCHAR(14) | não |  |
| solucao | TEXT | sim |  |
| resolvido_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (numero)

## adm_integracao_roteamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| parametro_id | INTEGER | não | → adm_parametros_integracao.id |
| evento | VARCHAR(60) | não |  |
| destino | VARCHAR(200) | não |  |
| versao | VARCHAR(10) | não |  |

## adm_itens_configuracao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(30) | não | único |
| nome | VARCHAR(120) | não |  |
| tipo | VARCHAR(12) | não |  |
| ambiente | VARCHAR(12) | não |  |
| versao | VARCHAR(40) | sim |  |
| criticidade | VARCHAR(8) | não |  |
| responsavel | VARCHAR(120) | sim |  |
| dependencias | VARCHAR(300) | sim |  |
| status | VARCHAR(10) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## adm_limites_alerta

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| servico | VARCHAR(40) | não |  |
| metrica | VARCHAR(30) | não |  |
| limite | NUMERIC(15, 4) | não |  |
| severidade | VARCHAR(8) | não |  |
| ativo | BOOLEAN | não |  |
| responsavel_tecnico | VARCHAR(120) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (servico, metrica)

## adm_log_indices

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| config_id | INTEGER | não | → adm_config_logs.id |
| campo | VARCHAR(40) | não |  |
| frequencia | VARCHAR(10) | não |  |
| status | VARCHAR(10) | não |  |

## adm_manutencao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ativo | BOOLEAN | não |  |
| mensagem | VARCHAR(300) | não |  |
| motivo | VARCHAR(300) | sim |  |
| inicio | DATETIME | sim |  |
| fim_previsto | DATETIME | sim |  |
| alterado_por | INTEGER | sim | → usuarios.id |
| alterado_em | DATETIME | sim |  |

## adm_metricas_banco

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| data | DATETIME | não |  |
| metrica | VARCHAR(40) | não |  |
| valor | NUMERIC(18, 4) | não |  |
| unidade | VARCHAR(10) | não |  |

## adm_mudancas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| numero | VARCHAR(20) | não | único |
| titulo | VARCHAR(150) | não |  |
| tipo | VARCHAR(12) | não |  |
| risco | VARCHAR(8) | não |  |
| problema_id | INTEGER | sim | → adm_problemas.id |
| item_configuracao_id | INTEGER | sim | → adm_itens_configuracao.id |
| release_id | INTEGER | sim | → adm_releases.id |
| plano_implantacao | TEXT | não |  |
| plano_rollback | TEXT | sim |  |
| janela_inicio | DATETIME | sim |  |
| janela_fim | DATETIME | sim |  |
| solicitante_id | INTEGER | sim | → usuarios.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| parecer | VARCHAR(500) | sim |  |
| status | VARCHAR(12) | não |  |
| implantada_em | DATETIME | sim |  |
| resultado | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (numero)

## adm_parametros_integracao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| sistema | VARCHAR(60) | não |  |
| sistema_externo_id | INTEGER | sim | → int_sistemas.id |
| endpoint | VARCHAR(300) | não |  |
| timeout | INTEGER | não |  |
| retry_max | INTEGER | não |  |
| retry_backoff_segundos | INTEGER | não |  |
| limite_rate | INTEGER | não |  |
| cofre_credencial | VARCHAR(200) | sim |  |
| ambiente | VARCHAR(12) | não |  |
| monitor_alerta | VARCHAR(200) | sim |  |
| status | VARCHAR(10) | não |  |
| ultimo_teste | DATETIME | sim |  |
| ultimo_teste_resultado | VARCHAR(300) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (sistema, ambiente)

## adm_planos_backup

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| nome | VARCHAR(80) | não | único |
| ambiente | VARCHAR(12) | não |  |
| fonte_dados | VARCHAR(200) | não |  |
| frequencia | VARCHAR(8) | não |  |
| criptografia | BOOLEAN | não |  |
| local_backup | VARCHAR(300) | não |  |
| retencao | INTEGER | não |  |
| rpo_horas | INTEGER | não |  |
| rto_horas | INTEGER | não |  |
| responsavel_tecnico | VARCHAR(120) | sim |  |
| teste_restore_ultimo | DATETIME | sim |  |
| hora_inicio | INTEGER | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (nome)

## adm_problemas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| numero | VARCHAR(20) | não | único |
| titulo | VARCHAR(150) | não |  |
| causa_raiz | TEXT | sim |  |
| solucao_contorno | TEXT | sim |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| status | VARCHAR(14) | não |  |
| resolvido_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (numero)

## adm_release_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| release_id | INTEGER | não | → adm_releases.id |
| item | VARCHAR(200) | não |  |
| ticket | VARCHAR(40) | sim |  |
| tipo | VARCHAR(10) | não |  |
| status | VARCHAR(10) | não |  |

## adm_releases

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| release | VARCHAR(20) | não |  |
| commit_hash | VARCHAR(40) | não |  |
| ambiente_destino | VARCHAR(12) | não |  |
| data_implantacao | DATETIME | sim |  |
| checklist_migracao | TEXT | sim |  |
| plano_rollback | TEXT | sim |  |
| solicitante_id | INTEGER | sim | → usuarios.id |
| responsavel_aprovacao_id | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| implantado_em | DATETIME | sim |  |
| status | VARCHAR(10) | não |  |
| observacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (release, ambiente_destino)

## adm_repositorios_storage

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| repositorio | VARCHAR(60) | não | único |
| tipo | VARCHAR(10) | não |  |
| origem | VARCHAR(30) | não |  |
| criptografia | VARCHAR(30) | não |  |
| retencao_politica | VARCHAR(200) | sim |  |
| limite_gb | NUMERIC(12, 3) | não |  |
| responsavel_tecnico | VARCHAR(120) | sim |  |
| ambiente | VARCHAR(12) | não |  |
| ultima_verificacao | DATETIME | sim |  |
| ultima_verificacao_resultado | VARCHAR(300) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (repositorio)

## adm_restauracoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| plano_id | INTEGER | não | → adm_planos_backup.id |
| execucao_id | INTEGER | não | → adm_execucoes_backup.id |
| data | DATETIME | não |  |
| ambiente_isolado | BOOLEAN | não |  |
| resultado | VARCHAR(10) | não |  |
| detalhe | TEXT | sim |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| duracao_segundos | INTEGER | sim |  |

## adm_suites_teste

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| suite_testes | VARCHAR(120) | não |  |
| ambiente | VARCHAR(12) | não |  |
| ambiente_isolado | BOOLEAN | não |  |
| conjunto_dados_sinteticos | TEXT | sim |  |
| mascara_sensiveis | BOOLEAN | não |  |
| criterios_aceite | TEXT | não |  |
| versao_aplicacao | VARCHAR(20) | sim |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| status | VARCHAR(12) | não |  |
| resultados | TEXT | sim |  |
| concluida_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## adm_tarefas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| nome_job | VARCHAR(40) | não | único |
| cron | VARCHAR(60) | não |  |
| timezone | VARCHAR(40) | não |  |
| servico_executor | VARCHAR(40) | não |  |
| parametros | TEXT | sim |  |
| tempo_maximo | INTEGER | não |  |
| retry_policy | VARCHAR(12) | não |  |
| habilitado | BOOLEAN | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (nome_job)

## adm_verificacoes_saude

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| data_execucao | DATETIME | não |  |
| status_operacional | VARCHAR(10) | não |  |
| alertas | INTEGER | não |  |
| detalhe | TEXT | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |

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
| quorum | INTEGER | não |  |
| substituto_id | INTEGER | sim | → usuarios.id |
| substituto_ate | DATE | sim |  |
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

Únicos compostos: (convenio_id); (conta_bancaria_id); (convenio_cobranca_id)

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
| hash_aprovado | VARCHAR(64) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ban_of_agregadores

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | único → coligadas.id |
| provedor | VARCHAR(10) | não |  |
| ambiente | VARCHAR(12) | não |  |
| base_url | VARCHAR(300) | não |  |
| connect_script_url | VARCHAR(300) | sim |  |
| connect_url | VARCHAR(300) | sim |  |
| client_id | VARCHAR(200) | não |  |
| segredos | BLOB | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id)

## ban_of_conexoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| agregador_id | INTEGER | não | → ban_of_agregadores.id |
| item_id | VARCHAR(60) | não |  |
| conector_id | VARCHAR(30) | sim |  |
| banco | VARCHAR(120) | não |  |
| status | VARCHAR(24) | não |  |
| status_externo | VARCHAR(40) | sim |  |
| consentimento_ate | DATETIME | sim |  |
| ultima_sincronizacao | DATETIME | sim |  |
| mensagem | VARCHAR(500) | sim |  |
| ativo | BOOLEAN | não |  |
| conectado_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (agregador_id, item_id)

## ban_of_contas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| conexao_id | INTEGER | não | → ban_of_conexoes.id |
| conta_externa | VARCHAR(60) | não |  |
| nome | VARCHAR(120) | não |  |
| numero | VARCHAR(40) | sim |  |
| tipo | VARCHAR(30) | sim |  |
| saldo | NUMERIC(15, 2) | sim |  |
| conta_bancaria_id | INTEGER | sim | único → contas_bancarias.id |
| sincronizado_ate | DATE | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (conta_bancaria_id); (conexao_id, conta_externa)

## ban_of_pagamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| conta_id | INTEGER | não | → ban_of_contas.id |
| titulo_id | INTEGER | não | → titulos.id |
| valor | NUMERIC(15, 2) | não |  |
| chave_pix | VARCHAR(80) | não |  |
| id_externo | VARCHAR(60) | sim | único |
| url_autorizacao | VARCHAR(500) | sim |  |
| status | VARCHAR(12) | não |  |
| status_externo | VARCHAR(40) | sim |  |
| confirmado_em | DATETIME | sim |  |
| baixa_id | INTEGER | sim | → baixas.id |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (id_externo)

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

## bi_agendamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| relatorio_id | INTEGER | não | → bi_relatorios.id |
| nome | VARCHAR(120) | não |  |
| destinatarios | VARCHAR(500) | não |  |
| formato | VARCHAR(4) | não |  |
| periodicidade | VARCHAR(8) | não |  |
| cron | VARCHAR(80) | não |  |
| fuso | VARCHAR(40) | não |  |
| validade_link_dias | INTEGER | não |  |
| ativo | BOOLEAN | não |  |
| proxima_execucao | DATETIME | sim |  |
| ultima_execucao | DATETIME | sim |  |
| criado_por | INTEGER | não | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## bi_alerta_notificacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| alerta_id | INTEGER | não | → bi_alertas.id |
| data | DATETIME | não |  |
| indicador | VARCHAR(40) | não |  |
| valor_observado | NUMERIC(15, 2) | não |  |
| valor_limite | NUMERIC(15, 2) | não |  |
| status | VARCHAR(11) | não |  |
| escalonado | BOOLEAN | não |  |
| destinatarios | INTEGER | não |  |
| reconhecido_por | INTEGER | sim | → usuarios.id |
| reconhecido_em | DATETIME | sim |  |

## bi_alertas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| evento | VARCHAR(120) | não |  |
| indicador | VARCHAR(40) | não |  |
| operador | VARCHAR(2) | não |  |
| valor_limite | NUMERIC(15, 2) | não |  |
| janela_avaliacao | VARCHAR(14) | não |  |
| destinatarios | VARCHAR(500) | não |  |
| canal | VARCHAR(7) | não |  |
| escalonar_para_id | INTEGER | sim | → usuarios.id |
| escalonar_apos_horas | INTEGER | não |  |
| ativo | BOOLEAN | não |  |
| disparos | INTEGER | não |  |
| ultimo_valor | NUMERIC(15, 2) | sim |  |
| ultima_avaliacao | DATETIME | sim |  |
| criado_por | INTEGER | não | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## bi_anomalias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| regra_id | INTEGER | não | → bi_regras_anomalia.id |
| filial_id | INTEGER | não | → filiais.id |
| documento_tipo | VARCHAR(10) | não |  |
| documento_id | INTEGER | não |  |
| documento | VARCHAR(120) | não |  |
| parceiro | VARCHAR(150) | sim |  |
| data_documento | DATE | não |  |
| valor | NUMERIC(15, 2) | não |  |
| score | NUMERIC(9, 2) | não |  |
| motivo | VARCHAR(14) | não |  |
| explicacao | VARCHAR(300) | não |  |
| estado | VARCHAR(10) | não |  |
| decisao | VARCHAR(12) | sim |  |
| justificativa | VARCHAR(500) | sim |  |
| detectado_em | DATETIME | não |  |
| revisado_por | INTEGER | sim | → usuarios.id |
| revisado_em | DATETIME | sim |  |

Únicos compostos: (regra_id, documento_tipo, documento_id)

## bi_auditorias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| entidade | VARCHAR(12) | não |  |
| regra | VARCHAR(30) | não |  |
| data_de | DATE | sim |  |
| data_ate | DATE | sim |  |
| severidade | VARCHAR(8) | não |  |
| origem_dataset | DATETIME | não |  |
| registros_analisados | INTEGER | não |  |
| registros_invalidos | INTEGER | não |  |
| divergencia_monetaria | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(12) | não |  |
| executado_por | INTEGER | não | → usuarios.id |

## bi_dashboard_cards

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| dashboard_id | INTEGER | não | → bi_dashboards.id |
| titulo | VARCHAR(80) | não |  |
| tipo_grafico | VARCHAR(8) | não |  |
| metrica | VARCHAR(40) | não |  |
| filtros | TEXT | não |  |
| posicao | INTEGER | não |  |
| largura | INTEGER | não |  |

## bi_dashboards

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| nome | VARCHAR(120) | não |  |
| proprietario_id | INTEGER | não | → usuarios.id |
| fonte_dados | VARCHAR(12) | não |  |
| layout | INTEGER | não |  |
| periodicidade_atualizacao | VARCHAR(8) | não |  |
| periodo | VARCHAR(14) | não |  |
| compartilhamento | VARCHAR(8) | não |  |
| perfis | VARCHAR(300) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## bi_execucoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| agendamento_id | INTEGER | sim | → bi_agendamentos.id |
| relatorio_id | INTEGER | não | → bi_relatorios.id |
| data | DATETIME | não |  |
| origem | VARCHAR(6) | não |  |
| status | VARCHAR(7) | não |  |
| linhas | INTEGER | não |  |
| formato | VARCHAR(4) | não |  |
| nome_arquivo | VARCHAR(120) | sim |  |
| conteudo | BLOB | sim |  |
| tipo_conteudo | VARCHAR(100) | sim |  |
| token | VARCHAR(64) | sim |  |
| expira_em | DATETIME | sim |  |
| mensagem | VARCHAR(500) | sim |  |
| notificados | INTEGER | não |  |
| executado_por | INTEGER | sim | → usuarios.id |

## bi_inconsistencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| auditoria_id | INTEGER | não | → bi_auditorias.id |
| documento_tipo | VARCHAR(12) | não |  |
| documento_id | INTEGER | sim |  |
| documento | VARCHAR(150) | não |  |
| campo | VARCHAR(60) | não |  |
| encontrado | VARCHAR(150) | não |  |
| esperado | VARCHAR(150) | não |  |
| diferenca | NUMERIC(15, 2) | não |  |
| link | VARCHAR(120) | sim |  |
| tratada | BOOLEAN | não |  |
| observacao | VARCHAR(300) | sim |  |
| tratada_por | INTEGER | sim | → usuarios.id |

## bi_indicador_catalogo

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| indicador_id | INTEGER | não | único → bi_indicadores.id |
| pergunta | TEXT | não |  |
| grao | VARCHAR(10) | não |  |
| dimensoes_autorizadas | JSON | não |  |
| origem | VARCHAR(200) | não |  |
| frescor_horas | INTEGER | não |  |
| perfis_permitidos | JSON | não |  |
| versao_formula | INTEGER | não |  |
| historico_formulas | JSON | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (indicador_id)

## bi_indicadores

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(30) | não |  |
| nome | VARCHAR(120) | não |  |
| modulo | VARCHAR(20) | não |  |
| formula | VARCHAR(500) | não |  |
| unidade | VARCHAR(10) | não |  |
| meta | NUMERIC(15, 2) | sim |  |
| sentido | VARCHAR(5) | não |  |
| tolerancia_percentual | NUMERIC(7, 2) | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| exibir_painel | BOOLEAN | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## bi_previsao_pontos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| previsao_id | INTEGER | não | → bi_previsoes.id |
| competencia | VARCHAR(7) | não |  |
| tipo | VARCHAR(9) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| ajustado | NUMERIC(15, 2) | sim |  |
| inferior | NUMERIC(15, 2) | sim |  |
| superior | NUMERIC(15, 2) | sim |  |

## bi_previsoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| nome | VARCHAR(120) | não |  |
| variavel_alvo | VARCHAR(40) | não |  |
| metodo | VARCHAR(17) | não |  |
| janela_treinamento | INTEGER | não |  |
| horizonte | INTEGER | não |  |
| confianca | INTEGER | não |  |
| premissas | TEXT | sim |  |
| filiais | VARCHAR(300) | não |  |
| dataset_versao | DATETIME | sim |  |
| periodos_usados | INTEGER | não |  |
| mape | NUMERIC(9, 2) | sim |  |
| validacao | VARCHAR(200) | sim |  |
| parametros_modelo | TEXT | não |  |
| criado_por | INTEGER | não | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## bi_regras_anomalia

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| nome | VARCHAR(120) | não |  |
| processo | VARCHAR(12) | não |  |
| metodo | VARCHAR(11) | não |  |
| limite_sensibilidade | NUMERIC(7, 2) | não |  |
| janela_dias | INTEGER | não |  |
| responsavel_id | INTEGER | não | → usuarios.id |
| ativa | BOOLEAN | não |  |
| ultima_execucao | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## bi_relatorios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| nome | VARCHAR(120) | não |  |
| tipo | VARCHAR(12) | não |  |
| dataset | VARCHAR(40) | sim |  |
| campos | TEXT | não |  |
| metricas | TEXT | não |  |
| filtros | TEXT | não |  |
| ordenacao | VARCHAR(60) | sim |  |
| limite_linhas | INTEGER | não |  |
| periodo | VARCHAR(14) | não |  |
| data_de | DATE | sim |  |
| data_ate | DATE | sim |  |
| parametros | TEXT | não |  |
| exportacao_autorizada | BOOLEAN | não |  |
| compartilhado | BOOLEAN | não |  |
| proprietario_id | INTEGER | não | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cad_aliases_parceiro

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| principal_id | INTEGER | não | → parceiros.id |
| alias_id | INTEGER | não | → parceiros.id |
| nome | VARCHAR(150) | não |  |
| documento | VARCHAR(14) | não |  |
| proposta_id | INTEGER | sim |  |
| criado_em | DATETIME | não |  |

## cad_avaliacoes_qualidade

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| regra_id | INTEGER | não | → cad_regras_qualidade.id |
| executada_em | DATETIME | não |  |
| total | INTEGER | não |  |
| falhas | INTEGER | não |  |
| amostra | JSON | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |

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

## cad_casos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| entidade | VARCHAR(8) | não |  |
| origem | VARCHAR(12) | não |  |
| dados | JSON | não |  |
| estado | VARCHAR(14) | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| verificacao | JSON | sim |  |
| decisao_conciliacao | TEXT | sim |  |
| registro_id | INTEGER | sim |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| homologado_por_id | INTEGER | sim | → usuarios.id |
| publicado_por_id | INTEGER | sim | → usuarios.id |
| motivo | TEXT | sim |  |
| historico | JSON | não |  |
| criado_em | DATETIME | não |  |
| versao | INTEGER | não |  |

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

## cad_conflitos_dados

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| entidade | VARCHAR(8) | não |  |
| registro_id | INTEGER | não |  |
| campo | VARCHAR(40) | não |  |
| valor_atual | TEXT | sim |  |
| valor_recebido | TEXT | sim |  |
| origem | VARCHAR(60) | não |  |
| estado | VARCHAR(10) | não |  |
| decidido_por_id | INTEGER | sim | → usuarios.id |
| decidido_em | DATETIME | sim |  |
| justificativa | TEXT | sim |  |
| criado_em | DATETIME | não |  |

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

## cad_falsos_positivos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| a_id | INTEGER | não | → parceiros.id |
| b_id | INTEGER | não | → parceiros.id |
| motivo | TEXT | não |  |
| usuario_id | INTEGER | não | → usuarios.id |
| criado_em | DATETIME | não |  |

Únicos compostos: (a_id, b_id)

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

## cad_homologacoes_registro

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| entidade | VARCHAR(8) | não |  |
| registro_id | INTEGER | não |  |
| homologado_por_id | INTEGER | sim | → usuarios.id |
| homologado_em | DATETIME | não |  |
| origem | VARCHAR(20) | não |  |

Únicos compostos: (entidade, registro_id)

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

## cad_produto_complemento

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| produto_id | INTEGER | não | único → produtos.id |
| categoria_atendimento | VARCHAR(11) | não |  |
| unidade_venda | VARCHAR(6) | sim |  |
| dimensoes | JSON | não |  |
| volume_m3 | NUMERIC(12, 6) | sim |  |
| acabamento | VARCHAR(60) | sim |  |
| configuravel | BOOLEAN | não |  |
| rastreia_lote_tonalidade | BOOLEAN | não |  |
| anexos | JSON | não |  |
| atualizado_em | DATETIME | não |  |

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

## cad_propostas_saneamento

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| tipo | VARCHAR(20) | não |  |
| parceiro_id | INTEGER | não | → parceiros.id |
| principal_id | INTEGER | sim | → parceiros.id |
| sistema_id | INTEGER | sim | → int_sistemas.id |
| id_externo | VARCHAR(80) | sim |  |
| documento_externo | VARCHAR(14) | sim |  |
| alteracoes | JSON | não |  |
| justificativa | TEXT | não |  |
| status | VARCHAR(9) | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| decidido_por_id | INTEGER | sim | → usuarios.id |
| decidido_em | DATETIME | sim |  |
| parecer | TEXT | sim |  |
| criada_em | DATETIME | não |  |

## cad_regras_qualidade

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| codigo | VARCHAR(30) | não |  |
| versao | INTEGER | não |  |
| entidade | VARCHAR(8) | não |  |
| campo | VARCHAR(40) | não |  |
| tipo | VARCHAR(12) | não |  |
| parametro | VARCHAR(200) | sim |  |
| descricao | VARCHAR(200) | não |  |
| severidade | VARCHAR(7) | não |  |
| estado | VARCHAR(11) | não |  |
| criada_por_id | INTEGER | não | → usuarios.id |
| publicada_por_id | INTEGER | sim | → usuarios.id |
| publicada_em | DATETIME | sim |  |
| criada_em | DATETIME | não |  |

Únicos compostos: (codigo, versao)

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
| nivel_hierarquico | VARCHAR(15) | sim |  |
| salario_referencia | NUMERIC(15, 2) | sim |  |
| unidade_negocio | VARCHAR(80) | sim |  |
| competencias_exigidas | TEXT | sim |  |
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

## chat_conversas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| titulo | VARCHAR(120) | não |  |
| dossie_id | INTEGER | sim | → cml_dossies.id |
| eng_contrato_id | INTEGER | sim | → eng_contratos.id |
| criada_por_id | INTEGER | não | → usuarios.id |
| criada_em | DATETIME | não |  |
| ultima_mensagem_em | DATETIME | não |  |

## chat_mensagens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| conversa_id | INTEGER | não | → chat_conversas.id |
| autor_id | INTEGER | não | → usuarios.id |
| tipo | VARCHAR(10) | não |  |
| texto | TEXT | não |  |
| mencoes | VARCHAR(500) | sim |  |
| criada_em | DATETIME | não |  |

## chat_participantes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| conversa_id | INTEGER | não | → chat_conversas.id |
| usuario_id | INTEGER | não | → usuarios.id |
| entrou_em | DATETIME | não |  |
| adicionado_por_id | INTEGER | sim | → usuarios.id |
| saiu_em | DATETIME | sim |  |
| motivo_saida | VARCHAR(255) | sim |  |
| lido_ate_id | INTEGER | sim |  |

Únicos compostos: (conversa_id, usuario_id)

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

## cmp_aprovacao_votos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| requisicao_id | INTEGER | não | → requisicoes.id |
| ordem | INTEGER | não |  |
| usuario_id | INTEGER | não | → usuarios.id |
| substituindo_id | INTEGER | sim | → usuarios.id |
| decisao | VARCHAR(10) | não |  |
| parecer | VARCHAR(255) | sim |  |
| data_hora | DATETIME | não |  |

## cmp_avaliacao_metricas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| avaliacao_id | INTEGER | não | → cmp_avaliacoes.id |
| metrica | VARCHAR(20) | não |  |
| peso | INTEGER | não |  |
| nota | NUMERIC(5, 2) | sim |  |
| evidencia | VARCHAR(255) | sim |  |

## cmp_avaliacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| fornecedor_id | INTEGER | não | → parceiros.id |
| inicio | DATE | não |  |
| fim | DATE | não |  |
| entrega_no_prazo | NUMERIC(5, 2) | sim |  |
| qualidade | NUMERIC(5, 2) | sim |  |
| reincidencias | INTEGER | não |  |
| preco_competitivo | NUMERIC(5, 2) | sim |  |
| nota_final | NUMERIC(5, 2) | não |  |
| plano_de_acao | TEXT | sim |  |
| situacao_homologacao | VARCHAR(12) | não |  |
| status | VARCHAR(10) | não |  |
| avaliador_id | INTEGER | sim | → usuarios.id |
| avaliacao_cadastro_id | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cmp_avaliacoes_tecnicas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| rfq_id | INTEGER | não | → cmp_rfqs.id |
| cotacao_id | INTEGER | não | → cotacoes.id |
| resultado | VARCHAR(13) | não |  |
| parecer | TEXT | não |  |
| avaliador_id | INTEGER | não | → usuarios.id |
| avaliado_em | DATETIME | não |  |

Únicos compostos: (cotacao_id)

## cmp_categorias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(80) | não |  |
| comprador_id | INTEGER | sim | → usuarios.id |
| estrategia | TEXT | sim |  |
| minimo_fornecedores | INTEGER | não |  |
| exige_homologacao | BOOLEAN | não |  |
| documentos_exigidos | VARCHAR(300) | sim |  |
| tolerancia_preco | NUMERIC(5, 2) | não |  |
| tolerancia_recebimento | NUMERIC(5, 2) | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## cmp_ciclos_fornecedor

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| fornecedor_id | INTEGER | não | → parceiros.id |
| estado | VARCHAR(20) | não |  |
| responsavel_id | INTEGER | não | → usuarios.id |
| risco | VARCHAR(6) | não |  |
| categorias | JSON | não |  |
| convite_hash | VARCHAR(64) | sim |  |
| convite_expira | DATETIME | sim |  |
| motivo | TEXT | sim |  |
| historico | JSON | não |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, fornecedor_id)

## cmp_compartilhada_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| compartilhada_id | INTEGER | não | → cmp_compartilhadas.id |
| filial_id | INTEGER | não | → filiais.id |
| requisicao_origem_id | INTEGER | não | → requisicoes.id |
| produto_id | INTEGER | sim | → produtos.id |
| descricao | VARCHAR(200) | não |  |
| unidade | VARCHAR(6) | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| local_id | INTEGER | sim | → locais_estoque.id |
| data_entrega | DATE | sim |  |

## cmp_compartilhada_rateios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| compartilhada_id | INTEGER | não | → cmp_compartilhadas.id |
| nota_id | INTEGER | não | → cmp_notas.id |
| filial_id | INTEGER | não | → filiais.id |
| percentual | NUMERIC(9, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| titulos | VARCHAR(200) | sim |  |

## cmp_compartilhadas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_compradora_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| titulo | VARCHAR(150) | não |  |
| requisicao_id | INTEGER | não | único → requisicoes.id |
| status | VARCHAR(10) | não |  |
| motivo_cancelamento | VARCHAR(255) | sim |  |
| criado_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (requisicao_id)

## cmp_contrato_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → cmp_contratos.id |
| produto_id | INTEGER | sim | → produtos.id |
| descricao | VARCHAR(200) | não |  |
| unidade | VARCHAR(6) | não |  |
| quantidade_contratada | NUMERIC(15, 4) | não |  |
| preco_negociado | NUMERIC(15, 4) | não |  |
| aliquota_ipi | NUMERIC(7, 4) | não |  |
| quantidade_consumida | NUMERIC(15, 4) | não |  |

## cmp_contrato_liberacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → cmp_contratos.id |
| numero | INTEGER | não |  |
| requisicao_id | INTEGER | não | → requisicoes.id |
| ordem_id | INTEGER | sim | → ordens_compra.id |
| data | DATE | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |

## cmp_contrato_reajustes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → cmp_contratos.id |
| data | DATE | não |  |
| percentual | NUMERIC(7, 4) | não |  |
| motivo | VARCHAR(255) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |

## cmp_contratos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| numero | INTEGER | não |  |
| fornecedor_id | INTEGER | não | → parceiros.id |
| categoria_id | INTEGER | sim | → cmp_categorias.id |
| objeto | VARCHAR(200) | não |  |
| vigencia_inicio | DATE | não |  |
| vigencia_fim | DATE | não |  |
| indice_reajuste | VARCHAR(20) | sim |  |
| data_reajuste | DATE | sim |  |
| tolerancia_consumo | NUMERIC(5, 2) | não |  |
| condicao_pagamento_id | INTEGER | sim | → condicoes_pagamento.id |
| prazo_entrega_dias | INTEGER | não |  |
| rfq_id | INTEGER | sim | → cmp_rfqs.id |
| status | VARCHAR(10) | não |  |
| ativado_por | INTEGER | sim | → usuarios.id |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cmp_custos_adicionais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ordem_id | INTEGER | não | → ordens_compra.id |
| tipo | VARCHAR(20) | não |  |
| descricao | VARCHAR(120) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| criterio | VARCHAR(10) | não |  |
| fornecedor_id | INTEGER | sim | → parceiros.id |
| vencimento | DATE | sim |  |
| gerou_titulo | BOOLEAN | não |  |

## cmp_devolucao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| devolucao_id | INTEGER | não | → cmp_devolucoes.id |
| recebimento_item_id | INTEGER | não | → cmp_recebimento_itens.id |
| produto_id | INTEGER | sim | → produtos.id |
| lote | VARCHAR(40) | sim |  |
| quantidade | NUMERIC(15, 4) | não |  |
| valor_unitario | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| motivo | VARCHAR(255) | sim |  |

## cmp_devolucoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| fornecedor_id | INTEGER | não | → parceiros.id |
| ordem_id | INTEGER | não | → ordens_compra.id |
| recebimento_id | INTEGER | não | → cmp_recebimentos.id |
| local_id | INTEGER | sim | → locais_estoque.id |
| motivo | VARCHAR(255) | não |  |
| tratamento | VARCHAR(10) | não |  |
| status | VARCHAR(12) | não |  |
| solicitante_id | INTEGER | sim | → usuarios.id |
| inspecao_resultado | VARCHAR(500) | sim |  |
| inspecionado_por | INTEGER | sim | → usuarios.id |
| inspecionado_em | DATETIME | sim |  |
| autorizacao_fornecedor | VARCHAR(40) | sim |  |
| documento_fiscal_retorno | VARCHAR(44) | sim |  |
| data_expedicao | DATE | sim |  |
| credito_esperado | NUMERIC(15, 2) | não |  |
| motivo_cancelamento | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cmp_divergencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| ordem_id | INTEGER | não | → ordens_compra.id |
| recebimento_id | INTEGER | sim | → cmp_recebimentos.id |
| nota_id | INTEGER | sim | → cmp_notas.id |
| oc_item_id | INTEGER | sim | → cmp_oc_itens.id |
| tipo | VARCHAR(14) | não |  |
| campo | VARCHAR(40) | não |  |
| valor_oc | NUMERIC(15, 4) | não |  |
| valor_nf | NUMERIC(15, 4) | não |  |
| diferenca | NUMERIC(15, 4) | não |  |
| tratamento_proposto | VARCHAR(255) | sim |  |
| decisao | VARCHAR(18) | não |  |
| status | VARCHAR(10) | não |  |
| observacao | VARCHAR(500) | sim |  |
| resolvida_por | INTEGER | sim | → usuarios.id |
| resolvida_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cmp_emergenciais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| requisicao_id | INTEGER | não | → requisicoes.id |
| justificativa | TEXT | não |  |
| urgencia_maxima | BOOLEAN | não |  |
| risco_interrupcao | VARCHAR(255) | não |  |
| fornecedor_id | INTEGER | não | → parceiros.id |
| fornecedor_excepcional | BOOLEAN | não |  |
| cotacao_dispensada | BOOLEAN | não |  |
| motivo_dispensa | VARCHAR(255) | sim |  |
| prazo_resposta_horas | INTEGER | não |  |
| condicao_pagamento_id | INTEGER | sim | → condicoes_pagamento.id |
| status | VARCHAR(12) | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| parecer | VARCHAR(500) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cmp_emergencial_evidencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| emergencial_id | INTEGER | não | → cmp_emergenciais.id |
| documento | VARCHAR(150) | não |  |
| motivo | VARCHAR(255) | não |  |
| responsavel | VARCHAR(120) | não |  |

## cmp_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| filial_id | INTEGER | sim | → filiais.id |
| documento_tipo | VARCHAR(14) | não |  |
| documento_id | INTEGER | não |  |
| requisicao_id | INTEGER | sim |  |
| acao | VARCHAR(40) | não |  |
| descricao | VARCHAR(500) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| data_hora | DATETIME | não |  |

## cmp_excecoes_fornecedor

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ciclo_id | INTEGER | não | → cmp_ciclos_fornecedor.id |
| motivo | TEXT | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| aprovado_por_id | INTEGER | sim | → usuarios.id |
| validade | DATE | não |  |
| usos_maximos | INTEGER | não |  |
| usos | INTEGER | não |  |
| status | VARCHAR(10) | não |  |
| criada_em | DATETIME | não |  |

## cmp_fornecedor_documentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ciclo_id | INTEGER | não | → cmp_ciclos_fornecedor.id |
| tipo | VARCHAR(40) | não |  |
| emissao | DATE | não |  |
| validade | DATE | sim |  |
| nome | VARCHAR(200) | não |  |
| tamanho | INTEGER | não |  |
| sha256 | VARCHAR(64) | não |  |
| conteudo | BLOB | não |  |
| origem | VARCHAR(8) | não |  |
| enviado_em | DATETIME | não |  |
| status | VARCHAR(9) | não |  |
| revisado_por_id | INTEGER | sim | → usuarios.id |
| motivo | VARCHAR(300) | sim |  |

## cmp_homologacao_documentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| homologacao_id | INTEGER | não | → cmp_homologacoes.id |
| tipo | VARCHAR(40) | não |  |
| validade | DATE | sim |  |
| arquivo_nome | VARCHAR(150) | sim |  |
| status | VARCHAR(10) | não |  |

## cmp_homologacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| fornecedor_id | INTEGER | não | → parceiros.id |
| categoria_id | INTEGER | não | → cmp_categorias.id |
| risco_compliance | VARCHAR(6) | não |  |
| avaliacao_qualidade | INTEGER | sim |  |
| dados_bancarios_confirmados | BOOLEAN | não |  |
| status | VARCHAR(12) | não |  |
| validade | DATE | sim |  |
| parecer | VARCHAR(500) | sim |  |
| solicitante_id | INTEGER | sim | → usuarios.id |
| aprovado_por | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cmp_metas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| indicador | VARCHAR(30) | não |  |
| periodo | VARCHAR(7) | não |  |
| meta | NUMERIC(15, 2) | não |  |

Únicos compostos: (coligada_id, indicador, periodo)

## cmp_nc_fornecimento

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| filial_id | INTEGER | não | → filiais.id |
| ordem_id | INTEGER | não | → ordens_compra.id |
| fornecedor_id | INTEGER | não | → parceiros.id |
| oc_item_id | INTEGER | sim | → cmp_oc_itens.id |
| divergencia_id | INTEGER | sim | → cmp_divergencias.id |
| tipo | VARCHAR(14) | não |  |
| descricao | TEXT | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| estado | VARCHAR(20) | não |  |
| decisao_mercadoria | VARCHAR(22) | sim |  |
| valor_abatimento | NUMERIC(15, 2) | sim |  |
| correcao_exigida | TEXT | sim |  |
| prazo_correcao | DATE | sim |  |
| correcao_informada | TEXT | sim |  |
| correcao_verificada_por_id | INTEGER | sim | → usuarios.id |
| contestacao | TEXT | sim |  |
| resposta_contestacao | TEXT | sim |  |
| aberta_por_id | INTEGER | não | → usuarios.id |
| historico | JSON | não |  |
| criada_em | DATETIME | não |  |
| versao | INTEGER | não |  |

## cmp_negociacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| rfq_id | INTEGER | não | → cmp_rfqs.id |
| fornecedor_id | INTEGER | não | → parceiros.id |
| rodada | INTEGER | não |  |
| cotacao_anterior_id | INTEGER | sim | → cotacoes.id |
| cotacao_id | INTEGER | não | → cotacoes.id |
| preco_inicial | NUMERIC(15, 2) | não |  |
| preco_anterior | NUMERIC(15, 2) | não |  |
| preco_atual | NUMERIC(15, 2) | não |  |
| reducao | NUMERIC(15, 2) | não |  |
| novo_prazo_dias | INTEGER | não |  |
| concessoes | VARCHAR(255) | sim |  |
| acordo_comercial | VARCHAR(255) | sim |  |
| observacao | VARCHAR(500) | não |  |
| data_negociacao | DATE | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |

## cmp_nota_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| nota_id | INTEGER | não | → cmp_notas.id |
| oc_item_id | INTEGER | não | → cmp_oc_itens.id |
| quantidade | NUMERIC(15, 4) | não |  |
| preco_unitario | NUMERIC(15, 4) | não |  |
| aliquota_ipi | NUMERIC(7, 4) | não |  |
| aliquota_icms | NUMERIC(7, 4) | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| valor_ipi | NUMERIC(15, 2) | não |  |
| valor_icms | NUMERIC(15, 2) | não |  |

## cmp_notas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| ordem_id | INTEGER | não | → ordens_compra.id |
| fornecedor_id | INTEGER | não | → parceiros.id |
| numero | INTEGER | não |  |
| serie | VARCHAR(3) | não |  |
| chave | VARCHAR(44) | sim |  |
| emissao | DATE | não |  |
| entrada_xml_id | INTEGER | sim | → fis_entradas_xml.id |
| condicao_pagamento_id | INTEGER | sim | → condicoes_pagamento.id |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| valor_produtos | NUMERIC(15, 2) | não |  |
| valor_ipi | NUMERIC(15, 2) | não |  |
| valor_icms | NUMERIC(15, 2) | não |  |
| valor_frete | NUMERIC(15, 2) | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| status | VARCHAR(14) | não |  |
| liberada_em | DATETIME | sim |  |
| liberada_por | INTEGER | sim | → usuarios.id |
| motivo_cancelamento | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cmp_oc_followups

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ordem_id | INTEGER | não | → ordens_compra.id |
| data_hora | DATETIME | não |  |
| tipo | VARCHAR(14) | não |  |
| ocorrencia | VARCHAR(500) | não |  |
| nova_previsao | DATE | sim |  |
| escalonado_para | INTEGER | sim | → usuarios.id |
| usuario_id | INTEGER | sim | → usuarios.id |

## cmp_oc_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ordem_id | INTEGER | não | → ordens_compra.id |
| item | INTEGER | não |  |
| requisicao_item_id | INTEGER | sim | → requisicao_itens.id |
| cotacao_item_id | INTEGER | sim | → cotacao_itens.id |
| produto_id | INTEGER | sim | → produtos.id |
| descricao | VARCHAR(200) | não |  |
| unidade | VARCHAR(6) | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| preco_unitario | NUMERIC(15, 4) | não |  |
| aliquota_ipi | NUMERIC(7, 4) | não |  |
| aliquota_icms | NUMERIC(7, 4) | não |  |
| data_prevista | DATE | sim |  |
| quantidade_recebida | NUMERIC(15, 4) | não |  |
| quantidade_aceita | NUMERIC(15, 4) | não |  |
| quantidade_rejeitada | NUMERIC(15, 4) | não |  |
| quantidade_faturada | NUMERIC(15, 4) | não |  |
| quantidade_devolvida | NUMERIC(15, 4) | não |  |
| quantidade_encerrada | NUMERIC(15, 4) | não |  |

## cmp_oc_revisoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ordem_id | INTEGER | não | → ordens_compra.id |
| numero | INTEGER | não |  |
| origem | VARCHAR(12) | não |  |
| itens | JSON | não |  |
| data_prometida | DATE | sim |  |
| motivo | TEXT | sim |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| criada_em | DATETIME | não |  |

Únicos compostos: (ordem_id, numero)

## cmp_planos_melhoria

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| ciclo_id | INTEGER | não | → cmp_ciclos_fornecedor.id |
| scorecard_id | INTEGER | sim | → cmp_scorecards.id |
| estado | VARCHAR(10) | não |  |
| acoes | JSON | não |  |
| prazo | DATE | não |  |
| validado_por_id | INTEGER | sim | → usuarios.id |
| parecer | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cmp_qualificacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ciclo_id | INTEGER | não | → cmp_ciclos_fornecedor.id |
| categoria_id | INTEGER | não | → cmp_categorias.id |
| status | VARCHAR(20) | não |  |
| criterios | JSON | não |  |
| visitas | JSON | não |  |
| pontuacao | NUMERIC(6, 2) | sim |  |
| validade | DATE | sim |  |
| aprovado_compras_por_id | INTEGER | sim | → usuarios.id |
| aprovado_qualidade_por_id | INTEGER | sim | → usuarios.id |
| homologacao_id | INTEGER | sim | → cmp_homologacoes.id |
| parecer | TEXT | sim |  |
| criada_em | DATETIME | não |  |

## cmp_recebimento_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| recebimento_id | INTEGER | não | → cmp_recebimentos.id |
| oc_item_id | INTEGER | não | → cmp_oc_itens.id |
| quantidade_enviada | NUMERIC(15, 4) | não |  |
| quantidade_entregue | NUMERIC(15, 4) | não |  |
| quantidade_aceita | NUMERIC(15, 4) | não |  |
| quantidade_rejeitada | NUMERIC(15, 4) | não |  |
| lote | VARCHAR(40) | sim |  |
| motivo_avaria | VARCHAR(255) | sim |  |
| custo_unitario | NUMERIC(15, 4) | sim |  |
| estoque_lancado | BOOLEAN | não |  |

## cmp_recebimentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| ordem_id | INTEGER | não | → ordens_compra.id |
| local_id | INTEGER | sim | → locais_estoque.id |
| nota_fiscal | VARCHAR(20) | sim |  |
| chave_idempotencia | VARCHAR(60) | sim | único |
| data_conferencia | DATE | não |  |
| status | VARCHAR(14) | não |  |
| conferente_id | INTEGER | sim | → usuarios.id |
| motivo_avaria | VARCHAR(255) | sim |  |
| observacao | VARCHAR(500) | sim |  |
| aceito_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (chave_idempotencia)

## cmp_regras_scorecard

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| numero | INTEGER | não |  |
| indicadores | JSON | não |  |
| limite_acompanhamento | NUMERIC(5, 2) | não |  |
| limite_critico | NUMERIC(5, 2) | não |  |
| vigente | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, numero)

## cmp_rfq_convidados

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| rfq_id | INTEGER | não | → cmp_rfqs.id |
| fornecedor_id | INTEGER | não | → parceiros.id |
| data_convite | DATE | sim |  |
| email | VARCHAR(160) | sim |  |
| status_resposta | VARCHAR(12) | não |  |
| rodada | INTEGER | não |  |

Únicos compostos: (rfq_id, fornecedor_id)

## cmp_rfq_envelopes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| rfq_id | INTEGER | não | → cmp_rfqs.id |
| fechado | BOOLEAN | não |  |
| aberto_em | DATETIME | sim |  |
| aberto_por_id | INTEGER | sim | → usuarios.id |
| justificativa_abertura | TEXT | sim |  |
| criado_em | DATETIME | não |  |

Únicos compostos: (rfq_id)

## cmp_rfqs

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| requisicao_id | INTEGER | não | → requisicoes.id |
| categoria_id | INTEGER | sim | → cmp_categorias.id |
| comprador_id | INTEGER | sim | → usuarios.id |
| prazo_resposta | DATE | não |  |
| especificacao_tecnica | TEXT | não |  |
| condicoes_comerciais | TEXT | sim |  |
| modelo_proposta | VARCHAR(60) | sim |  |
| moeda | VARCHAR(3) | não |  |
| anexos | VARCHAR(500) | sim |  |
| peso_preco | INTEGER | não |  |
| peso_prazo | INTEGER | não |  |
| peso_qualidade | INTEGER | não |  |
| taxa_financeira_mensal | NUMERIC(7, 4) | não |  |
| recupera_icms | BOOLEAN | não |  |
| max_rodadas | INTEGER | não |  |
| rodada_atual | INTEGER | não |  |
| status | VARCHAR(14) | não |  |
| justificativa_escolha | TEXT | sim |  |
| adjudicada_em | DATETIME | sim |  |
| adjudicada_por | INTEGER | sim | → usuarios.id |
| economia | NUMERIC(15, 2) | não |  |
| motivo_cancelamento | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cmp_saving_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| saving_id | INTEGER | não | → cmp_savings.id |
| oc_item_id | INTEGER | não | → cmp_oc_itens.id |
| descricao | VARCHAR(200) | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| preco_historico | NUMERIC(15, 4) | sim |  |
| preco_referencia | NUMERIC(15, 4) | não |  |
| preco_compra | NUMERIC(15, 4) | não |  |
| economia | NUMERIC(15, 2) | não |  |

## cmp_savings

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| ordem_id | INTEGER | não | único → ordens_compra.id |
| rfq_id | INTEGER | sim | → cmp_rfqs.id |
| comprador_id | INTEGER | sim | → usuarios.id |
| valor_historico | NUMERIC(15, 2) | não |  |
| valor_referencia | NUMERIC(15, 2) | não |  |
| valor_acordado | NUMERIC(15, 2) | não |  |
| saving_negociado | NUMERIC(15, 2) | não |  |
| saving_realizado | NUMERIC(15, 2) | não |  |
| status | VARCHAR(10) | não |  |
| validado_por | INTEGER | sim | → usuarios.id |
| validado_em | DATETIME | sim |  |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (ordem_id)

## cmp_scorecards

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| ciclo_id | INTEGER | não | → cmp_ciclos_fornecedor.id |
| periodo_inicio | DATE | não |  |
| periodo_fim | DATE | não |  |
| regra_id | INTEGER | não | → cmp_regras_scorecard.id |
| regra_numero | INTEGER | não |  |
| estado | VARCHAR(10) | não |  |
| metricas | JSON | não |  |
| ocorrencias | JSON | não |  |
| nota | NUMERIC(6, 2) | sim |  |
| contestacao | TEXT | sim |  |
| resposta_contestacao | TEXT | sim |  |
| publicado_em | DATETIME | sim |  |
| publicado_por_id | INTEGER | sim | → usuarios.id |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## cmp_triagem_checklist

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| requisicao_id | INTEGER | não | → requisicoes.id |
| criterio | VARCHAR(120) | não |  |
| resultado | VARCHAR(10) | não |  |
| observacao | VARCHAR(255) | sim |  |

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

Únicos compostos: (cnpj); (codigo)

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

## corp_cr_historico

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| centro_custo_id | INTEGER | não | → centros_custo.id |
| centro_resultado_id | INTEGER | não | → corp_centros_resultado.id |
| vigente_desde | DATE | não |  |
| vigente_ate | DATE | sim |  |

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

## corp_filial_marcas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| filial_id | INTEGER | não | → filiais.id |
| marca_id | INTEGER | não | → cml_marcas.id |
| vigente_desde | DATE | não |  |
| vigente_ate | DATE | sim |  |

Únicos compostos: (filial_id, marca_id, vigente_desde)

## corp_filial_perfil

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| filial_id | INTEGER | não | único → filiais.id |
| moeda_funcional | VARCHAR(3) | não |  |
| fuso_horario | VARCHAR(40) | não |  |
| status_operacao | VARCHAR(9) | não |  |
| conta_bancaria_padrao_id | INTEGER | sim | → contas_bancarias.id |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id)

## corp_filial_regimes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| filial_id | INTEGER | não | → filiais.id |
| crt | INTEGER | não |  |
| regime_pis_cofins | VARCHAR(15) | não |  |
| vigente_desde | DATE | não |  |
| vigente_ate | DATE | sim |  |
| registrado_por_id | INTEGER | não | → usuarios.id |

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

## corp_organograma_versoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| numero | INTEGER | não |  |
| estrutura | JSON | não |  |
| vigente_desde | DATE | não |  |
| vigente_ate | DATE | sim |  |
| proposta_id | INTEGER | sim | → corp_propostas_org.id |
| publicada_por_id | INTEGER | sim | → usuarios.id |
| publicada_em | DATETIME | não |  |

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

## corp_propostas_org

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| tipo | VARCHAR(14) | não |  |
| titulo | VARCHAR(150) | não |  |
| justificativa | TEXT | não |  |
| vigencia | DATE | não |  |
| mudancas | JSON | não |  |
| simulacao | JSON | sim |  |
| pareceres | JSON | não |  |
| acessos_revalidados | JSON | não |  |
| estado | VARCHAR(10) | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| historico | JSON | não |  |
| criada_em | DATETIME | não |  |
| versao | INTEGER | não |  |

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
| aliquota_ipi | NUMERIC(7, 4) | não |  |
| aliquota_icms | NUMERIC(7, 4) | não |  |
| frete_alocado | NUMERIC(15, 2) | não |  |
| adjudicado | BOOLEAN | não |  |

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
| rfq_id | INTEGER | sim | → cmp_rfqs.id |
| rodada | INTEGER | não |  |
| tipo | VARCHAR(12) | não |  |
| situacao | VARCHAR(14) | não |  |
| validade | DATE | sim |  |
| moeda | VARCHAR(3) | não |  |
| forma_pagamento | VARCHAR(40) | sim |  |
| condicoes_garantia | VARCHAR(255) | sim |  |
| arquivo_nome | VARCHAR(150) | sim |  |
| valor_ipi | NUMERIC(15, 2) | não |  |
| valor_icms | NUMERIC(15, 2) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## crm_alcadas_desconto

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| nivel | INTEGER | não |  |
| descricao | VARCHAR(80) | não |  |
| ate_percentual | NUMERIC(5, 2) | não |  |
| aprovador_id | INTEGER | sim | → usuarios.id |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, nivel)

## crm_atividades

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| entidade | VARCHAR(12) | não |  |
| entidade_id | INTEGER | não |  |
| tipo | VARCHAR(10) | não |  |
| assunto | VARCHAR(160) | não |  |
| data_prevista | DATE | não |  |
| data_realizada | DATE | sim |  |
| resultado | VARCHAR(255) | sim |  |
| estado | VARCHAR(10) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| hora_inicio | VARCHAR(5) | sim |  |
| hora_fim | VARCHAR(5) | sim |  |
| justificativa_sobreposicao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## crm_canais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(80) | não |  |
| tipo | VARCHAR(16) | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## crm_carga_notas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| carga_id | INTEGER | não | → crm_cargas.id |
| nota_id | INTEGER | não | → movimentos.id |
| ordem | INTEGER | não |  |
| volumes | INTEGER | não |  |
| volumes_conferidos | INTEGER | não |  |
| peso | NUMERIC(15, 4) | não |  |
| entregue_em | DATETIME | sim |  |
| recebedor | VARCHAR(120) | sim |  |
| ocorrencia | VARCHAR(255) | sim |  |

## crm_cargas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| data_prevista | DATE | não |  |
| transportadora_id | INTEGER | sim | → parceiros.id |
| veiculo | VARCHAR(20) | sim |  |
| motorista | VARCHAR(120) | sim |  |
| capacidade_kg | NUMERIC(15, 2) | sim |  |
| peso_total | NUMERIC(15, 4) | não |  |
| volumes_total | INTEGER | não |  |
| lacre | VARCHAR(30) | sim |  |
| estado | VARCHAR(10) | não |  |
| expedida_em | DATETIME | sim |  |
| observacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, numero)

## crm_carteiras

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| vendedor_id | INTEGER | não | → vendedores.id |
| cliente_id | INTEGER | não | → parceiros.id |
| inicio | DATE | não |  |
| fim | DATE | sim |  |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## crm_catalogo_clientes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| catalogo_id | INTEGER | não | → crm_catalogos.id |
| cliente_id | INTEGER | não | → parceiros.id |

Únicos compostos: (catalogo_id, cliente_id)

## crm_catalogo_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| catalogo_id | INTEGER | não | → crm_catalogos.id |
| produto_id | INTEGER | não | → produtos.id |
| preco | NUMERIC(15, 4) | sim |  |
| quantidade_minima | NUMERIC(15, 4) | não |  |
| multiplo | NUMERIC(15, 4) | não |  |
| destaque | BOOLEAN | não |  |
| ativo | BOOLEAN | não |  |

Únicos compostos: (catalogo_id, produto_id)

## crm_catalogos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(120) | não |  |
| canal_id | INTEGER | sim | → crm_canais.id |
| tabela_preco_id | INTEGER | sim | → tabelas_preco.id |
| condicao_pagamento_id | INTEGER | sim | → condicoes_pagamento.id |
| vigencia_inicio | DATE | sim |  |
| vigencia_fim | DATE | sim |  |
| pedido_minimo | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(10) | não |  |
| publicado_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## crm_comissao_pagamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| beneficiario_tipo | VARCHAR(10) | não |  |
| beneficiario_id | INTEGER | não |  |
| beneficiario_nome | VARCHAR(120) | não |  |
| favorecido_id | INTEGER | não | → parceiros.id |
| vencimento | DATE | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(10) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, numero)

## crm_comissoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | sim | → filiais.id |
| competencia | VARCHAR(7) | não |  |
| beneficiario_tipo | VARCHAR(10) | não |  |
| beneficiario_id | INTEGER | não |  |
| beneficiario_nome | VARCHAR(120) | não |  |
| origem | VARCHAR(12) | não |  |
| origem_id | INTEGER | não |  |
| documento | VARCHAR(60) | não |  |
| base | NUMERIC(15, 2) | não |  |
| percentual | NUMERIC(7, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(10) | não |  |
| pagamento_id | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (origem, origem_id, beneficiario_tipo, beneficiario_id)

## crm_contrato_reajustes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → crm_contratos.id |
| data | DATE | não |  |
| indice | VARCHAR(8) | não |  |
| periodo | VARCHAR(20) | sim |  |
| percentual | NUMERIC(9, 4) | não |  |
| valor_anterior | NUMERIC(15, 2) | não |  |
| valor_novo | NUMERIC(15, 2) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |

## crm_contratos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| versao | INTEGER | não |  |
| contrato_anterior_id | INTEGER | sim | → crm_contratos.id |
| cliente_id | INTEGER | não | → parceiros.id |
| formalizacao_id | INTEGER | sim | → cml_formalizacoes.id |
| objeto | VARCHAR(255) | não |  |
| valor_mensal | NUMERIC(15, 2) | não |  |
| inicio | DATE | não |  |
| fim | DATE | não |  |
| indice | VARCHAR(8) | não |  |
| percentual_fixo | NUMERIC(7, 4) | sim |  |
| periodicidade_meses | INTEGER | não |  |
| proximo_reajuste | DATE | sim |  |
| renovacao_automatica | BOOLEAN | não |  |
| prazo_renovacao_meses | INTEGER | não |  |
| aviso_previo_dias | INTEGER | não |  |
| estado | VARCHAR(10) | não |  |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, numero, versao)

## crm_equipe_membros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| equipe_id | INTEGER | não | → crm_equipes.id |
| vendedor_id | INTEGER | não | → vendedores.id |
| papel | VARCHAR(10) | não |  |

Únicos compostos: (equipe_id, vendedor_id)

## crm_equipes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(80) | não |  |
| canal_id | INTEGER | sim | → crm_canais.id |
| regiao_id | INTEGER | sim | → regioes.id |
| gerente_id | INTEGER | sim | → usuarios.id |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## crm_estagios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| ordem | INTEGER | não |  |
| nome | VARCHAR(40) | não |  |
| probabilidade | NUMERIC(5, 2) | não |  |
| tipo | VARCHAR(8) | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, nome)

## crm_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| entidade | VARCHAR(20) | não |  |
| entidade_id | INTEGER | não |  |
| data | DATETIME | não |  |
| acao | VARCHAR(30) | não |  |
| de | VARCHAR(30) | sim |  |
| para | VARCHAR(30) | sim |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| motivo | TEXT | sim |  |

## crm_faturamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| nota_id | INTEGER | não | → movimentos.id |
| cliente_id | INTEGER | não | → parceiros.id |
| pedidos | VARCHAR(255) | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## crm_garantias_item

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| nota_id | INTEGER | não | → movimentos.id |
| movimento_item_id | INTEGER | não | → movimento_itens.id |
| garantia_id | INTEGER | não | → srv_garantias.id |
| politica_id | INTEGER | sim | → crm_politicas_garantia.id |
| criado_em | DATETIME | não |  |

Únicos compostos: (movimento_item_id)

## crm_leads

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | sim | → filiais.id |
| numero | INTEGER | não |  |
| nome | VARCHAR(150) | não |  |
| empresa | VARCHAR(150) | sim |  |
| documento | VARCHAR(14) | sim |  |
| email | VARCHAR(160) | sim |  |
| telefone | VARCHAR(30) | sim |  |
| origem | VARCHAR(16) | não |  |
| canal_id | INTEGER | sim | → crm_canais.id |
| vendedor_id | INTEGER | sim | → vendedores.id |
| cliente_id | INTEGER | sim | → parceiros.id |
| interesse | VARCHAR(255) | sim |  |
| valor_estimado | NUMERIC(15, 2) | não |  |
| moeda | VARCHAR(3) | não |  |
| data_operacao | DATE | não |  |
| pontuacao | INTEGER | não |  |
| estado | VARCHAR(16) | não |  |
| motivo | VARCHAR(255) | sim |  |
| oportunidade_id | INTEGER | sim |  |
| convertido_em | DATETIME | sim |  |
| observacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, numero)

## crm_metas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| competencia | VARCHAR(7) | não |  |
| vendedor_id | INTEGER | sim | → vendedores.id |
| equipe_id | INTEGER | sim | → crm_equipes.id |
| indicador | VARCHAR(16) | não |  |
| valor_meta | NUMERIC(15, 2) | não |  |
| observacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, competencia, vendedor_id, equipe_id, indicador)

## crm_oportunidade_produtos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| oportunidade_id | INTEGER | não | → crm_oportunidades.id |
| produto_id | INTEGER | não | → produtos.id |
| quantidade | NUMERIC(15, 4) | não |  |
| preco_unitario | NUMERIC(15, 4) | não |  |
| desconto_percentual | NUMERIC(5, 2) | não |  |
| valor_total | NUMERIC(15, 2) | não |  |

## crm_oportunidades

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| titulo | VARCHAR(150) | não |  |
| cliente_id | INTEGER | não | → parceiros.id |
| lead_id | INTEGER | sim | → crm_leads.id |
| vendedor_id | INTEGER | sim | → vendedores.id |
| equipe_id | INTEGER | sim | → crm_equipes.id |
| canal_id | INTEGER | sim | → crm_canais.id |
| estagio_id | INTEGER | não | → crm_estagios.id |
| valor_estimado | NUMERIC(15, 2) | não |  |
| probabilidade | NUMERIC(5, 2) | não |  |
| data_fechamento_prevista | DATE | sim |  |
| tabela_preco_id | INTEGER | sim | → tabelas_preco.id |
| moeda | VARCHAR(3) | não |  |
| estado | VARCHAR(8) | não |  |
| motivo_perda | VARCHAR(255) | sim |  |
| concorrente | VARCHAR(120) | sim |  |
| movimento_id | INTEGER | sim | → movimentos.id |
| orcamento_id | INTEGER | sim |  |
| fechada_em | DATETIME | sim |  |
| observacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, numero)

## crm_orcamento_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| orcamento_id | INTEGER | não | → crm_orcamentos.id |
| item | INTEGER | não |  |
| produto_id | INTEGER | não | → produtos.id |
| quantidade | NUMERIC(15, 4) | não |  |
| preco_tabela | NUMERIC(15, 4) | não |  |
| desconto_percentual | NUMERIC(5, 2) | não |  |
| preco_unitario | NUMERIC(15, 4) | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| custo_unitario | NUMERIC(15, 4) | não |  |
| margem_percentual | NUMERIC(7, 2) | não |  |
| situacao_desconto | VARCHAR(10) | não |  |

## crm_orcamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| versao | INTEGER | não |  |
| orcamento_anterior_id | INTEGER | sim | → crm_orcamentos.id |
| oportunidade_id | INTEGER | sim | → crm_oportunidades.id |
| cliente_id | INTEGER | não | → parceiros.id |
| vendedor_id | INTEGER | sim | → vendedores.id |
| canal_id | INTEGER | sim | → crm_canais.id |
| tabela_preco_id | INTEGER | sim | → tabelas_preco.id |
| condicao_pagamento_id | INTEGER | sim | → condicoes_pagamento.id |
| data_operacao | DATE | não |  |
| validade | DATE | não |  |
| moeda | VARCHAR(3) | não |  |
| estado | VARCHAR(14) | não |  |
| valor_bruto | NUMERIC(15, 2) | não |  |
| valor_desconto | NUMERIC(15, 2) | não |  |
| valor_frete | NUMERIC(15, 2) | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| custo_total | NUMERIC(15, 2) | não |  |
| margem_valor | NUMERIC(15, 2) | não |  |
| margem_percentual | NUMERIC(7, 2) | não |  |
| maior_desconto | NUMERIC(5, 2) | não |  |
| nivel_alcada | INTEGER | não |  |
| aprovado_por | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| motivo | VARCHAR(255) | sim |  |
| movimento_id | INTEGER | sim | → movimentos.id |
| observacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, numero, versao)

## crm_pedidos_b2b

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| catalogo_id | INTEGER | não | → crm_catalogos.id |
| filial_id | INTEGER | não | → filiais.id |
| cliente_id | INTEGER | não | → parceiros.id |
| movimento_id | INTEGER | não | → movimentos.id |
| valor_total | NUMERIC(15, 2) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## crm_politicas_desconto

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| nome | VARCHAR(80) | não |  |
| escopo | VARCHAR(8) | não |  |
| produto_id | INTEGER | sim | → produtos.id |
| grupo_estoque_id | INTEGER | sim | → grupos_estoque.id |
| canal_id | INTEGER | sim | → crm_canais.id |
| desconto_livre | NUMERIC(5, 2) | não |  |
| desconto_maximo | NUMERIC(5, 2) | não |  |
| margem_minima | NUMERIC(7, 2) | sim |  |
| vigencia_inicio | DATE | sim |  |
| vigencia_fim | DATE | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## crm_politicas_garantia

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| produto_id | INTEGER | sim | → produtos.id |
| grupo_estoque_id | INTEGER | sim | → grupos_estoque.id |
| prazo_dias | INTEGER | não |  |
| base | VARCHAR(8) | não |  |
| cobertura | TEXT | não |  |
| exclusoes | TEXT | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## crm_reservas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| cliente_id | INTEGER | não | → parceiros.id |
| produto_id | INTEGER | não | → produtos.id |
| local_id | INTEGER | não | → locais_estoque.id |
| quantidade | NUMERIC(15, 4) | não |  |
| origem | VARCHAR(12) | não |  |
| origem_id | INTEGER | sim |  |
| validade | DATE | não |  |
| prorrogacoes | INTEGER | não |  |
| estado | VARCHAR(10) | não |  |
| movimento_id | INTEGER | sim | → movimentos.id |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, numero)

## crm_separacao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| separacao_id | INTEGER | não | → crm_separacoes.id |
| movimento_item_id | INTEGER | não | → movimento_itens.id |
| produto_id | INTEGER | não | → produtos.id |
| quantidade_solicitada | NUMERIC(15, 4) | não |  |
| quantidade_separada | NUMERIC(15, 4) | não |  |
| quantidade_conferida | NUMERIC(15, 4) | não |  |
| divergencia | VARCHAR(255) | sim |  |

## crm_separacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| movimento_id | INTEGER | não | → movimentos.id |
| local_id | INTEGER | sim | → locais_estoque.id |
| estado | VARCHAR(12) | não |  |
| separador | VARCHAR(120) | sim |  |
| conferente | VARCHAR(120) | sim |  |
| iniciada_em | DATETIME | sim |  |
| separada_em | DATETIME | sim |  |
| conferida_em | DATETIME | sim |  |
| nota_id | INTEGER | sim | → movimentos.id |
| observacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, numero)

## crm_simulacao_cenarios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| simulacao_id | INTEGER | não | → crm_simulacoes.id |
| nome | VARCHAR(60) | não |  |
| produto_id | INTEGER | não | → produtos.id |
| quantidade | NUMERIC(15, 4) | não |  |
| preco_tabela | NUMERIC(15, 4) | não |  |
| desconto_percentual | NUMERIC(5, 2) | não |  |
| preco_unitario | NUMERIC(15, 4) | não |  |
| custo_unitario | NUMERIC(15, 4) | não |  |
| aliquota_tributos | NUMERIC(5, 2) | sim |  |
| comissao_percentual | NUMERIC(5, 2) | não |  |
| frete | NUMERIC(15, 2) | não |  |
| receita | NUMERIC(15, 2) | não |  |
| tributos | NUMERIC(15, 2) | não |  |
| comissao | NUMERIC(15, 2) | não |  |
| custo_total | NUMERIC(15, 2) | não |  |
| margem_valor | NUMERIC(15, 2) | não |  |
| margem_percentual | NUMERIC(7, 2) | não |  |
| situacao_desconto | VARCHAR(10) | não |  |
| nivel_alcada | INTEGER | não |  |
| avisos | VARCHAR(255) | sim |  |

## crm_simulacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| descricao | VARCHAR(150) | não |  |
| cliente_id | INTEGER | sim | → parceiros.id |
| uf_destino | VARCHAR(2) | sim |  |
| canal_id | INTEGER | sim | → crm_canais.id |
| tabela_preco_id | INTEGER | sim | → tabelas_preco.id |
| usuario_id | INTEGER | sim | → usuarios.id |
| cenario_escolhido_id | INTEGER | sim |  |
| observacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## crm_troca_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| troca_id | INTEGER | não | → crm_trocas.id |
| item_origem_id | INTEGER | não | → movimento_itens.id |
| produto_id | INTEGER | não | → produtos.id |
| quantidade | NUMERIC(15, 4) | não |  |
| produto_novo_id | INTEGER | não | → produtos.id |
| quantidade_nova | NUMERIC(15, 4) | não |  |
| preco_novo | NUMERIC(15, 4) | não |  |

## crm_trocas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| nota_origem_id | INTEGER | não | → movimentos.id |
| cliente_id | INTEGER | não | → parceiros.id |
| motivo | VARCHAR(255) | não |  |
| estado | VARCHAR(10) | não |  |
| devolucao_id | INTEGER | sim | → movimentos.id |
| pedido_id | INTEGER | sim | → movimentos.id |
| nota_nova_id | INTEGER | sim | → movimentos.id |
| valor_devolvido | NUMERIC(15, 2) | não |  |
| valor_novo | NUMERIC(15, 2) | não |  |
| aprovado_por | INTEGER | sim | → usuarios.id |
| observacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, numero)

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
| situacao | VARCHAR(12) | não |  |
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
| tipo | VARCHAR(16) | não |  |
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

## ctr_aditivos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| contrato_id | INTEGER | não | → ctr_contratos.id |
| numero | INTEGER | não |  |
| tipo_aditivo | VARCHAR(10) | não |  |
| novo_prazo | DATE | sim |  |
| novo_valor | NUMERIC(15, 2) | sim |  |
| alteracao_clausula | TEXT | sim |  |
| justificativa | TEXT | não |  |
| autorizacao_excepcional | BOOLEAN | não |  |
| estado | VARCHAR(10) | não |  |
| aprovacao | VARCHAR(255) | sim |  |
| aprovado_por | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| versao_resultante | INTEGER | sim |  |
| alteracoes | TEXT | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (contrato_id, numero)

## ctr_alertas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| contrato_id | INTEGER | sim | → ctr_contratos.id |
| tipo | VARCHAR(14) | não |  |
| referencia | VARCHAR(40) | não |  |
| prazo | DATE | não |  |
| destinatario_id | INTEGER | sim | → usuarios.id |
| descricao | VARCHAR(300) | não |  |
| estado | VARCHAR(10) | não |  |
| criado_em | DATETIME | não |  |

Únicos compostos: (tipo, referencia, prazo)

## ctr_aprovacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → ctr_contratos.id |
| versao | INTEGER | não |  |
| area | VARCHAR(12) | não |  |
| decisao | VARCHAR(10) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| data | DATETIME | sim |  |
| parecer | VARCHAR(500) | sim |  |

## ctr_clausulas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → ctr_contratos.id |
| ordem | INTEGER | não |  |
| modelo_id | INTEGER | sim | → ctr_clausulas_modelo.id |
| titulo | VARCHAR(120) | não |  |
| texto | TEXT | não |  |

## ctr_clausulas_modelo

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| titulo | VARCHAR(120) | não |  |
| categoria | VARCHAR(20) | não |  |
| texto | TEXT | não |  |
| tipos_contrato | VARCHAR(200) | sim |  |
| obrigatoria | BOOLEAN | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## ctr_contratos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| numero_interno | VARCHAR(40) | não |  |
| tipo_contrato | VARCHAR(24) | não |  |
| natureza | VARCHAR(8) | não |  |
| objeto | TEXT | não |  |
| contraparte_id | INTEGER | não | → parceiros.id |
| contratante | VARCHAR(150) | não |  |
| contratado | VARCHAR(150) | não |  |
| gestor_id | INTEGER | não | → usuarios.id |
| responsavel_juridico_id | INTEGER | não | → usuarios.id |
| vigencia_inicio | DATE | não |  |
| vigencia_fim | DATE | sim |  |
| prazo_indeterminado | BOOLEAN | não |  |
| valor_contrato | NUMERIC(15, 2) | não |  |
| valor_atual | NUMERIC(15, 2) | não |  |
| moeda | VARCHAR(3) | não |  |
| lei_aplicavel | VARCHAR(120) | sim |  |
| foro | VARCHAR(120) | sim |  |
| versao | INTEGER | não |  |
| versao_minuta | VARCHAR(20) | não |  |
| anexo_minuta | VARCHAR(500) | sim |  |
| estado | VARCHAR(16) | não |  |
| periodicidade_faturamento | VARCHAR(10) | não |  |
| dia_vencimento | INTEGER | não |  |
| natureza_financeira_id | INTEGER | sim | → naturezas_financeiras.id |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| indice_reajuste | VARCHAR(10) | sim |  |
| percentual_fixo_reajuste | NUMERIC(7, 4) | sim |  |
| periodicidade_reajuste_meses | INTEGER | não |  |
| data_base_reajuste | DATE | sim |  |
| renovacao_automatica | BOOLEAN | não |  |
| prazo_aviso_dias | INTEGER | não |  |
| multa_rescisoria_percentual | NUMERIC(7, 4) | não |  |
| areas_aprovadoras | VARCHAR(120) | não |  |
| ordem_assinatura | VARCHAR(10) | não |  |
| fornecedor_assinatura | VARCHAR(12) | não |  |
| envelope_id | INTEGER | sim | → doc_envelopes.id |
| hash_documento | VARCHAR(64) | sim |  |
| versao_final | INTEGER | sim |  |
| data_assinatura | DATE | sim |  |
| formalizacao_id | INTEGER | sim | → cml_formalizacoes.id |
| motivo | VARCHAR(255) | sim |  |
| encerrado_em | DATE | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, numero_interno)

## ctr_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → ctr_contratos.id |
| data | DATETIME | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| acao | VARCHAR(30) | não |  |
| estado_anterior | VARCHAR(16) | sim |  |
| estado_posterior | VARCHAR(16) | sim |  |
| descricao | VARCHAR(500) | não |  |

## ctr_garantia_coberturas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| garantia_id | INTEGER | não | → ctr_garantias.id |
| risco | VARCHAR(120) | não |  |
| limite | NUMERIC(15, 2) | não |  |
| vigencia | DATE | não |  |

## ctr_garantias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| contrato_id | INTEGER | não | → ctr_contratos.id |
| tipo_garantia | VARCHAR(16) | não |  |
| sentido | VARCHAR(9) | não |  |
| emissor | VARCHAR(150) | não |  |
| numero_apolice | VARCHAR(40) | sim |  |
| data_inicio | DATE | não |  |
| vencimento | DATE | não |  |
| valor_garantia | NUMERIC(15, 2) | não |  |
| arquivo_garantia | VARCHAR(500) | sim |  |
| estado | VARCHAR(10) | não |  |
| motivo | VARCHAR(255) | sim |  |
| titulo_id | INTEGER | sim | → titulos.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctr_medicao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| medicao_id | INTEGER | não | → ctr_medicoes.id |
| servico | VARCHAR(160) | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| preco | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |

## ctr_medicoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| contrato_id | INTEGER | não | → ctr_contratos.id |
| numero | INTEGER | não |  |
| competencia | VARCHAR(7) | não |  |
| entregavel | VARCHAR(200) | não |  |
| valor_medido | NUMERIC(15, 2) | não |  |
| desconto_penalidade | NUMERIC(15, 2) | não |  |
| retencao | NUMERIC(15, 2) | não |  |
| valor_liquido | NUMERIC(15, 2) | não |  |
| nota_fiscal | VARCHAR(40) | sim |  |
| vencimento | DATE | sim |  |
| estado | VARCHAR(10) | não |  |
| aceite_gestor_id | INTEGER | sim | → usuarios.id |
| aceite_em | DATETIME | sim |  |
| titulo_id | INTEGER | sim | → titulos.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (contrato_id, numero)

## ctr_obrigacao_entregas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| obrigacao_id | INTEGER | não | → ctr_obrigacoes.id |
| entregavel | VARCHAR(160) | não |  |
| prazo | DATE | não |  |
| condicao_aceite | VARCHAR(255) | não |  |
| aceita | BOOLEAN | não |  |
| aceita_em | DATE | sim |  |

## ctr_obrigacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| contrato_id | INTEGER | não | → ctr_contratos.id |
| clausula | VARCHAR(40) | não |  |
| versao | INTEGER | não |  |
| obrigacao | TEXT | não |  |
| parte | VARCHAR(12) | não |  |
| responsavel_id | INTEGER | não | → usuarios.id |
| prazo | DATE | não |  |
| recorrencia | VARCHAR(10) | não |  |
| evidencia_prevista | VARCHAR(200) | sim |  |
| multa_por_descumprimento | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(12) | não |  |
| evidencia | VARCHAR(500) | sim |  |
| cumprida_em | DATE | sim |  |
| multa_aplicada | NUMERIC(15, 2) | não |  |
| observacao | VARCHAR(500) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctr_parcelas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → ctr_contratos.id |
| numero | INTEGER | não |  |
| competencia | VARCHAR(7) | não |  |
| vencimento | DATE | não |  |
| valor | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(10) | não |  |
| titulo_id | INTEGER | sim | → titulos.id |

Únicos compostos: (contrato_id, numero)

## ctr_partes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → ctr_contratos.id |
| parceiro_id | INTEGER | não | → parceiros.id |
| papel | VARCHAR(14) | não |  |
| representante | VARCHAR(120) | não |  |
| documento | VARCHAR(20) | sim |  |

## ctr_reajustes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| contrato_id | INTEGER | não | → ctr_contratos.id |
| indice | VARCHAR(10) | não |  |
| data_base | DATE | não |  |
| periodicidade | INTEGER | não |  |
| competencia_inicio | VARCHAR(7) | não |  |
| competencia_fim | VARCHAR(7) | não |  |
| indice_realizado | NUMERIC(10, 6) | não |  |
| valor_anterior | NUMERIC(15, 2) | não |  |
| valor_novo | NUMERIC(15, 2) | não |  |
| itens | TEXT | não |  |
| estado | VARCHAR(10) | não |  |
| autorizacao | VARCHAR(255) | sim |  |
| autorizado_por | INTEGER | sim | → usuarios.id |
| aplicado_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctr_renovacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| contrato_id | INTEGER | não | → ctr_contratos.id |
| fim_atual | DATE | não |  |
| prazo_aviso | DATE | não |  |
| renovacao_automatica | BOOLEAN | não |  |
| decisao | VARCHAR(12) | não |  |
| nova_vigencia | DATE | sim |  |
| negociacao | TEXT | sim |  |
| estado | VARCHAR(10) | não |  |
| decidido_por | INTEGER | sim | → usuarios.id |
| decidido_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctr_rescisoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| contrato_id | INTEGER | não | → ctr_contratos.id |
| data_efetiva | DATE | não |  |
| motivo_rescisao | VARCHAR(26) | não |  |
| iniciativa | VARCHAR(12) | não |  |
| descricao | TEXT | sim |  |
| base_multa | NUMERIC(15, 2) | não |  |
| percentual_multa | NUMERIC(7, 4) | não |  |
| multas | NUMERIC(15, 2) | não |  |
| devedor_multa | VARCHAR(12) | sim |  |
| pendencias_financeiras | NUMERIC(15, 2) | não |  |
| devolucoes | VARCHAR(500) | sim |  |
| pendencias | TEXT | não |  |
| documento_rescisao | VARCHAR(500) | sim |  |
| aprovacao_juridica | VARCHAR(255) | sim |  |
| aprovado_por | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| estado | VARCHAR(10) | não |  |
| titulo_id | INTEGER | sim | → titulos.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ctr_signatarios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → ctr_contratos.id |
| ordem | INTEGER | não |  |
| nome | VARCHAR(150) | não |  |
| email | VARCHAR(160) | não |  |
| documento | VARCHAR(14) | sim |  |
| papel | VARCHAR(14) | não |  |
| assinou | BOOLEAN | não |  |
| assinado_em | DATETIME | sim |  |
| evidencia | VARCHAR(300) | sim |  |

## ctr_versoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → ctr_contratos.id |
| versao | INTEGER | não |  |
| origem | VARCHAR(12) | não |  |
| snapshot | TEXT | não |  |
| sha256 | VARCHAR(64) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| data | DATETIME | não |  |

Únicos compostos: (contrato_id, versao, origem)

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
| pai_id | INTEGER | sim | → departamentos.id |
| responsavel_id | INTEGER | sim | → funcionarios.id |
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

## dic_colunas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| tabela | VARCHAR(80) | não |  |
| ordem | INTEGER | não |  |
| coluna | VARCHAR(80) | não |  |
| tipo | VARCHAR(60) | não |  |
| aceita_nulo | BOOLEAN | não |  |
| descricao | VARCHAR(500) | não |  |
| referencia | VARCHAR(120) | sim |  |

## dic_tabelas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| tabela | VARCHAR(80) | não | PK |
| modulo | VARCHAR(20) | não |  |
| descricao | VARCHAR(500) | não |  |
| colunas | INTEGER | não |  |
| registros_aprox | INTEGER | sim |  |
| visao | BOOLEAN | não |  |

## doc_acessos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| documento_id | INTEGER | não | → doc_documentos.id |
| usuario_id | INTEGER | não | → usuarios.id |
| papel | VARCHAR(10) | não |  |

Únicos compostos: (documento_id, usuario_id)

## doc_classes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(120) | não |  |
| descricao | TEXT | não |  |
| prazo_anos | INTEGER | não |  |
| evento_inicial | VARCHAR(12) | não |  |
| destinacao | VARCHAR(18) | não |  |
| base_legal | VARCHAR(255) | não |  |
| fiscal | BOOLEAN | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## doc_descartes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| numero | VARCHAR(20) | não |  |
| classe_id | INTEGER | sim | → doc_classes.id |
| justificativa | TEXT | não |  |
| estado | VARCHAR(14) | não |  |
| itens | JSON | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| decidido_em | DATETIME | sim |  |
| parecer | TEXT | não |  |
| termo | BLOB | sim |  |
| termo_sha256 | VARCHAR(64) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## doc_documento_classes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| documento_id | INTEGER | não | único → doc_documentos.id |
| classe_id | INTEGER | não | → doc_classes.id |
| vinculado_por | INTEGER | não | → usuarios.id |
| vinculado_em | DATETIME | não |  |

Únicos compostos: (documento_id)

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

## doc_envelopes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| documento_id | INTEGER | não | → doc_documentos.id |
| versao | INTEGER | não |  |
| nome_arquivo | VARCHAR(180) | não |  |
| sha256 | VARCHAR(64) | não |  |
| titulo | VARCHAR(180) | não |  |
| mensagem | TEXT | não |  |
| fluxo | VARCHAR(10) | não |  |
| metodo_verificacao | VARCHAR(16) | não |  |
| prazo | DATE | não |  |
| estado | VARCHAR(14) | não |  |
| codigo_verificacao | VARCHAR(24) | sim | único |
| criado_por | INTEGER | não | → usuarios.id |
| enviado_em | DATETIME | sim |  |
| concluido_em | DATETIME | sim |  |
| motivo_encerramento | TEXT | não |  |
| manifesto | BLOB | sim |  |
| manifesto_sha256 | VARCHAR(64) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo_verificacao)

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

## doc_geracoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| modelo_id | INTEGER | não | → doc_modelos.id |
| revisao | INTEGER | não |  |
| entidade_origem | VARCHAR(12) | não |  |
| origem_id | INTEGER | sim |  |
| lote | VARCHAR(32) | sim |  |
| dados_entrada | JSON | não |  |
| documento_id | INTEGER | sim | → doc_documentos.id |
| arquivo_nome | VARCHAR(180) | sim |  |
| sha256 | VARCHAR(64) | sim |  |
| resultado | VARCHAR(8) | não |  |
| mensagem | TEXT | não |  |
| responsavel_id | INTEGER | não | → usuarios.id |
| data | DATETIME | não |  |

## doc_modelo_revisoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| modelo_id | INTEGER | não | → doc_modelos.id |
| revisao | INTEGER | não |  |
| nome | VARCHAR(120) | não |  |
| corpo | TEXT | não |  |
| variaveis | JSON | não |  |
| tipo_saida | VARCHAR(4) | não |  |
| usar_logo | BOOLEAN | não |  |
| sha256 | VARCHAR(64) | não |  |
| aprovado_por | INTEGER | não | → usuarios.id |
| aprovado_em | DATETIME | não |  |

Únicos compostos: (modelo_id, revisao)

## doc_modelos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(30) | não |  |
| nome | VARCHAR(120) | não |  |
| documento_tipo | VARCHAR(30) | não |  |
| entidade_origem | VARCHAR(12) | não |  |
| tipo_saida | VARCHAR(4) | não |  |
| idioma | VARCHAR(5) | não |  |
| usar_logo | BOOLEAN | não |  |
| classificacao | VARCHAR(12) | não |  |
| classe_id | INTEGER | sim | → doc_classes.id |
| corpo | TEXT | não |  |
| variaveis | JSON | não |  |
| revisao | INTEGER | não |  |
| revisao_aprovada | INTEGER | sim |  |
| estado | VARCHAR(14) | não |  |
| criado_por | INTEGER | não | → usuarios.id |
| enviado_por | INTEGER | sim | → usuarios.id |
| aprovado_por | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| observacao | TEXT | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## doc_signatarios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| envelope_id | INTEGER | não | → doc_envelopes.id |
| ordem | INTEGER | não |  |
| nome | VARCHAR(150) | não |  |
| email | VARCHAR(160) | não |  |
| cpf | VARCHAR(11) | sim |  |
| papel | VARCHAR(20) | não |  |
| canal | VARCHAR(8) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| token_hash | VARCHAR(64) | sim | único |
| estado | VARCHAR(10) | não |  |
| data | DATETIME | sim |  |
| ip | VARCHAR(45) | sim |  |
| user_agent | VARCHAR(255) | sim |  |
| hash_documento | VARCHAR(64) | sim |  |
| metodo | VARCHAR(16) | sim |  |
| certificado | JSON | sim |  |
| assinatura_cms | TEXT | sim |  |
| motivo_recusa | TEXT | sim |  |

Únicos compostos: (token_hash)

## doc_textos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| versao_id | INTEGER | não | único → doc_versoes.id |
| documento_id | INTEGER | não | → doc_documentos.id |
| categoria_motivo | VARCHAR(20) | não |  |
| texto | TEXT | não |  |
| paginas | INTEGER | sim |  |
| extraido_em | DATETIME | não |  |

Únicos compostos: (versao_id)

## doc_trilha

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| recurso | VARCHAR(12) | não |  |
| documento_id | INTEGER | sim |  |
| referencia | VARCHAR(160) | não |  |
| operacao | VARCHAR(30) | não |  |
| versao | INTEGER | sim |  |
| download | BOOLEAN | não |  |
| resultado | VARCHAR(10) | não |  |
| motivo | VARCHAR(255) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| ip_mascarado | VARCHAR(60) | não |  |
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

## eng_alteracoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| contrato_id | INTEGER | não | → eng_contratos.id |
| ambiente_id | INTEGER | não | → eng_ambientes.id |
| data | DATE | não |  |
| responsavel_id | INTEGER | não | → usuarios.id |
| perfil | VARCHAR(12) | não |  |
| categoria | VARCHAR(22) | não |  |
| responsabilidade | VARCHAR(12) | não |  |
| descricao | TEXT | não |  |
| evidencia | VARCHAR(255) | sim |  |
| versao_anterior | VARCHAR(20) | não |  |
| versao_nova | VARCHAR(20) | não |  |
| impacto | TEXT | sim |  |
| estado | VARCHAR(12) | não |  |
| estado_por_id | INTEGER | sim | → usuarios.id |
| estado_em | DATETIME | sim |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## eng_ambiente_eletros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ambiente_id | INTEGER | não | → eng_ambientes.id |
| tipo_eletro_id | INTEGER | não | → eng_tipos_eletro.id |
| modelo | VARCHAR(120) | sim |  |

## eng_ambiente_respostas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ambiente_id | INTEGER | não | → eng_ambientes.id |
| item_id | INTEGER | não | → eng_checklist_itens.id |
| resposta | VARCHAR(3) | sim |  |
| observacao | VARCHAR(255) | sim |  |

Únicos compostos: (ambiente_id, item_id)

## eng_ambientes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → eng_contratos.id |
| ordem | INTEGER | não |  |
| nome | VARCHAR(80) | não |  |
| valor | NUMERIC(15, 2) | sim |  |
| previsao | DATE | sim |  |
| observacao | TEXT | sim |  |
| reaproveitamento | VARCHAR(250) | sim |  |
| apto | BOOLEAN | não |  |
| impedimentos | TEXT | sim |  |
| situacao | VARCHAR(18) | não |  |
| solicitacao_ativa_id | INTEGER | sim |  |
| precisa_revisao | BOOLEAN | não |  |
| motivo_revisao | TEXT | sim |  |
| vistoria_aprovada_em | DATETIME | sim |  |
| medicao_aprovada_em | DATETIME | sim |  |
| passado_em | DATETIME | sim |  |
| passagem_id | INTEGER | sim |  |
| alterado_por_id | INTEGER | sim | → usuarios.id |
| alterado_em | DATETIME | sim |  |

## eng_apontamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| revisao_id | INTEGER | não | → eng_revisoes.id |
| item | VARCHAR(120) | não |  |
| gravidade | VARCHAR(8) | não |  |
| localizacao | VARCHAR(150) | não |  |
| descricao | TEXT | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| estado | VARCHAR(15) | não |  |
| tratativa | TEXT | sim |  |
| tratado_por_id | INTEGER | sim | → usuarios.id |
| tratado_em | DATETIME | sim |  |
| registrado_por_id | INTEGER | não | → usuarios.id |
| registrado_em | DATETIME | não |  |

## eng_briefings

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| contrato_id | INTEGER | não | → eng_contratos.id |
| numero | INTEGER | não |  |
| estilo | VARCHAR(120) | não |  |
| moradores | TEXT | não |  |
| necessidades | TEXT | não |  |
| restricoes | TEXT | sim |  |
| orcamento_referencia | NUMERIC(15, 2) | sim |  |
| prazo_desejado | DATE | sim |  |
| stakeholders | JSON | não |  |
| status | VARCHAR(11) | não |  |
| aprovado_por_id | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| evidencia_aprovacao | TEXT | sim |  |
| criado_por_id | INTEGER | não | → usuarios.id |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## eng_checklist_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| contexto | VARCHAR(10) | não |  |
| descricao | VARCHAR(200) | não |  |
| ordem | INTEGER | não |  |
| ativo | BOOLEAN | não |  |

## eng_configuracoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| dias_regulares | VARCHAR(20) | não |  |
| capacidade_medicao | INTEGER | não |  |
| capacidade_vistoria | INTEGER | não |  |
| antecedencia_dias_uteis | INTEGER | não |  |
| documentos_visita | VARCHAR(200) | não |  |
| emails_habilitados | BOOLEAN | não |  |
| atualizado_por_id | INTEGER | sim | → usuarios.id |
| atualizado_em | DATETIME | sim |  |

Únicos compostos: (coligada_id)

## eng_contratos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| numero_cadastro | VARCHAR(20) | não |  |
| numero_contrato | VARCHAR(40) | sim |  |
| cliente_id | INTEGER | não | → parceiros.id |
| tipo_venda | VARCHAR(8) | não |  |
| quantidade_ambientes | INTEGER | sim |  |
| consultor_id | INTEGER | não | → usuarios.id |
| projetista_id | INTEGER | sim | → eng_projetistas.id |
| especificador | VARCHAR(120) | sim |  |
| em_obra | BOOLEAN | não |  |
| endereco_montagem | VARCHAR(250) | sim |  |
| responsavel_obra | VARCHAR(120) | sim |  |
| contato_obra | VARCHAR(80) | sim |  |
| reaproveitamento | VARCHAR(250) | sim |  |
| fechamento_outras_lojas | VARCHAR(250) | sim |  |
| espessura_bancada | VARCHAR(40) | sim |  |
| observacao | TEXT | sim |  |
| dossie_id | INTEGER | sim | → cml_dossies.id |
| liberacao_etapas | VARCHAR(10) | sim |  |
| liberacao_em | DATETIME | sim |  |
| situacao_pasta | VARCHAR(12) | não |  |
| criado_por_id | INTEGER | não | → usuarios.id |
| atualizado_por_id | INTEGER | sim | → usuarios.id |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, numero_cadastro)

## eng_desenvolvimentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| contrato_id | INTEGER | não | → eng_contratos.id |
| ambiente_id | INTEGER | não | → eng_ambientes.id |
| briefing_id | INTEGER | não | → eng_briefings.id |
| projetista_id | INTEGER | não | → usuarios.id |
| status | VARCHAR(18) | não |  |
| revisao_atual | INTEGER | não |  |
| aprovada_numero | INTEGER | sim |  |
| aprovada_hash | VARCHAR(64) | sim |  |
| liberado_em | DATETIME | sim |  |
| liberado_por_id | INTEGER | sim | → usuarios.id |
| entregue_em | DATETIME | sim |  |
| aceito_em | DATETIME | sim |  |
| aceite_cliente_nome | VARCHAR(120) | sim |  |
| aceite_evidencia | TEXT | sim |  |
| aceite_registrado_por_id | INTEGER | sim | → usuarios.id |
| ressalvas | JSON | não |  |
| motivo | TEXT | sim |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## eng_desvios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| contrato_id | INTEGER | não | → eng_contratos.id |
| numero | VARCHAR(20) | não |  |
| tipo | VARCHAR(26) | não |  |
| motivo | TEXT | não |  |
| justificativa | TEXT | não |  |
| prioridade | VARCHAR(8) | não |  |
| prazo_normal | DATE | sim |  |
| prazo_especial | DATE | sim |  |
| dias_antecipados | INTEGER | sim |  |
| ambientes_afetados | TEXT | sim |  |
| etapa_afetada | VARCHAR(14) | não |  |
| impacto_agenda | TEXT | sim |  |
| fila_ultrapassada | INTEGER | não |  |
| impacto_avaliado | BOOLEAN | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| estado | VARCHAR(12) | não |  |
| cumpriu_prazo | BOOLEAN | sim |  |
| concluido_em | DATETIME | sim |  |
| criado_por_id | INTEGER | não | → usuarios.id |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## eng_documentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → eng_contratos.id |
| categoria | VARCHAR(20) | não |  |
| nome | VARCHAR(200) | não |  |
| tipo | VARCHAR(80) | não |  |
| tamanho | INTEGER | não |  |
| sha256 | VARCHAR(64) | não |  |
| conteudo | BLOB | não |  |
| enviado_por_id | INTEGER | não | → usuarios.id |
| enviado_em | DATETIME | não |  |
| validacao | VARCHAR(10) | não |  |
| validado_por_id | INTEGER | sim | → usuarios.id |
| validado_em | DATETIME | sim |  |
| observacao_validacao | VARCHAR(255) | sim |  |

## eng_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → eng_contratos.id |
| data | DATETIME | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| perfil | VARCHAR(12) | sim |  |
| entidade | VARCHAR(20) | não |  |
| entidade_id | INTEGER | sim |  |
| acao | VARCHAR(40) | não |  |
| detalhe | TEXT | sim |  |

## eng_execucao_arquivos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| execucao_id | INTEGER | não | → eng_execucoes.id |
| tipo | VARCHAR(8) | não |  |
| item_id | INTEGER | sim | → eng_checklist_itens.id |
| nome | VARCHAR(200) | não |  |
| mime | VARCHAR(80) | não |  |
| tamanho | INTEGER | não |  |
| sha256 | VARCHAR(64) | não |  |
| conteudo | BLOB | não |  |
| enviado_em | DATETIME | não |  |

## eng_execucao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| execucao_id | INTEGER | não | → eng_execucoes.id |
| item_id | INTEGER | não | → eng_checklist_itens.id |
| resposta | VARCHAR(3) | sim |  |
| observacao | VARCHAR(255) | sim |  |
| motivo_reprovacao | VARCHAR(255) | sim |  |

## eng_execucoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| solicitacao_id | INTEGER | não | → eng_solicitacoes.id |
| ambiente_id | INTEGER | não | → eng_ambientes.id |
| etapa | VARCHAR(10) | não |  |
| conferente_id | INTEGER | não | → usuarios.id |
| resultado | VARCHAR(14) | sim |  |
| motivo_nao_realizado | TEXT | sim |  |
| pendencias | TEXT | sim |  |
| pendencia_impeditiva | BOOLEAN | não |  |
| observacao | TEXT | sim |  |
| acesso_tipo | VARCHAR(20) | sim |  |
| acesso_pavimento | VARCHAR(20) | sim |  |
| acesso_elevador | BOOLEAN | sim |  |
| acesso_escada | BOOLEAN | sim |  |
| acesso_porta_largura_mm | INTEGER | sim |  |
| acesso_observacao | VARCHAR(255) | sim |  |
| finalizado_em | DATETIME | sim |  |
| atualizado_em | DATETIME | não |  |
| versao | INTEGER | não |  |

Únicos compostos: (solicitacao_id, ambiente_id)

## eng_liberacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| contrato_id | INTEGER | não | → eng_contratos.id |
| numero | VARCHAR(20) | não |  |
| aprovados | TEXT | não |  |
| pendentes | TEXT | não |  |
| justificativa | TEXT | não |  |
| estado | VARCHAR(18) | não |  |
| desvio_id | INTEGER | sim | → eng_desvios.id |
| solicitante_id | INTEGER | não | → usuarios.id |
| decisao_por_id | INTEGER | sim | → usuarios.id |
| decisao_em | DATETIME | sim |  |
| parecer | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## eng_medidas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| execucao_id | INTEGER | não | → eng_execucoes.id |
| item_id | INTEGER | sim | → eng_checklist_itens.id |
| ordem | INTEGER | não |  |
| titulo | VARCHAR(80) | não |  |
| valor_mm | NUMERIC(10, 1) | não |  |

## eng_passagem_ambientes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| passagem_id | INTEGER | não | → eng_passagens.id |
| ambiente_id | INTEGER | não | → eng_ambientes.id |

Únicos compostos: (passagem_id, ambiente_id)

## eng_passagens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| contrato_id | INTEGER | não | → eng_contratos.id |
| numero | VARCHAR(20) | não |  |
| tipo | VARCHAR(8) | não |  |
| estado | VARCHAR(18) | não |  |
| data_agendada | DATE | sim |  |
| observacao | TEXT | sim |  |
| justificativa | TEXT | sim |  |
| desvio_id | INTEGER | sim | → eng_desvios.id |
| solicitante_id | INTEGER | não | → usuarios.id |
| decisao_por_id | INTEGER | sim | → usuarios.id |
| decisao_em | DATETIME | sim |  |
| parecer | TEXT | sim |  |
| realizada_em | DATETIME | sim |  |
| realizada_por_id | INTEGER | sim | → usuarios.id |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## eng_pendencias_tecnicas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| desenvolvimento_id | INTEGER | não | → eng_desenvolvimentos.id |
| descricao | TEXT | não |  |
| prazo | DATE | não |  |
| critica | BOOLEAN | não |  |
| estado | VARCHAR(9) | não |  |
| evidencia | TEXT | sim |  |
| registrada_por_id | INTEGER | não | → usuarios.id |
| registrada_em | DATETIME | não |  |
| resolvida_por_id | INTEGER | sim | → usuarios.id |
| resolvida_em | DATETIME | sim |  |

## eng_projetistas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| nome | VARCHAR(120) | não |  |
| email | VARCHAR(160) | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## eng_reaberturas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ambiente_id | INTEGER | não | → eng_ambientes.id |
| tipo | VARCHAR(22) | não |  |
| motivo | TEXT | não |  |
| situacao_anterior | VARCHAR(18) | não |  |
| vistoria_aprovada_em | DATETIME | sim |  |
| medicao_aprovada_em | DATETIME | sim |  |
| reaberto_por_id | INTEGER | não | → usuarios.id |
| reaberto_em | DATETIME | não |  |

## eng_reagendamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| solicitacao_id | INTEGER | não | → eng_solicitacoes.id |
| categoria | VARCHAR(28) | não |  |
| motivo | TEXT | não |  |
| data_anterior | DATE | sim |  |
| hora_anterior | TIME | sim |  |
| nova_data | DATE | não |  |
| nova_hora | TIME | não |  |
| conferente_id | INTEGER | sim | → usuarios.id |
| situacao | VARCHAR(18) | não |  |
| proposto_por_id | INTEGER | não | → usuarios.id |
| proposto_em | DATETIME | não |  |
| decidido_por_id | INTEGER | sim | → usuarios.id |
| decidido_em | DATETIME | sim |  |

## eng_revisoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| desenvolvimento_id | INTEGER | não | → eng_desenvolvimentos.id |
| numero | INTEGER | não |  |
| versao_descritivo | VARCHAR(120) | sim |  |
| motivo | TEXT | sim |  |
| documento_nome | VARCHAR(200) | sim |  |
| documento_tipo | VARCHAR(100) | sim |  |
| documento_tamanho | INTEGER | sim |  |
| documento_sha256 | VARCHAR(64) | sim |  |
| documento | BLOB | sim |  |
| itens | JSON | não |  |
| autor_id | INTEGER | não | → usuarios.id |
| status | VARCHAR(10) | não |  |
| submetida_em | DATETIME | sim |  |
| revisor_id | INTEGER | sim | → usuarios.id |
| decidida_em | DATETIME | sim |  |
| parecer | TEXT | sim |  |
| hash_aprovado | VARCHAR(64) | sim |  |

## eng_solicitacao_ambientes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| solicitacao_id | INTEGER | não | → eng_solicitacoes.id |
| ambiente_id | INTEGER | não | → eng_ambientes.id |

Únicos compostos: (solicitacao_id, ambiente_id)

## eng_solicitacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| contrato_id | INTEGER | não | → eng_contratos.id |
| numero | VARCHAR(20) | não |  |
| etapa | VARCHAR(10) | não |  |
| etapa_solicitada | VARCHAR(10) | não |  |
| tipo | VARCHAR(10) | não |  |
| estado | VARCHAR(20) | não |  |
| data_desejada | DATE | não |  |
| hora_desejada | TIME | não |  |
| data_confirmada | DATE | sim |  |
| hora_confirmada | TIME | sim |  |
| conferente_id | INTEGER | sim | → usuarios.id |
| excecao_parcial | BOOLEAN | não |  |
| excecao_calendario | BOOLEAN | não |  |
| excecao_antecedencia | BOOLEAN | não |  |
| justificativa | TEXT | sim |  |
| desvio_id | INTEGER | sim |  |
| decisao_por_id | INTEGER | sim | → usuarios.id |
| decisao_em | DATETIME | sim |  |
| parecer | TEXT | sim |  |
| origem_id | INTEGER | sim | → eng_solicitacoes.id |
| reagendamentos | INTEGER | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| confirmada_por_id | INTEGER | sim | → usuarios.id |
| iniciada_em | DATETIME | sim |  |
| concluida_em | DATETIME | sim |  |
| motivo_cancelamento | TEXT | sim |  |
| observacao | TEXT | sim |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## eng_tipos_eletro

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| nome | VARCHAR(80) | não |  |
| ativo | BOOLEAN | não |  |

Únicos compostos: (coligada_id, nome)

## est_ajuste_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ajuste_id | INTEGER | não | → est_ajustes.id |
| produto_id | INTEGER | não | → produtos.id |
| lote_id | INTEGER | sim | → est_lotes.id |
| endereco_id | INTEGER | sim | → est_enderecos.id |
| qtd_sistema | NUMERIC(15, 4) | não |  |
| qtd_aceita | NUMERIC(15, 4) | não |  |
| diferenca | NUMERIC(15, 4) | não |  |
| custo_unitario | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| conta_contabil_id | INTEGER | sim | → plano_contas.id |

## est_ajustes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| inventario_id | INTEGER | sim | → est_inventarios.id |
| local_id | INTEGER | não | → locais_estoque.id |
| competencia_contabil | DATE | não |  |
| motivo | VARCHAR(255) | não |  |
| status | VARCHAR(12) | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| decidido_em | DATETIME | sim |  |
| parecer | VARCHAR(255) | sim |  |
| valor_total | NUMERIC(15, 2) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## est_conferencia_contagens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| item_id | INTEGER | não | → est_conferencia_itens.id |
| operador_id | INTEGER | não | → usuarios.id |
| quantidade | NUMERIC(15, 4) | não |  |
| data | DATETIME | não |  |
| foto | VARCHAR(255) | sim |  |

## est_conferencia_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| conferencia_id | INTEGER | não | → est_conferencias.id |
| documento_item_id | INTEGER | sim |  |
| produto_id | INTEGER | não | → produtos.id |
| qtd_documental | NUMERIC(15, 4) | não |  |
| qtd_contada | NUMERIC(15, 4) | sim |  |
| lote_documental | VARCHAR(40) | sim |  |
| lote_verificado | VARCHAR(40) | sim |  |
| serie_verificada | TEXT | sim |  |
| dano_identificado | VARCHAR(255) | sim |  |
| status | VARCHAR(12) | não |  |

## est_conferencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| documento_tipo | VARCHAR(20) | não |  |
| documento_id | INTEGER | não |  |
| documento_ref | VARCHAR(80) | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| status | VARCHAR(22) | não |  |
| justificativa | VARCHAR(500) | sim |  |
| comprovante | VARCHAR(255) | sim |  |
| finalizada_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## est_consignacao_config

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | único → coligadas.id |
| tipo_remessa_id | INTEGER | sim | → tipos_movimento.id |
| tipo_retorno_id | INTEGER | sim | → tipos_movimento.id |
| tipo_venda_id | INTEGER | sim | → tipos_movimento.id |
| tipo_entrada_id | INTEGER | sim | → tipos_movimento.id |
| tipo_devolucao_id | INTEGER | sim | → tipos_movimento.id |
| tipo_compra_id | INTEGER | sim | → tipos_movimento.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id)

## est_consignacao_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| consignacao_id | INTEGER | não | → est_consignacoes.id |
| item_id | INTEGER | sim | → est_consignacao_itens.id |
| operacao | VARCHAR(10) | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| movimento_id | INTEGER | sim | → movimentos.id |
| usuario_id | INTEGER | sim | → usuarios.id |
| em | DATETIME | não |  |
| observacao | VARCHAR(255) | sim |  |

## est_consignacao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| consignacao_id | INTEGER | não | → est_consignacoes.id |
| produto_id | INTEGER | não | → produtos.id |
| quantidade | NUMERIC(15, 4) | não |  |
| preco_unitario | NUMERIC(15, 4) | não |  |
| custo_unitario | NUMERIC(15, 4) | não |  |
| quantidade_devolvida | NUMERIC(15, 4) | não |  |
| quantidade_faturada | NUMERIC(15, 4) | não |  |

## est_consignacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| tipo | VARCHAR(8) | não |  |
| parceiro_id | INTEGER | não | → parceiros.id |
| local_id | INTEGER | não | → locais_estoque.id |
| status | VARCHAR(10) | não |  |
| data | DATE | não |  |
| prazo | DATE | sim |  |
| condicao_pagamento_id | INTEGER | sim | → condicoes_pagamento.id |
| observacao | VARCHAR(500) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, numero)

## est_criterios_inspecao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| plano_id | INTEGER | não | → est_planos_inspecao.id |
| criterio | VARCHAR(80) | não |  |
| unidade | VARCHAR(10) | sim |  |
| minimo | NUMERIC(15, 4) | sim |  |
| maximo | NUMERIC(15, 4) | sim |  |

## est_enderecos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| local_id | INTEGER | não | → locais_estoque.id |
| codigo | VARCHAR(30) | não |  |
| zona | VARCHAR(20) | não |  |
| rua | VARCHAR(5) | não |  |
| modulo | VARCHAR(5) | não |  |
| nivel | VARCHAR(5) | não |  |
| posicao | VARCHAR(5) | não |  |
| tipo | VARCHAR(12) | não |  |
| capacidade_peso | NUMERIC(15, 4) | não |  |
| capacidade_volume | NUMERIC(15, 6) | não |  |
| bloqueado | BOOLEAN | não |  |
| motivo_bloqueio | VARCHAR(255) | sim |  |
| estrategia_putaway | VARCHAR(14) | não |  |
| produto_fixo_id | INTEGER | sim | → produtos.id |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (local_id, codigo)

## est_ensaios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| inspecao_id | INTEGER | não | → est_inspecoes.id |
| criterio | VARCHAR(80) | não |  |
| minimo | NUMERIC(15, 4) | sim |  |
| maximo | NUMERIC(15, 4) | sim |  |
| valor_medido | NUMERIC(15, 4) | sim |  |
| resultado | VARCHAR(4) | sim |  |

## est_entrada_linhas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| entrada_id | INTEGER | não | → est_entradas.id |
| produto_id | INTEGER | não | → produtos.id |
| recebimento_item_id | INTEGER | sim |  |
| quantidade | NUMERIC(15, 4) | não |  |
| custo_unitario | NUMERIC(15, 4) | não |  |
| lote | VARCHAR(40) | sim |  |
| data_fabricacao | DATE | sim |  |
| data_validade | DATE | sim |  |
| series | TEXT | sim |  |
| endereco_id | INTEGER | sim | → est_enderecos.id |
| lote_id | INTEGER | sim | → est_lotes.id |

## est_entradas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| tipo_entrada | VARCHAR(20) | não |  |
| fornecedor_id | INTEGER | sim | → parceiros.id |
| recebimento_id | INTEGER | sim |  |
| documento_origem | VARCHAR(60) | sim |  |
| data | DATE | não |  |
| local_id | INTEGER | não | → locais_estoque.id |
| status | VARCHAR(14) | não |  |
| conferencia_id | INTEGER | sim | → est_conferencias.id |
| usuario_id | INTEGER | sim | → usuarios.id |
| anexos | VARCHAR(500) | sim |  |
| observacao | VARCHAR(500) | sim |  |
| armazenada_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## est_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| documento_tipo | VARCHAR(20) | não |  |
| documento_id | INTEGER | não |  |
| filial_id | INTEGER | sim | → filiais.id |
| acao | VARCHAR(40) | não |  |
| descricao | VARCHAR(500) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| data_hora | DATETIME | não |  |

## est_eventos_serie

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| serie_id | INTEGER | não | → est_series.id |
| evento | VARCHAR(30) | não |  |
| documento | VARCHAR(60) | sim |  |
| data | DATETIME | não |  |
| local_id | INTEGER | sim | → locais_estoque.id |
| usuario_id | INTEGER | sim | → usuarios.id |

## est_expedicao_ocorrencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| expedicao_id | INTEGER | não | → est_expedicoes.id |
| data | DATETIME | não |  |
| tipo | VARCHAR(14) | não |  |
| descricao | VARCHAR(255) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |

## est_expedicao_volumes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| expedicao_id | INTEGER | não | → est_expedicoes.id |
| id_volume | VARCHAR(30) | não |  |
| tipo_caixa | VARCHAR(30) | não |  |
| peso | NUMERIC(15, 4) | não |  |
| altura | NUMERIC(10, 2) | não |  |
| largura | NUMERIC(10, 2) | não |  |
| comprimento | NUMERIC(10, 2) | não |  |

## est_expedicoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| separacao_id | INTEGER | não | único → est_separacoes.id |
| movimento_id | INTEGER | sim | → movimentos.id |
| romaneio | VARCHAR(20) | sim |  |
| embalagem | VARCHAR(60) | sim |  |
| transportadora_id | INTEGER | sim | → parceiros.id |
| etiqueta_transporte | VARCHAR(40) | sim |  |
| codigo_rastreio | VARCHAR(40) | sim |  |
| rota_id | INTEGER | sim | → log_rotas.id |
| previsao_entrega | DATE | sim |  |
| peso_bruto | NUMERIC(15, 4) | não |  |
| peso_liquido | NUMERIC(15, 4) | não |  |
| cubagem | NUMERIC(15, 6) | não |  |
| comprovante_conferencia | VARCHAR(255) | sim |  |
| status | VARCHAR(12) | não |  |
| expedida_em | DATETIME | sim |  |
| entregue_em | DATETIME | sim |  |
| recebedor | VARCHAR(80) | sim |  |
| comprovante_entrega | VARCHAR(255) | sim |  |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (separacao_id)

## est_inspecoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| plano_id | INTEGER | sim | → est_planos_inspecao.id |
| lote_id | INTEGER | não | → est_lotes.id |
| entrada_id | INTEGER | sim | → est_entradas.id |
| recebimento_ref | VARCHAR(60) | sim |  |
| quantidade_lote | NUMERIC(15, 4) | não |  |
| amostra | NUMERIC(15, 4) | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| status | VARCHAR(20) | não |  |
| nao_conformidade | VARCHAR(500) | sim |  |
| resultado_medicao | VARCHAR(10) | sim |  |
| decidido_em | DATETIME | sim |  |
| decidido_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## est_inspecoes_retorno

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| filial_id | INTEGER | não | → filiais.id |
| local_id | INTEGER | não | → locais_estoque.id |
| produto_id | INTEGER | não | → produtos.id |
| quantidade | NUMERIC(15, 4) | não |  |
| movimento_id | INTEGER | não | → movimentos.id |
| parceiro_id | INTEGER | sim | → parceiros.id |
| motivo_devolucao | TEXT | sim |  |
| estado | VARCHAR(10) | não |  |
| laudo | TEXT | sim |  |
| inspetor_id | INTEGER | sim | → usuarios.id |
| decidido_em | DATETIME | sim |  |
| criado_em | DATETIME | não |  |

## est_inventario_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| inventario_id | INTEGER | não | → est_inventarios.id |
| endereco_id | INTEGER | sim | → est_enderecos.id |
| produto_id | INTEGER | não | → produtos.id |
| lote_id | INTEGER | sim | → est_lotes.id |
| qtd_sistema | NUMERIC(15, 4) | não |  |
| contagem_1 | NUMERIC(15, 4) | sim |  |
| operador_1_id | INTEGER | sim | → usuarios.id |
| contagem_2 | NUMERIC(15, 4) | sim |  |
| operador_2_id | INTEGER | sim | → usuarios.id |
| requer_recontagem | BOOLEAN | não |  |
| qtd_final | NUMERIC(15, 4) | sim |  |

## est_inventarios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| tipo | VARCHAR(10) | não |  |
| plano_contagem | VARCHAR(120) | não |  |
| data | DATE | não |  |
| local_id | INTEGER | não | → locais_estoque.id |
| areas_incluidas | VARCHAR(200) | sim |  |
| produtos_incluidos | VARCHAR(500) | sim |  |
| tolerancia_percentual | NUMERIC(5, 2) | não |  |
| status | VARCHAR(14) | não |  |
| ajuste_id | INTEGER | sim |  |
| acuracidade | NUMERIC(7, 2) | sim |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## est_lotes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| produto_id | INTEGER | não | → produtos.id |
| numero | VARCHAR(40) | não |  |
| data_fabricacao | DATE | sim |  |
| data_validade | DATE | sim |  |
| fornecedor_id | INTEGER | sim | → parceiros.id |
| nf_origem | VARCHAR(20) | sim |  |
| recebimento_id | INTEGER | sim |  |
| documento_origem | VARCHAR(60) | sim |  |
| controle_qualidade | BOOLEAN | não |  |
| status | VARCHAR(12) | não |  |
| motivo_bloqueio | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (produto_id, numero)

## est_parametros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | PK → coligadas.id |
| conta_estoque_id | INTEGER | sim | → plano_contas.id |
| conta_perdas_id | INTEGER | sim | → plano_contas.id |
| conta_sobras_id | INTEGER | sim | → plano_contas.id |
| conta_transito_id | INTEGER | sim | → plano_contas.id |
| conta_reavaliacao_id | INTEGER | sim | → plano_contas.id |
| conta_consumo_id | INTEGER | sim | → plano_contas.id |
| tolerancia_inventario | NUMERIC(5, 2) | não |  |
| dias_alerta_validade | INTEGER | não |  |
| dias_reserva_padrao | INTEGER | não |  |

## est_planos_inspecao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| descricao | VARCHAR(120) | não |  |
| amostra_percentual | NUMERIC(5, 2) | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## est_posicoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| produto_id | INTEGER | não | → produtos.id |
| local_id | INTEGER | não | → locais_estoque.id |
| endereco_id | INTEGER | sim | → est_enderecos.id |
| lote_id | INTEGER | sim | → est_lotes.id |
| quantidade | NUMERIC(15, 4) | não |  |

## est_produtos_wms

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| produto_id | INTEGER | não | PK → produtos.id |
| controla_lote | BOOLEAN | não |  |
| controla_validade | BOOLEAN | não |  |
| controla_serie | BOOLEAN | não |  |
| exige_inspecao | BOOLEAN | não |  |
| plano_inspecao_id | INTEGER | sim | → est_planos_inspecao.id |
| volume_unitario | NUMERIC(15, 6) | não |  |
| dias_garantia | INTEGER | não |  |

## est_rastreio

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| data | DATETIME | não |  |
| produto_id | INTEGER | não | → produtos.id |
| local_id | INTEGER | não | → locais_estoque.id |
| endereco_id | INTEGER | sim | → est_enderecos.id |
| lote_id | INTEGER | sim | → est_lotes.id |
| serie_id | INTEGER | sim | → est_series.id |
| sentido | VARCHAR(1) | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| documento_tipo | VARCHAR(20) | não |  |
| documento_id | INTEGER | sim |  |
| documento_item | INTEGER | sim |  |
| documento_ref | VARCHAR(80) | sim |  |
| parceiro_id | INTEGER | sim | → parceiros.id |
| estornado | BOOLEAN | não |  |

## est_reavaliacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| produto_id | INTEGER | não | → produtos.id |
| local_id | INTEGER | não | → locais_estoque.id |
| metodo_custeio | VARCHAR(20) | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| custo_medio_anterior | NUMERIC(15, 4) | não |  |
| custo_recalculado | NUMERIC(15, 4) | não |  |
| valor_diferenca | NUMERIC(15, 2) | não |  |
| conta_contrapartida_id | INTEGER | sim | → plano_contas.id |
| competencia | DATE | não |  |
| motivo | VARCHAR(255) | não |  |
| status | VARCHAR(12) | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| decidido_em | DATETIME | sim |  |
| parecer | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## est_reposicao_parametros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| produto_id | INTEGER | não | → produtos.id |
| local_id | INTEGER | não | → locais_estoque.id |
| estoque_minimo | NUMERIC(15, 4) | não |  |
| estoque_maximo | NUMERIC(15, 4) | não |  |
| estoque_seguranca | NUMERIC(15, 4) | não |  |
| ponto_pedido | NUMERIC(15, 4) | sim |  |
| lead_time_dias | INTEGER | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (local_id, produto_id)

## est_reposicao_sugestoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| parametro_id | INTEGER | não | → est_reposicao_parametros.id |
| produto_id | INTEGER | não | → produtos.id |
| local_id | INTEGER | não | → locais_estoque.id |
| data | DATE | não |  |
| disponivel | NUMERIC(15, 4) | não |  |
| pendente | NUMERIC(15, 4) | não |  |
| demanda_prevista | NUMERIC(15, 4) | não |  |
| ponto_pedido | NUMERIC(15, 4) | não |  |
| necessidade | NUMERIC(15, 4) | não |  |
| qtd_sugerida | NUMERIC(15, 4) | não |  |
| status | VARCHAR(12) | não |  |
| requisicao_id | INTEGER | sim | → requisicoes.id |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## est_requisicao_linhas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| requisicao_id | INTEGER | não | → est_requisicoes.id |
| produto_id | INTEGER | não | → produtos.id |
| quantidade | NUMERIC(15, 4) | não |  |
| lote_id | INTEGER | sim | → est_lotes.id |
| custo_unitario | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |

## est_requisicoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| data | DATE | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| destino | VARCHAR(80) | não |  |
| local_id | INTEGER | não | → locais_estoque.id |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| conta_despesa_id | INTEGER | sim | → plano_contas.id |
| responsavel_retirada | VARCHAR(80) | sim |  |
| ordem_producao | VARCHAR(30) | sim |  |
| reserva_id | INTEGER | sim | → est_reservas.id |
| status | VARCHAR(12) | não |  |
| aprovador_id | INTEGER | sim | → usuarios.id |
| atendida_em | DATETIME | sim |  |
| valor_total | NUMERIC(15, 2) | não |  |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## est_reserva_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| reserva_id | INTEGER | não | → est_reservas.id |
| produto_id | INTEGER | não | → produtos.id |
| lote_id | INTEGER | sim | → est_lotes.id |
| quantidade | NUMERIC(15, 4) | não |  |
| quantidade_solicitada | NUMERIC(15, 4) | não |  |
| quantidade_consumida | NUMERIC(15, 4) | não |  |
| data_expiracao | DATE | sim |  |
| status | VARCHAR(12) | não |  |

## est_reservas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| origem_tipo | VARCHAR(20) | não |  |
| movimento_id | INTEGER | sim | → movimentos.id |
| documento_id | INTEGER | sim |  |
| documento_ref | VARCHAR(80) | sim |  |
| parceiro_id | INTEGER | sim | → parceiros.id |
| local_id | INTEGER | não | → locais_estoque.id |
| prioridade | INTEGER | não |  |
| data_expiracao | DATE | sim |  |
| liberacao_automatica | BOOLEAN | não |  |
| parcial | BOOLEAN | não |  |
| status | VARCHAR(12) | não |  |
| motivo | VARCHAR(255) | sim |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| encerrada_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## est_separacao_linhas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| separacao_id | INTEGER | não | → est_separacoes.id |
| produto_id | INTEGER | não | → produtos.id |
| endereco_id | INTEGER | sim | → est_enderecos.id |
| lote_id | INTEGER | sim | → est_lotes.id |
| quantidade_solicitada | NUMERIC(15, 4) | não |  |
| quantidade_separada | NUMERIC(15, 4) | não |  |
| endereco_coletado_id | INTEGER | sim | → est_enderecos.id |
| lote_coletado_id | INTEGER | sim | → est_lotes.id |
| motivo_falta | VARCHAR(255) | sim |  |

## est_separacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| origem_tipo | VARCHAR(20) | não |  |
| movimento_id | INTEGER | sim | → movimentos.id |
| reserva_id | INTEGER | sim | → est_reservas.id |
| documento_ref | VARCHAR(80) | sim |  |
| parceiro_id | INTEGER | sim | → parceiros.id |
| local_id | INTEGER | não | → locais_estoque.id |
| prioridade | INTEGER | não |  |
| operador_id | INTEGER | sim | → usuarios.id |
| status | VARCHAR(14) | não |  |
| inicio | DATETIME | sim |  |
| fim | DATETIME | sim |  |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## est_series

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| produto_id | INTEGER | não | → produtos.id |
| numero | VARCHAR(60) | não |  |
| lote_id | INTEGER | sim | → est_lotes.id |
| fornecedor_id | INTEGER | sim | → parceiros.id |
| nf_compra | VARCHAR(20) | sim |  |
| cliente_id | INTEGER | sim | → parceiros.id |
| garantia_inicio | DATE | sim |  |
| garantia_fim | DATE | sim |  |
| situacao | VARCHAR(12) | não |  |
| local_id | INTEGER | sim | → locais_estoque.id |
| endereco_id | INTEGER | sim | → est_enderecos.id |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (produto_id, numero)

## est_transferencia_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| transferencia_id | INTEGER | não | → est_transferencias.id |
| produto_id | INTEGER | não | → produtos.id |
| lote_id | INTEGER | sim | → est_lotes.id |
| quantidade | NUMERIC(15, 4) | não |  |
| quantidade_recebida | NUMERIC(15, 4) | sim |  |
| custo_unitario | NUMERIC(15, 4) | não |  |

## est_transferencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| numero | INTEGER | não |  |
| filial_origem_id | INTEGER | não | → filiais.id |
| local_origem_id | INTEGER | não | → locais_estoque.id |
| filial_destino_id | INTEGER | não | → filiais.id |
| local_destino_id | INTEGER | não | → locais_estoque.id |
| status | VARCHAR(24) | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| autorizador_id | INTEGER | sim | → usuarios.id |
| transportadora_id | INTEGER | sim | → parceiros.id |
| rota_id | INTEGER | sim | → log_rotas.id |
| previsao_chegada | DATE | sim |  |
| data_envio | DATE | sim |  |
| data_recebimento | DATE | sim |  |
| conferencia_id | INTEGER | sim | → est_conferencias.id |
| motivo | VARCHAR(255) | sim |  |
| valor_transito | NUMERIC(15, 2) | não |  |
| valor_divergencia | NUMERIC(15, 2) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## est_volume_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| volume_id | INTEGER | não | → est_expedicao_volumes.id |
| produto_id | INTEGER | não | → produtos.id |
| quantidade | NUMERIC(15, 4) | não |  |
| series | TEXT | sim |  |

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

## exp_anexos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| registro_id | INTEGER | não | → exp_registros.id |
| nome | VARCHAR(200) | não |  |
| tipo | VARCHAR(100) | não |  |
| tamanho | INTEGER | não |  |
| sha256 | VARCHAR(64) | não |  |
| conteudo | BLOB | não |  |
| enviado_por_id | INTEGER | não | → usuarios.id |
| enviado_em | DATETIME | não |  |

## exp_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| registro_id | INTEGER | não | → exp_registros.id |
| em | DATETIME | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| acao | VARCHAR(40) | não |  |
| de | VARCHAR(24) | sim |  |
| para | VARCHAR(24) | sim |  |
| detalhe | TEXT | sim |  |

## exp_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| registro_id | INTEGER | não | → exp_registros.id |
| grade | VARCHAR(30) | não |  |
| dados | JSON | não |  |
| criado_por_id | INTEGER | não | → usuarios.id |
| criado_em | DATETIME | não |  |

## exp_registros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| tipo | VARCHAR(30) | não |  |
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | sim | → filiais.id |
| numero | VARCHAR(24) | não |  |
| titulo | VARCHAR(200) | não |  |
| estado | VARCHAR(24) | não |  |
| dados | JSON | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| criado_por_id | INTEGER | não | → usuarios.id |
| versao | INTEGER | não |  |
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
| adiantamento_13 | BOOLEAN | não |  |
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

## fin_excecoes_credito

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| parceiro_id | INTEGER | não | → parceiros.id |
| valor | NUMERIC(15, 2) | não |  |
| validade | DATE | não |  |
| motivo | TEXT | não |  |
| estado | VARCHAR(9) | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| decidido_por_id | INTEGER | sim | → usuarios.id |
| usada_em | DATETIME | sim |  |
| criada_em | DATETIME | não |  |

## fin_solicitacoes_limite

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| parceiro_id | INTEGER | não | → parceiros.id |
| limite_atual | NUMERIC(15, 2) | não |  |
| limite_novo | NUMERIC(15, 2) | não |  |
| justificativa | TEXT | não |  |
| estado | VARCHAR(9) | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| decidido_por_id | INTEGER | sim | → usuarios.id |
| parecer | TEXT | sim |  |
| criada_em | DATETIME | não |  |
| decidida_em | DATETIME | sim |  |

## fin_titulo_bloqueios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| titulo_id | INTEGER | não | → titulos.id |
| motivo | TEXT | não |  |
| bloqueado_por_id | INTEGER | não | → usuarios.id |
| bloqueado_em | DATETIME | não |  |
| liberado_por_id | INTEGER | sim | → usuarios.id |
| liberado_em | DATETIME | sim |  |
| justificativa_liberacao | TEXT | sim |  |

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

Únicos compostos: (chave); (filial_id, serie, numero)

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

Únicos compostos: (chave); (filial_id, serie, numero_dps)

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

## fis_regras_escopo

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| regra_id | INTEGER | não | único → regras_fiscais.id |
| codigo | VARCHAR(30) | não |  |
| filial_id | INTEGER | sim | → filiais.id |
| uf_origem | VARCHAR(2) | sim |  |
| crt | INTEGER | sim |  |
| vigencia_inicio | DATE | não |  |
| vigencia_fim | DATE | sim |  |
| estado | VARCHAR(9) | não |  |
| casos_teste | JSON | não |  |
| resultado_testes | JSON | sim |  |
| publicada_por_id | INTEGER | sim | → usuarios.id |
| publicada_em | DATETIME | sim |  |

Únicos compostos: (regra_id)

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

## fis_regras_versoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| regra_id | INTEGER | não | → regras_fiscais.id |
| numero | INTEGER | não |  |
| valores | JSON | não |  |
| alterada_por_id | INTEGER | sim | → usuarios.id |
| alterada_em | DATETIME | não |  |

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

## fis_rejeicoes_nfe

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| movimento_id | INTEGER | não | → movimentos.id |
| filial_id | INTEGER | não | → filiais.id |
| cstat | VARCHAR(5) | sim |  |
| motivo | TEXT | sim |  |
| hash_xml | VARCHAR(64) | não |  |
| em | DATETIME | não |  |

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
| nivel_salarial | VARCHAR(10) | sim |  |
| sindicato_id | INTEGER | sim | → rh_sindicatos.id |
| parceiro_id | INTEGER | sim | → parceiros.id |
| email | VARCHAR(160) | sim |  |
| telefone | VARCHAR(30) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, matricula); (cpf)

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

## int_compromissos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| uuid | VARCHAR(36) | não | único |
| coligada_id | INTEGER | não | → coligadas.id |
| dossie_id | INTEGER | não | → cml_dossies.id |
| origem | JSON | não |  |
| tipo | VARCHAR(10) | não |  |
| descricao | TEXT | não |  |
| area_responsavel | VARCHAR(40) | não |  |
| executor_id | INTEGER | sim | → usuarios.id |
| prazo_original | DATETIME | sim |  |
| prazo_vigente | DATETIME | sim |  |
| baselinado | BOOLEAN | não |  |
| regra_cumprimento | VARCHAR(40) | não |  |
| status | VARCHAR(12) | não |  |
| criticidade | VARCHAR(7) | não |  |
| evidencia | VARCHAR(300) | sim |  |
| historico | JSON | não |  |
| criado_em | DATETIME | não |  |
| versao | INTEGER | não |  |

Únicos compostos: (uuid)

## int_configuracoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| regra_id | INTEGER | não | → int_regras_configurador.id |
| produto_base_id | INTEGER | não | → produtos.id |
| escolhas | JSON | não |  |
| validacao | JSON | não |  |
| quantidade_tecnica | NUMERIC(18, 6) | sim |  |
| memoria_calculo | TEXT | sim |  |
| preco | NUMERIC(18, 2) | sim |  |
| custo | NUMERIC(18, 2) | sim |  |
| hash_snapshot | VARCHAR(64) | sim |  |
| estado | VARCHAR(8) | não |  |
| criada_por_id | INTEGER | não | → usuarios.id |
| criada_em | DATETIME | não |  |

## int_dependencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| predecessor_id | INTEGER | não | → int_compromissos.id |
| sucessor_id | INTEGER | não | → int_compromissos.id |
| tipo | VARCHAR(11) | não |  |
| espera_minutos | INTEGER | não |  |
| condicao | VARCHAR(200) | sim |  |
| bloqueante | BOOLEAN | não |  |
| escopo_item | JSON | sim |  |
| criado_por_id | INTEGER | não | → usuarios.id |
| criado_em | DATETIME | não |  |

Únicos compostos: (predecessor_id, sucessor_id)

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

## int_grafo_versoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| dossie_id | INTEGER | não | → cml_dossies.id |
| numero | INTEGER | não |  |
| compromissos | JSON | não |  |
| dependencias | JSON | não |  |
| estado_validacao | VARCHAR(8) | não |  |
| criado_por_id | INTEGER | sim | → usuarios.id |
| criado_em | DATETIME | não |  |

Únicos compostos: (dossie_id, numero)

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

## int_passaportes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| token | VARCHAR(40) | não | único |
| coligada_id | INTEGER | não | → coligadas.id |
| produto_id | INTEGER | não | → produtos.id |
| gtin | VARCHAR(20) | sim |  |
| rastreio | JSON | não |  |
| variante | JSON | não |  |
| documentos | JSON | não |  |
| fornecedor_id | INTEGER | sim | → parceiros.id |
| referencias_comerciais | JSON | não |  |
| servicos | JSON | não |  |
| garantia | JSON | não |  |
| visibilidade | JSON | não |  |
| cliente_id | INTEGER | sim | → parceiros.id |
| criado_em | DATETIME | não |  |

Únicos compostos: (token)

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

## int_promessas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| item_venda | JSON | não |  |
| produto_id | INTEGER | não | → produtos.id |
| local_id | INTEGER | não | → locais_estoque.id |
| quantidade | NUMERIC(18, 6) | não |  |
| uf_entrega | VARCHAR(2) | sim |  |
| com_instalacao | BOOLEAN | não |  |
| calculo | JSON | não |  |
| data_estimada | DATE | sim |  |
| faixa | JSON | não |  |
| alternativas | JSON | não |  |
| data_prometida | DATE | sim |  |
| aprovada_por_id | INTEGER | sim | → usuarios.id |
| versao_promessa | INTEGER | não |  |
| atualizado_em | DATETIME | não |  |
| criado_por_id | INTEGER | não | → usuarios.id |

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

## int_referencias_meta

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| referencia_id | INTEGER | não | único → int_referencias_externas.id |
| tenant_externo | VARCHAR(80) | sim |  |
| empresa_origem_id | INTEGER | sim | → coligadas.id |
| estado | VARCHAR(10) | não |  |
| criterio | VARCHAR(80) | sim |  |
| confianca | NUMERIC(5, 4) | sim |  |
| verificado_por_id | INTEGER | sim | → usuarios.id |
| ultimo_hash | VARCHAR(64) | sim |  |
| motivo | VARCHAR(255) | sim |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (referencia_id)

## int_regras_configurador

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| familia | VARCHAR(14) | não |  |
| versao | INTEGER | não |  |
| marca_id | INTEGER | sim | → cad_marcas.id |
| modelos | JSON | não |  |
| dimensoes | JSON | não |  |
| acabamentos | JSON | não |  |
| acessorios | JSON | não |  |
| acionamentos | JSON | não |  |
| preco_m2 | NUMERIC(15, 2) | não |  |
| custo_m2 | NUMERIC(15, 2) | não |  |
| desperdicio_percentual | NUMERIC(5, 2) | não |  |
| embalagem_m2 | NUMERIC(10, 4) | sim |  |
| estado | VARCHAR(9) | não |  |
| publicada_por_id | INTEGER | sim | → usuarios.id |
| criada_por_id | INTEGER | não | → usuarios.id |
| criada_em | DATETIME | não |  |

Únicos compostos: (coligada_id, familia, versao)

## int_riscos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| uuid | VARCHAR(36) | não | único |
| coligada_id | INTEGER | não | → coligadas.id |
| referencia | JSON | não |  |
| chave_deteccao | VARCHAR(80) | sim |  |
| categoria | VARCHAR(11) | não |  |
| sinais | JSON | não |  |
| severidade | VARCHAR(7) | não |  |
| probabilidade | NUMERIC(5, 4) | sim |  |
| fonte_probabilidade | VARCHAR(200) | sim |  |
| impacto | JSON | não |  |
| confianca | VARCHAR(11) | não |  |
| detectado_em | DATETIME | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| acoes | JSON | não |  |
| status | VARCHAR(9) | não |  |
| motivo_encerramento | TEXT | sim |  |
| versao | INTEGER | não |  |

Únicos compostos: (uuid)

## int_simulacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| uuid | VARCHAR(36) | não | único |
| dossie_id | INTEGER | não | → cml_dossies.id |
| versao_grafo | INTEGER | não |  |
| tipo_mudanca | VARCHAR(10) | não |  |
| alteracoes | JSON | não |  |
| premissas | JSON | não |  |
| resultado | JSON | não |  |
| documentos_atingidos | JSON | não |  |
| restricoes | JSON | não |  |
| qualidade_dados | VARCHAR(11) | não |  |
| revisao | VARCHAR(10) | não |  |
| solicitacao_alteracao | JSON | sim |  |
| criado_por_id | INTEGER | não | → usuarios.id |
| criado_em | DATETIME | não |  |

Únicos compostos: (uuid)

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

## jur_andamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| processo_id | INTEGER | não | → jur_processos.id |
| data | DATE | não |  |
| tipo | VARCHAR(16) | não |  |
| instancia | VARCHAR(10) | não |  |
| descricao | VARCHAR(1000) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |

## jur_audiencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| processo_id | INTEGER | não | → jur_processos.id |
| data_hora | DATETIME | não |  |
| tipo | VARCHAR(12) | não |  |
| local | VARCHAR(200) | sim |  |
| responsavel | VARCHAR(120) | sim |  |
| preposto | VARCHAR(120) | sim |  |
| estado | VARCHAR(11) | não |  |
| resultado | VARCHAR(1000) | sim |  |

## jur_partes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| processo_id | INTEGER | não | → jur_processos.id |
| polo | VARCHAR(8) | não |  |
| nome | VARCHAR(150) | não |  |
| documento | VARCHAR(14) | sim |  |
| parceiro_id | INTEGER | sim | → parceiros.id |
| advogado | VARCHAR(120) | sim |  |

## jur_prazos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| processo_id | INTEGER | não | → jur_processos.id |
| descricao | VARCHAR(200) | não |  |
| data_intimacao | DATE | não |  |
| dias | INTEGER | não |  |
| contagem | VARCHAR(8) | não |  |
| em_dobro | BOOLEAN | não |  |
| inicio_contagem | DATE | não |  |
| vencimento | DATE | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| estado | VARCHAR(8) | não |  |
| cumprido_em | DATE | sim |  |
| protocolo | VARCHAR(60) | sim |  |

## jur_processos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| numero_cnj | VARCHAR(25) | não |  |
| tipo | VARCHAR(14) | não |  |
| polo | VARCHAR(7) | não |  |
| objeto | TEXT | não |  |
| tribunal | VARCHAR(60) | sim |  |
| vara_comarca | VARCHAR(120) | sim |  |
| instancia | VARCHAR(10) | não |  |
| fase | VARCHAR(14) | não |  |
| data_distribuicao | DATE | não |  |
| valor_causa | NUMERIC(15, 2) | não |  |
| valor_estimado_perda | NUMERIC(15, 2) | não |  |
| probabilidade_perda | VARCHAR(8) | não |  |
| valor_provisionado | NUMERIC(15, 2) | não |  |
| conta_despesa_id | INTEGER | sim | → plano_contas.id |
| conta_provisao_id | INTEGER | sim | → plano_contas.id |
| contrato_id | INTEGER | sim | → ctr_contratos.id |
| advogado | VARCHAR(120) | sim |  |
| escritorio | VARCHAR(120) | sim |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| estado | VARCHAR(10) | não |  |
| resultado | VARCHAR(20) | sim |  |
| encerrado_em | DATE | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, numero_cnj)

## jur_procuracoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| tipo | VARCHAR(10) | não |  |
| outorgante | VARCHAR(150) | não |  |
| outorgado_nome | VARCHAR(150) | não |  |
| outorgado_documento | VARCHAR(14) | não |  |
| poderes | TEXT | não |  |
| data_emissao | DATE | não |  |
| validade | DATE | sim |  |
| substabelecimento | BOOLEAN | não |  |
| cartorio | VARCHAR(120) | sim |  |
| arquivo | VARCHAR(500) | sim |  |
| processo_id | INTEGER | sim | → jur_processos.id |
| contrato_id | INTEGER | sim | → ctr_contratos.id |
| estado | VARCHAR(9) | não |  |
| revogada_em | DATE | sim |  |
| motivo_revogacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## jur_provisoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| processo_id | INTEGER | não | → jur_processos.id |
| data | DATE | não |  |
| probabilidade | VARCHAR(8) | não |  |
| valor_estimado | NUMERIC(15, 2) | não |  |
| valor_anterior | NUMERIC(15, 2) | não |  |
| valor_novo | NUMERIC(15, 2) | não |  |
| lancamento_id | INTEGER | sim | → lancamentos_contabeis.id |
| justificativa | VARCHAR(500) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |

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
| origem | VARCHAR(8) | não |  |
| apuracao_id | INTEGER | sim | → rh_apuracoes_ponto.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (funcionario_id, ano, mes, evento_id)

## lgpd_auditorias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(30) | não |  |
| titulo | VARCHAR(180) | não |  |
| normativo | VARCHAR(20) | não |  |
| escopo | TEXT | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| data_inicio | DATE | não |  |
| data_fim | DATE | sim |  |
| testes | JSON | não |  |
| resultado | VARCHAR(30) | sim |  |
| parecer_final | TEXT | sim |  |
| concluida_em | DATETIME | sim |  |
| criado_por | INTEGER | não | → usuarios.id |
| estado | VARCHAR(20) | não |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## lgpd_bases

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| tratamento_id | INTEGER | não | → lgpd_tratamentos.id |
| processo | VARCHAR(180) | não |  |
| finalidade_especifica | TEXT | não |  |
| base_legal | VARCHAR(30) | não |  |
| dados_sensiveis | BOOLEAN | não |  |
| necessidade_dados | TEXT | não |  |
| avaliacao_legitimo_interesse | TEXT | não |  |
| transferencia_internacional | BOOLEAN | não |  |
| paises | VARCHAR(255) | não |  |
| mecanismo_transferencia | VARCHAR(30) | não |  |
| responsavel_validacao_id | INTEGER | sim | → usuarios.id |
| prazo_retencao | VARCHAR(255) | não |  |
| campos | JSON | não |  |
| criado_por | INTEGER | não | → usuarios.id |
| validado_por | INTEGER | sim | → usuarios.id |
| validado_em | DATETIME | sim |  |
| parecer_validacao | TEXT | sim |  |
| estado | VARCHAR(20) | não |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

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

## lgpd_due_diligences

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| terceiro | VARCHAR(180) | não |  |
| cnpj_cpf | VARCHAR(14) | não |  |
| parceiro_id | INTEGER | sim | → parceiros.id |
| tipo_relacao | VARCHAR(25) | não |  |
| beneficiario_final | TEXT | não |  |
| declaracoes | JSON | não |  |
| listas_restricao | JSON | não |  |
| avaliacoes | JSON | não |  |
| score | INTEGER | não |  |
| risco_terceiro | VARCHAR(10) | não |  |
| ressalvas | TEXT | sim |  |
| ciencia_nome | VARCHAR(180) | sim |  |
| ciencia_em | DATETIME | sim |  |
| ciencia_evidencia | VARCHAR(500) | sim |  |
| parecer | TEXT | sim |  |
| decidido_por | INTEGER | sim | → usuarios.id |
| decidido_em | DATETIME | sim |  |
| validade | DATE | sim |  |
| criado_por | INTEGER | não | → usuarios.id |
| estado | VARCHAR(25) | não |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## lgpd_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| entidade | VARCHAR(30) | não |  |
| entidade_id | INTEGER | não |  |
| acao | VARCHAR(30) | não |  |
| estado_anterior | VARCHAR(20) | sim |  |
| estado_posterior | VARCHAR(30) | não |  |
| versao | INTEGER | não |  |
| usuario_id | INTEGER | não | → usuarios.id |
| ocorrido_em | DATETIME | não |  |
| motivo | TEXT | não |  |
| evidencia | VARCHAR(500) | sim |  |

## lgpd_evidencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| entidade | VARCHAR(30) | não |  |
| entidade_id | INTEGER | não |  |
| evento | VARCHAR(160) | não |  |
| nome | VARCHAR(180) | não |  |
| mime | VARCHAR(100) | não |  |
| tamanho | INTEGER | não |  |
| sha256 | VARCHAR(64) | não |  |
| conteudo | BLOB | sim |  |
| responsavel_id | INTEGER | não | → usuarios.id |
| data | DATETIME | não |  |

## lgpd_execucoes_retencao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| regra_id | INTEGER | não | → lgpd_regras_retencao.id |
| modo | VARCHAR(10) | não |  |
| simulacao_id | INTEGER | sim | → lgpd_execucoes_retencao.id |
| candidatos | INTEGER | não |  |
| elegiveis | INTEGER | não |  |
| anonimizados | INTEGER | não |  |
| bloqueados | INTEGER | não |  |
| itens | JSON | não |  |
| hash_log | VARCHAR(64) | não |  |
| motivo | TEXT | não |  |
| executado_por | INTEGER | não | → usuarios.id |
| data | DATETIME | não |  |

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

## lgpd_operadores

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| prestador | VARCHAR(180) | não |  |
| cnpj | VARCHAR(14) | não |  |
| parceiro_id | INTEGER | sim | → parceiros.id |
| tratamento_contratado | TEXT | não |  |
| categoria_dados | TEXT | não |  |
| contrato_dpa | VARCHAR(255) | não |  |
| documento_id | INTEGER | sim |  |
| dpa_vigencia_fim | DATE | sim |  |
| local_armazenamento | VARCHAR(255) | não |  |
| pais | VARCHAR(60) | não |  |
| transferencia_internacional | BOOLEAN | não |  |
| mecanismo_transferencia | VARCHAR(30) | não |  |
| suboperadores | JSON | não |  |
| medidas_seguranca | TEXT | não |  |
| tratamentos | JSON | não |  |
| data_revisao | DATE | sim |  |
| criado_por | INTEGER | não | → usuarios.id |
| estado | VARCHAR(20) | não |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## lgpd_regras_retencao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| tratamento_id | INTEGER | sim | → lgpd_tratamentos.id |
| nome | VARCHAR(120) | não |  |
| entidade | VARCHAR(15) | não |  |
| classificacao_dado | VARCHAR(120) | não |  |
| base_guarda | VARCHAR(255) | não |  |
| prazo_meses | INTEGER | não |  |
| evento_inicio | VARCHAR(30) | não |  |
| acao_expirado | VARCHAR(12) | não |  |
| anonimizacao_tecnica | VARCHAR(40) | não |  |
| campos | JSON | não |  |
| exclusao_permitida | BOOLEAN | não |  |
| criado_por | INTEGER | não | → usuarios.id |
| estado | VARCHAR(20) | não |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## lgpd_ripds

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| tratamento_id | INTEGER | não | → lgpd_tratamentos.id |
| processo | VARCHAR(180) | não |  |
| dados_tratados | TEXT | não |  |
| necessidade | TEXT | não |  |
| riscos | JSON | não |  |
| mitigacao | TEXT | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| encarregado_id | INTEGER | sim | → usuarios.id |
| parecer_encarregado | TEXT | sim |  |
| parecer_em | DATETIME | sim |  |
| nivel_residual | VARCHAR(15) | sim |  |
| decisao | TEXT | sim |  |
| aprovado_por | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| criado_por | INTEGER | não | → usuarios.id |
| estado | VARCHAR(25) | não |  |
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

## log_comprovantes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| parada_id | INTEGER | não | único → log_paradas.id |
| data_efetiva | DATETIME | não |  |
| recebedor_nome | VARCHAR(120) | não |  |
| recebedor_documento | VARCHAR(14) | não |  |
| assinatura | TEXT | sim |  |
| imagem_comprovante | TEXT | sim |  |
| documento_recebedor | TEXT | sim |  |
| ressalvas | VARCHAR(500) | sim |  |
| geolocalizacao_consentida | BOOLEAN | não |  |
| latitude | NUMERIC(10, 6) | sim |  |
| longitude | NUMERIC(10, 6) | sim |  |
| hash_conteudo | VARCHAR(64) | não |  |
| assinatura_digital | VARCHAR(64) | não |  |
| registrado_por | INTEGER | sim | → usuarios.id |
| registrado_em | DATETIME | não |  |

Únicos compostos: (parada_id)

## log_consolidacao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| consolidacao_id | INTEGER | não | → log_consolidacoes.id |
| movimento_id | INTEGER | não | → movimentos.id |
| movimento_item_id | INTEGER | não | → movimento_itens.id |
| produto_id | INTEGER | não | → produtos.id |
| quantidade | NUMERIC(15, 4) | não |  |
| peso | NUMERIC(15, 4) | não |  |
| volume_m3 | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| sequencia | INTEGER | não |  |
| custo_rateado | NUMERIC(15, 2) | não |  |

## log_consolidacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| origem | VARCHAR(120) | não |  |
| destino_uf | VARCHAR(2) | não |  |
| destino_cidade | VARCHAR(80) | sim |  |
| capacidade_kg | NUMERIC(15, 4) | não |  |
| capacidade_m3 | NUMERIC(15, 4) | não |  |
| criterio_rateio | VARCHAR(6) | não |  |
| custo_total | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(10) | não |  |
| ordem_id | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, numero)

## log_container_cargas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| container_id | INTEGER | não | → log_containers.id |
| movimento_id | INTEGER | sim | → movimentos.id |
| referencia_oc | VARCHAR(40) | sim |  |
| produto_id | INTEGER | não | → produtos.id |
| quantidade | NUMERIC(15, 4) | não |  |
| peso | NUMERIC(15, 4) | não |  |
| volume_m3 | NUMERIC(15, 4) | não |  |

## log_containers

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(11) | não |  |
| tipo | VARCHAR(4) | não |  |
| fornecedor_id | INTEGER | não | → parceiros.id |
| booking | VARCHAR(40) | sim |  |
| navio | VARCHAR(80) | sim |  |
| porto_embarque | VARCHAR(80) | não |  |
| porto_destino | VARCHAR(80) | não |  |
| capacidade_kg | NUMERIC(15, 4) | não |  |
| capacidade_m3 | NUMERIC(15, 4) | não |  |
| etd | DATE | não |  |
| eta | DATE | não |  |
| status | VARCHAR(12) | não |  |
| numero_di | VARCHAR(20) | sim |  |
| liberado_em | DATETIME | sim |  |
| recebido_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo, etd)

## log_contratacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| pedido_id | INTEGER | sim | → movimentos.id |
| referencia_pedido | VARCHAR(40) | sim |  |
| transportadora_id | INTEGER | sim | → parceiros.id |
| responsavel_id | INTEGER | sim | → usuarios.id |
| origem | VARCHAR(120) | não |  |
| destino | VARCHAR(120) | não |  |
| uf_origem | VARCHAR(2) | não |  |
| uf_destino | VARCHAR(2) | não |  |
| distancia_km | NUMERIC(15, 2) | não |  |
| modal | VARCHAR(12) | não |  |
| tipo_carga | VARCHAR(12) | não |  |
| peso_estimado | NUMERIC(15, 4) | não |  |
| volume_estimado | NUMERIC(15, 4) | não |  |
| valor_mercadoria | NUMERIC(15, 2) | não |  |
| seguro | BOOLEAN | não |  |
| apolice_seguro | VARCHAR(40) | sim |  |
| prazo_contratado | INTEGER | sim |  |
| valor_frete | NUMERIC(15, 2) | não |  |
| data_coleta | DATE | não |  |
| data_prevista | DATE | sim |  |
| estado | VARCHAR(12) | não |  |
| motivo_cancelamento | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, numero)

## log_cotacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contratacao_id | INTEGER | não | → log_contratacoes.id |
| transportadora_id | INTEGER | não | → parceiros.id |
| tabela_id | INTEGER | sim | → log_tabelas_frete.id |
| origem | VARCHAR(8) | não |  |
| modal | VARCHAR(12) | não |  |
| preco | NUMERIC(15, 2) | não |  |
| prazo_dias | INTEGER | não |  |
| componentes | TEXT | não |  |
| escolhida | BOOLEAN | não |  |
| observacao | VARCHAR(255) | sim |  |

## log_custo_rateios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| custo_id | INTEGER | não | → log_custos.id |
| movimento_id | INTEGER | sim | → movimentos.id |
| documento | VARCHAR(60) | sim |  |
| base | NUMERIC(15, 4) | não |  |
| percentual | NUMERIC(9, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |

## log_custos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| ordem_id | INTEGER | sim | → log_ordens.id |
| consolidacao_id | INTEGER | sim | → log_consolidacoes.id |
| transportadora_id | INTEGER | não | → parceiros.id |
| chave_cte | VARCHAR(44) | não |  |
| numero_cte | VARCHAR(10) | não |  |
| emissao | DATE | não |  |
| vencimento | DATE | não |  |
| valor_frete | NUMERIC(15, 2) | não |  |
| ad_valorem | NUMERIC(15, 2) | não |  |
| pedagio | NUMERIC(15, 2) | não |  |
| seguro | NUMERIC(15, 2) | não |  |
| despesa_adicional | NUMERIC(15, 2) | não |  |
| total | NUMERIC(15, 2) | não |  |
| valor_previsto | NUMERIC(15, 2) | não |  |
| divergencia | NUMERIC(15, 2) | não |  |
| tolerancia_percentual | NUMERIC(7, 2) | não |  |
| justificativa_divergencia | VARCHAR(500) | sim |  |
| criterio_rateio | VARCHAR(6) | não |  |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| documento_transporte | TEXT | sim |  |
| estado | VARCHAR(10) | não |  |
| lancado_por | INTEGER | sim | → usuarios.id |
| aprovado_por | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| titulo_id | INTEGER | sim | → titulos.id |
| motivo_cancelamento | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, numero)

## log_entrega_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| parada_id | INTEGER | não | → log_paradas.id |
| movimento_item_id | INTEGER | sim | → movimento_itens.id |
| produto_id | INTEGER | não | → produtos.id |
| descricao | VARCHAR(160) | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| quantidade_entregue | NUMERIC(15, 4) | não |  |
| quantidade_aceita | NUMERIC(15, 4) | não |  |
| ocorrencia | VARCHAR(255) | sim |  |

## log_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ordem_id | INTEGER | sim | → log_ordens.id |
| container_id | INTEGER | sim | → log_containers.id |
| parada_id | INTEGER | sim | → log_paradas.id |
| data_hora | DATETIME | não |  |
| local | VARCHAR(120) | não |  |
| status | VARCHAR(20) | não |  |
| descricao | VARCHAR(255) | sim |  |
| evidencia | TEXT | sim |  |
| origem | VARCHAR(14) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |

## log_ocorrencia_acoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ocorrencia_id | INTEGER | não | → log_ocorrencias.id |
| responsavel | VARCHAR(120) | não |  |
| acao | VARCHAR(255) | não |  |
| prazo | DATE | não |  |
| status | VARCHAR(10) | não |  |
| concluida_em | DATETIME | sim |  |

## log_ocorrencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| ordem_id | INTEGER | não | → log_ordens.id |
| parada_id | INTEGER | sim | → log_paradas.id |
| transportadora_id | INTEGER | sim | → parceiros.id |
| tipo | VARCHAR(24) | não |  |
| data | DATETIME | não |  |
| local | VARCHAR(120) | não |  |
| descricao | VARCHAR(500) | não |  |
| impacto_prazo_horas | INTEGER | não |  |
| responsavel_tratativa | VARCHAR(120) | sim |  |
| previsao_resolucao | DATE | sim |  |
| foto | TEXT | sim |  |
| valor_prejuizo | NUMERIC(15, 2) | não |  |
| cobrar_transportadora | BOOLEAN | não |  |
| titulo_id | INTEGER | sim | → titulos.id |
| solucao | VARCHAR(500) | sim |  |
| estado | VARCHAR(12) | não |  |
| resolvida_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, numero)

## log_ordens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| codigo_rastreio | VARCHAR(20) | não | único |
| contratacao_id | INTEGER | sim | → log_contratacoes.id |
| roteiro_id | INTEGER | sim | → log_roteiros.id |
| consolidacao_id | INTEGER | sim | → log_consolidacoes.id |
| transportadora_id | INTEGER | sim | → parceiros.id |
| modal | VARCHAR(12) | não |  |
| veiculo_placa | VARCHAR(7) | sim |  |
| capacidade_kg | NUMERIC(15, 4) | não |  |
| motorista_nome | VARCHAR(120) | sim |  |
| motorista_cpf | VARCHAR(11) | sim |  |
| cte_id | INTEGER | sim | → fis_cte.id |
| chave_cte | VARCHAR(44) | sim |  |
| mdfe_id | INTEGER | sim | → fis_mdfe.id |
| chave_mdfe | VARCHAR(44) | sim |  |
| origem | VARCHAR(120) | sim |  |
| rota_prevista | TEXT | sim |  |
| entrega_prevista | DATE | sim |  |
| valor_frete_previsto | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(16) | não |  |
| data_saida | DATETIME | sim |  |
| concluida_em | DATETIME | sim |  |
| ultimo_local | VARCHAR(120) | sim |  |
| ultimo_evento_em | DATETIME | sim |  |
| previsao_chegada | DATETIME | sim |  |
| motivo_cancelamento | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo_rastreio); (filial_id, numero)

## log_paradas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ordem_id | INTEGER | não | → log_ordens.id |
| sequencia | INTEGER | não |  |
| parceiro_id | INTEGER | não | → parceiros.id |
| movimento_id | INTEGER | sim | → movimentos.id |
| documento | VARCHAR(60) | sim |  |
| endereco | VARCHAR(255) | sim |  |
| cidade | VARCHAR(80) | sim |  |
| uf | VARCHAR(2) | não |  |
| latitude | NUMERIC(10, 6) | sim |  |
| longitude | NUMERIC(10, 6) | sim |  |
| janela_inicio | VARCHAR(5) | sim |  |
| janela_fim | VARCHAR(5) | sim |  |
| previsao | DATE | sim |  |
| peso | NUMERIC(15, 4) | não |  |
| volumes | INTEGER | não |  |
| valor | NUMERIC(15, 2) | não |  |
| status | VARCHAR(16) | não |  |
| entregue_em | DATETIME | sim |  |

## log_romaneios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| ordem_id | INTEGER | não | → log_ordens.id |
| veiculo_placa | VARCHAR(7) | sim |  |
| motorista_nome | VARCHAR(120) | sim |  |
| transportadora_id | INTEGER | sim | → parceiros.id |
| lacre | VARCHAR(40) | sim |  |
| conferente_nome | VARCHAR(120) | sim |  |
| assinatura_conferente | TEXT | sim |  |
| conferido_em | DATETIME | sim |  |
| expedido_em | DATETIME | sim |  |
| total_volumes | INTEGER | não |  |
| peso_bruto | NUMERIC(15, 4) | não |  |
| estado | VARCHAR(10) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, numero)

## log_rotas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| descricao | VARCHAR(120) | não |  |
| filial_origem_id | INTEGER | não | → filiais.id |
| filial_destino_id | INTEGER | sim | → filiais.id |
| uf_destino | VARCHAR(2) | sim |  |
| cidade_destino | VARCHAR(80) | sim |  |
| transportadora_id | INTEGER | sim | → parceiros.id |
| modal | VARCHAR(12) | não |  |
| prazo_dias | INTEGER | não |  |
| distancia_km | NUMERIC(10, 1) | sim |  |
| ativa | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## log_roteiro_paradas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| roteiro_id | INTEGER | não | → log_roteiros.id |
| movimento_id | INTEGER | sim | → movimentos.id |
| parceiro_id | INTEGER | não | → parceiros.id |
| endereco | VARCHAR(255) | sim |  |
| latitude | NUMERIC(10, 6) | não |  |
| longitude | NUMERIC(10, 6) | não |  |
| janela_inicio | VARCHAR(5) | sim |  |
| janela_fim | VARCHAR(5) | sim |  |
| peso | NUMERIC(15, 4) | não |  |
| volume_m3 | NUMERIC(15, 4) | não |  |
| sequencia | INTEGER | sim |  |
| distancia_anterior_km | NUMERIC(15, 2) | sim |  |
| chegada_prevista | VARCHAR(5) | sim |  |
| dentro_janela | BOOLEAN | sim |  |

## log_roteiros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| data | DATE | não |  |
| centro_distribuicao | VARCHAR(120) | não |  |
| cd_latitude | NUMERIC(10, 6) | não |  |
| cd_longitude | NUMERIC(10, 6) | não |  |
| hora_saida | VARCHAR(5) | não |  |
| velocidade_media_kmh | NUMERIC(7, 2) | não |  |
| tempo_parada_min | INTEGER | não |  |
| capacidade_kg | NUMERIC(15, 4) | não |  |
| capacidade_m3 | NUMERIC(15, 4) | não |  |
| retorna_cd | BOOLEAN | não |  |
| restricoes | VARCHAR(500) | sim |  |
| distancia_prevista_km | NUMERIC(15, 2) | não |  |
| duracao_prevista_min | INTEGER | não |  |
| estado | VARCHAR(12) | não |  |
| justificativa_fora_janela | VARCHAR(255) | sim |  |
| aprovado_por | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| ordem_id | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, numero)

## log_tabela_faixas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| tabela_id | INTEGER | não | → log_tabelas_frete.id |
| peso_ate | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |

## log_tabelas_frete

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| transportadora_id | INTEGER | não | → parceiros.id |
| descricao | VARCHAR(120) | não |  |
| modal | VARCHAR(12) | não |  |
| uf_origem | VARCHAR(2) | sim |  |
| uf_destino | VARCHAR(2) | sim |  |
| vigencia_inicio | DATE | não |  |
| vigencia_fim | DATE | sim |  |
| prazo_dias | INTEGER | não |  |
| frete_minimo | NUMERIC(15, 2) | não |  |
| ad_valorem_percentual | NUMERIC(7, 4) | não |  |
| gris_percentual | NUMERIC(7, 4) | não |  |
| pedagio_fracao_100kg | NUMERIC(15, 2) | não |  |
| valor_km | NUMERIC(15, 4) | não |  |
| excedente_kg | NUMERIC(15, 4) | não |  |
| fator_cubagem | NUMERIC(15, 4) | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## log_transportadoras

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| parceiro_id | INTEGER | não | → parceiros.id |
| rntrc | VARCHAR(12) | sim |  |
| modais | VARCHAR(80) | não |  |
| apolice_seguro | VARCHAR(40) | sim |  |
| validade_seguro | DATE | sim |  |
| ativa | BOOLEAN | não |  |
| observacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, parceiro_id)

## log_volumes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| romaneio_id | INTEGER | não | → log_romaneios.id |
| parada_id | INTEGER | não | → log_paradas.id |
| movimento_id | INTEGER | sim | → movimentos.id |
| etiqueta | VARCHAR(30) | não |  |
| peso | NUMERIC(15, 4) | não |  |
| conferido | BOOLEAN | não |  |
| conferido_em | DATETIME | sim |  |

## lotes_baixa

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| usuario_id | INTEGER | sim |  |
| quantidade | INTEGER | não |  |
| valor_total | NUMERIC(15, 2) | não |  |

## man_apontamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ordem_id | INTEGER | não | → man_ordens.id |
| tecnico | VARCHAR(80) | não |  |
| check_in | DATETIME | não |  |
| check_out | DATETIME | não |  |
| horas_trabalhadas | NUMERIC(15, 2) | não |  |
| diagnostico | TEXT | não |  |
| servico_executado | VARCHAR(255) | não |  |
| pecas_utilizadas | VARCHAR(500) | sim |  |
| evidencia_foto | VARCHAR(255) | sim |  |
| valor_pecas | NUMERIC(15, 2) | não |  |
| contabilizado | BOOLEAN | não |  |
| status | VARCHAR(10) | não |  |
| motivo | VARCHAR(255) | sim |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| registrado_em | DATETIME | não |  |

## man_consumos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| apontamento_id | INTEGER | não | → man_apontamentos.id |
| ordem_id | INTEGER | não | → man_ordens.id |
| produto_id | INTEGER | não | → produtos.id |
| lote_id | INTEGER | sim | → est_lotes.id |
| local_id | INTEGER | não | → locais_estoque.id |
| quantidade | NUMERIC(15, 4) | não |  |
| custo_unitario | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| data | DATE | não |  |

## man_contrato_chamados

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → man_contratos.id |
| ticket | VARCHAR(40) | não |  |
| ordem_id | INTEGER | sim | → man_ordens.id |
| abertura | DATETIME | não |  |
| prazo_resposta | DATETIME | não |  |
| prazo_solucao | DATETIME | não |  |
| resposta_em | DATETIME | sim |  |
| solucao_em | DATETIME | sim |  |
| medicao_id | INTEGER | sim |  |

Únicos compostos: (contrato_id, ticket)

## man_contrato_equipamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → man_contratos.id |
| equipamento_id | INTEGER | não | → man_equipamentos.id |

## man_contrato_medicoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contrato_id | INTEGER | não | → man_contratos.id |
| competencia | VARCHAR(7) | não |  |
| valor_fixo | NUMERIC(15, 2) | não |  |
| chamados | INTEGER | não |  |
| chamados_fora_sla | INTEGER | não |  |
| valor_chamados | NUMERIC(15, 2) | não |  |
| glosa | NUMERIC(15, 2) | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| vencimento | DATE | não |  |
| titulo_id | INTEGER | sim |  |
| status | VARCHAR(10) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| criado_em | DATETIME | não |  |

Únicos compostos: (contrato_id, competencia)

## man_contratos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| prestador_id | INTEGER | não | → parceiros.id |
| escopo | TEXT | não |  |
| unidades_cobertas | VARCHAR(200) | não |  |
| periodicidade | VARCHAR(12) | não |  |
| modalidade | VARCHAR(12) | não |  |
| sla_resposta_horas | INTEGER | não |  |
| sla_solucao_horas | INTEGER | não |  |
| vigencia_inicio | DATE | não |  |
| vigencia_fim | DATE | não |  |
| valor_fixo | NUMERIC(15, 2) | sim |  |
| valor_chamado | NUMERIC(15, 2) | sim |  |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| status | VARCHAR(10) | não |  |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## man_equipamento_pecas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| equipamento_id | INTEGER | não | → man_equipamentos.id |
| produto_id | INTEGER | não | → produtos.id |
| quantidade_ideal | NUMERIC(15, 4) | não |  |
| lead_time_dias | INTEGER | sim |  |

## man_equipamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| codigo | VARCHAR(20) | não |  |
| descricao | VARCHAR(200) | não |  |
| tipo | VARCHAR(12) | não |  |
| bem_id | INTEGER | sim | único → bens.id |
| unidade_fisica | VARCHAR(80) | sim |  |
| localizacao | VARCHAR(80) | não |  |
| fabricante | VARCHAR(80) | sim |  |
| modelo | VARCHAR(80) | sim |  |
| numero_serie | VARCHAR(60) | sim |  |
| garantia_fim | DATE | sim |  |
| manual_tecnico | VARCHAR(255) | sim |  |
| criticidade | VARCHAR(1) | não |  |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| responsavel_id | INTEGER | sim | → usuarios.id |
| status | VARCHAR(14) | não |  |
| motivo_inativacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (bem_id); (filial_id, codigo)

## man_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| filial_id | INTEGER | sim | → filiais.id |
| documento_tipo | VARCHAR(20) | não |  |
| documento_id | INTEGER | não |  |
| acao | VARCHAR(40) | não |  |
| descricao | VARCHAR(500) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| data_hora | DATETIME | não |  |

## man_inspecao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| inspecao_id | INTEGER | não | → man_inspecoes.id |
| criterio | VARCHAR(200) | não |  |
| resultado | VARCHAR(14) | não |  |
| foto | VARCHAR(255) | sim |  |
| observacao | VARCHAR(255) | sim |  |

## man_inspecoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| unidade | VARCHAR(80) | não |  |
| local | VARCHAR(80) | não |  |
| equipamento_id | INTEGER | sim | → man_equipamentos.id |
| checklist | VARCHAR(120) | não |  |
| tecnico | VARCHAR(80) | não |  |
| data | DATE | não |  |
| risco_detectado | VARCHAR(8) | sim |  |
| plano_de_adequacao | TEXT | sim |  |
| status | VARCHAR(10) | não |  |
| solicitacao_id | INTEGER | sim |  |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## man_ordem_operacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ordem_id | INTEGER | não | → man_ordens.id |
| atividade | VARCHAR(200) | não |  |
| tecnico | VARCHAR(80) | não |  |
| horas | NUMERIC(15, 2) | não |  |
| status | VARCHAR(10) | não |  |
| observacao | VARCHAR(255) | sim |  |

## man_ordem_pecas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ordem_id | INTEGER | não | → man_ordens.id |
| produto_id | INTEGER | não | → produtos.id |
| local_id | INTEGER | não | → locais_estoque.id |
| quantidade | NUMERIC(15, 4) | não |  |
| reserva_id | INTEGER | sim |  |

## man_ordens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| tipo | VARCHAR(10) | não |  |
| origem | VARCHAR(11) | não |  |
| solicitacao_id | INTEGER | sim | → man_solicitacoes.id |
| plano_id | INTEGER | sim | → man_planos.id |
| equipamento_id | INTEGER | não | → man_equipamentos.id |
| descricao_servico | TEXT | não |  |
| equipe_designada | VARCHAR(80) | não |  |
| prioridade | VARCHAR(10) | não |  |
| inicio_previsto | DATETIME | não |  |
| fim_previsto | DATETIME | não |  |
| custo_estimado | NUMERIC(15, 2) | sim |  |
| contrato_id | INTEGER | sim | → man_contratos.id |
| fornecedor_id | INTEGER | sim | → parceiros.id |
| status | VARCHAR(12) | não |  |
| situacao_anterior | VARCHAR(14) | sim |  |
| situacao_bem_anterior | VARCHAR(14) | sim |  |
| iniciada_em | DATETIME | sim |  |
| concluida_em | DATETIME | sim |  |
| resultado | TEXT | sim |  |
| valor_terceiros | NUMERIC(15, 2) | não |  |
| vencimento_terceiros | DATE | sim |  |
| documento_terceiros | VARCHAR(40) | sim |  |
| custo_pecas | NUMERIC(15, 2) | não |  |
| custo_mao_obra | NUMERIC(15, 2) | não |  |
| custo_total | NUMERIC(15, 2) | não |  |
| titulo_id | INTEGER | sim |  |
| motivo | VARCHAR(255) | sim |  |
| criado_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## man_parada_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| parada_id | INTEGER | não | → man_paradas.id |
| data | DATETIME | não |  |
| descricao | VARCHAR(500) | não |  |
| tempo_minutos | INTEGER | não |  |

## man_paradas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| equipamento_id | INTEGER | não | → man_equipamentos.id |
| tipo | VARCHAR(14) | não |  |
| inicio | DATETIME | não |  |
| fim | DATETIME | sim |  |
| causa_provavel | TEXT | não |  |
| impacto_servico | VARCHAR(200) | não |  |
| producao_perdida | NUMERIC(15, 4) | sim |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| ordem_id | INTEGER | sim | → man_ordens.id |
| status | VARCHAR(10) | não |  |
| situacao_anterior | VARCHAR(14) | sim |  |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## man_parametros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | PK → coligadas.id |
| custo_hora_padrao | NUMERIC(15, 2) | não |  |
| conta_despesa_id | INTEGER | sim | → plano_contas.id |
| conta_estoque_id | INTEGER | sim | → plano_contas.id |
| natureza_pagar_id | INTEGER | sim | → naturezas_financeiras.id |
| dias_antecedencia_preventiva | INTEGER | não |  |
| dias_alerta_garantia | INTEGER | não |  |

## man_pecas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| tipo | VARCHAR(10) | não |  |
| equipamento_id | INTEGER | sim | → man_equipamentos.id |
| produto_id | INTEGER | não | → produtos.id |
| local_id | INTEGER | não | → locais_estoque.id |
| estoque_minimo | NUMERIC(15, 4) | não |  |
| quantidade_reposicao | NUMERIC(15, 4) | sim |  |
| reposicao_prevista | DATE | sim |  |
| requisicao_id | INTEGER | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (local_id, produto_id)

## man_plano_tarefas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| plano_id | INTEGER | não | → man_planos.id |
| etapa | INTEGER | não |  |
| descricao | VARCHAR(200) | não |  |
| tempo_horas | NUMERIC(15, 2) | não |  |
| criterio_aceite | VARCHAR(200) | não |  |

## man_planos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| equipamento_id | INTEGER | não | → man_equipamentos.id |
| descricao | VARCHAR(120) | não |  |
| periodicidade | VARCHAR(12) | não |  |
| proxima_execucao | DATE | não |  |
| ultima_execucao | DATE | sim |  |
| tempo_padrao_horas | NUMERIC(15, 2) | não |  |
| tecnico_equipe | VARCHAR(80) | não |  |
| prioridade | VARCHAR(10) | não |  |
| checklist | TEXT | não |  |
| materiais_estimados | TEXT | sim |  |
| status | VARCHAR(10) | não |  |
| motivo | VARCHAR(255) | sim |  |
| criado_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## man_solicitacao_evidencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| solicitacao_id | INTEGER | não | → man_solicitacoes.id |
| arquivo | VARCHAR(255) | não |  |
| categoria | VARCHAR(10) | não |  |
| data | DATE | não |  |

## man_solicitacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| solicitante | VARCHAR(80) | não |  |
| solicitante_id | INTEGER | sim | → usuarios.id |
| local | VARCHAR(80) | não |  |
| equipamento_id | INTEGER | não | → man_equipamentos.id |
| descricao_defeito | TEXT | não |  |
| impacto_operacao | VARCHAR(12) | não |  |
| prioridade | VARCHAR(10) | não |  |
| prazo_desejado | DATE | não |  |
| data_abertura | DATETIME | não |  |
| status | VARCHAR(10) | não |  |
| motivo | VARCHAR(255) | sim |  |
| triado_por | INTEGER | sim | → usuarios.id |
| ordem_id | INTEGER | sim |  |
| parada_id | INTEGER | sim |  |
| inspecao_id | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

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
| confirmacao | VARCHAR(10) | não |  |
| confirmada_em | DATETIME | sim |  |
| data_prometida | DATE | sim |  |
| local_id | INTEGER | sim | → locais_estoque.id |
| modalidade | VARCHAR(12) | não |  |
| contrato_id | INTEGER | sim |  |
| moeda | VARCHAR(3) | não |  |
| taxa_cambio | NUMERIC(15, 6) | não |  |
| valor_frete | NUMERIC(15, 2) | não |  |
| valor_ipi | NUMERIC(15, 2) | não |  |
| motivo_encerramento | VARCHAR(255) | sim |  |
| titulo_na_emissao | BOOLEAN | não |  |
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

## pat_ajustes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| bem_id | INTEGER | não | → bens.id |
| tipo_alteracao | VARCHAR(20) | não |  |
| data_vigencia | DATE | não |  |
| laudo | VARCHAR(255) | sim |  |
| justificativa | TEXT | não |  |
| valor_anterior | NUMERIC(15, 2) | não |  |
| valor_proposto | NUMERIC(15, 2) | não |  |
| nova_vida_util_meses | INTEGER | sim |  |
| novo_valor_residual | NUMERIC(15, 2) | sim |  |
| conta_contrapartida_id | INTEGER | sim | → plano_contas.id |
| origem | VARCHAR(12) | não |  |
| origem_id | INTEGER | sim |  |
| status | VARCHAR(12) | não |  |
| solicitante_id | INTEGER | sim | → usuarios.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## pat_apontamentos_uso

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| bem_id | INTEGER | não | → bens.id |
| ano | INTEGER | não |  |
| mes | INTEGER | não |  |
| unidades | NUMERIC(15, 4) | não |  |

Únicos compostos: (bem_id, ano, mes)

## pat_aquisicao_custos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| aquisicao_id | INTEGER | não | → pat_aquisicoes.id |
| tipo | VARCHAR(24) | não |  |
| documento | VARCHAR(60) | não |  |
| data | DATE | sim |  |
| valor | NUMERIC(15, 2) | não |  |
| elegivel | BOOLEAN | não |  |
| observacao | VARCHAR(200) | sim |  |
| lancado | BOOLEAN | não |  |

## pat_aquisicoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| tipo | VARCHAR(8) | não |  |
| status | VARCHAR(14) | não |  |
| descricao | VARCHAR(120) | não |  |
| plaqueta | VARCHAR(20) | não |  |
| quantidade | INTEGER | não |  |
| grupo_id | INTEGER | não | → grupos_patrimoniais.id |
| conta_patrimonial_id | INTEGER | sim | → plano_contas.id |
| fornecedor_id | INTEGER | sim | → parceiros.id |
| pedido_compra | VARCHAR(30) | sim |  |
| movimento_id | INTEGER | sim | → movimentos.id |
| movimento_item_id | INTEGER | sim | → movimento_itens.id |
| nota_fiscal | VARCHAR(20) | sim |  |
| data_incorporacao | DATE | não |  |
| data_inicio_depreciacao | DATE | sim |  |
| valor_residual | NUMERIC(15, 2) | não |  |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| localizacao | VARCHAR(80) | sim |  |
| responsavel | VARCHAR(80) | sim |  |
| baixar_estoque | BOOLEAN | não |  |
| local_id | INTEGER | sim | → locais_estoque.id |
| custo_estoque_unitario | NUMERIC(15, 4) | sim |  |
| gerar_titulo | BOOLEAN | não |  |
| vencimento | DATE | sim |  |
| titulo_id | INTEGER | sim |  |
| observacao | TEXT | sim |  |
| motivo | VARCHAR(255) | sim |  |
| solicitante_id | INTEGER | sim | → usuarios.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## pat_baixas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| bem_id | INTEGER | não | → bens.id |
| tipo_baixa | VARCHAR(14) | não |  |
| data_baixa | DATE | não |  |
| comprador_id | INTEGER | sim | → parceiros.id |
| preco_venda | NUMERIC(15, 2) | não |  |
| documento_fiscal | VARCHAR(44) | sim |  |
| movimento_id | INTEGER | sim | → movimentos.id |
| gerar_titulo | BOOLEAN | não |  |
| vencimento | DATE | sim |  |
| titulo_id | INTEGER | sim |  |
| motivo | VARCHAR(255) | não |  |
| valor_contabil_liquido | NUMERIC(15, 2) | sim |  |
| depreciacao_acumulada | NUMERIC(15, 2) | sim |  |
| resultado | NUMERIC(15, 2) | sim |  |
| status | VARCHAR(12) | não |  |
| solicitante_id | INTEGER | sim | → usuarios.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## pat_bens_info

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| bem_id | INTEGER | não | PK → bens.id |
| responsavel | VARCHAR(80) | sim |  |
| situacao_uso | VARCHAR(14) | não |  |
| numero_serie | VARCHAR(60) | sim |  |
| observacao | VARCHAR(255) | sim |  |

## pat_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| documento_tipo | VARCHAR(20) | não |  |
| documento_id | INTEGER | não |  |
| acao | VARCHAR(40) | não |  |
| descricao | VARCHAR(500) | não |  |
| filial_id | INTEGER | sim | → filiais.id |
| usuario_id | INTEGER | sim | → usuarios.id |
| data_hora | DATETIME | não |  |

## pat_historicos_valor

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| bem_id | INTEGER | não | → bens.id |
| data | DATE | não |  |
| tipo | VARCHAR(20) | não |  |
| delta | NUMERIC(15, 2) | não |  |
| conta_id | INTEGER | sim | → plano_contas.id |
| documento | VARCHAR(80) | sim |  |
| origem | VARCHAR(20) | não |  |
| origem_id | INTEGER | sim |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| criado_em | DATETIME | não |  |

## pat_importacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| arquivo | VARCHAR(120) | não |  |
| simulacao | BOOLEAN | não |  |
| linhas | INTEGER | não |  |
| criadas | INTEGER | não |  |
| rejeitadas | INTEGER | não |  |
| resultado | TEXT | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| data_hora | DATETIME | não |  |

## pat_inventario_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| inventario_id | INTEGER | não | → pat_inventarios.id |
| bem_id | INTEGER | sim | → bens.id |
| tombo | VARCHAR(20) | não |  |
| esperado | BOOLEAN | não |  |
| descricao | VARCHAR(120) | sim |  |
| local_esperado | VARCHAR(80) | sim |  |
| local_fisico | VARCHAR(80) | sim |  |
| situacao | VARCHAR(16) | não |  |
| responsavel | VARCHAR(80) | sim |  |
| evidencia | VARCHAR(255) | sim |  |
| observacao | VARCHAR(255) | sim |  |
| coletado_em | DATETIME | sim |  |
| coletado_por_id | INTEGER | sim | → usuarios.id |

## pat_inventarios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| campanha | VARCHAR(80) | não |  |
| data_corte | DATE | não |  |
| metodo_coleta | VARCHAR(14) | não |  |
| equipe_conferente | VARCHAR(200) | não |  |
| localizacao_filtro | VARCHAR(80) | sim |  |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| status | VARCHAR(12) | não |  |
| aplicou_localizacao | BOOLEAN | não |  |
| concluido_em | DATETIME | sim |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## pat_manutencao_servicos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| manutencao_id | INTEGER | não | → pat_manutencoes.id |
| tarefa | VARCHAR(200) | não |  |
| responsavel | VARCHAR(80) | não |  |
| prazo | DATE | sim |  |
| status | VARCHAR(10) | não |  |
| observacao | VARCHAR(255) | sim |  |

## pat_manutencoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| bem_id | INTEGER | não | → bens.id |
| tipo | VARCHAR(10) | não |  |
| periodicidade | VARCHAR(10) | não |  |
| equipe | VARCHAR(120) | não |  |
| data_programada | DATE | não |  |
| pecas_previstas | TEXT | sim |  |
| custo_estimado | NUMERIC(15, 2) | não |  |
| custo_real | NUMERIC(15, 2) | sim |  |
| valor_capitalizar | NUMERIC(15, 2) | não |  |
| resultado | TEXT | sim |  |
| proxima_execucao | DATE | sim |  |
| status | VARCHAR(12) | não |  |
| situacao_anterior | VARCHAR(14) | sim |  |
| iniciada_em | DATETIME | sim |  |
| concluida_em | DATE | sim |  |
| anterior_id | INTEGER | sim | → pat_manutencoes.id |
| ajuste_id | INTEGER | sim | → pat_ajustes.id |
| usuario_id | INTEGER | sim | → usuarios.id |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## pat_parametros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | PK → coligadas.id |
| conta_contrapartida_aquisicao_id | INTEGER | sim | → plano_contas.id |
| conta_obras_andamento_id | INTEGER | sim | → plano_contas.id |
| conta_reserva_reavaliacao_id | INTEGER | sim | → plano_contas.id |
| conta_perda_valor_id | INTEGER | sim | → plano_contas.id |
| conta_receita_alienacao_id | INTEGER | sim | → plano_contas.id |
| dias_alerta_seguro | INTEGER | não |  |
| exige_segregacao | BOOLEAN | não |  |

## pat_planos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| bem_id | INTEGER | não | único → bens.id |
| natureza | VARCHAR(12) | não |  |
| metodo | VARCHAR(12) | não |  |
| data_inicio | DATE | não |  |
| vida_util_meses | INTEGER | não |  |
| periodicidade | VARCHAR(10) | não |  |
| valor_residual | NUMERIC(15, 2) | não |  |
| unidades_totais | NUMERIC(15, 4) | sim |  |
| conta_despesa_id | INTEGER | sim | → plano_contas.id |
| conta_acumulada_id | INTEGER | sim | → plano_contas.id |
| livro_contabil | VARCHAR(12) | não |  |
| status | VARCHAR(10) | não |  |
| observacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (bem_id)

## pat_saldos_iniciais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| bem_id | INTEGER | não | PK → bens.id |
| data_corte | DATE | não |  |
| depreciacao_acumulada | NUMERIC(15, 2) | não |  |

## pat_seguro_coberturas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| seguro_id | INTEGER | não | → pat_seguros.id |
| bem_id | INTEGER | não | → bens.id |
| valor_segurado | NUMERIC(15, 2) | não |  |
| risco | VARCHAR(40) | não |  |
| franquia | NUMERIC(15, 2) | não |  |

## pat_seguros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| apolice | VARCHAR(30) | não |  |
| seguradora | VARCHAR(120) | não |  |
| seguradora_id | INTEGER | sim | → parceiros.id |
| inicio_vigencia | DATE | não |  |
| fim_vigencia | DATE | não |  |
| franquia | NUMERIC(15, 2) | não |  |
| premio_total | NUMERIC(15, 2) | não |  |
| parcelas | INTEGER | não |  |
| cobertura | VARCHAR(200) | não |  |
| beneficiario | VARCHAR(120) | sim |  |
| gerar_titulos | BOOLEAN | não |  |
| primeiro_vencimento | DATE | sim |  |
| status | VARCHAR(10) | não |  |
| apolice_anterior_id | INTEGER | sim | → pat_seguros.id |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, apolice)

## pat_transferencia_aceites

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| transferencia_id | INTEGER | não | → pat_transferencias.id |
| papel | VARCHAR(8) | não |  |
| decisao | VARCHAR(8) | não |  |
| origem | VARCHAR(120) | não |  |
| destino | VARCHAR(120) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| nome | VARCHAR(120) | não |  |
| data | DATETIME | não |  |
| assinatura | VARCHAR(64) | não |  |

## pat_transferencia_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| transferencia_id | INTEGER | não | → pat_transferencias.id |
| bem_id | INTEGER | não | → bens.id |
| filial_anterior_id | INTEGER | sim | → filiais.id |
| localizacao_anterior | VARCHAR(80) | sim |  |
| centro_custo_anterior_id | INTEGER | sim | → centros_custo.id |
| responsavel_anterior | VARCHAR(80) | sim |  |

## pat_transferencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| data_efetiva | DATE | não |  |
| filial_destino_id | INTEGER | sim | → filiais.id |
| local_origem | VARCHAR(80) | sim |  |
| local_destino | VARCHAR(80) | sim |  |
| responsavel_origem | VARCHAR(80) | sim |  |
| responsavel_destino | VARCHAR(80) | sim |  |
| centro_custo_destino_id | INTEGER | sim | → centros_custo.id |
| termo_transferencia | TEXT | sim |  |
| motivo | VARCHAR(255) | não |  |
| status | VARCHAR(10) | não |  |
| solicitante_id | INTEGER | sim | → usuarios.id |
| motivo_recusa | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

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

## por_chamados

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | sim | → filiais.id |
| numero | INTEGER | não |  |
| servico_id | INTEGER | não | → por_servicos.id |
| servico_versao | INTEGER | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| titulo | VARCHAR(150) | não |  |
| respostas | JSON | não |  |
| anotacoes_internas | JSON | não |  |
| estado | VARCHAR(22) | não |  |
| executor_id | INTEGER | sim | → usuarios.id |
| prazo | DATETIME | sim |  |
| resolucao | TEXT | sim |  |
| resolvido_em | DATETIME | sim |  |
| nota | INTEGER | sim |  |
| comentario_aceite | TEXT | sim |  |
| aceito_em | DATETIME | sim |  |
| reaberturas | INTEGER | não |  |
| historico | JSON | não |  |
| criado_em | DATETIME | não |  |
| versao | INTEGER | não |  |

Únicos compostos: (coligada_id, numero)

## por_pendencias_chamado

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| chamado_id | INTEGER | não | → por_chamados.id |
| pergunta | TEXT | não |  |
| perguntado_por_id | INTEGER | não | → usuarios.id |
| versao_chamado | INTEGER | não |  |
| resposta | TEXT | sim |  |
| respondido_em | DATETIME | sim |  |
| criada_em | DATETIME | não |  |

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

## por_servicos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(120) | não |  |
| area | VARCHAR(10) | não |  |
| descricao | TEXT | não |  |
| campos | JSON | não |  |
| perfis_permitidos | JSON | não |  |
| filiais_permitidas | JSON | não |  |
| sla_horas | INTEGER | não |  |
| executores | JSON | não |  |
| ativo | BOOLEAN | não |  |
| versao_formulario | INTEGER | não |  |
| historico_formulario | JSON | não |  |

Únicos compostos: (coligada_id, codigo)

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

## prd_apontamento_consumos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| apontamento_id | INTEGER | não | → prd_apontamentos.id |
| componente_id | INTEGER | não | → prd_ordem_componentes.id |
| produto_id | INTEGER | não | → produtos.id |
| lote_id | INTEGER | sim | → est_lotes.id |
| quantidade | NUMERIC(15, 4) | não |  |
| custo_unitario | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |

## prd_apontamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| ordem_id | INTEGER | não | → prd_ordens.id |
| operacao_id | INTEGER | sim | → prd_ordem_operacoes.id |
| centro_trabalho_id | INTEGER | não | → prd_centros_trabalho.id |
| operador | VARCHAR(80) | não |  |
| data_inicio | DATETIME | não |  |
| data_fim | DATETIME | não |  |
| horas | NUMERIC(15, 4) | não |  |
| horas_maquina | NUMERIC(15, 4) | não |  |
| quantidade_boa | NUMERIC(15, 4) | não |  |
| quantidade_refugo | NUMERIC(15, 4) | não |  |
| parada_minutos | INTEGER | não |  |
| justificativa_perda | VARCHAR(255) | sim |  |
| custo_mao_obra | NUMERIC(15, 2) | não |  |
| custo_indireto | NUMERIC(15, 2) | não |  |
| finaliza_operacao | BOOLEAN | não |  |
| status | VARCHAR(10) | não |  |
| motivo_estorno | VARCHAR(255) | sim |  |
| observacao | VARCHAR(500) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prd_centro_equipamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| centro_trabalho_id | INTEGER | não | → prd_centros_trabalho.id |
| equipamento_id | INTEGER | não | → man_equipamentos.id |

Únicos compostos: (centro_trabalho_id, equipamento_id)

## prd_centros_trabalho

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| codigo | VARCHAR(20) | não |  |
| descricao | VARCHAR(80) | não |  |
| planta | VARCHAR(40) | sim |  |
| horas_dia | NUMERIC(7, 2) | não |  |
| recursos | INTEGER | não |  |
| eficiencia | NUMERIC(7, 2) | não |  |
| dias_semana | VARCHAR(7) | não |  |
| custo_hora | NUMERIC(15, 4) | não |  |
| custo_indireto_hora | NUMERIC(15, 4) | não |  |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, codigo)

## prd_custos_adicionais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| ordem_id | INTEGER | não | → prd_ordens.id |
| natureza | VARCHAR(20) | não |  |
| base_rateio | VARCHAR(10) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| data | DATE | não |  |
| conta_credito_id | INTEGER | sim | → plano_contas.id |
| historico | VARCHAR(255) | sim |  |
| lote_rateio | VARCHAR(20) | sim |  |
| status | VARCHAR(10) | não |  |
| motivo_estorno | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prd_custos_padrao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| produto_id | INTEGER | não | → produtos.id |
| ficha_id | INTEGER | sim | → prd_fichas.id |
| roteiro_id | INTEGER | sim | → prd_roteiros.id |
| data_calculo | DATE | não |  |
| custo_material | NUMERIC(15, 4) | não |  |
| custo_mao_obra | NUMERIC(15, 4) | não |  |
| custo_indireto | NUMERIC(15, 4) | não |  |
| custo_unitario | NUMERIC(15, 4) | não |  |
| horas_unitarias | NUMERIC(15, 6) | não |  |
| detalhes | TEXT | sim |  |
| status | VARCHAR(12) | não |  |
| aprovado_por | INTEGER | sim | → usuarios.id |
| observacao | VARCHAR(500) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prd_encerramento_pendencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| encerramento_id | INTEGER | não | → prd_encerramentos.id |
| tipo | VARCHAR(20) | não |  |
| descricao | VARCHAR(500) | não |  |
| responsavel | VARCHAR(80) | não |  |
| automatica | BOOLEAN | não |  |

## prd_encerramentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| ordem_id | INTEGER | não | → prd_ordens.id |
| data_fechamento | DATE | não |  |
| aprovacao_producao | VARCHAR(80) | não |  |
| quantidade_planejada | NUMERIC(15, 4) | não |  |
| quantidade_produzida | NUMERIC(15, 4) | não |  |
| quantidade_refugo | NUMERIC(15, 4) | não |  |
| saldo_aberto | NUMERIC(15, 4) | não |  |
| diferencas | VARCHAR(255) | sim |  |
| lotes_gerados | VARCHAR(255) | sim |  |
| custo_material | NUMERIC(15, 2) | não |  |
| custo_mao_obra | NUMERIC(15, 2) | não |  |
| custo_indireto | NUMERIC(15, 2) | não |  |
| custo_final | NUMERIC(15, 2) | não |  |
| custo_padrao_absorvido | NUMERIC(15, 2) | não |  |
| variacao | NUMERIC(15, 2) | não |  |
| lancamento_id | INTEGER | sim | → lancamentos_contabeis.id |
| aprovado_por | INTEGER | sim | → usuarios.id |
| status | VARCHAR(10) | não |  |
| observacao | VARCHAR(500) | sim |  |
| motivo_reabertura | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prd_entradas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| ordem_id | INTEGER | não | → prd_ordens.id |
| produto_id | INTEGER | não | → produtos.id |
| quantidade | NUMERIC(15, 4) | não |  |
| lote | VARCHAR(40) | sim |  |
| lote_id | INTEGER | sim | → est_lotes.id |
| data_producao | DATE | não |  |
| data_validade | DATE | sim |  |
| local_id | INTEGER | não | → locais_estoque.id |
| custo_unitario | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| status | VARCHAR(10) | não |  |
| motivo_estorno | VARCHAR(255) | sim |  |
| observacao | VARCHAR(500) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prd_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| filial_id | INTEGER | sim | → filiais.id |
| documento_tipo | VARCHAR(20) | não |  |
| documento_id | INTEGER | não |  |
| acao | VARCHAR(40) | não |  |
| descricao | VARCHAR(500) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| data_hora | DATETIME | não |  |

## prd_ficha_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ficha_id | INTEGER | não | → prd_fichas.id |
| sequencia | INTEGER | não |  |
| componente_id | INTEGER | não | → produtos.id |
| quantidade | NUMERIC(15, 6) | não |  |
| unidade | VARCHAR(6) | não |  |
| perda_percentual | NUMERIC(7, 2) | não |  |
| substituto_id | INTEGER | sim | → produtos.id |

## prd_fichas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| produto_id | INTEGER | não | → produtos.id |
| versao | INTEGER | não |  |
| validade_inicio | DATE | não |  |
| validade_fim | DATE | sim |  |
| quantidade_base | NUMERIC(15, 4) | não |  |
| unidade | VARCHAR(6) | não |  |
| rendimento_esperado | NUMERIC(7, 2) | não |  |
| metodo_producao | VARCHAR(10) | não |  |
| planta | VARCHAR(40) | sim |  |
| status | VARCHAR(10) | não |  |
| observacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, produto_id, versao)

## prd_inspecao_medicoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| inspecao_id | INTEGER | não | → prd_inspecoes.id |
| caracteristica | VARCHAR(80) | não |  |
| valor | NUMERIC(15, 6) | sim |  |
| limite_inferior | NUMERIC(15, 6) | sim |  |
| limite_superior | NUMERIC(15, 6) | sim |  |
| conforme | BOOLEAN | sim |  |

## prd_inspecoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| ordem_id | INTEGER | não | → prd_ordens.id |
| operacao_id | INTEGER | não | → prd_ordem_operacoes.id |
| ponto_controle | VARCHAR(80) | não |  |
| amostra | INTEGER | não |  |
| parametro_medido | VARCHAR(80) | sim |  |
| limite_especificacao | VARCHAR(80) | sim |  |
| inspetor | VARCHAR(80) | sim |  |
| evidencia | VARCHAR(255) | sim |  |
| resultado | VARCHAR(12) | não |  |
| registrada_em | DATETIME | sim |  |
| registrada_por | INTEGER | sim | → usuarios.id |
| observacao | VARCHAR(500) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prd_mps

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| produto_id | INTEGER | não | → produtos.id |
| local_id | INTEGER | não | → locais_estoque.id |
| familia | VARCHAR(40) | sim |  |
| planta | VARCHAR(40) | sim |  |
| estoque_inicial | NUMERIC(15, 4) | não |  |
| status | VARCHAR(10) | não |  |
| centro_gargalo_id | INTEGER | sim | → prd_centros_trabalho.id |
| observacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prd_mps_semanas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| mps_id | INTEGER | não | → prd_mps.id |
| semana | DATE | não |  |
| demanda_prevista | NUMERIC(15, 4) | não |  |
| demanda_confirmada | NUMERIC(15, 4) | não |  |
| quantidade_fabricar | NUMERIC(15, 4) | não |  |
| estoque_projetado | NUMERIC(15, 4) | não |  |
| carga_horas | NUMERIC(15, 4) | não |  |
| capacidade_disponivel | NUMERIC(15, 4) | não |  |

## prd_mrp

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| local_id | INTEGER | não | → locais_estoque.id |
| data_base | DATE | não |  |
| horizonte_dias | INTEGER | não |  |
| considerar_pedidos | BOOLEAN | não |  |
| considerar_mps | BOOLEAN | não |  |
| considerar_ordens | BOOLEAN | não |  |
| considerar_compras | BOOLEAN | não |  |
| status | VARCHAR(10) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| requisicao_id | INTEGER | sim | → requisicoes.id |
| observacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prd_mrp_demandas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| mrp_id | INTEGER | não | → prd_mrp.id |
| produto_id | INTEGER | não | → produtos.id |
| origem | VARCHAR(10) | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| data | DATE | não |  |
| referencia | VARCHAR(60) | sim |  |

## prd_mrp_recomendacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| mrp_id | INTEGER | não | → prd_mrp.id |
| produto_id | INTEGER | não | → produtos.id |
| nivel | INTEGER | não |  |
| origem | VARCHAR(8) | não |  |
| fonte | VARCHAR(10) | não |  |
| politica_lote | VARCHAR(6) | não |  |
| necessidade_bruta | NUMERIC(15, 4) | não |  |
| estoque_disponivel | NUMERIC(15, 4) | não |  |
| recebimento_planejado | NUMERIC(15, 4) | não |  |
| estoque_seguranca | NUMERIC(15, 4) | não |  |
| necessidade_liquida | NUMERIC(15, 4) | não |  |
| quantidade_sugerida | NUMERIC(15, 4) | não |  |
| data_necessaria | DATE | não |  |
| data_liberacao | DATE | não |  |
| lead_time_dias | INTEGER | não |  |
| atrasada | BOOLEAN | não |  |
| status | VARCHAR(10) | não |  |
| ordem_id | INTEGER | sim | → prd_ordens.id |
| requisicao_id | INTEGER | sim | → requisicoes.id |

## prd_ordem_componentes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ordem_id | INTEGER | não | → prd_ordens.id |
| produto_id | INTEGER | não | → produtos.id |
| quantidade_prevista | NUMERIC(15, 4) | não |  |
| quantidade_reservada | NUMERIC(15, 4) | não |  |
| quantidade_consumida | NUMERIC(15, 4) | não |  |
| custo_padrao_unitario | NUMERIC(15, 4) | não |  |
| custo_real | NUMERIC(15, 2) | não |  |
| perda_percentual | NUMERIC(7, 2) | não |  |
| lote_id | INTEGER | sim | → est_lotes.id |

## prd_ordem_operacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| ordem_id | INTEGER | não | → prd_ordens.id |
| sequencia | INTEGER | não |  |
| descricao | VARCHAR(80) | não |  |
| centro_trabalho_id | INTEGER | não | → prd_centros_trabalho.id |
| horas_previstas | NUMERIC(15, 4) | não |  |
| horas_realizadas | NUMERIC(15, 4) | não |  |
| quantidade_boa | NUMERIC(15, 4) | não |  |
| quantidade_refugo | NUMERIC(15, 4) | não |  |
| inspecao | BOOLEAN | não |  |
| status | VARCHAR(12) | não |  |

## prd_ordens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| produto_id | INTEGER | não | → produtos.id |
| quantidade | NUMERIC(15, 4) | não |  |
| unidade | VARCHAR(6) | não |  |
| ficha_id | INTEGER | sim | → prd_fichas.id |
| roteiro_id | INTEGER | sim | → prd_roteiros.id |
| planta | VARCHAR(40) | sim |  |
| data_inicio_prevista | DATE | não |  |
| data_fim_prevista | DATE | não |  |
| local_origem_id | INTEGER | não | → locais_estoque.id |
| local_destino_id | INTEGER | não | → locais_estoque.id |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| prioridade | VARCHAR(8) | não |  |
| tipo | VARCHAR(10) | não |  |
| origem | VARCHAR(10) | não |  |
| mrp_id | INTEGER | sim | → prd_mrp.id |
| reserva_id | INTEGER | sim | → est_reservas.id |
| status | VARCHAR(12) | não |  |
| quantidade_apontada | NUMERIC(15, 4) | não |  |
| quantidade_produzida | NUMERIC(15, 4) | não |  |
| quantidade_refugo | NUMERIC(15, 4) | não |  |
| custo_padrao_material | NUMERIC(15, 2) | não |  |
| custo_padrao_mao_obra | NUMERIC(15, 2) | não |  |
| custo_padrao_indireto | NUMERIC(15, 2) | não |  |
| custo_padrao_unitario | NUMERIC(15, 4) | não |  |
| liberada_em | DATETIME | sim |  |
| iniciada_em | DATETIME | sim |  |
| concluida_em | DATETIME | sim |  |
| motivo_cancelamento | VARCHAR(255) | sim |  |
| observacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prd_parada_ocorrencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| parada_id | INTEGER | não | → prd_paradas.id |
| motivo | VARCHAR(120) | não |  |
| duracao_minutos | INTEGER | não |  |
| custo | NUMERIC(15, 2) | não |  |

## prd_paradas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| centro_trabalho_id | INTEGER | não | → prd_centros_trabalho.id |
| ordem_id | INTEGER | sim | → prd_ordens.id |
| equipamento | VARCHAR(80) | sim |  |
| inicio | DATETIME | não |  |
| fim | DATETIME | sim |  |
| duracao_minutos | INTEGER | não |  |
| planejada | BOOLEAN | não |  |
| categoria_perda | VARCHAR(15) | não |  |
| motivo_parada | VARCHAR(20) | não |  |
| responsavel_tratamento | VARCHAR(80) | sim |  |
| tratativa | TEXT | sim |  |
| custo | NUMERIC(15, 2) | não |  |
| status | VARCHAR(10) | não |  |
| motivo_cancelamento | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prd_param_planejamento

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| produto_id | INTEGER | não | → produtos.id |
| origem | VARCHAR(8) | não |  |
| politica_lote | VARCHAR(6) | não |  |
| lote | NUMERIC(15, 4) | não |  |
| lote_multiplo | NUMERIC(15, 4) | não |  |
| lead_time_dias | INTEGER | não |  |
| estoque_seguranca | NUMERIC(15, 4) | não |  |
| familia | VARCHAR(40) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, produto_id)

## prd_parametros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | único → coligadas.id |
| conta_materiais_id | INTEGER | sim | → plano_contas.id |
| conta_processo_id | INTEGER | sim | → plano_contas.id |
| conta_acabados_id | INTEGER | sim | → plano_contas.id |
| conta_mao_obra_id | INTEGER | sim | → plano_contas.id |
| conta_indiretos_id | INTEGER | sim | → plano_contas.id |
| conta_variacao_id | INTEGER | sim | → plano_contas.id |
| tolerancia_consumo | NUMERIC(7, 2) | não |  |
| tolerancia_producao | NUMERIC(7, 2) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id)

## prd_requisicao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| requisicao_id | INTEGER | não | → prd_requisicoes.id |
| componente_id | INTEGER | não | → prd_ordem_componentes.id |
| produto_id | INTEGER | não | → produtos.id |
| quantidade_requerida | NUMERIC(15, 4) | não |  |
| quantidade_liberada | NUMERIC(15, 4) | não |  |
| lote_id | INTEGER | sim | → est_lotes.id |
| custo_unitario | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |

## prd_requisicoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| ordem_id | INTEGER | não | → prd_ordens.id |
| tipo | VARCHAR(10) | não |  |
| local_id | INTEGER | não | → locais_estoque.id |
| local_aplicacao | VARCHAR(80) | sim |  |
| data_retirada | DATE | não |  |
| operador | VARCHAR(80) | sim |  |
| justificativa_excesso | VARCHAR(255) | sim |  |
| valor_total | NUMERIC(15, 2) | não |  |
| status | VARCHAR(10) | não |  |
| atendida_em | DATETIME | sim |  |
| atendida_por | INTEGER | sim | → usuarios.id |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prd_retrabalho_etapas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| retrabalho_id | INTEGER | não | → prd_retrabalhos.id |
| sequencia | INTEGER | não |  |
| etapa | VARCHAR(80) | não |  |
| data_prevista | DATE | sim |  |
| equipe | VARCHAR(80) | não |  |
| centro_trabalho_id | INTEGER | sim | → prd_centros_trabalho.id |
| horas_previstas | NUMERIC(15, 4) | não |  |
| horas_realizadas | NUMERIC(15, 4) | não |  |
| resultado | VARCHAR(120) | sim |  |

## prd_retrabalhos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| ordem_origem_id | INTEGER | não | → prd_ordens.id |
| produto_id | INTEGER | não | → produtos.id |
| local_id | INTEGER | não | → locais_estoque.id |
| lote_afetado | VARCHAR(40) | sim |  |
| quantidade | NUMERIC(15, 4) | não |  |
| motivo_retrabalho | VARCHAR(255) | não |  |
| plano_correcao | TEXT | não |  |
| custo_extra_estimado | NUMERIC(15, 2) | não |  |
| custo_real | NUMERIC(15, 2) | não |  |
| exige_inspecao_final | BOOLEAN | não |  |
| resultado_inspecao | VARCHAR(10) | sim |  |
| quantidade_recuperada | NUMERIC(15, 4) | não |  |
| quantidade_sucata | NUMERIC(15, 4) | não |  |
| valor_sucata | NUMERIC(15, 2) | não |  |
| solicitante_id | INTEGER | sim | → usuarios.id |
| aprovador_id | INTEGER | não | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| status | VARCHAR(12) | não |  |
| motivo_decisao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prd_roteiro_operacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| roteiro_id | INTEGER | não | → prd_roteiros.id |
| sequencia | INTEGER | não |  |
| descricao | VARCHAR(80) | não |  |
| centro_trabalho_id | INTEGER | não | → prd_centros_trabalho.id |
| tempo_setup | NUMERIC(15, 4) | não |  |
| tempo_ciclo | NUMERIC(15, 4) | não |  |
| inspecao | BOOLEAN | não |  |

## prd_roteiros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| produto_id | INTEGER | não | → produtos.id |
| versao | INTEGER | não |  |
| quantidade_referencia | NUMERIC(15, 4) | não |  |
| validade_inicio | DATE | não |  |
| status | VARCHAR(10) | não |  |
| observacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, produto_id, versao)

## prj_aceites_tecnicos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| entrega_id | INTEGER | não | → prj_entregas.id |
| arquivo_id | INTEGER | sim | → prj_entrega_arquivos.id |
| sha256 | VARCHAR(64) | sim |  |
| resultado | VARCHAR(10) | não |  |
| parecer | TEXT | não |  |
| avaliador_id | INTEGER | não | → usuarios.id |
| data | DATETIME | não |  |

## prj_alocacao_semanas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| alocacao_id | INTEGER | não | → prj_alocacoes.id |
| semana | DATE | não |  |
| horas | NUMERIC(7, 2) | não |  |
| centro_custo_id | INTEGER | sim | → centros_custo.id |

## prj_alocacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| projeto_id | INTEGER | não | → prj_projetos.id |
| atividade_id | INTEGER | sim | → prj_atividades.id |
| papel | VARCHAR(60) | não |  |
| funcionario_id | INTEGER | não | → funcionarios.id |
| horas_previstas | NUMERIC(15, 2) | não |  |
| taxa_custo | NUMERIC(15, 2) | não |  |
| status | VARCHAR(10) | não |  |
| observacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prj_apontamento_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| apontamento_id | INTEGER | não | → prj_apontamentos.id |
| horas | NUMERIC(7, 2) | não |  |
| descricao | VARCHAR(255) | não |  |
| conta_custo_id | INTEGER | sim | → plano_contas.id |

## prj_apontamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| projeto_id | INTEGER | não | → prj_projetos.id |
| numero | INTEGER | não |  |
| atividade_id | INTEGER | não | → prj_atividades.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| data_trabalho | DATE | não |  |
| horas_efetivas | NUMERIC(7, 2) | não |  |
| tipo_apontamento | VARCHAR(12) | não |  |
| atividade_executada | VARCHAR(255) | não |  |
| taxa_aprovada | NUMERIC(15, 2) | não |  |
| valor | NUMERIC(15, 2) | não |  |
| status | VARCHAR(10) | não |  |
| aprovador_id | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| contabilizado | BOOLEAN | não |  |
| motivo | VARCHAR(255) | sim |  |
| criado_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prj_atividades

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| projeto_id | INTEGER | não | → prj_projetos.id |
| codigo | VARCHAR(20) | não |  |
| pai_id | INTEGER | sim | → prj_atividades.id |
| descricao | TEXT | não |  |
| marco | BOOLEAN | não |  |
| entregavel | VARCHAR(150) | não |  |
| esforco_previsto | NUMERIC(15, 2) | não |  |
| custo_previsto | NUMERIC(15, 2) | não |  |
| inicio_previsto | DATE | sim |  |
| fim_previsto | DATE | sim |  |
| inicio_real | DATE | sim |  |
| fim_real | DATE | sim |  |
| percentual_concluido | NUMERIC(5, 2) | não |  |
| status | VARCHAR(12) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (projeto_id, codigo)

## prj_consumo_linhas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| consumo_id | INTEGER | não | → prj_consumos.id |
| produto_id | INTEGER | não | → produtos.id |
| quantidade | NUMERIC(15, 4) | não |  |
| lote_id | INTEGER | sim |  |
| custo_unitario | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |

## prj_consumos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| projeto_id | INTEGER | não | → prj_projetos.id |
| numero | INTEGER | não |  |
| atividade_id | INTEGER | sim | → prj_atividades.id |
| local_id | INTEGER | não | → locais_estoque.id |
| data | DATE | não |  |
| responsavel | VARCHAR(120) | não |  |
| valor_total | NUMERIC(15, 2) | não |  |
| status | VARCHAR(10) | não |  |
| contabilizado | BOOLEAN | não |  |
| motivo | VARCHAR(255) | sim |  |
| criado_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prj_dependencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| atividade_id | INTEGER | não | → prj_atividades.id |
| antecessora_id | INTEGER | não | → prj_atividades.id |
| tipo | VARCHAR(2) | não |  |
| defasagem_dias | INTEGER | não |  |

## prj_despesa_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| despesa_id | INTEGER | não | → prj_despesas.id |
| documento | VARCHAR(60) | não |  |
| tipo | VARCHAR(12) | não |  |
| descricao | VARCHAR(200) | sim |  |
| valor | NUMERIC(15, 2) | não |  |
| status | VARCHAR(12) | não |  |

## prj_despesas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| projeto_id | INTEGER | não | → prj_projetos.id |
| numero | INTEGER | não |  |
| atividade_id | INTEGER | sim | → prj_atividades.id |
| origem | VARCHAR(80) | não |  |
| categoria | VARCHAR(12) | não |  |
| fornecedor_id | INTEGER | sim | → parceiros.id |
| documento_fiscal | VARCHAR(60) | sim |  |
| data_competencia | DATE | não |  |
| vencimento | DATE | sim |  |
| valor_total | NUMERIC(15, 2) | não |  |
| status | VARCHAR(10) | não |  |
| aprovador_id | INTEGER | sim | → usuarios.id |
| titulo_id | INTEGER | sim |  |
| contabilizado | BOOLEAN | não |  |
| motivo | VARCHAR(255) | sim |  |
| criado_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prj_encerramentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| projeto_id | INTEGER | não | único → prj_projetos.id |
| receitas_finais | NUMERIC(15, 2) | não |  |
| custos_finais | NUMERIC(15, 2) | não |  |
| margem | NUMERIC(15, 2) | não |  |
| pendencias | TEXT | não |  |
| termo_encerramento | VARCHAR(255) | não |  |
| data_encerramento | DATE | não |  |
| resultados_entregues | TEXT | não |  |
| aprovador_id | INTEGER | não | → usuarios.id |
| status | VARCHAR(12) | não |  |
| aprovado_em | DATETIME | sim |  |
| motivo | VARCHAR(255) | sim |  |
| criado_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (projeto_id)

## prj_entrega_arquivos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| entrega_id | INTEGER | não | → prj_entregas.id |
| versao_arquivo | INTEGER | não |  |
| nome | VARCHAR(200) | não |  |
| tipo | VARCHAR(100) | não |  |
| tamanho | INTEGER | não |  |
| sha256 | VARCHAR(64) | não |  |
| conteudo | BLOB | não |  |
| enviado_por_id | INTEGER | não | → usuarios.id |
| enviado_em | DATETIME | não |  |

Únicos compostos: (entrega_id, versao_arquivo)

## prj_entrega_checkpoints

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| entrega_id | INTEGER | não | → prj_entregas.id |
| criterio | VARCHAR(200) | não |  |
| evidencia | VARCHAR(255) | não |  |
| resultado | VARCHAR(12) | não |  |

## prj_entrega_revisoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| entrega_origem_id | INTEGER | não | → prj_entregas.id |
| entrega_nova_id | INTEGER | não | único → prj_entregas.id |
| mudanca_id | INTEGER | não | → prj_mudancas.id |
| criada_por_id | INTEGER | não | → usuarios.id |
| criada_em | DATETIME | não |  |

Únicos compostos: (entrega_nova_id)

## prj_entregas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| projeto_id | INTEGER | não | → prj_projetos.id |
| numero | INTEGER | não |  |
| atividade_id | INTEGER | sim | → prj_atividades.id |
| entregavel | VARCHAR(150) | não |  |
| versao | VARCHAR(20) | não |  |
| data_entrega | DATE | não |  |
| responsavel_entrega_id | INTEGER | não | → usuarios.id |
| aceitador | VARCHAR(120) | não |  |
| criterio_aceite | VARCHAR(255) | não |  |
| termo_assinado | VARCHAR(255) | sim |  |
| pendencias | TEXT | sim |  |
| status | VARCHAR(20) | não |  |
| data_aceite | DATE | sim |  |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prj_equipe

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| projeto_id | INTEGER | não | → prj_projetos.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| funcao | VARCHAR(60) | não |  |
| dedicacao_percentual | NUMERIC(5, 2) | não |  |
| inicio | DATE | não |  |
| fim | DATE | sim |  |

## prj_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| projeto_id | INTEGER | não | → prj_projetos.id |
| documento_tipo | VARCHAR(20) | não |  |
| documento_id | INTEGER | não |  |
| acao | VARCHAR(40) | não |  |
| descricao | VARCHAR(500) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| data_hora | DATETIME | não |  |

## prj_importacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| coligada_id | INTEGER | não | → coligadas.id |
| entidade | VARCHAR(12) | não |  |
| arquivo | VARCHAR(120) | não |  |
| simulacao | BOOLEAN | não |  |
| linhas | INTEGER | não |  |
| criadas | INTEGER | não |  |
| rejeitadas | INTEGER | não |  |
| resultado | TEXT | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| data_hora | DATETIME | não |  |

## prj_licoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| encerramento_id | INTEGER | não | → prj_encerramentos.id |
| tema | VARCHAR(120) | não |  |
| ocorrencia | TEXT | não |  |
| acao_futura | TEXT | não |  |

## prj_linhas_base

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| projeto_id | INTEGER | não | → prj_projetos.id |
| numero | INTEGER | não |  |
| nome | VARCHAR(120) | não |  |
| motivo | TEXT | não |  |
| atividades | JSON | não |  |
| orcamento | VARCHAR(30) | sim |  |
| fim_previsto | DATE | sim |  |
| criada_por_id | INTEGER | não | → usuarios.id |
| criada_em | DATETIME | não |  |

Únicos compostos: (projeto_id, numero)

## prj_marcos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| projeto_id | INTEGER | não | → prj_projetos.id |
| atividade_id | INTEGER | sim | → prj_atividades.id |
| descricao | TEXT | não |  |
| data_alvo | DATE | não |  |
| criterio_aceite | VARCHAR(255) | não |  |
| status | VARCHAR(10) | não |  |
| data_atingido | DATE | sim |  |
| evidencia | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prj_medicao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| medicao_id | INTEGER | não | → prj_medicoes.id |
| servico | VARCHAR(120) | não |  |
| unidade | VARCHAR(6) | não |  |
| qtd_contratada | NUMERIC(15, 4) | não |  |
| qtd_medida | NUMERIC(15, 4) | não |  |
| preco_unitario | NUMERIC(15, 4) | não |  |
| valor | NUMERIC(15, 2) | não |  |

## prj_medicoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| projeto_id | INTEGER | não | → prj_projetos.id |
| numero | INTEGER | não |  |
| contrato_id | INTEGER | sim |  |
| atividade_id | INTEGER | sim | → prj_atividades.id |
| periodo_inicio | DATE | não |  |
| periodo_fim | DATE | não |  |
| percentual_fisico_medido | NUMERIC(5, 2) | não |  |
| quantidade_medida | NUMERIC(15, 4) | não |  |
| unidade | VARCHAR(6) | não |  |
| preco_unitario | NUMERIC(15, 4) | não |  |
| valor_medicao | NUMERIC(15, 2) | não |  |
| evidencia | VARCHAR(255) | sim |  |
| fiscal_responsavel_id | INTEGER | não | → usuarios.id |
| status | VARCHAR(12) | não |  |
| aprovador_id | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| vencimento | DATE | sim |  |
| titulo_id | INTEGER | sim |  |
| contabilizado | BOOLEAN | não |  |
| motivo | VARCHAR(255) | sim |  |
| criado_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prj_mudanca_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| mudanca_id | INTEGER | não | → prj_mudancas.id |
| entregavel | VARCHAR(150) | não |  |
| atividade_id | INTEGER | sim | → prj_atividades.id |
| custo_delta | NUMERIC(15, 2) | não |  |
| prazo_delta | INTEGER | não |  |

## prj_mudancas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| projeto_id | INTEGER | não | → prj_projetos.id |
| numero | INTEGER | não |  |
| solicitante | VARCHAR(120) | não |  |
| descricao | TEXT | não |  |
| justificativa | TEXT | não |  |
| risco | VARCHAR(255) | sim |  |
| aprovacao_patrocinador | VARCHAR(120) | sim |  |
| impacto_custo | NUMERIC(15, 2) | não |  |
| impacto_prazo | INTEGER | não |  |
| orcamento_anterior | NUMERIC(15, 2) | sim |  |
| fim_anterior | DATE | sim |  |
| status | VARCHAR(10) | não |  |
| aprovador_id | INTEGER | sim | → usuarios.id |
| motivo | VARCHAR(255) | sim |  |
| criado_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## prj_parametros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | PK → coligadas.id |
| conta_custo_id | INTEGER | sim | → plano_contas.id |
| conta_mao_obra_id | INTEGER | sim | → plano_contas.id |
| conta_estoque_id | INTEGER | sim | → plano_contas.id |
| conta_fornecedores_id | INTEGER | sim | → plano_contas.id |
| conta_clientes_id | INTEGER | sim | → plano_contas.id |
| conta_receita_id | INTEGER | sim | → plano_contas.id |
| natureza_receber_id | INTEGER | sim | → naturezas_financeiras.id |
| natureza_pagar_id | INTEGER | sim | → naturezas_financeiras.id |
| prazo_faturamento_dias | INTEGER | não |  |
| capacidade_semanal_horas | NUMERIC(7, 2) | não |  |
| limite_risco_alto | INTEGER | não |  |
| taxa_hora_padrao | NUMERIC(15, 2) | não |  |
| permite_estouro_orcamento | BOOLEAN | não |  |

## prj_projeto_contratos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| projeto_id | INTEGER | não | → prj_projetos.id |
| contrato_id | INTEGER | não | → ctr_contratos.id |
| papel | VARCHAR(14) | não |  |
| observacao | VARCHAR(255) | sim |  |

Únicos compostos: (projeto_id, contrato_id)

## prj_projeto_empresas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| projeto_id | INTEGER | não | → prj_projetos.id |
| parceiro_id | INTEGER | não | → parceiros.id |
| papel | VARCHAR(14) | não |  |
| inicio | DATE | não |  |
| fim | DATE | sim |  |

Únicos compostos: (projeto_id, parceiro_id, papel)

## prj_projetos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(150) | não |  |
| tipo_projeto | VARCHAR(12) | não |  |
| cliente_id | INTEGER | sim | → parceiros.id |
| area_solicitante | VARCHAR(80) | sim |  |
| patrocinador | VARCHAR(120) | não |  |
| gerente_id | INTEGER | não | → usuarios.id |
| objetivo | TEXT | não |  |
| data_inicio | DATE | não |  |
| fim_previsto | DATE | não |  |
| local_execucao | VARCHAR(200) | sim |  |
| orcamento | NUMERIC(15, 2) | não |  |
| orcamento_original | NUMERIC(15, 2) | não |  |
| fim_previsto_original | DATE | sim |  |
| valor_contratado | NUMERIC(15, 2) | não |  |
| prioridade | VARCHAR(8) | não |  |
| moeda | VARCHAR(3) | não |  |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| centro_resultado | VARCHAR(60) | sim |  |
| contrato_id | INTEGER | sim |  |
| local_estoque_id | INTEGER | sim | → locais_estoque.id |
| status | VARCHAR(12) | não |  |
| data_inicio_real | DATE | sim |  |
| data_encerramento | DATE | sim |  |
| motivo | VARCHAR(255) | sim |  |
| criado_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## prj_requisicoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| projeto_id | INTEGER | não | → prj_projetos.id |
| atividade_id | INTEGER | sim | → prj_atividades.id |
| requisicao_id | INTEGER | não | único → requisicoes.id |
| criado_em | DATETIME | não |  |
| criado_por | INTEGER | sim | → usuarios.id |

Únicos compostos: (requisicao_id)

## prj_risco_planos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| risco_id | INTEGER | não | → prj_riscos.id |
| acao | VARCHAR(200) | não |  |
| responsavel_id | INTEGER | não | → usuarios.id |
| prazo | DATE | não |  |
| evidencia | VARCHAR(255) | sim |  |
| concluido | BOOLEAN | não |  |

## prj_riscos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| projeto_id | INTEGER | não | → prj_projetos.id |
| numero | INTEGER | não |  |
| tipo | VARCHAR(11) | não |  |
| titulo | VARCHAR(150) | não |  |
| categoria | VARCHAR(12) | não |  |
| probabilidade | INTEGER | não |  |
| impacto | INTEGER | não |  |
| exposicao | INTEGER | não |  |
| responsavel_id | INTEGER | não | → usuarios.id |
| plano_resposta | TEXT | não |  |
| prazo_acao | DATE | não |  |
| status | VARCHAR(14) | não |  |
| motivo | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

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

## ptl_alteracoes_cadastro

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| conta_id | INTEGER | não | → ptl_contas.id |
| parceiro_id | INTEGER | não | → parceiros.id |
| dados | TEXT | não |  |
| justificativa | VARCHAR(255) | sim |  |
| status | VARCHAR(10) | não |  |
| motivo | VARCHAR(255) | sim |  |
| decidido_por | INTEGER | sim | → usuarios.id |
| decidido_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ptl_avaliacao_respostas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| avaliacao_id | INTEGER | não | → ptl_avaliacoes.id |
| data | DATETIME | não |  |
| autor | VARCHAR(10) | não |  |
| responsavel | VARCHAR(120) | não |  |
| mensagem | VARCHAR(1000) | não |  |

## ptl_avaliacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| conta_id | INTEGER | não | → ptl_contas.id |
| parceiro_id | INTEGER | não | → parceiros.id |
| coligada_id | INTEGER | não | → coligadas.id |
| movimento_id | INTEGER | sim | → movimentos.id |
| chamado_id | INTEGER | sim | → srv_chamados.id |
| nota | INTEGER | não |  |
| comentario | VARCHAR(1000) | sim |  |
| categoria_problema | VARCHAR(12) | sim |  |
| contato_preferido | VARCHAR(10) | não |  |
| status | VARCHAR(10) | não |  |
| chamado_gerado_id | INTEGER | sim | → srv_chamados.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ptl_aviso_volumes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| aviso_id | INTEGER | não | → ptl_avisos_embarque.id |
| identificador | VARCHAR(40) | não |  |
| peso | NUMERIC(15, 4) | não |  |
| dimensoes | VARCHAR(40) | sim |  |
| conteudo | VARCHAR(200) | sim |  |

## ptl_avisos_embarque

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| conta_id | INTEGER | não | → ptl_contas.id |
| parceiro_id | INTEGER | não | → parceiros.id |
| ordem_id | INTEGER | não | → ordens_compra.id |
| data_expedicao | DATE | não |  |
| previsao_chegada | DATE | não |  |
| transportadora | VARCHAR(120) | não |  |
| chave_cte | VARCHAR(44) | sim |  |
| volumes | INTEGER | não |  |
| peso_bruto | NUMERIC(15, 4) | não |  |
| numero_rastreio | VARCHAR(60) | sim |  |
| chave_nfe | VARCHAR(44) | sim |  |
| nota_xml | TEXT | sim |  |
| status | VARCHAR(10) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ptl_carrinho_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| carrinho_id | INTEGER | não | → ptl_carrinhos.id |
| produto_id | INTEGER | não | → produtos.id |
| quantidade | NUMERIC(15, 4) | não |  |

Únicos compostos: (carrinho_id, produto_id)

## ptl_carrinhos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| conta_id | INTEGER | não | → ptl_contas.id |
| status | VARCHAR(10) | não |  |
| cupom_id | INTEGER | sim | → ptl_cupons.id |
| endereco_entrega_id | INTEGER | sim | → cad_enderecos.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ptl_config

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | único → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| tipo_pedido_id | INTEGER | sim | → tipos_movimento.id |
| tabela_preco_id | INTEGER | sim | → tabelas_preco.id |
| convenio_id | INTEGER | sim | → cob_convenios.id |
| condicoes | VARCHAR(200) | sim |  |
| valor_minimo_pedido | NUMERIC(15, 2) | não |  |
| prazo_entrega_dias | INTEGER | não |  |
| prazo_sem_estoque_dias | INTEGER | não |  |
| dias_devolucao | INTEGER | não |  |
| aceita_autocadastro | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id)

## ptl_contas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| tipo | VARCHAR(10) | não |  |
| parceiro_id | INTEGER | não | → parceiros.id |
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| nome | VARCHAR(120) | não |  |
| email | VARCHAR(160) | não |  |
| senha_hash | VARCHAR(100) | sim |  |
| status | VARCHAR(10) | não |  |
| convite_hash | VARCHAR(64) | sim |  |
| convite_expira | DATETIME | sim |  |
| tentativas_falhas | INTEGER | não |  |
| bloqueado_ate | DATETIME | sim |  |
| motivo_bloqueio | VARCHAR(255) | sim |  |
| ultimo_acesso | DATETIME | sim |  |
| termos_aceitos_em | DATETIME | sim |  |
| consentimento_marketing | BOOLEAN | não |  |
| convidado_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (tipo, email)

## ptl_cupons

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| descricao | VARCHAR(120) | sim |  |
| percentual | NUMERIC(5, 2) | não |  |
| valor_minimo | NUMERIC(15, 2) | não |  |
| validade_inicio | DATE | sim |  |
| validade_fim | DATE | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## ptl_devolucao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| devolucao_id | INTEGER | não | → ptl_devolucoes.id |
| movimento_item_id | INTEGER | não | → movimento_itens.id |
| quantidade | NUMERIC(15, 4) | não |  |
| motivo | VARCHAR(255) | sim |  |
| resultado_inspecao | VARCHAR(255) | sim |  |
| aprovado | BOOLEAN | sim |  |

## ptl_devolucoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| conta_id | INTEGER | não | → ptl_contas.id |
| parceiro_id | INTEGER | não | → parceiros.id |
| movimento_id | INTEGER | não | → movimentos.id |
| condicao_produto | VARCHAR(14) | não |  |
| forma_reembolso | VARCHAR(10) | não |  |
| motivo | VARCHAR(500) | não |  |
| fotos | TEXT | sim |  |
| status | VARCHAR(16) | não |  |
| parecer | VARCHAR(500) | sim |  |
| devolucao_movimento_id | INTEGER | sim | → movimentos.id |
| decidido_por | INTEGER | sim | → usuarios.id |
| decidido_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ptl_documentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| conta_id | INTEGER | não | → ptl_contas.id |
| parceiro_id | INTEGER | não | → parceiros.id |
| tipo | VARCHAR(20) | não |  |
| numero | VARCHAR(60) | sim |  |
| emissao | DATE | sim |  |
| validade | DATE | sim |  |
| arquivo_nome | VARCHAR(150) | não |  |
| arquivo_tipo | VARCHAR(80) | não |  |
| sha256 | VARCHAR(64) | não |  |
| arquivo | BLOB | não |  |
| status | VARCHAR(10) | não |  |
| motivo | VARCHAR(255) | sim |  |
| documento_cadastro_id | INTEGER | sim | → cad_fornecedor_documentos.id |
| decidido_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ptl_fornecedor_perfis

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| parceiro_id | INTEGER | não | único → parceiros.id |
| segmento_atuacao | VARCHAR(80) | sim |  |
| representante | VARCHAR(120) | sim |  |
| contato_autorizado | VARCHAR(120) | sim |  |
| banco | VARCHAR(3) | sim |  |
| agencia | VARCHAR(10) | sim |  |
| conta | VARCHAR(20) | sim |  |
| chave_pix | VARCHAR(77) | sim |  |
| sem_conflito_interesse | BOOLEAN | sim |  |
| declaracao_conflito | VARCHAR(1000) | sim |  |
| nda_aceito_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (parceiro_id)

## ptl_gateways

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | único → coligadas.id |
| provedor | VARCHAR(14) | não |  |
| ambiente | VARCHAR(10) | não |  |
| base_url | VARCHAR(300) | não |  |
| chave_publica | VARCHAR(200) | sim |  |
| segredos | BLOB | sim |  |
| conta_bancaria_id | INTEGER | não | → contas_bancarias.id |
| parcelas_maximas | INTEGER | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id)

## ptl_mensagens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| contexto | VARCHAR(10) | não |  |
| referencia_id | INTEGER | não |  |
| parceiro_id | INTEGER | não | → parceiros.id |
| autor | VARCHAR(10) | não |  |
| autor_nome | VARCHAR(120) | não |  |
| data | DATETIME | não |  |
| conteudo | VARCHAR(2000) | não |  |
| lida | BOOLEAN | não |  |

## ptl_notas_enviadas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| conta_id | INTEGER | não | → ptl_contas.id |
| parceiro_id | INTEGER | não | → parceiros.id |
| ordem_id | INTEGER | não | → ordens_compra.id |
| nota_id | INTEGER | não | único → cmp_notas.id |
| chave | VARCHAR(44) | sim |  |
| xml | TEXT | sim |  |
| danfe_nome | VARCHAR(150) | sim |  |
| danfe | BLOB | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (nota_id)

## ptl_ocorrencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| conta_id | INTEGER | não | → ptl_contas.id |
| parceiro_id | INTEGER | não | → parceiros.id |
| coligada_id | INTEGER | não | → coligadas.id |
| ordem_id | INTEGER | não | → ordens_compra.id |
| tipo | VARCHAR(12) | não |  |
| descricao | VARCHAR(2000) | não |  |
| data_ocorrencia | DATE | não |  |
| proposta_solucao | VARCHAR(1000) | sim |  |
| responsavel_resolucao | VARCHAR(120) | sim |  |
| prazo | DATE | sim |  |
| fotos | TEXT | sim |  |
| status | VARCHAR(12) | não |  |
| solucao | VARCHAR(1000) | sim |  |
| resolvida_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ptl_pagamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| pedido_id | INTEGER | não | único → ptl_pedidos.id |
| coligada_id | INTEGER | não | → coligadas.id |
| forma | VARCHAR(10) | não |  |
| titulo_id | INTEGER | não | → titulos.id |
| valor | NUMERIC(15, 2) | não |  |
| cobranca_pix_id | INTEGER | sim | → cob_pix.id |
| boleto_id | INTEGER | sim | → cob_boletos.id |
| gateway_id | INTEGER | sim | → ptl_gateways.id |
| id_externo | VARCHAR(60) | sim |  |
| parcelas | INTEGER | não |  |
| bandeira | VARCHAR(20) | sim |  |
| ultimos_digitos | VARCHAR(4) | sim |  |
| autorizacao | VARCHAR(40) | sim |  |
| status | VARCHAR(10) | não |  |
| status_externo | VARCHAR(40) | sim |  |
| mensagem | VARCHAR(300) | sim |  |
| confirmado_em | DATETIME | sim |  |
| baixa_id | INTEGER | sim | → baixas.id |
| valor_compensado | NUMERIC(15, 2) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (gateway_id, id_externo); (pedido_id)

## ptl_pedidos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| conta_id | INTEGER | não | → ptl_contas.id |
| carrinho_id | INTEGER | não | → ptl_carrinhos.id |
| movimento_id | INTEGER | não | único → movimentos.id |
| cupom_id | INTEGER | sim | → ptl_cupons.id |
| endereco_entrega | VARCHAR(300) | não |  |
| endereco_cobranca | VARCHAR(300) | sim |  |
| transportadora_id | INTEGER | sim | → parceiros.id |
| prazo_frete_dias | INTEGER | sim |  |
| valor_frete | NUMERIC(15, 2) | não |  |
| forma_pagamento | VARCHAR(10) | não |  |
| token_pagamento | VARCHAR(120) | sim |  |
| parcelas | INTEGER | não |  |
| status_pagamento | VARCHAR(12) | não |  |
| antifraude | VARCHAR(10) | não |  |
| antifraude_motivos | TEXT | sim |  |
| termos_aceitos_em | DATETIME | não |  |
| valor_final | NUMERIC(15, 2) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (movimento_id)

## ptl_pre_cadastros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| tipo_pessoa | VARCHAR(1) | não |  |
| nome | VARCHAR(150) | não |  |
| cpf_cnpj | VARCHAR(14) | não |  |
| email | VARCHAR(160) | não |  |
| telefone | VARCHAR(30) | sim |  |
| inscricao_estadual | VARCHAR(20) | sim |  |
| cep | VARCHAR(8) | sim |  |
| logradouro | VARCHAR(150) | não |  |
| numero | VARCHAR(20) | sim |  |
| complemento | VARCHAR(80) | sim |  |
| bairro | VARCHAR(80) | sim |  |
| cidade | VARCHAR(80) | não |  |
| uf | VARCHAR(2) | não |  |
| codigo_ibge | VARCHAR(7) | sim |  |
| termos_aceitos_em | DATETIME | não |  |
| consentimento_marketing | BOOLEAN | não |  |
| ip | VARCHAR(45) | sim |  |
| status | VARCHAR(10) | não |  |
| motivo | VARCHAR(255) | sim |  |
| parceiro_id | INTEGER | sim | → parceiros.id |
| conta_id | INTEGER | sim | → ptl_contas.id |
| decidido_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## ptl_sessoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| jti | VARCHAR(40) | não | único |
| conta_id | INTEGER | não | → ptl_contas.id |
| escopo | VARCHAR(20) | não |  |
| criada_em | DATETIME | não |  |
| expira_em | DATETIME | não |  |
| ultimo_uso | DATETIME | não |  |
| ip | VARCHAR(45) | sim |  |
| revogada | BOOLEAN | não |  |

Únicos compostos: (jti)

## qua_auditoria_achados

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| auditoria_id | INTEGER | não | → qua_auditorias.id |
| requisito | VARCHAR(120) | não |  |
| descricao | VARCHAR(500) | não |  |
| evidencia | VARCHAR(300) | não |  |
| gravidade | VARCHAR(10) | não |  |
| nao_conformidade_id | INTEGER | sim | → qua_nao_conformidades.id |

## qua_auditorias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| programa_auditoria | VARCHAR(80) | não |  |
| norma_criterio | VARCHAR(120) | não |  |
| processo | VARCHAR(80) | não |  |
| auditor | VARCHAR(120) | não |  |
| auditado | VARCHAR(120) | não |  |
| data_prevista | DATE | não |  |
| data_realizada | DATE | sim |  |
| escopo | VARCHAR(500) | não |  |
| achados_resumo | VARCHAR(1000) | sim |  |
| plano_tratamento | VARCHAR(1000) | sim |  |
| status | VARCHAR(12) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## qua_calibracao_pontos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| calibracao_id | INTEGER | não | → qua_calibracoes.id |
| grandeza | VARCHAR(60) | não |  |
| valor_padrao | NUMERIC(15, 6) | não |  |
| valor_medido | NUMERIC(15, 6) | não |  |
| desvio | NUMERIC(15, 6) | não |  |

## qua_calibracoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| instrumento_id | INTEGER | não | → qua_instrumentos.id |
| numero | INTEGER | não |  |
| tipo_calibracao | VARCHAR(12) | não |  |
| laboratorio | VARCHAR(120) | não |  |
| acreditacao | VARCHAR(40) | sim |  |
| data_execucao | DATE | não |  |
| proxima_validade | DATE | não |  |
| incerteza | NUMERIC(15, 6) | sim |  |
| certificado | VARCHAR(300) | sim |  |
| resultado | VARCHAR(10) | sim |  |
| status | VARCHAR(10) | não |  |
| efetivado_por | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## qua_capa_acao_tipos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| acao_id | INTEGER | não | único → qua_capa_acoes.id |
| tipo | VARCHAR(10) | não |  |

Únicos compostos: (acao_id)

## qua_capa_acoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| capa_id | INTEGER | não | → qua_capas.id |
| descricao | VARCHAR(300) | não |  |
| responsavel_id | INTEGER | não | → usuarios.id |
| prazo | DATE | não |  |
| evidencia | VARCHAR(300) | sim |  |
| status | VARCHAR(10) | não |  |
| concluida_em | DATE | sim |  |

## qua_capa_reaberturas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| capa_id | INTEGER | não | → qua_capas.id |
| motivo | TEXT | não |  |
| data | DATETIME | não |  |
| por_id | INTEGER | não | → usuarios.id |

## qua_capa_verificacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| capa_id | INTEGER | não | → qua_capas.id |
| data | DATE | não |  |
| periodo_inicio | DATE | não |  |
| periodo_fim | DATE | não |  |
| amostra | INTEGER | não |  |
| ocorrencias | INTEGER | não |  |
| resultado | VARCHAR(9) | não |  |
| evidencia | TEXT | não |  |
| avaliador_id | INTEGER | não | → usuarios.id |

## qua_capas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| tipo | VARCHAR(10) | não |  |
| nao_conformidade_id | INTEGER | sim | → qua_nao_conformidades.id |
| titulo | VARCHAR(200) | não |  |
| causa_raiz | VARCHAR(1000) | não |  |
| metodo_analise | VARCHAR(14) | não |  |
| acao_imediata | VARCHAR(500) | não |  |
| acao_corretiva | VARCHAR(1000) | não |  |
| dono_id | INTEGER | não | → usuarios.id |
| data_limite | DATE | não |  |
| criterio_eficacia | VARCHAR(500) | não |  |
| status | VARCHAR(14) | não |  |
| eficaz | BOOLEAN | sim |  |
| verificacao | VARCHAR(500) | sim |  |
| verificado_por | INTEGER | sim | → usuarios.id |
| verificado_em | DATE | sim |  |
| motivo_cancelamento | VARCHAR(300) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## qua_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| documento_tipo | VARCHAR(20) | não |  |
| documento_id | INTEGER | não |  |
| acao | VARCHAR(40) | não |  |
| descricao | VARCHAR(500) | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| data_hora | DATETIME | não |  |

## qua_homologacao_criterios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| homologacao_id | INTEGER | não | → qua_homologacoes.id |
| criterio | VARCHAR(80) | não |  |
| peso | NUMERIC(6, 2) | não |  |
| nota | NUMERIC(5, 2) | não |  |
| evidencia | VARCHAR(300) | sim |  |

## qua_homologacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| numero | INTEGER | não |  |
| fornecedor_id | INTEGER | não | → parceiros.id |
| categoria | VARCHAR(14) | não |  |
| avaliacao_capacidade | VARCHAR(500) | sim |  |
| questionario | VARCHAR(1000) | sim |  |
| certificacao | VARCHAR(120) | sim |  |
| certificacao_validade | DATE | sim |  |
| criticidade | VARCHAR(6) | não |  |
| documentos_legais | VARCHAR(500) | sim |  |
| pontuacao | NUMERIC(6, 2) | não |  |
| status | VARCHAR(22) | não |  |
| validade | DATE | sim |  |
| justificativa | VARCHAR(500) | sim |  |
| avaliado_por | INTEGER | sim | → usuarios.id |
| avaliado_em | DATE | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## qua_indicador_serie

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| indicador_id | INTEGER | não | → qua_indicadores.id |
| competencia | DATE | não |  |
| valor | NUMERIC(15, 4) | não |  |
| meta | NUMERIC(15, 4) | não |  |
| variacao | NUMERIC(15, 4) | não |  |
| resultado | VARCHAR(14) | não |  |
| origem | VARCHAR(10) | não |  |
| custo_nao_qualidade | NUMERIC(15, 2) | não |  |
| plano_melhoria | TEXT | sim |  |
| capa_id | INTEGER | sim | → qua_capas.id |

Únicos compostos: (indicador_id, competencia)

## qua_indicadores

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| indicador | VARCHAR(120) | não |  |
| processo | VARCHAR(80) | não |  |
| metrica | VARCHAR(30) | não |  |
| unidade | VARCHAR(10) | não |  |
| sentido | VARCHAR(14) | não |  |
| meta | NUMERIC(15, 4) | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## qua_inspecao_amostras

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| inspecao_id | INTEGER | não | → qua_inspecoes.id |
| codigo_amostra | VARCHAR(30) | não |  |
| parametro | VARCHAR(80) | sim |  |
| medida | NUMERIC(15, 4) | sim |  |
| observacao | VARCHAR(200) | sim |  |
| status | VARCHAR(14) | não |  |

## qua_inspecoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| tipo | VARCHAR(10) | não |  |
| plano_id | INTEGER | sim | → qua_planos.id |
| produto_id | INTEGER | não | → produtos.id |
| local_id | INTEGER | sim | → locais_estoque.id |
| localizacao | VARCHAR(60) | sim |  |
| lote_id | INTEGER | sim | → est_lotes.id |
| ordem_ref | VARCHAR(60) | sim |  |
| etapa | VARCHAR(60) | sim |  |
| motivo | VARCHAR(14) | não |  |
| plano_amostragem | VARCHAR(120) | não |  |
| tamanho_amostra | INTEGER | não |  |
| instrumento_id | INTEGER | sim | → qua_instrumentos.id |
| inspetor_id | INTEGER | sim | → usuarios.id |
| data_analise | DATE | sim |  |
| status | VARCHAR(12) | não |  |
| bloquear_lote | BOOLEAN | não |  |
| bloqueou_lote | BOOLEAN | não |  |
| resultado | VARCHAR(500) | sim |  |
| nao_conformidade_id | INTEGER | sim | → qua_nao_conformidades.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## qua_instrumentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| descricao | VARCHAR(120) | não |  |
| tipo | VARCHAR(40) | sim |  |
| fabricante | VARCHAR(60) | sim |  |
| numero_serie | VARCHAR(40) | sim |  |
| faixa | VARCHAR(60) | sim |  |
| tolerancia | NUMERIC(15, 6) | não |  |
| periodicidade_meses | INTEGER | não |  |
| localizacao | VARCHAR(60) | sim |  |
| status | VARCHAR(10) | não |  |
| proxima_validade | DATE | sim |  |
| motivo_bloqueio | VARCHAR(300) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## qua_nao_conformidades

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| origem | VARCHAR(14) | não |  |
| origem_tipo | VARCHAR(20) | sim |  |
| origem_id | INTEGER | sim |  |
| data | DATE | não |  |
| descricao | VARCHAR(1000) | não |  |
| severidade | VARCHAR(8) | não |  |
| produto_id | INTEGER | sim | → produtos.id |
| lote_id | INTEGER | sim | → est_lotes.id |
| servico_afetado | VARCHAR(120) | sim |  |
| quantidade | NUMERIC(15, 4) | não |  |
| responsavel_id | INTEGER | não | → usuarios.id |
| fornecedor_id | INTEGER | sim | → parceiros.id |
| cliente_id | INTEGER | sim | → parceiros.id |
| bloqueio_estoque | BOOLEAN | não |  |
| quarentena_id | INTEGER | sim |  |
| causa_provavel | VARCHAR(500) | sim |  |
| disposicao | VARCHAR(16) | sim |  |
| custo | NUMERIC(15, 2) | não |  |
| status | VARCHAR(14) | não |  |
| encerrada_em | DATE | sim |  |
| motivo_cancelamento | VARCHAR(300) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## qua_nc_causas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| tratamento_id | INTEGER | não | → qua_nc_tratamentos.id |
| metodo | VARCHAR(14) | não |  |
| hipotese | TEXT | não |  |
| prova | TEXT | não |  |
| status | VARCHAR(10) | não |  |
| avaliada_por_id | INTEGER | sim | → usuarios.id |
| avaliada_em | DATETIME | sim |  |

## qua_nc_contencoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| tratamento_id | INTEGER | não | → qua_nc_tratamentos.id |
| acao | VARCHAR(300) | não |  |
| responsavel_id | INTEGER | não | → usuarios.id |
| prazo | DATE | não |  |
| status | VARCHAR(9) | não |  |
| evidencia | TEXT | sim |  |
| concluida_em | DATETIME | sim |  |

## qua_nc_evidencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| nao_conformidade_id | INTEGER | não | → qua_nao_conformidades.id |
| arquivo | VARCHAR(300) | não |  |
| tipo | VARCHAR(10) | não |  |
| coletado_em | DATE | não |  |
| descricao | VARCHAR(200) | sim |  |

## qua_nc_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| tratamento_id | INTEGER | não | → qua_nc_tratamentos.id |
| produto_id | INTEGER | sim | → produtos.id |
| quantidade | NUMERIC(15, 4) | não |  |
| lote_id | INTEGER | sim | → est_lotes.id |
| serie | VARCHAR(60) | sim |  |
| atividade | VARCHAR(150) | sim |  |
| bloqueou | BOOLEAN | não |  |
| liberado_em | DATETIME | sim |  |

## qua_nc_tratamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| nao_conformidade_id | INTEGER | não | único → qua_nao_conformidades.id |
| fase | VARCHAR(20) | não |  |
| detectado_em | DATETIME | não |  |
| gravidade | VARCHAR(8) | não |  |
| reclassificacoes | JSON | não |  |
| capa_id | INTEGER | sim | → qua_capas.id |
| contida_em | DATETIME | sim |  |
| investigacao_em | DATETIME | sim |  |
| correcao_em | DATETIME | sim |  |
| eficacia_em | DATETIME | sim |  |
| encerrada_em | DATETIME | sim |  |
| reaberturas | INTEGER | não |  |
| liberacao_autorizada | BOOLEAN | não |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (nao_conformidade_id)

## qua_plano_parametros

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| plano_id | INTEGER | não | → qua_planos.id |
| variavel | VARCHAR(80) | não |  |
| unidade | VARCHAR(10) | não |  |
| nominal | NUMERIC(15, 4) | sim |  |
| limite_inferior | NUMERIC(15, 4) | sim |  |
| limite_superior | NUMERIC(15, 4) | sim |  |

## qua_planos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| versao | INTEGER | não |  |
| descricao | VARCHAR(120) | não |  |
| tipo | VARCHAR(12) | não |  |
| produto_id | INTEGER | sim | → produtos.id |
| processo_origem | VARCHAR(80) | sim |  |
| norma_aplicavel | VARCHAR(80) | sim |  |
| etapa_inspecao | VARCHAR(60) | não |  |
| caracteristica | VARCHAR(120) | não |  |
| metodo_ensaio | VARCHAR(14) | não |  |
| tamanho_amostra | INTEGER | não |  |
| criterio_aceite | VARCHAR(200) | não |  |
| frequencia | VARCHAR(12) | não |  |
| status | VARCHAR(10) | não |  |
| criado_por | INTEGER | sim | → usuarios.id |
| aprovado_por | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo, versao)

## qua_quarentena_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| quarentena_id | INTEGER | não | → qua_quarentenas.id |
| lote_id | INTEGER | não | → est_lotes.id |
| quantidade | NUMERIC(15, 4) | não |  |
| destino | VARCHAR(12) | sim |  |
| bloqueou | BOOLEAN | não |  |

## qua_quarentenas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| origem | VARCHAR(22) | não |  |
| nao_conformidade_id | INTEGER | sim | → qua_nao_conformidades.id |
| local_quarentena | VARCHAR(60) | não |  |
| motivo | VARCHAR(300) | não |  |
| quantidade_bloqueada | NUMERIC(15, 4) | não |  |
| liberacao_permitida | VARCHAR(300) | sim |  |
| laudo | VARCHAR(300) | sim |  |
| documento_qualidade | VARCHAR(120) | não |  |
| retido_por | INTEGER | sim | → usuarios.id |
| autorizado_por | INTEGER | sim | → usuarios.id |
| data_decisao | DATE | sim |  |
| observacao_decisao | VARCHAR(500) | sim |  |
| status | VARCHAR(16) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## qua_reclamacao_evidencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| reclamacao_id | INTEGER | não | → qua_reclamacoes.id |
| tipo | VARCHAR(10) | não |  |
| referencia | VARCHAR(300) | não |  |
| descricao | VARCHAR(200) | sim |  |

## qua_reclamacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| cliente_id | INTEGER | não | → parceiros.id |
| produto_id | INTEGER | não | → produtos.id |
| nota_venda | VARCHAR(20) | não |  |
| lote_id | INTEGER | sim | → est_lotes.id |
| serie | VARCHAR(60) | sim |  |
| data_abertura | DATE | não |  |
| descricao_falha | VARCHAR(1000) | não |  |
| severidade | VARCHAR(8) | não |  |
| prazo_resposta | DATE | não |  |
| procedente | BOOLEAN | sim |  |
| analise | VARCHAR(1000) | sim |  |
| em_garantia | BOOLEAN | sim |  |
| tratativa | VARCHAR(12) | sim |  |
| tratativa_descricao | VARCHAR(500) | sim |  |
| custo | NUMERIC(15, 2) | não |  |
| respondida_em | DATE | sim |  |
| aceite_cliente | BOOLEAN | sim |  |
| aceite_em | DATE | sim |  |
| aceite_observacao | VARCHAR(300) | sim |  |
| nao_conformidade_id | INTEGER | sim | → qua_nao_conformidades.id |
| status | VARCHAR(12) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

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
| quantidade_atendida_estoque | NUMERIC(15, 4) | não |  |
| origem_requisicao_id | INTEGER | sim |  |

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
| prioridade | VARCHAR(10) | não |  |
| tipo_necessidade | VARCHAR(12) | não |  |
| modalidade | VARCHAR(12) | não |  |
| categoria_id | INTEGER | sim | → cmp_categorias.id |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| comprador_id | INTEGER | sim | → usuarios.id |
| triagem | VARCHAR(10) | não |  |
| decisao_triagem | VARCHAR(16) | sim |  |
| triado_por | INTEGER | sim | → usuarios.id |
| triado_em | DATETIME | sim |  |
| motivo_devolucao | VARCHAR(255) | sim |  |
| alternativa_atendimento | VARCHAR(255) | sim |  |
| consolidada_em_id | INTEGER | sim |  |
| contrato_id | INTEGER | sim |  |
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

## rh_admissao_documentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| admissao_id | INTEGER | não | → rh_admissoes.id |
| tipo | VARCHAR(25) | não |  |
| arquivo | VARCHAR(200) | não |  |
| validade | DATE | sim |  |
| validado | BOOLEAN | não |  |

## rh_admissoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| requisicao_id | INTEGER | sim | → rh_requisicoes_vaga.id |
| candidatura_id | INTEGER | sim | → rh_candidaturas.id |
| cpf | VARCHAR(11) | não |  |
| nome | VARCHAR(120) | não |  |
| data_nascimento | DATE | não |  |
| sexo | VARCHAR(1) | não |  |
| pis | VARCHAR(11) | não |  |
| matricula | VARCHAR(10) | não |  |
| cargo_id | INTEGER | não | → cargos.id |
| departamento_id | INTEGER | não | → departamentos.id |
| nivel_salarial | VARCHAR(10) | sim |  |
| sindicato_id | INTEGER | sim | → rh_sindicatos.id |
| escala_id | INTEGER | sim | → rh_escalas.id |
| tipo_salario | VARCHAR(10) | não |  |
| salario | NUMERIC(15, 2) | não |  |
| horas_mensais | INTEGER | não |  |
| regime_contrato | VARCHAR(15) | não |  |
| data_admissao | DATE | não |  |
| data_fim_experiencia | DATE | sim |  |
| dependentes_irrf | INTEGER | não |  |
| email_acesso | VARCHAR(160) | sim |  |
| perfil_acesso_id | INTEGER | sim | → perfis.id |
| status | VARCHAR(10) | não |  |
| funcionario_id | INTEGER | sim | → funcionarios.id |
| usuario_id | INTEGER | sim | → usuarios.id |
| responsavel_rh_id | INTEGER | sim | → usuarios.id |
| motivo_cancelamento | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_afastamento_prorrogacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| afastamento_id | INTEGER | não | → rh_afastamentos.id |
| data | DATE | não |  |
| novo_retorno | DATE | não |  |
| justificativa | TEXT | não |  |

## rh_afastamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| tipo | VARCHAR(20) | não |  |
| data_inicio | DATE | não |  |
| previsao_retorno | DATE | sim |  |
| data_retorno | DATE | sim |  |
| codigo_esocial | VARCHAR(2) | sim |  |
| numero_beneficio | VARCHAR(20) | sim |  |
| documento_suporte | VARCHAR(200) | sim |  |
| cid | VARCHAR(8) | sim |  |
| motivo | TEXT | não |  |
| status | VARCHAR(10) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_apuracoes_ponto

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| ano | INTEGER | não |  |
| mes | INTEGER | não |  |
| status | VARCHAR(10) | não |  |
| escala_id | INTEGER | sim | → rh_escalas.id |
| jornada_esperada | NUMERIC(7, 2) | não |  |
| horas_trabalhadas | NUMERIC(7, 2) | não |  |
| faltas | INTEGER | não |  |
| atrasos | NUMERIC(7, 2) | não |  |
| horas_extras_50 | NUMERIC(7, 2) | não |  |
| horas_extras_100 | NUMERIC(7, 2) | não |  |
| adicional_noturno | NUMERIC(7, 2) | não |  |
| intervalo_suprimido | NUMERIC(7, 2) | não |  |
| dsr_perdidos | INTEGER | não |  |
| banco_credito | NUMERIC(7, 2) | não |  |
| banco_debito | NUMERIC(7, 2) | não |  |
| banco_pago | NUMERIC(7, 2) | não |  |
| aprovador_id | INTEGER | sim | → usuarios.id |
| aprovado_em | DATETIME | sim |  |
| integrado_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (funcionario_id, ano, mes)

## rh_avaliacao_competencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| avaliacao_id | INTEGER | não | → rh_avaliacoes.id |
| item | VARCHAR(120) | não |  |
| peso | NUMERIC(5, 2) | não |  |
| nota | NUMERIC(4, 2) | não |  |
| evidencia | VARCHAR(200) | sim |  |

## rh_avaliacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| ciclo | VARCHAR(20) | não |  |
| funcionario_id | INTEGER | não | → funcionarios.id |
| gestor_avaliador | VARCHAR(120) | não |  |
| avaliador_id | INTEGER | sim | → usuarios.id |
| metas | TEXT | não |  |
| prazo_metas | DATE | não |  |
| nota_final | NUMERIC(4, 2) | sim |  |
| classificacao | VARCHAR(30) | sim |  |
| feedback | TEXT | não |  |
| plano_desenvolvimento | TEXT | sim |  |
| status | VARCHAR(10) | não |  |
| ciencia_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (ciclo, funcionario_id)

## rh_banco_horas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| funcionario_id | INTEGER | não | → funcionarios.id |
| data | DATE | não |  |
| horas | NUMERIC(7, 2) | não |  |
| origem | VARCHAR(12) | não |  |
| apuracao_id | INTEGER | sim | → rh_apuracoes_ponto.id |
| validade | DATE | sim |  |
| descricao | VARCHAR(120) | não |  |

## rh_beneficiarios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| beneficio_id | INTEGER | não | → rh_beneficios.id |
| nome | VARCHAR(120) | não |  |
| cpf | VARCHAR(11) | sim |  |
| parentesco | VARCHAR(15) | não |  |
| valor | NUMERIC(15, 2) | não |  |

## rh_beneficios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| tipo | VARCHAR(20) | não |  |
| operadora | VARCHAR(80) | sim |  |
| plano | VARCHAR(80) | não |  |
| competencia_inicio | DATE | não |  |
| fim | DATE | sim |  |
| valor_empresa | NUMERIC(15, 2) | não |  |
| valor_empregado | NUMERIC(15, 2) | não |  |
| status | VARCHAR(10) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_candidato_bases_legais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| candidatura_id | INTEGER | não | único → rh_candidaturas.id |
| base_legal | VARCHAR(30) | não |  |
| finalidade | TEXT | não |  |
| banco_talentos | BOOLEAN | não |  |
| registrado_em | DATETIME | não |  |
| retencao_ate | DATE | não |  |
| registrado_por_id | INTEGER | não | → usuarios.id |

Únicos compostos: (candidatura_id)

## rh_candidaturas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| requisicao_id | INTEGER | não | → rh_requisicoes_vaga.id |
| filial_id | INTEGER | não | → filiais.id |
| nome | VARCHAR(120) | não |  |
| cpf | VARCHAR(11) | não |  |
| email | VARCHAR(160) | sim |  |
| telefone | VARCHAR(30) | sim |  |
| fonte | VARCHAR(12) | não |  |
| curriculo | TEXT | sim |  |
| etapa | VARCHAR(24) | não |  |
| data_etapa | DATE | não |  |
| entrevistador | VARCHAR(120) | sim |  |
| avaliacao_tecnica | TEXT | sim |  |
| pretensao_salarial | NUMERIC(15, 2) | sim |  |
| salario_proposto | NUMERIC(15, 2) | sim |  |
| resultado | VARCHAR(12) | não |  |
| motivo_resultado | TEXT | sim |  |
| admissao_id | INTEGER | sim | → rh_admissoes.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_cargo_competencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| cargo_id | INTEGER | não | → cargos.id |
| competencia_id | INTEGER | não | → rh_competencias.id |
| nivel_esperado | INTEGER | não |  |

Únicos compostos: (cargo_id, competencia_id)

## rh_cats

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| numero | VARCHAR(20) | não |  |
| tipo_cat | VARCHAR(10) | não |  |
| cat_origem_id | INTEGER | sim | → rh_cats.id |
| tipo_acidente | VARCHAR(8) | não |  |
| data_acidente | DATE | não |  |
| hora_acidente | TIME | sim |  |
| horas_trabalhadas | VARCHAR(5) | sim |  |
| houve_afastamento | BOOLEAN | não |  |
| obito | BOOLEAN | não |  |
| data_obito | DATE | sim |  |
| local_tipo | VARCHAR(16) | não |  |
| local_descricao | VARCHAR(200) | não |  |
| parte_corpo | VARCHAR(80) | não |  |
| lateralidade | VARCHAR(10) | não |  |
| agente_causador | VARCHAR(120) | não |  |
| situacao_geradora | VARCHAR(200) | não |  |
| descricao | TEXT | não |  |
| testemunhas | JSON | não |  |
| atendimento_data | DATE | sim |  |
| atendimento_internacao | BOOLEAN | não |  |
| medico_nome | VARCHAR(120) | sim |  |
| medico_crm | VARCHAR(12) | sim |  |
| cid | VARCHAR(6) | sim |  |
| natureza_lesao | VARCHAR(120) | sim |  |
| diagnostico | TEXT | sim |  |
| dias_afastamento | INTEGER | sim |  |
| emitida_em | DATETIME | sim |  |
| prazo_legal | DATE | sim |  |
| emitida_no_prazo | BOOLEAN | sim |  |
| justificativa_atraso | TEXT | sim |  |
| status | VARCHAR(10) | não |  |
| motivo_cancelamento | TEXT | sim |  |
| evento_id | INTEGER | sim | → rh_esocial_eventos.id |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_certificados

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| codigo | VARCHAR(24) | não | único |
| funcionario_id | INTEGER | não | → funcionarios.id |
| curso_id | INTEGER | não | → rh_cursos.id |
| progresso_id | INTEGER | não | único → rh_matricula_etapas.id |
| emitido_em | DATETIME | não |  |
| validade | DATE | sim |  |
| carga_horaria | NUMERIC(7, 2) | não |  |
| frequencia | NUMERIC(5, 2) | não |  |
| nota | NUMERIC(4, 2) | sim |  |
| sha256 | VARCHAR(64) | não |  |

Únicos compostos: (codigo); (progresso_id)

## rh_ciclos_desempenho

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(120) | não |  |
| inicio | DATE | não |  |
| fim | DATE | não |  |
| criterios | JSON | não |  |
| versao_criterios | INTEGER | não |  |
| status | VARCHAR(12) | não |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## rh_ciclos_desenvolvimento

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(120) | não |  |
| inicio | DATE | não |  |
| fim | DATE | não |  |
| status | VARCHAR(9) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## rh_competencia_indicadores

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| competencia_id | INTEGER | não | → rh_competencias.id |
| nivel | INTEGER | não |  |
| comportamento | TEXT | não |  |

Únicos compostos: (competencia_id, nivel)

## rh_competencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(120) | não |  |
| categoria | VARCHAR(14) | não |  |
| descricao | TEXT | não |  |
| escala_codigo | VARCHAR(20) | não |  |
| publicavel | BOOLEAN | não |  |
| validade_meses | INTEGER | sim |  |
| status | VARCHAR(8) | não |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## rh_comunicados

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | sim | → filiais.id |
| titulo | VARCHAR(120) | não |  |
| texto | TEXT | não |  |
| publicado_em | DATE | não |  |
| expira_em | DATE | sim |  |
| autor_id | INTEGER | não | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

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

## rh_cursos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(150) | não |  |
| descricao | TEXT | não |  |
| modalidade | VARCHAR(12) | não |  |
| carga_horaria | NUMERIC(7, 2) | não |  |
| competencia_id | INTEGER | sim | → rh_competencias.id |
| nota_minima | NUMERIC(4, 2) | não |  |
| frequencia_minima | NUMERIC(5, 2) | não |  |
| validade_meses | INTEGER | sim |  |
| aulas | JSON | não |  |
| status | VARCHAR(13) | não |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## rh_desempenho_participacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| ciclo_id | INTEGER | não | → rh_ciclos_desempenho.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| gestor_id | INTEGER | não | → usuarios.id |
| status | VARCHAR(16) | não |  |
| autoavaliacao | JSON | não |  |
| autoavaliacao_em | DATETIME | sim |  |
| avaliacao_gestor | JSON | não |  |
| avaliacao_em | DATETIME | sim |  |
| nota_final | NUMERIC(5, 2) | sim |  |
| devolutiva | TEXT | sim |  |
| devolutiva_em | DATETIME | sim |  |
| ciencia_em | DATETIME | sim |  |
| comentario_colaborador | TEXT | sim |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (ciclo_id, funcionario_id)

## rh_entrevistas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| candidatura_id | INTEGER | não | → rh_candidaturas.id |
| data | DATE | não |  |
| entrevistador | VARCHAR(120) | não |  |
| nota | NUMERIC(4, 2) | não |  |
| parecer | TEXT | não |  |

## rh_escala_dias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| escala_id | INTEGER | não | → rh_escalas.id |
| dia_semana | INTEGER | não |  |
| entrada | TIME | não |  |
| saida | TIME | não |  |
| intervalo_minutos | INTEGER | não |  |

## rh_escala_funcionarios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| funcionario_id | INTEGER | não | → funcionarios.id |
| escala_id | INTEGER | não | → rh_escalas.id |
| inicio | DATE | não |  |
| fim | DATE | sim |  |

## rh_escala_niveis

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| escala_id | INTEGER | não | → rh_escalas_proficiencia.id |
| nivel | INTEGER | não |  |
| nome | VARCHAR(60) | não |  |
| descricao | TEXT | não |  |

Únicos compostos: (escala_id, nivel)

## rh_escalas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(10) | não | único |
| descricao | VARCHAR(80) | não |  |
| tipo_jornada | VARCHAR(12) | não |  |
| carga_semanal | NUMERIC(5, 2) | não |  |
| turno_inicio | TIME | não |  |
| turno_fim | TIME | não |  |
| intervalo_minutos | INTEGER | não |  |
| trabalha_feriados | BOOLEAN | não |  |
| tolerancia_minutos | INTEGER | não |  |
| tolerancia_diaria | INTEGER | não |  |
| banco_horas | BOOLEAN | não |  |
| banco_validade_meses | INTEGER | não |  |
| data_base_ciclo | DATE | sim |  |
| ativa | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## rh_escalas_proficiencia

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(120) | não |  |
| versao | INTEGER | não |  |
| vigencia_inicio | DATE | sim |  |
| status | VARCHAR(12) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo, versao)

## rh_esocial_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| tipo | VARCHAR(6) | não |  |
| descricao | VARCHAR(120) | não |  |
| empregador | VARCHAR(14) | não |  |
| trabalhador_cpf | VARCHAR(11) | sim |  |
| funcionario_id | INTEGER | sim | → funcionarios.id |
| versao_leiaute | VARCHAR(10) | não |  |
| identificador | VARCHAR(36) | não | único |
| competencia | DATE | sim |  |
| origem | VARCHAR(20) | não |  |
| origem_id | INTEGER | sim |  |
| xml | TEXT | não |  |
| status | VARCHAR(10) | não |  |
| recibo | VARCHAR(40) | sim |  |
| retificado_id | INTEGER | sim | → rh_esocial_eventos.id |
| lote | VARCHAR(30) | sim |  |
| certificado | VARCHAR(80) | sim |  |
| enviado_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (identificador)

## rh_esocial_retornos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| evento_id | INTEGER | não | → rh_esocial_eventos.id |
| codigo | VARCHAR(6) | não |  |
| mensagem | TEXT | não |  |
| recibo | VARCHAR(40) | sim |  |
| data | DATETIME | não |  |

## rh_exame_riscos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| exame_id | INTEGER | não | → rh_exames.id |
| agente | VARCHAR(80) | não |  |
| exposicao | VARCHAR(80) | não |  |
| epi | VARCHAR(80) | sim |  |
| medida_controle | VARCHAR(200) | não |  |

## rh_exames

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| tipo_exame | VARCHAR(18) | não |  |
| numero_aso | VARCHAR(20) | não |  |
| data_exame | DATE | não |  |
| medico_nome | VARCHAR(120) | não |  |
| medico_crm | VARCHAR(15) | não |  |
| resultado | VARCHAR(14) | não |  |
| riscos_ocupacionais | TEXT | sim |  |
| epi_entregue | TEXT | sim |  |
| evento_sst | VARCHAR(80) | sim |  |
| validade | DATE | sim |  |
| status | VARCHAR(10) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_exposicoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| inicio | DATE | não |  |
| fim | DATE | sim |  |
| setor | VARCHAR(120) | não |  |
| atividade | TEXT | não |  |
| agentes | JSON | não |  |
| responsavel_nome | VARCHAR(120) | não |  |
| responsavel_conselho | VARCHAR(10) | não |  |
| responsavel_registro | VARCHAR(20) | não |  |
| status | VARCHAR(10) | não |  |
| substituida_por_id | INTEGER | sim | → rh_exposicoes.id |
| evento_id | INTEGER | sim | → rh_esocial_eventos.id |
| evento_fim_id | INTEGER | sim | → rh_esocial_eventos.id |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_faixas_salariais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| cargo_id | INTEGER | não | → cargos.id |
| nivel | VARCHAR(10) | não |  |
| salario_minimo | NUMERIC(15, 2) | não |  |
| salario_maximo | NUMERIC(15, 2) | não |  |
| vigencia | DATE | não |  |

Únicos compostos: (cargo_id, nivel, vigencia)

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

Únicos compostos: (usuario_id); (funcionario_id)

## rh_integracao_folha

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | único → coligadas.id |
| parceiro_salarios_id | INTEGER | não | → parceiros.id |
| parceiro_inss_id | INTEGER | não | → parceiros.id |
| parceiro_fgts_id | INTEGER | não | → parceiros.id |
| parceiro_irrf_id | INTEGER | não | → parceiros.id |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| dia_vencimento_guias | INTEGER | não |  |
| titulo_por_funcionario | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id)

## rh_interesses_carreira

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| trilha_id | INTEGER | não | → rh_trilhas_carreira.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| registrado_por_id | INTEGER | não | → usuarios.id |
| motivacao | TEXT | não |  |
| prontidao | NUMERIC(5, 2) | sim |  |
| status | VARCHAR(12) | não |  |
| parecer | TEXT | sim |  |
| avaliado_por_id | INTEGER | sim | → usuarios.id |
| avaliado_em | DATETIME | sim |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_marcacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| data_hora | DATETIME | não |  |
| operacao | VARCHAR(14) | não |  |
| tipo | VARCHAR(8) | não |  |
| origem | VARCHAR(8) | não |  |
| coletor | VARCHAR(30) | sim |  |
| marcacao_importada_id | INTEGER | sim | → imp_marcacoes_ponto.id |
| justificativa | TEXT | não |  |
| status | VARCHAR(9) | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_matricula_etapas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| matricula_id | INTEGER | não | → rh_matriculas.id |
| etapa_id | INTEGER | não | → rh_trilha_etapas.id |
| ordem | INTEGER | não |  |
| prazo | DATE | não |  |
| frequencia | NUMERIC(5, 2) | sim |  |
| nota | NUMERIC(4, 2) | sim |  |
| status | VARCHAR(10) | não |  |
| registrado_em | DATETIME | sim |  |
| registrado_por_id | INTEGER | sim | → usuarios.id |
| evidencia | TEXT | sim |  |

## rh_matriculas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| trilha_id | INTEGER | não | → rh_trilhas.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| data | DATE | não |  |
| estado | VARCHAR(12) | não |  |
| conclusao | DATE | sim |  |
| motivo | TEXT | sim |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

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

## rh_ocorrencias_ponto

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| apuracao_id | INTEGER | não | → rh_apuracoes_ponto.id |
| data | DATE | não |  |
| tipo | VARCHAR(20) | não |  |
| horas | NUMERIC(7, 2) | não |  |
| justificativa | TEXT | sim |  |
| abonada | BOOLEAN | não |  |

## rh_onboarding_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| onboarding_id | INTEGER | não | → rh_onboardings.id |
| descricao | VARCHAR(200) | não |  |
| area | VARCHAR(20) | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| prazo | DATE | não |  |
| critico | BOOLEAN | não |  |
| exige_evidencia | BOOLEAN | não |  |
| status | VARCHAR(10) | não |  |
| evidencia | TEXT | sim |  |
| concluido_em | DATETIME | sim |  |
| concluido_por_id | INTEGER | sim | → usuarios.id |

## rh_onboarding_modelos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| nome | VARCHAR(120) | não |  |
| cargo_id | INTEGER | sim | → cargos.id |
| itens | JSON | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_onboardings

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| modelo_id | INTEGER | não | → rh_onboarding_modelos.id |
| padrinho_id | INTEGER | sim | → usuarios.id |
| inicio | DATE | não |  |
| status | VARCHAR(12) | não |  |
| avaliacao_nota | INTEGER | sim |  |
| avaliacao_comentario | TEXT | sim |  |
| concluido_em | DATETIME | sim |  |
| motivo | TEXT | sim |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_papeis

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| funcionario_id | INTEGER | não | → funcionarios.id |
| papel | VARCHAR(60) | não |  |
| inicio | DATE | não |  |
| fim | DATE | sim |  |
| publicavel | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_pdi_acoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| pdi_id | INTEGER | não | → rh_pdis.id |
| tipo | VARCHAR(12) | não |  |
| descricao | TEXT | não |  |
| responsavel_id | INTEGER | não | → usuarios.id |
| prazo | DATE | não |  |
| treinamento_id | INTEGER | sim | → rh_treinamentos.id |
| obrigatoria | BOOLEAN | não |  |
| status | VARCHAR(10) | não |  |
| conclusao | DATE | sim |  |
| evidencia | TEXT | sim |  |
| historico | JSON | não |  |

## rh_pdi_avaliacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| pdi_id | INTEGER | não | → rh_pdis.id |
| metodo | VARCHAR(22) | não |  |
| avaliador_id | INTEGER | não | → usuarios.id |
| nivel_observado | INTEGER | não |  |
| resultado | VARCHAR(12) | não |  |
| evidencias | TEXT | não |  |
| data | DATE | não |  |
| registrada_em | DATETIME | não |  |

## rh_pdi_checkins

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| pdi_id | INTEGER | não | → rh_pdis.id |
| data | DATE | não |  |
| participantes | VARCHAR(300) | não |  |
| feedback | TEXT | não |  |
| proximos_passos | TEXT | não |  |
| autor_id | INTEGER | não | → usuarios.id |
| registrado_em | DATETIME | não |  |

## rh_pdi_documentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| pdi_id | INTEGER | não | → rh_pdis.id |
| acao_id | INTEGER | sim | → rh_pdi_acoes.id |
| nome | VARCHAR(200) | não |  |
| tipo_mime | VARCHAR(100) | não |  |
| tamanho | INTEGER | não |  |
| sha256 | VARCHAR(64) | não |  |
| conteudo | BLOB | não |  |
| enviado_por_id | INTEGER | não | → usuarios.id |
| enviado_em | DATETIME | não |  |

## rh_pdi_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| pdi_id | INTEGER | não | → rh_pdis.id |
| data | DATETIME | não |  |
| usuario_id | INTEGER | sim | → usuarios.id |
| acao | VARCHAR(30) | não |  |
| de_status | VARCHAR(12) | sim |  |
| para_status | VARCHAR(12) | sim |  |
| detalhe | TEXT | sim |  |

## rh_pdis

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| numero | VARCHAR(20) | não |  |
| funcionario_id | INTEGER | não | → funcionarios.id |
| gestor_id | INTEGER | não | → usuarios.id |
| ciclo_id | INTEGER | não | → rh_ciclos_desenvolvimento.id |
| competencia_id | INTEGER | não | → rh_competencias.id |
| avaliacao_origem_id | INTEGER | sim | → rh_avaliacoes.id |
| requisito_id | INTEGER | sim | → rh_requisitos_competencia.id |
| nivel_atual | INTEGER | sim |  |
| nivel_alvo | INTEGER | não |  |
| objetivo | TEXT | não |  |
| indicador | TEXT | não |  |
| inicio | DATE | não |  |
| fim | DATE | não |  |
| status | VARCHAR(12) | não |  |
| revisao | INTEGER | não |  |
| pactuado_em | DATETIME | sim |  |
| pacto_gestor_id | INTEGER | sim | → usuarios.id |
| pacto_colaborador_em | DATETIME | sim |  |
| suspenso_status | VARCHAR(12) | sim |  |
| motivo | TEXT | sim |  |
| replanejado_de_id | INTEGER | sim | → rh_pdis.id |
| proficiencia_id | INTEGER | sim | → rh_proficiencias.id |
| concluido_em | DATETIME | sim |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_plano_demandas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| plano_id | INTEGER | não | → rh_planos_capacidade.id |
| cargo_id | INTEGER | sim | → cargos.id |
| competencia_id | INTEGER | não | → rh_competencias.id |
| nivel_minimo | INTEGER | não |  |
| quantidade | INTEGER | não |  |
| acao | VARCHAR(12) | sim |  |

## rh_planos_capacidade

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| periodo | VARCHAR(7) | não |  |
| responsavel_id | INTEGER | não | → usuarios.id |
| cenario | VARCHAR(10) | não |  |
| status | VARCHAR(11) | não |  |
| observacao | TEXT | sim |  |
| substituido_por_id | INTEGER | sim | → rh_planos_capacidade.id |
| validado_por_id | INTEGER | sim | → usuarios.id |
| publicado_em | DATETIME | sim |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_proficiencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| funcionario_id | INTEGER | não | → funcionarios.id |
| competencia_id | INTEGER | não | → rh_competencias.id |
| escala_id | INTEGER | não | → rh_escalas_proficiencia.id |
| nivel | INTEGER | não |  |
| origem | VARCHAR(14) | não |  |
| origem_id | INTEGER | sim |  |
| metodo | VARCHAR(22) | não |  |
| avaliador_id | INTEGER | não | → usuarios.id |
| evidencias | TEXT | não |  |
| validada_em | DATETIME | não |  |
| validade | DATE | sim |  |
| status | VARCHAR(11) | não |  |
| motivo_revogacao | TEXT | sim |  |

## rh_quadro_lotacao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| departamento_id | INTEGER | não | → departamentos.id |
| cargo_id | INTEGER | não | → cargos.id |
| quantidade_prevista | INTEGER | não |  |
| observacao | VARCHAR(200) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, departamento_id, cargo_id)

## rh_requisicoes_vaga

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| departamento_id | INTEGER | não | → departamentos.id |
| centro_custo_id | INTEGER | sim | → centros_custo.id |
| cargo_id | INTEGER | não | → cargos.id |
| gestor_solicitante | VARCHAR(120) | não |  |
| responsavel_rh_id | INTEGER | sim | → usuarios.id |
| motivo | VARCHAR(20) | não |  |
| justificativa | TEXT | não |  |
| quantidade_vagas | INTEGER | não |  |
| salario_minimo | NUMERIC(15, 2) | não |  |
| salario_maximo | NUMERIC(15, 2) | não |  |
| tipo_contratacao | VARCHAR(15) | não |  |
| aprovacao_orcamento | VARCHAR(120) | não |  |
| status | VARCHAR(12) | não |  |
| preenchidas | INTEGER | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| motivo_cancelamento | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_requisitos_competencia

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| projeto_id | INTEGER | não | → prj_projetos.id |
| competencia_id | INTEGER | não | → rh_competencias.id |
| nivel_minimo | INTEGER | não |  |
| quantidade | INTEGER | não |  |
| periodo_inicio | DATE | não |  |
| periodo_fim | DATE | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| justificativa | TEXT | não |  |
| status | VARCHAR(10) | não |  |
| correlation_id | VARCHAR(36) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_sindicatos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(10) | não | único |
| nome | VARCHAR(120) | não |  |
| cnpj | VARCHAR(14) | não |  |
| data_base_mes | INTEGER | não |  |
| piso_salarial | NUMERIC(15, 2) | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## rh_solicitacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| tipo | VARCHAR(20) | não |  |
| data | DATE | não |  |
| descricao | TEXT | não |  |
| dados | JSON | sim |  |
| estado | VARCHAR(10) | não |  |
| resposta | TEXT | sim |  |
| atendente_id | INTEGER | sim | → usuarios.id |
| atendido_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_treinamento_presencas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| treinamento_id | INTEGER | não | → rh_treinamentos.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| data | DATE | não |  |
| status | VARCHAR(11) | não |  |
| nota | NUMERIC(4, 2) | sim |  |

## rh_treinamento_resultados

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| treinamento_id | INTEGER | não | → rh_treinamentos.id |
| funcionario_id | INTEGER | não | → funcionarios.id |
| frequencia | NUMERIC(5, 2) | não |  |
| nota | NUMERIC(4, 2) | sim |  |
| resultado | VARCHAR(10) | não |  |
| certificado_validade | DATE | sim |  |

## rh_treinamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| filial_id | INTEGER | não | → filiais.id |
| curso | VARCHAR(120) | não |  |
| norma | VARCHAR(20) | sim |  |
| fornecedor_id | INTEGER | sim | → parceiros.id |
| instrutor | VARCHAR(120) | sim |  |
| data_inicio | DATE | não |  |
| data_fim | DATE | não |  |
| carga_horaria | NUMERIC(7, 2) | não |  |
| validade_meses | INTEGER | sim |  |
| nota_minima | NUMERIC(4, 2) | não |  |
| frequencia_minima | NUMERIC(5, 2) | não |  |
| custo | NUMERIC(15, 2) | não |  |
| status | VARCHAR(12) | não |  |
| resultado_avaliacao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_trilha_etapas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| trilha_id | INTEGER | não | → rh_trilhas.id |
| ordem | INTEGER | não |  |
| curso_id | INTEGER | não | → rh_cursos.id |
| dependencia_ordem | INTEGER | sim |  |
| obrigatoria | BOOLEAN | não |  |
| prazo_dias | INTEGER | não |  |

Únicos compostos: (trilha_id, ordem)

## rh_trilhas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| nome | VARCHAR(150) | não |  |
| publico_cargo_id | INTEGER | sim | → cargos.id |
| competencia_id | INTEGER | não | → rh_competencias.id |
| versao_trilha | INTEGER | não |  |
| vigencia_inicio | DATE | não |  |
| status | VARCHAR(12) | não |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo, versao_trilha)

## rh_trilhas_carreira

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| nome | VARCHAR(150) | não |  |
| cargo_origem_id | INTEGER | não | → cargos.id |
| cargo_destino_id | INTEGER | não | → cargos.id |
| tempo_minimo_meses | INTEGER | não |  |
| requisitos | JSON | não |  |
| ativa | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## rh_vaga_competencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| requisicao_id | INTEGER | não | → rh_requisicoes_vaga.id |
| competencia_id | INTEGER | não | → rh_competencias.id |
| nivel_minimo | INTEGER | não |  |
| eliminatoria | BOOLEAN | não |  |

Únicos compostos: (requisicao_id, competencia_id)

## rh_vaga_etapas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| requisicao_id | INTEGER | não | → rh_requisicoes_vaga.id |
| nivel | INTEGER | não |  |
| descricao | VARCHAR(60) | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| status | VARCHAR(10) | não |  |
| decidido_em | DATETIME | sim |  |
| parecer | VARCHAR(500) | sim |  |

## rh_vinculos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| funcionario_id | INTEGER | não | → funcionarios.id |
| filial_id | INTEGER | não | → filiais.id |
| tipo | VARCHAR(12) | não |  |
| inicio | DATE | não |  |
| fim | DATE | sim |  |
| observacao | TEXT | sim |  |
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

## seg_acessos_temporarios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| usuario_id | INTEGER | não | → usuarios.id |
| coligada_id | INTEGER | não | → coligadas.id |
| sistema | VARCHAR(12) | não |  |
| perfil_id | INTEGER | não | → perfis.id |
| inicio | DATETIME | não |  |
| fim | DATETIME | não |  |
| motivo | TEXT | não |  |
| origem | VARCHAR(20) | não |  |
| solicitacao_id | INTEGER | sim | → seg_solicitacoes_acesso.id |
| concedido_por | INTEGER | sim | → usuarios.id |
| status | VARCHAR(10) | não |  |
| revogado_em | DATETIME | sim |  |
| motivo_revogacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## seg_auditoria_arquivos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| tabela | VARCHAR(30) | não |  |
| arquivo | VARCHAR(400) | não |  |
| sha256 | VARCHAR(64) | não |  |
| tamanho | INTEGER | não |  |
| linhas | INTEGER | não |  |
| id_inicial | INTEGER | não |  |
| id_final | INTEGER | não |  |
| data_inicial | DATETIME | não |  |
| data_final | DATETIME | não |  |
| corte | DATETIME | não |  |
| gerado_em | DATETIME | não |  |

## seg_campanhas_revisao

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| numero | INTEGER | não |  |
| campanha | VARCHAR(120) | não |  |
| escopo | VARCHAR(12) | não |  |
| gestor_revisor_id | INTEGER | não | → usuarios.id |
| prazo | DATE | não |  |
| ambiente | VARCHAR(12) | não |  |
| escopo_governanca | TEXT | sim |  |
| status | VARCHAR(12) | não |  |
| iniciada_em | DATETIME | sim |  |
| data_conclusao | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## seg_credenciais_tecnicas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| tipo | VARCHAR(10) | não |  |
| aplicativo | VARCHAR(80) | não |  |
| id_credencial | VARCHAR(40) | não | único |
| segredo_hash | VARCHAR(64) | sim |  |
| cofre_segredo | VARCHAR(200) | sim |  |
| provedor_id | INTEGER | sim | → seg_provedores_identidade.id |
| escopos | VARCHAR(200) | não |  |
| vigencia_inicio | DATE | não |  |
| vigencia_fim | DATE | sim |  |
| periodicidade_dias | INTEGER | não |  |
| proxima_rotacao | DATE | não |  |
| ultimo_uso | DATETIME | sim |  |
| responsavel_id | INTEGER | não | → usuarios.id |
| perfil_padrao_id | INTEGER | sim | → perfis.id |
| ambiente | VARCHAR(12) | não |  |
| status | VARCHAR(10) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (id_credencial)

## seg_credencial_rotacoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| credencial_id | INTEGER | não | → seg_credenciais_tecnicas.id |
| data | DATETIME | não |  |
| operador_id | INTEGER | não | → usuarios.id |
| resultado | VARCHAR(200) | não |  |
| revogada | BOOLEAN | não |  |

## seg_desligamento_sistemas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| desligamento_id | INTEGER | não | → seg_desligamentos.id |
| aplicacao | VARCHAR(80) | não |  |
| acesso_antigo | VARCHAR(200) | não |  |
| acao | VARCHAR(20) | não |  |
| resultado | VARCHAR(300) | sim |  |

## seg_desligamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| usuario_id | INTEGER | não | → usuarios.id |
| data_efetiva | DATE | não |  |
| motivo_alteracao | TEXT | não |  |
| revogar_sessoes | BOOLEAN | não |  |
| revogar_tokens | BOOLEAN | não |  |
| transferir_tarefas_para_id | INTEGER | sim | → usuarios.id |
| conferente_rh_gestor_id | INTEGER | sim | → usuarios.id |
| solicitante_id | INTEGER | não | → usuarios.id |
| ambiente | VARCHAR(12) | não |  |
| status | VARCHAR(10) | não |  |
| conferido_em | DATETIME | sim |  |
| executado_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## seg_dispositivos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| usuario_id | INTEGER | não | → usuarios.id |
| impressao | VARCHAR(64) | não |  |
| descricao | VARCHAR(200) | não |  |
| primeiro_acesso | DATETIME | não |  |
| ultimo_acesso | DATETIME | não |  |
| ultimo_ip | VARCHAR(45) | sim |  |
| confiavel_ate | DATETIME | sim |  |
| bloqueado | BOOLEAN | não |  |

Únicos compostos: (usuario_id, impressao)

## seg_escopos_registro

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| recurso | VARCHAR(20) | não |  |
| perfil_id | INTEGER | sim | → perfis.id |
| usuario_id | INTEGER | sim | → usuarios.id |
| campo | VARCHAR(30) | não |  |
| valores | VARCHAR(500) | sim |  |
| proprio_usuario | BOOLEAN | não |  |
| descricao | VARCHAR(200) | sim |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## seg_historico_concessoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| data_hora | DATETIME | não |  |
| usuario_id | INTEGER | não | → usuarios.id |
| coligada_id | INTEGER | sim | → coligadas.id |
| sistema | VARCHAR(12) | sim |  |
| perfil_id | INTEGER | sim | → perfis.id |
| supervisor | BOOLEAN | não |  |
| operacao | VARCHAR(12) | não |  |
| origem | VARCHAR(14) | não |  |
| referencia | VARCHAR(60) | sim |  |
| temporario_ate | DATETIME | sim |  |
| autor_id | INTEGER | sim | → usuarios.id |
| motivo | VARCHAR(500) | sim |  |

## seg_identidades_externas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| usuario_id | INTEGER | não | → usuarios.id |
| origem | VARCHAR(30) | não |  |
| id_externo | VARCHAR(200) | não |  |
| criado_em | DATETIME | não |  |
| ultimo_uso | DATETIME | sim |  |

Únicos compostos: (origem, id_externo)

## seg_incidente_acoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| incidente_id | INTEGER | não | → seg_incidentes.id |
| descricao | VARCHAR(300) | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| prazo | DATE | sim |  |
| evidencia | VARCHAR(500) | sim |  |
| concluida | BOOLEAN | não |  |

## seg_incidentes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| id_incidente | VARCHAR(20) | não | único |
| titulo | VARCHAR(150) | não |  |
| origem_deteccao | VARCHAR(14) | não |  |
| severidade | VARCHAR(8) | não |  |
| data_descoberta | DATETIME | não |  |
| ativos_afetados | TEXT | não |  |
| responsavel_investigacao_id | INTEGER | não | → usuarios.id |
| medidas_contencao | TEXT | sim |  |
| envolve_dados_pessoais | BOOLEAN | não |  |
| causa_raiz | TEXT | sim |  |
| licoes_aprendidas | TEXT | sim |  |
| chave_deteccao | VARCHAR(80) | sim |  |
| ambiente | VARCHAR(12) | não |  |
| status | VARCHAR(16) | não |  |
| contido_em | DATETIME | sim |  |
| encerrado_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (id_incidente)

## seg_log_imutavel

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| sequencia | INTEGER | não | único |
| entidade | VARCHAR(60) | não |  |
| registro_id | VARCHAR(40) | sim |  |
| tipo_evento | VARCHAR(20) | não |  |
| usuario_id | INTEGER | sim |  |
| timestamp_utc | DATETIME | não |  |
| justificativa | TEXT | sim |  |
| valor_antes | TEXT | sim |  |
| valor_depois | TEXT | sim |  |
| campos_alterados | TEXT | sim |  |
| documento_id | VARCHAR(60) | sim |  |
| origem_ids | TEXT | sim |  |
| origem_ate | INTEGER | sim |  |
| origem_hash | VARCHAR(64) | sim |  |
| hash_anterior | VARCHAR(64) | não |  |
| hash_evento | VARCHAR(64) | não |  |

Únicos compostos: (sequencia)

## seg_mfa

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| usuario_id | INTEGER | não | único → usuarios.id |
| tipo | VARCHAR(8) | não |  |
| segredo | BLOB | não |  |
| ativo | BOOLEAN | não |  |
| criado_em | DATETIME | não |  |
| confirmado_em | DATETIME | sim |  |
| ultimo_passo | INTEGER | não |  |
| codigos_recuperacao | TEXT | não |  |

Únicos compostos: (usuario_id)

## seg_politica_acesso

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| metodo | VARCHAR(12) | não |  |
| mfa_obrigatorio | BOOLEAN | não |  |
| mfa_admin_obrigatorio | BOOLEAN | não |  |
| mfa_tipos | VARCHAR(40) | não |  |
| recuperacao_conta | VARCHAR(20) | não |  |
| dispositivo_confiavel_dias | INTEGER | não |  |
| escopo_governanca | TEXT | sim |  |
| alterado_por | INTEGER | sim | → usuarios.id |
| alterado_em | DATETIME | sim |  |

## seg_politica_excecoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| usuario_id | INTEGER | não | → usuarios.id |
| motivo | VARCHAR(500) | não |  |
| vigencia | DATE | não |  |
| autor_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## seg_provedores_identidade

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| codigo | VARCHAR(20) | não | único |
| nome | VARCHAR(80) | não |  |
| protocolo | VARCHAR(6) | não |  |
| emissor | VARCHAR(300) | não |  |
| client_id | VARCHAR(200) | não |  |
| client_secret | BLOB | sim |  |
| authorization_endpoint | VARCHAR(300) | não |  |
| token_endpoint | VARCHAR(300) | não |  |
| userinfo_endpoint | VARCHAR(300) | sim |  |
| jwks_uri | VARCHAR(300) | sim |  |
| algoritmo | VARCHAR(8) | não |  |
| escopos | VARCHAR(200) | não |  |
| redirect_uri | VARCHAR(300) | não |  |
| dominios_permitidos | VARCHAR(300) | sim |  |
| tempo_sessao | INTEGER | não |  |
| mfa_politica | VARCHAR(10) | não |  |
| provisionamento | VARCHAR(8) | não |  |
| ambiente | VARCHAR(12) | não |  |
| escopo_governanca | TEXT | sim |  |
| estado_conector | VARCHAR(10) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (codigo)

## seg_revisao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| campanha_id | INTEGER | não | → seg_campanhas_revisao.id |
| usuario_id | INTEGER | não | → usuarios.id |
| sistema | VARCHAR(12) | não |  |
| perfil_id | INTEGER | sim | → perfis.id |
| supervisor | BOOLEAN | não |  |
| ultimo_acesso | DATETIME | sim |  |
| alerta | VARCHAR(200) | sim |  |
| decisao | VARCHAR(8) | não |  |
| motivo | VARCHAR(500) | sim |  |
| decidido_por | INTEGER | sim | → usuarios.id |
| decidido_em | DATETIME | sim |  |
| aplicado | BOOLEAN | não |  |

## seg_sessao_detalhes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| sessao_id | INTEGER | não | único → sessoes.id |
| dispositivo_id | INTEGER | sim | → seg_dispositivos.id |
| token_id_hash | VARCHAR(16) | não |  |
| local_aproximado | VARCHAR(45) | sim |  |
| metodo | VARCHAR(10) | não |  |
| revogada_por | INTEGER | sim | → usuarios.id |
| revogada_em | DATETIME | sim |  |
| motivo_revogacao | VARCHAR(255) | sim |  |

Únicos compostos: (sessao_id)

## seg_sod_conflitos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| regra_id | INTEGER | não | → seg_sod_regras.id |
| papel_a | VARCHAR(60) | não |  |
| papel_b | VARCHAR(60) | não |  |
| motivo | VARCHAR(255) | não |  |
| mitigacao | VARCHAR(255) | sim |  |

## seg_sod_excecoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| regra_id | INTEGER | não | → seg_sod_regras.id |
| usuario_id | INTEGER | não | → usuarios.id |
| motivo | TEXT | não |  |
| vigencia_inicio | DATE | não |  |
| vigencia_fim | DATE | não |  |
| status | VARCHAR(10) | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| aprovador_id | INTEGER | sim | → usuarios.id |
| decidido_em | DATETIME | sim |  |
| parecer | VARCHAR(500) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## seg_sod_regras

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| par_operacoes | VARCHAR(200) | não |  |
| risco | TEXT | não |  |
| gravidade | VARCHAR(8) | não |  |
| controle_compensatorio | TEXT | sim |  |
| excecao_permitida | BOOLEAN | não |  |
| aprovacao_compliance | BOOLEAN | não |  |
| ambiente | VARCHAR(12) | não |  |
| escopo_governanca | TEXT | sim |  |
| status | VARCHAR(10) | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## seg_solicitacao_etapas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| solicitacao_id | INTEGER | não | → seg_solicitacoes_acesso.id |
| etapa | VARCHAR(10) | não |  |
| aprovador_id | INTEGER | não | → usuarios.id |
| decisao | VARCHAR(10) | não |  |
| data | DATETIME | não |  |
| justificativa | VARCHAR(500) | sim |  |

## seg_solicitacoes_acesso

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| numero | INTEGER | não |  |
| solicitante_id | INTEGER | não | → usuarios.id |
| beneficiario_id | INTEGER | não | → usuarios.id |
| sistema | VARCHAR(12) | não |  |
| perfil_id | INTEGER | não | → perfis.id |
| justificativa | TEXT | não |  |
| prazo_acesso | DATE | sim |  |
| gestor_aprovador_id | INTEGER | não | → usuarios.id |
| seguranca_aprovador_id | INTEGER | não | → usuarios.id |
| ambiente | VARCHAR(12) | não |  |
| status | VARCHAR(16) | não |  |
| conflito_sod | VARCHAR(500) | sim |  |
| concedida_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## seg_sso_estados

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| state | VARCHAR(64) | não | único |
| provedor_id | INTEGER | não | → seg_provedores_identidade.id |
| code_verifier | VARCHAR(128) | não |  |
| nonce | VARCHAR(64) | não |  |
| criado_em | DATETIME | não |  |
| usado_em | DATETIME | sim |  |

Únicos compostos: (state)

## seg_sso_mapeamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| provedor_id | INTEGER | não | → seg_provedores_identidade.id |
| claim | VARCHAR(60) | não |  |
| campo_usuario | VARCHAR(20) | não |  |
| transformacao | VARCHAR(14) | não |  |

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

## srv_aceite_documentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| aceite_id | INTEGER | não | → srv_aceites.id |
| tipo | VARCHAR(30) | não |  |
| nome | VARCHAR(200) | não |  |
| versao_doc | INTEGER | não |  |
| sha256 | VARCHAR(64) | não |  |
| conteudo | BLOB | não |  |
| enviado_em | DATETIME | não |  |

## srv_aceite_ressalvas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| aceite_id | INTEGER | não | → srv_aceites.id |
| descricao | TEXT | não |  |
| acao | TEXT | não |  |
| prazo | DATE | não |  |
| assinatura | VARCHAR(120) | sim |  |
| estado | VARCHAR(9) | não |  |
| evidencia | TEXT | sim |  |
| resolvida_em | DATETIME | sim |  |

## srv_aceites

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| os_id | INTEGER | não | → srv_ordens.id |
| tentativa | INTEGER | não |  |
| status | VARCHAR(10) | não |  |
| responsavel_aceite | VARCHAR(120) | sim |  |
| documento_responsavel | VARCHAR(30) | sim |  |
| data | DATETIME | sim |  |
| resultado | VARCHAR(20) | sim |  |
| checklist | JSON | não |  |
| assinatura_sha256 | VARCHAR(64) | sim |  |
| assinatura | TEXT | sim |  |
| motivo | TEXT | sim |  |
| solicitado_por_id | INTEGER | não | → usuarios.id |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## srv_catalogo

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| descricao | VARCHAR(120) | não |  |
| categoria | VARCHAR(30) | não |  |
| prazo_padrao_horas | NUMERIC(15, 4) | não |  |
| garantia_dias | INTEGER | não |  |
| preco_base | NUMERIC(15, 2) | não |  |
| unidade_cobranca | VARCHAR(10) | não |  |
| codigo_tributacao_nacional | VARCHAR(6) | não |  |
| codigo_nbs | VARCHAR(9) | sim |  |
| aliquota_iss | NUMERIC(5, 2) | não |  |
| iss_retido | BOOLEAN | não |  |
| retem_inss | BOOLEAN | não |  |
| checklist_id | INTEGER | sim | → srv_checklists.id |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## srv_catalogo_componentes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| servico_id | INTEGER | não | → srv_catalogo.id |
| tipo | VARCHAR(10) | não |  |
| produto_id | INTEGER | sim | → produtos.id |
| descricao | VARCHAR(120) | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| custo_unitario | NUMERIC(15, 4) | não |  |
| preco_unitario | NUMERIC(15, 4) | não |  |

## srv_chamado_eventos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| chamado_id | INTEGER | não | → srv_chamados.id |
| data | DATETIME | não |  |
| tipo | VARCHAR(15) | não |  |
| canal | VARCHAR(12) | sim |  |
| responsavel | VARCHAR(120) | sim |  |
| resumo | VARCHAR(500) | não |  |

## srv_chamados

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| cliente_id | INTEGER | não | → parceiros.id |
| contato | VARCHAR(120) | sim |  |
| canal | VARCHAR(12) | não |  |
| assunto | VARCHAR(120) | não |  |
| descricao | TEXT | não |  |
| produto_id | INTEGER | sim | → produtos.id |
| servico_id | INTEGER | sim | → srv_catalogo.id |
| numero_serie | VARCHAR(60) | sim |  |
| nf_origem_id | INTEGER | sim | → movimentos.id |
| formalizacao_id | INTEGER | sim | → cml_formalizacoes.id |
| foto | VARCHAR(500) | sim |  |
| prioridade | VARCHAR(8) | não |  |
| estado | VARCHAR(20) | não |  |
| responsavel_id | INTEGER | sim | → usuarios.id |
| politica_id | INTEGER | sim | → srv_sla_politicas.id |
| aberto_em | DATETIME | não |  |
| prazo_resposta | DATETIME | sim |  |
| prazo_resolucao | DATETIME | sim |  |
| primeira_resposta_em | DATETIME | sim |  |
| resolvido_em | DATETIME | sim |  |
| encerrado_em | DATETIME | sim |  |
| pausado_desde | DATETIME | sim |  |
| minutos_pausados | INTEGER | não |  |
| nivel_escalonamento | INTEGER | não |  |
| resolucao | TEXT | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, numero)

## srv_checklists

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| descricao | VARCHAR(120) | não |  |
| categoria | VARCHAR(30) | sim |  |
| itens | TEXT | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## srv_escalonamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| chamado_id | INTEGER | não | → srv_chamados.id |
| nivel | INTEGER | não |  |
| responsavel | VARCHAR(120) | não |  |
| data | DATETIME | não |  |
| acao | VARCHAR(255) | não |  |
| motivo | VARCHAR(255) | não |  |
| automatico | BOOLEAN | não |  |

## srv_execucao_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| execucao_id | INTEGER | não | → srv_execucoes.id |
| criterio | VARCHAR(160) | não |  |
| tipo | VARCHAR(8) | não |  |
| obrigatorio | BOOLEAN | não |  |
| exige_evidencia | BOOLEAN | não |  |
| minimo | NUMERIC(15, 4) | sim |  |
| maximo | NUMERIC(15, 4) | sim |  |
| unidade | VARCHAR(10) | sim |  |
| valor_medido | NUMERIC(15, 4) | sim |  |
| resultado | VARCHAR(8) | não |  |
| evidencia | VARCHAR(500) | sim |  |

## srv_execucoes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| os_id | INTEGER | não | → srv_ordens.id |
| tecnico_id | INTEGER | sim | → srv_tecnicos.id |
| checklist_id | INTEGER | sim | → srv_checklists.id |
| chegada | DATETIME | sim |  |
| saida | DATETIME | sim |  |
| horas | NUMERIC(15, 4) | não |  |
| procedimentos | TEXT | sim |  |
| medicoes | TEXT | sim |  |
| fotos_antes | TEXT | sim |  |
| fotos_depois | TEXT | sim |  |
| estado | VARCHAR(12) | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## srv_faturamento_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| faturamento_id | INTEGER | não | → srv_faturamentos.id |
| descricao | VARCHAR(160) | não |  |
| servico_id | INTEGER | sim | → srv_catalogo.id |
| produto_id | INTEGER | sim | → produtos.id |
| quantidade | NUMERIC(15, 4) | não |  |
| valor_unitario | NUMERIC(15, 4) | não |  |
| total | NUMERIC(15, 2) | não |  |

## srv_faturamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| os_id | INTEGER | não | → srv_ordens.id |
| tomador_id | INTEGER | não | → parceiros.id |
| documento | VARCHAR(6) | não |  |
| municipio_servico | VARCHAR(7) | não |  |
| codigo_servico | VARCHAR(6) | não |  |
| discriminacao | TEXT | não |  |
| condicao_pagamento_id | INTEGER | sim | → condicoes_pagamento.id |
| natureza_id | INTEGER | sim | → naturezas_financeiras.id |
| valor_servicos | NUMERIC(15, 2) | não |  |
| desconto | NUMERIC(15, 2) | não |  |
| aliquota_iss | NUMERIC(5, 2) | não |  |
| valor_iss | NUMERIC(15, 2) | não |  |
| iss_retido | BOOLEAN | não |  |
| retencao_irrf | NUMERIC(15, 2) | não |  |
| retencao_pis | NUMERIC(15, 2) | não |  |
| retencao_cofins | NUMERIC(15, 2) | não |  |
| retencao_csll | NUMERIC(15, 2) | não |  |
| retencao_inss | NUMERIC(15, 2) | não |  |
| valor_liquido | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(10) | não |  |
| nfse_id | INTEGER | sim | → fis_nfse.id |
| titulos | TEXT | não |  |
| motivo | VARCHAR(255) | sim |  |
| emitido_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, numero)

## srv_garantia_ocorrencias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| garantia_id | INTEGER | não | → srv_garantias.id |
| data | DATE | não |  |
| problema | VARCHAR(500) | não |  |
| decisao | VARCHAR(12) | não |  |
| justificativa | VARCHAR(500) | sim |  |
| chamado_id | INTEGER | sim | → srv_chamados.id |

## srv_garantias

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| os_id | INTEGER | sim |  |
| cliente_id | INTEGER | não | → parceiros.id |
| servico_id | INTEGER | sim | → srv_catalogo.id |
| produto_id | INTEGER | sim | → produtos.id |
| numero_serie | VARCHAR(60) | sim |  |
| data_inicio | DATE | não |  |
| prazo_dias | INTEGER | não |  |
| data_fim | DATE | não |  |
| cobertura | TEXT | não |  |
| exclusoes | TEXT | sim |  |
| estado | VARCHAR(10) | não |  |
| motivo_cancelamento | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## srv_orcamento_itens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| orcamento_id | INTEGER | não | → srv_orcamentos.id |
| tipo | VARCHAR(8) | não |  |
| servico_id | INTEGER | sim | → srv_catalogo.id |
| produto_id | INTEGER | sim | → produtos.id |
| descricao | VARCHAR(120) | não |  |
| quantidade | NUMERIC(15, 4) | não |  |
| preco_unitario | NUMERIC(15, 4) | não |  |
| total | NUMERIC(15, 2) | não |  |

## srv_orcamentos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| cliente_id | INTEGER | não | → parceiros.id |
| chamado_id | INTEGER | sim | → srv_chamados.id |
| validade | DATE | não |  |
| horas_previstas | NUMERIC(15, 4) | não |  |
| subtotal | NUMERIC(15, 2) | não |  |
| desconto | NUMERIC(15, 2) | não |  |
| valor_iss | NUMERIC(15, 2) | não |  |
| total | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(10) | não |  |
| observacao | TEXT | sim |  |
| motivo | VARCHAR(255) | sim |  |
| decidido_em | DATETIME | sim |  |
| os_id | INTEGER | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, numero)

## srv_ordens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| filial_id | INTEGER | não | → filiais.id |
| numero | INTEGER | não |  |
| tipo | VARCHAR(10) | não |  |
| cliente_id | INTEGER | não | → parceiros.id |
| chamado_id | INTEGER | sim | → srv_chamados.id |
| orcamento_id | INTEGER | sim | → srv_orcamentos.id |
| servico_id | INTEGER | sim | → srv_catalogo.id |
| em_garantia | BOOLEAN | não |  |
| garantia_id | INTEGER | sim | → srv_garantias.id |
| endereco | VARCHAR(255) | sim |  |
| uf | VARCHAR(2) | sim |  |
| descricao_escopo | TEXT | não |  |
| tecnico_id | INTEGER | sim | → srv_tecnicos.id |
| agendamento_inicio | DATETIME | sim |  |
| agendamento_fim | DATETIME | sim |  |
| local_id | INTEGER | sim | → locais_estoque.id |
| valor_previsto | NUMERIC(15, 2) | não |  |
| estado | VARCHAR(12) | não |  |
| concluida_em | DATETIME | sim |  |
| responsavel_cliente | VARCHAR(120) | sim |  |
| assinatura_aceite | TEXT | sim |  |
| pendencias_aceite | VARCHAR(500) | sim |  |
| observacao_cliente | VARCHAR(500) | sim |  |
| aceite_em | DATETIME | sim |  |
| motivo_cancelamento | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (filial_id, numero)

## srv_os_atividades

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| os_id | INTEGER | não | → srv_ordens.id |
| tarefa | VARCHAR(160) | não |  |
| responsavel | VARCHAR(120) | sim |  |
| servico_id | INTEGER | sim | → srv_catalogo.id |
| quantidade | NUMERIC(15, 4) | não |  |
| horas_previstas | NUMERIC(15, 4) | não |  |
| horas_realizadas | NUMERIC(15, 4) | não |  |
| preco_unitario | NUMERIC(15, 4) | não |  |
| concluida | BOOLEAN | não |  |

## srv_os_campo

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| os_id | INTEGER | não | único → srv_ordens.id |
| despachada_em | DATETIME | sim |  |
| despachada_por_id | INTEGER | sim | → usuarios.id |
| pausas | JSON | não |  |
| em_pausa | BOOLEAN | não |  |
| validacao | VARCHAR(10) | não |  |
| validacao_por_id | INTEGER | sim | → usuarios.id |
| validacao_em | DATETIME | sim |  |
| validacao_parecer | TEXT | sim |  |
| reaberturas | INTEGER | não |  |
| historico | JSON | não |  |
| versao | INTEGER | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (os_id)

## srv_os_materiais

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| os_id | INTEGER | não | → srv_ordens.id |
| produto_id | INTEGER | não | → produtos.id |
| quantidade_prevista | NUMERIC(15, 4) | não |  |
| quantidade_consumida | NUMERIC(15, 4) | não |  |
| quantidade_devolvida | NUMERIC(15, 4) | não |  |
| custo_unitario | NUMERIC(15, 4) | não |  |
| preco_unitario | NUMERIC(15, 4) | não |  |
| cobrar | BOOLEAN | não |  |

## srv_os_material_lotes

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| material_id | INTEGER | não | → srv_os_materiais.id |
| lote_id | INTEGER | sim | → est_lotes.id |
| numero_serie | VARCHAR(60) | sim |  |
| quantidade | NUMERIC(15, 4) | não |  |

## srv_os_tarefas_campo

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| atividade_id | INTEGER | não | único → srv_os_atividades.id |
| habilidade | VARCHAR(60) | sim |  |
| tempo_previsto_min | INTEGER | não |  |
| estado | VARCHAR(12) | não |  |

Únicos compostos: (atividade_id)

## srv_os_visitas_campo

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| os_id | INTEGER | não | → srv_ordens.id |
| tecnico_id | INTEGER | sim | → srv_tecnicos.id |
| entrada | DATETIME | não |  |
| saida | DATETIME | sim |  |
| latitude | NUMERIC(9, 6) | sim |  |
| longitude | NUMERIC(9, 6) | sim |  |
| ocorrencia | TEXT | sim |  |

## srv_sla_politicas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| codigo | VARCHAR(20) | não |  |
| descricao | VARCHAR(120) | não |  |
| contrato | VARCHAR(60) | sim |  |
| cliente_id | INTEGER | sim | → parceiros.id |
| expediente_inicio | VARCHAR(5) | não |  |
| expediente_fim | VARCHAR(5) | não |  |
| usa_calendario | BOOLEAN | não |  |
| regras | TEXT | não |  |
| niveis | TEXT | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (coligada_id, codigo)

## srv_tecnicos

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| coligada_id | INTEGER | não | → coligadas.id |
| nome | VARCHAR(120) | não |  |
| funcionario_id | INTEGER | sim | → funcionarios.id |
| telefone | VARCHAR(30) | sim |  |
| regiao_ufs | VARCHAR(80) | não |  |
| habilidades | VARCHAR(255) | não |  |
| jornada_inicio | VARCHAR(5) | não |  |
| jornada_fim | VARCHAR(5) | não |  |
| deslocamento_padrao_min | INTEGER | não |  |
| atende_fim_semana | BOOLEAN | não |  |
| ativo | BOOLEAN | não |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

## srv_triagem_criterios

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| id | INTEGER | não | PK |
| triagem_id | INTEGER | não | → srv_triagens.id |
| validacao | VARCHAR(120) | não |  |
| resultado | VARCHAR(8) | não |  |
| observacao | VARCHAR(255) | sim |  |

## srv_triagens

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| chamado_id | INTEGER | não | único → srv_chamados.id |
| sintoma | TEXT | não |  |
| diagnostico_inicial | TEXT | sim |  |
| pecas | TEXT | não |  |
| garantia_id | INTEGER | sim | → srv_garantias.id |
| elegivel_garantia | BOOLEAN | não |  |
| contrato_ativo | VARCHAR(60) | sim |  |
| sla_contratado | VARCHAR(120) | sim |  |
| tecnico_id | INTEGER | sim | → srv_tecnicos.id |
| estado | VARCHAR(10) | não |  |
| decisao | VARCHAR(12) | sim |  |
| justificativa | VARCHAR(500) | sim |  |
| orcamento_id | INTEGER | sim | → srv_orcamentos.id |
| os_id | INTEGER | sim | → srv_ordens.id |
| concluida_em | DATETIME | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

Únicos compostos: (chamado_id)

## srv_visitas

| Coluna | Tipo | Nulo | Chave / referência |
|---|---|---|---|
| tecnico_id | INTEGER | não | → srv_tecnicos.id |
| os_id | INTEGER | sim | → srv_ordens.id |
| cliente_id | INTEGER | não | → parceiros.id |
| endereco | VARCHAR(255) | sim |  |
| uf | VARCHAR(2) | sim |  |
| inicio | DATETIME | não |  |
| fim | DATETIME | não |  |
| deslocamento_min | INTEGER | não |  |
| estado | VARCHAR(10) | não |  |
| observacao | VARCHAR(255) | sim |  |
| id | INTEGER | não | PK |
| criado_em | DATETIME | não |  |
| atualizado_em | DATETIME | não |  |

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
| estado | VARCHAR(9) | não |  |
| criada_por_id | INTEGER | sim | → usuarios.id |
| aprovada_por_id | INTEGER | sim | → usuarios.id |
| revogada_por_id | INTEGER | sim | → usuarios.id |
| revogada_em | DATETIME | sim |  |
| motivo_revogacao | VARCHAR(255) | sim |  |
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

