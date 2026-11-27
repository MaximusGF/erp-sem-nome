"""Rotas do pacote V10 D2 (folha, ponto e Meu espaço). Mesmo prefixo `/folha` do restante do RH."""
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.folha import v10_meu as vm, v10_pessoas as vpe, v10_ponto as vp
from app.modules.folha.rh_router import serial
from app.modules.seguranca.service import Contexto, get_ctx, perm

router = APIRouter(prefix="/folha", tags=["RH / V10 D2"])


# ---- ponto: registradores, canal e espelho (AUT-001, V10-MEU-02, F19, MEU-T03, MEU-T04.nsr) --------------

class RegistradorIn(BaseModel):
    filial_id: int
    modalidade: str = Field(default="SIMULADO", max_length=10)
    identificador: str = Field(default="", max_length=17)  # claude-2 — vazio no SIMULADO: o sistema numera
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
    """Só as batidas do próprio colaborador (e só as confirmadas pelo registrador trazem comprovante).
    claude-2 — ponto facial: pelo FUNCIONÁRIO vinculado ao usuário, não pelo usuário que gravou: no tablet, quem não
    tinha usuário bate em nome técnico de quem autorizou o tablet — essas batidas são do colaborador (aparecem quando
    ele ganha usuário) e nunca na lista de quem autorizou o tablet."""
    from app.common import RegraNegocio
    from app.modules.folha.portal import meu_funcionario
    try:
        f = meu_funcionario(db, ctx)
    except RegraNegocio:
        return []
    ts = list(db.scalars(select(vp.TentativaPonto).where(
        vp.TentativaPonto.funcionario_id == f.id).order_by(vp.TentativaPonto.id.desc()).limit(50)))
    # claude-2 — ponto facial: qual batida foi (entrada, saída almoço...) e se veio do tablet da empresa ou do perfil
    from app.modules.ponto_facial.models import TentativaFacial
    faciais = {f.tentativa_ponto_id: f for f in db.scalars(select(TentativaFacial).where(
        TentativaFacial.tentativa_ponto_id.in_([t.id for t in ts] or [0])))}
    out = []
    for t in ts:
        f = faciais.get(t.id)
        out.append({**vp.tentativa_out(t), "criada_em": t.criado_em, "tipo_batida": f.tipo_batida if f else None,
                    "origem": ("TABLET" if f.totem_id else "ROSTO") if f else "CANAL"})
    return out


