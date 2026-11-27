from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, ultimo_dia_mes
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.core.models import Filial
from app.modules.fiscal import calculo, reforma
from app.modules.fiscal.models import AjusteApuracao, AliquotaUF, ApuracaoFiscal, RegraFiscal

IMPOSTOS = ("ICMS", "ICMS_ST", "IPI", "PIS", "COFINS")


def aliquota_uf(db: Session, uf: str) -> AliquotaUF | None:
    return db.get(AliquotaUF, uf)


def resolver_regra(db: Session, *, operacao: str, tipo_id: int, uf_destino: str, produto: Produto,
                   contribuinte: int, filial=None, data=None) -> RegraFiscal:
    """Escolhe a regra ativa compatível de maior prioridade e, no empate, a mais específica.
    Regra com escopo versionado (FIS-002) só vale publicada, na vigência e no escopo da filial."""
    from app.modules.fiscal.regras_escopo import aplicavel
    melhor, melhor_chave = None, None
    candidatas = []  # claude-2 — duas regras igualmente boas: o sistema não escolhe sozinho
    for r in db.scalars(select(RegraFiscal).where(RegraFiscal.ativo, RegraFiscal.operacao == operacao)):
        if not aplicavel(db, r, data, filial):
            continue
        pontos = 0
        if r.tipo_movimento_id is not None:
            if r.tipo_movimento_id != tipo_id:
                continue
            pontos += 8
        if r.ncm_prefixo:
            if not (produto.ncm or "").startswith(r.ncm_prefixo):
                continue
            pontos += 4 + len(r.ncm_prefixo)
        if r.grupo_estoque_id is not None:
            if r.grupo_estoque_id != produto.grupo_id:
                continue
            pontos += 3
        if r.uf_destino:
            if r.uf_destino != uf_destino:
                continue
            pontos += 2
        if r.contribuinte is not None:
            if r.contribuinte != contribuinte:
                continue
            pontos += 1
        chave = (r.prioridade, pontos, -r.id)
        candidatas.append((r, chave[:2]))
        if melhor_chave is None or chave > melhor_chave:
            melhor, melhor_chave = r, chave
    iguais = [r for r, k in candidatas if melhor_chave is not None and k == melhor_chave[:2] and r is not melhor]
    if iguais:  # claude-2
        raise RegraNegocio(f"Duas regras fiscais servem igualmente para o produto {produto.codigo} (NCM {produto.ncm}) "
                           f"para {uf_destino}: \"{melhor.descricao}\" e \"{iguais[0].descricao}\". O setor fiscal "
                           "precisa ajustar a prioridade ou o filtro de uma delas")
    if melhor is None:
        raise RegraNegocio(f"Nenhuma regra fiscal de {operacao.lower()} atende o produto {produto.codigo} "
                           f"(NCM {produto.ncm}) para {uf_destino}")
    melhor._ncm_produto = produto.ncm  # transitório: regra_calculo leva o NCM para a redução de IBS/CBS
    return melhor


def regra_calculo(r: RegraFiscal) -> calculo.Regra:
    return calculo.Regra(
        cfop_interno=r.cfop_interno, cfop_interestadual=r.cfop_interestadual, cst_icms=r.cst_icms,
        aliq_icms=r.aliq_icms, red_bc_icms=r.red_bc_icms, mva_st=r.mva_st, aliq_icms_st=r.aliq_icms_st,
        red_bc_st=r.red_bc_st, ajusta_mva=r.ajusta_mva, cst_ipi=r.cst_ipi, aliq_ipi=r.aliq_ipi, cst_pis=r.cst_pis,
        aliq_pis=r.aliq_pis, cst_cofins=r.cst_cofins, aliq_cofins=r.aliq_cofins, credita_icms=r.credita_icms,
        credita_pis_cofins=r.credita_pis_cofins, p_cred_sn=r.p_cred_sn,
        ncm=getattr(r, "_ncm_produto", None))


