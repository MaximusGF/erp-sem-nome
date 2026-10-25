"""Utilitários comuns do ciclo de pessoas: escopo por filial, períodos e datas."""
from calendar import monthrange
from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, feriados_nacionais
from app.modules.folha.models import Ferias, Folha, Funcionario


def funcionario_do_escopo(db: Session, funcionario_id: int, ctx, ativo: bool = False) -> Funcionario:
    """Funcionário de uma filial permitida ao usuário (fora do escopo: 404)."""
    f = db.get(Funcionario, funcionario_id)
    if f is None or f.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Funcionário não encontrado nesta filial")
    if ativo and f.situacao != "ATIVO":
        raise RegraNegocio("Funcionário desligado")
    return f


def do_escopo(obj, ctx, mensagem: str = "Registro não encontrado"):
    if obj is None or getattr(obj, "filial_id", None) not in ctx.filiais_ids:
        raise HTTPException(404, mensagem)
    return obj


def somar_meses(d: date, meses: int) -> date:
    m = d.month - 1 + meses
    ano, mes = d.year + m // 12, m % 12 + 1
    return date(ano, mes, min(d.day, monthrange(ano, mes)[1]))


def idade_em(nascimento: date, data: date) -> int:
    return data.year - nascimento.year - ((data.month, data.day) < (nascimento.month, nascimento.day))


def dia_util_anterior(d: date) -> date:
    """Antecipa para o dia útil anterior (vencimento de guias: INSS, FGTS e DARF)."""
    feriados = feriados_nacionais(d.year)
    while d.weekday() >= 5 or d in feriados:
        d -= timedelta(days=1)
    return d


def sobrepoe(inicio_a: date, fim_a: date | None, inicio_b: date, fim_b: date | None) -> bool:
    fim_a = fim_a or date.max
    fim_b = fim_b or date.max
    return inicio_a <= fim_b and inicio_b <= fim_a


def folha_fechada(db: Session, filial_id: int, ano: int, mes: int, tipo: str = "MENSAL") -> bool:
    return bool(db.scalar(select(func.count()).select_from(Folha).where(
        Folha.filial_id == filial_id, Folha.ano == ano, Folha.mes == mes, Folha.tipo == tipo,
        Folha.status == "FECHADA")))


def ferias_no_periodo(db: Session, funcionario_id: int, inicio: date, fim: date) -> list[Ferias]:
    return [fe for fe in db.scalars(select(Ferias).where(Ferias.funcionario_id == funcionario_id,
                                                         Ferias.status == "CALCULADA"))
            if sobrepoe(fe.inicio_gozo, fe.inicio_gozo + timedelta(days=fe.dias - 1), inicio, fim)]


def motivo_valido(texto: str | None, campo: str = "Justificativa", minimo: int = 10) -> str:
    texto = (texto or "").strip()
    if len(texto) < minimo:
        raise RegraNegocio(f"{campo}: informe ao menos {minimo} caracteres")
    return texto
