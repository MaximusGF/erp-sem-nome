"""Entrada de negociações do Salesforce, do Focco Lojas e de outros sistemas.

A Central **não substitui** esses sistemas: ela recebe a negociação, reconcilia cliente e produto pelos
identificadores externos e cria o rascunho da formalização sem obrigar o vendedor a digitar tudo de novo.
O que falta de cadastro vira pendência, não trabalho manual do vendedor.

Anti-duplicação, em três camadas:
1. o orçamento externo é único por (origem, id externo, versão) — reimportar devolve o mesmo registro;
2. cliente e produto são resolvidos por `ReferenciaExterna` antes de qualquer criação;
3. contrato e título que já existem no sistema de origem são **vinculados** com o nome do dono.
"""
import json
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, ZERO, q, so_alfanumerico
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.core.models import Filial
from app.modules.formalizacao import service
from app.modules.formalizacao.models import (
    ESTOQUE, ENCOMENDA, FABRICA, RASCUNHO, Ambiente, DossieProjeto, Formalizacao, FormalizacaoItem, Marca,
    OrcamentoExterno,
)
from app.modules.integracoes import service as integracoes
from app.modules.integracoes.models import SistemaExterno

ORIGEM_POR_SISTEMA = {"SALESFORCE": "SALESFORCE", "FOCCO": "FOCCO"}


def _decimal(valor, padrao: Decimal = ZERO) -> Decimal:
    if valor in (None, ""):
        return padrao
    return q(Decimal(str(valor)), 4)


def _resolver_cliente(db: Session, sistema_id: int | None, payload: dict,
                      pendencias: list[str]) -> int | None:
    externo = payload.get("externalAccountId") or payload.get("clienteExternoId")
    if sistema_id and externo:
        interno = integracoes.resolver(db, sistema_id, "PARCEIRO", str(externo))
        if interno:
            return interno
    documento = so_alfanumerico(str(payload.get("clienteDocumento") or ""))
    if documento:
        parceiro = db.scalar(select(Parceiro).where(Parceiro.cpf_cnpj == documento))
        if parceiro:
            if sistema_id and externo:  # aprende o vínculo para as próximas importações
                integracoes.vincular(db, sistema_id, "PARCEIRO", str(externo), parceiro.id)
            return parceiro.id
    pendencias.append(f"Cliente '{payload.get('clienteNome') or externo or documento}' não encontrado no "
                      "cadastro: resolver antes de formalizar")
    return None


def _resolver_marca(db: Session, payload: dict) -> Marca | None:
    codigo = payload.get("marca")
    if not codigo:
        return None
    return db.scalar(select(Marca).where(Marca.codigo == str(codigo).upper()))


def _resolver_produto(db: Session, sistema_id: int | None, sku: str | None) -> int | None:
    if not sku:
        return None
    if sistema_id:
        interno = integracoes.resolver(db, sistema_id, "PRODUTO", str(sku))
        if interno:
            return interno
    produto = db.scalar(select(Produto).where(Produto.codigo == str(sku)))
    return produto.id if produto else None


