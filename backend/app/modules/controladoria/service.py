"""Regras da controladoria. Sem commit; a rota confirma.

Realizado = títulos do Financeiro pagos/recebidos (baixas) no mês; comprometido = saldo em aberto dos títulos
emitidos no mês. Ambos por natureza financeira e centro de custo (rateio do título, quando houver).
"""
import json
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, ultimo_dia_mes
from app.modules.contabil import service as contabil
from app.modules.contabil.models import Lancamento, Partida, PlanoConta
from app.modules.contabil.service import PartidaDados
from app.modules.controladoria.models import (
    ExecucaoRateio, Indicador, ItemProposta, LinhaOrcamento, MetaIndicador, ProjetoCapex, PropostaOrcamentaria,
    RegraRateio, Remanejamento, VersaoOrcamento,
)

Chave = tuple[int, int | None, int]  # natureza, centro de custo, mês


def _competencia(texto: str) -> tuple[int, int]:
    try:
        a, m = (int(x) for x in texto.split("-"))
        date(a, m, 1)
        return a, m
    except (ValueError, TypeError):
        raise RegraNegocio("Competência no formato AAAA-MM") from None


# ---- realizado e comprometido -----------------------------------------------------------------

def _distribuir(titulo, valor: Decimal) -> list[tuple[int | None, Decimal]]:
    if titulo.rateios:
        return [(r.centro_custo_id, q(valor * r.percentual / 100)) for r in titulo.rateios]
    return [(titulo.centro_custo_id, valor)]


def realizado(db: Session, coligada_id: int, ano: int) -> tuple[dict[Chave, Decimal], dict[Chave, Decimal]]:
    from app.modules.core.models import Filial
    from app.modules.financeiro.models import Baixa, Titulo
    filiais = [f.id for f in db.scalars(select(Filial).where(Filial.coligada_id == coligada_id))]
    real: dict[Chave, Decimal] = defaultdict(lambda: ZERO)
    comp: dict[Chave, Decimal] = defaultdict(lambda: ZERO)
    for b, t in db.execute(select(Baixa, Titulo).join(Titulo, Titulo.id == Baixa.titulo_id).where(
            Titulo.filial_id.in_(filiais), Titulo.natureza_id.is_not(None), Baixa.estornada.is_(False),
            Baixa.data.between(date(ano, 1, 1), date(ano, 12, 31)), Titulo.adiantamento.is_(False))):
        for cc, v in _distribuir(t, b.valor):
            real[(t.natureza_id, cc, b.data.month)] += v
    for t in db.scalars(select(Titulo).where(
            Titulo.filial_id.in_(filiais), Titulo.natureza_id.is_not(None), Titulo.status.in_(("ABERTO", "PARCIAL")),
            Titulo.emissao.between(date(ano, 1, 1), date(ano, 12, 31)), Titulo.adiantamento.is_(False))):
        for cc, v in _distribuir(t, t.saldo):
            comp[(t.natureza_id, cc, t.emissao.month)] += v
    return real, comp


def _linhas(db: Session, versao: VersaoOrcamento) -> dict[Chave, LinhaOrcamento]:
    return {(l.natureza_id, l.centro_custo_id, l.mes): l for l in db.scalars(
        select(LinhaOrcamento).where(LinhaOrcamento.versao_id == versao.id))}


