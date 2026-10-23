from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import Money, OrmModel, RegraNegocio
from app.database import get_db
from app.modules.cobranca import cnab400, service
from app.modules.cobranca.models import (
    Adquirente, Boleto, CobrancaPix, ConvenioCobranca, RemessaCobranca, RetornoCobranca, VendaCartao,
)
from app.modules.financeiro.models import Titulo
from app.modules.integracoes import service as integracoes
from app.modules.integracoes.models import CONCLUIDA, REJEITADA
from app.modules.integracoes.router import Credencial, credencial
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/cobranca", tags=["Cobrança bancária e recebíveis"])
publica = APIRouter(prefix="/v1/cobranca", tags=["API pública (sistemas externos)"])
CONV, BOL, PIX, CRT = "COB_CONVENIOS", "COB_BOLETOS", "COB_PIX", "COB_CARTOES"


# ---- schemas ------------------------------------------------------------------------

class ConvenioIn(BaseModel):
    filial_id: int
    conta_bancaria_id: int
    codigo: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=2, max_length=80)
    codigo_banco: Literal["001", "237"] = Field(description="Bancos com campo livre homologado")
    nome_banco: str = Field(default="", max_length=30)
    agencia: str = Field(pattern=r"^\d{1,5}$")
    conta: str = Field(pattern=r"^\d{1,12}$")
    conta_dv: str = Field(default="", max_length=1)
    carteira: str = Field(pattern=r"^\d{2,3}$")
    convenio_banco: str = Field(default="", max_length=20)
    layout: Literal["CNAB400"] = "CNAB400"
    ambiente: Literal["HOMOLOGACAO", "PRODUCAO"] = "HOMOLOGACAO"
    juros_mes: Decimal = Field(default=Decimal(0), ge=0, le=20)
    multa_percentual: Decimal = Field(default=Decimal(0), ge=0, le=20)
    dias_protesto: int = Field(default=0, ge=0, le=99)
    chave_pix: str | None = Field(default=None, max_length=77)
    nome_recebedor: str | None = Field(default=None, max_length=25)
    cidade_recebedor: str | None = Field(default=None, max_length=15)
    instrucoes: str | None = Field(default=None, max_length=255)
    ativo: bool = True


class ConvenioOut(ConvenioIn, OrmModel):
    id: int
    nosso_numero_atual: int
    sequencial_remessa: int


class BoletoIn(BaseModel):
    convenio_id: int
    titulo_id: int
    com_pix: bool = Field(default=False, description="Boleto híbrido: inclui o Pix copia e cola")


class BoletoOut(OrmModel):
    id: int
    convenio_id: int
    titulo_id: int
    nosso_numero: str
    codigo_barras: str
    linha_digitavel: str
    pix_copia_cola: str | None
    valor: Money
    vencimento: date
    estado: str
    remessa_id: int | None
    data_registro: date | None
    data_liquidacao: date | None
    valor_pago: Money | None
    tarifa: Money | None
    baixa_id: int | None
    ocorrencia: str | None
    documento: str = ""
    pagador: str = ""


class RemessaOut(OrmModel):
    id: int
    convenio_id: int
    sequencial: int
    nome_arquivo: str
    quantidade: int
    valor_total: Money
    estado: str
    criado_em: datetime


class RetornoOut(OrmModel):
    id: int
    convenio_id: int
    nome_arquivo: str
    registros: int
    liquidados: int
    valor_liquidado: Money
    rejeitados: int
    nao_localizados: int
    detalhes: str
    criado_em: datetime


class RetornoSimuladoItem(BaseModel):
    boleto_id: int
    ocorrencia: Literal["02", "03", "06", "09", "10", "17", "28"]
    valor_pago: Money | None = None
    juros: Money = Decimal(0)
    tarifa: Money = Decimal(0)
    data_credito: date | None = None
    motivos: str = ""


class LinhaIn(BaseModel):
    linha: str = Field(min_length=44, max_length=60)


class PixIn(BaseModel):
    convenio_id: int
    titulo_id: int
    valor: Money | None = Field(default=None, gt=0)
    validade_horas: int = Field(default=24, ge=1, le=24 * 30)


