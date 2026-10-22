"""Regras das compras improdutivas. Sem commit: a rota confirma a transação."""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import CondicaoPagamento, Parceiro, Produto
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero
from app.modules.financeiro import service as financeiro
from app.modules.compras.models import (
    APROVADA, CANCELADA, COTACAO_APROVADA, CONCLUIDA, EM_APROVACAO, EM_COTACAO, ORDEM_EMITIDA, RASCUNHO, REPROVADA,
    AlcadaAprovacao, Cotacao, CotacaoItem, OrdemCompra, Requisicao, RequisicaoAprovacao, RequisicaoItem,
)

ORIGEM_OC = "ORDEM_COMPRA"


def coligada_de(db: Session, filial_id: int) -> int:
    return db.get(Filial, filial_id).coligada_id


# ---- Requisição --------------------------------------------------------------

def _totalizar(req: Requisicao) -> None:
    req.valor_estimado = q(sum((i.quantidade * i.valor_estimado for i in req.itens), ZERO))


def salvar(db: Session, filial: Filial, dados, usuario_id: int, req: Requisicao | None = None) -> Requisicao:
    if req is not None and req.status != RASCUNHO:
        raise RegraNegocio("Somente requisições em rascunho podem ser alteradas")
    if not dados.itens:
        raise RegraNegocio("Informe ao menos um item")
    if req is None:
        numero = proximo_numero(db, filial.id, "REQ")
        req = Requisicao(filial_id=filial.id, numero=numero, status=RASCUNHO, solicitante_id=usuario_id)
        db.add(req)
    for campo in ("titulo", "setor", "categoria", "justificativa", "urgente", "data_necessidade", "observacao"):
        setattr(req, campo, getattr(dados, campo))
    req.itens.clear()
    db.flush()
    coligada = coligada_de(db, filial.id)
    for n, it in enumerate(dados.itens, start=1):
        if it.produto_id is not None:
            produto = db.get(Produto, it.produto_id)
            if produto is None or produto.coligada_id not in (None, coligada):
                raise RegraNegocio(f"Item {n}: produto inválido para a coligada")
        req.itens.append(RequisicaoItem(
            item=n, produto_id=it.produto_id, descricao=it.descricao, unidade=it.unidade.upper(),
            quantidade=it.quantidade, valor_estimado=q(it.valor_estimado)))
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
    if req.valor_estimado <= 0:
        raise RegraNegocio("Valor estimado deve ser maior que zero")
    alcadas = _alcadas_aplicaveis(db, coligada_de(db, req.filial_id), req.valor_estimado)
    req.aprovacoes.clear()
    db.flush()
    if not alcadas:
        # sem alçada configurada: aprovação direta
        req.status, req.nivel_atual = APROVADA, 0
    else:
        for a in alcadas:
            req.aprovacoes.append(RequisicaoAprovacao(ordem=a.ordem, descricao=a.descricao))
        req.status, req.nivel_atual = EM_APROVACAO, alcadas[0].ordem
    db.flush()
    return req


def _pode_aprovar(db: Session, req: Requisicao, usuario, coligada_id: int) -> bool:
    from app.modules.seguranca.models import UsuarioAcesso
    alcada = db.scalar(select(AlcadaAprovacao).where(
        AlcadaAprovacao.coligada_id == coligada_id, AlcadaAprovacao.ordem == req.nivel_atual,
        AlcadaAprovacao.ativo))
    if alcada is None or usuario.admin:
        return True
    if alcada.aprovador_id and alcada.aprovador_id == usuario.id:
        return True
    if alcada.perfil_id:
        return bool(db.scalar(select(UsuarioAcesso).where(
            UsuarioAcesso.usuario_id == usuario.id, UsuarioAcesso.coligada_id == coligada_id,
            UsuarioAcesso.perfil_id == alcada.perfil_id)))
    return False


def decidir(db: Session, req: Requisicao, usuario, aprovado: bool, observacao: str | None) -> Requisicao:
    if req.status != EM_APROVACAO:
        raise RegraNegocio("Requisição não está em aprovação")
    coligada_id = coligada_de(db, req.filial_id)
    if usuario.id == req.solicitante_id and not usuario.admin:
        raise RegraNegocio("O solicitante não pode aprovar a própria requisição")
    if not _pode_aprovar(db, req, usuario, coligada_id):
        raise RegraNegocio(f"Você não tem alçada para aprovar o nível {req.nivel_atual} desta requisição")
    etapa = next((a for a in req.aprovacoes if a.ordem == req.nivel_atual and a.decisao == "PENDENTE"), None)
    if etapa is None:
        raise RegraNegocio("Não há etapa pendente neste nível")
    etapa.decisao = "APROVADO" if aprovado else "REPROVADO"
    etapa.usuario_id = usuario.id
    etapa.data_hora = datetime.now()
    etapa.observacao = (observacao or "")[:255] or None
    if not aprovado:
        req.status, req.motivo_reprovacao = REPROVADA, (observacao or "Reprovada")[:255]
        db.flush()
        return req
    proximas = [a for a in req.aprovacoes if a.decisao == "PENDENTE" and a.ordem > req.nivel_atual]
    if proximas:
        req.nivel_atual = min(a.ordem for a in proximas)
    else:
        req.status, req.nivel_atual = APROVADA, 0
    db.flush()
    return req


def reabrir(db: Session, req: Requisicao) -> Requisicao:
    if req.status not in (REPROVADA, APROVADA):
        raise RegraNegocio("Só requisições aprovadas (sem cotação) ou reprovadas voltam para rascunho")
    if req.cotacao_vencedora_id or req.ordem_compra_id:
        raise RegraNegocio("Requisição já tem cotação aprovada ou ordem emitida")
    req.status, req.nivel_atual, req.motivo_reprovacao = RASCUNHO, 0, None
    req.aprovacoes.clear()
    db.flush()
    return req