def acompanhamento(db: Session, versao: VersaoOrcamento) -> dict:
    from app.modules.cadastros.models import NaturezaFinanceira
    from app.modules.contabil.models import CentroCusto
    linhas = _linhas(db, versao)
    real, comp = realizado(db, versao.coligada_id, versao.ano)
    chaves = set(linhas) | {k for k in real if k[0] in {c[0] for c in linhas}} | \
        {k for k in comp if k[0] in {c[0] for c in linhas}}
    nat = {n.id: n for n in db.scalars(select(NaturezaFinanceira))}
    cc = {c.id: c for c in db.scalars(select(CentroCusto).where(CentroCusto.coligada_id == versao.coligada_id))}
    saida, tot = [], defaultdict(lambda: ZERO)
    for k in sorted(chaves, key=lambda x: (nat[x[0]].codigo, x[1] or 0, x[2])):
        orc = linhas[k].valor if k in linhas else ZERO
        r, c = q(real.get(k, ZERO)), q(comp.get(k, ZERO))
        disponivel = q(orc - r - c)
        saida.append({"natureza_id": k[0], "natureza": f"{nat[k[0]].codigo} {nat[k[0]].descricao}",
                      "centro_custo_id": k[1], "centro_custo": cc[k[1]].codigo if k[1] in cc else "—", "mes": k[2],
                      "orcado": orc, "realizado": r, "comprometido": c, "disponivel": disponivel,
                      "desvio": q(r + c - orc), "desvio_percentual": float(q((r + c - orc) * 100 / orc)) if orc else None,
                      "estourado": disponivel < 0})
        for campo in ("orcado", "realizado", "comprometido"):
            tot[campo] += saida[-1][campo]
    return {"versao_id": versao.id, "ano": versao.ano, "linhas": saida,
            "totais": {k: q(v) for k, v in tot.items()}, "estouros": sum(1 for l in saida if l["estourado"])}


def disponivel(db: Session, versao: VersaoOrcamento, natureza_id: int, centro_custo_id: int | None, mes: int) -> Decimal:
    linha = _linhas(db, versao).get((natureza_id, centro_custo_id, mes))
    if linha is None:
        return ZERO
    real, comp = realizado(db, versao.coligada_id, versao.ano)
    k = (natureza_id, centro_custo_id, mes)
    return q(linha.valor - real.get(k, ZERO) - comp.get(k, ZERO))


# ---- versões -------------------------------------------------------------------------------------

def salvar_linhas(db: Session, versao: VersaoOrcamento, linhas: list[dict]) -> int:
    if versao.estado != "RASCUNHO":
        raise RegraNegocio("Só versão em rascunho aceita alteração direta; use proposta ou remanejamento")
    atuais = _linhas(db, versao)
    for l in linhas:
        if not 1 <= l["mes"] <= 12:
            raise RegraNegocio("Mês entre 1 e 12")
        k = (l["natureza_id"], l.get("centro_custo_id"), l["mes"])
        if k in atuais:
            atuais[k].valor, atuais[k].tipo = q(l["valor"]), l.get("tipo", atuais[k].tipo)
        else:
            atuais[k] = LinhaOrcamento(versao_id=versao.id, natureza_id=k[0], centro_custo_id=k[1], mes=k[2],
                                       valor=q(l["valor"]), tipo=l.get("tipo", "DESPESA"))
            db.add(atuais[k])
    db.flush()
    return len(linhas)


def copiar_versao(db: Session, base: VersaoOrcamento, codigo: str, descricao: str, tipo: str, cenario: str,
                  ajuste_percentual: Decimal) -> VersaoOrcamento:
    nova = VersaoOrcamento(coligada_id=base.coligada_id, ano=base.ano, codigo=codigo, descricao=descricao, tipo=tipo,
                           cenario=cenario, base_versao_id=base.id, premissas=base.premissas)
    db.add(nova)
    db.flush()
    fator = 1 + ajuste_percentual / 100
    for l in db.scalars(select(LinhaOrcamento).where(LinhaOrcamento.versao_id == base.id)):
        db.add(LinhaOrcamento(versao_id=nova.id, natureza_id=l.natureza_id, centro_custo_id=l.centro_custo_id,
                              mes=l.mes, tipo=l.tipo, valor=q(l.valor * fator)))
    db.flush()
    return nova


