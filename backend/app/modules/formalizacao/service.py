"""Regras da Central de Formalizações IJP.

O que esse serviço garante, ponto por ponto da matriz de validações do briefing:

- orçamento externo importado preserva identificador e valores da versão importada;
- alteração depois da aprovação não acontece no documento: exige aditivo (nova versão vinculada);
- item sem custo bloqueia a aprovação da margem quando a marca exige custo;
- revestimento valida embalagem, lote e tonalidade; sob medida exige medidas aprovadas;
- planejados **não** vão para a fábrica só porque o contrato foi assinado — dependem da revisão técnica,
  das liberações e da entrada, cada uma com o seu responsável;
- venda com múltiplos CNPJs vira uma formalização por empresa emitente, agrupadas pelo dossiê;
- mostruário exige condição da peça e autorização;
- entrega parcial atualiza somente as quantidades efetivamente entregues e aceitas;
- comissão de venda cancelada é estornada; venda alterada recalcula;
- documento financeiro que já existe em outro sistema é **vinculado**, nunca recriado.
"""
import json
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, ZERO, q
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.core.models import Filial
from app.modules.financeiro import service as financeiro
from app.modules.financeiro.models import Titulo
from app.modules.formalizacao import fluxos
from app.modules.formalizacao.models import (
    ABERTAS, AGUARDANDO_ASSINATURA, AGUARDANDO_DOCUMENTACAO, APROVACAO_COMERCIAL, APROVACAO_FINANCEIRA,
    CANCELADA, CONCLUIDA, DEVOLVIDA, DISTRATADA, EM_CONFERENCIA, EM_ENTREGA, EM_EXPEDICAO, EM_MONTAGEM,
    EM_SUPRIMENTOS, ENCERRADAS, ENCOMENDA, ESTOQUE, EXPOSICAO, FABRICA, LIBERADA, MOSTRUARIO, RASCUNHO,
    REPROVADA, REVISAO_TECNICA, Ambiente, DocumentoVinculado, DossieProjeto, Execucao, EventoFormalizacao,
    Formalizacao, FormalizacaoItem, Loja, Marca, Medicao, Participante, Pendencia, PoliticaComissao,
    RevisaoTecnica,
)
from app.modules.integracoes import service as integracoes
from app.modules.movimentos import service as movimentos
from app.modules.movimentos.models import Movimento, TipoMovimento
from app.modules.movimentos.schemas import ItemIn, MovimentoIn

DOCUMENTO = "FORMALIZACAO"


# ---- apoio --------------------------------------------------------------------------

def marca(db: Session, marca_id: int, coligada_id: int | None = None) -> Marca:
    m = db.get(Marca, marca_id)
    if m is None or not m.ativo:
        raise RegraNegocio("Marca não encontrada ou inativa")
    return m


def regra_da_formalizacao(db: Session, f: Formalizacao) -> fluxos.Regra:
    return fluxos.regra(marca(db, f.marca_id))


def _evento(db: Session, f: Formalizacao, acao: str, anterior: str | None, posterior: str,
            usuario_id: int | None, setor: str = "COMERCIAL", motivo: str | None = None,
            visivel: bool = True) -> None:
    db.add(EventoFormalizacao(formalizacao_id=f.id, data=datetime.now(), setor=setor, acao=acao,
                              estado_anterior=anterior, estado_posterior=posterior, usuario_id=usuario_id,
                              motivo=motivo, visivel_cliente=visivel))


def abrir_pendencia(db: Session, f: Formalizacao, setor: str, tipo: str, descricao: str,
                    proxima_acao: str | None = None, criticidade: str = "MEDIA",
                    responsavel_id: int | None = None, prazo: date | None = None) -> Pendencia:
    """Pendência é a fila de trabalho do setor; a mesma pendência aberta não é duplicada."""
    existente = db.scalar(select(Pendencia).where(
        Pendencia.formalizacao_id == f.id, Pendencia.setor == setor, Pendencia.tipo == tipo,
        Pendencia.estado.in_(("ABERTA", "EM_ANDAMENTO"))))
    if existente:
        existente.descricao = descricao[:255]
        existente.proxima_acao = (proxima_acao or existente.proxima_acao or "")[:255] or None
        ordem = {"BAIXA": 0, "MEDIA": 1, "ALTA": 2, "CRITICA": 3}
        if ordem.get(criticidade, 1) > ordem.get(existente.criticidade, 1):
            existente.criticidade = criticidade
        if prazo and (existente.prazo is None or prazo < existente.prazo):
            existente.prazo = prazo
        return existente
    p = Pendencia(formalizacao_id=f.id, setor=setor, tipo=tipo[:40], descricao=descricao[:255],
                  proxima_acao=(proxima_acao or "")[:255] or None, criticidade=criticidade,
                  responsavel_id=responsavel_id, prazo=prazo, estado="ABERTA", aberta_em=datetime.now())
    db.add(p)
    db.flush()
    return p


def resolver_pendencias(db: Session, f: Formalizacao, setor: str | None = None, tipo: str | None = None,
                        usuario_id: int | None = None, resolucao: str = "Resolvida pelo fluxo") -> int:
    quantidade = 0
    for p in f.pendencias:
        if p.estado in ("RESOLVIDA", "CANCELADA"):
            continue
        if setor and p.setor != setor:
            continue
        if tipo and p.tipo != tipo:
            continue
        p.estado = "RESOLVIDA"
        p.resolvida_em = datetime.now()
        p.resolvida_por_id = usuario_id
        p.resolucao = resolucao[:255]
        quantidade += 1
    return quantidade


def vincular_documento(db: Session, f: Formalizacao, tipo: str, identificador: str, sistema_dono: str = "ERP",
                       registro_id: int | None = None, valor: Decimal | None = None,
                       data: date | None = None, situacao: str | None = None,
                       observacao: str | None = None) -> DocumentoVinculado:
    """Aponta um documento (nosso ou de outro sistema). Repetir o mesmo identificador não cria outro."""
    existente = db.scalar(select(DocumentoVinculado).where(
        DocumentoVinculado.formalizacao_id == f.id, DocumentoVinculado.tipo == tipo,
        DocumentoVinculado.identificador == str(identificador)))
    if existente:
        existente.situacao = situacao or existente.situacao
        existente.valor = valor if valor is not None else existente.valor
        existente.registro_id = registro_id or existente.registro_id
        return existente
    doc = DocumentoVinculado(formalizacao_id=f.id, tipo=tipo, sistema_dono=sistema_dono,
                             identificador=str(identificador)[:80], registro_id=registro_id, valor=valor,
                             data=data, situacao=situacao, observacao=(observacao or "")[:255] or None,
                             criado_em=datetime.now())
    db.add(doc)
    db.flush()
    return doc


def documento_existente(db: Session, f: Formalizacao, tipo: str) -> DocumentoVinculado | None:
    return db.scalars(select(DocumentoVinculado).where(
        DocumentoVinculado.formalizacao_id == f.id, DocumentoVinculado.tipo == tipo)).first()


# ---- dossiê -------------------------------------------------------------------------

def proximo_codigo_dossie(db: Session) -> str:
    ano = date.today().year
    prefixo = f"IJP-{ano}-"
    ultimo = db.scalar(select(func.max(DossieProjeto.codigo)).where(DossieProjeto.codigo.like(f"{prefixo}%")))
    sequencia = int(ultimo.rsplit("-", 1)[-1]) + 1 if ultimo else 1
    return f"{prefixo}{sequencia:05d}"


def clausula_dossie_visivel(ctx):
    """claude-2 — PT09 (27/11): do grupo, da empresa, ou com formalização da empresa dentro."""
    from sqlalchemy import or_
    return or_(DossieProjeto.coligada_id.is_(None), DossieProjeto.coligada_id == ctx.coligada.id,
               DossieProjeto.id.in_(select(Formalizacao.dossie_id).where(Formalizacao.coligada_id == ctx.coligada.id)))


def dossie_visivel(db: Session, ctx, dossie_id: int) -> DossieProjeto:
    from fastapi import HTTPException
    d = db.scalar(select(DossieProjeto).where(DossieProjeto.id == dossie_id, clausula_dossie_visivel(ctx)))
    if d is None:
        raise HTTPException(404, "Dossiê não encontrado")
    return d


def carteira_do_dossie(db: Session, dossie: DossieProjeto, ctx=None) -> dict:
    """Carteira consolidada do cliente: todas as marcas e empresas do mesmo projeto. claude-2 — PT09 (27/11): fora o
    administrador, cada empresa vê só as próprias formalizações (valores, marcas e empresas das outras não aparecem)."""
    stmt = select(Formalizacao).where(Formalizacao.dossie_id == dossie.id)
    if ctx is not None and not ctx.usuario.admin:
        stmt = stmt.where(Formalizacao.coligada_id == ctx.coligada.id)
    formalizacoes = list(db.scalars(stmt.order_by(Formalizacao.numero, Formalizacao.versao)))
    marcas = {m.id: m for m in db.scalars(select(Marca))}
    por_marca: dict[str, dict] = {}
    total = ZERO
    total_recebido = ZERO
    pendencias_abertas = 0
    for f in formalizacoes:
        if f.estado in (CANCELADA, DISTRATADA, REPROVADA):
            continue
        codigo = marcas[f.marca_id].codigo if f.marca_id in marcas else str(f.marca_id)
        bloco = por_marca.setdefault(codigo, {"marca": codigo, "coligada_id": f.coligada_id,
                                              "formalizacoes": 0, "valor": ZERO, "estados": []})
        bloco["formalizacoes"] += 1
        bloco["valor"] += f.valor_liquido
        bloco["estados"].append(f.estado)
        total += f.valor_liquido
        pendencias_abertas += sum(1 for p in f.pendencias if p.estado in ("ABERTA", "EM_ANDAMENTO"))
        for doc in f.documentos:
            if doc.tipo == "TITULO" and doc.registro_id:
                titulo = db.get(Titulo, doc.registro_id)
                if titulo:
                    total_recebido += titulo.valor_baixado
    return {
        "dossie": {"id": dossie.id, "codigo": dossie.codigo, "projeto": dossie.nome_projeto,
                   "cliente_id": dossie.cliente_id, "tipo": dossie.tipo_projeto,
                   "responsavel_comercial_id": dossie.responsavel_comercial_id,
                   "previsao_conclusao": dossie.previsao_conclusao},
        "marcas_participantes": sorted(por_marca),
        "empresas_participantes": sorted({f.coligada_id for f in formalizacoes}),
        "valor_total": q(total), "valor_recebido": q(total_recebido),
        "pendencias_abertas": pendencias_abertas,
        "ambientes": [{"id": a.id, "nome": a.nome, "situacao": a.situacao, "area_m2": a.area_m2}
                      for a in dossie.ambientes],
        "por_marca": [{**bloco, "valor": q(bloco["valor"])} for bloco in por_marca.values()],
        "formalizacoes": [resumo(f, marcas.get(f.marca_id)) for f in formalizacoes],
        "status_consolidado": _status_consolidado(formalizacoes),
    }


