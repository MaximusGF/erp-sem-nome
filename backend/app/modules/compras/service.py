"""Regras centrais de compras: requisição, alçadas (com quórum e substituto), cotação, escolha e emissão da OC.

Sem commit: a rota confirma a transação. As etapas seguintes do ciclo P2P ficam em `sourcing.py` (triagem, RFQ,
mapa, negociação, contratos, emergenciais), `execucao.py` (acompanhamento da OC, recebimento, nota em três vias,
divergências, devolução) e `gestao.py` (homologação, avaliação, savings, painel e visão P2P).
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, ratear
from app.modules.cadastros import mestres
from app.modules.cadastros.models import CondicaoPagamento, Parceiro, Produto
from app.modules.compras.models import (
    APROVADA, CANCELADA, COTACAO_APROVADA, CONCLUIDA, EM_APROVACAO, EM_COTACAO, OC_CANCELADA, ORDEM_EMITIDA,
    RASCUNHO, REPROVADA, AlcadaAprovacao, Cotacao, CotacaoItem, OrdemCompra, Requisicao, RequisicaoAprovacao,
    RequisicaoItem,
)
from app.modules.compras.models_p2p import (
    AprovacaoVoto, CategoriaCompra, EventoCompras, NotaFornecedor, OrdemCompraItem, Recebimento, Rfq,
)
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero
from app.modules.financeiro import service as financeiro

ORIGEM_OC = "ORDEM_COMPRA"
TOLERANCIA_ESCOLHA = Decimal("0.10")  # proposta até 10% acima do valor aprovado dispensa nova aprovação


def coligada_de(db: Session, filial_id: int) -> int:
    return db.get(Filial, filial_id).coligada_id


def evento(db: Session, documento_tipo: str, documento_id: int, acao: str, descricao: str, *,
           filial_id: int | None = None, requisicao_id: int | None = None, usuario_id: int | None = None) -> None:
    """Trilha de auditoria dos documentos de compras (alimenta a visão P2P)."""
    db.add(EventoCompras(filial_id=filial_id, documento_tipo=documento_tipo, documento_id=documento_id,
                         requisicao_id=requisicao_id, acao=acao[:40], descricao=descricao[:500],
                         usuario_id=usuario_id or db.info.get("usuario_id"), data_hora=datetime.now()))


# ---- Requisição --------------------------------------------------------------

def _totalizar(req: Requisicao) -> None:
    req.valor_estimado = q(sum((i.quantidade * i.valor_estimado for i in req.itens), ZERO))


def salvar(db: Session, filial: Filial, dados, usuario_id: int, req: Requisicao | None = None) -> Requisicao:
    from app.modules.modulos_empresa import service as modulos  # claude-2 — compras desligado: não abre requisição
    modulos.exigir(db, filial.id, "COMPRAS", "abrir requisição de compra")  # claude-2
    if req is not None and req.status != RASCUNHO:
        raise RegraNegocio("Somente requisições em rascunho podem ser alteradas")
    if not dados.itens:
        raise RegraNegocio("Informe ao menos um item")
    coligada = coligada_de(db, filial.id)
    categoria_id = getattr(dados, "categoria_id", None)
    categoria = None
    if categoria_id is not None:
        categoria = db.get(CategoriaCompra, categoria_id)
        if categoria is None or categoria.coligada_id != coligada or not categoria.ativo:
            raise RegraNegocio("Categoria de compra inválida para a coligada")
    if req is None:
        numero = proximo_numero(db, filial.id, "REQ")
        req = Requisicao(filial_id=filial.id, numero=numero, status=RASCUNHO, solicitante_id=usuario_id)
        db.add(req)
    for campo in ("titulo", "setor", "categoria", "justificativa", "urgente", "data_necessidade", "observacao"):
        setattr(req, campo, getattr(dados, campo))
    for campo, padrao in (("prioridade", "MEDIA"), ("tipo_necessidade", "MATERIAL"), ("modalidade", "SPOT"),
                          ("centro_custo_id", None), ("natureza_id", None), ("comprador_id", None)):
        setattr(req, campo, getattr(dados, campo, padrao) or padrao)
    req.categoria_id = categoria_id
    if categoria is not None:
        req.categoria = categoria.nome
        req.comprador_id = req.comprador_id or categoria.comprador_id
    if req.prioridade == "URGENTE":
        req.urgente = True
    req.itens.clear()
    db.flush()
    for n, it in enumerate(dados.itens, start=1):
        if it.produto_id is not None:
            produto = db.get(Produto, it.produto_id)
            if produto is None or produto.coligada_id not in (None, coligada):
                raise RegraNegocio(f"Item {n}: produto inválido para a coligada")
        req.itens.append(RequisicaoItem(
            item=n, produto_id=it.produto_id, descricao=it.descricao, unidade=it.unidade.upper(),
            quantidade=it.quantidade, valor_estimado=q(it.valor_estimado), quantidade_atendida_estoque=ZERO))
    _totalizar(req)
    db.flush()
    return req


def _alcadas_aplicaveis(db: Session, coligada_id: int, valor: Decimal) -> list[AlcadaAprovacao]:
    todas = db.scalars(select(AlcadaAprovacao).where(
        AlcadaAprovacao.coligada_id == coligada_id, AlcadaAprovacao.ativo).order_by(AlcadaAprovacao.ordem))
    return [a for a in todas if valor >= a.valor_minimo]


def submeter(db: Session, req: Requisicao) -> Requisicao:
    """Fecha o rascunho e monta a trilha de aprovação pelas alçadas aplicáveis ao valor (release strategy)."""
    if req.status != RASCUNHO:
        raise RegraNegocio("Requisição já submetida")
    if req.modalidade == "EMERGENCIAL":
        raise RegraNegocio("Requisição emergencial segue a aprovação extraordinária da compra emergencial")
    if req.valor_estimado <= 0:
        raise RegraNegocio("Valor estimado deve ser maior que zero")
    alcadas = _alcadas_aplicaveis(db, coligada_de(db, req.filial_id), req.valor_estimado)
    req.aprovacoes.clear()
    db.execute(delete(AprovacaoVoto).where(AprovacaoVoto.requisicao_id == req.id))
    db.flush()
    if not alcadas:
        # sem alçada configurada: aprovação direta
        req.status, req.nivel_atual = APROVADA, 0
    else:
        for a in alcadas:
            req.aprovacoes.append(RequisicaoAprovacao(ordem=a.ordem, descricao=a.descricao))
        req.status, req.nivel_atual = EM_APROVACAO, alcadas[0].ordem
    req.triagem, req.motivo_devolucao = "PENDENTE", None
    evento(db, "REQUISICAO", req.id, "Submetida", f"Valor estimado {req.valor_estimado}; "
           f"{len(alcadas)} nível(is) de alçada", filial_id=req.filial_id, requisicao_id=req.id)
    db.flush()
    return req


def alcada_atual(db: Session, req: Requisicao) -> AlcadaAprovacao | None:
    return db.scalar(select(AlcadaAprovacao).where(
        AlcadaAprovacao.coligada_id == coligada_de(db, req.filial_id), AlcadaAprovacao.ordem == req.nivel_atual,
        AlcadaAprovacao.ativo))


def pode_aprovar(db: Session, req: Requisicao, usuario, coligada_id: int) -> tuple[bool, int | None]:
    """(pode, id do aprovador substituído). Vale o aprovador, o perfil, o substituto da alçada dentro do prazo
    e a delegação vigente cadastrada no workflow; o administrador decide qualquer nível."""
    from app.modules.seguranca.models import UsuarioAcesso
    from app.modules.workflow import service as workflow
    alcada = alcada_atual(db, req)
    if alcada is None:
        return True, None
    if alcada.aprovador_id and alcada.aprovador_id == usuario.id:
        return True, None
    if alcada.perfil_id and db.scalar(select(UsuarioAcesso).where(
            UsuarioAcesso.usuario_id == usuario.id, UsuarioAcesso.coligada_id == coligada_id,
            UsuarioAcesso.perfil_id == alcada.perfil_id)):
        return True, None
    if alcada.substituto_id == usuario.id and (alcada.substituto_ate is None or alcada.substituto_ate >= date.today()):
        return True, alcada.aprovador_id
    if alcada.aprovador_id and workflow.delegacao_vigente(db, alcada.aprovador_id, usuario.id, 0, req.valor_estimado):
        return True, alcada.aprovador_id
    if usuario.admin:
        return True, None
    return False, None


def _pode_aprovar(db: Session, req: Requisicao, usuario, coligada_id: int) -> bool:
    return pode_aprovar(db, req, usuario, coligada_id)[0]


def votos(db: Session, req: Requisicao, ordem: int | None = None) -> list[AprovacaoVoto]:
    stmt = select(AprovacaoVoto).where(AprovacaoVoto.requisicao_id == req.id)
    if ordem is not None:
        stmt = stmt.where(AprovacaoVoto.ordem == ordem)
    return list(db.scalars(stmt.order_by(AprovacaoVoto.id)))


def decidir(db: Session, req: Requisicao, usuario, aprovado: bool, observacao: str | None) -> Requisicao:
    if req.status != EM_APROVACAO:
        raise RegraNegocio("Requisição não está em aprovação")
    coligada_id = coligada_de(db, req.filial_id)
    if usuario.id == req.solicitante_id:  # vale também para o administrador
        raise RegraNegocio("O solicitante não pode aprovar a própria requisição")
    pode, substituindo = pode_aprovar(db, req, usuario, coligada_id)
    if not pode:
        raise RegraNegocio(f"Você não tem alçada para aprovar o nível {req.nivel_atual} desta requisição")
    etapa = next((a for a in req.aprovacoes if a.ordem == req.nivel_atual and a.decisao == "PENDENTE"), None)
    if etapa is None:
        raise RegraNegocio("Não há etapa pendente neste nível")
    if not aprovado and not (observacao or "").strip():
        raise RegraNegocio("Informe o motivo da reprovação")
    ja = [v for v in votos(db, req, req.nivel_atual) if v.usuario_id == usuario.id]
    if ja:
        raise RegraNegocio("Você já registrou sua decisão neste nível; a aprovação paralela exige outro aprovador")
    db.add(AprovacaoVoto(requisicao_id=req.id, ordem=req.nivel_atual, usuario_id=usuario.id,
                         substituindo_id=substituindo, decisao="APROVADO" if aprovado else "REPROVADO",
                         parecer=(observacao or "")[:255] or None, data_hora=datetime.now()))
    db.flush()
    alcada = alcada_atual(db, req)
    quorum = max(1, alcada.quorum if alcada else 1)
    papel = f" (substituindo o aprovador {substituindo})" if substituindo else ""
    if not aprovado:
        etapa.decisao, etapa.usuario_id, etapa.data_hora = "REPROVADO", usuario.id, datetime.now()
        etapa.observacao = (observacao or "")[:255]
        req.status, req.motivo_reprovacao = REPROVADA, (observacao or "Reprovada")[:255]
        evento(db, "REQUISICAO", req.id, "Reprovada", f"Nível {etapa.ordem}{papel}: {observacao}",
               filial_id=req.filial_id, requisicao_id=req.id, usuario_id=usuario.id)
        db.flush()
        return req
    aprovados = sum(1 for v in votos(db, req, req.nivel_atual) if v.decisao == "APROVADO")
    if aprovados < quorum:
        etapa.observacao = f"{aprovados}/{quorum} aprovações registradas"
        evento(db, "REQUISICAO", req.id, "Aprovação parcial", f"Nível {etapa.ordem}: {aprovados}/{quorum}{papel}",
               filial_id=req.filial_id, requisicao_id=req.id, usuario_id=usuario.id)
        db.flush()
        return req
    etapa.decisao = "APROVADO"
    etapa.usuario_id = usuario.id
    etapa.data_hora = datetime.now()
    etapa.observacao = ((observacao or "") + (f" · quórum {quorum}" if quorum > 1 else "") + papel)[:255] or None
    proximas = [a for a in req.aprovacoes if a.decisao == "PENDENTE" and a.ordem > req.nivel_atual]
    if proximas:
        req.nivel_atual = min(a.ordem for a in proximas)
    else:
        req.status, req.nivel_atual = APROVADA, 0
    evento(db, "REQUISICAO", req.id, "Nível aprovado", f"Nível {etapa.ordem}{papel}",
           filial_id=req.filial_id, requisicao_id=req.id, usuario_id=usuario.id)
    db.flush()
    return req


def reabrir(db: Session, req: Requisicao) -> Requisicao:
    if req.status not in (REPROVADA, APROVADA):
        raise RegraNegocio("Só requisições aprovadas (sem cotação) ou reprovadas voltam para rascunho")
    if req.cotacao_vencedora_id or req.ordem_compra_id:
        raise RegraNegocio("Requisição já tem cotação aprovada ou ordem emitida")
    req.status, req.nivel_atual, req.motivo_reprovacao = RASCUNHO, 0, None
    req.aprovacoes.clear()
    db.execute(delete(AprovacaoVoto).where(AprovacaoVoto.requisicao_id == req.id))
    db.flush()
    return req


# ---- Fornecedor --------------------------------------------------------------

def _validar_fornecedor(db: Session, fornecedor_id: int, coligada_id: int) -> Parceiro:
    """Fornecedor ativo da coligada e apto para compra (bloqueio, homologação suspensa, certidão vencida)."""
    f = db.get(Parceiro, fornecedor_id)
    if f is None or not f.ativo or not f.eh_fornecedor or f.coligada_id not in (None, coligada_id):
        raise RegraNegocio("Fornecedor não encontrado, inativo ou não é fornecedor desta coligada")
    mestres.fornecedor_apto(db, f, "COMPRA")
    from app.modules.compras.fornecedor_ciclo import bloqueado
    if bloqueado(db, f.id, coligada_id):  # desenvolvimento de fornecedor (WF-05): bloqueado não recebe pedido
        raise RegraNegocio(f"Fornecedor {f.nome} bloqueado pela política de fornecedores (falha grave recorrente)")
    return f


validar_fornecedor = _validar_fornecedor


# ---- Cotação -----------------------------------------------------------------

def itens_a_comprar(req: Requisicao) -> dict[int, RequisicaoItem]:
    return {i.id: i for i in req.itens if i.quantidade_comprar > 0}


def criar_cotacao(db: Session, req: Requisicao, *, fornecedor_id: int, precos: dict[int, tuple], frete: Decimal,
                  condicao_pagamento_id: int | None = None, prazo_entrega_dias: int = 0, observacao: str | None = None,
                  validade: date | None = None, moeda: str = "BRL", forma_pagamento: str | None = None,
                  condicoes_garantia: str | None = None, arquivo_nome: str | None = None, tipo: str = "COTACAO",
                  rfq_id: int | None = None, rodada: int = 1) -> Cotacao:
    """Grava a proposta: `precos` = {requisicao_item_id: (preço unitário, alíquota IPI, alíquota ICMS)}."""
    if condicao_pagamento_id and db.get(CondicaoPagamento, condicao_pagamento_id) is None:
        raise RegraNegocio("Condição de pagamento inválida")
    if validade is not None and validade < date.today():
        raise RegraNegocio(f"Proposta com validade vencida em {validade:%d/%m/%Y}")
    itens_req = itens_a_comprar(req)
    if set(precos) != set(itens_req):
        raise RegraNegocio("A cotação deve ter preço para todos os itens da requisição")
    cot = Cotacao(requisicao_id=req.id, fornecedor_id=fornecedor_id, condicao_pagamento_id=condicao_pagamento_id,
                  prazo_entrega_dias=prazo_entrega_dias, valor_frete=q(frete), observacao=observacao,
                  validade=validade, moeda=(moeda or "BRL").upper(), forma_pagamento=forma_pagamento,
                  condicoes_garantia=condicoes_garantia, arquivo_nome=arquivo_nome, tipo=tipo, rfq_id=rfq_id,
                  rodada=rodada, situacao="VALIDA")
    db.add(cot)
    total, ipi, icms = q(frete), ZERO, ZERO
    linhas = []
    for item_id, (preco, aliq_ipi, aliq_icms) in precos.items():
        item = itens_req[item_id]
        if preco is None or Decimal(preco) < 0:
            raise RegraNegocio(f"Item {item.item}: preço inválido")
        valor = q(item.quantidade_comprar * Decimal(preco))
        ci = CotacaoItem(requisicao_item_id=item.id, preco_unitario=Decimal(preco), valor_total=valor,
                         aliquota_ipi=Decimal(aliq_ipi or 0), aliquota_icms=Decimal(aliq_icms or 0))
        cot.itens.append(ci)
        linhas.append(ci)
        total += valor
        ipi += q(valor * ci.aliquota_ipi / 100)
        icms += q(valor * ci.aliquota_icms / 100)
    for ci, parte in zip(linhas, ratear(q(frete), [ci.valor_total for ci in linhas])):
        ci.frete_alocado = parte
    cot.valor_total, cot.valor_ipi, cot.valor_icms = q(total), q(ipi), q(icms)
    if req.status == APROVADA:
        req.status = EM_COTACAO
    db.flush()
    return cot


def adicionar_cotacao(db: Session, req: Requisicao, dados) -> Cotacao:
    if req.status not in (APROVADA, EM_COTACAO):
        raise RegraNegocio("A requisição precisa estar aprovada para receber cotações")
    _validar_fornecedor(db, dados.fornecedor_id, coligada_de(db, req.filial_id))
    precos = {p.requisicao_item_id: (p.preco_unitario, getattr(p, "aliquota_ipi", 0), getattr(p, "aliquota_icms", 0))
              for p in dados.itens}
    cot = criar_cotacao(
        db, req, fornecedor_id=dados.fornecedor_id, precos=precos, frete=dados.valor_frete,
        condicao_pagamento_id=dados.condicao_pagamento_id, prazo_entrega_dias=dados.prazo_entrega_dias,
        observacao=dados.observacao, validade=getattr(dados, "validade", None), moeda=getattr(dados, "moeda", "BRL"),
        forma_pagamento=getattr(dados, "forma_pagamento", None),
        condicoes_garantia=getattr(dados, "condicoes_garantia", None))
    evento(db, "REQUISICAO", req.id, "Cotação recebida", f"Fornecedor {dados.fornecedor_id}: {cot.valor_total}",
           filial_id=req.filial_id, requisicao_id=req.id)
    return cot


def total_com_ipi(cot: Cotacao) -> Decimal:
    return q(cot.valor_total + (cot.valor_ipi or ZERO))


def exigir_cotacao_valida(db: Session, req: Requisicao, cot: Cotacao, data: date | None = None) -> None:
    """Revalidação na escolha e na emissão: proposta vigente, não substituída e fornecedor ainda apto."""
    data = data or date.today()
    if cot.situacao != "VALIDA":
        raise RegraNegocio(f"Proposta {cot.situacao.lower()} não pode ser escolhida")
    if cot.validade is not None and cot.validade < data:
        raise RegraNegocio(f"Cotação expirada em {cot.validade:%d/%m/%Y}: peça a revalidação ao fornecedor")
    _validar_fornecedor(db, cot.fornecedor_id, coligada_de(db, req.filial_id))


def _exigir_dentro_do_aprovado(req: Requisicao, valor: Decimal) -> None:
    if req.valor_estimado > 0 and valor > q(req.valor_estimado * (1 + TOLERANCIA_ESCOLHA)):
        raise RegraNegocio(f"A proposta ({valor}) supera em mais de 10% o valor aprovado ({req.valor_estimado}): "
                           "reabra a requisição para nova aprovação")


def escolher_vencedora(db: Session, req: Requisicao, cotacao: Cotacao) -> Requisicao:
    if req.status != EM_COTACAO:
        raise RegraNegocio("A requisição não está em cotação")
    if cotacao.requisicao_id != req.id:
        raise RegraNegocio("Cotação de outra requisição")
    exigir_cotacao_valida(db, req, cotacao)
    _exigir_dentro_do_aprovado(req, total_com_ipi(cotacao))
    for c in db.scalars(select(Cotacao).where(Cotacao.requisicao_id == req.id)):
        c.vencedora = c.id == cotacao.id
        for ci in c.itens:
            ci.adjudicado = c.id == cotacao.id
    req.cotacao_vencedora_id = cotacao.id
    req.status = COTACAO_APROVADA
    evento(db, "REQUISICAO", req.id, "Vencedora escolhida", f"Cotação {cotacao.id} · fornecedor "
           f"{cotacao.fornecedor_id} · {total_com_ipi(cotacao)}", filial_id=req.filial_id, requisicao_id=req.id)
    db.flush()
    return req


def escolher_por_item(db: Session, req: Requisicao, escolhas: dict[int, int]) -> Requisicao:
    """Divide a requisição entre fornecedores: cada item vai para a proposta escolhida (uma OC por fornecedor)."""
    if req.status != EM_COTACAO:
        raise RegraNegocio("A requisição não está em cotação")
    itens_req = itens_a_comprar(req)
    if set(escolhas) != set(itens_req):
        raise RegraNegocio("Escolha uma proposta para cada item da requisição")
    cotacoes = {c.id: c for c in db.scalars(select(Cotacao).where(Cotacao.requisicao_id == req.id))}
    total = ZERO
    usadas = set()
    for item_id, cot_id in escolhas.items():
        cot = cotacoes.get(cot_id)
        if cot is None:
            raise RegraNegocio(f"Proposta {cot_id} não pertence a esta requisição")
        if cot_id not in usadas:
            exigir_cotacao_valida(db, req, cot)
            usadas.add(cot_id)
        ci = next((x for x in cot.itens if x.requisicao_item_id == item_id), None)
        if ci is None:
            raise RegraNegocio(f"A proposta {cot_id} não cotou o item {itens_req[item_id].item}")
        total += ci.valor_total + ci.frete_alocado + q(ci.valor_total * ci.aliquota_ipi / 100)
    _exigir_dentro_do_aprovado(req, q(total))
    for c in cotacoes.values():
        for ci in c.itens:
            ci.adjudicado = escolhas.get(ci.requisicao_item_id) == c.id
        c.vencedora = c.id in usadas
    maior = max(usadas, key=lambda cid: sum(ci.valor_total for ci in cotacoes[cid].itens if ci.adjudicado))
    req.cotacao_vencedora_id = maior
    req.status = COTACAO_APROVADA
    evento(db, "REQUISICAO", req.id, "Adjudicação por item", f"{len(usadas)} fornecedor(es); total {q(total)}",
           filial_id=req.filial_id, requisicao_id=req.id)
    db.flush()
    return req


# ---- Ordem de compra ---------------------------------------------------------

def _taxa_cambio(db: Session, moeda: str, data: date, informada: Decimal | None) -> Decimal:
    if moeda == "BRL":
        return Decimal(1)
    if informada:
        if informada <= 0:
            raise RegraNegocio("Taxa de câmbio deve ser positiva")
        return Decimal(informada)
    from app.modules.corporativo import service as corporativo
    try:
        return Decimal(corporativo.taxa(db, moeda, "BRL", data))
    except RegraNegocio as exc:
        raise RegraNegocio(f"Informe a taxa de câmbio de {moeda} para a OC ({exc})") from exc


def emitir_ordem(db: Session, req: Requisicao, usuario_id: int, data, natureza_id: int | None,
                 condicao_pagamento_id: int | None, gerar_titulo: bool = True, local_id: int | None = None,
                 taxa_cambio: Decimal | None = None) -> OrdemCompra:
    """Emite uma OC por proposta adjudicada (divisão por fornecedor). Com `gerar_titulo` o título nasce na emissão
    (fluxo simples); sem ele, o título sai da nota conferida em três vias (pedido × recebimento × nota)."""
    if req.status != COTACAO_APROVADA:
        raise RegraNegocio("Escolha a cotação vencedora antes de emitir a ordem de compra")
    if local_id is not None:
        from app.modules.estoque import service as estoque
        estoque.validar_local(db, local_id, req.filial_id)
    cotacoes = [c for c in db.scalars(select(Cotacao).where(Cotacao.requisicao_id == req.id).order_by(Cotacao.id))
                if any(ci.adjudicado for ci in c.itens)]
    if not cotacoes:  # escolha feita antes do controle por item
        cotacoes = [db.get(Cotacao, req.cotacao_vencedora_id)]
        for ci in cotacoes[0].itens:
            ci.adjudicado = True
    itens_req = {i.id: i for i in req.itens}
    primeira = None
    for cot in cotacoes:
        exigir_cotacao_valida(db, req, cot, data)
        condicao_id = condicao_pagamento_id or cot.condicao_pagamento_id
        condicao = db.get(CondicaoPagamento, condicao_id) if condicao_id else None
        if gerar_titulo and condicao is None:
            raise RegraNegocio("Informe a condição de pagamento para gerar o título a pagar")
        adjudicados = [ci for ci in cot.itens if ci.adjudicado]
        inteira = len(adjudicados) == len(cot.itens)
        valor_itens = sum((ci.valor_total for ci in adjudicados), ZERO)
        frete = cot.valor_frete if inteira else sum((ci.frete_alocado for ci in adjudicados), ZERO)
        ipi = q(sum((ci.valor_total * ci.aliquota_ipi / 100 for ci in adjudicados), ZERO))
        taxa = _taxa_cambio(db, cot.moeda, data, taxa_cambio)
        prometida = date.fromordinal(data.toordinal() + (cot.prazo_entrega_dias or 0))
        oc = OrdemCompra(filial_id=req.filial_id, numero=proximo_numero(db, req.filial_id, "OC"),
                         requisicao_id=req.id, cotacao_id=cot.id, fornecedor_id=cot.fornecedor_id,
                         condicao_pagamento_id=condicao_id, natureza_id=natureza_id or req.natureza_id,
                         data_emissao=data, valor_total=q(valor_itens + frete + ipi), emitida_por=usuario_id,
                         data_prometida=prometida, local_id=local_id, modalidade=req.modalidade,
                         contrato_id=req.contrato_id, moeda=cot.moeda, taxa_cambio=taxa, valor_frete=q(frete),
                         valor_ipi=ipi, titulo_na_emissao=gerar_titulo, status="EMITIDA")
        for n, ci in enumerate(adjudicados, start=1):
            ri = itens_req[ci.requisicao_item_id]
            oc.itens.append(OrdemCompraItem(
                item=n, requisicao_item_id=ri.id, cotacao_item_id=ci.id, produto_id=ri.produto_id,
                descricao=ri.descricao, unidade=ri.unidade, quantidade=ri.quantidade_comprar,
                preco_unitario=ci.preco_unitario, aliquota_ipi=ci.aliquota_ipi, aliquota_icms=ci.aliquota_icms,
                data_prevista=prometida))
        from app.modules.compras import piloto_v10  # V10 CPR-04: teto e nº de OCs do fornecedor em piloto
        piloto_v10.conferir_oc(db, oc.fornecedor_id, coligada_de(db, req.filial_id), oc.valor_total)
        db.add(oc)
        db.flush()
        primeira = primeira or oc
        if gerar_titulo:
            financeiro.gerar_titulos(
                db, filial_id=req.filial_id, tipo="PAGAR", prefixo="OC", numero=str(oc.numero),
                parceiro_id=cot.fornecedor_id, natureza_id=oc.natureza_id, emissao=data,
                total=q(oc.valor_total * taxa), vencimentos=condicao.vencimentos(data), origem=ORIGEM_OC,
                origem_id=oc.id, historico=f"Ordem de compra {oc.numero} - requisição {req.numero}")
        evento(db, "OC", oc.id, "Emitida", f"OC {oc.numero} · fornecedor {oc.fornecedor_id} · {oc.valor_total} "
               f"{oc.moeda}", filial_id=req.filial_id, requisicao_id=req.id, usuario_id=usuario_id)
    req.ordem_compra_id, req.status = primeira.id, ORDEM_EMITIDA
    db.flush()
    return primeira


def ordens_da_requisicao(db: Session, req: Requisicao) -> list[OrdemCompra]:
    return list(db.scalars(select(OrdemCompra).where(OrdemCompra.requisicao_id == req.id).order_by(OrdemCompra.id)))


def cancelar(db: Session, req: Requisicao, motivo: str) -> Requisicao:
    if req.status == CANCELADA:
        raise RegraNegocio("Requisição já cancelada")
    for oc in ordens_da_requisicao(db, req):
        if oc.status == OC_CANCELADA:
            continue
        if db.scalar(select(Recebimento.id).where(Recebimento.ordem_id == oc.id, Recebimento.status == "ACEITO")):
            raise RegraNegocio(f"OC {oc.numero} tem recebimento aceito: estorne o recebimento antes de cancelar")
        if db.scalar(select(NotaFornecedor.id).where(NotaFornecedor.ordem_id == oc.id,
                                                     NotaFornecedor.status == "LIBERADA")):
            raise RegraNegocio(f"OC {oc.numero} tem nota liberada: cancele a nota antes")
        titulos = financeiro.titulos_da_origem(db, ORIGEM_OC, oc.id)
        if any(t.valor_baixado for t in titulos):
            raise RegraNegocio("A ordem já tem pagamento; estorne as baixas antes de cancelar")
        financeiro.cancelar_titulos_da_origem(db, ORIGEM_OC, oc.id)
        for rec in db.scalars(select(Recebimento).where(Recebimento.ordem_id == oc.id,
                                                       Recebimento.status == "EM_CONFERENCIA")):
            rec.status = "ESTORNADO"
        oc.status = CANCELADA
        evento(db, "OC", oc.id, "Cancelada", motivo, filial_id=oc.filial_id, requisicao_id=req.id)
    for rfq in db.scalars(select(Rfq).where(Rfq.requisicao_id == req.id,
                                            Rfq.status.in_(("RASCUNHO", "ENVIADA", "EM_NEGOCIACAO")))):
        rfq.status, rfq.motivo_cancelamento = "CANCELADA", f"Requisição cancelada: {motivo}"[:255]
    req.status, req.motivo_reprovacao = CANCELADA, motivo[:255] or None
    evento(db, "REQUISICAO", req.id, "Cancelada", motivo, filial_id=req.filial_id, requisicao_id=req.id)
    db.flush()
    return req


def concluir(db: Session, req: Requisicao) -> Requisicao:
    if req.status != ORDEM_EMITIDA:
        raise RegraNegocio("Só requisições com ordem emitida podem ser concluídas")
    req.status = CONCLUIDA
    db.flush()
    return req


# ---- pedido direto de uma demanda aprovada na origem (claude-1 — fechamento) ------------------------

def emitir_pedido_direto(db: Session, filial: Filial, *, fornecedor_id: int, condicao_pagamento_id: int | None,
                         itens: list[dict], titulo: str, origem: str, usuario_id: int,
                         data_necessidade: date | None = None, prazo_entrega_dias: int = 0,
                         natureza_id: int | None = None, centro_custo_id: int | None = None,
                         local_id: int | None = None) -> OrdemCompra:
    """OC para uma demanda que já foi aprovada fora das alçadas de compra (pedido à fábrica de uma venda
    formalizada). A requisição nasce aprovada com a aprovação herdada da origem, a cotação é a do fornecedor
    definido na venda e a OC segue o fluxo normal (confirmação, recebimento e nota em três vias).

    `itens`: [{produto_id, descricao, unidade, quantidade, preco_unitario}]."""
    from types import SimpleNamespace
    coligada = coligada_de(db, filial.id)
    _validar_fornecedor(db, fornecedor_id, coligada)
    if condicao_pagamento_id is None or db.get(CondicaoPagamento, condicao_pagamento_id) is None:
        raise RegraNegocio("Informe a condição de pagamento do pedido ao fornecedor")
    if not itens:
        raise RegraNegocio("Informe ao menos um item")
    for i in itens:
        if Decimal(i["quantidade"]) <= 0:
            raise RegraNegocio(f"{i['descricao']}: quantidade deve ser positiva")
        if i.get("preco_unitario") is None or Decimal(i["preco_unitario"]) <= 0:
            raise RegraNegocio(f"{i['descricao']}: informe o preço (custo) do fornecedor")
    dados = SimpleNamespace(
        titulo=titulo[:150], setor="Comercial", categoria=None, justificativa=origem, urgente=False,
        data_necessidade=data_necessidade, observacao=origem, centro_custo_id=centro_custo_id, natureza_id=natureza_id,
        itens=[SimpleNamespace(produto_id=i.get("produto_id"), descricao=i["descricao"][:200],
                               unidade=(i.get("unidade") or "UN")[:6], quantidade=Decimal(i["quantidade"]),
                               valor_estimado=Decimal(i["preco_unitario"])) for i in itens])
    req = salvar(db, filial, dados, usuario_id)
    req.status, req.nivel_atual, req.triagem = APROVADA, 0, "TRIADA"
    req.aprovacoes.append(RequisicaoAprovacao(ordem=0, descricao="Aprovada na origem", decisao="APROVADO",
                                              usuario_id=usuario_id, data_hora=datetime.now(),
                                              observacao=origem[:255]))
    evento(db, "REQUISICAO", req.id, "Criada pela origem", origem, filial_id=filial.id, requisicao_id=req.id,
           usuario_id=usuario_id)
    db.flush()
    cot = criar_cotacao(db, req, fornecedor_id=fornecedor_id, condicao_pagamento_id=condicao_pagamento_id,
                        precos={ri.id: (Decimal(i["preco_unitario"]), 0, 0) for ri, i in zip(req.itens, itens)},
                        frete=ZERO, prazo_entrega_dias=prazo_entrega_dias, observacao=origem[:500])
    escolher_vencedora(db, req, cot)
    return emitir_ordem(db, req, usuario_id, date.today(), natureza_id, condicao_pagamento_id, gerar_titulo=False,
                        local_id=local_id)