def aprovar_versao(db: Session, versao: VersaoOrcamento, usuario_id: int) -> VersaoOrcamento:
    if versao.estado != "RASCUNHO":
        raise RegraNegocio(f"Versão {versao.estado.lower()}")
    if not db.scalar(select(func.count()).select_from(LinhaOrcamento).where(LinhaOrcamento.versao_id == versao.id)):
        raise RegraNegocio("Versão sem linhas")
    pendentes = db.scalar(select(func.count()).select_from(PropostaOrcamentaria).where(
        PropostaOrcamentaria.versao_id == versao.id, PropostaOrcamentaria.estado == "ENVIADA"))
    if pendentes:
        raise RegraNegocio(f"{pendentes} proposta(s) aguardando decisão")
    versao.estado, versao.aprovado_por, versao.aprovado_em = "APROVADO", usuario_id, datetime.now()
    return versao


# ---- propostas (ERP-0171, 0172) -------------------------------------------------------------------

def _total_proposta(p: PropostaOrcamentaria) -> Decimal:
    return q(sum((i.quantidade * i.valor_unitario for i in p.itens), ZERO))


def enviar_proposta(p: PropostaOrcamentaria) -> PropostaOrcamentaria:
    if p.estado not in ("RASCUNHO", "REPROVADA"):
        raise RegraNegocio(f"Proposta {p.estado.lower()}")
    if not p.itens:
        raise RegraNegocio("Proposta sem itens")
    p.valor_pleiteado, p.estado = _total_proposta(p), "ENVIADA"
    return p


def decidir_proposta(db: Session, p: PropostaOrcamentaria, aprovar: bool, usuario_id: int, parecer: str | None,
                     percentual_aprovado: Decimal = Decimal(100)) -> PropostaOrcamentaria:
    if p.estado != "ENVIADA":
        raise RegraNegocio("Só proposta enviada recebe decisão")
    if p.solicitante_id == usuario_id:
        raise RegraNegocio("Quem pediu a verba não decide a própria proposta")
    versao = db.get(VersaoOrcamento, p.versao_id)
    if versao.estado != "RASCUNHO":
        raise RegraNegocio("Versão já aprovada: a verba nova entra por remanejamento ou revisão")
    p.decisor_id, p.parecer = usuario_id, parecer
    if not aprovar:
        if not (parecer or "").strip():
            raise RegraNegocio("Reprovação exige parecer")
        p.estado = "REPROVADA"
        return p
    if not 0 < percentual_aprovado <= 100:
        raise RegraNegocio("Percentual aprovado entre 0 e 100")
    fator = percentual_aprovado / 100
    atuais = _linhas(db, versao)
    for i in p.itens:
        k = (i.natureza_id, p.centro_custo_id, i.mes)
        valor = q(i.quantidade * i.valor_unitario * fator)
        if k in atuais:
            atuais[k].valor = q(atuais[k].valor + valor)
        else:
            atuais[k] = LinhaOrcamento(versao_id=versao.id, natureza_id=k[0], centro_custo_id=k[1], mes=k[2],
                                       valor=valor, tipo=i.tipo)
            db.add(atuais[k])
    p.estado, p.valor_aprovado = "APROVADA", q(_total_proposta(p) * fator)
    db.flush()
    return p


# ---- remanejamento (ERP-0173) ------------------------------------------------------------------------

def solicitar_remanejamento(db: Session, versao: VersaoOrcamento, dados: dict, usuario_id: int) -> Remanejamento:
    if versao.estado != "APROVADO":
        raise RegraNegocio("Remanejamento é sobre orçamento aprovado")
    origem = (dados["natureza_origem_id"], dados.get("centro_origem_id"), dados["mes_origem"])
    destino = (dados["natureza_destino_id"], dados.get("centro_destino_id"), dados["mes_destino"])
    if origem == destino:
        raise RegraNegocio("Origem e destino iguais")
    livre = disponivel(db, versao, *origem)
    if dados["valor"] > livre:
        raise RegraNegocio(f"Saldo disponível na origem: {livre}")
    r = Remanejamento(versao_id=versao.id, solicitante_id=usuario_id, **dados)
    db.add(r)
    db.flush()
    return r


