"""Rotas de escalas e jornadas, ponto eletrônico (marcações e ajustes), tratamento/apuração e banco de horas."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.folha import ponto
from app.modules.folha.models import Funcionario
from app.modules.folha.rh_comum import do_escopo, funcionario_do_escopo
from app.modules.folha.rh_models import ApuracaoPonto, BancoHoras, Escala, EscalaFuncionario, MarcacaoAjuste
from app.modules.folha.rh_router import serial
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/folha", tags=["RH / Ponto"])


# ---- escalas e jornadas (ERP-0204) -----------------------------------------------------------

class DiaIn(BaseModel):
    dia_semana: int = Field(ge=0, le=6)
    entrada: time
    saida: time
    intervalo_minutos: int = Field(default=0, ge=0, le=300)


class EscalaIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=10)
    descricao: str = Field(min_length=3, max_length=80)
    tipo_jornada: Literal["SEMANAL", "12X36", "PARCIAL"]
    carga_semanal: Decimal = Field(gt=0, le=44)
    turno_inicio: time
    turno_fim: time
    intervalo_minutos: int = Field(default=60, ge=0, le=300)
    trabalha_feriados: bool = False
    tolerancia_minutos: int = Field(default=5, ge=0, le=5)
    tolerancia_diaria: int = Field(default=10, ge=0, le=10)
    banco_horas: bool = False
    banco_validade_meses: int = Field(default=6, ge=1, le=12)
    data_base_ciclo: date | None = None
    ativa: bool = True
    dias: list[DiaIn] = []


class AtribuirIn(BaseModel):
    funcionario_id: int
    inicio: date


def _escala_out(db: Session, e: Escala) -> dict:
    d = serial(e, "dias")
    d["funcionarios"] = [{"funcionario_id": v.funcionario_id, "inicio": v.inicio, "fim": v.fim,
                          "nome": db.get(Funcionario, v.funcionario_id).nome}
                         for v in db.scalars(select(EscalaFuncionario).where(EscalaFuncionario.escala_id == e.id)
                                             .order_by(EscalaFuncionario.inicio.desc()))]
    return d


def _escala(db: Session, id: int) -> Escala:
    e = db.get(Escala, id)
    if e is None:
        raise HTTPException(404, "Escala não encontrada")
    return e


@router.get("/escalas")
def listar_escalas(ctx: Contexto = Depends(perm("RH_ESCALAS", "consultar")), db: Session = Depends(get_db)):
    return [_escala_out(db, e) for e in db.scalars(select(Escala).order_by(Escala.codigo))]


@router.get("/escalas/{id}")
def obter_escala(id: int, ctx: Contexto = Depends(perm("RH_ESCALAS", "consultar")), db: Session = Depends(get_db)):
    return _escala_out(db, _escala(db, id))


@router.post("/escalas", status_code=201)
def criar_escala(dados: EscalaIn, ctx: Contexto = Depends(perm("RH_ESCALAS", "incluir")), db: Session = Depends(get_db)):
    e = ponto.salvar_escala(db, dados)
    db.commit()
    return _escala_out(db, e)


@router.put("/escalas/{id}")
def alterar_escala(id: int, dados: EscalaIn, ctx: Contexto = Depends(perm("RH_ESCALAS", "alterar")),
                   db: Session = Depends(get_db)):
    e = _escala(db, id)
    if db.scalar(select(ApuracaoPonto.id).where(ApuracaoPonto.escala_id == id,
                                                ApuracaoPonto.status != "CALCULADA").limit(1)):
        raise RegraNegocio("Escala usada em apuração aprovada: crie uma nova escala e transfira os funcionários")
    e = ponto.salvar_escala(db, dados, e)
    db.commit()
    return _escala_out(db, e)


@router.post("/escalas/{id}/atribuir")
def atribuir_escala(id: int, dados: AtribuirIn, ctx: Contexto = Depends(perm("RH_ESCALAS", "alterar")),
                    db: Session = Depends(get_db)):
    e = _escala(db, id)
    ponto.atribuir_escala(db, funcionario_do_escopo(db, dados.funcionario_id, ctx, ativo=True), e, dados.inicio)
    db.commit()
    return _escala_out(db, e)


# ---- ponto eletrônico: marcações e ajustes (ERP-0205) --------------------------------------------

class AjusteIn(BaseModel):
    funcionario_id: int
    operacao: Literal["INCLUSAO", "DESCONSIDERACAO"]
    data_hora: datetime | None = None
    tipo: Literal["ENTRADA", "SAIDA"] = "ENTRADA"
    origem: Literal["MANUAL", "REP_P", "REP_A", "REP_C"] = "MANUAL"
    coletor: str | None = Field(default=None, max_length=30)
    marcacao_importada_id: int | None = None
    justificativa: str = Field(min_length=10)


class DecisaoAjusteIn(BaseModel):
    aprovar: bool


def _periodo(inicio: date | None, fim: date | None) -> tuple[date, date]:
    hoje = date.today()
    inicio = inicio or hoje.replace(day=1)
    fim = fim or hoje
    if fim < inicio or (fim - inicio).days > 62:
        raise RegraNegocio("Período inválido (máximo de 62 dias)")
    return inicio, fim


@router.get("/ponto/marcacoes")
def listar_marcacoes(funcionario_id: int, inicio: date | None = None, fim: date | None = None,
                     ctx: Contexto = Depends(perm("RH_PONTO", "consultar")), db: Session = Depends(get_db)):
    f = funcionario_do_escopo(db, funcionario_id, ctx)
    inicio, fim = _periodo(inicio, fim)
    return ponto.marcacoes(db, f.id, inicio, fim)


@router.get("/ponto/espelho")
def espelho(funcionario_id: int, inicio: date | None = None, fim: date | None = None,
            ctx: Contexto = Depends(perm("RH_PONTO", "consultar")), db: Session = Depends(get_db)):
    f = funcionario_do_escopo(db, funcionario_id, ctx)
    inicio, fim = _periodo(inicio, fim)
    return ponto.espelho(db, f, inicio, fim)


@router.get("/ponto/ajustes")
def listar_ajustes(status: str | None = None, funcionario_id: int | None = None,
                   ctx: Contexto = Depends(perm("RH_PONTO", "consultar")), db: Session = Depends(get_db)):
    stmt = select(MarcacaoAjuste).where(MarcacaoAjuste.filial_id.in_(ctx.filiais_ids)).order_by(MarcacaoAjuste.id.desc())
    if status:
        stmt = stmt.where(MarcacaoAjuste.status == status)
    if funcionario_id:
        stmt = stmt.where(MarcacaoAjuste.funcionario_id == funcionario_id)
    return [serial(a) for a in db.scalars(stmt.limit(500))]


def _ajuste(db: Session, id: int, ctx) -> MarcacaoAjuste:
    return do_escopo(db.get(MarcacaoAjuste, id), ctx, "Ajuste não encontrado")


@router.get("/ponto/ajustes/{id}")
def obter_ajuste(id: int, ctx: Contexto = Depends(perm("RH_PONTO", "consultar")), db: Session = Depends(get_db)):
    return serial(_ajuste(db, id, ctx))


@router.post("/ponto/ajustes", status_code=201)
def criar_ajuste(dados: AjusteIn, ctx: Contexto = Depends(perm("RH_PONTO", "incluir")), db: Session = Depends(get_db)):
    a = ponto.salvar_ajuste(db, ctx, funcionario_do_escopo(db, dados.funcionario_id, ctx), dados)
    db.commit()
    return serial(a)


@router.put("/ponto/ajustes/{id}")
def alterar_ajuste(id: int, dados: AjusteIn, ctx: Contexto = Depends(perm("RH_PONTO", "incluir")),
                   db: Session = Depends(get_db)):
    a = _ajuste(db, id, ctx)
    if a.funcionario_id != dados.funcionario_id:
        raise RegraNegocio("O ajuste não pode mudar de funcionário")
    a = ponto.salvar_ajuste(db, ctx, funcionario_do_escopo(db, dados.funcionario_id, ctx), dados, a)
    db.commit()
    return serial(a)


@router.post("/ponto/ajustes/{id}/decidir")
def decidir_ajuste(id: int, dados: DecisaoAjusteIn, ctx: Contexto = Depends(perm("RH_PONTO", "aprovar")),
                   db: Session = Depends(get_db)):
    a = ponto.decidir_ajuste(db, ctx, _ajuste(db, id, ctx), dados.aprovar)
    db.commit()
    return serial(a)


# ---- tratamento de ponto: apuração (ERP-0206) e banco de horas ------------------------------------

class ApurarIn(BaseModel):
    ano: int = Field(ge=2000, le=2100)
    mes: int = Field(ge=1, le=12)
    funcionario_id: int | None = None  # vazio = todos os funcionários com escala na filial


class JustificarIn(BaseModel):
    ocorrencia_id: int
    justificativa: str = Field(min_length=10)
    abonar: bool = False


def _ap(db: Session, id: int, ctx) -> ApuracaoPonto:
    return do_escopo(db.get(ApuracaoPonto, id), ctx, "Apuração não encontrada")


def _ap_out(db: Session, ap: ApuracaoPonto) -> dict:
    d = serial(ap, "ocorrencias")
    f = db.get(Funcionario, ap.funcionario_id)
    d["funcionario"], d["matricula"] = f.nome, f.matricula
    d["saldo_banco"] = float(ponto.saldo_banco(db, f.id))
    return d


@router.get("/ponto/apuracoes")
def listar_apuracoes(ano: int | None = None, mes: int | None = None,
                     ctx: Contexto = Depends(perm("RH_APURACAO", "consultar")), db: Session = Depends(get_db)):
    stmt = select(ApuracaoPonto).where(ApuracaoPonto.filial_id.in_(ctx.filiais_ids))
    if ano:
        stmt = stmt.where(ApuracaoPonto.ano == ano)
    if mes:
        stmt = stmt.where(ApuracaoPonto.mes == mes)
    return [_ap_out(db, ap) for ap in db.scalars(stmt.order_by(ApuracaoPonto.ano.desc(), ApuracaoPonto.mes.desc(),
                                                               ApuracaoPonto.funcionario_id))]


@router.get("/ponto/apuracoes/{id}")
def obter_apuracao(id: int, ctx: Contexto = Depends(perm("RH_APURACAO", "consultar")), db: Session = Depends(get_db)):
    return _ap_out(db, _ap(db, id, ctx))


@router.post("/ponto/apuracoes")
def apurar(dados: ApurarIn, ctx: Contexto = Depends(perm("RH_APURACAO", "calcular")), db: Session = Depends(get_db)):
    if dados.funcionario_id:
        funcs = [funcionario_do_escopo(db, dados.funcionario_id, ctx)]
    else:
        filial = ctx.exigir_filial()
        com_escala = select(EscalaFuncionario.funcionario_id)
        funcs = list(db.scalars(select(Funcionario).where(Funcionario.filial_id == filial.id,
                                                          Funcionario.id.in_(com_escala))))
        if not funcs:
            raise RegraNegocio("Nenhum funcionário com escala atribuída na filial")
    resultado = []
    for f in funcs:
        try:
            resultado.append(_ap_out(db, ponto.calcular_apuracao(db, f, dados.ano, dados.mes)))
        except RegraNegocio:
            if dados.funcionario_id:
                raise
    db.commit()
    return resultado


@router.post("/ponto/apuracoes/{id}/justificar")
def justificar(id: int, dados: JustificarIn, ctx: Contexto = Depends(perm("RH_APURACAO", "calcular")),
               db: Session = Depends(get_db)):
    ap = ponto.justificar(db, _ap(db, id, ctx), dados.ocorrencia_id, dados.justificativa, dados.abonar)
    db.commit()
    return _ap_out(db, ap)


@router.post("/ponto/apuracoes/{id}/aprovar")
def aprovar_apuracao(id: int, ctx: Contexto = Depends(perm("RH_APURACAO", "aprovar")), db: Session = Depends(get_db)):
    ap = ponto.aprovar(db, ctx, _ap(db, id, ctx))
    db.commit()
    return _ap_out(db, ap)


@router.post("/ponto/apuracoes/{id}/integrar")
def integrar_apuracao(id: int, ctx: Contexto = Depends(perm("RH_APURACAO", "integrar")), db: Session = Depends(get_db)):
    ap = ponto.integrar(db, _ap(db, id, ctx))
    db.commit()
    return _ap_out(db, ap)


@router.post("/ponto/apuracoes/{id}/reabrir")
def reabrir_apuracao(id: int, ctx: Contexto = Depends(perm("RH_APURACAO", "reabrir")), db: Session = Depends(get_db)):
    ap = ponto.reabrir(db, _ap(db, id, ctx))
    db.commit()
    return _ap_out(db, ap)


@router.get("/ponto/banco-horas")
def banco_horas(funcionario_id: int, ctx: Contexto = Depends(perm("RH_APURACAO", "consultar")),
                db: Session = Depends(get_db)):
    f = funcionario_do_escopo(db, funcionario_id, ctx)
    lancs = [serial(x) for x in db.scalars(select(BancoHoras).where(BancoHoras.funcionario_id == f.id)
                                           .order_by(BancoHoras.data, BancoHoras.id))]
    vencendo = [x for x in lancs if x["horas"] > 0 and x["validade"] and x["validade"] <= date.today() + timedelta(days=30)]
    return {"saldo": float(ponto.saldo_banco(db, f.id)), "lancamentos": lancs, "vencendo_30_dias": vencendo}
