"""Reforma tributária do consumo (LC 214/2025): CBS, IBS (UF + município) e Imposto Seletivo.

- Alíquotas por ano em `ParametroReforma`; sem cadastro vale o ano-teste 2026 (CBS 0,9% e IBS 0,1%) e, para anos
  seguintes, o último ano cadastrado.
- `ClassificacaoReforma` dá CST, cClassTrib e redução por prefixo de NCM (o mais longo vigente vence): 60% para os
  itens da cesta reduzida, 100% para isenção.
- O cálculo do item (em `calculo.calcular`) usa as alíquotas e reduções levadas no contexto; o XML da NF-e/NFC-e
  leva os grupos `IS` e `IBSCBS` por item e `ISTot`/`IBSCBSTot` no total (NT 2025.002).
- O Imposto Seletivo é informativo até ser ativado no parâmetro do ano (a partir de 2027).
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.fiscal import calculo
from app.modules.fiscal.apuracao_models import ClassificacaoReforma, ImpostoSeletivo, ParametroReforma


@dataclass
class Parametro:
    ano: int
    aliquota_cbs: Decimal
    aliquota_ibs_uf: Decimal
    aliquota_ibs_mun: Decimal
    informar_no_xml: bool
    cst_padrao: str
    cclass_trib_padrao: str
    imposto_seletivo_ativo: bool

    @property
    def aliquota_ibs(self) -> Decimal:
        return self.aliquota_ibs_uf + self.aliquota_ibs_mun


def parametro(db: Session, ano: int) -> Parametro:
    p = db.scalar(select(ParametroReforma).where(ParametroReforma.ano == ano))
    if p is None:
        p = db.scalar(select(ParametroReforma).where(ParametroReforma.ano <= ano).order_by(ParametroReforma.ano.desc()))
    if p is None:
        return Parametro(ano, calculo.CBS_2026, calculo.IBS_2026, ZERO, True, "000", "000001", False)
    return Parametro(ano, p.aliquota_cbs, p.aliquota_ibs_uf, p.aliquota_ibs_mun, p.informar_no_xml, p.cst_padrao,
                     p.cclass_trib_padrao, p.imposto_seletivo_ativo)


def validar_parametro(dados: dict) -> None:
    for campo in ("aliquota_cbs", "aliquota_ibs_uf", "aliquota_ibs_mun"):
        v = Decimal(str(dados.get(campo) or 0))
        if v < 0 or v > 50:
            raise RegraNegocio(f"{campo}: alíquota fora do intervalo 0–50%")
    if not 2026 <= int(dados["ano"]) <= 2100:
        raise RegraNegocio("A reforma começa em 2026")
    if len(dados.get("cst_padrao") or "000") != 3 or len(dados.get("cclass_trib_padrao") or "000001") != 6:
        raise RegraNegocio("CST tem 3 dígitos e cClassTrib, 6")
    from app.modules.fiscal.referencias import conferir_cclass  # claude-2 — par CST × cClassTrib da tabela oficial
    erro = conferir_cclass(dados.get("cst_padrao") or "000", dados.get("cclass_trib_padrao") or "000001")
    if erro:
        raise RegraNegocio(erro)


def _vigente(modelo, db: Session, ncm: str | None, data: date):
    if not ncm:
        return None
    candidatos = [c for c in db.scalars(select(modelo).where(modelo.vigencia_inicio <= data))
                  if (c.vigencia_fim is None or c.vigencia_fim >= data) and ncm.startswith(c.ncm_prefixo)]
    return max(candidatos, key=lambda c: (len(c.ncm_prefixo), c.vigencia_inicio), default=None)


def classificacao(db: Session, ncm: str | None, data: date) -> ClassificacaoReforma | None:
    return _vigente(ClassificacaoReforma, db, ncm, data)


def seletivo(db: Session, ncm: str | None, data: date) -> ImpostoSeletivo | None:
    return _vigente(ImpostoSeletivo, db, ncm, data)


def reducoes_vigentes(db: Session, data: date) -> tuple[tuple[str, Decimal], ...]:
    """(prefixo NCM, % de redução) vigentes na data, do prefixo mais longo para o mais curto."""
    linhas = [(c.ncm_prefixo, c.reducao_percentual) for c in db.scalars(
        select(ClassificacaoReforma).where(ClassificacaoReforma.vigencia_inicio <= data))
        if c.vigencia_fim is None or c.vigencia_fim >= data]
    return tuple(sorted(linhas, key=lambda x: -len(x[0])))


def campos_contexto(db: Session, data: date) -> dict:
    """O que o `calculo.Contexto` precisa da reforma para a data do documento."""
    p = parametro(db, data.year)
    return {"aliq_cbs": p.aliquota_cbs, "aliq_ibs": p.aliquota_ibs, "reducoes_ibs_cbs": reducoes_vigentes(db, data)}


def item(db: Session, it, data: date, p: Parametro | None = None) -> dict:
    """Detalhe da reforma para um item do movimento: CST, cClassTrib, alíquotas, redução, valores e IS."""
    p = p or parametro(db, data.year)
    ncm = it.produto.ncm if getattr(it, "produto", None) else None
    c = classificacao(db, ncm, data)
    reducao = c.reducao_percentual if c else ZERO
    fator = (Decimal(100) - reducao) / 100
    base = it.bc_ibs_cbs or ZERO
    total_ibs = p.aliquota_ibs
    v_ibs = it.valor_ibs or ZERO
    v_ibs_uf = q(v_ibs * p.aliquota_ibs_uf / total_ibs) if total_ibs else ZERO
    s = seletivo(db, ncm, data) if p.imposto_seletivo_ativo else None
    base_is = it.valor_bruto - (it.valor_desconto or ZERO) + (it.valor_frete or ZERO) + (it.valor_seguro or ZERO) \
        + (it.valor_outras or ZERO)
    from app.modules.fiscal.referencias import conferir_cclass  # claude-2 — par inválido seria rejeitado pela SEFAZ
    erro = conferir_cclass(c.cst if c else p.cst_padrao, c.cclass_trib if c else p.cclass_trib_padrao)
    if erro:
        raise RegraNegocio(f"{erro}. Corrija em Fiscal › Reforma tributária")
    return {
        "cst": c.cst if c else p.cst_padrao, "cclass_trib": c.cclass_trib if c else p.cclass_trib_padrao,
        "reducao": reducao, "base": base,
        "p_cbs": p.aliquota_cbs, "p_ibs_uf": p.aliquota_ibs_uf, "p_ibs_mun": p.aliquota_ibs_mun,
        "p_cbs_efetiva": q(p.aliquota_cbs * fator, 4), "p_ibs_uf_efetiva": q(p.aliquota_ibs_uf * fator, 4),
        "p_ibs_mun_efetiva": q(p.aliquota_ibs_mun * fator, 4),
        "v_cbs": it.valor_cbs or ZERO, "v_ibs": v_ibs, "v_ibs_uf": v_ibs_uf, "v_ibs_mun": v_ibs - v_ibs_uf,
        "seletivo": None if s is None else {"cst": "000", "cclass_trib": s.cclass_trib, "base": q(base_is),
                                            "aliquota": s.aliquota, "valor": q(base_is * s.aliquota / 100)},
    }


def _v(valor, casas: int = 2) -> str:
    return f"{Decimal(valor or 0):.{casas}f}"


def grupos_item(sub, imposto, d: dict) -> None:
    """Acrescenta `IS` e `IBSCBS` ao <imposto> do item (sub = função que cria filho no namespace da NF-e)."""
    if d["seletivo"]:
        s = d["seletivo"]
        g = sub(imposto, "IS")
        sub(g, "CSTIS", s["cst"])
        sub(g, "cClassTribIS", s["cclass_trib"])
        sub(g, "vBCIS", _v(s["base"]))
        sub(g, "pIS", _v(s["aliquota"], 4))
        sub(g, "vIS", _v(s["valor"]))
    g = sub(imposto, "IBSCBS")
    sub(g, "CST", d["cst"])
    sub(g, "cClassTrib", d["cclass_trib"])
    if d["reducao"] >= 100:
        return  # isenção / não incidência: só CST e cClassTrib
    gi = sub(g, "gIBSCBS")
    sub(gi, "vBC", _v(d["base"]))
    for chave, tag, aliq, efet, valor in (("uf", "gIBSUF", d["p_ibs_uf"], d["p_ibs_uf_efetiva"], d["v_ibs_uf"]),
                                          ("mun", "gIBSMun", d["p_ibs_mun"], d["p_ibs_mun_efetiva"], d["v_ibs_mun"])):
        gg = sub(gi, tag)
        sub(gg, "pIBSUF" if chave == "uf" else "pIBSMun", _v(aliq, 4))
        if d["reducao"]:
            red = sub(gg, "gRed")
            sub(red, "pRedAliq", _v(d["reducao"], 4))
            sub(red, "pAliqEfet", _v(efet, 4))
        sub(gg, "vIBSUF" if chave == "uf" else "vIBSMun", _v(valor))
    sub(gi, "vIBS", _v(d["v_ibs"]))
    gc = sub(gi, "gCBS")
    sub(gc, "pCBS", _v(d["p_cbs"], 4))
    if d["reducao"]:
        red = sub(gc, "gRed")
        sub(red, "pRedAliq", _v(d["reducao"], 4))
        sub(red, "pAliqEfet", _v(d["p_cbs_efetiva"], 4))
    sub(gc, "vCBS", _v(d["v_cbs"]))


def grupos_total(sub, total, detalhes: list[dict]) -> None:
    """`ISTot` e `IBSCBSTot` depois do ICMSTot."""
    v_is = sum((d["seletivo"]["valor"] for d in detalhes if d["seletivo"]), ZERO)
    if any(d["seletivo"] for d in detalhes):
        sub(sub(total, "ISTot"), "vIS", _v(v_is))
    t = sub(total, "IBSCBSTot")
    sub(t, "vBCIBSCBS", _v(sum((d["base"] for d in detalhes if d["reducao"] < 100), ZERO)))
    gibs = sub(t, "gIBS")
    for tag, campo in (("gIBSUF", "v_ibs_uf"), ("gIBSMun", "v_ibs_mun")):
        g = sub(gibs, tag)
        sub(g, "vDif", "0.00")
        sub(g, "vDevTrib", "0.00")
        sub(g, "vIBSUF" if tag == "gIBSUF" else "vIBSMun", _v(sum((d[campo] for d in detalhes), ZERO)))
    sub(gibs, "vIBS", _v(sum((d["v_ibs"] for d in detalhes), ZERO)))
    sub(gibs, "vCredPres", "0.00")
    sub(gibs, "vCredPresCondSus", "0.00")
    gcbs = sub(t, "gCBS")
    sub(gcbs, "vDif", "0.00")
    sub(gcbs, "vDevTrib", "0.00")
    sub(gcbs, "vCBS", _v(sum((d["v_cbs"] for d in detalhes), ZERO)))
    sub(gcbs, "vCredPres", "0.00")
    sub(gcbs, "vCredPresCondSus", "0.00")
