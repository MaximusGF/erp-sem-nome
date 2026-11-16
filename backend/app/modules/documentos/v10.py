"""claude-2 — V10 pacote E: documentos com origem, duplicidade, classificação sugerida, vínculo/QR e ciência.

AUT-054 (dossiê da competência), AUT-066 (classificação sugerida + fila), AUT-067 (índice por sha256 sem expor o que
o usuário não vê), AUT-069 (convite por e-mail, lembrete D-2 e expiração), AUT-070 e V10-DOC-04 (procedimento vigente
por entidade/QR, ciência e feedback), V10-DOC-01 (duplicidade, sugestão por regra e dado sensível) e V10-DOC-02
(aviso na publicação, ciência por versão, bloqueio com envelope em andamento).
Nada aqui lê imagem/PDF (OCR): isso depende de provedor externo.
"""
from __future__ import annotations

import re
import secrets
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.documentos import service
from app.modules.documentos.models import (
    Acesso, CienciaVersao, Documento, Envelope, RegraClassificacao, Signatario, Versao, VinculoDocumento,
)
from app.modules.seguranca.service import Contexto, perm

DOC = "DOC_DOCUMENTOS"
CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
MIMES_TEXTO = ("text/", "application/xml", "application/json")


# ---- duplicidade por hash (AUT-067, V10-DOC-01) ---------------------------------------------------------------

def duplicatas(db: Session, ctx: Contexto, sha: str, ignorar_documento_id: int | None = None) -> dict:
    """Documentos da coligada com o mesmo conteúdo. Só devolve os que o usuário pode ver; dos demais, só a contagem."""
    ids = set(db.scalars(select(Versao.documento_id).join(Documento, Documento.id == Versao.documento_id).where(
        Versao.sha256 == sha, Documento.coligada_id == ctx.coligada.id)))
    ids.discard(ignorar_documento_id)
    visiveis = []
    if ids:
        visiveis = list(db.scalars(service.consulta(ctx).where(Documento.id.in_(ids))))
    return {"duplicado": bool(ids), "documentos": [{"id": d.id, "titulo": d.titulo, "estado": d.estado}
                                                  for d in visiveis], "ocultos": len(ids) - len(visiveis)}


def vincular_existente(db: Session, ctx: Contexto, sha: str, entidade: str, entidade_id: int,
                       etapa: str | None = None) -> VinculoDocumento | None:
    """Em vez de copiar o arquivo, liga a entidade ao documento visível que já tem o mesmo hash. Sem acesso: None
    (o chamador grava a própria cópia e nada do documento oculto é revelado)."""
    for d in duplicatas(db, ctx, sha)["documentos"]:
        doc = db.get(Documento, d["id"])
        if doc.estado == "PUBLICADO" or doc.versao_atual:
            ja = db.scalar(select(VinculoDocumento).where(
                VinculoDocumento.documento_id == doc.id, VinculoDocumento.entidade == entidade,
                VinculoDocumento.entidade_id == entidade_id, VinculoDocumento.etapa == etapa))
            return ja or criar_vinculo(db, ctx, doc, entidade, entidade_id, etapa)
    return None


# ---- classificação sugerida (AUT-066, V10-DOC-01) ------------------------------------------------------------

def sensivel(conteudo: bytes | None, mime: str) -> bool:
    if not conteudo or not mime.startswith(MIMES_TEXTO):
        return False
    texto = conteudo[:200_000].decode("utf-8", "ignore")
    return bool(CPF.search(texto) or EMAIL.search(texto))


def sugerir_tipo(db: Session, coligada_id: int, nome: str, mime: str | None, area: str | None) -> str | None:
    for r in db.scalars(select(RegraClassificacao).where(RegraClassificacao.coligada_id == coligada_id,
                                                         RegraClassificacao.ativa.is_(True)).order_by(
            RegraClassificacao.id)):
        if r.padrao_nome and r.padrao_nome.lower() not in nome.lower():
            continue
        if r.mime and r.mime != mime:
            continue
        if r.area and (area or "").lower() != r.area.lower():
            continue
        if r.padrao_nome or r.mime or r.area:
            return r.tipo_sugerido
    return None


