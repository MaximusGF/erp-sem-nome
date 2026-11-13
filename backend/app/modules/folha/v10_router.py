"""Rotas do pacote V10 D2 (folha, ponto e Meu espaço). Mesmo prefixo `/folha` do restante do RH."""
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.folha import v10_ponto as vp
from app.modules.folha.rh_router import serial
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/folha", tags=["RH / V10 D2"])


# ---- ponto: registradores, canal e espelho (AUT-001, V10-MEU-02, F19, MEU-T03, MEU-T04.nsr) --------------

class RegistradorIn(BaseModel):
    filial_id: int
    modalidade: str = Field(max_length=10)
    identificador: str = Field(min_length=1, max_length=17)
    endpoint: str | None = Field(default=None, max_length=200)
    ativo: bool = True


@router.get("/ponto/registradores")
def listar_registradores(ctx: Contexto = Depends(perm("RH_REGISTRADOR", "consultar")), db: Session = Depends(get_db)):
    return [serial(r) for r in db.scalars(select(vp.RegistradorPonto).where(
        vp.RegistradorPonto.filial_id.in_(ctx.filiais_ids)).order_by(vp.RegistradorPonto.id))]


@router.post("/ponto/registradores", status_code=201)
def criar_registrador(dados: RegistradorIn, ctx: Contexto = Depends(perm("RH_REGISTRADOR", "incluir")),
                      db: Session = Depends(get_db)):
    if dados.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Filial não encontrada")
    r = vp.salvar_registrador(db, dados.model_dump())
    db.commit()
    return serial(r)


@router.put("/ponto/registradores/{id}")
def alterar_registrador(id: int, dados: RegistradorIn, ctx: Contexto = Depends(perm("RH_REGISTRADOR", "alterar")),
                        db: Session = Depends(get_db)):
    r = db.get(vp.RegistradorPonto, id)
    if r is None or r.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Registrador não encontrado")
    r = vp.salvar_registrador(db, dados.model_dump(), r)
    db.commit()
    return serial(r)


class MarcacaoRepIn(BaseModel):
    rep: str = Field(min_length=1, max_length=17)
    nsr: str = Field(min_length=1, max_length=9)
    funcionario_id: int
    data_hora: datetime
    comprovante: str | None = Field(default=None, max_length=120)
    tempo_real: bool = False


@router.post("/ponto/rep/marcacoes")
def receber_marcacao(dados: MarcacaoRepIn, ctx: Contexto = Depends(perm("RH_PONTO", "incluir")),
                     db: Session = Depends(get_db)):
    """Recebe a marcação do REP pelo conector (API/arquivo). Idempotente por REP + NSR."""
    from app.modules.folha.rh_comum import funcionario_do_escopo
    funcionario_do_escopo(db, dados.funcionario_id, ctx)
    r = vp.receber_marcacao(db, dados.rep, dados.nsr, dados.funcionario_id, dados.data_hora, dados.comprovante,
                            dados.tempo_real)
    db.commit()
    return r


@router.get("/ponto/pendencias")
def listar_pendencias(estado: str = "ABERTA", ctx: Contexto = Depends(perm("RH_PONTO", "consultar")),
                      db: Session = Depends(get_db)):
    from app.modules.folha.models import Funcionario
    q = select(vp.PendenciaPonto).join(Funcionario, Funcionario.id == vp.PendenciaPonto.funcionario_id).where(
        Funcionario.filial_id.in_(ctx.filiais_ids), vp.PendenciaPonto.estado == estado)
    return [{**serial(p), "funcionario": db.get(Funcionario, p.funcionario_id).nome}
            for p in db.scalars(q.order_by(vp.PendenciaPonto.id))]


class DecisaoIn(BaseModel):
    aceitar: bool


@router.post("/ponto/pendencias/{id}/decidir")
def decidir_pendencia(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm("RH_PONTO", "aprovar")),
                      db: Session = Depends(get_db)):
    from app.modules.folha.rh_comum import funcionario_do_escopo
    p = db.get(vp.PendenciaPonto, id)
    if p is None:
        raise HTTPException(404, "Pendência não encontrada")
    funcionario_do_escopo(db, p.funcionario_id, ctx)
    p = vp.decidir_pendencia(db, ctx, p, dados.aceitar)
    db.commit()
    return serial(p)


@router.post("/ponto/apurar-importadas")
def apurar_importadas(ctx: Contexto = Depends(perm("RH_APURACAO", "calcular")), db: Session = Depends(get_db)):
    r = vp.apurar_importadas(db)
    db.commit()
    return r


@router.get("/ponto/rep/estado")
def estado_canal(ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")), db: Session = Depends(get_db)):
    filial = ctx.filial.id if ctx.filial else ctx.filiais_ids[0]
    return vp.estado_canal(db, filial)


class TentativaIn(BaseModel):
    chave: str = Field(max_length=64)  # a hora NÃO vem do cliente: o registrador informa


@router.post("/portal/ponto/tentativas", status_code=201)
def registrar_ponto(dados: TentativaIn, ctx: Contexto = Depends(perm("RH_PORTAL", "incluir")),
                    db: Session = Depends(get_db)):
    t = vp.registrar_marcacao(db, ctx, dados.chave)
    db.commit()
    return vp.tentativa_out(t)


@router.post("/portal/ponto/tentativas/{id}/consultar")
def consultar_ponto(id: int, ctx: Contexto = Depends(perm("RH_PORTAL", "incluir")), db: Session = Depends(get_db)):
    t = db.get(vp.TentativaPonto, id)
    if t is None or t.usuario_id != ctx.usuario.id:
        raise HTTPException(404, "Tentativa não encontrada")
    t = vp.consultar_tentativa(db, ctx, t)
    db.commit()
    return vp.tentativa_out(t)


@router.get("/portal/ponto/comprovantes")
def meus_comprovantes(ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")), db: Session = Depends(get_db)):
    """Só as tentativas do próprio usuário (e só as confirmadas pelo registrador trazem comprovante)."""
    return [vp.tentativa_out(t) for t in db.scalars(select(vp.TentativaPonto).where(
        vp.TentativaPonto.usuario_id == ctx.usuario.id).order_by(vp.TentativaPonto.id.desc()).limit(50))]


@router.get("/portal/espelho")
def meu_espelho(ano: int | None = None, mes: int | None = None,
                ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")), db: Session = Depends(get_db)):
    hoje = date.today()
    return vp.espelho_do_colaborador(db, ctx, ano or hoje.year, mes or hoje.month)
