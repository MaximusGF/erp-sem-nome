"""Portal de fornecedores (Atlas ERP-0055 a ERP-0062).

A conta e a sessão são as de `portal_cliente.models` (`ptl_contas` com `tipo = FORNECEDOR`). Cotação, OC, follow-up e
nota ficam no Compras: o portal só chama `compras.sourcing`/`compras.execucao`. Aqui ficam o que o Compras não tem:
perfil do fornecedor, documentos enviados para validação, esclarecimentos, avisos de embarque, notas enviadas
(XML/DANFE) e ocorrências de fornecimento.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, LargeBinary, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


class PerfilFornecedor(Timestamped, Base):
    __tablename__ = "ptl_fornecedor_perfis"

    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), unique=True)
    segmento_atuacao: Mapped[str | None] = mapped_column(String(80))
    representante: Mapped[str | None] = mapped_column(String(120))
    contato_autorizado: Mapped[str | None] = mapped_column(String(120))
    # dados bancários: só mudam por alteração cadastral aprovada (fraude de troca de conta)
    banco: Mapped[str | None] = mapped_column(String(3))
    agencia: Mapped[str | None] = mapped_column(String(10))
    conta: Mapped[str | None] = mapped_column(String(20))
    chave_pix: Mapped[str | None] = mapped_column(String(77))
    sem_conflito_interesse: Mapped[bool | None]
    declaracao_conflito: Mapped[str | None] = mapped_column(String(1000))
    nda_aceito_em: Mapped[datetime | None] = mapped_column(DateTime)


class DocumentoEnviado(Timestamped, Base):
    """Certidão ou documento enviado pelo fornecedor; aprovado, entra no cadastro de documentos do fornecedor."""
    __tablename__ = "ptl_documentos"

    conta_id: Mapped[int] = mapped_column(ForeignKey("ptl_contas.id"), index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))  # mesmos tipos de cad_fornecedor_documentos
    numero: Mapped[str | None] = mapped_column(String(60))
    emissao: Mapped[date | None]
    validade: Mapped[date | None]
    arquivo_nome: Mapped[str] = mapped_column(String(150))
    arquivo_tipo: Mapped[str] = mapped_column(String(80))
    sha256: Mapped[str] = mapped_column(String(64))
    arquivo: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE", index=True)  # PENDENTE | APROVADO | REJEITADO
    motivo: Mapped[str | None] = mapped_column(String(255))
    documento_cadastro_id: Mapped[int | None] = mapped_column(ForeignKey("cad_fornecedor_documentos.id"))
    decidido_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class MensagemPortal(Base):
    """Conversa entre fornecedor e empresa: esclarecimento de RFQ ou mensagem de ocorrência."""
    __tablename__ = "ptl_mensagens"

    id: Mapped[int] = mapped_column(primary_key=True)
    contexto: Mapped[str] = mapped_column(String(10), index=True)  # RFQ | OCORRENCIA
    referencia_id: Mapped[int] = mapped_column(index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    autor: Mapped[str] = mapped_column(String(10))  # FORNECEDOR | EMPRESA
    autor_nome: Mapped[str] = mapped_column(String(120))
    data: Mapped[datetime] = mapped_column(DateTime)
    conteudo: Mapped[str] = mapped_column(String(2000))
    lida: Mapped[bool] = mapped_column(default=False)


class AvisoEmbarque(Timestamped, Base):
    """Confirmação de entrega (ERP-0059): expedição, transporte, volumes e nota que acompanha a carga."""
    __tablename__ = "ptl_avisos_embarque"

    conta_id: Mapped[int] = mapped_column(ForeignKey("ptl_contas.id"), index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("ordens_compra.id"), index=True)
    data_expedicao: Mapped[date]
    previsao_chegada: Mapped[date]
    transportadora: Mapped[str] = mapped_column(String(120))
    chave_cte: Mapped[str | None] = mapped_column(String(44))
    volumes: Mapped[int]
    peso_bruto: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    numero_rastreio: Mapped[str | None] = mapped_column(String(60))
    chave_nfe: Mapped[str | None] = mapped_column(String(44))
    nota_xml: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="ENVIADO")  # ENVIADO | CANCELADO
    # V10-LOG-01: container/booking da carga e se a previsão de chegada é só uma estimativa
    container_codigo: Mapped[str | None] = mapped_column(String(11))
    booking: Mapped[str | None] = mapped_column(String(40))
    previsao_estimada: Mapped[bool] = mapped_column(default=False)

    itens_volume: Mapped[list["VolumeAviso"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                             order_by="VolumeAviso.id")


class VolumeAviso(Base):
    __tablename__ = "ptl_aviso_volumes"

    id: Mapped[int] = mapped_column(primary_key=True)
    aviso_id: Mapped[int] = mapped_column(ForeignKey("ptl_avisos_embarque.id", ondelete="CASCADE"), index=True)
    identificador: Mapped[str] = mapped_column(String(40))
    peso: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    dimensoes: Mapped[str | None] = mapped_column(String(40))  # C x L x A (cm)
    conteudo: Mapped[str | None] = mapped_column(String(200))


class NotaEnviada(Timestamped, Base):
    """NF-e enviada pelo fornecedor (ERP-0060): XML e DANFE guardados; a conferência é a nota do Compras."""
    __tablename__ = "ptl_notas_enviadas"

    conta_id: Mapped[int] = mapped_column(ForeignKey("ptl_contas.id"), index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("ordens_compra.id"), index=True)
    nota_id: Mapped[int] = mapped_column(ForeignKey("cmp_notas.id"), unique=True)
    chave: Mapped[str | None] = mapped_column(String(44))
    xml: Mapped[str | None] = mapped_column(Text)
    danfe_nome: Mapped[str | None] = mapped_column(String(150))
    danfe: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)


class OcorrenciaFornecimento(Timestamped, Base):
    """Ocorrência aberta pelo fornecedor (ERP-0061) sobre um pedido: atraso, falta, avaria, qualidade, documento."""
    __tablename__ = "ptl_ocorrencias"

    conta_id: Mapped[int] = mapped_column(ForeignKey("ptl_contas.id"), index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("ordens_compra.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(12))  # ATRASO | FALTA | AVARIA | QUALIDADE | DOCUMENTO | OUTRO
    descricao: Mapped[str] = mapped_column(String(2000))
    data_ocorrencia: Mapped[date]
    proposta_solucao: Mapped[str | None] = mapped_column(String(1000))
    responsavel_resolucao: Mapped[str | None] = mapped_column(String(120))
    prazo: Mapped[date | None]
    fotos: Mapped[str | None] = mapped_column(Text)  # JSON com URLs
    status: Mapped[str] = mapped_column(String(12), default="ABERTA", index=True)  # ABERTA | EM_ANALISE | RESOLVIDA
    solucao: Mapped[str | None] = mapped_column(String(1000))
    resolvida_em: Mapped[datetime | None] = mapped_column(DateTime)