def importar_orcamento(db: Session, *, origem: str, payload: dict, usuario_id: int,
                       sistema: SistemaExterno | None = None) -> tuple[OrcamentoExterno, bool]:
    """Recebe o orçamento como veio. (orçamento, reaproveitado)."""
    origem = origem.upper()
    if origem not in ("SALESFORCE", "FOCCO", "OUTRO"):
        raise RegraNegocio("Origem deve ser SALESFORCE, FOCCO ou OUTRO")
    external_id = str(payload.get("externalQuoteId") or "").strip()
    if not external_id:
        raise RegraNegocio("Informe externalQuoteId (identificador do orçamento na origem)")
    versao = str(payload.get("versao") or "1")
    if not payload.get("itens"):
        raise RegraNegocio("Orçamento sem itens")

    existente = db.scalar(select(OrcamentoExterno).where(
        OrcamentoExterno.origem == origem, OrcamentoExterno.external_quote_id == external_id,
        OrcamentoExterno.versao == versao))
    if existente:
        return existente, True

    pendencias: list[str] = []
    sistema_id = sistema.id if sistema else None
    cliente_id = _resolver_cliente(db, sistema_id, payload, pendencias)
    marca = _resolver_marca(db, payload)
    if marca is None:
        pendencias.append(f"Marca '{payload.get('marca')}' não cadastrada na Central")
    for linha in payload["itens"]:
        if not _resolver_produto(db, sistema_id, linha.get("sku")):
            faltando = [campo for campo in ("marca", "ncm", "custo")
                        if not linha.get(campo)]
            pendencias.append(f"Item {linha.get('externalLineId') or linha.get('sku') or '?'}: produto "
                              f"não cadastrado" + (f" (sem {', '.join(faltando)})" if faltando else ""))

    orcamento = OrcamentoExterno(
        origem=origem, sistema_id=sistema_id, external_quote_id=external_id, versao=versao,
        external_account_id=str(payload.get("externalAccountId") or "") or None,
        external_opportunity_id=str(payload.get("externalOpportunityId") or "") or None,
        external_project_id=str(payload.get("externalProjectId") or "") or None,
        cliente_id=cliente_id, marca_id=marca.id if marca else None,
        vendedor_externo=str(payload.get("vendedorExterno") or "") or None,
        valor_total=q(_decimal(payload.get("valorTotal"))), moeda=str(payload.get("moeda") or "BRL"),
        payload=json.dumps(payload, ensure_ascii=False, default=str),
        sync_status="PENDENTE" if pendencias else "SINCRONIZADO",
        last_synced_at=datetime.now(),
        pendencias_cadastro="\n".join(pendencias) or None)
    db.add(orcamento)
    db.flush()
    if sistema_id:
        integracoes.vincular(db, sistema_id, "ORCAMENTO", f"{external_id}-{versao}", orcamento.id)
    integracoes.publicar(db, "orcamento.importado", f"ORCAMENTO_EXTERNO:{orcamento.id}", {
        "id": orcamento.id, "origem": origem, "externalQuoteId": external_id, "versao": versao,
        "valorTotal": orcamento.valor_total, "pendencias": len(pendencias)})
    return orcamento, False