def aplicar_sugestao(db: Session, doc: Documento, nome: str, mime: str | None) -> None:
    """Na entrada: sugere o tipo por regra; sem regra que case, o documento cai na fila 'a classificar'."""
    sug = sugerir_tipo(db, doc.coligada_id, nome, mime, doc.area)
    doc.tipo_sugerido, doc.a_classificar = sug, sug is None


def confirmar_tipo(doc: Documento, tipo: str | None = None) -> Documento:
    """A sugestão só vale com confirmação humana."""
    tipo = tipo or doc.tipo_sugerido
    if not tipo:
        raise RegraNegocio("Sem sugestão: informe o tipo")
    doc.tipo, doc.a_classificar = tipo[:60], False
    return doc


# ---- vínculo / QR / ciência (AUT-070, V10-DOC-04, DOC-02) -----------------------------------------------------

def criar_vinculo(db: Session, ctx: Contexto, doc: Documento, entidade: str, entidade_id: int,
                  etapa: str | None = None) -> VinculoDocumento:
    v = VinculoDocumento(coligada_id=ctx.coligada.id, documento_id=doc.id, entidade=entidade.upper(),
                         entidade_id=entidade_id, etapa=etapa, codigo=secrets.token_urlsafe(9)[:12],
                         criado_por=ctx.usuario.id, criado_em=datetime.now())
    db.add(v)
    db.flush()
    return v


def _versao_publicada(db: Session, doc: Documento) -> Versao | None:
    if doc.estado != "PUBLICADO" or doc.versao_publicada is None:
        return None
    return service.versao(db, doc, doc.versao_publicada)


def vigente(db: Session, ctx: Contexto, entidade: str, entidade_id: int, etapa: str | None = None) -> list[dict]:
    """Procedimentos vigentes da entidade: só a versão publicada; revogado/arquivado não aparece."""
    saida = []
    st = select(VinculoDocumento).where(VinculoDocumento.coligada_id == ctx.coligada.id,
                                        VinculoDocumento.entidade == entidade.upper(),
                                        VinculoDocumento.entidade_id == entidade_id, VinculoDocumento.ativo.is_(True))
    if etapa:
        st = st.where(VinculoDocumento.etapa == etapa)
    for v in db.scalars(st):
        doc = db.get(Documento, v.documento_id)
        pub = _versao_publicada(db, doc)
        if pub:
            saida.append({"vinculo_id": v.id, "codigo": v.codigo, "documento_id": doc.id, "titulo": doc.titulo,
                          "versao": pub.numero, "etapa": v.etapa})
    return saida


def abrir_por_codigo(db: Session, ctx: Contexto, codigo: str) -> dict:
    """QR: abre a versão publicada vigente e registra a ciência. Revogada: 'procedimento substituído'."""
    v = db.scalar(select(VinculoDocumento).where(VinculoDocumento.codigo == codigo,
                                                 VinculoDocumento.coligada_id == ctx.coligada.id))
    if v is None or not v.ativo:
        raise HTTPException(404, "Código não encontrado")
    doc = db.get(Documento, v.documento_id)
    pub = _versao_publicada(db, doc)
    substituido = False
    if pub is None:  # procura outro procedimento publicado para a mesma entidade/etapa
        substituido = True
        for o in db.scalars(select(VinculoDocumento).where(
                VinculoDocumento.coligada_id == v.coligada_id, VinculoDocumento.entidade == v.entidade,
                VinculoDocumento.entidade_id == v.entidade_id, VinculoDocumento.etapa == v.etapa,
                VinculoDocumento.ativo.is_(True), VinculoDocumento.id != v.id)):
            outro = db.get(Documento, o.documento_id)
            pub = _versao_publicada(db, outro)
            if pub:
                doc = outro
                break
    if pub is None:
        return {"vigente": False, "mensagem": "Procedimento substituído: não há versão publicada para este local"}
    registrar_ciencia(db, doc, pub.numero, ctx.usuario.id, "QR")
    return {"vigente": True, "substituido": substituido, "documento_id": doc.id, "titulo": doc.titulo,
            "versao": pub.numero, "arquivo": pub.nome,
            "mensagem": "Procedimento substituído: abrindo a nova versão" if substituido else None}


