"""Etapas do pedido do cliente, calculadas do que já existe no ERP (claude-2 — 11/12/2026).

Nada aqui é digitado de novo. Cada etapa sai de um registro que outro setor já faz:

| Etapa              | De onde vem                                                                              |
|--------------------|------------------------------------------------------------------------------------------|
| Compra confirmada  | assinatura do contrato / liberação da venda (formalização)                               |
| Separado           | reserva dos itens de pronta entrega (formalização)                                       |
| Pedido à fábrica   | pedido de compra ligado ao item (OC do Compras ou nº do pedido no Focco/Promob/fábrica)  |
| Em produção        | confirmação da OC pela fábrica, ou status recebido do integrador/planilha                |
| Faturado           | NF-e da fábrica: enviada no portal do fornecedor, no aviso de embarque ou recebida na    |
|                    | distribuição DF-e com o nº do pedido (xPed); ou status do integrador                     |
| A caminho          | aviso de embarque do fornecedor, contêiner embarcado, ou status do integrador            |
| Chegou em Manaus   | recebimento aceito da OC, contêiner liberado/recebido, ou status do integrador            |
| Entrega agendada   | agenda de entrega da venda                                                               |
| Entregue           | entrega registrada com as quantidades                                                    |
| Montagem           | agenda e execução da montagem/instalação (quando a marca prevê)                          |
| Tudo pronto        | venda concluída (tudo entregue e aceito)                                                 |

Quando uma etapa posterior já aconteceu e a anterior não foi registrada (ex.: recebimento sem confirmação da OC), a
anterior conta como feita, marcada como deduzida — o cliente não vê "pendente" atrás de uma etapa concluída.
"""
import re
from datetime import date, datetime, time, timedelta

from lxml import etree
from sqlalchemy import select
from sqlalchemy.orm import Session

ETAPAS: dict[str, str] = {
    "VENDA": "Compra confirmada",
    "SEPARADO": "Separado no estoque da loja",
    "PEDIDO_FABRICA": "Pedido enviado à fábrica",
    "EM_PRODUCAO": "Em produção na fábrica",
    "FATURADO": "Faturado pela fábrica",
    "EMBARCADO": "A caminho de Manaus",
    "CHEGOU": "Chegou em Manaus",
    "ENTREGA_AGENDADA": "Entrega agendada",
    "ENTREGUE": "Entregue",
    "MONTAGEM_AGENDADA": "Montagem agendada",
    "MONTADO": "Montagem concluída",
    "CONCLUIDO": "Tudo pronto",
}
EXPLICACAO: dict[str, str] = {
    "VENDA": "Recebemos sua compra e o contrato está confirmado.",
    "SEPARADO": "Os itens de pronta entrega estão reservados para você.",
    "PEDIDO_FABRICA": "Enviamos o pedido à fábrica da marca.",
    "EM_PRODUCAO": "A fábrica confirmou o pedido e está produzindo.",
    "FATURADO": "A fábrica emitiu a nota fiscal: o pedido está pronto para sair.",
    "EMBARCADO": "O pedido saiu da fábrica e está a caminho de Manaus.",
    "CHEGOU": "O pedido chegou ao nosso depósito em Manaus e foi conferido.",
    "ENTREGA_AGENDADA": "A entrega está marcada.",
    "ENTREGUE": "Os produtos foram entregues no endereço combinado.",
    "MONTAGEM_AGENDADA": "A montagem está marcada.",
    "MONTADO": "A montagem foi concluída.",
    "CONCLUIDO": "Tudo entregue e aceito. Obrigado pela confiança!",
}
FABRICA = ("PEDIDO_FABRICA", "EM_PRODUCAO", "FATURADO", "EMBARCADO", "CHEGOU")
DE_FABRICA = ("ENCOMENDA", "FABRICA")
DE_ESTOQUE = ("ESTOQUE", "MOSTRUARIO", "EXPOSICAO")
VENDA_CONFIRMADA = ("LIBERADA", "EM_SUPRIMENTOS", "EM_EXPEDICAO", "EM_ENTREGA", "EM_MONTAGEM", "CONCLUIDA")
VISIVEIS_AO_CLIENTE = ("EM_CONFERENCIA", "AGUARDANDO_DOCUMENTACAO", "APROVACAO_COMERCIAL", "APROVACAO_FINANCEIRA",
                       "AGUARDANDO_ASSINATURA", "REVISAO_TECNICA", "DEVOLVIDA") + VENDA_CONFIRMADA + (
                           "CANCELADA", "DISTRATADA")
