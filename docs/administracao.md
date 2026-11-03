# Administração técnica

Arquivos em `backend/app/modules/administracao`:

| Arquivo | Conteúdo |
|---|---|
| `models.py` | Tabelas `adm_*` |
| `service.py` | Manutenção, cron, saúde, banco, configurações (valor efetivo e `ler_configuracao`), feature flags (`flag_ligada`), filas, backup, extensões, ITSM e dados sintéticos |
| `router.py` | Saúde, ambiente, manutenção, configurações, parâmetros por filial, feature flags, filas, tarefas, execuções, banco, backup, storage e logs |
| `router_gestao.py` | Versões, parâmetros de integração, homologação, ITSM (itens de configuração, incidentes, problemas, mudanças) e extensões |

Tela em `frontend/src/pages/administracao.tsx` (usa a `TelaCrud` de `seguranca_identidades.tsx`). Testes em
`backend/tests/test_administracao.py`. Todas as rotas ficam em `/api/administracao/...`.

## Telas

| Atlas | Tela | Menu (Administração técnica →) | API | Permissão |
|---|---|---|---|---|
| ERP-0369 | Painel de saúde dos serviços | Saúde dos serviços | `GET /saude`, `/saude/verificacoes`, `/saude/limites`, `GET /ambiente`, `GET/PUT /manutencao` | `ADM_MONITOR`, `ADM_MANUTENCAO` |
| ERP-0370 | Configurações globais | Configurações globais | `/configuracoes`, `POST /configuracoes/{id}/valor`, `POST /configuracoes/{id}/restaurar` | `ADM_CONFIG` |
| ERP-0371 | Empresas e parâmetros por filial | Parâmetros por empresa/filial | `GET /parametros-filial`, `/configuracoes/{id}/valores`, `/configuracao-valores/{id}` (`encerrar`) | `ADM_CONFIG` |
| ERP-0372 | Filas de processamento | Filas de processamento | `/filas`, `POST /filas/{id}/mensagens/{m}/reprocessar` | `ADM_OPERACAO` |
| ERP-0373 | Tarefas agendadas | Tarefas agendadas | `GET /tarefas`, `GET/PUT /tarefas/{nome}`, `POST /tarefas/{nome}/executar` | `ADM_OPERACAO` |
| ERP-0374 | Histórico de execução | Histórico de execução | `GET /execucoes` (`formato=csv`), `GET /execucoes/{id}`, `/execucoes/{id}/tratativas`, `PUT /tratativas/{id}`, `POST /execucoes/{id}/reexecutar` | `ADM_OPERACAO` |
| ERP-0375 | Monitor do banco de dados | Monitor do banco | `GET /banco`, `/banco/tabelas`, `/banco/lentas`, `/banco/metricas`, `POST /banco/coletar`, `GET /banco/dicionario` | `ADM_MONITOR` |
| ERP-0376 | Plano de backup e restauração | Backup e restauração | `/backups`, `POST /backups/{id}/executar`, `POST /backups/{id}/restaurar` | `ADM_BACKUP` |
| ERP-0377 | Gerenciamento de versões | Versões | `/versoes` (`aprovar`, `implantar`, `reverter`, `cancelar`) | `ADM_VERSOES` |
| ERP-0378 | Feature flags | Feature flags | `/feature-flags` (`ativar`, `encerrar`), `GET /feature-flags/avaliacao` | `ADM_FLAGS` |
| ERP-0380 | Parâmetros de integração | Parâmetros de integração | `/parametros-integracao` (`testar`, `ativar`, `inativar`) | `ADM_INTEGRACAO` |
| ERP-0381 | Monitor de storage de documentos | Storage de documentos | `/storage`, `POST /storage/{id}/verificar` | `ADM_MONITOR` |
| ERP-0382 | Gerenciamento de logs | Gerenciamento de logs | `/logs/config`, `GET /logs/busca` (`formato=csv`) | `ADM_LOGS` |
| ERP-0383 | Homologação e dados fictícios | Homologação | `/homologacao` (`iniciar`, `casos/{id}/resultado`, `concluir`, `dados-sinteticos`) | `ADM_HOMOLOGACAO` |
| — | Incidentes, problemas e mudanças | Incidentes, problemas e mudanças | `/incidentes-ti`, `/problemas`, `/mudancas` (`POST .../{id}/acao`), `/itens-configuracao` | `ADM_ITSM` |
| — | Extensões e licenças | Extensões e licenças | `/extensoes` (`ativar`, `inativar`) | `ADM_EXTENSOES` |

