"""Créditos fiscais por origem, base de crédito de PIS/COFINS (ERP-0146) e benefícios fiscais fruídos.

- A origem do crédito segue a natureza da base de crédito da EFD-Contribuições (tabela 4.3.7), deduzida do CFOP de
  entrada; a regra de entrada do fornecedor (fila de XML) pode fixá-la.
- `base_pis_cofins` agrupa por natureza × CST × alíquota: é o que alimenta os registros M105/M505 e o M100/M500.
- O relatório de benefícios usa o cBenef da classificação fiscal do NCM e o ICMS desonerado ou a redução de base.
"""
from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, q, ultimo_dia_mes
from app.modules.fiscal import service

NATUREZAS = {
    "01": "Aquisição de bens para revenda",
    "02": "Aquisição de bens utilizados como insumo",
    "03": "Aquisição de serviços utilizados como insumo",
    "04": "Energia elétrica e térmica",
    "05": "Aluguéis de prédios",
    "06": "Aluguéis de máquinas e equipamentos",
    "07": "Armazenagem e frete na operação de venda",
    "08": "Contraprestações de arrendamento mercantil",
    "09": "Ativo imobilizado (encargos de depreciação)",
    "10": "Ativo imobilizado (valor de aquisição)",
    "11": "Amortização e depreciação de edificações",
    "12": "Devolução de vendas",
    "13": "Outras operações com direito a crédito",
    "14": "Transporte de cargas – subcontratação",
    "18": "Estoque de abertura",
}
_POR_CFOP = {
    "01": ("102", "403", "117", "118", "121", "652"),
    "02": ("101", "401", "111", "116", "120", "122", "651", "653"),
    "03": ("126", "933", "124", "125"),
    "04": ("252", "253", "254", "255", "256", "257"),
    "07": ("352", "353", "360"),
    "10": ("551", "406"),
    "12": ("201", "202", "410", "411", "660", "661", "662"),
}
SEM_CREDITO_CFOP = ("556", "407", "557")  # uso e consumo


def natureza_credito(cfop: str | None) -> str:
    final = (cfop or "")[1:]
    return next((nat for nat, finais in _POR_CFOP.items() if final in finais), "13")


def _naturezas_fixadas(db: Session, movimento_ids: list[int]) -> dict[int, str]:
    """Natureza fixada pela regra de entrada da fila de XML (por movimento)."""
    from app.modules.fiscal.apuracao_models import EntradaXml, RegraEntrada
    if not movimento_ids:
        return {}
    linhas = db.execute(select(EntradaXml.movimento_id, RegraEntrada.natureza_base_credito)
                        .join(RegraEntrada, RegraEntrada.id == EntradaXml.regra_id)
                        .where(EntradaXml.movimento_id.in_(movimento_ids),
                               RegraEntrada.natureza_base_credito.is_not(None))).all()
    return {m: n for m, n in linhas}


def _entradas(db: Session, filial, ano: int, mes: int):
    inicio, fim = date(ano, mes, 1), ultimo_dia_mes(ano, mes)
    docs = service._documentos(db, filial.id, "ENTRADA", inicio, fim)
    return docs, _naturezas_fixadas(db, [m.id for m in docs])


def por_origem(db: Session, filial, ano: int, mes: int) -> dict:
    """Créditos de ICMS, IPI, PIS e COFINS do mês agrupados pela origem, com a conferência contra a apuração."""
    docs, fixadas = _entradas(db, filial, ano, mes)
    grupos = defaultdict(lambda: {"documentos": set(), "valor_operacao": ZERO, "icms": ZERO, "ipi": ZERO,
                                  "pis": ZERO, "cofins": ZERO, "cfops": set()})
    alertas = []
    for mov in docs:
        for it in mov.itens:
            nat = fixadas.get(mov.id) or natureza_credito(it.cfop)
            g = grupos[nat]
            g["documentos"].add(mov.id)
            g["cfops"].add(it.cfop)
            g["valor_operacao"] += it.valor_total
            g["icms"] += it.credito_icms
            if filial.contribuinte_ipi:
                g["ipi"] += it.valor_ipi
            if it.credito_pis_cofins:
                g["pis"] += it.valor_pis
                g["cofins"] += it.valor_cofins
            if (it.cfop or "")[1:] in SEM_CREDITO_CFOP and (it.credito_icms or it.credito_pis_cofins):
                alertas.append({"movimento_id": mov.id, "numero": mov.numero, "item": it.item, "cfop": it.cfop,
                                "mensagem": "Crédito tomado em aquisição para uso e consumo"})
    linhas = [{"natureza": nat, "descricao": NATUREZAS.get(nat, nat), "documentos": len(g["documentos"]),
               "cfops": sorted(c for c in g["cfops"] if c), "valor_operacao": q(g["valor_operacao"]),
               **{k: q(g[k]) for k in ("icms", "ipi", "pis", "cofins")}} for nat, g in sorted(grupos.items())]
    totais = {k: q(sum((l[k] for l in linhas), ZERO)) for k in ("icms", "ipi", "pis", "cofins")}
    conferencia = []
    for imposto, chave in (("ICMS", "icms"), ("IPI", "ipi"), ("PIS", "pis"), ("COFINS", "cofins")):
        apurado = service.apurar(db, filial, imposto, ano, mes)["creditos"]
        conferencia.append({"imposto": imposto, "por_origem": totais[chave], "apuracao": apurado,
                            "diferenca": q(totais[chave] - apurado)})
    return {"ano": ano, "mes": mes, "linhas": linhas, "totais": totais, "conferencia": conferencia,
            "alertas": alertas}


