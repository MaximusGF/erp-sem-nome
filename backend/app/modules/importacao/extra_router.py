import json
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.importacao import entidades as ent
from app.modules.importacao import extra
from app.modules.importacao.extra_models import (
    AprovacaoCarga, ConectorOrigem, DeParaImportacao, ExecucaoConector, HistoricoLegado, MarcacaoPonto,
    RegraAprovacaoCarga,
)
from app.modules.importacao.models import ImportacaoJob, ImportacaoLinha
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/importacao", tags=["Importações — conectores, aprovação e pendências"])
IMP, CON = "IMP_CARGAS", "IMP_CONECTORES"


def _linha(obj, *excluir) -> dict:
    return {c.key: getattr(obj, c.key) for c in obj.__mapper__.column_attrs if c.key not in excluir}


def _job(db: Session, id: int, ctx: Contexto) -> ImportacaoJob:
    job = db.get(ImportacaoJob, id)
    if job is None or job.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Carga não encontrada")
    return job


# ---- conectores -----------------------------------------------------------------------------------

class ConectorIn(BaseModel):
    nome: str = Field(min_length=2, max_length=80)
    tipo: Literal["BANCO", "API"]
    entidade: str
    modo: str = "OPERACIONAL"
    sistema_id: int | None = None
    endereco: str | None = Field(default=None, max_length=1000)  # vazio na alteração mantém o guardado
    consulta: str | None = Field(default=None, max_length=20000)
    cabecalhos: dict[str, str] | None = None
    campo_proxima_pagina: str | None = Field(default=None, max_length=80)
    mapeamento: dict[str, str] | None = None
    padroes: dict[str, str] | None = None
    limite_linhas: int = Field(default=5000, ge=1, le=20000)
    executar_automatico: bool = False
    atualizar_existentes: bool = False
    frequencia: Literal["MANUAL", "HORARIA", "DIARIA", "SEMANAL"] = "MANUAL"
    hora: int = Field(default=2, ge=0, le=23)
    dia_semana: int = Field(default=0, ge=0, le=6)
    ativo: bool = True


