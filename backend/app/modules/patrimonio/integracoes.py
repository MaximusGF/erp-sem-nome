"""Pontos de contato do patrimônio com outros módulos (consultas de leitura, sem escrita).

As manutenções do próprio patrimônio (`pat_manutencoes`) ficam em `gestao`; aqui entram as de outros módulos.
"""
from sqlalchemy.orm import Session


def uso_externo(db: Session, bem_id: int) -> str | None:
    """Motivo pelo qual o bem não pode ser apagado no estorno da aquisição (uso fora do patrimônio)."""
    return None


def proximas_manutencoes(db: Session, filiais: list[int], bem_ids: list[int]) -> list[dict]:
    return []


def manutencoes_do_bem(db: Session, bem_id: int) -> list[dict]:
    return []