def criar_rascunho(db: Session, orcamento: OrcamentoExterno, *, coligada_id: int, filial: Filial,
                   usuario_id: int, dossie_id: int | None = None, loja_id: int | None = None,
                   condicao_pagamento_id: int | None = None) -> Formalizacao:
    """"Criar rascunho a partir do orçamento": traz itens, preços e referências já relacionados."""
    if orcamento.formalizacao_id:
        formalizacao = db.get(Formalizacao, orcamento.formalizacao_id)
        if formalizacao is not None:
            raise RegraNegocio(f"Orçamento já gerou a formalização {formalizacao.numero}/"
                               f"{formalizacao.versao}")
    payload = json.loads(orcamento.payload)
    if orcamento.cliente_id is None:
        raise RegraNegocio("Resolva o cadastro do cliente antes de criar o rascunho "
                           "(POST /integracoes/referencias ou cadastre o parceiro)")
    marca = db.get(Marca, orcamento.marca_id) if orcamento.marca_id else None
    if marca is None:
        raise RegraNegocio("Cadastre a marca do orçamento na Central antes de criar o rascunho")

    dossie = db.get(DossieProjeto, dossie_id) if dossie_id else None
    if dossie is None:
        dossie = db.scalar(select(DossieProjeto).where(
            DossieProjeto.cliente_id == orcamento.cliente_id,
            DossieProjeto.origem_externa_id == (orcamento.external_project_id or "—")))
    if dossie is None:
        dossie = DossieProjeto(
            codigo=service.proximo_codigo_dossie(db), cliente_id=orcamento.cliente_id,
            nome_projeto=str(payload.get("projeto") or payload.get("clienteNome") or "Projeto importado")[:150],
            tipo_projeto=str(payload.get("tipoProjeto") or "RESIDENCIAL")[:20],
            endereco_obra=str(payload.get("enderecoObra") or "")[:200] or None,
            responsavel_comercial_id=usuario_id, origem=orcamento.origem,
            origem_externa_id=orcamento.external_project_id, coligada_id=coligada_id)  # claude-2 — PT09 (27/11)
        db.add(dossie)
        db.flush()

    ambientes_por_externo: dict[str, int] = {}
    for ordem, bloco in enumerate(payload.get("ambientes") or [], start=1):
        externo = str(bloco.get("externalId") or bloco.get("nome") or ordem)
        existente = next((a for a in dossie.ambientes if a.origem_externa_id == externo), None)
        if existente is None:
            existente = Ambiente(dossie_id=dossie.id, ordem=ordem,
                                 nome=str(bloco.get("nome") or f"Ambiente {ordem}")[:80],
                                 area_m2=_decimal(bloco.get("areaM2"), None) if bloco.get("areaM2") else None,
                                 marca_id=marca.id, origem_externa_id=externo)
            db.add(existente)
            db.flush()
        ambientes_por_externo[externo] = existente.id

    numero = (db.scalar(select(Formalizacao.numero).where(Formalizacao.coligada_id == coligada_id)
                        .order_by(Formalizacao.numero.desc())) or 0) + 1
    formalizacao = Formalizacao(
        coligada_id=coligada_id, filial_id=filial.id, numero=numero, versao=1, dossie_id=dossie.id,
        marca_id=marca.id, loja_id=loja_id, estado=RASCUNHO, cliente_id=orcamento.cliente_id,
        vendedor_id=usuario_id, origem=orcamento.origem, orcamento_externo_id=orcamento.id,
        origem_externa_id=f"{orcamento.external_quote_id}-{orcamento.versao}",
        condicao_pagamento_id=condicao_pagamento_id,
        valor_entrada=_decimal(payload.get("valorEntrada")),
        parcelas=int(payload.get("parcelas") or 1),
        data_necessidade=_data(payload.get("dataNecessidade")),
        endereco_entrega=str(payload.get("enderecoEntrega") or dossie.endereco_obra or "")[:200] or None,
        observacao=f"Importado de {orcamento.origem} · orçamento {orcamento.external_quote_id} "
                   f"v{orcamento.versao}")
    db.add(formalizacao)
    db.flush()

    sistema_id = orcamento.sistema_id
    for numero_item, linha in enumerate(payload["itens"], start=1):
        produto_id = _resolver_produto(db, sistema_id, linha.get("sku"))
        ambiente_externo = str(linha.get("ambienteExternalId") or "")
        preco_tabela = _decimal(linha.get("precoTabela") or linha.get("precoNegociado"))
        preco_negociado = _decimal(linha.get("precoNegociado") or linha.get("precoTabela"))
        origem_atendimento = str(linha.get("origemAtendimento") or "").upper()
        if origem_atendimento not in (ESTOQUE, ENCOMENDA, FABRICA):
            origem_atendimento = FABRICA if marca.fluxo == "PLANEJADOS" else ESTOQUE
        formalizacao.itens.append(FormalizacaoItem(
            item=numero_item, ambiente_id=ambientes_por_externo.get(ambiente_externo),
            produto_id=produto_id,
            descricao=str(linha.get("descricao") or linha.get("sku") or f"Item {numero_item}")[:200],
            acabamento=str(linha.get("acabamento") or "")[:80] or None,
            unidade=str(linha.get("unidade") or "UN")[:6],
            quantidade=_decimal(linha.get("quantidade"), Decimal(1)),
            quantidade_por_embalagem=(_decimal(linha.get("quantidadePorEmbalagem"))
                                      if linha.get("quantidadePorEmbalagem") else None),
            lote=str(linha.get("lote") or "")[:30] or None,
            tonalidade=str(linha.get("tonalidade") or "")[:30] or None,
            largura_cm=_decimal(linha.get("largura")) if linha.get("largura") else None,
            altura_cm=_decimal(linha.get("altura")) if linha.get("altura") else None,
            acionamento=str(linha.get("acionamento") or "")[:40] or None,
            preco_tabela=preco_tabela, preco_negociado=preco_negociado,
            desconto_percentual=q((preco_tabela - preco_negociado) / preco_tabela * 100, 4)
            if preco_tabela else ZERO,
            custo_unitario=_decimal(linha.get("custo"), None) if linha.get("custo") is not None else None,
            origem_atendimento=origem_atendimento,
            external_quote_line_id=str(linha.get("externalLineId") or "")[:80] or None))
    db.flush()
    service.totalizar(db, formalizacao)
    service.sincronizar_participantes(db, formalizacao)

    # documentos que já existem na origem entram como vínculo, com o dono declarado
    for doc in payload.get("documentos") or []:
        service.vincular_documento(
            db, formalizacao, str(doc.get("tipo") or "OUTRO").upper()[:20],
            str(doc.get("identificador") or "")[:80], orcamento.origem,
            valor=_decimal(doc.get("valor"), None) if doc.get("valor") is not None else None,
            data=_data(doc.get("data")), situacao=str(doc.get("situacao") or "")[:20] or None,
            observacao="Documento pertencente ao sistema de origem")
        if str(doc.get("tipo") or "").upper() == "CONTRATO":
            formalizacao.contrato_numero = str(doc.get("identificador") or "")[:40] or None
            formalizacao.contrato_origem = orcamento.origem
            formalizacao.assinado_em = _data(doc.get("data"))
    service.vincular_documento(db, formalizacao, "ORCAMENTO",
                               f"{orcamento.external_quote_id}-{orcamento.versao}", orcamento.origem,
                               registro_id=orcamento.id, valor=orcamento.valor_total,
                               situacao=orcamento.sync_status)

    orcamento.formalizacao_id = formalizacao.id
    if orcamento.pendencias_cadastro:
        service.abrir_pendencia(db, formalizacao, "CADASTRO", "PENDENCIA_IMPORTACAO",
                                orcamento.pendencias_cadastro[:255],
                                "Completar cadastro para liberar a formalização", criticidade="ALTA")
    service._evento(db, formalizacao, "IMPORTAR", None, RASCUNHO, usuario_id,
                    motivo=f"Rascunho criado do orçamento {orcamento.origem} "
                           f"{orcamento.external_quote_id} v{orcamento.versao}")
    if sistema_id:
        integracoes.vincular(db, sistema_id, "FORMALIZACAO", f"{orcamento.external_quote_id}-"
                                                             f"{orcamento.versao}", formalizacao.id)
    db.flush()
    return formalizacao


