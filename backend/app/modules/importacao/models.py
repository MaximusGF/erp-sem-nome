"""Central de importações, migrações e sincronizações (Atlas ERP-0312 a ERP-0327).

Um job guarda o arquivo recebido, o mapeamento usado, o resultado por linha e a evidência da carga.
Nada é sobrescrito em silêncio: cada linha tem estado próprio e o job pode ser revertido/compensado.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

# estados do job
CARREGADO, VALIDADO, SIMULADO, CONCLUIDO, PARCIAL, REJEITADO, REVERTIDO = (
    "CARREGADO", "VALIDADO", "SIMULADO", "CONCLUIDO", "PARCIAL", "REJEITADO", "REVERTIDO")
# estados da linha
L_VALIDA, L_INVALIDA, L_CRIADA, L_ATUALIZADA, L_IGNORADA, L_REJEITADA, L_REVERTIDA = (
    "VALIDA", "INVALIDA", "CRIADA", "ATUALIZADA", "IGNORADA", "REJEITADA", "REVERTIDA")
# tipos de carga (o briefing separa os três)
OPERACIONAL, HISTORICA, ABERTURA = "OPERACIONAL", "HISTORICA", "ABERTURA"


class ModeloImportacao(Timestamped, Base):
    """Mapeamento salvo coluna de origem → campo do ERP, por entidade (ERP-0315)."""
    __tablename__ = "imp_modelos"
    __table_args__ = (UniqueConstraint("entidade", "nome"),)

    entidade: Mapped[str] = mapped_column(String(30), index=True)
    nome: Mapped[str] = mapped_column(String(80))
    versao: Mapped[int] = mapped_column(default=1)
    mapeamento: Mapped[str] = mapped_column(Text)  # JSON {coluna_origem: campo_destino}
    transformacoes: Mapped[str | None] = mapped_column(Text)  # JSON {campo: regra}
    valores_padrao: Mapped[str | None] = mapped_column(Text)  # JSON {campo: valor}
    ativo: Mapped[bool] = mapped_column(default=True)


class ImportacaoJob(Timestamped, Base):
    """Uma carga: arquivo, modo, estado e totais (ERP-0312, ERP-0314, ERP-0316)."""
    __tablename__ = "imp_jobs"
    __table_args__ = (UniqueConstraint("coligada_id", "idempotency_key"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    entidade: Mapped[str] = mapped_column(String(30), index=True)
    modo: Mapped[str] = mapped_column(String(12), default=OPERACIONAL)
    sistema_id: Mapped[int | None] = mapped_column(ForeignKey("int_sistemas.id"))  # origem, quando houver
    arquivo_nome: Mapped[str] = mapped_column(String(200))
    formato: Mapped[str] = mapped_column(String(6))  # CSV | XLSX
    checksum: Mapped[str] = mapped_column(String(64))
    tamanho_bytes: Mapped[int] = mapped_column(default=0)
    idempotency_key: Mapped[str] = mapped_column(String(80), index=True)
    competencia: Mapped[date | None]
    mapeamento: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(12), default=CARREGADO, index=True)
    total_linhas: Mapped[int] = mapped_column(default=0)
    validas: Mapped[int] = mapped_column(default=0)
    invalidas: Mapped[int] = mapped_column(default=0)
    criadas: Mapped[int] = mapped_column(default=0)
    atualizadas: Mapped[int] = mapped_column(default=0)
    ignoradas: Mapped[int] = mapped_column(default=0)
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    erro: Mapped[str | None] = mapped_column(Text)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    executado_em: Mapped[datetime | None] = mapped_column(DateTime)
    revertido_em: Mapped[datetime | None] = mapped_column(DateTime)
    motivo_reversao: Mapped[str | None] = mapped_column(String(255))

    linhas: Mapped[list["ImportacaoLinha"]] = relationship(
        cascade="all, delete-orphan", order_by="ImportacaoLinha.numero", lazy="selectin")


class ImportacaoLinha(Base):
    """Linha do arquivo com o que foi lido, o resultado e o registro que ela criou (ERP-0316/0326)."""
    __tablename__ = "imp_linhas"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("imp_jobs.id", ondelete="CASCADE"), index=True)
    numero: Mapped[int]  # linha do arquivo (1 = primeira após o cabeçalho)
    dados: Mapped[str] = mapped_column(Text)  # JSON da linha, já mapeada
    chave_externa: Mapped[str | None] = mapped_column(String(80), index=True)
    estado: Mapped[str] = mapped_column(String(10), default=L_VALIDA, index=True)
    erros: Mapped[str | None] = mapped_column(Text)
    registro_id: Mapped[int | None]
    registro_tipo: Mapped[str | None] = mapped_column(String(30))
    valor: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    observacao: Mapped[str | None] = mapped_column(String(255))