# ---- Cotação -----------------------------------------------------------------

def _validar_fornecedor(db: Session, fornecedor_id: int, coligada_id: int) -> Parceiro:
    f = db.get(Parceiro, fornecedor_id)
    if f is None or not f.ativo or not f.eh_fornecedor or f.coligada_id not in (None, coligada_id):
        raise RegraNegocio("Fornecedor não encontrado, inativo ou não é fornecedor desta coligada")
    return f


def adicionar_cotacao(db: Session, req: Requisicao, dados) -> Cotacao:
    if req.status not in (APROVADA, EM_COTACAO):
        raise RegraNegocio("A requisição precisa estar aprovada para receber cotações")
    coligada_id = coligada_de(db, req.filial_id)
    _validar_fornecedor(db, dados.fornecedor_id, coligada_id)
    if dados.condicao_pagamento_id and db.get(CondicaoPagamento, dados.condicao_pagamento_id) is None:
        raise RegraNegocio("Condição de pagamento inválida")
    itens_req = {i.id: i for i in req.itens}
    if {p.requisicao_item_id for p in dados.itens} != set(itens_req):
        raise RegraNegocio("A cotação deve ter preço para todos os itens da requisição")
    cot = Cotacao(requisicao_id=req.id, fornecedor_id=dados.fornecedor_id,
                  condicao_pagamento_id=dados.condicao_pagamento_id, prazo_entrega_dias=dados.prazo_entrega_dias,
                  valor_frete=q(dados.valor_frete), observacao=dados.observacao)
    db.add(cot)
    total = q(dados.valor_frete)
    for p in dados.itens:
        item = itens_req[p.requisicao_item_id]
        valor = q(item.quantidade * p.preco_unitario)
        cot.itens.append(CotacaoItem(requisicao_item_id=item.id, preco_unitario=p.preco_unitario, valor_total=valor))
        total += valor
    cot.valor_total = q(total)
    if req.status == APROVADA:
        req.status = EM_COTACAO
    db.flush()
    return cot


def escolher_vencedora(db: Session, req: Requisicao, cotacao: Cotacao) -> Requisicao:
    if req.status != EM_COTACAO:
        raise RegraNegocio("A requisição não está em cotação")
    if cotacao.requisicao_id != req.id:
        raise RegraNegocio("Cotação de outra requisição")
    for c in db.scalars(select(Cotacao).where(Cotacao.requisicao_id == req.id)):
        c.vencedora = c.id == cotacao.id
    req.cotacao_vencedora_id = cotacao.id
    req.status = COTACAO_APROVADA
    db.flush()
    return req


# ---- Ordem de compra ---------------------------------------------------------

def emitir_ordem(db: Session, req: Requisicao, usuario_id: int, data, natureza_id: int | None,
                 condicao_pagamento_id: int | None, gerar_titulo: bool = True) -> OrdemCompra:
    if req.status != COTACAO_APROVADA:
        raise RegraNegocio("Escolha a cotação vencedora antes de emitir a ordem de compra")
    cot = db.get(Cotacao, req.cotacao_vencedora_id)
    condicao_id = condicao_pagamento_id or cot.condicao_pagamento_id
    condicao = db.get(CondicaoPagamento, condicao_id) if condicao_id else None
    if gerar_titulo and condicao is None:
        raise RegraNegocio("Informe a condição de pagamento para gerar o título a pagar")
    oc = OrdemCompra(filial_id=req.filial_id, numero=proximo_numero(db, req.filial_id, "OC"),
                     requisicao_id=req.id, cotacao_id=cot.id, fornecedor_id=cot.fornecedor_id,
                     condicao_pagamento_id=condicao_id, natureza_id=natureza_id, data_emissao=data,
                     valor_total=cot.valor_total, emitida_por=usuario_id)
    db.add(oc)
    db.flush()
    req.ordem_compra_id, req.status = oc.id, ORDEM_EMITIDA
    if gerar_titulo:
        financeiro.gerar_titulos(
            db, filial_id=req.filial_id, tipo="PAGAR", prefixo="OC", numero=str(oc.numero),
            parceiro_id=cot.fornecedor_id, natureza_id=natureza_id, emissao=data, total=cot.valor_total,
            vencimentos=condicao.vencimentos(data), origem=ORIGEM_OC, origem_id=oc.id,
            historico=f"Ordem de compra {oc.numero} - requisição {req.numero}")
    db.flush()
    return oc


def cancelar(db: Session, req: Requisicao, motivo: str) -> Requisicao:
    if req.status == CANCELADA:
        raise RegraNegocio("Requisição já cancelada")
    if req.ordem_compra_id:
        oc = db.get(OrdemCompra, req.ordem_compra_id)
        titulos = financeiro.titulos_da_origem(db, ORIGEM_OC, oc.id)
        if any(t.valor_baixado for t in titulos):
            raise RegraNegocio("A ordem já tem pagamento; estorne as baixas antes de cancelar")
        financeiro.cancelar_titulos_da_origem(db, ORIGEM_OC, oc.id)
        oc.status = CANCELADA
    req.status, req.motivo_reprovacao = CANCELADA, motivo[:255] or None
    db.flush()
    return req


def concluir(db: Session, req: Requisicao) -> Requisicao:
    if req.status != ORDEM_EMITIDA:
        raise RegraNegocio("Só requisições com ordem emitida podem ser concluídas")
    req.status = CONCLUIDA
    db.flush()
    return req