DEDUZIDA = "Deduzida da etapa seguinte"
AGENDADAS = ("ENTREGA_AGENDADA", "MONTAGEM_AGENDADA")  # combinar a data não prova que o pedido chegou
ITEM_DO_DOC = re.compile(r"^Item (\d+) ·")

# palavras que os integradores e as planilhas usam para cada etapa (o texto original fica guardado)
SINONIMOS: dict[str, tuple[str, ...]] = {
    "PEDIDO_FABRICA": ("PEDIDO", "PEDIDO_FABRICA", "PEDIDO ENVIADO", "ENVIADO A FABRICA", "IMPLANTADO", "RECEBIDO PELA FABRICA",
                       "AGUARDANDO PRODUCAO", "LIBERADO PARA FABRICA"),
    "EM_PRODUCAO": ("EM_PRODUCAO", "PRODUCAO", "EM PRODUCAO", "PRODUZINDO", "CONFIRMADO", "PEDIDO CONFIRMADO", "FABRICACAO",
                    "EM FABRICACAO", "PROGRAMADO"),
    "FATURADO": ("FATURADO", "FATURADA", "NOTA EMITIDA", "NF EMITIDA", "FATURAMENTO", "EXPEDICAO"),
    "EMBARCADO": ("EMBARCADO", "EMBARCADA", "EM TRANSITO", "EM_TRANSITO", "DESPACHADO", "COLETADO", "SAIU DA FABRICA",
                  "EM VIAGEM", "EM ROTA"),
    "CHEGOU": ("CHEGOU", "ENTREGUE AO LOJISTA", "RECEBIDO", "RECEBIDO NA LOJA", "CHEGOU EM MANAUS", "DISPONIVEL", "NO DEPOSITO",
               "ENTREGUE NA LOJA"),
}


def etapa_do_texto(texto: str | None) -> str | None:
    """'Em produção' → EM_PRODUCAO; texto desconhecido → None (o status é guardado mas não move o rastreio)."""
    import unicodedata
    t = unicodedata.normalize("NFKD", (texto or "").strip().upper()).encode("ascii", "ignore").decode()
    t = re.sub(r"\s+", " ", t.replace("-", " "))
    if t.replace(" ", "_") in ETAPAS:
        return t.replace(" ", "_")
    for etapa, nomes in SINONIMOS.items():
        if t in nomes:
            return etapa
    for etapa, nomes in SINONIMOS.items():  # começo do texto: "Faturado em 10/12" → FATURADO
        if any(t.startswith(n + " ") for n in nomes if len(n) > 5):
            return etapa
    return None


def nome_etapa(codigo: str, instalacao: bool = False) -> str:
    if instalacao and codigo == "MONTAGEM_AGENDADA":
        return "Instalação agendada"
    if instalacao and codigo == "MONTADO":
        return "Instalação concluída"
    return ETAPAS.get(codigo, codigo)


def _dt(v) -> datetime | None:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v
    return datetime.combine(v, time(12, 0))


def _mais_recente(previsoes: list):
    """A previsão vale pela informação mais nova (a fábrica corrige a data); empate: a data mais distante."""
    if not previsoes:
        return None
    return max(previsoes, key=lambda p: (p[2] or datetime.min, p[0]))


def _marcar(alvo: dict, etapa: str, quando, fonte: str) -> None:
    """Guarda a etapa com a data mais antiga em que ela aconteceu (a primeira notícia é a que vale)."""
    quando = _dt(quando)
    atual = alvo.get(etapa)
    if atual is None or (quando is not None and (atual[0] is None or quando < atual[0])):
        alvo[etapa] = (quando, fonte[:255])


# ---- coleta por item ------------------------------------------------------------------------------------------------