@router.get("/portal/espelho-apurado")
def meu_espelho(ano: int | None = None, mes: int | None = None,
                ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")), db: Session = Depends(get_db)):
    hoje = date.today()
    return vp.espelho_do_colaborador(db, ctx, ano or hoje.year, mes or hoje.month)


# ---- pessoas: perfil padrão do cargo (AUT-079), perfil privilegiado (AUT-004), proposta de escala (AUT-061) ---

router_seg = APIRouter(tags=["RH / V10 D2"])


class PerfilPadraoIn(BaseModel):
    perfil_id: int | None = None


@router.put("/cargos/{id}/perfil-padrao")
def definir_perfil_padrao(id: int, dados: PerfilPadraoIn, ctx: Contexto = Depends(perm("RH_REMUNERACAO", "alterar")),
                          db: Session = Depends(get_db)):
    """Perfil que a mudança de cargo SOLICITA (não concede) para quem passa a ocupar o cargo."""
    from app.modules.folha.models import Cargo
    from app.modules.seguranca.models import Perfil
    from app import grupo
    c = grupo.exigir_alteravel(db.get(Cargo, id), ctx, "Cargo")  # claude-2 — PT10
    if dados.perfil_id is not None:
        p = db.get(Perfil, dados.perfil_id)
        if p is None or not p.ativo or not grupo.visivel(p, ctx):
            raise HTTPException(422, "Perfil inexistente ou inativo")
    c.perfil_padrao_id = dados.perfil_id
    db.commit()
    return {"id": c.id, "perfil_padrao_id": c.perfil_padrao_id}


class PrivilegiadoIn(BaseModel):
    privilegiado: bool


@router_seg.put("/perfis/{id}/privilegiado")
def marcar_privilegiado(id: int, dados: PrivilegiadoIn, ctx: Contexto = Depends(perm("SEG_PERFIS", "alterar")),
                        db: Session = Depends(get_db)):
    """Perfil privilegiado nunca é concedido direto na admissão: vira solicitação aprovada por outras pessoas."""
    from app.modules.seguranca.models import Perfil
    from app import grupo
    p = grupo.exigir_alteravel(db.get(Perfil, id), ctx, "Perfil")  # claude-2 — PT10
    p.privilegiado = dados.privilegiado
    db.commit()
    return {"id": p.id, "privilegiado": p.privilegiado}


class PropostaEscalaIn(BaseModel):
    escala_id: int
    departamento_id: int
    inicio: date
    fim: date
    competencia_id: int | None = None
    nivel_minimo: int = Field(default=1, ge=1, le=5)
    quantidade: int | None = Field(default=None, ge=1, le=1000)


@router.post("/propostas-escala", status_code=201)
def propor_escala(dados: PropostaEscalaIn, ctx: Contexto = Depends(perm("RH_ESCALAS", "incluir")),
                  db: Session = Depends(get_db)):
    from app.common import RegraNegocio
    try:
        p = vpe.propor_escala(db, ctx, dados)
    except RegraNegocio as e:
        raise HTTPException(422, str(e))
    db.commit()
    return serial(p)


@router.get("/propostas-escala")
def listar_propostas(ctx: Contexto = Depends(perm("RH_ESCALAS", "consultar")), db: Session = Depends(get_db)):
    return [serial(p) for p in db.scalars(select(vpe.PropostaEscala).where(
        vpe.PropostaEscala.filial_id.in_(ctx.filiais_ids)).order_by(vpe.PropostaEscala.id.desc()))]


class DecisaoPropostaIn(BaseModel):
    aprovar: bool
    observacao: str | None = Field(default=None, max_length=300)


@router.post("/propostas-escala/{id}/decidir")
def decidir_proposta(id: int, dados: DecisaoPropostaIn, ctx: Contexto = Depends(perm("RH_ESCALAS", "alterar")),
                     db: Session = Depends(get_db)):
    from app.common import RegraNegocio
    p = db.get(vpe.PropostaEscala, id)
    if p is None or p.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Proposta não encontrada")
    try:
        p = vpe.decidir_proposta(db, ctx, p, dados.aprovar, dados.observacao)
    except RegraNegocio as e:
        raise HTTPException(422, str(e))
    db.commit()
    return serial(p)


# ---- Meu espaço: início, jornada, documentos, perfil e acessos (MEU-T01, MEU-T06, V10-MEU-07, MEU-T12) ------

@router.get("/meu-espaco")
def meu_espaco(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return vm.inicio(db, ctx)


@router.get("/portal/jornada")
def minha_jornada(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return vm.jornada(db, ctx)


@router.get("/portal/ferias/conflito")
def conflito_de_ferias(inicio: date, dias: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """Aviso (não bloqueio) de colegas do mesmo departamento ausentes no período que o colaborador pretende pedir."""
    return vm.conflito_ferias(db, ctx, inicio, dias)


@router.get("/portal/documentos")
def meus_documentos(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return vm.documentos(db, ctx)


@router.post("/portal/comunicados/{id}/ciencia", status_code=201)
def ciencia_comunicado(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    c = vm.dar_ciencia_comunicado(db, ctx, id)
    db.commit()
    return {"comunicado_id": c.comunicado_id, "em": c.em}


@router.get("/portal/perfil")
def meu_perfil(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return vm.perfil_e_acessos(db, ctx)


class IdiomaIn(BaseModel):
    idioma: str = Field(max_length=5)


@router.put("/portal/perfil/idioma")
def meu_idioma(dados: IdiomaIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    i = vm.definir_idioma(db, ctx, dados.idioma)
    db.commit()
    return {"idioma": i}


class MeuAcessoIn(BaseModel):
    perfil_id: int
    justificativa: str = Field(min_length=10, max_length=1000)


@router.post("/portal/perfil/solicitar-acesso", status_code=201)
def solicitar_meu_acesso(dados: MeuAcessoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    s = vm.solicitar_acesso(db, ctx, dados.perfil_id, dados.justificativa)
    db.commit()
    return {"id": s.id, "numero": s.numero, "status": s.status, "gestor_aprovador_id": s.gestor_aprovador_id}
