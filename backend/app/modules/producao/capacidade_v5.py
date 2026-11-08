"""Capacidade planejada (v5 IJPN-17-03): não prometer prazo sem considerar manutenção e folgas.

A capacidade do centro de trabalho no período usa o **calendário corporativo** da filial (feriados e expediente) e
desconta as **ordens de manutenção** abertas/planejadas dos equipamentos vinculados ao centro (horas sobrepostas ao
expediente, por recurso). O MPS e a consulta de capacidade usam esta conta.
"""
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import ForeignKey, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio, q
from app.database import Base, get_db
from app.modules.seguranca.service import Contexto, perm


class CentroEquipamento(Base):
    __tablename__ = "prd_centro_equipamentos"
    __table_args__ = (UniqueConstraint("centro_trabalho_id", "equipamento_id", name="uq_centro_equipamento"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    centro_trabalho_id: Mapped[int] = mapped_column(ForeignKey("prd_centros_trabalho.id"), index=True)
    equipamento_id: Mapped[int] = mapped_column(ForeignKey("man_equipamentos.id"), index=True)


def _dia_util(db: Session, c, dia: date) -> bool:
    if str(dia.isoweekday()) not in c.dias_semana:
        return False
    try:
        from app.modules.corporativo.service import eh_dia_util
        return eh_dia_util(db, c.filial_id, dia) or dia.isoweekday() in (6, 7)  # sábado/domingo seguem os dias do centro
    except Exception:  # noqa: BLE001 — sem calendário: só os dias da semana do centro
        return True


def horas_manutencao(db: Session, c, inicio: date, dias: int) -> Decimal:
    from app.modules.manutencao.models import OrdemManutencao
    equipamentos = list(db.scalars(select(CentroEquipamento.equipamento_id).where(CentroEquipamento.centro_trabalho_id == c.id)))
    if not equipamentos:
        return Decimal(0)
    janela_ini = datetime.combine(inicio, time.min)
    janela_fim = datetime.combine(inicio + timedelta(days=dias), time.min)
    total = Decimal(0)
    for o in db.scalars(select(OrdemManutencao).where(
            OrdemManutencao.equipamento_id.in_(equipamentos), OrdemManutencao.status.in_(("ABERTA", "PLANEJADA", "EM_EXECUCAO")),
            OrdemManutencao.inicio_previsto < janela_fim, OrdemManutencao.fim_previsto > janela_ini)):
        ini, fim = max(o.inicio_previsto, janela_ini), min(o.fim_previsto, janela_fim)
        dia = ini.date()
        while dia <= fim.date():
            if _dia_util(db, c, dia):
                a = max(ini, datetime.combine(dia, time.min))
                b = min(fim, datetime.combine(dia + timedelta(days=1), time.min))
                horas = Decimal(str(max(0, (b - a).total_seconds()) / 3600))
                total += min(horas, Decimal(c.horas_dia))  # parada de um recurso no máximo o expediente do dia
            dia += timedelta(days=1)
    return total


def capacidade_planejada(db: Session, c, inicio: date, dias: int) -> dict:
    from app.modules.producao.engenharia import capacidade_diaria
    uteis = sum(1 for i in range(dias) if _dia_util(db, c, inicio + timedelta(days=i)))
    bruta = capacidade_diaria(c) * uteis
    manut = q(horas_manutencao(db, c, inicio, dias) * Decimal(c.eficiencia) / 100, 4)
    return {"dias_uteis": uteis, "capacidade_bruta": bruta, "horas_manutencao": manut, "capacidade_liquida": max(Decimal(0), bruta - manut)}


router = APIRouter(prefix="/producao", tags=["Produção — capacidade com manutenção (v5 17-03)"])


class EquipamentosIn(BaseModel):
    equipamentos: list[int] = []


def _centro(db, ctx, id):
    from app.modules.producao.models import CentroTrabalho
    c = db.get(CentroTrabalho, id)
    if c is None or c.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Centro de trabalho não encontrado")
    return c


@router.put("/centros-trabalho/{id}/equipamentos")
def vincular_equipamentos(id: int, dados: EquipamentosIn, ctx: Contexto = Depends(perm("PRD_CENTROS", "alterar")), db: Session = Depends(get_db)):
    from app.modules.manutencao.models import Equipamento
    c = _centro(db, ctx, id)
    for e in dados.equipamentos:
        eq = db.get(Equipamento, e)
        if eq is None or eq.filial_id != c.filial_id:
            raise RegraNegocio("Equipamento de outra filial ou inexistente")
    for v in db.scalars(select(CentroEquipamento).where(CentroEquipamento.centro_trabalho_id == c.id)):
        db.delete(v)
    db.flush()
    for e in set(dados.equipamentos):
        db.add(CentroEquipamento(centro_trabalho_id=c.id, equipamento_id=e))
    db.commit()
    return {"centro_trabalho_id": c.id, "equipamentos": sorted(set(dados.equipamentos))}


@router.get("/centros-trabalho/{id}/capacidade")
def capacidade(id: int, inicio: date, dias: int = 7, ctx: Contexto = Depends(perm("PRD_CENTROS", "consultar")), db: Session = Depends(get_db)):
    c = _centro(db, ctx, id)
    equipamentos = list(db.scalars(select(CentroEquipamento.equipamento_id).where(CentroEquipamento.centro_trabalho_id == c.id)))
    return {**capacidade_planejada(db, c, inicio, max(1, min(dias, 366))), "equipamentos": equipamentos}
