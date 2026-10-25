"""Rotas de afastamentos e licenças, benefícios, 13º por funcionário, eSocial, SST, treinamentos, avaliação de
desempenho e portal do colaborador."""
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.folha import desenvolvimento, dp, esocial, portal
from app.modules.folha.models import Funcionario, Holerite
from app.modules.folha.rh_comum import do_escopo, funcionario_do_escopo
from app.modules.folha.rh_models import (
    Afastamento, AvaliacaoDesempenho, Beneficio, Comunicado, EventoESocial, ExameOcupacional, SolicitacaoColaborador,
    Treinamento,
)
from app.modules.folha.rh_router import MotivoIn, serial
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/folha", tags=["RH / Departamento pessoal"])


def _nome(db: Session, d: dict) -> dict:
    f = db.get(Funcionario, d["funcionario_id"])
    d["funcionario"], d["matricula"] = f.nome, f.matricula
    return d


# ---- afastamentos e licenças (ERP-0208) -----------------------------------------------------

class AfastamentoIn(BaseModel):
    funcionario_id: int
    tipo: Literal[tuple(dp.TIPOS_AFASTAMENTO)]  # type: ignore[valid-type]
    data_inicio: date
    previsao_retorno: date | None = None
    codigo_esocial: str | None = Field(default=None, pattern=r"^\d{2}$")
    numero_beneficio: str | None = Field(default=None, max_length=20)
    documento_suporte: str | None = Field(default=None, max_length=200)
    cid: str | None = Field(default=None, max_length=8)
    motivo: str = Field(min_length=10)


class ProrrogacaoIn(BaseModel):
    data: date
    novo_retorno: date
    justificativa: str = Field(min_length=10)


class EncerrarAfastamentoIn(BaseModel):
    data_retorno: date
    numero_beneficio: str | None = Field(default=None, max_length=20)


def _af(db: Session, id: int, ctx) -> Afastamento:
    return do_escopo(db.get(Afastamento, id), ctx, "Afastamento não encontrado")


def _af_out(db: Session, a: Afastamento) -> dict:
    return _nome(db, serial(a, "prorrogacoes"))


@router.get("/afastamentos")
def listar_afastamentos(status: str | None = None, ctx: Contexto = Depends(perm("RH_AFASTAMENTOS", "consultar")),
                        db: Session = Depends(get_db)):
    stmt = select(Afastamento).where(Afastamento.filial_id.in_(ctx.filiais_ids)).order_by(Afastamento.data_inicio.desc())
    if status:
        stmt = stmt.where(Afastamento.status == status)
    return [_af_out(db, a) for a in db.scalars(stmt)]


@router.get("/afastamentos/{id}")
def obter_afastamento(id: int, ctx: Contexto = Depends(perm("RH_AFASTAMENTOS", "consultar")),
                      db: Session = Depends(get_db)):
    return _af_out(db, _af(db, id, ctx))


@router.post("/afastamentos", status_code=201)
def criar_afastamento(dados: AfastamentoIn, ctx: Contexto = Depends(perm("RH_AFASTAMENTOS", "incluir")),
                      db: Session = Depends(get_db)):
    a = dp.salvar_afastamento(db, funcionario_do_escopo(db, dados.funcionario_id, ctx), dados)
    db.commit()
    return _af_out(db, a)


@router.put("/afastamentos/{id}")
def alterar_afastamento(id: int, dados: AfastamentoIn, ctx: Contexto = Depends(perm("RH_AFASTAMENTOS", "alterar")),
                        db: Session = Depends(get_db)):
    a = _af(db, id, ctx)
    if a.funcionario_id != dados.funcionario_id or a.tipo != dados.tipo:
        raise RegraNegocio("Funcionário e tipo do afastamento não mudam; cancele e registre outro")
    a = dp.salvar_afastamento(db, funcionario_do_escopo(db, dados.funcionario_id, ctx), dados, a)
    db.commit()
    return _af_out(db, a)


@router.post("/afastamentos/{id}/prorrogar")
def prorrogar_afastamento(id: int, dados: ProrrogacaoIn, ctx: Contexto = Depends(perm("RH_AFASTAMENTOS", "alterar")),
                          db: Session = Depends(get_db)):
    a = _af(db, id, ctx)
    a = dp.prorrogar(db, db.get(Funcionario, a.funcionario_id), a, dados.data, dados.novo_retorno, dados.justificativa)
    db.commit()
    return _af_out(db, a)