def decidir_remanejamento(db: Session, r: Remanejamento, aprovar: bool, usuario_id: int) -> Remanejamento:
    if r.estado != "PENDENTE":
        raise RegraNegocio(f"Remanejamento {r.estado.lower()}")
    if r.solicitante_id == usuario_id:
        raise RegraNegocio("Quem pediu não aprova o próprio remanejamento")
    r.decisor_id = usuario_id
    if not aprovar:
        r.estado = "REPROVADO"
        return r
    versao = db.get(VersaoOrcamento, r.versao_id)
    livre = disponivel(db, versao, r.natureza_origem_id, r.centro_origem_id, r.mes_origem)
    if r.valor > livre:
        raise RegraNegocio(f"O saldo da origem caiu para {livre}: o remanejamento não cabe mais")
    linhas = _linhas(db, versao)
    origem = linhas[(r.natureza_origem_id, r.centro_origem_id, r.mes_origem)]
    origem.valor = q(origem.valor - r.valor)
    k = (r.natureza_destino_id, r.centro_destino_id, r.mes_destino)
    if k in linhas:
        linhas[k].valor = q(linhas[k].valor + r.valor)
    else:
        db.add(LinhaOrcamento(versao_id=versao.id, natureza_id=k[0], centro_custo_id=k[1], mes=k[2], valor=r.valor,
                              tipo=origem.tipo))
    r.estado = "APLICADO"
    db.flush()
    return r


# ---- forecast (ERP-0175) --------------------------------------------------------------------------

def forecast(db: Session, versao: VersaoOrcamento, mes_corte: int, ajuste_percentual: Decimal) -> dict:
    """Até o mês de corte vale o realizado; depois, o orçado ajustado pelo cenário (ou a média realizada)."""
    from app.modules.cadastros.models import NaturezaFinanceira
    real, _ = realizado(db, versao.coligada_id, versao.ano)
    linhas = _linhas(db, versao)
    naturezas = {k[0] for k in linhas} | {k[0] for k in real}
    nat = {n.id: n for n in db.scalars(select(NaturezaFinanceira).where(NaturezaFinanceira.id.in_(naturezas or {0})))}
    fator = 1 + ajuste_percentual / 100
    meses = []
    saldo = ZERO
    for mes in range(1, 13):
        receita = despesa = ZERO
        for n in naturezas:
            if mes <= mes_corte:
                v = sum((val for k, val in real.items() if k[0] == n and k[2] == mes), ZERO)
            else:
                orc = sum((l.valor for k, l in linhas.items() if k[0] == n and k[2] == mes), ZERO)
                if orc:
                    v = orc * fator
                else:
                    hist = [sum((val for k, val in real.items() if k[0] == n and k[2] == m), ZERO)
                            for m in range(1, mes_corte + 1)]
                    v = (sum(hist, ZERO) / len(hist)) if hist else ZERO
            if nat[n].tipo == "RECEITA":
                receita += v
            else:
                despesa += v
        saldo += receita - despesa
        meses.append({"mes": mes, "base": "REALIZADO" if mes <= mes_corte else "PROJETADO", "receita": q(receita),
                      "despesa": q(despesa), "resultado": q(receita - despesa), "acumulado": q(saldo)})
    return {"versao_id": versao.id, "mes_corte": mes_corte, "ajuste_percentual": float(ajuste_percentual),
            "meses": meses, "resultado_projetado_ano": q(saldo)}


# ---- rentabilidade por segmento (ERP-0176) ---------------------------------------------------------