def _status_consolidado(formalizacoes: list[Formalizacao]) -> str:
    ativas = [f for f in formalizacoes if f.estado in ABERTAS]
    if not formalizacoes:
        return "SEM_FORMALIZACAO"
    if not ativas:
        return "ENCERRADO" if all(f.estado in ENCERRADAS for f in formalizacoes) else "EM_ANDAMENTO"
    if all(f.estado == RASCUNHO for f in ativas):
        return "EM_NEGOCIACAO"
    if any(f.estado in (EM_ENTREGA, EM_MONTAGEM, EM_EXPEDICAO) for f in ativas):
        return "EM_EXECUCAO"
    if any(f.estado in (EM_CONFERENCIA, APROVACAO_COMERCIAL, APROVACAO_FINANCEIRA, REVISAO_TECNICA) for f in ativas):
        return "EM_APROVACAO"
    return "EM_ANDAMENTO"


def resumo(f: Formalizacao, m: Marca | None = None) -> dict:
    return {"id": f.id, "numero": f.numero, "versao": f.versao, "tipo_documento": f.tipo_documento,
            "dossie_id": f.dossie_id,
            "estado": f.estado, "marca": m.codigo if m else None, "marca_id": f.marca_id,
            "coligada_id": f.coligada_id, "filial_id": f.filial_id, "cliente_id": f.cliente_id,
            "vendedor_id": f.vendedor_id, "valor_liquido": f.valor_liquido,
            "margem_percentual": f.margem_percentual, "origem": f.origem,
            "previsao_entrega": f.previsao_entrega,
            "pendencias": sum(1 for p in f.pendencias if p.estado in ("ABERTA", "EM_ANDAMENTO"))}


# ---- totais, custo e margem ---------------------------------------------------------

def _politicas(db: Session, marca_id: int) -> list[PoliticaComissao]:
    return list(db.scalars(select(PoliticaComissao).where(
        PoliticaComissao.ativo, (PoliticaComissao.marca_id.is_(None)) | (PoliticaComissao.marca_id == marca_id))))


def totalizar(db: Session, f: Formalizacao) -> Formalizacao:
    """Recalcula item a item: valor, tributos estimados, comissão prevista e margem de contribuição."""
    politicas = _politicas(db, f.marca_id)
    percentual_comissao = sum((p.percentual for p in politicas), ZERO)
    bruto = desconto = liquido = custo = tributos = comissao = ZERO
    for item in f.itens:
        item.valor_total = q(item.quantidade * item.preco_negociado)
        bruto += q(item.quantidade * item.preco_tabela)
        desconto += q(item.quantidade * (item.preco_tabela - item.preco_negociado))
        liquido += item.valor_total
        item.comissao_estimada = q(item.valor_total * percentual_comissao / 100)
        custo_item = q(item.quantidade * (item.custo_unitario or ZERO))
        custo += custo_item
        tributos += item.tributos_estimados
        comissao += item.comissao_estimada
        item.margem_valor = q(item.valor_total - custo_item - item.tributos_estimados
                              - item.comissao_estimada - item.frete_rateado)
        item.margem_percentual = q(item.margem_valor / item.valor_total * 100, 4) if item.valor_total else ZERO
    f.valor_bruto, f.valor_desconto, f.valor_liquido = q(bruto), q(desconto), q(liquido)
    f.custo_total, f.tributos_estimados, f.comissao_estimada = q(custo), q(tributos), q(comissao)
    f.margem_valor = q(f.valor_liquido - f.custo_total - f.tributos_estimados - f.comissao_estimada
                       - f.valor_frete)
    f.margem_percentual = q(f.margem_valor / f.valor_liquido * 100, 4) if f.valor_liquido else ZERO
    db.flush()
    return f


def sincronizar_participantes(db: Session, f: Formalizacao) -> None:
    """Monta os participantes a partir da política da marca, do vendedor e dos especificadores do dossiê."""
    dossie = db.get(DossieProjeto, f.dossie_id)
    existentes = {(p.papel, p.usuario_id, p.parceiro_id) for p in f.participantes}
    for politica in _politicas(db, f.marca_id):
        if politica.papel == "VENDEDOR":
            chave = ("VENDEDOR", f.vendedor_id, None)
            nome = f"Vendedor {f.vendedor_id}"
            usuario_id, parceiro_id = f.vendedor_id, None
        elif politica.papel in ("ESPECIFICADOR", "ARQUITETO") and dossie:
            alvo = next((e for e in dossie.especificadores if e.papel == politica.papel), None)
            if alvo is None and politica.papel == "ARQUITETO" and dossie.arquiteto_id:
                parceiro_id = dossie.arquiteto_id
            elif alvo is not None:
                parceiro_id = alvo.parceiro_id
            else:
                continue
            parceiro = db.get(Parceiro, parceiro_id)
            chave = (politica.papel, None, parceiro_id)
            nome = parceiro.nome if parceiro else f"Parceiro {parceiro_id}"
            usuario_id = None
        else:
            continue
        if chave in existentes:
            continue
        base = f.margem_valor if politica.base_calculo == "MARGEM" else f.valor_liquido
        f.participantes.append(Participante(
            papel=politica.papel, usuario_id=usuario_id, parceiro_id=parceiro_id, nome=nome[:120],
            percentual=politica.percentual, base_calculo=politica.base_calculo, gatilho=politica.gatilho,
            valor_previsto=q(base * politica.percentual / 100)))
    for p in f.participantes:  # mantém o previsto coerente com o valor atual
        base = f.margem_valor if p.base_calculo == "MARGEM" else f.valor_liquido
        if p.estado == "PREVISTA":
            p.valor_previsto = q(base * p.percentual / 100)
    db.flush()


# ---- rascunho -----------------------------------------------------------------------

def salvar(db: Session, *, coligada_id: int, filial: Filial, dados, usuario_id: int,
           f: Formalizacao | None = None) -> Formalizacao:
    """Cria/atualiza o rascunho. Depois da aprovação, alteração só por aditivo."""
    if f is not None and f.estado not in (RASCUNHO, DEVOLVIDA):
        raise RegraNegocio(f"Formalização em {f.estado} não pode ser alterada: gere um aditivo "
                           "(POST /formalizacoes/{id}/aditivo) para mudar valores ou itens")
    m = marca(db, dados.marca_id)
    dossie = db.get(DossieProjeto, dados.dossie_id)
    if dossie is None:
        raise RegraNegocio("Dossiê do projeto não encontrado")
    if dados.loja_id and db.get(Loja, dados.loja_id) is None:
        raise RegraNegocio("Loja não encontrada")

    if f is None:
        numero = (db.scalar(select(func.max(Formalizacao.numero)).where(
            Formalizacao.coligada_id == coligada_id)) or 0) + 1
        f = Formalizacao(coligada_id=coligada_id, filial_id=filial.id, numero=numero, versao=1,
                         estado=RASCUNHO, vendedor_id=usuario_id)
        db.add(f)
    novo = f.id is None
    origem_preservada = None if novo else (f.origem, f.orcamento_externo_id, f.origem_externa_id)
    for campo, valor in dados.model_dump(exclude={"itens"}).items():
        setattr(f, campo, valor)
    if origem_preservada and dados.orcamento_externo_id is None:
        # editar o rascunho não pode apagar de onde a negociação veio (Salesforce/Focco)
        f.origem, f.orcamento_externo_id, f.origem_externa_id = origem_preservada
    f.coligada_id = coligada_id
    f.filial_id = filial.id
    db.flush()

    regra = fluxos.regra(m)
    f.itens.clear()
    for numero_item, entrada in enumerate(dados.itens, start=1):
        produto = db.get(Produto, entrada.produto_id) if entrada.produto_id else None
        if entrada.produto_id and produto is None:
            raise RegraNegocio(f"Produto do item {numero_item} não encontrado")
        if entrada.ambiente_id:
            ambiente = db.get(Ambiente, entrada.ambiente_id)
            if ambiente is None or ambiente.dossie_id != f.dossie_id:
                raise RegraNegocio(f"Ambiente do item {numero_item} não pertence ao dossiê")
        elif regra.exige_ambientes:
            raise RegraNegocio(f"{m.nome}: item {numero_item} precisa estar ligado a um ambiente do projeto")
        preco_tabela = entrada.preco_tabela if entrada.preco_tabela is not None else (
            produto.preco_venda if produto else ZERO)
        negociado = entrada.preco_negociado if entrada.preco_negociado is not None else preco_tabela
        custo = entrada.custo_unitario
        if custo is None and produto is not None and produto.custo:
            custo = produto.custo
        f.itens.append(FormalizacaoItem(
            item=numero_item, ambiente_id=entrada.ambiente_id, produto_id=entrada.produto_id,
            descricao=(entrada.descricao or (produto.descricao if produto else ""))[:200],
            acabamento=entrada.acabamento,
            unidade=(entrada.unidade or (produto.unidade if produto else "UN"))[:6],
            quantidade=entrada.quantidade, quantidade_por_embalagem=entrada.quantidade_por_embalagem,
            embalagens=entrada.embalagens, lote=entrada.lote, tonalidade=entrada.tonalidade,
            largura_cm=entrada.largura_cm, altura_cm=entrada.altura_cm,
            profundidade_cm=entrada.profundidade_cm, acionamento=entrada.acionamento,
            medidas_aprovadas=entrada.medidas_aprovadas,
            preco_tabela=preco_tabela, desconto_percentual=entrada.desconto_percentual,
            preco_negociado=negociado, custo_unitario=custo,
            tributos_estimados=entrada.tributos_estimados, frete_rateado=entrada.frete_rateado,
            origem_atendimento=entrada.origem_atendimento, fornecedor_id=entrada.fornecedor_id,
            condicao_peca=entrada.condicao_peca, autorizacao_mostruario=entrada.autorizacao_mostruario,
            previsao_entrega=entrada.previsao_entrega, observacao=entrada.observacao,
            external_quote_line_id=entrada.external_quote_line_id))
    db.flush()
    totalizar(db, f)
    sincronizar_participantes(db, f)
    if not f.eventos:
        _evento(db, f, "CRIAR", None, RASCUNHO, usuario_id, motivo="Rascunho criado")
    db.flush()
    return f


