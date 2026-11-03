import json
import secrets
from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.paginacao import LIMITE_MAXIMO, Pagina, pagina
from app.modules.importacao import entidades as ent
from app.modules.importacao import service
from app.modules.importacao.models import ImportacaoJob, ModeloImportacao
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/importacao", tags=["Importações e migrações"])
IMP = "IMP_CARGAS"


def _job(db: Session, id: int, ctx: Contexto) -> ImportacaoJob:
    job = db.get(ImportacaoJob, id)
    if job is None or job.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Carga não encontrada")
    return job


def _out(job: ImportacaoJob, linhas: bool = False) -> dict:
    dados = {
        "id": job.id, "entidade": job.entidade, "modo": job.modo, "estado": job.estado,
        "arquivo_nome": job.arquivo_nome, "formato": job.formato, "checksum": job.checksum,
        "tamanho_bytes": job.tamanho_bytes, "idempotency_key": job.idempotency_key,
        "competencia": job.competencia, "filial_id": job.filial_id, "sistema_id": job.sistema_id,
        "total_linhas": job.total_linhas, "validas": job.validas, "invalidas": job.invalidas,
        "criadas": job.criadas, "atualizadas": job.atualizadas, "ignoradas": job.ignoradas,
        "valor_total": job.valor_total, "erro": job.erro, "usuario_id": job.usuario_id,
        "executado_em": job.executado_em, "revertido_em": job.revertido_em,
        "motivo_reversao": job.motivo_reversao, "criado_em": job.criado_em,
        "mapeamento": json.loads(job.mapeamento) if job.mapeamento else None,
    }
    if linhas:
        dados["linhas"] = [{
            "numero": linha.numero, "estado": linha.estado, "erros": linha.erros,
            "chave_externa": linha.chave_externa, "registro_id": linha.registro_id,
            "registro_tipo": linha.registro_tipo, "valor": linha.valor, "observacao": linha.observacao,
            "dados": json.loads(linha.dados),
        } for linha in job.linhas[:LIMITE_MAXIMO]]  # o detalhe traz até 1000; o resto em /jobs/{id}/linhas
        dados["linhas_total"] = len(job.linhas)
    return dados


@router.get("/entidades")
def listar_entidades(ctx: Contexto = Depends(perm(IMP, "consultar"))):
    """O catálogo de importações: o que o ERP importa, com colunas, modos e se há reversão."""
    return ent.catalogo()


@router.get("/entidades/{entidade}/modelo")
def baixar_modelo(entidade: str, ctx: Contexto = Depends(perm(IMP, "consultar"))):
    """Planilha modelo da entidade (ERP-0312, aba Modelos)."""
    conteudo = service.planilha_modelo(entidade)
    return Response(conteudo, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="modelo_{entidade.lower()}.xlsx"'})


@router.get("/painel")
def painel(ctx: Contexto = Depends(perm(IMP, "consultar")), db: Session = Depends(get_db)):
    return service.painel(db, ctx.coligada.id)


@router.get("/jobs")
def listar_jobs(entidade: str | None = None, estado: str | None = None, pag: Pagina = Depends(pagina),
                ctx: Contexto = Depends(perm(IMP, "consultar")), db: Session = Depends(get_db)):
    stmt = select(ImportacaoJob).where(ImportacaoJob.coligada_id == ctx.coligada.id)
    if entidade:
        stmt = stmt.where(ImportacaoJob.entidade == entidade.upper())
    if estado:
        stmt = stmt.where(ImportacaoJob.estado == estado.upper())
    return [_out(j) for j in pag.aplicar(db, stmt.order_by(ImportacaoJob.id.desc()))]


@router.get("/jobs/{id}")
def obter_job(id: int, linhas: bool = True, ctx: Contexto = Depends(perm(IMP, "consultar")),
              db: Session = Depends(get_db)):
    return _out(_job(db, id, ctx), linhas)


@router.get("/jobs/{id}/linhas")
def linhas_job(id: int, estado: str | None = None, q: str | None = None, pag: Pagina = Depends(pagina),
               ctx: Contexto = Depends(perm(IMP, "consultar")), db: Session = Depends(get_db)):
    """Linhas da carga, paginadas e filtráveis por estado e chave externa (claude-1 — produção)."""
    from app.modules.importacao.models import ImportacaoLinha
    job = _job(db, id, ctx)
    stmt = select(ImportacaoLinha).where(ImportacaoLinha.job_id == job.id)
    if estado:
        stmt = stmt.where(ImportacaoLinha.estado == estado.upper())
    if q:
        stmt = stmt.where(ImportacaoLinha.chave_externa.ilike(f"%{q}%"))
    return [{"numero": linha.numero, "estado": linha.estado, "erros": linha.erros, "chave_externa": linha.chave_externa,
             "registro_id": linha.registro_id, "registro_tipo": linha.registro_tipo, "valor": linha.valor,
             "observacao": linha.observacao, "dados": json.loads(linha.dados)}
            for linha in pag.aplicar(db, stmt.order_by(ImportacaoLinha.numero))]


@router.post("/jobs", status_code=201)
async def criar_job(arquivo: UploadFile = File(...), entidade: str = Form(...),
                    modo: str = Form("OPERACIONAL"), idempotency_key: str | None = Form(None),
                    mapeamento: str | None = Form(None), padroes: str | None = Form(None),
                    competencia: date | None = Form(None), sistema_id: int | None = Form(None),
                    separador: str | None = Form(None), codificacao: str = Form("utf-8-sig"),
                    aba: str | None = Form(None), linha_cabecalho: int = Form(1),
                    ctx: Contexto = Depends(perm(IMP, "incluir")), db: Session = Depends(get_db)):
    """Recebe o arquivo e cria a carga (ERP-0314). Não grava nada no domínio ainda."""
    conteudo = await arquivo.read()
    try:
        mapa = json.loads(mapeamento) if mapeamento else None
        fixos = json.loads(padroes) if padroes else None
    except json.JSONDecodeError:
        raise RegraNegocio("Mapeamento/padrões devem ser JSON")
    job = service.criar_job(
        db, coligada_id=ctx.coligada.id, filial_id=ctx.filial.id if ctx.filial else None,
        entidade=entidade, modo=modo.upper(), arquivo_nome=arquivo.filename or "arquivo",
        conteudo=conteudo, idempotency_key=idempotency_key or secrets.token_hex(8),
        usuario_id=ctx.usuario.id, mapeamento=mapa, padroes=fixos, competencia=competencia,
        sistema_id=sistema_id, separador=separador, codificacao=codificacao, aba=aba,
        linha_cabecalho=linha_cabecalho)
    service.validar(db, job, ctx.usuario.id)
    db.commit()
    return _out(job, linhas=True)


@router.post("/jobs/{id}/validar")
def validar(id: int, ctx: Contexto = Depends(perm(IMP, "validar")), db: Session = Depends(get_db)):
    job = service.validar(db, _job(db, id, ctx), ctx.usuario.id)
    db.commit()
    return _out(job, linhas=True)


@router.post("/jobs/{id}/simular")
def simular(id: int, atualizar: bool = False, ctx: Contexto = Depends(perm(IMP, "validar")),
            db: Session = Depends(get_db)):
    """Prévia dos efeitos sem gravar: quantos entram, quantos são atualizados, ignorados e rejeitados."""
    resultado = service.simular(db, _job(db, id, ctx), ctx.usuario.id, atualizar)
    db.commit()
    return resultado


@router.post("/jobs/{id}/executar")
def executar(id: int, atualizar: bool = False, ctx: Contexto = Depends(perm(IMP, "executar")),
             db: Session = Depends(get_db)):
    job = service.executar(db, _job(db, id, ctx), ctx.usuario.id, atualizar)
    db.commit()
    return _out(job, linhas=True)


class ReversaoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=255)


