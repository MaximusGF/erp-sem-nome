"""Conciliações e malha fiscal (fiscalização eletrônica).

- Fiscal × contábil: cada documento escriturado tem de ter o lançamento dos eventos contábeis do seu tipo, com as
  mesmas contas e valores; um documento cancelado não pode manter lançamento vivo.
- Fiscal × financeiro: os títulos do documento (mais as compensações, nas devoluções) somam o valor da nota;
  documento cancelado não pode manter título vivo.
- Reconciliação de livros: livro de entradas/saídas × apuração × XML autorizado.
- Estado integrado: por documento, onde ele está (fiscal, livro, financeiro, contábil, apuração).
- Malha: os cruzamentos que o fisco faz — notas emitidas contra a filial e não escrituradas, entradas de nota
  cancelada na SEFAZ, retenções sem EFD-Reinf, apurações vencidas abertas, créditos indevidos.
"""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, ultimo_dia_mes
from app.modules.fiscal import service

TOLERANCIA = Decimal("0.01")
ORIGEM = "MOVIMENTO"


def _periodo(inicio: date, fim: date) -> None:
    if fim < inicio:
        raise RegraNegocio("Data final anterior à inicial")
    if (fim - inicio).days > 366:
        raise RegraNegocio("Concilie no máximo um ano por vez")


def _docs(db: Session, filial_id: int, inicio: date, fim: date, incluir_cancelados: bool = True):
    return [(op, m) for op in ("SAIDA", "ENTRADA")
            for m in service._documentos(db, filial_id, op, inicio, fim, incluir_cancelados=incluir_cancelados)]


def _ref(mov) -> dict:
    return {"movimento_id": mov.id, "tipo": mov.tipo.codigo, "numero": mov.numero, "serie": mov.serie,
            "parceiro": mov.parceiro_nome, "data": mov.data_emissao, "valor": mov.valor_total,
            "link": f"/movimentos/{mov.id}"}


# ---- fiscal × contábil ---------------------------------------------------------------------------

def _valores_contabeis(mov) -> dict[str, Decimal]:
    """Os mesmos campos que o movimento entrega à contabilização por eventos."""
    return {
        "TOTAL": mov.valor_total, "PRODUTOS": mov.valor_produtos - mov.valor_desconto, "CUSTO": mov.valor_custo,
        "ICMS": mov.valor_icms, "ICMS_ST": mov.valor_icms_st, "IPI": mov.valor_ipi, "PIS": mov.valor_pis,
        "COFINS": mov.valor_cofins, "DIFAL": mov.valor_difal + mov.valor_fcp_destino, "FRETE": mov.valor_frete,
        "DESCONTO": mov.valor_desconto,
        "ICMS_CREDITO": sum((i.credito_icms for i in mov.itens), ZERO),
        "PIS_CREDITO": sum((i.valor_pis for i in mov.itens if i.credito_pis_cofins), ZERO),
        "COFINS_CREDITO": sum((i.valor_cofins for i in mov.itens if i.credito_pis_cofins), ZERO),
    }


def _lancamentos_vivos(db: Session, mov_id: int):
    from app.modules.contabil.models import Lancamento
    return list(db.scalars(select(Lancamento).where(Lancamento.origem == ORIGEM, Lancamento.origem_id == mov_id,
                                                    Lancamento.estornado.is_(False),
                                                    Lancamento.estorno_de_id.is_(None))))


