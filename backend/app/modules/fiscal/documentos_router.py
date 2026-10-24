import json
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.fiscal import documentos, documentos_pdf
from app.modules.fiscal import documentos_service as servico
from app.modules.fiscal import nfce
from app.modules.fiscal.documentos_models import (
    ConfigNFCe, ConhecimentoTransporte, EventoDocumento, Manifesto, NotaComplementar, NotaServico, PagamentoNFCe,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/fiscal", tags=["Fiscal — documentos"])
NFCE, NFSE, CTE, MDFE, COMP, DEV, REM = ("FIS_NFCE", "FIS_NFSE", "FIS_CTE", "FIS_MDFE", "FIS_COMPLEMENTAR",
                                         "FIS_DEVOLUCOES", "FIS_REMESSAS")


def _linha(obj, *excluir) -> dict:
    return {c.key: getattr(obj, c.key) for c in obj.__mapper__.column_attrs if c.key not in excluir}


def _pdf(conteudo: bytes, nome: str) -> Response:
    return Response(conteudo, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{nome}"'})


def _doc(db: Session, model, id: int, ctx: Contexto):
    d = db.get(model, id)
    if d is None or d.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Documento não encontrado")
    return d


def _filial(db: Session, filial_id: int):
    from app.modules.core.models import Filial
    return db.get(Filial, filial_id)


def _eventos(db: Session, documento: str, id: int) -> list[dict]:
    return [_linha(e, "xml") for e in db.scalars(select(EventoDocumento).where(
        EventoDocumento.documento == documento, EventoDocumento.documento_id == id).order_by(EventoDocumento.id))]


class CancelarIn(BaseModel):
    justificativa: str = Field(min_length=15, max_length=255)


# ---- NFC-e ------------------------------------------------------------------------------------------

class ConfigNFCeIn(BaseModel):
    tipo_movimento_id: int
    condicao_id: int
    conta_caixa_id: int
    parceiro_consumidor_id: int
    csc_id: str = Field(pattern=r"^\d{1,6}$")
    csc: str | None = Field(default=None, min_length=16, max_length=36)  # vazio mantém o guardado
    versao_qrcode: Literal["2", "3"] = "2"
    url_qrcode: str | None = Field(default=None, max_length=200)
    url_consulta: str | None = Field(default=None, max_length=200)


class ItemVendaIn(BaseModel):
    produto_id: int
    quantidade: Decimal = Field(gt=0)
    preco_unitario: Decimal | None = Field(default=None, ge=0)
    desconto_percentual: Decimal = Field(default=Decimal(0), ge=0, lt=100)


class PagamentoIn(BaseModel):
    forma: Literal["01", "02", "03", "04", "05", "10", "11", "15", "16", "17", "18", "99"]
    valor: Decimal = Field(gt=0)
    bandeira: str | None = Field(default=None, pattern=r"^\d{2}$")
    autorizacao: str | None = Field(default=None, max_length=20)


class VendaIn(BaseModel):
    pdv: str = Field(min_length=1, max_length=20)
    cpf_cnpj: str | None = Field(default=None, max_length=18)
    nome: str | None = Field(default=None, max_length=150)
    itens: list[ItemVendaIn] = Field(min_length=1, max_length=990)
    pagamentos: list[PagamentoIn] = Field(min_length=1)
    contingencia: bool = False
    justificativa_contingencia: str | None = Field(default=None, max_length=256)
    transmitir: bool = True


@router.get("/nfce/config")
def ver_config(ctx: Contexto = Depends(perm(NFCE, "consultar")), db: Session = Depends(get_db)):
    cfg = db.scalar(select(ConfigNFCe).where(ConfigNFCe.filial_id == ctx.exigir_filial().id))
    return {**_linha(cfg, "csc"), "csc_cadastrado": True} if cfg else None


@router.put("/nfce/config")
def salvar_config(dados: ConfigNFCeIn, ctx: Contexto = Depends(perm(NFCE, "alterar")), db: Session = Depends(get_db)):
    from app.config import settings
    from app.modules.fiscal.certificados import cifrar
    from app.modules.movimentos.models import TipoMovimento
    filial = ctx.exigir_filial()
    tipo = db.get(TipoMovimento, dados.tipo_movimento_id)
    if tipo is None or tipo.modelo != "65" or not tipo.emite_nfe:
        raise RegraNegocio("O tipo de movimento da NFC-e deve ter modelo 65 e emitir NF-e")
    from app.modules.cadastros.models import Parceiro
    consumidor = db.get(Parceiro, dados.parceiro_consumidor_id)
    if consumidor is None or not (consumidor.logradouro and consumidor.cep and consumidor.codigo_ibge):
        raise RegraNegocio("Cadastre o consumidor genérico com o endereço da loja (logradouro, CEP e município): "
                           "o movimento exige, mas a NFC-e não o imprime")
    cfg = db.scalar(select(ConfigNFCe).where(ConfigNFCe.filial_id == filial.id))
    if cfg is None:
        if not dados.csc:
            raise RegraNegocio("Informe o CSC fornecido pela SEFAZ")
        cfg = ConfigNFCe(filial_id=filial.id)
        db.add(cfg)
    for campo in ("tipo_movimento_id", "condicao_id", "conta_caixa_id", "parceiro_consumidor_id", "csc_id", "versao_qrcode"):
        setattr(cfg, campo, getattr(dados, campo))
    if dados.csc:
        cfg.csc = cifrar(dados.csc.encode())
    amb = settings.fiscal_ambiente
    cfg.url_qrcode = dados.url_qrcode or (nfce.URL_QR_AM[amb] if filial.uf == "AM" else cfg.url_qrcode or "")
    cfg.url_consulta = dados.url_consulta or (nfce.URL_CONSULTA_AM if filial.uf == "AM" else cfg.url_consulta or "")
    if not cfg.url_qrcode or not cfg.url_consulta:
        raise RegraNegocio("Informe as URLs de QR Code e de consulta da NFC-e da sua UF")
    db.commit()
    return {**_linha(cfg, "csc"), "csc_cadastrado": True}


def _nfce_out(db: Session, mov) -> dict:
    from app.modules.fiscal.documentos_models import VendaNFCe
    pags = db.scalars(select(PagamentoNFCe).where(PagamentoNFCe.movimento_id == mov.id)).all()
    venda = db.scalar(select(VendaNFCe).where(VendaNFCe.movimento_id == mov.id))
    return {"id": mov.id, "pdv": venda.pdv if venda else None, "consumidor": venda.cpf_cnpj if venda else None, "numero": mov.numero, "serie": mov.serie, "chave": mov.chave_acesso, "status_nfe": mov.status_nfe,
            "protocolo": mov.protocolo_nfe, "motivo": mov.motivo_nfe, "valor_total": mov.valor_total,
            "data": mov.data_emissao, "contingencia": bool(mov.chave_acesso and mov.chave_acesso[34] == "9"),
            "qrcode": nfce.qr_do_xml(mov.xml_autorizado),
            "pagamentos": [{"forma": p.forma, "descricao": nfce.FORMAS.get(p.forma), "valor": p.valor, "troco": p.troco,
                            } for p in pags]}


@router.post("/nfce/vendas", status_code=201)
def vender(dados: VendaIn, ctx: Contexto = Depends(perm(NFCE, "incluir")), db: Session = Depends(get_db)):
    from app.modules.fiscal import transmissao
    filial = ctx.exigir_filial()
    mov = nfce.vender(db, filial, pdv=dados.pdv, cpf=dados.cpf_cnpj, nome=dados.nome,
                      itens=[i.model_dump() for i in dados.itens], pagamentos=[p.model_dump() for p in dados.pagamentos],
                      contingencia=dados.contingencia, justificativa=dados.justificativa_contingencia, usuario_id=ctx.usuario.id)
    db.commit()
    if dados.transmitir and not dados.contingencia:
        transmissao.transmitir(db, filial, mov)
        db.commit()
    return _nfce_out(db, mov)


@router.get("/nfce")
def listar_nfce(de: date | None = None, ate: date | None = None, ctx: Contexto = Depends(perm(NFCE, "consultar")),
                db: Session = Depends(get_db)):
    from app.modules.movimentos.models import Movimento, TipoMovimento
    st = select(Movimento).join(TipoMovimento, TipoMovimento.id == Movimento.tipo_id).where(
        TipoMovimento.modelo == "65", Movimento.filial_id.in_(ctx.filiais_ids or [0]))
    if de:
        st = st.where(Movimento.data_emissao >= de)
    if ate:
        st = st.where(Movimento.data_emissao <= ate)
    return [_nfce_out(db, m) for m in db.scalars(st.order_by(Movimento.id.desc()).limit(500)).unique()]


@router.post("/nfce/contingencia/transmitir")
def transmitir_contingencia(ctx: Contexto = Depends(perm(NFCE, "incluir")), db: Session = Depends(get_db)):
    """Envia à SEFAZ as NFC-e emitidas em contingência (prazo legal: até 24 horas)."""
    from app.modules.fiscal import transmissao
    from app.modules.movimentos.models import Movimento, TipoMovimento
    resultado = []
    for m in db.scalars(select(Movimento).join(TipoMovimento, TipoMovimento.id == Movimento.tipo_id).where(
            TipoMovimento.modelo == "65", Movimento.status_nfe == "CONTINGENCIA",
            Movimento.filial_id.in_(ctx.filiais_ids or [0]))).unique():
        try:
            ret = transmissao.transmitir(db, _filial(db, m.filial_id), m)
            resultado.append({"id": m.id, "numero": m.numero, "cstat": ret.cstat, "status": m.status_nfe})
            db.commit()
        except RegraNegocio as e:
            db.rollback()
            resultado.append({"id": m.id, "numero": m.numero, "erro": str(e)})
    return resultado


@router.get("/nfce/{id}/danfe")
def danfe_nfce(id: int, ctx: Contexto = Depends(perm(NFCE, "consultar")), db: Session = Depends(get_db)):
    from app.modules.movimentos.models import Movimento
    m = db.get(Movimento, id)
    if m is None or m.filial_id not in ctx.filiais_ids or m.tipo.modelo != "65":
        raise HTTPException(404, "NFC-e não encontrada")
    return _pdf(nfce.danfe(m, _filial(db, m.filial_id), m.xml_autorizado), f"nfce-{m.numero}.pdf")


# ---- NFS-e ------------------------------------------------------------------------------------------

class NfseIn(BaseModel):
    serie: str = Field(default="1", pattern=r"^\d{1,5}$")
    competencia: date
    tomador_id: int
    municipio_prestacao: str = Field(pattern=r"^\d{7}$")
    codigo_tributacao_nacional: str = Field(pattern=r"^\d{6}$")
    codigo_tributacao_municipal: str | None = Field(default=None, pattern=r"^\d{3}$")
    codigo_nbs: str | None = Field(default=None, pattern=r"^\d{9}$")
    discriminacao: str = Field(min_length=5, max_length=2000)
    regime_especial: int = Field(default=0, ge=0, le=6)
    valor_servico: Decimal = Field(gt=0)
    deducoes: Decimal = Field(default=Decimal(0), ge=0)
    desconto_incondicionado: Decimal = Field(default=Decimal(0), ge=0)
    desconto_condicionado: Decimal = Field(default=Decimal(0), ge=0)
    aliquota_iss: Decimal = Field(ge=0, le=5)
    iss_retido: bool = False
    retencao_pis: Decimal = Field(default=Decimal(0), ge=0)
    retencao_cofins: Decimal = Field(default=Decimal(0), ge=0)
    retencao_csll: Decimal = Field(default=Decimal(0), ge=0)
    retencao_irrf: Decimal = Field(default=Decimal(0), ge=0)
    retencao_inss: Decimal = Field(default=Decimal(0), ge=0)
    natureza_id: int | None = None
    vencimento: date | None = None


class CancelarNfseIn(CancelarIn):
    codigo_motivo: Literal[1, 2, 9] = 1


@router.get("/nfse")
def listar_nfse(ctx: Contexto = Depends(perm(NFSE, "consultar")), db: Session = Depends(get_db)):
    return [_linha(n, "xml", "xml_autorizado") for n in db.scalars(select(NotaServico).where(
        NotaServico.filial_id.in_(ctx.filiais_ids or [0])).order_by(NotaServico.id.desc()).limit(500))]


@router.post("/nfse/calcular")
def calcular_nfse(dados: NfseIn, ctx: Contexto = Depends(perm(NFSE, "consultar"))):
    n = NotaServico(**dados.model_dump())
    for c in ("deducoes", "desconto_incondicionado", "desconto_condicionado", "retencao_pis", "retencao_cofins",
              "retencao_csll", "retencao_irrf", "retencao_inss"):
        setattr(n, c, getattr(n, c) or Decimal(0))
    documentos.calcular_nfse(n)
    return {"base_iss": n.base_iss, "valor_iss": n.valor_iss, "valor_liquido": n.valor_liquido}


@router.post("/nfse", status_code=201)
def criar_nfse(dados: NfseIn, emitir: bool = True, ctx: Contexto = Depends(perm(NFSE, "incluir")), db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    n = servico.criar_nfse(db, filial, dados.model_dump())
    if emitir:
        servico.emitir_nfse(db, n, filial)
    db.commit()
    return _linha(n, "xml", "xml_autorizado")


@router.post("/nfse/{id}/emitir")
def emitir_nfse(id: int, ctx: Contexto = Depends(perm(NFSE, "incluir")), db: Session = Depends(get_db)):
    n = _doc(db, NotaServico, id, ctx)
    servico.emitir_nfse(db, n, _filial(db, n.filial_id))
    db.commit()
    return _linha(n, "xml", "xml_autorizado")


@router.post("/nfse/{id}/cancelar")
def cancelar_nfse(id: int, dados: CancelarNfseIn, ctx: Contexto = Depends(perm(NFSE, "excluir")), db: Session = Depends(get_db)):
    n = _doc(db, NotaServico, id, ctx)
    servico.cancelar_nfse(db, n, _filial(db, n.filial_id), dados.justificativa, dados.codigo_motivo)
    db.commit()
    return {**_linha(n, "xml", "xml_autorizado"), "eventos": _eventos(db, "NFSE", n.id)}


@router.get("/nfse/{id}/xml")
def xml_nfse(id: int, ctx: Contexto = Depends(perm(NFSE, "consultar")), db: Session = Depends(get_db)):
    n = _doc(db, NotaServico, id, ctx)
    return Response(n.xml_autorizado or n.xml or "", media_type="application/xml")


@router.get("/nfse/{id}/pdf")
def pdf_nfse(id: int, ctx: Contexto = Depends(perm(NFSE, "consultar")), db: Session = Depends(get_db)):
    from app.modules.cadastros.models import Parceiro
    n = _doc(db, NotaServico, id, ctx)
    return _pdf(documentos_pdf.danfse(n, _filial(db, n.filial_id), db.get(Parceiro, n.tomador_id)), f"nfse-{n.numero_dps}.pdf")


# ---- CT-e -------------------------------------------------------------------------------------------

class DocCteIn(BaseModel):
    chave: str = Field(pattern=r"^\d{44}$")
    valor: Decimal | None = None
    peso: Decimal | None = None


class ComponenteIn(BaseModel):
    nome: str = Field(min_length=1, max_length=15)
    valor: Decimal = Field(gt=0)


class CteIn(BaseModel):
    serie: str = Field(default="1", pattern=r"^\d{1,3}$")
    cfop: str = Field(pattern=r"^[56]35\d$")
    natureza_operacao: str = Field(default="PRESTACAO DE SERVICO DE TRANSPORTE", max_length=60)
    tipo_servico: Literal[0, 1, 2] = 0
    remetente_id: int
    destinatario_id: int
    tomador: Literal[0, 3] = 0
    municipio_inicio: str = Field(pattern=r"^\d{7}$")
    uf_inicio: str = Field(pattern=r"^[A-Z]{2}$")
    municipio_fim: str = Field(pattern=r"^\d{7}$")
    uf_fim: str = Field(pattern=r"^[A-Z]{2}$")
    valor_prestacao: Decimal = Field(gt=0)
    valor_receber: Decimal = Field(ge=0)
    componentes: list[ComponenteIn] = []
    cst_icms: Literal["00", "40", "41", "51"] = "00"
    aliquota_icms: Decimal = Field(default=Decimal(0), ge=0, le=25)
    valor_carga: Decimal = Field(gt=0)
    produto_predominante: str = Field(min_length=2, max_length=60)
    peso_kg: Decimal = Field(default=Decimal(0), ge=0)
    documentos: list[DocCteIn] = Field(min_length=1)
    rntrc: str = Field(pattern=r"^\d{8}$")
    placa: str | None = Field(default=None, pattern=r"^[A-Z]{3}\d[A-Z0-9]\d{2}$")


@router.get("/cte")
def listar_cte(ctx: Contexto = Depends(perm(CTE, "consultar")), db: Session = Depends(get_db)):
    return [{**_linha(c, "xml", "xml_autorizado"), "documentos": json.loads(c.documentos), "componentes": json.loads(c.componentes)}
            for c in db.scalars(select(ConhecimentoTransporte).where(ConhecimentoTransporte.filial_id.in_(ctx.filiais_ids or [0]))
                                .order_by(ConhecimentoTransporte.id.desc()).limit(500))]


@router.post("/cte", status_code=201)
def criar_cte(dados: CteIn, emitir: bool = True, ctx: Contexto = Depends(perm(CTE, "incluir")), db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    corpo = dados.model_dump(mode="json", exclude={"componentes", "documentos"})
    for k in ("valor_prestacao", "valor_receber", "aliquota_icms", "valor_carga", "peso_kg"):
        corpo[k] = getattr(dados, k)
    c = servico.criar_cte(db, filial, {**corpo, "componentes": json.dumps([x.model_dump(mode="json") for x in dados.componentes]),
                                       "documentos": json.dumps([x.model_dump(mode="json") for x in dados.documentos])})
    if emitir:
        servico.emitir_cte(db, c, filial)
    db.commit()
    return _linha(c, "xml", "xml_autorizado")


@router.post("/cte/{id}/emitir")
def emitir_cte(id: int, ctx: Contexto = Depends(perm(CTE, "incluir")), db: Session = Depends(get_db)):
    c = _doc(db, ConhecimentoTransporte, id, ctx)
    servico.emitir_cte(db, c, _filial(db, c.filial_id))
    db.commit()
    return _linha(c, "xml", "xml_autorizado")


@router.post("/cte/{id}/cancelar")
def cancelar_cte(id: int, dados: CancelarIn, ctx: Contexto = Depends(perm(CTE, "excluir")), db: Session = Depends(get_db)):
    c = _doc(db, ConhecimentoTransporte, id, ctx)
    servico._titulo_cancelavel(db, c.titulo_id)
    r = documentos.cancelar_cte(db, c, _filial(db, c.filial_id), dados.justificativa)
    servico._evento(db, "CTE", c.id, "110111", "Cancelamento", dados.justificativa, r)
    servico._cancelar_titulo(db, c.titulo_id, f"CT-e {c.numero} cancelado")
    db.commit()
    return {**_linha(c, "xml", "xml_autorizado"), "eventos": _eventos(db, "CTE", c.id)}


@router.get("/cte/{id}/xml")
def xml_cte(id: int, ctx: Contexto = Depends(perm(CTE, "consultar")), db: Session = Depends(get_db)):
    c = _doc(db, ConhecimentoTransporte, id, ctx)
    return Response(c.xml_autorizado or c.xml or "", media_type="application/xml")


@router.get("/cte/{id}/pdf")
def pdf_cte(id: int, ctx: Contexto = Depends(perm(CTE, "consultar")), db: Session = Depends(get_db)):
    from app.modules.cadastros.models import Parceiro
    c = _doc(db, ConhecimentoTransporte, id, ctx)
    return _pdf(documentos_pdf.dacte(c, _filial(db, c.filial_id), db.get(Parceiro, c.remetente_id),
                                     db.get(Parceiro, c.destinatario_id)), f"cte-{c.numero}.pdf")


# ---- MDF-e ------------------------------------------------------------------------------------------

class MunicipioIn(BaseModel):
    codigo_ibge: str = Field(pattern=r"^\d{7}$")
    nome: str = Field(min_length=2, max_length=60)


class DescargaIn(MunicipioIn):
    nfe: list[str] = []
    cte: list[str] = []


class CondutorIn(BaseModel):
    nome: str = Field(min_length=3, max_length=60)
    cpf: str = Field(pattern=r"^\d{11}$")


class MdfeIn(BaseModel):
    serie: str = Field(default="1", pattern=r"^\d{1,3}$")
    tipo_emitente: Literal[1, 2] = 2
    uf_inicio: str = Field(pattern=r"^[A-Z]{2}$")
    uf_fim: str = Field(pattern=r"^[A-Z]{2}$")
    percurso: list[str] = []
    carregamento: list[MunicipioIn] = Field(min_length=1)
    descarregamento: list[DescargaIn] = Field(min_length=1)
    placa: str = Field(pattern=r"^[A-Z]{3}\d[A-Z0-9]\d{2}$")
    renavam: str | None = Field(default=None, pattern=r"^\d{9,11}$")
    tara_kg: int = Field(gt=0)
    uf_veiculo: str = Field(pattern=r"^[A-Z]{2}$")
    tipo_rodado: Literal["01", "02", "03", "04", "05", "06"] = "03"
    tipo_carroceria: Literal["00", "01", "02", "03", "04", "05"] = "02"
    condutores: list[CondutorIn] = Field(min_length=1)
    rntrc: str | None = Field(default=None, pattern=r"^\d{8}$")
    valor_carga: Decimal = Field(gt=0)
    peso_kg: Decimal = Field(gt=0)


class EncerrarIn(BaseModel):
    data: date
    municipio: str = Field(pattern=r"^\d{7}$")


@router.get("/mdfe")
def listar_mdfe(ctx: Contexto = Depends(perm(MDFE, "consultar")), db: Session = Depends(get_db)):
    return [{**_linha(m, "xml", "xml_autorizado"), **{k: json.loads(getattr(m, k)) for k in ("percurso", "carregamento",
                                                                                        "descarregamento", "condutores")}}
            for m in db.scalars(select(Manifesto).where(Manifesto.filial_id.in_(ctx.filiais_ids or [0]))
                                .order_by(Manifesto.id.desc()).limit(500))]


@router.post("/mdfe", status_code=201)
def criar_mdfe(dados: MdfeIn, emitir: bool = True, ctx: Contexto = Depends(perm(MDFE, "incluir")), db: Session = Depends(get_db)):
    if dados.tipo_emitente == 1 and not dados.rntrc:
        raise RegraNegocio("Prestador de serviço de transporte informa o RNTRC")
    filial = ctx.exigir_filial()
    corpo = dados.model_dump(exclude={"percurso", "carregamento", "descarregamento", "condutores"})
    for k in ("percurso", "carregamento", "descarregamento", "condutores"):
        corpo[k] = json.dumps(dados.model_dump(mode="json")[k])
    m = servico.criar_mdfe(db, filial, corpo)
    if emitir:
        documentos.transmitir_mdfe(db, m, filial)
    db.commit()
    return _linha(m, "xml", "xml_autorizado")


@router.post("/mdfe/{id}/emitir")
def emitir_mdfe(id: int, ctx: Contexto = Depends(perm(MDFE, "incluir")), db: Session = Depends(get_db)):
    m = _doc(db, Manifesto, id, ctx)
    documentos.transmitir_mdfe(db, m, _filial(db, m.filial_id))
    db.commit()
    return _linha(m, "xml", "xml_autorizado")


@router.post("/mdfe/{id}/encerrar")
def encerrar_mdfe(id: int, dados: EncerrarIn, ctx: Contexto = Depends(perm(MDFE, "alterar")), db: Session = Depends(get_db)):
    m = _doc(db, Manifesto, id, ctx)
    r = documentos.encerrar_mdfe(db, m, _filial(db, m.filial_id), dados.data, dados.municipio)
    servico._evento(db, "MDFE", m.id, "110112", "Encerramento", None, r)
    db.commit()
    return {**_linha(m, "xml", "xml_autorizado"), "eventos": _eventos(db, "MDFE", m.id)}


@router.post("/mdfe/{id}/cancelar")
def cancelar_mdfe(id: int, dados: CancelarIn, ctx: Contexto = Depends(perm(MDFE, "excluir")), db: Session = Depends(get_db)):
    m = _doc(db, Manifesto, id, ctx)
    r = documentos.cancelar_mdfe(db, m, _filial(db, m.filial_id), dados.justificativa)
    servico._evento(db, "MDFE", m.id, "110111", "Cancelamento", dados.justificativa, r)
    db.commit()
    return {**_linha(m, "xml", "xml_autorizado"), "eventos": _eventos(db, "MDFE", m.id)}


@router.get("/mdfe/{id}/xml")
def xml_mdfe(id: int, ctx: Contexto = Depends(perm(MDFE, "consultar")), db: Session = Depends(get_db)):
    m = _doc(db, Manifesto, id, ctx)
    return Response(m.xml_autorizado or m.xml or "", media_type="application/xml")


@router.get("/mdfe/{id}/pdf")
def pdf_mdfe(id: int, ctx: Contexto = Depends(perm(MDFE, "consultar")), db: Session = Depends(get_db)):
    m = _doc(db, Manifesto, id, ctx)
    return _pdf(documentos_pdf.damdfe(m, _filial(db, m.filial_id)), f"mdfe-{m.numero}.pdf")


# ---- NF-e complementar ---------------------------------------------------------------------------------

class ComplementarIn(BaseModel):
    movimento_origem_id: int
    tipo: Literal["PRECO", "ICMS", "IPI", "ICMS_ST"]
    descricao: str = Field(min_length=3, max_length=120)
    valor_produtos: Decimal = Field(default=Decimal(0), ge=0)
    bc_icms: Decimal = Field(default=Decimal(0), ge=0)
    valor_icms: Decimal = Field(default=Decimal(0), ge=0)
    valor_ipi: Decimal = Field(default=Decimal(0), ge=0)
    valor_icms_st: Decimal = Field(default=Decimal(0), ge=0)
    justificativa: str = Field(min_length=15, max_length=500)


@router.get("/complementares")
def listar_complementares(ctx: Contexto = Depends(perm(COMP, "consultar")), db: Session = Depends(get_db)):
    return [_linha(c, "xml", "xml_autorizado") for c in db.scalars(select(NotaComplementar).where(
        NotaComplementar.filial_id.in_(ctx.filiais_ids or [0])).order_by(NotaComplementar.id.desc()).limit(500))]


@router.post("/complementares", status_code=201)
def criar_complementar(dados: ComplementarIn, emitir: bool = True, ctx: Contexto = Depends(perm(COMP, "incluir")),
                       db: Session = Depends(get_db)):
    from app.modules.movimentos.models import Movimento
    filial = ctx.exigir_filial()
    origem = db.get(Movimento, dados.movimento_origem_id)
    if origem is None or origem.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "NF-e original não encontrada")
    c = servico.criar_complementar(db, filial, origem, dados.model_dump(exclude={"movimento_origem_id"}))
    if emitir:
        servico.emitir_complementar(db, c, filial)
    db.commit()
    return _linha(c, "xml", "xml_autorizado")


@router.get("/complementares/{id}/xml")
def xml_complementar(id: int, ctx: Contexto = Depends(perm(COMP, "consultar")), db: Session = Depends(get_db)):
    c = _doc(db, NotaComplementar, id, ctx)
    return Response(c.xml_autorizado or c.xml or "", media_type="application/xml")


@router.get("/complementares/{id}/pdf")
def pdf_complementar(id: int, ctx: Contexto = Depends(perm(COMP, "consultar")), db: Session = Depends(get_db)):
    from app.modules.movimentos.models import Movimento
    c = _doc(db, NotaComplementar, id, ctx)
    return _pdf(documentos_pdf.danfe_complementar(c, _filial(db, c.filial_id), db.get(Movimento, c.movimento_origem_id)),
                f"nfe-complementar-{c.numero}.pdf")


# ---- devoluções fiscais ---------------------------------------------------------------------------------

class ItemDevolucaoIn(BaseModel):
    item_id: int
    quantidade: Decimal = Field(gt=0)


class DevolucaoIn(BaseModel):
    movimento_origem_id: int
    itens: list[ItemDevolucaoIn] = []
    motivo: str = Field(min_length=10, max_length=300)
    data: date = Field(default_factory=date.today)


def _origem(db: Session, id: int, ctx: Contexto):
    from app.modules.movimentos.models import Movimento
    m = db.get(Movimento, id)
    if m is None or m.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Documento não encontrado")
    return m


@router.get("/devolucoes/documento")
def documento_para_devolver(chave: str | None = None, movimento_id: int | None = None,
                            ctx: Contexto = Depends(perm(DEV, "consultar")), db: Session = Depends(get_db)):
    from app.modules.movimentos.models import Movimento
    if chave:
        m = db.scalar(select(Movimento).where(Movimento.chave_acesso == chave, Movimento.filial_id.in_(ctx.filiais_ids or [0])))
        if m is None:
            raise HTTPException(404, "Nenhum documento com esta chave")
    elif movimento_id:
        m = _origem(db, movimento_id, ctx)
    else:
        raise RegraNegocio("Informe a chave ou o documento")
    return servico.previa_devolucao(db, m, [])


@router.post("/devolucoes/previa")
def previa(dados: DevolucaoIn, ctx: Contexto = Depends(perm(DEV, "consultar")), db: Session = Depends(get_db)):
    return servico.previa_devolucao(db, _origem(db, dados.movimento_origem_id, ctx), [i.model_dump() for i in dados.itens])


@router.post("/devolucoes", status_code=201)
def devolver(dados: DevolucaoIn, ctx: Contexto = Depends(perm(DEV, "incluir")), db: Session = Depends(get_db)):
    origem = _origem(db, dados.movimento_origem_id, ctx)
    mov = servico.devolver(db, _filial(db, origem.filial_id), origem, [i.model_dump() for i in dados.itens], dados.motivo,
                           dados.data)
    db.commit()
    return {"id": mov.id, "numero": mov.numero, "chave": mov.chave_acesso, "status_nfe": mov.status_nfe,
            "valor_total": mov.valor_total, "observacao": mov.observacao}


# ---- remessas e retornos --------------------------------------------------------------------------------

@router.post("/remessas/sincronizar")
def sincronizar_remessas(ctx: Contexto = Depends(perm(REM, "alterar")), db: Session = Depends(get_db)):
    r = servico.sincronizar_remessas(db, ctx.filiais_ids)
    db.commit()
    return r


@router.get("/remessas")
def remessas(sincronizar: bool = Query(True), ctx: Contexto = Depends(perm(REM, "consultar")), db: Session = Depends(get_db)):
    if sincronizar:
        servico.sincronizar_remessas(db, ctx.filiais_ids)
        db.commit()
    return servico.painel_remessas(db, ctx.filiais_ids)
