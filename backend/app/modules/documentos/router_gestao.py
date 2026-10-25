"""Rotas de modelos, geração, assinaturas, versões, temporalidade, pesquisa e repositório fiscal (ERP-0399 a 0405).

Registrado antes do router da biblioteca: os caminhos fixos (/documentos/modelos, /fiscal...) precisam vir antes de
/documentos/{id}.
"""
import io
import zipfile
from datetime import date
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.core.models import Usuario
from app.modules.documentos import assinaturas, fiscal_repo, modelos, pesquisa, service, temporalidade
from app.modules.documentos.models import (
    ClasseDocumental, Documento, Envelope, Geracao, LoteDescarte, Modelo, RevisaoModelo, TextoVersao, Trilha, Versao,
)
from app.modules.documentos.schemas import (
    ClasseIn, DocumentoIn, EnvelopeIn, GeracaoIn, GeracaoLoteIn, LoteDescarteIn, ModeloIn, MotivoIn, ParecerIn,
    RecusaIn, RestaurarIn, VinculoClasseIn,
)
from app.modules.seguranca.models import UsuarioAcesso
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/documentos", tags=["Gestão documental"])
DOC, MOD, GER, ASS, TMP, AUD, FIS = ("DOC_DOCUMENTOS", "DOC_MODELOS", "DOC_GERACAO", "DOC_ASSINATURAS",
                                     "DOC_TEMPORALIDADE", "DOC_AUDITORIA", "DOC_FISCAL")


def _cols(obj, excluir=()):
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns if c.name not in excluir}


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _arquivo(conteudo: bytes, nome: str, mime: str = "application/octet-stream", sha: str | None = None):
    cab = {"Content-Disposition": f'attachment; filename="{quote(nome, safe="")}"',
           "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"}
    if sha:
        cab["X-Content-SHA256"] = sha
    return Response(conteudo, media_type=mime, headers=cab)


# ---- modelos e templates (ERP-0399) -------------------------------------------------------------

def _modelo(db, m: Modelo, detalhe=True):
    dados = _cols(m)
    if detalhe:
        dados["revisoes"] = [_cols(r, ("corpo",)) for r in db.scalars(
            select(RevisaoModelo).where(RevisaoModelo.modelo_id == m.id).order_by(RevisaoModelo.revisao.desc()))]
        dados["campos_de_mesclagem"] = sorted(set(modelos.MARCADOR.findall(m.corpo)))
    return dados


@router.get("/modelos")
def listar_modelos(estado: str | None = None, q: str = "", ctx: Contexto = Depends(perm(MOD, "consultar")),
                   db: Session = Depends(get_db)):
    stmt = select(Modelo).where(Modelo.coligada_id == ctx.coligada.id)
    if estado:
        stmt = stmt.where(Modelo.estado == estado)
    if q:
        stmt = stmt.where(or_(Modelo.nome.icontains(q, autoescape=True), Modelo.codigo.icontains(q, autoescape=True)))
    return [_modelo(db, m, False) for m in db.scalars(stmt.order_by(Modelo.codigo))]


@router.get("/modelos/fontes")
def fontes(ctx: Contexto = Depends(perm(MOD, "consultar"))):
    return {"fontes": modelos.FONTES, "formatos": modelos.FORMATOS}


@router.get("/modelos/{id}")
def obter_modelo(id: int, ctx: Contexto = Depends(perm(MOD, "consultar")), db: Session = Depends(get_db)):
    return _modelo(db, modelos.obter(db, id, ctx.coligada.id))


@router.post("/modelos", status_code=201)
def criar_modelo(dados: ModeloIn, ctx: Contexto = Depends(perm(MOD, "incluir")), db: Session = Depends(get_db)):
    m = modelos.salvar(db, ctx, dados)
    db.commit()
    return _modelo(db, m)


@router.put("/modelos/{id}")
def editar_modelo(id: int, dados: ModeloIn, ctx: Contexto = Depends(perm(MOD, "alterar")),
                  db: Session = Depends(get_db)):
    m = modelos.salvar(db, ctx, dados, modelos.obter(db, id, ctx.coligada.id))
    db.commit()
    return _modelo(db, m)


