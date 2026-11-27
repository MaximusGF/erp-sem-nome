"""V10 AUT-027 — sequência de produção por centro e impedimento registrado pelo operador.

`propor` ordena as operações abertas do centro por: (1) sem impedimento e com material reservado primeiro; (2) grupos de
mesmo setup (mesmo produto) adjacentes, o grupo na ordem do seu prazo mais cedo; (3) prazo da OP (EDD). OP sem material
ou com impedimento aberto vai para o fim com o motivo. As datas somam setup (zero quando o anterior é do mesmo
produto) e ciclo sobre a capacidade diária do centro. `aceitar` grava a sequência (substitui a anterior) e publica o
evento `production_sequence_accepted`.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio
from app.modules.core.models import Filial
from app.modules.producao import engenharia, execucao
from app.modules.producao.models import (
    OP_EXECUCAO, OP_ABERTAS, CentroTrabalho, ImpedimentoOperacao, OrdemOperacao, OrdemProducao, Roteiro, SequenciaCentro,
)


def _centro(db: Session, filial: Filial, id_: int) -> CentroTrabalho:
    c = db.get(CentroTrabalho, id_)
    if c is None or c.filial_id != filial.id:
        raise RegraNegocio("Centro de trabalho não encontrado nesta filial")
    return c


def abrir_impedimento(db: Session, filial: Filial, dados, usuario_id: int) -> ImpedimentoOperacao:
    o = db.get(OrdemOperacao, dados.operacao_id)
    op = db.get(OrdemProducao, o.ordem_id) if o else None
    if o is None or op is None or op.filial_id != filial.id:
        raise RegraNegocio("Operação não encontrada nesta filial")
    if o.status == "CONCLUIDA":
        raise RegraNegocio("Operação já concluída")
    if db.scalar(select(ImpedimentoOperacao.id).where(ImpedimentoOperacao.operacao_id == o.id,
                                                      ImpedimentoOperacao.resolvido_em.is_(None))):
        raise RegraNegocio("A operação já tem um impedimento aberto")
    i = ImpedimentoOperacao(filial_id=filial.id, operacao_id=o.id, ordem_id=op.id, tipo=dados.tipo,
                            descricao=dados.descricao, aberto_por=usuario_id)
    db.add(i)
    db.flush()
    from app.modules.producao.service import evento
    evento(db, "ORDEM", op.id, "Impedimento", f"Operação {o.sequencia}: {dados.tipo.lower()} — {dados.descricao}",
           filial_id=filial.id, usuario_id=usuario_id)
    return i


def resolver_impedimento(db: Session, filial: Filial, id_: int, usuario_id: int) -> ImpedimentoOperacao:
    i = db.get(ImpedimentoOperacao, id_)
    if i is None or i.filial_id != filial.id:
        raise RegraNegocio("Impedimento não encontrado")
    if i.resolvido_em:
        raise RegraNegocio("Impedimento já resolvido")
    i.resolvido_em, i.resolvido_por = datetime.now(), usuario_id
    db.flush()
    return i


def _material_ok(db: Session, op: OrdemProducao) -> bool:
    saldo = execucao.saldo_reservado(db, op)
    for c in op.componentes:
        falta = Decimal(c.quantidade_prevista) - Decimal(c.quantidade_consumida)
        if falta > 0 and saldo.get(c.produto_id, ZERO) < falta:
            return False
    return True


def _horas(db: Session, coligada_id: int, op: OrdemProducao, o: OrdemOperacao, mesmo_setup: bool) -> Decimal:
    r = db.get(Roteiro, op.roteiro_id) if op.roteiro_id else None
    ro = next((x for x in (r.operacoes if r else []) if x.sequencia == o.sequencia), None)
    if ro is None:
        return Decimal(o.horas_previstas or 0)
    ref = Decimal(r.quantidade_referencia or 1) or Decimal(1)
    return (ZERO if mesmo_setup else Decimal(ro.tempo_setup)) + Decimal(ro.tempo_ciclo) * Decimal(op.quantidade) / ref


def propor(db: Session, filial: Filial, centro_id: int, hoje: date | None = None) -> dict:
    c = _centro(db, filial, centro_id)
    hoje = hoje or date.today()
    linhas = []
    for op, o in db.execute(select(OrdemProducao, OrdemOperacao).join(OrdemOperacao, OrdemOperacao.ordem_id == OrdemProducao.id)
                            .where(OrdemProducao.filial_id == filial.id, OrdemProducao.status.in_(OP_EXECUCAO + ("SUSPENSA",)),
                                   OrdemOperacao.centro_trabalho_id == c.id, OrdemOperacao.status != "CONCLUIDA")):
        imp = db.scalar(select(ImpedimentoOperacao).where(ImpedimentoOperacao.operacao_id == o.id,
                                                          ImpedimentoOperacao.resolvido_em.is_(None)))
        motivo = None
        if imp is not None:
            motivo = f"Impedimento: {imp.descricao}"
        elif op.status == "SUSPENSA":
            motivo = "OP suspensa por inspeção reprovada"
        elif not _material_ok(db, op):
            motivo = "Material não disponível (reserva incompleta)"
        linhas.append({"op": op, "o": o, "motivo": motivo, "imp": imp.id if imp is not None else None})
    prazo_grupo: dict[int, date] = {}
    for l in linhas:
        if l["motivo"] is None:
            p = l["op"].produto_id
            prazo_grupo[p] = min(prazo_grupo.get(p, l["op"].data_fim_prevista), l["op"].data_fim_prevista)
    linhas.sort(key=lambda l: (l["motivo"] is not None, prazo_grupo.get(l["op"].produto_id, date.max) if l["motivo"] is None
                               else date.max, l["op"].produto_id, l["op"].data_fim_prevista, l["op"].id, l["o"].sequencia))
    cap = engenharia.capacidade_diaria(c) or Decimal(1)
    cursor, anterior, itens = datetime.combine(hoje, datetime.min.time()), None, []
    for pos, l in enumerate(linhas, start=1):
        op, o = l["op"], l["o"]
        horas = _horas(db, filial.coligada_id, op, o, anterior == op.produto_id)
        dias = (horas / cap) if cap else ZERO
        inicio, fim = cursor, cursor + timedelta(days=float(dias))
        if l["motivo"] is None:
            cursor, anterior = fim, op.produto_id
        itens.append({"posicao": pos, "ordem_id": op.id, "ordem_numero": op.numero, "operacao_id": o.id,
                      "sequencia": o.sequencia, "produto_id": op.produto_id, "prazo": op.data_fim_prevista.isoformat(),
                      "horas": round(float(horas), 2), "inicio": inicio.date().isoformat() if l["motivo"] is None else None,
                      "fim": fim.date().isoformat() if l["motivo"] is None else None, "motivo": l["motivo"],
                      "setup_agrupado": l["motivo"] is None and anterior == op.produto_id and pos > 1,
                      "impedimento_id": l["imp"]})
    return {"centro_id": c.id, "centro": c.codigo, "itens": itens}


def aceitar(db: Session, filial: Filial, centro_id: int, usuario_id: int) -> SequenciaCentro:
    proposta = propor(db, filial, centro_id)
    if not proposta["itens"]:
        raise RegraNegocio("Não há operações abertas neste centro para sequenciar")
    for s in db.scalars(select(SequenciaCentro).where(SequenciaCentro.centro_trabalho_id == centro_id,
                                                      SequenciaCentro.status == "ACEITA")):
        s.status = "SUBSTITUIDA"
    seq = SequenciaCentro(filial_id=filial.id, centro_trabalho_id=centro_id, status="ACEITA", itens=proposta["itens"],
                          aceita_por=usuario_id)
    db.add(seq)
    db.flush()
    from app.modules.integracoes.dominio import publicar_evento
    publicar_evento(db, "production_sequence_accepted", "production_sequence", seq.id, 1, coligada_id=filial.coligada_id,
                    filial_id=filial.id, dados={"centro": proposta["centro"], "operacoes": len(proposta["itens"])})
    return seq
