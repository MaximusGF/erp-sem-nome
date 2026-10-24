from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.core.models import Filial, ReservaNumeracao, SequenciaDocumento
from app.modules.seguranca.service import Contexto, get_ctx, get_filial  # noqa: F401 (reexportados)


def reservas_vigentes(db: Session, escopo: str) -> list[ReservaNumeracao]:
    hoje = date.today()
    return [r for r in db.scalars(select(ReservaNumeracao).where(ReservaNumeracao.escopo == escopo,
                                                                ReservaNumeracao.cancelada.is_(False))
                                  .order_by(ReservaNumeracao.inicio))
            if r.expira_em is None or r.expira_em >= hoje]


def escopo_fisico(db: Session, escopo: str, data=None) -> str:
    """Sequência que reinicia por exercício (ERP-0010) numera em `escopo#AAAA` (ou `#AAAA-MM`), a partir de 1."""
    from datetime import date as _date

    from app.modules.core.models import SequenciaConfig
    cfg = db.scalar(select(SequenciaConfig).where(SequenciaConfig.escopo == escopo))
    if cfg is None or cfg.reinicio == "NUNCA":
        return escopo
    d = data or _date.today()
    return f"{escopo}#{d:%Y}" if cfg.reinicio == "ANUAL" else f"{escopo}#{d:%Y-%m}"


def _proximo(db: Session, escopo: str, data=None) -> int:
    fisico = escopo_fisico(db, escopo, data)
    seq = db.scalar(select(SequenciaDocumento).where(SequenciaDocumento.escopo == fisico).with_for_update())
    if seq is None:
        seq = SequenciaDocumento(escopo=fisico, ultimo=0)
        db.add(seq)
    seq.ultimo += 1
    reservas = reservas_vigentes(db, escopo) + (reservas_vigentes(db, fisico) if fisico != escopo else [])
    for r in sorted(reservas, key=lambda r: r.inicio):  # salta as faixas reservadas
        if r.inicio <= seq.ultimo <= r.fim:
            seq.ultimo = r.fim + 1
    db.flush()
    return seq.ultimo


def proximo_numero(db: Session, filial_id: int, chave: str) -> int:
    """Reserva o próximo número da sequência da filial (lock de linha no PostgreSQL). Não faz commit."""
    return _proximo(db, f"F{filial_id}:{chave}")


def proximo_numero_coligada(db: Session, coligada_id: int, chave: str) -> int:
    return _proximo(db, f"C{coligada_id}:{chave}")


def coligada_da_filial(db: Session, filial_id: int) -> int:
    return db.get(Filial, filial_id).coligada_id
