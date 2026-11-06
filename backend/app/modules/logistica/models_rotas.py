"""Cadastro logístico das transportadoras e das rotas (caderno de estoque/logística, claude-1 — fechamento).

A transportadora continua sendo o parceiro fornecedor; aqui ficam os dados de transporte (RNTRC, modais,
seguro). A rota liga uma filial de origem a um destino (outra filial ou UF/cidade), com transportadora padrão,
modal e prazo em dias úteis. A expedição do estoque e a transferência entre filiais usam a rota.
"""
from datetime import date
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped

MODAIS = ("RODOVIARIO", "AEREO", "FERROVIARIO", "AQUAVIARIO", "MULTIMODAL")

# claude-2 — o cadastro usa os modais da ANTT; frete, contratação e ordem usam o modal da operação (MARITIMO e
# CABOTAGEM são aquaviários). A transportadora aquaviária atende os dois; a multimodal atende qualquer modal.
MODAL_DO_CADASTRO = {"MARITIMO": "AQUAVIARIO", "CABOTAGEM": "AQUAVIARIO"}


def opera_modal(modais_do_cadastro: str, modal: str) -> bool:
    lista = [m.strip() for m in (modais_do_cadastro or "").split(",")]
    return "MULTIMODAL" in lista or modal in lista or MODAL_DO_CADASTRO.get(modal) in lista


class TransportadoraLogistica(Timestamped, Base):
    __tablename__ = "log_transportadoras"
    __table_args__ = (UniqueConstraint("coligada_id", "parceiro_id"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    rntrc: Mapped[str | None] = mapped_column(String(12))  # registro na ANTT (rodoviário)
    modais: Mapped[str] = mapped_column(String(80), default="RODOVIARIO")  # separados por vírgula
    apolice_seguro: Mapped[str | None] = mapped_column(String(40))
    validade_seguro: Mapped[date | None]
    ativa: Mapped[bool] = mapped_column(default=True)
    observacao: Mapped[str | None] = mapped_column(String(255))


class Rota(Timestamped, Base):
    __tablename__ = "log_rotas"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(120))
    filial_origem_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    filial_destino_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))  # transferência entre filiais
    uf_destino: Mapped[str | None] = mapped_column(String(2))  # entrega a clientes
    cidade_destino: Mapped[str | None] = mapped_column(String(80))
    transportadora_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))  # vazio = frota própria
    modal: Mapped[str] = mapped_column(String(12), default="RODOVIARIO")
    prazo_dias: Mapped[int] = mapped_column(default=1)  # dias úteis
    distancia_km: Mapped[Decimal | None] = mapped_column(Numeric(10, 1))
    ativa: Mapped[bool] = mapped_column(default=True)
