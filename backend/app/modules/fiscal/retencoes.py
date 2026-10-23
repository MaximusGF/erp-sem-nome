"""Retenções na fonte em pagamentos a prestadores (ERP-0147).

O título do prestador continua com o valor bruto; a parte retida é baixada sem caixa (tipo RETENCAO) e nasce um
título a pagar ao órgão (Receita Federal, INSS, prefeitura), com vencimento no dia configurado do mês seguinte.
Abaixo do valor mínimo da regra, a retenção é registrada como dispensada e nada é recolhido.
"""
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, feriados_nacionais, q
from app.modules.financeiro import service as financeiro
from app.modules.financeiro.models import PAGAR, PENDENTES, Baixa, Titulo
from app.modules.financeiro.schemas import TituloIn
from app.modules.fiscal.models import RegraRetencao, RetencaoAplicada


def _vencimento(pagamento: date, dia: int, antecipa: bool) -> date:
    ano, mes = (pagamento.year, pagamento.month + 1) if pagamento.month < 12 else (pagamento.year + 1, 1)
    venc = date(ano, mes, min(dia, monthrange(ano, mes)[1]))
    passo = timedelta(days=-1 if antecipa else 1)
    while venc.weekday() >= 5 or venc in feriados_nacionais(venc.year):
        venc += passo
    return venc


def regras_aplicaveis(db: Session, titulo: Titulo, coligada_id: int) -> list[RegraRetencao]:
    regras = db.scalars(select(RegraRetencao).where(RegraRetencao.coligada_id == coligada_id,
                                                    RegraRetencao.ativo)).all()
    pj = len(titulo.parceiro.cpf_cnpj or "") == 14
    return [r for r in regras if (r.natureza_id is None or r.natureza_id == titulo.natureza_id)
            and (not r.somente_pj or pj)]


def simular(db: Session, titulo: Titulo, coligada_id: int, regras: list[RegraRetencao] | None = None) -> dict:
    if titulo.tipo != PAGAR:
        raise RegraNegocio("Retenção é sobre título a pagar")
    regras = regras if regras is not None else regras_aplicaveis(db, titulo, coligada_id)
    linhas, total = [], ZERO
    for r in regras:
        valor = q(titulo.valor * r.aliquota / 100)
        dispensada = valor < r.valor_minimo
        if not dispensada:
            total += valor
        linhas.append({"regra_id": r.id, "tributo": r.tributo, "descricao": r.descricao, "base": titulo.valor,
                       "aliquota": r.aliquota, "valor": valor, "dispensada": dispensada,
                       "codigo_receita": r.codigo_receita})
    if total > titulo.saldo:
        raise RegraNegocio(f"Retenções ({total}) maiores que o saldo do título ({titulo.saldo})")
    return {"titulo_id": titulo.id, "bruto": titulo.valor, "retido": q(total), "liquido": q(titulo.valor - total),
            "retencoes": linhas}


