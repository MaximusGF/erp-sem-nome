"""Tabela de temporalidade, prazo de guarda e descarte em lote com termo (ERP-0403).

A classe documental define o prazo (anos a partir da criação ou da validade) e a destinação final. Vincular
uma classe recalcula o "guardar até", que nunca diminui. O descarte em lote só aceita documentos arquivados,
com prazo vencido, sem legal hold e de classe eliminável; quem pede não aprova. Na aprovação os bytes e o
texto indexado são apagados e é emitido o termo de eliminação com os hashes de cada versão.
"""
from datetime import date
from hashlib import sha256

from fastapi import HTTPException
from sqlalchemy import select

from app.common import RegraNegocio
from app.modules.core.service import proximo_numero_coligada
from app.modules.documentos import pdf, service
from app.modules.documentos.models import (
    ClasseDocumental, ClassificacaoDocumento, Documento, LoteDescarte, Versao,
)

PERMANENTE = date(9999, 12, 31)
ABERTOS = ("RASCUNHO", "EM_APROVACAO")


def obter_classe(db, id: int, coligada_id: int) -> ClasseDocumental:
    c = db.get(ClasseDocumental, id)
    if c is None or c.coligada_id != coligada_id:
        raise HTTPException(404, "Classe documental não encontrada")
    return c


def salvar_classe(db, coligada_id: int, dados, classe=None):
    if dados.destinacao == "ELIMINAR" and dados.prazo_anos < 1:
        raise RegraNegocio("Classe eliminável precisa de prazo de guarda de pelo menos 1 ano")
    if dados.fiscal and dados.destinacao == "ELIMINAR" and dados.prazo_anos < 5:
        raise RegraNegocio("Documento fiscal exige guarda mínima de 5 anos (CTN art. 173 e 195)")
    repetida = db.scalar(select(ClasseDocumental.id).where(ClasseDocumental.coligada_id == coligada_id,
                                                          ClasseDocumental.codigo == dados.codigo))
    if repetida and (classe is None or repetida != classe.id):
        raise RegraNegocio("Já existe classe documental com este código")
    if classe is None:
        classe = ClasseDocumental(coligada_id=coligada_id, **dados.model_dump())
        db.add(classe)
    else:
        if classe.prazo_anos > dados.prazo_anos and db.scalar(select(ClassificacaoDocumento.id).where(
                ClassificacaoDocumento.classe_id == classe.id).limit(1)):
            raise RegraNegocio("Classe com documentos vinculados não pode ter o prazo reduzido; crie nova classe")
        for k, v in dados.model_dump().items():
            setattr(classe, k, v)
    db.flush()
    return classe


def _somar_anos(d: date, anos: int) -> date:
    try:
        return d.replace(year=d.year + anos)
    except ValueError:  # 29/02
        return d.replace(year=d.year + anos, day=28)


def prazo_da_classe(classe: ClasseDocumental, doc: Documento) -> date:
    if classe.destinacao == "GUARDA_PERMANENTE":
        return PERMANENTE
    base = doc.validade if classe.evento_inicial == "VALIDADE" and doc.validade else doc.criado_em.date()
    return _somar_anos(base, classe.prazo_anos)


def aplicar_classe(db, doc: Documento, classe: ClasseDocumental, usuario_id: int, motivo: str):
    if not classe.ativo:
        raise RegraNegocio("Classe documental inativa")
    if doc.estado == "DESCARTADO":
        raise RegraNegocio("Documento já descartado")
    vinculo = db.scalar(select(ClassificacaoDocumento).where(ClassificacaoDocumento.documento_id == doc.id))
    if vinculo is None:
        vinculo = ClassificacaoDocumento(documento_id=doc.id, classe_id=classe.id, vinculado_por=usuario_id,
                                         vinculado_em=service.agora())
        db.add(vinculo)
    else:
        vinculo.classe_id, vinculo.vinculado_por, vinculo.vinculado_em = classe.id, usuario_id, service.agora()
    doc.reter_ate = max(doc.reter_ate, prazo_da_classe(classe, doc))
    doc.base_retencao = f"{classe.codigo} — {classe.base_legal}"[:255]
    service.evento(db, doc, usuario_id, "CLASSE_VINCULADA", f"{classe.codigo}: {motivo}")