def registrar_ciencia(db: Session, doc: Documento, versao: int, usuario_id: int, origem: str = "MANUAL") -> bool:
    if db.scalar(select(CienciaVersao.id).where(CienciaVersao.documento_id == doc.id, CienciaVersao.versao == versao,
                                                CienciaVersao.usuario_id == usuario_id)):
        return False
    db.add(CienciaVersao(documento_id=doc.id, versao=versao, usuario_id=usuario_id, origem=origem, em=datetime.now()))
    db.flush()
    return True


def pendentes_de_ciencia(db: Session, doc: Documento) -> list[int]:
    if not doc.exige_ciencia or doc.versao_publicada is None:
        return []
    alvo = set(db.scalars(select(Acesso.usuario_id).where(Acesso.documento_id == doc.id))) | {doc.proprietario_id}
    deram = set(db.scalars(select(CienciaVersao.usuario_id).where(CienciaVersao.documento_id == doc.id,
                                                                  CienciaVersao.versao == doc.versao_publicada)))
    return sorted(alvo - deram)


def antes_de_publicar(db: Session, doc: Documento) -> None:
    """Recusa a publicação se a versão anterior tem envelope de assinatura em andamento."""
    em_curso = db.scalar(select(Envelope.id).where(Envelope.documento_id == doc.id,
                                                   Envelope.estado == "EM_ASSINATURA").limit(1))
    if em_curso:
        raise RegraNegocio(f"Há assinatura em andamento (envelope #{em_curso}) da versão anterior: conclua ou "
                           "cancele antes de publicar uma nova versão")


def ao_publicar(db: Session, doc: Documento, usuario_id: int) -> int:
    """Avisa uma vez (chave por documento+versão) quem tem acesso ao documento e o dono."""
    from app.modules.workflow.notificacoes import notificar
    alvo = (set(db.scalars(select(Acesso.usuario_id).where(Acesso.documento_id == doc.id))) | {doc.proprietario_id}
            ) - {usuario_id}
    n = 0
    for uid in alvo:
        if notificar(db, uid, "DOCUMENTO", f"Nova versão publicada: {doc.titulo}"[:150],
                     f"Versão {doc.versao_publicada}." + (" Exige sua ciência." if doc.exige_ciencia else ""),
                     f"/documentos/{doc.id}", f"doc-pub:{doc.id}:{doc.versao_publicada}", origem_tipo="documento",
                     origem_id=doc.id):
            n += 1
    return n


# ---- dossiê da competência (AUT-054) --------------------------------------------------------------------------

def dossie(db: Session, ctx: Contexto, competencia: str) -> dict:
    from app.modules.contabil.models import Lancamento
    try:
        ano, mes = (int(x) for x in competencia.split("-"))
        ini = date(ano, mes, 1)
    except (ValueError, TypeError):
        raise RegraNegocio("Competência no formato AAAA-MM") from None
    fim = date(ano + (mes == 12), mes % 12 + 1, 1) - timedelta(days=1)
    lancs = list(db.scalars(select(Lancamento).where(
        Lancamento.coligada_id == ctx.coligada.id, Lancamento.data.between(ini, fim),
        Lancamento.estornado.is_(False)).order_by(Lancamento.data, Lancamento.id)))
    visiveis = {d.id: d for d in db.scalars(service.consulta(ctx).where(
        Documento.entidade_origem == "LANCAMENTO", Documento.registro_id.in_([lc.id for lc in lancs] or [0])))}
    por_lanc: dict[int, list[Documento]] = {}
    for d in visiveis.values():
        por_lanc.setdefault(d.registro_id, []).append(d)
    existentes = set(db.scalars(select(Documento.registro_id).where(
        Documento.coligada_id == ctx.coligada.id, Documento.entidade_origem == "LANCAMENTO",
        Documento.registro_id.in_([lc.id for lc in lancs] or [0]))))
    itens = []
    for lc in lancs:
        docs = por_lanc.get(lc.id, [])
        itens.append({"lancamento_id": lc.id, "numero": lc.numero, "data": lc.data, "historico": lc.historico,
                      "documentos": [{"id": d.id, "titulo": d.titulo, "estado": d.estado} for d in docs],
                      # existe documento, mas o usuário não pode vê-lo: não conta como "sem comprovante"
                      "sem_comprovante": lc.id not in existentes})
    return {"competencia": competencia, "lancamentos": len(itens),
            "sem_comprovante": sum(1 for i in itens if i["sem_comprovante"]), "itens": itens}


