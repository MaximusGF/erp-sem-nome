import json
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.plataforma import service
from app.modules.plataforma.models import AlteracaoParametro, ExecucaoRegra, ItemTabela, RegraGenerica, TabelaReferencia
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/plataforma", tags=["Plataforma"])
PAR, REG, TAB, LT = "PLT_PARAMETROS", "PLT_REGRAS", "PLT_TABELAS", "PLT_LINHA_TEMPO"


def _linha(obj, *excluir) -> dict:
    return {c.key: getattr(obj, c.key) for c in obj.__mapper__.column_attrs if c.key not in excluir}


# ---- central de parâmetros ------------------------------------------------------------------------

@router.get("/parametros")
def central(ctx: Contexto = Depends(perm(PAR, "consultar")), db: Session = Depends(get_db)):
    return service.central(db, ctx.coligada.id)


class ParametroIn(BaseModel):
    valor: str | int | float | bool | None = None
    motivo: str | None = Field(default=None, max_length=300)


@router.put("/parametros/{secao}/{chave}")
def alterar(secao: str, chave: str, dados: ParametroIn, ctx: Contexto = Depends(perm(PAR, "alterar")),
            db: Session = Depends(get_db)):
    alt = service.alterar_parametro(db, ctx.coligada.id, secao, chave, dados.valor, dados.motivo, ctx.usuario.id)
    db.commit()
    return _linha(alt)


@router.get("/parametros/historico")
def historico(secao: str | None = None, chave: str | None = None, ctx: Contexto = Depends(perm(PAR, "consultar")),
              db: Session = Depends(get_db)):
    from app.modules.core.models import Usuario
    stmt = select(AlteracaoParametro).where(AlteracaoParametro.coligada_id == ctx.coligada.id)
    if secao:
        stmt = stmt.where(AlteracaoParametro.secao == secao.upper())
    if chave:
        stmt = stmt.where(AlteracaoParametro.chave == chave)
    saida = []
    for a in db.scalars(stmt.order_by(AlteracaoParametro.id.desc()).limit(300)):
        u = db.get(Usuario, a.usuario_id) if a.usuario_id else None
        saida.append({**_linha(a), "usuario": u.nome if u else None})
    return saida


# ---- motor de regras ------------------------------------------------------------------------------

class CondicaoIn(BaseModel):
    campo: str
    operador: str
    valor: str | int | float | None = None


class RegraIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=30)
    descricao: str = Field(min_length=3, max_length=160)
    evento: str
    condicoes: list[CondicaoIn] = Field(min_length=1, max_length=20)
    combinacao: Literal["TODAS", "QUALQUER"] = "TODAS"
    acao: str
    mensagem: str = Field(min_length=3, max_length=300)
    prioridade: int = 0
    vigencia_inicio: date | None = None
    vigencia_fim: date | None = None
    ativo: bool = True


def _regra_saida(r: RegraGenerica, db: Session) -> dict:
    disparos = db.scalar(select(ExecucaoRegra.id).where(ExecucaoRegra.regra_id == r.id).order_by(ExecucaoRegra.id.desc()).limit(1))
    return {**_linha(r, "condicoes"), "condicoes": json.loads(r.condicoes), "ultimo_disparo_id": disparos}


@router.get("/regras/eventos")
def eventos(ctx: Contexto = Depends(perm(REG, "consultar"))):
    return {"eventos": {k: list(v) for k, v in service.EVENTOS.items()}, "operadores": list(service.OPERADORES),
            "acoes": list(service.ACOES)}


@router.get("/regras")
def listar_regras(evento: str | None = None, ctx: Contexto = Depends(perm(REG, "consultar")), db: Session = Depends(get_db)):
    stmt = select(RegraGenerica).where(RegraGenerica.coligada_id == ctx.coligada.id)
    if evento:
        stmt = stmt.where(RegraGenerica.evento == evento.upper())
    return [_regra_saida(r, db) for r in db.scalars(stmt.order_by(RegraGenerica.evento, RegraGenerica.prioridade.desc()))]


