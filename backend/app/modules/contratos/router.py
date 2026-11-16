import json
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, q
from app.database import get_db
from app.modules.cadastros.models import Parceiro
from app.modules.contratos import service
from app.modules.contratos.models import (
    Aditivo, AlertaContrato, AndamentoProcesso, Audiencia, ClausulaModelo, CoberturaGarantia, Contrato,
    EntregaObrigacaoContrato, EventoContrato, GarantiaContratual, MedicaoContrato, Obrigacao, ParcelaContrato, ParteProcesso,
    PrazoProcessual, Procuracao, ProcessoJudicial, ProvisaoProcesso, Reajuste, Renovacao, RescisaoContrato, VersaoContrato,
)
from app.modules.core.models import Usuario
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/contratos", tags=["Contratos e jurídico"])
CTR, CLA, ADT, MED, REN, GAR, RES, PRO, PRC = ("CTR_CONTRATOS", "CTR_CLAUSULAS", "CTR_ADITIVOS", "CTR_MEDICOES",
                                               "CTR_RENOVACOES", "CTR_GARANTIAS", "CTR_RESCISOES", "JUR_PROCESSOS",
                                               "JUR_PROCURACOES")
Tipo = Literal["PRESTACAO_SERVICO", "FORNECIMENTO", "VENDA", "LOCACAO", "PARCERIA", "CONFIDENCIALIDADE", "OBRA",
               "LICENCIAMENTO", "OUTRO"]
Area = Literal["JURIDICO", "FINANCEIRO", "COMERCIAL", "DIRETORIA", "COMPLIANCE"]


def _out(obj, **extra) -> dict:
    d = {}
    for c in obj.__table__.columns:
        v = getattr(obj, c.name)
        d[c.name] = float(v) if isinstance(v, Decimal) else v
    d.update(extra)
    return d


def _nome(db: Session, modelo, id_: int | None, campo: str = "nome"):
    obj = db.get(modelo, id_) if id_ else None
    return getattr(obj, campo) if obj else None


# ---- schemas -------------------------------------------------------------------------------------

class ClausulaModeloIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    titulo: str = Field(min_length=3, max_length=120)
    categoria: str = Field(default="GERAL", max_length=20)
    texto: str = Field(min_length=10)
    tipos_contrato: str | None = Field(default=None, max_length=200)
    obrigatoria: bool = False
    ativo: bool = True
    gera_obrigacao: bool = False  # claude-2 — V10 AUT-085
    obrigacao_prazo_dias: int | None = Field(default=None, ge=0, le=3650)
    obrigacao_recorrencia: Literal["UNICA", "MENSAL", "TRIMESTRAL", "ANUAL"] = "UNICA"
    obrigacao_texto: str | None = Field(default=None, max_length=500)


class ParteIn(BaseModel):
    parceiro_id: int
    papel: Literal["CONTRATANTE", "CONTRATADO", "INTERVENIENTE", "FIADOR", "TESTEMUNHA"]
    representante: str = Field(min_length=3, max_length=120)
    documento: str | None = Field(default=None, max_length=20)


class ClausulaIn(BaseModel):
    modelo_id: int | None = None
    titulo: str | None = Field(default=None, max_length=120)
    texto: str | None = None


class ContratoIn(BaseModel):
    numero_interno: str | None = Field(default=None, max_length=40)
    tipo_contrato: Tipo
    natureza: Literal["RECEITA", "DESPESA", "SEM_VALOR"] = "RECEITA"
    objeto: str = Field(min_length=10)
    contraparte_id: int
    contratante: str = Field(min_length=3, max_length=150)
    contratado: str = Field(min_length=3, max_length=150)
    gestor_id: int
    responsavel_juridico_id: int
    vigencia_inicio: date
    vigencia_fim: date | None = None
    prazo_indeterminado: bool = False
    valor_contrato: Decimal = Field(default=Decimal(0), ge=0)
    moeda: str = Field(default="BRL", min_length=3, max_length=3)
    lei_aplicavel: str | None = Field(default=None, max_length=120)
    foro: str | None = Field(default=None, max_length=120)
    versao_minuta: str = Field(default="1", min_length=1, max_length=20)
    anexo_minuta: str | None = Field(default=None, max_length=500)
    periodicidade_faturamento: Literal["MENSAL", "BIMESTRAL", "TRIMESTRAL", "SEMESTRAL", "ANUAL", "UNICA",
                                       "MEDICAO"] = "MENSAL"
    dia_vencimento: int = Field(default=10, ge=1, le=28)
    natureza_financeira_id: int | None = None
    centro_custo_id: int | None = None
    indice_reajuste: Literal["IPCA", "IGPM", "INPC", "FIXO"] | None = None
    percentual_fixo_reajuste: Decimal | None = Field(default=None, ge=0, le=100)
    periodicidade_reajuste_meses: int = Field(default=12, ge=1, le=120)
    data_base_reajuste: date | None = None
    renovacao_automatica: bool = False
    prazo_aviso_dias: int = Field(default=30, ge=0, le=365)
    multa_rescisoria_percentual: Decimal = Field(default=Decimal(0), ge=0, le=100)
    areas_aprovadoras: str = Field(default="JURIDICO,FINANCEIRO", max_length=120)
    formalizacao_id: int | None = None
    partes: list[ParteIn] = Field(min_length=1)
    clausulas: list[ClausulaIn] = []


class TextoIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=500)


class ParecerIn(BaseModel):
    favoravel: bool
    parecer: str = Field(min_length=3, max_length=500)


class DecisaoAreaIn(BaseModel):
    area: Area
    aprovar: bool
    parecer: str | None = Field(default=None, max_length=500)


class SignatarioIn(BaseModel):
    ordem: int = Field(default=1, ge=1, le=50)
    nome: str = Field(min_length=3, max_length=150)
    email: str = Field(min_length=5, max_length=160, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    documento: str | None = Field(default=None, max_length=18)
    papel: Literal["PARTE", "TESTEMUNHA", "REPRESENTANTE"] = "PARTE"


class EnviarAssinaturaIn(BaseModel):
    fornecedor_assinatura: Literal["MANUAL", "ENVELOPE_ERP", "EXTERNO"] = "MANUAL"
    ordem_assinatura: Literal["SEQUENCIAL", "PARALELO"] = "SEQUENCIAL"
    hash_documento: str | None = Field(default=None, max_length=64)
    envelope_id: int | None = None
    signatarios: list[SignatarioIn] = Field(min_length=1)


class AssinaturaIn(BaseModel):
    signatario_id: int
    hash_conferido: str = Field(min_length=64, max_length=64)
    evidencia: str = Field(min_length=3, max_length=300)
    data: datetime | None = None


class EntregaIn(BaseModel):
    entregavel: str = Field(min_length=3, max_length=160)
    prazo: date
    condicao_aceite: str = Field(min_length=3, max_length=255)


class ObrigacaoIn(BaseModel):
    contrato_id: int
    clausula: str = Field(min_length=1, max_length=40)
    obrigacao: str = Field(min_length=5)
    parte: Literal["CONTRATANTE", "CONTRATADO"] = "CONTRATADO"
    responsavel_id: int
    prazo: date
    recorrencia: Literal["UNICA", "MENSAL", "TRIMESTRAL", "ANUAL"] = "UNICA"
    evidencia_prevista: str | None = Field(default=None, max_length=200)
    multa_por_descumprimento: Decimal = Field(default=Decimal(0), ge=0)
    entregas: list[EntregaIn] = []


class CumprirIn(BaseModel):
    evidencia: str | None = Field(default=None, max_length=500)
    data: date = Field(default_factory=date.today)


class DescumprirIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=500)
    aplicar_multa: bool = False


class AditivoIn(BaseModel):
    contrato_id: int
    tipo_aditivo: Literal["PRAZO", "VALOR", "ESCOPO", "CLAUSULA", "MISTO"]
    novo_prazo: date | None = None
    novo_valor: Decimal | None = Field(default=None, gt=0)
    alteracao_clausula: str | None = None
    justificativa: str = Field(min_length=10)
    autorizacao_excepcional: bool = False


class AprovarIn(BaseModel):
    parecer: str = Field(min_length=3, max_length=255)


class ReajusteIn(BaseModel):
    contrato_id: int
    data_referencia: date | None = None


class AutorizacaoIn(BaseModel):
    autorizacao: str = Field(min_length=3, max_length=255)


class ItemMedidoIn(BaseModel):
    servico: str = Field(min_length=2, max_length=160)
    quantidade: Decimal = Field(gt=0)
    preco: Decimal = Field(ge=0)


class MedicaoIn(BaseModel):
    contrato_id: int
    competencia: str = Field(pattern=r"^\d{4}-\d{2}$")
    entregavel: str = Field(min_length=3, max_length=200)
    desconto_penalidade: Decimal = Field(default=Decimal(0), ge=0)
    retencao: Decimal = Field(default=Decimal(0), ge=0)
    nota_fiscal: str | None = Field(default=None, max_length=40)
    vencimento: date | None = None
    itens: list[ItemMedidoIn] = Field(min_length=1)