def contexto(db: Session, operacao: str, filial: Filial, parceiro: Parceiro,
             data: date | None = None) -> calculo.Contexto:  # claude-2 — data: alíquotas da reforma pela data de emissão
    if operacao == "SAIDA":
        uf_origem, uf_destino = filial.uf, parceiro.uf
        contribuinte, consumidor_final = parceiro.contribuinte_icms, parceiro.consumidor_final
    else:  # entrada de terceiros: o fornecedor é o emitente e a filial, a destinatária
        uf_origem, uf_destino = parceiro.uf, filial.uf
        contribuinte, consumidor_final = 1, False
    origem, destino = aliquota_uf(db, uf_origem), aliquota_uf(db, uf_destino)
    return calculo.Contexto(
        operacao=operacao, uf_origem=uf_origem, uf_destino=uf_destino, crt_filial=filial.crt,
        regime_pis_cofins=filial.regime_pis_cofins, contribuinte_ipi=filial.contribuinte_ipi,
        dest_contribuinte=contribuinte, dest_consumidor_final=consumidor_final,
        aliq_interna_origem=origem.aliquota_interna if origem else None,
        aliq_interna_destino=destino.aliquota_interna if destino else None,
        fcp_destino=destino.fcp if destino else ZERO,
        difal_base_dupla=destino.difal_base_dupla if destino else True,
        **reforma.campos_contexto(db, data or date.today()))


# ---- Períodos e apuração ----------------------------------------------------

def periodo_fechado(db: Session, filial_id: int, data: date) -> bool:
    return bool(db.scalar(select(func.count()).select_from(ApuracaoFiscal).where(
        ApuracaoFiscal.filial_id == filial_id, ApuracaoFiscal.ano == data.year, ApuracaoFiscal.mes == data.month)))


def exigir_periodo_aberto(db: Session, filial_id: int, data: date) -> None:
    if periodo_fechado(db, filial_id, data):
        raise RegraNegocio(f"Apuração fiscal de {data.month:02d}/{data.year} está fechada; "
                           "reabra a apuração para alterar documentos do período")


def _documentos(db: Session, filial_id: int, operacao: str, inicio: date, fim: date, incluir_cancelados=False):
    from app.modules.movimentos.models import CANCELADO, Movimento, TipoMovimento
    data_ref = Movimento.data_entrada_saida if operacao == "ENTRADA" else Movimento.data_emissao
    stmt = (select(Movimento).join(TipoMovimento, Movimento.tipo_id == TipoMovimento.id)
            .where(Movimento.filial_id == filial_id, TipoMovimento.efeito_fiscal == operacao,
                   Movimento.data_conclusao.is_not(None), data_ref >= inicio, data_ref <= fim)
            .order_by(data_ref, Movimento.numero))
    if not incluir_cancelados:
        stmt = stmt.where(Movimento.status != CANCELADO)
    return list(db.scalars(stmt).unique())


def livro(db: Session, filial_id: int, operacao: str, inicio: date, fim: date) -> dict:
    """Registro de Entradas/Saídas: um registro por documento x CFOP x alíquota."""
    linhas, por_cfop = [], defaultdict(lambda: defaultdict(lambda: ZERO))
    for mov in _documentos(db, filial_id, operacao, inicio, fim, incluir_cancelados=True):
        cancelado = mov.status == "CANCELADO"
        grupos = defaultdict(lambda: defaultdict(lambda: ZERO))
        for it in mov.itens:
            g = grupos[(it.cfop, it.aliq_icms)]
            g["valor_contabil"] += it.valor_total
            g["bc_icms"] += it.bc_icms
            g["icms"] += it.valor_icms
            g["ipi"] += it.valor_ipi
            g["icms_st"] += it.valor_icms_st
            if not it.valor_icms:
                chave = "isentas" if (it.cst_icms or "")[-2:] in ("40", "41", "02", "03") else "outras"
                g[chave] += it.valor_total
        for (cfop, aliq), g in grupos.items():
            if cancelado:
                g = defaultdict(lambda: ZERO)
            linha = {"data": mov.data_entrada_saida if operacao == "ENTRADA" else mov.data_emissao,
                     "especie": "NFE" if mov.tipo.modelo == "55" else mov.tipo.modelo, "serie": mov.serie,
                     "numero": mov.numero, "chave": mov.chave_acesso, "parceiro": mov.parceiro_nome,
                     "uf": mov.parceiro.uf if mov.parceiro else None, "cfop": cfop, "aliquota": aliq,
                     "cancelado": cancelado, **{k: q(g[k]) for k in
                                                ("valor_contabil", "bc_icms", "icms", "isentas", "outras", "ipi",
                                                 "icms_st")}}
            linhas.append(linha)
            if not cancelado:
                for k in ("valor_contabil", "bc_icms", "icms", "isentas", "outras", "ipi", "icms_st"):
                    por_cfop[cfop][k] += g[k]
    from app.modules.fiscal.documentos_service import complementares_periodo
    from app.modules.movimentos.models import Movimento
    for c in complementares_periodo(db, filial_id, inicio, fim):  # NF-e complementar entra no livro da operação
        origem = db.get(Movimento, c.movimento_origem_id)
        if origem.tipo.efeito_fiscal != operacao:
            continue
        cancelado = c.estado == "CANCELADO"
        valores = {"valor_contabil": c.valor_total, "bc_icms": c.bc_icms, "icms": c.valor_icms, "isentas": ZERO,
                   "outras": ZERO, "ipi": c.valor_ipi, "icms_st": c.valor_icms_st}
        if cancelado:
            valores = {k: ZERO for k in valores}
        linhas.append({"data": c.autorizado_em.date(), "especie": "NFE", "serie": c.serie, "numero": c.numero,
                       "chave": c.chave, "parceiro": origem.parceiro_nome, "uf": origem.parceiro.uf if origem.parceiro else None,
                       "cfop": c.cfop, "aliquota": None, "cancelado": cancelado, "complementar": True,
                       **{k: q(v) for k, v in valores.items()}})
        if not cancelado:
            for k, v in valores.items():
                por_cfop[c.cfop][k] += v
    resumo = [{"cfop": c, **{k: q(v) for k, v in vals.items()}} for c, vals in sorted(por_cfop.items())]
    return {"linhas": linhas, "resumo_cfop": resumo}


