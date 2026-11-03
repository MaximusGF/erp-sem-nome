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