def _data(valor) -> date | None:
    if not valor:
        return None
    if isinstance(valor, date):
        return valor
    try:
        return datetime.fromisoformat(str(valor)[:19]).date()
    except ValueError:
        return None


def conferir_divergencias(db: Session, formalizacao: Formalizacao) -> dict:
    """Compara o que está formalizado com a versão importada — a conferência que o briefing pede."""
    if not formalizacao.orcamento_externo_id:
        return {"origem": "MANUAL", "divergencias": []}
    orcamento = db.get(OrcamentoExterno, formalizacao.orcamento_externo_id)
    if orcamento is None:
        return {"origem": "MANUAL", "divergencias": []}
    payload = json.loads(orcamento.payload)
    por_linha = {str(linha.get("externalLineId") or ""): linha for linha in payload.get("itens", [])}
    divergencias = []
    if q(orcamento.valor_total) != formalizacao.valor_liquido:
        divergencias.append({"campo": "valorTotal", "origem": orcamento.valor_total,
                             "formalizacao": formalizacao.valor_liquido})
    for item in formalizacao.itens:
        linha = por_linha.get(item.external_quote_line_id or "")
        if linha is None:
            divergencias.append({"campo": f"item {item.item}", "origem": "ausente no orçamento",
                                 "formalizacao": item.descricao})
            continue
        if _decimal(linha.get("quantidade"), Decimal(1)) != item.quantidade:
            divergencias.append({"campo": f"item {item.item} quantidade",
                                 "origem": linha.get("quantidade"), "formalizacao": item.quantidade})
        preco_origem = _decimal(linha.get("precoNegociado") or linha.get("precoTabela"))
        if preco_origem != item.preco_negociado:
            divergencias.append({"campo": f"item {item.item} preço", "origem": preco_origem,
                                 "formalizacao": item.preco_negociado})
    faltando = set(por_linha) - {i.external_quote_line_id or "" for i in formalizacao.itens}
    for linha_id in sorted(faltando):
        if linha_id:
            divergencias.append({"campo": f"linha {linha_id}", "origem": "no orçamento",
                                 "formalizacao": "não formalizada"})
    if divergencias and orcamento.sync_status == "SINCRONIZADO":
        orcamento.sync_status = "DIVERGENTE"
        service.abrir_pendencia(db, formalizacao, "INTEGRACAO", "DIVERGENCIA_ORCAMENTO",
                                f"{len(divergencias)} divergência(s) entre o orçamento "
                                f"{orcamento.origem} e a formalização",
                                "Conferir e reaprovar ou corrigir na origem", criticidade="ALTA")
        db.flush()
    return {"origem": orcamento.origem, "external_quote_id": orcamento.external_quote_id,
            "versao": orcamento.versao, "sync_status": orcamento.sync_status,
            "valor_orcamento": orcamento.valor_total, "valor_formalizacao": formalizacao.valor_liquido,
            "divergencias": divergencias}