def _valores_periodo(db: Session, filial: Filial, imposto: str, inicio: date, fim: date) -> tuple[Decimal, Decimal]:
    debitos = creditos = ZERO
    for mov in _documentos(db, filial.id, "SAIDA", inicio, fim):
        for it in mov.itens:
            debitos += {"ICMS": it.valor_icms, "ICMS_ST": it.valor_icms_st, "IPI": it.valor_ipi,
                        "PIS": it.valor_pis, "COFINS": it.valor_cofins}[imposto]
    for mov in _documentos(db, filial.id, "ENTRADA", inicio, fim):
        for it in mov.itens:
            if imposto == "ICMS":
                creditos += it.credito_icms
            elif imposto == "ICMS_ST" and not mov.tipo.documento_terceiro:
                creditos += it.valor_icms_st  # devolução de venda com ST retido
            elif imposto == "IPI" and filial.contribuinte_ipi:
                creditos += it.valor_ipi
            elif imposto in ("PIS", "COFINS") and it.credito_pis_cofins:
                creditos += it.valor_pis if imposto == "PIS" else it.valor_cofins
    from app.modules.fiscal.documentos_service import complementares_periodo
    from app.modules.movimentos.models import Movimento
    for c in complementares_periodo(db, filial.id, inicio, fim):
        if c.estado != "AUTORIZADO":
            continue
        saida = db.get(Movimento, c.movimento_origem_id).tipo.efeito_fiscal == "SAIDA"
        valor = {"ICMS": c.valor_icms, "ICMS_ST": c.valor_icms_st, "IPI": c.valor_ipi}.get(imposto, ZERO)
        if saida:
            debitos += valor
    if imposto == "IPI" and not filial.contribuinte_ipi:
        debitos = ZERO
    return q(debitos), q(creditos)


