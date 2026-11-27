"""V10 AUT-026 — MRP com formalizações liberadas como demanda, versão da ficha registrada e aviso de sobrecarga.

* `demanda_formalizacoes`: itens com produto das formalizações liberadas (LIBERADA/EM_SUPRIMENTOS) da filial, atendidos
  pela fábrica, entram como demanda na data de previsão da formalização (ou o fim do horizonte).
* `completar_recomendacoes`: cada recomendação FABRICAR guarda a ficha (id/versão) vigente na data de liberação e,
  pelo roteiro vigente, soma as horas por centro e compara com a capacidade líquida do período
  (`capacidade_planejada`): acima dela, a recomendação sai marcada em `aviso_capacidade`.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, q
from app.modules.producao import engenharia


def demanda_formalizacoes(db: Session, filial_id: int, base: date, fim: date) -> list[dict]:
    from app.modules.formalizacao.models import (
        EM_SUPRIMENTOS, FABRICA, LIBERADA, Formalizacao, FormalizacaoItem,
    )
    linhas = []
    st = (select(Formalizacao, FormalizacaoItem).join(FormalizacaoItem, FormalizacaoItem.formalizacao_id == Formalizacao.id)
          .where(Formalizacao.filial_id == filial_id, Formalizacao.estado.in_((LIBERADA, EM_SUPRIMENTOS)),
                 FormalizacaoItem.produto_id.is_not(None), FormalizacaoItem.origem_atendimento == FABRICA))
    for f, it in db.execute(st):
        linhas.append({"produto_id": it.produto_id, "quantidade": Decimal(it.quantidade),
                       "data": min(max(it.previsao_entrega or f.previsao_entrega or fim, base), fim),
                       "referencia": f"Formalização {f.numero}"})
    return linhas


def completar_recomendacoes(db: Session, coligada_id: int, mrp, base: date) -> None:
    from app.modules.producao.capacidade_v5 import capacidade_planejada
    from app.modules.producao.models import CentroTrabalho
    carga: dict[int, Decimal] = defaultdict(lambda: ZERO)
    janela: dict[int, tuple[date, date]] = {}
    por_centro: dict[int, list] = defaultdict(list)
    for r in mrp.recomendacoes:
        if r.origem != "FABRICAR":
            continue
        ficha = engenharia.ficha_vigente(db, coligada_id, r.produto_id, max(r.data_liberacao, base))
        if ficha is not None:
            r.ficha_id, r.ficha_versao = ficha.id, ficha.versao
        if r.status != "SUGERIDA":
            continue
        roteiro = engenharia.roteiro_vigente(db, coligada_id, r.produto_id, max(r.data_liberacao, base))
        if roteiro is None:
            continue
        ref = Decimal(roteiro.quantidade_referencia or 1) or Decimal(1)
        inicio = max(r.data_liberacao, base)
        fim = max(r.data_necessaria, inicio)
        for o in roteiro.operacoes:
            horas = Decimal(o.tempo_setup) + Decimal(o.tempo_ciclo) * Decimal(r.quantidade_sugerida) / ref
            carga[o.centro_trabalho_id] += horas
            a, b = janela.get(o.centro_trabalho_id, (inicio, fim))
            janela[o.centro_trabalho_id] = (min(a, inicio), max(b, fim))
            por_centro[o.centro_trabalho_id].append(r)
    for cid, horas in carga.items():
        c = db.get(CentroTrabalho, cid)
        a, b = janela[cid]
        cap = capacidade_planejada(db, c, a, (b - a).days + 1)["capacidade_liquida"]
        if horas > cap:
            msg = (f"Sobrecarga em {c.codigo}: {q(horas, 2)} h previstas para {q(cap, 2)} h de capacidade líquida "
                   f"({a:%d/%m} a {b:%d/%m})")[:250]
            for r in por_centro[cid]:
                r.aviso_capacidade = msg
    db.flush()
