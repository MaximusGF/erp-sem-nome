"""Execução da compra: acompanhamento e follow-up da OC, confirmação do fornecedor, encerramento parcial de saldo,
custos adicionais rateados (frete, seguro, importação), recebimento físico com conferência e aceite (entrada no
estoque uma única vez), nota do fornecedor conferida em três vias (pedido × recebimento × nota, inclusive
tributos), divergências com decisão e devolução ao fornecedor com inspeção e autorização. Sem commit.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, chave_nfe_valida, q, ratear
from app.modules.cadastros.models import CondicaoPagamento, Parceiro, Produto
from app.modules.compras import service as base
from app.modules.compras.models import (
    OC_ABERTAS, OC_CANCELADA, OC_CONFIRMADA, OC_EMITIDA, OC_ENCERRADA, OC_PARCIAL, OC_RECEBIDA, OC_RECUSADA,
    OrdemCompra, Requisicao,
)
from app.modules.compras.models_p2p import (
    CategoriaCompra, CustoAdicional, Devolucao, DevolucaoItem, Divergencia, FollowUp, NotaFornecedor, NotaItem,
    Recebimento, RecebimentoItem,
)
from app.modules.core.service import proximo_numero
from app.modules.financeiro import service as financeiro

ORIGEM_NOTA, ORIGEM_CUSTO, ORIGEM_DEVOLUCAO = "NOTA_COMPRA", "CUSTO_COMPRA", "DEVOLUCAO_COMPRA"
CENT = Decimal("0.01")


def _categoria(db: Session, oc: OrdemCompra) -> CategoriaCompra | None:
    req = db.get(Requisicao, oc.requisicao_id)
    return db.get(CategoriaCompra, req.categoria_id) if req and req.categoria_id else None


def atualizar_status(oc: OrdemCompra) -> None:
    if oc.status in (OC_CANCELADA, OC_RECUSADA):
        return
    aceita = sum((i.quantidade_aceita for i in oc.itens), ZERO)
    pendente = sum((i.saldo_pendente for i in oc.itens), ZERO)
    encerrada = sum((i.quantidade_encerrada for i in oc.itens), ZERO)
    if pendente <= 0:
        oc.status = OC_ENCERRADA if encerrada > 0 else OC_RECEBIDA
    elif aceita > 0:
        oc.status = OC_PARCIAL
    else:
        oc.status = OC_CONFIRMADA if oc.confirmacao == "CONFIRMADA" else OC_EMITIDA


def atrasada(oc: OrdemCompra, hoje: date | None = None) -> bool:
    hoje = hoje or date.today()
    return oc.status in OC_ABERTAS and oc.data_prometida is not None and oc.data_prometida < hoje and \
        any(i.saldo_pendente > 0 for i in oc.itens)


# ---- Acompanhamento e follow-up (ERP-0046) -----------------------------------------

def confirmar(db: Session, oc: OrdemCompra, dados, usuario_id: int) -> OrdemCompra:
    """Confirmação (ou recusa) da OC pelo fornecedor, com a data prometida de entrega."""
    if oc.status != OC_EMITIDA or oc.confirmacao != "PENDENTE":
        raise RegraNegocio("Só OC emitida e ainda não confirmada recebe a resposta do fornecedor")
    if dados.confirmada:
        if dados.data_prometida is None or dados.data_prometida < oc.data_emissao:
            raise RegraNegocio("Informe a data prometida (não anterior à emissão)")
        oc.confirmacao, oc.status, oc.confirmada_em = "CONFIRMADA", OC_CONFIRMADA, datetime.now()
        oc.data_prometida = dados.data_prometida
        for i in oc.itens:
            i.data_prevista = dados.data_prometida
        texto = f"Fornecedor confirmou entrega para {dados.data_prometida:%d/%m/%Y}"
        db.flush()
        from app.modules.compras.dominio04 import registrar_versao
        registrar_versao(db, oc, "CONFIRMACAO", usuario_id, "Versão confirmada pelo fornecedor")
    else:
        if len((dados.observacao or "").strip()) < 5:
            raise RegraNegocio("Informe o motivo da recusa do fornecedor")
        if financeiro.titulos_da_origem(db, base.ORIGEM_OC, oc.id):
            if any(t.valor_baixado for t in financeiro.titulos_da_origem(db, base.ORIGEM_OC, oc.id)):
                raise RegraNegocio("OC com pagamento: estorne antes de registrar a recusa")
            financeiro.cancelar_titulos_da_origem(db, base.ORIGEM_OC, oc.id)
        oc.confirmacao, oc.status = "RECUSADA", OC_RECUSADA
        texto = f"Fornecedor recusou: {dados.observacao}"
    db.add(FollowUp(ordem_id=oc.id, tipo="CONFIRMACAO", ocorrencia=(texto + (
        f" · {dados.observacao}" if dados.confirmada and dados.observacao else ""))[:500],
        nova_previsao=dados.data_prometida if dados.confirmada else None, usuario_id=usuario_id))
    base.evento(db, "OC", oc.id, "Confirmação", texto, filial_id=oc.filial_id, requisicao_id=oc.requisicao_id,
                usuario_id=usuario_id)
    db.flush()
    return oc


def registrar_followup(db: Session, oc: OrdemCompra, dados, usuario_id: int) -> FollowUp:
    if oc.status not in OC_ABERTAS:
        raise RegraNegocio(f"OC {oc.status.lower()} não está em acompanhamento")
    if dados.tipo == "REPROGRAMACAO":
        if dados.nova_previsao is None or dados.nova_previsao < oc.data_emissao:
            raise RegraNegocio("Reprogramação exige a nova previsão de entrega")
        from app.modules.integracoes import fluxos
        fluxos.f13_previsao(db, oc, oc.data_prometida, dados.nova_previsao)
        oc.data_prometida = dados.nova_previsao
        for i in oc.itens:
            if i.saldo_pendente > 0:
                i.data_prevista = dados.nova_previsao
    if dados.tipo == "ESCALONAMENTO" and not dados.escalonado_para:
        raise RegraNegocio("Escalonamento exige o responsável que vai atuar")
    f = FollowUp(ordem_id=oc.id, tipo=dados.tipo, ocorrencia=dados.ocorrencia, nova_previsao=dados.nova_previsao,
                 escalonado_para=dados.escalonado_para, usuario_id=usuario_id, data_hora=datetime.now())
    db.add(f)
    base.evento(db, "OC", oc.id, f"Follow-up: {dados.tipo}", dados.ocorrencia, filial_id=oc.filial_id,
                requisicao_id=oc.requisicao_id, usuario_id=usuario_id)
    db.flush()
    if dados.tipo == "REPROGRAMACAO":  # V10 AUT-009/F13: promessas em proposta e avisos já nesta requisição
        from app.modules.integracoes import reacoes
        reacoes.processar_agora(db, "supplier_eta_changed")
    return f


def encerrar_saldo(db: Session, oc: OrdemCompra, justificativa: str, usuario_id: int) -> OrdemCompra:
    """Encerra o saldo não entregue, sem recebimento fictício; ajusta o título gerado na emissão."""
    if oc.status not in OC_ABERTAS:
        raise RegraNegocio(f"OC {oc.status.lower()} não tem saldo a encerrar")
    if len((justificativa or "").strip()) < 10:
        raise RegraNegocio("Justifique o encerramento do saldo (mínimo de 10 caracteres)")
    if db.scalar(select(func.count()).select_from(Recebimento).where(
            Recebimento.ordem_id == oc.id, Recebimento.status == "EM_CONFERENCIA")):
        raise RegraNegocio("Há recebimento em conferência: aceite ou estorne antes de encerrar o saldo")
    pendentes = [(i, i.saldo_pendente) for i in oc.itens if i.saldo_pendente > 0]
    if not pendentes:
        raise RegraNegocio("OC sem saldo pendente")
    valor_encerrado = q(sum((qtd * i.preco_unitario * (1 + i.aliquota_ipi / 100) for i, qtd in pendentes), ZERO)
                        * oc.taxa_cambio)
    titulos = [t for t in financeiro.titulos_da_origem(db, base.ORIGEM_OC, oc.id) if t.status != "CANCELADO"]
    if titulos:
        if any(t.valor_baixado for t in titulos):
            raise RegraNegocio("Título da OC já tem baixa: ajuste o saldo no financeiro antes de encerrar")
        total = sum((t.valor for t in titulos), ZERO)
        restante = total - valor_encerrado
        if restante <= CENT:
            financeiro.cancelar_titulos_da_origem(db, base.ORIGEM_OC, oc.id)
        else:
            for t, v in zip(titulos, ratear(q(restante), [t.valor for t in titulos])):
                financeiro.reajustar_valor(db, t, v, f"Encerramento de saldo da OC {oc.numero}")
    for i, qtd in pendentes:
        i.quantidade_encerrada += qtd
    oc.motivo_encerramento = justificativa.strip()[:255]
    atualizar_status(oc)
    db.add(FollowUp(ordem_id=oc.id, tipo="ENCERRAMENTO", ocorrencia=f"Saldo encerrado: {justificativa}"[:500],
                    usuario_id=usuario_id))
    base.evento(db, "OC", oc.id, "Saldo encerrado", f"{valor_encerrado} em reais: {justificativa}",
                filial_id=oc.filial_id, requisicao_id=oc.requisicao_id, usuario_id=usuario_id)
    db.flush()
    return oc


# ---- Custos adicionais e compra internacional --------------------------------------

def _tem_aceite(db: Session, oc: OrdemCompra) -> bool:
    return bool(db.scalar(select(func.count()).select_from(Recebimento).where(
        Recebimento.ordem_id == oc.id, Recebimento.status == "ACEITO")))


def adicionar_custo(db: Session, oc: OrdemCompra, dados, usuario_id: int) -> CustoAdicional:
    if oc.status not in OC_ABERTAS:
        raise RegraNegocio(f"OC {oc.status.lower()} não recebe custo adicional")
    if _tem_aceite(db, oc):
        raise RegraNegocio("Custo adicional entra no custo de entrada: lance antes do primeiro recebimento aceito")
    c = CustoAdicional(ordem_id=oc.id, tipo=dados.tipo, descricao=dados.descricao, valor=q(dados.valor),
                       criterio=dados.criterio, fornecedor_id=dados.fornecedor_id, vencimento=dados.vencimento)
    db.add(c)
    db.flush()
    if dados.fornecedor_id:
        f = db.get(Parceiro, dados.fornecedor_id)
        if f is None or not f.eh_fornecedor:
            raise RegraNegocio("Prestador do custo deve ser fornecedor cadastrado")
        venc = dados.vencimento or date.today()
        financeiro.gerar_titulos(
            db, filial_id=oc.filial_id, tipo="PAGAR", prefixo="CA", numero=f"{oc.numero}-{c.id}",
            parceiro_id=f.id, natureza_id=oc.natureza_id, emissao=date.today(), total=c.valor,
            vencimentos=[max(venc, date.today())], origem=ORIGEM_CUSTO, origem_id=c.id,
            historico=f"{dados.tipo} da OC {oc.numero}: {dados.descricao}"[:200])
        c.gerou_titulo = True
    base.evento(db, "OC", oc.id, "Custo adicional", f"{dados.tipo} {c.valor} ({dados.criterio})",
                filial_id=oc.filial_id, requisicao_id=oc.requisicao_id, usuario_id=usuario_id)
    db.flush()
    return c


def remover_custo(db: Session, oc: OrdemCompra, c: CustoAdicional) -> None:
    if _tem_aceite(db, oc):
        raise RegraNegocio("Custo já absorvido no estoque por recebimento aceito")
    if c.gerou_titulo:
        titulos = financeiro.titulos_da_origem(db, ORIGEM_CUSTO, c.id)
        if any(t.valor_baixado for t in titulos):
            raise RegraNegocio("Título do custo já tem baixa")
        financeiro.cancelar_titulos_da_origem(db, ORIGEM_CUSTO, c.id)
    db.delete(c)
    db.flush()


def custos_unitarios(db: Session, oc: OrdemCompra) -> dict[int, dict]:
    """Custo de entrada em reais por item: preço × câmbio + IPI + frete da OC e custos adicionais rateados."""
    custos = list(db.scalars(select(CustoAdicional).where(CustoAdicional.ordem_id == oc.id)))
    itens = list(oc.itens)
    valores = [i.quantidade * i.preco_unitario for i in itens]
    quantidades = [i.quantidade for i in itens]
    rateado = {i.id: ZERO for i in itens}
    frete_brl = q(oc.valor_frete * oc.taxa_cambio)
    for i, parte in zip(itens, ratear(frete_brl, valores)):
        rateado[i.id] += parte
    for c in custos:
        pesos = quantidades if c.criterio == "QUANTIDADE" else valores
        for i, parte in zip(itens, ratear(c.valor, pesos)):
            rateado[i.id] += parte
    saida = {}
    for i in itens:
        preco = i.preco_unitario * oc.taxa_cambio
        ipi = preco * i.aliquota_ipi / 100
        adicional = rateado[i.id] / i.quantidade if i.quantidade else ZERO
        saida[i.id] = {"preco_brl": q(preco, 4), "ipi": q(ipi, 4), "adicional": q(adicional, 4),
                       "custo_unitario": q(preco + ipi + adicional, 4), "rateado_total": rateado[i.id]}
    return saida


# ---- Recebimento físico com conferência (ERP-0049) -----------------------------------

def _em_conferencia(db: Session, oc_item_id: int, exceto: int | None = None) -> Decimal:
    stmt = select(func.coalesce(func.sum(RecebimentoItem.quantidade_aceita), 0)).join(Recebimento).where(
        RecebimentoItem.oc_item_id == oc_item_id, Recebimento.status == "EM_CONFERENCIA")
    if exceto:
        stmt = stmt.where(Recebimento.id != exceto)
    return Decimal(db.scalar(stmt) or 0)


def registrar_recebimento(db: Session, oc: OrdemCompra, dados, usuario_id: int,
                          rec: Recebimento | None = None, filial_destino_id: int | None = None) -> Recebimento:
    """Pré-recebimento: conta e confere por item; nada entra no estoque até o aceite. Com `rec`, refaz a contagem
    de um pré-recebimento ainda em conferência. `filial_destino_id`: compra compartilhada, a filial que recebe
    (o recebimento e o local de estoque são dela; a OC continua na filial compradora)."""
    filial_rec = filial_destino_id or (rec.filial_id if rec is not None else oc.filial_id)
    if rec is not None:
        if rec.status != "EM_CONFERENCIA":
            raise RegraNegocio("Só recebimento em conferência pode ser alterado")
    elif dados.chave_idempotencia:
        existente = db.scalar(select(Recebimento).where(Recebimento.chave_idempotencia == dados.chave_idempotencia))
        if existente is not None:
            if existente.ordem_id != oc.id:
                raise RegraNegocio("Chave de idempotência já usada em outra OC")
            return existente
    if oc.status == OC_RECUSADA:
        raise RegraNegocio("OC recusada pelo fornecedor não recebe mercadoria")
    if oc.status not in OC_ABERTAS:
        raise RegraNegocio(f"OC {oc.status.lower()} não recebe mercadoria")
    if not dados.itens:
        raise RegraNegocio("Informe os itens conferidos")
    itens_oc = {i.id: i for i in oc.itens}
    cat = _categoria(db, oc)
    tolerancia = (cat.tolerancia_recebimento if cat else ZERO) / 100
    local_id = dados.local_id or oc.local_id
    precisa_local = False
    novo = rec is None
    if novo:
        rec = Recebimento(filial_id=filial_rec, numero=proximo_numero(db, filial_rec, "REC"), ordem_id=oc.id,
                          chave_idempotencia=dados.chave_idempotencia, status="EM_CONFERENCIA")
    else:
        rec.itens.clear()
        db.flush()
    rec.nota_fiscal, rec.data_conferencia = dados.nota_fiscal, dados.data_conferencia or date.today()
    rec.conferente_id, rec.motivo_avaria, rec.observacao = usuario_id, dados.motivo_avaria, dados.observacao
    vistos = set()
    for it in dados.itens:
        oi = itens_oc.get(it.oc_item_id)
        if oi is None:
            raise RegraNegocio(f"Item {it.oc_item_id} não pertence à OC {oc.numero}")
        if oi.id in vistos:
            raise RegraNegocio(f"Item {oi.item} repetido no recebimento")
        vistos.add(oi.id)
        rejeitada = it.quantidade_entregue - it.quantidade_aceita
        if it.quantidade_entregue <= 0 or it.quantidade_aceita < 0 or rejeitada < 0:
            raise RegraNegocio(f"Item {oi.item}: entregue deve ser positivo e a aceita não pode passar da entregue")
        if rejeitada > 0 and not (it.motivo_avaria or dados.motivo_avaria or "").strip():
            raise RegraNegocio(f"Item {oi.item}: quantidade rejeitada exige o motivo da avaria")
        limite = q(oi.saldo_pendente * (1 + tolerancia), 4) - _em_conferencia(db, oi.id, None if novo else rec.id)
        if it.quantidade_aceita > limite:
            raise RegraNegocio(f"Item {oi.item}: quantidade aceita {q(it.quantidade_aceita, 4).normalize()} excede o "
                               f"saldo pendente da OC ({max(limite, ZERO).normalize()})")
        produto = db.get(Produto, oi.produto_id) if oi.produto_id else None
        if produto is not None and produto.controla_estoque and it.quantidade_aceita > 0:
            precisa_local = True
        rec.itens.append(RecebimentoItem(
            oc_item_id=oi.id, quantidade_enviada=it.quantidade_enviada if it.quantidade_enviada is not None
            else it.quantidade_entregue, quantidade_entregue=it.quantidade_entregue,
            quantidade_aceita=it.quantidade_aceita, quantidade_rejeitada=rejeitada, lote=it.lote,
            motivo_avaria=it.motivo_avaria or (dados.motivo_avaria if rejeitada > 0 else None)))
    if precisa_local:
        if not local_id:
            raise RegraNegocio("Informe o almoxarifado (local de estoque) do recebimento")
        from app.modules.estoque import service as estoque
        estoque.validar_local(db, local_id, filial_rec)
    rec.local_id = local_id
    if novo:
        db.add(rec)
    db.flush()
    base.evento(db, "RECEBIMENTO", rec.id, "Pré-recebimento" if novo else "Contagem refeita",
                f"Recebimento {rec.numero} da OC {oc.numero} em conferência", filial_id=oc.filial_id,
                requisicao_id=oc.requisicao_id, usuario_id=usuario_id)
    return rec


def aceitar_recebimento(db: Session, rec: Recebimento, usuario_id: int) -> Recebimento:
    """Aceite após a conferência: lança o estoque do que foi aceito (uma única vez) e atualiza o saldo da OC."""
    from app.modules.estoque import service as estoque
    if rec.status == "ACEITO":
        raise RegraNegocio("Recebimento já aceito: o estoque não é lançado duas vezes")
    if rec.status != "EM_CONFERENCIA":
        raise RegraNegocio(f"Recebimento {rec.status.lower()} não pode ser aceito")
    from app.modules.compras import provisorio_v10  # V10 AUT-021: provisório sem nota não entra no estoque
    provisorio_v10.exigir_nota(db, rec)
    oc = db.get(OrdemCompra, rec.ordem_id)
    if oc.status not in OC_ABERTAS:
        raise RegraNegocio(f"OC {oc.status.lower()} não aceita recebimento")
    cat = _categoria(db, oc)
    tolerancia = (cat.tolerancia_recebimento if cat else ZERO) / 100
    custos = custos_unitarios(db, oc)
    itens_oc = {i.id: i for i in oc.itens}
    for ri in rec.itens:
        oi = itens_oc[ri.oc_item_id]
        limite = q(oi.saldo_pendente * (1 + tolerancia), 4) - _em_conferencia(db, oi.id, exceto=rec.id)
        if ri.quantidade_aceita > limite:
            raise RegraNegocio(f"Item {oi.item}: aceite excede o saldo pendente da OC")
        oi.quantidade_recebida += ri.quantidade_entregue
        oi.quantidade_aceita += ri.quantidade_aceita
        oi.quantidade_rejeitada += ri.quantidade_rejeitada
        ri.custo_unitario = custos[oi.id]["custo_unitario"]
        produto = db.get(Produto, oi.produto_id) if oi.produto_id else None
        if produto is not None and produto.controla_estoque and ri.quantidade_aceita > 0:
            estoque.entrada(db, produto=produto, local_id=rec.local_id, data=rec.data_conferencia,
                            quantidade=ri.quantidade_aceita, custo_unitario=ri.custo_unitario,
                            historico=f"Recebimento {rec.numero} da OC {oc.numero} item {oi.item}"
                                      + (f" lote {ri.lote}" if ri.lote else ""))
            ri.estoque_lancado = True
        if ri.quantidade_entregue != ri.quantidade_enviada:
            db.add(Divergencia(filial_id=oc.filial_id, ordem_id=oc.id, recebimento_id=rec.id, oc_item_id=oi.id,
                               tipo="QUANTIDADE", campo="Quantidade entregue", valor_oc=ri.quantidade_enviada,
                               valor_nf=ri.quantidade_entregue,
                               diferenca=ri.quantidade_entregue - ri.quantidade_enviada,
                               tratamento_proposto="Cobrar a falta do fornecedor" if ri.quantidade_entregue
                               < ri.quantidade_enviada else "Devolver o excedente"))
        if ri.quantidade_rejeitada > 0:
            db.add(Divergencia(filial_id=oc.filial_id, ordem_id=oc.id, recebimento_id=rec.id, oc_item_id=oi.id,
                               tipo="AVARIA", campo="Quantidade rejeitada", valor_oc=ri.quantidade_entregue,
                               valor_nf=ri.quantidade_aceita, diferenca=ri.quantidade_rejeitada,
                               tratamento_proposto=f"Devolver/repor: {ri.motivo_avaria or rec.motivo_avaria}"[:255]))
    rec.status, rec.aceito_em = "ACEITO", datetime.now()
    atualizar_status(oc)
    base.evento(db, "RECEBIMENTO", rec.id, "Aceito", f"Recebimento {rec.numero}: estoque lançado no local "
                f"{rec.local_id}", filial_id=oc.filial_id, requisicao_id=oc.requisicao_id, usuario_id=usuario_id)
    db.flush()
    from app.modules.compras import reacoes as reacoes_compras  # V10 F21: avisa quem pediu o material
    reacoes_compras.publicar_aceite(db, rec, oc)
    return rec


def estornar_recebimento(db: Session, rec: Recebimento, motivo: str, usuario_id: int) -> Recebimento:
    from app.modules.estoque import service as estoque
    if len((motivo or "").strip()) < 5:
        raise RegraNegocio("Informe o motivo do estorno")
    oc = db.get(OrdemCompra, rec.ordem_id)
    if rec.status == "EM_CONFERENCIA":
        rec.status = "ESTORNADO"
        rec.observacao = f"Estornado: {motivo}"[:500]
        db.flush()
        return rec
    if rec.status != "ACEITO":
        raise RegraNegocio("Recebimento já estornado")
    if db.scalar(select(func.count()).select_from(Devolucao).where(
            Devolucao.recebimento_id == rec.id, Devolucao.status != "CANCELADA")):
        raise RegraNegocio("Recebimento com devolução: cancele a devolução antes")
    itens_oc = {i.id: i for i in oc.itens}
    for ri in rec.itens:
        oi = itens_oc[ri.oc_item_id]
        if oi.quantidade_faturada > oi.quantidade_aceita - ri.quantidade_aceita:
            raise RegraNegocio(f"Item {oi.item} já faturado em nota liberada: cancele a nota antes")
    for ri in rec.itens:
        oi = itens_oc[ri.oc_item_id]
        if ri.estoque_lancado:
            produto = db.get(Produto, oi.produto_id)
            estoque.saida(db, produto=produto, local_id=rec.local_id, data=date.today(),
                          quantidade=ri.quantidade_aceita, custo_unitario=ri.custo_unitario, estorno=True,
                          historico=f"Estorno do recebimento {rec.numero} da OC {oc.numero}")
            ri.estoque_lancado = False
        oi.quantidade_recebida -= ri.quantidade_entregue
        oi.quantidade_aceita -= ri.quantidade_aceita
        oi.quantidade_rejeitada -= ri.quantidade_rejeitada
    for d in db.scalars(select(Divergencia).where(Divergencia.recebimento_id == rec.id,
                                                  Divergencia.status == "ABERTA")):
        d.status, d.decisao, d.observacao = "RESOLVIDA", "ACEITAR", "Recebimento estornado"
    rec.status = "ESTORNADO"
    rec.observacao = f"Estornado: {motivo}"[:500]
    atualizar_status(oc)
    base.evento(db, "RECEBIMENTO", rec.id, "Estornado", motivo, filial_id=oc.filial_id,
                requisicao_id=oc.requisicao_id, usuario_id=usuario_id)
    db.flush()
    return rec


# ---- Nota do fornecedor e três vias (ERP-0050) -----------------------------------------

def _itens_do_xml(db: Session, oc: OrdemCompra, entrada_xml_id: int) -> tuple[list[dict], dict]:
    """Lê a NF-e da fila de entradas (Fiscal) e casa os itens com a OC pelo produto amarrado ao fornecedor."""
    from app.modules.fiscal import importacao
    from app.modules.fiscal.apuracao_models import EntradaXml
    e = db.get(EntradaXml, entrada_xml_id)
    if e is None or e.filial_id != oc.filial_id:
        raise RegraNegocio("XML de entrada não encontrado na filial da OC")
    lido = importacao.ler_xml(db, e.xml.encode("utf-8"), 0, None)
    mov = lido["movimento"]
    if mov["parceiro_id"] != oc.fornecedor_id:
        raise RegraNegocio("O XML é de outro fornecedor")
    if lido["pendencias"]:
        raise RegraNegocio("XML com itens sem amarração de produto: amarre na fila de entradas do Fiscal")
    por_produto = {i.produto_id: i for i in oc.itens if i.produto_id}
    itens = []
    for it in mov["itens"]:
        oi = por_produto.get(it["produto_id"])
        if oi is None:
            raise RegraNegocio(f"Produto {it['produto_id']} do XML não está na OC {oc.numero}")
        itens.append({"oc_item_id": oi.id, "quantidade": Decimal(str(it["quantidade"])),
                      "preco_unitario": Decimal(str(it["preco_unitario"])),
                      "aliquota_ipi": Decimal(str(it["impostos"]["aliq_ipi"])),
                      "aliquota_icms": Decimal(str(it["impostos"]["aliq_icms"]))})
    cab = {"numero": mov["numero"], "serie": str(mov["serie"]), "chave": mov["chave_acesso"],
           "emissao": date.fromisoformat(mov["data_emissao"]), "valor_frete": Decimal(str(mov["valor_frete"])),
           "valor_total": Decimal(str(lido["valor_nota"]))}
    return itens, cab


def _exigir_xml_nao_escriturado_com_estoque(db: Session, chave: str) -> None:
    """Contraparte da trava do Fiscal: a NF-e já escriturada na fila de entradas com tipo que movimentou estoque ou
    financeiro não entra de novo pela OC."""
    from app.modules.fiscal.apuracao_models import EntradaXml
    from app.modules.movimentos.models import Movimento
    e = db.scalar(select(EntradaXml).where(EntradaXml.chave == chave, EntradaXml.estado == "ESCRITURADA"))
    mov = db.get(Movimento, e.movimento_id) if e is not None and e.movimento_id else None
    if mov is not None and mov.status != "CANCELADO" and (mov.tipo.efeito_estoque != "NENHUM"
                                                        or mov.tipo.efeito_financeiro != "NENHUM"):
        raise RegraNegocio(f"NF-e já escriturada no Fiscal (movimento {mov.numero}) com estoque/financeiro: cancele o "
                           "movimento antes de registrá-la na OC")


def registrar_nota(db: Session, oc: OrdemCompra, dados, usuario_id: int) -> NotaFornecedor:
    if oc.status in (OC_CANCELADA, OC_RECUSADA):
        raise RegraNegocio(f"OC {oc.status.lower()} não recebe nota")
    if oc.titulo_na_emissao:
        raise RegraNegocio("Esta OC gerou o título na emissão: a nota não passa pelas três vias (evita obrigação "
                           "em dobro)")
    if dados.entrada_xml_id:
        itens, cab = _itens_do_xml(db, oc, dados.entrada_xml_id)
        numero, serie, chave, emissao = cab["numero"], cab["serie"], cab["chave"], cab["emissao"]
        frete, informado = cab["valor_frete"], cab["valor_total"]
    else:
        if not dados.itens or dados.numero is None or dados.emissao is None:
            raise RegraNegocio("Informe número, emissão e itens da nota (ou o XML da fila de entradas)")
        itens = [i.model_dump() for i in dados.itens]
        numero, serie, chave, emissao = dados.numero, dados.serie, dados.chave, dados.emissao
        frete, informado = dados.valor_frete, dados.valor_total
    fornecedor = db.get(Parceiro, oc.fornecedor_id)
    if chave:
        if not chave_nfe_valida(chave):
            raise RegraNegocio("Chave de acesso inválida")
        if chave[6:20] != (fornecedor.cpf_cnpj or "").zfill(14):
            raise RegraNegocio("Chave de acesso não pertence ao CNPJ do fornecedor da OC")
        if int(chave[25:34]) != int(numero):
            raise RegraNegocio("Número da nota diferente do número contido na chave")
    if chave:
        _exigir_xml_nao_escriturado_com_estoque(db, chave)
    mesma = and_(NotaFornecedor.numero == numero, NotaFornecedor.serie == serie)
    dup = db.scalars(select(NotaFornecedor).where(
        NotaFornecedor.fornecedor_id == oc.fornecedor_id, NotaFornecedor.status != "CANCELADA",
        or_(mesma, NotaFornecedor.chave == chave) if chave else mesma)).first()
    if dup is not None:
        raise RegraNegocio(f"Nota {numero}/{serie} já registrada para este fornecedor (duplicidade)")
    itens_oc = {i.id: i for i in oc.itens}
    nota = NotaFornecedor(filial_id=oc.filial_id, ordem_id=oc.id, fornecedor_id=oc.fornecedor_id, numero=numero,
                          serie=serie, chave=chave, emissao=emissao, entrada_xml_id=dados.entrada_xml_id,
                          condicao_pagamento_id=dados.condicao_pagamento_id or oc.condicao_pagamento_id,
                          natureza_id=dados.natureza_id or oc.natureza_id, valor_frete=q(frete),
                          status="EM_CONFERENCIA")
    produtos = ipi = icms = ZERO
    for it in itens:
        oi = itens_oc.get(it["oc_item_id"])
        if oi is None:
            raise RegraNegocio(f"Item {it['oc_item_id']} não pertence à OC {oc.numero}")
        if it["quantidade"] <= 0 or it["preco_unitario"] < 0:
            raise RegraNegocio(f"Item {oi.item}: quantidade e preço inválidos")
        valor = q(it["quantidade"] * it["preco_unitario"])
        v_ipi = q(valor * Decimal(it.get("aliquota_ipi") or 0) / 100)
        v_icms = q(valor * Decimal(it.get("aliquota_icms") or 0) / 100)
        nota.itens.append(NotaItem(oc_item_id=oi.id, quantidade=it["quantidade"], preco_unitario=it["preco_unitario"],
                                   aliquota_ipi=it.get("aliquota_ipi") or 0, aliquota_icms=it.get("aliquota_icms") or 0,
                                   valor_total=valor, valor_ipi=v_ipi, valor_icms=v_icms))
        produtos, ipi, icms = produtos + valor, ipi + v_ipi, icms + v_icms
    nota.valor_produtos, nota.valor_ipi, nota.valor_icms = q(produtos), q(ipi), q(icms)
    nota.valor_total = q(produtos + ipi + frete)
    if informado is not None and abs(Decimal(informado) - nota.valor_total) > Decimal("0.05"):
        raise RegraNegocio(f"Total informado ({informado}) não fecha com itens + IPI + frete ({nota.valor_total})")
    db.add(nota)
    db.flush()
    conferir_nota(db, nota)
    base.evento(db, "NOTA", nota.id, "Registrada", f"NF {numero}/{serie} da OC {oc.numero}: {nota.valor_total} · "
                f"{nota.status}", filial_id=oc.filial_id, requisicao_id=oc.requisicao_id, usuario_id=usuario_id)
    return nota


def _faturado_pendente(db: Session, oc_item_id: int, exceto_nota: int) -> Decimal:
    """Quantidade em outras notas ainda não liberadas (para não faturar duas vezes o mesmo recebimento)."""
    return Decimal(db.scalar(select(func.coalesce(func.sum(NotaItem.quantidade), 0)).join(NotaFornecedor).where(
        NotaItem.oc_item_id == oc_item_id, NotaFornecedor.id != exceto_nota,
        NotaFornecedor.status.in_(("EM_CONFERENCIA", "DIVERGENTE", "CONFERIDA")))) or 0)


def conferir_nota(db: Session, nota: NotaFornecedor) -> NotaFornecedor:
    """Três vias por item: quantidade faturada × aceita no recebimento, preço × OC e alíquotas × OC."""
    if nota.status not in ("EM_CONFERENCIA", "DIVERGENTE", "CONFERIDA"):
        raise RegraNegocio(f"Nota {nota.status.lower()} não é reconferida")
    oc = db.get(OrdemCompra, nota.ordem_id)
    cat = _categoria(db, oc)
    tol_preco = (cat.tolerancia_preco if cat else ZERO) / 100
    abertas = list(db.scalars(select(Divergencia).where(Divergencia.nota_id == nota.id)))
    decididas = {(d.oc_item_id, d.tipo, d.campo): d for d in abertas if d.status == "RESOLVIDA"}
    for d in abertas:
        if d.status == "ABERTA":
            db.delete(d)
    db.flush()
    itens_oc = {i.id: i for i in oc.itens}
    achados = []
    for ni in nota.itens:
        oi = itens_oc[ni.oc_item_id]
        disponivel = oi.quantidade_aceita - oi.quantidade_faturada - _faturado_pendente(db, oi.id, nota.id)
        if ni.quantidade > disponivel:
            achados.append((oi, "QUANTIDADE", "Quantidade faturada", disponivel, ni.quantidade,
                            "Aguardar o recebimento aceito ou pedir nota com a quantidade recebida"))
        if abs(ni.preco_unitario - oi.preco_unitario) > q(oi.preco_unitario * tol_preco, 4):
            achados.append((oi, "PRECO", "Preço unitário", oi.preco_unitario, ni.preco_unitario,
                            "Pagar pelo preço do pedido e pedir nota complementar/devolução de valor"))
        if ni.aliquota_ipi != oi.aliquota_ipi:
            achados.append((oi, "TRIBUTO", "Alíquota IPI", oi.aliquota_ipi, ni.aliquota_ipi,
                            "Conferir classificação fiscal e pedir carta de correção/nota substituta"))
        if ni.aliquota_icms != oi.aliquota_icms:
            achados.append((oi, "TRIBUTO", "Alíquota ICMS", oi.aliquota_icms, ni.aliquota_icms,
                            "Conferir regra fiscal da operação (UF, CST) com o fornecedor"))
    pendentes = 0
    for oi, tipo, campo, v_oc, v_nf, tratamento in achados:
        anterior = decididas.get((oi.id, tipo, campo))
        if anterior is not None and anterior.valor_nf == v_nf and anterior.decisao == "ACEITAR":
            continue  # já aceita com o mesmo valor
        db.add(Divergencia(filial_id=nota.filial_id, ordem_id=oc.id, nota_id=nota.id, oc_item_id=oi.id, tipo=tipo,
                           campo=campo, valor_oc=v_oc, valor_nf=v_nf, diferenca=v_nf - v_oc,
                           tratamento_proposto=tratamento))
        pendentes += 1
    recusadas = [d for d in decididas.values() if d.decisao in ("RECUSAR", "DEVOLVER")]
    nota.status = "DIVERGENTE" if pendentes or recusadas else "CONFERIDA"
    db.flush()
    return nota


def decidir_divergencia(db: Session, d: Divergencia, decisao: str, observacao: str | None,
                        usuario_id: int) -> Divergencia:
    if d.status != "ABERTA":
        raise RegraNegocio("Divergência já resolvida")
    if decisao not in ("ACEITAR", "RECUSAR", "DEVOLVER", "COBRAR_FORNECEDOR"):
        raise RegraNegocio("Decisão inválida")
    if len((observacao or "").strip()) < 5:
        raise RegraNegocio("Registre a justificativa da decisão")
    if d.nota_id and d.tipo == "QUANTIDADE" and decisao == "ACEITAR":
        raise RegraNegocio("Não se aceita faturamento acima do recebido: aguarde o recebimento ou recuse a nota")
    d.decisao, d.status, d.observacao = decisao, "RESOLVIDA", observacao.strip()[:500]
    d.resolvida_por, d.resolvida_em = usuario_id, datetime.now()
    db.flush()
    if d.nota_id:
        nota = db.get(NotaFornecedor, d.nota_id)
        if nota.status in ("EM_CONFERENCIA", "DIVERGENTE", "CONFERIDA"):
            restantes = db.scalar(select(func.count()).select_from(Divergencia).where(
                Divergencia.nota_id == nota.id, Divergencia.status == "ABERTA"))
            recusada = db.scalar(select(func.count()).select_from(Divergencia).where(
                Divergencia.nota_id == nota.id, Divergencia.decisao.in_(("RECUSAR", "DEVOLVER"))))
            nota.status = "DIVERGENTE" if restantes or recusada else "CONFERIDA"
    oc = db.get(OrdemCompra, d.ordem_id)
    base.evento(db, "NOTA" if d.nota_id else "RECEBIMENTO", d.nota_id or d.recebimento_id, f"Divergência {decisao}",
                f"{d.tipo}/{d.campo}: OC {d.valor_oc} × {d.valor_nf} · {observacao}", filial_id=d.filial_id,
                requisicao_id=oc.requisicao_id, usuario_id=usuario_id)
    db.flush()
    return d


def liberar_nota(db: Session, nota: NotaFornecedor, usuario_id: int) -> NotaFornecedor:
    """Nota conferida vira título a pagar (em reais) e soma na dimensão faturada da OC."""
    if nota.status == "DIVERGENTE":
        raise RegraNegocio("Nota com divergência aberta ou recusada: resolva antes de liberar")
    if nota.status != "CONFERIDA":
        raise RegraNegocio(f"Nota {nota.status.lower()} não pode ser liberada")
    conferir_nota(db, nota)
    if nota.status != "CONFERIDA":
        raise RegraNegocio("A reconferência encontrou divergência nova: resolva antes de liberar")
    oc = db.get(OrdemCompra, nota.ordem_id)
    cond = db.get(CondicaoPagamento, nota.condicao_pagamento_id) if nota.condicao_pagamento_id else None
    if cond is None:
        raise RegraNegocio("Informe a condição de pagamento da nota")
    base.validar_fornecedor(db, nota.fornecedor_id, base.coligada_de(db, nota.filial_id))
    itens_oc = {i.id: i for i in oc.itens}
    for ni in nota.itens:
        itens_oc[ni.oc_item_id].quantidade_faturada += ni.quantidade
    # divergência de preço aceita paga a nota; a decisão "cobrar fornecedor" fica registrada para o abatimento
    total = q(nota.valor_total * oc.taxa_cambio)
    from app.modules.compras import compartilhada  # compra compartilhada: o título é rateado por filial
    partes = compartilhada.partes_da_nota(db, oc, nota, total) or [(nota.filial_id, total)]
    for filial_id, valor in partes:
        if valor <= 0:
            continue
        numero = str(nota.numero)
        if len(partes) > 1:  # o número do título é único por parceiro: a parte da filial leva o código dela
            from app.modules.core.models import Filial
            numero = f"{nota.numero}-{db.get(Filial, filial_id).codigo}"[:20]
        titulos = financeiro.gerar_titulos(
            db, filial_id=filial_id, tipo="PAGAR", prefixo="NFC", numero=numero,
            parceiro_id=nota.fornecedor_id, natureza_id=nota.natureza_id, emissao=nota.emissao, total=valor,
            vencimentos=cond.vencimentos(nota.emissao), origem=ORIGEM_NOTA, origem_id=nota.id,
            historico=f"NF {nota.numero}/{nota.serie} · OC {oc.numero} (três vias)"
                      + (" · rateio da compra compartilhada" if len(partes) > 1 else ""))
        if len(partes) > 1:
            compartilhada.registrar_rateio(db, oc, nota, filial_id, valor, total, titulos)
    nota.status, nota.liberada_em, nota.liberada_por = "LIBERADA", datetime.now(), usuario_id
    base.evento(db, "NOTA", nota.id, "Liberada", f"Título a pagar {total} gerado", filial_id=nota.filial_id,
                requisicao_id=oc.requisicao_id, usuario_id=usuario_id)
    db.flush()
    return nota


def cancelar_nota(db: Session, nota: NotaFornecedor, motivo: str, usuario_id: int) -> NotaFornecedor:
    if nota.status == "CANCELADA":
        raise RegraNegocio("Nota já cancelada")
    if len((motivo or "").strip()) < 5:
        raise RegraNegocio("Informe o motivo do cancelamento")
    oc = db.get(OrdemCompra, nota.ordem_id)
    if nota.status == "LIBERADA":
        titulos = financeiro.titulos_da_origem(db, ORIGEM_NOTA, nota.id)
        if any(t.valor_baixado for t in titulos):
            raise RegraNegocio("Título da nota já tem baixa: estorne antes de cancelar")
        financeiro.cancelar_titulos_da_origem(db, ORIGEM_NOTA, nota.id)
        itens_oc = {i.id: i for i in oc.itens}
        for ni in nota.itens:
            itens_oc[ni.oc_item_id].quantidade_faturada -= ni.quantidade
    for d in db.scalars(select(Divergencia).where(Divergencia.nota_id == nota.id, Divergencia.status == "ABERTA")):
        d.status, d.decisao, d.observacao = "RESOLVIDA", "RECUSAR", f"Nota cancelada: {motivo}"[:500]
    nota.status, nota.motivo_cancelamento = "CANCELADA", motivo[:255]
    base.evento(db, "NOTA", nota.id, "Cancelada", motivo, filial_id=nota.filial_id, requisicao_id=oc.requisicao_id,
                usuario_id=usuario_id)
    db.flush()
    return nota


def decidir_divergencia_recebimento_aberta(db: Session, oc_id: int) -> int:
    return db.scalar(select(func.count()).select_from(Divergencia).where(
        Divergencia.ordem_id == oc_id, Divergencia.status == "ABERTA")) or 0


# ---- Devolução ao fornecedor (ERP-0051) ----------------------------------------------

def _devolvido(db: Session, recebimento_item_id: int, exceto: int | None = None) -> Decimal:
    stmt = select(func.coalesce(func.sum(DevolucaoItem.quantidade), 0)).join(Devolucao).where(
        DevolucaoItem.recebimento_item_id == recebimento_item_id, Devolucao.status != "CANCELADA")
    if exceto:
        stmt = stmt.where(Devolucao.id != exceto)
    return Decimal(db.scalar(stmt) or 0)


def solicitar_devolucao(db: Session, rec: Recebimento, dados, usuario_id: int) -> Devolucao:
    if rec.status != "ACEITO":
        raise RegraNegocio("Só se devolve mercadoria de recebimento aceito")
    oc = db.get(OrdemCompra, rec.ordem_id)
    itens_rec = {i.id: i for i in rec.itens}
    itens_oc = {i.id: i for i in oc.itens}
    if not dados.itens:
        raise RegraNegocio("Informe os itens da devolução")
    dev = Devolucao(filial_id=rec.filial_id, numero=proximo_numero(db, rec.filial_id, "DEVC"),
                    fornecedor_id=oc.fornecedor_id, ordem_id=oc.id, recebimento_id=rec.id,
                    local_id=dados.local_id or rec.local_id, motivo=dados.motivo, tratamento=dados.tratamento,
                    solicitante_id=usuario_id, status="SOLICITADA")
    credito = ZERO
    for it in dados.itens:
        ri = itens_rec.get(it.recebimento_item_id)
        if ri is None:
            raise RegraNegocio("Item não pertence ao recebimento")
        oi = itens_oc[ri.oc_item_id]
        saldo = ri.quantidade_aceita - _devolvido(db, ri.id)
        if it.quantidade <= 0 or it.quantidade > saldo:
            raise RegraNegocio(f"Item {oi.item}: devolução de {q(it.quantidade, 4).normalize()} acima do aceito e "
                               f"não devolvido ({saldo.normalize()})")
        unit = q(oi.preco_unitario * (1 + oi.aliquota_ipi / 100) * oc.taxa_cambio, 4)
        valor = q(it.quantidade * unit)
        dev.itens.append(DevolucaoItem(recebimento_item_id=ri.id, produto_id=oi.produto_id, lote=it.lote or ri.lote,
                                       quantidade=it.quantidade, valor_unitario=unit, valor=valor,
                                       motivo=it.motivo or dados.motivo))
        credito += valor
    dev.credito_esperado = q(credito)
    db.add(dev)
    db.flush()
    base.evento(db, "DEVOLUCAO", dev.id, "Solicitada", f"Devolução {dev.numero} ({dados.tratamento}): {dados.motivo}",
                filial_id=dev.filial_id, requisicao_id=oc.requisicao_id, usuario_id=usuario_id)
    return dev


def inspecionar_devolucao(db: Session, dev: Devolucao, procedente: bool, resultado: str, usuario) -> Devolucao:
    if dev.status != "SOLICITADA":
        raise RegraNegocio("Só devolução solicitada passa pela inspeção")
    if usuario.id == dev.solicitante_id:  # vale também para o administrador
        raise RegraNegocio("A inspeção deve ser feita por quem não solicitou a devolução")
    if len((resultado or "").strip()) < 5:
        raise RegraNegocio("Registre o resultado da inspeção")
    dev.inspecao_resultado, dev.inspecionado_por, dev.inspecionado_em = resultado[:500], usuario.id, datetime.now()
    dev.status = "INSPECIONADA" if procedente else "CANCELADA"
    if not procedente:
        dev.motivo_cancelamento = f"Inspeção improcedente: {resultado}"[:255]
    base.evento(db, "DEVOLUCAO", dev.id, "Inspecionada", ("Procedente: " if procedente else "Improcedente: ")
                + resultado, filial_id=dev.filial_id, usuario_id=usuario.id)
    db.flush()
    return dev


def autorizar_devolucao(db: Session, dev: Devolucao, autorizacao: str, usuario_id: int) -> Devolucao:
    if dev.status != "INSPECIONADA":
        raise RegraNegocio("A devolução precisa da inspeção antes da autorização do fornecedor")
    if len((autorizacao or "").strip()) < 3:
        raise RegraNegocio("Informe o número da autorização (RMA) do fornecedor")
    dev.autorizacao_fornecedor, dev.status = autorizacao.strip()[:40], "AUTORIZADA"
    base.evento(db, "DEVOLUCAO", dev.id, "Autorizada", f"RMA {dev.autorizacao_fornecedor}", filial_id=dev.filial_id,
                usuario_id=usuario_id)
    db.flush()
    if dev.tratamento == "REPOSICAO":  # V10 CPR-05: tarefa com prazo e aviso do impacto
        from app.modules.compras import devolucao_v10
        oc = db.get(OrdemCompra, dev.ordem_id)
        devolucao_v10.avisar_reposicao(db, dev, oc, {i.id: i for i in oc.itens},
                                       {i.id: i for i in db.get(Recebimento, dev.recebimento_id).itens})
    return dev


def expedir_devolucao(db: Session, dev: Devolucao, documento: str, data: date | None, usuario_id: int) -> Devolucao:
    """Saída do estoque pelo custo de entrada e, conforme o tratamento, crédito a receber ou reposição na OC."""
    from app.modules.estoque import service as estoque
    if dev.status != "AUTORIZADA":
        raise RegraNegocio("Só devolução autorizada pelo fornecedor é expedida")
    if len((documento or "").strip()) < 1:
        raise RegraNegocio("Informe o documento fiscal de retorno (NF de devolução)")
    data = data or date.today()
    oc = db.get(OrdemCompra, dev.ordem_id)
    rec = db.get(Recebimento, dev.recebimento_id)
    itens_rec = {i.id: i for i in rec.itens}
    itens_oc = {i.id: i for i in oc.itens}
    for di in dev.itens:
        ri = itens_rec[di.recebimento_item_id]
        oi = itens_oc[ri.oc_item_id]
        if ri.estoque_lancado:
            produto = db.get(Produto, oi.produto_id)
            estoque.saida(db, produto=produto, local_id=dev.local_id or rec.local_id, data=data,
                          quantidade=di.quantidade, custo_unitario=ri.custo_unitario,
                          historico=f"Devolução {dev.numero} ao fornecedor · OC {oc.numero} · RMA "
                                    f"{dev.autorizacao_fornecedor}")
        oi.quantidade_devolvida += di.quantidade
        if dev.tratamento == "REPOSICAO":
            oi.quantidade_aceita -= di.quantidade  # volta ao saldo pendente: o fornecedor repõe
    if dev.tratamento == "REPOSICAO":
        if oc.status in (OC_RECEBIDA, OC_ENCERRADA):
            oc.status = OC_PARCIAL
        atualizar_status(oc)
    else:
        financeiro.gerar_titulos(
            db, filial_id=dev.filial_id, tipo="RECEBER", prefixo="DVC", numero=str(dev.numero),
            parceiro_id=dev.fornecedor_id, natureza_id=None, emissao=data, total=dev.credito_esperado,
            vencimentos=[data], origem=ORIGEM_DEVOLUCAO, origem_id=dev.id,
            historico=f"Crédito da devolução {dev.numero} · OC {oc.numero} · NF {documento}"[:200])
    dev.documento_fiscal_retorno, dev.data_expedicao, dev.status = documento.strip()[:44], data, "EXPEDIDA"
    base.evento(db, "DEVOLUCAO", dev.id, "Expedida", f"NF retorno {documento}; "
                + ("reposição na OC" if dev.tratamento == "REPOSICAO" else f"crédito {dev.credito_esperado}"),
                filial_id=dev.filial_id, requisicao_id=oc.requisicao_id, usuario_id=usuario_id)
    db.flush()
    return dev


def cancelar_devolucao(db: Session, dev: Devolucao, motivo: str, usuario_id: int) -> Devolucao:
    if dev.status in ("EXPEDIDA", "CANCELADA"):
        raise RegraNegocio(f"Devolução {dev.status.lower()} não pode ser cancelada")
    if len((motivo or "").strip()) < 5:
        raise RegraNegocio("Informe o motivo do cancelamento")
    dev.status, dev.motivo_cancelamento = "CANCELADA", motivo[:255]
    base.evento(db, "DEVOLUCAO", dev.id, "Cancelada", motivo, filial_id=dev.filial_id, usuario_id=usuario_id)
    db.flush()
    return dev