class Coleta:
    """Lê uma vez por venda os registros de compras, fiscal, portal do fornecedor, logística e integrações."""

    def __init__(self, db: Session, f):
        from app.modules.core.models import Filial
        self.db, self.f = db, f
        self.filiais = list(db.scalars(select(Filial.id).where(Filial.coligada_id == f.coligada_id)))
        self.docs_item: dict[int, list] = {}
        self.docs_gerais: list = []
        for d in f.documentos:
            if d.tipo != "PEDIDO_COMPRA" or (d.situacao or "") == "CANCELADO":
                continue
            m = ITEM_DO_DOC.match(d.observacao or "")
            (self.docs_item.setdefault(int(m.group(1)), []) if m else self.docs_gerais).append(d)
        from app.modules.rastreio.models import ListagemPromob, StatusExterno
        self.listagens = list(db.scalars(select(ListagemPromob).where(ListagemPromob.formalizacao_id == f.id)))
        self.pedidos_gerais = {d.identificador for d in self.docs_gerais}
        self.pedidos_gerais |= {x.numero_pedido for x in self.listagens if x.numero_pedido}
        if f.pedido_compra_externo and not self.docs_item:
            self.pedidos_gerais.add(f.pedido_compra_externo)
        self.pedidos_por_item = {d.identificador for ds in self.docs_item.values() for d in ds}
        todos = self.pedidos_gerais | self.pedidos_por_item
        self.status = list(db.scalars(select(StatusExterno).where(
            StatusExterno.coligada_id == f.coligada_id,
            (StatusExterno.formalizacao_id == f.id) | StatusExterno.pedido.in_(todos or {"-"}))
            .order_by(StatusExterno.data)))
        self._ocs: dict[int, object] = {}
        self._nfs: dict[str, list] = {}

    # -- pedido de compra do ERP
    def oc(self, oc_id: int):
        if oc_id not in self._ocs:
            from app.modules.compras.models import OrdemCompra
            self._ocs[oc_id] = self.db.get(OrdemCompra, oc_id)
        return self._ocs[oc_id]

    def dados_da_oc(self, oc, marcas: dict, previsoes: list) -> None:
        from app.modules.compras.models_p2p import Recebimento
        from app.modules.logistica.models import CargaContainer, Container
        from app.modules.portal_fornecedor.models import AvisoEmbarque, NotaEnviada
        db = self.db
        if oc.confirmada_em:
            _marcar(marcas, "EM_PRODUCAO", oc.confirmada_em, f"A fábrica confirmou o pedido {oc.numero}")
        if oc.data_prometida:
            previsoes.append((oc.data_prometida, f"Data prometida pela fábrica no pedido {oc.numero}",
                              oc.eta_atualizada_em or oc.confirmada_em or getattr(oc, "criado_em", None)))
        for n in db.scalars(select(NotaEnviada).where(NotaEnviada.ordem_id == oc.id)):
            _marcar(marcas, "FATURADO", n.criado_em, f"Nota fiscal da fábrica enviada para o pedido {oc.numero}")
        for a in db.scalars(select(AvisoEmbarque).where(AvisoEmbarque.ordem_id == oc.id, AvisoEmbarque.status != "CANCELADO")):
            if a.chave_nfe:
                _marcar(marcas, "FATURADO", a.data_expedicao, f"Nota fiscal da fábrica no embarque do pedido {oc.numero}")
            _marcar(marcas, "EMBARCADO", a.data_expedicao,
                    f"Embarque do pedido {oc.numero} por {a.transportadora}"
                    + (f" (rastreio {a.numero_rastreio})" if a.numero_rastreio else ""))
            if a.previsao_chegada:
                previsoes.append((a.previsao_chegada, "Previsão de chegada informada no embarque"
                                  + (" (estimada)" if a.previsao_estimada else ""), a.criado_em))
        cargas = db.execute(select(Container).join(CargaContainer, CargaContainer.container_id == Container.id).where(
            Container.coligada_id == self.f.coligada_id, Container.fornecedor_id == oc.fornecedor_id,
            CargaContainer.referencia_oc == str(oc.numero), Container.status != "CANCELADO")).scalars().unique()
        for c in cargas:
            if c.status in ("EMBARCADO", "EM_TRANSITO", "NO_PORTO", "LIBERADO", "RECEBIDO"):
                _marcar(marcas, "EMBARCADO", c.etd, f"Contêiner {c.codigo} embarcado em {c.porto_embarque}")
            if c.status in ("LIBERADO", "RECEBIDO"):
                _marcar(marcas, "CHEGOU", c.recebido_em or c.liberado_em or c.eta,
                        f"Contêiner {c.codigo} liberado em {c.porto_destino}")
            elif c.eta:
                previsoes.append((c.eta, f"Chegada prevista do contêiner {c.codigo}",
                                  c.eta_atualizada_em or getattr(c, "atualizado_em", None) or c.criado_em))
        for r in db.scalars(select(Recebimento).where(Recebimento.ordem_id == oc.id, Recebimento.status == "ACEITO")):
            if r.nota_fiscal:
                _marcar(marcas, "FATURADO", r.data_conferencia, f"Nota fiscal {r.nota_fiscal} da fábrica")
            _marcar(marcas, "CHEGOU", r.aceito_em or r.data_conferencia, f"Recebido e conferido no nosso depósito ({oc.numero})")

    # -- NF-e da fábrica recebida pela distribuição DF-e (ou XML importado), achada pelo nº do pedido (xPed)
    def notas_do_fornecedor(self, fornecedor_id: int | None) -> list:
        if not fornecedor_id or not self.filiais:
            return []
        from app.modules.cadastros.models import Parceiro
        from app.modules.fiscal.models import DocumentoRecebido
        p = self.db.get(Parceiro, fornecedor_id)
        cnpj = re.sub(r"\D", "", (p.cpf_cnpj or "") if p else "")
        if len(cnpj) != 14:
            return []
        if cnpj not in self._nfs:
            inicio = (self.f.criado_em.date() if getattr(self.f, "criado_em", None) else date.today()) - timedelta(days=15)
            docs = self.db.scalars(select(DocumentoRecebido).where(
                DocumentoRecebido.filial_id.in_(self.filiais), DocumentoRecebido.cnpj_emitente == cnpj,
                DocumentoRecebido.situacao_sefaz == "AUTORIZADA", DocumentoRecebido.xml.is_not(None),
                (DocumentoRecebido.data_emissao.is_(None)) | (DocumentoRecebido.data_emissao >= inicio)).limit(300))
            self._nfs[cnpj] = [(d, pedidos_do_xml(d.xml)) for d in docs]
        return self._nfs[cnpj]