class PixOut(OrmModel):
    id: int
    convenio_id: int
    titulo_id: int
    txid: str
    valor: Money
    copia_cola: str
    expira_em: datetime
    estado: str
    e2e_id: str | None
    valor_recebido: Money | None
    pago_em: datetime | None
    baixa_id: int | None
    observacao: str | None


class ConfirmacaoPixIn(BaseModel):
    e2e_id: str = Field(min_length=10, max_length=40, description="endToEndId do comprovante")
    valor: Money = Field(gt=0)
    pago_em: datetime = Field(default_factory=datetime.now)


class AdquirenteIn(BaseModel):
    parceiro_id: int
    conta_bancaria_id: int
    nome: str = Field(min_length=2, max_length=60)
    taxa_debito: Decimal = Field(default=Decimal(0), ge=0, le=20)
    taxa_credito: Decimal = Field(default=Decimal(0), ge=0, le=20)
    taxa_parcelado: Decimal = Field(default=Decimal(0), ge=0, le=20)
    prazo_debito: int = Field(default=1, ge=0, le=60)
    prazo_credito: int = Field(default=30, ge=0, le=60)
    ativo: bool = True


class AdquirenteOut(AdquirenteIn, OrmModel):
    id: int


class VendaCartaoIn(BaseModel):
    adquirente_id: int
    titulo_id: int
    modalidade: Literal["DEBITO", "CREDITO"]
    bandeira: str = Field(min_length=2, max_length=20)
    parcelas: int = Field(default=1, ge=1, le=24)
    nsu: str = Field(min_length=1, max_length=20)
    autorizacao: str = Field(min_length=1, max_length=20)
    data_venda: date = Field(default_factory=date.today)
    valor: Money | None = Field(default=None, gt=0, description="Vazio = saldo do título")


class VendaCartaoOut(OrmModel):
    id: int
    adquirente_id: int
    titulo_id: int
    data_venda: date
    bandeira: str
    modalidade: str
    parcelas: int
    nsu: str
    autorizacao: str
    valor_bruto: Money
    taxa_percentual: Decimal
    valor_taxa: Money
    valor_liquido: Money
    estado: str
    motivo_cancelamento: str | None


class LiquidacaoIn(BaseModel):
    adquirente_id: int
    data_vencimento: date
    data_credito: date = Field(default_factory=date.today)
    valor_creditado: Money = Field(gt=0)


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=255)


# ---- helpers ------------------------------------------------------------------------

def _filial_ok(filial_id: int, ctx: Contexto) -> None:
    if filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(403, "Sem acesso à filial informada")


def _titulo(db: Session, id: int, ctx: Contexto) -> Titulo:
    t = db.get(Titulo, id)
    if t is None or t.filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(404, "Título não encontrado nas filiais permitidas")
    return t


