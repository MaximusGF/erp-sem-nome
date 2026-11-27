"""Rotas do domínio 14 (demais telas): universidade e trilhas, capacidade, carreira, onboarding, ciclo de desempenho,
Pessoas 360 e vagas. Prefixo /api/desenvolvimento."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.core.models import Usuario
from app.modules.desenvolvimento import pessoas as ps
from app.modules.desenvolvimento import universidade as uni
from app.modules.desenvolvimento.models import Competencia, PlanoDesenvolvimento, Proficiencia
from app.modules.desenvolvimento.models_extra import (
    BaseLegalCandidato, Certificado, CicloDesempenho, CompetenciaVaga, Curso, InteresseCarreira, ItemOnboarding,
    Matricula, ModeloOnboarding, Onboarding, PapelFuncionario, ParticipacaoDesempenho, PlanoCapacidade, TrilhaAprendizagem,
    TrilhaCarreira, VinculoFuncionario,
)
from app.modules.desenvolvimento.schemas_extra import (
    AvaliacaoMobilidadeIn, AvaliacaoOnboardingIn, BaseLegalIn, CicloDesempenhoIn, CienciaIn, ConcluirItemIn, CriteriosIn,
    CursoIn, DesignarIn, FimIn, IniciarOnboardingIn, InteresseIn, MatricularIn, ModeloOnboardingIn, MotivoVersaoIn,
    NotasIn, PapelIn, ParticipantesIn, PerfilVagaIn, PlanoIn, ResultadoEtapaIn, TextoIn, TrilhaCarreiraIn, TrilhaIn,
    VersaoIn, VinculoIn,
)
from app.modules.desenvolvimento.service import usuario_do_funcionario
from app.modules.folha.models import Cargo, Funcionario, IdentidadeFuncionario
from app.modules.seguranca.service import Contexto, get_ctx, perm

router = APIRouter(prefix="/desenvolvimento", tags=["RH — universidade, capacidade, carreira, onboarding e desempenho"])

UNI, CAP, CAR, ONB, DES, P360 = ("RH_UNIVERSIDADE", "RH_CAPACIDADE", "RH_CARREIRA", "RH_ONBOARDING",
                                 "RH_CICLO_DESEMPENHO", "RH_PESSOAS360")


def _nome(db, uid):
    u = db.get(Usuario, uid) if uid else None
    return u.nome if u else None


def _get(db: Session, modelo, id: int, nome: str, coligada_id: int):
    x = db.get(modelo, id)
    if x is None or getattr(x, "coligada_id", coligada_id) != coligada_id:
        raise HTTPException(404, f"{nome} não encontrado(a)")
    return x


def _meu_funcionario(db: Session, ctx) -> int | None:
    return db.scalar(select(IdentidadeFuncionario.funcionario_id).where(
        IdentidadeFuncionario.usuario_id == ctx.usuario.id, IdentidadeFuncionario.status == "VINCULADA"))


def _func(db: Session, fid: int) -> dict:
    f = db.get(Funcionario, fid)
    return {"funcionario_id": fid, "funcionario": f.nome if f else None}


# ==== universidade corporativa ==================================================================

def _curso(c: Curso) -> dict:
    return {k: getattr(c, k) for k in ("id", "codigo", "nome", "descricao", "modalidade", "carga_horaria", "competencia_id",
                                       "nota_minima", "frequencia_minima", "validade_meses", "aulas", "status", "versao")}


@router.get("/cursos")
def listar_cursos(ctx: Contexto = Depends(perm(UNI, "consultar")), db: Session = Depends(get_db)):
    return [_curso(c) for c in db.scalars(select(Curso).where(Curso.coligada_id == ctx.coligada.id).order_by(Curso.nome))]


@router.post("/cursos", status_code=201)
def criar_curso(dados: CursoIn, ctx: Contexto = Depends(perm(UNI, "incluir")), db: Session = Depends(get_db)):
    c = uni.salvar_curso(db, ctx.coligada.id, dados)
    db.commit()
    return _curso(c)


@router.put("/cursos/{id}")
def alterar_curso(id: int, dados: CursoIn, ctx: Contexto = Depends(perm(UNI, "alterar")), db: Session = Depends(get_db)):
    c = uni.salvar_curso(db, ctx.coligada.id, dados, _get(db, Curso, id, "Curso", ctx.coligada.id))
    db.commit()
    return _curso(c)


@router.post("/cursos/{id}/publicar")
def publicar_curso(id: int, dados: VersaoIn, ctx: Contexto = Depends(perm(UNI, "publicar")), db: Session = Depends(get_db)):
    c = uni.publicar_curso(db, _get(db, Curso, id, "Curso", ctx.coligada.id), dados.versao)
    db.commit()
    return _curso(c)


@router.post("/cursos/{id}/descontinuar")
def descontinuar_curso(id: int, dados: MotivoVersaoIn, ctx: Contexto = Depends(perm(UNI, "publicar")),
                       db: Session = Depends(get_db)):
    c = uni.descontinuar_curso(db, _get(db, Curso, id, "Curso", ctx.coligada.id), dados.versao, dados.motivo)
    db.commit()
    return _curso(c)


def _trilha(db: Session, t: TrilhaAprendizagem) -> dict:
    return {"id": t.id, "codigo": t.codigo, "nome": t.nome, "publico_cargo_id": t.publico_cargo_id,
            "competencia_id": t.competencia_id, "competencia": db.get(Competencia, t.competencia_id).nome,
            "versao_trilha": t.versao_trilha, "vigencia_inicio": t.vigencia_inicio, "status": t.status, "versao": t.versao,
            "matriculas": len(list(db.scalars(select(Matricula.id).where(Matricula.trilha_id == t.id)))),
            "etapas": [{"id": e.id, "ordem": e.ordem, "curso_id": e.curso_id, "curso": db.get(Curso, e.curso_id).nome,
                        "dependencia_ordem": e.dependencia_ordem, "obrigatoria": e.obrigatoria, "prazo_dias": e.prazo_dias}
                       for e in t.etapas]}


@router.get("/trilhas")
def listar_trilhas(ctx: Contexto = Depends(perm(UNI, "consultar")), db: Session = Depends(get_db)):
    return [_trilha(db, t) for t in db.scalars(select(TrilhaAprendizagem).where(TrilhaAprendizagem.coligada_id == ctx.coligada.id)
                                               .order_by(TrilhaAprendizagem.codigo, TrilhaAprendizagem.versao_trilha.desc()))]


@router.post("/trilhas", status_code=201)
def criar_trilha(dados: TrilhaIn, ctx: Contexto = Depends(perm(UNI, "incluir")), db: Session = Depends(get_db)):
    t = uni.criar_trilha(db, ctx.coligada.id, dados)
    db.commit()
    return _trilha(db, t)


@router.put("/trilhas/{id}")
def alterar_trilha(id: int, dados: TrilhaIn, ctx: Contexto = Depends(perm(UNI, "alterar")), db: Session = Depends(get_db)):
    t = uni.alterar_trilha(db, _get(db, TrilhaAprendizagem, id, "TrilhaAprendizagem", ctx.coligada.id), dados)
    db.commit()
    return _trilha(db, t)


@router.post("/trilhas/{id}/nova-versao", status_code=201)
def nova_versao_trilha(id: int, ctx: Contexto = Depends(perm(UNI, "alterar")), db: Session = Depends(get_db)):
    t = uni.nova_versao(db, _get(db, TrilhaAprendizagem, id, "TrilhaAprendizagem", ctx.coligada.id))
    db.commit()
    return _trilha(db, t)


@router.post("/trilhas/{id}/publicar")
def publicar_trilha(id: int, dados: VersaoIn, ctx: Contexto = Depends(perm(UNI, "publicar")), db: Session = Depends(get_db)):
    t = uni.publicar_trilha(db, _get(db, TrilhaAprendizagem, id, "TrilhaAprendizagem", ctx.coligada.id), dados.versao)
    db.commit()
    return _trilha(db, t)


@router.post("/trilhas/{id}/matricular", status_code=201)
def matricular(id: int, dados: MatricularIn, ctx: Contexto = Depends(perm(UNI, "matricular")), db: Session = Depends(get_db)):
    ms = uni.matricular(db, _get(db, TrilhaAprendizagem, id, "TrilhaAprendizagem", ctx.coligada.id), dados.funcionarios, ctx.filiais_ids, dados.data)
    db.commit()
    return [_matricula(db, m) for m in ms]


def _matricula(db: Session, m: Matricula) -> dict:
    t = db.get(TrilhaAprendizagem, m.trilha_id)
    certs = {c.progresso_id: c for c in db.scalars(select(Certificado).where(Certificado.progresso_id.in_([p.id for p in m.etapas])))}
    return {"id": m.id, **_func(db, m.funcionario_id), "trilha_id": t.id, "trilha": f"{t.codigo} v{t.versao_trilha} — {t.nome}",
            "data": m.data, "estado": m.estado, "conclusao": m.conclusao, "motivo": m.motivo, "versao": m.versao,
            "etapas": [{"id": p.id, "ordem": p.ordem, "curso": db.get(Curso, db.get(uni.EtapaTrilha, p.etapa_id).curso_id).nome,
                        "prazo": p.prazo, "frequencia": p.frequencia, "nota": p.nota, "status": p.status,
                        "evidencia": p.evidencia, "certificado": certs[p.id].codigo if p.id in certs else None}
                       for p in m.etapas]}


@router.get("/matriculas")
def listar_matriculas(trilha_id: int | None = None, funcionario_id: int | None = None, ctx: Contexto = Depends(get_ctx),
                      db: Session = Depends(get_db)):
    stmt = select(Matricula).join(Funcionario, Funcionario.id == Matricula.funcionario_id)
    if not ctx.pode(UNI, "consultar"):
        stmt = stmt.where(Matricula.funcionario_id == (_meu_funcionario(db, ctx) or 0))  # o colaborador vê as suas
    else:
        stmt = stmt.where(Funcionario.filial_id.in_(ctx.filiais_ids))
    if trilha_id:
        stmt = stmt.where(Matricula.trilha_id == trilha_id)
    if funcionario_id:
        stmt = stmt.where(Matricula.funcionario_id == funcionario_id)
    return [_matricula(db, m) for m in db.scalars(stmt.order_by(Matricula.id.desc()).limit(500))]


def _matricula_do_escopo(db, ctx, id) -> Matricula:
    m = db.get(Matricula, id)
    f = db.get(Funcionario, m.funcionario_id) if m else None
    if f is None or f.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Matrícula não encontrada")
    return m


@router.post("/matriculas/{id}/etapas/{progresso_id}/resultado")
def registrar_resultado(id: int, progresso_id: int, dados: ResultadoEtapaIn, ctx: Contexto = Depends(perm(UNI, "avaliar")),
                        db: Session = Depends(get_db)):
    m = _matricula_do_escopo(db, ctx, id)
    uni.registrar_resultado(db, ctx, m, progresso_id, dados)
    db.commit()
    return _matricula(db, m)


@router.post("/matriculas/{id}/etapas/{progresso_id}/dispensar")
def dispensar_etapa(id: int, progresso_id: int, dados: MotivoVersaoIn, ctx: Contexto = Depends(perm(UNI, "avaliar")),
                    db: Session = Depends(get_db)):
    m = _matricula_do_escopo(db, ctx, id)
    uni.dispensar_etapa(db, ctx, m, progresso_id, dados.versao, dados.motivo)
    db.commit()
    return _matricula(db, m)


@router.post("/matriculas/{id}/cancelar")
def cancelar_matricula(id: int, dados: MotivoVersaoIn, ctx: Contexto = Depends(perm(UNI, "matricular")),
                       db: Session = Depends(get_db)):
    m = uni.cancelar_matricula(db, _matricula_do_escopo(db, ctx, id), dados.versao, dados.motivo)
    db.commit()
    return _matricula(db, m)


def _certificado(db, c: Certificado) -> dict:
    return {"codigo": c.codigo, **_func(db, c.funcionario_id), "curso": db.get(Curso, c.curso_id).nome,
            "emitido_em": c.emitido_em, "validade": c.validade, "carga_horaria": c.carga_horaria,
            "frequencia": c.frequencia, "nota": c.nota, "sha256": c.sha256}


@router.get("/certificados")
def listar_certificados(funcionario_id: int | None = None, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    stmt = select(Certificado).order_by(Certificado.id.desc())
    if not ctx.pode(UNI, "consultar"):
        stmt = stmt.where(Certificado.funcionario_id == (_meu_funcionario(db, ctx) or 0))
    elif funcionario_id:
        stmt = stmt.where(Certificado.funcionario_id == funcionario_id)
    return [_certificado(db, c) for c in db.scalars(stmt.limit(500))]


@router.get("/certificados/verificar/{codigo}")
def verificar_certificado(codigo: str, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    c = db.scalar(select(Certificado).where(Certificado.codigo == codigo.strip().upper()))
    if c is None:
        raise HTTPException(404, "Certificado não encontrado")
    return _certificado(db, c)


# ==== planejamento de capacidade ================================================================

def _plano(db: Session, p: PlanoCapacidade, simular: bool = False) -> dict:
    d = {k: getattr(p, k) for k in ("id", "filial_id", "periodo", "responsavel_id", "cenario", "status", "observacao",
                                    "substituido_por_id", "publicado_em", "versao")}
    d["responsavel"] = _nome(db, p.responsavel_id)
    d["validado_por"] = _nome(db, p.validado_por_id)
    d["demandas"] = [{"id": x.id, "cargo_id": x.cargo_id, "competencia_id": x.competencia_id, "nivel_minimo": x.nivel_minimo,
                      "quantidade": x.quantidade, "acao": x.acao} for x in p.demandas]
    if simular:
        d["simulacao"] = ps.simular(db, p)
    return d


@router.get("/capacidade")
def listar_planos(ctx: Contexto = Depends(perm(CAP, "consultar")), db: Session = Depends(get_db)):
    return [_plano(db, p) for p in db.scalars(select(PlanoCapacidade).where(
        PlanoCapacidade.coligada_id == ctx.coligada.id, PlanoCapacidade.filial_id.in_(ctx.filiais_ids))
        .order_by(PlanoCapacidade.id.desc()))]


def _plano_do_escopo(db, ctx, id) -> PlanoCapacidade:
    p = _get(db, PlanoCapacidade, id, "Plano", ctx.coligada.id)
    if p.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Plano não encontrado")
    return p


@router.get("/capacidade/{id}")
def obter_plano(id: int, ctx: Contexto = Depends(perm(CAP, "consultar")), db: Session = Depends(get_db)):
    return _plano(db, _plano_do_escopo(db, ctx, id), simular=True)


@router.post("/capacidade", status_code=201)
def criar_plano(dados: PlanoIn, ctx: Contexto = Depends(perm(CAP, "incluir")), db: Session = Depends(get_db)):
    p = ps.criar_plano(db, ctx, dados)
    db.commit()
    return _plano(db, p, True)


@router.put("/capacidade/{id}")
def alterar_plano(id: int, dados: PlanoIn, ctx: Contexto = Depends(perm(CAP, "alterar")), db: Session = Depends(get_db)):
    p = ps.alterar_plano(db, ctx, _plano_do_escopo(db, ctx, id), dados)
    db.commit()
    return _plano(db, p, True)


@router.post("/capacidade/{id}/validar")
def validar_plano(id: int, dados: VersaoIn, ctx: Contexto = Depends(perm(CAP, "validar")), db: Session = Depends(get_db)):
    p = ps.validar_plano(db, ctx, _plano_do_escopo(db, ctx, id), dados.versao)
    db.commit()
    return _plano(db, p, True)


@router.post("/capacidade/{id}/publicar")
def publicar_plano(id: int, dados: VersaoIn, ctx: Contexto = Depends(perm(CAP, "publicar")), db: Session = Depends(get_db)):
    p = ps.publicar_plano(db, ctx, _plano_do_escopo(db, ctx, id), dados.versao)
    db.commit()
    return _plano(db, p, True)


@router.post("/capacidade/{id}/replanejar", status_code=201)
def replanejar_plano(id: int, dados: MotivoVersaoIn, ctx: Contexto = Depends(perm(CAP, "alterar")),
                     db: Session = Depends(get_db)):
    p = ps.replanejar_plano(db, ctx, _plano_do_escopo(db, ctx, id), dados.versao, dados.motivo)
    db.commit()
    return _plano(db, p, True)


# ==== carreira ==================================================================================

def _trilha_carreira(db, t: TrilhaCarreira) -> dict:
    return {"id": t.id, "nome": t.nome, "cargo_origem_id": t.cargo_origem_id, "cargo_origem": db.get(Cargo, t.cargo_origem_id).descricao,
            "cargo_destino_id": t.cargo_destino_id, "cargo_destino": db.get(Cargo, t.cargo_destino_id).descricao,
            "tempo_minimo_meses": t.tempo_minimo_meses, "ativa": t.ativa,
            "requisitos": [{**r, "competencia": db.get(Competencia, r["competencia_id"]).nome} for r in t.requisitos]}


@router.get("/carreira/trilhas")
def listar_trilhas_carreira(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """Trilhas são públicas na empresa (o colaborador simula e registra interesse)."""
    return [_trilha_carreira(db, t) for t in db.scalars(select(TrilhaCarreira).where(
        TrilhaCarreira.coligada_id == ctx.coligada.id).order_by(TrilhaCarreira.nome))]


@router.post("/carreira/trilhas", status_code=201)
def criar_trilha_carreira(dados: TrilhaCarreiraIn, ctx: Contexto = Depends(perm(CAR, "incluir")), db: Session = Depends(get_db)):
    t = ps.salvar_trilha_carreira(db, ctx.coligada.id, dados)
    db.commit()
    return _trilha_carreira(db, t)


@router.put("/carreira/trilhas/{id}")
def alterar_trilha_carreira(id: int, dados: TrilhaCarreiraIn, ctx: Contexto = Depends(perm(CAR, "alterar")),
                            db: Session = Depends(get_db)):
    t = ps.salvar_trilha_carreira(db, ctx.coligada.id, dados, _get(db, TrilhaCarreira, id, "TrilhaAprendizagem", ctx.coligada.id))
    db.commit()
    return _trilha_carreira(db, t)


def _funcionario_alvo(db, ctx, funcionario_id: int | None, recurso: str) -> Funcionario:
    meu = _meu_funcionario(db, ctx)
    fid = funcionario_id or meu
    if fid is None:
        raise HTTPException(422, "Informe o funcionário (seu usuário não está vinculado a um cadastro)")
    if fid != meu:
        ctx.exigir(recurso, "consultar")
        return ps._funcionario(db, fid, ctx.filiais_ids)
    return db.get(Funcionario, fid)


@router.get("/carreira/simular")
def simular_carreira(trilha_id: int, funcionario_id: int | None = None, ctx: Contexto = Depends(get_ctx),
                     db: Session = Depends(get_db)):
    f = _funcionario_alvo(db, ctx, funcionario_id, CAR)
    return {**ps.simular_carreira(db, f, _get(db, TrilhaCarreira, trilha_id, "TrilhaAprendizagem", ctx.coligada.id)), **_func(db, f.id)}


def _interesse(db, i: InteresseCarreira) -> dict:
    t = db.get(TrilhaCarreira, i.trilha_id)
    return {"id": i.id, "trilha_id": t.id, "trilha": t.nome, **_func(db, i.funcionario_id), "motivacao": i.motivacao,
            "prontidao": i.prontidao, "status": i.status, "parecer": i.parecer, "avaliado_por": _nome(db, i.avaliado_por_id),
            "avaliado_em": i.avaliado_em, "registrado_por": _nome(db, i.registrado_por_id), "criado_em": i.criado_em,
            "versao": i.versao}


@router.get("/carreira/interesses")
def listar_interesses(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    stmt = select(InteresseCarreira).join(Funcionario, Funcionario.id == InteresseCarreira.funcionario_id)
    if ctx.pode(CAR, "consultar"):
        stmt = stmt.where(Funcionario.filial_id.in_(ctx.filiais_ids))
    else:
        stmt = stmt.where(InteresseCarreira.funcionario_id == (_meu_funcionario(db, ctx) or 0))
    return [_interesse(db, i) for i in db.scalars(stmt.order_by(InteresseCarreira.id.desc()))]


@router.post("/carreira/interesses", status_code=201)
def registrar_interesse(dados: InteresseIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    meu = _meu_funcionario(db, ctx)
    if dados.funcionario_id and dados.funcionario_id != meu:
        ctx.exigir(CAR, "incluir")
    f = _funcionario_alvo(db, ctx, dados.funcionario_id, CAR)
    i = ps.registrar_interesse(db, ctx, f, _get(db, TrilhaCarreira, dados.trilha_id, "TrilhaAprendizagem", ctx.coligada.id), dados.motivacao)
    db.commit()
    return _interesse(db, i)


def _interesse_do_escopo(db, ctx, id) -> InteresseCarreira:
    i = db.get(InteresseCarreira, id)
    f = db.get(Funcionario, i.funcionario_id) if i else None
    if f is None or f.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Interesse não encontrado")
    return i


@router.post("/carreira/interesses/{id}/avaliar")
def avaliar_mobilidade(id: int, dados: AvaliacaoMobilidadeIn, ctx: Contexto = Depends(perm(CAR, "avaliar")),
                       db: Session = Depends(get_db)):
    i = ps.avaliar_mobilidade(db, ctx, _interesse_do_escopo(db, ctx, id), dados)
    db.commit()
    return _interesse(db, i)


@router.post("/carreira/interesses/{id}/encerrar")
def encerrar_interesse(id: int, dados: MotivoVersaoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    i = db.get(InteresseCarreira, id)
    if i is None:
        raise HTTPException(404, "Interesse não encontrado")
    if i.funcionario_id != _meu_funcionario(db, ctx):
        ctx.exigir(CAR, "alterar")
        _interesse_do_escopo(db, ctx, id)
    ps.encerrar_interesse(db, i, dados.versao, dados.motivo)
    db.commit()
    return _interesse(db, i)


# ==== onboarding ================================================================================

@router.get("/onboarding/modelos")
def listar_modelos(ctx: Contexto = Depends(perm(ONB, "consultar")), db: Session = Depends(get_db)):
    return [{"id": m.id, "nome": m.nome, "cargo_id": m.cargo_id, "itens": m.itens, "ativo": m.ativo}
            for m in db.scalars(select(ModeloOnboarding).where(ModeloOnboarding.coligada_id == ctx.coligada.id))]


@router.post("/onboarding/modelos", status_code=201)
def criar_modelo(dados: ModeloOnboardingIn, ctx: Contexto = Depends(perm(ONB, "incluir")), db: Session = Depends(get_db)):
    m = ps.salvar_modelo(db, ctx.coligada.id, dados)
    db.commit()
    return {"id": m.id, "nome": m.nome, "cargo_id": m.cargo_id, "itens": m.itens, "ativo": m.ativo}


@router.put("/onboarding/modelos/{id}")
def alterar_modelo(id: int, dados: ModeloOnboardingIn, ctx: Contexto = Depends(perm(ONB, "alterar")),
                   db: Session = Depends(get_db)):
    m = ps.salvar_modelo(db, ctx.coligada.id, dados, _get(db, ModeloOnboarding, id, "Modelo", ctx.coligada.id))
    db.commit()
    return {"id": m.id, "nome": m.nome, "cargo_id": m.cargo_id, "itens": m.itens, "ativo": m.ativo}


def _onboarding(db, o: Onboarding) -> dict:
    return {"id": o.id, **_func(db, o.funcionario_id), "modelo": db.get(ModeloOnboarding, o.modelo_id).nome,
            "padrinho_id": o.padrinho_id, "padrinho": _nome(db, o.padrinho_id), "inicio": o.inicio, "status": o.status,
            "avaliacao_nota": o.avaliacao_nota, "avaliacao_comentario": o.avaliacao_comentario, "concluido_em": o.concluido_em,
            "motivo": o.motivo, "versao": o.versao,
            "criticos_pendentes": sum(1 for i in o.itens if i.critico and i.status != "CONCLUIDO"),
            "itens": [{"id": i.id, "descricao": i.descricao, "area": i.area, "responsavel_id": i.responsavel_id,
                       "responsavel": _nome(db, i.responsavel_id), "prazo": i.prazo, "critico": i.critico,
                       "exige_evidencia": i.exige_evidencia, "status": i.status, "evidencia": i.evidencia,
                       "concluido_em": i.concluido_em, "concluido_por": _nome(db, i.concluido_por_id)} for i in o.itens]}


def _onboarding_visivel(db, ctx, id) -> Onboarding:
    o = _get(db, Onboarding, id, "Onboarding", ctx.coligada.id)
    envolvido = (o.padrinho_id == ctx.usuario.id or usuario_do_funcionario(db, o.funcionario_id) == ctx.usuario.id
                 or any(i.responsavel_id == ctx.usuario.id for i in o.itens))
    if not (envolvido or ctx.pode(ONB, "consultar")):
        raise HTTPException(404, "Onboarding não encontrado")
    return o


@router.get("/onboarding")
def listar_onboardings(status: str | None = None, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    stmt = select(Onboarding).where(Onboarding.coligada_id == ctx.coligada.id)
    if not ctx.pode(ONB, "consultar"):
        itens = select(ItemOnboarding.onboarding_id).where(ItemOnboarding.responsavel_id == ctx.usuario.id)
        stmt = stmt.where(or_(Onboarding.padrinho_id == ctx.usuario.id, Onboarding.id.in_(itens),
                              Onboarding.funcionario_id == (_meu_funcionario(db, ctx) or 0)))
    if status:
        stmt = stmt.where(Onboarding.status == status)
    return [_onboarding(db, o) for o in db.scalars(stmt.order_by(Onboarding.id.desc()).limit(500))]


@router.post("/onboarding", status_code=201)
def iniciar_onboarding(dados: IniciarOnboardingIn, ctx: Contexto = Depends(perm(ONB, "incluir")), db: Session = Depends(get_db)):
    o = ps.iniciar_onboarding(db, ctx, dados)
    db.commit()
    return _onboarding(db, o)


@router.get("/onboarding/{id}")
def obter_onboarding(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _onboarding(db, _onboarding_visivel(db, ctx, id))


@router.post("/onboarding/{id}/itens/{item_id}/designar")
def designar_item(id: int, item_id: int, dados: DesignarIn, ctx: Contexto = Depends(perm(ONB, "alterar")),
                  db: Session = Depends(get_db)):
    o = _get(db, Onboarding, id, "Onboarding", ctx.coligada.id)
    ps.designar(db, o, item_id, dados.responsavel_id, dados.versao)
    db.commit()
    return _onboarding(db, o)


@router.post("/onboarding/{id}/itens/{item_id}/concluir")
def concluir_item(id: int, item_id: int, dados: ConcluirItemIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    o = _onboarding_visivel(db, ctx, id)
    ps.concluir_item(db, ctx, o, item_id, dados.evidencia, dados.versao)
    db.commit()
    return _onboarding(db, o)


@router.post("/onboarding/{id}/itens/{item_id}/dispensar")
def dispensar_item(id: int, item_id: int, dados: MotivoVersaoIn, ctx: Contexto = Depends(perm(ONB, "concluir")),
                   db: Session = Depends(get_db)):
    o = _get(db, Onboarding, id, "Onboarding", ctx.coligada.id)
    ps.dispensar_item(db, ctx, o, item_id, dados.motivo, dados.versao)
    db.commit()
    return _onboarding(db, o)


@router.post("/onboarding/{id}/concluir")
def concluir_onboarding(id: int, dados: VersaoIn, ctx: Contexto = Depends(perm(ONB, "concluir")), db: Session = Depends(get_db)):
    o = ps.concluir_onboarding(db, _get(db, Onboarding, id, "Onboarding", ctx.coligada.id), dados.versao)
    db.commit()
    return _onboarding(db, o)


@router.post("/onboarding/{id}/avaliar")
def avaliar_onboarding(id: int, dados: AvaliacaoOnboardingIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    o = ps.avaliar_onboarding(db, ctx, _onboarding_visivel(db, ctx, id), dados.nota, dados.comentario)
    db.commit()
    return _onboarding(db, o)


@router.post("/onboarding/{id}/cancelar")
def cancelar_onboarding(id: int, dados: MotivoVersaoIn, ctx: Contexto = Depends(perm(ONB, "cancelar")),
                        db: Session = Depends(get_db)):
    o = ps.cancelar_onboarding(db, _get(db, Onboarding, id, "Onboarding", ctx.coligada.id), dados.versao, dados.motivo)
    db.commit()
    return _onboarding(db, o)


# ==== ciclo de desempenho =======================================================================

def _ciclo(db, c: CicloDesempenho) -> dict:
    parts = list(db.scalars(select(ParticipacaoDesempenho).where(ParticipacaoDesempenho.ciclo_id == c.id)))
    por = {}
    for p in parts:
        por[p.status] = por.get(p.status, 0) + 1
    return {k: getattr(c, k) for k in ("id", "codigo", "nome", "inicio", "fim", "criterios", "versao_criterios", "status",
                                       "versao")} | {"participantes": len(parts), "por_status": por}


def _participacao(db, p: ParticipacaoDesempenho, papeis: set[str]) -> dict:
    c = db.get(CicloDesempenho, p.ciclo_id)
    ve_auto = bool(papeis & {"RH", "COLABORADOR"}) or p.status != "AUTOAVALIACAO"
    # claude-2 — V10 D2 (V10-PES-04): em calibração a nota ainda não é definitiva; o colaborador não a vê
    em_calibracao = p.status == "CALIBRACAO" and "COLABORADOR" in papeis and not papeis & {"RH", "GESTOR"}
    return {"id": p.id, "ciclo_id": c.id, "ciclo": c.codigo, "criterios": c.criterios, **_func(db, p.funcionario_id),
            "gestor_id": p.gestor_id, "gestor": _nome(db, p.gestor_id), "status": p.status, "papeis": sorted(papeis),
            "autoavaliacao": p.autoavaliacao if ve_auto else [], "autoavaliacao_em": p.autoavaliacao_em,
            "avaliacao_gestor": [] if em_calibracao else p.avaliacao_gestor, "avaliacao_em": p.avaliacao_em,
            "nota_final": None if em_calibracao else p.nota_final,
            "devolutiva": p.devolutiva, "devolutiva_em": p.devolutiva_em, "ciencia_em": p.ciencia_em,
            "comentario_colaborador": p.comentario_colaborador, "versao": p.versao}


@router.get("/desempenho/ciclos")
def listar_ciclos_desempenho(ctx: Contexto = Depends(perm(DES, "consultar")), db: Session = Depends(get_db)):
    return [_ciclo(db, c) for c in db.scalars(select(CicloDesempenho).where(
        CicloDesempenho.coligada_id == ctx.coligada.id).order_by(CicloDesempenho.inicio.desc()))]


@router.post("/desempenho/ciclos", status_code=201)
def criar_ciclo_desempenho(dados: CicloDesempenhoIn, ctx: Contexto = Depends(perm(DES, "incluir")), db: Session = Depends(get_db)):
    c = ps.criar_ciclo(db, ctx.coligada.id, dados)
    db.commit()
    return _ciclo(db, c)


@router.put("/desempenho/ciclos/{id}/criterios")
def alterar_criterios(id: int, dados: CriteriosIn, ctx: Contexto = Depends(perm(DES, "alterar")), db: Session = Depends(get_db)):
    c = ps.alterar_criterios(db, _get(db, CicloDesempenho, id, "Ciclo", ctx.coligada.id), dados)
    db.commit()
    return _ciclo(db, c)


@router.post("/desempenho/ciclos/{id}/participantes", status_code=201)
def adicionar_participantes(id: int, dados: ParticipantesIn, ctx: Contexto = Depends(perm(DES, "alterar")),
                            db: Session = Depends(get_db)):
    c = _get(db, CicloDesempenho, id, "Ciclo", ctx.coligada.id)
    ps.adicionar_participantes(db, ctx, c, dados.participantes)
    db.commit()
    return _ciclo(db, c)


@router.post("/desempenho/ciclos/{id}/abrir")
def abrir_ciclo(id: int, dados: VersaoIn, ctx: Contexto = Depends(perm(DES, "alterar")), db: Session = Depends(get_db)):
    c = ps.abrir_ciclo(db, _get(db, CicloDesempenho, id, "Ciclo", ctx.coligada.id), dados.versao)
    db.commit()
    return _ciclo(db, c)


@router.post("/desempenho/ciclos/{id}/encerrar")
def encerrar_ciclo(id: int, dados: VersaoIn, ctx: Contexto = Depends(perm(DES, "alterar")), db: Session = Depends(get_db)):
    c = ps.encerrar_ciclo(db, _get(db, CicloDesempenho, id, "Ciclo", ctx.coligada.id), dados.versao)
    db.commit()
    return _ciclo(db, c)


@router.get("/desempenho/participacoes")
def listar_participacoes(ciclo_id: int | None = None, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """RH (ver todos) vê o ciclo inteiro; os demais, só onde são gestor ou colaborador."""
    stmt = select(ParticipacaoDesempenho).join(CicloDesempenho, CicloDesempenho.id == ParticipacaoDesempenho.ciclo_id).where(
        CicloDesempenho.coligada_id == ctx.coligada.id)
    if not (ctx.usuario.admin or ctx.pode(DES, "ver_todos")):
        stmt = stmt.where(or_(ParticipacaoDesempenho.gestor_id == ctx.usuario.id,
                              ParticipacaoDesempenho.funcionario_id == (_meu_funcionario(db, ctx) or 0)))
    if ciclo_id:
        stmt = stmt.where(ParticipacaoDesempenho.ciclo_id == ciclo_id)
    saida = []
    for p in db.scalars(stmt.order_by(ParticipacaoDesempenho.id)):
        _, papeis = ps.participacao_visivel(db, ctx, p.id)
        saida.append(_participacao(db, p, papeis))
    return saida


@router.get("/desempenho/participacoes/{id}")
def obter_participacao(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    p, papeis = ps.participacao_visivel(db, ctx, id)
    return _participacao(db, p, papeis)


def _cmd_participacao(id, ctx, db, fn):
    p, papeis = ps.participacao_visivel(db, ctx, id)
    fn(p, papeis)
    db.commit()
    db.refresh(p)
    return _participacao(db, p, papeis)


@router.post("/desempenho/participacoes/{id}/autoavaliar")
def autoavaliar(id: int, dados: NotasIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _cmd_participacao(id, ctx, db, lambda p, papeis: ps.autoavaliar(db, ctx, p, papeis, dados))


@router.post("/desempenho/participacoes/{id}/dispensar-autoavaliacao")
def dispensar_autoavaliacao(id: int, dados: MotivoVersaoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _cmd_participacao(id, ctx, db, lambda p, papeis: ps.dispensar_autoavaliacao(db, ctx, p, papeis, dados.versao,
                                                                                       dados.motivo))


@router.post("/desempenho/participacoes/{id}/avaliar")
def avaliar_gestor(id: int, dados: NotasIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _cmd_participacao(id, ctx, db, lambda p, papeis: ps.avaliar_gestor(db, ctx, p, papeis, dados))


@router.post("/desempenho/participacoes/{id}/devolutiva")
def devolutiva(id: int, dados: TextoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _cmd_participacao(id, ctx, db, lambda p, papeis: ps.devolutiva(db, ctx, p, papeis, dados))


@router.post("/desempenho/participacoes/{id}/ciencia")
def ciencia(id: int, dados: CienciaIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _cmd_participacao(id, ctx, db, lambda p, papeis: ps.ciencia(db, ctx, p, papeis, dados.comentario))


@router.post("/desempenho/participacoes/{id}/cancelar")
def cancelar_participacao(id: int, dados: MotivoVersaoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _cmd_participacao(id, ctx, db, lambda p, papeis: ps.cancelar_participacao(db, p, papeis, dados.versao, dados.motivo))


# ==== Pessoas 360 ===============================================================================

@router.get("/pessoas/{funcionario_id}")
def pessoa_360(funcionario_id: int, ctx: Contexto = Depends(perm(P360, "consultar")), db: Session = Depends(get_db)):
    """Visão consolidada; cada bloco só aparece com a permissão da sua finalidade (dados sensíveis protegidos)."""
    from app.modules.folha.sst_models import ComunicacaoAcidente, ExposicaoAgente
    f = ps._funcionario(db, funcionario_id, ctx.filiais_ids, ativo=False)
    hoje = ps.date.today()
    d = {"funcionario": {"id": f.id, "nome": f.nome, "matricula": f.matricula, "cargo": f.cargo.descricao,
                         "admissao": f.data_admissao, "situacao": f.situacao},
         "vinculos": [{"id": v.id, "filial_id": v.filial_id, "tipo": v.tipo, "inicio": v.inicio, "fim": v.fim,
                       "vigente": v.fim is None or v.fim >= hoje, "observacao": v.observacao}
                      for v in db.scalars(select(VinculoFuncionario).where(VinculoFuncionario.funcionario_id == f.id))],
         "papeis": [{"id": p.id, "papel": p.papel, "inicio": p.inicio, "fim": p.fim, "vigente": p.fim is None or p.fim >= hoje,
                     "publicavel": p.publicavel}
                    for p in db.scalars(select(PapelFuncionario).where(PapelFuncionario.funcionario_id == f.id))],
         "blocos_ocultos": []}
    profs = list(db.scalars(select(Proficiencia).where(Proficiencia.funcionario_id == f.id, Proficiencia.status == "VALIDA")))
    if ctx.pode("RH_PROFICIENCIAS", "consultar"):
        d["competencias"] = [{"competencia": db.get(Competencia, p.competencia_id).nome, "nivel": p.nivel, "validade": p.validade}
                             for p in profs]
    else:  # só as publicáveis, sem nível
        d["competencias"] = [{"competencia": c.nome} for c in (db.get(Competencia, p.competencia_id) for p in profs) if c.publicavel]
    if ctx.pode("RH_PDI", "ver_todos"):
        d["pdis"] = [{"id": p.id, "numero": p.numero, "competencia": db.get(Competencia, p.competencia_id).nome, "status": p.status}
                     for p in db.scalars(select(PlanoDesenvolvimento).where(PlanoDesenvolvimento.funcionario_id == f.id))]
    else:
        d["blocos_ocultos"].append("PDI")
    if ctx.pode(UNI, "consultar"):
        d["trilhas"] = [{"id": m.id, "trilha": db.get(TrilhaAprendizagem, m.trilha_id).nome, "estado": m.estado}
                        for m in db.scalars(select(Matricula).where(Matricula.funcionario_id == f.id))]
        d["certificados"] = [_certificado(db, c) for c in db.scalars(select(Certificado).where(Certificado.funcionario_id == f.id))]
    else:
        d["blocos_ocultos"].append("Universidade")
    if ctx.pode(ONB, "consultar"):
        d["onboarding"] = [{"id": o.id, "status": o.status, "inicio": o.inicio}
                           for o in db.scalars(select(Onboarding).where(Onboarding.funcionario_id == f.id))]
    if ctx.pode(CAR, "consultar"):
        d["carreira"] = [_interesse(db, i) for i in db.scalars(select(InteresseCarreira).where(InteresseCarreira.funcionario_id == f.id))]
    if ctx.usuario.admin or ctx.pode(DES, "ver_todos"):
        d["desempenho"] = [{"ciclo": db.get(CicloDesempenho, p.ciclo_id).codigo, "status": p.status, "nota_final": p.nota_final}
                           for p in db.scalars(select(ParticipacaoDesempenho).where(ParticipacaoDesempenho.funcionario_id == f.id))]
    else:
        d["blocos_ocultos"].append("Desempenho")
    if ctx.pode("RH_SST", "consultar"):
        d["sst"] = {"cats": db.query(ComunicacaoAcidente).filter(ComunicacaoAcidente.funcionario_id == f.id,
                                                                  ComunicacaoAcidente.status == "EMITIDA").count(),
                    "exposicoes_vigentes": db.query(ExposicaoAgente).filter(ExposicaoAgente.funcionario_id == f.id,
                                                                             ExposicaoAgente.status == "VIGENTE").count()}
    else:
        d["blocos_ocultos"].append("SST")
    return d


@router.post("/pessoas/{funcionario_id}/vinculos", status_code=201)
def criar_vinculo(funcionario_id: int, dados: VinculoIn, ctx: Contexto = Depends(perm(P360, "alterar")),
                  db: Session = Depends(get_db)):
    ps.salvar_vinculo(db, ctx, ps._funcionario(db, funcionario_id, ctx.filiais_ids), dados)
    db.commit()
    return pessoa_360(funcionario_id, ctx, db)


@router.post("/pessoas/{funcionario_id}/papeis", status_code=201)
def criar_papel(funcionario_id: int, dados: PapelIn, ctx: Contexto = Depends(perm(P360, "alterar")), db: Session = Depends(get_db)):
    ps.salvar_papel(db, ps._funcionario(db, funcionario_id, ctx.filiais_ids), dados)
    db.commit()
    return pessoa_360(funcionario_id, ctx, db)


@router.post("/vinculos/{id}/encerrar")
def encerrar_vinculo(id: int, dados: FimIn, ctx: Contexto = Depends(perm(P360, "alterar")), db: Session = Depends(get_db)):
    v = db.get(VinculoFuncionario, id)
    if v is None:
        raise HTTPException(404, "Vínculo não encontrado")
    ps._funcionario(db, v.funcionario_id, ctx.filiais_ids, ativo=False)
    ps.encerrar_registro(db, v, dados.fim)
    db.commit()
    return pessoa_360(v.funcionario_id, ctx, db)


@router.post("/papeis/{id}/encerrar")
def encerrar_papel(id: int, dados: FimIn, ctx: Contexto = Depends(perm(P360, "alterar")), db: Session = Depends(get_db)):
    p = db.get(PapelFuncionario, id)
    if p is None:
        raise HTTPException(404, "Papel não encontrado")
    ps._funcionario(db, p.funcionario_id, ctx.filiais_ids, ativo=False)
    ps.encerrar_registro(db, p, dados.fim)
    db.commit()
    return pessoa_360(p.funcionario_id, ctx, db)


# ==== vagas: perfil de competências e base legal ================================================

def _requisicao(db, ctx, id):
    from app.modules.folha.rh_models import RequisicaoVaga
    r = db.get(RequisicaoVaga, id)
    if r is None or r.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Vaga não encontrada")
    return r


@router.get("/vagas/{requisicao_id}/competencias")
def perfil_vaga(requisicao_id: int, ctx: Contexto = Depends(perm("RH_VAGAS", "consultar")), db: Session = Depends(get_db)):
    _requisicao(db, ctx, requisicao_id)
    return [{"competencia_id": c.competencia_id, "competencia": db.get(Competencia, c.competencia_id).nome,
             "nivel_minimo": c.nivel_minimo, "eliminatoria": c.eliminatoria}
            for c in db.scalars(select(CompetenciaVaga).where(CompetenciaVaga.requisicao_id == requisicao_id))]


@router.put("/vagas/{requisicao_id}/competencias")
def salvar_perfil_vaga(requisicao_id: int, dados: PerfilVagaIn, ctx: Contexto = Depends(perm("RH_VAGAS", "alterar")),
                       db: Session = Depends(get_db)):
    ps.salvar_competencias_vaga(db, ctx, _requisicao(db, ctx, requisicao_id), dados.itens)
    db.commit()
    return perfil_vaga(requisicao_id, ctx, db)


def _candidatura(db, ctx, id):
    from app.modules.folha.rh_models import Candidatura
    c = db.get(Candidatura, id)
    if c is None:
        raise HTTPException(404, "Candidatura não encontrada")
    _requisicao(db, ctx, c.requisicao_id)
    return c


@router.get("/candidaturas/{id}/base-legal")
def obter_base_legal(id: int, ctx: Contexto = Depends(perm("RH_RECRUTAMENTO", "consultar")), db: Session = Depends(get_db)):
    _candidatura(db, ctx, id)
    b = db.scalar(select(BaseLegalCandidato).where(BaseLegalCandidato.candidatura_id == id))
    return None if b is None else {k: getattr(b, k) for k in ("base_legal", "finalidade", "banco_talentos", "registrado_em",
                                                               "retencao_ate")} | {"registrado_por": _nome(db, b.registrado_por_id)}


@router.put("/candidaturas/{id}/base-legal")
def salvar_base_legal(id: int, dados: BaseLegalIn, ctx: Contexto = Depends(perm("RH_RECRUTAMENTO", "alterar")),
                      db: Session = Depends(get_db)):
    ps.registrar_base_legal(db, ctx, _candidatura(db, ctx, id), dados)
    db.commit()
    return obter_base_legal(id, ctx, db)
