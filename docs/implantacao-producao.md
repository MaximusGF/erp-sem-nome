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
