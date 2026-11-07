"""Compras — complementos da v5 domínio 04 (IJPN-04-01 a 04-07) e do portal de fornecedores (05-05/05-06).

- 04-01: consolidação soma demandas só em unidades compatíveis (conversão do cadastro) — ver `sourcing.criar_consolidada`;
- 04-04: **avaliação técnica** de cada proposta do RFQ; proposta não conforme não pontua no mapa e não é adjudicada,
  mesmo sendo a mais barata;
- 04-05: a OC confirmada guarda a **versão** confirmada; revisão posterior só reduz quantidade/preço ou muda data, com
  motivo, e cria nova versão (aumento exige novo pedido ou aditivo); recebimentos seguem ligados ao item;
- 04-07: **não conformidade de fornecimento** (disputa) com decisão sobre a mercadoria e correção do fornecedor; não
  encerra sem as duas; o fornecedor contesta pelo portal (05-06) e a contestação é respondida antes de encerrar.
"""
from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import JSON, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, get_db
from app.modules.core.models import Usuario
from app.modules.seguranca.service import Contexto, perm

DECISOES_MERCADORIA = ("DEVOLVER", "SUBSTITUIR", "ACEITAR_COM_ABATIMENTO", "SUCATEAR", "ACEITAR")


class AvaliacaoTecnicaProposta(Base):
    __tablename__ = "cmp_avaliacoes_tecnicas"
    __table_args__ = (UniqueConstraint("cotacao_id", name="uq_avaliacao_tecnica_cotacao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    rfq_id: Mapped[int] = mapped_column(ForeignKey("cmp_rfqs.id"), index=True)
    cotacao_id: Mapped[int] = mapped_column(ForeignKey("cotacoes.id"))
    resultado: Mapped[str] = mapped_column(String(13))  # CONFORME | NAO_CONFORME
    parecer: Mapped[str] = mapped_column(Text)
    avaliador_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    avaliado_em: Mapped[datetime] = mapped_column(DateTime)


class RevisaoOrdem(Base):
    __tablename__ = "cmp_oc_revisoes"
    __table_args__ = (UniqueConstraint("ordem_id", "numero", name="uq_revisao_oc"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("ordens_compra.id"), index=True)
    numero: Mapped[int] = mapped_column(Integer)
    origem: Mapped[str] = mapped_column(String(12))  # CONFIRMACAO | REVISAO
    itens: Mapped[list] = mapped_column(JSON, default=list)
    data_prometida: Mapped[date | None] = mapped_column(Date)
    motivo: Mapped[str | None] = mapped_column(Text)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criada_em: Mapped[datetime] = mapped_column(DateTime)


class NcFornecimento(Base):
    __tablename__ = "cmp_nc_fornecimento"

    id: Mapped[int] = mapped_column(primary_key=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("ordens_compra.id"), index=True)
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    oc_item_id: Mapped[int | None] = mapped_column(ForeignKey("cmp_oc_itens.id"))
    divergencia_id: Mapped[int | None] = mapped_column(ForeignKey("cmp_divergencias.id"))
    tipo: Mapped[str] = mapped_column(String(14))  # AVARIA | FALTA | QUALIDADE | ESPECIFICACAO | PRAZO | DOCUMENTO
    descricao: Mapped[str] = mapped_column(Text)
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    estado: Mapped[str] = mapped_column(String(20), default="ABERTA")
    # ABERTA | CONTESTADA | AGUARDANDO_CORRECAO | CORRECAO_INFORMADA | ENCERRADA
    decisao_mercadoria: Mapped[str | None] = mapped_column(String(22))
    valor_abatimento: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    correcao_exigida: Mapped[str | None] = mapped_column(Text)
    prazo_correcao: Mapped[date | None] = mapped_column(Date)
    correcao_informada: Mapped[str | None] = mapped_column(Text)
    correcao_verificada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    contestacao: Mapped[str | None] = mapped_column(Text)
    resposta_contestacao: Mapped[str | None] = mapped_column(Text)
    aberta_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    historico: Mapped[list] = mapped_column(JSON, default=list)
    criada_em: Mapped[datetime] = mapped_column(DateTime)
    versao: Mapped[int] = mapped_column(Integer, default=1)

    __mapper_args__ = {"version_id_col": versao}


# ---- avaliação técnica (04-04) ------------------------------------------------------------------------------

def avaliacao_tecnica(db: Session, cotacao_id: int) -> AvaliacaoTecnicaProposta | None:
    return db.scalar(select(AvaliacaoTecnicaProposta).where(AvaliacaoTecnicaProposta.cotacao_id == cotacao_id))


def nao_conformes(db: Session, cotacao_ids) -> list[int]:
    ids = list(cotacao_ids)
    if not ids:
        return []
    return list(db.scalars(select(AvaliacaoTecnicaProposta.cotacao_id).where(AvaliacaoTecnicaProposta.cotacao_id.in_(ids),
                                                                             AvaliacaoTecnicaProposta.resultado == "NAO_CONFORME")))


# ---- versões da OC (04-05) ----------------------------------------------------------------------------------

def _foto_itens(oc) -> list[dict]:
    return [{"oc_item_id": i.id, "item": i.item, "descricao": i.descricao, "unidade": i.unidade, "quantidade": str(i.quantidade),
             "preco_unitario": str(i.preco_unitario), "data_prevista": i.data_prevista.isoformat() if i.data_prevista else None}
            for i in oc.itens]


def registrar_versao(db: Session, oc, origem: str, usuario_id: int | None, motivo: str | None = None) -> RevisaoOrdem:
    numero = (db.scalar(select(RevisaoOrdem.numero).where(RevisaoOrdem.ordem_id == oc.id).order_by(RevisaoOrdem.numero.desc())) or 0) + 1
    r = RevisaoOrdem(ordem_id=oc.id, numero=numero, origem=origem, itens=_foto_itens(oc), data_prometida=oc.data_prometida,
                     motivo=motivo, usuario_id=usuario_id, criada_em=datetime.now())
    db.add(r)
    db.flush()
    return r


def revisar_ordem(db: Session, oc, mudancas: list, motivo: str, usuario_id: int) -> RevisaoOrdem:
    if oc.confirmacao != "CONFIRMADA":
        raise RegraNegocio("Só OC confirmada pelo fornecedor é revisada (antes disso, ajuste a emissão)")
    if oc.status in ("ENCERRADA", "CANCELADA", "RECUSADA"):
        raise RegraNegocio(f"OC {oc.status.lower()}")
    if len((motivo or "").strip()) < 15:
        raise RegraNegocio("Motivo da revisão: 15+ caracteres")
    if not db.scalar(select(RevisaoOrdem.id).where(RevisaoOrdem.ordem_id == oc.id)):
        registrar_versao(db, oc, "CONFIRMACAO", None, "Versão confirmada (registrada antes da primeira revisão)")
    itens = {i.id: i for i in oc.itens}
    for m in mudancas:
        i = itens.get(m.oc_item_id)
        if i is None:
            raise RegraNegocio("Item não pertence à OC")
        if m.quantidade is not None:
            q = Decimal(str(m.quantidade))
            if q > i.quantidade:
                raise RegraNegocio(f"Item {i.item}: aumentar quantidade exige novo pedido ou aditivo")
            if q < i.quantidade_recebida:
                raise RegraNegocio(f"Item {i.item}: quantidade abaixo do já recebido")
            i.quantidade = q
        if m.preco_unitario is not None:
            p = Decimal(str(m.preco_unitario))
            if p > i.preco_unitario:
                raise RegraNegocio(f"Item {i.item}: aumento de preço exige novo pedido ou aditivo, não edição")
            if i.quantidade_faturada > 0:
                raise RegraNegocio(f"Item {i.item}: já faturado — trate a diferença pela nota/abatimento")
            i.preco_unitario = p
        if m.data_prevista is not None:
            i.data_prevista = m.data_prevista
    return registrar_versao(db, oc, "REVISAO", usuario_id, motivo.strip())


# ---- NC de fornecimento (04-07) -----------------------------------------------------------------------------

def _hist(n, usuario, acao, detalhe=""):
    n.historico = [*n.historico, {"acao": acao, "usuario": usuario, "em": datetime.now().isoformat(timespec="seconds"), "detalhe": detalhe}]


def agir_nc(db: Session, n: NcFornecimento, acao: str, d, usuario_id: int, nome: str, pelo_fornecedor: bool = False) -> None:
    def exige(*estados):
        if n.estado not in estados:
            raise RegraNegocio(f"NC {n.estado.lower().replace('_', ' ')}: ação não permitida")

    if pelo_fornecedor and acao not in ("contestar", "informar-correcao"):
        raise HTTPException(403, "Ação não permitida ao fornecedor")
    if acao == "contestar":
        exige("ABERTA", "AGUARDANDO_CORRECAO")
        if len((d.texto or "").strip()) < 15:
            raise RegraNegocio("Contestação: 15+ caracteres")
        n.contestacao, n.estado = d.texto.strip(), "CONTESTADA"
    elif acao == "responder-contestacao":
        exige("CONTESTADA")
        if len((d.texto or "").strip()) < 15:
            raise RegraNegocio("Resposta à contestação: 15+ caracteres")
        n.resposta_contestacao = d.texto.strip()
        n.estado = "AGUARDANDO_CORRECAO" if n.decisao_mercadoria else "ABERTA"
    elif acao == "decidir":
        exige("ABERTA", "AGUARDANDO_CORRECAO")
        if d.decisao_mercadoria not in DECISOES_MERCADORIA:
            raise RegraNegocio("Decida o destino da mercadoria: " + ", ".join(DECISOES_MERCADORIA))
        if d.decisao_mercadoria == "ACEITAR_COM_ABATIMENTO" and not (d.valor_abatimento and d.valor_abatimento > 0):
            raise RegraNegocio("Informe o valor do abatimento")
        if len((d.correcao_exigida or "").strip()) < 15 or d.prazo_correcao is None:
            raise RegraNegocio("Informe a correção exigida do fornecedor (15+ caracteres) e o prazo")
        n.decisao_mercadoria, n.valor_abatimento = d.decisao_mercadoria, d.valor_abatimento
        n.correcao_exigida, n.prazo_correcao, n.estado = d.correcao_exigida.strip(), d.prazo_correcao, "AGUARDANDO_CORRECAO"
    elif acao == "informar-correcao":
        exige("AGUARDANDO_CORRECAO")
        if len((d.texto or "").strip()) < 15:
            raise RegraNegocio("Descreva a correção feita (15+ caracteres)")
        n.correcao_informada, n.estado = d.texto.strip(), "CORRECAO_INFORMADA"
    elif acao == "encerrar":
        exige("CORRECAO_INFORMADA")
        if not n.decisao_mercadoria:
            raise RegraNegocio("Não se encerra sem decisão sobre a mercadoria")
        if n.contestacao and not n.resposta_contestacao:
            raise RegraNegocio("Responda a contestação do fornecedor antes de encerrar")
        if not d.correcao_eficaz:
            n.estado = "AGUARDANDO_CORRECAO"
            n.correcao_informada = None
            _hist(n, nome, "correcao_insuficiente", d.texto or "")
            return
        n.correcao_verificada_por_id, n.estado = usuario_id, "ENCERRADA"
        from app.modules.integracoes.dominio import publicar_evento
        from app.modules.core.models import Filial
        publicar_evento(db, "supply_nonconformity_closed", "supply_nc", n.id, n.versao or 1, filial_id=n.filial_id,
                        coligada_id=db.get(Filial, n.filial_id).coligada_id,
                        ator=f"usuario:{usuario_id}", dados={"fornecedor_id": n.fornecedor_id, "decisao": n.decisao_mercadoria})
    else:
        raise HTTPException(404, "Ação desconhecida")
    _hist(n, nome, acao, d.texto or "")


def nc_saida(db: Session, n: NcFornecimento, para_fornecedor: bool = False) -> dict:
    from app.modules.cadastros.models import Parceiro
    f = db.get(Parceiro, n.fornecedor_id)
    base = {"id": n.id, "ordem_id": n.ordem_id, "oc_item_id": n.oc_item_id, "fornecedor": f.nome if f else None, "tipo": n.tipo,
            "descricao": n.descricao, "quantidade": n.quantidade, "estado": n.estado, "decisao_mercadoria": n.decisao_mercadoria,
            "valor_abatimento": n.valor_abatimento, "correcao_exigida": n.correcao_exigida, "prazo_correcao": n.prazo_correcao,
            "correcao_informada": n.correcao_informada, "contestacao": n.contestacao, "resposta_contestacao": n.resposta_contestacao,
            "criada_em": n.criada_em, "versao": n.versao}
    if not para_fornecedor:
        base.update(divergencia_id=n.divergencia_id, historico=n.historico, fornecedor_id=n.fornecedor_id)
    return base


# ---- API ----------------------------------------------------------------------------------------------------

router = APIRouter(prefix="/compras", tags=["Compras — v5 domínio 04 (técnica, versões da OC, NC de fornecimento)"])


class AvaliacaoTecnicaIn(BaseModel):
    resultado: str
    parecer: str = Field(min_length=15)


class MudancaItemIn(BaseModel):
    oc_item_id: int
    quantidade: Decimal | None = Field(default=None, ge=0)
    preco_unitario: Decimal | None = Field(default=None, ge=0)
    data_prevista: date | None = None


class RevisaoIn(BaseModel):
    motivo: str
    itens: list[MudancaItemIn] = Field(min_length=1)


class NcIn(BaseModel):
    ordem_id: int
    oc_item_id: int | None = None
    divergencia_id: int | None = None
    tipo: str
    descricao: str = Field(min_length=15)
    quantidade: Decimal = Field(default=Decimal(0), ge=0)


class AcaoNcIn(BaseModel):
    versao: int
    texto: str | None = None
    decisao_mercadoria: str | None = None
    valor_abatimento: Decimal | None = None
    correcao_exigida: str | None = None
    prazo_correcao: date | None = None
    correcao_eficaz: bool | None = None


def _filial_ok(ctx, filial_id):
    if filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Registro não encontrado")


@router.post("/rfqs/{rfq_id}/propostas/{cotacao_id}/avaliacao-tecnica")
def avaliar_tecnicamente(rfq_id: int, cotacao_id: int, dados: AvaliacaoTecnicaIn, ctx: Contexto = Depends(perm("CMP_RFQ", "alterar")),
                         db: Session = Depends(get_db)):
    from app.modules.compras.models import Cotacao
    from app.modules.compras.models_p2p import Rfq
    rfq = db.get(Rfq, rfq_id)
    if rfq is None:
        raise HTTPException(404, "RFQ não encontrada")
    _filial_ok(ctx, rfq.filial_id)
    c = db.get(Cotacao, cotacao_id)
    if c is None or getattr(c, "rfq_id", None) != rfq.id:
        raise HTTPException(404, "Proposta não pertence a esta RFQ")
    if rfq.status not in ("ENVIADA", "EM_NEGOCIACAO", "RESPONDIDA", "ABERTA"):
        raise RegraNegocio("Avaliação técnica só enquanto a RFQ não foi adjudicada")
    if dados.resultado not in ("CONFORME", "NAO_CONFORME"):
        raise RegraNegocio("Resultado deve ser CONFORME ou NAO_CONFORME")
    a = avaliacao_tecnica(db, c.id) or AvaliacaoTecnicaProposta(rfq_id=rfq.id, cotacao_id=c.id)
    a.resultado, a.parecer, a.avaliador_id, a.avaliado_em = dados.resultado, dados.parecer.strip(), ctx.usuario.id, datetime.now()
    db.add(a)
    db.commit()
    return {"cotacao_id": c.id, "resultado": a.resultado, "parecer": a.parecer}


@router.get("/ordens/{id}/versoes")
def versoes_ordem(id: int, ctx: Contexto = Depends(perm("CMP_ORDENS", "consultar")), db: Session = Depends(get_db)):
    from app.modules.compras.models import OrdemCompra
    oc = db.get(OrdemCompra, id)
    if oc is None:
        raise HTTPException(404, "OC não encontrada")
    _filial_ok(ctx, oc.filial_id)
    saida = []
    for r in db.scalars(select(RevisaoOrdem).where(RevisaoOrdem.ordem_id == id).order_by(RevisaoOrdem.numero)):
        u = db.get(Usuario, r.usuario_id) if r.usuario_id else None
        saida.append({"numero": r.numero, "origem": r.origem, "itens": r.itens, "data_prometida": r.data_prometida, "motivo": r.motivo,
                      "usuario": u.nome if u else None, "criada_em": r.criada_em})
    return saida


@router.post("/ordens/{id}/revisoes", status_code=201)
def revisar(id: int, dados: RevisaoIn, ctx: Contexto = Depends(perm("CMP_ORDENS", "alterar")), db: Session = Depends(get_db)):
    from app.modules.compras.models import OrdemCompra
    oc = db.get(OrdemCompra, id)
    if oc is None:
        raise HTTPException(404, "OC não encontrada")
    _filial_ok(ctx, oc.filial_id)
    r = revisar_ordem(db, oc, dados.itens, dados.motivo, ctx.usuario.id)
    db.commit()
    return {"numero": r.numero, "itens": r.itens}


@router.get("/nc-fornecimento")
def listar_nc(ctx: Contexto = Depends(perm("CMP_RECEBIMENTOS", "consultar")), db: Session = Depends(get_db)):
    return [nc_saida(db, n) for n in db.scalars(select(NcFornecimento).where(NcFornecimento.filial_id.in_(ctx.filiais_ids))
                                                 .order_by(NcFornecimento.id.desc()).limit(500))]


@router.post("/nc-fornecimento", status_code=201)
def abrir_nc(dados: NcIn, ctx: Contexto = Depends(perm("CMP_RECEBIMENTOS", "incluir")), db: Session = Depends(get_db)):
    from app.modules.compras.models import OrdemCompra
    oc = db.get(OrdemCompra, dados.ordem_id)
    if oc is None:
        raise HTTPException(404, "OC não encontrada")
    _filial_ok(ctx, oc.filial_id)
    if dados.tipo not in ("AVARIA", "FALTA", "QUALIDADE", "ESPECIFICACAO", "PRAZO", "DOCUMENTO"):
        raise RegraNegocio("Tipo inválido")
    if dados.oc_item_id and dados.oc_item_id not in {i.id for i in oc.itens}:
        raise RegraNegocio("Item não pertence à OC")
    n = NcFornecimento(filial_id=oc.filial_id, ordem_id=oc.id, fornecedor_id=oc.fornecedor_id, oc_item_id=dados.oc_item_id,
                       divergencia_id=dados.divergencia_id, tipo=dados.tipo, descricao=dados.descricao.strip(), quantidade=dados.quantidade,
                       estado="ABERTA", aberta_por_id=ctx.usuario.id, historico=[], criada_em=datetime.now())
    _hist(n, ctx.usuario.nome, "abrir")
    db.add(n)
    db.commit()
    return nc_saida(db, n)


@router.post("/nc-fornecimento/{id}/{acao}")
def agir_nc_rota(id: int, acao: str, dados: AcaoNcIn, ctx: Contexto = Depends(perm("CMP_RECEBIMENTOS", "alterar")), db: Session = Depends(get_db)):
    n = db.get(NcFornecimento, id)
    if n is None:
        raise HTTPException(404, "NC não encontrada")
    _filial_ok(ctx, n.filial_id)
    if dados.versao != n.versao:
        raise HTTPException(409, "A NC foi alterada por outra pessoa: recarregue")
    if acao in ("contestar", "informar-correcao"):
        raise HTTPException(403, "Contestação e correção são registradas pelo fornecedor no portal")
    agir_nc(db, n, acao, dados, ctx.usuario.id, ctx.usuario.nome)
    db.commit()
    return nc_saida(db, n)
