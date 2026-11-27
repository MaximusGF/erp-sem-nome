FROM python:3.12-slim

WORKDIR /app
# fuso de operação: datas e horas do sistema no horário de Manaus (sobrescreva com TZ no .env)
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=America/Manaus

# CAs extras (proxy/antivírus com inspeção HTTPS) vindos da pasta ./certs
COPY --from=certs . /usr/local/share/ca-certificates/extra/
RUN find /usr/local/share/ca-certificates/extra -type f ! -name '*.crt' -delete && update-ca-certificates

# claude-2 — ponto facial: libglib2.0-0 para o OpenCV (reconhecimento do rosto no servidor)
# base de fusos horários do sistema (TZ) e cliente do PostgreSQL 16 (pg_dump/pg_restore do backup automático),
# do repositório oficial PGDG, na mesma versão maior do servidor
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata curl ca-certificates libglib2.0-0 \
    && install -d /usr/share/postgresql-common/pgdg \
    && curl -fsSL --retry 5 --retry-all-errors --retry-delay 3 -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc \
        https://www.postgresql.org/media/keys/ACCC4CF8.asc \
    && . /etc/os-release \
    && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt ${VERSION_CODENAME}-pgdg main" \
        > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client-18 \
    && apt-get purge -y curl && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/* \
    && pg_dump --version
ENV PIP_CERT=/etc/ssl/certs/ca-certificates.crt
# rede com inspeção HTTPS (antivírus) é lenta: timeout e retries altos para o pip
ENV PIP_DEFAULT_TIMEOUT=180 PIP_RETRIES=10

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
# utilitários de manutenção (carga da estrutura comercial, geração do catálogo do Atlas)
COPY tools ./tools

EXPOSE 8000
# vários processos (WEB_CONCURRENCY, padrão 2): o agendador roda só no líder (advisory lock do PostgreSQL)
ENV WEB_CONCURRENCY=2
CMD ["sh", "-c", "exec uvicorn app.main:app --host ${HOST:-0.0.0.0} --port 8000 --workers ${WEB_CONCURRENCY} --timeout-keep-alive 30"]
