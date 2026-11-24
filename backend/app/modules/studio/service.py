"""claude-2 — Studio de projetos (IJP Design Studio), dentro do ERP: regras e rotas.

Quem acessa: o dono do projeto e o administrador do sistema veem e editam; o dono convida colegas para VER ou
EDITAR; os demais não enxergam o projeto (404, como se não existisse). Sem aprovação gerencial: cada projeto tem uma
revisão em edição e versões salvas (imutáveis, com hash); restaurar uma versão guarda antes o estado atual.

A cena (árvore em mm) e os comandos ficam em cena.py; aqui ficam o projeto, o acesso, as versões, o histórico de
comandos (desfazer/refazer, conflito de versão 409, repetição segura pelo comando_id) e os arquivos do projeto.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.seguranca.service import Contexto, perm
from app.modules.studio import armazenamento as arm
from app.modules.studio import cena
from app.modules.studio.models import (ArquivoStudio, ComandoStudio, NoCena, ParticipanteStudio, ProjetoStudio,
                                       RevisaoStudio)

FINALIDADES = ("FOTO", "PLANTA", "MEDICAO", "CONTRATO", "MODELO_3D", "RENDER", "DOCUMENTO", "OUTRO")
ARQUIVO_MAX_MB = 100


def _agora() -> datetime:
    return datetime.now().replace(microsecond=0)


def _hash_json(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def _conflito(codigo: str, mensagem: str, **extra) -> HTTPException:
    """409 no formato de erro de validação (lista com msg), que a tela do ERP já sabe exibir; `type` leva o código."""
    return HTTPException(409, [{"loc": ["body"], "msg": mensagem, "type": codigo, **extra}])


# ---- acesso --------------------------------------------------------------------------------------------------------

def papel(db: Session, ctx, p: ProjetoStudio) -> str | None:
    """DONO, ADMIN, EDITAR, VER ou None (sem acesso)."""
    if p.dono_id == ctx.usuario.id:
        return "DONO"
    if ctx.usuario.admin:
        return "ADMIN"
    part = db.scalar(select(ParticipanteStudio).where(ParticipanteStudio.projeto_id == p.id,
                                                      ParticipanteStudio.usuario_id == ctx.usuario.id))
    return part.papel if part else None


def _projeto(db: Session, ctx, id: int, editar: bool = False) -> ProjetoStudio:
    p = db.get(ProjetoStudio, id)
    pp = papel(db, ctx, p) if p is not None else None
    if pp is None:
        raise HTTPException(404, "Projeto não encontrado")
    if editar and pp == "VER":
        raise HTTPException(403, "Você foi convidado só para ver este projeto")
    return p


def _gerir(db: Session, ctx, p: ProjetoStudio) -> None:
    if papel(db, ctx, p) not in ("DONO", "ADMIN"):
        raise HTTPException(403, "Só o dono do projeto (ou o administrador) pode fazer isso")


def _revisao(db: Session, ctx, id: int, editar: bool = False) -> tuple[RevisaoStudio, ProjetoStudio]:
    r = db.get(RevisaoStudio, id)
    if r is None:
        raise HTTPException(404, "Revisão não encontrada")
    return r, _projeto(db, ctx, r.projeto_id, editar)


def _editavel(r: RevisaoStudio, p: ProjetoStudio) -> None:
    if r.status != "EM_EDICAO":
        raise RegraNegocio(f"A versão {r.sequencia} está salva e não se altera: restaure-a para continuar a partir dela")
    if p.status == "ARQUIVADO":
        raise RegraNegocio("Projeto arquivado: reative para alterar")


# ---- projeto -------------------------------------------------------------------------------------------------------

def _validar_cliente(db: Session, ctx, cliente_id: int | None, provisorio: str | None) -> None:
    from app.modules.cadastros.models import Parceiro
    if cliente_id is None and not (provisorio or "").strip():
        raise RegraNegocio("Informe o cliente do cadastro ou um nome provisório")
    if cliente_id is not None:
        c = db.get(Parceiro, cliente_id)
        if c is None or c.coligada_id not in (None, ctx.coligada.id):
            raise RegraNegocio("Cliente não encontrado")


def _validar_dossie(db: Session, dossie_id: int | None, cliente_id: int | None) -> None:
    if dossie_id is None:
        return
    from app.modules.formalizacao.models import DossieProjeto
    d = db.get(DossieProjeto, dossie_id)
    if d is None:
        raise RegraNegocio("Dossiê comercial não encontrado")
    if cliente_id is not None and d.cliente_id != cliente_id:
        raise RegraNegocio("O dossiê é de outro cliente")


def _nova_revisao(db: Session, ctx, p: ProjetoStudio, base: RevisaoStudio | None) -> RevisaoStudio:
    seq = (db.scalar(select(func.max(RevisaoStudio.sequencia)).where(RevisaoStudio.projeto_id == p.id)) or 0) + 1
    r = RevisaoStudio(projeto_id=p.id, sequencia=seq, revisao_pai_id=base.id if base else None, status="EM_EDICAO",
                      criada_por_id=ctx.usuario.id)
    db.add(r)
    db.flush()
    if base is None:
        cena.iniciar(db, r)
    else:
        cena.copiar(db, base, r)
    p.revisao_atual_id = r.id
    return r


def criar_projeto(db: Session, ctx, dados: "ProjetoIn") -> ProjetoStudio:
    from app.modules.core.service import proximo_numero
    filial_id = dados.filial_id or (ctx.filial.id if ctx.filial else None)
    if filial_id is None or filial_id not in (ctx.filiais_ids or []):
        raise RegraNegocio("Selecione uma filial do seu acesso")
    chave = dados.chave_idempotencia
    h = _hash_json(dados.model_dump(exclude={"chave_idempotencia"}))
    if chave:
        existente = db.scalar(select(ProjetoStudio).where(ProjetoStudio.chave_idempotencia == chave))
        if existente is not None:
            if existente.hash_criacao != h or existente.dono_id != ctx.usuario.id:
                raise _conflito("CHAVE_REPETIDA", "Esta chave de idempotência já foi usada com outros dados")
            return existente
    _validar_cliente(db, ctx, dados.cliente_id, dados.cliente_provisorio)
    _validar_dossie(db, dados.dossie_id, dados.cliente_id)
    if dados.obra_id is not None:
        from app.modules.projetos.models import Projeto as Obra
        if db.get(Obra, dados.obra_id) is None:
            raise RegraNegocio("Obra não encontrada em Projetos e obras")
    n = proximo_numero(db, filial_id, "STUDIO_PROJETO")
    p = ProjetoStudio(filial_id=filial_id, codigo=f"ST{_agora():%y}-{n:04d}", nome=dados.nome.strip(), descricao=dados.descricao,
                      cliente_id=dados.cliente_id, cliente_provisorio=(dados.cliente_provisorio or "").strip() or None,
                      local_obra=json.dumps(dados.local_obra, ensure_ascii=False) if dados.local_obra else None,
                      dono_id=ctx.usuario.id, dossie_id=dados.dossie_id, obra_id=dados.obra_id,
                      chave_idempotencia=chave, hash_criacao=h)
    db.add(p)
    db.flush()
    _nova_revisao(db, ctx, p, None)
    return p


def duplicar_projeto(db: Session, ctx, p: ProjetoStudio) -> ProjetoStudio:
    """Novo projeto, de quem duplicou, com a cena atual (sem convidados nem histórico)."""
    from app.modules.core.service import proximo_numero
    n = proximo_numero(db, p.filial_id, "STUDIO_PROJETO")
    novo = ProjetoStudio(filial_id=p.filial_id, codigo=f"ST{_agora():%y}-{n:04d}", nome=f"Cópia de {p.nome}"[:150],
                         descricao=p.descricao, cliente_id=p.cliente_id, cliente_provisorio=p.cliente_provisorio,
                         local_obra=p.local_obra, dono_id=ctx.usuario.id, dossie_id=p.dossie_id, obra_id=p.obra_id,
                         origem_projeto_id=p.id)
    db.add(novo)
    db.flush()
    _nova_revisao(db, ctx, novo, db.get(RevisaoStudio, p.revisao_atual_id))
    return novo


# ---- versões ---------------------------------------------------------------------------------------------------------

def salvar_versao(db: Session, ctx, r: RevisaoStudio, p: ProjetoStudio, nome: str) -> RevisaoStudio:
    """Congela a revisão em edição como versão (com hash) e continua o trabalho numa cópia."""
    _editavel(r, p)
    r.status, r.nome, r.hash_conteudo = "SALVA", nome.strip()[:120], _hash_json(cena.canonico(db, r))
    r.salva_em, r.salva_por_id = _agora(), ctx.usuario.id
    return _nova_revisao(db, ctx, p, r)


def restaurar_versao(db: Session, ctx, versao: RevisaoStudio, p: ProjetoStudio) -> RevisaoStudio:
    """Volta a trabalhar a partir de uma versão salva; o estado atual vira uma versão antes, para nada se perder."""
    if versao.status != "SALVA":
        raise RegraNegocio("Escolha uma versão salva para restaurar")
    if p.status == "ARQUIVADO":
        raise RegraNegocio("Projeto arquivado: reative para alterar")
    atual = db.get(RevisaoStudio, p.revisao_atual_id)
    if atual is not None and atual.status == "EM_EDICAO":
        atual.status, atual.nome = "SALVA", f"Antes de restaurar a versão {versao.sequencia}"
        atual.hash_conteudo = _hash_json(cena.canonico(db, atual))
        atual.salva_em, atual.salva_por_id = _agora(), ctx.usuario.id
    return _nova_revisao(db, ctx, p, versao)


# ---- comandos ------------------------------------------------------------------------------------------------------

def executar_comando(db: Session, ctx, revisao_id: int, comando_id: str, tipo: str, dados: dict, versao_base: int,
                     validar: bool = False, desfaz: ComandoStudio | None = None, refaz: ComandoStudio | None = None) -> dict:
    r, p = _revisao(db, ctx, revisao_id, editar=True)
    h = _hash_json({"tipo": tipo, "dados": dados})
    anterior = db.scalar(select(ComandoStudio).where(ComandoStudio.comando_id == comando_id))
    if anterior is not None and not validar:
        if anterior.revisao_id != r.id or anterior.hash_dados != h:
            raise _conflito("CHAVE_REPETIDA", "Este comando já foi usado com outros dados")
        return {"versao": anterior.versao_resultado, "repetido": True, **json.loads(anterior.resultado or "{}")}
    if tipo not in cena.COMANDOS:
        raise RegraNegocio(f"Comando desconhecido: {tipo}")
    _editavel(r, p)
    if versao_base != r.versao_cena:
        raise _conflito("VERSAO_CONFLITO", f"O projeto mudou (versão {r.versao_cena}; a tela tinha a {versao_base}): recarregue",
                        versao_atual=r.versao_cena)
    if validar:  # executa num ponto de salvamento e desfaz: nada fica gravado
        ponto = db.begin_nested()
        try:
            prev, _ = cena.COMANDOS[tipo](db, r, dict(dados))
            db.flush()
        finally:
            ponto.rollback()
        return {"valido": True, "versao_prevista": r.versao_cena + 1, "avisos": prev.get("avisos", [])}
    resultado, inverso = cena.COMANDOS[tipo](db, r, dict(dados))  # erro: a requisição não faz commit, nada fica
    db.flush()
    db.add(ComandoStudio(revisao_id=r.id, comando_id=comando_id, tipo=tipo, dados=json.dumps(dados, ensure_ascii=False),
                         hash_dados=h, inverso=json.dumps(inverso, ensure_ascii=False) if inverso else None,
                         versao_base=r.versao_cena, versao_resultado=r.versao_cena + 1,
                         resultado=json.dumps(resultado, ensure_ascii=False), autor_id=ctx.usuario.id,
                         desfaz_comando_id=desfaz.id if desfaz else None, e_refazer=refaz is not None))
    if desfaz is not None:
        desfaz.desfeito = True
    if refaz is not None:
        refaz.refeito = True
    r.versao_cena += 1
    if p.status == "ABERTO":
        p.status = "EM_ANDAMENTO"
    db.flush()
    return {"versao": r.versao_cena, **resultado}


def desfazer(db: Session, ctx, revisao_id: int, versao_base: int) -> dict:
    r, _ = _revisao(db, ctx, revisao_id, editar=True)
    alvo = db.scalar(select(ComandoStudio).where(ComandoStudio.revisao_id == r.id, ComandoStudio.inverso.is_not(None),
                                                 ComandoStudio.desfeito.is_(False), ComandoStudio.desfaz_comando_id.is_(None))
                     .order_by(ComandoStudio.id.desc()))
    if alvo is None:
        raise RegraNegocio("Nada para desfazer")
    inv = json.loads(alvo.inverso)
    return executar_comando(db, ctx, r.id, uuid.uuid4().hex, inv["tipo"], inv["dados"], versao_base, desfaz=alvo)


def refazer(db: Session, ctx, revisao_id: int, versao_base: int) -> dict:
    """Refaz o último desfazer, enquanto nada novo tiver sido feito depois dele."""
    r, _ = _revisao(db, ctx, revisao_id, editar=True)
    pendentes = []
    for c in db.scalars(select(ComandoStudio).where(ComandoStudio.revisao_id == r.id).order_by(ComandoStudio.id.desc())):
        if c.e_refazer:
            continue
        if c.desfaz_comando_id is None:
            break  # um comando novo encerra a pilha de refazer
        if not c.refeito:
            pendentes.append(c)
    if not pendentes:
        raise RegraNegocio("Nada para refazer")
    alvo = pendentes[0]
    inv = json.loads(alvo.inverso)
    return executar_comando(db, ctx, r.id, uuid.uuid4().hex, inv["tipo"], inv["dados"], versao_base, refaz=alvo)


# ---- arquivos ------------------------------------------------------------------------------------------------------

def guardar_arquivo(db: Session, ctx, p: ProjetoStudio, nome: str, dados: bytes, mime: str, finalidade: str) -> ArquivoStudio:
    if finalidade not in FINALIDADES:
        raise RegraNegocio(f"Finalidade deve ser uma de: {', '.join(FINALIDADES)}")
    if not dados:
        raise RegraNegocio("Arquivo vazio")
    if len(dados) > ARQUIVO_MAX_MB * 1024 * 1024:
        raise RegraNegocio(f"Arquivo maior que {ARQUIVO_MAX_MB} MB")
    if p.status == "ARQUIVADO":
        raise RegraNegocio("Projeto arquivado: reative para enviar arquivos")
    from app.modules.core.service import coligada_da_filial
    sha = hashlib.sha256(dados).hexdigest()
    chave = arm.chave_para(coligada_da_filial(db, p.filial_id), sha)
    dest = arm.destino()
    dest.gravar(chave, dados, mime)
    nome = (nome or "arquivo").replace("\\", "/").split("/")[-1][:200]
    f = ArquivoStudio(projeto_id=p.id, nome=nome, finalidade=finalidade, mime=(mime or "application/octet-stream")[:100],
                      tamanho=len(dados), sha256=sha, chave=chave, destino=dest.nome, enviado_por_id=ctx.usuario.id)
    db.add(f)
    db.flush()
    return f


# ---- saída ---------------------------------------------------------------------------------------------------------

def _usuario(db: Session, uid: int | None) -> str | None:
    if not uid:
        return None
    from app.modules.core.models import Usuario
    u = db.get(Usuario, uid)
    return u.nome if u else None


def _cliente_nome(db: Session, p: ProjetoStudio) -> str:
    if p.cliente_id:
        from app.modules.cadastros.models import Parceiro
        c = db.get(Parceiro, p.cliente_id)
        return c.nome if c else "?"
    return f"{p.cliente_provisorio} (provisório)"


def _dossie(db: Session, dossie_id: int | None) -> str | None:
    if not dossie_id:
        return None
    from app.modules.formalizacao.models import DossieProjeto
    d = db.get(DossieProjeto, dossie_id)
    return f"{d.codigo} · {d.nome_projeto}" if d else None


def _revisao_out(db: Session, r: RevisaoStudio) -> dict:
    return {"id": r.id, "sequencia": r.sequencia, "status": r.status, "nome": r.nome, "versao_cena": r.versao_cena,
            "revisao_pai_id": r.revisao_pai_id, "hash_conteudo": r.hash_conteudo, "criada_em": r.criado_em,
            "salva_em": r.salva_em, "salva_por": _usuario(db, r.salva_por_id)}


def resumo(db: Session, ctx, p: ProjetoStudio) -> dict:
    return {"id": p.id, "codigo": p.codigo, "nome": p.nome, "status": p.status, "cliente": _cliente_nome(db, p),
            "dono": _usuario(db, p.dono_id), "meu_papel": papel(db, ctx, p), "atualizado_em": p.atualizado_em}


def detalhe(db: Session, ctx, p: ProjetoStudio) -> dict:
    revisoes = list(db.scalars(select(RevisaoStudio).where(RevisaoStudio.projeto_id == p.id).order_by(RevisaoStudio.sequencia.desc())))
    atual = db.get(RevisaoStudio, p.revisao_atual_id) if p.revisao_atual_id else None
    ambientes = []
    if atual is not None:
        for n in db.scalars(select(NoCena).where(NoCena.revisao_id == atual.id, NoCena.tipo == "AMBIENTE", NoCena.removido.is_(False))
                            .order_by(NoCena.ordem, NoCena.id)):
            c = json.loads(n.propriedades).get("contorno_mm") or []
            area = abs(sum(c[i][0] * c[(i + 1) % len(c)][1] - c[(i + 1) % len(c)][0] * c[i][1] for i in range(len(c)))) / 2e6 if c else 0
            ambientes.append({"chave": n.chave, "nome": n.nome, "area_m2": round(area, 2)})
    arquivos = [{"id": f.id, "nome": f.nome, "finalidade": f.finalidade, "tamanho_mb": round(f.tamanho / 1e6, 2), "mime": f.mime,
                 "sha256": f.sha256, "status": f.status, "motivo_remocao": f.motivo_remocao, "enviado_em": f.criado_em,
                 "enviado_por": _usuario(db, f.enviado_por_id)}
                for f in db.scalars(select(ArquivoStudio).where(ArquivoStudio.projeto_id == p.id).order_by(ArquivoStudio.id.desc()))]
    participantes = [{"usuario_id": x.usuario_id, "nome": _usuario(db, x.usuario_id), "papel": x.papel}
                     for x in db.scalars(select(ParticipanteStudio).where(ParticipanteStudio.projeto_id == p.id).order_by(ParticipanteStudio.id))]
    return {**resumo(db, ctx, p), "descricao": p.descricao, "cliente_id": p.cliente_id, "cliente_provisorio": p.cliente_provisorio,
            "local_obra": json.loads(p.local_obra) if p.local_obra else None, "dono_id": p.dono_id, "dossie_id": p.dossie_id,
            "dossie": _dossie(db, p.dossie_id), "obra_id": p.obra_id, "filial_id": p.filial_id, "versao": p.versao,
            "arquivado_em": p.arquivado_em, "motivo_arquivamento": p.motivo_arquivamento, "criado_em": p.criado_em,
            "revisao_atual": _revisao_out(db, atual) if atual else None,
            "versoes": [_revisao_out(db, r) for r in revisoes if r.status == "SALVA"],
            "ambientes": ambientes, "arquivos": arquivos, "participantes": participantes}


# ---- API -------------------------------------------------------------------------------------------------------------

router = APIRouter(prefix="/studio", tags=["Studio de projetos"])

LER = perm("STU_PROJETOS", "consultar")
INCLUIR = perm("STU_PROJETOS", "incluir")
ALTERAR = perm("STU_PROJETOS", "alterar")
ARQUIVAR = perm("STU_PROJETOS", "arquivar")
CENA = perm("STU_CENA", "alterar")
ARQ_LER = perm("STU_ARQUIVOS", "consultar")
ARQ_INCLUIR = perm("STU_ARQUIVOS", "incluir")
ARQ_EXCLUIR = perm("STU_ARQUIVOS", "excluir")


def _erro(fn):
    try:
        return fn()
    except RegraNegocio as e:
        raise HTTPException(422, str(e))


class ProjetoIn(BaseModel):
    nome: str = Field(min_length=3, max_length=150)
    descricao: str | None = Field(default=None, max_length=4000)
    cliente_id: int | None = None
    cliente_provisorio: str | None = Field(default=None, max_length=150)
    local_obra: dict | None = None
    obra_id: int | None = None
    dossie_id: int | None = None
    filial_id: int | None = None
    chave_idempotencia: str | None = Field(default=None, max_length=80)


class ProjetoEdicaoIn(ProjetoIn):
    versao: int


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=300)


class VersaoNomeIn(BaseModel):
    nome: str = Field(min_length=3, max_length=120)


class ComandoIn(BaseModel):
    comando_id: str = Field(min_length=8, max_length=64)
    tipo: str = Field(max_length=40)
    dados: dict = {}
    versao_base: int


class VersaoIn(BaseModel):
    versao_base: int


class ParticipanteIn(BaseModel):
    usuario_id: int
    papel: str = Field(pattern="^(VER|EDITAR)$")


class ImportarIn(BaseModel):
    ambiente_id: int
    pai: str = Field(min_length=1, max_length=32)
    versao_base: int
    comando_id: str = Field(min_length=8, max_length=64)


@router.get("/projetos")
def listar(busca: str | None = None, arquivados: bool = False, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    q = select(ProjetoStudio).where(ProjetoStudio.filial_id.in_(ctx.filiais_ids or [0]))
    if not ctx.usuario.admin:
        convidado = select(ParticipanteStudio.projeto_id).where(ParticipanteStudio.usuario_id == ctx.usuario.id)
        q = q.where(or_(ProjetoStudio.dono_id == ctx.usuario.id, ProjetoStudio.id.in_(convidado)))
    if not arquivados:
        q = q.where(ProjetoStudio.status != "ARQUIVADO")
    if busca:
        t = f"%{busca.strip()}%"
        q = q.where(ProjetoStudio.nome.ilike(t) | ProjetoStudio.codigo.ilike(t) | ProjetoStudio.cliente_provisorio.ilike(t))
    return [resumo(db, ctx, p) for p in db.scalars(q.order_by(ProjetoStudio.atualizado_em.desc(), ProjetoStudio.id.desc()).limit(200))]


@router.post("/projetos", status_code=201)
def novo(dados: ProjetoIn, ctx: Contexto = Depends(INCLUIR), db: Session = Depends(get_db)):
    p = _erro(lambda: criar_projeto(db, ctx, dados))
    db.commit()
    return detalhe(db, ctx, p)


@router.get("/projetos/{id}")
def ver(id: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    return detalhe(db, ctx, _projeto(db, ctx, id))


@router.put("/projetos/{id}")
def editar(id: int, dados: ProjetoEdicaoIn, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    p = _projeto(db, ctx, id, editar=True)
    if dados.versao != p.versao:
        raise _conflito("VERSAO_CONFLITO", "O cadastro foi alterado por outra pessoa: recarregue", versao_atual=p.versao)
    _erro(lambda: (_validar_cliente(db, ctx, dados.cliente_id, dados.cliente_provisorio),
                   _validar_dossie(db, dados.dossie_id, dados.cliente_id)))
    p.nome, p.descricao = dados.nome.strip(), dados.descricao
    p.cliente_id, p.cliente_provisorio = dados.cliente_id, (dados.cliente_provisorio or "").strip() or None
    p.local_obra = json.dumps(dados.local_obra, ensure_ascii=False) if dados.local_obra else None
    p.obra_id, p.dossie_id = dados.obra_id, dados.dossie_id
    p.versao += 1
    db.commit()
    return detalhe(db, ctx, p)


@router.post("/projetos/{id}/duplicar", status_code=201)
def duplicar(id: int, ctx: Contexto = Depends(INCLUIR), db: Session = Depends(get_db)):
    novo_p = _erro(lambda: duplicar_projeto(db, ctx, _projeto(db, ctx, id)))
    db.commit()
    return detalhe(db, ctx, novo_p)


@router.post("/projetos/{id}/arquivar")
def arquivar(id: int, dados: MotivoIn, ctx: Contexto = Depends(ARQUIVAR), db: Session = Depends(get_db)):
    p = _projeto(db, ctx, id)
    _gerir(db, ctx, p)
    if p.status == "ARQUIVADO":
        raise HTTPException(422, "Projeto já arquivado")
    p.status, p.arquivado_em, p.motivo_arquivamento = "ARQUIVADO", _agora(), dados.motivo.strip()
    p.versao += 1
    db.commit()
    return detalhe(db, ctx, p)


@router.post("/projetos/{id}/reativar")
def reativar(id: int, ctx: Contexto = Depends(ARQUIVAR), db: Session = Depends(get_db)):
    p = _projeto(db, ctx, id)
    _gerir(db, ctx, p)
    if p.status != "ARQUIVADO":
        raise HTTPException(422, "Projeto não está arquivado")
    p.status, p.arquivado_em = "EM_ANDAMENTO", None
    p.versao += 1
    db.commit()
    return detalhe(db, ctx, p)


# participantes

@router.get("/usuarios")
def usuarios(busca: str = "", ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    """Colegas para convidar (ativos), só nome e e-mail."""
    from app.modules.core.models import Usuario
    q = select(Usuario).where(Usuario.ativo.is_(True), Usuario.id != ctx.usuario.id)
    if busca.strip():
        t = f"%{busca.strip()}%"
        q = q.where(Usuario.nome.ilike(t) | Usuario.email.ilike(t))
    return [{"id": u.id, "nome": u.nome, "email": u.email} for u in db.scalars(q.order_by(Usuario.nome).limit(30))]


@router.put("/projetos/{id}/participantes")
def convidar(id: int, dados: ParticipanteIn, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    from app.modules.core.models import Usuario
    p = _projeto(db, ctx, id)
    _gerir(db, ctx, p)
    u = db.get(Usuario, dados.usuario_id)
    if u is None or not u.ativo:
        raise HTTPException(422, "Usuário não encontrado")
    if u.id == p.dono_id:
        raise HTTPException(422, "O dono já tem acesso total")
    part = db.scalar(select(ParticipanteStudio).where(ParticipanteStudio.projeto_id == p.id, ParticipanteStudio.usuario_id == u.id))
    if part is None:
        db.add(ParticipanteStudio(projeto_id=p.id, usuario_id=u.id, papel=dados.papel, convidado_por_id=ctx.usuario.id))
        from app.modules.workflow.notificacoes import notificar
        notificar(db, u.id, "STUDIO_CONVITE", f"Convite para o projeto {p.codigo}",
                  f"{ctx.usuario.nome} convidou você para {'editar' if dados.papel == 'EDITAR' else 'ver'} {p.nome}",
                  link=f"/studio/projetos/{p.id}", chave=f"stu-convite-{p.id}-{u.id}")
    else:
        part.papel = dados.papel
    db.commit()
    return detalhe(db, ctx, p)


@router.delete("/projetos/{id}/participantes/{usuario_id}")
def remover_participante(id: int, usuario_id: int, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    p = _projeto(db, ctx, id)
    _gerir(db, ctx, p)
    part = db.scalar(select(ParticipanteStudio).where(ParticipanteStudio.projeto_id == p.id, ParticipanteStudio.usuario_id == usuario_id))
    if part is not None:
        db.delete(part)
        db.commit()
    return detalhe(db, ctx, p)


# cena e versões

@router.get("/revisoes/{id}/cena")
def ver_cena(id: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    r, p = _revisao(db, ctx, id)
    return {"revisao": _revisao_out(db, r), "nos": cena.cena(db, r),
            "editavel": r.status == "EM_EDICAO" and p.status != "ARQUIVADO" and papel(db, ctx, p) != "VER",
            "projeto": {"id": p.id, "codigo": p.codigo, "nome": p.nome, "revisao_atual_id": p.revisao_atual_id}}


@router.post("/revisoes/{id}/comandos")
def comando(id: int, dados: ComandoIn, ctx: Contexto = Depends(CENA), db: Session = Depends(get_db)):
    out = _erro(lambda: executar_comando(db, ctx, id, dados.comando_id, dados.tipo, dados.dados, dados.versao_base))
    db.commit()
    return out


@router.post("/revisoes/{id}/comandos/validar")
def validar_comando(id: int, dados: ComandoIn, ctx: Contexto = Depends(CENA), db: Session = Depends(get_db)):
    out = _erro(lambda: executar_comando(db, ctx, id, dados.comando_id, dados.tipo, dados.dados, dados.versao_base, validar=True))
    db.rollback()
    return out


@router.post("/revisoes/{id}/desfazer")
def desfazer_api(id: int, dados: VersaoIn, ctx: Contexto = Depends(CENA), db: Session = Depends(get_db)):
    out = _erro(lambda: desfazer(db, ctx, id, dados.versao_base))
    db.commit()
    return out


@router.post("/revisoes/{id}/refazer")
def refazer_api(id: int, dados: VersaoIn, ctx: Contexto = Depends(CENA), db: Session = Depends(get_db)):
    out = _erro(lambda: refazer(db, ctx, id, dados.versao_base))
    db.commit()
    return out


@router.post("/revisoes/{id}/importar-ambiente")
def importar_ambiente(id: int, dados: ImportarIn, ctx: Contexto = Depends(CENA), db: Session = Depends(get_db)):
    """Traz um ambiente do editor de Ambientes 3D para a cena (cópia em mm), como um comando que se desfaz."""
    from app.modules.ambientes3d.service import Ambiente3D
    r, p = _revisao(db, ctx, id, editar=True)
    a = db.get(Ambiente3D, dados.ambiente_id)
    if a is None or a.filial_id not in (ctx.filiais_ids or []):
        raise HTTPException(404, "Ambiente não encontrado")

    def fazer():
        _editavel(r, p)
        if dados.versao_base != r.versao_cena:
            raise _conflito("VERSAO_CONFLITO", "O projeto mudou: recarregue", versao_atual=r.versao_cena)
        chave = cena.importar_ambiente(db, r, a, dados.pai)
        db.add(ComandoStudio(revisao_id=r.id, comando_id=dados.comando_id, tipo="ambiente.importar",
                             dados=json.dumps({"ambiente_id": a.id, "pai": dados.pai}), hash_dados="",
                             inverso=json.dumps({"tipo": "no.remover", "dados": {"chave": chave}}),
                             versao_base=r.versao_cena, versao_resultado=r.versao_cena + 1,
                             resultado=json.dumps({"chave": chave}), autor_id=ctx.usuario.id))
        r.versao_cena += 1
        return {"versao": r.versao_cena, "chave": chave}
    out = _erro(fazer)
    db.commit()
    return out


@router.get("/revisoes/{id}/historico")
def historico(id: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    r, _ = _revisao(db, ctx, id)
    return [{"id": c.id, "tipo": c.tipo, "dados": json.loads(c.dados), "versao_resultado": c.versao_resultado,
             "desfeito": c.desfeito, "desfaz": c.desfaz_comando_id, "autor": _usuario(db, c.autor_id), "em": c.criado_em}
            for c in db.scalars(select(ComandoStudio).where(ComandoStudio.revisao_id == r.id).order_by(ComandoStudio.id.desc()).limit(300))]


@router.get("/projetos/{id}/historico")
def historico_projeto(id: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    """Tudo o que mudou no projeto, em todas as versões (a mais nova primeiro)."""
    p = _projeto(db, ctx, id)
    revs = {r.id: r for r in db.scalars(select(RevisaoStudio).where(RevisaoStudio.projeto_id == p.id))}
    q = (select(ComandoStudio).where(ComandoStudio.revisao_id.in_(list(revs) or [0]))
         .order_by(ComandoStudio.id.desc()).limit(500))
    return [{"id": c.id, "tipo": c.tipo, "dados": json.loads(c.dados), "versao_resultado": c.versao_resultado,
             "desfeito": c.desfeito, "desfaz": c.desfaz_comando_id, "autor": _usuario(db, c.autor_id), "em": c.criado_em,
             "revisao": revs[c.revisao_id].nome or ("Em edição" if revs[c.revisao_id].status == "EM_EDICAO" else f"Versão {revs[c.revisao_id].sequencia}")}
            for c in db.scalars(q)]


@router.post("/revisoes/{id}/salvar-versao")
def salvar_versao_api(id: int, dados: VersaoNomeIn, ctx: Contexto = Depends(CENA), db: Session = Depends(get_db)):
    r, p = _revisao(db, ctx, id, editar=True)
    _erro(lambda: salvar_versao(db, ctx, r, p, dados.nome))
    db.commit()
    return detalhe(db, ctx, p)


@router.post("/revisoes/{id}/restaurar")
def restaurar_api(id: int, ctx: Contexto = Depends(CENA), db: Session = Depends(get_db)):
    r, p = _revisao(db, ctx, id, editar=True)
    _erro(lambda: restaurar_versao(db, ctx, r, p))
    db.commit()
    return detalhe(db, ctx, p)


@router.get("/revisoes/{id}/comparar/{outra}")
def comparar_api(id: int, outra: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    r1, p1 = _revisao(db, ctx, id)
    r2, p2 = _revisao(db, ctx, outra)
    if p1.id != p2.id:
        raise HTTPException(422, "As versões são de projetos diferentes")
    return {"de": r1.sequencia, "para": r2.sequencia, "itens": cena.comparar(db, r1, r2)}


# arquivos

@router.post("/projetos/{id}/arquivos", status_code=201)
def enviar_arquivo(id: int, arquivo: UploadFile = File(...), finalidade: str = Form("OUTRO"),
                   ctx: Contexto = Depends(ARQ_INCLUIR), db: Session = Depends(get_db)):
    p = _projeto(db, ctx, id, editar=True)
    dados = arquivo.file.read(ARQUIVO_MAX_MB * 1024 * 1024 + 1)
    _erro(lambda: guardar_arquivo(db, ctx, p, arquivo.filename or "arquivo", dados, arquivo.content_type or "", finalidade))
    db.commit()
    return detalhe(db, ctx, p)


@router.get("/arquivos/{id}/baixar")
def baixar_arquivo(id: int, ctx: Contexto = Depends(ARQ_LER), db: Session = Depends(get_db)):
    f = db.get(ArquivoStudio, id)
    if f is None:
        raise HTTPException(404, "Arquivo não encontrado")
    _projeto(db, ctx, f.projeto_id)
    if f.status != "ATIVO":
        raise HTTPException(404, "Arquivo removido do projeto")
    dest = arm.destino()
    if isinstance(dest, arm.S3):
        return RedirectResponse(dest.url(f.chave, 300), status_code=302)
    if not dest.existe(f.chave):
        raise HTTPException(404, "Conteúdo do arquivo não encontrado no armazenamento")
    return FileResponse(dest.caminho(f.chave), media_type=f.mime, filename=f.nome)


@router.post("/arquivos/{id}/remover")
def remover_arquivo(id: int, dados: MotivoIn, ctx: Contexto = Depends(ARQ_EXCLUIR), db: Session = Depends(get_db)):
    f = db.get(ArquivoStudio, id)
    if f is None:
        raise HTTPException(404, "Arquivo não encontrado")
    p = _projeto(db, ctx, f.projeto_id, editar=True)
    if f.status != "ATIVO":
        raise HTTPException(422, "Arquivo já removido")
    f.status, f.motivo_remocao = "REMOVIDO", dados.motivo.strip()[:300]  # só desvincula: o conteúdo fica guardado
    db.commit()
    return detalhe(db, ctx, p)


@router.get("/ambientes-3d")
def ambientes_3d(ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    """Ambientes do editor de Ambientes 3D que podem ser trazidos para a cena (cópia)."""
    from app.modules.ambientes3d.service import Ambiente3D
    q = select(Ambiente3D).where(Ambiente3D.filial_id.in_(ctx.filiais_ids or [0])).order_by(Ambiente3D.id.desc()).limit(100)
    return [{"id": a.id, "nome": a.nome, "tipo": a.tipo, "ficticio": a.ficticio} for a in db.scalars(q)]