# ---- convite, lembrete e expiração (AUT-069) -------------------------------------------------------------------

def _enviar_email(destino: str, assunto: str, corpo: str) -> bool:
    from app.modules.tesouraria.service import _email_parceiro
    return _email_parceiro(destino, assunto, corpo)


def enviar_convites(db: Session, env: Envelope, links: list[dict], base_url: str = "") -> int:
    """Um e-mail por signatário externo, com o link secreto (que só existe neste momento)."""
    n = 0
    for lk in links:
        if _enviar_email(lk["email"], f"Assinatura solicitada: {env.titulo}",
                         f"Olá {lk['nome']},\n\nHá um documento para sua assinatura até {env.prazo:%d/%m/%Y}.\n"
                         f"{base_url}/assinar/{lk['token']}\n"):
            n += 1
    return n


def rotina_prazos(db: Session, hoje: date | None = None) -> dict:
    """Diária: expira o envelope vencido (com evento) e avisa signatários pendentes internos no D-2."""
    from app.modules.workflow.notificacoes import notificar
    hoje = hoje or date.today()
    expirados = lembretes = 0
    for env in db.scalars(select(Envelope).where(Envelope.estado == "EM_ASSINATURA")):
        sigs = list(db.scalars(select(Signatario).where(Signatario.envelope_id == env.id)))
        doc = db.get(Documento, env.documento_id)
        if env.prazo < hoje:
            env.estado, env.motivo_encerramento = "EXPIRADO", f"Prazo de {env.prazo:%d/%m/%Y} vencido sem conclusão"
            for s in sigs:
                s.token_hash = None  # os links deixam de funcionar
            service.evento(db, doc, env.criado_por, "ENVELOPE_EXPIRADO", f"Envelope #{env.id}")
            notificar(db, env.criado_por, "DOCUMENTO", f"Assinatura expirada: {env.titulo}"[:150],
                      "O prazo venceu; crie novo envelope se ainda for necessário.", f"/documentos/{doc.id}",
                      f"env-exp:{env.id}")
            expirados += 1
        elif (env.prazo - hoje).days <= 2:
            for s in sigs:
                if s.estado != "PENDENTE":
                    continue
                if s.usuario_id and notificar(db, s.usuario_id, "DOCUMENTO", f"Assinatura vence em breve: {env.titulo}"[:150],
                                              f"Prazo até {env.prazo:%d/%m/%Y}.", f"/documentos/{doc.id}",
                                              f"env-lembrete:{env.id}:{s.id}"):
                    lembretes += 1
                elif not s.usuario_id and s.canal == "LINK":
                    lembretes += 1 if _enviar_email(s.email, f"Lembrete: assinatura de {env.titulo}",
                                                    f"O prazo para assinar termina em {env.prazo:%d/%m/%Y}.") else 0
    db.flush()
    return {"expirados": expirados, "lembretes": lembretes}


# ---- rotas -----------------------------------------------------------------------------------------------------

router = APIRouter(tags=["Gestão documental — V10"])


class HashIn(BaseModel):
    sha256: str = Field(min_length=64, max_length=64)


@router.post("/documentos-v10/duplicidade")
def checar_duplicidade(dados: HashIn, ctx: Contexto = Depends(perm(DOC, "consultar")), db: Session = Depends(get_db)):
    return duplicatas(db, ctx, dados.sha256.lower())