class RenovacaoIn(BaseModel):
    contrato_id: int


class NegociacaoIn(BaseModel):
    negociacao: str | None = None


class DecidirRenovacaoIn(BaseModel):
    decisao: Literal["RENOVAR", "NAO_RENOVAR", "RENEGOCIAR"]
    nova_vigencia: date | None = None
    negociacao: str | None = None


class CoberturaIn(BaseModel):
    risco: str = Field(min_length=3, max_length=120)
    limite: Decimal = Field(gt=0)
    vigencia: date


class GarantiaIn(BaseModel):
    contrato_id: int
    tipo_garantia: Literal["CAUCAO", "SEGURO_GARANTIA", "FIANCA_BANCARIA", "TITULO_PUBLICO", "SEGURO_RC",
                           "SEGURO_RISCO"]
    sentido: Literal["RECEBIDA", "PRESTADA"] = "RECEBIDA"
    emissor: str = Field(min_length=3, max_length=150)
    numero_apolice: str | None = Field(default=None, max_length=40)
    data_inicio: date
    vencimento: date
    valor_garantia: Decimal = Field(gt=0)
    arquivo_garantia: str | None = Field(default=None, max_length=500)
    coberturas: list[CoberturaIn] = []


class ExecutarGarantiaIn(BaseModel):
    valor: Decimal = Field(gt=0)
    motivo: str = Field(min_length=3, max_length=255)


class RescisaoIn(BaseModel):
    contrato_id: int
    data_efetiva: date
    motivo_rescisao: Literal["AMIGAVEL", "INADIMPLEMENTO_CONTRAPARTE", "INADIMPLEMENTO_PROPRIO", "UNILATERAL",
                             "FORCA_MAIOR"]
    iniciativa: Literal["EMPRESA", "CONTRAPARTE", "COMUM"] = "EMPRESA"
    descricao: str | None = None
    documento_rescisao: str | None = Field(default=None, max_length=500)


class ParteProcessoIn(BaseModel):
    polo: Literal["AUTOR", "REU", "TERCEIRO"]
    nome: str = Field(min_length=2, max_length=150)
    documento: str | None = Field(default=None, max_length=14)
    parceiro_id: int | None = None
    advogado: str | None = Field(default=None, max_length=120)


class ProcessoIn(BaseModel):
    numero_cnj: str = Field(min_length=25, max_length=25)
    tipo: Literal["CIVEL", "TRABALHISTA", "TRIBUTARIO", "CONSUMIDOR", "ADMINISTRATIVO", "AMBIENTAL"]
    polo: Literal["ATIVO", "PASSIVO"]
    objeto: str = Field(min_length=5)
    tribunal: str | None = Field(default=None, max_length=60)
    vara_comarca: str | None = Field(default=None, max_length=120)
    data_distribuicao: date
    valor_causa: Decimal = Field(default=Decimal(0), ge=0)
    conta_despesa_id: int | None = None
    conta_provisao_id: int | None = None
    contrato_id: int | None = None
    advogado: str | None = Field(default=None, max_length=120)
    escritorio: str | None = Field(default=None, max_length=120)
    responsavel_id: int | None = None
    partes: list[ParteProcessoIn] = Field(min_length=2)


class AndamentoIn(BaseModel):
    tipo: Literal["ANDAMENTO", "SENTENCA", "RECURSO", "ACORDO"] = "ANDAMENTO"
    descricao: str = Field(min_length=3, max_length=1000)
    data: date = Field(default_factory=date.today)


class InstanciaIn(BaseModel):
    instancia: Literal["PRIMEIRA", "SEGUNDA", "SUPERIOR", "STF"]
    fase: Literal["CONHECIMENTO", "RECURSAL", "EXECUCAO", "ACORDO"] | None = None
    descricao: str = Field(min_length=3, max_length=500)


class PrazoIn(BaseModel):
    descricao: str = Field(min_length=3, max_length=200)
    data_intimacao: date
    dias: int = Field(ge=1, le=365)
    contagem: Literal["UTEIS", "CORRIDOS"] = "UTEIS"
    em_dobro: bool = False
    responsavel_id: int | None = None


class CumprirPrazoIn(BaseModel):
    protocolo: str = Field(min_length=3, max_length=60)
    data: date = Field(default_factory=date.today)


class AudienciaIn(BaseModel):
    data_hora: datetime
    tipo: Literal["CONCILIACAO", "INSTRUCAO", "JULGAMENTO", "UNA", "MEDIACAO"]
    local: str | None = Field(default=None, max_length=200)
    responsavel: str | None = Field(default=None, max_length=120)
    preposto: str | None = Field(default=None, max_length=120)


class AudienciaAtualizarIn(BaseModel):
    estado: Literal["REALIZADA", "REDESIGNADA", "CANCELADA"]
    resultado: str | None = Field(default=None, max_length=1000)
    nova_data_hora: datetime | None = None


class ReavaliarIn(BaseModel):
    probabilidade: Literal["PROVAVEL", "POSSIVEL", "REMOTA"]
    valor_estimado: Decimal = Field(ge=0)
    justificativa: str = Field(min_length=5, max_length=500)
    data: date = Field(default_factory=date.today)


class EncerrarProcessoIn(BaseModel):
    resultado: Literal["PROCEDENTE", "IMPROCEDENTE", "PARCIAL", "ACORDO", "EXTINTO"]
    descricao: str = Field(min_length=3, max_length=500)
    data: date = Field(default_factory=date.today)


class ProcuracaoIn(BaseModel):
    tipo: Literal["AD_JUDICIA", "AD_NEGOTIA", "ESPECIFICA"]
    outorgante: str = Field(min_length=3, max_length=150)
    outorgado_nome: str = Field(min_length=3, max_length=150)
    outorgado_documento: str = Field(min_length=11, max_length=14)
    poderes: str = Field(min_length=10)
    data_emissao: date
    validade: date | None = None
    substabelecimento: bool = False
    cartorio: str | None = Field(default=None, max_length=120)
    arquivo: str | None = Field(default=None, max_length=500)
    processo_id: int | None = None
    contrato_id: int | None = None


# ---- carregadores com escopo -----------------------------------------------------------------------

def _da_coligada(db: Session, modelo, id: int, ctx: Contexto, nome: str):
    obj = db.get(modelo, id)
    if obj is None or obj.coligada_id != ctx.coligada.id:
        raise HTTPException(404, f"{nome} não encontrado")
    return obj


def _contrato(db: Session, id: int, ctx: Contexto) -> Contrato:
    c = db.get(Contrato, id)
    if c is None or c.coligada_id != ctx.coligada.id or c.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Contrato não encontrado")
    return c


def _contrato_regra(db: Session, id: int, ctx: Contexto) -> Contrato:
    """Contrato informado no corpo: fora do escopo é erro de negócio."""
    try:
        return _contrato(db, id, ctx)
    except HTTPException:
        raise RegraNegocio("Contrato não encontrado") from None


def _filho(db: Session, modelo, id: int, ctx: Contexto, nome: str):
    obj = db.get(modelo, id)
    if obj is None:
        raise HTTPException(404, f"{nome} não encontrado")
    return obj, _contrato(db, obj.contrato_id, ctx)


def _processo(db: Session, id: int, ctx: Contexto) -> ProcessoJudicial:
    p = db.get(ProcessoJudicial, id)
    if p is None or p.coligada_id != ctx.coligada.id or p.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Processo não encontrado")
    return p


# ---- serialização -------------------------------------------------------------------------------------

def _resumo(db: Session, c: Contrato) -> dict:
    fat = service.faturado(db, c)
    return _out(c, contraparte=_nome(db, Parceiro, c.contraparte_id), gestor=_nome(db, Usuario, c.gestor_id),
                responsavel_juridico=_nome(db, Usuario, c.responsavel_juridico_id), faturado=float(fat),
                saldo=float(q(c.valor_atual - fat)))


def _contrato_out(db: Session, c: Contrato) -> dict:
    d = _resumo(db, c)
    d["partes"] = [_out(p, parceiro=_nome(db, Parceiro, p.parceiro_id)) for p in c.partes]
    d["clausulas"] = [_out(x) for x in c.clausulas]
    d["aprovacoes"] = [_out(a, usuario=_nome(db, Usuario, a.usuario_id)) for a in service.aprovacoes(db, c)]
    d["signatarios"] = [_out(s) for s in service.signatarios(db, c)]
    d["parcelas"] = [_out(p) for p in service.parcelas(db, c)]
    d["versoes"] = [{"id": v.id, "versao": v.versao, "origem": v.origem, "sha256": v.sha256, "data": v.data}
                    for v in db.scalars(select(VersaoContrato).where(VersaoContrato.contrato_id == c.id)
                                        .order_by(VersaoContrato.id))]
    d["eventos"] = [_out(e, usuario=_nome(db, Usuario, e.usuario_id)) for e in db.scalars(
        select(EventoContrato).where(EventoContrato.contrato_id == c.id).order_by(EventoContrato.id))]
    return d


