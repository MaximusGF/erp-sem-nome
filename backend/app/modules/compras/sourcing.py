"""Sourcing: triagem e consolidação de requisições, RFQ com convidados e critérios, propostas, mapa comparativo
normalizado, rodadas de negociação, adjudicação, contratos de fornecimento (source-to-contract, catálogo e
liberações) e compras emergenciais. Sem commit: a rota confirma.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros import mestres
from app.modules.cadastros.models import CondicaoPagamento, Parceiro, Produto
from app.modules.compras import service as base
from app.modules.compras.models import (
    APROVADA, ATENDIDA, CONSOLIDADA, EM_COTACAO, RASCUNHO, Cotacao, Requisicao,
    RequisicaoAprovacao, RequisicaoItem,
)
from app.modules.compras.models_p2p import (
    AvaliacaoCompras, CategoriaCompra, CompraEmergencial, ContratoFornecimento, ContratoItem, ContratoLiberacao,
    ContratoReajuste, EvidenciaEmergencial, HomologacaoCategoria, Negociacao, Rfq, RfqConvidado, TriagemChecklist,
)
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero, proximo_numero_coligada
from app.modules.estoque.models import LocalEstoque

RFQ_ABERTAS = ("ENVIADA", "EM_NEGOCIACAO")


# ---- Categorias --------------------------------------------------------------

def documentos_da_categoria(cat: CategoriaCompra | None) -> list[str]:
    if cat is None or not cat.documentos_exigidos:
        return []
    return [d.strip().upper() for d in cat.documentos_exigidos.split(",") if d.strip()]


def homologado(db: Session, fornecedor_id: int, categoria_id: int, hoje: date | None = None) -> bool:
    hoje = hoje or date.today()
    return db.scalar(select(func.count()).select_from(HomologacaoCategoria).where(
        HomologacaoCategoria.fornecedor_id == fornecedor_id, HomologacaoCategoria.categoria_id == categoria_id,
        HomologacaoCategoria.status == "APROVADA",
        (HomologacaoCategoria.validade.is_(None)) | (HomologacaoCategoria.validade >= hoje))) > 0


# ---- Triagem e consolidação (ERP-0038, ERP-0039) ------------------------------

def saldo_filial(db: Session, produto_id: int, filial_id: int) -> Decimal:
    from app.modules.estoque import service as estoque
    locais = db.scalars(select(LocalEstoque.id).where(LocalEstoque.filial_id == filial_id, LocalEstoque.ativo))
    return sum((estoque.quantidade_disponivel(db, produto_id, lid) for lid in locais), ZERO)


def verificacao_orcamento(db: Session, req: Requisicao) -> dict:
    """Disponível da versão aprovada do orçamento (Controladoria) para natureza × centro × mês da necessidade."""
    from app.modules.controladoria import service as controladoria
    from app.modules.controladoria.models import VersaoOrcamento
    if not req.natureza_id:
        return {"situacao": "SEM_NATUREZA", "disponivel": None, "texto": "Requisição sem natureza orçamentária"}
    ref = req.data_necessidade or date.today()
    versao = db.scalars(select(VersaoOrcamento).where(
        VersaoOrcamento.coligada_id == base.coligada_de(db, req.filial_id), VersaoOrcamento.ano == ref.year,
        VersaoOrcamento.tipo == "ORCAMENTO", VersaoOrcamento.estado == "APROVADO")
        .order_by(VersaoOrcamento.id.desc())).first()
    if versao is None:
        return {"situacao": "SEM_ORCAMENTO", "disponivel": None, "texto": f"Sem orçamento aprovado para {ref.year}"}
    disp = controladoria.disponivel(db, versao, req.natureza_id, req.centro_custo_id, ref.month)
    ok = disp >= req.valor_estimado
    return {"situacao": "OK" if ok else "INSUFICIENTE", "disponivel": disp,
            "texto": f"Disponível {disp} para {req.valor_estimado} ({versao.codigo}/{ref.month:02d})"}


def contratos_vigentes_do_produto(db: Session, coligada_id: int, produto_id: int, hoje: date | None = None):
    hoje = hoje or date.today()
    return list(db.scalars(select(ContratoFornecimento).join(ContratoItem).where(
        ContratoFornecimento.coligada_id == coligada_id, ContratoFornecimento.status == "VIGENTE",
        ContratoFornecimento.vigencia_inicio <= hoje, ContratoFornecimento.vigencia_fim >= hoje,
        ContratoItem.produto_id == produto_id).distinct()))


def analise_triagem(db: Session, req: Requisicao) -> dict:
    coligada = base.coligada_de(db, req.filial_id)
    itens = []
    for i in req.itens:
        produto = db.get(Produto, i.produto_id) if i.produto_id else None
        saldo = saldo_filial(db, i.produto_id, req.filial_id) if produto and produto.controla_estoque else None
        contratos = contratos_vigentes_do_produto(db, coligada, i.produto_id) if i.produto_id else []
        itens.append({"id": i.id, "item": i.item, "descricao": i.descricao, "unidade": i.unidade,
                      "quantidade": i.quantidade, "atendida_estoque": i.quantidade_atendida_estoque,
                      "a_comprar": i.quantidade_comprar, "produto_homologado": bool(produto and produto.ativo),
                      "saldo_estoque": saldo, "contratos": [{"id": c.id, "numero": c.numero} for c in contratos]})
    hoje = date.today()
    prazo = (req.data_necessidade - hoje).days if req.data_necessidade else None
    elegivel = req.status == APROVADA and all(i.quantidade > 0 for i in req.itens) and (prazo is None or prazo >= 0)
    return {"requisicao_id": req.id, "status": req.status, "triagem": req.triagem, "itens": itens,
            "quantidade_itens": len(req.itens), "prazo_atendimento_dias": prazo,
            "necessidade_elegivel": elegivel, "orcamento": verificacao_orcamento(db, req),
            "contrato_vigente": any(i["contratos"] for i in itens),
            "atendivel_estoque": any((i["saldo_estoque"] or 0) > 0 and i["a_comprar"] > 0 for i in itens),
            "checklist": [{"criterio": c.criterio, "resultado": c.resultado, "observacao": c.observacao}
                          for c in db.scalars(select(TriagemChecklist).where(
                              TriagemChecklist.requisicao_id == req.id).order_by(TriagemChecklist.id))]}


def triar(db: Session, req: Requisicao, dados, usuario_id: int) -> Requisicao:
    """Decisão do comprador sobre a requisição aprovada: comprar, atender pelo estoque, usar contrato ou devolver."""
    if req.status != APROVADA:
        raise RegraNegocio("Só requisição aprovada (antes da cotação) passa pela triagem")
    if req.triagem == "TRIADA" and dados.decisao != "ATENDER_ESTOQUE":
        raise RegraNegocio("Requisição já triada")
    if not dados.checklist:
        raise RegraNegocio("Preencha o checklist da triagem")
    if any(c.resultado == "NOK" and not (c.observacao or "").strip() for c in dados.checklist):
        raise RegraNegocio("Critério reprovado no checklist exige observação")
    for c in db.scalars(select(TriagemChecklist).where(TriagemChecklist.requisicao_id == req.id)):
        db.delete(c)
    for c in dados.checklist:
        db.add(TriagemChecklist(requisicao_id=req.id, criterio=c.criterio, resultado=c.resultado,
                                observacao=c.observacao))
    if dados.comprador_id:
        req.comprador_id = dados.comprador_id
    decisao = dados.decisao
    if decisao == "DEVOLVER":
        if not (dados.motivo_devolucao or "").strip():
            raise RegraNegocio("Informe o motivo da devolução ao solicitante")
        req.status, req.nivel_atual, req.triagem = RASCUNHO, 0, "DEVOLVIDA"
        req.motivo_devolucao = dados.motivo_devolucao[:255]
        req.aprovacoes.clear()
    elif decisao == "COMPRAR":
        orc = verificacao_orcamento(db, req)
        if orc["situacao"] == "INSUFICIENTE" and not (dados.alternativa or "").strip():
            raise RegraNegocio(f"Orçamento insuficiente ({orc['texto']}): justifique a exceção em 'alternativa'")
        req.triagem = "TRIADA"
    elif decisao == "CONTRATO":
        contrato = db.get(ContratoFornecimento, dados.contrato_id or 0)
        if contrato is None or contrato.coligada_id != base.coligada_de(db, req.filial_id):
            raise RegraNegocio("Informe um contrato de fornecimento da coligada")
        _exigir_vigente(contrato)
        for i in req.itens:
            _item_do_contrato(contrato, i)
        req.modalidade, req.contrato_id, req.triagem = "CONTRATO", contrato.id, "TRIADA"
    elif decisao == "ATENDER_ESTOQUE":
        _atender_estoque(db, req, dados.local_id, usuario_id)
    else:
        raise RegraNegocio("Decisão de triagem inválida")
    req.decisao_triagem = decisao
    req.alternativa_atendimento = (dados.alternativa or "")[:255] or None
    req.triado_por, req.triado_em = usuario_id, datetime.now()
    base.evento(db, "REQUISICAO", req.id, f"Triagem: {decisao}",
                dados.motivo_devolucao or dados.alternativa or "Triagem do comprador",
                filial_id=req.filial_id, requisicao_id=req.id, usuario_id=usuario_id)
    db.flush()
    return req


def _atender_estoque(db: Session, req: Requisicao, local_id: int | None, usuario_id: int) -> None:
    from app.modules.estoque import service as estoque
    if not local_id:
        raise RegraNegocio("Informe o local de estoque para atender a requisição")
    estoque.validar_local(db, local_id, req.filial_id)
    atendeu = False
    for i in req.itens:
        if not i.produto_id or i.quantidade_comprar <= 0:
            continue
        produto = db.get(Produto, i.produto_id)
        if not produto.controla_estoque:
            continue
        disponivel = estoque.quantidade_disponivel(db, produto.id, local_id)
        qtd = min(disponivel, i.quantidade_comprar)
        if qtd <= 0:
            continue
        estoque.saida(db, produto=produto, local_id=local_id, data=date.today(), quantidade=qtd,
                      historico=f"Atendimento da requisição {req.numero} item {i.item}")
        i.quantidade_atendida_estoque = (i.quantidade_atendida_estoque or ZERO) + qtd
        atendeu = True
    if not atendeu:
        raise RegraNegocio("Sem saldo em estoque no local para atender os itens da requisição")
    if all(i.quantidade_comprar <= 0 for i in req.itens):
        req.status, req.triagem = ATENDIDA, "TRIADA"
    else:
        # o que faltou segue para compra
        req.triagem = "TRIADA"
        req.valor_estimado = q(sum((i.quantidade_comprar * i.valor_estimado for i in req.itens), ZERO))


def consolidar(db: Session, filial: Filial, ids: list[int], titulo: str, usuario_id: int) -> Requisicao:
    """Junta requisições aprovadas da mesma filial numa só (itens somados por produto/descrição)."""
    if len(set(ids)) < 2:
        raise RegraNegocio("Selecione ao menos duas requisições para consolidar")
    reqs = [db.get(Requisicao, i) for i in sorted(set(ids))]
    if any(r is None or r.filial_id != filial.id for r in reqs):
        raise RegraNegocio("Todas as requisições devem ser da filial ativa")
    return criar_consolidada(db, filial, reqs, titulo, usuario_id)


def validar_consolidaveis(db: Session, reqs: list[Requisicao]) -> int | None:
    """Aprovadas, sem cotação, spot e da mesma categoria. Devolve a categoria comum."""
    for r in reqs:
        if r.status != APROVADA or r.triagem == "DEVOLVIDA":
            raise RegraNegocio(f"Requisição {r.numero} não está aprovada aguardando compra")
        if db.scalar(select(func.count()).select_from(Cotacao).where(Cotacao.requisicao_id == r.id)):
            raise RegraNegocio(f"Requisição {r.numero} já tem cotação")
        if r.modalidade != "SPOT":
            raise RegraNegocio(f"Requisição {r.numero} é de modalidade {r.modalidade}")
    categorias = {r.categoria_id for r in reqs if r.categoria_id}
    if len(categorias) > 1:
        raise RegraNegocio("Só se consolidam requisições da mesma categoria de compra")
    return next(iter(categorias), None)


def criar_consolidada(db: Session, filial: Filial, reqs: list[Requisicao], titulo: str, usuario_id: int,
                      justificativa: str | None = None) -> Requisicao:
    """Nova requisição aprovada na `filial` com os itens somados; as de origem ficam CONSOLIDADA."""
    categoria_id = validar_consolidaveis(db, reqs)
    agrupado: dict[tuple, dict] = {}
    for r in reqs:
        for i in r.itens:
            if i.quantidade_comprar <= 0:
                continue
            chave = (i.produto_id,) if i.produto_id else (None, i.descricao.strip().lower(), i.unidade)
            g = agrupado.setdefault(chave, {"produto_id": i.produto_id, "descricao": i.descricao,
                                            "unidade": i.unidade, "quantidade": ZERO, "valor": ZERO,
                                            "origem": r.id})
            fator = Decimal(1)
            if (i.unidade or "").upper() != (g["unidade"] or "").upper():  # v5 04-01: só soma unidades compatíveis
                from app.modules.cadastros.mestres import fator_conversao
                try:
                    fator = fator_conversao(db, i.unidade or "UN", g["unidade"] or "UN", i.produto_id)
                except RegraNegocio:
                    raise RegraNegocio(f"Unidades incompatíveis para '{i.descricao}': {i.unidade} × {g['unidade']} "
                                       "(cadastre a conversão ou não consolide)")
            g["quantidade"] += i.quantidade_comprar * fator
            g["valor"] += i.quantidade_comprar * i.valor_estimado
    nova = Requisicao(filial_id=filial.id, numero=proximo_numero(db, filial.id, "REQ"), titulo=titulo[:150],
                      solicitante_id=usuario_id, status=APROVADA, nivel_atual=0, triagem="PENDENTE",
                      categoria_id=categoria_id, categoria=reqs[0].categoria,
                      urgente=any(r.urgente for r in reqs), prioridade=max(
                          (r.prioridade for r in reqs), key=lambda p: ["BAIXA", "MEDIA", "ALTA", "URGENTE"].index(p)
                          if p in ("BAIXA", "MEDIA", "ALTA", "URGENTE") else 1),
                      data_necessidade=min((r.data_necessidade for r in reqs if r.data_necessidade), default=None),
                      justificativa=justificativa or "Consolidação das requisições " + ", ".join(
                          str(r.numero) for r in reqs),
                      centro_custo_id=reqs[0].centro_custo_id, natureza_id=reqs[0].natureza_id,
                      comprador_id=reqs[0].comprador_id, modalidade="SPOT")
    db.add(nova)
    db.flush()
    for n, g in enumerate(agrupado.values(), start=1):
        nova.itens.append(RequisicaoItem(item=n, produto_id=g["produto_id"], descricao=g["descricao"],
                                         unidade=g["unidade"], quantidade=g["quantidade"],
                                         valor_estimado=q(g["valor"] / g["quantidade"]) if g["quantidade"] else ZERO,
                                         quantidade_atendida_estoque=ZERO, origem_requisicao_id=g["origem"]))
    nova.aprovacoes.append(RequisicaoAprovacao(ordem=0, descricao="Herdada das requisições consolidadas",
                                               decisao="APROVADO", usuario_id=usuario_id, data_hora=datetime.now(),
                                               observacao=", ".join(str(r.numero) for r in reqs)))
    base._totalizar(nova)
    for r in reqs:
        r.status, r.consolidada_em_id = CONSOLIDADA, nova.id
        base.evento(db, "REQUISICAO", r.id, "Consolidada", f"Absorvida pela requisição {nova.numero}",
                    filial_id=filial.id, requisicao_id=r.id, usuario_id=usuario_id)
    base.evento(db, "REQUISICAO", nova.id, "Criada por consolidação",
                "Origens: " + ", ".join(str(r.numero) for r in reqs), filial_id=filial.id, requisicao_id=nova.id,
                usuario_id=usuario_id)
    db.flush()
    return nova


# ---- RFQ (ERP-0040) ------------------------------------------------------------

def _validar_pesos(dados) -> None:
    if dados.peso_preco + dados.peso_prazo + dados.peso_qualidade != 100:
        raise RegraNegocio("Os pesos de preço, prazo e qualidade devem somar 100")


def salvar_rfq(db: Session, filial: Filial, dados, usuario_id: int, rfq: Rfq | None = None) -> Rfq:
    req = db.get(Requisicao, dados.requisicao_id)
    if req is None or req.filial_id != filial.id:
        raise RegraNegocio("Requisição de origem não encontrada na filial")
    if req.status not in (APROVADA, EM_COTACAO):
        raise RegraNegocio("A requisição precisa estar aprovada e sem vencedora para abrir RFQ")
    if req.modalidade != "SPOT":
        raise RegraNegocio(f"Requisição de modalidade {req.modalidade} não abre RFQ")
    if not base.itens_a_comprar(req):
        raise RegraNegocio("Requisição sem itens a comprar")
    if rfq is not None and rfq.status != "RASCUNHO":
        raise RegraNegocio("Só RFQ em rascunho pode ser alterada")
    outra = db.scalar(select(Rfq).where(Rfq.requisicao_id == req.id, Rfq.status.in_(("RASCUNHO",) + RFQ_ABERTAS),
                                        Rfq.id != (rfq.id if rfq else 0)))
    if outra is not None:
        raise RegraNegocio(f"A requisição já tem a RFQ {outra.numero} em andamento")
    _validar_pesos(dados)
    if dados.prazo_resposta < date.today():
        raise RegraNegocio("Prazo de resposta já passou")
    fornecedores = list(dict.fromkeys(dados.fornecedores))
    if not fornecedores:
        raise RegraNegocio("Convide ao menos um fornecedor")
    coligada = filial.coligada_id
    for fid in fornecedores:
        f = db.get(Parceiro, fid)
        if f is None or not f.eh_fornecedor or f.coligada_id not in (None, coligada):
            raise RegraNegocio(f"Fornecedor {fid} inválido para a coligada")
    if rfq is None:
        rfq = Rfq(filial_id=filial.id, numero=proximo_numero(db, filial.id, "RFQ"), requisicao_id=req.id,
                  status="RASCUNHO", rodada_atual=1)
        db.add(rfq)
    for campo in ("prazo_resposta", "especificacao_tecnica", "condicoes_comerciais", "modelo_proposta", "anexos",
                  "peso_preco", "peso_prazo", "peso_qualidade", "taxa_financeira_mensal", "recupera_icms",
                  "max_rodadas"):
        setattr(rfq, campo, getattr(dados, campo))
    rfq.moeda = dados.moeda.upper()
    rfq.categoria_id = req.categoria_id
    rfq.comprador_id = dados.comprador_id or req.comprador_id or usuario_id
    atuais = {c.fornecedor_id: c for c in rfq.convidados}
    for fid in list(atuais):
        if fid not in fornecedores:
            rfq.convidados.remove(atuais[fid])
    emails = dados.emails or {}
    for fid in fornecedores:
        f = db.get(Parceiro, fid)
        if fid not in atuais:
            rfq.convidados.append(RfqConvidado(fornecedor_id=fid, email=emails.get(str(fid)) or f.email))
        elif emails.get(str(fid)):
            atuais[fid].email = emails[str(fid)]
    db.flush()
    return rfq


def enviar_rfq(db: Session, rfq: Rfq, usuario_id: int) -> Rfq:
    if rfq.status != "RASCUNHO":
        raise RegraNegocio("RFQ já enviada")
    if rfq.prazo_resposta < date.today():
        raise RegraNegocio("Prazo de resposta já passou: ajuste antes de enviar")
    cat = db.get(CategoriaCompra, rfq.categoria_id) if rfq.categoria_id else None
    minimo = cat.minimo_fornecedores if cat else 1
    if len(rfq.convidados) < minimo:
        raise RegraNegocio(f"A categoria {cat.nome} exige ao menos {minimo} fornecedores convidados")
    req = db.get(Requisicao, rfq.requisicao_id)
    coligada = base.coligada_de(db, rfq.filial_id)
    for c in rfq.convidados:
        f = base.validar_fornecedor(db, c.fornecedor_id, coligada)
        if cat and cat.exige_homologacao and not homologado(db, c.fornecedor_id, cat.id):
            raise RegraNegocio(f"Fornecedor {f.nome} não está homologado na categoria {cat.nome}")
        if not (c.email or "").strip():
            raise RegraNegocio(f"Informe o e-mail do convite para {f.nome}")
        c.data_convite, c.status_resposta, c.rodada = date.today(), "CONVIDADO", 1
    rfq.status = "ENVIADA"
    if req.status == APROVADA:
        req.status = EM_COTACAO
    base.evento(db, "RFQ", rfq.id, "Enviada", f"RFQ {rfq.numero}: {len(rfq.convidados)} convidado(s), "
                f"resposta até {rfq.prazo_resposta:%d/%m/%Y}", filial_id=rfq.filial_id, requisicao_id=req.id,
                usuario_id=usuario_id)
    db.flush()
    return rfq


def cancelar_rfq(db: Session, rfq: Rfq, motivo: str, usuario_id: int) -> Rfq:
    if rfq.status in ("ADJUDICADA", "CANCELADA"):
        raise RegraNegocio(f"RFQ {rfq.status.lower()} não pode ser cancelada")
    rfq.status, rfq.motivo_cancelamento = "CANCELADA", motivo[:255]
    for c in db.scalars(select(Cotacao).where(Cotacao.rfq_id == rfq.id, Cotacao.situacao == "VALIDA")):
        c.situacao = "DESCLASSIFICADA"
    base.evento(db, "RFQ", rfq.id, "Cancelada", motivo, filial_id=rfq.filial_id, requisicao_id=rfq.requisicao_id,
                usuario_id=usuario_id)
    db.flush()
    return rfq


def _convidado(rfq: Rfq, fornecedor_id: int) -> RfqConvidado:
    c = next((c for c in rfq.convidados if c.fornecedor_id == fornecedor_id), None)
    if c is None:
        raise RegraNegocio("Fornecedor não foi convidado para esta RFQ")
    return c


def propostas(db: Session, rfq: Rfq, todas: bool = False) -> list[Cotacao]:
    stmt = select(Cotacao).where(Cotacao.rfq_id == rfq.id)
    if not todas:
        stmt = stmt.where(Cotacao.situacao == "VALIDA")
    return list(db.scalars(stmt.order_by(Cotacao.rodada, Cotacao.id)))


# ---- Propostas recebidas (ERP-0041) --------------------------------------------

def registrar_proposta(db: Session, rfq: Rfq, dados, usuario_id: int) -> Cotacao:
    if rfq.status != "ENVIADA":
        raise RegraNegocio("Propostas da 1ª rodada só com a RFQ enviada; nas rodadas seguintes use a negociação")
    if date.today() > rfq.prazo_resposta:
        raise RegraNegocio(f"Prazo de resposta da RFQ encerrado em {rfq.prazo_resposta:%d/%m/%Y}")
    conv = _convidado(rfq, dados.fornecedor_id)
    if conv.status_resposta == "DECLINOU":
        raise RegraNegocio("Fornecedor declinou do convite")
    if any(c.fornecedor_id == dados.fornecedor_id and c.rodada == rfq.rodada_atual for c in propostas(db, rfq)):
        raise RegraNegocio("Fornecedor já tem proposta nesta rodada; negocie em nova rodada")
    if dados.validade is None:
        raise RegraNegocio("Informe a validade da proposta")
    if dados.moeda.upper() != rfq.moeda:
        raise RegraNegocio(f"Proposta deve vir na moeda da RFQ ({rfq.moeda})")
    req = db.get(Requisicao, rfq.requisicao_id)
    base.validar_fornecedor(db, dados.fornecedor_id, base.coligada_de(db, rfq.filial_id))
    precos = {p.requisicao_item_id: (p.preco_unitario, p.aliquota_ipi, p.aliquota_icms) for p in dados.itens}
    cot = base.criar_cotacao(
        db, req, fornecedor_id=dados.fornecedor_id, precos=precos, frete=dados.valor_frete,
        condicao_pagamento_id=dados.condicao_pagamento_id, prazo_entrega_dias=dados.prazo_entrega_dias,
        observacao=dados.observacao, validade=dados.validade, moeda=dados.moeda, forma_pagamento=dados.forma_pagamento,
        condicoes_garantia=dados.condicoes_garantia, arquivo_nome=dados.arquivo_nome, tipo="PROPOSTA",
        rfq_id=rfq.id, rodada=rfq.rodada_atual)
    conv.status_resposta = "RESPONDIDA"
    base.evento(db, "RFQ", rfq.id, "Proposta recebida", f"Fornecedor {dados.fornecedor_id}: "
                f"{base.total_com_ipi(cot)} (rodada {rfq.rodada_atual})", filial_id=rfq.filial_id,
                requisicao_id=rfq.requisicao_id, usuario_id=usuario_id)
    return cot


def declinar(db: Session, rfq: Rfq, fornecedor_id: int, motivo: str, usuario_id: int) -> Rfq:
    if rfq.status not in RFQ_ABERTAS:
        raise RegraNegocio("RFQ não está aberta")
    conv = _convidado(rfq, fornecedor_id)
    conv.status_resposta = "DECLINOU"
    base.evento(db, "RFQ", rfq.id, "Fornecedor declinou", f"{fornecedor_id}: {motivo}", filial_id=rfq.filial_id,
                requisicao_id=rfq.requisicao_id, usuario_id=usuario_id)
    db.flush()
    return rfq


def desclassificar(db: Session, rfq: Rfq, cot: Cotacao, motivo: str, usuario_id: int) -> Cotacao:
    if cot.rfq_id != rfq.id or cot.situacao != "VALIDA":
        raise RegraNegocio("Só proposta válida desta RFQ pode ser desclassificada")
    if rfq.status not in RFQ_ABERTAS:
        raise RegraNegocio("RFQ não está aberta")
    cot.situacao = "DESCLASSIFICADA"
    cot.observacao = f"Desclassificada: {motivo}"[:255]
    base.evento(db, "RFQ", rfq.id, "Proposta desclassificada", f"Fornecedor {cot.fornecedor_id}: {motivo}",
                filial_id=rfq.filial_id, requisicao_id=rfq.requisicao_id, usuario_id=usuario_id)
    db.flush()
    return cot


# ---- Mapa comparativo normalizado (ERP-0042) -------------------------------------

def _prazo_medio_pagamento(db: Session, cot: Cotacao) -> int:
    cond = db.get(CondicaoPagamento, cot.condicao_pagamento_id) if cot.condicao_pagamento_id else None
    if cond is None:
        return 0
    dias = [int(d) for d in cond.dias.split(",") if d.strip()]
    return round(sum(dias) / len(dias)) if dias else 0


def nota_qualidade(db: Session, fornecedor_id: int) -> Decimal:
    """0 a 100: última avaliação concluída em compras; senão o índice do cadastro (1 a 5); senão neutro (60)."""
    av = db.scalars(select(AvaliacaoCompras).where(AvaliacaoCompras.fornecedor_id == fornecedor_id,
                                                   AvaliacaoCompras.status == "CONCLUIDA")
                    .order_by(AvaliacaoCompras.fim.desc(), AvaliacaoCompras.id.desc())).first()
    if av is not None:
        return Decimal(av.nota_final)
    indice = mestres.indice_fornecedor(db, fornecedor_id)
    if indice.get("nota") is not None:
        return q(Decimal(indice["nota"]) * 20)
    return Decimal(60)


def mapa(db: Session, rfq: Rfq) -> dict:
    """Preço líquido normalizado: itens + IPI + frete − crédito de ICMS, trazido a valor presente pelo prazo médio
    de pagamento; pontuação ponderada por preço, prazo de entrega e qualidade. Proposta vencida não pontua."""
    req = db.get(Requisicao, rfq.requisicao_id)
    hoje = date.today()
    ultimas: dict[int, Cotacao] = {}
    for c in propostas(db, rfq):
        if c.fornecedor_id not in ultimas or c.rodada >= ultimas[c.fornecedor_id].rodada:
            ultimas[c.fornecedor_id] = c
    taxa = Decimal(rfq.taxa_financeira_mensal or 0) / 100
    linhas = []
    for c in ultimas.values():
        base_itens = sum((ci.valor_total for ci in c.itens), ZERO)
        credito = c.valor_icms if rfq.recupera_icms else ZERO
        liquido = q(base_itens + c.valor_ipi + c.valor_frete - credito)
        dias_pag = _prazo_medio_pagamento(db, c)
        vp = q(liquido / ((1 + taxa) ** Decimal(dias_pag / 30))) if taxa else liquido
        f = db.get(Parceiro, c.fornecedor_id)
        try:
            base.validar_fornecedor(db, c.fornecedor_id, base.coligada_de(db, rfq.filial_id))
            bloqueio = None
        except RegraNegocio as exc:
            bloqueio = str(exc)
        from app.modules.compras.dominio04 import avaliacao_tecnica
        tec = avaliacao_tecnica(db, c.id)
        if tec is not None and tec.resultado == "NAO_CONFORME" and not bloqueio:
            bloqueio = f"Tecnicamente não conforme: {tec.parecer}"
        linhas.append({"avaliacao_tecnica": tec.resultado if tec else None, "cotacao_id": c.id, "fornecedor_id": c.fornecedor_id, "fornecedor": f.nome if f else "",
                       "rodada": c.rodada, "preco_base": q(base_itens), "ipi": c.valor_ipi, "frete": c.valor_frete,
                       "credito_icms": q(credito), "preco_liquido": liquido, "prazo_pagamento_dias": dias_pag,
                       "preco_liquido_comparado": vp, "prazo_entrega_dias": c.prazo_entrega_dias,
                       "validade": c.validade, "expirada": bool(c.validade and c.validade < hoje),
                       "bloqueio": bloqueio, "qualidade": nota_qualidade(db, c.fornecedor_id),
                       "vencedora": c.vencedora, "pontuacao": None})
    aptas = [l for l in linhas if not l["expirada"] and not l["bloqueio"]]
    if aptas:
        menor_vp = min(l["preco_liquido_comparado"] for l in aptas)
        menor_prazo = min(l["prazo_entrega_dias"] for l in aptas)
        for l in aptas:
            p_preco = (menor_vp / l["preco_liquido_comparado"]) if l["preco_liquido_comparado"] else Decimal(1)
            p_prazo = (Decimal(max(menor_prazo, 1)) / Decimal(max(l["prazo_entrega_dias"], 1)))
            l["pontuacao"] = q(rfq.peso_preco * p_preco + rfq.peso_prazo * p_prazo
                               + rfq.peso_qualidade * l["qualidade"] / 100)
    linhas.sort(key=lambda l: (l["pontuacao"] is None, -(l["pontuacao"] or 0)))
    melhor = next((l for l in linhas if l["pontuacao"] is not None), None)
    # grade por item: preço unitário, tributos e frete alocado de cada proposta
    itens = []
    for ri in base.itens_a_comprar(req).values():
        cel = []
        for c in ultimas.values():
            ci = next((x for x in c.itens if x.requisicao_item_id == ri.id), None)
            if ci is None:
                continue
            cel.append({"cotacao_id": c.id, "fornecedor_id": c.fornecedor_id, "preco": ci.preco_unitario,
                        "aliquota_ipi": ci.aliquota_ipi, "aliquota_icms": ci.aliquota_icms,
                        "frete_alocado": ci.frete_alocado, "total": ci.valor_total, "adjudicado": ci.adjudicado,
                        "prazo": c.prazo_entrega_dias})
        menor = min((x["preco"] for x in cel), default=None)
        itens.append({"requisicao_item_id": ri.id, "item": ri.item, "descricao": ri.descricao,
                      "quantidade": ri.quantidade_comprar, "unidade": ri.unidade, "menor_preco": menor,
                      "propostas": cel})
    valores = [l["preco_liquido_comparado"] for l in aptas]
    economia = q(max(valores) - min(valores)) if len(valores) > 1 else ZERO
    economia_estimado = q(req.valor_estimado - melhor["preco_liquido"]) if melhor else ZERO
    return {"rfq_id": rfq.id, "numero": rfq.numero, "status": rfq.status, "rodada_atual": rfq.rodada_atual,
            "criterios": {"preco": rfq.peso_preco, "prazo": rfq.peso_prazo, "qualidade": rfq.peso_qualidade,
                          "taxa_financeira_mensal": rfq.taxa_financeira_mensal, "recupera_icms": rfq.recupera_icms},
            "propostas": linhas, "itens": itens, "melhor_cotacao_id": melhor["cotacao_id"] if melhor else None,
            "menor_preco": min(valores) if valores else None, "economia_potencial": economia,
            "economia_sobre_estimado": economia_estimado, "valor_estimado": req.valor_estimado,
            "justificativa_escolha": rfq.justificativa_escolha}


def adjudicar(db: Session, rfq: Rfq, dados, usuario_id: int) -> Rfq:
    """Escolha da proposta (ou de uma por item) com justificativa; revalida validade e bloqueio do fornecedor."""
    if rfq.status not in RFQ_ABERTAS:
        raise RegraNegocio("Só RFQ enviada ou em negociação pode ser adjudicada")
    if len((dados.justificativa or "").strip()) < 10:
        raise RegraNegocio("Justifique a escolha (mínimo de 10 caracteres)")
    from app.modules.portal_fornecedor.dominio05 import envelope_fechado
    if envelope_fechado(db, rfq.id):
        raise RegraNegocio("Envelope fechado: abra as propostas (abertura autorizada) antes de adjudicar")
    req = db.get(Requisicao, rfq.requisicao_id)
    m = mapa(db, rfq)
    validas = {c.id: c for c in propostas(db, rfq)}
    if dados.itens:
        escolhas = {e.requisicao_item_id: e.cotacao_id for e in dados.itens}
        if any(cid not in validas for cid in escolhas.values()):
            raise RegraNegocio("Escolha apenas propostas válidas desta RFQ")
        from app.modules.compras.dominio04 import nao_conformes
        if nao_conformes(db, set(escolhas.values())):
            raise RegraNegocio("Proposta tecnicamente não conforme não é adjudicada, mesmo com menor preço")
        base.escolher_por_item(db, req, escolhas)
        escolhidas = set(escolhas.values())
    else:
        cot = validas.get(dados.cotacao_id or 0)
        if cot is None:
            raise RegraNegocio("Proposta não encontrada entre as válidas desta RFQ")
        from app.modules.compras.dominio04 import nao_conformes
        if nao_conformes(db, [cot.id]):
            raise RegraNegocio("Proposta tecnicamente não conforme não é adjudicada, mesmo com menor preço")
        base.escolher_vencedora(db, req, cot)
        escolhidas = {cot.id}
    if m["melhor_cotacao_id"] not in escolhidas and len(dados.justificativa.strip()) < 30:
        raise RegraNegocio("A escolha não é a de melhor pontuação: detalhe a justificativa (mínimo de 30 caracteres)")
    adjudicado = sum((ci.valor_total + ci.frete_alocado + q(ci.valor_total * ci.aliquota_ipi / 100)
                      for c in validas.values() for ci in c.itens if ci.adjudicado), ZERO)
    maior = max((l["preco_liquido"] for l in m["propostas"] if not l["expirada"]), default=adjudicado)
    rfq.economia = q(max(ZERO, maior - adjudicado))
    rfq.status, rfq.justificativa_escolha = "ADJUDICADA", dados.justificativa.strip()
    rfq.adjudicada_em, rfq.adjudicada_por = datetime.now(), usuario_id
    for c in rfq.convidados:
        if c.status_resposta == "CONVIDADO":
            c.status_resposta = "FORA_RODADA"
    base.evento(db, "RFQ", rfq.id, "Adjudicada", f"Propostas {sorted(escolhidas)} · economia {rfq.economia}: "
                f"{rfq.justificativa_escolha}", filial_id=rfq.filial_id, requisicao_id=req.id, usuario_id=usuario_id)
    db.flush()
    return rfq


# ---- Negociação e rodadas (ERP-0043) ----------------------------------------------

def nova_rodada(db: Session, rfq: Rfq, dados, usuario_id: int) -> Rfq:
    if rfq.status not in RFQ_ABERTAS:
        raise RegraNegocio("Só RFQ aberta abre nova rodada")
    if rfq.rodada_atual >= rfq.max_rodadas:
        raise RegraNegocio(f"Limite de {rfq.max_rodadas} rodadas atingido")
    if dados.prazo_resposta < date.today():
        raise RegraNegocio("Prazo de resposta da rodada já passou")
    respondidas = {c.fornecedor_id for c in propostas(db, rfq) if c.rodada == rfq.rodada_atual}
    selecionados = set(dados.fornecedores)
    if not selecionados:
        raise RegraNegocio("Selecione os fornecedores da próxima rodada")
    fora = selecionados - respondidas
    if fora:
        raise RegraNegocio("Só vai para a nova rodada quem tem proposta válida na rodada atual")
    rfq.rodada_atual += 1
    rfq.status, rfq.prazo_resposta = "EM_NEGOCIACAO", dados.prazo_resposta
    for c in rfq.convidados:
        if c.fornecedor_id in selecionados:
            c.rodada, c.status_resposta = rfq.rodada_atual, "CONVIDADO"
        elif c.status_resposta != "DECLINOU":
            c.status_resposta = "FORA_RODADA"
    base.evento(db, "RFQ", rfq.id, f"Rodada {rfq.rodada_atual}", f"{len(selecionados)} fornecedor(es) até "
                f"{dados.prazo_resposta:%d/%m/%Y}", filial_id=rfq.filial_id, requisicao_id=rfq.requisicao_id,
                usuario_id=usuario_id)
    db.flush()
    return rfq


def contraproposta(db: Session, rfq: Rfq, dados, usuario_id: int) -> Negociacao:
    """Nova proposta da rodada: substitui a anterior do fornecedor e não pode piorar o preço."""
    if rfq.status != "EM_NEGOCIACAO":
        raise RegraNegocio("Abra uma nova rodada antes de registrar a contraproposta")
    if date.today() > rfq.prazo_resposta:
        raise RegraNegocio(f"Prazo da rodada encerrado em {rfq.prazo_resposta:%d/%m/%Y}")
    conv = _convidado(rfq, dados.fornecedor_id)
    if conv.rodada != rfq.rodada_atual or conv.status_resposta not in ("CONVIDADO",):
        raise RegraNegocio("Fornecedor não está convidado para esta rodada ou já respondeu")
    anterior = max((c for c in propostas(db, rfq) if c.fornecedor_id == dados.fornecedor_id),
                   key=lambda c: c.rodada, default=None)
    if anterior is None:
        raise RegraNegocio("Fornecedor sem proposta anterior")
    inicial = min((c for c in propostas(db, rfq, todas=True) if c.fornecedor_id == dados.fornecedor_id),
                  key=lambda c: (c.rodada, c.id))
    req = db.get(Requisicao, rfq.requisicao_id)
    base.validar_fornecedor(db, dados.fornecedor_id, base.coligada_de(db, rfq.filial_id))
    precos_ant = {ci.requisicao_item_id: ci for ci in anterior.itens}
    precos = {}
    for p in dados.itens:
        ant = precos_ant.get(p.requisicao_item_id)
        precos[p.requisicao_item_id] = (p.preco_unitario, ant.aliquota_ipi if ant else 0,
                                        ant.aliquota_icms if ant else 0)
    validade = dados.validade or anterior.validade
    nova = base.criar_cotacao(
        db, req, fornecedor_id=dados.fornecedor_id, precos=precos,
        frete=anterior.valor_frete if dados.valor_frete is None else dados.valor_frete,
        condicao_pagamento_id=anterior.condicao_pagamento_id, prazo_entrega_dias=dados.novo_prazo_dias,
        observacao=dados.observacao[:255], validade=validade, moeda=anterior.moeda,
        forma_pagamento=anterior.forma_pagamento, condicoes_garantia=anterior.condicoes_garantia, tipo="PROPOSTA",
        rfq_id=rfq.id, rodada=rfq.rodada_atual)
    if base.total_com_ipi(nova) > base.total_com_ipi(anterior):
        raise RegraNegocio(f"Contraproposta ({base.total_com_ipi(nova)}) acima da proposta anterior "
                           f"({base.total_com_ipi(anterior)})")
    anterior.situacao = "SUBSTITUIDA"
    conv.status_resposta = "RESPONDIDA"
    neg = Negociacao(rfq_id=rfq.id, fornecedor_id=dados.fornecedor_id, rodada=rfq.rodada_atual,
                     cotacao_anterior_id=anterior.id, cotacao_id=nova.id,
                     preco_inicial=base.total_com_ipi(inicial), preco_anterior=base.total_com_ipi(anterior),
                     preco_atual=base.total_com_ipi(nova),
                     reducao=q(base.total_com_ipi(inicial) - base.total_com_ipi(nova)),
                     novo_prazo_dias=dados.novo_prazo_dias, concessoes=dados.concessoes,
                     acordo_comercial=dados.acordo_comercial, observacao=dados.observacao,
                     data_negociacao=dados.data_negociacao or date.today(), usuario_id=usuario_id)
    db.add(neg)
    base.evento(db, "RFQ", rfq.id, "Contraproposta", f"Fornecedor {dados.fornecedor_id} rodada {rfq.rodada_atual}: "
                f"{neg.preco_anterior} → {neg.preco_atual}", filial_id=rfq.filial_id,
                requisicao_id=rfq.requisicao_id, usuario_id=usuario_id)
    db.flush()
    return neg


# ---- Contratos de fornecimento (ERP-0047, source-to-contract) -----------------------

def _exigir_vigente(c: ContratoFornecimento, hoje: date | None = None) -> None:
    hoje = hoje or date.today()
    if c.status != "VIGENTE":
        raise RegraNegocio(f"Contrato {c.numero} não está vigente ({c.status})")
    if not c.vigencia_inicio <= hoje <= c.vigencia_fim:
        raise RegraNegocio(f"Contrato {c.numero} fora da vigência ({c.vigencia_inicio:%d/%m/%Y} a "
                           f"{c.vigencia_fim:%d/%m/%Y})")


def _item_do_contrato(c: ContratoFornecimento, ri: RequisicaoItem) -> ContratoItem:
    for ci in c.itens:
        if (ri.produto_id and ci.produto_id == ri.produto_id) or (
                not ri.produto_id and not ci.produto_id and ci.descricao.strip().lower() == ri.descricao.strip().lower()):
            return ci
    raise RegraNegocio(f"Item {ri.item} ({ri.descricao}) não está no contrato {c.numero}")


def saldo_item_contrato(c: ContratoFornecimento, ci: ContratoItem) -> Decimal:
    limite = ci.quantidade_contratada * (1 + (c.tolerancia_consumo or ZERO) / 100)
    return q(limite - ci.quantidade_consumida, 4)


def salvar_contrato(db: Session, coligada_id: int, dados, c: ContratoFornecimento | None = None
                    ) -> ContratoFornecimento:
    if c is not None and c.status != "RASCUNHO":
        raise RegraNegocio("Só contrato em rascunho pode ser alterado")
    if dados.vigencia_fim < dados.vigencia_inicio:
        raise RegraNegocio("Vigência final anterior à inicial")
    if not dados.itens:
        raise RegraNegocio("Informe os itens do contrato")
    f = db.get(Parceiro, dados.fornecedor_id)
    if f is None or not f.eh_fornecedor or f.coligada_id not in (None, coligada_id):
        raise RegraNegocio("Fornecedor inválido para a coligada")
    if dados.categoria_id:
        cat = db.get(CategoriaCompra, dados.categoria_id)
        if cat is None or cat.coligada_id != coligada_id:
            raise RegraNegocio("Categoria inválida")
    if c is None:
        c = ContratoFornecimento(coligada_id=coligada_id, numero=proximo_numero_coligada(db, coligada_id, "CTF"),
                                 status="RASCUNHO")
        db.add(c)
    for campo in ("fornecedor_id", "categoria_id", "objeto", "vigencia_inicio", "vigencia_fim", "indice_reajuste",
                  "data_reajuste", "tolerancia_consumo", "condicao_pagamento_id", "prazo_entrega_dias"):
        setattr(c, campo, getattr(dados, campo))
    c.itens.clear()
    db.flush()
    vistos = set()
    for it in dados.itens:
        chave = it.produto_id or it.descricao.strip().lower()
        if chave in vistos:
            raise RegraNegocio(f"Item repetido no contrato: {it.descricao}")
        vistos.add(chave)
        if it.produto_id and db.get(Produto, it.produto_id) is None:
            raise RegraNegocio(f"Produto {it.produto_id} não encontrado")
        c.itens.append(ContratoItem(produto_id=it.produto_id, descricao=it.descricao, unidade=it.unidade.upper(),
                                    quantidade_contratada=it.quantidade_contratada,
                                    preco_negociado=it.preco_negociado, aliquota_ipi=it.aliquota_ipi,
                                    quantidade_consumida=ZERO))
    db.flush()
    return c


def ativar_contrato(db: Session, c: ContratoFornecimento, usuario_id: int) -> ContratoFornecimento:
    if c.status not in ("RASCUNHO", "SUSPENSO"):
        raise RegraNegocio("Só contrato em rascunho ou suspenso é ativado")
    if c.vigencia_fim < date.today():
        raise RegraNegocio("Contrato com vigência encerrada")
    f = base.validar_fornecedor(db, c.fornecedor_id, c.coligada_id)
    cat = db.get(CategoriaCompra, c.categoria_id) if c.categoria_id else None
    if cat and cat.exige_homologacao and not homologado(db, c.fornecedor_id, cat.id):
        raise RegraNegocio(f"Fornecedor {f.nome} não está homologado na categoria {cat.nome}")
    c.status, c.ativado_por, c.motivo = "VIGENTE", usuario_id, None
    base.evento(db, "CONTRATO", c.id, "Vigente", f"Contrato {c.numero} ativado", usuario_id=usuario_id)
    db.flush()
    return c


def mudar_situacao_contrato(db: Session, c: ContratoFornecimento, situacao: str, motivo: str,
                            usuario_id: int) -> ContratoFornecimento:
    if situacao not in ("SUSPENSO", "ENCERRADO"):
        raise RegraNegocio("Situação inválida")
    if c.status not in ("VIGENTE", "SUSPENSO") or c.status == situacao:
        raise RegraNegocio(f"Contrato {c.status.lower()} não pode passar a {situacao.lower()}")
    if len((motivo or "").strip()) < 5:
        raise RegraNegocio("Informe o motivo")
    c.status, c.motivo = situacao, motivo[:255]
    base.evento(db, "CONTRATO", c.id, situacao.capitalize(), motivo, usuario_id=usuario_id)
    db.flush()
    return c


def reajustar_contrato(db: Session, c: ContratoFornecimento, percentual: Decimal, motivo: str,
                       usuario_id: int) -> ContratoFornecimento:
    if c.status != "VIGENTE":
        raise RegraNegocio("Só contrato vigente é reajustado")
    if not c.indice_reajuste:
        raise RegraNegocio("Contrato sem índice de reajuste previsto")
    if c.data_reajuste and date.today() < c.data_reajuste:
        raise RegraNegocio(f"Reajuste previsto só a partir de {c.data_reajuste:%d/%m/%Y}")
    if percentual <= -100 or percentual == 0:
        raise RegraNegocio("Percentual de reajuste inválido")
    for ci in c.itens:
        ci.preco_negociado = q(ci.preco_negociado * (1 + percentual / 100), 4)
    db.add(ContratoReajuste(contrato_id=c.id, data=date.today(), percentual=percentual, motivo=motivo[:255],
                            usuario_id=usuario_id))
    if c.data_reajuste:
        c.data_reajuste = date(c.data_reajuste.year + 1, c.data_reajuste.month, min(c.data_reajuste.day, 28))
    base.evento(db, "CONTRATO", c.id, "Reajuste", f"{percentual}% ({c.indice_reajuste}): {motivo}",
                usuario_id=usuario_id)
    db.flush()
    return c


def contrato_de_rfq(db: Session, rfq: Rfq, dados, usuario_id: int) -> ContratoFornecimento:
    """Source-to-contract: RFQ adjudicada vira contrato em rascunho com os preços da proposta vencedora."""
    if rfq.status != "ADJUDICADA":
        raise RegraNegocio("Só RFQ adjudicada gera contrato")
    if db.scalar(select(ContratoFornecimento.id).where(ContratoFornecimento.rfq_id == rfq.id)):
        raise RegraNegocio("Esta RFQ já gerou contrato")
    req = db.get(Requisicao, rfq.requisicao_id)
    vencedoras = [c for c in propostas(db, rfq) if c.vencedora]
    if len(vencedoras) != 1:
        raise RegraNegocio("Contrato a partir de RFQ exige um único fornecedor vencedor")
    cot = vencedoras[0]
    if dados.vigencia_fim <= dados.vigencia_inicio:
        raise RegraNegocio("Vigência final deve ser posterior à inicial")
    itens_req = {i.id: i for i in req.itens}
    coligada = base.coligada_de(db, rfq.filial_id)
    c = ContratoFornecimento(
        coligada_id=coligada, numero=proximo_numero_coligada(db, coligada, "CTF"), fornecedor_id=cot.fornecedor_id,
        categoria_id=rfq.categoria_id, objeto=(dados.objeto or req.titulo)[:200],
        vigencia_inicio=dados.vigencia_inicio, vigencia_fim=dados.vigencia_fim, indice_reajuste=dados.indice_reajuste,
        data_reajuste=dados.data_reajuste, tolerancia_consumo=dados.tolerancia_consumo,
        condicao_pagamento_id=cot.condicao_pagamento_id, prazo_entrega_dias=cot.prazo_entrega_dias, rfq_id=rfq.id,
        status="RASCUNHO")
    for ci in cot.itens:
        ri = itens_req[ci.requisicao_item_id]
        c.itens.append(ContratoItem(produto_id=ri.produto_id, descricao=ri.descricao, unidade=ri.unidade,
                                    quantidade_contratada=ri.quantidade_comprar * (dados.multiplicador or 1),
                                    preco_negociado=ci.preco_unitario, aliquota_ipi=ci.aliquota_ipi,
                                    quantidade_consumida=ZERO))
    db.add(c)
    db.flush()
    base.evento(db, "CONTRATO", c.id, "Criado de RFQ", f"RFQ {rfq.numero} → contrato {c.numero}",
                requisicao_id=req.id, usuario_id=usuario_id)
    return c


def liberar_contrato(db: Session, c: ContratoFornecimento, req: Requisicao, dados, usuario_id: int):
    """Compra por contrato: a requisição aprovada é atendida com os preços do contrato, sem nova cotação."""
    _exigir_vigente(c)
    if base.coligada_de(db, req.filial_id) != c.coligada_id:
        raise RegraNegocio("Requisição de outra coligada")
    if req.status != APROVADA:
        raise RegraNegocio("A requisição de liberação precisa estar aprovada")
    base.validar_fornecedor(db, c.fornecedor_id, c.coligada_id)
    precos, consumo = {}, []
    for ri in base.itens_a_comprar(req).values():
        ci = _item_do_contrato(c, ri)
        saldo = saldo_item_contrato(c, ci)
        if ri.quantidade_comprar > saldo:
            raise RegraNegocio(f"Item {ri.item}: quantidade {q(ri.quantidade_comprar, 4).normalize()} acima do saldo "
                               f"do contrato ({saldo.normalize()}, com tolerância de {c.tolerancia_consumo}%)")
        precos[ri.id] = (ci.preco_negociado, ci.aliquota_ipi, 0)
        consumo.append((ci, ri.quantidade_comprar))
    req.modalidade, req.contrato_id = "CONTRATO", c.id
    cot = base.criar_cotacao(db, req, fornecedor_id=c.fornecedor_id, precos=precos, frete=ZERO,
                             condicao_pagamento_id=c.condicao_pagamento_id, prazo_entrega_dias=c.prazo_entrega_dias,
                             observacao=f"Preços do contrato {c.numero}", tipo="CONTRATO")
    base.escolher_vencedora(db, req, cot)
    oc = base.emitir_ordem(db, req, usuario_id, dados.data or date.today(), dados.natureza_id, None,
                           gerar_titulo=False, local_id=dados.local_id)
    for ci, qtd in consumo:
        ci.quantidade_consumida += qtd
    numero = (db.scalar(select(func.max(ContratoLiberacao.numero)).where(
        ContratoLiberacao.contrato_id == c.id)) or 0) + 1
    lib = ContratoLiberacao(contrato_id=c.id, numero=numero, requisicao_id=req.id, ordem_id=oc.id,
                            data=dados.data or date.today(), quantidade=sum((x[1] for x in consumo), ZERO),
                            valor=oc.valor_total, usuario_id=usuario_id)
    db.add(lib)
    base.evento(db, "CONTRATO", c.id, "Liberação", f"Liberação {numero}: OC {oc.numero} · {oc.valor_total}",
                filial_id=req.filial_id, requisicao_id=req.id, usuario_id=usuario_id)
    db.flush()
    return lib


def catalogo(db: Session, coligada_id: int, busca: str | None = None) -> list[dict]:
    """Catálogo corporativo: itens de contratos vigentes, com preço negociado e saldo."""
    hoje = date.today()
    saida = []
    for c in db.scalars(select(ContratoFornecimento).where(
            ContratoFornecimento.coligada_id == coligada_id, ContratoFornecimento.status == "VIGENTE",
            ContratoFornecimento.vigencia_inicio <= hoje, ContratoFornecimento.vigencia_fim >= hoje)
            .order_by(ContratoFornecimento.numero)):
        f = db.get(Parceiro, c.fornecedor_id)
        for ci in c.itens:
            if busca and busca.lower() not in ci.descricao.lower():
                continue
            saida.append({"contrato_id": c.id, "contrato": c.numero, "fornecedor_id": c.fornecedor_id,
                          "fornecedor": f.nome if f else "", "produto_id": ci.produto_id, "descricao": ci.descricao,
                          "unidade": ci.unidade, "preco": ci.preco_negociado, "aliquota_ipi": ci.aliquota_ipi,
                          "saldo": saldo_item_contrato(c, ci), "vigencia_fim": c.vigencia_fim,
                          "prazo_entrega_dias": c.prazo_entrega_dias})
    return saida


# ---- Compras emergenciais (ERP-0048) ----------------------------------------------

def solicitar_emergencial(db: Session, filial: Filial, dados, usuario_id: int) -> CompraEmergencial:
    if len(dados.justificativa.strip()) < 30:
        raise RegraNegocio("Justificativa emergencial exige ao menos 30 caracteres")
    if dados.cotacao_dispensada and not (dados.motivo_dispensa or "").strip():
        raise RegraNegocio("Cotação dispensada exige o motivo da dispensa")
    base.validar_fornecedor(db, dados.fornecedor_id, filial.coligada_id)
    req = base.salvar(db, filial, dados.requisicao, usuario_id)
    req.modalidade, req.urgente, req.prioridade = "EMERGENCIAL", True, "URGENTE"
    e = CompraEmergencial(filial_id=filial.id, requisicao_id=req.id, justificativa=dados.justificativa.strip(),
                          urgencia_maxima=dados.urgencia_maxima, risco_interrupcao=dados.risco_interrupcao,
                          fornecedor_id=dados.fornecedor_id, fornecedor_excepcional=dados.fornecedor_excepcional,
                          cotacao_dispensada=dados.cotacao_dispensada, motivo_dispensa=dados.motivo_dispensa,
                          prazo_resposta_horas=dados.prazo_resposta_horas,
                          condicao_pagamento_id=dados.condicao_pagamento_id, solicitante_id=usuario_id,
                          status="SOLICITADA")
    for ev in dados.evidencias:
        e.evidencias.append(EvidenciaEmergencial(documento=ev.documento, motivo=ev.motivo,
                                                 responsavel=ev.responsavel))
    db.add(e)
    db.flush()
    base.evento(db, "EMERGENCIAL", e.id, "Solicitada", f"Requisição {req.numero}: {dados.justificativa[:200]}",
                filial_id=filial.id, requisicao_id=req.id, usuario_id=usuario_id)
    return e


def atualizar_emergencial(db: Session, e: CompraEmergencial, dados, usuario_id: int) -> CompraEmergencial:
    if e.status != "SOLICITADA":
        raise RegraNegocio("Só compra emergencial solicitada pode ser alterada")
    if len(dados.justificativa.strip()) < 30:
        raise RegraNegocio("Justificativa emergencial exige ao menos 30 caracteres")
    if dados.cotacao_dispensada and not (dados.motivo_dispensa or "").strip():
        raise RegraNegocio("Cotação dispensada exige o motivo da dispensa")
    filial = db.get(Filial, e.filial_id)
    base.validar_fornecedor(db, dados.fornecedor_id, filial.coligada_id)
    req = db.get(Requisicao, e.requisicao_id)
    base.salvar(db, filial, dados.requisicao, req.solicitante_id, req)
    req.modalidade, req.urgente, req.prioridade = "EMERGENCIAL", True, "URGENTE"
    for campo in ("urgencia_maxima", "risco_interrupcao", "fornecedor_id", "fornecedor_excepcional",
                  "cotacao_dispensada", "motivo_dispensa", "prazo_resposta_horas", "condicao_pagamento_id"):
        setattr(e, campo, getattr(dados, campo))
    e.justificativa = dados.justificativa.strip()
    e.evidencias.clear()
    for ev in dados.evidencias:
        e.evidencias.append(EvidenciaEmergencial(documento=ev.documento, motivo=ev.motivo,
                                                 responsavel=ev.responsavel))
    base.evento(db, "EMERGENCIAL", e.id, "Alterada", "Dados da compra emergencial alterados",
                filial_id=e.filial_id, requisicao_id=req.id, usuario_id=usuario_id)
    db.flush()
    return e


def decidir_emergencial(db: Session, e: CompraEmergencial, aprovar: bool, parecer: str | None, usuario) -> CompraEmergencial:
    """Aprovação extraordinária: fora das alçadas comuns, por usuário diferente do solicitante e com evidências."""
    if e.status != "SOLICITADA":
        raise RegraNegocio("Compra emergencial já decidida")
    if usuario.id == e.solicitante_id:
        raise RegraNegocio("Aprovação extraordinária exige aprovador diferente do solicitante")
    req = db.get(Requisicao, e.requisicao_id)
    if not aprovar:
        if not (parecer or "").strip():
            raise RegraNegocio("Informe o parecer da reprovação")
        e.status, e.parecer, e.aprovador_id, e.aprovado_em = "REPROVADA", parecer[:500], usuario.id, datetime.now()
        req.status, req.motivo_reprovacao = "REPROVADA", parecer[:255]
        base.evento(db, "EMERGENCIAL", e.id, "Reprovada", parecer, filial_id=e.filial_id, requisicao_id=req.id,
                    usuario_id=usuario.id)
        db.flush()
        return e
    if not e.evidencias:
        raise RegraNegocio("Anexe ao menos uma evidência da emergência antes da aprovação")
    base.validar_fornecedor(db, e.fornecedor_id, base.coligada_de(db, e.filial_id))
    e.status, e.parecer, e.aprovador_id, e.aprovado_em = "APROVADA", (parecer or "")[:500] or None, usuario.id, \
        datetime.now()
    req.status, req.nivel_atual, req.triagem = APROVADA, 0, "TRIADA"
    req.aprovacoes.clear()
    req.aprovacoes.append(RequisicaoAprovacao(ordem=0, descricao="Aprovação extraordinária (emergencial)",
                                              decisao="APROVADO", usuario_id=usuario.id, data_hora=datetime.now(),
                                              observacao=(parecer or "")[:255] or None))
    base.evento(db, "EMERGENCIAL", e.id, "Aprovação extraordinária", parecer or "Aprovada",
                filial_id=e.filial_id, requisicao_id=req.id, usuario_id=usuario.id)
    db.flush()
    return e


def emitir_emergencial(db: Session, e: CompraEmergencial, dados, usuario_id: int):
    """Gera a proposta (dispensada ou a única recebida), escolhe e emite a OC; o título sai da nota (três vias)."""
    if e.status != "APROVADA":
        raise RegraNegocio("A compra emergencial precisa da aprovação extraordinária")
    req = db.get(Requisicao, e.requisicao_id)
    base.validar_fornecedor(db, e.fornecedor_id, base.coligada_de(db, e.filial_id))
    if req.status == APROVADA:
        precos = {p.requisicao_item_id: (p.preco_unitario, p.aliquota_ipi, p.aliquota_icms) for p in dados.itens}
        cot = base.criar_cotacao(db, req, fornecedor_id=e.fornecedor_id, precos=precos, frete=dados.valor_frete,
                                 condicao_pagamento_id=e.condicao_pagamento_id,
                                 prazo_entrega_dias=dados.prazo_entrega_dias,
                                 observacao=("Cotação dispensada: " + (e.motivo_dispensa or ""))[:255]
                                 if e.cotacao_dispensada else "Proposta emergencial", tipo="EMERGENCIAL")
    elif req.status == EM_COTACAO:
        cot = db.scalars(select(Cotacao).where(Cotacao.requisicao_id == req.id,
                                               Cotacao.fornecedor_id == e.fornecedor_id,
                                               Cotacao.situacao == "VALIDA").order_by(Cotacao.id.desc())).first()
        if cot is None:
            raise RegraNegocio("Sem proposta do fornecedor emergencial")
    else:
        raise RegraNegocio(f"Requisição em {req.status}: OC já emitida ou fluxo encerrado")
    base.escolher_vencedora(db, req, cot)
    oc = base.emitir_ordem(db, req, usuario_id, date.today(), dados.natureza_id, e.condicao_pagamento_id,
                           gerar_titulo=False, local_id=dados.local_id)
    e.status = "OC_EMITIDA"
    base.evento(db, "EMERGENCIAL", e.id, "OC emitida", f"OC {oc.numero} · {oc.valor_total}", filial_id=e.filial_id,
                requisicao_id=req.id, usuario_id=usuario_id)
    db.flush()
    return oc


def prazo_emergencial_estourado(e: CompraEmergencial) -> bool:
    return e.status == "SOLICITADA" and datetime.now() > e.criado_em + timedelta(hours=e.prazo_resposta_horas)

