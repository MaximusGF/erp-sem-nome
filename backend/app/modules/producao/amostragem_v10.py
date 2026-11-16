"""V10 AUT-029 / V10-PROD-03 — amostragem da inspeção por produto/criticidade, bloqueio do lote e série única.

* Plano de amostragem (`PlanoAmostragem`): por produto, com criticidade e % da quantidade da OP. Produto com plano
  ativo só aceita inspeção em processo com amostra mínima calculada; sem plano, nada muda.
* Inspeção reprovada bloqueia os lotes já entregues ao estoque por aquela OP, usando `estoque.wms.situacao_lote`
  (o mesmo serviço do bloqueio manual); a aprovação que devolve a OP libera só os lotes bloqueados por este motivo.
* Série do apontamento: única por produto entre apontamentos ativos.
"""
from __future__ import annotations

import math
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.producao.models import Apontamento, EntradaProducao, OrdemProducao, PlanoAmostragem

PERCENTUAL_PADRAO = {"BAIXA": 5, "MEDIA": 10, "ALTA": 25, "CRITICA": 100}
MARCA = "Inspeção em processo"


def plano_do_produto(db: Session, coligada_id: int, produto_id: int) -> PlanoAmostragem | None:
    return db.scalar(select(PlanoAmostragem).where(
        PlanoAmostragem.coligada_id == coligada_id, PlanoAmostragem.produto_id == produto_id,
        PlanoAmostragem.ativo.is_(True)))


def amostra_minima(plano: PlanoAmostragem, quantidade: Decimal) -> int:
    total = max(int(math.ceil(Decimal(quantidade))), 1)
    n = math.ceil(Decimal(quantidade) * Decimal(plano.percentual) / 100)
    return max(int(plano.minimo_amostra), min(int(n), total))


def salvar_plano(db: Session, coligada_id: int, dados) -> PlanoAmostragem:
    from app.modules.cadastros.models import Produto
    if db.get(Produto, dados.produto_id) is None:
        raise RegraNegocio("Produto não encontrado")
    plano = db.scalar(select(PlanoAmostragem).where(PlanoAmostragem.coligada_id == coligada_id,
                                                    PlanoAmostragem.produto_id == dados.produto_id))
    if plano is None:
        plano = PlanoAmostragem(coligada_id=coligada_id, produto_id=dados.produto_id)
        db.add(plano)
    plano.criticidade = dados.criticidade
    plano.percentual = (dados.percentual if dados.percentual is not None
                        else Decimal(PERCENTUAL_PADRAO[dados.criticidade]))
    plano.minimo_amostra, plano.ativo = dados.minimo_amostra, dados.ativo
    db.flush()
    return plano


def exigir_amostra(db: Session, op: OrdemProducao, amostra: int) -> None:
    from app.modules.core.models import Filial
    plano = plano_do_produto(db, db.get(Filial, op.filial_id).coligada_id, op.produto_id)
    if plano is None:
        return
    exigida = amostra_minima(plano, Decimal(op.quantidade))
    if amostra < exigida:
        raise RegraNegocio(f"Amostra insuficiente: produto de criticidade {plano.criticidade.lower()} exige ao menos "
                           f"{exigida} unidade(s) ({plano.percentual}% da OP {op.numero})")


def _lotes_da_op(db: Session, op: OrdemProducao):
    from app.modules.estoque.models_wms import Lote
    ids = set(db.scalars(select(EntradaProducao.lote_id).where(
        EntradaProducao.ordem_id == op.id, EntradaProducao.status == "ATIVA", EntradaProducao.lote_id.is_not(None))))
    return [db.get(Lote, i) for i in sorted(ids)]


def bloquear_lotes(db: Session, op: OrdemProducao, insp, usuario_id: int) -> list[str]:
    """Bloqueia (pelo serviço do estoque) os lotes liberados já entregues pela OP; devolve os números."""
    from app.modules.estoque import wms
    feitos = []
    for lote in _lotes_da_op(db, op):
        if lote.status == "LIBERADO":
            wms.situacao_lote(db, lote, "BLOQUEADO", f"{MARCA} {insp.numero} reprovada (OP {op.numero})", usuario_id)
            feitos.append(lote.numero)
    return feitos


def liberar_lotes(db: Session, op: OrdemProducao, usuario_id: int) -> None:
    from app.modules.estoque import wms
    for lote in _lotes_da_op(db, op):
        if lote.status == "BLOQUEADO" and (lote.motivo_bloqueio or "").startswith(MARCA):
            wms.situacao_lote(db, lote, "LIBERADO", None, usuario_id)


def validar_serie(db: Session, op: OrdemProducao, serie: str | None) -> str | None:
    serie = (serie or "").strip().upper() or None
    if serie is None:
        return None
    repetida = db.scalar(select(Apontamento.id).join(OrdemProducao, OrdemProducao.id == Apontamento.ordem_id).where(
        OrdemProducao.produto_id == op.produto_id, Apontamento.numero_serie == serie,
        Apontamento.status == "ATIVO").limit(1))
    if repetida:
        raise RegraNegocio(f"Série {serie} já apontada para este produto")
    return serie