class SugestaoIn(BaseModel):
    nome: str
    mime: str | None = None
    area: str | None = None


@router.post("/documentos-v10/sugestao")
def sugestao(dados: SugestaoIn, ctx: Contexto = Depends(perm(DOC, "consultar")), db: Session = Depends(get_db)):
    tipo = sugerir_tipo(db, ctx.coligada.id, dados.nome, dados.mime, dados.area)
    return {"tipo_sugerido": tipo, "a_classificar": tipo is None}


class RegraIn(BaseModel):
    padrao_nome: str | None = Field(default=None, max_length=120)
    mime: str | None = None
    area: str | None = None
    tipo_sugerido: str = Field(min_length=2, max_length=60)


@router.post("/documentos-v10/regras-classificacao", status_code=201)
def criar_regra(dados: RegraIn, ctx: Contexto = Depends(perm(DOC, "incluir")), db: Session = Depends(get_db)):
    if not (dados.padrao_nome or dados.mime or dados.area):
        raise RegraNegocio("Informe ao menos um critério (nome, tipo de arquivo ou área)")
    r = RegraClassificacao(coligada_id=ctx.coligada.id, **dados.model_dump())
    db.add(r)
    db.commit()
    return {"id": r.id}


@router.get("/documentos-v10/regras-classificacao")
def listar_regras(ctx: Contexto = Depends(perm(DOC, "consultar")), db: Session = Depends(get_db)):
    return [{c.name: getattr(r, c.name) for c in r.__table__.columns}
            for r in db.scalars(select(RegraClassificacao).where(RegraClassificacao.coligada_id == ctx.coligada.id)
                                .order_by(RegraClassificacao.id))]


@router.put("/documentos-v10/regras-classificacao/{id}/ativa")
def ativar_regra(id: int, valor: bool, ctx: Contexto = Depends(perm(DOC, "alterar")), db: Session = Depends(get_db)):
    r = db.get(RegraClassificacao, id)
    if r is None or r.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Regra não encontrada")
    r.ativa = valor
    db.commit()
    return {"id": r.id, "ativa": r.ativa}


@router.get("/documentos-v10/a-classificar")
def fila_a_classificar(ctx: Contexto = Depends(perm(DOC, "consultar")), db: Session = Depends(get_db)):
    return [{"id": d.id, "titulo": d.titulo, "tipo": d.tipo, "tipo_sugerido": d.tipo_sugerido}
            for d in db.scalars(service.consulta(ctx).where(Documento.a_classificar.is_(True)))]


class ConfirmarTipoIn(BaseModel):
    tipo: str | None = Field(default=None, max_length=60)


@router.post("/documentos-v10/{id}/confirmar-tipo")
def confirmar(id: int, dados: ConfirmarTipoIn, ctx: Contexto = Depends(perm(DOC, "alterar")),
              db: Session = Depends(get_db)):
    doc = service.obter(db, id, ctx, "editar")
    confirmar_tipo(doc, dados.tipo)
    service.evento(db, doc, ctx.usuario.id, "TIPO_CONFIRMADO", doc.tipo)
    db.commit()
    return {"id": doc.id, "tipo": doc.tipo}


class OrigemIn(BaseModel):
    entidade_origem: str = Field(min_length=2, max_length=40)
    registro_id: int


@router.put("/documentos-v10/{id}/origem")
def definir_origem(id: int, dados: OrigemIn, ctx: Contexto = Depends(perm(DOC, "alterar")),
                   db: Session = Depends(get_db)):
    doc = service.obter(db, id, ctx, "editar")
    doc.entidade_origem, doc.registro_id = dados.entidade_origem.upper(), dados.registro_id
    db.commit()
    return {"id": doc.id, "entidade_origem": doc.entidade_origem, "registro_id": doc.registro_id}


@router.put("/documentos-v10/{id}/exige-ciencia")
def exigir_ciencia(id: int, valor: bool = True, ctx: Contexto = Depends(perm(DOC, "alterar")),
                   db: Session = Depends(get_db)):
    doc = service.obter(db, id, ctx, "gerir")
    doc.exige_ciencia = valor
    db.commit()
    return {"id": doc.id, "exige_ciencia": doc.exige_ciencia}


