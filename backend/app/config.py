import os
import time


class Settings:
    # fuso de operação: datas "de hoje", criado_em e eventos ficam no horário local (Manaus = UTC-4, sem horário
    # de verão). O contêiner e o PostgreSQL usam o mesmo TZ (docker-compose.yml).
    tz = os.getenv("TZ", "America/Manaus")
    # producao: a subida recusa segredos padrão/fracos e força SEED_DEMO=false e ENABLE_DOCS=false (app/instalacao.py)
    ambiente = os.getenv("AMBIENTE", "desenvolvimento").strip().lower()
    # limite de tentativas de login com falha por IP, numa janela deslizante (0 desliga); contado em memória, por
    # processo (com WEB_CONCURRENCY > 1, cada worker conta o seu)
    login_limite_falhas = int(os.getenv("LOGIN_LIMITE_FALHAS", "10"))
    login_limite_janela = int(os.getenv("LOGIN_LIMITE_JANELA", "900"))  # segundos
    # proxies cujo cabeçalho X-Real-IP / X-Forwarded-For é aceito como IP do cliente (nginx e Caddy na rede do compose)
    proxies_confiaveis = [p.strip() for p in os.getenv(
        "PROXIES_CONFIAVEIS", "127.0.0.1/32,::1/128,172.16.0.0/12").split(",") if p.strip()]
    database_url = os.getenv("DATABASE_URL", "sqlite:///./erp.db")
    # pool de conexões do SQLAlchemy (por processo/worker da API; PostgreSQL)
    db_pool_size = int(os.getenv("DB_POOL_SIZE", "5"))
    db_max_overflow = int(os.getenv("DB_MAX_OVERFLOW", "10"))
    db_pool_recycle = int(os.getenv("DB_POOL_RECYCLE", "1800"))  # segundos
    db_pool_timeout = int(os.getenv("DB_POOL_TIMEOUT", "30"))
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
    # Open Finance: conta da empresa no Pluggy, configurada uma vez no servidor. Com estas variáveis, "Conectar banco"
    # funciona sem ninguém preencher nada na tela (cada coligada é ativada automaticamente).
    pluggy_client_id = os.getenv("PLUGGY_CLIENT_ID", "").strip()
    pluggy_client_secret = os.getenv("PLUGGY_CLIENT_SECRET", "").strip()
    pluggy_ambiente = os.getenv("PLUGGY_AMBIENTE", "SANDBOX").strip().upper()  # SANDBOX | PRODUCAO
    url_publica = os.getenv("URL_PUBLICA", "").strip().rstrip("/")  # endereço do ERP na internet (volta do banco e avisos)
    fiscal_ambiente = int(os.getenv("FISCAL_AMBIENTE", "2"))  # 1 produção, 2 homologação
    fiscal_timeout = int(os.getenv("FISCAL_TIMEOUT", "30"))
    fiscal_uf_autorizador = os.getenv("FISCAL_UF_AUTORIZADOR", "").upper()  # força um autorizador (ex.: AM)
    # claude-2 — responsável técnico pelo software emissor (infRespTec, NT 2018.005): obrigatório na SEFAZ-AM
    fiscal_resp_tec_cnpj = "".join(c for c in os.getenv("FISCAL_RESP_TEC_CNPJ", "") if c.isdigit())
    fiscal_resp_tec_contato = os.getenv("FISCAL_RESP_TEC_CONTATO", "").strip()
    fiscal_resp_tec_email = os.getenv("FISCAL_RESP_TEC_EMAIL", "").strip()
    fiscal_resp_tec_fone = "".join(c for c in os.getenv("FISCAL_RESP_TEC_FONE", "") if c.isdigit())
    # claude-2 — 11/12/2026: tributos aproximados (Lei 12.741) pela API do IBPT; token gratuito ligado ao CNPJ cadastrado
    ibpt_token = os.getenv("IBPT_TOKEN", "").strip()  # claude-2
    ibpt_cnpj = "".join(c for c in os.getenv("IBPT_CNPJ", "") if c.isdigit())  # claude-2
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
    # retenção da auditoria (rotina auditoria_retencao): meses na tabela antes de ir para o arquivo comprimido.
    # Requisições: o Marco Civil (art. 15) exige ao menos 6 meses de registros de acesso; padrão 24.
    # Alterações de dados: sustentam escrituração fiscal/contábil (prazo decadencial de 5 anos, CTN art. 173/174,
    # com folga); padrão 72. O arquivo continua guardado e é a prova; só sai da tabela.
    auditoria_retencao_meses = int(os.getenv("AUDITORIA_RETENCAO_MESES", "24"))
    auditoria_alteracoes_retencao_meses = int(os.getenv("AUDITORIA_ALTERACOES_RETENCAO_MESES", "72"))
    auditoria_arquivo_dir = os.getenv("AUDITORIA_ARQUIVO_DIR", "/backups/auditoria-arquivo")
    auditoria_arquivo_limite = int(os.getenv("AUDITORIA_ARQUIVO_LIMITE", "50000"))  # linhas por tabela por rodada
    # claude-2 — 07/12/2026: vigilância de requisições (app/vigilancia.py). Contagem por IP em cada worker; acima do
    # limite o IP fica bloqueado (429) por VIGILANCIA_BLOQUEIO_MIN, abre incidente e avisa os administradores.
    vigilancia_ativa = os.getenv("VIGILANCIA_ATIVA", "true").lower() == "true"
    vigilancia_por_segundo = int(os.getenv("VIGILANCIA_POR_SEGUNDO", "60"))      # rajada por IP
    vigilancia_por_minuto = int(os.getenv("VIGILANCIA_POR_MINUTO", "1500"))      # volume sustentado por IP
    vigilancia_varredura = int(os.getenv("VIGILANCIA_VARREDURA", "60"))          # 401/403/404 por IP por minuto
    vigilancia_global_por_segundo = int(os.getenv("VIGILANCIA_GLOBAL_POR_SEGUNDO", "800"))  # todos os IPs: só alerta
    vigilancia_bloqueio_min = int(os.getenv("VIGILANCIA_BLOQUEIO_MIN", "15"))
    vigilancia_ips_liberados = [p.strip() for p in os.getenv("VIGILANCIA_IPS_LIBERADOS", "").split(",") if p.strip()]
    # backup automático do banco (rotina administracao_operacao): plano diário criado uma vez, no volume montado
    backup_automatico = os.getenv("BACKUP_AUTOMATICO", "false").lower() == "true"
    backup_dir = os.getenv("BACKUP_DIR", "/backups")
    backup_retencao_dias = int(os.getenv("BACKUP_RETENCAO_DIAS", "14"))
    backup_hora = int(os.getenv("BACKUP_HORA", "2"))  # hora local a partir da qual o backup do dia roda
    # a cada N dias, o backup do agendador é restaurado num banco temporário para provar que abre (0 desliga)
    backup_teste_restauracao_dias = int(os.getenv("BACKUP_TESTE_RESTAURACAO_DIAS", "7"))

    @property
    def producao(self) -> bool:
        return self.ambiente in ("producao", "produção", "production", "prod")


settings = Settings()

# alinha datetime.now()/date.today() do processo ao fuso de operação (Linux/macOS; no Windows vale o fuso do sistema)
if hasattr(time, "tzset"):
    os.environ["TZ"] = settings.tz
    time.tzset()