def pedidos_do_xml(xml: str | None) -> set[str]:
    """Números de pedido (xPed) citados na NF-e, só os dígitos e também como vieram."""
    if not xml:
        return set()
    try:
        parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)
        raiz = etree.fromstring(xml.encode() if isinstance(xml, str) else xml, parser)
    except Exception:  # noqa: BLE001 — XML ilegível não derruba o rastreio
        return set()
    achados = set()
    for el in raiz.iter():
        if isinstance(el.tag, str) and etree.QName(el).localname == "xPed" and el.text and el.text.strip():
            achados.add(el.text.strip())
            achados.add(re.sub(r"\D", "", el.text))
    return achados - {""}


def _so_digitos(s: str | None) -> str:
    return re.sub(r"\D", "", s or "")


def etapas_do_item(col: Coleta, item) -> tuple[dict, list]:
    """(etapas alcançadas {etapa: (data, fonte)}, previsões [(data, origem)]) de um item que vem da fábrica."""
    marcas: dict = {}
    previsoes: list = []
    docs = col.docs_item.get(item.item, []) + col.docs_gerais
    pedidos = {d.identificador for d in docs} | col.pedidos_gerais
    fornecedores = {item.fornecedor_id} if item.fornecedor_id else set()
    for d in docs:
        _marcar(marcas, "PEDIDO_FABRICA", d.data or d.criado_em, f"Pedido {d.identificador} enviado"
                + ("" if d.sistema_dono == "ERP" else f" ({d.sistema_dono.title()})"))
        if d.sistema_dono == "ERP" and d.registro_id:
            oc = col.oc(d.registro_id)
            if oc is None or oc.status == "CANCELADA":
                continue
            fornecedores.add(oc.fornecedor_id)
            pedidos.add(str(oc.numero))
            col.dados_da_oc(oc, marcas, previsoes)
    if not docs and col.pedidos_gerais:  # só o nº do pedido (Promob/externo) sem documento por item
        _marcar(marcas, "PEDIDO_FABRICA", None, "Pedido à fábrica registrado")
    alvo = {p for p in pedidos if p} | {_so_digitos(p) for p in pedidos if _so_digitos(p)}
    for forn in fornecedores:
        for nf, xpeds in col.notas_do_fornecedor(forn):
            if alvo & xpeds:
                _marcar(marcas, "FATURADO", nf.data_emissao or nf.criado_em,
                        f"Nota fiscal da fábrica ({nf.nome_emitente or 'fornecedor'})")
    for s in col.status:
        if s.pedido in pedidos or (s.formalizacao_id == col.f.id and s.pedido not in col.pedidos_por_item):
            if s.etapa in FABRICA:
                _marcar(marcas, s.etapa, s.data, f"{ETAPAS[s.etapa]} — informado por {s.sistema or s.fonte.title()}")
            if s.previsao:
                previsoes.append((s.previsao, f"Previsão informada por {s.sistema or s.fonte.title()}", s.recebido_em))
    # o que veio depois prova o que veio antes
    for i in range(len(FABRICA) - 1, 0, -1):
        if FABRICA[i] in marcas and FABRICA[i - 1] not in marcas:
            marcas[FABRICA[i - 1]] = (None, DEDUZIDA)
    return marcas, previsoes


