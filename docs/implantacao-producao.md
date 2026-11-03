# Implantação em produção

Como colocar o ERP no ar para uso real e mantê-lo: fuso horário, segurança da instalação, HTTPS, backups, vários
processos na API, retenção da auditoria, módulos por empresa e integrações externas.

> O documento `docs/producao.md` trata do módulo de **Produção e MRP** (chão de fábrica). Este aqui trata da
> **implantação** do sistema.

## 1. Fuso horário (America/Manaus)

O sistema inteiro opera no fuso de Manaus (UTC-4, sem horário de verão):

| Camada | Como |
|---|---|
| Aplicação | `TZ` (padrão `America/Manaus`) em `config.py`; `app/relogio.py` (`agora()`, `hoje()`, `para_utc()`) |
| Contêiner do backend | `ENV TZ=America/Manaus` e pacote `tzdata` na imagem |
| PostgreSQL | `command: postgres -c timezone=... -c log_timezone=...` e `TZ`/`PGTZ` no compose; a conexão da aplicação também abre a sessão com `-c timezone=<TZ>` |
| `criado_em` / `atualizado_em` | preenchidos pela aplicação no horário local (o `server_default now()` fica para inserções fora do ORM e, com o banco no mesmo fuso, também sai local) |
| Testes (SQLite) | o `CURRENT_TIMESTAMP` do SQLite é UTC, por isso o valor vem da aplicação; o relógio é simulado trocando `relogio._utc` |

Assim, "hoje" vira à meia-noite local, e não às 20:00 (quando o UTC já está no dia seguinte).

**Exceção:** `seg_log_imutavel.timestamp_utc` (livro encadeado da segurança) continua em UTC, como o nome diz. O
filtro por data da tela converte as datas locais para UTC.

**Dados antigos:** linhas gravadas **antes** desta mudança (`criado_em`, `atualizado_em`, `auditoria.data_hora`,
`auditoria_alteracoes.data_hora`, sessões, eventos de documentos e LGPD) estão em **UTC**, ou seja, 4 horas à frente
do horário de Manaus. Nada foi convertido, para não alterar registros já selados no log imutável. Ao analisar
históricos anteriores à atualização, subtraia 4 horas. Sessões abertas antes da troca continuam válidas até
expirarem.

Para outro fuso, defina `TZ` no `.env` (ex.: `TZ=America/Sao_Paulo`) e recrie `db`, `backend` e `frontend`.

## 2. Segurança da instalação

### 2.1 Modo produção

Com `AMBIENTE=producao` (o `docker-compose.prod.yml` já define), a API confere a configuração na subida
(`app/instalacao.py`) e **não sobe** se alguma destas variáveis estiver vazia, com o valor de exemplo/desenvolvimento
ou fraca. O log do contêiner mostra `ERRO DE CONFIGURAÇÃO` e a lista do que corrigir.

| Variável | Exigência |
|---|---|
| `SECRET_KEY` | 32+ caracteres, aleatória, diferente da `ENCRYPTION_KEY` |
| `ENCRYPTION_KEY` | 32+ caracteres, aleatória |
| `ADMIN_PASSWORD` | 12+ caracteres, com ao menos três entre maiúsculas, minúsculas, números e símbolos |
| `DB_PASSWORD` | idem (ou a senha embutida em `DATABASE_URL`, fora do compose) |
| `CONSULTA_DB_PASSWORD` | idem, quando `CONSULTA_DB_USER` estiver definido |

Em produção a API também força `SEED_DEMO=false` (sem empresa fictícia) e `ENABLE_DOCS=false` (sem Swagger).

