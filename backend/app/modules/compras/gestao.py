"""Gestão de suprimentos: homologação de fornecedores por categoria, avaliação periódica com métricas apuradas,
savings negociado × realizado, painel de compras com metas e a visão P2P única (da solicitação ao pagamento).
Sem commit: a rota confirma.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros import mestres
from app.modules.cadastros.models import Parceiro
from app.modules.compras import execucao
from app.modules.compras import service as base
from app.modules.compras import sourcing
from app.modules.compras.models import (
    APROVADA, EM_APROVACAO, OC_ABERTAS, OC_CANCELADA, Cotacao, OrdemCompra, Requisicao,
)
from app.modules.compras.models_p2p import (
    AvaliacaoCompras, AvaliacaoMetrica, CategoriaCompra, ContratoFornecimento, Devolucao, Divergencia,
    EventoCompras, FollowUp, HomologacaoCategoria, HomologacaoDocumento, MetaCompras, Negociacao, NotaFornecedor,
    OrdemCompraItem, Recebimento, Rfq, Saving, SavingItem,
)
from app.modules.core.models import Filial
from app.modules.financeiro import service as financeiro

PESOS_PADRAO = {"PRAZO": 30, "QUALIDADE": 40, "PRECO": 20, "REINCIDENCIA": 10}


# ---- Homologação por categoria (ERP-0052) ---------------------------------------------

def situacao_documento(d: HomologacaoDocumento, hoje: date | None = None) -> str:
    hoje = hoje or date.today()
    if d.status == "REJEITADO":
        return "REJEITADO"
    if not d.arquivo_nome:
        return "PENDENTE"
    if d.validade is not None and d.validade < hoje:
        return "VENCIDO"
    return "VALIDO"


def salvar_homologacao(db: Session, coligada_id: int, dados, usuario_id: int,
                       h: HomologacaoCategoria | None = None) -> HomologacaoCategoria:
    if h is not None and h.status != "EM_ANALISE":
        raise RegraNegocio("Só homologação em análise pode ser alterada")
    cat = db.get(CategoriaCompra, dados.categoria_id)
    if cat is None or cat.coligada_id != coligada_id:
        raise RegraNegocio("Categoria de compra inválida")
    f = db.get(Parceiro, dados.fornecedor_id)
    if f is None or not f.eh_fornecedor or f.coligada_id not in (None, coligada_id):
        raise RegraNegocio("Fornecedor inválido para a coligada")
    ativa = db.scalar(select(HomologacaoCategoria).where(
        HomologacaoCategoria.fornecedor_id == f.id, HomologacaoCategoria.categoria_id == cat.id,
        HomologacaoCategoria.status.in_(("EM_ANALISE", "APROVADA")),
        HomologacaoCategoria.id != (h.id if h else 0)))
    if ativa is not None:
        raise RegraNegocio(f"Já há homologação {ativa.status.lower()} deste fornecedor na categoria {cat.nome}")
    if h is None:
        h = HomologacaoCategoria(coligada_id=coligada_id, solicitante_id=usuario_id, status="EM_ANALISE")
        db.add(h)
    for campo in ("fornecedor_id", "categoria_id", "risco_compliance", "avaliacao_qualidade",
                  "dados_bancarios_confirmados", "parecer"):
        setattr(h, campo, getattr(dados, campo))
    exigidos = sourcing.documentos_da_categoria(cat)
    informados = {d.tipo.strip().upper(): d for d in dados.documentos}
    h.documentos.clear()
    db.flush()
    for tipo in list(dict.fromkeys(exigidos + list(informados))):
        d = informados.get(tipo)
        doc = HomologacaoDocumento(tipo=tipo, validade=d.validade if d else None,
                                   arquivo_nome=d.arquivo_nome if d else None, status="PENDENTE")
        doc.status = situacao_documento(doc)
        h.documentos.append(doc)
    db.flush()
    return h


def aprovar_homologacao(db: Session, h: HomologacaoCategoria, parecer: str | None, usuario_id: int
                        ) -> HomologacaoCategoria:
    if h.status != "EM_ANALISE":
        raise RegraNegocio("Só homologação em análise pode ser aprovada")
    f = db.get(Parceiro, h.fornecedor_id)
    if f.bloqueado:
        raise RegraNegocio(f"Fornecedor {f.nome} bloqueado no cadastro")
    cat = db.get(CategoriaCompra, h.categoria_id)
    for d in h.documentos:
        d.status = situacao_documento(d)
    exigidos = set(sourcing.documentos_da_categoria(cat))
    problemas = [f"{d.tipo} {d.status.lower()}" for d in h.documentos if d.tipo in exigidos and d.status != "VALIDO"]
    faltando = exigidos - {d.tipo for d in h.documentos}
    if problemas or faltando:
        raise RegraNegocio("Documentação exigida incompleta: " + ", ".join(problemas + sorted(faltando)))
    if not h.dados_bancarios_confirmados:
        raise RegraNegocio("Confirme os dados bancários do fornecedor antes de homologar")
    if h.avaliacao_qualidade is not None and h.avaliacao_qualidade < 60:
        raise RegraNegocio("Avaliação de qualidade abaixo de 60: não homologa")
    texto = (parecer or h.parecer or "").strip()
    if h.risco_compliance == "ALTO" and len(texto) < 20:
        raise RegraNegocio("Risco de compliance alto exige parecer fundamentado (mínimo de 20 caracteres)")
    validades = [d.validade for d in h.documentos if d.validade]
    h.validade = min(validades) if validades else date(date.today().year + 1, date.today().month,
                                                       min(date.today().day, 28))
    h.status, h.parecer, h.aprovado_por, h.aprovado_em = "APROVADA", texto[:500] or None, usuario_id, datetime.now()
    nota = "cadastro mestre sem processo de homologação"
    cadastro = mestres.homologacao(db, f.id)
    if cadastro is not None and cadastro.situacao == "EM_HOMOLOGACAO":
        try:
            mestres.mudar_situacao_fornecedor(db, cadastro, "HOMOLOGADO", usuario_id, None)
            nota = "cadastro mestre homologado"
        except RegraNegocio as exc:
            nota = f"cadastro mestre mantido em homologação: {exc}"
    base.evento(db, "HOMOLOGACAO", h.id, "Aprovada", f"{f.nome} em {cat.nome} até {h.validade:%d/%m/%Y}; {nota}",
                usuario_id=usuario_id)
    db.flush()
    return h


def mudar_situacao_homologacao(db: Session, h: HomologacaoCategoria, situacao: str, motivo: str,
                               usuario_id: int) -> HomologacaoCategoria:
    permitidas = {"REPROVADA": ("EM_ANALISE",), "SUSPENSA": ("APROVADA",), "EM_ANALISE": ("SUSPENSA", "REPROVADA")}
    if situacao not in permitidas or h.status not in permitidas[situacao]:
        raise RegraNegocio(f"Homologação {h.status.lower()} não passa a {situacao.lower()}")
    if len((motivo or "").strip()) < 5:
        raise RegraNegocio("Informe o motivo")
    if situacao == "EM_ANALISE" and db.scalar(select(HomologacaoCategoria.id).where(
            HomologacaoCategoria.fornecedor_id == h.fornecedor_id, HomologacaoCategoria.categoria_id == h.categoria_id,
            HomologacaoCategoria.status.in_(("EM_ANALISE", "APROVADA")), HomologacaoCategoria.id != h.id)):
        raise RegraNegocio("Já existe outra homologação ativa para o par fornecedor × categoria")
    h.status, h.parecer = situacao, motivo[:500]
    base.evento(db, "HOMOLOGACAO", h.id, situacao.capitalize(), motivo, usuario_id=usuario_id)
    db.flush()
    return h


# ---- Avaliação de fornecedores (ERP-0053) ---------------------------------------------

DIAS_RESPOSTA = 2  # V10 AUT-020: prazo para o fornecedor responder (confirmar ou recusar) a OC


def apurar_metricas(db: Session, coligada_id: int, fornecedor_id: int, inicio: date, fim: date) -> dict:
    filiais = [f.id for f in db.scalars(select(Filial).where(Filial.coligada_id == coligada_id))]
    ocs = {o.id: o for o in db.scalars(select(OrdemCompra).where(
        OrdemCompra.fornecedor_id == fornecedor_id, OrdemCompra.filial_id.in_(filiais or [0])))}
    recs = list(db.scalars(select(Recebimento).where(
        Recebimento.ordem_id.in_(list(ocs) or [0]), Recebimento.status == "ACEITO",
        Recebimento.data_conferencia >= inicio, Recebimento.data_conferencia <= fim)))
    no_prazo = sum(1 for r in recs if ocs[r.ordem_id].data_prometida is None
                   or r.data_conferencia <= ocs[r.ordem_id].data_prometida)
    entregue = sum((i.quantidade_entregue for r in recs for i in r.itens), ZERO)
    aceita = sum((i.quantidade_aceita for r in recs for i in r.itens), ZERO)
    # data do fato (conferência do recebimento ou emissão da nota), não o carimbo UTC da divergência
    data_fato = func.coalesce(Recebimento.data_conferencia, NotaFornecedor.emissao)
    reincidencias = db.scalar(select(func.count()).select_from(Divergencia)
                              .outerjoin(Recebimento, Recebimento.id == Divergencia.recebimento_id)
                              .outerjoin(NotaFornecedor, NotaFornecedor.id == Divergencia.nota_id).where(
        Divergencia.ordem_id.in_(list(ocs) or [0]), data_fato >= inicio, data_fato <= fim)) or 0
    # preço competitivo: menor total ÷ total do fornecedor, nas RFQs (com 2+ propostas) que ele disputou
    razoes = []
    for rfq in db.scalars(select(Rfq).where(Rfq.filial_id.in_(filiais or [0]), Rfq.status == "ADJUDICADA",
                                            func.date(Rfq.adjudicada_em) >= inicio,
                                            func.date(Rfq.adjudicada_em) <= fim)):
        ultimas: dict[int, Cotacao] = {}
        for c in sourcing.propostas(db, rfq):
            if c.fornecedor_id not in ultimas or c.rodada >= ultimas[c.fornecedor_id].rodada:
                ultimas[c.fornecedor_id] = c
        if len(ultimas) >= 2 and fornecedor_id in ultimas:
            menor = min(base.total_com_ipi(c) for c in ultimas.values())
            proprio = base.total_com_ipi(ultimas[fornecedor_id])
            if proprio > 0:
                razoes.append(menor / proprio * 100)
    # V10 AUT-020: resposta do fornecedor = OCs emitidas no período respondidas (confirmadas/recusadas) em até
    # DIAS_RESPOSTA dias ÷ OCs emitidas no período que já tiveram resposta; sem resposta no período não avalia
    respondidas = [o for o in ocs.values() if inicio <= o.data_emissao <= fim and o.confirmada_em is not None]
    rapidas = sum(1 for o in respondidas if (o.confirmada_em.date() - o.data_emissao).days <= DIAS_RESPOSTA)
    return {
        "ocs_respondidas": len(respondidas),
        "resposta": q(Decimal(rapidas) / len(respondidas) * 100) if respondidas else None,
        "recebimentos": len(recs),
        "entrega_no_prazo": q(Decimal(no_prazo) / len(recs) * 100) if recs else None,
        "qualidade": q(aceita / entregue * 100) if entregue else None,
        "reincidencias": int(reincidencias),
        "preco_competitivo": q(sum(razoes, ZERO) / len(razoes)) if razoes else None,
        "rfqs_disputadas": len(razoes),
    }


def _nota_final(metricas: list[AvaliacaoMetrica]) -> Decimal:
    validas = [m for m in metricas if m.nota is not None and m.peso > 0]
    peso = sum(m.peso for m in validas)
    if not peso:
        return ZERO
    return q(sum((Decimal(m.peso) * m.nota for m in validas), ZERO) / peso)


def _situacao(nota: Decimal) -> str:
    return "MANTER" if nota >= 80 else "ACOMPANHAR" if nota >= 60 else "SUSPENDER"


def criar_avaliacao(db: Session, coligada_id: int, dados, usuario_id: int) -> AvaliacaoCompras:
    if dados.fim < dados.inicio:
        raise RegraNegocio("Período inválido")
    f = db.get(Parceiro, dados.fornecedor_id)
    if f is None or not f.eh_fornecedor:
        raise RegraNegocio("Fornecedor inválido")
    m = apurar_metricas(db, coligada_id, f.id, dados.inicio, dados.fim)
    if not m["recebimentos"] and not m["rfqs_disputadas"]:
        raise RegraNegocio("Sem recebimentos nem cotações do fornecedor no período para avaliar")
    a = AvaliacaoCompras(coligada_id=coligada_id, fornecedor_id=f.id, inicio=dados.inicio, fim=dados.fim,
                         entrega_no_prazo=m["entrega_no_prazo"], qualidade=m["qualidade"],
                         reincidencias=m["reincidencias"], preco_competitivo=m["preco_competitivo"],
                         avaliador_id=usuario_id, status="RASCUNHO")
    notas = {"PRAZO": m["entrega_no_prazo"], "QUALIDADE": m["qualidade"], "PRECO": m["preco_competitivo"],
             "REINCIDENCIA": q(max(Decimal(0), Decimal(100 - 20 * m["reincidencias"]))) if m["recebimentos"] else None}
    evid = {"PRAZO": f"{m['recebimentos']} recebimento(s) aceito(s)", "QUALIDADE": "aceito ÷ entregue",
            "PRECO": f"{m['rfqs_disputadas']} RFQ(s) disputada(s)", "REINCIDENCIA": f"{m['reincidencias']} divergência(s)"}
    for metrica, peso in PESOS_PADRAO.items():
        a.metricas.append(AvaliacaoMetrica(metrica=metrica, peso=peso, nota=notas[metrica], evidencia=evid[metrica]))
    a.nota_final = _nota_final(a.metricas)
    a.situacao_homologacao = _situacao(a.nota_final)
    db.add(a)
    db.flush()
    return a


def atualizar_avaliacao(db: Session, a: AvaliacaoCompras, dados) -> AvaliacaoCompras:
    if a.status != "RASCUNHO":
        raise RegraNegocio("Avaliação concluída não é alterada")
    por_metrica = {m.metrica: m for m in a.metricas}
    for it in dados.metricas:
        m = por_metrica.get(it.metrica)
        if m is None:
            raise RegraNegocio(f"Métrica {it.metrica} inexistente")
        if it.nota is not None and it.nota != m.nota and not (it.evidencia or "").strip():
            raise RegraNegocio(f"Nota de {it.metrica} alterada exige evidência")
        m.peso, m.nota, m.evidencia = it.peso, it.nota, it.evidencia or m.evidencia
    a.plano_de_acao = dados.plano_de_acao
    a.nota_final = _nota_final(a.metricas)
    a.situacao_homologacao = _situacao(a.nota_final)
    db.flush()
    return a


def _escala_1_5(nota: Decimal | None) -> int:
    if nota is None:
        return 3
    return int(min(5, max(1, round(float(nota) / 20))))


def concluir_avaliacao(db: Session, a: AvaliacaoCompras, aplicar_suspensao: bool, usuario_id: int
                       ) -> AvaliacaoCompras:
    if a.status != "RASCUNHO":
        raise RegraNegocio("Avaliação já concluída")
    if sum(m.peso for m in a.metricas) != 100:
        raise RegraNegocio("Os pesos das métricas devem somar 100")
    a.nota_final = _nota_final(a.metricas)
    a.situacao_homologacao = _situacao(a.nota_final)
    if a.nota_final < 70 and len((a.plano_de_acao or "").strip()) < 10:
        raise RegraNegocio("Nota abaixo de 70 exige plano de ação")
    m = {x.metrica: x.nota for x in a.metricas}
    cadastro = mestres.avaliar_fornecedor(db, a.fornecedor_id, {
        "qualidade": _escala_1_5(m.get("QUALIDADE")), "prazo": _escala_1_5(m.get("PRAZO")),
        "preco": _escala_1_5(m.get("PRECO")), "atendimento": _escala_1_5(m.get("REINCIDENCIA")),
        "data": a.fim, "comentario": f"Avaliação de compras {a.inicio:%d/%m/%Y}–{a.fim:%d/%m/%Y}: "
                                     f"{a.nota_final} ({a.situacao_homologacao})"}, usuario_id)
    a.avaliacao_cadastro_id = cadastro.id
    a.status = "CONCLUIDA"
    suspensas = 0
    if aplicar_suspensao and a.situacao_homologacao == "SUSPENDER":
        for h in db.scalars(select(HomologacaoCategoria).where(
                HomologacaoCategoria.fornecedor_id == a.fornecedor_id, HomologacaoCategoria.status == "APROVADA")):
            h.status, h.parecer = "SUSPENSA", f"Suspensa pela avaliação {a.id}: nota {a.nota_final}"
            suspensas += 1
    base.evento(db, "AVALIACAO", a.id, "Concluída", f"Nota {a.nota_final} · {a.situacao_homologacao}"
                + (f" · {suspensas} homologação(ões) suspensa(s)" if suspensas else ""), usuario_id=usuario_id)
    db.flush()
    return a


# ---- Savings (ERP-0054) ---------------------------------------------------------------

def _preco_historico(db: Session, produto_id: int | None, oc: OrdemCompra) -> Decimal | None:
    if not produto_id:
        return None
    anterior = db.scalars(select(OrdemCompraItem).join(OrdemCompra).where(
        OrdemCompraItem.produto_id == produto_id, OrdemCompra.id != oc.id, OrdemCompra.status != OC_CANCELADA,
        OrdemCompra.data_emissao <= oc.data_emissao, OrdemCompra.id < oc.id)
        .order_by(OrdemCompra.data_emissao.desc(), OrdemCompra.id.desc())).first()
    return anterior.preco_unitario if anterior else None


def apurar_saving(db: Session, oc: OrdemCompra, usuario_id: int) -> Saving:
    """Referência = 1ª proposta do fornecedor vencedor na RFQ (negociação) ou o valor estimado da requisição."""
    if oc.status == OC_CANCELADA:
        raise RegraNegocio("OC cancelada não gera saving")
    s = db.scalar(select(Saving).where(Saving.ordem_id == oc.id))
    if s is not None and s.status == "VALIDADO":
        raise RegraNegocio("Saving já validado")
    cot = db.get(Cotacao, oc.cotacao_id)
    rfq = db.get(Rfq, cot.rfq_id) if cot.rfq_id else None
    inicial = None
    if rfq is not None:
        inicial = min((c for c in sourcing.propostas(db, rfq, todas=True) if c.fornecedor_id == oc.fornecedor_id),
                      key=lambda c: (c.rodada, c.id), default=None)
    req = db.get(Requisicao, oc.requisicao_id)
    itens_req = {i.id: i for i in req.itens}
    if s is None:
        s = Saving(filial_id=oc.filial_id, ordem_id=oc.id, rfq_id=rfq.id if rfq else None,
                   comprador_id=oc.emitida_por, status="APURADO")
        db.add(s)
    s.itens.clear()
    db.flush()
    hist = ref = acordado = negociado = realizado = ZERO
    for oi in oc.itens:
        preco_ref = None
        if inicial is not None:
            ci = next((x for x in inicial.itens if x.requisicao_item_id == oi.requisicao_item_id), None)
            preco_ref = ci.preco_unitario if ci else None
        if preco_ref is None:
            ri = itens_req.get(oi.requisicao_item_id)
            preco_ref = ri.valor_estimado if ri and ri.valor_estimado > 0 else oi.preco_unitario
        preco_hist = _preco_historico(db, oi.produto_id, oc)
        economia = q((preco_ref - oi.preco_unitario) * oi.quantidade)
        s.itens.append(SavingItem(oc_item_id=oi.id, descricao=oi.descricao, quantidade=oi.quantidade,
                                  preco_historico=preco_hist, preco_referencia=preco_ref,
                                  preco_compra=oi.preco_unitario, economia=economia))
        hist += (preco_hist or oi.preco_unitario) * oi.quantidade
        ref += preco_ref * oi.quantidade
        acordado += oi.preco_unitario * oi.quantidade
        negociado += economia
        realizado += _realizado_item(db, oi, preco_ref)
    s.valor_historico, s.valor_referencia, s.valor_acordado = q(hist), q(ref), q(acordado)
    s.saving_negociado, s.saving_realizado = q(negociado), q(realizado)
    s.status, s.motivo = "APURADO", None
    base.evento(db, "SAVING", s.id, "Apurado", f"OC {oc.numero}: negociado {s.saving_negociado}, realizado "
                f"{s.saving_realizado}", filial_id=oc.filial_id, requisicao_id=oc.requisicao_id, usuario_id=usuario_id)
    db.flush()
    return s


def _realizado_item(db: Session, oi: OrdemCompraItem, preco_ref: Decimal) -> Decimal:
    """Economia sobre o que foi faturado em notas liberadas, pelo preço efetivamente faturado."""
    from app.modules.compras.models_p2p import NotaItem
    total = ZERO
    for ni in db.scalars(select(NotaItem).join(NotaFornecedor).where(
            NotaItem.oc_item_id == oi.id, NotaFornecedor.status == "LIBERADA")):
        total += (preco_ref - ni.preco_unitario) * ni.quantidade
    return q(total)


def validar_saving(db: Session, s: Saving, aprovar: bool, motivo: str | None, usuario_id: int) -> Saving:
    if s.status != "APURADO":
        raise RegraNegocio(f"Saving {s.status.lower()}: reapure antes de validar")
    if s.comprador_id == usuario_id:
        raise RegraNegocio("O saving é validado por quem não emitiu a compra")
    if not aprovar and len((motivo or "").strip()) < 5:
        raise RegraNegocio("Informe o motivo da contestação")
    s.status = "VALIDADO" if aprovar else "CONTESTADO"
    s.validado_por, s.validado_em, s.motivo = usuario_id, datetime.now(), (motivo or "")[:255] or None
    base.evento(db, "SAVING", s.id, s.status.capitalize(), motivo or "Validado", filial_id=s.filial_id,
                usuario_id=usuario_id)
    db.flush()
    return s


# ---- Painel de compras (ERP-0037) -----------------------------------------------------

INDICADORES = ("REQUISICOES_EM_FILA", "COTACOES_ABERTAS", "OCS_NAO_ATENDIDAS", "ENTREGAS_ATRASADAS",
               "SAVINGS_REALIZADOS", "APROVACOES_PENDENTES", "VALOR_CONTRATADO", "VALOR_COMPRADO")


def painel(db: Session, coligada_id: int, filiais: list[int], periodo: str, comprador_id: int | None = None,
           categoria_id: int | None = None, fornecedor_id: int | None = None) -> dict:
    from app.common import competencia, ultimo_dia_mes
    ano, mes = competencia(periodo)
    inicio, fim = date(ano, mes, 1), ultimo_dia_mes(ano, mes)
    reqs = select(Requisicao).where(Requisicao.filial_id.in_(filiais or [0]))
    if comprador_id:
        reqs = reqs.where(Requisicao.comprador_id == comprador_id)
    if categoria_id:
        reqs = reqs.where(Requisicao.categoria_id == categoria_id)
    requisicoes = list(db.scalars(reqs))
    ids_req = [r.id for r in requisicoes]
    em_fila = [r for r in requisicoes if r.status == APROVADA]
    pendentes = [r for r in requisicoes if r.status == EM_APROVACAO]
    rfqs = list(db.scalars(select(Rfq).where(Rfq.requisicao_id.in_(ids_req or [0]),
                                             Rfq.status.in_(sourcing.RFQ_ABERTAS))))
    ocs_q = select(OrdemCompra).where(OrdemCompra.requisicao_id.in_(ids_req or [0]))
    if fornecedor_id:
        ocs_q = ocs_q.where(OrdemCompra.fornecedor_id == fornecedor_id)
    ocs = list(db.scalars(ocs_q))
    abertas = [o for o in ocs if o.status in OC_ABERTAS]
    atrasadas = [o for o in abertas if execucao.atrasada(o)]
    comprado = sum((o.valor_total * o.taxa_cambio for o in ocs if o.status != OC_CANCELADA
                    and inicio <= o.data_emissao <= fim), ZERO)
    savings = sum((s.saving_realizado for s in db.scalars(select(Saving).where(
        Saving.ordem_id.in_([o.id for o in ocs] or [0]), Saving.status == "VALIDADO"))
                   if s.validado_em and inicio <= s.validado_em.date() <= fim), ZERO)
    contratado = ZERO
    for c in db.scalars(select(ContratoFornecimento).where(ContratoFornecimento.coligada_id == coligada_id,
                                                           ContratoFornecimento.status == "VIGENTE")):
        if categoria_id and c.categoria_id != categoria_id:
            continue
        if fornecedor_id and c.fornecedor_id != fornecedor_id:
            continue
        contratado += sum((i.quantidade_contratada * i.preco_negociado for i in c.itens), ZERO)
    realizado = {"REQUISICOES_EM_FILA": len(em_fila), "COTACOES_ABERTAS": len(rfqs),
                 "OCS_NAO_ATENDIDAS": len(abertas), "ENTREGAS_ATRASADAS": len(atrasadas),
                 "SAVINGS_REALIZADOS": q(savings), "APROVACOES_PENDENTES": len(pendentes),
                 "VALOR_CONTRATADO": q(contratado), "VALOR_COMPRADO": q(comprado)}
    metas = {m.indicador: m.meta for m in db.scalars(select(MetaCompras).where(
        MetaCompras.coligada_id == coligada_id, MetaCompras.periodo == periodo))}
    kpis = []
    menor_melhor = {"REQUISICOES_EM_FILA", "OCS_NAO_ATENDIDAS", "ENTREGAS_ATRASADAS", "APROVACOES_PENDENTES"}
    for ind in INDICADORES:
        meta = metas.get(ind)
        valor = Decimal(realizado[ind])
        atingida = None if meta is None else (valor <= meta if ind in menor_melhor else valor >= meta)
        kpis.append({"indicador": ind, "periodo": periodo, "meta": meta, "realizado": realizado[ind],
                     "atingida": atingida})
    return {"periodo": periodo, "kpis": kpis, "indicadores": realizado,
            "atrasadas": [{"id": o.id, "numero": o.numero, "fornecedor_id": o.fornecedor_id,
                           "data_prometida": o.data_prometida, "valor_total": o.valor_total} for o in atrasadas],
            "fila": [{"id": r.id, "numero": r.numero, "titulo": r.titulo, "prioridade": r.prioridade,
                      "data_necessidade": r.data_necessidade, "valor_estimado": r.valor_estimado}
                     for r in sorted(em_fila, key=lambda r: (r.data_necessidade or date.max))][:20]}


def salvar_metas(db: Session, coligada_id: int, metas: list) -> int:
    for m in metas:
        if m.indicador not in INDICADORES:
            raise RegraNegocio(f"Indicador desconhecido: {m.indicador}")
        atual = db.scalar(select(MetaCompras).where(MetaCompras.coligada_id == coligada_id,
                                                    MetaCompras.indicador == m.indicador,
                                                    MetaCompras.periodo == m.periodo))
        if atual is None:
            db.add(MetaCompras(coligada_id=coligada_id, indicador=m.indicador, periodo=m.periodo, meta=m.meta))
        else:
            atual.meta = m.meta
    db.flush()
    return len(metas)


# ---- Visão P2P única -------------------------------------------------------------------

def visao_p2p(db: Session, req: Requisicao) -> dict:
    """Da solicitação do portal ao pagamento: documentos, dimensões por item e trilha de eventos."""
    from app.modules.portal.models import Solicitacao
    solicitacao = db.scalar(select(Solicitacao).where(Solicitacao.requisicao_id == req.id))
    origens = list(db.scalars(select(Requisicao).where(Requisicao.consolidada_em_id == req.id)))
    rfqs = list(db.scalars(select(Rfq).where(Rfq.requisicao_id == req.id).order_by(Rfq.id)))
    ocs = base.ordens_da_requisicao(db, req)
    ids_oc = [o.id for o in ocs] or [0]
    recebimentos = list(db.scalars(select(Recebimento).where(Recebimento.ordem_id.in_(ids_oc)).order_by(Recebimento.id)))
    notas = list(db.scalars(select(NotaFornecedor).where(NotaFornecedor.ordem_id.in_(ids_oc)).order_by(NotaFornecedor.id)))
    devolucoes = list(db.scalars(select(Devolucao).where(Devolucao.ordem_id.in_(ids_oc))))
    divergencias = list(db.scalars(select(Divergencia).where(Divergencia.ordem_id.in_(ids_oc))))
    titulos = []
    for o in ocs:
        titulos += [(t, "OC", o.numero) for t in financeiro.titulos_da_origem(db, base.ORIGEM_OC, o.id)]
    for n in notas:
        titulos += [(t, "NOTA", n.numero) for t in financeiro.titulos_da_origem(db, execucao.ORIGEM_NOTA, n.id)]
    for d in devolucoes:
        titulos += [(t, "DEVOLUCAO", d.numero) for t in financeiro.titulos_da_origem(db, execucao.ORIGEM_DEVOLUCAO, d.id)]
    dimensoes = []
    for ri in req.itens:
        itens_oc = [i for o in ocs if o.status != OC_CANCELADA for i in o.itens if i.requisicao_item_id == ri.id]
        dimensoes.append({
            "item": ri.item, "descricao": ri.descricao, "solicitado": ri.quantidade,
            "atendido_estoque": ri.quantidade_atendida_estoque,
            "pedido": sum((i.quantidade for i in itens_oc), ZERO),
            "recebido": sum((i.quantidade_recebida for i in itens_oc), ZERO),
            "aceito": sum((i.quantidade_aceita for i in itens_oc), ZERO),
            "faturado": sum((i.quantidade_faturada for i in itens_oc), ZERO),
            "devolvido": sum((i.quantidade_devolvida for i in itens_oc), ZERO),
            "encerrado": sum((i.quantidade_encerrada for i in itens_oc), ZERO),
            "pendente": sum((i.saldo_pendente for i in itens_oc), ZERO)})
    ids_eventos = [req.id] + [o.id for o in origens]
    eventos = list(db.scalars(select(EventoCompras).where(EventoCompras.requisicao_id.in_(ids_eventos))
                              .order_by(EventoCompras.data_hora, EventoCompras.id)))
    pago = sum((t.valor_baixado or ZERO for t, _, _ in titulos if t.tipo == "PAGAR"), ZERO)
    a_pagar = sum((t.saldo for t, _, _ in titulos if t.tipo == "PAGAR" and t.status != "CANCELADO"), ZERO)
    return {
        "requisicao": {"id": req.id, "numero": req.numero, "titulo": req.titulo, "status": req.status,
                       "modalidade": req.modalidade, "valor_estimado": req.valor_estimado, "triagem": req.triagem},
        "solicitacao": {"id": solicitacao.id, "numero": solicitacao.numero, "estado": solicitacao.estado,
                        "titulo": solicitacao.titulo} if solicitacao else None,
        "consolidadas": [{"id": r.id, "numero": r.numero, "titulo": r.titulo} for r in origens],
        "aprovacoes": [{"ordem": a.ordem, "descricao": a.descricao, "decisao": a.decisao, "usuario_id": a.usuario_id,
                        "data_hora": a.data_hora} for a in req.aprovacoes],
        "rfqs": [{"id": r.id, "numero": r.numero, "status": r.status, "rodada": r.rodada_atual,
                  "economia": r.economia, "negociacoes": db.scalar(select(func.count()).select_from(Negociacao)
                                                                    .where(Negociacao.rfq_id == r.id))}
                 for r in rfqs],
        "ordens": [{"id": o.id, "numero": o.numero, "status": o.status, "fornecedor_id": o.fornecedor_id,
                    "valor_total": o.valor_total, "moeda": o.moeda, "data_prometida": o.data_prometida,
                    "confirmacao": o.confirmacao, "atrasada": execucao.atrasada(o),
                    "followups": db.scalar(select(func.count()).select_from(FollowUp)
                                           .where(FollowUp.ordem_id == o.id))} for o in ocs],
        "recebimentos": [{"id": r.id, "numero": r.numero, "status": r.status, "ordem_id": r.ordem_id,
                          "data": r.data_conferencia, "local_id": r.local_id} for r in recebimentos],
        "notas": [{"id": n.id, "numero": n.numero, "serie": n.serie, "status": n.status,
                   "valor_total": n.valor_total} for n in notas],
        "divergencias": [{"id": d.id, "tipo": d.tipo, "campo": d.campo, "status": d.status, "decisao": d.decisao}
                         for d in divergencias],
        "devolucoes": [{"id": d.id, "numero": d.numero, "status": d.status, "tratamento": d.tratamento,
                        "credito": d.credito_esperado} for d in devolucoes],
        "titulos": [{"id": t.id, "origem": o, "documento": n, "tipo": t.tipo, "numero": t.numero,
                     "parcela": t.parcela, "vencimento": t.vencimento, "valor": t.valor, "saldo": t.saldo,
                     "status": t.status} for t, o, n in titulos],
        "dimensoes": dimensoes, "pago": q(pago), "a_pagar": q(a_pagar),
        "eventos": [{"data_hora": e.data_hora, "documento": e.documento_tipo, "documento_id": e.documento_id,
                     "acao": e.acao, "descricao": e.descricao, "usuario_id": e.usuario_id} for e in eventos],
    }