@router.post("/modelos/{id}/decisao/{acao}")
def decidir_modelo(id: int, acao: Literal["aprovar", "devolver"], dados: MotivoIn,
                   ctx: Contexto = Depends(perm(MOD, "aprovar")), db: Session = Depends(get_db)):
    m = modelos.transicao(db, ctx, modelos.obter(db, id, ctx.coligada.id), acao, dados.motivo)
    db.commit()
    return _modelo(db, m)


@router.post("/modelos/{id}/{acao}")
def acao_modelo(id: int, acao: Literal["enviar", "nova-revisao", "inativar", "reativar"], dados: MotivoIn,
                ctx: Contexto = Depends(perm(MOD, "alterar")), db: Session = Depends(get_db)):
    m = modelos.transicao(db, ctx, modelos.obter(db, id, ctx.coligada.id), acao, dados.motivo)
    db.commit()
    return _modelo(db, m)


# ---- geração automática (ERP-0400) --------------------------------------------------------------

@router.get("/geracoes/origens")
def origens(entidade: str, q: str = "", ctx: Contexto = Depends(perm(GER, "gerar")), db: Session = Depends(get_db)):
    """Registros que podem alimentar um modelo (somente leitura nos outros módulos)."""
    termo = f"%{q}%"
    if entidade == "PARCEIRO":
        from app.modules.cadastros.models import Parceiro
        stmt = select(Parceiro).where(or_(Parceiro.coligada_id.is_(None), Parceiro.coligada_id == ctx.coligada.id),
                                      Parceiro.nome.ilike(termo))
        return [{"id": p.id, "rotulo": f"{p.nome} ({p.cpf_cnpj})"} for p in db.scalars(stmt.order_by(Parceiro.nome).limit(50))]
    if entidade == "FUNCIONARIO":
        from app.modules.folha.models import Funcionario
        stmt = select(Funcionario).where(Funcionario.filial_id.in_(ctx.filiais_ids), Funcionario.nome.ilike(termo))
        return [{"id": f.id, "rotulo": f"{f.matricula} {f.nome}"} for f in db.scalars(stmt.order_by(Funcionario.nome).limit(50))]
    if entidade == "TITULO":
        from app.modules.financeiro.models import Titulo
        stmt = select(Titulo).where(Titulo.filial_id.in_(ctx.filiais_ids), Titulo.numero.ilike(termo))
        return [{"id": t.id, "rotulo": f"{t.tipo} {t.numero}/{t.parcela} · {t.valor} · venc. {t.vencimento:%d/%m/%Y}"}
                for t in db.scalars(stmt.order_by(Titulo.id.desc()).limit(50))]
    if entidade == "MOVIMENTO":
        from app.modules.movimentos.models import Movimento
        stmt = select(Movimento).where(Movimento.filial_id.in_(ctx.filiais_ids))
        return [{"id": m.id, "rotulo": f"#{m.id} nº {m.numero or '—'} · {m.data_emissao:%d/%m/%Y} · {m.valor_total}"}
                for m in db.scalars(stmt.order_by(Movimento.id.desc()).limit(50))]
    return []


@router.post("/geracoes/previa")
def previa(dados: GeracaoIn, ctx: Contexto = Depends(perm(GER, "gerar")), db: Session = Depends(get_db)):
    return modelos.previa(db, ctx, modelos.obter(db, dados.modelo_id, ctx.coligada.id), dados.origem_id, dados.valores)


def _geracao(db, g: Geracao):
    dados = _cols(g)
    m = db.get(Modelo, g.modelo_id)
    dados["modelo"] = f"{m.codigo} — {m.nome}" if m else None
    return dados


@router.get("/geracoes")
def listar_geracoes(modelo_id: int | None = None, resultado: str | None = None, lote: str | None = None,
                    ctx: Contexto = Depends(perm(GER, "consultar")), db: Session = Depends(get_db)):
    stmt = select(Geracao).where(Geracao.coligada_id == ctx.coligada.id, Geracao.filial_id.in_(ctx.filiais_ids))
    if modelo_id:
        stmt = stmt.where(Geracao.modelo_id == modelo_id)
    if resultado:
        stmt = stmt.where(Geracao.resultado == resultado)
    if lote:
        stmt = stmt.where(Geracao.lote == lote)
    return [_geracao(db, g) for g in db.scalars(stmt.order_by(Geracao.id.desc()).limit(300))]