def _conector(db: Session, id: int, ctx: Contexto) -> ConectorOrigem:
    c = db.get(ConectorOrigem, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Conector não encontrado")
    return c


def _con_saida(c: ConectorOrigem) -> dict:
    return {**_linha(c, "endereco_cifrado", "cabecalhos_cifrados", "mapeamento", "padroes"),
            "mapeamento": json.loads(c.mapeamento) if c.mapeamento else None,
            "padroes": json.loads(c.padroes) if c.padroes else None,
            "endereco_cadastrado": bool(c.endereco_cifrado), "cabecalhos_cadastrados": bool(c.cabecalhos_cifrados)}


def _aplicar_conector(c: ConectorOrigem, dados: ConectorIn, novo: bool) -> None:
    e = ent.entidade(dados.entidade)
    if dados.modo.upper() not in e.modos:
        raise RegraNegocio(f"{e.nome} aceita os modos {', '.join(e.modos)}")
    if novo and not dados.endereco:
        raise RegraNegocio("Informe o endereço (DSN do banco ou URL da API)")
    if dados.tipo == "BANCO":
        extra.validar_consulta(dados.consulta or "")
        if dados.endereco:
            extra.validar_dsn(dados.endereco)  # pentest PT11
    elif dados.endereco:
        from app.modules.seguranca.destinos import exigir_url_permitida
        exigir_url_permitida(dados.endereco, "API de origem")  # pentest PT12
    for k in ("nome", "tipo", "sistema_id", "consulta", "campo_proxima_pagina", "limite_linhas", "executar_automatico",
              "atualizar_existentes", "frequencia", "hora", "dia_semana", "ativo"):
        setattr(c, k, getattr(dados, k))
    c.entidade, c.modo = e.chave, dados.modo.upper()
    c.mapeamento = json.dumps(dados.mapeamento) if dados.mapeamento else None
    c.padroes = json.dumps(dados.padroes) if dados.padroes else None
    if dados.endereco:
        c.endereco_cifrado = extra.cifrar_json(dados.endereco)
    if dados.cabecalhos is not None:
        c.cabecalhos_cifrados = extra.cifrar_json(dados.cabecalhos) if dados.cabecalhos else None
    c.proxima_execucao = extra.proxima_execucao(c)


@router.get("/conectores")
def listar_conectores(ctx: Contexto = Depends(perm(CON, "consultar")), db: Session = Depends(get_db)):
    return [_con_saida(c) for c in db.scalars(select(ConectorOrigem).where(
        ConectorOrigem.coligada_id == ctx.coligada.id).order_by(ConectorOrigem.nome))]


@router.post("/conectores", status_code=201)
def criar_conector(dados: ConectorIn, ctx: Contexto = Depends(perm(CON, "incluir")), db: Session = Depends(get_db)):
    if db.scalar(select(ConectorOrigem.id).where(ConectorOrigem.coligada_id == ctx.coligada.id,
                                                 ConectorOrigem.nome == dados.nome)):
        raise RegraNegocio("Já existe conector com esse nome")
    c = ConectorOrigem(coligada_id=ctx.coligada.id, filial_id=ctx.filial.id if ctx.filial else None,
                       usuario_id=ctx.usuario.id, endereco_cifrado=b"")
    _aplicar_conector(c, dados, True)
    db.add(c)
    db.commit()
    return _con_saida(c)


@router.put("/conectores/{id}")
def alterar_conector(id: int, dados: ConectorIn, ctx: Contexto = Depends(perm(CON, "alterar")), db: Session = Depends(get_db)):
    c = _conector(db, id, ctx)
    _aplicar_conector(c, dados, False)
    c.usuario_id = ctx.usuario.id  # as próximas cargas agendadas saem em nome de quem alterou
    db.commit()
    return _con_saida(c)


@router.delete("/conectores/{id}")
def excluir_conector(id: int, ctx: Contexto = Depends(perm(CON, "excluir")), db: Session = Depends(get_db)):
    c = _conector(db, id, ctx)
    if db.scalar(select(ExecucaoConector.id).where(ExecucaoConector.conector_id == c.id)):
        c.ativo, c.proxima_execucao = False, None  # com histórico: só desativa
    else:
        db.delete(c)
    db.commit()
    return {"ok": True}


@router.post("/conectores/{id}/testar")
def testar_conector(id: int, ctx: Contexto = Depends(perm(CON, "consultar")), db: Session = Depends(get_db)):
    """Lê a origem sem criar carga: colunas e as 20 primeiras linhas."""
    linhas = extra.ler_conector(_conector(db, id, ctx))
    return {"linhas": len(linhas), "colunas": sorted({k for l in linhas for k in l}), "amostra": linhas[:20]}


@router.post("/conectores/{id}/executar")
def executar_conector(id: int, ctx: Contexto = Depends(perm(CON, "executar")), db: Session = Depends(get_db)):
    c = _conector(db, id, ctx)
    ex = extra.executar_conector(db, c, ctx.usuario.id, "MANUAL")
    db.commit()
    return _linha(ex)


@router.get("/conectores/{id}/execucoes")
def execucoes_conector(id: int, ctx: Contexto = Depends(perm(CON, "consultar")), db: Session = Depends(get_db)):
    c = _conector(db, id, ctx)
    return [_linha(e) for e in db.scalars(select(ExecucaoConector).where(ExecucaoConector.conector_id == c.id)
                                          .order_by(ExecucaoConector.id.desc()).limit(50))]


# ---- aprovação ------------------------------------------------------------------------------------

class RegraAprovacaoIn(BaseModel):
    entidade: str = "*"
    valor_minimo: Decimal = Field(default=Decimal(0), ge=0)
    linhas_minimas: int = Field(default=0, ge=0)
    perfil_id: int | None = None
    ativo: bool = True


@router.get("/regras-aprovacao")
def regras_aprovacao(ctx: Contexto = Depends(perm(IMP, "consultar")), db: Session = Depends(get_db)):
    return [_linha(r) for r in db.scalars(select(RegraAprovacaoCarga).where(
        RegraAprovacaoCarga.coligada_id == ctx.coligada.id).order_by(RegraAprovacaoCarga.entidade))]


@router.post("/regras-aprovacao", status_code=201)
def criar_regra_aprovacao(dados: RegraAprovacaoIn, ctx: Contexto = Depends(perm(IMP, "aprovar")),
                          db: Session = Depends(get_db)):
    entidade = "*" if dados.entidade == "*" else ent.entidade(dados.entidade).chave
    r = RegraAprovacaoCarga(coligada_id=ctx.coligada.id, **{**dados.model_dump(), "entidade": entidade})
    db.add(r)
    db.commit()
    return _linha(r)


@router.put("/regras-aprovacao/{id}")
def alterar_regra_aprovacao(id: int, dados: RegraAprovacaoIn, ctx: Contexto = Depends(perm(IMP, "aprovar")),
                            db: Session = Depends(get_db)):
    r = db.get(RegraAprovacaoCarga, id)
    if r is None or r.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Regra não encontrada")
    entidade = "*" if dados.entidade == "*" else ent.entidade(dados.entidade).chave
    for k, v in {**dados.model_dump(), "entidade": entidade}.items():
        setattr(r, k, v)
    db.commit()
    return _linha(r)


def _ap_saida(db: Session, job: ImportacaoJob) -> dict:
    ap = db.scalar(select(AprovacaoCarga).where(AprovacaoCarga.job_id == job.id))
    regra = extra.regra_aplicavel(db, job)
    return {"exige": regra is not None, "regra_id": regra.id if regra else None,
            "aprovacao": _linha(ap, "checksum_aprovado") if ap else None}


@router.get("/jobs/{id}/aprovacao")
def ver_aprovacao(id: int, ctx: Contexto = Depends(perm(IMP, "consultar")), db: Session = Depends(get_db)):
    return _ap_saida(db, _job(db, id, ctx))


@router.post("/jobs/{id}/aprovacao/solicitar")
def solicitar_aprovacao(id: int, ctx: Contexto = Depends(perm(IMP, "validar")), db: Session = Depends(get_db)):
    job = _job(db, id, ctx)
    extra.solicitar_aprovacao(db, job, ctx.usuario.id)
    db.commit()
    return _ap_saida(db, job)


class DecisaoIn(BaseModel):
    aprovar: bool
    comentario: str | None = Field(default=None, max_length=300)


@router.post("/jobs/{id}/aprovacao/decidir")
def decidir_aprovacao(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(IMP, "aprovar")),
                      db: Session = Depends(get_db)):
    job = _job(db, id, ctx)
    extra.decidir_aprovacao(db, job, ctx.usuario, dados.aprovar, dados.comentario)
    db.commit()
    return _ap_saida(db, job)


