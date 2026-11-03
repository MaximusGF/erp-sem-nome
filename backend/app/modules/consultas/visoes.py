"""Visões seguras para cruzar dados de segurança nas Consultas SQL (claude-1 — dicionário).

As tabelas de segurança (`usuarios`, `usuario_acessos`...) continuam protegidas para todos. Estas visões expõem
só as colunas que não são sensíveis — nunca senha, hash, tentativas, bloqueio ou tokens — e só podem ser
consultadas por quem tem permissão de consultar a segurança (`SEG_USUARIOS` ou `CONSULTAS_SEGURANCA`).

Há também as visões do dicionário (`vw_dicionario_tabelas` e `vw_dicionario_colunas`), sobre as tabelas reais
`dic_tabelas`/`dic_colunas`. Estas são livres para quem usa as Consultas SQL e não dependem do catálogo do banco:
o conteúdo é regenerado a partir do `Base.metadata` e das descrições curadas (`dicionario.regenerar`).

Tudo é criado de forma idempotente a cada `create_all` (a subida da API) e por `tools/sincronizar_esquema.py`,
e removido antes do `drop_all` (o PostgreSQL não derruba tabela com visão dependente).
"""
import logging
import re

from sqlalchemy import event, text
from sqlalchemy.engine import Connection

from app.database import Base

log = logging.getLogger(__name__)

# nome: (descrição, sentença SELECT, {coluna: (descrição, "tabela.coluna" de origem — dá o tipo)},
#        {coluna: "tabela.coluna"} relações para o dicionário e o "Montar JOIN")
VISOES: dict[str, tuple[str, str, dict[str, tuple[str, str]], dict[str, str]]] = {
    "vw_usuarios": (
        "Usuários do sistema, sem dados de autenticação (senha, tentativas, bloqueio e tokens ficam de fora).",
        "SELECT u.id, u.nome, u.email, u.ativo, u.admin, u.ultimo_acesso, u.criado_em FROM usuarios u",
        {"id": ("Identificador do usuário", "usuarios.id"), "nome": ("Nome do usuário", "usuarios.nome"),
         "email": ("E-mail (login)", "usuarios.email"), "ativo": ("Usuário ativo", "usuarios.ativo"),
         "admin": ("Administrador geral (acesso a tudo)", "usuarios.admin"),
         "ultimo_acesso": ("Data e hora do último acesso", "usuarios.ultimo_acesso"),
         "criado_em": ("Data de cadastro", "usuarios.criado_em")},
        {},
    ),
    "vw_usuario_acessos": (
        "Acessos de cada usuário por empresa (coligada) e sistema: perfil atribuído e condição de supervisor.",
        "SELECT a.usuario_id, u.nome AS usuario, u.email, a.coligada_id, c.razao_social AS empresa, a.sistema, "
        "a.perfil_id, p.nome AS perfil, a.supervisor "
        "FROM usuario_acessos a JOIN usuarios u ON u.id = a.usuario_id "
        "JOIN coligadas c ON c.id = a.coligada_id LEFT JOIN perfis p ON p.id = a.perfil_id",
        {"usuario_id": ("Usuário (vw_usuarios.id)", "usuario_acessos.usuario_id"),
         "usuario": ("Nome do usuário", "usuarios.nome"), "email": ("E-mail do usuário", "usuarios.email"),
         "coligada_id": ("Empresa (coligadas.id)", "usuario_acessos.coligada_id"),
         "empresa": ("Razão social da empresa", "coligadas.razao_social"),
         "sistema": ("Sistema (módulo) do acesso", "usuario_acessos.sistema"),
         "perfil_id": ("Perfil de acesso (perfis.id)", "usuario_acessos.perfil_id"),
         "perfil": ("Nome do perfil", "perfis.nome"),
         "supervisor": ("Supervisor do sistema na empresa (todas as ações)", "usuario_acessos.supervisor")},
        {"usuario_id": "vw_usuarios.id", "coligada_id": "coligadas.id", "perfil_id": "perfis.id"},
    ),
    "vw_perfis_permissoes": (
        "Permissões de cada perfil: recurso (menu) e ações concedidas.",
        "SELECT p.id AS perfil_id, p.codigo, p.nome AS perfil, p.sistema, p.ativo, pp.recurso, pp.acoes "
        "FROM perfis p JOIN perfil_permissoes pp ON pp.perfil_id = p.id",
        {"perfil_id": ("Perfil (perfis.id)", "perfis.id"), "codigo": ("Código do perfil", "perfis.codigo"),
         "perfil": ("Nome do perfil", "perfis.nome"), "sistema": ("Sistema do perfil", "perfis.sistema"),
         "ativo": ("Perfil ativo", "perfis.ativo"),
         "recurso": ("Recurso (menu) liberado", "perfil_permissoes.recurso"),
         "acoes": ("Ações concedidas, separadas por vírgula", "perfil_permissoes.acoes")},
        {"perfil_id": "perfis.id"},
    ),
}


