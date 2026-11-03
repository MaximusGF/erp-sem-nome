from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


class ConsultaSQL(Timestamped, Base):
    """Sentença SQL salva (somente leitura), com parâmetros `:nome` e variáveis `:$CODCOLIGADA`, `:$CODFILIAL`."""
    __tablename__ = "consultas_sql"

    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"))  # vazio = todas
    codigo: Mapped[str] = mapped_column(String(30), unique=True)
    titulo: Mapped[str] = mapped_column(String(120))
    sistema: Mapped[str] = mapped_column(String(12), default="GLOBAIS")
    sentenca: Mapped[str] = mapped_column(Text)
    perfis: Mapped[str | None] = mapped_column(String(500))  # ids de perfis autorizados (vazio = quem tem permissão)
    criado_por: Mapped[int | None]


class CuboVisao(Timestamped, Base):
    """Visão salva de um cubo (dimensões, medidas e filtros escolhidos)."""
    __tablename__ = "cubo_visoes"

    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"))
    cubo: Mapped[str] = mapped_column(String(40))
    nome: Mapped[str] = mapped_column(String(80))
    configuracao: Mapped[str] = mapped_column(Text)  # JSON
    compartilhada: Mapped[bool] = mapped_column(default=False)


# claude-1 — dicionário ------------------------------------------------------------------------------

class DicTabela(Base):
    """Dicionário de dados: tabela ou visão consultável (regenerado na subida a partir dos modelos)."""
    __tablename__ = "dic_tabelas"

    tabela: Mapped[str] = mapped_column(String(80), primary_key=True)
    modulo: Mapped[str] = mapped_column(String(20), index=True)  # sistema/módulo (FINANCEIRO, ESTOQUE...)
    descricao: Mapped[str] = mapped_column(String(500))
    colunas: Mapped[int] = mapped_column(default=0)
    registros_aprox: Mapped[int | None]
    visao: Mapped[bool] = mapped_column(default=False)


class DicColuna(Base):
    """Dicionário de dados: coluna de uma tabela consultável (sem colunas sensíveis)."""
    __tablename__ = "dic_colunas"

    id: Mapped[int] = mapped_column(primary_key=True)
    tabela: Mapped[str] = mapped_column(String(80), index=True)
    ordem: Mapped[int] = mapped_column(default=0)
    coluna: Mapped[str] = mapped_column(String(80))
    tipo: Mapped[str] = mapped_column(String(60))
    aceita_nulo: Mapped[bool] = mapped_column(default=True)
    descricao: Mapped[str] = mapped_column(String(500))
    referencia: Mapped[str | None] = mapped_column(String(120))  # tabela.coluna da chave estrangeira


from app.modules.consultas import visoes as _visoes  # noqa: E402,F401  claude-1 — dicionário: registra as visões