@router.post("/afastamentos/{id}/encerrar")
def encerrar_afastamento(id: int, dados: EncerrarAfastamentoIn,
                         ctx: Contexto = Depends(perm("RH_AFASTAMENTOS", "encerrar")), db: Session = Depends(get_db)):
    a = _af(db, id, ctx)
    a = dp.encerrar_afastamento(db, db.get(Funcionario, a.funcionario_id), a, dados.data_retorno,
                                dados.numero_beneficio)
    db.commit()
    return _af_out(db, a)


@router.post("/afastamentos/{id}/cancelar")
def cancelar_afastamento(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("RH_AFASTAMENTOS", "cancelar")),
                         db: Session = Depends(get_db)):
    a = dp.cancelar_afastamento(db, _af(db, id, ctx), dados.motivo)
    db.commit()
    return _af_out(db, a)


# ---- benefícios (ERP-0209) ------------------------------------------------------------------

class BeneficiarioIn(BaseModel):
    nome: str = Field(min_length=3, max_length=120)
    cpf: str | None = None
    parentesco: str
    valor: Decimal = Field(default=Decimal(0), ge=0)


class BeneficioIn(BaseModel):
    funcionario_id: int
    tipo: Literal[tuple(dp.TIPOS_BENEFICIO)]  # type: ignore[valid-type]
    operadora: str | None = Field(default=None, max_length=80)
    plano: str = Field(min_length=2, max_length=80)
    competencia_inicio: date
    fim: date | None = None
    valor_empresa: Decimal = Field(ge=0)
    valor_empregado: Decimal = Field(default=Decimal(0), ge=0)
    beneficiarios: list[BeneficiarioIn] = []


class FimIn(BaseModel):
    fim: date


def _ben(db: Session, id: int, ctx) -> Beneficio:
    return do_escopo(db.get(Beneficio, id), ctx, "Benefício não encontrado")


def _ben_out(db: Session, b: Beneficio) -> dict:
    d = _nome(db, serial(b, "beneficiarios"))
    d["desconto_mensal"] = float(dp.valor_desconto(b))
    return d


@router.get("/beneficios")
def listar_beneficios(funcionario_id: int | None = None, ctx: Contexto = Depends(perm("RH_BENEFICIOS", "consultar")),
                      db: Session = Depends(get_db)):
    stmt = select(Beneficio).where(Beneficio.filial_id.in_(ctx.filiais_ids)).order_by(Beneficio.id.desc())
    if funcionario_id:
        stmt = stmt.where(Beneficio.funcionario_id == funcionario_id)
    return [_ben_out(db, b) for b in db.scalars(stmt)]


@router.get("/beneficios/{id}")
def obter_beneficio(id: int, ctx: Contexto = Depends(perm("RH_BENEFICIOS", "consultar")), db: Session = Depends(get_db)):
    return _ben_out(db, _ben(db, id, ctx))


@router.post("/beneficios", status_code=201)
def criar_beneficio(dados: BeneficioIn, ctx: Contexto = Depends(perm("RH_BENEFICIOS", "incluir")),
                    db: Session = Depends(get_db)):
    b = dp.salvar_beneficio(db, funcionario_do_escopo(db, dados.funcionario_id, ctx), dados)
    db.commit()
    return _ben_out(db, b)


@router.put("/beneficios/{id}")
def alterar_beneficio(id: int, dados: BeneficioIn, ctx: Contexto = Depends(perm("RH_BENEFICIOS", "alterar")),
                      db: Session = Depends(get_db)):
    b = _ben(db, id, ctx)
    if b.funcionario_id != dados.funcionario_id:
        raise RegraNegocio("O benefício não pode mudar de funcionário")
    b = dp.salvar_beneficio(db, funcionario_do_escopo(db, dados.funcionario_id, ctx), dados, b)
    db.commit()
    return _ben_out(db, b)