def aplicar(db: Session, titulo: Titulo, coligada_id: int, data: date, regra_ids: list[int] | None,
            usuario_id: int | None) -> list[RetencaoAplicada]:
    if titulo.tipo != PAGAR or titulo.status not in PENDENTES or titulo.adiantamento:
        raise RegraNegocio("Retenção só em título a pagar pendente")
    if titulo.valor_baixado > 0:
        raise RegraNegocio("Aplique as retenções antes de qualquer pagamento do título")
    if db.scalar(select(RetencaoAplicada.id).where(RetencaoAplicada.titulo_id == titulo.id,
                                                   RetencaoAplicada.estornada.is_(False))):
        raise RegraNegocio("Título já tem retenções aplicadas; estorne-as para recalcular")
    regras = regras_aplicaveis(db, titulo, coligada_id) if regra_ids is None else [
        r for r in (db.get(RegraRetencao, i) for i in regra_ids) if r and r.coligada_id == coligada_id and r.ativo]
    if not regras:
        raise RegraNegocio("Nenhuma regra de retenção se aplica a este título")
    resumo = simular(db, titulo, coligada_id, regras)
    competencia = f"{data:%Y-%m}"
    aplicadas = []
    for linha, r in zip(resumo["retencoes"], regras):
        ret = RetencaoAplicada(titulo_id=titulo.id, regra_id=r.id, tributo=r.tributo, competencia=competencia,
                               base=linha["base"], aliquota=r.aliquota, valor=linha["valor"],
                               dispensada=linha["dispensada"], codigo_receita=r.codigo_receita)
        db.add(ret)
        db.flush()
        if not ret.dispensada:
            baixa = financeiro.baixar_por_substituicao(
                db, titulo, ret.valor, data, "RETENCAO", f"Retenção de {r.tributo} ({r.aliquota}%)", ret.id, usuario_id)
            guia = financeiro.criar_titulo(db, titulo.filial_id, TituloIn(
                tipo=PAGAR, prefixo="RET", numero=f"{r.tributo}-{titulo.id}"[:20], parceiro_id=r.orgao_parceiro_id,
                natureza_id=r.natureza_recolhimento_id, emissao=data,
                vencimento=_vencimento(data, r.dia_vencimento, r.antecipa_dia_util), valor=ret.valor,
                historico=(f"{r.tributo} retido de {titulo.parceiro.nome} — {titulo.prefixo}{titulo.numero}/"
                           f"{titulo.parcela} · cód. {r.codigo_receita or '-'} · competência {competencia}")[:200]),
                origem="RETENCAO")
            guia.origem_id = ret.id
            ret.baixa_id, ret.titulo_recolhimento_id = baixa.id, guia.id
        aplicadas.append(ret)
    db.flush()
    return aplicadas


def estornar(db: Session, titulo: Titulo, data: date, motivo: str) -> int:
    retencoes = db.scalars(select(RetencaoAplicada).where(RetencaoAplicada.titulo_id == titulo.id,
                                                          RetencaoAplicada.estornada.is_(False))).all()
    if not retencoes:
        raise RegraNegocio("Título sem retenções a estornar")
    for ret in retencoes:
        guia = db.get(Titulo, ret.titulo_recolhimento_id) if ret.titulo_recolhimento_id else None
        if guia is not None and guia.valor_baixado > 0:
            raise RegraNegocio(f"A guia de {ret.tributo} já foi paga: estorne o pagamento antes")
    for ret in retencoes:
        if ret.titulo_recolhimento_id:
            financeiro.cancelar_titulos_da_origem(db, "RETENCAO", ret.id)
        if ret.baixa_id:
            financeiro.estornar_baixa_sem_caixa(db, db.get(Baixa, ret.baixa_id), data, motivo)
        ret.estornada = True
    db.flush()
    return len(retencoes)


def resumo_competencia(db: Session, filiais: list[int], competencia: str) -> list[dict]:
    """Totais por tributo e código de receita na competência — a base da DCTFWeb/EFD-Reinf e das guias."""
    linhas: dict[tuple, dict] = {}
    for ret, titulo in db.execute(select(RetencaoAplicada, Titulo).join(Titulo, Titulo.id == RetencaoAplicada.titulo_id)
                                  .where(RetencaoAplicada.competencia == competencia,
                                         RetencaoAplicada.estornada.is_(False), Titulo.filial_id.in_(filiais))):
        chave = (ret.tributo, ret.codigo_receita)
        d = linhas.setdefault(chave, {"tributo": ret.tributo, "codigo_receita": ret.codigo_receita, "base": ZERO,
                                      "retido": ZERO, "dispensado": ZERO, "documentos": 0})
        d["base"] += ret.base
        d["dispensado" if ret.dispensada else "retido"] += ret.valor
        d["documentos"] += 1
    return sorted(linhas.values(), key=lambda x: (x["tributo"], x["codigo_receita"] or ""))
