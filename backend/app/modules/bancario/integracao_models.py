"""Credenciais e trilha dos canais com o banco (SFTP/VAN, API, agregador de Open Finance)."""
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


class CredencialBancaria(Timestamped, Base):
    """Canal de um convênio de pagamento, de cobrança ou de uma conta (agregador). Segredos ficam cifrados."""
    __tablename__ = "ban_credenciais"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    convenio_id: Mapped[int | None] = mapped_column(ForeignKey("ban_convenios.id"), unique=True)
    convenio_cobranca_id: Mapped[int | None] = mapped_column(ForeignKey("cob_convenios.id"), unique=True)
    conta_bancaria_id: Mapped[int | None] = mapped_column(ForeignKey("contas_bancarias.id"), unique=True)
    canal: Mapped[str] = mapped_column(String(10))  # PASTA | SFTP | API | AGREGADOR
    ambiente: Mapped[str] = mapped_column(String(12), default="HOMOLOGACAO")  # HOMOLOGACAO | PRODUCAO
    host: Mapped[str | None] = mapped_column(String(200))
    porta: Mapped[int | None]
    usuario: Mapped[str | None] = mapped_column(String(120))
    impressao_servidor: Mapped[str | None] = mapped_column(String(120))
    diretorio_remessa: Mapped[str | None] = mapped_column(String(300))
    diretorio_retorno: Mapped[str | None] = mapped_column(String(300))
    base_url: Mapped[str | None] = mapped_column(String(300))
    token_url: Mapped[str | None] = mapped_column(String(300))
    client_id: Mapped[str | None] = mapped_column(String(200))
    escopos: Mapped[str | None] = mapped_column(String(300))
    conta_externa: Mapped[str | None] = mapped_column(String(120))  # id da conta no agregador
    mapeamentos: Mapped[str] = mapped_column(Text, default="{}")  # JSON: operação → método, caminho, corpo, campos
    segredos: Mapped[bytes | None] = mapped_column(LargeBinary)  # Fernet: senha, chave privada, client_secret, PEMs
    ativo: Mapped[bool] = mapped_column(default=True)
    testado_em: Mapped[datetime | None] = mapped_column(DateTime)
    teste_ok: Mapped[bool | None]
    ultima_mensagem: Mapped[str | None] = mapped_column(String(500))
    sincronizado_ate: Mapped[date | None] = mapped_column(Date)  # agregador: última data de transações lida


class TrocaArquivo(Base):
    """Cada arquivo enviado ou recebido por um canal, com hash e resultado do processamento."""
    __tablename__ = "ban_trocas_arquivo"

    id: Mapped[int] = mapped_column(primary_key=True)
    credencial_id: Mapped[int] = mapped_column(ForeignKey("ban_credenciais.id"), index=True)
    sentido: Mapped[str] = mapped_column(String(8))  # ENVIO | RETORNO
    nome_arquivo: Mapped[str] = mapped_column(String(160))
    hash_sha256: Mapped[str] = mapped_column(String(64), index=True)
    protocolo: Mapped[str | None] = mapped_column(String(80))
    sucesso: Mapped[bool] = mapped_column(default=True)
    mensagem: Mapped[str | None] = mapped_column(String(500))
    em: Mapped[datetime] = mapped_column(DateTime)


class ChamadaApiBancaria(Base):
    """Trilha de cada chamada de API ao banco (sem segredos): operação, referência, status e resposta resumida."""
    __tablename__ = "ban_chamadas_api"

    id: Mapped[int] = mapped_column(primary_key=True)
    credencial_id: Mapped[int] = mapped_column(ForeignKey("ban_credenciais.id"), index=True)
    operacao: Mapped[str] = mapped_column(String(30))
    referencia: Mapped[str | None] = mapped_column(String(60), index=True)  # ordem, txid
    sucesso: Mapped[bool]
    resposta: Mapped[str | None] = mapped_column(Text)
    em: Mapped[datetime] = mapped_column(DateTime)