def classe_do_documento(db, documento_id: int) -> ClasseDocumental | None:
    return db.scalar(select(ClasseDocumental).join(ClassificacaoDocumento,
                                                   ClassificacaoDocumento.classe_id == ClasseDocumental.id)
                     .where(ClassificacaoDocumento.documento_id == documento_id))


def estado_retencao(doc: Documento, classe: ClasseDocumental | None) -> str:
    if doc.estado == "DESCARTADO":
        return "DESCARTADO"
    if doc.legal_hold:
        return "LEGAL_HOLD"
    if (classe and classe.destinacao == "GUARDA_PERMANENTE") or doc.reter_ate >= PERMANENTE:
        return "PERMANENTE"
    if doc.reter_ate >= date.today():
        return "EM_GUARDA"
    return "ELEGIVEL" if doc.estado == "ARQUIVADO" else "VENCIDO"


def _em_lote_aberto(db, coligada_id: int, documento_id: int, exceto: int | None = None) -> str | None:
    for lote in db.scalars(select(LoteDescarte).where(LoteDescarte.coligada_id == coligada_id,
                                                      LoteDescarte.estado.in_(ABERTOS))):
        if lote.id != exceto and any(i["documento_id"] == documento_id for i in lote.itens):
            return lote.numero
    return None


def motivo_inelegivel(db, doc: Documento, coligada_id: int, lote_id: int | None = None) -> str | None:
    classe = classe_do_documento(db, doc.id)
    if doc.estado != "ARQUIVADO":
        return f"está {doc.estado}; só documento arquivado é descartado"
    if doc.legal_hold:
        return "está sob legal hold"
    if classe and classe.destinacao == "GUARDA_PERMANENTE":
        return f"classe {classe.codigo} é de guarda permanente"
    if doc.reter_ate >= date.today():
        return f"prazo de guarda vai até {doc.reter_ate:%d/%m/%Y}"
    numero = _em_lote_aberto(db, coligada_id, doc.id, lote_id)
    if numero:
        return f"já está no lote de descarte {numero}"
    return None


def _item(db, doc: Documento) -> dict:
    classe = classe_do_documento(db, doc.id)
    versoes = db.scalars(select(Versao).where(Versao.documento_id == doc.id).order_by(Versao.numero))
    return {"documento_id": doc.id, "titulo": doc.titulo, "tipo": doc.tipo, "reter_ate": doc.reter_ate.isoformat(),
            "classe": classe.codigo if classe else None, "base_retencao": doc.base_retencao,
            "versoes": [{"numero": v.numero, "nome": v.nome, "sha256": v.sha256} for v in versoes]}


def criar_lote(db, ctx, dados) -> LoteDescarte:
    docs = []
    for id in dict.fromkeys(dados.documentos):
        doc = service.obter(db, id, ctx, "gerir")
        motivo = motivo_inelegivel(db, doc, ctx.coligada.id)
        if motivo:
            raise RegraNegocio(f"Documento {doc.id} ({doc.titulo}) {motivo}")
        docs.append(doc)
    if not docs:
        raise RegraNegocio("Selecione ao menos um documento elegível para o descarte")
    if dados.classe_id:
        obter_classe(db, dados.classe_id, ctx.coligada.id)
    numero = proximo_numero_coligada(db, ctx.coligada.id, "DOC_DESCARTE")
    lote = LoteDescarte(coligada_id=ctx.coligada.id, numero=f"DESC-{numero:05d}", classe_id=dados.classe_id,
                        justificativa=dados.justificativa, itens=[_item(db, d) for d in docs],
                        solicitante_id=ctx.usuario.id)
    db.add(lote)
    db.flush()
    return lote


