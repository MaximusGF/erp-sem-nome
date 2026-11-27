"""Arquivos transacionais no banco, versões imutáveis e descarte com retenção.

Sem commit: a rota confirma documento, arquivo e evento na mesma transação.
Nenhuma aprovação interna representa assinatura eletrônica.
"""
from datetime import date, datetime
from hashlib import sha256
import re

from fastapi import HTTPException
from sqlalchemy import func, or_, select, update

from app import relogio
from app.common import RegraNegocio
from app.modules.core.models import Usuario
from app.modules.seguranca.models import UsuarioAcesso
from app.modules.documentos import pesquisa
from app.modules.documentos.models import Acesso, Documento, Evento, Versao

LIMITE_ARQUIVO = 10 * 1024 * 1024
MIMES = {
    ".pdf": "application/pdf", ".txt": "text/plain", ".csv": "text/csv",
    ".xml": "application/xml", ".png": "image/png", ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


def agora():
    return relogio.agora()  # hora local do fuso de operação (TZ)


def evento(db, doc, usuario_id, acao, mensagem=""):
    db.add(Evento(documento_id=doc.id, usuario_id=usuario_id, acao=acao,
                  versao=doc.versao_atual, mensagem=mensagem, data=agora()))


def papel(db, doc, ctx):
    if ctx.usuario.admin or doc.proprietario_id == ctx.usuario.id:
        return "DONO"
    return db.scalar(select(Acesso.papel).where(Acesso.documento_id == doc.id,
                                              Acesso.usuario_id == ctx.usuario.id))


def consulta(ctx):
    stmt = select(Documento).where(Documento.coligada_id == ctx.coligada.id,
                                   Documento.filial_id.in_(ctx.filiais_ids))
    if not ctx.usuario.admin:
        stmt = stmt.where(or_(Documento.proprietario_id == ctx.usuario.id,
                              Documento.classificacao == "INTERNO",
                              Documento.id.in_(select(Acesso.documento_id).where(Acesso.usuario_id == ctx.usuario.id))))
    return stmt


def obter(db, id, ctx, operacao="ler", bloquear=False):
    stmt = consulta(ctx).where(Documento.id == id)
    if bloquear:
        stmt = stmt.with_for_update()
    doc = db.scalar(stmt)
    if doc is None:
        raise HTTPException(404, "Documento não encontrado")
    nivel = papel(db, doc, ctx)
    permitidos = {"editar": ("DONO", "EDITOR"), "revisar": ("DONO", "REVISOR"), "gerir": ("DONO",)}
    if operacao in permitidos and nivel not in permitidos[operacao]:
        raise HTTPException(403, "Acesso ao documento não permite esta operação")
    return doc


def salvar(db, ctx, dados, doc=None):
    if doc and doc.estado != "RASCUNHO":
        raise RegraNegocio("Somente metadados de rascunho podem ser alterados")
    if doc and dados.reter_ate < doc.reter_ate:
        raise RegraNegocio("O prazo de retenção não pode ser reduzido")
    if doc and dados.classificacao != doc.classificacao and papel(db, doc, ctx) != "DONO":
        raise RegraNegocio("Somente o proprietário pode alterar o sigilo")
    if doc is None:
        doc = Documento(coligada_id=ctx.coligada.id, filial_id=ctx.exigir_filial().id,
                        proprietario_id=ctx.usuario.id, **dados.model_dump())
        db.add(doc)
        db.flush()
        evento(db, doc, ctx.usuario.id, "CRIADO")
    else:
        for k, v in dados.model_dump().items():
            setattr(doc, k, v)
        evento(db, doc, ctx.usuario.id, "METADADOS_ALTERADOS")
    return doc


def adicionar_versao(db, doc, usuario_id, nome, conteudo, motivo, categoria="OUTRO"):
    if doc.estado not in ("RASCUNHO", "PUBLICADO"):
        raise RegraNegocio("Uma versão só pode ser enviada em rascunho ou após publicação")
    if not conteudo or len(conteudo) > LIMITE_ARQUIVO:
        raise RegraNegocio("Arquivo deve conter entre 1 byte e 10 MB")
    nome = (nome or "").strip()
    if not nome or len(nome) > 180 or re.search(r'[\\/\x00-\x1f]', nome) or nome in (".", ".."):
        raise RegraNegocio("Nome de arquivo inválido")
    ext = "." + nome.rsplit(".", 1)[-1].lower()
    if ext not in MIMES:
        raise RegraNegocio("Formato não permitido: use PDF, texto, XML, imagem, DOCX ou XLSX")
    if len((motivo or "").strip()) < 5 or len(motivo) > 255:
        raise RegraNegocio("Informe motivo da versão com 5 a 255 caracteres")
    digest = sha256(conteudo).hexdigest()
    anterior = db.scalar(select(Versao).where(Versao.documento_id == doc.id, Versao.numero == doc.versao_atual))
    if anterior and anterior.sha256 == digest:
        raise RegraNegocio("O conteúdo é idêntico ao da última versão")
    doc.versao_atual += 1
    doc.estado = "RASCUNHO"
    v = Versao(documento_id=doc.id, numero=doc.versao_atual, nome=nome, mime=MIMES[ext],
               tamanho=len(conteudo), sha256=digest, conteudo=conteudo,
               motivo=motivo.strip(), editor_id=usuario_id, criado_em=agora())
    if categoria not in pesquisa.CATEGORIAS_MOTIVO:
        raise RegraNegocio("Categoria do motivo inválida")
    db.add(v)
    evento(db, doc, usuario_id, "VERSAO_ENVIADA", f"[{categoria}] {motivo.strip()}")
    db.flush()
    _v10_ao_enviar(db, doc, v, conteudo)  # claude-2 — V10 pacote E
    pesquisa.indexar(db, doc, v, conteudo, categoria)
    return v


def versao(db, doc, numero):
    v = db.scalar(select(Versao).where(Versao.documento_id == doc.id, Versao.numero == numero))
    if v is None:
        raise HTTPException(404, "Versão não encontrada")
    return v


def conteudo_integro(v):
    if v.conteudo is None:
        raise RegraNegocio("Arquivo descartado segundo a política de retenção")
    if sha256(v.conteudo).hexdigest() != v.sha256 or len(v.conteudo) != v.tamanho:
        raise RegraNegocio("Falha de integridade: o arquivo não corresponde ao hash registrado")
    return v.conteudo


def transicao(db, doc, usuario_id, acao, motivo):
    if acao == "revisar":
        if doc.estado != "RASCUNHO" or doc.versao_atual == 0:
            raise RegraNegocio("Envie um arquivo em rascunho antes de solicitar revisão")
        conteudo_integro(versao(db, doc, doc.versao_atual))
        doc.estado = "EM_REVISAO"
    elif acao in ("publicar", "devolver"):
        if doc.estado != "EM_REVISAO":
            raise RegraNegocio("Documento não está em revisão")
        v = versao(db, doc, doc.versao_atual)
        if usuario_id == v.editor_id:
            raise RegraNegocio("A revisão deve ser feita por outra pessoa, diferente do editor da versão")
        if acao == "publicar":
            conteudo_integro(v)
            if doc.validade and doc.validade < date.today():
                raise RegraNegocio("Documento vencido não pode ser publicado")
            from app.modules.documentos import v10  # claude-2 — V10 (DOC-02): envelope em andamento bloqueia
            v10.antes_de_publicar(db, doc)
            v.aprovado_por, v.aprovado_em = usuario_id, agora()
            doc.versao_publicada = v.numero
            doc.estado = "PUBLICADO"
            v10.ao_publicar(db, doc, usuario_id)
        else:
            doc.estado = "RASCUNHO"
    elif acao == "arquivar":
        if doc.estado != "PUBLICADO":
            raise RegraNegocio("Somente documento publicado pode ser arquivado")
        doc.estado = "ARQUIVADO"
    elif acao == "solicitar-descarte":
        if doc.estado != "ARQUIVADO":
            raise RegraNegocio("Arquive o documento antes de solicitar descarte")
        validar_descarte(doc)
        doc.estado, doc.descarte_solicitado_por = "EM_DESCARTE", usuario_id
    elif acao == "descartar":
        if doc.estado != "EM_DESCARTE":
            raise RegraNegocio("Não há descarte solicitado")
        validar_descarte(doc)
        if doc.descarte_solicitado_por == usuario_id:
            raise RegraNegocio("Descarte exige aprovação de outra pessoa")
        # Não copiar bytes descartados para o log genérico de antes/depois.
        # O evento documental conserva ator, versão, motivo e os hashes originais.
        eliminar_conteudo(db, doc)
    elif acao == "cancelar-descarte":
        if doc.estado != "EM_DESCARTE":
            raise RegraNegocio("Não há descarte solicitado")
        doc.estado, doc.descarte_solicitado_por = "ARQUIVADO", None
    else:
        raise RegraNegocio("Ação documental desconhecida")
    evento(db, doc, usuario_id, acao.upper().replace("-", "_"), motivo)


def eliminar_conteudo(db, doc):
    """Apaga bytes e texto indexado de todas as versões; hashes, eventos e metadados permanecem."""
    db.execute(update(Versao).where(Versao.documento_id == doc.id).values(conteudo=None))
    pesquisa.apagar_textos(db, doc.id)
    doc.estado = "DESCARTADO"


def validar_descarte(doc):
    if doc.legal_hold:
        raise RegraNegocio("Documento sob legal hold: descarte bloqueado")
    if doc.reter_ate >= date.today():
        raise RegraNegocio("Prazo de retenção ainda não terminou")


def reter(db, doc, usuario_id, dados):
    if doc.estado == "DESCARTADO":
        raise RegraNegocio("Documento já descartado")
    if dados.reter_ate < doc.reter_ate:
        raise RegraNegocio("O prazo de retenção não pode ser reduzido")
    doc.reter_ate, doc.base_retencao, doc.legal_hold = dados.reter_ate, dados.base_retencao, dados.legal_hold
    if doc.estado == "EM_DESCARTE" and (doc.legal_hold or doc.reter_ate >= date.today()):
        doc.estado, doc.descarte_solicitado_por = "ARQUIVADO", None
    evento(db, doc, usuario_id, "RETENCAO_ALTERADA", dados.motivo)


def conceder(db, doc, ctx, dados):
    usuario = db.get(Usuario, dados.usuario_id)
    acesso_empresa = db.scalar(select(UsuarioAcesso.id).where(UsuarioAcesso.usuario_id == dados.usuario_id,
                                                            UsuarioAcesso.coligada_id == doc.coligada_id))
    if usuario is None or not usuario.ativo or (not usuario.admin and acesso_empresa is None):
        raise RegraNegocio("Usuário inativo ou sem acesso à coligada do documento")
    a = db.scalar(select(Acesso).where(Acesso.documento_id == doc.id, Acesso.usuario_id == usuario.id))
    if a is None:
        a = Acesso(documento_id=doc.id, usuario_id=usuario.id, papel=dados.papel)
        db.add(a)
    else:
        a.papel = dados.papel
    evento(db, doc, ctx.usuario.id, "ACESSO_CONCEDIDO", f"Usuário {usuario.id}: {dados.papel}")


def registrar_do_sistema(db, *, coligada_id, filial_id, proprietario_id, titulo, tipo, area, nome_arquivo, conteudo,
                         motivo, reter_anos=5, base_retencao="Registro de ciência/ato do colaborador", tags="", ator_id=None):
    """V10: grava no DMS um registro gerado por outro módulo (ciência de política, ficha do colaborador...).

    Nasce PUBLICADO e RESTRITO ao proprietário (e a quem tiver acesso concedido); o conteúdo da versão 1 é imutável.
    Sem commit: quem chama confirma na mesma transação."""
    hoje = date.today()
    ator_id = ator_id or proprietario_id
    doc = Documento(coligada_id=coligada_id, filial_id=filial_id, proprietario_id=proprietario_id, titulo=titulo[:180],
                    tipo=tipo, area=area, tags=tags[:255], classificacao="RESTRITO",
                    reter_ate=hoje.replace(year=hoje.year + reter_anos), base_retencao=base_retencao[:255])
    db.add(doc)
    db.flush()
    evento(db, doc, ator_id, "CRIADO", "Registro gerado pelo sistema")
    adicionar_versao(db, doc, ator_id, nome_arquivo, conteudo, motivo)
    doc.estado, doc.versao_publicada = "PUBLICADO", doc.versao_atual
    evento(db, doc, ator_id, "PUBLICAR", "Registro do sistema (não representa assinatura eletrônica)")
    return doc
# claude-2 — V10 pacote E: duplicidade, dado sensível e classificação sugerida no envio de versão
def _v10_ao_enviar(db, doc, v, conteudo):
    from app.modules.documentos import v10
    outros = db.scalar(select(func.count(Versao.id)).join(Documento, Documento.id == Versao.documento_id).where(
        Versao.sha256 == v.sha256, Documento.coligada_id == doc.coligada_id, Versao.documento_id != doc.id)) or 0
    if outros:
        evento(db, doc, v.editor_id, "DUPLICATA_DETECTADA", f"Mesmo conteúdo em {outros} outro(s) documento(s)")
    if v10.sensivel(conteudo, v.mime):
        evento(db, doc, v.editor_id, "DADO_SENSIVEL", "CPF ou e-mail no conteúdo: confirme a classificação restrita")
    if v.numero == 1:
        v10.aplicar_sugestao(db, doc, v.nome, v.mime)
