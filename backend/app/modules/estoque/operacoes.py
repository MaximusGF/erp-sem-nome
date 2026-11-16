"""Documentos operacionais do estoque: entrada/armazenagem (ERP-0065), requisição de consumo (ERP-0066),
conferência física cega (ERP-0069), separação (ERP-0071), packing/expedição (ERP-0072) e transferência entre
filiais com trânsito. Funções sem commit.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Produto
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero, proximo_numero_coligada
from app.modules.estoque import nucleo, wms
from app.modules.estoque import service as estoque
from app.modules.estoque.models import LocalEstoque
from app.modules.estoque.models_wms import (
    Conferencia, ConferenciaContagem, ConferenciaItem, EntradaLinha, EntradaMaterial, Expedicao, ExpedicaoVolume,
    Inspecao, Ensaio, Lote, OcorrenciaExpedicao, PlanoInspecao, Posicao, RequisicaoConsumo, RequisicaoLinha,
    Reserva, Separacao, SeparacaoLinha, Transferencia, TransferenciaItem, VolumeItem,
)

evento = nucleo.evento


# ==== Entrada de materiais: pré-recebimento e armazenagem (ERP-0065) ===================

def _recebimento_compras(db: Session, recebimento_id: int, filial_id: int):
    from app.modules.compras.models import OrdemCompra
    from app.modules.compras.models_p2p import OrdemCompraItem, Recebimento
    rec = db.get(Recebimento, recebimento_id)
    if rec is None or rec.filial_id != filial_id:
        raise RegraNegocio("Recebimento de compras não encontrado na filial")
    if rec.status != "ACEITO":
        raise RegraNegocio("Só recebimento aceito em Compras é armazenado (o aceite lança o estoque uma vez)")
    oc = db.get(OrdemCompra, rec.ordem_id)
    itens = {}
    for ri in rec.itens:
        oi = db.get(OrdemCompraItem, ri.oc_item_id)
        if ri.estoque_lancado and oi.produto_id:
            itens[ri.id] = {"produto_id": oi.produto_id, "quantidade": ri.quantidade_aceita,
                            "custo": ri.custo_unitario or ZERO, "lote": ri.lote}
    return rec, oc, itens


def salvar_entrada(db: Session, filial: Filial, dados, usuario_id: int,
                   ent: EntradaMaterial | None = None) -> EntradaMaterial:
    if ent is not None and ent.status != "RASCUNHO":
        raise RegraNegocio(f"Entrada {ent.status.lower()} não pode ser alterada")
    coligada_id = filial.coligada_id
    compra = dados.tipo_entrada == "RECEBIMENTO_COMPRA"
    linhas_in = list(dados.linhas)
    if compra:
        if not dados.recebimento_id:
            raise RegraNegocio("Informe o recebimento de compras a armazenar")
        rec, oc, itens_rec = _recebimento_compras(db, dados.recebimento_id, filial.id)
        outra = select(EntradaMaterial.id).where(EntradaMaterial.recebimento_id == rec.id,
                                                 EntradaMaterial.status.not_in(("CANCELADA", "ESTORNADA")))
        if ent is not None:
            outra = outra.where(EntradaMaterial.id != ent.id)
        if db.scalar(outra):
            raise RegraNegocio(f"Recebimento {rec.numero} já tem armazenagem: o estoque não entra duas vezes")
        if not itens_rec:
            raise RegraNegocio("Recebimento sem itens de estoque aceitos")
        if not linhas_in:
            from app.modules.estoque.schemas_wms import EntradaLinhaIn
            linhas_in = [EntradaLinhaIn(produto_id=i["produto_id"], quantidade=i["quantidade"],
                                        custo_unitario=i["custo"], lote=i["lote"], recebimento_item_id=rid)
                         for rid, i in itens_rec.items()]
        por_item: dict[int, Decimal] = {}
        for n, l in enumerate(linhas_in, start=1):
            ri = itens_rec.get(l.recebimento_item_id)
            if ri is None or ri["produto_id"] != l.produto_id:
                raise RegraNegocio(f"Linha {n}: item não pertence ao recebimento {rec.numero}")
            por_item[l.recebimento_item_id] = por_item.get(l.recebimento_item_id, ZERO) + l.quantidade
        for rid, i in itens_rec.items():
            if por_item.get(rid, ZERO) != i["quantidade"]:
                raise RegraNegocio(f"Quantidade armazenada do produto {i['produto_id']} difere da aceita no "
                                   f"recebimento ({q(i['quantidade'], 4).normalize()})")
        local_id, fornecedor_id = rec.local_id, oc.fornecedor_id
        documento = f"Recebimento {rec.numero} OC {oc.numero}" + (f" NF {rec.nota_fiscal}" if rec.nota_fiscal else "")
    else:
        if dados.recebimento_id:
            raise RegraNegocio("Recebimento de compras só na entrada do tipo RECEBIMENTO_COMPRA")
        if not dados.local_id:
            raise RegraNegocio("Informe o local de destino")
        if not linhas_in:
            raise RegraNegocio("Informe as linhas de entrada")
        local_id = wms.local_valido(db, dados.local_id, [filial.id]).id
        fornecedor_id = wms.parceiro_valido(db, dados.fornecedor_id, coligada_id, "Fornecedor")
        documento = dados.documento_origem
        if not (documento or "").strip():
            raise RegraNegocio("Informe o documento de origem da entrada")
    if ent is None:
        ent = EntradaMaterial(filial_id=filial.id, numero=proximo_numero(db, filial.id, "EST-ENT"),
                              status="RASCUNHO", usuario_id=usuario_id)
        db.add(ent)
    ent.tipo_entrada, ent.recebimento_id = dados.tipo_entrada, dados.recebimento_id if compra else None
    ent.fornecedor_id, ent.documento_origem = fornecedor_id, (documento or "")[:60]
    ent.data, ent.local_id = dados.data or date.today(), local_id
    ent.anexos, ent.observacao = dados.anexos, dados.observacao
    ent.linhas.clear()
    db.flush()
    for n, l in enumerate(linhas_in, start=1):
        rotulo = f"Linha {n}: "
        produto = wms.produto_valido(db, l.produto_id, coligada_id, rotulo)
        c = nucleo.controles(db, produto.id)
        if not compra and l.custo_unitario <= 0:
            raise RegraNegocio(f"{rotulo}informe o custo de aquisição")
        lote = (l.lote or "").strip().upper() or None
        if c.controla_lote and not lote:
            raise RegraNegocio(f"{rotulo}produto {produto.codigo} controla lote: informe o lote")
        if c.controla_validade and not l.data_validade:
            raise RegraNegocio(f"{rotulo}produto {produto.codigo} controla validade: informe a validade")
        if l.data_validade and l.data_validade < ent.data:
            raise RegraNegocio(f"{rotulo}lote com validade vencida não é recebido")
        series = wms.normalizar_series(l.series)
        wms.exigir_series(db, produto, l.quantidade, series, rotulo)
        wms.endereco_do_local(db, l.endereco_id, local_id)
        ent.linhas.append(EntradaLinha(produto_id=produto.id, recebimento_item_id=l.recebimento_item_id,
                                       quantidade=l.quantidade, custo_unitario=q(l.custo_unitario, 4), lote=lote,
                                       data_fabricacao=l.data_fabricacao, data_validade=l.data_validade,
                                       series="\n".join(series) or None, endereco_id=l.endereco_id))
    db.flush()
    evento(db, "ENTRADA", ent.id, "Salva", f"Entrada {ent.numero} ({ent.tipo_entrada})", filial_id=filial.id,
           usuario_id=usuario_id)
    return ent


def conferir_entrada(db: Session, ent: EntradaMaterial, usuario_id: int) -> EntradaMaterial:
    """Pré-recebimento: compras já foi conferida no recebimento; as demais abrem a conferência física cega."""
    if ent.status != "RASCUNHO":
        raise RegraNegocio(f"Entrada {ent.status.lower()} não vai para conferência")
    if ent.tipo_entrada == "RECEBIMENTO_COMPRA":
        ent.status = "CONFERIDA"
        evento(db, "ENTRADA", ent.id, "Conferida", "Conferência física feita no recebimento de compras",
               filial_id=ent.filial_id, usuario_id=usuario_id)
    else:
        conf = abrir_conferencia(db, ent.filial_id, "ENTRADA", ent.id, f"Entrada {ent.numero}",
                                 [(l.id, l.produto_id, l.quantidade, l.lote) for l in ent.linhas])
        ent.conferencia_id, ent.status = conf.id, "EM_CONFERENCIA"
        evento(db, "ENTRADA", ent.id, "Em conferência", f"Conferência {conf.numero} aberta",
               filial_id=ent.filial_id, usuario_id=usuario_id)
    db.flush()
    return ent


def _abrir_inspecao(db: Session, ent: EntradaMaterial, lote: Lote, quantidade: Decimal, plano_id: int | None):
    plano = db.get(PlanoInspecao, plano_id) if plano_id else None
    amostra = q(quantidade * (plano.amostra_percentual if plano else Decimal(10)) / 100, 4) or quantidade
    insp = Inspecao(filial_id=ent.filial_id, numero=proximo_numero(db, ent.filial_id, "EST-INSP"),
                    plano_id=plano.id if plano else None, lote_id=lote.id, entrada_id=ent.id,
                    recebimento_ref=ent.documento_origem, quantidade_lote=quantidade, amostra=amostra,
                    status="PENDENTE")
    if plano:
        for c in plano.criterios:
            insp.ensaios.append(Ensaio(criterio=c.criterio, minimo=c.minimo, maximo=c.maximo))
    db.add(insp)
    db.flush()
    evento(db, "INSPECAO", insp.id, "Aberta", f"Lote {lote.numero} em quarentena aguardando inspeção",
           filial_id=ent.filial_id)
    return insp


def armazenar(db: Session, ent: EntradaMaterial, usuario_id: int) -> EntradaMaterial:
    """Efetiva a entrada: kardex (exceto compras, já lançado no aceite), lote, quarentena, série e endereço."""
    if ent.status == "ARMAZENADA":
        raise RegraNegocio("Entrada já armazenada: o estoque não é lançado duas vezes")
    if ent.status != "CONFERIDA":
        raise RegraNegocio("Conclua a conferência antes da armazenagem")
    coligada_id = wms.coligada_da_filial(db, ent.filial_id)
    compra = ent.tipo_entrada == "RECEBIMENTO_COMPRA"
    if compra:
        _recebimento_compras(db, ent.recebimento_id, ent.filial_id)  # revalida: aceito e não estornado
    for l in ent.linhas:
        if l.quantidade <= 0:
            continue
        produto = db.get(Produto, l.produto_id)
        c = nucleo.controles(db, produto.id)
        doc = ("ENTRADA", ent.id, l.id, f"Entrada {ent.numero} {ent.documento_origem or ''}".strip())
        if not compra:
            estoque.entrada(db, produto=produto, local_id=ent.local_id, data=ent.data, quantidade=l.quantidade,
                            custo_unitario=l.custo_unitario, historico=f"Entrada {ent.numero} ({ent.tipo_entrada})"
                            f" {ent.documento_origem or ''}")
        lote = None
        if l.lote:
            lote = wms.obter_ou_criar_lote(db, coligada_id, produto.id, l.lote, validade=l.data_validade,
                                           fabricacao=l.data_fabricacao, fornecedor_id=ent.fornecedor_id,
                                           nf=(ent.documento_origem or "")[-20:] or None,
                                           recebimento_id=ent.recebimento_id, documento=ent.documento_origem)
            l.lote_id = lote.id
        quarentena = bool(c.exige_inspecao and lote is not None)
        if quarentena and lote.status == "LIBERADO":
            lote.status, lote.controle_qualidade = "QUARENTENA", True
            lote.motivo_bloqueio = f"Inspeção de recebimento da entrada {ent.numero}"
            _abrir_inspecao(db, ent, lote, l.quantidade, c.plano_inspecao_id)
        endereco = wms.endereco_do_local(db, l.endereco_id, ent.local_id)
        if endereco is None:
            endereco = nucleo.sugerir_endereco(db, ent.local_id, produto.id, l.quantidade, quarentena)
            l.endereco_id = endereco.id if endereco else None
        else:
            nucleo.validar_capacidade(db, endereco, produto.id, l.quantidade)
        if lote is not None or endereco is not None:
            nucleo.adicionar(db, produto.id, ent.local_id, l.quantidade, endereco_id=l.endereco_id,
                             lote_id=l.lote_id, documento=doc, parceiro_id=ent.fornecedor_id)
        series = wms.normalizar_series(l.series)
        if series:
            wms.registrar_series(db, coligada_id, produto.id, series, lote_id=l.lote_id,
                                 fornecedor_id=ent.fornecedor_id, nf=(ent.documento_origem or "")[-20:] or None,
                                 local_id=ent.local_id, endereco_id=l.endereco_id, documento=doc[3])
    ent.status, ent.armazenada_em = "ARMAZENADA", datetime.now()
    evento(db, "ENTRADA", ent.id, "Armazenada", f"Entrada {ent.numero} armazenada", filial_id=ent.filial_id,
           usuario_id=usuario_id)
    db.flush()
    return ent


def cancelar_entrada(db: Session, ent: EntradaMaterial, motivo: str, usuario_id: int) -> EntradaMaterial:
    if ent.status not in ("RASCUNHO", "EM_CONFERENCIA", "CONFERIDA"):
        raise RegraNegocio(f"Entrada {ent.status.lower()} não pode ser cancelada")
    if ent.conferencia_id:
        conf = db.get(Conferencia, ent.conferencia_id)
        if conf.status == "EM_CONFERENCIA":
            conf.status = "CANCELADA"
    ent.status, ent.observacao = "CANCELADA", f"Cancelada: {motivo}"[:500]
    evento(db, "ENTRADA", ent.id, "Cancelada", motivo, filial_id=ent.filial_id, usuario_id=usuario_id)
    db.flush()
    return ent


def estornar_entrada(db: Session, ent: EntradaMaterial, motivo: str, usuario_id: int) -> EntradaMaterial:
    if ent.status != "ARMAZENADA":
        raise RegraNegocio("Só entrada armazenada pode ser estornada")
    if ent.tipo_entrada == "RECEBIMENTO_COMPRA":
        raise RegraNegocio("Entrada de compras é estornada pelo recebimento em Compras")
    for l in ent.linhas:
        if l.quantidade <= 0:
            continue
        produto = db.get(Produto, l.produto_id)
        estoque.baixar(db, produto=produto, local_id=ent.local_id, data=date.today(), quantidade=l.quantidade,
                       custo_unitario=l.custo_unitario, estorno=True, lote_id=l.lote_id, endereco_id=l.endereco_id,
                       exata=True, historico=f"Estorno da entrada {ent.numero}",
                       documento=("ESTORNO_ENTRADA", ent.id, l.id, f"Estorno da entrada {ent.numero}"))
        series = wms.normalizar_series(l.series)
        if series:
            wms.baixar_series(db, produto.id, series, situacao="BAIXADO", evento_="ESTORNO",
                              documento=f"Estorno da entrada {ent.numero}")
    ent.status, ent.observacao = "ESTORNADA", f"Estornada: {motivo}"[:500]
    evento(db, "ENTRADA", ent.id, "Estornada", motivo, filial_id=ent.filial_id, usuario_id=usuario_id)
    db.flush()
    return ent


def recebimentos_pendentes(db: Session, filiais: list[int]) -> list[dict]:
    """Recebimentos aceitos em Compras ainda sem armazenagem (fila do pré-recebimento → armazenagem)."""
    from app.modules.compras.models import OrdemCompra
    from app.modules.compras.models_p2p import Recebimento
    feitos = set(db.scalars(select(EntradaMaterial.recebimento_id).where(
        EntradaMaterial.recebimento_id.is_not(None), EntradaMaterial.status.not_in(("CANCELADA", "ESTORNADA")))))
    saida = []
    for rec in db.scalars(select(Recebimento).where(Recebimento.filial_id.in_(filiais), Recebimento.status == "ACEITO")
                          .order_by(Recebimento.id.desc()).limit(200)):
        if rec.id in feitos or not any(i.estoque_lancado for i in rec.itens):
            continue
        oc = db.get(OrdemCompra, rec.ordem_id)
        saida.append({"id": rec.id, "numero": rec.numero, "ordem": oc.numero, "nota_fiscal": rec.nota_fiscal,
                      "data": rec.data_conferencia, "local_id": rec.local_id, "fornecedor_id": oc.fornecedor_id,
                      "itens": sum(1 for i in rec.itens if i.estoque_lancado)})
    return saida


# ==== Requisição de consumo interno (ERP-0066) ==========================================

def salvar_requisicao(db: Session, filial: Filial, dados, usuario_id: int,
                      req: RequisicaoConsumo | None = None) -> RequisicaoConsumo:
    if req is not None and req.status != "RASCUNHO":
        raise RegraNegocio(f"Requisição {req.status.lower()} não pode ser alterada")
    coligada_id = filial.coligada_id
    local = wms.local_valido(db, dados.local_id, [filial.id])
    conta = wms.validar_conta(db, dados.conta_despesa_id, coligada_id, "consumo")
    if dados.centro_custo_id:
        from app.modules.contabil.models import CentroCusto
        cc = db.get(CentroCusto, dados.centro_custo_id)
        if cc is None or cc.coligada_id != coligada_id or not cc.ativo:
            raise RegraNegocio("Centro de custo não encontrado ou inativo")
    if req is None:
        req = RequisicaoConsumo(filial_id=filial.id, numero=proximo_numero(db, filial.id, "EST-REQ"),
                                solicitante_id=usuario_id, status="RASCUNHO")
        db.add(req)
    req.data, req.destino, req.local_id = dados.data or date.today(), dados.destino, local.id
    req.centro_custo_id, req.conta_despesa_id = dados.centro_custo_id, conta
    req.responsavel_retirada, req.ordem_producao = dados.responsavel_retirada, dados.ordem_producao
    req.linhas.clear()
    db.flush()
    for n, l in enumerate(dados.linhas, start=1):
        produto = wms.produto_valido(db, l.produto_id, coligada_id, f"Linha {n}: ")
        if l.lote_id is not None:
            lote = db.get(Lote, l.lote_id)
            if lote is None or lote.produto_id != produto.id:
                raise RegraNegocio(f"Linha {n}: lote não é do produto")
        req.linhas.append(RequisicaoLinha(produto_id=produto.id, quantidade=l.quantidade, lote_id=l.lote_id))
    db.flush()
    evento(db, "REQ_CONSUMO", req.id, "Salva", f"Requisição {req.numero} para {req.destino}", filial_id=filial.id,
           usuario_id=usuario_id)
    return req


def aprovar_requisicao(db: Session, req: RequisicaoConsumo, usuario_id: int) -> RequisicaoConsumo:
    """Aprovação segregada que reserva o saldo (a requisição não consome o que outro documento reservou)."""
    if req.status != "RASCUNHO":
        raise RegraNegocio(f"Requisição {req.status.lower()} não pode ser aprovada")
    if req.solicitante_id == usuario_id:
        raise RegraNegocio("A requisição deve ser aprovada por outro usuário (segregação de funções)")
    from app.modules.estoque.schemas_wms import ReservaIn, ReservaItemIn
    dados = ReservaIn(origem_tipo="MANUAL", local_id=req.local_id, documento_ref=f"Requisição de consumo {req.numero}",
                      liberacao_automatica=False,
                      itens=[ReservaItemIn(produto_id=l.produto_id, quantidade=l.quantidade, lote_id=l.lote_id)
                             for l in req.linhas])
    r = wms.criar_reserva(db, db.get(Filial, req.filial_id), dados, usuario_id, origem_tipo="REQUISICAO_CONSUMO",
                          documento_id=req.id)
    req.reserva_id, req.aprovador_id, req.status = r.id, usuario_id, "APROVADA"
    evento(db, "REQ_CONSUMO", req.id, "Aprovada", f"Saldo reservado (reserva {r.numero})", filial_id=req.filial_id,
           usuario_id=usuario_id)
    db.flush()
    return req


def atender_requisicao(db: Session, req: RequisicaoConsumo, responsavel: str, usuario_id: int) -> RequisicaoConsumo:
    if req.status != "APROVADA":
        raise RegraNegocio("Só requisição aprovada é atendida")
    coligada_id = wms.coligada_da_filial(db, req.filial_id)
    param = nucleo.parametros(db, coligada_id)
    total = ZERO
    for l in req.linhas:
        produto = db.get(Produto, l.produto_id)
        k = estoque.baixar(db, produto=produto, local_id=req.local_id, data=date.today(), quantidade=l.quantidade,
                           historico=f"Requisição de consumo {req.numero} — {req.destino}",
                           reservas={req.reserva_id} if req.reserva_id else None, lote_id=l.lote_id,
                           documento=("REQ_CONSUMO", req.id, l.id, f"Requisição {req.numero} {req.destino}"))
        l.custo_unitario, l.valor = k.custo_unitario, k.valor
        total += k.valor
    req.valor_total, req.responsavel_retirada = q(total), responsavel
    req.status, req.atendida_em = "ATENDIDA", datetime.now()
    contabilizado = wms.contabilizar(db, filial_id=req.filial_id, data=date.today(),
                                     historico=f"Consumo interno — requisição {req.numero} ({req.destino})",
                                     debito=req.conta_despesa_id or param.conta_consumo_id,
                                     credito=param.conta_estoque_id, valor=total, origem="EST_REQUISICAO",
                                     origem_id=req.id, centro_custo_debito=req.centro_custo_id)
    evento(db, "REQ_CONSUMO", req.id, "Atendida", f"Retirado por {responsavel}; valor {q(total)}"
           + ("; contabilizado" if contabilizado else ""), filial_id=req.filial_id, usuario_id=usuario_id)
    db.flush()
    return req


def cancelar_requisicao(db: Session, req: RequisicaoConsumo, motivo: str, usuario_id: int) -> RequisicaoConsumo:
    if req.status not in ("RASCUNHO", "APROVADA"):
        raise RegraNegocio(f"Requisição {req.status.lower()} não pode ser cancelada")
    if req.reserva_id:
        r = db.get(Reserva, req.reserva_id)
        if r.status == "ATIVA":
            wms.liberar_reserva(db, r, f"Requisição {req.numero} cancelada", usuario_id)
    req.status, req.motivo = "CANCELADA", motivo
    evento(db, "REQ_CONSUMO", req.id, "Cancelada", motivo, filial_id=req.filial_id, usuario_id=usuario_id)
    db.flush()
    return req


def estornar_requisicao(db: Session, req: RequisicaoConsumo, motivo: str, usuario_id: int) -> RequisicaoConsumo:
    from app.modules.contabil import service as contabil
    if req.status != "ATENDIDA":
        raise RegraNegocio("Só requisição atendida pode ser estornada")
    for l in req.linhas:
        produto = db.get(Produto, l.produto_id)
        estoque.entrada(db, produto=produto, local_id=req.local_id, data=date.today(), quantidade=l.quantidade,
                        custo_unitario=l.custo_unitario, historico=f"Estorno da requisição {req.numero}",
                        estorno=True)
    nucleo.restaurar(db, "REQ_CONSUMO", req.id)
    contabil.estornar_origem(db, "EST_REQUISICAO", req.id, date.today())
    req.status, req.motivo = "ESTORNADA", motivo
    evento(db, "REQ_CONSUMO", req.id, "Estornada", motivo, filial_id=req.filial_id, usuario_id=usuario_id)
    db.flush()
    return req


# ==== Conferência física cega (ERP-0069) ================================================

def abrir_conferencia(db: Session, filial_id: int, documento_tipo: str, documento_id: int, documento_ref: str,
                      itens: list[tuple]) -> Conferencia:
    conf = Conferencia(filial_id=filial_id, numero=proximo_numero(db, filial_id, "EST-CONF"),
                       documento_tipo=documento_tipo, documento_id=documento_id, documento_ref=documento_ref[:80],
                       status="EM_CONFERENCIA")
    for doc_item, produto_id, quantidade, lote in itens:
        conf.itens.append(ConferenciaItem(documento_item_id=doc_item, produto_id=produto_id, qtd_documental=quantidade,
                                          lote_documental=lote, status="PENDENTE"))
    db.add(conf)
    db.flush()
    return conf


def registrar_contagens(db: Session, conf: Conferencia, dados, usuario_id: int) -> Conferencia:
    """Contagem cega: diferença do documento exige recontagem por outro conferente; duas contagens iguais confirmam."""
    if conf.status != "EM_CONFERENCIA":
        raise RegraNegocio(f"Conferência {conf.status.lower()} não recebe contagem")
    itens = {i.id: i for i in conf.itens}
    for c in dados.contagens:
        item = itens.get(c.item_id)
        if item is None:
            raise RegraNegocio(f"Item {c.item_id} não pertence à conferência")
        if item.status in ("OK", "DIVERGENTE"):
            raise RegraNegocio(f"Item do produto {item.produto_id} já conferido")
        if c.dano_identificado and not c.foto:
            raise RegraNegocio("Dano identificado exige a foto como evidência")
        anteriores = list(item.contagens)
        if anteriores and any(a.operador_id == usuario_id for a in anteriores):
            raise RegraNegocio("A recontagem deve ser feita por outro conferente")
        item.contagens.append(ConferenciaContagem(operador_id=usuario_id, quantidade=c.quantidade,
                                                  data=datetime.now(), foto=c.foto))
        item.lote_verificado = (c.lote_verificado or "").strip().upper() or item.lote_verificado
        item.serie_verificada = c.serie_verificada or item.serie_verificada
        item.dano_identificado = c.dano_identificado or item.dano_identificado
        lote_ok = not item.lote_documental or not item.lote_verificado or item.lote_verificado == item.lote_documental
        confere = c.quantidade == item.qtd_documental and lote_ok and not item.dano_identificado
        repetida = any(a.quantidade == c.quantidade for a in anteriores)
        if confere:
            item.qtd_contada, item.status = c.quantidade, "OK"
        elif repetida or len(anteriores) >= 2:
            item.qtd_contada, item.status = c.quantidade, "DIVERGENTE"
        else:
            item.qtd_contada, item.status = None, "RECONTAGEM"
    db.flush()
    return conf


def _concluir_documento(db: Session, conf: Conferencia, usuario_id: int) -> None:
    if conf.documento_tipo == "ENTRADA":
        ent = db.get(EntradaMaterial, conf.documento_id)
        contadas = {i.documento_item_id: i for i in conf.itens}
        for l in ent.linhas:
            i = contadas.get(l.id)
            if i is not None:
                l.quantidade = i.qtd_contada or ZERO
                if i.lote_verificado:
                    l.lote = i.lote_verificado
                if i.serie_verificada:  # séries lidas na conferência substituem as do documento
                    l.series = "\n".join(wms.normalizar_series(i.serie_verificada)) or None
                produto = db.get(Produto, l.produto_id)
                wms.exigir_series(db, produto, l.quantidade, wms.normalizar_series(l.series),
                                  f"Produto {produto.codigo}: informe na conferência as séries contadas; ")
        ent.status = "CONFERIDA"
        evento(db, "ENTRADA", ent.id, "Conferida", f"Conferência {conf.numero} {conf.status.lower()}",
               filial_id=ent.filial_id, usuario_id=usuario_id)


def finalizar_conferencia(db: Session, conf: Conferencia, usuario_id: int) -> Conferencia:
    if conf.status != "EM_CONFERENCIA":
        raise RegraNegocio(f"Conferência {conf.status.lower()} não pode ser finalizada")
    abertos = [i for i in conf.itens if i.status in ("PENDENTE", "RECONTAGEM")]
    if abertos:
        raise RegraNegocio(f"Há {len(abertos)} item(ns) sem contagem concluída (pendente ou em recontagem)")
    conf.responsavel_id, conf.finalizada_em = usuario_id, datetime.now()
    conf.status = "CONFERIDA" if all(i.status == "OK" for i in conf.itens) else "DIVERGENTE"
    evento(db, "CONFERENCIA", conf.id, "Finalizada", f"Conferência {conf.numero}: {conf.status.lower()}",
           filial_id=conf.filial_id, usuario_id=usuario_id)
    if conf.status == "CONFERIDA":
        _concluir_documento(db, conf, usuario_id)
    db.flush()
    return conf


def aceitar_divergencia(db: Session, conf: Conferencia, justificativa: str, comprovante: str | None,
                        usuario_id: int) -> Conferencia:
    if conf.status != "DIVERGENTE":
        raise RegraNegocio("Só conferência divergente é aceita com justificativa")
    if conf.responsavel_id == usuario_id:
        raise RegraNegocio("A divergência deve ser aceita por outro usuário (quem conferiu não aprova)")
    conf.status, conf.justificativa, conf.comprovante = "ACEITA_COM_DIVERGENCIA", justificativa, comprovante
    evento(db, "CONFERENCIA", conf.id, "Divergência aceita", justificativa, filial_id=conf.filial_id,
           usuario_id=usuario_id)
    _concluir_documento(db, conf, usuario_id)
    db.flush()
    return conf


# ==== Separação / picking (ERP-0071) =====================================================

def _local_expedicao(db: Session, local_id: int):
    from app.modules.estoque.models_wms import Endereco
    return db.scalar(select(Endereco).where(Endereco.local_id == local_id, Endereco.tipo == "EXPEDICAO",
                                            Endereco.ativo.is_(True), Endereco.bloqueado.is_(False))
                     .order_by(Endereco.codigo).limit(1))


def criar_separacao(db: Session, filial: Filial, dados, usuario_id: int) -> Separacao:
    coligada_id = filial.coligada_id
    pedidos: list[tuple[int, Decimal]] = []
    reserva = None
    parceiro_id, ref = None, dados.documento_ref
    if dados.origem_tipo == "PEDIDO_VENDA":
        from app.modules.movimentos.models import Movimento
        if not dados.movimento_id:
            raise RegraNegocio("Informe o pedido de origem")
        mov = db.get(Movimento, dados.movimento_id)
        if mov is None or mov.filial_id != filial.id:
            raise RegraNegocio("Pedido de origem não encontrado na filial")
        if mov.status in ("CANCELADO", "ENCERRADO", "ATENDIDO", "CONCLUIDO"):
            raise RegraNegocio(f"Pedido {mov.status.lower()} não gera separação")
        if db.scalar(select(Separacao.id).where(Separacao.movimento_id == mov.id,
                                                Separacao.status.not_in(("CANCELADA",)))):
            raise RegraNegocio("Pedido já tem ordem de separação")
        local_id = dados.local_id or mov.local_id
        if not local_id:
            raise RegraNegocio("Informe o local de separação")
        for it in mov.itens:
            falta = it.quantidade - (it.quantidade_atendida or ZERO)
            produto = db.get(Produto, it.produto_id)
            if falta > 0 and produto.controla_estoque:
                pedidos.append((it.produto_id, falta))
        parceiro_id, ref = mov.parceiro_id, ref or f"Pedido {mov.numero or mov.id}"
        reservas = wms.reservas_do_movimento(db, mov.id)
        reserva = reservas[0] if reservas else None
    elif dados.origem_tipo == "RESERVA":
        reserva = db.get(Reserva, dados.reserva_id) if dados.reserva_id else None
        if reserva is None or reserva.filial_id != filial.id or reserva.status != "ATIVA":
            raise RegraNegocio("Reserva ativa não encontrada na filial")
        local_id = reserva.local_id
        pedidos = [(i.produto_id, i.saldo) for i in reserva.itens if i.status == "ATIVA" and i.saldo > 0]
        parceiro_id, ref = reserva.parceiro_id, ref or f"Reserva {reserva.numero}"
    else:
        if not dados.linhas or not dados.local_id:
            raise RegraNegocio("Separação manual exige local e linhas")
        local_id = dados.local_id
        pedidos = [(l.produto_id, l.quantidade) for l in dados.linhas]
    wms.local_valido(db, local_id, [filial.id])
    if not pedidos:
        raise RegraNegocio("Nada a separar")
    sep = Separacao(filial_id=filial.id, numero=proximo_numero(db, filial.id, "EST-SEP"),
                    origem_tipo=dados.origem_tipo, movimento_id=dados.movimento_id if dados.origem_tipo ==
                    "PEDIDO_VENDA" else None, documento_ref=(ref or "")[:80] or None, parceiro_id=parceiro_id,
                    local_id=local_id, prioridade=dados.prioridade, operador_id=dados.operador_id, status="ABERTA")
    db.add(sep)
    db.flush()
    if reserva is None:
        # a ordem de separação reserva o saldo: outro documento não consome o que está sendo separado
        from app.modules.estoque.schemas_wms import ReservaIn, ReservaItemIn
        r_in = ReservaIn(origem_tipo="PEDIDO_VENDA" if sep.movimento_id else "MANUAL", movimento_id=sep.movimento_id,
                         local_id=local_id, documento_ref=f"Separação {sep.numero}", parceiro_id=parceiro_id,
                         prioridade=dados.prioridade, liberacao_automatica=False,
                         itens=[ReservaItemIn(produto_id=p, quantidade=qt) for p, qt in pedidos])
        reserva = wms.criar_reserva(db, filial, r_in, usuario_id,
                                    origem_tipo="PEDIDO_VENDA" if sep.movimento_id else "SEPARACAO",
                                    documento_id=sep.id)
    sep.reserva_id = reserva.id
    for produto_id, quantidade in pedidos:
        wms.produto_valido(db, produto_id, coligada_id)
        plano = nucleo.sugerir_fefo(db, produto_id, local_id, quantidade)
        restante = quantidade
        for p, usar in plano:
            sep.linhas.append(SeparacaoLinha(produto_id=produto_id, endereco_id=p.endereco_id, lote_id=p.lote_id,
                                             quantidade_solicitada=usar))
            restante -= usar
        if restante > 0:
            sep.linhas.append(SeparacaoLinha(produto_id=produto_id, quantidade_solicitada=restante))
    db.flush()
    evento(db, "SEPARACAO", sep.id, "Criada", f"Separação {sep.numero} ({ref or sep.origem_tipo}) com sugestão FEFO",
           filial_id=filial.id, usuario_id=usuario_id)
    return sep


def iniciar_separacao(db: Session, sep: Separacao, usuario_id: int) -> Separacao:
    if sep.status != "ABERTA":
        raise RegraNegocio(f"Separação {sep.status.lower()} não pode ser iniciada")
    sep.status, sep.inicio, sep.operador_id = "EM_SEPARACAO", datetime.now(), sep.operador_id or usuario_id
    evento(db, "SEPARACAO", sep.id, "Iniciada", "Coleta iniciada", filial_id=sep.filial_id, usuario_id=usuario_id)
    db.flush()
    return sep


def registrar_coletas(db: Session, sep: Separacao, dados, usuario_id: int) -> Separacao:
    """Coleta por linha: não passa do solicitado; falta exige motivo; lote coletado respeita o FEFO e o bloqueio."""
    if sep.status != "EM_SEPARACAO":
        raise RegraNegocio("Inicie a separação antes de registrar a coleta")
    linhas = {l.id: l for l in sep.linhas}
    for c in dados.coletas:
        l = linhas.get(c.linha_id)
        if l is None:
            raise RegraNegocio(f"Linha {c.linha_id} não pertence à separação")
        if c.quantidade_separada > l.quantidade_solicitada:
            raise RegraNegocio("Quantidade separada maior que a solicitada")
        if c.quantidade_separada < l.quantidade_solicitada and not (c.motivo_falta or "").strip():
            raise RegraNegocio("Separação parcial exige o motivo da falta")
        lote_id = c.lote_coletado_id or l.lote_id
        if c.lote_coletado_id and c.lote_coletado_id != l.lote_id:
            lote = db.get(Lote, c.lote_coletado_id)
            if lote is None or lote.produto_id != l.produto_id:
                raise RegraNegocio("Lote coletado não é do produto")
            motivo = nucleo.lote_bloqueado(lote)
            if motivo:
                raise RegraNegocio(f"Coleta recusada: {motivo}")
            sugerido = db.get(Lote, l.lote_id) if l.lote_id else None
            if sugerido and sugerido.data_validade and lote.data_validade and \
                    lote.data_validade > sugerido.data_validade:
                raise RegraNegocio(f"FEFO: colete primeiro o lote {sugerido.numero}, que vence em "
                                   f"{sugerido.data_validade:%d/%m/%Y}")
        endereco_id = c.endereco_coletado_id or l.endereco_id
        if c.endereco_coletado_id:
            wms.endereco_do_local(db, c.endereco_coletado_id, sep.local_id)
        if c.quantidade_separada > 0 and (lote_id or endereco_id):
            st = select(Posicao).where(Posicao.produto_id == l.produto_id, Posicao.local_id == sep.local_id,
                                       Posicao.quantidade >= c.quantidade_separada)
            st = st.where(Posicao.lote_id == lote_id) if lote_id else st
            st = st.where(Posicao.endereco_id == endereco_id) if endereco_id else st
            if db.scalar(st.limit(1)) is None:
                raise RegraNegocio("Não há saldo suficiente na posição/lote coletado")
        l.quantidade_separada, l.motivo_falta = c.quantidade_separada, c.motivo_falta
        l.lote_coletado_id, l.endereco_coletado_id = lote_id, endereco_id
    db.flush()
    return sep


def concluir_separacao(db: Session, sep: Separacao, usuario_id: int) -> Separacao:
    if sep.status != "EM_SEPARACAO":
        raise RegraNegocio(f"Separação {sep.status.lower()} não pode ser concluída")
    pendentes = [l for l in sep.linhas if l.quantidade_separada < l.quantidade_solicitada and not l.motivo_falta]
    if pendentes:
        raise RegraNegocio(f"Há {len(pendentes)} linha(s) sem coleta registrada")
    if not any(l.quantidade_separada > 0 for l in sep.linhas):
        raise RegraNegocio("Nada foi separado: cancele a separação")
    doca = _local_expedicao(db, sep.local_id)
    if doca is not None:
        for l in sep.linhas:
            if l.quantidade_separada <= 0 or not (l.lote_coletado_id or l.endereco_coletado_id):
                continue
            st = select(Posicao).where(Posicao.produto_id == l.produto_id, Posicao.local_id == sep.local_id,
                                       Posicao.quantidade >= l.quantidade_separada)
            st = st.where(Posicao.lote_id == l.lote_coletado_id) if l.lote_coletado_id else \
                st.where(Posicao.lote_id.is_(None))
            st = st.where(Posicao.endereco_id == l.endereco_coletado_id) if l.endereco_coletado_id else st
            p = db.scalar(st.limit(1))
            if p is not None and p.endereco_id != doca.id:
                nucleo.mover(db, p, l.quantidade_separada, doca.id,
                             ("SEPARACAO", sep.id, l.id, f"Separação {sep.numero} → doca {doca.codigo}"))
    sep.status, sep.fim = "SEPARADA", datetime.now()
    evento(db, "SEPARACAO", sep.id, "Concluída", f"Separação {sep.numero} concluída"
           + (f"; volumes na doca {doca.codigo}" if doca else ""), filial_id=sep.filial_id, usuario_id=usuario_id)
    db.flush()
    return sep


def cancelar_separacao(db: Session, sep: Separacao, motivo: str, usuario_id: int) -> Separacao:
    if sep.status not in ("ABERTA", "EM_SEPARACAO"):
        raise RegraNegocio(f"Separação {sep.status.lower()} não pode ser cancelada")
    r = db.get(Reserva, sep.reserva_id) if sep.reserva_id else None
    if r is not None and r.documento_id == sep.id and r.status == "ATIVA":
        wms.liberar_reserva(db, r, f"Separação {sep.numero} cancelada", usuario_id)
    sep.status, sep.motivo = "CANCELADA", motivo
    evento(db, "SEPARACAO", sep.id, "Cancelada", motivo, filial_id=sep.filial_id, usuario_id=usuario_id)
    db.flush()
    return sep


def tempo_coleta(sep: Separacao) -> int | None:
    if sep.inicio and sep.fim:
        return int((sep.fim - sep.inicio).total_seconds() // 60)
    return None


# ==== Packing e expedição (ERP-0072) ======================================================

def _montar_volumes(db: Session, exp: Expedicao, sep: Separacao, volumes) -> None:
    produtos = {l.produto_id for l in sep.linhas}
    exp.volumes.clear()
    db.flush()
    for n, v in enumerate(volumes, start=1):
        vol = ExpedicaoVolume(id_volume=(v.id_volume or f"{exp.numero}-{n:03d}").upper(), tipo_caixa=v.tipo_caixa,
                              peso=v.peso, altura=v.altura, largura=v.largura, comprimento=v.comprimento)
        for it in v.itens:
            if it.produto_id not in produtos:
                raise RegraNegocio(f"Volume {n}: produto {it.produto_id} não está na separação")
            vol.itens.append(VolumeItem(produto_id=it.produto_id, quantidade=it.quantidade,
                                        series="\n".join(wms.normalizar_series(it.series)) or None))
        exp.volumes.append(vol)
    db.flush()


def criar_expedicao(db: Session, filial: Filial, dados, usuario_id: int) -> Expedicao:
    sep = db.get(Separacao, dados.separacao_id)
    if sep is None or sep.filial_id != filial.id:
        raise RegraNegocio("Separação não encontrada na filial")
    if sep.status != "SEPARADA":
        raise RegraNegocio("Só separação concluída vai para o packing")
    if db.scalar(select(Expedicao.id).where(Expedicao.separacao_id == sep.id)):
        raise RegraNegocio(f"Separação {sep.numero} já tem expedição")
    exp = Expedicao(filial_id=filial.id, numero=proximo_numero(db, filial.id, "EST-EXP"), separacao_id=sep.id,
                    movimento_id=sep.movimento_id, embalagem=dados.embalagem,
                    peso_liquido=dados.peso_liquido, status="EM_PACKING")
    _rota_da_expedicao(db, exp, sep, filial.coligada_id, getattr(dados, "rota_id", None), dados.transportadora_id)
    db.add(exp)
    db.flush()
    _montar_volumes(db, exp, sep, dados.volumes)
    evento(db, "EXPEDICAO", exp.id, "Packing", f"Packing da separação {sep.numero}", filial_id=filial.id,
           usuario_id=usuario_id)
    return exp


def alterar_expedicao(db: Session, exp: Expedicao, dados, usuario_id: int) -> Expedicao:
    if exp.status != "EM_PACKING":
        raise RegraNegocio(f"Expedição {exp.status.lower()} não pode ser alterada")
    if dados.separacao_id != exp.separacao_id:
        raise RegraNegocio("A separação da expedição não pode ser trocada")
    coligada_id = wms.coligada_da_filial(db, exp.filial_id)
    exp.embalagem, exp.peso_liquido = dados.embalagem, dados.peso_liquido
    _rota_da_expedicao(db, exp, db.get(Separacao, exp.separacao_id), coligada_id, getattr(dados, "rota_id", None),
                       dados.transportadora_id)
    _montar_volumes(db, exp, db.get(Separacao, exp.separacao_id), dados.volumes)
    return exp


def fechar_expedicao(db: Session, exp: Expedicao, comprovante: str, usuario_id: int) -> Expedicao:
    """Fecha o packing: volumes conferem com o separado por produto; séries existentes e em estoque."""
    if exp.status != "EM_PACKING":
        raise RegraNegocio(f"Expedição {exp.status.lower()} não pode ser fechada")
    if not exp.volumes:
        raise RegraNegocio("Informe ao menos um volume")
    from app.modules.estoque import ondas_v10  # V10 EST-04: dupla conferência dos volumes vindos de onda
    ondas_v10.exigir_conferencia(db, exp)
    sep = db.get(Separacao, exp.separacao_id)
    separado: dict[int, Decimal] = {}
    for l in sep.linhas:
        separado[l.produto_id] = separado.get(l.produto_id, ZERO) + l.quantidade_separada
    embalado: dict[int, Decimal] = {}
    series: dict[int, list[str]] = {}
    for v in exp.volumes:
        for it in v.itens:
            embalado[it.produto_id] = embalado.get(it.produto_id, ZERO) + it.quantidade
            series.setdefault(it.produto_id, []).extend(wms.normalizar_series(it.series))
    for produto_id in set(separado) | set(embalado):
        if separado.get(produto_id, ZERO) != embalado.get(produto_id, ZERO):
            produto = db.get(Produto, produto_id)
            raise RegraNegocio(f"Volumes não conferem com a separação: {produto.codigo} embalado "
                               f"{q(embalado.get(produto_id, ZERO), 4).normalize()}, separado "
                               f"{q(separado.get(produto_id, ZERO), 4).normalize()}")
    for produto_id, qtd in embalado.items():
        produto = db.get(Produto, produto_id)
        lista = series.get(produto_id, [])
        wms.exigir_series(db, produto, qtd, lista, f"Produto {produto.codigo}: ")
        if lista:
            from app.modules.estoque.models_wms import NumeroSerie
            for numero in lista:
                s = db.scalar(select(NumeroSerie).where(NumeroSerie.produto_id == produto_id,
                                                        NumeroSerie.numero == numero))
                if s is None or s.situacao != "EM_ESTOQUE":
                    raise RegraNegocio(f"Número de série {numero} não está disponível em estoque")
    exp.peso_bruto = q(sum((v.peso for v in exp.volumes), ZERO), 4)
    exp.cubagem = q(sum((v.altura * v.largura * v.comprimento for v in exp.volumes), ZERO) / Decimal(1_000_000), 6)
    if exp.peso_liquido and exp.peso_liquido > exp.peso_bruto:
        raise RegraNegocio("Peso líquido maior que o peso bruto dos volumes")
    exp.romaneio = f"ROM-{exp.filial_id}-{exp.numero:06d}"
    exp.etiqueta_transporte = f"{exp.romaneio}/{len(exp.volumes)}V"
    exp.comprovante_conferencia, exp.status = comprovante, "FECHADA"
    evento(db, "EXPEDICAO", exp.id, "Fechada", f"Romaneio {exp.romaneio}: {len(exp.volumes)} volume(s), "
           f"{exp.peso_bruto} kg, {exp.cubagem} m³", filial_id=exp.filial_id, usuario_id=usuario_id)
    db.flush()
    return exp


def _rota_da_expedicao(db: Session, exp: Expedicao, sep: Separacao, coligada_id: int, rota_id: int | None,
                       transportadora_id: int | None) -> None:
    """Rota da logística (claude-1 — fechamento): sai da filial, atende a UF do cliente e define a transportadora."""
    from app.modules.logistica import rotas
    rota = None
    if rota_id:
        from app.modules.cadastros.models import Parceiro
        cliente = db.get(Parceiro, sep.parceiro_id) if sep.parceiro_id else None
        rota = rotas.rota_valida(db, coligada_id, rota_id, exp.filial_id, uf_destino=cliente.uf if cliente else None)
    exp.rota_id = rota.id if rota else None
    transportadora_id = rotas.transportadora_da_rota(db, rota, transportadora_id)
    exp.transportadora_id = wms.parceiro_valido(db, transportadora_id, coligada_id, "Transportadora")


def despachar(db: Session, exp: Expedicao, transportadora_id: int | None, codigo_rastreio: str | None,
              usuario_id: int) -> Expedicao:
    from app.modules.logistica import rotas
    from app.modules.logistica.models_rotas import Rota
    if exp.status != "FECHADA":
        raise RegraNegocio("Feche o packing antes de expedir")
    coligada_id = wms.coligada_da_filial(db, exp.filial_id)
    rota = db.get(Rota, exp.rota_id) if exp.rota_id else None
    transportadora_id = rotas.transportadora_da_rota(db, rota, transportadora_id or exp.transportadora_id)
    if not transportadora_id:
        raise RegraNegocio("Informe a transportadora da expedição")
    rotas.validar_transportadora(db, coligada_id, transportadora_id)
    exp.transportadora_id = wms.parceiro_valido(db, transportadora_id, coligada_id, "Transportadora")
    exp.previsao_entrega = rotas.previsao(db, rota, date.today()) if rota else exp.previsao_entrega
    exp.codigo_rastreio, exp.status, exp.expedida_em = codigo_rastreio, "EXPEDIDA", datetime.now()
    sep = db.get(Separacao, exp.separacao_id)
    for v in exp.volumes:
        for it in v.itens:
            lista = wms.normalizar_series(it.series)
            if lista:
                c = nucleo.controles(db, it.produto_id)
                wms.baixar_series(db, it.produto_id, lista, situacao="EXPEDIDO", evento_="EXPEDICAO",
                                  documento=f"Romaneio {exp.romaneio}", cliente_id=sep.parceiro_id,
                                  local_id=sep.local_id, dias_garantia=c.dias_garantia)
    sep.status = "EXPEDIDA"
    exp.ocorrencias.append(OcorrenciaExpedicao(data=datetime.now(), tipo="COLETA", usuario_id=usuario_id,
                                               descricao=f"Coletado pela transportadora"
                                               + (f"; rastreio {codigo_rastreio}" if codigo_rastreio else "")))
    evento(db, "EXPEDICAO", exp.id, "Expedida", f"Romaneio {exp.romaneio} despachado", filial_id=exp.filial_id,
           usuario_id=usuario_id)
    db.flush()
    return exp


def registrar_ocorrencia(db: Session, exp: Expedicao, tipo: str, descricao: str, usuario_id: int) -> Expedicao:
    if exp.status != "EXPEDIDA":
        raise RegraNegocio("Ocorrência de transporte só em expedição despachada")
    exp.ocorrencias.append(OcorrenciaExpedicao(data=datetime.now(), tipo=tipo, descricao=descricao,
                                               usuario_id=usuario_id))
    db.flush()
    return exp


def confirmar_entrega(db: Session, exp: Expedicao, recebedor: str, comprovante: str, usuario_id: int) -> Expedicao:
    if exp.status != "EXPEDIDA":
        raise RegraNegocio("Só expedição despachada tem entrega confirmada")
    exp.status, exp.entregue_em, exp.recebedor, exp.comprovante_entrega = "ENTREGUE", datetime.now(), recebedor, \
        comprovante
    exp.ocorrencias.append(OcorrenciaExpedicao(data=datetime.now(), tipo="ENTREGUE", usuario_id=usuario_id,
                                               descricao=f"Entregue a {recebedor}"))
    evento(db, "EXPEDICAO", exp.id, "Entregue", f"Comprovante {comprovante}", filial_id=exp.filial_id,
           usuario_id=usuario_id)
    db.flush()
    return exp


def cancelar_expedicao(db: Session, exp: Expedicao, motivo: str, usuario_id: int) -> Expedicao:
    if exp.status not in ("EM_PACKING", "FECHADA"):
        raise RegraNegocio(f"Expedição {exp.status.lower()} não pode ser cancelada")
    exp.status, exp.motivo = "CANCELADA", motivo
    evento(db, "EXPEDICAO", exp.id, "Cancelada", motivo, filial_id=exp.filial_id, usuario_id=usuario_id)
    db.flush()
    return exp


# ==== Transferência entre filiais com trânsito ==========================================

def salvar_transferencia(db: Session, coligada_id: int, filiais: list[int], dados, usuario_id: int,
                         t: Transferencia | None = None) -> Transferencia:
    if t is not None and t.status != "SOLICITADA":
        raise RegraNegocio(f"Transferência {t.status.lower()} não pode ser alterada")
    origem = wms.local_valido(db, dados.local_origem_id, filiais)
    destino_filial = db.get(Filial, dados.filial_destino_id)
    if destino_filial is None or destino_filial.coligada_id != coligada_id:
        raise RegraNegocio("Filial de destino não encontrada na coligada")
    if destino_filial.id == origem.filial_id:
        raise RegraNegocio("Mesma filial: use a transferência entre locais (movimento de estoque)")
    destino = db.get(LocalEstoque, dados.local_destino_id)
    if destino is None or destino.filial_id != destino_filial.id or not destino.ativo:
        raise RegraNegocio("Local de destino não pertence à filial de destino")
    if t is None:
        t = Transferencia(coligada_id=coligada_id, numero=proximo_numero_coligada(db, coligada_id, "EST-TRF"),
                          status="SOLICITADA", solicitante_id=usuario_id)
        db.add(t)
    t.filial_origem_id, t.local_origem_id = origem.filial_id, origem.id
    t.filial_destino_id, t.local_destino_id = destino_filial.id, destino.id
    from app.modules.logistica import rotas  # claude-1 — fechamento: rota entre as filiais
    rota = rotas.rota_valida(db, coligada_id, dados.rota_id, origem.filial_id, filial_destino_id=destino_filial.id) \
        if getattr(dados, "rota_id", None) else None
    t.rota_id = rota.id if rota else None
    t.transportadora_id = wms.parceiro_valido(db, rotas.transportadora_da_rota(db, rota, dados.transportadora_id),
                                              coligada_id, "Transportadora")
    t.motivo = dados.motivo
    t.itens.clear()
    db.flush()
    for n, it in enumerate(dados.itens, start=1):
        produto = wms.produto_valido(db, it.produto_id, coligada_id, f"Item {n}: ")
        if it.lote_id is not None:
            lote = db.get(Lote, it.lote_id)
            if lote is None or lote.produto_id != produto.id:
                raise RegraNegocio(f"Item {n}: lote não é do produto")
        t.itens.append(TransferenciaItem(produto_id=produto.id, lote_id=it.lote_id, quantidade=it.quantidade))
    db.flush()
    evento(db, "TRANSFERENCIA", t.id, "Solicitada", f"Transferência {t.numero}", filial_id=t.filial_origem_id,
           usuario_id=usuario_id)
    return t


def autorizar_transferencia(db: Session, t: Transferencia, usuario_id: int) -> Transferencia:
    if t.status != "SOLICITADA":
        raise RegraNegocio(f"Transferência {t.status.lower()} não pode ser autorizada")
    if t.solicitante_id == usuario_id:
        raise RegraNegocio("A transferência deve ser autorizada por outro usuário (segregação de funções)")
    for it in t.itens:
        disponivel = estoque.quantidade_disponivel(db, it.produto_id, t.local_origem_id)
        if disponivel < it.quantidade:
            produto = db.get(Produto, it.produto_id)
            raise RegraNegocio(f"Saldo disponível insuficiente na origem para {produto.codigo}: disponível "
                               f"{q(disponivel, 4).normalize()}, solicitado {q(it.quantidade, 4).normalize()}")
    t.status, t.autorizador_id = "AUTORIZADA", usuario_id
    evento(db, "TRANSFERENCIA", t.id, "Autorizada", "Transferência autorizada", filial_id=t.filial_origem_id,
           usuario_id=usuario_id)
    db.flush()
    return t


def expedir_transferencia(db: Session, t: Transferencia, usuario_id: int) -> Transferencia:
    """Baixa a origem pelo custo médio, coloca o valor em trânsito e abre a conferência cega no destino."""
    if t.status != "AUTORIZADA":
        raise RegraNegocio("Só transferência autorizada é expedida")
    param = nucleo.parametros(db, t.coligada_id)
    total = ZERO
    for it in t.itens:
        produto = db.get(Produto, it.produto_id)
        k = estoque.baixar(db, produto=produto, local_id=t.local_origem_id, data=date.today(), quantidade=it.quantidade,
                           historico=f"Transferência {t.numero} para a filial {t.filial_destino_id} (em trânsito)",
                           lote_id=it.lote_id,
                           documento=("TRANSFERENCIA", t.id, it.id, f"Transferência {t.numero}"))
        it.custo_unitario = k.custo_unitario
        total += k.valor
    t.valor_transito, t.status, t.data_envio = q(total), "EM_TRANSITO", date.today()
    if t.rota_id:  # claude-1 — fechamento: chegada prevista pelo prazo da rota
        from app.modules.logistica import rotas
        from app.modules.logistica.models_rotas import Rota
        rota = db.get(Rota, t.rota_id)
        rotas.validar_transportadora(db, t.coligada_id, t.transportadora_id, modal=rota.modal)
        t.previsao_chegada = rotas.previsao(db, rota, t.data_envio)
    wms.contabilizar(db, filial_id=t.filial_origem_id, data=date.today(),
                     historico=f"Transferência {t.numero}: estoque em trânsito", debito=param.conta_transito_id,
                     credito=param.conta_estoque_id, valor=total, origem="EST_TRANSFERENCIA", origem_id=t.id)
    lotes = {it.id: (db.get(Lote, it.lote_id).numero if it.lote_id else None) for it in t.itens}
    conf = abrir_conferencia(db, t.filial_destino_id, "TRANSFERENCIA", t.id, f"Transferência {t.numero}",
                             [(it.id, it.produto_id, it.quantidade, lotes[it.id]) for it in t.itens])
    t.conferencia_id = conf.id
    evento(db, "TRANSFERENCIA", t.id, "Em trânsito", f"Valor {q(total)}; conferência {conf.numero} no destino",
           filial_id=t.filial_origem_id, usuario_id=usuario_id)
    db.flush()
    return t


def receber_transferencia(db: Session, t: Transferencia, usuario_id: int) -> Transferencia:
    """Entrada no destino pela quantidade conferida; a falta vai para perdas, com o trânsito zerado."""
    if t.status != "EM_TRANSITO":
        raise RegraNegocio("Só transferência em trânsito é recebida")
    conf = db.get(Conferencia, t.conferencia_id)
    if conf is None or conf.status not in ("CONFERIDA", "ACEITA_COM_DIVERGENCIA"):
        raise RegraNegocio("Conclua a conferência física da transferência no destino")
    contadas = {i.documento_item_id: i for i in conf.itens}
    param = nucleo.parametros(db, t.coligada_id)
    recebido = falta = ZERO
    for it in t.itens:
        qtd = contadas[it.id].qtd_contada or ZERO
        if qtd > it.quantidade:
            raise RegraNegocio("Quantidade recebida maior que a enviada: registre a sobra por ajuste de inventário")
        it.quantidade_recebida = qtd
        produto = db.get(Produto, it.produto_id)
        if qtd > 0:
            estoque.entrada(db, produto=produto, local_id=t.local_destino_id, data=date.today(), quantidade=qtd,
                            custo_unitario=it.custo_unitario,
                            historico=f"Recebimento da transferência {t.numero} da filial {t.filial_origem_id}")
            endereco = nucleo.sugerir_endereco(db, t.local_destino_id, produto.id, qtd)
            if it.lote_id or endereco:
                nucleo.adicionar(db, produto.id, t.local_destino_id, qtd, endereco_id=endereco.id if endereco else None,
                                 lote_id=it.lote_id, documento=("TRANSFERENCIA", t.id, it.id,
                                                                f"Transferência {t.numero} recebida"))
        recebido += q(qtd * it.custo_unitario)
        falta += q((it.quantidade - qtd) * it.custo_unitario)
    t.valor_divergencia, t.data_recebimento = q(falta), date.today()
    t.status = "RECEBIDA" if falta == 0 else "RECEBIDA_COM_DIVERGENCIA"
    wms.contabilizar(db, filial_id=t.filial_destino_id, data=date.today(),
                     historico=f"Transferência {t.numero}: recebida no destino", debito=param.conta_estoque_id,
                     credito=param.conta_transito_id, valor=recebido, origem="EST_TRANSFERENCIA", origem_id=t.id)
    wms.contabilizar(db, filial_id=t.filial_destino_id, data=date.today(),
                     historico=f"Transferência {t.numero}: falta no recebimento", debito=param.conta_perdas_id,
                     credito=param.conta_transito_id, valor=falta, origem="EST_TRANSFERENCIA", origem_id=t.id)
    evento(db, "TRANSFERENCIA", t.id, "Recebida", f"Recebido {q(recebido)}; falta {q(falta)}",
           filial_id=t.filial_destino_id, usuario_id=usuario_id)
    db.flush()
    return t


def cancelar_transferencia(db: Session, t: Transferencia, motivo: str, usuario_id: int) -> Transferencia:
    if t.status not in ("SOLICITADA", "AUTORIZADA"):
        raise RegraNegocio(f"Transferência {t.status.lower()} não pode ser cancelada")
    t.status, t.motivo = "CANCELADA", motivo
    evento(db, "TRANSFERENCIA", t.id, "Cancelada", motivo, filial_id=t.filial_origem_id, usuario_id=usuario_id)
    db.flush()
    return t