@router.get("/geracoes/{id}")
def obter_geracao(id: int, ctx: Contexto = Depends(perm(GER, "consultar")), db: Session = Depends(get_db)):
    g = db.get(Geracao, id)
    if g is None or g.coligada_id != ctx.coligada.id or g.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Execução não encontrada")
    return _geracao(db, g)


@router.post("/geracoes", status_code=201)
def gerar(dados: GeracaoIn, ctx: Contexto = Depends(perm(GER, "gerar")), db: Session = Depends(get_db)):
    g = modelos.gerar(db, ctx, modelos.obter(db, dados.modelo_id, ctx.coligada.id), dados.origem_id, dados.valores)
    db.commit()
    return _geracao(db, g)


@router.post("/geracoes/lote", status_code=201)
def gerar_lote(dados: GeracaoLoteIn, ctx: Contexto = Depends(perm(GER, "gerar")), db: Session = Depends(get_db)):
    execucoes = modelos.gerar_lote(db, ctx, modelos.obter(db, dados.modelo_id, ctx.coligada.id),
                                   dados.origem_ids, dados.valores)
    db.commit()
    return [_geracao(db, g) for g in execucoes]


# ---- assinaturas eletrônicas (ERP-0401) ---------------------------------------------------------

@router.get("/assinaturas")
def listar_envelopes(estado: str | None = None, minhas: bool = False, ctx: Contexto = Depends(perm(ASS, "consultar")),
                     db: Session = Depends(get_db)):
    from app.modules.documentos.models import Signatario
    stmt = select(Envelope).where(Envelope.coligada_id == ctx.coligada.id, Envelope.filial_id.in_(ctx.filiais_ids))
    if estado:
        stmt = stmt.where(Envelope.estado == estado)
    if minhas:
        stmt = stmt.where(Envelope.id.in_(select(Signatario.envelope_id).where(
            Signatario.usuario_id == ctx.usuario.id, Signatario.estado == "PENDENTE")))
    return [assinaturas.saida(db, e, False) for e in db.scalars(stmt.order_by(Envelope.id.desc()).limit(300))]


@router.get("/assinaturas/usuarios")
def usuarios_signatarios(ctx: Contexto = Depends(perm(ASS, "incluir")), db: Session = Depends(get_db)):
    stmt = select(Usuario).where(Usuario.ativo, or_(Usuario.admin, Usuario.id.in_(
        select(UsuarioAcesso.usuario_id).where(UsuarioAcesso.coligada_id == ctx.coligada.id))))
    return [{"id": u.id, "nome": u.nome, "email": u.email} for u in db.scalars(stmt.order_by(Usuario.nome))]


@router.get("/assinaturas/{id}")
def obter_envelope(id: int, ctx: Contexto = Depends(perm(ASS, "consultar")), db: Session = Depends(get_db)):
    return assinaturas.saida(db, assinaturas.obter(db, id, ctx))


@router.post("/assinaturas", status_code=201)
def criar_envelope(dados: EnvelopeIn, ctx: Contexto = Depends(perm(ASS, "incluir")), db: Session = Depends(get_db)):
    env = assinaturas.salvar(db, ctx, dados)
    db.commit()
    return assinaturas.saida(db, env)


@router.put("/assinaturas/{id}")
def editar_envelope(id: int, dados: EnvelopeIn, ctx: Contexto = Depends(perm(ASS, "alterar")),
                    db: Session = Depends(get_db)):
    env = assinaturas.salvar(db, ctx, dados, assinaturas.obter(db, id, ctx))
    db.commit()
    return assinaturas.saida(db, env)


@router.post("/assinaturas/{id}/enviar")
def enviar_envelope(id: int, ctx: Contexto = Depends(perm(ASS, "enviar")), db: Session = Depends(get_db)):
    env = assinaturas.obter(db, id, ctx)
    links = assinaturas.enviar(db, ctx, env)
    db.commit()
    return {"envelope": assinaturas.saida(db, env), "links": links}