def _convenio(db: Session, id: int, ctx: Contexto) -> ConvenioCobranca:
    c = db.get(ConvenioCobranca, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Convênio de cobrança não encontrado")
    return c


def _boleto_out(db: Session, b: Boleto) -> BoletoOut:
    t = db.get(Titulo, b.titulo_id)
    return BoletoOut.model_validate(b).model_copy(update={
        "documento": f"{t.prefixo}{t.numero}/{t.parcela}", "pagador": t.parceiro.nome})


# ---- convênios ----------------------------------------------------------------------

@router.get("/convenios", response_model=list[ConvenioOut])
def listar_convenios(ctx: Contexto = Depends(perm(CONV)), db: Session = Depends(get_db)):
    return db.scalars(select(ConvenioCobranca).where(ConvenioCobranca.coligada_id == ctx.coligada.id)
                      .order_by(ConvenioCobranca.codigo)).all()


@router.post("/convenios", response_model=ConvenioOut, status_code=201)
def criar_convenio(dados: ConvenioIn, ctx: Contexto = Depends(perm(CONV)), db: Session = Depends(get_db)):
    _filial_ok(dados.filial_id, ctx)
    if dados.codigo_banco == "001" and not (dados.convenio_banco.isdigit() and len(dados.convenio_banco) == 7):
        raise RegraNegocio("Banco do Brasil: informe o convênio de 7 dígitos")
    c = ConvenioCobranca(**dados.model_dump(), coligada_id=ctx.coligada.id)
    db.add(c)
    db.commit()
    return c


@router.put("/convenios/{id}", response_model=ConvenioOut)
def alterar_convenio(id: int, dados: ConvenioIn, ctx: Contexto = Depends(perm(CONV)), db: Session = Depends(get_db)):
    c = _convenio(db, id, ctx)
    _filial_ok(dados.filial_id, ctx)
    if c.nosso_numero_atual and (dados.codigo_banco, dados.carteira, dados.convenio_banco) != \
            (c.codigo_banco, c.carteira, c.convenio_banco):
        raise RegraNegocio("Convênio com boletos emitidos: banco, carteira e código não mudam (crie outro convênio)")
    for campo, valor in dados.model_dump().items():
        setattr(c, campo, valor)
    db.commit()
    return c


# ---- boletos ------------------------------------------------------------------------

@router.get("/boletos", response_model=list[BoletoOut])
def listar_boletos(estado: str | None = None, convenio_id: int | None = None, titulo_id: int | None = None,
                   ctx: Contexto = Depends(perm(BOL)), db: Session = Depends(get_db)):
    convenios = [c.id for c in db.scalars(select(ConvenioCobranca).where(
        ConvenioCobranca.coligada_id == ctx.coligada.id))]
    st = select(Boleto).where(Boleto.convenio_id.in_(convenios or [0]))
    if estado:
        st = st.where(Boleto.estado == estado)
    if convenio_id:
        st = st.where(Boleto.convenio_id == convenio_id)
    if titulo_id:
        st = st.where(Boleto.titulo_id == titulo_id)
    return [_boleto_out(db, b) for b in db.scalars(st.order_by(Boleto.id.desc()).limit(500))]


@router.post("/boletos", response_model=BoletoOut, status_code=201)
def emitir_boleto(dados: BoletoIn, ctx: Contexto = Depends(perm(BOL)), db: Session = Depends(get_db)):
    b = service.emitir_boleto(db, service.convenio(db, dados.convenio_id, ctx.coligada.id),
                              _titulo(db, dados.titulo_id, ctx), ctx.usuario.id, dados.com_pix)
    db.commit()
    return _boleto_out(db, b)


@router.post("/boletos/lote")
def emitir_boletos_lote(convenio_id: int, titulos: list[int], ctx: Contexto = Depends(perm(BOL, "incluir")),
                        db: Session = Depends(get_db)):
    """Emite um boleto por título; cada título é independente (os recusados voltam com o motivo)."""
    conv = service.convenio(db, convenio_id, ctx.coligada.id)
    emitidos, recusados = [], []
    for titulo_id in titulos:
        try:
            with db.begin_nested():
                emitidos.append(service.emitir_boleto(db, conv, _titulo(db, titulo_id, ctx), ctx.usuario.id).id)
        except (RegraNegocio, HTTPException) as e:
            recusados.append({"titulo_id": titulo_id, "motivo": getattr(e, "detail", None) or str(e)})
    db.commit()
    return {"emitidos": emitidos, "recusados": recusados}


@router.post("/boletos/{id}/baixa", response_model=BoletoOut)
def pedir_baixa(id: int, ctx: Contexto = Depends(perm(BOL, "cancelar")), db: Session = Depends(get_db)):
    b = db.get(Boleto, id)
    if b is None:
        raise HTTPException(404, "Boleto não encontrado")
    _convenio(db, b.convenio_id, ctx)
    service.pedir_baixa(b)
    db.commit()
    return _boleto_out(db, b)


@router.post("/ler-boleto")
def ler_boleto(dados: LinhaIn, ctx: Contexto = Depends(perm(BOL))):
    """Confere a linha digitável de um boleto a pagar: banco, valor, vencimento e dígitos verificadores."""
    return service.ler_boleto_para_pagamento(dados.linha)


# ---- remessas e retornos ------------------------------------------------------------

@router.post("/convenios/{id}/remessa", response_model=RemessaOut, status_code=201)
def gerar_remessa(id: int, ctx: Contexto = Depends(perm(BOL, "transmitir")), db: Session = Depends(get_db)):
    rem = service.gerar_remessa(db, service.convenio(db, id, ctx.coligada.id), ctx.usuario.id)
    db.commit()
    return rem


@router.get("/remessas", response_model=list[RemessaOut])
def listar_remessas(ctx: Contexto = Depends(perm(BOL)), db: Session = Depends(get_db)):
    convenios = [c.id for c in db.scalars(select(ConvenioCobranca).where(
        ConvenioCobranca.coligada_id == ctx.coligada.id))]
    return db.scalars(select(RemessaCobranca).where(RemessaCobranca.convenio_id.in_(convenios or [0]))
                      .order_by(RemessaCobranca.id.desc())).all()


@router.get("/remessas/{id}/arquivo")
def baixar_remessa(id: int, ctx: Contexto = Depends(perm(BOL)), db: Session = Depends(get_db)):
    rem = db.get(RemessaCobranca, id)
    if rem is None:
        raise HTTPException(404, "Remessa não encontrada")
    _convenio(db, rem.convenio_id, ctx)
    return Response(rem.conteudo.encode("latin-1", "replace"), media_type="text/plain",
                    headers={"Content-Disposition": f'attachment; filename="{rem.nome_arquivo}"'})


@router.post("/remessas/{id}/transmitida", response_model=RemessaOut)
def marcar_transmitida(id: int, ctx: Contexto = Depends(perm(BOL, "transmitir")), db: Session = Depends(get_db)):
    rem = db.get(RemessaCobranca, id)
    if rem is None:
        raise HTTPException(404, "Remessa não encontrada")
    _convenio(db, rem.convenio_id, ctx)
    rem.estado = "TRANSMITIDA"
    db.commit()
    return rem


@router.post("/convenios/{id}/retorno", response_model=RetornoOut, status_code=201)
async def importar_retorno(id: int, arquivo: UploadFile = File(...), ctx: Contexto = Depends(perm(BOL, "importar")),
                           db: Session = Depends(get_db)):
    conteudo = (await arquivo.read()).decode("latin-1")
    ret = service.importar_retorno(db, service.convenio(db, id, ctx.coligada.id), arquivo.filename or "retorno",
                                   conteudo, ctx.usuario.id)
    db.commit()
    return ret


@router.post("/convenios/{id}/retorno-simulado", response_model=RetornoOut, status_code=201)
def retorno_simulado(id: int, itens: list[RetornoSimuladoItem], ctx: Contexto = Depends(perm(BOL, "importar")),
                     db: Session = Depends(get_db)):
    """Só em homologação: monta um retorno CNAB 400 com as ocorrências pedidas e processa como se viesse do banco."""
    c = service.convenio(db, id, ctx.coligada.id)
    if c.ambiente != "HOMOLOGACAO":
        raise RegraNegocio("Retorno simulado só em convênio de homologação")
    linhas = []
    for it in itens:
        b = db.get(Boleto, it.boleto_id)
        if b is None or b.convenio_id != c.id:
            raise RegraNegocio(f"Boleto {it.boleto_id} não pertence ao convênio")
        linhas.append({"nosso_numero": b.nosso_numero, "ocorrencia": it.ocorrencia, "controle": f"B{b.id}",
                       "valor_titulo": b.valor, "vencimento": b.vencimento,
                       "valor_pago": it.valor_pago if it.valor_pago is not None else (
                           b.valor + it.juros if it.ocorrencia in cnab400.LIQUIDACOES else Decimal(0)),
                       "juros": it.juros, "tarifa": it.tarifa, "data_credito": it.data_credito or date.today(),
                       "motivos": it.motivos})
    conteudo = cnab400.montar_retorno(service._cedente(db, c), linhas)
    ret = service.importar_retorno(db, c, f"SIMULADO-{datetime.now():%Y%m%d%H%M%S%f}.RET", conteudo,
                                   ctx.usuario.id)
    db.commit()
    return ret


@router.get("/retornos", response_model=list[RetornoOut])
def listar_retornos(ctx: Contexto = Depends(perm(BOL)), db: Session = Depends(get_db)):
    convenios = [c.id for c in db.scalars(select(ConvenioCobranca).where(
        ConvenioCobranca.coligada_id == ctx.coligada.id))]
    return db.scalars(select(RetornoCobranca).where(RetornoCobranca.convenio_id.in_(convenios or [0]))
                      .order_by(RetornoCobranca.id.desc())).all()


# ---- Pix ----------------------------------------------------------------------------

@router.get("/pix", response_model=list[PixOut])
def listar_pix(estado: str | None = None, titulo_id: int | None = None, ctx: Contexto = Depends(perm(PIX)),
               db: Session = Depends(get_db)):
    convenios = [c.id for c in db.scalars(select(ConvenioCobranca).where(
        ConvenioCobranca.coligada_id == ctx.coligada.id))]
    st = select(CobrancaPix).where(CobrancaPix.convenio_id.in_(convenios or [0]))
    if estado:
        st = st.where(CobrancaPix.estado == estado)
    if titulo_id:
        st = st.where(CobrancaPix.titulo_id == titulo_id)
    return db.scalars(st.order_by(CobrancaPix.id.desc()).limit(500)).all()


@router.post("/pix", response_model=PixOut, status_code=201)
def criar_pix(dados: PixIn, ctx: Contexto = Depends(perm(PIX)), db: Session = Depends(get_db)):
    cob = service.criar_cobranca_pix(db, service.convenio(db, dados.convenio_id, ctx.coligada.id),
                                     _titulo(db, dados.titulo_id, ctx), dados.valor, dados.validade_horas,
                                     ctx.usuario.id)
    db.commit()
    return cob


def _pix(db: Session, id: int, ctx: Contexto) -> CobrancaPix:
    cob = db.get(CobrancaPix, id)
    if cob is None:
        raise HTTPException(404, "Cobrança Pix não encontrada")
    _convenio(db, cob.convenio_id, ctx)
    return cob


@router.post("/pix/{id}/remover", response_model=PixOut)
def remover_pix(id: int, ctx: Contexto = Depends(perm(PIX, "cancelar")), db: Session = Depends(get_db)):
    cob = service.remover_pix(_pix(db, id, ctx))
    db.commit()
    return cob


@router.post("/pix/{id}/confirmar", response_model=PixOut)
def confirmar_pix(id: int, dados: ConfirmacaoPixIn, ctx: Contexto = Depends(perm(PIX, "baixar")),
                  db: Session = Depends(get_db)):
    """Confirmação manual com o endToEndId do comprovante, quando o webhook do PSP não está configurado."""
    cob, _ = service.receber_pix(db, _pix(db, id, ctx), dados.e2e_id, dados.valor, dados.pago_em, ctx.usuario.id)
    db.commit()
    return cob


class PixWebhookItem(BaseModel):
    endToEndId: str = Field(min_length=10, max_length=40)
    txid: str = Field(min_length=1, max_length=35)
    valor: Decimal = Field(gt=0)
    horario: datetime


class PixWebhookIn(BaseModel):
    pix: list[PixWebhookItem] = Field(min_length=1, max_length=500)


@publica.post("/pix/webhook")
def webhook_pix(dados: PixWebhookIn, cred: Credencial = Depends(credencial), db: Session = Depends(get_db)):
    """Notificação de Pix recebido (formato do webhook Pix do Bacen). Cada endToEndId é processado uma vez."""
    integracoes.exigir_escopo(cred.chave, "cobranca.pix")
    resultados = []
    for item in dados.pix:
        registro, repetido = integracoes.receber_webhook(
            db, cred.sistema, item.endToEndId, "PIX_RECEBIDO", item.model_dump(mode="json"), None, None, item.valor)
        if repetido:
            resultados.append({"endToEndId": item.endToEndId, "resultado": "já processado"})
            continue
        cob = db.scalar(select(CobrancaPix).where(CobrancaPix.txid == item.txid))
        conv = db.get(ConvenioCobranca, cob.convenio_id) if cob else None
        if cob is None or conv.coligada_id != cred.chave.coligada_id:
            registro.estado, registro.efeito = REJEITADA, f"txid {item.txid} desconhecido para esta credencial"
            resultados.append({"endToEndId": item.endToEndId, "resultado": "txid desconhecido"})
            continue
        try:
            with db.begin_nested():
                cob, _ = service.receber_pix(db, cob, item.endToEndId, item.valor, item.horario, None)
            registro.estado, registro.efeito = CONCLUIDA, f"Cobrança {cob.id} concluída; baixa {cob.baixa_id}"
            resultados.append({"endToEndId": item.endToEndId, "resultado": "baixado", "titulo_id": cob.titulo_id})
        except RegraNegocio as e:
            registro.estado, registro.efeito = REJEITADA, str(e)
            resultados.append({"endToEndId": item.endToEndId, "resultado": str(e)})
        registro.processado_em = datetime.now()
    db.commit()
    return {"processados": resultados}


# ---- cartões ------------------------------------------------------------------------

@router.get("/adquirentes", response_model=list[AdquirenteOut])
def listar_adquirentes(ctx: Contexto = Depends(perm(CRT)), db: Session = Depends(get_db)):
    return db.scalars(select(Adquirente).where(Adquirente.coligada_id == ctx.coligada.id)
                      .order_by(Adquirente.nome)).all()


@router.post("/adquirentes", response_model=AdquirenteOut, status_code=201)
def criar_adquirente(dados: AdquirenteIn, ctx: Contexto = Depends(perm(CRT)), db: Session = Depends(get_db)):
    a = Adquirente(**dados.model_dump(), coligada_id=ctx.coligada.id)
    db.add(a)
    db.commit()
    return a


@router.put("/adquirentes/{id}", response_model=AdquirenteOut)
def alterar_adquirente(id: int, dados: AdquirenteIn, ctx: Contexto = Depends(perm(CRT)),
                       db: Session = Depends(get_db)):
    a = db.get(Adquirente, id)
    if a is None or a.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Adquirente não encontrada")
    for campo, valor in dados.model_dump().items():
        setattr(a, campo, valor)
    db.commit()
    return a


def _adquirente(db: Session, id: int, ctx: Contexto) -> Adquirente:
    a = db.get(Adquirente, id)
    if a is None or a.coligada_id != ctx.coligada.id or not a.ativo:
        raise HTTPException(404, "Adquirente não encontrada ou inativa")
    return a


@router.get("/cartoes/vendas", response_model=list[VendaCartaoOut])
def listar_vendas(estado: str | None = None, ctx: Contexto = Depends(perm(CRT)), db: Session = Depends(get_db)):
    st = select(VendaCartao).where(VendaCartao.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(VendaCartao.estado == estado)
    return db.scalars(st.order_by(VendaCartao.id.desc()).limit(500)).all()


@router.post("/cartoes/vendas", response_model=VendaCartaoOut, status_code=201)
def registrar_venda(dados: VendaCartaoIn, ctx: Contexto = Depends(perm(CRT, "incluir")),
                    db: Session = Depends(get_db)):
    v = service.registrar_venda_cartao(
        db, _adquirente(db, dados.adquirente_id, ctx), _titulo(db, dados.titulo_id, ctx),
        modalidade=dados.modalidade, bandeira=dados.bandeira, parcelas=dados.parcelas, nsu=dados.nsu,
        autorizacao=dados.autorizacao, data_venda=dados.data_venda, valor=dados.valor, usuario_id=ctx.usuario.id)
    db.commit()
    return v


@router.post("/cartoes/vendas/{id}/cancelar", response_model=VendaCartaoOut)
def cancelar_venda(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(CRT, "cancelar")),
                   db: Session = Depends(get_db)):
    v = db.get(VendaCartao, id)
    if v is None or v.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Venda não encontrada")
    service.cancelar_venda_cartao(db, v, dados.motivo, date.today())
    db.commit()
    return v


@router.get("/cartoes/agenda")
def agenda_cartoes(de: date | None = None, ate: date | None = None, ctx: Contexto = Depends(perm(CRT)),
                   db: Session = Depends(get_db)):
    de = de or date.today()
    from datetime import timedelta
    return service.agenda_recebiveis(db, ctx.coligada.id, ctx.filiais_ids, de, ate or de + timedelta(days=60))


@router.post("/cartoes/liquidar")
def liquidar_cartoes(dados: LiquidacaoIn, ctx: Contexto = Depends(perm(CRT, "baixar")),
                     db: Session = Depends(get_db)):
    r = service.liquidar_recebiveis(db, _adquirente(db, dados.adquirente_id, ctx), dados.data_vencimento,
                                    dados.data_credito, dados.valor_creditado, ctx.usuario.id)
    db.commit()
    return r


@router.get("/monitor")
def monitor(ctx: Contexto = Depends(perm(BOL)), db: Session = Depends(get_db)):
    return service.monitor(db, ctx.coligada.id)
