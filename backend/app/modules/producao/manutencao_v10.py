"""V10-PROD-05 — parada por quebra na Produção avisa a Manutenção e interdita o centro até a OS ser concluída.

Parada de equipamento cadastrado (`equipamento_id`) com motivo QUEBRA e não planejada abre, uma única vez por
parada, a solicitação de manutenção ligada (reaproveita a que já estiver aberta para o mesmo equipamento). Enquanto a
solicitação estiver aberta/aprovada, ou a OS dela não estiver concluída, o centro de trabalho da parada não aceita
apontamento.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.models import Filial
from app.modules.manutencao.models import Equipamento, OrdemManutencao, SolicitacaoManutencao
from app.modules.manutencao.service import agora, equipamento_da_filial, evento as evento_man
from app.modules.core.service import proximo_numero
from app.modules.producao.models import Parada

ENCERRADAS = ("CANCELADA", "REJEITADA")


def avisar_manutencao(db: Session, filial: Filial, p: Parada, usuario_id: int) -> SolicitacaoManutencao | None:
    if p.solicitacao_manutencao_id or p.equipamento_id is None or p.motivo_parada != "QUEBRA" or p.planejada:
        return None
    e = equipamento_da_filial(db, p.equipamento_id, [filial.id])
    s = db.scalar(select(SolicitacaoManutencao).where(
        SolicitacaoManutencao.equipamento_id == e.id, SolicitacaoManutencao.status.in_(("ABERTA", "APROVADA")),
        SolicitacaoManutencao.ordem_id.is_(None)).limit(1))
    if s is None:
        s = SolicitacaoManutencao(
            filial_id=filial.id, numero=proximo_numero(db, filial.id, "MAN-SOL"), solicitante="Produção",
            solicitante_id=usuario_id, local=(e.localizacao or e.codigo)[:80], equipamento_id=e.id,
            descricao_defeito=f"Parada {p.numero} da Produção por falha do equipamento {e.codigo}"
                              + (f": {p.tratativa}" if p.tratativa else ""),
            impacto_operacao="PARADO", prioridade="ALTA", prazo_desejado=date.today(), data_abertura=agora(),
            status="ABERTA", parada_id=p.id)
        db.add(s)
        db.flush()
        evento_man(db, "SOLICITACAO", s.id, "Aberta", f"{e.codigo}: aberta pela parada {p.numero} da Produção",
                   filial.id, usuario_id)
        from app.modules.integracoes import fluxos
        fluxos.f14_manutencao(db, s)
    p.solicitacao_manutencao_id = s.id
    db.flush()
    return s


def interdicoes(db: Session, centro_id: int) -> list[str]:
    """Equipamentos do centro que seguem interditados (solicitação aberta ou OS ainda não concluída)."""
    res = []
    for p in db.scalars(select(Parada).where(
            Parada.centro_trabalho_id == centro_id, Parada.solicitacao_manutencao_id.is_not(None),
            Parada.status.in_(("ABERTA", "ENCERRADA", "TRATADA")))):
        s = db.get(SolicitacaoManutencao, p.solicitacao_manutencao_id)
        if s is None or s.status in ENCERRADAS:
            continue
        if s.ordem_id:
            o = db.get(OrdemManutencao, s.ordem_id)
            if o is not None and o.status in ("CONCLUIDA", "CANCELADA"):
                continue
        e = db.get(Equipamento, p.equipamento_id)
        res.append(f"{e.codigo} (solicitação {s.numero})" if e else f"solicitação {s.numero}")
    return sorted(set(res))


def exigir_centro_liberado(db: Session, centro_id: int) -> None:
    bloqueios = interdicoes(db, centro_id)
    if bloqueios:
        raise RegraNegocio("Centro de trabalho com equipamento interditado pela Manutenção: "
                           + ", ".join(bloqueios) + ". O apontamento volta quando a OS for concluída")
