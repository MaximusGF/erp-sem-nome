import json
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.consultas import cubos as cb
from app.modules.consultas import dicionario as dic  # claude-1 — dicionário
from app.modules.consultas import executor, exportacao
from app.modules.consultas.models import ConsultaSQL, CuboVisao
from app.modules.seguranca.models import UsuarioAcesso
from app.modules.seguranca.recursos import SISTEMAS
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(tags=["Consultas, cubos e relatórios"])


def _contexto_sql(ctx: Contexto) -> dict:
    return {"CODCOLIGADA": ctx.coligada.id, "CODFILIAL": ctx.filial.id if ctx.filial else None,
            "CODUSUARIO": ctx.usuario.id}


# ---- Consultas SQL -----------------------------------------------------------------

class ConsultaIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=30, pattern=r"^[A-Za-z0-9_.-]+$")
    titulo: str = Field(min_length=2, max_length=120)
    sistema: str = "GLOBAIS"
    sentenca: str = Field(min_length=6, max_length=20000)
    perfis: list[int] = []
    somente_coligada_atual: bool = False


def _out(c: ConsultaSQL) -> dict:
    return {"id": c.id, "codigo": c.codigo, "titulo": c.titulo, "sistema": c.sistema, "sentenca": c.sentenca,
            "perfis": [int(p) for p in (c.perfis or "").split(",") if p], "coligada_id": c.coligada_id,
            "parametros": executor.parametros(c.sentenca)}


def _pode_executar(db: Session, ctx: Contexto, c: ConsultaSQL) -> bool:
    if c.coligada_id not in (None, ctx.coligada.id):
        return False
    perfis = {int(p) for p in (c.perfis or "").split(",") if p}
    if not perfis or ctx.usuario.admin or c.sistema in ctx.supervisor:
        return True
    meus = set(db.scalars(select(UsuarioAcesso.perfil_id).where(UsuarioAcesso.usuario_id == ctx.usuario.id,
                                                               UsuarioAcesso.coligada_id == ctx.coligada.id)))
    return bool(perfis & meus)


def _consulta(db: Session, id: int, ctx: Contexto) -> ConsultaSQL:
    c = db.get(ConsultaSQL, id)
    if c is None or c.coligada_id not in (None, ctx.coligada.id):
        raise HTTPException(404, "Consulta não encontrada")
    return c


@router.get("/consultas-sql")
def listar_consultas(ctx: Contexto = Depends(perm("CONSULTAS_SQL", "consultar")), db: Session = Depends(get_db)):
    stmt = select(ConsultaSQL).where(or_(ConsultaSQL.coligada_id.is_(None), ConsultaSQL.coligada_id == ctx.coligada.id))
    return [_out(c) for c in db.scalars(stmt.order_by(ConsultaSQL.codigo)) if _pode_executar(db, ctx, c)]


def _aplicar(c: ConsultaSQL, dados: ConsultaIn, ctx: Contexto) -> None:
    if dados.sistema not in SISTEMAS:
        raise RegraNegocio("Sistema inválido")
    executor.validar(dados.sentenca, dic.visoes_permitidas(ctx))  # claude-1 — dicionário
    c.codigo, c.titulo, c.sistema, c.sentenca = dados.codigo, dados.titulo, dados.sistema, dados.sentenca
    c.perfis = ",".join(str(p) for p in sorted(set(dados.perfis))) or None
    c.coligada_id = ctx.coligada.id if dados.somente_coligada_atual else None


@router.post("/consultas-sql", status_code=201)
def criar_consulta(dados: ConsultaIn, ctx: Contexto = Depends(perm("CONSULTAS_SQL", "incluir")),
                   db: Session = Depends(get_db)):
    c = ConsultaSQL(criado_por=ctx.usuario.id)
    _aplicar(c, dados, ctx)
    db.add(c)
    db.commit()
    return _out(c)


@router.put("/consultas-sql/{id}")
def atualizar_consulta(id: int, dados: ConsultaIn, ctx: Contexto = Depends(perm("CONSULTAS_SQL", "alterar")),
                       db: Session = Depends(get_db)):
    c = _consulta(db, id, ctx)
    _aplicar(c, dados, ctx)
    db.commit()
    return _out(c)


@router.delete("/consultas-sql/{id}", status_code=204)
def excluir_consulta(id: int, ctx: Contexto = Depends(perm("CONSULTAS_SQL", "excluir")), db: Session = Depends(get_db)):
    db.delete(_consulta(db, id, ctx))
    db.commit()