# ---- validação (matriz do briefing) -------------------------------------------------

def validar(db: Session, f: Formalizacao) -> dict:
    """Checklist completo da formalização. Devolve bloqueios (impedem avançar) e avisos."""
    regra = regra_da_formalizacao(db, f)
    bloqueios: list[str] = []
    avisos: list[str] = []

    if not f.itens:
        bloqueios.append("Formalização sem itens")
    if f.valor_liquido <= 0:
        bloqueios.append("Valor líquido zerado")
    cliente = db.get(Parceiro, f.cliente_id)
    if cliente is None or not cliente.ativo:
        bloqueios.append("Cliente inativo ou inexistente")
    elif cliente.bloqueado:
        bloqueios.append(f"Cliente {cliente.nome} está bloqueado")
    if not f.condicao_pagamento_id:
        bloqueios.append("Informe a condição de pagamento")

    for item in f.itens:
        prefixo = f"Item {item.item} ({item.descricao[:40]})"
        if regra.exige_custo_para_margem and not item.custo_unitario:
            bloqueios.append(f"{prefixo}: custo ausente — margem não pode ser aprovada")
        if regra.exige_conferencia_lote:
            if not item.quantidade_por_embalagem:
                bloqueios.append(f"{prefixo}: informe a quantidade por embalagem (caixa)")
            elif item.quantidade % item.quantidade_por_embalagem != 0:
                bloqueios.append(f"{prefixo}: quantidade {item.quantidade} não fecha caixa de "
                                 f"{item.quantidade_por_embalagem}")
            if not item.lote:
                avisos.append(f"{prefixo}: lote não informado")
            if not item.tonalidade:
                avisos.append(f"{prefixo}: tonalidade não informada")
        if regra.exige_medidas_item:
            if not (item.largura_cm and item.altura_cm):
                bloqueios.append(f"{prefixo}: largura e altura são obrigatórias para venda sob medida")
            elif not item.medidas_aprovadas:
                bloqueios.append(f"{prefixo}: medidas precisam ser aprovadas antes de produzir")
            if not item.acionamento:
                avisos.append(f"{prefixo}: acionamento não especificado")
        if item.origem_atendimento in (MOSTRUARIO, EXPOSICAO):
            if not regra.permite_mostruario:
                bloqueios.append(f"{prefixo}: a marca não permite venda de mostruário/exposição")
            if not item.condicao_peca:
                bloqueios.append(f"{prefixo}: informe a condição da peça de mostruário")
            if not item.autorizacao_mostruario:
                bloqueios.append(f"{prefixo}: venda de mostruário exige autorização registrada")
        if item.origem_atendimento in (ENCOMENDA, FABRICA) and not item.fornecedor_id:
            avisos.append(f"{prefixo}: fornecedor não definido para encomenda")
        if item.preco_negociado <= 0:
            bloqueios.append(f"{prefixo}: preço negociado zerado")

    if regra.exige_ambientes and any(not i.ambiente_id for i in f.itens):
        bloqueios.append("Fluxo por ambiente: todo item precisa de ambiente")
    if regra.exige_medicao:
        medicoes = list(db.scalars(select(Medicao).where(Medicao.formalizacao_id == f.id)))
        if not medicoes:
            bloqueios.append("Fluxo exige medição em obra antes de formalizar")
        elif not any(m.situacao == "APROVADA" for m in medicoes):
            bloqueios.append("Medição registrada, mas nenhuma aprovada")
    margem_minima = regra.margem_minima
    if margem_minima is not None and float(f.margem_percentual) < margem_minima:
        if f.margem_aprovada_por:
            avisos.append(f"Margem {f.margem_percentual}% abaixo da mínima ({margem_minima}%), "
                          f"aprovada por exceção")
        else:
            bloqueios.append(f"Margem {f.margem_percentual}% abaixo da mínima da marca ({margem_minima}%): "
                             "precisa de aprovação de exceção")
    if f.orcamento_externo_id:
        divergencia = _divergencia_orcamento(db, f)
        if divergencia:
            avisos.append(divergencia)

    return {"formalizacao_id": f.id, "estado": f.estado, "fluxo": regra.resumo(),
            "bloqueios": bloqueios, "avisos": avisos, "pode_avancar": not bloqueios}


def _divergencia_orcamento(db: Session, f: Formalizacao) -> str | None:
    from app.modules.formalizacao.models import OrcamentoExterno

    orcamento = db.get(OrcamentoExterno, f.orcamento_externo_id)
    if orcamento is None:
        return None
    if q(orcamento.valor_total) != f.valor_liquido:
        return (f"Valor formalizado ({f.valor_liquido}) difere do orçamento {orcamento.origem} "
                f"{orcamento.external_quote_id} v{orcamento.versao} ({orcamento.valor_total})")
    return None


# ---- transições ---------------------------------------------------------------------

def enviar(db: Session, f: Formalizacao, usuario_id: int) -> dict:
    """Manda para conferência e abre as pendências dos setores que o fluxo exige."""
    if f.estado not in (RASCUNHO, DEVOLVIDA):
        raise RegraNegocio(f"Formalização em {f.estado} não pode ser enviada")
    resultado = validar(db, f)
    if resultado["bloqueios"]:
        raise RegraNegocio("Formalização com bloqueios: " + "; ".join(resultado["bloqueios"][:5]))
    regra = regra_da_formalizacao(db, f)
    anterior, f.estado = f.estado, EM_CONFERENCIA
    f.enviada_em = datetime.now()
    f.motivo = None
    totalizar(db, f)
    sincronizar_participantes(db, f)
    abrir_pendencia(db, f, "COMERCIAL", "CONFERENCIA_COMERCIAL",
                    "Conferir itens, condições e documentação da formalização",
                    "Conferir e encaminhar para aprovação")
    if regra.exige_conferencia_lote:
        abrir_pendencia(db, f, "ESTOQUE", "CONFERENCIA_LOTE",
                        "Conferir quantidades, caixas, lotes e tonalidades",
                        "Confirmar disponibilidade por lote")
    if any(i.origem_atendimento in (ENCOMENDA, FABRICA) for i in f.itens):
        abrir_pendencia(db, f, "COMPRAS", "PREVISAO_FORNECEDOR",
                        "Itens de encomenda/fábrica sem previsão confirmada",
                        "Atualizar prazo do fornecedor", criticidade="ALTA")
    _evento(db, f, "ENVIAR", anterior, f.estado, usuario_id, motivo="Enviada para conferência")
    db.flush()
    integracoes.publicar(db, "formalizacao.enviada", f"FORMALIZACAO:{f.id}", {
        "id": f.id, "numero": f.numero, "marca_id": f.marca_id, "valor": f.valor_liquido,
        "dossie_id": f.dossie_id})
    return {**resultado, "estado": f.estado}


def devolver(db: Session, f: Formalizacao, usuario_id: int, motivo: str, setor: str = "COMERCIAL"
             ) -> Formalizacao:
    if f.estado in ENCERRADAS or f.estado == RASCUNHO:
        raise RegraNegocio(f"Formalização em {f.estado} não pode ser devolvida")
    anterior, f.estado = f.estado, DEVOLVIDA
    f.motivo = motivo[:255]
    abrir_pendencia(db, f, "COMERCIAL", "CORRECAO", f"Devolvida por {setor}: {motivo}",
                    "Corrigir e reenviar", criticidade="ALTA")
    _evento(db, f, "DEVOLVER", anterior, f.estado, usuario_id, setor=setor, motivo=motivo)
    db.flush()
    return f


def conferir(db: Session, f: Formalizacao, usuario_id: int, documentacao_ok: bool = True,
             observacao: str | None = None) -> Formalizacao:
    """Conferência comercial: fecha a pendência do setor e decide se falta documentação."""
    if f.estado != EM_CONFERENCIA:
        raise RegraNegocio(f"Conferência só a partir de {EM_CONFERENCIA} (estado atual: {f.estado})")
    resultado = validar(db, f)
    if resultado["bloqueios"]:
        raise RegraNegocio("Conferência recusada: " + "; ".join(resultado["bloqueios"][:5]))
    resolver_pendencias(db, f, setor="COMERCIAL", tipo="CONFERENCIA_COMERCIAL", usuario_id=usuario_id,
                        resolucao=observacao or "Conferida")
    anterior = f.estado
    if not documentacao_ok:
        f.estado = AGUARDANDO_DOCUMENTACAO
        abrir_pendencia(db, f, "COMERCIAL", "DOCUMENTACAO", "Documentação do cliente pendente",
                        "Anexar documentos e reenviar", criticidade="ALTA")
    else:
        f.estado = APROVACAO_COMERCIAL
        abrir_pendencia(db, f, "COMERCIAL", "APROVACAO_COMERCIAL",
                        "Aprovação comercial (desconto, margem e condições)", "Aprovar ou devolver")
    _evento(db, f, "CONFERIR", anterior, f.estado, usuario_id, motivo=observacao)
    db.flush()
    return f


def documentacao_recebida(db: Session, f: Formalizacao, usuario_id: int, observacao: str | None = None
                          ) -> Formalizacao:
    if f.estado != AGUARDANDO_DOCUMENTACAO:
        raise RegraNegocio(f"Formalização em {f.estado} não aguarda documentação")
    resolver_pendencias(db, f, setor="COMERCIAL", tipo="DOCUMENTACAO", usuario_id=usuario_id,
                        resolucao=observacao or "Documentação recebida")
    anterior, f.estado = f.estado, APROVACAO_COMERCIAL
    abrir_pendencia(db, f, "COMERCIAL", "APROVACAO_COMERCIAL", "Aprovação comercial", "Aprovar ou devolver")
    _evento(db, f, "DOCUMENTACAO", anterior, f.estado, usuario_id, motivo=observacao)
    db.flush()
    return f


def aprovar_margem(db: Session, f: Formalizacao, usuario_id: int, justificativa: str) -> Formalizacao:
    """Exceção de margem: registrada com quem autorizou, sem a qual a aprovação comercial não passa."""
    regra = regra_da_formalizacao(db, f)
    if regra.exige_custo_para_margem and any(not i.custo_unitario for i in f.itens):
        raise RegraNegocio("Há item sem custo: a margem não pode ser aprovada")
    f.margem_aprovada_por = usuario_id
    _evento(db, f, "APROVAR_MARGEM", f.estado, f.estado, usuario_id, setor="COMERCIAL",
            motivo=f"Margem {f.margem_percentual}%: {justificativa}")
    db.flush()
    return f