@router.post("/beneficios/{id}/encerrar")
def encerrar_beneficio(id: int, dados: FimIn, ctx: Contexto = Depends(perm("RH_BENEFICIOS", "encerrar")),
                       db: Session = Depends(get_db)):
    b = dp.encerrar_beneficio(db, _ben(db, id, ctx), dados.fim)
    db.commit()
    return _ben_out(db, b)


# ---- 13º salário por funcionário (ERP-0213) ---------------------------------------------------

@router.get("/decimo-terceiro")
def decimo_terceiro(ano: int | None = None, ctx: Contexto = Depends(perm("RH_FOLHA", "consultar")),
                    db: Session = Depends(get_db)):
    return dp.decimo_terceiro(db, ctx.exigir_filial().id, ano or date.today().year)


# ---- eSocial (ERP-0215) -------------------------------------------------------------------------

class TransmitirIn(BaseModel):
    eventos: list[int] = Field(min_length=1)
    certificado: str | None = Field(default=None, max_length=80)


class RetornoIn(BaseModel):
    codigo: str = Field(pattern=r"^\d{3}$")
    mensagem: str = Field(min_length=2)
    recibo: str | None = Field(default=None, max_length=40)


def _ev(db: Session, id: int, ctx) -> EventoESocial:
    e = db.get(EventoESocial, id)
    if e is None or e.coligada_id != ctx.coligada.id or e.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Evento não encontrado")
    return e


@router.get("/esocial/eventos")
def listar_eventos_esocial(status: str | None = None, tipo: str | None = None,
                           ctx: Contexto = Depends(perm("RH_ESOCIAL", "consultar")), db: Session = Depends(get_db)):
    stmt = select(EventoESocial).where(EventoESocial.coligada_id == ctx.coligada.id,
                                       EventoESocial.filial_id.in_(ctx.filiais_ids)).order_by(EventoESocial.id.desc())
    if status:
        stmt = stmt.where(EventoESocial.status == status)
    if tipo:
        stmt = stmt.where(EventoESocial.tipo == tipo)
    return [{k: v for k, v in serial(e, "retornos").items() if k != "xml"} for e in db.scalars(stmt.limit(1000))]


@router.get("/esocial/eventos/{id}")
def obter_evento_esocial(id: int, ctx: Contexto = Depends(perm("RH_ESOCIAL", "consultar")),
                         db: Session = Depends(get_db)):
    return serial(_ev(db, id, ctx), "retornos")


@router.post("/esocial/transmitir")
def transmitir_esocial(dados: TransmitirIn, ctx: Contexto = Depends(perm("RH_ESOCIAL", "transmitir")),
                       db: Session = Depends(get_db)):
    eventos = sorted((_ev(db, i, ctx) for i in dict.fromkeys(dados.eventos)), key=lambda e: e.id)
    lote = esocial.transmitir(db, eventos, dados.certificado)
    db.commit()
    return {"lote": lote, "eventos": [e.id for e in eventos]}


@router.post("/esocial/eventos/{id}/retorno")
def retorno_esocial(id: int, dados: RetornoIn, ctx: Contexto = Depends(perm("RH_ESOCIAL", "transmitir")),
                    db: Session = Depends(get_db)):
    e = esocial.registrar_retorno(db, _ev(db, id, ctx), dados.codigo, dados.mensagem, dados.recibo)
    db.commit()
    return serial(e, "retornos")


@router.post("/esocial/eventos/{id}/retificar", status_code=201)
def retificar_esocial(id: int, ctx: Contexto = Depends(perm("RH_ESOCIAL", "retificar")), db: Session = Depends(get_db)):
    e = esocial.retificar(db, _ev(db, id, ctx))
    db.commit()
    return serial(e, "retornos")


@router.post("/esocial/eventos/{id}/excluir", status_code=201)
def excluir_esocial(id: int, ctx: Contexto = Depends(perm("RH_ESOCIAL", "retificar")), db: Session = Depends(get_db)):
    e = esocial.excluir(db, _ev(db, id, ctx))
    db.commit()
    return serial(e, "retornos")


# ---- SST e medicina (ERP-0216) ----------------------------------------------------------------

class RiscoIn(BaseModel):
    agente: str = Field(min_length=2, max_length=80)
    exposicao: str = Field(min_length=2, max_length=80)
    epi: str | None = Field(default=None, max_length=80)
    medida_controle: str = Field(min_length=3, max_length=200)