class ExecucaoIn(BaseModel):
    parametros: dict[str, str | int | float | None] = {}
    max_linhas: int = Field(default=5000, ge=1, le=executor.MAX_LINHAS)


@router.post("/consultas-sql/{id}/executar")
def executar_consulta(id: int, dados: ExecucaoIn, ctx: Contexto = Depends(perm("CONSULTAS_SQL", "executar")),
                      db: Session = Depends(get_db)):
    c = _consulta(db, id, ctx)
    if not _pode_executar(db, ctx, c):
        raise HTTPException(403, "Seu perfil não tem acesso a esta consulta")
    return executor.executar(c.sentenca, dados.parametros, _contexto_sql(ctx), dados.max_linhas,
                             dic.visoes_permitidas(ctx))  # claude-1 — dicionário: visões pela permissão de quem executa


class TesteIn(ExecucaoIn):
    sentenca: str = Field(min_length=6, max_length=20000)


@router.post("/consultas-sql/testar")
def testar_consulta(dados: TesteIn, ctx: Contexto = Depends(perm("CONSULTAS_SQL", "incluir"))):
    return executor.executar(dados.sentenca, dados.parametros, _contexto_sql(ctx), min(dados.max_linhas, 500),
                             dic.visoes_permitidas(ctx))  # claude-1 — dicionário


# claude-1 — dicionário: prévia do texto do editor, dicionário de dados e "Montar JOIN" -------------

class PreviaIn(ExecucaoIn):
    sentenca: str = Field(min_length=6, max_length=20000)
    consulta_id: int | None = None  # consulta em edição (confere o escopo da coligada e o acesso do perfil)


@router.get("/consultas-sql/{id}")
def obter_consulta(id: int, ctx: Contexto = Depends(perm("CONSULTAS_SQL", "consultar")),
                   db: Session = Depends(get_db)):
    c = _consulta(db, id, ctx)
    if not _pode_executar(db, ctx, c):
        raise HTTPException(403, "Seu perfil não tem acesso a esta consulta")
    return _out(c)


@router.post("/consultas-sql/previa")
def previa_consulta(dados: PreviaIn, ctx: Contexto = Depends(perm("CONSULTAS_SQL", "executar")),
                    db: Session = Depends(get_db)):
    """Executa o texto do editor (ainda não salvo) com as mesmas validações e limites do Executar."""
    if dados.consulta_id is not None:
        c = _consulta(db, dados.consulta_id, ctx)
        if not _pode_executar(db, ctx, c):
            raise HTTPException(403, "Seu perfil não tem acesso a esta consulta")
    return executor.executar(dados.sentenca, dados.parametros, _contexto_sql(ctx), dados.max_linhas,
                             dic.visoes_permitidas(ctx))


@router.get("/consultas/dicionario")
def dicionario_dados(ctx: Contexto = Depends(perm("CONSULTAS_SQL", "consultar")), db: Session = Depends(get_db)):
    return dic.dicionario(ctx, db)


@router.get("/consultas/dicionario/juncao")
def montar_juncao(de: str, para: str, ctx: Contexto = Depends(perm("CONSULTAS_SQL", "consultar")),
                  db: Session = Depends(get_db)):
    return dic.juncao(ctx, db, de, para)


@router.post("/consultas/dicionario/regenerar")
def regenerar_dicionario(ctx: Contexto = Depends(perm("CONSULTAS_SQL", "alterar")), db: Session = Depends(get_db)):
    """Regrava dic_tabelas/dic_colunas (as visões vw_dicionario_*) com as contagens atuais."""
    tabelas = dic.regenerar(db.connection())
    db.commit()
    return {"tabelas": tabelas}
# claude-1 — dicionário (fim)


# ---- Cubos ------------------------------------------------------------------------

def _cubo(chave: str, ctx: Contexto) -> cb.Cubo:
    cubo = cb.CUBOS.get(chave)
    if cubo is None:
        raise HTTPException(404, "Cubo não encontrado")
    ctx.exigir(cubo.recurso, "consultar")
    return cubo


@router.get("/cubos")
def listar_cubos(ctx: Contexto = Depends(perm("CUBOS", "consultar"))):
    return [{"chave": c.chave, "nome": c.nome, "descricao": c.descricao} for c in cb.CUBOS.values()
            if ctx.pode(c.recurso, "consultar")]