def aprovar_comercial(db: Session, f: Formalizacao, usuario_id: int, parecer: str | None = None
                      ) -> Formalizacao:
    if f.estado != APROVACAO_COMERCIAL:
        raise RegraNegocio(f"Formalização em {f.estado} não está em aprovação comercial")
    resultado = validar(db, f)
    if resultado["bloqueios"]:
        raise RegraNegocio("Aprovação comercial recusada: " + "; ".join(resultado["bloqueios"][:5]))
    f.liberacao_comercial_por = usuario_id
    f.liberacao_comercial_em = datetime.now()
    f.liberacao_comercial_parecer = (parecer or "Aprovado")[:255]
    resolver_pendencias(db, f, setor="COMERCIAL", tipo="APROVACAO_COMERCIAL", usuario_id=usuario_id,
                        resolucao=f.liberacao_comercial_parecer)
    anterior, f.estado = f.estado, APROVACAO_FINANCEIRA
    abrir_pendencia(db, f, "FINANCEIRO", "LIBERACAO_FINANCEIRA",
                    "Analisar crédito, entrada e condições de recebimento", "Liberar ou devolver",
                    criticidade="ALTA")
    _evento(db, f, "APROVAR_COMERCIAL", anterior, f.estado, usuario_id, motivo=parecer)
    db.flush()
    return f


def aprovar_financeira(db: Session, f: Formalizacao, usuario_id: int, parecer: str | None = None,
                       entrada_confirmada: bool = False) -> Formalizacao:
    """Liberação financeira: crédito do cliente e, quando o fluxo exige, a entrada confirmada."""
    if f.estado != APROVACAO_FINANCEIRA:
        raise RegraNegocio(f"Formalização em {f.estado} não está em aprovação financeira")
    cliente = db.get(Parceiro, f.cliente_id)
    if cliente is not None:
        financeiro.analisar_credito(db, cliente, f.valor_liquido, coligada_id=f.coligada_id)  # claude-2 — CL03
    regra = regra_da_formalizacao(db, f)
    if regra.entrada_antes_da_compra and f.valor_entrada > 0 and not entrada_confirmada:
        abrir_pendencia(db, f, "FINANCEIRO", "ENTRADA", f"Entrada de {f.valor_entrada} não confirmada",
                        "Conferir recebimento da entrada", criticidade="ALTA")
        raise RegraNegocio("Entrada ainda não confirmada: o fluxo desta marca exige a entrada antes de "
                           "liberar a compra/produção")
    f.liberacao_financeira_por = usuario_id
    f.liberacao_financeira_em = datetime.now()
    f.liberacao_financeira_parecer = (parecer or "Liberado")[:255]
    if entrada_confirmada and f.valor_entrada > 0:
        # registra a conferência como documento: o título da entrada pode pertencer a outro sistema
        vincular_documento(db, f, "ENTRADA", f"ENTRADA-{f.numero}-{f.versao}",
                           f.contrato_origem or "ERP", valor=f.valor_entrada, data=date.today(),
                           situacao="CONFERIDA", observacao=f.liberacao_financeira_parecer)
    resolver_pendencias(db, f, setor="FINANCEIRO", usuario_id=usuario_id,
                        resolucao=f.liberacao_financeira_parecer)
    anterior, f.estado = f.estado, AGUARDANDO_ASSINATURA
    abrir_pendencia(db, f, "COMERCIAL", "ASSINATURA", "Contrato aguardando assinatura do cliente",
                    "Colher assinatura e registrar")
    _evento(db, f, "APROVAR_FINANCEIRA", anterior, f.estado, usuario_id, setor="FINANCEIRO", motivo=parecer)
    db.flush()
    return f


def registrar_contrato(db: Session, f: Formalizacao, *, numero: str, modelo: str | None,
                       sistema_dono: str, assinantes: str | None, assinado_em: date | None,
                       usuario_id: int) -> Formalizacao:
    """Registra o contrato. Se ele é de outro sistema (Focco), aqui fica o vínculo, não uma cópia."""
    if f.estado not in (AGUARDANDO_ASSINATURA, APROVACAO_FINANCEIRA, REVISAO_TECNICA):
        raise RegraNegocio(f"Formalização em {f.estado} não aceita registro de contrato")
    f.contrato_numero = numero[:40]
    f.contrato_modelo = (modelo or "")[:60] or None
    f.contrato_origem = sistema_dono
    f.assinantes = (assinantes or "")[:255] or None
    f.assinado_em = assinado_em
    vincular_documento(db, f, "CONTRATO", numero, sistema_dono, valor=f.valor_liquido, data=assinado_em,
                       situacao="ASSINADO" if assinado_em else "PENDENTE")
    _evento(db, f, "CONTRATO", f.estado, f.estado, usuario_id,
            motivo=f"Contrato {numero} ({sistema_dono}){' assinado' if assinado_em else ''}")
    db.flush()
    return f


def assinar(db: Session, f: Formalizacao, usuario_id: int, assinado_em: date | None = None
            ) -> Formalizacao:
    """Assinatura colhida. **Não** libera a fábrica por si: quem libera é a etapa seguinte do fluxo."""
    if f.estado != AGUARDANDO_ASSINATURA:
        raise RegraNegocio(f"Formalização em {f.estado} não aguarda assinatura")
    if not f.contrato_numero:
        raise RegraNegocio("Registre o contrato antes da assinatura")
    f.assinado_em = assinado_em or date.today()
    resolver_pendencias(db, f, setor="COMERCIAL", tipo="ASSINATURA", usuario_id=usuario_id,
                        resolucao="Contrato assinado")
    vincular_documento(db, f, "CONTRATO", f.contrato_numero, f.contrato_origem or "ERP",
                       valor=f.valor_liquido, data=f.assinado_em, situacao="ASSINADO")
    regra = regra_da_formalizacao(db, f)
    anterior = f.estado
    if regra.exige_revisao_tecnica:
        f.estado = REVISAO_TECNICA
        dossie = db.get(DossieProjeto, f.dossie_id)
        ambientes = {i.ambiente_id for i in f.itens if i.ambiente_id}
        for ambiente_id in sorted(ambientes) or [None]:
            if not db.scalar(select(RevisaoTecnica).where(RevisaoTecnica.formalizacao_id == f.id,
                                                          RevisaoTecnica.ambiente_id == ambiente_id)):
                db.add(RevisaoTecnica(formalizacao_id=f.id, ambiente_id=ambiente_id, situacao="PENDENTE"))
        abrir_pendencia(db, f, "REVISAO_TECNICA", "REVISAO_AMBIENTE",
                        f"Revisar {len(ambientes) or 1} ambiente(s) antes de liberar a fábrica",
                        "Aprovar ou apontar divergência", criticidade="ALTA")
        motivo = "Assinado; segue para revisão técnica dos ambientes (fábrica ainda não liberada)"
    else:
        f.estado = LIBERADA
        motivo = "Assinado; liberado para suprimentos/expedição"
    _evento(db, f, "ASSINAR", anterior, f.estado, usuario_id, motivo=motivo)
    db.flush()
    return f


# ---- medição e revisão técnica ------------------------------------------------------

def registrar_medicao(db: Session, f: Formalizacao, dados, usuario_id: int) -> Medicao:
    medicao = Medicao(formalizacao_id=f.id, ambiente_id=dados.ambiente_id,
                      data_prevista=dados.data_prevista, data_execucao=dados.data_execucao,
                      responsavel=dados.responsavel,
                      medidas=json.dumps(dados.medidas, ensure_ascii=False) if dados.medidas else None,
                      situacao=dados.situacao, observacao=dados.observacao)
    if dados.situacao == "APROVADA":
        medicao.aprovada_por = usuario_id
    db.add(medicao)
    _evento(db, f, "MEDICAO", f.estado, f.estado, usuario_id, setor="MONTAGEM",
            motivo=f"Medição {dados.situacao}")
    db.flush()
    return medicao


def aprovar_medicao(db: Session, medicao: Medicao, usuario_id: int) -> Medicao:
    medicao.situacao = "APROVADA"
    medicao.aprovada_por = usuario_id
    db.flush()
    return medicao


def concluir_revisao(db: Session, revisao: RevisaoTecnica, *, situacao: str, divergencias: str | None,
                     valor_divergencia: Decimal | None, exige_aditivo: bool, usuario_id: int
                     ) -> RevisaoTecnica:
    """Revisão de ambiente. Divergência que exige aditivo trava a liberação até o complementar existir."""
    f = db.get(Formalizacao, revisao.formalizacao_id)
    if f is None:
        raise RegraNegocio("Formalização da revisão não encontrada")
    if f.estado != REVISAO_TECNICA:
        raise RegraNegocio(f"Formalização em {f.estado} não está em revisão técnica")
    if situacao not in ("APROVADA", "DIVERGENTE"):
        raise RegraNegocio("Situação da revisão deve ser APROVADA ou DIVERGENTE")
    if situacao == "DIVERGENTE" and not (divergencias or "").strip():
        raise RegraNegocio("Descreva a divergência encontrada")
    revisao.situacao = situacao
    revisao.revisor_id = usuario_id
    revisao.data = date.today()
    revisao.divergencias = divergencias
    revisao.valor_divergencia = valor_divergencia
    revisao.exige_aditivo = exige_aditivo and situacao == "DIVERGENTE"
    if revisao.exige_aditivo:
        abrir_pendencia(db, f, "REVISAO_TECNICA", "ADITIVO_NECESSARIO",
                        f"Divergência exige contrato complementar: {divergencias[:150]}",
                        "Gerar aditivo e reaprovar", criticidade="CRITICA")
    _evento(db, f, "REVISAO_TECNICA", f.estado, f.estado, usuario_id, setor="REVISAO_TECNICA",
            motivo=f"Ambiente {revisao.ambiente_id}: {situacao}"
                   + (f" — {divergencias[:150]}" if divergencias else ""))
    db.flush()
    return revisao


def _revisoes_pendentes(db: Session, f: Formalizacao) -> list[RevisaoTecnica]:
    return [r for r in db.scalars(select(RevisaoTecnica).where(RevisaoTecnica.formalizacao_id == f.id))
            if r.situacao != "APROVADA"]