@router.post("/assinaturas/{id}/assinar")
def assinar(id: int, request: Request, ctx: Contexto = Depends(perm(ASS, "assinar")), db: Session = Depends(get_db)):
    env = assinaturas.obter(db, id, ctx)
    assinaturas.assinar_interno(db, ctx, env, _ip(request), request.headers.get("user-agent"))
    db.commit()
    return assinaturas.saida(db, env)


@router.post("/assinaturas/{id}/recusar")
def recusar(id: int, dados: RecusaIn, request: Request, ctx: Contexto = Depends(perm(ASS, "assinar")),
            db: Session = Depends(get_db)):
    env = assinaturas.obter(db, id, ctx)
    sig = next((s for s in assinaturas.signatarios(db, env)
                if s.usuario_id == ctx.usuario.id and s.estado == "PENDENTE"), None)
    if sig is None:
        raise RegraNegocio("Você não é signatário pendente deste envelope")
    assinaturas.recusar(db, env, sig, dados.motivo, _ip(request))
    db.commit()
    return assinaturas.saida(db, env)


@router.post("/assinaturas/{id}/cancelar")
def cancelar_envelope(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(ASS, "cancelar")),
                      db: Session = Depends(get_db)):
    env = assinaturas.obter(db, id, ctx)
    assinaturas.cancelar(db, ctx, env, dados.motivo)
    db.commit()
    return assinaturas.saida(db, env)


@router.get("/assinaturas/{id}/manifesto")
def manifesto(id: int, ctx: Contexto = Depends(perm(ASS, "consultar")), db: Session = Depends(get_db)):
    env = assinaturas.obter(db, id, ctx)
    if not env.manifesto:
        raise RegraNegocio("O manifesto é emitido quando todos assinam")
    return _arquivo(env.manifesto, f"manifesto-assinaturas-{env.id}.pdf", "application/pdf", env.manifesto_sha256)


@router.get("/assinaturas/{id}/signatarios/{signatario_id}/p7s")
def assinatura_cms(id: int, signatario_id: int, ctx: Contexto = Depends(perm(ASS, "consultar")),
                   db: Session = Depends(get_db)):
    import base64
    env = assinaturas.obter(db, id, ctx)
    sig = next((s for s in assinaturas.signatarios(db, env) if s.id == signatario_id), None)
    if sig is None or not sig.assinatura_cms:
        raise HTTPException(404, "Assinatura ICP-Brasil não encontrada")
    return _arquivo(base64.b64decode(sig.assinatura_cms), f"{env.nome_arquivo}.p7s", "application/pkcs7-signature")


# ---- gestão de versões (ERP-0402) ---------------------------------------------------------------

@router.get("/versoes")
def listar_versoes(documento_id: int | None = None, editor_id: int | None = None, categoria: str | None = None,
                   pendentes: bool = False, ctx: Contexto = Depends(perm(DOC, "consultar")),
                   db: Session = Depends(get_db)):
    visiveis = service.consulta(ctx).with_only_columns(Documento.id)
    stmt = (select(Versao, Documento.titulo, TextoVersao.categoria_motivo)
            .join(Documento, Documento.id == Versao.documento_id)
            .outerjoin(TextoVersao, TextoVersao.versao_id == Versao.id)
            .where(Versao.documento_id.in_(visiveis)))
    if documento_id:
        stmt = stmt.where(Versao.documento_id == documento_id)
    if editor_id:
        stmt = stmt.where(Versao.editor_id == editor_id)
    if categoria:
        stmt = stmt.where(TextoVersao.categoria_motivo == categoria)
    if pendentes:
        stmt = stmt.where(Versao.aprovado_por.is_(None))
    saida = []
    for v, titulo, cat in db.execute(stmt.order_by(Versao.id.desc()).limit(300)):
        anterior = db.scalar(select(Versao.sha256).where(Versao.documento_id == v.documento_id,
                                                         Versao.numero == v.numero - 1))
        saida.append({"id": v.id, "documento_id": v.documento_id, "documento": titulo, "numero": v.numero,
                      "versao_anterior": v.numero - 1 if v.numero > 1 else None, "nome": v.nome,
                      "hash_antes": anterior, "hash_depois": v.sha256, "editor_id": v.editor_id,
                      "motivo": v.motivo, "categoria_motivo": cat or "OUTRO", "criado_em": v.criado_em,
                      "aprovado_por": v.aprovado_por, "aprovado_em": v.aprovado_em, "tamanho": v.tamanho})
    return saida