def sincronizar_nova_versao(db: Session, *, origem: str, payload: dict, usuario_id: int,
                            sistema: SistemaExterno | None = None) -> dict:
    """Nova versão do orçamento na origem: importa, mantém a anterior e aponta o impacto.

    Se a formalização da versão anterior já passou da aprovação, a mudança **não** reescreve o documento:
    o sistema exige aditivo, como manda a regra "alteração de orçamento já aprovado exige reaprovação".
    """
    orcamento, reaproveitado = importar_orcamento(db, origem=origem, payload=payload,
                                                  usuario_id=usuario_id, sistema=sistema)
    anterior = db.scalars(select(OrcamentoExterno).where(
        OrcamentoExterno.origem == orcamento.origem,
        OrcamentoExterno.external_quote_id == orcamento.external_quote_id,
        OrcamentoExterno.id != orcamento.id,
        OrcamentoExterno.formalizacao_id.is_not(None)).order_by(OrcamentoExterno.id.desc())).first()
    formalizacao = db.get(Formalizacao, anterior.formalizacao_id) if anterior else None
    acao = "NENHUMA"
    if formalizacao is not None:
        if formalizacao.estado in (RASCUNHO, "DEVOLVIDA"):
            acao = "RASCUNHO_PODE_SER_ATUALIZADO"
            service.abrir_pendencia(db, formalizacao, "COMERCIAL", "NOVA_VERSAO_ORCAMENTO",
                                    f"Nova versão {orcamento.versao} do orçamento "
                                    f"{orcamento.external_quote_id} na origem",
                                    "Atualizar o rascunho com a versão nova")
        else:
            acao = "EXIGE_ADITIVO"
            service.abrir_pendencia(db, formalizacao, "COMERCIAL", "NOVA_VERSAO_ORCAMENTO",
                                    f"Orçamento alterado na origem (v{orcamento.versao}) depois da "
                                    f"aprovação", "Gerar aditivo e reaprovar", criticidade="CRITICA")
        db.flush()
    return {"orcamento_id": orcamento.id, "versao": orcamento.versao, "reaproveitado": reaproveitado,
            "formalizacao_id": formalizacao.id if formalizacao else None, "acao": acao,
            "pendencias_cadastro": orcamento.pendencias_cadastro}
