"""Recepção de documentos de sistemas externos: valida, resolve referências e chama o domínio.

A API nunca grava direto em tabela e nunca contorna regra: ela monta a entrada dos serviços de
Financeiro e Compras, que seguem valendo (parceiro bloqueado, natureza incompatível, período fechado…).
Quando falta cadastro, a operação fica PENDENTE para resolução cadastral em vez de ser descartada.
"""
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.cadastros.models import NaturezaFinanceira, Parceiro, Produto
from app.modules.contabil.models import CentroCusto
from app.modules.core.models import Filial
from app.modules.compras import service as compras_service
from app.modules.compras.schemas import RequisicaoIn, RequisicaoItemIn
from app.modules.financeiro import service as fin_service
from app.modules.financeiro.models import TipoDocumento, Titulo
from app.modules.financeiro.schemas import RateioIn, TituloIn
from app.modules.integracoes import service
from app.modules.integracoes.models import ChaveApi, OperacaoIntegracao, SistemaExterno
from app.modules.integracoes.schemas import RequisicaoInboundIn, SolicitacaoPagamentoInboundIn, TituloInboundIn
from app.modules.workflow import service as wkf
from app.modules.workflow.models import ProcessoWorkflow


class ReferenciaPendente(Exception):
    """Falta cadastro/mapeamento: a operação é preservada para correção, não rejeitada.

    `entidade` e `id_externo` alimentam a fila de resolução cadastral (integracoes/resolucao.py)."""

    def __init__(self, mensagem: str, entidade: str | None = None, id_externo: str | None = None,
                 sugestao: dict | None = None):
        super().__init__(mensagem)
        self.entidade, self.id_externo, self.sugestao = entidade, id_externo, sugestao or {}


def _filial(db: Session, sistema: SistemaExterno, chave: ChaveApi, filial_externa: str) -> Filial:
    interno = service.resolver(db, sistema.id, "FILIAL", filial_externa)
    filial = None
    if interno:
        filial = db.get(Filial, interno)
    if filial is None:
        filial = db.scalar(select(Filial).where(Filial.coligada_id == chave.coligada_id,
                                                Filial.codigo == str(filial_externa)))
    if filial is None and str(filial_externa).isdigit():
        candidata = db.get(Filial, int(filial_externa))
        filial = candidata if candidata and candidata.coligada_id == chave.coligada_id else None
    if filial is None:
        raise ReferenciaPendente(f"Filial '{filial_externa}' não encontrada ou não mapeada", "FILIAL", str(filial_externa))
    # isolamento por empresa: a credencial da coligada 3 não lança na coligada 1
    if filial.coligada_id != chave.coligada_id:
        raise RegraNegocio("Filial pertence a outra coligada: credencial não autorizada")
    if chave.filial_id and chave.filial_id != filial.id:
        raise RegraNegocio("Credencial restrita a outra filial")
    return filial


def _parceiro(db: Session, sistema: SistemaExterno, coligada_id: int, externo: str, tipo: str) -> Parceiro:
    interno = service.resolver(db, sistema.id, "PARCEIRO", externo)
    parceiro = db.get(Parceiro, interno) if interno else None
    if parceiro is None:
        documento = "".join(c for c in str(externo) if c.isalnum())
        parceiro = db.scalar(select(Parceiro).where(Parceiro.cpf_cnpj == documento)) if documento else None
    if parceiro is None and str(externo).isdigit():
        parceiro = db.get(Parceiro, int(externo))
    if parceiro is None:
        raise ReferenciaPendente(
            f"{'Fornecedor' if tipo == 'PAGAR' else 'Cliente'} '{externo}' não cadastrado: "
            "encaminhado para resolução cadastral", "PARCEIRO", str(externo),
            {"documento": "".join(c for c in str(externo) if c.isdigit()),
             "papel": "FORNECEDOR" if tipo == "PAGAR" else "CLIENTE"})
    return parceiro


def _natureza(db: Session, coligada_id: int, codigo: str | None, sistema_id: int | None = None) -> int | None:
    if not codigo:
        return None
    mapeada = service.resolver(db, sistema_id, "NATUREZA", codigo) if sistema_id else None
    if mapeada:
        return mapeada
    n = db.scalar(select(NaturezaFinanceira).where(NaturezaFinanceira.codigo == str(codigo)))
    if n is None:
        raise ReferenciaPendente(f"Natureza financeira '{codigo}' inexistente", "NATUREZA", str(codigo))
    return n.id


def _centro_custo(db: Session, coligada_id: int, codigo: str | None, sistema_id: int | None = None) -> int | None:
    if not codigo:
        return None
    mapeado = service.resolver(db, sistema_id, "CENTRO_CUSTO", codigo) if sistema_id else None
    if mapeado:
        return mapeado
    cc = db.scalar(select(CentroCusto).where(CentroCusto.coligada_id == coligada_id,
                                             CentroCusto.codigo == str(codigo)))
    if cc is None:
        raise ReferenciaPendente(f"Centro de custo '{codigo}' inexistente: encaminhar para mapeamento",
                                 "CENTRO_CUSTO", str(codigo))
    return cc.id