def liberar_producao(db: Session, f: Formalizacao, usuario_id: int) -> Formalizacao:
    """A regra central do fluxo de planejados: contrato assinado **não** é pedido à fábrica.

    Só libera com liberação comercial, liberação financeira, assinatura, revisões aprovadas (quando a marca
    exige) e entrada confirmada (quando o fluxo exige).
    """
    if f.estado not in (REVISAO_TECNICA, LIBERADA, EM_SUPRIMENTOS):
        raise RegraNegocio(f"Formalização em {f.estado} não está pronta para liberação de produção")
    regra = regra_da_formalizacao(db, f)
    faltas = []
    if not f.liberacao_comercial_em:
        faltas.append("liberação comercial")
    if not f.liberacao_financeira_em:
        faltas.append("liberação financeira")
    if not f.assinado_em:
        faltas.append("assinatura do contrato")
    if regra.exige_revisao_tecnica:
        pendentes = _revisoes_pendentes(db, f)
        if pendentes:
            divergentes = [r for r in pendentes if r.situacao == "DIVERGENTE"]
            if any(r.exige_aditivo and not r.aditivo_id for r in divergentes):
                faltas.append("contrato complementar da divergência de revisão")
            else:
                faltas.append(f"revisão técnica de {len(pendentes)} ambiente(s)")
    if regra.exige_medicao:
        medicoes = list(db.scalars(select(Medicao).where(Medicao.formalizacao_id == f.id)))
        if not any(m.situacao == "APROVADA" for m in medicoes):
            faltas.append("medição aprovada")
    if regra.entrada_antes_da_compra and f.valor_entrada > 0 and not _entrada_recebida(db, f):
        faltas.append("entrada recebida")
    if faltas:
        raise RegraNegocio("Produção não liberada — falta: " + ", ".join(faltas))

    anterior = f.estado
    if f.estado == REVISAO_TECNICA:  # fluxos já liberados na assinatura não regridem de estado
        f.estado = LIBERADA
    f.liberada_producao_em = f.liberada_producao_em or datetime.now()
    f.formalizada_em = f.formalizada_em or datetime.now()
    resolver_pendencias(db, f, setor="REVISAO_TECNICA", usuario_id=usuario_id, resolucao="Revisão concluída")
    if any(i.origem_atendimento in (ENCOMENDA, FABRICA) for i in f.itens):
        abrir_pendencia(db, f, "COMPRAS", "PEDIDO_FORNECEDOR",
                        "Emitir pedido ao fornecedor/fábrica dos itens liberados",
                        "Registrar pedido e previsão", criticidade="ALTA")
    if any(i.origem_atendimento in (ESTOQUE, MOSTRUARIO, EXPOSICAO) for i in f.itens):
        abrir_pendencia(db, f, "ESTOQUE", "RESERVA", "Reservar itens de pronta entrega",
                        "Confirmar reserva e separação")
    _evento(db, f, "LIBERAR_PRODUCAO", anterior, f.estado, usuario_id, setor="COMERCIAL",
            motivo="Liberada para suprimentos/produção")
    db.flush()
    integracoes.publicar(db, "formalizacao.liberada", f"FORMALIZACAO:{f.id}", {
        "id": f.id, "numero": f.numero, "marca_id": f.marca_id, "valor": f.valor_liquido})
    from app.modules.integracoes import fluxos
    fluxos.f02_formalizacao_liberada(db, f)
    return f


def _entrada_recebida(db: Session, f: Formalizacao) -> bool:
    """Entrada recebida = baixa nos títulos nossos **ou** conferência registrada pelo financeiro.

    Nem todo título é do ERP: em marcas que operam no Focco, a entrada é conferida lá e aqui fica a
    evidência da conferência, com autor e parecer.
    """
    recebido = ZERO
    for doc in f.documentos:
        if doc.tipo == "ENTRADA" and doc.situacao == "CONFERIDA":
            recebido += doc.valor or ZERO
        elif doc.tipo == "TITULO" and doc.registro_id:
            titulo = db.get(Titulo, doc.registro_id)
            if titulo:
                recebido += titulo.valor_baixado
    return recebido >= f.valor_entrada


# ---- suprimentos, estoque e faturamento ---------------------------------------------

def registrar_pedido_fornecedor(db: Session, f: Formalizacao, *, item_numero: int, identificador: str | None,
                                sistema_dono: str, fornecedor_id: int | None, quantidade: Decimal,
                                previsao: date | None, usuario_id: int, condicao_pagamento_id: int | None = None,
                                preco_unitario: Decimal | None = None,
                                local_id: int | None = None) -> FormalizacaoItem:
    """Pedido à fábrica/fornecedor. No ERP vira uma OC real pelo Compras (`compras.service.emitir_pedido_direto`),
    ligada de volta à formalização; em outro sistema (Focco, portal do fornecedor) fica o vínculo e a previsão."""
    if f.estado not in (LIBERADA, EM_SUPRIMENTOS, EM_EXPEDICAO, EM_ENTREGA, EM_MONTAGEM):
        raise RegraNegocio(f"Formalização em {f.estado} não permite pedido ao fornecedor")
    item = next((i for i in f.itens if i.item == item_numero), None)
    if item is None:
        raise RegraNegocio(f"Item {item_numero} não existe na formalização")
    if quantidade <= 0 or quantidade > item.quantidade - item.quantidade_comprada:
        raise RegraNegocio(f"Quantidade inválida: pendente de compra é "
                           f"{item.quantidade - item.quantidade_comprada}")
    fornecedor_id = fornecedor_id or item.fornecedor_id
    registro_id = valor = None
    if sistema_dono == "ERP":
        oc = _emitir_oc(db, f, item, fornecedor_id, quantidade, previsao, usuario_id, condicao_pagamento_id,
                        preco_unitario, local_id)
        identificador, registro_id, valor = str(oc.numero), oc.id, oc.valor_total
    elif not (identificador or "").strip():
        raise RegraNegocio(f"Informe o número do pedido no {sistema_dono}")
    item.quantidade_comprada = q(item.quantidade_comprada + quantidade, 4)
    item.fornecedor_id = fornecedor_id
    item.previsao_entrega = previsao or item.previsao_entrega
    f.pedido_compra_externo = identificador[:40]
    if f.estado == LIBERADA:
        f.estado = EM_SUPRIMENTOS
    vincular_documento(db, f, "PEDIDO_COMPRA", identificador, sistema_dono, registro_id=registro_id, valor=valor,
                       data=date.today(), situacao="EMITIDO", observacao=f"Item {item_numero} · {quantidade}")
    resolver_pendencias(db, f, setor="COMPRAS", tipo="PEDIDO_FORNECEDOR", usuario_id=usuario_id,
                        resolucao=f"Pedido {identificador} emitido")
    resolver_pendencias(db, f, setor="COMPRAS", tipo="PREVISAO_FORNECEDOR", usuario_id=usuario_id,
                        resolucao=f"Previsão {previsao or 'informada'}")
    _evento(db, f, "PEDIDO_FORNECEDOR", f.estado, f.estado, usuario_id, setor="COMPRAS",
            motivo=f"Pedido {identificador} ({sistema_dono}) item {item_numero} qtd {quantidade}")
    db.flush()
    return item


def _emitir_oc(db: Session, f: Formalizacao, item: FormalizacaoItem, fornecedor_id: int | None,
               quantidade: Decimal, previsao: date | None, usuario_id: int, condicao_pagamento_id: int | None,
               preco_unitario: Decimal | None, local_id: int | None):
    """OC do item pelo Compras: fornecedor da venda, custo do item (ou o informado) e prazo pela previsão."""
    from app.modules.compras import service as compras
    if not fornecedor_id:
        raise RegraNegocio(f"Item {item.item}: informe o fornecedor/fábrica do pedido")
    preco = preco_unitario or item.custo_unitario
    if not preco or preco <= 0:
        raise RegraNegocio(f"Item {item.item}: sem custo unitário; informe o preço do fornecedor")
    prazo = max((previsao - date.today()).days, 0) if previsao else 0
    return compras.emitir_pedido_direto(
        db, db.get(Filial, f.filial_id), fornecedor_id=fornecedor_id, condicao_pagamento_id=condicao_pagamento_id,
        itens=[{"produto_id": item.produto_id, "descricao": item.descricao, "unidade": item.unidade,
                "quantidade": quantidade, "preco_unitario": preco}],
        titulo=f"Formalização {f.numero} — item {item.item}",
        origem=f"Pedido ao fornecedor da formalização {f.numero} (id {f.id}), item {item.item}",
        usuario_id=usuario_id, data_necessidade=previsao, prazo_entrega_dias=prazo, local_id=local_id)


def ultimo_pedido_compra(db: Session, item: FormalizacaoItem) -> dict:
    """OC do ERP gerada para o item (a mais recente), para a resposta da rota."""
    doc = db.scalar(select(DocumentoVinculado).where(
        DocumentoVinculado.formalizacao_id == item.formalizacao_id, DocumentoVinculado.tipo == "PEDIDO_COMPRA",
        DocumentoVinculado.sistema_dono == "ERP", DocumentoVinculado.registro_id.is_not(None),
        DocumentoVinculado.observacao.like(f"Item {item.item} ·%")).order_by(DocumentoVinculado.id.desc()).limit(1))
    return {"ordem_compra_id": doc.registro_id, "ordem_compra_numero": doc.identificador} if doc else {}


def reservar(db: Session, f: Formalizacao, usuario_id: int) -> dict:
    """Reserva (registro comercial) dos itens de pronta entrega, mostruário e exposição."""
    if f.estado not in (LIBERADA, EM_SUPRIMENTOS):
        raise RegraNegocio(f"Formalização em {f.estado} não permite reserva")
    reservados = []
    for item in f.itens:
        if item.origem_atendimento not in (ESTOQUE, MOSTRUARIO, EXPOSICAO):
            continue
        item.quantidade_reservada = item.quantidade
        reservados.append({"item": item.item, "descricao": item.descricao, "quantidade": item.quantidade,
                           "origem": item.origem_atendimento})
    if not reservados:
        raise RegraNegocio("Nenhum item de pronta entrega para reservar")
    resolver_pendencias(db, f, setor="ESTOQUE", tipo="RESERVA", usuario_id=usuario_id,
                        resolucao=f"{len(reservados)} item(ns) reservado(s)")
    if f.estado == LIBERADA:
        f.estado = EM_SUPRIMENTOS
    _evento(db, f, "RESERVAR", f.estado, f.estado, usuario_id, setor="ESTOQUE",
            motivo=f"{len(reservados)} item(ns) reservado(s)")
    db.flush()
    return {"reservados": reservados}


