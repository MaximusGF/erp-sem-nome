from datetime import date, datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


class Coligada(Timestamped, Base):
    """Empresa (pessoa jurídica). Agrupa filiais, plano de contas, contas bancárias e acessos."""
    __tablename__ = "coligadas"

    codigo: Mapped[int] = mapped_column(unique=True)
    razao_social: Mapped[str] = mapped_column(String(150))
    nome_fantasia: Mapped[str | None] = mapped_column(String(150))
    cnpj: Mapped[str] = mapped_column(String(14), unique=True)
    ativa: Mapped[bool] = mapped_column(default=True)


class Usuario(Timestamped, Base):
    __tablename__ = "usuarios"

    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    senha_hash: Mapped[str] = mapped_column(String(200))
    ativo: Mapped[bool] = mapped_column(default=True)
    admin: Mapped[bool] = mapped_column(default=False)  # administrador geral ("mestre")
    trocar_senha: Mapped[bool] = mapped_column(default=False)
    senha_alterada_em: Mapped[datetime | None] = mapped_column(DateTime)
    tentativas_falhas: Mapped[int] = mapped_column(default=0)
    bloqueado_ate: Mapped[datetime | None] = mapped_column(DateTime)
    acesso_inicio: Mapped[date | None]
    acesso_fim: Mapped[date | None]
    ultimo_acesso: Mapped[datetime | None] = mapped_column(DateTime)


class Filial(Timestamped, Base):
    """Estabelecimento (CNPJ próprio). Base de NF-e, livros fiscais e folha."""
    __tablename__ = "filiais"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(4))
    razao_social: Mapped[str] = mapped_column(String(150))
    nome_fantasia: Mapped[str | None] = mapped_column(String(150))
    cnpj: Mapped[str] = mapped_column(String(14), unique=True)
    inscricao_estadual: Mapped[str | None] = mapped_column(String(20))
    inscricao_municipal: Mapped[str | None] = mapped_column(String(20))
    # CRT da NF-e: 1 = Simples Nacional, 2 = Simples (excesso de sublimite), 3 = Regime Normal
    crt: Mapped[int] = mapped_column(default=3)
    regime_pis_cofins: Mapped[str] = mapped_column(String(15), default="CUMULATIVO")  # CUMULATIVO | NAO_CUMULATIVO
    contribuinte_ipi: Mapped[bool] = mapped_column(default=False)
    cep: Mapped[str | None] = mapped_column(String(8))
    logradouro: Mapped[str | None] = mapped_column(String(150))
    numero: Mapped[str | None] = mapped_column(String(20))
    complemento: Mapped[str | None] = mapped_column(String(80))
    bairro: Mapped[str | None] = mapped_column(String(80))
    cidade: Mapped[str] = mapped_column(String(80))
    uf: Mapped[str] = mapped_column(String(2))
    codigo_ibge: Mapped[str] = mapped_column(String(7))
    telefone: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(160))
    ambiente_nfe: Mapped[int] = mapped_column(default=2)  # 1 produção, 2 homologação
    ativa: Mapped[bool] = mapped_column(default=True)

    __table_args__ = (UniqueConstraint("coligada_id", "codigo"),)

    coligada: Mapped[Coligada] = relationship(lazy="joined")


class SequenciaDocumento(Base):
    """Último número usado por escopo: 'F<filial>:NFE-55-1', 'F<filial>:TMOV-3', 'C<coligada>:LCT'."""
    __tablename__ = "sequencias_documento"

    id: Mapped[int] = mapped_column(primary_key=True)
    escopo: Mapped[str] = mapped_column(String(40), unique=True)
    ultimo: Mapped[int] = mapped_column(default=0)


class SequenciaConfig(Base):
    """Apresentação da sequência na central de numeração (ERP-0010): prefixo, sufixo e tamanho para exibir e
    exportar. O documento continua guardando o número inteiro."""
    __tablename__ = "sequencias_config"

    id: Mapped[int] = mapped_column(primary_key=True)
    escopo: Mapped[str] = mapped_column(String(40), unique=True)
    descricao: Mapped[str | None] = mapped_column(String(120))
    prefixo: Mapped[str] = mapped_column(String(10), default="")
    sufixo: Mapped[str] = mapped_column(String(10), default="")
    tamanho: Mapped[int] = mapped_column(default=0)  # 0 = sem zeros à esquerda
    reinicio: Mapped[str] = mapped_column(String(7), default="NUNCA")  # NUNCA | ANUAL | MENSAL (por exercício)


class ReservaNumeracao(Base):
    """Faixa reservada (contingência, talão manual, migração): a numeração automática salta a faixa enquanto ela
    estiver vigente."""
    __tablename__ = "sequencias_reservas"

    id: Mapped[int] = mapped_column(primary_key=True)
    escopo: Mapped[str] = mapped_column(String(40), index=True)
    inicio: Mapped[int]
    fim: Mapped[int]
    motivo: Mapped[str] = mapped_column(String(200))
    expira_em: Mapped[date | None]
    cancelada: Mapped[bool] = mapped_column(default=False)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criada_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