def _gravar_regra(db: Session, r: RegraGenerica, dados: RegraIn) -> None:
    valores = {**dados.model_dump(), "codigo": dados.codigo.upper(), "evento": dados.evento.upper(), "acao": dados.acao.upper(),
               "condicoes": [c.model_dump() for c in dados.condicoes]}
    if valores["vigencia_inicio"] and valores["vigencia_fim"] and valores["vigencia_fim"] < valores["vigencia_inicio"]:
        raise RegraNegocio("Fim da vigência anterior ao início")
    service.validar_regra(valores)
    for k, v in valores.items():
        setattr(r, k, json.dumps(v, ensure_ascii=False) if k == "condicoes" else v)


@router.post("/regras", status_code=201)
def criar_regra(dados: RegraIn, ctx: Contexto = Depends(perm(REG, "incluir")), db: Session = Depends(get_db)):
    if db.scalar(select(RegraGenerica.id).where(RegraGenerica.coligada_id == ctx.coligada.id,
                                                RegraGenerica.codigo == dados.codigo.upper())):
        raise RegraNegocio("Já existe regra com esse código")
    r = RegraGenerica(coligada_id=ctx.coligada.id)
    _gravar_regra(db, r, dados)
    db.add(r)
    db.commit()
    return _regra_saida(r, db)


@router.put("/regras/{id}")
def alterar_regra(id: int, dados: RegraIn, ctx: Contexto = Depends(perm(REG, "alterar")), db: Session = Depends(get_db)):
    r = db.get(RegraGenerica, id)
    if r is None or r.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Regra não encontrada")
    _gravar_regra(db, r, dados)
    db.commit()
    return _regra_saida(r, db)


class SimulacaoIn(BaseModel):
    evento: str
    contexto: dict


@router.post("/regras/simular")
def simular(dados: SimulacaoIn, ctx: Contexto = Depends(perm(REG, "consultar")), db: Session = Depends(get_db)):
    disparadas = service.avaliar(db, ctx.coligada.id, dados.evento.upper(), dados.contexto)
    return {"disparadas": [{"codigo": r.codigo, "acao": r.acao, "mensagem": r.mensagem} for r in disparadas],
            "bloqueia": any(r.acao == "BLOQUEAR" for r in disparadas),
            "exige_aprovacao": any(r.acao == "EXIGIR_APROVACAO" for r in disparadas)}


@router.get("/regras/{id}/execucoes")
def execucoes(id: int, ctx: Contexto = Depends(perm(REG, "consultar")), db: Session = Depends(get_db)):
    r = db.get(RegraGenerica, id)
    if r is None or r.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Regra não encontrada")
    return [{**_linha(e, "contexto"), "contexto": json.loads(e.contexto)} for e in db.scalars(
        select(ExecucaoRegra).where(ExecucaoRegra.regra_id == id).order_by(ExecucaoRegra.id.desc()).limit(100))]


# ---- tabelas de referência ------------------------------------------------------------------------

class TabelaIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=30, pattern=r"^[A-Za-z0-9_]+$")
    descricao: str = Field(min_length=3, max_length=160)
    colunas: list[str] = Field(default_factory=list, max_length=20)
    fonte: str | None = Field(default=None, max_length=160)


class ItemIn(BaseModel):
    chave: str = Field(min_length=1, max_length=40)
    descricao: str = Field(min_length=1, max_length=300)
    valores: dict[str, str | int | float | None] = Field(default_factory=dict)
    vigencia_inicio: date = date(2000, 1, 1)
    vigencia_fim: date | None = None
    ativo: bool = True


def _tabela(db: Session, codigo: str) -> TabelaReferencia:
    t = db.scalar(select(TabelaReferencia).where(TabelaReferencia.codigo == codigo.upper()))
    if t is None:
        raise HTTPException(404, "Tabela não encontrada")
    return t


def _tab_saida(t: TabelaReferencia, itens: list | None = None) -> dict:
    return {**_linha(t, "colunas"), "colunas": json.loads(t.colunas or "[]"), "total_itens": len(t.itens),
            **({"itens": [{**_linha(i, "valores"), "valores": json.loads(i.valores or "{}")} for i in itens]} if itens is not None else {})}


@router.get("/tabelas")
def listar_tabelas(ctx: Contexto = Depends(perm(TAB, "consultar")), db: Session = Depends(get_db)):
    service.garantir_tabelas_padrao(db)
    db.commit()
    return [_tab_saida(t) for t in db.scalars(select(TabelaReferencia).order_by(TabelaReferencia.codigo))]


