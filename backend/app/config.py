import os
import time


class Settings:
    # fuso de operação: datas "de hoje", criado_em e eventos ficam no horário local (Manaus = UTC-4, sem horário
    # de verão). O contêiner e o PostgreSQL usam o mesmo TZ (docker-compose.yml).
    tz = os.getenv("TZ", "America/Manaus")
    database_url = os.getenv("DATABASE_URL", "sqlite:///./erp.db")
    secret_key = os.getenv("SECRET_KEY", "dev-secret-troque-em-producao-0123456789")
    token_minutes = int(os.getenv("TOKEN_MINUTES", "480"))
    admin_email = os.getenv("ADMIN_EMAIL", "admin@erp.local")
    admin_password = os.getenv("ADMIN_PASSWORD", "Admin@2026")
    seed_demo = os.getenv("SEED_DEMO", "false").lower() == "true"
    # documentação interativa da API (Swagger) só quando explicitamente habilitada
    habilitar_docs = os.getenv("ENABLE_DOCS", "false").lower() == "true"
    # credenciais do usuário somente leitura usado pelas consultas SQL e cubos (PostgreSQL)
    consulta_usuario = os.getenv("CONSULTA_DB_USER", "")
    consulta_senha = os.getenv("CONSULTA_DB_PASSWORD", "consulta-troque-esta-senha")
    # chave para criptografar certificados digitais e segredos de integração
    chave_cripto = os.getenv("ENCRYPTION_KEY", "")
    cors_origins = [o for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o]
    # NF-e / SEFAZ: REAL transmite aos webservices; SIMULADO (padrão) assina de verdade e
    # devolve a autorização localmente, para operar sem conectividade/homologação liberada.
    fiscal_sefaz_modo = os.getenv("FISCAL_SEFAZ_MODO", "SIMULADO").upper()
    fiscal_ambiente = int(os.getenv("FISCAL_AMBIENTE", "2"))  # 1 produção, 2 homologação
    fiscal_timeout = int(os.getenv("FISCAL_TIMEOUT", "30"))
    fiscal_uf_autorizador = os.getenv("FISCAL_UF_AUTORIZADOR", "").upper()  # força um autorizador (ex.: AM)
    # e-mail das notificações (opcional: sem SMTP_HOST o aviso fica só no ERP)
    smtp_host = os.getenv("SMTP_HOST", "")
    smtp_porta = int(os.getenv("SMTP_PORT", "587"))
    smtp_usuario = os.getenv("SMTP_USER", "")
    smtp_senha = os.getenv("SMTP_PASSWORD", "")
    smtp_tls = os.getenv("SMTP_TLS", "true").lower() == "true"
    smtp_remetente = os.getenv("SMTP_FROM", "erp@localhost")
    # agendador interno de rotinas (escalonamento, outbox, prazos); intervalo em segundos
    agendador_ativo = os.getenv("AGENDADOR_ATIVO", "true").lower() == "true"
    agendador_intervalo = int(os.getenv("AGENDADOR_INTERVALO", "300"))


settings = Settings()

# alinha datetime.now()/date.today() do processo ao fuso de operação (Linux/macOS; no Windows vale o fuso do sistema)
if hasattr(time, "tzset"):
    os.environ["TZ"] = settings.tz
    time.tzset()