class ExameIn(BaseModel):
    funcionario_id: int
    tipo_exame: Literal[tuple(desenvolvimento.TIPOS_EXAME)]  # type: ignore[valid-type]
    numero_aso: str = Field(min_length=1, max_length=20)
    data_exame: date
    medico_nome: str = Field(min_length=3, max_length=120)
    medico_crm: str = Field(min_length=5, max_length=15)
    resultado: Literal["APTO", "APTO_RESTRICAO", "INAPTO"]
    riscos_ocupacionais: str | None = None
    epi_entregue: str | None = None
    evento_sst: str | None = Field(default=None, max_length=80)
    riscos: list[RiscoIn] = []


def _ex(db: Session, id: int, ctx) -> ExameOcupacional:
    return do_escopo(db.get(ExameOcupacional, id), ctx, "Exame não encontrado")


@router.get("/sst/exames")
def listar_exames(funcionario_id: int | None = None, ctx: Contexto = Depends(perm("RH_SST", "consultar")),
                  db: Session = Depends(get_db)):
    stmt = select(ExameOcupacional).where(ExameOcupacional.filial_id.in_(ctx.filiais_ids)).order_by(
        ExameOcupacional.data_exame.desc())
    if funcionario_id:
        stmt = stmt.where(ExameOcupacional.funcionario_id == funcionario_id)
    return [_nome(db, serial(e, "riscos")) for e in db.scalars(stmt)]


@router.get("/sst/exames/{id}")
def obter_exame(id: int, ctx: Contexto = Depends(perm("RH_SST", "consultar")), db: Session = Depends(get_db)):
    return _nome(db, serial(_ex(db, id, ctx), "riscos"))


@router.post("/sst/exames", status_code=201)
def criar_exame(dados: ExameIn, ctx: Contexto = Depends(perm("RH_SST", "incluir")), db: Session = Depends(get_db)):
    e = desenvolvimento.salvar_exame(db, funcionario_do_escopo(db, dados.funcionario_id, ctx), dados)
    db.commit()
    return _nome(db, serial(e, "riscos"))


@router.put("/sst/exames/{id}")
def alterar_exame(id: int, dados: ExameIn, ctx: Contexto = Depends(perm("RH_SST", "alterar")),
                  db: Session = Depends(get_db)):
    e = _ex(db, id, ctx)
    if e.funcionario_id != dados.funcionario_id:
        raise RegraNegocio("O exame não pode mudar de funcionário")
    e = desenvolvimento.salvar_exame(db, funcionario_do_escopo(db, dados.funcionario_id, ctx), dados, e)
    db.commit()
    return _nome(db, serial(e, "riscos"))


@router.post("/sst/exames/{id}/cancelar")
def cancelar_exame(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("RH_SST", "excluir")),
                   db: Session = Depends(get_db)):
    e = desenvolvimento.cancelar_exame(db, _ex(db, id, ctx), dados.motivo)
    db.commit()
    return _nome(db, serial(e, "riscos"))


# ---- treinamentos (ERP-0217) ------------------------------------------------------------------

class TreinamentoIn(BaseModel):
    curso: str = Field(min_length=3, max_length=120)
    norma: str | None = Field(default=None, max_length=20)
    fornecedor_id: int | None = None
    instrutor: str | None = Field(default=None, max_length=120)
    data_inicio: date
    data_fim: date
    carga_horaria: Decimal = Field(gt=0, le=10000)
    validade_meses: int | None = Field(default=None, ge=1, le=120)
    nota_minima: Decimal = Field(default=Decimal(7), ge=0, le=10)
    frequencia_minima: Decimal = Field(default=Decimal(75), gt=0, le=100)
    custo: Decimal = Field(default=Decimal(0), ge=0)


class PresencaIn(BaseModel):
    funcionario_id: int
    data: date
    status: Literal["PRESENTE", "AUSENTE", "JUSTIFICADO"]
    nota: Decimal | None = Field(default=None, ge=0, le=10)


class PresencasIn(BaseModel):
    presencas: list[PresencaIn]


class ConcluirIn(BaseModel):
    resultado_avaliacao: str | None = None


def _tr(db: Session, id: int, ctx) -> Treinamento:
    return do_escopo(db.get(Treinamento, id), ctx, "Treinamento não encontrado")