# ---- a venda toda ---------------------------------------------------------------------------------------------------

def _resumir(etapa: str, por_item: list[dict], total: int) -> dict | None:
    alcancados = [m[etapa] for m in por_item if etapa in m]
    if not alcancados:
        return None
    datas = [d for d, _ in alcancados if d]
    completa = len(alcancados) >= total
    data = (max(datas) if completa else min(datas)) if datas else None
    fonte = next((f for d, f in sorted(alcancados, key=lambda x: (x[0] is None, x[0] or datetime.min), reverse=True)
                  if f != DEDUZIDA), DEDUZIDA)
    return {"situacao": "CONCLUIDA" if completa else "PARCIAL", "data": data, "detalhe": fonte,
            "itens_concluidos": len(alcancados), "itens_total": total}


def calcular(db: Session, f, regra=None) -> dict:
    """O rastreio da venda: as etapas na ordem, a etapa atual, cada item e a previsão de chegada."""
    from app.modules.formalizacao.models import Execucao
    from app.modules.formalizacao.service import regra_da_formalizacao
    regra = regra or regra_da_formalizacao(db, f)
    col = Coleta(db, f)
    execucoes = list(db.scalars(select(Execucao).where(Execucao.formalizacao_id == f.id).order_by(Execucao.id)))
    entregas = [e for e in execucoes if e.tipo in ("ENTREGA", "RETIRADA") and e.situacao != "CANCELADA"]
    montagens = [e for e in execucoes if e.tipo in ("MONTAGEM", "INSTALACAO") and e.situacao != "CANCELADA"]
    instalacao = bool(regra.exige_instalacao) or any(e.tipo == "INSTALACAO" for e in montagens)
    com_montagem = bool(regra.exige_montagem or regra.exige_instalacao or montagens)

    fisicos = [i for i in f.itens if i.origem_atendimento != "SERVICO"]
    de_fabrica = [i for i in fisicos if i.origem_atendimento in DE_FABRICA]
    de_estoque = [i for i in fisicos if i.origem_atendimento in DE_ESTOQUE]
    reserva = next((e.data for e in reversed(f.eventos) if e.acao == "RESERVAR"), None)

    itens_out, por_item, previsao_geral = [], [], []
    for i in fisicos:
        if i.origem_atendimento in DE_FABRICA:
            marcas, previsoes = etapas_do_item(col, i)
            por_item.append(marcas)
            chegou = "CHEGOU" in marcas
            prev = _mais_recente(previsoes) if not chegou else None
            if prev:
                previsao_geral.append(prev)
            ultima = next((e for e in reversed(FABRICA) if e in marcas), None)
        else:
            marcas, prev = {}, None
            if i.quantidade_reservada >= i.quantidade:
                marcas["SEPARADO"] = (_dt(reserva), "Itens reservados no estoque da loja")
            ultima = "SEPARADO" if marcas else None
        if i.quantidade_entregue >= i.quantidade:
            ultima = "ENTREGUE"
        itens_out.append({
            "item": i.item, "descricao": i.descricao, "acabamento": i.acabamento, "ambiente_id": i.ambiente_id,
            "quantidade": i.quantidade, "unidade": i.unidade,
            "origem": "FABRICA" if i.origem_atendimento in DE_FABRICA else "ESTOQUE",
            "etapa": ultima, "etapa_nome": nome_etapa(ultima) if ultima else "Aguardando",
            "previsao_chegada": prev[0] if prev else (i.previsao_entrega if i.origem_atendimento in DE_FABRICA
                                                      and not (ultima == "CHEGOU" or ultima == "ENTREGUE") else None),
            "entregue": i.quantidade_entregue, "avariada": i.quantidade_avariada,
            "linha_do_tempo": [{"etapa": e, "nome": nome_etapa(e), "data": marcas[e][0], "detalhe": marcas[e][1]}
                               for e in (FABRICA if i.origem_atendimento in DE_FABRICA else ("SEPARADO",)) if e in marcas],
        })

    etapas: list[dict] = []

    def add(codigo: str, info: dict | None, extra: dict | None = None):
        etapas.append({"codigo": codigo, "nome": nome_etapa(codigo, instalacao), "explicacao": EXPLICACAO[codigo]
                       if not (instalacao and codigo in ("MONTAGEM_AGENDADA", "MONTADO"))
                       else EXPLICACAO[codigo].replace("montagem", "instalação"),
                       **(info or {"situacao": "PENDENTE", "data": None, "detalhe": None}), **(extra or {})})

    venda_ok = f.estado in VENDA_CONFIRMADA or bool(f.assinado_em)
    add("VENDA", {"situacao": "CONCLUIDA", "data": _dt(f.assinado_em) or f.liberada_producao_em or f.formalizada_em,
                  "detalhe": "Contrato assinado" if f.assinado_em else "Venda liberada"} if venda_ok else None,
        None if venda_ok else {"explicacao": "A compra é confirmada com a assinatura do contrato."})
    if de_estoque:
        sep = [{"SEPARADO": (_dt(reserva), "Itens reservados")} if i.quantidade_reservada >= i.quantidade else {}
               for i in de_estoque]
        add("SEPARADO", _resumir("SEPARADO", sep, len(de_estoque)))
    if de_fabrica:
        for etapa in FABRICA:
            add(etapa, _resumir(etapa, por_item, len(de_fabrica)))

    # entrega
    total_fisico = len(fisicos)
    entregues = [i for i in fisicos if i.quantidade_entregue >= i.quantidade and i.quantidade > 0]
    algum_entregue = any(i.quantidade_entregue > 0 for i in fisicos)
    datas_entrega = [e.data_execucao for e in entregas if e.data_execucao]
    agenda = next((e for e in sorted(entregas, key=lambda e: e.id, reverse=True) if e.situacao in ("AGENDADA", "REAGENDADA")),
                  None)
    if entregas or algum_entregue:
        add("ENTREGA_AGENDADA", {"situacao": "CONCLUIDA", "data": (entregas[0].criado_em if entregas else None),
                                 "detalhe": (f"Marcada para {agenda.data_prevista:%d/%m/%Y}" + (f" ({agenda.janela})" if agenda.janela else "")
                                             if agenda and agenda.data_prevista else "Entrega marcada")},
            {"data_marcada": agenda.data_prevista if agenda else None, "janela": agenda.janela if agenda else None,
             "execucao_id": agenda.id if agenda else None})
    else:
        add("ENTREGA_AGENDADA", None)
    if total_fisico and len(entregues) >= total_fisico:
        add("ENTREGUE", {"situacao": "CONCLUIDA", "data": _dt(max(datas_entrega)) if datas_entrega else None,
                         "detalhe": "Todos os itens entregues"})
    elif algum_entregue:
        add("ENTREGUE", {"situacao": "PARCIAL", "data": _dt(min(datas_entrega)) if datas_entrega else None,
                         "detalhe": f"{len(entregues)} de {total_fisico} itens entregues",
                         "itens_concluidos": len(entregues), "itens_total": total_fisico})
    else:
        add("ENTREGUE", None)

    # montagem / instalação
    if com_montagem:
        marcada = next((e for e in sorted(montagens, key=lambda e: e.id, reverse=True)
                        if e.situacao in ("AGENDADA", "REAGENDADA")), None)
        feitas = [e for e in montagens if e.situacao in ("EXECUTADA", "ACEITA")]
        if montagens:
            add("MONTAGEM_AGENDADA", {"situacao": "CONCLUIDA", "data": montagens[0].criado_em,
                                      "detalhe": (f"Marcada para {marcada.data_prevista:%d/%m/%Y}"
                                                  + (f" ({marcada.janela})" if marcada.janela else "")
                                                  if marcada and marcada.data_prevista else "Montagem marcada")},
                {"data_marcada": marcada.data_prevista if marcada else None, "janela": marcada.janela if marcada else None,
                 "execucao_id": marcada.id if marcada else None})
        else:
            add("MONTAGEM_AGENDADA", None)
        if montagens and len(feitas) == len(montagens):
            add("MONTADO", {"situacao": "CONCLUIDA", "data": _dt(max(e.data_execucao for e in feitas if e.data_execucao)
                                                                if any(e.data_execucao for e in feitas) else None),
                            "detalhe": "Serviço concluído"})
        elif feitas:
            add("MONTADO", {"situacao": "PARCIAL", "data": None, "detalhe": f"{len(feitas)} de {len(montagens)} etapas concluídas"})
        else:
            add("MONTADO", None)

    add("CONCLUIDO", {"situacao": "CONCLUIDA", "data": f.encerrada_em, "detalhe": "Venda concluída"}
        if f.estado == "CONCLUIDA" else None)

    # o que veio depois prova o que veio antes (na venda toda) — só fato prova: agendar a entrega não prova a chegada
    fatos = [k for k, e in enumerate(etapas) if e["situacao"] in ("CONCLUIDA", "PARCIAL") and e["codigo"] not in AGENDADAS]
    for k in range(max(fatos) if fatos else 0):
        if etapas[k]["situacao"] == "PENDENTE" and etapas[k]["codigo"] not in AGENDADAS:
            etapas[k].update(situacao="CONCLUIDA", detalhe=DEDUZIDA)
    proxima = next((e for e in etapas if e["situacao"] != "CONCLUIDA"), None)
    if proxima and proxima["situacao"] == "PENDENTE":
        proxima["situacao"] = "ATUAL"
    feita = next((e for e in reversed(etapas) if e["situacao"] == "CONCLUIDA" and e["codigo"] not in AGENDADAS), None)
    if f.estado in ("CANCELADA", "DISTRATADA"):
        proxima = None
    previsao = max(previsao_geral, key=lambda p: p[0]) if previsao_geral else None  # o item que chega por último
    cancelada = f.estado in ("CANCELADA", "DISTRATADA")
    return {"etapas": etapas, "etapa_atual": None if cancelada else (feita["codigo"] if feita else None),
            "etapa_atual_nome": "Cancelada" if cancelada else (feita["nome"] if feita else None),
            "proxima_etapa": proxima["codigo"] if proxima else None, "proxima_etapa_nome": proxima["nome"] if proxima else None,
            "itens": itens_out, "previsao_chegada": previsao[0] if previsao else None,
            "previsao_origem": previsao[1] if previsao else None, "instalacao": instalacao, "com_montagem": com_montagem,
            "execucoes": [{"id": e.id, "tipo": e.tipo, "etapa": e.etapa, "data_prevista": e.data_prevista, "janela": e.janela,
                           "data_execucao": e.data_execucao, "situacao": e.situacao, "aceite_cliente": e.aceite_cliente}
                          for e in execucoes if e.situacao != "CANCELADA"]}


def marcos_alcancados(resultado: dict) -> list[tuple[str, int, datetime | None, str]]:
    """(etapa, item, data, fonte) do que já aconteceu — da venda (item 0) e de cada item da fábrica."""
    out = []
    for e in resultado["etapas"]:
        if e["situacao"] == "CONCLUIDA":
            out.append((e["codigo"], 0, e["data"], e["detalhe"] or ""))
    for i in resultado["itens"]:
        for t in i["linha_do_tempo"]:
            out.append((t["etapa"], i["item"], t["data"], t["detalhe"]))
    return out