def gerar_pedido_venda(db: Session, f: Formalizacao, usuario_id: int, tipo_movimento_id: int | None = None,
                       local_id: int | None = None) -> Movimento:
    """Gera o pedido de venda no ERP (que fatura, movimenta estoque, financeiro, fiscal e contábil).

    Só itens com produto cadastrado entram; serviço e item sem cadastro ficam fora e viram pendência.
    """
    if f.estado not in (LIBERADA, EM_SUPRIMENTOS):
        raise RegraNegocio(f"Formalização em {f.estado} não gera pedido de venda")
    if f.movimento_id:
        raise RegraNegocio(f"Formalização já gerou o movimento {f.movimento_id}")
    itens = [i for i in f.itens if i.produto_id]
    if not itens:
        raise RegraNegocio("Nenhum item com produto cadastrado: resolva o cadastro antes de faturar")
    if len(itens) < len(f.itens):
        abrir_pendencia(db, f, "CADASTRO", "PRODUTO_SEM_CADASTRO",
                        f"{len(f.itens) - len(itens)} item(ns) sem produto cadastrado ficaram fora do pedido",
                        "Cadastrar produto e complementar o pedido")
    if tipo_movimento_id is None:
        tipo = db.scalars(select(TipoMovimento).where(
            TipoMovimento.classe == "VENDA", TipoMovimento.ativo,
            TipoMovimento.efeito_financeiro == "RECEBER").order_by(TipoMovimento.codigo)).first()
        if tipo is None:
            raise RegraNegocio("Nenhum tipo de movimento de venda configurado")
        tipo_movimento_id = tipo.id
    filial = db.get(Filial, f.filial_id)
    entrada = MovimentoIn(
        tipo_id=tipo_movimento_id, parceiro_id=f.cliente_id, condicao_pagamento_id=f.condicao_pagamento_id,
        tabela_preco_id=f.tabela_preco_id, local_id=local_id, valor_frete=f.valor_frete,
        observacao=f"Formalização {f.numero}/{f.versao} · dossiê {f.dossie_id}"[:2000],
        itens=[ItemIn(produto_id=i.produto_id, quantidade=i.quantidade,
                      preco_unitario=i.preco_negociado) for i in itens])
    movimento = movimentos.salvar(db, filial, entrada)
    db.flush()
    f.movimento_id = movimento.id
    f.estado = EM_EXPEDICAO
    vincular_documento(db, f, "MOVIMENTO", str(movimento.id), "ERP", registro_id=movimento.id,
                       valor=movimento.valor_total, data=movimento.data_emissao, situacao=movimento.status)
    abrir_pendencia(db, f, "FISCAL", "FATURAMENTO",
                    f"Pedido de venda {movimento.id} pronto para faturar/emitir NF-e",
                    "Aprovar e faturar o pedido")
    _evento(db, f, "PEDIDO_VENDA", LIBERADA, f.estado, usuario_id, setor="COMERCIAL",
            motivo=f"Pedido de venda {movimento.id} gerado com {len(itens)} item(ns)")
    db.flush()
    return movimento


def vincular_titulo_existente(db: Session, f: Formalizacao, *, identificador: str, sistema_dono: str,
                              valor: Decimal, vencimento: date | None, usuario_id: int
                              ) -> DocumentoVinculado:
    """Título que já existe em outro sistema (ex.: gerado pelo contrato no Focco): vincula, não recria."""
    doc = vincular_documento(db, f, "TITULO", identificador, sistema_dono, valor=valor, data=vencimento,
                             situacao="EM_ABERTO")
    _evento(db, f, "VINCULAR_TITULO", f.estado, f.estado, usuario_id, setor="FINANCEIRO",
            motivo=f"Título {identificador} de {sistema_dono} vinculado (não duplicado)")
    db.flush()
    return doc


def gerar_titulos(db: Session, f: Formalizacao, usuario_id: int) -> list[dict]:
    """Gera os títulos **somente se** nenhum sistema já for dono deles (anti-duplicação)."""
    existentes = [d for d in f.documentos if d.tipo == "TITULO"]
    de_fora = [d for d in existentes if d.sistema_dono != "ERP"]
    if de_fora:
        raise RegraNegocio(f"Título já existe em {de_fora[0].sistema_dono} "
                           f"({de_fora[0].identificador}): vincule em vez de criar outro")
    if existentes:
        return [{"identificador": d.identificador, "valor": d.valor, "reaproveitado": True}
                for d in existentes]
    if not f.movimento_id:
        raise RegraNegocio("Gere o pedido de venda antes dos títulos, ou vincule o título do outro sistema")
    titulos = financeiro.titulos_da_origem(db, "MOVIMENTO", f.movimento_id)
    if not titulos:
        raise RegraNegocio("O faturamento do pedido ainda não gerou títulos")
    saida = []
    for titulo in titulos:
        vincular_documento(db, f, "TITULO", f"{titulo.numero}/{titulo.parcela}", "ERP",
                           registro_id=titulo.id, valor=titulo.valor, data=titulo.vencimento,
                           situacao=titulo.status)
        saida.append({"identificador": f"{titulo.numero}/{titulo.parcela}", "valor": titulo.valor,
                      "vencimento": titulo.vencimento, "reaproveitado": False})
    _evento(db, f, "TITULOS", f.estado, f.estado, usuario_id, setor="FINANCEIRO",
            motivo=f"{len(saida)} título(s) vinculado(s) do faturamento")
    db.flush()
    return saida


# ---- entrega, montagem e aceite -----------------------------------------------------

def agendar(db: Session, f: Formalizacao, dados, usuario_id: int) -> Execucao:
    if f.estado in ENCERRADAS:
        raise RegraNegocio(f"Formalização em {f.estado} não aceita agendamento")
    regra = regra_da_formalizacao(db, f)
    if dados.tipo == "MONTAGEM" and not regra.exige_montagem:
        raise RegraNegocio("O fluxo desta marca não prevê montagem")
    if dados.tipo == "INSTALACAO" and not regra.exige_instalacao:
        raise RegraNegocio("O fluxo desta marca não prevê instalação")
    execucao = Execucao(formalizacao_id=f.id, ambiente_id=dados.ambiente_id, tipo=dados.tipo,
                        etapa=dados.etapa, data_prevista=dados.data_prevista, janela=dados.janela,
                        prestador=dados.prestador, transportadora_id=dados.transportadora_id,
                        situacao="AGENDADA", observacao=dados.observacao)
    db.add(execucao)
    if f.estado in (LIBERADA, EM_SUPRIMENTOS, EM_EXPEDICAO):
        f.estado = EM_ENTREGA if dados.tipo in ("ENTREGA", "RETIRADA") else EM_MONTAGEM
    abrir_pendencia(db, f, "LOGISTICA" if dados.tipo in ("ENTREGA", "RETIRADA") else "MONTAGEM",
                    f"EXECUCAO_{dados.tipo}", f"{dados.tipo.capitalize()} agendada para "
                    f"{dados.data_prevista or 'data a definir'}", "Executar e registrar o aceite")
    _evento(db, f, "AGENDAR", f.estado, f.estado, usuario_id,
            setor="LOGISTICA" if dados.tipo in ("ENTREGA", "RETIRADA") else "MONTAGEM",
            motivo=f"{dados.tipo} etapa {dados.etapa} agendada")
    db.flush()
    return execucao


def executar(db: Session, execucao: Execucao, dados, usuario_id: int) -> dict:
    """Registra a execução. Entrega parcial atualiza **somente** o que foi entregue e aceito."""
    f = db.get(Formalizacao, execucao.formalizacao_id)
    if f is None:
        raise RegraNegocio("Formalização não encontrada")
    if execucao.situacao in ("ACEITA", "CANCELADA"):
        raise RegraNegocio(f"Execução em {execucao.situacao} não pode ser registrada de novo")
    atualizados = []
    for linha in dados.itens:
        item = next((i for i in f.itens if i.item == linha.item), None)
        if item is None:
            raise RegraNegocio(f"Item {linha.item} não existe na formalização")
        pendente = item.quantidade - item.quantidade_entregue
        if linha.quantidade_entregue > pendente:
            raise RegraNegocio(f"Item {linha.item}: entrega de {linha.quantidade_entregue} maior que o "
                               f"pendente ({pendente})")
        if linha.quantidade_aceita + linha.quantidade_avariada > linha.quantidade_entregue:
            raise RegraNegocio(f"Item {linha.item}: aceito + avariado passa do entregue")
        item.quantidade_entregue = q(item.quantidade_entregue + linha.quantidade_entregue, 4)
        item.quantidade_aceita = q(item.quantidade_aceita + linha.quantidade_aceita, 4)
        item.quantidade_avariada = q(item.quantidade_avariada + linha.quantidade_avariada, 4)
        atualizados.append({"item": item.item, "entregue": item.quantidade_entregue,
                            "aceito": item.quantidade_aceita, "avariado": item.quantidade_avariada,
                            "saldo": q(item.quantidade - item.quantidade_entregue, 4)})
    execucao.situacao = "EXECUTADA"
    execucao.data_execucao = dados.data_execucao or date.today()
    execucao.ocorrencia = dados.ocorrencia
    execucao.evidencia = dados.evidencia
    if dados.ocorrencia:
        abrir_pendencia(db, f, "POS_VENDA", "OCORRENCIA_ENTREGA", dados.ocorrencia[:255],
                        "Tratar ocorrência com o cliente", criticidade="ALTA")
    _evento(db, f, "EXECUTAR", f.estado, f.estado, usuario_id,
            setor="LOGISTICA" if execucao.tipo in ("ENTREGA", "RETIRADA") else "MONTAGEM",
            motivo=f"{execucao.tipo} etapa {execucao.etapa} executada")
    db.flush()
    return {"execucao_id": execucao.id, "situacao": execucao.situacao, "itens": atualizados}