def rentabilidade(db: Session, coligada_id: int, inicio: date, fim: date) -> dict:
    """Por centro de custo: receita, custo direto e despesas; o que não tem centro é rateado pela receita."""
    from app.modules.contabil.models import CentroCusto
    linhas = db.execute(select(Partida.centro_custo_id, PlanoConta.grupo, Partida.tipo, func.sum(Partida.valor))
                        .join(Lancamento, Lancamento.id == Partida.lancamento_id)
                        .join(PlanoConta, PlanoConta.id == Partida.conta_id)
                        .where(Lancamento.coligada_id == coligada_id, Lancamento.data.between(inicio, fim),
                               Lancamento.origem != "APURACAO", PlanoConta.grupo.in_(("RECEITA", "CUSTO", "DESPESA")))
                        .group_by(Partida.centro_custo_id, PlanoConta.grupo, Partida.tipo)).all()
    seg: dict[int | None, dict] = defaultdict(lambda: {"receita": ZERO, "custo": ZERO, "despesa": ZERO})
    for cc, grupo, tipo, total in linhas:
        valor = Decimal(total) * (1 if (tipo == "C") == (grupo == "RECEITA") else -1)
        seg[cc]["receita" if grupo == "RECEITA" else "custo" if grupo == "CUSTO" else "despesa"] += valor
    indireto = seg.pop(None, {"receita": ZERO, "custo": ZERO, "despesa": ZERO})
    receita_total = sum((s["receita"] for s in seg.values()), ZERO)
    nomes = {c.id: f"{c.codigo} {c.descricao}" for c in db.scalars(select(CentroCusto).where(
        CentroCusto.coligada_id == coligada_id))}
    saida = []
    for cc, s in seg.items():
        peso = s["receita"] / receita_total if receita_total else Decimal(1) / max(len(seg), 1)
        rateio = q((indireto["custo"] + indireto["despesa"]) * peso)
        contribuicao = q(s["receita"] - s["custo"])
        operacional = q(contribuicao - s["despesa"] - rateio)
        saida.append({"centro_custo_id": cc, "segmento": nomes.get(cc, str(cc)), "receita": q(s["receita"]),
                      "custo_direto": q(s["custo"]), "despesa_direta": q(s["despesa"]),
                      "margem_contribuicao": contribuicao, "rateio_indireto": rateio, "margem_operacional": operacional,
                      "margem_percentual": float(q(operacional * 100 / s["receita"])) if s["receita"] else None})
    return {"periodo": {"de": inicio, "ate": fim}, "metodo_rateio": "Proporcional à receita do segmento",
            "indireto": {k: q(v) for k, v in indireto.items()},
            "segmentos": sorted(saida, key=lambda x: -x["margem_operacional"])}


# ---- CAPEX (ERP-0177) ------------------------------------------------------------------------

def _vpl(fluxos: list[Decimal], taxa_mensal: float) -> float:
    return sum(float(f) / (1 + taxa_mensal) ** n for n, f in enumerate(fluxos))


def avaliar_capex(p: ProjetoCapex) -> dict:
    fluxos = sorted(json.loads(p.fluxos or "[]"), key=lambda x: x["periodo"])
    if not fluxos:
        return {"investimento": 0.0, "retorno": 0.0, "vpl": None, "tir_anual": None, "payback_meses": None}
    serie = [Decimal(str(f.get("retorno", 0))) - Decimal(str(f.get("desembolso", 0))) for f in fluxos]
    taxa = (1 + float(p.taxa_desconto_anual) / 100) ** (1 / 12) - 1
    vpl = _vpl(serie, taxa)
    tir = None
    if any(v < 0 for v in serie) and any(v > 0 for v in serie):
        baixo, alto = -0.99, 10.0
        if _vpl(serie, baixo) * _vpl(serie, alto) < 0:
            for _ in range(200):
                meio = (baixo + alto) / 2
                if _vpl(serie, baixo) * _vpl(serie, meio) <= 0:
                    alto = meio
                else:
                    baixo = meio
            tir = ((1 + (baixo + alto) / 2) ** 12 - 1) * 100
    acumulado, payback = Decimal(0), None
    for n, v in enumerate(serie):
        acumulado += v
        if acumulado >= 0 and payback is None and n > 0:
            payback = n
    return {"investimento": float(sum((Decimal(str(f.get("desembolso", 0))) for f in fluxos), Decimal(0))),
            "retorno": float(sum((Decimal(str(f.get("retorno", 0))) for f in fluxos), Decimal(0))),
            "vpl": round(vpl, 2), "tir_anual": round(tir, 2) if tir is not None else None, "payback_meses": payback,
            "viavel": vpl >= 0}