def _numero(db: Session, contrato_id: int) -> str | None:
    return _nome(db, Contrato, contrato_id, "numero_interno")


def _obrigacao_out(db: Session, o: Obrigacao) -> dict:
    return _out(o, contrato=_numero(db, o.contrato_id), responsavel=_nome(db, Usuario, o.responsavel_id),
                vencida=o.estado == "PENDENTE" and o.prazo < date.today(), entregas=[_out(e) for e in o.entregas])


def _medicao_out(db: Session, m: MedicaoContrato) -> dict:
    return _out(m, contrato=_numero(db, m.contrato_id), itens=[_out(i) for i in m.itens])


def _garantia_out(db: Session, g: GarantiaContratual) -> dict:
    c = db.get(Contrato, g.contrato_id)
    return _out(g, contrato=c.numero_interno, situacao_validade=service.situacao_garantia(g),
                percentual_contrato=float(q(g.valor_garantia * 100 / c.valor_atual)) if c.valor_atual else None,
                coberturas=[_out(x) for x in g.coberturas])


def _processo_out(db: Session, p: ProcessoJudicial, completo: bool = False) -> dict:
    d = _out(p, responsavel=_nome(db, Usuario, p.responsavel_id), partes=[_out(x) for x in p.partes],
             proximo_prazo=db.scalar(select(PrazoProcessual.vencimento).where(
                 PrazoProcessual.processo_id == p.id, PrazoProcessual.estado == "ABERTO")
                 .order_by(PrazoProcessual.vencimento).limit(1)))
    if completo:
        for chave, modelo, ordem in (("andamentos", AndamentoProcesso, AndamentoProcesso.id),
                                     ("prazos", PrazoProcessual, PrazoProcessual.vencimento),
                                     ("audiencias", Audiencia, Audiencia.data_hora),
                                     ("provisoes", ProvisaoProcesso, ProvisaoProcesso.id)):
            d[chave] = [_out(x) for x in db.scalars(select(modelo).where(modelo.processo_id == p.id).order_by(ordem))]
    return d


# ---- central de contratos (ERP-0302) ---------------------------------------------------------------------

@router.get("/painel")
def painel(dias: int = 90, ctx: Contexto = Depends(perm(CTR, "consultar")), db: Session = Depends(get_db)):
    return service.painel(db, ctx.coligada.id, max(1, min(dias, 730)))


# ---- biblioteca de cláusulas --------------------------------------------------------------------------------

@router.get("/clausulas-modelo")
def listar_modelos(ativo: bool | None = None, ctx: Contexto = Depends(perm(CLA, "consultar")),
                   db: Session = Depends(get_db)):
    st = select(ClausulaModelo).where(ClausulaModelo.coligada_id == ctx.coligada.id)
    if ativo is not None:
        st = st.where(ClausulaModelo.ativo.is_(ativo))
    return [_out(m) for m in db.scalars(st.order_by(ClausulaModelo.codigo))]


@router.get("/clausulas-modelo/{id}")
def obter_modelo(id: int, ctx: Contexto = Depends(perm(CLA, "consultar")), db: Session = Depends(get_db)):
    return _out(_da_coligada(db, ClausulaModelo, id, ctx, "Cláusula"))


@router.post("/clausulas-modelo", status_code=201)
def criar_modelo(dados: ClausulaModeloIn, ctx: Contexto = Depends(perm(CLA, "incluir")), db: Session = Depends(get_db)):
    if db.scalar(select(ClausulaModelo.id).where(ClausulaModelo.coligada_id == ctx.coligada.id,
                                                 ClausulaModelo.codigo == dados.codigo)):
        raise RegraNegocio(f"Cláusula {dados.codigo} já existe")
    m = ClausulaModelo(coligada_id=ctx.coligada.id, **dados.model_dump())
    db.add(m)
    db.commit()
    return _out(m)


@router.put("/clausulas-modelo/{id}")
def alterar_modelo(id: int, dados: ClausulaModeloIn, ctx: Contexto = Depends(perm(CLA, "alterar")),
                   db: Session = Depends(get_db)):
    m = _da_coligada(db, ClausulaModelo, id, ctx, "Cláusula")
    for k, v in dados.model_dump().items():
        setattr(m, k, v)
    db.commit()
    return _out(m)


# ---- contratos e minuta (ERP-0303) e assinatura (ERP-0305) ---------------------------------------------------

