"""Segurança da instalação: em produção (AMBIENTE=producao) a API não sobe com segredos padrão ou fracos.

Conferido na importação de `app.main`, antes de criar o app: a mensagem lista cada variável a corrigir no `.env`.
Em produção também força SEED_DEMO=false (nada de empresa fictícia) e ENABLE_DOCS=false (sem Swagger público).
"""
import logging
import os
import re

from sqlalchemy.engine import make_url

log = logging.getLogger(__name__)

# valores de exemplo ou de desenvolvimento que já circularam no repositório (compose, .env.example, testes)
PADROES_INSEGUROS = {
    "dev-secret-troque-em-producao-0123456789", "troque-esta-chave-em-producao-0123456789",
    "gere-uma-chave-longa-e-aleatoria-com-32-ou-mais-caracteres",
    "dev-chave-de-certificados-troque-em-producao", "gere-outra-chave-longa-e-aleatoria-so-para-os-certificados",
    "chave-de-teste-para-certificados", "admin@2026", "teste@1234", "erp", "postgres", "admin", "senha", "123456",
    "consulta-troque-esta-senha",
}
PALAVRAS_DE_EXEMPLO = ("troque", "gere-uma", "gere-outra", "exemplo", "changeme", "change-me", "default", "secret-dev")
MIN_CHAVE = 32
MIN_SENHA = 12


class ConfiguracaoInsegura(RuntimeError):
    pass


def _padrao(valor: str) -> bool:
    v = valor.strip().lower()
    return v in PADROES_INSEGUROS or any(p in v for p in PALAVRAS_DE_EXEMPLO)


def problema_chave(nome: str, valor: str | None) -> str | None:
    if not valor:
        return f"{nome} não foi definida"
    if _padrao(valor):
        return f"{nome} ainda tem o valor de exemplo/desenvolvimento"
    if len(valor) < MIN_CHAVE:
        return f"{nome} é curta demais ({len(valor)} caracteres; use {MIN_CHAVE} ou mais)"
    if len(set(valor)) < 10:
        return f"{nome} é fraca (poucos caracteres distintos)"
    return None


def problema_senha(nome: str, valor: str | None) -> str | None:
    if not valor:
        return f"{nome} não foi definida"
    if _padrao(valor):
        return f"{nome} ainda tem o valor padrão/de exemplo"
    if len(valor) < MIN_SENHA:
        return f"{nome} é curta demais ({len(valor)} caracteres; use {MIN_SENHA} ou mais)"
    classes = sum(bool(re.search(p, valor)) for p in (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9]"))
    if classes < 3:
        return f"{nome} é fraca (misture maiúsculas, minúsculas, números e símbolos)"
    return None


def senha_do_banco(database_url: str) -> str | None:
    """DB_PASSWORD quando informada; senão, a senha embutida em DATABASE_URL."""
    if os.getenv("DB_PASSWORD") is not None:
        return os.getenv("DB_PASSWORD")
    try:
        return make_url(database_url).password
    except Exception:  # noqa: BLE001 — URL malformada falha adiante, na conexão
        return None


def problemas_producao(cfg) -> list[str]:
    problemas = [problema_chave("SECRET_KEY", cfg.secret_key), problema_chave("ENCRYPTION_KEY", cfg.chave_cripto),
                 problema_senha("ADMIN_PASSWORD", cfg.admin_password)]
    if cfg.secret_key and cfg.secret_key == cfg.chave_cripto:
        problemas.append("ENCRYPTION_KEY precisa ser diferente de SECRET_KEY")
    if cfg.database_url.startswith("sqlite"):
        problemas.append("DATABASE_URL aponta para SQLite; produção usa PostgreSQL")
    else:
        problemas.append(problema_senha("DB_PASSWORD", senha_do_banco(cfg.database_url)))
    if cfg.consulta_usuario:
        problemas.append(problema_senha("CONSULTA_DB_PASSWORD", cfg.consulta_senha))
    return [p for p in problemas if p]


def verificar_instalacao(cfg) -> None:
    """Recusa a subida em produção com configuração insegura e aplica os padrões obrigatórios de produção."""
    if not cfg.producao:
        return
    problemas = problemas_producao(cfg)
    if problemas:
        raise ConfiguracaoInsegura(
            "AMBIENTE=producao: a API não vai subir com configuração insegura. Corrija no arquivo .env:\n  - "
            + "\n  - ".join(problemas)
            + "\nGere chaves com: python -c \"import secrets; print(secrets.token_urlsafe(48))\"")
    if cfg.seed_demo or cfg.habilitar_docs:
        log.warning("AMBIENTE=producao: SEED_DEMO e ENABLE_DOCS foram desligados")
    cfg.seed_demo = False
    cfg.habilitar_docs = False