def aceitar(db: Session, execucao: Execucao, *, aceite_cliente: str, evidencia: str | None,
            usuario_id: int) -> Formalizacao:
    """Aceite do cliente. Com tudo aceito e sem pendência crítica, a formalização conclui."""
    f = db.get(Formalizacao, execucao.formalizacao_id)
    if f is None:
        raise RegraNegocio("Formalização não encontrada")
    if execucao.situacao != "EXECUTADA":
        raise RegraNegocio("Registre a execução antes do aceite")
    if not aceite_cliente.strip():
        raise RegraNegocio("Informe quem assinou o aceite")
    execucao.situacao = "ACEITA"
    execucao.aceite_cliente = aceite_cliente[:120]
    execucao.aceite_em = datetime.now()
    execucao.evidencia = evidencia or execucao.evidencia
    resolver_pendencias(db, f, setor="LOGISTICA", usuario_id=usuario_id, resolucao="Entrega aceita")
    resolver_pendencias(db, f, setor="MONTAGEM", usuario_id=usuario_id, resolucao="Serviço aceito")
    _evento(db, f, "ACEITE", f.estado, f.estado, usuario_id, motivo=f"Aceite de {aceite_cliente}")
    tudo_aceito = all(i.quantidade_aceita >= i.quantidade for i in f.itens)
    execucoes = list(db.scalars(select(Execucao).where(Execucao.formalizacao_id == f.id)))
    tudo_executado = all(e.situacao in ("ACEITA", "CANCELADA") for e in execucoes)
    if tudo_aceito and tudo_executado:
        anterior, f.estado = f.estado, CONCLUIDA
        f.encerrada_em = datetime.now()
        apurar_comissoes(db, f, usuario_id, gatilho="ENTREGA")
        _evento(db, f, "CONCLUIR", anterior, f.estado, usuario_id, motivo="Tudo entregue e aceito")
        integracoes.publicar(db, "formalizacao.concluida", f"FORMALIZACAO:{f.id}", {
            "id": f.id, "numero": f.numero, "valor": f.valor_liquido})
    db.flush()
    return f


def abrir_assistencia(db: Session, f: Formalizacao, dados, usuario_id: int) -> Execucao:
    """Pós-venda: assistência técnica mesmo depois da conclusão, sem reabrir a venda."""
    execucao = Execucao(formalizacao_id=f.id, ambiente_id=dados.ambiente_id, tipo="ASSISTENCIA",
                        etapa=dados.etapa, data_prevista=dados.data_prevista, janela=dados.janela,
                        prestador=dados.prestador, situacao="AGENDADA", observacao=dados.observacao)
    db.add(execucao)
    abrir_pendencia(db, f, "POS_VENDA", "ASSISTENCIA", dados.observacao or "Assistência técnica solicitada",
                    "Agendar e executar o atendimento", criticidade="ALTA")
    _evento(db, f, "ASSISTENCIA", f.estado, f.estado, usuario_id, setor="POS_VENDA",
            motivo=dados.observacao or "Assistência aberta")
    db.flush()
    return execucao


# ---- comissões ----------------------------------------------------------------------

def apurar_comissoes(db: Session, f: Formalizacao, usuario_id: int, gatilho: str = "FORMALIZACAO"
                     ) -> list[dict]:
    """Apura os participantes cujo gatilho ocorreu. Recebimento usa o valor efetivamente recebido."""
    recebido = ZERO
    for doc in f.documentos:
        if doc.tipo == "TITULO" and doc.registro_id:
            titulo = db.get(Titulo, doc.registro_id)
            if titulo:
                recebido += titulo.valor_baixado
    apurados = []
    for p in f.participantes:
        if p.estado in ("APURADA", "PAGA", "ESTORNADA") or p.gatilho != gatilho:
            continue
        if p.gatilho == "RECEBIMENTO":
            base = recebido if p.base_calculo == "VALOR_LIQUIDO" else q(
                recebido * (f.margem_percentual / 100)) if f.valor_liquido else ZERO
        else:
            base = f.margem_valor if p.base_calculo == "MARGEM" else f.valor_liquido
        p.valor_apurado = q(base * p.percentual / 100)
        p.estado = "APURADA"
        p.apurada_em = datetime.now()
        apurados.append({"papel": p.papel, "nome": p.nome, "percentual": p.percentual,
                         "base": p.base_calculo, "valor": p.valor_apurado})
    if apurados:
        _evento(db, f, "COMISSAO", f.estado, f.estado, usuario_id, setor="COMERCIAL",
                motivo=f"{len(apurados)} comissão(ões) apurada(s) por {gatilho}", visivel=False)
    db.flush()
    return apurados


def estornar_comissoes(db: Session, f: Formalizacao, usuario_id: int, motivo: str) -> int:
    quantidade = 0
    for p in f.participantes:
        if p.estado in ("PREVISTA", "ESTORNADA"):
            p.estado = "ESTORNADA"
            p.valor_apurado = ZERO
            p.observacao = motivo[:255]
            continue
        p.estado = "ESTORNADA"
        p.valor_apurado = ZERO
        p.observacao = motivo[:255]
        quantidade += 1
    if quantidade:
        _evento(db, f, "ESTORNO_COMISSAO", f.estado, f.estado, usuario_id, setor="COMERCIAL",
                motivo=motivo, visivel=False)
    db.flush()
    return quantidade


# ---- cancelamento, distrato e aditivo -----------------------------------------------

def cancelar(db: Session, f: Formalizacao, motivo: str, usuario_id: int, autorizacao: str | None = None
             ) -> Formalizacao:
    """Cancelamento. Com pedido à fábrica já emitido, exige autorização explícita (há custo envolvido)."""
    if f.estado in ENCERRADAS:
        raise RegraNegocio(f"Formalização já está {f.estado}")
    if f.estado == CONCLUIDA:
        raise RegraNegocio("Formalização concluída: use distrato/devolução")
    comprados = [i for i in f.itens if i.quantidade_comprada > 0]
    entregues = [i for i in f.itens if i.quantidade_entregue > 0]
    if entregues:
        raise RegraNegocio("Há item já entregue: trate por devolução/troca, não por cancelamento")
    if comprados and not (autorizacao or "").strip():
        raise RegraNegocio(f"{len(comprados)} item(ns) com pedido ao fornecedor já emitido: informe a "
                           "autorização do cancelamento e avalie as dependências (multa, frete, produção)")
    anterior, f.estado = f.estado, CANCELADA
    f.motivo = motivo[:255]
    f.encerrada_em = datetime.now()
    estornar_comissoes(db, f, usuario_id, f"Venda cancelada: {motivo}")
    for p in f.pendencias:
        if p.estado in ("ABERTA", "EM_ANDAMENTO"):
            p.estado = "CANCELADA"
            p.resolucao = "Formalização cancelada"
    if f.movimento_id:
        abrir_pendencia(db, f, "FISCAL", "CANCELAR_MOVIMENTO",
                        f"Cancelar o pedido/nota {f.movimento_id} no ERP", "Cancelar documento de origem",
                        criticidade="ALTA")
    ocs = [d.identificador for d in f.documentos
           if d.tipo == "PEDIDO_COMPRA" and d.sistema_dono == "ERP" and d.registro_id]
    if ocs:  # a OC tem custo com o fornecedor: o Compras decide cancelar ou renegociar
        abrir_pendencia(db, f, "COMPRAS", "CANCELAR_OC",
                        f"Cancelar ou renegociar a(s) OC(s) {', '.join(ocs)} no Compras",
                        "Cancelar a OC no Compras", criticidade="ALTA")
    _evento(db, f, "CANCELAR", anterior, f.estado, usuario_id,
            motivo=motivo + (f" | autorização: {autorizacao}" if autorizacao else ""))
    db.flush()
    integracoes.publicar(db, "formalizacao.cancelada", f"FORMALIZACAO:{f.id}", {
        "id": f.id, "numero": f.numero, "motivo": motivo})
    return f


def distratar(db: Session, f: Formalizacao, motivo: str, usuario_id: int) -> Formalizacao:
    if f.estado != CONCLUIDA and f.estado not in ABERTAS:
        raise RegraNegocio(f"Formalização em {f.estado} não pode ser distratada")
    if not f.contrato_numero:
        raise RegraNegocio("Distrato exige contrato registrado")
    anterior, f.estado = f.estado, DISTRATADA
    f.motivo = motivo[:255]
    f.encerrada_em = datetime.now()
    estornar_comissoes(db, f, usuario_id, f"Distrato: {motivo}")
    abrir_pendencia(db, f, "FINANCEIRO", "DISTRATO", f"Apurar devolução/retenção do distrato: {motivo}",
                    "Calcular valores e acertar com o cliente", criticidade="ALTA")
    _evento(db, f, "DISTRATAR", anterior, f.estado, usuario_id, motivo=motivo)
    db.flush()
    return f


def criar_aditivo(db: Session, f: Formalizacao, usuario_id: int, motivo: str,
                  revisao_id: int | None = None) -> Formalizacao:
    """Aditivo/complementar: nova versão vinculada, copiando itens — o documento original é preservado."""
    if f.estado in (RASCUNHO, CANCELADA, DISTRATADA, REPROVADA):
        raise RegraNegocio(f"Formalização em {f.estado} não precisa de aditivo")
    aditivo = Formalizacao(
        coligada_id=f.coligada_id, filial_id=f.filial_id, numero=f.numero, versao=f.versao + 1,
        dossie_id=f.dossie_id, marca_id=f.marca_id, loja_id=f.loja_id, estado=RASCUNHO,
        cliente_id=f.cliente_id, contratante_id=f.contratante_id,
        responsavel_financeiro_id=f.responsavel_financeiro_id, destinatario_id=f.destinatario_id,
        vendedor_id=f.vendedor_id, contato_obra=f.contato_obra, origem=f.origem,
        orcamento_externo_id=f.orcamento_externo_id, origem_externa_id=f.origem_externa_id,
        tabela_preco_id=f.tabela_preco_id, condicao_pagamento_id=f.condicao_pagamento_id,
        valor_entrada=ZERO, parcelas=f.parcelas, tipo_documento="ADITIVO",
        formalizacao_origem_id=f.id, data_necessidade=f.data_necessidade,
        endereco_entrega=f.endereco_entrega,
        observacao=f"Aditivo da formalização {f.numero}/{f.versao}: {motivo}")
    db.add(aditivo)
    db.flush()
    for item in f.itens:
        aditivo.itens.append(FormalizacaoItem(
            item=item.item, ambiente_id=item.ambiente_id, produto_id=item.produto_id,
            descricao=item.descricao, acabamento=item.acabamento, unidade=item.unidade,
            quantidade=item.quantidade, quantidade_por_embalagem=item.quantidade_por_embalagem,
            embalagens=item.embalagens, lote=item.lote, tonalidade=item.tonalidade,
            largura_cm=item.largura_cm, altura_cm=item.altura_cm, profundidade_cm=item.profundidade_cm,
            acionamento=item.acionamento, medidas_aprovadas=item.medidas_aprovadas,
            preco_tabela=item.preco_tabela, desconto_percentual=item.desconto_percentual,
            preco_negociado=item.preco_negociado, custo_unitario=item.custo_unitario,
            tributos_estimados=item.tributos_estimados, origem_atendimento=item.origem_atendimento,
            fornecedor_id=item.fornecedor_id, previsao_entrega=item.previsao_entrega))
    db.flush()
    totalizar(db, aditivo)
    sincronizar_participantes(db, aditivo)
    _evento(db, aditivo, "CRIAR_ADITIVO", None, RASCUNHO, usuario_id,
            motivo=f"Aditivo da formalização {f.numero}/{f.versao}: {motivo}")
    _evento(db, f, "ADITIVO_GERADO", f.estado, f.estado, usuario_id,
            motivo=f"Aditivo {aditivo.numero}/{aditivo.versao} criado: {motivo}")
    if revisao_id:
        revisao = db.get(RevisaoTecnica, revisao_id)
        if revisao and revisao.formalizacao_id == f.id:
            revisao.aditivo_id = aditivo.id
            resolver_pendencias(db, f, setor="REVISAO_TECNICA", tipo="ADITIVO_NECESSARIO",
                                usuario_id=usuario_id,
                                resolucao=f"Aditivo {aditivo.numero}/{aditivo.versao} criado")
    db.flush()
    return aditivo