@router.get("/contratos")
def listar_contratos(estado: str | None = None, tipo: str | None = None, natureza: str | None = None,
                     q: str | None = None, ctx: Contexto = Depends(perm(CTR, "consultar")),
                     db: Session = Depends(get_db)):
    st = select(Contrato).where(Contrato.coligada_id == ctx.coligada.id, Contrato.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(Contrato.estado == estado)
    if tipo:
        st = st.where(Contrato.tipo_contrato == tipo)
    if natureza:
        st = st.where(Contrato.natureza == natureza)
    if q:
        st = st.where(or_(Contrato.numero_interno.ilike(f"%{q}%"), Contrato.objeto.ilike(f"%{q}%"),
                          Contrato.contratado.ilike(f"%{q}%"), Contrato.contratante.ilike(f"%{q}%")))
    return [_resumo(db, c) for c in db.scalars(st.order_by(Contrato.id.desc()).limit(500))]


@router.get("/contratos/{id}")
def obter_contrato(id: int, ctx: Contexto = Depends(perm(CTR, "consultar")), db: Session = Depends(get_db)):
    return _contrato_out(db, _contrato(db, id, ctx))


def _gravar(db: Session, c: Contrato, dados: ContratoIn, ctx: Contexto) -> Contrato:
    if dados.formalizacao_id:
        from app.modules.formalizacao.models import Formalizacao
        f = db.get(Formalizacao, dados.formalizacao_id)
        if f is None or f.coligada_id != ctx.coligada.id:
            raise RegraNegocio("Formalização não encontrada")
    if dados.centro_custo_id:
        from app.modules.contabil.models import CentroCusto
        cc = db.get(CentroCusto, dados.centro_custo_id)
        if cc is None or cc.coligada_id != ctx.coligada.id:
            raise RegraNegocio("Centro de custo não encontrado")
    campos = dados.model_dump(exclude={"partes", "clausulas"})
    campos["numero_interno"] = campos["numero_interno"] or c.numero_interno
    return service.salvar(db, c, campos, [p.model_dump() for p in dados.partes],
                          [x.model_dump() for x in dados.clausulas])


@router.post("/contratos", status_code=201)
def criar_contrato(dados: ContratoIn, ctx: Contexto = Depends(perm(CTR, "incluir")), db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    c = _gravar(db, Contrato(coligada_id=ctx.coligada.id, filial_id=filial.id, estado="MINUTA", versao=1), dados, ctx)
    db.commit()
    return _contrato_out(db, c)


@router.put("/contratos/{id}")
def alterar_contrato(id: int, dados: ContratoIn, ctx: Contexto = Depends(perm(CTR, "alterar")),
                     db: Session = Depends(get_db)):
    c = _gravar(db, _contrato(db, id, ctx), dados, ctx)
    db.commit()
    return _contrato_out(db, c)


@router.post("/contratos/{id}/enviar-revisao")
def enviar_revisao(id: int, ctx: Contexto = Depends(perm(CTR, "alterar")), db: Session = Depends(get_db)):
    c = service.enviar_revisao(db, _contrato(db, id, ctx))
    db.commit()
    return _contrato_out(db, c)


@router.post("/contratos/{id}/parecer-juridico")
def parecer_juridico(id: int, dados: ParecerIn, ctx: Contexto = Depends(perm(CTR, "aprovar")),
                     db: Session = Depends(get_db)):
    c = service.parecer_juridico(db, _contrato(db, id, ctx), dados.favoravel, dados.parecer, ctx.usuario.id)
    db.commit()
    return _contrato_out(db, c)


@router.post("/contratos/{id}/aprovacoes")
def decidir_aprovacao(id: int, dados: DecisaoAreaIn, ctx: Contexto = Depends(perm(CTR, "aprovar")),
                      db: Session = Depends(get_db)):
    c = service.decidir_aprovacao(db, _contrato(db, id, ctx), dados.area, dados.aprovar, dados.parecer, ctx.usuario.id)
    db.commit()
    return _contrato_out(db, c)


@router.post("/contratos/{id}/enviar-assinatura")
def enviar_assinatura(id: int, dados: EnviarAssinaturaIn, ctx: Contexto = Depends(perm(CTR, "assinar")),
                      db: Session = Depends(get_db)):
    c = service.enviar_assinatura(db, _contrato(db, id, ctx), fornecedor=dados.fornecedor_assinatura,
                                  ordem=dados.ordem_assinatura, signatarios_in=[s.model_dump() for s in dados.signatarios],
                                  hash_documento=dados.hash_documento, envelope_id=dados.envelope_id)
    db.commit()
    return _contrato_out(db, c)


@router.post("/contratos/{id}/assinaturas")
def registrar_assinatura(id: int, dados: AssinaturaIn, ctx: Contexto = Depends(perm(CTR, "assinar")),
                         db: Session = Depends(get_db)):
    c = service.registrar_assinatura(db, _contrato(db, id, ctx), dados.signatario_id, dados.hash_conferido,
                                     dados.evidencia, dados.data)
    db.commit()
    return _contrato_out(db, c)


@router.post("/contratos/{id}/sincronizar-envelope")
def sincronizar_envelope(id: int, ctx: Contexto = Depends(perm(CTR, "assinar")), db: Session = Depends(get_db)):
    c = service.sincronizar_envelope(db, _contrato(db, id, ctx))
    db.commit()
    return _contrato_out(db, c)


@router.post("/contratos/{id}/cancelar")
def cancelar_contrato(id: int, dados: TextoIn, ctx: Contexto = Depends(perm(CTR, "cancelar")),
                      db: Session = Depends(get_db)):
    c = service.cancelar(db, _contrato(db, id, ctx), dados.motivo)
    db.commit()
    return _contrato_out(db, c)


@router.post("/contratos/{id}/encerrar")
def encerrar_contrato(id: int, ctx: Contexto = Depends(perm(CTR, "encerrar")), db: Session = Depends(get_db)):
    c = service.encerrar(db, _contrato(db, id, ctx))
    db.commit()
    return _contrato_out(db, c)


@router.post("/contratos/{id}/cronograma")
def gerar_cronograma(id: int, ctx: Contexto = Depends(perm(CTR, "alterar")), db: Session = Depends(get_db)):
    c = _contrato(db, id, ctx)
    service.gerar_cronograma(db, c)
    db.commit()
    return _contrato_out(db, c)


@router.post("/contratos/{id}/parcelas/{parcela_id}/faturar")
def faturar_parcela(id: int, parcela_id: int, ctx: Contexto = Depends(perm(CTR, "faturar")),
                    db: Session = Depends(get_db)):
    c = _contrato(db, id, ctx)
    p = db.get(ParcelaContrato, parcela_id)
    if p is None or p.contrato_id != c.id:
        raise HTTPException(404, "Parcela não encontrada")
    service.faturar_parcela(db, c, p)
    db.commit()
    return _contrato_out(db, c)


@router.get("/contratos/{id}/versoes/{versao_id}")
def obter_versao(id: int, versao_id: int, ctx: Contexto = Depends(perm(CTR, "consultar")),
                 db: Session = Depends(get_db)):
    c = _contrato(db, id, ctx)
    v = db.get(VersaoContrato, versao_id)
    if v is None or v.contrato_id != c.id:
        raise HTTPException(404, "Versão não encontrada")
    return _out(v, snapshot=json.loads(v.snapshot))


# ---- cláusulas e obrigações (ERP-0304) ------------------------------------------------------------------------

@router.get("/obrigacoes")
def listar_obrigacoes(contrato_id: int | None = None, estado: str | None = None, vencendo_dias: int | None = None,
                      ctx: Contexto = Depends(perm(CLA, "consultar")), db: Session = Depends(get_db)):
    st = select(Obrigacao).join(Contrato, Contrato.id == Obrigacao.contrato_id).where(
        Contrato.coligada_id == ctx.coligada.id, Contrato.filial_id.in_(ctx.filiais_ids))
    if contrato_id:
        st = st.where(Obrigacao.contrato_id == contrato_id)
    if estado:
        st = st.where(Obrigacao.estado == estado)
    if vencendo_dias is not None:
        from datetime import timedelta
        st = st.where(Obrigacao.prazo <= date.today() + timedelta(days=vencendo_dias))
    return [_obrigacao_out(db, o) for o in db.scalars(st.order_by(Obrigacao.prazo).limit(500))]


@router.get("/obrigacoes/{id}")
def obter_obrigacao(id: int, ctx: Contexto = Depends(perm(CLA, "consultar")), db: Session = Depends(get_db)):
    return _obrigacao_out(db, _filho(db, Obrigacao, id, ctx, "Obrigação")[0])


def _gravar_obrigacao(db: Session, o: Obrigacao, c: Contrato, dados: ObrigacaoIn) -> None:
    for k, v in dados.model_dump(exclude={"entregas", "contrato_id"}).items():
        setattr(o, k, v)
    o.entregas.clear()
    for e in dados.entregas:
        o.entregas.append(EntregaObrigacaoContrato(**e.model_dump()))
    service.validar_obrigacao(db, c, o)


@router.post("/obrigacoes", status_code=201)
def criar_obrigacao(dados: ObrigacaoIn, ctx: Contexto = Depends(perm(CLA, "incluir")), db: Session = Depends(get_db)):
    c = _contrato_regra(db, dados.contrato_id, ctx)
    o = Obrigacao(contrato_id=c.id, versao=c.versao)
    _gravar_obrigacao(db, o, c, dados)
    db.add(o)
    db.commit()
    return _obrigacao_out(db, o)


@router.put("/obrigacoes/{id}")
def alterar_obrigacao(id: int, dados: ObrigacaoIn, ctx: Contexto = Depends(perm(CLA, "alterar")),
                      db: Session = Depends(get_db)):
    o, c = _filho(db, Obrigacao, id, ctx, "Obrigação")
    if o.estado != "PENDENTE":
        raise RegraNegocio("Só obrigação pendente pode ser alterada")
    _gravar_obrigacao(db, o, c, dados)
    db.commit()
    return _obrigacao_out(db, o)


@router.post("/obrigacoes/{id}/cumprir")
def cumprir_obrigacao(id: int, dados: CumprirIn, ctx: Contexto = Depends(perm(CLA, "alterar")),
                      db: Session = Depends(get_db)):
    o, c = _filho(db, Obrigacao, id, ctx, "Obrigação")
    service.cumprir(db, c, o, dados.evidencia, dados.data)
    db.commit()
    return _obrigacao_out(db, o)


@router.post("/obrigacoes/{id}/descumprir")
def descumprir_obrigacao(id: int, dados: DescumprirIn, ctx: Contexto = Depends(perm(CLA, "alterar")),
                         db: Session = Depends(get_db)):
    o, c = _filho(db, Obrigacao, id, ctx, "Obrigação")
    service.descumprir(db, c, o, dados.motivo, dados.aplicar_multa)
    db.commit()
    return _obrigacao_out(db, o)


@router.post("/obrigacoes/{id}/entregas/{entrega_id}/aceitar")
def aceitar_entrega(id: int, entrega_id: int, ctx: Contexto = Depends(perm(CLA, "alterar")),
                    db: Session = Depends(get_db)):
    o, _ = _filho(db, Obrigacao, id, ctx, "Obrigação")
    e = next((x for x in o.entregas if x.id == entrega_id), None)
    if e is None:
        raise HTTPException(404, "Entrega não encontrada")
    if e.aceita:
        raise RegraNegocio("Entrega já aceita")
    e.aceita, e.aceita_em = True, date.today()
    db.commit()
    return _obrigacao_out(db, o)


# ---- aditivos (ERP-0306) -----------------------------------------------------------------------------------

def _aditivo_out(db: Session, a: Aditivo) -> dict:
    return _out(a, contrato=_numero(db, a.contrato_id), alteracoes=json.loads(a.alteracoes or "[]"))


@router.get("/aditivos")
def listar_aditivos(contrato_id: int | None = None, estado: str | None = None,
                    ctx: Contexto = Depends(perm(ADT, "consultar")), db: Session = Depends(get_db)):
    st = select(Aditivo).join(Contrato, Contrato.id == Aditivo.contrato_id).where(
        Contrato.coligada_id == ctx.coligada.id, Contrato.filial_id.in_(ctx.filiais_ids))
    if contrato_id:
        st = st.where(Aditivo.contrato_id == contrato_id)
    if estado:
        st = st.where(Aditivo.estado == estado)
    return [_aditivo_out(db, a) for a in db.scalars(st.order_by(Aditivo.id.desc()))]


@router.get("/aditivos/{id}")
def obter_aditivo(id: int, ctx: Contexto = Depends(perm(ADT, "consultar")), db: Session = Depends(get_db)):
    return _aditivo_out(db, _filho(db, Aditivo, id, ctx, "Aditivo")[0])


@router.post("/aditivos", status_code=201)
def criar_aditivo(dados: AditivoIn, ctx: Contexto = Depends(perm(ADT, "incluir")), db: Session = Depends(get_db)):
    c = _contrato_regra(db, dados.contrato_id, ctx)
    numero = (db.scalar(select(Aditivo.numero).where(Aditivo.contrato_id == c.id).order_by(Aditivo.numero.desc())
                        .limit(1)) or 0) + 1
    a = Aditivo(contrato_id=c.id, numero=numero, **dados.model_dump(exclude={"contrato_id"}))
    service.validar_aditivo(db, c, a)
    db.add(a)
    db.commit()
    return _aditivo_out(db, a)


@router.put("/aditivos/{id}")
def alterar_aditivo(id: int, dados: AditivoIn, ctx: Contexto = Depends(perm(ADT, "alterar")),
                    db: Session = Depends(get_db)):
    a, c = _filho(db, Aditivo, id, ctx, "Aditivo")
    if a.estado != "RASCUNHO":
        raise RegraNegocio("Só aditivo em rascunho pode ser alterado")
    for k, v in dados.model_dump(exclude={"contrato_id"}).items():
        setattr(a, k, v)
    service.validar_aditivo(db, c, a)
    db.commit()
    return _aditivo_out(db, a)


@router.post("/aditivos/{id}/aprovar")
def aprovar_aditivo(id: int, dados: AprovarIn, ctx: Contexto = Depends(perm(ADT, "aprovar")),
                    db: Session = Depends(get_db)):
    a, c = _filho(db, Aditivo, id, ctx, "Aditivo")
    service.aprovar_aditivo(db, c, a, dados.parecer, ctx.usuario.id)
    db.commit()
    return _aditivo_out(db, a)


@router.post("/aditivos/{id}/cancelar")
def cancelar_aditivo(id: int, dados: TextoIn, ctx: Contexto = Depends(perm(ADT, "alterar")),
                     db: Session = Depends(get_db)):
    a, _ = _filho(db, Aditivo, id, ctx, "Aditivo")
    if a.estado != "RASCUNHO":
        raise RegraNegocio("Só aditivo em rascunho pode ser cancelado")
    a.estado, a.aprovacao = "CANCELADO", dados.motivo
    db.commit()
    return _aditivo_out(db, a)


# ---- reajuste e indexadores (ERP-0307) ------------------------------------------------------------------------

def _reajuste_out(db: Session, r: Reajuste) -> dict:
    return _out(r, contrato=_numero(db, r.contrato_id), itens=json.loads(r.itens or "[]"))


@router.get("/reajustes")
def listar_reajustes(contrato_id: int | None = None, estado: str | None = None,
                     ctx: Contexto = Depends(perm(ADT, "consultar")), db: Session = Depends(get_db)):
    st = select(Reajuste).join(Contrato, Contrato.id == Reajuste.contrato_id).where(
        Contrato.coligada_id == ctx.coligada.id, Contrato.filial_id.in_(ctx.filiais_ids))
    if contrato_id:
        st = st.where(Reajuste.contrato_id == contrato_id)
    if estado:
        st = st.where(Reajuste.estado == estado)
    return [_reajuste_out(db, r) for r in db.scalars(st.order_by(Reajuste.id.desc()))]


@router.get("/reajustes/{id}")
def obter_reajuste(id: int, ctx: Contexto = Depends(perm(ADT, "consultar")), db: Session = Depends(get_db)):
    return _reajuste_out(db, _filho(db, Reajuste, id, ctx, "Reajuste")[0])


@router.post("/reajustes", status_code=201)
def calcular_reajuste(dados: ReajusteIn, ctx: Contexto = Depends(perm(ADT, "incluir")), db: Session = Depends(get_db)):
    r = service.calcular_reajuste(db, _contrato_regra(db, dados.contrato_id, ctx), dados.data_referencia)
    db.commit()
    return _reajuste_out(db, r)


@router.put("/reajustes/{id}")
def alterar_reajuste(id: int, dados: AutorizacaoIn, ctx: Contexto = Depends(perm(ADT, "alterar")),
                     db: Session = Depends(get_db)):
    r, _ = _filho(db, Reajuste, id, ctx, "Reajuste")
    if r.estado != "CALCULADO":
        raise RegraNegocio("Só reajuste calculado pode ser alterado")
    r.autorizacao = dados.autorizacao
    db.commit()
    return _reajuste_out(db, r)


@router.post("/reajustes/{id}/aplicar")
def aplicar_reajuste(id: int, dados: AutorizacaoIn, ctx: Contexto = Depends(perm(ADT, "aprovar")),
                     db: Session = Depends(get_db)):
    r, c = _filho(db, Reajuste, id, ctx, "Reajuste")
    service.aplicar_reajuste(db, c, r, dados.autorizacao, ctx.usuario.id)
    db.commit()
    return _reajuste_out(db, r)


@router.post("/reajustes/{id}/cancelar")
def cancelar_reajuste(id: int, ctx: Contexto = Depends(perm(ADT, "alterar")), db: Session = Depends(get_db)):
    r, _ = _filho(db, Reajuste, id, ctx, "Reajuste")
    if r.estado != "CALCULADO":
        raise RegraNegocio("Reajuste aplicado não se cancela: faça um aditivo")
    r.estado = "CANCELADO"
    db.commit()
    return _reajuste_out(db, r)


# ---- medições contratuais (ERP-0308) ----------------------------------------------------------------------

@router.get("/medicoes")
def listar_medicoes(contrato_id: int | None = None, estado: str | None = None,
                    ctx: Contexto = Depends(perm(MED, "consultar")), db: Session = Depends(get_db)):
    st = select(MedicaoContrato).join(Contrato, Contrato.id == MedicaoContrato.contrato_id).where(
        Contrato.coligada_id == ctx.coligada.id, Contrato.filial_id.in_(ctx.filiais_ids))
    if contrato_id:
        st = st.where(MedicaoContrato.contrato_id == contrato_id)
    if estado:
        st = st.where(MedicaoContrato.estado == estado)
    return [_medicao_out(db, m) for m in db.scalars(st.order_by(MedicaoContrato.id.desc()))]


@router.get("/medicoes/{id}")
def obter_medicao(id: int, ctx: Contexto = Depends(perm(MED, "consultar")), db: Session = Depends(get_db)):
    return _medicao_out(db, _filho(db, MedicaoContrato, id, ctx, "Medição")[0])


def _gravar_medicao(db: Session, m: MedicaoContrato, c: Contrato, dados: MedicaoIn) -> None:
    for k, v in dados.model_dump(exclude={"itens", "contrato_id"}).items():
        setattr(m, k, v)
    service.montar_medicao(db, c, m, [i.model_dump() for i in dados.itens])


@router.post("/medicoes", status_code=201)
def criar_medicao(dados: MedicaoIn, ctx: Contexto = Depends(perm(MED, "incluir")), db: Session = Depends(get_db)):
    c = _contrato_regra(db, dados.contrato_id, ctx)
    numero = (db.scalar(select(MedicaoContrato.numero).where(MedicaoContrato.contrato_id == c.id)
                        .order_by(MedicaoContrato.numero.desc()).limit(1)) or 0) + 1
    m = MedicaoContrato(contrato_id=c.id, numero=numero, estado="RASCUNHO")
    _gravar_medicao(db, m, c, dados)
    db.add(m)
    db.commit()
    return _medicao_out(db, m)


@router.put("/medicoes/{id}")
def alterar_medicao(id: int, dados: MedicaoIn, ctx: Contexto = Depends(perm(MED, "alterar")),
                    db: Session = Depends(get_db)):
    m, c = _filho(db, MedicaoContrato, id, ctx, "Medição")
    _gravar_medicao(db, m, c, dados)
    db.commit()
    return _medicao_out(db, m)


@router.post("/medicoes/{id}/aprovar")
def aprovar_medicao(id: int, ctx: Contexto = Depends(perm(MED, "aprovar")), db: Session = Depends(get_db)):
    m, c = _filho(db, MedicaoContrato, id, ctx, "Medição")
    service.aprovar_medicao(db, c, m, ctx.usuario.id, ctx.usuario.admin)
    db.commit()
    return _medicao_out(db, m)


@router.post("/medicoes/{id}/faturar")
def faturar_medicao(id: int, ctx: Contexto = Depends(perm(MED, "faturar")), db: Session = Depends(get_db)):
    m, c = _filho(db, MedicaoContrato, id, ctx, "Medição")
    service.faturar_medicao(db, c, m)
    db.commit()
    return _medicao_out(db, m)


@router.post("/medicoes/{id}/cancelar")
def cancelar_medicao(id: int, ctx: Contexto = Depends(perm(MED, "alterar")), db: Session = Depends(get_db)):
    m, _ = _filho(db, MedicaoContrato, id, ctx, "Medição")
    if m.estado not in ("RASCUNHO", "APROVADA"):
        raise RegraNegocio("Medição faturada não se cancela aqui: cancele o título no Financeiro")
    m.estado = "CANCELADA"
    db.commit()
    return _medicao_out(db, m)


# ---- renovações e vencimentos (ERP-0309) ------------------------------------------------------------------

def _renovacao_out(db: Session, r: Renovacao) -> dict:
    return _out(r, contrato=_numero(db, r.contrato_id), alertas=[_out(a) for a in db.scalars(
        select(AlertaContrato).where(AlertaContrato.contrato_id == r.contrato_id).order_by(AlertaContrato.prazo))])


@router.get("/renovacoes")
def listar_renovacoes(estado: str | None = None, contrato_id: int | None = None,
                      ctx: Contexto = Depends(perm(REN, "consultar")), db: Session = Depends(get_db)):
    st = select(Renovacao).join(Contrato, Contrato.id == Renovacao.contrato_id).where(
        Contrato.coligada_id == ctx.coligada.id, Contrato.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(Renovacao.estado == estado)
    if contrato_id:
        st = st.where(Renovacao.contrato_id == contrato_id)
    return [_renovacao_out(db, r) for r in db.scalars(st.order_by(Renovacao.prazo_aviso))]


@router.get("/renovacoes/{id}")
def obter_renovacao(id: int, ctx: Contexto = Depends(perm(REN, "consultar")), db: Session = Depends(get_db)):
    return _renovacao_out(db, _filho(db, Renovacao, id, ctx, "Renovação")[0])


@router.post("/renovacoes", status_code=201)
def abrir_renovacao(dados: RenovacaoIn, ctx: Contexto = Depends(perm(REN, "incluir")), db: Session = Depends(get_db)):
    c = _contrato_regra(db, dados.contrato_id, ctx)
    if c.estado != "VIGENTE" or not c.vigencia_fim:
        raise RegraNegocio("Renovação só para contrato vigente com prazo determinado")
    if service.renovacao_aberta(db, c):
        raise RegraNegocio("Já existe renovação aberta para este contrato")
    from datetime import timedelta
    r = Renovacao(contrato_id=c.id, fim_atual=c.vigencia_fim, prazo_aviso=c.vigencia_fim - timedelta(days=c.prazo_aviso_dias),
                  renovacao_automatica=c.renovacao_automatica)
    db.add(r)
    db.commit()
    return _renovacao_out(db, r)


@router.put("/renovacoes/{id}")
def alterar_renovacao(id: int, dados: NegociacaoIn, ctx: Contexto = Depends(perm(REN, "alterar")),
                      db: Session = Depends(get_db)):
    r, _ = _filho(db, Renovacao, id, ctx, "Renovação")
    if r.estado != "ABERTA":
        raise RegraNegocio("Renovação já concluída")
    r.negociacao = dados.negociacao
    db.commit()
    return _renovacao_out(db, r)


@router.post("/renovacoes/{id}/decidir")
def decidir_renovacao(id: int, dados: DecidirRenovacaoIn, ctx: Contexto = Depends(perm(REN, "alterar")),
                      db: Session = Depends(get_db)):
    r, c = _filho(db, Renovacao, id, ctx, "Renovação")
    service.decidir_renovacao(db, c, r, dados.decisao, dados.nova_vigencia, dados.negociacao, ctx.usuario.id)
    db.commit()
    return _renovacao_out(db, r)


@router.post("/verificar-vencimentos")
def verificar_vencimentos(ctx: Contexto = Depends(perm(REN, "alterar")), db: Session = Depends(get_db)):
    r = service.verificar_vencimentos(db, ctx.coligada.id)
    db.commit()
    return r


@router.get("/alertas")
def listar_alertas(estado: str | None = "ABERTO", tipo: str | None = None,
                   ctx: Contexto = Depends(perm(REN, "consultar")), db: Session = Depends(get_db)):
    st = select(AlertaContrato).where(AlertaContrato.coligada_id == ctx.coligada.id)
    if estado:
        st = st.where(AlertaContrato.estado == estado)
    if tipo:
        st = st.where(AlertaContrato.tipo == tipo)
    return [_out(a, contrato=_numero(db, a.contrato_id) if a.contrato_id else None,
                 destinatario=_nome(db, Usuario, a.destinatario_id))
            for a in db.scalars(st.order_by(AlertaContrato.prazo).limit(500))]


@router.post("/alertas/{id}/{acao}")
def tratar_alerta(id: int, acao: Literal["ciente", "resolver"], ctx: Contexto = Depends(perm(REN, "alterar")),
                  db: Session = Depends(get_db)):
    a = _da_coligada(db, AlertaContrato, id, ctx, "Alerta")
    if a.estado == "RESOLVIDO":
        raise RegraNegocio("Alerta já resolvido")
    a.estado = "CIENTE" if acao == "ciente" else "RESOLVIDO"
    db.commit()
    return _out(a)


# ---- garantias e seguros (ERP-0310) -------------------------------------------------------------------------

@router.get("/garantias")
def listar_garantias(contrato_id: int | None = None, estado: str | None = None,
                     ctx: Contexto = Depends(perm(GAR, "consultar")), db: Session = Depends(get_db)):
    st = select(GarantiaContratual).join(Contrato, Contrato.id == GarantiaContratual.contrato_id).where(
        Contrato.coligada_id == ctx.coligada.id, Contrato.filial_id.in_(ctx.filiais_ids))
    if contrato_id:
        st = st.where(GarantiaContratual.contrato_id == contrato_id)
    if estado:
        st = st.where(GarantiaContratual.estado == estado)
    return [_garantia_out(db, g) for g in db.scalars(st.order_by(GarantiaContratual.vencimento))]


@router.get("/garantias/{id}")
def obter_garantia(id: int, ctx: Contexto = Depends(perm(GAR, "consultar")), db: Session = Depends(get_db)):
    return _garantia_out(db, _filho(db, GarantiaContratual, id, ctx, "GarantiaContratual")[0])


def _gravar_garantia(db: Session, g: GarantiaContratual, c: Contrato, dados: GarantiaIn) -> None:
    for k, v in dados.model_dump(exclude={"coberturas", "contrato_id"}).items():
        setattr(g, k, v)
    g.coberturas.clear()
    for x in dados.coberturas:
        g.coberturas.append(CoberturaGarantia(**x.model_dump()))
    service.validar_garantia(db, c, g)


@router.post("/garantias", status_code=201)
def criar_garantia(dados: GarantiaIn, ctx: Contexto = Depends(perm(GAR, "incluir")), db: Session = Depends(get_db)):
    c = _contrato_regra(db, dados.contrato_id, ctx)
    g = GarantiaContratual(contrato_id=c.id, estado="ATIVA")
    _gravar_garantia(db, g, c, dados)
    db.add(g)
    db.flush()
    service.evento(db, c, "GARANTIA", f"GarantiaContratual {g.tipo_garantia} de {g.emissor} registrada: {g.valor_garantia}")
    db.commit()
    return _garantia_out(db, g)


@router.put("/garantias/{id}")
def alterar_garantia(id: int, dados: GarantiaIn, ctx: Contexto = Depends(perm(GAR, "alterar")),
                     db: Session = Depends(get_db)):
    g, c = _filho(db, GarantiaContratual, id, ctx, "GarantiaContratual")
    if g.estado != "ATIVA":
        raise RegraNegocio("Só garantia ativa pode ser alterada")
    _gravar_garantia(db, g, c, dados)
    db.commit()
    return _garantia_out(db, g)


@router.post("/garantias/{id}/liberar")
def liberar_garantia(id: int, dados: TextoIn, ctx: Contexto = Depends(perm(GAR, "alterar")),
                     db: Session = Depends(get_db)):
    g, c = _filho(db, GarantiaContratual, id, ctx, "GarantiaContratual")
    service.liberar_garantia(db, c, g, dados.motivo)
    db.commit()
    return _garantia_out(db, g)


@router.post("/garantias/{id}/executar")
def executar_garantia(id: int, dados: ExecutarGarantiaIn, ctx: Contexto = Depends(perm(GAR, "executar")),
                      db: Session = Depends(get_db)):
    g, c = _filho(db, GarantiaContratual, id, ctx, "GarantiaContratual")
    service.executar_garantia(db, c, g, dados.valor, dados.motivo)
    db.commit()
    return _garantia_out(db, g)


# ---- rescisão contratual (ERP-0311) -------------------------------------------------------------------------

def _rescisao_out(db: Session, r: RescisaoContrato) -> dict:
    return _out(r, contrato=_numero(db, r.contrato_id), pendencias=json.loads(r.pendencias or "[]"))


@router.get("/rescisoes")
def listar_rescisoes(estado: str | None = None, ctx: Contexto = Depends(perm(RES, "consultar")),
                     db: Session = Depends(get_db)):
    st = select(RescisaoContrato).join(Contrato, Contrato.id == RescisaoContrato.contrato_id).where(
        Contrato.coligada_id == ctx.coligada.id, Contrato.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(RescisaoContrato.estado == estado)
    return [_rescisao_out(db, r) for r in db.scalars(st.order_by(RescisaoContrato.id.desc()))]


@router.get("/rescisoes/{id}")
def obter_rescisao(id: int, ctx: Contexto = Depends(perm(RES, "consultar")), db: Session = Depends(get_db)):
    return _rescisao_out(db, _filho(db, RescisaoContrato, id, ctx, "Rescisão")[0])


@router.post("/rescisoes", status_code=201)
def criar_rescisao(dados: RescisaoIn, ctx: Contexto = Depends(perm(RES, "incluir")), db: Session = Depends(get_db)):
    c = _contrato_regra(db, dados.contrato_id, ctx)
    if c.estado != "VIGENTE":
        raise RegraNegocio("Só contrato vigente pode ser rescindido")
    if db.scalar(select(RescisaoContrato.id).where(RescisaoContrato.contrato_id == c.id, RescisaoContrato.estado.in_(("RASCUNHO", "APROVADA")))):
        raise RegraNegocio("Já existe rescisão em andamento para este contrato")
    if dados.data_efetiva < c.vigencia_inicio:
        raise RegraNegocio("Data efetiva anterior ao início da vigência")
    r = RescisaoContrato(contrato_id=c.id, estado="RASCUNHO", **dados.model_dump(exclude={"contrato_id"}))
    db.add(r)
    service.apurar_rescisao(db, c, r)
    db.commit()
    return _rescisao_out(db, r)


@router.put("/rescisoes/{id}")
def alterar_rescisao(id: int, dados: RescisaoIn, ctx: Contexto = Depends(perm(RES, "alterar")),
                     db: Session = Depends(get_db)):
    r, c = _filho(db, RescisaoContrato, id, ctx, "Rescisão")
    if r.estado != "RASCUNHO":
        raise RegraNegocio("Só rescisão em rascunho pode ser alterada")
    for k, v in dados.model_dump(exclude={"contrato_id"}).items():
        setattr(r, k, v)
    service.apurar_rescisao(db, c, r)
    db.commit()
    return _rescisao_out(db, r)


@router.post("/rescisoes/{id}/aprovar")
def aprovar_rescisao(id: int, dados: AprovarIn, ctx: Contexto = Depends(perm(RES, "aprovar")),
                     db: Session = Depends(get_db)):
    r, c = _filho(db, RescisaoContrato, id, ctx, "Rescisão")
    service.aprovar_rescisao(db, c, r, dados.parecer, ctx.usuario.id)
    db.commit()
    return _rescisao_out(db, r)


@router.post("/rescisoes/{id}/efetivar")
def efetivar_rescisao(id: int, ctx: Contexto = Depends(perm(RES, "efetivar")), db: Session = Depends(get_db)):
    r, c = _filho(db, RescisaoContrato, id, ctx, "Rescisão")
    service.efetivar_rescisao(db, c, r)
    db.commit()
    return _rescisao_out(db, r)


@router.post("/rescisoes/{id}/cancelar")
def cancelar_rescisao(id: int, ctx: Contexto = Depends(perm(RES, "alterar")), db: Session = Depends(get_db)):
    r, _ = _filho(db, RescisaoContrato, id, ctx, "Rescisão")
    if r.estado not in ("RASCUNHO", "APROVADA"):
        raise RegraNegocio("Rescisão efetivada não se cancela")
    r.estado = "CANCELADA"
    db.commit()
    return _rescisao_out(db, r)


# ---- processos judiciais ---------------------------------------------------------------------------------------

@router.get("/processos")
def listar_processos(estado: str | None = None, tipo: str | None = None, probabilidade: str | None = None,
                     q: str | None = None, ctx: Contexto = Depends(perm(PRO, "consultar")),
                     db: Session = Depends(get_db)):
    st = select(ProcessoJudicial).where(ProcessoJudicial.coligada_id == ctx.coligada.id,
                                        ProcessoJudicial.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(ProcessoJudicial.estado == estado)
    if tipo:
        st = st.where(ProcessoJudicial.tipo == tipo)
    if probabilidade:
        st = st.where(ProcessoJudicial.probabilidade_perda == probabilidade)
    if q:
        st = st.where(or_(ProcessoJudicial.numero_cnj.ilike(f"%{q}%"), ProcessoJudicial.objeto.ilike(f"%{q}%")))
    return [_processo_out(db, p) for p in db.scalars(st.order_by(ProcessoJudicial.id.desc()).limit(500))]


@router.get("/processos/{id}")
def obter_processo(id: int, ctx: Contexto = Depends(perm(PRO, "consultar")), db: Session = Depends(get_db)):
    return _processo_out(db, _processo(db, id, ctx), completo=True)


def _gravar_processo(db: Session, p: ProcessoJudicial, dados: ProcessoIn, ctx: Contexto) -> None:
    from app.modules.contabil.models import PlanoConta
    for k, v in dados.model_dump(exclude={"partes"}).items():
        setattr(p, k, v)
    for conta in (p.conta_despesa_id, p.conta_provisao_id):
        if conta:
            pc = db.get(PlanoConta, conta)
            if pc is None or pc.coligada_id != ctx.coligada.id or pc.tipo != "ANALITICA":
                raise RegraNegocio("Conta contábil inválida: use conta analítica da coligada")
    if p.contrato_id:
        _contrato_regra(db, p.contrato_id, ctx)
    if p.responsavel_id:
        service.usuario(db, p.responsavel_id, "Responsável")
    p.partes.clear()
    for x in dados.partes:
        if x.parceiro_id:
            service.parceiro(db, x.parceiro_id, ctx.coligada.id, "Parte")
        p.partes.append(ParteProcesso(**x.model_dump()))
    if db.scalar(select(ProcessoJudicial.id).where(ProcessoJudicial.coligada_id == ctx.coligada.id,
                                                   ProcessoJudicial.numero_cnj == p.numero_cnj,
                                                   ProcessoJudicial.id != (p.id or 0))):
        raise RegraNegocio(f"Processo {p.numero_cnj} já cadastrado")
    service.validar_processo(db, p)


@router.post("/processos", status_code=201)
def criar_processo(dados: ProcessoIn, ctx: Contexto = Depends(perm(PRO, "incluir")), db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    p = ProcessoJudicial(coligada_id=ctx.coligada.id, filial_id=filial.id, estado="ATIVO", instancia="PRIMEIRA",
                         fase="CONHECIMENTO", valor_estimado_perda=0, valor_provisionado=0,
                         probabilidade_perda="POSSIVEL")
    _gravar_processo(db, p, dados, ctx)
    db.add(p)
    db.flush()
    service.andamento(db, p, "ANDAMENTO", "Processo cadastrado", p.data_distribuicao)
    db.commit()
    return _processo_out(db, p, completo=True)


@router.put("/processos/{id}")
def alterar_processo(id: int, dados: ProcessoIn, ctx: Contexto = Depends(perm(PRO, "alterar")),
                     db: Session = Depends(get_db)):
    p = _processo(db, id, ctx)
    if p.estado == "ENCERRADO":
        raise RegraNegocio("Processo encerrado")
    _gravar_processo(db, p, dados, ctx)
    db.commit()
    return _processo_out(db, p, completo=True)


@router.post("/processos/{id}/andamentos", status_code=201)
def registrar_andamento(id: int, dados: AndamentoIn, ctx: Contexto = Depends(perm(PRO, "alterar")),
                        db: Session = Depends(get_db)):
    p = _processo(db, id, ctx)
    if p.estado == "ENCERRADO":
        raise RegraNegocio("Processo encerrado")
    if dados.tipo == "ACORDO":
        p.fase = "ACORDO"
    service.andamento(db, p, dados.tipo, dados.descricao, dados.data)
    db.commit()
    return _processo_out(db, p, completo=True)


@router.post("/processos/{id}/instancia")
def mudar_instancia(id: int, dados: InstanciaIn, ctx: Contexto = Depends(perm(PRO, "alterar")),
                    db: Session = Depends(get_db)):
    p = service.mudar_instancia(db, _processo(db, id, ctx), dados.instancia, dados.fase, dados.descricao)
    db.commit()
    return _processo_out(db, p, completo=True)


@router.get("/prazos/calcular")
def simular_prazo(data_intimacao: date, dias: int, contagem: Literal["UTEIS", "CORRIDOS"] = "UTEIS",
                  em_dobro: bool = False, ctx: Contexto = Depends(perm(PRO, "consultar")),
                  db: Session = Depends(get_db)):
    inicio, venc = service.calcular_prazo(db, ctx.filial.id if ctx.filial else None, data_intimacao, dias, contagem,
                                          em_dobro)
    return {"inicio_contagem": inicio, "vencimento": venc}


@router.post("/processos/{id}/prazos", status_code=201)
def criar_prazo(id: int, dados: PrazoIn, ctx: Contexto = Depends(perm(PRO, "alterar")), db: Session = Depends(get_db)):
    p = _processo(db, id, ctx)
    if p.estado != "ATIVO":
        raise RegraNegocio("Processo não está ativo")
    inicio, venc = service.calcular_prazo(db, p.filial_id, dados.data_intimacao, dados.dias, dados.contagem,
                                          dados.em_dobro)
    if dados.responsavel_id:
        service.usuario(db, dados.responsavel_id, "Responsável")
    db.add(PrazoProcessual(processo_id=p.id, inicio_contagem=inicio, vencimento=venc, **dados.model_dump()))
    service.andamento(db, p, "ANDAMENTO", f"Prazo '{dados.descricao}' de {dados.dias} dias {dados.contagem.lower()}: "
                                         f"vence em {venc:%d/%m/%Y}")
    db.commit()
    return _processo_out(db, p, completo=True)


@router.post("/processos/{id}/prazos/{prazo_id}/cumprir")
def cumprir_prazo(id: int, prazo_id: int, dados: CumprirPrazoIn, ctx: Contexto = Depends(perm(PRO, "alterar")),
                  db: Session = Depends(get_db)):
    p = _processo(db, id, ctx)
    pr = db.get(PrazoProcessual, prazo_id)
    if pr is None or pr.processo_id != p.id:
        raise HTTPException(404, "Prazo não encontrado")
    if pr.estado != "ABERTO":
        raise RegraNegocio("Prazo já tratado")
    pr.estado = "CUMPRIDO" if dados.data <= pr.vencimento else "PERDIDO"
    pr.cumprido_em, pr.protocolo = dados.data, dados.protocolo
    service.andamento(db, p, "ANDAMENTO", f"Prazo '{pr.descricao}' {pr.estado.lower()} — protocolo {dados.protocolo}",
                      dados.data)
    db.commit()
    return _processo_out(db, p, completo=True)


@router.post("/processos/{id}/audiencias", status_code=201)
def agendar_audiencia(id: int, dados: AudienciaIn, ctx: Contexto = Depends(perm(PRO, "alterar")),
                      db: Session = Depends(get_db)):
    p = _processo(db, id, ctx)
    if p.estado != "ATIVO":
        raise RegraNegocio("Processo não está ativo")
    db.add(Audiencia(processo_id=p.id, estado="AGENDADA", **dados.model_dump()))
    service.andamento(db, p, "ANDAMENTO", f"Audiência de {dados.tipo.lower()} em {dados.data_hora:%d/%m/%Y %H:%M}")
    db.commit()
    return _processo_out(db, p, completo=True)


@router.put("/processos/{id}/audiencias/{audiencia_id}")
def atualizar_audiencia(id: int, audiencia_id: int, dados: AudienciaAtualizarIn,
                        ctx: Contexto = Depends(perm(PRO, "alterar")), db: Session = Depends(get_db)):
    p = _processo(db, id, ctx)
    a = db.get(Audiencia, audiencia_id)
    if a is None or a.processo_id != p.id:
        raise HTTPException(404, "Audiência não encontrada")
    if a.estado != "AGENDADA":
        raise RegraNegocio("Audiência já tratada")
    if dados.estado == "REALIZADA":
        if not dados.resultado:
            raise RegraNegocio("Registre o resultado da audiência")
        if a.data_hora > datetime.now():
            raise RegraNegocio("Audiência ainda não ocorreu")
        a.estado, a.resultado = "REALIZADA", dados.resultado
    elif dados.estado == "REDESIGNADA":
        if not dados.nova_data_hora or dados.nova_data_hora <= a.data_hora:
            raise RegraNegocio("Informe a nova data, posterior à original")
        a.estado = "REDESIGNADA"
        db.add(Audiencia(processo_id=p.id, data_hora=dados.nova_data_hora, tipo=a.tipo, local=a.local,
                         responsavel=a.responsavel, preposto=a.preposto, estado="AGENDADA"))
    else:
        a.estado, a.resultado = "CANCELADA", dados.resultado
    service.andamento(db, p, "ANDAMENTO", f"Audiência de {a.tipo.lower()} {dados.estado.lower()}")
    db.commit()
    return _processo_out(db, p, completo=True)


@router.post("/processos/{id}/reavaliar")
def reavaliar_processo(id: int, dados: ReavaliarIn, ctx: Contexto = Depends(perm(PRO, "provisionar")),
                       db: Session = Depends(get_db)):
    p = _processo(db, id, ctx)
    service.reavaliar(db, p, dados.probabilidade, dados.valor_estimado, dados.justificativa, dados.data)
    db.commit()
    return _processo_out(db, p, completo=True)


@router.post("/processos/{id}/encerrar")
def encerrar_processo(id: int, dados: EncerrarProcessoIn, ctx: Contexto = Depends(perm(PRO, "encerrar")),
                      db: Session = Depends(get_db)):
    p = service.encerrar_processo(db, _processo(db, id, ctx), dados.resultado, dados.descricao, dados.data)
    db.commit()
    return _processo_out(db, p, completo=True)


# ---- procurações ----------------------------------------------------------------------------------------------

def _procuracao_out(p: Procuracao) -> dict:
    return _out(p, situacao=service.situacao_procuracao(p))


@router.get("/procuracoes")
def listar_procuracoes(estado: str | None = None, ctx: Contexto = Depends(perm(PRC, "consultar")),
                       db: Session = Depends(get_db)):
    st = select(Procuracao).where(Procuracao.coligada_id == ctx.coligada.id)
    if estado:
        st = st.where(Procuracao.estado == estado)
    return [_procuracao_out(p) for p in db.scalars(st.order_by(Procuracao.id.desc()))]


@router.get("/procuracoes/{id}")
def obter_procuracao(id: int, ctx: Contexto = Depends(perm(PRC, "consultar")), db: Session = Depends(get_db)):
    return _procuracao_out(_da_coligada(db, Procuracao, id, ctx, "Procuração"))


def _gravar_procuracao(db: Session, p: Procuracao, dados: ProcuracaoIn, ctx: Contexto) -> None:
    for k, v in dados.model_dump().items():
        setattr(p, k, v)
    if p.processo_id:
        try:
            _processo(db, p.processo_id, ctx)
        except HTTPException:
            raise RegraNegocio("Processo não encontrado") from None
    if p.contrato_id:
        _contrato_regra(db, p.contrato_id, ctx)
    service.validar_procuracao(p)


@router.post("/procuracoes", status_code=201)
def criar_procuracao(dados: ProcuracaoIn, ctx: Contexto = Depends(perm(PRC, "incluir")), db: Session = Depends(get_db)):
    p = Procuracao(coligada_id=ctx.coligada.id, estado="VIGENTE")
    _gravar_procuracao(db, p, dados, ctx)
    db.add(p)
    db.commit()
    return _procuracao_out(p)


@router.put("/procuracoes/{id}")
def alterar_procuracao(id: int, dados: ProcuracaoIn, ctx: Contexto = Depends(perm(PRC, "alterar")),
                       db: Session = Depends(get_db)):
    p = _da_coligada(db, Procuracao, id, ctx, "Procuração")
    if p.estado == "REVOGADA":
        raise RegraNegocio("Procuração revogada não pode ser alterada")
    _gravar_procuracao(db, p, dados, ctx)
    db.commit()
    return _procuracao_out(p)


@router.post("/procuracoes/{id}/revogar")
def revogar_procuracao(id: int, dados: TextoIn, ctx: Contexto = Depends(perm(PRC, "revogar")),
                       db: Session = Depends(get_db)):
    p = _da_coligada(db, Procuracao, id, ctx, "Procuração")
    if p.estado == "REVOGADA":
        raise RegraNegocio("Procuração já revogada")
    p.estado, p.revogada_em, p.motivo_revogacao = "REVOGADA", date.today(), dados.motivo
    db.commit()
    return _procuracao_out(p)


# claude-2 — V10 AUT-085: obrigações em rascunho geradas das cláusulas padrão do contrato
@router.post("/{id}/gerar-obrigacoes", status_code=201)
def gerar_obrigacoes(id: int, ctx: Contexto = Depends(perm(CLA, "incluir")), db: Session = Depends(get_db)):
    from app.modules.contratos import obrigacoes_modelo
    c = _contrato_regra(db, id, ctx)
    novas = obrigacoes_modelo.gerar_rascunhos(db, c)
    db.commit()
    return [_obrigacao_out(db, o) for o in novas]


class ConfirmarObrigacaoIn(BaseModel):
    responsavel_id: int | None = None
    prazo: date | None = None


@router.post("/obrigacoes/{id}/confirmar")
def confirmar_obrigacao(id: int, dados: ConfirmarObrigacaoIn, ctx: Contexto = Depends(perm(CLA, "alterar")),
                        db: Session = Depends(get_db)):
    from app.modules.contratos import obrigacoes_modelo
    o, c = _filho(db, Obrigacao, id, ctx, "Obrigação")
    obrigacoes_modelo.confirmar(db, c, o, dados.responsavel_id, dados.prazo)
    db.commit()
    return _obrigacao_out(db, o)
