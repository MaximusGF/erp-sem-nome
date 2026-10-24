"""Regras do portal do solicitante.

O envio não cria pedido de compra: ele dispara as consultas (estoque, orçamento, contrato), identifica a
alçada e encaminha para aprovação. Só depois de aprovada a solicitação vira requisição de compra, título a
pagar ou atendimento pelo estoque — e a linha do tempo mostra isso ao solicitante em cada etapa.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, ZERO, q
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.compras import service as compras
from app.modules.compras.models import Cotacao, OrdemCompra, Requisicao
from app.modules.compras.schemas import RequisicaoIn, RequisicaoItemIn
from app.modules.contabil.models import CentroCusto
from app.modules.core.models import Filial
from app.modules.estoque import service as estoque
from app.modules.estoque.models import LocalEstoque, SaldoEstoque
from app.modules.financeiro import service as financeiro
from app.modules.financeiro.models import Titulo
from app.modules.financeiro.schemas import RateioIn, TituloIn
from app.modules.integracoes import service as integracoes
from app.modules.portal.models import (
    APROVADA, ATENDIDA, CANCELADA, COMPRA, DESPESA, DEVOLVIDA, EM_APROVACAO, EM_COMPRAS, EM_FINANCEIRO,
    ENCERRADA, PAGAMENTO, RASCUNHO, RECEBIDA, REEMBOLSO, REPROVADA, ConfirmacaoRecebimento, Solicitacao,
    SolicitacaoEvento, SolicitacaoItem, SolicitacaoRateio,
)
from app.modules.workflow import service as wkf
from app.modules.workflow.models import ProcessoWorkflow

# um processo de workflow por tipo de solicitação (cadastrados em Workflow > Processos)
PROCESSO = {COMPRA: "SOLICITACAO_COMPRA", DESPESA: "SOLICITACAO_DESPESA",
            PAGAMENTO: "SOLICITACAO_PAGAMENTO", REEMBOLSO: "SOLICITACAO_REEMBOLSO"}
DOCUMENTO = "SOLICITACAO"


def _evento(db: Session, s: Solicitacao, etapa: str, mensagem: str, usuario_id: int | None = None,
            visivel: bool = True) -> None:
    db.add(SolicitacaoEvento(solicitacao_id=s.id, data=datetime.now(), estado=s.estado, etapa=etapa[:60],
                             usuario_id=usuario_id, mensagem=mensagem[:255], visivel_solicitante=visivel))


def _validar_centro_custo(db: Session, coligada_id: int, centro_custo_id: int | None) -> None:
    if centro_custo_id is None:
        return
    cc = db.get(CentroCusto, centro_custo_id)
    if cc is None or cc.coligada_id != coligada_id or not cc.ativo:
        raise RegraNegocio("Centro de custo não encontrado, inativo ou de outra coligada")


def salvar(db: Session, *, coligada_id: int, filial: Filial, dados, usuario_id: int,
           s: Solicitacao | None = None) -> Solicitacao:
    """Cria ou atualiza o rascunho. A validação pesada fica no envio, para não travar quem está digitando."""
    if s is not None and s.estado not in (RASCUNHO, DEVOLVIDA):
        raise RegraNegocio(f"Solicitação em {s.estado} não pode ser alterada")
    _validar_centro_custo(db, coligada_id, dados.centro_custo_id)
    if dados.fornecedor_sugerido_id:
        fornecedor = db.get(Parceiro, dados.fornecedor_sugerido_id)
        if fornecedor is None or not fornecedor.eh_fornecedor:
            raise RegraNegocio("Fornecedor sugerido inválido")

    if s is None:
        numero = (db.scalar(select(func.max(Solicitacao.numero)).where(
            Solicitacao.coligada_id == coligada_id)) or 0) + 1
        s = Solicitacao(coligada_id=coligada_id, filial_id=filial.id, numero=numero, tipo=dados.tipo,
                        solicitante_id=usuario_id, estado=RASCUNHO)
        db.add(s)
    elif dados.tipo != s.tipo:
        raise RegraNegocio("Não é possível trocar o tipo da solicitação")

    for campo, valor in dados.model_dump(exclude={"itens", "rateios", "tipo"}).items():
        setattr(s, campo, valor)
    db.flush()

    s.itens.clear()
    for numero_item, item in enumerate(dados.itens, start=1):
        produto = db.get(Produto, item.produto_id) if item.produto_id else None
        if item.produto_id and produto is None:
            raise RegraNegocio(f"Produto do item {numero_item} não encontrado")
        s.itens.append(SolicitacaoItem(
            item=numero_item, produto_id=item.produto_id,
            descricao=(item.descricao or (produto.descricao if produto else ""))[:200],
            unidade=(item.unidade or (produto.unidade if produto else "UN"))[:6],
            quantidade=item.quantidade, valor_estimado=item.valor_estimado,
            centro_custo_id=item.centro_custo_id or dados.centro_custo_id,
            data_necessidade=item.data_necessidade or dados.data_necessidade,
            marca_preferida=item.marca_preferida, aceita_substituto=item.aceita_substituto,
            observacao=item.observacao))
    s.rateios.clear()
    for rateio in dados.rateios:
        _validar_centro_custo(db, coligada_id, rateio.centro_custo_id)
        s.rateios.append(SolicitacaoRateio(centro_custo_id=rateio.centro_custo_id,
                                           percentual=rateio.percentual))
    db.flush()
    _totalizar(db, s)
    if not s.eventos:
        _evento(db, s, "Solicitação registrada", f"Rascunho criado por {usuario_id}", usuario_id)
    db.flush()
    return s


def _totalizar(db: Session, s: Solicitacao) -> None:
    if s.itens:
        s.valor_estimado = q(sum((i.quantidade * i.valor_estimado for i in s.itens), ZERO))
    for rateio in s.rateios:
        rateio.valor = q(s.valor_estimado * rateio.percentual / 100)


def consultar_estoque(db: Session, s: Solicitacao) -> list[dict]:
    """Antes de comprar, o ERP olha o estoque: a necessidade pode morrer numa transferência interna."""
    resultado = []
    for item in s.itens:
        if not item.produto_id:
            continue
        saldo = db.scalar(select(func.coalesce(func.sum(SaldoEstoque.quantidade), 0)).select_from(SaldoEstoque)
                          .join(LocalEstoque, LocalEstoque.id == SaldoEstoque.local_id)
                          .where(SaldoEstoque.produto_id == item.produto_id,
                                 LocalEstoque.filial_id == s.filial_id)) or ZERO
        item.saldo_disponivel = q(Decimal(str(saldo)), 4)
        resultado.append({"item": item.item, "produto_id": item.produto_id, "descricao": item.descricao,
                          "quantidade_solicitada": item.quantidade, "saldo_disponivel": item.saldo_disponivel,
                          "atende_pelo_estoque": item.saldo_disponivel >= item.quantidade})
    db.flush()
    return resultado


def enviar(db: Session, s: Solicitacao, usuario_id: int) -> dict:
    """Validação, consulta de estoque, identificação de alçada e encaminhamento para aprovação."""
    if s.estado not in (RASCUNHO, DEVOLVIDA):
        raise RegraNegocio(f"Solicitação em {s.estado} não pode ser enviada")
    if not s.justificativa or len(s.justificativa.strip()) < 10:
        raise RegraNegocio("Descreva a justificativa da necessidade (mínimo 10 caracteres)")
    if s.prioridade in ("URGENTE", "EMERGENCIA") and not (s.motivo_urgencia or "").strip():
        raise RegraNegocio("Prioridade urgente/emergencial exige o motivo da urgência")
    if s.tipo == COMPRA:
        if not s.itens:
            raise RegraNegocio("Informe ao menos um item")
        if not s.data_necessidade:
            raise RegraNegocio("Informe a data de necessidade")
        if any(not i.produto_id and not (i.descricao or "").strip() for i in s.itens):
            raise RegraNegocio("Item sem produto cadastrado exige a descrição livre")
    else:
        if s.valor_estimado <= 0:
            raise RegraNegocio("Informe o valor estimado")
        if not s.natureza_id:
            raise RegraNegocio("Informe a natureza financeira")
        if s.tipo in (PAGAMENTO, REEMBOLSO) and not (s.comprovante or "").strip():
            raise RegraNegocio(f"Solicitação de {s.tipo.lower()} exige o comprovante anexado")
        if s.tipo == PAGAMENTO and not s.vencimento:
            raise RegraNegocio("Informe o vencimento do pagamento")
    if s.rateios and sum((r.percentual for r in s.rateios), ZERO) != 100:
        raise RegraNegocio("O rateio por centro de custo deve somar 100%")

    _totalizar(db, s)
    estoque_resultado = consultar_estoque(db, s)
    s.estado = EM_APROVACAO
    s.enviada_em = datetime.now()
    s.motivo_recusa = None
    db.flush()

    processo = db.scalars(select(ProcessoWorkflow).where(
        ProcessoWorkflow.codigo == PROCESSO[s.tipo], ProcessoWorkflow.ativo)).first()
    alcadas = []
    if processo:
        inst = wkf.abrir(db, codigo_processo=PROCESSO[s.tipo], coligada_id=s.coligada_id,
                         filial_id=s.filial_id, documento_tipo=DOCUMENTO, documento_id=s.id,
                         descricao=f"{s.tipo} {s.numero} · {s.titulo}", solicitante_id=s.solicitante_id,
                         valor=s.valor_estimado, documento_numero=str(s.numero),
                         centro_custo_id=s.centro_custo_id, natureza_id=s.natureza_id)
        alcadas = [{"sequencia": t.sequencia, "etapa": t.descricao, "estado": t.estado,
                    "aprovador_id": t.aprovador_id, "prazo": t.prazo} for t in inst.tarefas]
        if inst.estado == "SEM_ALCADA":
            s.estado = APROVADA
            _evento(db, s, "Aprovada automaticamente", "Nenhuma alçada aplicável ao valor", usuario_id)
        else:
            _evento(db, s, "Aguardando aprovação",
                    f"{len(inst.tarefas)} etapa(s) de aprovação", usuario_id)
    else:
        s.estado = APROVADA
        _evento(db, s, "Aprovada automaticamente",
                "Nenhum processo de workflow cadastrado para este tipo", usuario_id)
    db.flush()
    integracoes.publicar(db, "solicitacao.enviada", f"SOLICITACAO:{s.id}", {
        "id": s.id, "numero": s.numero, "tipo": s.tipo, "valor": s.valor_estimado, "estado": s.estado})
    return {"solicitacao_id": s.id, "estado": s.estado, "estoque": estoque_resultado, "alcadas": alcadas}


def sincronizar_aprovacao(db: Session, s: Solicitacao) -> Solicitacao:
    """Traz para a solicitação o resultado da instância de workflow (chamada nas consultas)."""
    if s.estado != EM_APROVACAO:
        return s
    inst = wkf.instancia_do_documento(db, DOCUMENTO, s.id)
    if inst is None:
        return s
    if inst.estado in ("APROVADA", "SEM_ALCADA"):
        s.estado = APROVADA
        _evento(db, s, "Aprovada", inst.motivo or "Aprovação concluída")
    elif inst.estado == "REJEITADA":
        s.estado = REPROVADA
        s.motivo_recusa = inst.motivo
        _evento(db, s, "Reprovada", inst.motivo or "Reprovada na aprovação")
    elif inst.estado == "DEVOLVIDA":
        s.estado = DEVOLVIDA
        s.motivo_recusa = inst.motivo
        _evento(db, s, "Devolvida para correção", inst.motivo or "Devolvida pelo aprovador")
    db.flush()
    return s


def atender_por_estoque(db: Session, s: Solicitacao, local_id: int, usuario_id: int) -> Solicitacao:
    """A consulta ao estoque pode encerrar a necessidade: saída do almoxarifado, sem compra."""
    s = sincronizar_aprovacao(db, s)
    if s.estado != APROVADA:
        raise RegraNegocio(f"Solicitação em {s.estado}: só uma aprovada é atendida pelo estoque")
    if s.tipo != COMPRA:
        raise RegraNegocio("Somente solicitação de compra é atendida pelo estoque")
    local = estoque.validar_local(db, local_id, s.filial_id)
    for item in s.itens:
        if not item.produto_id:
            raise RegraNegocio(f"Item {item.item} não tem produto cadastrado: não pode sair do estoque")
        produto = db.get(Produto, item.produto_id)
        estoque.saida(db, produto=produto, local_id=local.id, data=date.today(),
                      quantidade=item.quantidade,
                      historico=f"Atendimento da solicitação {s.numero} ({s.titulo})"[:200])
        item.quantidade_recebida = item.quantidade
        item.quantidade_aceita = item.quantidade
    s.estado = ATENDIDA
    s.atendida_por_estoque = True
    s.encerrada_em = datetime.now()
    _evento(db, s, "Atendida pelo estoque", f"Saída no local {local.codigo}", usuario_id)
    db.flush()
    return s


def gerar_requisicao(db: Session, s: Solicitacao, usuario_id: int) -> Requisicao:
    """Solicitação aprovada vira requisição de compra, que segue o fluxo de cotação e pedido."""
    s = sincronizar_aprovacao(db, s)
    if s.requisicao_id:
        raise RegraNegocio(f"Solicitação já gerou a requisição {s.requisicao_id}")
    if s.tipo != COMPRA:
        raise RegraNegocio("Somente solicitação de compra gera requisição")
    if s.estado != APROVADA:
        raise RegraNegocio(f"Solicitação em {s.estado}: só uma aprovada gera requisição")
    filial = db.get(Filial, s.filial_id)
    entrada = RequisicaoIn(
        titulo=s.titulo, categoria=None, justificativa=s.justificativa,
        urgente=s.prioridade in ("URGENTE", "EMERGENCIA"), data_necessidade=s.data_necessidade,
        observacao=f"Portal do solicitante · solicitação {s.numero}",
        itens=[RequisicaoItemIn(produto_id=i.produto_id, descricao=i.descricao, unidade=i.unidade,
                                quantidade=i.quantidade, valor_estimado=i.valor_estimado) for i in s.itens])
    req = compras.salvar(db, filial, entrada, usuario_id)
    db.flush()
    compras.submeter(db, req)
    s.requisicao_id = req.id
    s.estado = EM_COMPRAS
    _evento(db, s, "Em compras", f"Requisição {req.numero} criada e enviada para aprovação de compras",
            usuario_id)
    db.flush()
    return req


def gerar_titulo(db: Session, s: Solicitacao, usuario_id: int, parceiro_id: int | None = None,
                 vencimento: date | None = None) -> Titulo:
    """Despesa, pagamento e reembolso aprovados viram título a pagar — nunca pagamento automático."""
    s = sincronizar_aprovacao(db, s)
    if s.titulo_financeiro_id:
        raise RegraNegocio(f"Solicitação já gerou o título {s.titulo_financeiro_id}")
    if s.tipo == COMPRA:
        raise RegraNegocio("Solicitação de compra gera requisição, não título")
    if s.estado != APROVADA:
        raise RegraNegocio(f"Solicitação em {s.estado}: só uma aprovada gera título")
    parceiro_id = parceiro_id or s.fornecedor_sugerido_id
    if not parceiro_id:
        raise RegraNegocio("Informe o fornecedor/favorecido cadastrado para gerar o título")
    entrada = TituloIn(
        tipo="PAGAR", numero=(s.documento_numero or f"SOL{s.numero:06d}")[:20], parceiro_id=parceiro_id,
        natureza_id=s.natureza_id, centro_custo_id=s.centro_custo_id, emissao=date.today(),
        vencimento=vencimento or s.vencimento or s.data_necessidade or date.today(),
        valor=s.valor_aprovado or s.valor_estimado,
        historico=f"{s.tipo.capitalize()} · solicitação {s.numero} · {s.titulo}"[:200],
        rateios=[RateioIn(centro_custo_id=r.centro_custo_id, percentual=r.percentual) for r in s.rateios])
    titulo = financeiro.criar_titulo(db, s.filial_id, entrada, origem="MANUAL")
    s.titulo_financeiro_id = titulo.id
    s.estado = EM_FINANCEIRO
    _evento(db, s, "Em financeiro",
            f"Título {titulo.numero}/{titulo.parcela} criado para programação de pagamento", usuario_id)
    db.flush()
    return titulo


def confirmar_recebimento(db: Session, s: Solicitacao, dados, usuario_id: int) -> ConfirmacaoRecebimento:
    """ERP-0035: o solicitante confere o que chegou; divergência não vira aceite."""
    if s.estado not in (EM_COMPRAS, APROVADA, RECEBIDA):
        raise RegraNegocio(f"Solicitação em {s.estado} não aceita confirmação de recebimento")
    item = next((i for i in s.itens if i.item == dados.item), None)
    if item is None:
        raise RegraNegocio(f"Item {dados.item} não existe na solicitação")
    if dados.quantidade_aceita + dados.quantidade_avariada > dados.quantidade_entregue:
        raise RegraNegocio("Aceito + avariado não pode passar da quantidade entregue")
    pendente = item.quantidade - item.quantidade_recebida
    if dados.quantidade_entregue > pendente:
        raise RegraNegocio(f"Entrega de {dados.quantidade_entregue} maior que o pendente ({pendente})")
    resultado = ("ACEITO" if dados.quantidade_aceita == dados.quantidade_entregue and not
                 dados.quantidade_avariada else ("RECUSADO" if not dados.quantidade_aceita else "DIVERGENTE"))
    if resultado != "ACEITO" and not (dados.observacao_divergencia or "").strip():
        raise RegraNegocio("Divergência exige observação")
    confirmacao = ConfirmacaoRecebimento(
        solicitacao_id=s.id, item_id=item.id, data_recebimento=dados.data_recebimento,
        quantidade_entregue=dados.quantidade_entregue, quantidade_aceita=dados.quantidade_aceita,
        quantidade_avariada=dados.quantidade_avariada, resultado=resultado,
        observacao_divergencia=dados.observacao_divergencia, evidencia=dados.evidencia,
        usuario_id=usuario_id)
    db.add(confirmacao)
    item.quantidade_recebida = q(item.quantidade_recebida + dados.quantidade_entregue, 4)
    item.quantidade_aceita = q(item.quantidade_aceita + dados.quantidade_aceita, 4)
    item.quantidade_avariada = q(item.quantidade_avariada + dados.quantidade_avariada, 4)
    todos_atendidos = all(i.quantidade_aceita >= i.quantidade for i in s.itens)
    s.estado = RECEBIDA if not todos_atendidos else ENCERRADA
    if s.estado == ENCERRADA:
        s.encerrada_em = datetime.now()
    _evento(db, s, "Recebimento confirmado",
            f"Item {item.item}: entregue {dados.quantidade_entregue}, aceito {dados.quantidade_aceita} "
            f"({resultado})", usuario_id)
    db.flush()
    return confirmacao


def cancelar(db: Session, s: Solicitacao, motivo: str, usuario_id: int) -> Solicitacao:
    if s.estado in (ATENDIDA, ENCERRADA, CANCELADA):
        raise RegraNegocio(f"Solicitação em {s.estado} não pode ser cancelada")
    if s.requisicao_id or s.titulo_financeiro_id:
        raise RegraNegocio("Solicitação já gerou documento: cancele a requisição/título na origem")
    s.estado = CANCELADA
    s.motivo_recusa = motivo[:255]
    s.encerrada_em = datetime.now()
    wkf.cancelar_do_documento(db, DOCUMENTO, s.id, usuario_id, motivo)
    _evento(db, s, "Cancelada", motivo, usuario_id)
    db.flush()
    return s


def timeline(db: Session, s: Solicitacao) -> list[dict]:
    """ERP-0034: a cadeia inteira, do pedido do colaborador ao pagamento, em linguagem de quem pediu."""
    s = sincronizar_aprovacao(db, s)
    linha = [{"data": e.data, "estado": e.estado, "etapa": e.etapa, "responsavel_id": e.usuario_id,
              "informacao": e.mensagem} for e in s.eventos if e.visivel_solicitante]

    inst = wkf.instancia_do_documento(db, DOCUMENTO, s.id)
    if inst:
        for tarefa in inst.tarefas:
            linha.append({
                "data": tarefa.decidido_em or tarefa.prazo, "estado": f"APROVACAO_{tarefa.estado}",
                "etapa": f"Aprovação · {tarefa.descricao}", "responsavel_id": tarefa.decidido_por_id
                or tarefa.aprovador_id,
                "informacao": tarefa.comentario or (f"Prazo {tarefa.prazo:%d/%m/%Y %H:%M}"
                                                    if tarefa.prazo else "Aguardando")})
    if s.requisicao_id:
        req = db.get(Requisicao, s.requisicao_id)
        if req:
            linha.append({"data": req.criado_em, "estado": req.status, "etapa": f"Requisição {req.numero}",
                          "responsavel_id": req.solicitante_id,
                          "informacao": f"Valor estimado {req.valor_estimado}"})
            for cotacao in db.scalars(select(Cotacao).where(Cotacao.requisicao_id == req.id)):
                linha.append({"data": cotacao.criado_em, "estado": "COTACAO", "etapa": "Em cotação",
                              "responsavel_id": None,
                              "informacao": ("Proposta escolhida" if cotacao.vencedora
                                             else "Proposta recebida")})
            for ordem in db.scalars(select(OrdemCompra).where(OrdemCompra.requisicao_id == req.id)):
                linha.append({"data": ordem.criado_em, "estado": ordem.status,
                              "etapa": f"Pedido de compra {ordem.numero}",
                              "responsavel_id": ordem.emitida_por,
                              "informacao": f"Fornecedor {ordem.fornecedor_id} · valor {ordem.valor_total}"})
    if s.titulo_financeiro_id:
        titulo = db.get(Titulo, s.titulo_financeiro_id)
        if titulo:
            linha.append({"data": titulo.criado_em, "estado": titulo.status,
                          "etapa": f"Título {titulo.numero}/{titulo.parcela}", "responsavel_id": None,
                          "informacao": f"Vencimento {titulo.vencimento:%d/%m/%Y} · saldo {titulo.saldo}"})
            for baixa in titulo.baixas:
                if baixa.estornada:
                    continue
                linha.append({"data": baixa.criado_em, "estado": "PAGO", "etapa": "Pagamento",
                              "responsavel_id": baixa.usuario_id,
                              "informacao": f"{baixa.forma_pagamento} em {baixa.data:%d/%m/%Y} "
                                            f"· {baixa.valor}"})
    return sorted(linha, key=lambda e: (e["data"] is None, e["data"]))


def catalogo(db: Session, coligada_id: int, filial_id: int, q_busca: str | None = None,
             limite: int = 100) -> list[dict]:
    """ERP-0026/0027: catálogo interno com saldo, preço de referência e fornecedor preferencial."""
    stmt = select(Produto).where(Produto.ativo)
    if q_busca:
        stmt = stmt.where(Produto.descricao.ilike(f"%{q_busca}%") | Produto.codigo.ilike(f"%{q_busca}%"))
    saida = []
    for produto in db.scalars(stmt.order_by(Produto.descricao).limit(limite)):
        saldo = db.scalar(select(func.coalesce(func.sum(SaldoEstoque.quantidade), 0)).select_from(SaldoEstoque)
                          .join(LocalEstoque, LocalEstoque.id == SaldoEstoque.local_id)
                          .where(SaldoEstoque.produto_id == produto.id,
                                 LocalEstoque.filial_id == filial_id)) or ZERO
        from app.modules.cadastros import mestres
        ficha = mestres.ficha_produto(db, produto.id)
        saida.append({
            "produto_id": produto.id, "codigo": produto.codigo, "descricao": produto.descricao,
            "unidade": produto.unidade, "preco_referencia": produto.preco_venda,
            "custo_referencia": produto.custo, "controla_estoque": produto.controla_estoque,
            "saldo_disponivel": q(Decimal(str(saldo)), 4),
            "disponivel_no_estoque": Decimal(str(saldo)) > 0,
            "tem_ficha_tecnica": bool(ficha["ficha"]), "variantes": len(ficha["variantes"]),
            "variante_de": ficha["variante_de"], "atributos_variante": ficha["atributos_variante"],
        })
    return saida


def detalhe_catalogo(db: Session, filial_id: int, produto_id: int) -> dict:
    """ERP-0027: ficha técnica, variantes com saldo e preço, e as imagens do produto."""
    from app.modules.cadastros import mestres
    from app.modules.cadastros.mestres_models import ImagemProduto
    produto = db.get(Produto, produto_id)
    if produto is None or not produto.ativo:
        raise RegraNegocio("Produto não encontrado no catálogo")
    ficha = mestres.ficha_produto(db, produto.id)

    def saldo(pid):
        v = db.scalar(select(func.coalesce(func.sum(SaldoEstoque.quantidade), 0)).select_from(SaldoEstoque)
                      .join(LocalEstoque, LocalEstoque.id == SaldoEstoque.local_id)
                      .where(SaldoEstoque.produto_id == pid, LocalEstoque.filial_id == filial_id)) or ZERO
        return q(Decimal(str(v)), 4)
    for v in ficha["variantes"]:
        v["saldo_disponivel"] = saldo(v["produto_id"])
    imagens = [{"id": i.id, "nome": i.nome, "principal": i.principal} for i in db.scalars(
        select(ImagemProduto).where(ImagemProduto.produto_id == produto.id).order_by(ImagemProduto.principal.desc()))]
    return {"produto_id": produto.id, "codigo": produto.codigo, "descricao": produto.descricao, "unidade": produto.unidade,
            "preco_referencia": produto.preco_venda, "saldo_disponivel": saldo(produto.id), "ncm": produto.ncm,
            **{k: ficha[k] for k in ("ficha", "eixos", "variantes", "variante_de", "atributos_variante")}, "imagens": imagens}


# ---- carrinho (ERP-0028) --------------------------------------------------------------------------

def carrinho(db: Session, coligada_id: int, usuario_id: int) -> dict:
    from app.modules.portal.models import ItemCarrinho
    itens = list(db.scalars(select(ItemCarrinho).where(ItemCarrinho.coligada_id == coligada_id,
                                                       ItemCarrinho.usuario_id == usuario_id).order_by(ItemCarrinho.id)))
    produtos = {p.id: p for p in db.scalars(select(Produto).where(Produto.id.in_([i.produto_id for i in itens if i.produto_id] or [0])))}
    linhas = [{"id": i.id, "produto_id": i.produto_id, "codigo": produtos[i.produto_id].codigo if i.produto_id in produtos else None,
               "descricao": produtos[i.produto_id].descricao if i.produto_id in produtos else i.descricao,
               "unidade": i.unidade, "quantidade": i.quantidade, "valor_estimado": i.valor_estimado,
               "total": q(i.quantidade * i.valor_estimado), "observacao": i.observacao, "atualizado_em": i.atualizado_em}
              for i in itens]
    return {"itens": linhas, "total": q(sum((l["total"] for l in linhas), ZERO)), "quantidade_itens": len(linhas)}


def adicionar_ao_carrinho(db: Session, coligada_id: int, usuario_id: int, dados) -> None:
    from app.modules.portal.models import ItemCarrinho
    agora = datetime.now()
    if dados.produto_id:
        produto = db.get(Produto, dados.produto_id)
        if produto is None or not produto.ativo:
            raise RegraNegocio("Produto não disponível no catálogo")
        existente = db.scalar(select(ItemCarrinho).where(ItemCarrinho.coligada_id == coligada_id, ItemCarrinho.usuario_id == usuario_id,
                                                         ItemCarrinho.produto_id == produto.id))
        if existente:  # mesmo produto soma a quantidade
            existente.quantidade += dados.quantidade
            existente.atualizado_em = agora
            if dados.observacao:
                existente.observacao = dados.observacao
            db.flush()
            return
        db.add(ItemCarrinho(usuario_id=usuario_id, coligada_id=coligada_id, produto_id=produto.id, unidade=produto.unidade,
                            quantidade=dados.quantidade, valor_estimado=dados.valor_estimado or produto.preco_venda or ZERO,
                            observacao=dados.observacao, criado_em=agora, atualizado_em=agora))
    else:
        if not (dados.descricao or "").strip():
            raise RegraNegocio("Informe o produto do catálogo ou descreva o item")
        db.add(ItemCarrinho(usuario_id=usuario_id, coligada_id=coligada_id, descricao=dados.descricao.strip(), unidade=dados.unidade,
                            quantidade=dados.quantidade, valor_estimado=dados.valor_estimado or ZERO, observacao=dados.observacao,
                            criado_em=agora, atualizado_em=agora))
    db.flush()


def item_do_carrinho(db: Session, coligada_id: int, usuario_id: int, item_id: int):
    from app.modules.portal.models import ItemCarrinho
    i = db.get(ItemCarrinho, item_id)
    if i is None or i.usuario_id != usuario_id or i.coligada_id != coligada_id:
        raise RegraNegocio("Item não está no seu carrinho")
    return i


def esvaziar_carrinho(db: Session, coligada_id: int, usuario_id: int) -> int:
    from app.modules.portal.models import ItemCarrinho
    n = 0
    for i in db.scalars(select(ItemCarrinho).where(ItemCarrinho.coligada_id == coligada_id, ItemCarrinho.usuario_id == usuario_id)):
        db.delete(i)
        n += 1
    db.flush()
    return n


def finalizar_carrinho(db: Session, coligada_id: int, filial, usuario_id: int, cabecalho: dict):
    """Vira uma solicitação de compra com os itens do carrinho; o carrinho fica vazio."""
    from app.modules.portal.models import ItemCarrinho
    from app.modules.portal.router import ItemIn, SolicitacaoIn
    itens = list(db.scalars(select(ItemCarrinho).where(ItemCarrinho.coligada_id == coligada_id, ItemCarrinho.usuario_id == usuario_id)
                            .order_by(ItemCarrinho.id)))
    if not itens:
        raise RegraNegocio("Carrinho vazio")
    dados = SolicitacaoIn(tipo="COMPRA", **cabecalho, itens=[
        ItemIn(produto_id=i.produto_id, descricao=i.descricao, unidade=i.unidade, quantidade=i.quantidade,
               valor_estimado=i.valor_estimado, observacao=i.observacao) for i in itens])
    s = salvar(db, coligada_id=coligada_id, filial=filial, dados=dados, usuario_id=usuario_id)
    for i in itens:
        db.delete(i)
    db.flush()
    return s


def painel(db: Session, coligada_id: int, usuario_id: int) -> dict:
    """ERP-0025: a página inicial do colaborador."""
    minhas = list(db.scalars(select(Solicitacao).where(
        Solicitacao.coligada_id == coligada_id, Solicitacao.solicitante_id == usuario_id)))
    por_estado: dict[str, int] = {}
    for s in minhas:
        por_estado[s.estado] = por_estado.get(s.estado, 0) + 1
    a_receber = [s for s in minhas if s.estado in (EM_COMPRAS, RECEBIDA)]
    return {
        "em_aprovacao": por_estado.get(EM_APROVACAO, 0),
        "em_compras": por_estado.get(EM_COMPRAS, 0),
        "a_receber": len(a_receber),
        "devolvidas": por_estado.get(DEVOLVIDA, 0),
        "total": len(minhas), "por_estado": por_estado,
        "ultimas": [{"id": s.id, "numero": s.numero, "tipo": s.tipo, "titulo": s.titulo,
                     "estado": s.estado, "valor_estimado": s.valor_estimado,
                     "atualizado_em": s.atualizado_em} for s in sorted(
            minhas, key=lambda x: x.id, reverse=True)[:10]],
    }