def obter_lote(db, id: int, coligada_id: int) -> LoteDescarte:
    lote = db.get(LoteDescarte, id)
    if lote is None or lote.coligada_id != coligada_id:
        raise HTTPException(404, "Lote de descarte não encontrado")
    return lote


def transicao_lote(db, ctx, lote: LoteDescarte, acao: str, parecer: str):
    if acao == "enviar":
        if lote.estado != "RASCUNHO":
            raise RegraNegocio("Só lote em rascunho vai para aprovação")
        lote.estado = "EM_APROVACAO"
    elif acao == "cancelar":
        if lote.estado not in ABERTOS:
            raise RegraNegocio("Lote já decidido não pode ser cancelado")
        if lote.solicitante_id != ctx.usuario.id and not ctx.usuario.admin:
            raise RegraNegocio("Somente quem pediu o descarte pode cancelá-lo")
        lote.estado = "CANCELADO"
    elif acao in ("aprovar", "reprovar"):
        if lote.estado != "EM_APROVACAO":
            raise RegraNegocio("Lote não está em aprovação")
        if lote.solicitante_id == ctx.usuario.id:
            raise RegraNegocio("O descarte deve ser aprovado por outra pessoa, diferente de quem pediu")
        if acao == "reprovar":
            lote.estado = "REPROVADO"
        else:
            executar(db, ctx, lote, parecer)
        lote.aprovador_id, lote.decidido_em = ctx.usuario.id, service.agora()
    else:
        raise RegraNegocio("Ação de descarte desconhecida")
    lote.parecer = parecer
    return lote


def executar(db, ctx, lote: LoteDescarte, parecer: str):
    docs = []
    for item in lote.itens:  # revalida: o hold ou a retenção podem ter mudado depois do pedido
        doc = db.get(Documento, item["documento_id"])
        motivo = motivo_inelegivel(db, doc, ctx.coligada.id, lote.id) if doc else "não existe mais"
        if motivo:
            raise RegraNegocio(f"Documento {item['documento_id']} ({item['titulo']}) {motivo}; reprove ou ajuste o lote")
        docs.append(doc)
    for doc in docs:
        service.eliminar_conteudo(db, doc)
        service.evento(db, doc, ctx.usuario.id, "DESCARTADO", f"Lote {lote.numero}: {parecer}")
    linhas = [["Documento", "Classe / base", "Guardar até", "Versões e SHA-256"]]
    for i in lote.itens:
        linhas.append([f"#{i['documento_id']} {i['titulo']}", f"{i['classe'] or '—'} / {i['base_retencao']}",
                       i["reter_ate"], "; ".join(f"v{v['numero']} {v['sha256']}" for v in i["versoes"])])
    from app.modules.core.models import Usuario
    solicitante, aprovador = db.get(Usuario, lote.solicitante_id), db.get(Usuario, ctx.usuario.id)
    termo = pdf.montar(f"Termo de eliminação de documentos {lote.numero}", cabecalho=ctx.coligada.razao_social,
                       paragrafos=[f"Justificativa: {lote.justificativa}",
                                   f"Solicitado por {solicitante.nome if solicitante else lote.solicitante_id}; "
                                   f"aprovado por {aprovador.nome if aprovador else ctx.usuario.id} em "
                                   f"{service.agora():%d/%m/%Y %H:%M} UTC. Parecer: {parecer}",
                                   "Os arquivos e o texto indexado foram eliminados. Permanecem os metadados, os "
                                   "hashes abaixo e a trilha de eventos de cada documento."],
                       tabelas=[("Documentos eliminados", linhas)], rodape=f"{lote.numero} · termo de eliminação")
    lote.termo, lote.termo_sha256 = termo, sha256(termo).hexdigest()
    lote.estado = "EXECUTADO"
