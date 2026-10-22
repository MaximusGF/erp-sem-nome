from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.atlas import catalogo
from app.modules.atlas.cobertura import SITUACOES
from app.modules.atlas.models import AtlasAnotacao
from app.modules.consultas import exportacao
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/atlas", tags=["Atlas (catálogo funcional)"])

Situacao = Literal["implementado", "parcial", "nao_iniciado", "descartado"]


def _anotacoes(db: Session) -> dict[str, dict]:
    return {a.tela_id: {"situacao": a.situacao, "responsavel": a.responsavel, "prioridade": a.prioridade,
                        "observacao": a.observacao} for a in db.scalars(select(AtlasAnotacao))}


def _aplicar(resumo: dict, anotacao: dict | None) -> dict:
    """A anotação da equipe substitui a situação estimada e acrescenta responsável, prioridade e observação."""
    if not anotacao:
        return {**resumo, "anotado": False}
    out = {**resumo, "anotado": True, "responsavel": anotacao["responsavel"],
           "prioridade": anotacao["prioridade"]}
    if anotacao["situacao"]:
        out["situacao"] = anotacao["situacao"]
    if anotacao["observacao"]:
        out["observacao"] = anotacao["observacao"]
    return out


@router.get("/resumo")
def resumo(ctx: Contexto = Depends(perm("ATLAS", "consultar")), db: Session = Depends(get_db)):
    """Totais do catálogo, distribuição dos campos e quanto das telas já existe no sistema."""
    anotacoes = _anotacoes(db)
    dados = dict(catalogo.resumo())
    cobertura = dict(dados["cobertura"])
    cobertura["descartado"] = 0
    for tela_id, a in anotacoes.items():
        if not a["situacao"]:
            continue
        atual = catalogo.tela(tela_id)
        if atual and a["situacao"] != atual["situacao"]:
            cobertura[atual["situacao"]] = max(0, cobertura.get(atual["situacao"], 0) - 1)
            cobertura[a["situacao"]] = cobertura.get(a["situacao"], 0) + 1
    dados["cobertura"] = cobertura
    dados["anotacoes"] = len(anotacoes)
    dados["referencias"] = {nome: _tamanho(bloco) for nome, bloco in catalogo.referencias().items()}
    cadernos = catalogo.cobertura_referencias()
    dados["cadernos"] = {"totais": cadernos["totais"], "por_caderno": cadernos["por_caderno"],
                         "por_lane": cadernos["por_lane"]}
    dados["telas_por_lane"] = _telas_por_lane(anotacoes)
    return dados