def realizado_capex(db: Session, p: ProjetoCapex) -> float:
    from app.modules.core.models import Filial
    from app.modules.financeiro.models import Baixa, Titulo
    if not (p.centro_custo_id and p.natureza_id):
        return 0.0
    filiais = [f.id for f in db.scalars(select(Filial).where(Filial.coligada_id == p.coligada_id))]
    total = db.scalar(select(func.coalesce(func.sum(Baixa.valor), 0)).join(Titulo, Titulo.id == Baixa.titulo_id).where(
        Titulo.filial_id.in_(filiais), Titulo.natureza_id == p.natureza_id, Titulo.centro_custo_id == p.centro_custo_id,
        Titulo.tipo == "PAGAR", Baixa.estornada.is_(False)))
    return float(total or 0)


# ---- rateio de custos (ERP-0178) --------------------------------------------------------------

def executar_rateio(db: Session, regra: RegraRateio, competencia: str) -> ExecucaoRateio:
    ano, mes = _competencia(competencia)
    if db.scalar(select(ExecucaoRateio.id).where(ExecucaoRateio.regra_id == regra.id,
                                                 ExecucaoRateio.competencia == competencia)):
        raise RegraNegocio("Rateio já executado nesta competência; estorne para refazer")
    outra = db.execute(select(ExecucaoRateio, RegraRateio).join(RegraRateio, RegraRateio.id == ExecucaoRateio.regra_id).where(
        RegraRateio.centro_origem_id == regra.centro_origem_id, RegraRateio.id != regra.id,
        ExecucaoRateio.competencia == competencia)).first()
    if outra:  # v5 12-05: o mesmo custo de origem não é rateado duas vezes
        raise RegraNegocio(f"O custo deste centro de origem já foi rateado em {competencia} pela regra "
                           f"'{outra[1].descricao}': estorne aquele rateio antes")
    destinos = json.loads(regra.destinos)
    if abs(sum(Decimal(str(d["percentual"])) for d in destinos) - 100) > Decimal("0.01"):
        raise RegraNegocio("Percentuais dos destinos devem somar 100%")
    inicio, fim = date(ano, mes, 1), ultimo_dia_mes(ano, mes)
    saldos = db.execute(select(Partida.conta_id, Partida.tipo, func.sum(Partida.valor))
                        .join(Lancamento, Lancamento.id == Partida.lancamento_id)
                        .join(PlanoConta, PlanoConta.id == Partida.conta_id)
                        .where(Lancamento.coligada_id == regra.coligada_id, Lancamento.data.between(inicio, fim),
                               Partida.centro_custo_id == regra.centro_origem_id,
                               PlanoConta.grupo.in_(("CUSTO", "DESPESA")))
                        .group_by(Partida.conta_id, Partida.tipo)).all()
    por_conta: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for conta_id, tipo, total in saldos:
        por_conta[conta_id] += Decimal(total) * (1 if tipo == "D" else -1)
    partidas, total = [], ZERO
    for conta_id, saldo in por_conta.items():
        saldo = q(saldo)
        if saldo <= 0:
            continue
        restante = saldo
        for n, d in enumerate(destinos):
            parte = restante if n == len(destinos) - 1 else q(saldo * Decimal(str(d["percentual"])) / 100)
            restante -= parte
            partidas.append(PartidaDados(conta_id, "D", parte, d["centro_custo_id"]))
        partidas.append(PartidaDados(conta_id, "C", saldo, regra.centro_origem_id))
        total += saldo
    if not partidas:
        raise RegraNegocio("Centro de origem sem custo a ratear na competência")
    lanc = contabil.lancar(db, coligada_id=regra.coligada_id, data=fim, partidas=partidas, origem="RATEIO",
                           origem_id=regra.id, historico=f"Rateio {regra.descricao} — {competencia} ({regra.criterio})")
    ex = ExecucaoRateio(regra_id=regra.id, competencia=competencia, valor_rateado=q(total),
                        lancamento_id=lanc.id if lanc else None, executado_em=datetime.now())
    db.add(ex)
    db.flush()
    return ex


