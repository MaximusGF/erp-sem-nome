"""Pontos de contato do patrimônio com outros módulos (consultas de leitura, sem escrita).

As manutenções do próprio patrimônio (`pat_manutencoes`) ficam em `gestao`; aqui entram as de outros módulos:
as ordens do módulo de manutenção e facilities (`man_ordens`) do equipamento ligado ao bem.
"""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session


def uso_externo(db: Session, bem_id: int) -> str | None:
    """Motivo pelo qual o bem não pode ser apagado no estorno da aquisição (uso fora do patrimônio)."""
    from app.modules.manutencao.models import Equipamento
    codigo = db.scalar(select(Equipamento.codigo).where(Equipamento.bem_id == bem_id))
    return f"vinculado ao equipamento de manutenção {codigo}" if codigo else None


def manutencao_em_execucao(db: Session, bem_id: int) -> str | None:
    """OS do módulo de manutenção em execução no equipamento do bem (recusa baixa e manutenção paralela)."""
    from app.modules.manutencao.models import Equipamento, OrdemManutencao
    numero = db.scalar(select(OrdemManutencao.numero).join(
        Equipamento, Equipamento.id == OrdemManutencao.equipamento_id).where(
        Equipamento.bem_id == bem_id, OrdemManutencao.status == "EM_EXECUCAO"))
    return f"OS de manutenção {numero}" if numero else None


def proximas_manutencoes(db: Session, filiais: list[int], bem_ids: list[int], dias: int = 30) -> list[dict]:
    from app.modules.manutencao import service as manutencao
    from app.modules.manutencao.models import Equipamento
    ate = date.today() + timedelta(days=dias)
    out: list[dict] = []
    for bem_id in db.scalars(select(Equipamento.bem_id).where(Equipamento.filial_id.in_(filiais),
                                                              Equipamento.bem_id.in_(bem_ids or [0]))):
        out.extend(manutencao.ordens_do_bem(db, bem_id, somente_programadas=True, ate=ate))
    return out


def manutencoes_do_bem(db: Session, bem_id: int) -> list[dict]:
    from app.modules.manutencao import service as manutencao
    return manutencao.ordens_do_bem(db, bem_id)