def _telas_por_lane(anotacoes: dict[str, dict]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for t in catalogo.telas():
        situacao = (anotacoes.get(t["id"]) or {}).get("situacao") or t["situacao"]
        lane = out.setdefault(t["lane"], {"total": 0, "implementado": 0, "parcial": 0, "nao_iniciado": 0,
                                          "descartado": 0})
        lane["total"] += 1
        lane[situacao] += 1
    return dict(sorted(out.items()))


def _tamanho(bloco: dict) -> dict[str, int]:
    return {k: len(v) for k, v in bloco.items() if isinstance(v, list)}


@router.get("/dominios")
def dominios(ctx: Contexto = Depends(perm("ATLAS", "consultar"))):
    return catalogo.dominios()


@router.get("/telas")
def telas(dominio: str | None = None, situacao: str | None = None, q: str | None = None,
          ctx: Contexto = Depends(perm("ATLAS", "consultar")), db: Session = Depends(get_db)):
    anotacoes = _anotacoes(db)
    lista = [_aplicar(t, anotacoes.get(t["id"])) for t in catalogo.telas(dominio, None, q)]
    if situacao:
        lista = [t for t in lista if t["situacao"] == situacao]
    return sorted(lista, key=lambda t: (t.get("prioridade") or 9999, t["id"]))


@router.get("/telas/{tela_id}")
def tela(tela_id: str, ctx: Contexto = Depends(perm("ATLAS", "consultar")), db: Session = Depends(get_db)):
    dados = catalogo.tela(tela_id.upper())
    if not dados:
        raise HTTPException(404, "Tela não encontrada no catálogo")
    return _aplicar(dados, _anotacoes(db).get(dados["id"]))


@router.get("/campos")
def campos(q: str | None = None, dominio: str | None = None, obrigatoriedade: str | None = None,
           controle: str | None = None, entidade: str | None = None, limite: int = Query(200, ge=1, le=2000),
           ctx: Contexto = Depends(perm("ATLAS", "consultar"))):
    """Contrato de campos: busca por nome/campo de API, filtrando por domínio, obrigatoriedade, controle e entidade."""
    return catalogo.campos(q, dominio, obrigatoriedade, controle, entidade, limite)


@router.get("/entidades")
def entidades(ctx: Contexto = Depends(perm("ATLAS", "consultar"))):
    """Entidades que os campos referenciam — a base do modelo de dados e das chaves de relacionamento."""
    return catalogo.entidades()


@router.get("/referencias")
def referencias(ctx: Contexto = Depends(perm("ATLAS", "consultar"))):
    return catalogo.referencias()


@router.get("/referencias/cobertura")
def referencias_cobertura(ctx: Contexto = Depends(perm("ATLAS", "consultar"))):
    """O que de cada caderno já existe no sistema: situação, lane dona, rota e lacuna por item."""
    return catalogo.cobertura_referencias()


@router.get("/referencias/{nome}")
def referencia(nome: str, ctx: Contexto = Depends(perm("ATLAS", "consultar"))):
    bloco = catalogo.referencias().get(nome)
    if bloco is None:
        raise HTTPException(404, f"Referência não encontrada. Disponíveis: {', '.join(catalogo.REFERENCIAS)}")
    return bloco


COLUNAS_CAMPO = [
    ("id", "ID"), ("tela_id", "Tela"), ("dominio", "Domínio"), ("tela", "Nome da tela"), ("aba", "Aba"),
    ("subformulario", "Subformulário"), ("campo", "Campo"), ("campo_api_sugerido", "Campo de API"),
    ("controle", "Controle"), ("sql_sugerido", "SQL sugerido"), ("obrigatoriedade", "Obrigatoriedade"),
    ("condicao", "Condição"), ("validacao", "Validação"), ("entidade", "Entidade"),
    ("chave_relacao", "Chave de relação"), ("efeito", "Efeito"), ("nivel_evidencia", "Nível de evidência"),
    ("fonte_contextual", "Fonte"),
]


@router.get("/exportar")
def exportar(formato: Literal["xlsx", "csv", "pdf"] = "xlsx", dominio: str | None = None,
             tela_id: str | None = None, obrigatoriedade: str | None = None,
             ctx: Contexto = Depends(perm("ATLAS", "exportar"))):
    """Contrato de campos (filtrado) em Excel, CSV ou PDF — as 18 colunas de especificação por ocorrência."""
    if tela_id:
        dados = catalogo.tela(tela_id.upper())
        if not dados:
            raise HTTPException(404, "Tela não encontrada no catálogo")
        linhas = [{**c, "dominio": dados["dominio"], "tela": dados["tela"]}
                  for aba in dados["abas"] for c in aba["campos"]]
        titulo = f"Atlas {dados['id']} - {dados['tela']}"
    else:
        # exportação leva o contrato inteiro do filtro, não a página da consulta
        linhas = catalogo.campos(None, dominio, obrigatoriedade, None, None, 20000)["campos"]
        titulo = f"Atlas - {dominio or 'contrato de campos'}"
    conteudo, nome, tipo = exportacao.exportar(
        titulo, "Especificação proposta — confrontar com o ERP de referência e a legislação aplicável",
        [{"chave": k, "rotulo": r, "tipo": "texto"} for k, r in COLUNAS_CAMPO], linhas, formato, ctx.usuario.nome)
    return Response(conteudo, media_type=tipo, headers={"Content-Disposition": f'attachment; filename="{nome}"'})


class AnotacaoIn(BaseModel):
    situacao: Situacao | None = None
    responsavel: str | None = Field(default=None, max_length=80)
    prioridade: int | None = Field(default=None, ge=1, le=9999)
    observacao: str | None = Field(default=None, max_length=2000)


@router.put("/telas/{tela_id}/anotacao")
def anotar(tela_id: str, dados: AnotacaoIn, ctx: Contexto = Depends(perm("ATLAS", "alterar")),
           db: Session = Depends(get_db)):
    tela_id = tela_id.upper()
    if not catalogo.tela(tela_id):
        raise HTTPException(404, "Tela não encontrada no catálogo")
    anotacao = db.scalar(select(AtlasAnotacao).where(AtlasAnotacao.tela_id == tela_id))
    if not anotacao:
        anotacao = AtlasAnotacao(tela_id=tela_id)
        db.add(anotacao)
    anotacao.situacao = dados.situacao
    anotacao.responsavel = dados.responsavel
    anotacao.prioridade = dados.prioridade
    anotacao.observacao = dados.observacao
    anotacao.usuario_id = ctx.usuario.id
    db.commit()
    return _aplicar(catalogo.tela(tela_id), {"situacao": anotacao.situacao, "responsavel": anotacao.responsavel,
                                             "prioridade": anotacao.prioridade, "observacao": anotacao.observacao})


@router.delete("/telas/{tela_id}/anotacao", status_code=204)
def desanotar(tela_id: str, ctx: Contexto = Depends(perm("ATLAS", "alterar")), db: Session = Depends(get_db)):
    anotacao = db.scalar(select(AtlasAnotacao).where(AtlasAnotacao.tela_id == tela_id.upper()))
    if anotacao:
        db.delete(anotacao)
        db.commit()
    return Response(status_code=204)


@router.get("/situacoes")
def situacoes(ctx: Contexto = Depends(perm("ATLAS", "consultar"))):
    return {"situacoes": [*SITUACOES, "descartado"]}