@router.post("/tabelas", status_code=201)
def criar_tabela(dados: TabelaIn, ctx: Contexto = Depends(perm(TAB, "incluir")), db: Session = Depends(get_db)):
    if db.scalar(select(TabelaReferencia.id).where(TabelaReferencia.codigo == dados.codigo.upper())):
        raise RegraNegocio("Já existe tabela com esse código")
    t = TabelaReferencia(codigo=dados.codigo.upper(), descricao=dados.descricao, colunas=json.dumps(dados.colunas), fonte=dados.fonte)
    db.add(t)
    db.commit()
    return _tab_saida(t, [])


@router.get("/tabelas/{codigo}")
def ver_tabela(codigo: str, vigente_em: date | None = None, todos: bool = False, ctx: Contexto = Depends(perm(TAB, "consultar")),
               db: Session = Depends(get_db)):
    t = _tabela(db, codigo)
    return _tab_saida(t, list(t.itens) if todos else service.itens_vigentes(t, vigente_em))


@router.post("/tabelas/{codigo}/itens", status_code=201)
def criar_item(codigo: str, dados: ItemIn, ctx: Contexto = Depends(perm(TAB, "incluir")), db: Session = Depends(get_db)):
    t = _tabela(db, codigo)
    service.validar_item(t, dados.chave, dados.vigencia_inicio, dados.vigencia_fim, dados.valores)
    i = ItemTabela(tabela_id=t.id, **{**dados.model_dump(), "valores": json.dumps(dados.valores, ensure_ascii=False)})
    db.add(i)
    db.commit()
    return {**_linha(i, "valores"), "valores": dados.valores}


@router.put("/tabelas/{codigo}/itens/{item_id}")
def alterar_item(codigo: str, item_id: int, dados: ItemIn, ctx: Contexto = Depends(perm(TAB, "alterar")),
                 db: Session = Depends(get_db)):
    t = _tabela(db, codigo)
    i = db.get(ItemTabela, item_id)
    if i is None or i.tabela_id != t.id:
        raise HTTPException(404, "Item não encontrado")
    if t.sistema and dados.chave != i.chave:
        raise RegraNegocio("Tabela oficial: a chave não muda (encerre a vigência e inclua outra)")
    service.validar_item(t, dados.chave, dados.vigencia_inicio, dados.vigencia_fim, dados.valores, item_id)
    for k, v in {**dados.model_dump(), "valores": json.dumps(dados.valores, ensure_ascii=False)}.items():
        setattr(i, k, v)
    db.commit()
    return {**_linha(i, "valores"), "valores": dados.valores}


@router.delete("/tabelas/{codigo}")
def excluir_tabela(codigo: str, ctx: Contexto = Depends(perm(TAB, "excluir")), db: Session = Depends(get_db)):
    t = _tabela(db, codigo)
    if t.sistema:
        raise RegraNegocio("Tabela oficial não se exclui")
    db.delete(t)
    db.commit()
    return {"ok": True}


# ---- linha do tempo -------------------------------------------------------------------------------

@router.get("/linha-do-tempo/{entidade}/{registro_id}")
def linha_do_tempo(entidade: str, registro_id: int, ctx: Contexto = Depends(perm(LT, "consultar")),
                   db: Session = Depends(get_db)):
    # claude-2 — pentest PT19: a linha do tempo (valores e alterações) de qualquer documento era lida por outra empresa
    from app.database import Base
    tabela = Base.metadata.tables.get(service.DOCUMENTOS.get(entidade.upper(), ("",))[0])
    if tabela is not None and not ctx.usuario.admin:
        from sqlalchemy import select as _sel
        linha = db.execute(_sel(*[c for c in tabela.c if c.name in ("filial_id", "coligada_id")])
                           .where(tabela.c.id == registro_id)).mappings().first()
        if linha is None or ("filial_id" in linha and linha["filial_id"] not in ctx.filiais_ids) or (
                "coligada_id" in linha and linha["coligada_id"] not in (None, ctx.coligada.id)):
            raise HTTPException(404, "Documento não encontrado")
    return service.linha_do_tempo(db, entidade, registro_id)