Gere valores fortes com `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

### 2.2 Arquivos

| Arquivo | Uso |
|---|---|
| `.env.example` | modelo com **todas** as variáveis, comentadas; copie para `.env` (fora do Git) |
| `docker-compose.prod.yml` | sobreposição de produção: `AMBIENTE=producao`, segredos obrigatórios, `restart`, Caddy com HTTPS, sem publicar a porta 8080 |
| `deploy/Caddyfile` | proxy de borda: certificado Let's Encrypt automático, redirecionamento HTTP → HTTPS |

### 2.3 HTTPS

O Caddy (`caddy:2.8.4-alpine`, versão fixa) recebe as portas 80 e 443, obtém e renova sozinho o certificado do
`DOMINIO` no Let's Encrypt (avisos para `ACME_EMAIL`), redireciona HTTP para HTTPS e repassa tudo ao nginx do
frontend. Os certificados ficam no volume `caddy_data` (não apague: o Let's Encrypt limita emissões por semana).

Requisitos: um nome DNS (registro `A`, e `AAAA` se houver IPv6) apontando para o IP público do servidor e as portas
80 e 443 liberadas no firewall/roteador. Sem isso o certificado não é emitido (veja `docker compose logs caddy`).

### 2.4 Cabeçalhos de segurança (nginx)

| Cabeçalho | Valor |
|---|---|
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains`, só quando a requisição chegou por HTTPS (atrás do Caddy) |
| `X-Frame-Options` / CSP `frame-ancestors` | `SAMEORIGIN` / `'self'` |
| `X-Content-Type-Options` | `nosniff` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` |
| `Permissions-Policy` | câmera, microfone e localização desligados |
| `Content-Security-Policy` | `default-src 'self'`; scripts, iframes e chamadas só do próprio site e de `CSP_ORIGENS_EXTERNAS` (padrão `https://*.pluggy.ai`, o widget do Pluggy Connect carregado na tela de Open Finance); fontes do Google Fonts; `object-src 'none'` |

O `nginx.conf` é um modelo (`/etc/nginx/templates`): `CSP_ORIGENS_EXTERNAS` é aplicada na subida do contêiner. Se
configurar o Pluggy Connect com script de outro domínio, acrescente a origem nessa variável.

### 2.5 Limite de login por IP

Depois de `LOGIN_LIMITE_FALHAS` (10) falhas de login de um mesmo IP em `LOGIN_LIMITE_JANELA` segundos (900), a API
responde **429** "Muitas tentativas de login com falha deste endereço" com `Retry-After`, para o login interno e para
os portais de clientes e fornecedores. O bloqueio por usuário da política de senha continua valendo à parte.

- O IP vem do `X-Real-IP` que o nginx repassa (o nginx aceita o `X-Forwarded-For` do Caddy); só proxies em
  `PROXIES_CONFIAVEIS` são ouvidos, para o cliente não escolher o próprio IP.
- A contagem é **em memória e por processo**: com vários workers (`WEB_CONCURRENCY`) cada um conta as suas falhas, e
  com várias máquinas cada uma conta as suas. É uma instalação de nó único; para um limite global seria preciso um
  armazenamento compartilhado (Redis ou tabela).

## 3. Backup automático do PostgreSQL

### 3.1 Como funciona

| Peça | Detalhe |
|---|---|
| Ferramentas | a imagem do backend traz `postgresql-client-16` (repositório PGDG): `pg_dump` e `pg_restore` na mesma versão maior do servidor |
| Plano padrão | com `BACKUP_AUTOMATICO=true` (padrão no compose), a rotina `administracao_operacao` cria **uma vez** o plano "Backup diário automático": diário, cifrado, em `BACKUP_DIR` (`/backups`), retenção `BACKUP_RETENCAO_DIAS` (14), a partir de `BACKUP_HORA` (2 = 02:00 de Manaus). Inativar ou alterar o plano na tela é respeitado |
| Destino | volume Docker `backups` montado em `/backups` no backend |
| Formato | `pg_dump -Fc` (formato custom, comprimido), senha por `PGPASSWORD` (nunca na linha de comando) |
| Cifragem | o arquivo é cifrado com a `ENCRYPTION_KEY` (Fernet/AES) e vira `*.dump.enc`; o SHA-256 do arquivo cifrado fica registrado na execução |
| Retenção | a cada backup, os arquivos com mais de N dias são apagados (situação `EXPURGADO`); o último backup com sucesso nunca é apagado |
| Falha | fica registrada (situação `FALHA`, mensagem sem senhas) e é tentada de novo depois de 1 hora |
| Prova de restauração | a cada `BACKUP_TESTE_RESTAURACAO_DIAS` (7), o backup recém-feito é conferido pelo SHA-256, decifrado, restaurado num **banco temporário** (`erp_teste_restauracao_*`), os objetos são contados (tabelas, índices, sequências, visões, usuários) e o banco é excluído. O resultado aparece em **Administração técnica → Backup e restauração → Restaurações**. O botão "Testar restauração" faz o mesmo sob demanda |
| Agendador | rotina `administracao_operacao` (a cada `AGENDADOR_INTERVALO`); só um processo da API roda o agendador (seção 4) |