def _tr_out(db: Session, t: Treinamento) -> dict:
    d = serial(t, "presencas", "resultados")
    for r in d["resultados"]:
        r["nome"] = db.get(Funcionario, r["funcionario_id"]).nome
    d["participantes"] = len({p["funcionario_id"] for p in d["presencas"]})
    return d


@router.get("/treinamentos")
def listar_treinamentos(ctx: Contexto = Depends(perm("RH_TREINAMENTOS", "consultar")), db: Session = Depends(get_db)):
    return [_tr_out(db, t) for t in db.scalars(select(Treinamento).where(Treinamento.filial_id.in_(ctx.filiais_ids))
                                                .order_by(Treinamento.data_inicio.desc()))]


@router.get("/treinamentos/{id}")
def obter_treinamento(id: int, ctx: Contexto = Depends(perm("RH_TREINAMENTOS", "consultar")),
                      db: Session = Depends(get_db)):
    return _tr_out(db, _tr(db, id, ctx))


@router.post("/treinamentos", status_code=201)
def criar_treinamento(dados: TreinamentoIn, ctx: Contexto = Depends(perm("RH_TREINAMENTOS", "incluir")),
                      db: Session = Depends(get_db)):
    t = desenvolvimento.salvar_treinamento(db, ctx.exigir_filial().id, dados)
    db.commit()
    return _tr_out(db, t)


@router.put("/treinamentos/{id}")
def alterar_treinamento(id: int, dados: TreinamentoIn, ctx: Contexto = Depends(perm("RH_TREINAMENTOS", "alterar")),
                        db: Session = Depends(get_db)):
    t = desenvolvimento.salvar_treinamento(db, ctx.exigir_filial().id, dados, _tr(db, id, ctx))
    db.commit()
    return _tr_out(db, t)


@router.put("/treinamentos/{id}/presencas")
def registrar_presencas(id: int, dados: PresencasIn, ctx: Contexto = Depends(perm("RH_TREINAMENTOS", "alterar")),
                        db: Session = Depends(get_db)):
    t = desenvolvimento.registrar_presencas(db, _tr(db, id, ctx), dados.presencas, ctx.filiais_ids)
    db.commit()
    return _tr_out(db, t)


@router.post("/treinamentos/{id}/concluir")
def concluir_treinamento(id: int, dados: ConcluirIn, ctx: Contexto = Depends(perm("RH_TREINAMENTOS", "concluir")),
                         db: Session = Depends(get_db)):
    t = desenvolvimento.concluir_treinamento(db, _tr(db, id, ctx), dados.resultado_avaliacao)
    db.commit()
    return _tr_out(db, t)


@router.post("/treinamentos/{id}/cancelar")
def cancelar_treinamento(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("RH_TREINAMENTOS", "cancelar")),
                         db: Session = Depends(get_db)):
    t = desenvolvimento.cancelar_treinamento(db, _tr(db, id, ctx), dados.motivo)
    db.commit()
    return _tr_out(db, t)


# ---- avaliação de desempenho (ERP-0218) -------------------------------------------------------

class CompetenciaIn(BaseModel):
    item: str = Field(min_length=2, max_length=120)
    peso: Decimal = Field(gt=0, le=100)
    nota: Decimal = Field(ge=0, le=10)
    evidencia: str | None = Field(default=None, max_length=200)


class AvaliacaoIn(BaseModel):
    ciclo: str = Field(min_length=2, max_length=20)
    funcionario_id: int
    gestor_avaliador: str = Field(min_length=3, max_length=120)
    metas: str = Field(min_length=5)
    prazo_metas: date
    feedback: str = Field(default="", max_length=4000)
    plano_desenvolvimento: str | None = None
    competencias: list[CompetenciaIn] = []


def _av(db: Session, id: int, ctx) -> AvaliacaoDesempenho:
    return do_escopo(db.get(AvaliacaoDesempenho, id), ctx, "Avaliação não encontrada")


