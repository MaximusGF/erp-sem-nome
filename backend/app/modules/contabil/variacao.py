"""Decomposição da variação entre dois períodos (V10 AUT-055): quais contas, centros e documentos explicam o desvio.

Resultado é HIPÓTESE para revisão (sem texto de IA). Variação = movimento líquido (débitos - créditos) do período B
menos o do período A, por conta; dentro da conta, os maiores contribuintes por centro de custo e por lançamento
(documento de origem), com o percentual da variação da conta que cada grupo explica. Só entram lançamentos das
filiais que o usuário enxerga (e os sem filial); estornados ficam de fora."""
from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.contabil.models import CentroCusto, Lancamento, Partida, PlanoConta


def _movimento(db: Session, coligada_id: int, filiais: list[int], de: date, ate: date, sinal: int, acumulado: dict,
               docs: dict) -> None:
    st = (select(Partida, Lancamento).join(Lancamento, Lancamento.id == Partida.lancamento_id)
          .where(Lancamento.coligada_id == coligada_id, Lancamento.estornado.is_(False), Lancamento.data.between(de, ate),
                 (Lancamento.filial_id.is_(None)) | (Lancamento.filial_id.in_(filiais))))
    for p, l in db.execute(st):
        valor = (p.valor if p.tipo == "D" else -p.valor) * sinal
        acumulado[p.conta_id] += valor
        docs[(p.conta_id, l.id, p.centro_custo_id)] += valor


def decompor(db: Session, coligada_id: int, filiais: list[int], a_de: date, a_ate: date, b_de: date, b_ate: date,
             top: int = 3, conta_id: int | None = None) -> dict:
    if a_ate < a_de or b_ate < b_de:
        raise RegraNegocio("Período com data final anterior à inicial")
    if not 1 <= top <= 20:
        raise RegraNegocio("Informe de 1 a 20 maiores contribuintes")
    por_conta: dict[int, Decimal] = defaultdict(lambda: ZERO)
    docs: dict[tuple, Decimal] = defaultdict(lambda: ZERO)
    a_conta: dict[int, Decimal] = defaultdict(lambda: ZERO)
    _movimento(db, coligada_id, filiais, a_de, a_ate, 1, a_conta, defaultdict(lambda: ZERO))
    b_conta: dict[int, Decimal] = defaultdict(lambda: ZERO)
    _movimento(db, coligada_id, filiais, b_de, b_ate, 1, b_conta, defaultdict(lambda: ZERO))
    # contribuintes: B entra com sinal +, A com sinal -
    _movimento(db, coligada_id, filiais, b_de, b_ate, 1, por_conta, docs)
    _movimento(db, coligada_id, filiais, a_de, a_ate, -1, por_conta, docs)
    contas = {c.id: c for c in db.scalars(select(PlanoConta).where(PlanoConta.id.in_(set(a_conta) | set(b_conta) or {0})))}
    centros = {c.id: c for c in db.scalars(select(CentroCusto))}
    lancs = {l.id: l for l in db.scalars(select(Lancamento).where(Lancamento.id.in_({k[1] for k in docs} or {0})))}
    total = sum((b_conta[c] - a_conta[c] for c in set(a_conta) | set(b_conta)), ZERO)
    linhas = []
    for cid in sorted(set(a_conta) | set(b_conta)):
        if conta_id and cid != conta_id:
            continue
        var = q(b_conta[cid] - a_conta[cid])
        if var == 0:
            continue
        itens = [(k, v) for k, v in docs.items() if k[0] == cid and v != 0]
        itens.sort(key=lambda kv: -abs(kv[1]))
        no_sentido = [kv for kv in itens if (kv[1] > 0) == (var > 0)]  # empurram a variação; o resto compensa
        maiores = no_sentido[:top]
        compensacoes = [kv for kv in itens if (kv[1] > 0) != (var > 0)][:top]
        por_centro: dict[int | None, Decimal] = defaultdict(lambda: ZERO)
        for (c, _l, centro), v in itens:
            por_centro[centro] += v
        c_ord = sorted(por_centro.items(), key=lambda kv: -abs(kv[1]))[:top]
        conta = contas.get(cid)
        linhas.append({
            "conta_id": cid, "conta": conta.codigo if conta else None, "descricao": conta.descricao if conta else None,
            "periodo_a": q(a_conta[cid]), "periodo_b": q(b_conta[cid]), "variacao": var,
            "percentual_do_total": round(float(var / total * 100), 1) if total else None,
            "centros": [{"centro_custo_id": c, "centro": (centros[c].codigo if c in centros else "sem centro"),
                         "variacao": q(v)} for c, v in c_ord],
            "documentos": [{"lancamento_id": k[1], "numero": lancs[k[1]].numero, "data": lancs[k[1]].data,
                            "historico": lancs[k[1]].historico, "origem": lancs[k[1]].origem,
                            "origem_id": lancs[k[1]].origem_id, "contribuicao": q(v)} for k, v in maiores],
            "compensacoes": [{"lancamento_id": k[1], "numero": lancs[k[1]].numero, "historico": lancs[k[1]].historico,
                              "contribuicao": q(v)} for k, v in compensacoes],
            "percentual_explicado": round(float(sum((v for _k, v in maiores), ZERO) / var * 100), 1)})
    linhas.sort(key=lambda x: -abs(x["variacao"]))
    return {"hipotese": True, "aviso": "Decomposição automática para revisão: indica onde a variação se concentra, não a causa.",
            "periodo_a": {"de": a_de, "ate": a_ate}, "periodo_b": {"de": b_de, "ate": b_ate},
            "variacao_total": q(sum((l["variacao"] for l in linhas), ZERO)), "contas": linhas}