@router.get("/cubos/{chave}")
def meta_cubo(chave: str, ctx: Contexto = Depends(perm("CUBOS", "consultar"))):
    c = _cubo(chave, ctx)
    return {"chave": c.chave, "nome": c.nome, "descricao": c.descricao, "tem_periodo": c.data is not None,
            "dimensoes": [{"chave": k, "rotulo": v[0]} for k, v in c.dimensoes.items()],
            "medidas": [{"chave": k, "rotulo": v[0], "formato": v[2]} for k, v in c.medidas.items()],
            "padrao": c.padrao}


class Filtro(BaseModel):
    dimensao: str
    operador: Literal["=", "!=", "in", "contem", ">", ">=", "<", "<="] = "="
    valores: list[str | int | float]


class CuboConsultaIn(BaseModel):
    linhas: list[str] = []
    colunas: list[str] = []
    medidas: list[str] = Field(min_length=1)
    filtros: list[Filtro] = []
    data_de: date | None = None
    data_ate: date | None = None


@router.post("/cubos/{chave}/executar")
def executar_cubo(chave: str, dados: CuboConsultaIn, ctx: Contexto = Depends(perm("CUBOS", "executar")),
                  db: Session = Depends(get_db)):
    c = _cubo(chave, ctx)
    return cb.consultar(db, c, ctx.filiais_ids, ctx.coligada.id, dados.linhas, dados.colunas, dados.medidas,
                        [f.model_dump() for f in dados.filtros], dados.data_de, dados.data_ate)


class VisaoIn(BaseModel):
    cubo: str
    nome: str = Field(min_length=2, max_length=80)
    configuracao: dict
    compartilhada: bool = False


@router.get("/cubos-visoes")
def listar_visoes(ctx: Contexto = Depends(perm("CUBOS", "consultar")), db: Session = Depends(get_db)):
    stmt = select(CuboVisao).where(CuboVisao.coligada_id == ctx.coligada.id,
                                   or_(CuboVisao.usuario_id == ctx.usuario.id, CuboVisao.compartilhada))
    return [{"id": v.id, "cubo": v.cubo, "nome": v.nome, "configuracao": json.loads(v.configuracao),
             "compartilhada": v.compartilhada, "minha": v.usuario_id == ctx.usuario.id}
            for v in db.scalars(stmt.order_by(CuboVisao.nome)) if ctx.pode(cb.CUBOS[v.cubo].recurso, "consultar")]


@router.post("/cubos-visoes", status_code=201)
def salvar_visao(dados: VisaoIn, ctx: Contexto = Depends(perm("CUBOS", "incluir")), db: Session = Depends(get_db)):
    _cubo(dados.cubo, ctx)
    v = CuboVisao(usuario_id=ctx.usuario.id, coligada_id=ctx.coligada.id, cubo=dados.cubo, nome=dados.nome,
                  configuracao=json.dumps(dados.configuracao), compartilhada=dados.compartilhada)
    db.add(v)
    db.commit()
    return {"id": v.id}


@router.delete("/cubos-visoes/{id}", status_code=204)
def excluir_visao(id: int, ctx: Contexto = Depends(perm("CUBOS", "excluir")), db: Session = Depends(get_db)):
    v = db.get(CuboVisao, id)
    if v is None or v.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Visão não encontrada")
    if v.usuario_id != ctx.usuario.id and not ctx.usuario.admin:
        raise HTTPException(403, "Somente o autor exclui a visão")
    db.delete(v)
    db.commit()


# ---- Exportação -------------------------------------------------------------------

class ColunaExp(BaseModel):
    chave: str
    rotulo: str
    tipo: Literal["texto", "numero", "moeda", "data"] = "texto"


class ExportarIn(BaseModel):
    titulo: str = Field(min_length=1, max_length=120)
    subtitulo: str | None = Field(default=None, max_length=300)
    formato: Literal["xlsx", "pdf", "csv"]
    colunas: list[ColunaExp] = Field(min_length=1, max_length=60)
    linhas: list[dict]
    totais: dict | None = None


@router.post("/relatorios/exportar")
def exportar(dados: ExportarIn, ctx: Contexto = Depends(perm("RELATORIOS", "exportar"))):
    conteudo, nome, tipo = exportacao.exportar(
        dados.titulo, dados.subtitulo, [c.model_dump() for c in dados.colunas], dados.linhas, dados.formato,
        ctx.usuario.nome, dados.totais)
    return Response(conteudo, media_type=tipo, headers={"Content-Disposition": f'attachment; filename="{nome}"'})