@router.post("/jobs/{id}/reverter")
def reverter(id: int, dados: ReversaoIn, ctx: Contexto = Depends(perm(IMP, "reverter")),
             db: Session = Depends(get_db)):
    """Compensa a carga (cancela, estorna ou inativa). O histórico da carga permanece."""
    resultado = service.reverter(db, _job(db, id, ctx), ctx.usuario.id, dados.motivo)
    db.commit()
    return resultado


@router.get("/jobs/{id}/reconciliacao")
def reconciliacao(id: int, ctx: Contexto = Depends(perm(IMP, "consultar")), db: Session = Depends(get_db)):
    return service.reconciliacao(db, _job(db, id, ctx))


@router.get("/jobs/{id}/rejeitados")
def rejeitados(id: int, ctx: Contexto = Depends(perm(IMP, "consultar")), db: Session = Depends(get_db)):
    """Só as linhas com erro, com o motivo — é por aqui que se corrige e reimporta."""
    job = _job(db, id, ctx)
    return [{"linha": linha.numero, "erros": linha.erros, "dados": json.loads(linha.dados)}
            for linha in job.linhas if linha.estado == "INVALIDA"]


class ModeloIn(BaseModel):
    entidade: str
    nome: str = Field(min_length=2, max_length=80)
    mapeamento: dict[str, str]
    padroes: dict[str, str] | None = None
    transformacoes: dict[str, str] | None = None


@router.get("/modelos")
def listar_modelos(entidade: str | None = None, ctx: Contexto = Depends(perm(IMP, "consultar")),
                   db: Session = Depends(get_db)):
    stmt = select(ModeloImportacao).where(ModeloImportacao.ativo)
    if entidade:
        stmt = stmt.where(ModeloImportacao.entidade == entidade.upper())
    return [{"id": m.id, "entidade": m.entidade, "nome": m.nome, "versao": m.versao,
             "mapeamento": json.loads(m.mapeamento),
             "padroes": json.loads(m.valores_padrao) if m.valores_padrao else {}}
            for m in db.scalars(stmt.order_by(ModeloImportacao.entidade, ModeloImportacao.nome))]


@router.post("/modelos", status_code=201)
def salvar_modelo(dados: ModeloIn, ctx: Contexto = Depends(perm(IMP, "incluir")),
                  db: Session = Depends(get_db)):
    """Guarda o mapeamento para reaproveitar nas próximas cargas da mesma origem."""
    modelo = service.salvar_modelo(db, dados.entidade, dados.nome, dados.mapeamento, dados.padroes,
                                   dados.transformacoes)
    db.commit()
    return {"id": modelo.id, "entidade": modelo.entidade, "nome": modelo.nome, "versao": modelo.versao}