def conciliar_contabil(db: Session, filial, inicio: date, fim: date) -> dict:
    from app.modules.contabil import service as contabil
    from app.modules.contabil.models import EventoContabil
    _periodo(inicio, fim)
    coligada_id = filial.coligada_id
    eventos_por_tipo: dict[int, list] = {}
    divergencias, conciliados = [], 0
    totais = defaultdict(lambda: {"fiscal": ZERO, "contabil": ZERO})
    for _, mov in _docs(db, filial.id, inicio, fim):
        lancs = _lancamentos_vivos(db, mov.id)
        if mov.status == "CANCELADO":
            if lancs:
                divergencias.append({**_ref(mov), "tipo_divergencia": "CANCELADO_COM_LANCAMENTO",
                                     "mensagem": "Documento cancelado com lançamento contábil não estornado"})
            continue
        if mov.tipo_id not in eventos_por_tipo:
            eventos_por_tipo[mov.tipo_id] = list(db.scalars(select(EventoContabil).where(
                EventoContabil.tipo_movimento_id == mov.tipo_id, EventoContabil.coligada_id == coligada_id)
                .order_by(EventoContabil.sequencia)))
        eventos = eventos_por_tipo[mov.tipo_id]
        if not eventos:
            divergencias.append({**_ref(mov), "tipo_divergencia": "TIPO_SEM_EVENTO",
                                 "mensagem": f"Tipo {mov.tipo.codigo} sem eventos contábeis: documento não contabiliza"})
            continue
        if not lancs:
            divergencias.append({**_ref(mov), "tipo_divergencia": "SEM_LANCAMENTO",
                                 "mensagem": "Documento escriturado sem lançamento contábil"})
            continue
        partidas = defaultdict(lambda: ZERO)
        for lanc in lancs:
            for p in lanc.partidas:
                partidas[(p.conta_id, p.tipo)] += p.valor
        valores = _valores_contabeis(mov)
        faltas = []
        esperado = defaultdict(lambda: ZERO)
        for ev in eventos:
            valor = q(valores.get(ev.campo, ZERO))
            if valor <= 0:
                continue
            debito = ev.conta_debito_id or contabil.conta_parametro(db, coligada_id, ev.debito_parametro or "")
            credito = ev.conta_credito_id or contabil.conta_parametro(db, coligada_id, ev.credito_parametro or "")
            esperado[(debito, "D")] += valor
            esperado[(credito, "C")] += valor
            totais[ev.campo]["fiscal"] += valor
        for chave, valor in esperado.items():
            achado = partidas.get(chave, ZERO)
            if abs(achado - valor) > TOLERANCIA:
                faltas.append({"conta_id": chave[0], "natureza": chave[1], "esperado": q(valor), "lancado": q(achado)})
        for ev in eventos:
            valor = q(valores.get(ev.campo, ZERO))
            if valor > 0 and not faltas:
                totais[ev.campo]["contabil"] += valor
        if faltas:
            divergencias.append({**_ref(mov), "tipo_divergencia": "VALOR_DIVERGENTE", "contas": faltas,
                                 "mensagem": "Lançamento contábil não bate com os valores fiscais do documento"})
        else:
            conciliados += 1
    return {"periodo": {"de": inicio, "ate": fim}, "conciliados": conciliados, "divergencias": divergencias,
            "por_campo": [{"campo": c, "fiscal": q(v["fiscal"]), "contabil": q(v["contabil"]),
                           "diferenca": q(v["fiscal"] - v["contabil"])} for c, v in sorted(totais.items())]}


# ---- fiscal × financeiro -------------------------------------------------------------------------

def _financeiro_do_documento(db: Session, mov) -> dict:
    from app.modules.financeiro.models import CANCELADO, Baixa, Titulo
    titulos = list(db.scalars(select(Titulo).where(Titulo.origem == ORIGEM, Titulo.origem_id == mov.id)))
    vivos = [t for t in titulos if t.status != CANCELADO]
    compensado = db.scalar(select(func.coalesce(func.sum(Baixa.valor), 0)).where(
        Baixa.movimento_id == mov.id, Baixa.tipo == "COMPENSACAO", Baixa.estornada.is_(False))) or ZERO
    return {"titulos": [{"id": t.id, "numero": t.numero, "parcela": t.parcela, "valor": t.valor, "status": t.status}
                        for t in titulos],
            "valor_titulos": q(sum((t.valor for t in vivos), ZERO)), "compensado": q(Decimal(compensado)),
            "vivos": len(vivos)}