# Visões do dicionário de dados: consultáveis por qualquer usuário das Consultas SQL (mesmo formato de VISOES).
VISOES_DICIONARIO: dict[str, tuple[str, str, dict[str, tuple[str, str]], dict[str, str]]] = {
    "vw_dicionario_tabelas": (
        "Dicionário: tabelas e visões que podem ser consultadas, por módulo, com descrição e registros aproximados.",
        "SELECT t.modulo, t.tabela, t.descricao, t.colunas, t.registros_aprox FROM dic_tabelas t",
        {"modulo": ("Módulo (sistema) da tabela", "dic_tabelas.modulo"),
         "tabela": ("Nome da tabela ou visão", "dic_tabelas.tabela"),
         "descricao": ("Descrição em português", "dic_tabelas.descricao"),
         "colunas": ("Quantidade de colunas", "dic_tabelas.colunas"),
         "registros_aprox": ("Registros (aproximado, na última regeneração)", "dic_tabelas.registros_aprox")},
        {},
    ),
    "vw_dicionario_colunas": (
        "Dicionário: colunas de cada tabela, com tipo, se aceita nulo, descrição e a referência (chave estrangeira).",
        "SELECT t.modulo, c.tabela, c.coluna, c.tipo, c.aceita_nulo, c.descricao, c.referencia "
        "FROM dic_colunas c JOIN dic_tabelas t ON t.tabela = c.tabela",
        {"modulo": ("Módulo (sistema) da tabela", "dic_tabelas.modulo"),
         "tabela": ("Tabela ou visão", "dic_colunas.tabela"), "coluna": ("Nome da coluna", "dic_colunas.coluna"),
         "tipo": ("Tipo SQL", "dic_colunas.tipo"), "aceita_nulo": ("Aceita nulo", "dic_colunas.aceita_nulo"),
         "descricao": ("Descrição em português", "dic_colunas.descricao"),
         "referencia": ("Chave estrangeira: tabela.coluna referenciada", "dic_colunas.referencia")},
        {"tabela": "vw_dicionario_tabelas.tabela"},
    ),
}


def criar_visoes(conn: Connection) -> list[str]:
    """Cria ou atualiza as visões seguras e as do dicionário. No PostgreSQL, cada uma num savepoint."""
    criadas = []
    postgres = conn.dialect.name == "postgresql"
    for nome, (_, sentenca, _, _) in {**VISOES, **VISOES_DICIONARIO}.items():
        try:
            if postgres:  # savepoint: um erro não aborta a transação do create_all
                with conn.begin_nested():
                    try:
                        with conn.begin_nested():
                            conn.exec_driver_sql(f"CREATE OR REPLACE VIEW {nome} AS {sentenca}")
                    except Exception:  # noqa: BLE001 - colunas mudaram: recria
                        conn.exec_driver_sql(f"DROP VIEW IF EXISTS {nome}")
                        conn.exec_driver_sql(f"CREATE VIEW {nome} AS {sentenca}")
            else:  # SQLite (testes): recria sempre, com a definição atual
                conn.exec_driver_sql(f"DROP VIEW IF EXISTS {nome}")
                conn.exec_driver_sql(f"CREATE VIEW {nome} AS {sentenca}")
            criadas.append(nome)
        except Exception as exc:  # noqa: BLE001
            log.warning("Visão %s não criada: %s", nome, exc)
    if postgres and criadas:
        _conceder_ao_usuario_de_consulta(conn, criadas)
    return criadas


def _conceder_ao_usuario_de_consulta(conn: Connection, visoes: list[str]) -> None:
    from app.config import settings
    usuario = settings.consulta_usuario
    if not usuario:
        return
    if not re.fullmatch(r"[a-z_][a-z0-9_]{2,40}", usuario):
        return
    try:
        with conn.begin_nested():
            if conn.execute(text("SELECT 1 FROM pg_roles WHERE rolname = :u"), {"u": usuario}).scalar():
                for nome in visoes:
                    conn.exec_driver_sql(f"GRANT SELECT ON {nome} TO {usuario}")
    except Exception as exc:  # noqa: BLE001
        log.warning("Permissão das visões ao usuário de consulta não concedida: %s", exc)


def remover_visoes(conn: Connection) -> None:
    for nome in {**VISOES, **VISOES_DICIONARIO}:
        conn.exec_driver_sql(f"DROP VIEW IF EXISTS {nome}")


@event.listens_for(Base.metadata, "after_create")
def _depois_de_criar(_metadata, connection, **_kw):
    criar_visoes(connection)
    from app.modules.consultas.dicionario import regenerar
    regenerar(connection)


@event.listens_for(Base.metadata, "before_drop")
def _antes_de_remover(_metadata, connection, **_kw):
    remover_visoes(connection)