@router.get("/{id}/versoes/comparar")
def comparar(id: int, de: int, para: int, ctx: Contexto = Depends(perm(DOC, "consultar")),
             db: Session = Depends(get_db)):
    return pesquisa.comparar(db, service.obter(db, id, ctx), de, para)


@router.post("/{id}/versoes/{numero}/restaurar", status_code=201)
def restaurar(id: int, numero: int, dados: RestaurarIn, ctx: Contexto = Depends(perm(DOC, "alterar")),
              db: Session = Depends(get_db)):
    doc = service.obter(db, id, ctx, "editar", bloquear=True)
    if numero == doc.versao_atual:
        raise RegraNegocio("Esta já é a versão atual")
    v = service.versao(db, doc, numero)
    nova = service.adicionar_versao(db, doc, ctx.usuario.id, v.nome, service.conteudo_integro(v),
                                    f"Restaura v{numero}: {dados.motivo}"[:255], dados.categoria)
    db.commit()
    return {"documento_id": doc.id, "numero": nova.numero, "sha256": nova.sha256, "restaurada": numero}


# ---- upload em lote (organizador de anexos) -----------------------------------------------------

@router.post("/lote", status_code=201)
async def upload_lote(arquivo: UploadFile = File(...), tipo: str = Form(...), area: str = Form(""),
                      tags: str = Form(""), classificacao: str = Form("RESTRITO"), reter_ate: date = Form(...),
                      base_retencao: str = Form(...), classe_id: int | None = Form(None),
                      ctx: Contexto = Depends(perm(DOC, "incluir")), db: Session = Depends(get_db)):
    """ZIP com até 50 arquivos (máx. 50 MB descompactados): cada arquivo vira um documento em rascunho."""
    try:
        bruto = await arquivo.read(50 * 1024 * 1024 + 1)
    finally:
        await arquivo.close()
    if len(bruto) > 50 * 1024 * 1024:
        raise RegraNegocio("ZIP maior que 50 MB")
    try:
        pacote = zipfile.ZipFile(io.BytesIO(bruto))
    except zipfile.BadZipFile:
        raise RegraNegocio("Envie um arquivo ZIP válido") from None
    itens = [i for i in pacote.infolist() if not i.is_dir()]
    if not itens or len(itens) > 50:
        raise RegraNegocio("O ZIP deve ter entre 1 e 50 arquivos")
    if sum(i.file_size for i in itens) > 50 * 1024 * 1024:
        raise RegraNegocio("Conteúdo descompactado maior que 50 MB")
    classe = temporalidade.obter_classe(db, classe_id, ctx.coligada.id) if classe_id else None
    criados, recusados = [], []
    for info in itens:
        nome = info.filename.replace("\\", "/").rsplit("/", 1)[-1]
        ponto = db.begin_nested()
        try:
            doc = service.salvar(db, ctx, DocumentoIn(
                titulo=(nome.rsplit(".", 1)[0] or nome)[:180].ljust(3, "_"), tipo=tipo, area=area, tags=tags,
                classificacao=classificacao, reter_ate=reter_ate, base_retencao=base_retencao))
            service.adicionar_versao(db, doc, ctx.usuario.id, nome, pacote.read(info), "Carga em lote (ZIP)")
            if classe:
                temporalidade.aplicar_classe(db, doc, classe, ctx.usuario.id, "Carga em lote")
            ponto.commit()
            criados.append({"documento_id": doc.id, "nome": nome})
        except (RegraNegocio, ValueError) as exc:
            ponto.rollback()
            recusados.append({"nome": nome, "motivo": str(exc)[:300]})
    if not criados:
        raise RegraNegocio("Nenhum arquivo aceito: " + "; ".join(f"{r['nome']}: {r['motivo']}" for r in recusados[:5]))
    db.commit()
    return {"criados": criados, "recusados": recusados}