def conciliar_financeiro(db: Session, filial, inicio: date, fim: date) -> dict:
    _periodo(inicio, fim)
    divergencias, conciliados = [], 0
    for _, mov in _docs(db, filial.id, inicio, fim):
        fin = _financeiro_do_documento(db, mov)
        if mov.status == "CANCELADO":
            if fin["vivos"]:
                divergencias.append({**_ref(mov), **fin, "tipo_divergencia": "CANCELADO_COM_TITULO",
                                     "mensagem": "Documento cancelado com título não cancelado"})
            continue
        if mov.tipo.efeito_financeiro == "NENHUM" and not mov.tipo.devolucao:
            if fin["vivos"]:
                divergencias.append({**_ref(mov), **fin, "tipo_divergencia": "TITULO_INDEVIDO",
                                     "mensagem": "Tipo sem efeito financeiro com título gerado"})
            continue
        cobrado = fin["valor_titulos"] + (fin["compensado"] if mov.tipo.devolucao else ZERO)
        if not fin["titulos"] and not fin["compensado"]:
            divergencias.append({**_ref(mov), **fin, "tipo_divergencia": "SEM_TITULO",
                                 "mensagem": "Documento com efeito financeiro sem título"})
        elif abs(cobrado - mov.valor_total) > TOLERANCIA:
            divergencias.append({**_ref(mov), **fin, "tipo_divergencia": "VALOR_DIVERGENTE",
                                 "diferenca": q(mov.valor_total - cobrado),
                                 "mensagem": f"Títulos somam {cobrado} para nota de {mov.valor_total}"})
        else:
            conciliados += 1
    return {"periodo": {"de": inicio, "ate": fim}, "conciliados": conciliados, "divergencias": divergencias}


# ---- reconciliação de livros ---------------------------------------------------------------------

def _totais_xml(xml: str) -> dict | None:
    from defusedxml import ElementTree as ET
    ns = {"n": "http://www.portalfiscal.inf.br/nfe"}
    try:
        raiz = ET.fromstring(xml.encode() if isinstance(xml, str) else xml)
    except Exception:  # noqa: BLE001
        return None
    tot = raiz.find(".//n:total/n:ICMSTot", ns)
    if tot is None:
        return None
    return {k: Decimal(tot.findtext(f"n:{tag}", "0", ns)) for k, tag in
            (("valor_total", "vNF"), ("icms", "vICMS"), ("ipi", "vIPI"), ("icms_st", "vST"))}


def reconciliar_livros(db: Session, filial, ano: int, mes: int) -> dict:
    """Livro × apuração (ICMS, IPI) e livro × XML autorizado, documento a documento."""
    inicio, fim = date(ano, mes, 1), ultimo_dia_mes(ano, mes)
    comparacoes = []
    livros = {op: service.livro(db, filial.id, op, inicio, fim) for op in ("SAIDA", "ENTRADA")}
    for imposto, campo in (("ICMS", "icms"), ("IPI", "ipi")):
        apur = service.apurar(db, filial, imposto, ano, mes)
        debito_livro = q(sum((l[campo] for l in livros["SAIDA"]["linhas"] if not l["cancelado"]), ZERO))
        comparacoes.append({"imposto": imposto, "lado": "DEBITO", "livro": debito_livro, "apuracao": apur["debitos"],
                            "diferenca": q(debito_livro - apur["debitos"])})
        if imposto == "ICMS":
            credito_doc = q(sum((it.credito_icms for m in service._documentos(db, filial.id, "ENTRADA", inicio, fim)
                                 for it in m.itens), ZERO))
            comparacoes.append({"imposto": imposto, "lado": "CREDITO", "livro": credito_doc,
                                "apuracao": apur["creditos"], "diferenca": q(credito_doc - apur["creditos"])})
    divergencias_xml = []
    for mov in service._documentos(db, filial.id, "SAIDA", inicio, fim):
        xml = mov.xml_autorizado or (mov.xml_nfe if mov.status_nfe == "AUTORIZADA" else None)
        if not mov.tipo.emite_nfe or not xml:
            continue
        t = _totais_xml(xml)
        if t is None:
            continue
        erp = {"valor_total": mov.valor_total, "icms": mov.valor_icms, "ipi": mov.valor_ipi, "icms_st": mov.valor_icms_st}
        dif = {k: q(erp[k] - t[k]) for k in erp if abs(erp[k] - t[k]) > TOLERANCIA}
        if dif:
            divergencias_xml.append({**_ref(mov), "diferencas": dif,
                                     "mensagem": "Valores do documento diferentes do XML autorizado"})
    return {"ano": ano, "mes": mes, "comparacoes": comparacoes, "divergencias_xml": divergencias_xml,
            "resumo_cfop": {op: livros[op]["resumo_cfop"] for op in livros},
            "ok": all(abs(c["diferenca"]) <= TOLERANCIA for c in comparacoes) and not divergencias_xml}