# ---- painéis ------------------------------------------------------------------------

def painel(db: Session, coligada_id: int, usuario_id: int | None = None) -> dict:
    formalizacoes = list(db.scalars(select(Formalizacao).where(Formalizacao.coligada_id == coligada_id)))
    marcas = {m.id: m.codigo for m in db.scalars(select(Marca))}
    por_estado: dict[str, int] = {}
    por_marca: dict[str, dict] = {}
    carteira = ZERO
    for f in formalizacoes:
        por_estado[f.estado] = por_estado.get(f.estado, 0) + 1
        bloco = por_marca.setdefault(marcas.get(f.marca_id, "—"), {"quantidade": 0, "valor": ZERO})
        bloco["quantidade"] += 1
        if f.estado in ABERTAS:
            bloco["valor"] += f.valor_liquido
            carteira += f.valor_liquido
    pendencias = list(db.scalars(select(Pendencia).join(Formalizacao).where(
        Formalizacao.coligada_id == coligada_id, Pendencia.estado.in_(("ABERTA", "EM_ANDAMENTO")))))
    por_setor: dict[str, int] = {}
    atrasadas = 0
    hoje = date.today()
    for p in pendencias:
        por_setor[p.setor] = por_setor.get(p.setor, 0) + 1
        if p.prazo and p.prazo < hoje:
            atrasadas += 1
    return {
        "formalizacoes": len(formalizacoes), "por_estado": por_estado,
        "por_marca": [{"marca": nome, **{k: (q(v) if isinstance(v, Decimal) else v)
                                         for k, v in bloco.items()}}
                      for nome, bloco in sorted(por_marca.items())],
        "carteira_aberta": q(carteira),
        "pendencias_abertas": len(pendencias), "pendencias_por_setor": por_setor,
        "pendencias_atrasadas": atrasadas,
        "minhas": sum(1 for f in formalizacoes if usuario_id and f.vendedor_id == usuario_id),
        "dossies": db.scalar(select(func.count()).select_from(DossieProjeto)) or 0,
    }


def pendencias_gerais(db: Session, coligada_id: int, setor: str | None = None, marca_id: int | None = None,
                      criticidade: str | None = None, somente_abertas: bool = True) -> list[dict]:
    """O painel de pendências entre setores do briefing, com filtros e o histórico de cada uma."""
    stmt = select(Pendencia, Formalizacao).join(
        Formalizacao, Formalizacao.id == Pendencia.formalizacao_id).where(
        Formalizacao.coligada_id == coligada_id)
    if somente_abertas:
        stmt = stmt.where(Pendencia.estado.in_(("ABERTA", "EM_ANDAMENTO")))
    if setor:
        stmt = stmt.where(Pendencia.setor == setor.upper())
    if marca_id:
        stmt = stmt.where(Formalizacao.marca_id == marca_id)
    if criticidade:
        stmt = stmt.where(Pendencia.criticidade == criticidade.upper())
    marcas = {m.id: m.codigo for m in db.scalars(select(Marca))}
    hoje = date.today()
    saida = []
    for p, f in db.execute(stmt.order_by(Pendencia.criticidade.desc(), Pendencia.aberta_em)):
        saida.append({
            "pendencia_id": p.id, "formalizacao_id": f.id,
            "formalizacao": f"{f.numero}/{f.versao}", "marca": marcas.get(f.marca_id),
            "cliente_id": f.cliente_id, "estado_formalizacao": f.estado, "valor": f.valor_liquido,
            "setor": p.setor, "tipo": p.tipo, "pendencia": p.descricao, "proxima_acao": p.proxima_acao,
            "criticidade": p.criticidade, "responsavel_id": p.responsavel_id, "prazo": p.prazo,
            "atrasada": bool(p.prazo and p.prazo < hoje and p.estado != "RESOLVIDA"),
            "estado": p.estado, "aberta_em": p.aberta_em, "assumida_por_id": p.assumida_por_id,
            "assumida_em": p.assumida_em, "resolvida_em": p.resolvida_em, "resolucao": p.resolucao,
        })
    return saida


def assumir_pendencia(db: Session, p: Pendencia, usuario_id: int) -> Pendencia:
    if p.estado not in ("ABERTA", "EM_ANDAMENTO"):
        raise RegraNegocio(f"Pendência em {p.estado}")
    p.estado = "EM_ANDAMENTO"
    p.assumida_por_id = usuario_id
    p.assumida_em = datetime.now()
    db.flush()
    return p


def resolver_pendencia(db: Session, p: Pendencia, usuario_id: int, resolucao: str,
                       devolver_para: str | None = None) -> Pendencia:
    if p.estado in ("RESOLVIDA", "CANCELADA"):
        raise RegraNegocio(f"Pendência já está {p.estado}")
    if not resolucao.strip():
        raise RegraNegocio("Descreva a resolução")
    p.estado = "RESOLVIDA"
    p.resolvida_por_id = usuario_id
    p.resolvida_em = datetime.now()
    p.resolucao = resolucao[:255]
    p.devolvida_para = devolver_para
    f = db.get(Formalizacao, p.formalizacao_id)
    if f is not None:
        _evento(db, f, "PENDENCIA_RESOLVIDA", f.estado, f.estado, usuario_id, setor=p.setor,
                motivo=f"{p.tipo}: {resolucao}")
        if devolver_para:
            abrir_pendencia(db, f, devolver_para, f"DEVOLVIDA_DE_{p.setor}",
                            f"{p.setor} devolveu: {resolucao}", "Tratar e seguir o fluxo")
    db.flush()
    return p


def acompanhamento(db: Session, f: Formalizacao) -> dict:
    """A jornada completa da venda, do jeito que o vendedor e o cliente precisam ver."""
    db.refresh(f)  # itens, eventos, pendências e documentos podem ter mudado nesta mesma transação
    regra = regra_da_formalizacao(db, f)
    marcas = {m.id: m for m in db.scalars(select(Marca))}
    execucoes = list(db.scalars(select(Execucao).where(Execucao.formalizacao_id == f.id)
                                .order_by(Execucao.id)))
    revisoes = list(db.scalars(select(RevisaoTecnica).where(RevisaoTecnica.formalizacao_id == f.id)))
    medicoes = list(db.scalars(select(Medicao).where(Medicao.formalizacao_id == f.id)))
    linha = [{"data": e.data, "etapa": e.acao, "setor": e.setor, "estado": e.estado_posterior,
              "responsavel_id": e.usuario_id, "informacao": e.motivo} for e in f.eventos]
    for m in medicoes:
        linha.append({"data": m.criado_em, "etapa": "MEDICAO", "setor": "MONTAGEM",
                      "estado": m.situacao, "responsavel_id": m.aprovada_por,
                      "informacao": f"Medição {m.situacao}"})
    for r in revisoes:
        linha.append({"data": r.criado_em, "etapa": "REVISAO_TECNICA", "setor": "REVISAO_TECNICA",
                      "estado": r.situacao, "responsavel_id": r.revisor_id,
                      "informacao": r.divergencias or "Revisão de ambiente"})
    for e in execucoes:
        linha.append({"data": e.criado_em, "etapa": e.tipo, "setor": "LOGISTICA", "estado": e.situacao,
                      "responsavel_id": None,
                      "informacao": f"Etapa {e.etapa}"
                                    + (f" · aceite de {e.aceite_cliente}" if e.aceite_cliente else "")})
    return {
        "formalizacao": resumo(f, marcas.get(f.marca_id)),
        "fluxo": regra.resumo(),
        "etapa_atual": f.estado,
        "timeline": sorted(linha, key=lambda e: (e["data"] is None, e["data"])),
        "documentos": [{"tipo": d.tipo, "sistema_dono": d.sistema_dono, "identificador": d.identificador,
                        "valor": d.valor, "data": d.data, "situacao": d.situacao, "registro_id": d.registro_id}
                       for d in f.documentos],
        "pendencias": [{"setor": p.setor, "tipo": p.tipo, "descricao": p.descricao, "estado": p.estado,
                        "criticidade": p.criticidade, "proxima_acao": p.proxima_acao}
                       for p in f.pendencias],
        "participantes": [{"papel": p.papel, "nome": p.nome, "percentual": p.percentual,
                           "previsto": p.valor_previsto, "apurado": p.valor_apurado, "estado": p.estado}
                          for p in f.participantes],
        "execucoes": [{"id": e.id, "tipo": e.tipo, "etapa": e.etapa, "data_prevista": e.data_prevista,
                       "data_execucao": e.data_execucao, "situacao": e.situacao,
                       "aceite_cliente": e.aceite_cliente, "ocorrencia": e.ocorrencia}
                      for e in execucoes],
        "revisoes": [{"id": r.id, "ambiente_id": r.ambiente_id, "situacao": r.situacao,
                      "divergencias": r.divergencias, "exige_aditivo": r.exige_aditivo,
                      "aditivo_id": r.aditivo_id} for r in revisoes],
        "medicoes": [{"id": m.id, "ambiente_id": m.ambiente_id, "situacao": m.situacao,
                      "data_execucao": m.data_execucao} for m in medicoes],
        "itens": [{"item": i.item, "ambiente_id": i.ambiente_id, "descricao": i.descricao,
                   "quantidade": i.quantidade, "unidade": i.unidade, "valor_total": i.valor_total,
                   "origem_atendimento": i.origem_atendimento, "margem_percentual": i.margem_percentual,
                   "reservada": i.quantidade_reservada, "comprada": i.quantidade_comprada,
                   "entregue": i.quantidade_entregue, "aceita": i.quantidade_aceita,
                   "avariada": i.quantidade_avariada, "previsao_entrega": i.previsao_entrega}
                  for i in f.itens],
    }