# ---- prazo de guarda e descarte (ERP-0403) ------------------------------------------------------

@router.get("/temporalidade/classes")
def listar_classes(ativo: bool | None = None, ctx: Contexto = Depends(perm(TMP, "consultar")),
                   db: Session = Depends(get_db)):
    stmt = select(ClasseDocumental).where(ClasseDocumental.coligada_id == ctx.coligada.id)
    if ativo is not None:
        stmt = stmt.where(ClasseDocumental.ativo == ativo)
    return [_cols(c) for c in db.scalars(stmt.order_by(ClasseDocumental.codigo))]


@router.get("/temporalidade/classes/{id}")
def obter_classe(id: int, ctx: Contexto = Depends(perm(TMP, "consultar")), db: Session = Depends(get_db)):
    return _cols(temporalidade.obter_classe(db, id, ctx.coligada.id))


@router.post("/temporalidade/classes", status_code=201)
def criar_classe(dados: ClasseIn, ctx: Contexto = Depends(perm(TMP, "incluir")), db: Session = Depends(get_db)):
    c = temporalidade.salvar_classe(db, ctx.coligada.id, dados)
    db.commit()
    return _cols(c)


@router.put("/temporalidade/classes/{id}")
def editar_classe(id: int, dados: ClasseIn, ctx: Contexto = Depends(perm(TMP, "alterar")),
                  db: Session = Depends(get_db)):
    c = temporalidade.salvar_classe(db, ctx.coligada.id, dados, temporalidade.obter_classe(db, id, ctx.coligada.id))
    db.commit()
    return _cols(c)


@router.put("/{id}/classe")
def vincular_classe(id: int, dados: VinculoClasseIn, ctx: Contexto = Depends(perm(TMP, "alterar")),
                    db: Session = Depends(get_db)):
    doc = service.obter(db, id, ctx, "gerir", bloquear=True)
    temporalidade.aplicar_classe(db, doc, temporalidade.obter_classe(db, dados.classe_id, ctx.coligada.id),
                                 ctx.usuario.id, dados.motivo)
    db.commit()
    return {"documento_id": doc.id, "reter_ate": doc.reter_ate, "base_retencao": doc.base_retencao}


@router.get("/temporalidade/painel")
def painel(situacao: str | None = None, classe_id: int | None = None, ctx: Contexto = Depends(perm(TMP, "consultar")),
           db: Session = Depends(get_db)):
    saida = []
    for d in db.scalars(service.consulta(ctx).order_by(Documento.reter_ate).limit(1000)):
        classe = temporalidade.classe_do_documento(db, d.id)
        if classe_id and (classe is None or classe.id != classe_id):
            continue
        estado = temporalidade.estado_retencao(d, classe)
        if situacao and estado != situacao:
            continue
        v = db.scalar(select(Versao.sha256).where(Versao.documento_id == d.id, Versao.numero == d.versao_atual))
        saida.append({"id": d.id, "titulo": d.titulo, "tipo": d.tipo, "estado": d.estado, "classe_id": classe.id if classe else None,
                      "classe": f"{classe.codigo} — {classe.nome}" if classe else None, "reter_ate": d.reter_ate,
                      "legal_hold": d.legal_hold, "base_retencao": d.base_retencao, "hash": v,
                      "estado_retencao": estado})
    return saida


def _lote(lote: LoteDescarte):
    return _cols(lote, ("termo",))


@router.get("/temporalidade/descartes")
def listar_descartes(estado: str | None = None, ctx: Contexto = Depends(perm(TMP, "consultar")),
                     db: Session = Depends(get_db)):
    stmt = select(LoteDescarte).where(LoteDescarte.coligada_id == ctx.coligada.id)
    if estado:
        stmt = stmt.where(LoteDescarte.estado == estado)
    return [_lote(x) for x in db.scalars(stmt.order_by(LoteDescarte.id.desc()))]