A cifragem carrega o dump inteiro na memória; para bancos acima de alguns GB, prefira cifrar no destino
externo (seção 3.3) e desligar a criptografia do plano.

### 3.2 Onde ficam os arquivos

```bash
docker compose exec backend ls -lh /backups
docker volume inspect totvs-eng-revers_backups      # caminho no host (Linux: /var/lib/docker/volumes/...)
```

### 3.3 Cópia para fora da máquina (obrigatório)

Backup que só existe no mesmo servidor não protege contra perda do disco, roubo ou ransomware. Copie todo dia:

```bash
# 1) copiar do volume para uma pasta do host
docker compose cp backend:/backups ./copia-backups
# 2) enviar para fora (exemplos)
rclone copy ./copia-backups remoto:erp-backups --max-age 48h   # S3, Google Drive, OneDrive, Backblaze...
rsync -av ./copia-backups/ usuario@servidor-backup:/srv/erp/   # outro servidor
```

Agende com `cron` (Linux) ou o Agendador de Tarefas (Windows). Guarde a **`ENCRYPTION_KEY` fora do servidor**
(cofre de senhas): sem ela os arquivos `.enc` não abrem.

### 3.4 Restaurar

1. Decifre e confira o hash (o SHA-256 está na tela de backups):

   ```bash
   docker compose exec backend python tools/decifrar_backup.py /backups/<arquivo>.dump.enc --sha256 <hash> --saida /backups/restaurar.dump
   ```

2. Restaure num banco **novo** e confira antes de trocar:

   ```bash
   docker compose exec db createdb -U erp erp_restaurado
   docker compose exec backend sh -c 'PGPASSWORD=$DB_PASSWORD pg_restore --no-owner --no-privileges -h db -U erp -d erp_restaurado /backups/restaurar.dump'
   ```

3. Para trocar a produção pelo restaurado (com o sistema parado: `docker compose stop backend`), renomeie os bancos
   num `psql` conectado ao banco `postgres`: `ALTER DATABASE erp RENAME TO erp_antigo; ALTER DATABASE erp_restaurado RENAME TO erp;`
   e suba o backend. Mantenha `erp_antigo` até conferir.

No compose de desenvolvimento a variável `DB_PASSWORD` não é repassada ao backend; use a senha do `.env`.

## 4. Vários processos na API

| Item | Como |
|---|---|
| Workers | a imagem sobe `uvicorn --workers ${WEB_CONCURRENCY}` (padrão 2). Regra prática: 2 × núcleos de CPU, limitado pela memória (cada worker carrega o app inteiro, ~250 MB) |
| Preparação do banco | na subida, `create_all` e a carga inicial rodam sob um advisory lock: um worker por vez; os outros encontram tudo pronto |
| Agendador | todos os workers sobem o laço, mas só o **líder** roda as rotinas: quem obtém `pg_try_advisory_lock(720261101)` numa conexão própria. Se o líder cair, a conexão fecha, o lock solta e outro worker assume na rodada seguinte. No SQLite (desenvolvimento) o processo é sempre líder |
| Rotinas | o laço respeita **Administração técnica → Tarefas agendadas**: rotina desabilitada não roda; o cron (no fuso da tarefa) decide se ela está devida; rotina ainda em execução dentro do tempo máximo não é disparada de novo. Sem configuração, a rotina roda a cada rodada (`AGENDADOR_INTERVALO`) |
| Pool | por worker: `DB_POOL_SIZE` (5), `DB_MAX_OVERFLOW` (10), `DB_POOL_RECYCLE` (1800 s), `DB_POOL_TIMEOUT` (30 s), `pool_pre_ping` ligado. Total de conexões: `WEB_CONCURRENCY × (DB_POOL_SIZE + DB_MAX_OVERFLOW) + 1`, que precisa ficar abaixo do `max_connections` do PostgreSQL (100) |
| Limite de login | contado em memória **por worker** (seção 2.5) |

Mais de uma máquina no mesmo banco funciona do mesmo jeito (o lock é do banco); o limite de login e as cotas da API
pública continuam por processo.