def _tipo_documento(db: Session, codigo: str | None) -> int | None:
    if not codigo:
        return None
    td = db.scalar(select(TipoDocumento).where(TipoDocumento.codigo == str(codigo)))
    return td.id if td else None


def _abrir_aprovacao(db: Session, codigo_processo: str, coligada_id: int, filial_id: int | None,
                     documento_tipo: str, documento_id: int, descricao: str, valor: Decimal,
                     solicitante_id: int, centro_custo_id: int | None, numero: str | None) -> str | None:
    """Submete ao workflow quando houver processo cadastrado — a API não libera pagamento por si."""
    processo = db.scalars(select(ProcessoWorkflow).where(ProcessoWorkflow.codigo == codigo_processo,
                                                         ProcessoWorkflow.ativo)).first()
    if processo is None:
        return None
    inst = wkf.abrir(db, codigo_processo=codigo_processo, coligada_id=coligada_id, filial_id=filial_id,
                     documento_tipo=documento_tipo, documento_id=documento_id, descricao=descricao,
                     solicitante_id=solicitante_id, valor=valor, documento_numero=numero,
                     centro_custo_id=centro_custo_id)
    return inst.estado


def criar_titulo(db: Session, sistema: SistemaExterno, chave: ChaveApi, dados: TituloInboundIn,
                 op: OperacaoIntegracao, usuario_id: int | None = None) -> list[Titulo]:
    """Uma parcela do contrato = um título. Soma das parcelas já foi conferida contra o valor original."""
    filial = _filial(db, sistema, chave, dados.filialId)
    parceiro = _parceiro(db, sistema, filial.coligada_id, dados.parceiro_externo, dados.tipo)
    natureza_id = _natureza(db, filial.coligada_id, dados.naturezaId, sistema.id)
    centro_custo_id = _centro_custo(db, filial.coligada_id, dados.centroCustoId, sistema.id)
    rateios = [RateioIn(centro_custo_id=_centro_custo(db, filial.coligada_id, r.centroCustoId, sistema.id),
                        percentual=r.percentual) for r in dados.rateios]

    criados: list[Titulo] = []
    for parcela in sorted(dados.parcelas, key=lambda p: p.numero):
        entrada = TituloIn(
            tipo=dados.tipo, tipo_documento_id=_tipo_documento(db, dados.tipoDocumento), numero=dados.documento,
            parcela=parcela.numero, parceiro_id=parceiro.id, natureza_id=natureza_id,
            centro_custo_id=centro_custo_id, emissao=dados.dataEmissao, vencimento=parcela.vencimento,
            valor=parcela.valor,
            historico=(dados.historico or f"Integração {sistema.codigo} · {dados.externalId}")[:200],
            rateios=rateios)
        titulo = fin_service.criar_titulo(db, filial.id, entrada, origem="IMPORTACAO")
        titulo.origem_id = op.id
        criados.append(titulo)
    db.flush()

    for titulo in criados:
        service.vincular(db, sistema.id, "TITULO", f"{dados.externalId}-{titulo.parcela}", titulo.id)
        service.publicar(db, "titulo.criado", f"TITULO:{titulo.id}", {
            "id": titulo.id, "tipo": titulo.tipo, "externalId": dados.externalId, "parcela": titulo.parcela,
            "filialId": titulo.filial_id, "parceiroId": titulo.parceiro_id,
            "vencimento": titulo.vencimento, "valor": titulo.valor, "sistemaOrigem": sistema.codigo,
            "correlationId": op.correlation_id})

    estado = _abrir_aprovacao(
        db, "TITULO_INBOUND", filial.coligada_id, filial.id, "TITULO", criados[0].id,
        f"{dados.tipo} {dados.documento} · {parceiro.nome}", dados.valorOriginal,
        usuario_id or 1, centro_custo_id, dados.documento)
    resultado = (f"{len(criados)} título(s) criado(s)"
                 + (f"; aprovação: {estado}" if estado else "; sem workflow configurado"))
    service.concluir(db, op, "TITULO", [t.id for t in criados], resultado)
    return criados