# ---- estado integrado ----------------------------------------------------------------------------

def estado_integrado(db: Session, filial, inicio: date, fim: date) -> dict:
    """Situação de cada documento em todas as frentes; INTEGRADO quando não há pendência em nenhuma."""
    _periodo(inicio, fim)
    from app.modules.contabil.models import EventoContabil
    fechados = {}
    linhas, contagem = [], defaultdict(int)
    for op, mov in _docs(db, filial.id, inicio, fim):
        pend = []
        if mov.status == "CANCELADO":
            fiscal = "CANCELADO"
        elif mov.tipo.emite_nfe:
            fiscal = mov.status_nfe
            if mov.status_nfe != "AUTORIZADA":
                pend.append(f"NF-e {mov.status_nfe.lower()}")
        else:
            fiscal = "ESCRITURADO" if op == "ENTRADA" else "SEM_DOCUMENTO_ELETRONICO"
            if op == "ENTRADA" and mov.tipo.documento_terceiro and not mov.chave_acesso:
                pend.append("entrada sem chave de acesso")
        fin = _financeiro_do_documento(db, mov)
        lancs = _lancamentos_vivos(db, mov.id)
        tem_evento = db.scalar(select(func.count()).select_from(EventoContabil).where(
            EventoContabil.tipo_movimento_id == mov.tipo_id, EventoContabil.coligada_id == filial.coligada_id))
        if mov.status == "CANCELADO":
            financeiro = "CANCELADO" if not fin["vivos"] else "PENDENTE"
            contabil = "ESTORNADO" if not lancs else "PENDENTE"
            if fin["vivos"]:
                pend.append("título vivo de documento cancelado")
            if lancs:
                pend.append("lançamento vivo de documento cancelado")
        else:
            precisa_fin = mov.tipo.efeito_financeiro != "NENHUM" or mov.tipo.devolucao
            if not precisa_fin:
                financeiro = "NAO_SE_APLICA"
            elif fin["titulos"] or fin["compensado"]:
                cobrado = fin["valor_titulos"] + (fin["compensado"] if mov.tipo.devolucao else ZERO)
                financeiro = "OK" if abs(cobrado - mov.valor_total) <= TOLERANCIA else "DIVERGENTE"
                if financeiro == "DIVERGENTE":
                    pend.append("títulos não somam o valor da nota")
            else:
                financeiro = "PENDENTE"
                pend.append("sem título")
            if not tem_evento:
                contabil = "NAO_SE_APLICA"
            elif lancs:
                contabil = "OK"
            else:
                contabil = "PENDENTE"
                pend.append("sem lançamento contábil")
        data_ref = mov.data_entrada_saida if op == "ENTRADA" else mov.data_emissao
        chave = (data_ref.year, data_ref.month)
        if chave not in fechados:
            fechados[chave] = service.periodo_fechado(db, filial.id, data_ref)
        estado = "INTEGRADO" if not pend else "PENDENTE"
        contagem[estado] += 1
        linhas.append({**_ref(mov), "operacao": op, "fiscal": fiscal, "financeiro": financeiro, "contabil": contabil,
                       "apuracao": "FECHADA" if fechados[chave] else "ABERTA", "estado": estado, "pendencias": pend})
    return {"periodo": {"de": inicio, "ate": fim}, "resumo": dict(contagem), "documentos": linhas}


# ---- malha fiscal --------------------------------------------------------------------------------

def _achado(severidade: str, regra: str, mensagem: str, referencia=None, link=None, valor=None) -> dict:
    return {"severidade": severidade, "regra": regra, "mensagem": mensagem, "referencia": referencia, "link": link,
            "valor": valor}