@router.get("/aprovacoes")
def aprovacoes(estado: str = "PENDENTE", ctx: Contexto = Depends(perm(IMP, "consultar")), db: Session = Depends(get_db)):
    saida = []
    for ap, job in db.execute(select(AprovacaoCarga, ImportacaoJob).join(ImportacaoJob, ImportacaoJob.id == AprovacaoCarga.job_id)
                              .where(ImportacaoJob.coligada_id == ctx.coligada.id, AprovacaoCarga.estado == estado.upper())
                              .order_by(AprovacaoCarga.id.desc())):
        saida.append({**_linha(ap, "checksum_aprovado"), "entidade": job.entidade, "arquivo": job.arquivo_nome,
                      "linhas": job.validas, "valor_total": job.valor_total, "carregado_por": job.usuario_id})
    return saida


# ---- pendências e de-para -------------------------------------------------------------------------

@router.get("/pendencias")
def pendencias(entidade: str | None = None, ctx: Contexto = Depends(perm(IMP, "consultar")), db: Session = Depends(get_db)):
    return extra.pendencias(db, ctx.coligada.id, entidade)


class CorrecaoIn(BaseModel):
    dados: dict[str, str | int | float | None]


@router.put("/linhas/{id}")
def corrigir_linha(id: int, dados: CorrecaoIn, ctx: Contexto = Depends(perm(IMP, "validar")), db: Session = Depends(get_db)):
    linha = db.get(ImportacaoLinha, id)
    if linha is None:
        raise HTTPException(404, "Linha não encontrada")
    job = _job(db, linha.job_id, ctx)
    extra.corrigir_linha(db, linha, job, dados.dados, ctx.usuario.id)
    db.commit()
    return {"linha_id": linha.id, "estado": linha.estado, "erros": linha.erros, "job_estado": job.estado}