@router.post("/documentos-v10/{id}/ciencia")
def dar_ciencia(id: int, ctx: Contexto = Depends(perm(DOC, "consultar")), db: Session = Depends(get_db)):
    doc = service.obter(db, id, ctx)
    if doc.versao_publicada is None:
        raise RegraNegocio("Não há versão publicada")
    nova = registrar_ciencia(db, doc, doc.versao_publicada, ctx.usuario.id)
    db.commit()
    return {"versao": doc.versao_publicada, "registrada": nova}


@router.get("/documentos-v10/{id}/ciencia")
def ciencia_pendente(id: int, ctx: Contexto = Depends(perm(DOC, "consultar")), db: Session = Depends(get_db)):
    doc = service.obter(db, id, ctx, "gerir")
    return {"versao": doc.versao_publicada, "pendentes": pendentes_de_ciencia(db, doc)}


class VinculoIn(BaseModel):
    documento_id: int
    entidade: str = Field(min_length=2, max_length=40)
    entidade_id: int
    etapa: str | None = Field(default=None, max_length=60)


@router.post("/documentos-v10/vinculos", status_code=201)
def novo_vinculo(dados: VinculoIn, ctx: Contexto = Depends(perm(DOC, "alterar")), db: Session = Depends(get_db)):
    doc = service.obter(db, dados.documento_id, ctx, "editar")
    v = criar_vinculo(db, ctx, doc, dados.entidade, dados.entidade_id, dados.etapa)
    db.commit()
    return {"id": v.id, "codigo": v.codigo, "link_qr": f"/p/{v.codigo}"}


@router.get("/documentos-v10/vigente")
def procedimento_vigente(entidade: str, entidade_id: int, etapa: str | None = None,
                         ctx: Contexto = Depends(perm(DOC, "consultar")), db: Session = Depends(get_db)):
    return vigente(db, ctx, entidade, entidade_id, etapa)


@router.get("/p/{codigo}")
def abrir_qr(codigo: str, ctx: Contexto = Depends(perm(DOC, "consultar")), db: Session = Depends(get_db)):
    r = abrir_por_codigo(db, ctx, codigo)
    db.commit()
    return r


class FeedbackIn(BaseModel):
    mensagem: str = Field(min_length=3, max_length=255)


@router.post("/p/{codigo}/feedback", status_code=201)
def feedback(codigo: str, dados: FeedbackIn, ctx: Contexto = Depends(perm(DOC, "consultar")),
             db: Session = Depends(get_db)):
    v = db.scalar(select(VinculoDocumento).where(VinculoDocumento.codigo == codigo,
                                                 VinculoDocumento.coligada_id == ctx.coligada.id))
    if v is None:
        raise HTTPException(404, "Código não encontrado")
    service.evento(db, db.get(Documento, v.documento_id), ctx.usuario.id, "FEEDBACK_EXECUTOR", dados.mensagem)
    db.commit()
    return {"registrado": True}


@router.get("/contabil/fechamento/{competencia}/dossie")
def dossie_competencia(competencia: str, ctx: Contexto = Depends(perm("CTB_PERIODOS", "consultar")),
                       db: Session = Depends(get_db)):
    return dossie(db, ctx, competencia)


@router.post("/documentos-v10/vincular-existente")
def vincular(dados: HashIn, entidade: str, entidade_id: int, etapa: str | None = None,
             ctx: Contexto = Depends(perm(DOC, "alterar")), db: Session = Depends(get_db)):
    """AUT-067: se o conteúdo já existe e o usuário o vê, liga em vez de copiar; senão, 'copiar' (sem revelar)."""
    v = vincular_existente(db, ctx, dados.sha256.lower(), entidade, entidade_id, etapa)
    db.commit()
    return {"vinculado": v is not None, "documento_id": v.documento_id if v else None,
            "acao": "VINCULADO" if v else "COPIAR"}
