"""Conexão bancária por Open Finance via agregador (Pluggy): configuração, conexões (itens), contas e pagamentos
Pix iniciados pelo Open Finance. Tudo por coligada; segredos cifrados (Fernet)."""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, LargeBinary, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


class AgregadorOpenFinance(Timestamped, Base):
    __tablename__ = "ban_of_agregadores"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), unique=True)
    provedor: Mapped[str] = mapped_column(String(10), default="PLUGGY")
    ambiente: Mapped[str] = mapped_column(String(12), default="SANDBOX")  # SANDBOX | PRODUCAO
    base_url: Mapped[str] = mapped_column(String(300), default="https://api.pluggy.ai")
    connect_script_url: Mapped[str | None] = mapped_column(String(300))  # widget oficial (carregado só na tela)
    connect_url: Mapped[str | None] = mapped_column(String(300))  # alternativa: Connect hospedado (redirect)
    client_id: Mapped[str] = mapped_column(String(200))
    segredos: Mapped[bytes | None] = mapped_column(LargeBinary)  # client_secret e segredo do webhook
    ativo: Mapped[bool] = mapped_column(default=True)


class ConexaoOpenFinance(Timestamped, Base):
    """Um item do agregador: o consentimento do usuário com um banco."""
    __tablename__ = "ban_of_conexoes"
    __table_args__ = (UniqueConstraint("agregador_id", "item_id"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    agregador_id: Mapped[int] = mapped_column(ForeignKey("ban_of_agregadores.id"))
    item_id: Mapped[str] = mapped_column(String(60), index=True)
    conector_id: Mapped[str | None] = mapped_column(String(30))
    banco: Mapped[str] = mapped_column(String(120))
    # CONECTADA | ATUALIZANDO | LOGIN_ERRO | AGUARDANDO_USUARIO | CONSENTIMENTO_EXPIRADO | REVOGADA | DESCONECTADA | ERRO
    status: Mapped[str] = mapped_column(String(24), default="CONECTADA", index=True)
    status_externo: Mapped[str | None] = mapped_column(String(40))
    consentimento_ate: Mapped[datetime | None] = mapped_column(DateTime)
    ultima_sincronizacao: Mapped[datetime | None] = mapped_column(DateTime)
    mensagem: Mapped[str | None] = mapped_column(String(500))
    ativo: Mapped[bool] = mapped_column(default=True)
    conectado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    logo_url: Mapped[str | None] = mapped_column(String(300))  # imagem do banco (conector do agregador)
    cor: Mapped[str | None] = mapped_column(String(9))  # cor principal do banco, para o cartão da conexão


class ContaOpenFinance(Timestamped, Base):
    """Conta do item no agregador, vinculada (ou não) a uma conta bancária do ERP."""
    __tablename__ = "ban_of_contas"
    __table_args__ = (UniqueConstraint("conexao_id", "conta_externa"),)

    conexao_id: Mapped[int] = mapped_column(ForeignKey("ban_of_conexoes.id"), index=True)
    conta_externa: Mapped[str] = mapped_column(String(60))
    nome: Mapped[str] = mapped_column(String(120))
    numero: Mapped[str | None] = mapped_column(String(40))
    tipo: Mapped[str | None] = mapped_column(String(30))
    saldo: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    conta_bancaria_id: Mapped[int | None] = mapped_column(ForeignKey("contas_bancarias.id"), unique=True)
    sincronizado_ate: Mapped[date | None] = mapped_column(Date)


class PagamentoOpenFinance(Timestamped, Base):
    """Pix iniciado pelo Open Finance para pagar um título: o usuário autoriza no banco; a confirmação baixa."""
    __tablename__ = "ban_of_pagamentos"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    conta_id: Mapped[int] = mapped_column(ForeignKey("ban_of_contas.id"))
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    chave_pix: Mapped[str] = mapped_column(String(80))
    id_externo: Mapped[str | None] = mapped_column(String(60), unique=True)
    url_autorizacao: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(12), default="PENDENTE", index=True)  # PENDENTE|CONFIRMADO|RECUSADO
    status_externo: Mapped[str | None] = mapped_column(String(40))
    confirmado_em: Mapped[datetime | None] = mapped_column(DateTime)
    baixa_id: Mapped[int | None] = mapped_column(ForeignKey("baixas.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
