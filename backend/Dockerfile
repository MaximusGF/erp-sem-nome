FROM python:3.12-slim

WORKDIR /app
# fuso de operação: datas e horas do sistema no horário de Manaus (sobrescreva com TZ no .env)
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=America/Manaus

# CAs extras (proxy/antivírus com inspeção HTTPS) vindos da pasta ./certs
COPY --from=certs . /usr/local/share/ca-certificates/extra/
RUN find /usr/local/share/ca-certificates/extra -type f ! -name '*.crt' -delete && update-ca-certificates

# base de fusos horários do sistema (TZ)
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*
ENV PIP_CERT=/etc/ssl/certs/ca-certificates.crt
# rede com inspeção HTTPS (antivírus) é lenta: timeout e retries altos para o pip
ENV PIP_DEFAULT_TIMEOUT=180 PIP_RETRIES=10

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
# utilitários de manutenção (carga da estrutura comercial, geração do catálogo do Atlas)
COPY tools ./tools

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