@router.get("/temporalidade/descartes/{id}")
def obter_descarte(id: int, ctx: Contexto = Depends(perm(TMP, "consultar")), db: Session = Depends(get_db)):
    return _lote(temporalidade.obter_lote(db, id, ctx.coligada.id))


@router.post("/temporalidade/descartes", status_code=201)
def criar_descarte(dados: LoteDescarteIn, ctx: Contexto = Depends(perm(TMP, "incluir")), db: Session = Depends(get_db)):
    lote = temporalidade.criar_lote(db, ctx, dados)
    db.commit()
    return _lote(lote)


@router.post("/temporalidade/descartes/{id}/decisao/{acao}")
def decidir_descarte(id: int, acao: Literal["aprovar", "reprovar"], dados: ParecerIn,
                     ctx: Contexto = Depends(perm(TMP, "aprovar")), db: Session = Depends(get_db)):
    lote = temporalidade.transicao_lote(db, ctx, temporalidade.obter_lote(db, id, ctx.coligada.id), acao, dados.parecer)
    db.commit()
    return _lote(lote)


@router.post("/temporalidade/descartes/{id}/{acao}")
def acao_descarte(id: int, acao: Literal["enviar", "cancelar"], dados: ParecerIn,
                  ctx: Contexto = Depends(perm(TMP, "alterar")), db: Session = Depends(get_db)):
    lote = temporalidade.transicao_lote(db, ctx, temporalidade.obter_lote(db, id, ctx.coligada.id), acao, dados.parecer)
    db.commit()
    return _lote(lote)


@router.get("/temporalidade/descartes/{id}/termo")
def termo(id: int, ctx: Contexto = Depends(perm(TMP, "consultar")), db: Session = Depends(get_db)):
    lote = temporalidade.obter_lote(db, id, ctx.coligada.id)
    if not lote.termo:
        raise RegraNegocio("O termo é emitido quando o descarte é aprovado e executado")
    return _arquivo(lote.termo, f"termo-eliminacao-{lote.numero}.pdf", "application/pdf", lote.termo_sha256)


# ---- pesquisa e auditoria documental (ERP-0404) -------------------------------------------------

@router.get("/pesquisa")
def pesquisar(request: Request, q: str = "", texto: str = "", tipo: str = "", area: str = "", classificacao: str = "",
              estado: str = "", proprietario_id: int | None = None, classe_id: int | None = None,
              de: date | None = None, ate: date | None = None, ctx: Contexto = Depends(perm(AUD, "consultar")),
              db: Session = Depends(get_db)):
    resultado = pesquisa.pesquisar(db, ctx, q=q, texto=texto, tipo=tipo, area=area, classificacao=classificacao,
                                   estado=estado, proprietario_id=proprietario_id, classe_id=classe_id, de=de, ate=ate)
    if q or texto:
        pesquisa.registrar(db, coligada_id=ctx.coligada.id, usuario_id=ctx.usuario.id, recurso="PESQUISA",
                           operacao="PESQUISA", referencia=f"metadados='{q}' conteúdo='{texto}'",
                           motivo=f"{len(resultado)} resultado(s)", ip=_ip(request))
        db.commit()
    return resultado


@router.get("/auditoria/trilha")
def trilha(usuario_id: int | None = None, documento_id: int | None = None, operacao: str | None = None,
           resultado: str | None = None, recurso: str | None = None, inicio: date | None = None, fim: date | None = None,
           limit: int = Query(300, ge=1, le=2000), ctx: Contexto = Depends(perm(AUD, "consultar")),
           db: Session = Depends(get_db)):
    from datetime import datetime, time, timedelta
    stmt = select(Trilha, Usuario.nome).outerjoin(Usuario, Usuario.id == Trilha.usuario_id).where(
        Trilha.coligada_id == ctx.coligada.id)
    for coluna, valor in ((Trilha.usuario_id, usuario_id), (Trilha.documento_id, documento_id),
                          (Trilha.operacao, operacao), (Trilha.resultado, resultado), (Trilha.recurso, recurso)):
        if valor:
            stmt = stmt.where(coluna == valor)
    if inicio:
        stmt = stmt.where(Trilha.data >= datetime.combine(inicio, time.min))
    if fim:
        stmt = stmt.where(Trilha.data < datetime.combine(fim + timedelta(days=1), time.min))
    return [{**_cols(t), "usuario": nome or ("Acesso público" if t.usuario_id is None else f"#{t.usuario_id}")}
            for t, nome in db.execute(stmt.order_by(Trilha.id.desc()).limit(limit))]