## Regras

### Operação
- **Saúde:** API (taxa de erro 5xx e p95 de `auditoria.duracao_ms` em 24 h), banco (`SELECT 1`), agendador, outbox e
  backup. Os limites de alerta valem por serviço/métrica (padrões do sistema quando não cadastrados); métrica
  desconhecida é recusada. A verificação grava um retrato do painel.
- **Manutenção:** só o administrador liga ou desliga, com motivo. Ligada, `get_ctx` e o login respondem 503 com a
  mensagem a quem não é administrador.
- **Filas:** monitor somente leitura das tabelas dos módulos donos (outbox, webhooks recebidos, operações da API pública,
  e-mails de notificação). Consumidor deve ser rotina do agendador; o outbox exige DLQ. O reprocessamento do outbox chama
  `integracoes.service.reenfileirar`.
- **Tarefas:** configuração por rotina de `agendador.ROTINAS` — cron de 5 campos validado (com a próxima execução
  prevista), fuso, tempo máximo, retentativas e habilitação. A execução manual recusa tarefa desabilitada ou já em
  execução dentro do tempo máximo e repete conforme a política.
- **Execuções:** leitura de `wkf_execucoes_rotina` com run id, `rot-<id>` como correlation id, itens processados e
  rejeitados extraídos do resultado, erro com e-mails, senhas, tokens, CPF e URL de banco mascarados. Tratativa só para
  execução com erro.

### Banco e backup
- Monitor: tamanho, conexões (`pg_stat_activity` no PostgreSQL), somente leitura, p95, requisições lentas, contagem por
  tabela e dicionário de dados a partir do metadata do SQLAlchemy. Coleta de métricas no máximo uma por minuto.
- Backup: SQLite pela API de backup on-line; PostgreSQL com `pg_dump -Fc` (senha por `PGPASSWORD`, mascarada no registro).
  Sem `pg_dump` no contêiner, registra o comando (`COMANDO_GERADO`). O arquivo é cifrado com a `ENCRYPTION_KEY` e
  conferido por SHA-256; expurgo pela retenção mantém sempre o último sucesso. A frequência precisa atender ao RPO e o
  local tem de ser absoluto e fora da pasta da aplicação.
- Restauração: só em ambiente isolado (cópia temporária): confere o hash, decifra e roda `PRAGMA integrity_check` (ou
  `pg_restore --list`). Restaurar a produção fica com o DBA.

### Configuração e mudança
- Configurações globais: tipos TEXTO, INTEIRO, DECIMAL, BOOLEANO, LISTA e JSON; cada alteração gera versão com motivo;
  alçada do administrador ou do responsável técnico; restauração de versão. Os módulos leem com
  `administracao.service.ler_configuracao(db, chave, coligada_id, filial_id)`.
- Por empresa/filial: só para escopo COLIGADA/FILIAL com sobrescrita permitida, filial da empresa ativa e vigências sem
  sobreposição. Valor efetivo: filial > empresa > grupo > padrão.
- Feature flags: vigência, rollout percentual determinístico pelo hash de chave+usuário e alvos por perfil, ADMIN ou
  empresa. Use `administracao.service.flag_ligada(db, chave, usuario, coligada_id)`.