def malha(db: Session, filial, inicio: date, fim: date, hoje: date | None = None) -> dict:
    """Cruzamentos de fiscalização eletrônica, além da auditoria de documentos e regras."""
    from app.modules.fiscal import gestao
    from app.modules.fiscal.apuracao_models import LoteReinf
    from app.modules.fiscal.models import ApuracaoFiscal, DocumentoRecebido, RetencaoAplicada
    from app.modules.financeiro.models import Titulo
    from app.modules.movimentos.models import Movimento
    _periodo(inicio, fim)
    hoje = hoje or date.today()
    achados = []

    # 1) NF-e emitidas contra a filial e não escrituradas (o fisco vê a nota; o livro não)
    for d in db.scalars(select(DocumentoRecebido).where(
            DocumentoRecebido.filial_id == filial.id, DocumentoRecebido.data_emissao >= inicio,
            DocumentoRecebido.data_emissao <= fim, DocumentoRecebido.situacao_sefaz == "AUTORIZADA")):
        if d.movimento_id is None and d.manifestacao not in ("DESCONHECIDA", "NAO_REALIZADA"):
            escriturada = db.scalar(select(Movimento.id).where(Movimento.chave_acesso == d.chave,
                                                               Movimento.status != "CANCELADO"))
            if escriturada is None:
                achados.append(_achado("ALTA", "NFE_RECEBIDA_NAO_ESCRITURADA",
                                       f"NF-e de {d.nome_emitente or d.cnpj_emitente} emitida contra a filial e não "
                                       "escriturada", d.chave, "/fiscal/recebidos", d.valor))
    # 2) entrada escriturada de nota cancelada na SEFAZ
    for d in db.scalars(select(DocumentoRecebido).where(DocumentoRecebido.filial_id == filial.id,
                                                        DocumentoRecebido.situacao_sefaz == "CANCELADA")):
        mov_id = d.movimento_id or db.scalar(select(Movimento.id).where(Movimento.chave_acesso == d.chave,
                                                                        Movimento.status != "CANCELADO"))
        if mov_id:
            mov = db.get(Movimento, mov_id)
            if mov is not None and mov.status != "CANCELADO":
                achados.append(_achado("ALTA", "ENTRADA_NOTA_CANCELADA", "Entrada escriturada de NF-e cancelada pelo "
                                       "emitente: estorne o crédito", d.chave, f"/movimentos/{mov_id}", d.valor))
    # 3) retenções da competência sem EFD-Reinf processada
    competencias = set()
    d0 = inicio.replace(day=1)
    while d0 <= fim:
        competencias.add(f"{d0:%Y-%m}")
        d0 = (d0 + timedelta(days=32)).replace(day=1)
    for comp in sorted(competencias):
        retido = db.scalar(select(func.coalesce(func.sum(RetencaoAplicada.valor), 0))
                           .join(Titulo, Titulo.id == RetencaoAplicada.titulo_id)
                           .where(RetencaoAplicada.competencia == comp, RetencaoAplicada.estornada.is_(False),
                                  RetencaoAplicada.dispensada.is_(False), Titulo.filial_id == filial.id)) or 0
        if not retido:
            continue
        ano_c, mes_c = map(int, comp.split("-"))
        prazo = date(ano_c + (mes_c == 12), mes_c % 12 + 1, 15)  # EFD-Reinf: dia 15 do mês seguinte
        processado = db.scalar(select(LoteReinf.id).where(LoteReinf.filial_id == filial.id,
                                                          LoteReinf.competencia == comp,
                                                          LoteReinf.estado == "PROCESSADO"))
        if processado is None:
            achados.append(_achado("ALTA" if hoje > prazo else "MEDIA", "REINF_PENDENTE",
                                   f"Retenções de {comp} sem EFD-Reinf processada (prazo {prazo:%d/%m/%Y})", comp,
                                   "/fiscal/reinf-envio", q(Decimal(retido))))
    # 4) apurações de meses vencidos ainda abertas
    m = inicio.replace(day=1)
    while m <= fim:
        prazo = ultimo_dia_mes(m.year, m.month) + timedelta(days=20)
        if hoje > prazo:
            fechadas = set(db.scalars(select(ApuracaoFiscal.imposto).where(
                ApuracaoFiscal.filial_id == filial.id, ApuracaoFiscal.ano == m.year, ApuracaoFiscal.mes == m.month)))
            impostos = ["ICMS", "PIS", "COFINS"] + (["IPI"] if filial.contribuinte_ipi else [])
            abertas = [i for i in impostos if i not in fechadas]
            if abertas and filial.crt == 3:
                achados.append(_achado("MEDIA", "APURACAO_ABERTA", f"Apuração de {m:%m/%Y} aberta: "
                                       f"{', '.join(abertas)}", f"{m:%Y-%m}", "/fiscal/apuracao"))
        m = (m + timedelta(days=32)).replace(day=1)
    # 4b) obrigações acessórias com prazo no período e não entregues
    from app.modules.fiscal import obrigacoes
    for o in (obrigacoes.vencidas(db, filial.id, inicio, min(fim, hoje), hoje) if hoje >= inicio else []):
        achados.append(_achado("ALTA", "OBRIGACAO_NAO_ENTREGUE", f"{o['codigo']} de {o['competencia']} venceu em "
                               f"{o['prazo']:%d/%m/%Y} sem entrega registrada", f"{o['codigo']} {o['competencia']}",
                               "/fiscal/obrigacoes-acessorias"))
    # 5) crédito em uso e consumo / crédito de PIS-COFINS no regime cumulativo
    from app.modules.fiscal.creditos import SEM_CREDITO_CFOP
    for mov in service._documentos(db, filial.id, "ENTRADA", inicio, fim):
        for it in mov.itens:
            if (it.cfop or "")[1:] in SEM_CREDITO_CFOP and it.credito_icms:
                achados.append(_achado("ALTA", "CREDITO_USO_CONSUMO", f"Item {it.item}: crédito de ICMS em CFOP "
                                       f"{it.cfop} (uso e consumo)", f"{mov.tipo.codigo} nº {mov.numero}",
                                       f"/movimentos/{mov.id}", it.credito_icms))
            if it.credito_pis_cofins and filial.regime_pis_cofins == "CUMULATIVO":
                achados.append(_achado("ALTA", "CREDITO_PIS_COFINS_CUMULATIVO", f"Item {it.item}: crédito de "
                                       "PIS/COFINS em regime cumulativo", f"{mov.tipo.codigo} nº {mov.numero}",
                                       f"/movimentos/{mov.id}", it.valor_pis + it.valor_cofins))
    # 6) divergências de integração
    contabil = conciliar_contabil(db, filial, inicio, fim)
    for d in contabil["divergencias"]:
        if d["tipo_divergencia"] != "TIPO_SEM_EVENTO":
            achados.append(_achado("MEDIA", f"CONTABIL_{d['tipo_divergencia']}", d["mensagem"],
                                   f"{d['tipo']} nº {d['numero']}", d["link"], d["valor"]))
    for d in conciliar_financeiro(db, filial, inicio, fim)["divergencias"]:
        achados.append(_achado("MEDIA", f"FINANCEIRO_{d['tipo_divergencia']}", d["mensagem"],
                               f"{d['tipo']} nº {d['numero']}", d["link"], d["valor"]))
    auditoria = gestao.auditar(db, filial, inicio, fim)["achados"]
    for a in auditoria:
        achados.append({**a, "valor": None})
    ordem = {"ALTA": 0, "MEDIA": 1, "BAIXA": 2}
    achados.sort(key=lambda a: (ordem.get(a["severidade"], 3), a["regra"]))
    por_regra = defaultdict(int)
    for a in achados:
        por_regra[a["regra"]] += 1
    return {"periodo": {"de": inicio, "ate": fim}, "total": len(achados),
            "por_severidade": {s: sum(1 for a in achados if a["severidade"] == s) for s in ("ALTA", "MEDIA", "BAIXA")},
            "por_regra": dict(por_regra), "achados": achados}