def apurar(db: Session, filial: Filial, imposto: str, ano: int, mes: int) -> dict:
    if imposto not in IMPOSTOS:
        raise RegraNegocio("Imposto inválido")
    fechada = db.scalar(select(ApuracaoFiscal).where(
        ApuracaoFiscal.filial_id == filial.id, ApuracaoFiscal.imposto == imposto,
        ApuracaoFiscal.ano == ano, ApuracaoFiscal.mes == mes))
    avisos = []
    if filial.crt in (1, 2) and imposto != "ICMS_ST":
        avisos.append("Filial optante do Simples Nacional: tributos recolhidos no DAS; apuração apenas informativa")
    if imposto in ("PIS", "COFINS") and filial.regime_pis_cofins == "CUMULATIVO":
        avisos.append("Regime cumulativo: não há créditos de PIS/COFINS")
    inicio, fim = date(ano, mes, 1), ultimo_dia_mes(ano, mes)
    debitos, creditos = _valores_periodo(db, filial, imposto, inicio, fim)
    a_ant, m_ant = (ano, mes - 1) if mes > 1 else (ano - 1, 12)
    anterior = db.scalar(select(ApuracaoFiscal.saldo_credor_transportar).where(
        ApuracaoFiscal.filial_id == filial.id, ApuracaoFiscal.imposto == imposto,
        ApuracaoFiscal.ano == a_ant, ApuracaoFiscal.mes == m_ant)) or ZERO
    ajustes = defaultdict(lambda: ZERO)
    for a in db.scalars(select(AjusteApuracao).where(
            AjusteApuracao.filial_id == filial.id, AjusteApuracao.imposto == imposto,
            AjusteApuracao.ano == ano, AjusteApuracao.mes == mes)):
        ajustes[a.tipo] += a.valor
    aj_deb = ajustes["OUTROS_DEBITOS"] + ajustes["ESTORNO_CREDITO"]
    aj_cred = ajustes["OUTROS_CREDITOS"] + ajustes["ESTORNO_DEBITO"]
    saldo = debitos + aj_deb - (creditos + aj_cred + anterior)
    a_recolher = max(ZERO, saldo - ajustes["DEDUCAO"]) if saldo > 0 else ZERO
    credor = -saldo if saldo < 0 else ZERO
    return {"imposto": imposto, "ano": ano, "mes": mes, "debitos": debitos, "creditos": creditos,
            "saldo_credor_anterior": q(anterior), "ajustes_debito": q(aj_deb), "ajustes_credito": q(aj_cred),
            "deducoes": q(ajustes["DEDUCAO"]), "a_recolher": q(a_recolher), "saldo_credor_transportar": q(credor),
            "fechada": fechada is not None, "avisos": avisos}


def fechar(db: Session, filial: Filial, imposto: str, ano: int, mes: int) -> ApuracaoFiscal:
    r = apurar(db, filial, imposto, ano, mes)
    if r["fechada"]:
        raise RegraNegocio("Apuração já fechada")
    a_ant, m_ant = (ano, mes - 1) if mes > 1 else (ano - 1, 12)
    houve_anterior = db.scalar(select(func.count()).select_from(ApuracaoFiscal).where(
        ApuracaoFiscal.filial_id == filial.id, ApuracaoFiscal.imposto == imposto))
    if houve_anterior and not db.scalar(select(func.count()).select_from(ApuracaoFiscal).where(
            ApuracaoFiscal.filial_id == filial.id, ApuracaoFiscal.imposto == imposto,
            ApuracaoFiscal.ano == a_ant, ApuracaoFiscal.mes == m_ant)):
        raise RegraNegocio(f"Feche antes a apuração de {m_ant:02d}/{a_ant}")
    ap = ApuracaoFiscal(filial_id=filial.id, imposto=imposto, ano=ano, mes=mes, debitos=r["debitos"],
                        creditos=r["creditos"], saldo_credor_anterior=r["saldo_credor_anterior"],
                        ajustes_debito=r["ajustes_debito"], ajustes_credito=r["ajustes_credito"],
                        a_recolher=r["a_recolher"], saldo_credor_transportar=r["saldo_credor_transportar"],
                        data_fechamento=date.today())
    db.add(ap)
    db.flush()
    return ap


def reabrir(db: Session, filial: Filial, imposto: str, ano: int, mes: int) -> None:
    ap = db.scalar(select(ApuracaoFiscal).where(
        ApuracaoFiscal.filial_id == filial.id, ApuracaoFiscal.imposto == imposto,
        ApuracaoFiscal.ano == ano, ApuracaoFiscal.mes == mes))
    if ap is None:
        raise RegraNegocio("Apuração não está fechada")
    posterior = db.scalar(select(func.count()).select_from(ApuracaoFiscal).where(
        ApuracaoFiscal.filial_id == filial.id, ApuracaoFiscal.imposto == imposto,
        (ApuracaoFiscal.ano * 100 + ApuracaoFiscal.mes) > ano * 100 + mes))
    if posterior:
        raise RegraNegocio("Reabra antes as apurações posteriores")
    db.delete(ap)
    db.flush()


def difal_por_uf(db: Session, filial: Filial, ano: int, mes: int) -> list[dict]:
    totais = defaultdict(lambda: [ZERO, ZERO])
    for mov in _documentos(db, filial.id, "SAIDA", date(ano, mes, 1), ultimo_dia_mes(ano, mes)):
        for it in mov.itens:
            if it.valor_difal or it.valor_fcp_destino:
                totais[mov.parceiro.uf][0] += it.valor_difal
                totais[mov.parceiro.uf][1] += it.valor_fcp_destino
    return [{"uf": uf, "difal": q(v[0]), "fcp": q(v[1])} for uf, v in sorted(totais.items())]