- Versões: aprovação por outra pessoa; migração exige checklist; produção exige plano de rollback e a mesma release já
  implantada em homologação; implantação sem itens pendentes.
- Parâmetros de integração: HTTPS em produção, referência de cofre para a credencial, ativação só após teste com sucesso
  nas últimas 24 h; trocar o endpoint volta a rascunho.

### ITSM leve
- Incidente de TI: prioridade P1–P4 pela matriz impacto × urgência e prazo pelo SLA (4/8/24/72 h); resolver exige
  solução; vincula a problema aberto.
- Problema: erro conhecido exige causa raiz e solução de contorno; resolver exige causa raiz e mudança implantada e
  resolve os incidentes ligados.
- Mudança: padrão é pré-aprovada (risco baixo); normal exige janela e rollback; emergencial exige rollback e pode fugir
  da janela; aprovação por outra pessoa (o aprovador designado, se houver).
- Itens de configuração: dependências existentes, sem auto-dependência; não desativa item do qual outros ativos dependem.

### Logs, storage, homologação e extensões
- Logs: o nível é aplicado ao logger Python do serviço; em produção, mascaramento de PII obrigatório, sem DEBUG e
  retenção mínima de 90 dias. Busca por correlation id (`rot-<id>`, trace id das integrações) ou por filtros nas
  requisições auditadas, com exportação CSV.
- Storage: uso, objetos, acessos e falhas de upload dos documentos (ou dos backups); verificação recalcula o SHA-256 do
  conteúdo; produção exige criptografia em repouso.
- Homologação: nunca em produção, execução só em ambiente isolado, dados sintéticos determinísticos (CPF/CNPJ com dígito
  válido, e-mails `example.com`, mascaráveis), conclusão aprova só com todos os casos OK.
- Extensões: ativação exige versão do ERP compatível, licença informada (guardada como hash) e válida e usuários ativos
  dentro do limite; a rotina expira licenças vencidas.

## Rotina do agendador
| Rotina | O que faz |
|---|---|
| `administracao_operacao` | Coleta métricas do banco, roda backups vencidos pela frequência dos planos e expira licenças |

## Tabelas novas
`adm_manutencao`, `adm_limites_alerta`, `adm_verificacoes_saude`, `adm_metricas_banco`, `adm_configuracoes`,
`adm_configuracao_versoes`, `adm_configuracao_valores`, `adm_feature_flags`, `adm_feature_alvos`, `adm_filas`,
`adm_tarefas`, `adm_execucao_tratativas`, `adm_planos_backup`, `adm_execucoes_backup`, `adm_restauracoes`,
`adm_releases`, `adm_release_itens`, `adm_parametros_integracao`, `adm_integracao_roteamentos`,
`adm_repositorios_storage`, `adm_config_logs`, `adm_log_indices`, `adm_suites_teste`, `adm_casos_teste`,
`adm_itens_configuracao`, `adm_incidentes_ti`, `adm_problemas`, `adm_mudancas`, `adm_extensoes`.
Coluna nova em tabela existente (claude-1 — produção): `adm_planos_backup.hora_inicio` (anulável).

## Lacunas
- O laço do agendador (`agendador.laco`) roda todas as rotinas a cada intervalo: cron e habilitação valem para a
  execução manual e a previsão. Respeitá-los no laço exige um gancho em `agendador.py`, que é compartilhado.
- Filas: retenção e expurgo das mensagens são informativos (as tabelas pertencem aos módulos donos).
- Backup no PostgreSQL: a imagem do backend traz o `postgresql-client-16` (pg_dump/pg_restore). O plano diário
  automático (BACKUP_AUTOMATICO), a hora de início, a retenção e a prova de restauração num banco temporário estão em
  `docs/implantacao-producao.md`; sem `pg_dump` (fora do Docker), o comando fica registrado para o host.
- Configuração de logs ajusta o nível; destino (arquivo/syslog) e índices são cadastro, sem coletor próprio.