def base_pis_cofins(db: Session, filial, ano: int, mes: int) -> list[dict]:
    """Base de cálculo dos créditos de PIS/COFINS (M105/M505): natureza × CST × alíquotas."""
    docs, fixadas = _entradas(db, filial, ano, mes)
    grupos = defaultdict(lambda: {"base": ZERO, "base_total": ZERO, "pis": ZERO, "cofins": ZERO, "itens": 0})
    for mov in docs:
        for it in mov.itens:
            if not it.credito_pis_cofins:
                continue
            nat = fixadas.get(mov.id) or natureza_credito(it.cfop)
            g = grupos[(nat, it.cst_pis or "50", it.cst_cofins or "50", it.aliq_pis, it.aliq_cofins)]
            g["base"] += it.bc_pis
            g["base_total"] += it.valor_total
            g["pis"] += it.valor_pis
            g["cofins"] += it.valor_cofins
            g["itens"] += 1
    return [{"natureza": nat, "descricao": NATUREZAS.get(nat, nat), "cst_pis": cst_p, "cst_cofins": cst_c,
             "aliq_pis": aliq_p, "aliq_cofins": aliq_c, "base": q(g["base"]), "base_total": q(g["base_total"]),
             "credito_pis": q(g["pis"]), "credito_cofins": q(g["cofins"]), "itens": g["itens"]}
            for (nat, cst_p, cst_c, aliq_p, aliq_c), g in sorted(grupos.items(), key=lambda x: (x[0][0], x[0][1]))]


def beneficios_fruidos(db: Session, filial, inicio: date, fim: date) -> dict:
    """Operações com cBenef no período, com o ICMS que deixou de ser cobrado (desonerado ou base reduzida)."""
    from app.modules.cadastros.mestres import classificacao_vigente
    grupos = defaultdict(lambda: {"documentos": set(), "itens": 0, "valor_operacao": ZERO, "icms_desonerado": ZERO,
                                  "reducao_base": ZERO, "beneficio": ZERO, "csts": set()})
    cache: dict[tuple, str | None] = {}
    for operacao in ("SAIDA", "ENTRADA"):
        for mov in service._documentos(db, filial.id, operacao, inicio, fim):
            data = mov.data_emissao
            for it in mov.itens:
                ncm = it.produto.ncm
                chave = (ncm, data, operacao)
                if chave not in cache:
                    c = classificacao_vigente(db, ncm, data, operacao) if ncm else None
                    cache[chave] = c.beneficio_fiscal if c else None
                cbenef = cache[chave]
                if not cbenef:
                    continue
                base_op = it.valor_bruto - it.valor_desconto + it.valor_frete + it.valor_seguro + it.valor_outras
                reducao = q((base_op - it.bc_icms) * it.aliq_icms / 100) if (it.cst_icms or "")[-2:] in ("20", "70") \
                    and it.bc_icms < base_op else ZERO
                g = grupos[(cbenef, operacao)]
                g["documentos"].add(mov.id)
                g["itens"] += 1
                g["csts"].add(it.cst_icms)
                g["valor_operacao"] += base_op
                g["icms_desonerado"] += it.valor_icms_desonerado
                g["reducao_base"] += reducao
                g["beneficio"] += it.valor_icms_desonerado + reducao
    linhas = [{"cbenef": cb, "operacao": op, "documentos": len(g["documentos"]), "itens": g["itens"],
               "csts": sorted(c for c in g["csts"] if c), "valor_operacao": q(g["valor_operacao"]),
               "icms_desonerado": q(g["icms_desonerado"]), "reducao_base": q(g["reducao_base"]),
               "beneficio": q(g["beneficio"])} for (cb, op), g in sorted(grupos.items())]
    return {"periodo": {"de": inicio, "ate": fim}, "linhas": linhas,
            "total_beneficio": q(sum((l["beneficio"] for l in linhas), Decimal(0)))}