@router.get("/avaliacoes")
def listar_avaliacoes(ciclo: str | None = None, ctx: Contexto = Depends(perm("RH_DESEMPENHO", "consultar")),
                      db: Session = Depends(get_db)):
    stmt = select(AvaliacaoDesempenho).where(AvaliacaoDesempenho.filial_id.in_(ctx.filiais_ids)).order_by(
        AvaliacaoDesempenho.id.desc())
    if ciclo:
        stmt = stmt.where(AvaliacaoDesempenho.ciclo == ciclo)
    return [_nome(db, serial(a, "competencias")) for a in db.scalars(stmt)]


@router.get("/avaliacoes/{id}")
def obter_avaliacao(id: int, ctx: Contexto = Depends(perm("RH_DESEMPENHO", "consultar")), db: Session = Depends(get_db)):
    return _nome(db, serial(_av(db, id, ctx), "competencias"))


@router.post("/avaliacoes", status_code=201)
def criar_avaliacao(dados: AvaliacaoIn, ctx: Contexto = Depends(perm("RH_DESEMPENHO", "incluir")),
                    db: Session = Depends(get_db)):
    a = desenvolvimento.salvar_avaliacao(db, ctx, funcionario_do_escopo(db, dados.funcionario_id, ctx, ativo=True), dados)
    db.commit()
    return _nome(db, serial(a, "competencias"))


@router.put("/avaliacoes/{id}")
def alterar_avaliacao(id: int, dados: AvaliacaoIn, ctx: Contexto = Depends(perm("RH_DESEMPENHO", "alterar")),
                      db: Session = Depends(get_db)):
    a = _av(db, id, ctx)
    if a.funcionario_id != dados.funcionario_id:
        raise RegraNegocio("A avaliação não pode mudar de funcionário")
    a = desenvolvimento.salvar_avaliacao(db, ctx, funcionario_do_escopo(db, dados.funcionario_id, ctx), dados, a)
    db.commit()
    return _nome(db, serial(a, "competencias"))


@router.post("/avaliacoes/{id}/concluir")
def concluir_avaliacao(id: int, ctx: Contexto = Depends(perm("RH_DESEMPENHO", "concluir")),
                       db: Session = Depends(get_db)):
    a = desenvolvimento.concluir_avaliacao(db, _av(db, id, ctx))
    db.commit()
    return _nome(db, serial(a, "competencias"))


@router.post("/avaliacoes/{id}/cancelar")
def cancelar_avaliacao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("RH_DESEMPENHO", "cancelar")),
                       db: Session = Depends(get_db)):
    a = _av(db, id, ctx)
    if a.status in ("CIENTE", "CANCELADA"):
        raise RegraNegocio("Avaliação com ciência ou cancelada não pode ser cancelada")
    a.status, a.feedback = "CANCELADA", f"{a.feedback}\nCancelada: {dados.motivo.strip()}"
    db.commit()
    return _nome(db, serial(a, "competencias"))


# ---- portal do colaborador (ERP-0219) e atendimento do RH ---------------------------------------

class SolicitacaoIn(BaseModel):
    tipo: Literal[tuple(portal.TIPOS_SOLICITACAO)]  # type: ignore[valid-type]
    descricao: str = Field(min_length=5, max_length=2000)
    dados: dict | None = None


class AtenderIn(BaseModel):
    aprovar: bool
    resposta: str = Field(min_length=5, max_length=2000)


class ComunicadoIn(BaseModel):
    titulo: str = Field(min_length=3, max_length=120)
    texto: str = Field(min_length=5)
    publicado_em: date
    expira_em: date | None = None
    filial_id: int | None = None