class DeParaIn(BaseModel):
    entidade: str = "*"
    campo: str = Field(min_length=1, max_length=60)
    valor_origem: str = Field(min_length=1, max_length=200)
    valor_destino: str = Field(min_length=1, max_length=200)
    revalidar: bool = True


@router.get("/de-para")
def listar_depara(entidade: str | None = None, ctx: Contexto = Depends(perm(IMP, "consultar")), db: Session = Depends(get_db)):
    stmt = select(DeParaImportacao).where(DeParaImportacao.coligada_id == ctx.coligada.id)
    if entidade:
        stmt = stmt.where(DeParaImportacao.entidade.in_((entidade.upper(), "*")))
    return [_linha(d) for d in db.scalars(stmt.order_by(DeParaImportacao.entidade, DeParaImportacao.campo))]


@router.post("/de-para", status_code=201)
def criar_depara(dados: DeParaIn, ctx: Contexto = Depends(perm(IMP, "validar")), db: Session = Depends(get_db)):
    entidade = "*" if dados.entidade == "*" else ent.entidade(dados.entidade).chave
    d = extra.criar_depara(db, ctx.coligada.id, entidade, dados.campo, dados.valor_origem.strip(),
                           dados.valor_destino.strip(), ctx.usuario.id)
    revalidadas = extra.revalidar_abertas(db, ctx.coligada.id, entidade, ctx.usuario.id) if dados.revalidar else 0
    db.commit()
    return {**_linha(d), "cargas_revalidadas": revalidadas}


@router.delete("/de-para/{id}")
def excluir_depara(id: int, ctx: Contexto = Depends(perm(IMP, "validar")), db: Session = Depends(get_db)):
    d = db.get(DeParaImportacao, id)
    if d is None or d.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "De-para não encontrado")
    db.delete(d)
    db.commit()
    return {"ok": True}


# ---- consultas do que foi migrado ----------------------------------------------------------------

@router.get("/historico-legado")
def historico_legado(q: str | None = None, entidade: str | None = None, referencia: str | None = None,
                     inicio: date | None = None, fim: date | None = None, limite: int = Query(200, le=1000),
                     ctx: Contexto = Depends(perm(IMP, "consultar")), db: Session = Depends(get_db)):
    stmt = select(HistoricoLegado).where(HistoricoLegado.coligada_id == ctx.coligada.id)
    if entidade:
        stmt = stmt.where(HistoricoLegado.entidade == entidade.upper())
    if referencia:
        stmt = stmt.where(HistoricoLegado.referencia == referencia)
    if q:
        termo = f"%{q}%"
        stmt = stmt.where(or_(HistoricoLegado.descricao.ilike(termo), HistoricoLegado.chave_externa.ilike(termo)))
    if inicio:
        stmt = stmt.where(HistoricoLegado.data >= inicio)
    if fim:
        stmt = stmt.where(HistoricoLegado.data <= fim)
    return [{**_linha(h, "dados"), "dados": json.loads(h.dados or "{}")}
            for h in db.scalars(stmt.order_by(HistoricoLegado.data.desc(), HistoricoLegado.id.desc()).limit(limite))]


@router.get("/marcacoes-ponto")
def marcacoes_ponto(inicio: date, fim: date, funcionario_id: int | None = None,
                    ctx: Contexto = Depends(perm(IMP, "consultar")), db: Session = Depends(get_db)):
    from app.modules.folha.models import Funcionario
    if fim < inicio:
        raise RegraNegocio("Data final anterior à inicial")
    stmt = (select(MarcacaoPonto, Funcionario).join(Funcionario, Funcionario.id == MarcacaoPonto.funcionario_id)
            .where(MarcacaoPonto.filial_id.in_(ctx.filiais_ids),
                   MarcacaoPonto.data_hora >= datetime.combine(inicio, datetime.min.time()),
                   MarcacaoPonto.data_hora <= datetime.combine(fim, datetime.max.time())))
    if funcionario_id:
        stmt = stmt.where(MarcacaoPonto.funcionario_id == funcionario_id)
    return [{**_linha(m), "funcionario": f.nome, "matricula": f.matricula}
            for m, f in db.execute(stmt.order_by(Funcionario.nome, MarcacaoPonto.data_hora).limit(5000))]
