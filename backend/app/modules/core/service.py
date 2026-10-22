from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.core.models import Filial, SequenciaDocumento
from app.modules.seguranca.service import Contexto, get_ctx, get_filial  # noqa: F401 (reexportados)


def _proximo(db: Session, escopo: str) -> int:
    seq = db.scalar(select(SequenciaDocumento).where(SequenciaDocumento.escopo == escopo).with_for_update())
    if seq is None:
        seq = SequenciaDocumento(escopo=escopo, ultimo=0)
        db.add(seq)
    seq.ultimo += 1
    db.flush()
    return seq.ultimo


def proximo_numero(db: Session, filial_id: int, chave: str) -> int:
    """Reserva o próximo número da sequência da filial (lock de linha no PostgreSQL). Não faz commit."""
    return _proximo(db, f"F{filial_id}:{chave}")


def proximo_numero_coligada(db: Session, coligada_id: int, chave: str) -> int:
    return _proximo(db, f"C{coligada_id}:{chave}")


def coligada_da_filial(db: Session, filial_id: int) -> int:
    return db.get(Filial, filial_id).coligada_id