# ---- repositório fiscal eletrônico (ERP-0405) ---------------------------------------------------

@router.get("/fiscal")
def listar_fiscal(tipo: str = "", chave: str = "", cnpj: str = "", inicio: date | None = None, fim: date | None = None,
                  situacao: str = "", ctx: Contexto = Depends(perm(FIS, "consultar")), db: Session = Depends(get_db)):
    return fiscal_repo.listar(db, ctx, tipo=tipo, chave=chave, cnpj=cnpj, de=inicio, ate=fim, situacao=situacao)


@router.get("/fiscal/{tipo}/{id}")
def obter_fiscal(tipo: str, id: int, request: Request, ctx: Contexto = Depends(perm(FIS, "consultar")),
                 db: Session = Depends(get_db)):
    obj, linha, _ = fiscal_repo.obter(db, ctx, tipo, id)
    pesquisa.registrar(db, coligada_id=ctx.coligada.id, usuario_id=ctx.usuario.id, recurso="FISCAL",
                       operacao="CONSULTA", referencia=f"{tipo} {linha['chave']}", ip=_ip(request))
    db.commit()
    return {**linha, "eventos": fiscal_repo.eventos(db, tipo, obj)}


@router.get("/fiscal/{tipo}/{id}/xml")
def baixar_xml(tipo: str, id: int, request: Request, ctx: Contexto = Depends(perm(FIS, "baixar")),
               db: Session = Depends(get_db)):
    obj, linha, xml = fiscal_repo.obter(db, ctx, tipo, id)
    if not xml:
        raise RegraNegocio("Documento sem XML completo guardado (só o resumo da distribuição DF-e)")
    pesquisa.registrar(db, coligada_id=ctx.coligada.id, usuario_id=ctx.usuario.id, recurso="FISCAL",
                       operacao="DOWNLOAD_XML", referencia=f"{tipo} {linha['chave']}", download=True, ip=_ip(request))
    db.commit()
    return _arquivo(xml.encode("utf-8"), f"{linha['chave']}-{tipo.lower()}.xml", "application/xml", linha["xml_sha256"])


@router.get("/fiscal/{tipo}/{id}/pdf")
def baixar_pdf(tipo: str, id: int, request: Request, ctx: Contexto = Depends(perm(FIS, "baixar")),
               db: Session = Depends(get_db)):
    obj, linha, _ = fiscal_repo.obter(db, ctx, tipo, id)
    conteudo = fiscal_repo.representacao_pdf(db, tipo, obj)
    pesquisa.registrar(db, coligada_id=ctx.coligada.id, usuario_id=ctx.usuario.id, recurso="FISCAL",
                       operacao="DOWNLOAD_PDF", referencia=f"{tipo} {linha['chave']}", download=True, ip=_ip(request))
    db.commit()
    return _arquivo(conteudo, f"{linha['chave']}.pdf", "application/pdf")


@router.get("/fiscal/{tipo}/{id}/eventos/{evento_id}/xml")
def baixar_xml_evento(tipo: str, id: int, evento_id: int, request: Request,
                      ctx: Contexto = Depends(perm(FIS, "baixar")), db: Session = Depends(get_db)):
    obj, linha, _ = fiscal_repo.obter(db, ctx, tipo, id)
    xml = fiscal_repo.xml_evento(db, tipo, obj, evento_id)
    pesquisa.registrar(db, coligada_id=ctx.coligada.id, usuario_id=ctx.usuario.id, recurso="FISCAL",
                       operacao="DOWNLOAD_XML_EVENTO", referencia=f"{tipo} {linha['chave']} evento {evento_id}",
                       download=True, ip=_ip(request))
    db.commit()
    return _arquivo(xml.encode("utf-8"), f"{linha['chave']}-evento-{evento_id}.xml", "application/xml")