@router.get("/portal/me")
def portal_me(ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")), db: Session = Depends(get_db)):
    return portal.meu_resumo(db, ctx)


@router.get("/portal/holerites/{id}")
def portal_holerite(id: int, ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")), db: Session = Depends(get_db)):
    f = portal.meu_funcionario(db, ctx)
    h = next((x for x in portal.holerites_disponiveis(db, f) if x.id == id), None)
    if h is None:
        raise HTTPException(404, "Recibo não encontrado")
    return {**serial(h, "itens"), "funcionario_nome": f.nome, "matricula": f.matricula}


@router.post("/portal/solicitacoes", status_code=201)
def portal_solicitar(dados: SolicitacaoIn, ctx: Contexto = Depends(perm("RH_PORTAL", "incluir")),
                     db: Session = Depends(get_db)):
    s = portal.abrir_solicitacao(db, ctx, dados)
    db.commit()
    return portal.solicitacao_out(s)


@router.post("/portal/solicitacoes/{id}/cancelar")
def portal_cancelar(id: int, ctx: Contexto = Depends(perm("RH_PORTAL", "incluir")), db: Session = Depends(get_db)):
    s = db.get(SolicitacaoColaborador, id)
    if s is None:
        raise HTTPException(404, "Solicitação não encontrada")
    s = portal.cancelar_solicitacao(db, ctx, s)
    db.commit()
    return portal.solicitacao_out(s)


@router.post("/portal/avaliacoes/{id}/ciencia")
def portal_ciencia(id: int, ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")), db: Session = Depends(get_db)):
    f = portal.meu_funcionario(db, ctx)
    a = db.get(AvaliacaoDesempenho, id)
    if a is None or a.funcionario_id != f.id:
        raise HTTPException(404, "Avaliação não encontrada")
    desenvolvimento.dar_ciencia(db, a)
    db.commit()
    return _nome(db, serial(a, "competencias"))


@router.get("/solicitacoes")
def listar_solicitacoes(estado: str | None = None, ctx: Contexto = Depends(perm("RH_ATENDIMENTO", "consultar")),
                        db: Session = Depends(get_db)):
    stmt = select(SolicitacaoColaborador).where(SolicitacaoColaborador.filial_id.in_(ctx.filiais_ids)).order_by(
        SolicitacaoColaborador.id.desc())
    if estado:
        stmt = stmt.where(SolicitacaoColaborador.estado == estado)
    return [_nome(db, portal.solicitacao_out(s)) for s in db.scalars(stmt)]


@router.post("/solicitacoes/{id}/atender")
def atender_solicitacao(id: int, dados: AtenderIn, ctx: Contexto = Depends(perm("RH_ATENDIMENTO", "atender")),
                        db: Session = Depends(get_db)):
    s = do_escopo(db.get(SolicitacaoColaborador, id), ctx, "Solicitação não encontrada")
    s = portal.atender(db, ctx, s, dados.aprovar, dados.resposta)
    db.commit()
    return _nome(db, portal.solicitacao_out(s))


@router.get("/comunicados")
def listar_comunicados(ctx: Contexto = Depends(perm("RH_ATENDIMENTO", "consultar")), db: Session = Depends(get_db)):
    return [serial(c) for c in db.scalars(select(Comunicado).where(Comunicado.coligada_id == ctx.coligada.id)
                                          .order_by(Comunicado.publicado_em.desc()))]


def _comunicado(db: Session, dados: ComunicadoIn, ctx, c: Comunicado | None) -> Comunicado:
    if dados.expira_em and dados.expira_em < dados.publicado_em:
        raise RegraNegocio("Expiração anterior à publicação")
    if dados.filial_id and dados.filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise RegraNegocio("Filial fora do seu acesso")
    if c is None:
        c = Comunicado(coligada_id=ctx.coligada.id, autor_id=ctx.usuario.id)
        db.add(c)
    for campo, valor in dados.model_dump().items():
        setattr(c, campo, valor)
    db.flush()
    return c


@router.post("/comunicados", status_code=201)
def criar_comunicado(dados: ComunicadoIn, ctx: Contexto = Depends(perm("RH_ATENDIMENTO", "incluir")),
                     db: Session = Depends(get_db)):
    c = _comunicado(db, dados, ctx, None)
    db.commit()
    return serial(c)


@router.put("/comunicados/{id}")
def alterar_comunicado(id: int, dados: ComunicadoIn, ctx: Contexto = Depends(perm("RH_ATENDIMENTO", "incluir")),
                       db: Session = Depends(get_db)):
    c = db.get(Comunicado, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Comunicado não encontrado")
    c = _comunicado(db, dados, ctx, c)
    db.commit()
    return serial(c)


@router.get("/holerites/{id}")
def obter_holerite(id: int, ctx: Contexto = Depends(perm("RH_FOLHA", "consultar")), db: Session = Depends(get_db)):
    h = db.get(Holerite, id)
    f = db.get(Funcionario, h.funcionario_id) if h else None
    if h is None or f.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Recibo não encontrado")
    return {**serial(h, "itens"), "funcionario_nome": f.nome, "matricula": f.matricula}