def criar_requisicao(db: Session, sistema: SistemaExterno, chave: ChaveApi, dados: RequisicaoInboundIn,
                     op: OperacaoIntegracao, usuario_id: int):
    """ERP-0331: a necessidade de um sistema externo entra como requisição e segue o fluxo de compras."""
    filial = _filial(db, sistema, chave, dados.filialId)
    itens = []
    for item in dados.itens:
        produto_id = service.resolver(db, sistema.id, "PRODUTO", item.skuExterno) if item.skuExterno else None
        if produto_id is None and item.skuExterno:
            produto = db.scalar(select(Produto).where(Produto.codigo == str(item.skuExterno)))
            produto_id = produto.id if produto else None
        itens.append(RequisicaoItemIn(produto_id=produto_id, descricao=item.descricao, unidade=item.unidade,
                                      quantidade=item.quantidade, valor_estimado=item.precoEstimado))
    entrada = RequisicaoIn(titulo=dados.titulo, categoria=dados.categoria, justificativa=dados.justificativa,
                           urgente=dados.urgente, data_necessidade=dados.dataNecessidade,
                           observacao=f"Origem: {sistema.codigo} · {dados.requestExternalId}", itens=itens)
    req = compras_service.salvar(db, filial, entrada, usuario_id)
    db.flush()
    compras_service.submeter(db, req)
    db.flush()
    service.vincular(db, sistema.id, "REQUISICAO", dados.requestExternalId, req.id)
    service.publicar(db, "requisicao.criada", f"REQUISICAO:{req.id}", {
        "id": req.id, "numero": req.numero, "externalId": dados.requestExternalId, "status": req.status,
        "valorEstimado": req.valor_estimado, "sistemaOrigem": sistema.codigo,
        "correlationId": op.correlation_id})
    service.concluir(db, op, "REQUISICAO", [req.id], f"Requisição {req.numero} em {req.status}")
    return req


def consultar_titulo(db: Session, chave: ChaveApi, titulo_id: int) -> Titulo:
    titulo = db.get(Titulo, titulo_id)
    if titulo is None:
        raise RegraNegocio("Título não encontrado")
    filial = db.get(Filial, titulo.filial_id)
    if filial is None or filial.coligada_id != chave.coligada_id:
        raise RegraNegocio("Título de outra coligada: credencial não autorizada")
    return titulo


def titulo_out(titulo: Titulo) -> dict:
    return {
        "id": titulo.id, "tipo": titulo.tipo, "filialId": titulo.filial_id, "parceiroId": titulo.parceiro_id,
        "documento": titulo.numero, "parcela": titulo.parcela, "emissao": titulo.emissao,
        "vencimento": titulo.vencimento, "valorOriginal": titulo.valor, "saldo": titulo.saldo,
        "valorBaixado": titulo.valor_baixado, "status": titulo.status, "origem": titulo.origem,
        "dataBaixa": titulo.data_baixa,
    }


def criar_solicitacao_pagamento(db: Session, sistema: SistemaExterno, chave: ChaveApi,
                                dados: SolicitacaoPagamentoInboundIn, op: OperacaoIntegracao):
    """Entra como solicitação de pagamento do portal, assinada pela conta técnica do sistema, e é enviada para
    aprovação. O título só nasce quando a alçada aprovar — uma solicitação aprovada não ignora bloqueios."""
    from app.modules.integracoes.plataforma import conta_tecnica
    from app.modules.portal import service as portal
    from app.modules.portal.router import SolicitacaoIn
    filial = _filial(db, sistema, chave, dados.filialId)
    fornecedor = _parceiro(db, sistema, filial.coligada_id, dados.fornecedorId, "PAGAR")
    if fornecedor.bloqueado:
        raise RegraNegocio("Fornecedor bloqueado no ERP")
    from app.modules.cadastros.mestres import fornecedor_apto
    fornecedor_apto(db, fornecedor, "PAGAMENTO")
    natureza_id = _natureza(db, filial.coligada_id, dados.naturezaId)
    centro_custo_id = _centro_custo(db, filial.coligada_id, dados.centroCustoId)
    tecnico = conta_tecnica(db, sistema)
    entrada = SolicitacaoIn(
        tipo="PAGAMENTO", titulo=dados.descricao, justificativa=dados.justificativa, prioridade=dados.prioridade,
        motivo_urgencia=dados.motivoUrgencia, centro_custo_id=centro_custo_id, natureza_id=natureza_id,
        fornecedor_sugerido_id=fornecedor.id, favorecido_nome=fornecedor.nome[:120],
        favorecido_documento=fornecedor.cpf_cnpj, documento_numero=dados.documento, vencimento=dados.vencimento,
        comprovante=dados.comprovante, valor_estimado=dados.valor,
        observacao=f"Origem {sistema.codigo} · {dados.externalId}"
                   + (f" · solicitante {dados.solicitante}" if dados.solicitante else ""))
    s = portal.salvar(db, coligada_id=filial.coligada_id, filial=filial, dados=entrada, usuario_id=tecnico.id)
    envio = portal.enviar(db, s, tecnico.id)
    service.vincular(db, sistema.id, "SOLICITACAO", dados.externalId, s.id)
    service.concluir(db, op, "SOLICITACAO", [s.id], f"Solicitação {s.numero} registrada; situação {envio['estado']}")
    return s