def estornar_rateio(db: Session, ex: ExecucaoRateio) -> None:
    if ex.lancamento_id:
        contabil.estornar(db, db.get(Lancamento, ex.lancamento_id))
    db.delete(ex)
    db.flush()


# ---- metas e indicadores (ERP-0179) ------------------------------------------------------------

def _realizado_indicador(db: Session, ind: Indicador, competencia: str, meta: MetaIndicador | None) -> Decimal | None:
    ano, mes = _competencia(competencia)
    inicio, fim = date(ano, mes, 1), ultimo_dia_mes(ano, mes)
    if ind.fonte == "MANUAL":
        return meta.realizado_informado if meta else None
    if ind.fonte == "INADIMPLENCIA":
        from app.modules.core.models import Filial
        from app.modules.financeiro.models import Titulo
        filiais = [f.id for f in db.scalars(select(Filial).where(Filial.coligada_id == ind.coligada_id))]
        abertos = select(func.coalesce(func.sum(Titulo.saldo), 0)).where(
            Titulo.filial_id.in_(filiais), Titulo.tipo == "RECEBER", Titulo.status.in_(("ABERTO", "PARCIAL")),
            Titulo.adiantamento.is_(False))
        total = Decimal(db.scalar(abertos) or 0)
        vencido = Decimal(db.scalar(abertos.where(Titulo.vencimento < fim)) or 0)
        return q(vencido * 100 / total) if total else ZERO
    dre = contabil.dre(db, ind.coligada_id, inicio, fim)
    receita = next(l["valor"] for l in dre["linhas"] if l["descricao"] == "Receita bruta")
    if ind.fonte == "RECEITA":
        return receita
    if ind.fonte == "RESULTADO":
        return dre["resultado"]
    if ind.fonte == "MARGEM":
        return q(dre["resultado"] * 100 / receita) if receita else ZERO
    despesas = next(l["valor"] for l in dre["linhas"] if l["descricao"] == "(-) Despesas operacionais")
    return q(-despesas)


def painel_indicadores(db: Session, coligada_id: int, competencia: str) -> list[dict]:
    saida = []
    for ind in db.scalars(select(Indicador).where(Indicador.coligada_id == coligada_id, Indicador.ativo)
                          .order_by(Indicador.codigo)):
        meta = db.scalar(select(MetaIndicador).where(MetaIndicador.indicador_id == ind.id,
                                                     MetaIndicador.competencia == competencia))
        real = _realizado_indicador(db, ind, competencia, meta)
        situacao, desvio = "SEM_META", None
        if meta and real is not None:
            desvio = q((real - meta.meta) * 100 / abs(meta.meta)) if meta.meta else ZERO
            ruim = -desvio if ind.sentido == "MAIOR" else desvio
            situacao = "OK" if ruim <= 0 else "ATENCAO" if ruim <= ind.tolerancia_percentual else "CRITICO"
        saida.append({"id": ind.id, "codigo": ind.codigo, "nome": ind.nome, "fonte": ind.fonte, "sentido": ind.sentido,
                      "responsavel": ind.responsavel, "meta": meta.meta if meta else None, "realizado": real,
                      "desvio_percentual": float(desvio) if desvio is not None else None, "situacao": situacao,
                      "justificativa": meta.justificativa if meta else None})
    return saida
