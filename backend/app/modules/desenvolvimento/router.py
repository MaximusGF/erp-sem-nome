"""Rotas do desenvolvimento de pessoas (/api/desenvolvimento): competências, proficiência, PDI e requisitos (F01)."""
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.core.models import Usuario
from app.modules.desenvolvimento import service as svc
from app.modules.desenvolvimento.models import (
    CicloDesenvolvimento, Competencia, CompetenciaCargo, DocumentoPDI, EscalaProficiencia, EventoPDI,
    PlanoDesenvolvimento, Proficiencia, RequisitoCompetencia,
)
from app.modules.desenvolvimento.schemas import (
    AvaliacaoIn, CheckinIn, CicloIn, CompetenciaIn, ConcluirAcaoIn, CorrigirEvidenciaIn, EscalaIn, LotePDIIn, MeuPDIIn, MotivoIn,
    PactoIn, PDIIn, PerfilCargoIn, ProficienciaIn, ReplanejarIn, RequisitoIn, StatusIn, VersaoIn,
)
from app.modules.folha.models import Cargo, Departamento, Funcionario
from app.modules.seguranca.service import Contexto, get_ctx, perm

router = APIRouter(prefix="/desenvolvimento", tags=["RH — Competências e PDI"])

COMP, PROF, PDI, REQ = "RH_COMPETENCIAS", "RH_PROFICIENCIAS", "RH_PDI", "PRJ_REQUISITOS_COMPETENCIA"


def _nome(db: Session, usuario_id: int | None) -> str | None:
    u = db.get(Usuario, usuario_id) if usuario_id else None
    return u.nome if u else None


def _get(db: Session, modelo, id: int, nome: str, coligada_id: int):
    x = db.get(modelo, id)
    if x is None or getattr(x, "coligada_id", coligada_id) != coligada_id:
        raise HTTPException(404, f"{nome} não encontrado(a)")
    return x


# ---- escalas -----------------------------------------------------------------------------------

def _escala(e: EscalaProficiencia) -> dict:
    return {"id": e.id, "codigo": e.codigo, "nome": e.nome, "versao": e.versao, "status": e.status,
            "vigencia_inicio": e.vigencia_inicio,
            "niveis": [{"nivel": n.nivel, "nome": n.nome, "descricao": n.descricao} for n in e.niveis]}


@router.get("/escalas")
def listar_escalas(ctx: Contexto = Depends(perm(COMP, "consultar")), db: Session = Depends(get_db)):
    return [_escala(e) for e in db.scalars(select(EscalaProficiencia).where(
        EscalaProficiencia.coligada_id == ctx.coligada.id).order_by(EscalaProficiencia.codigo,
                                                                    EscalaProficiencia.versao.desc()))]


@router.post("/escalas", status_code=201)
def criar_escala(dados: EscalaIn, ctx: Contexto = Depends(perm(COMP, "incluir")), db: Session = Depends(get_db)):
    e = svc.criar_escala(db, ctx.coligada.id, dados.codigo, dados.nome, dados.niveis)
    db.commit()
    return _escala(e)


@router.delete("/escalas/{id}")
def descartar_escala(id: int, ctx: Contexto = Depends(perm(COMP, "alterar")), db: Session = Depends(get_db)):
    """Só o rascunho (nunca usado em avaliação) pode ser descartado; versão publicada fica para sempre."""
    e = _get(db, EscalaProficiencia, id, "Escala", ctx.coligada.id)
    if e.status != "RASCUNHO":
        raise HTTPException(422, "Escala publicada não é excluída: publique uma nova versão")
    db.delete(e)
    db.commit()
    return {"ok": True}


@router.post("/escalas/{id}/publicar")
def publicar_escala(id: int, ctx: Contexto = Depends(perm(COMP, "publicar")), db: Session = Depends(get_db)):
    e = svc.publicar_escala(db, _get(db, EscalaProficiencia, id, "Escala", ctx.coligada.id))
    db.commit()
    return _escala(e)


# ---- competências ------------------------------------------------------------------------------

def _competencia(c: Competencia) -> dict:
    return {"id": c.id, "codigo": c.codigo, "nome": c.nome, "categoria": c.categoria, "descricao": c.descricao,
            "escala_codigo": c.escala_codigo, "publicavel": c.publicavel, "validade_meses": c.validade_meses,
            "status": c.status, "versao": c.versao,
            "indicadores": [{"nivel": i.nivel, "comportamento": i.comportamento} for i in c.indicadores]}


@router.get("/competencias")
def listar_competencias(status: str | None = None, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """Catálogo é público dentro da empresa (gestor, colaborador e projetos usam os nomes)."""
    stmt = select(Competencia).where(Competencia.coligada_id == ctx.coligada.id).order_by(Competencia.nome)
    if status:
        stmt = stmt.where(Competencia.status == status)
    return [_competencia(c) for c in db.scalars(stmt)]


@router.post("/competencias", status_code=201)
def criar_competencia(dados: CompetenciaIn, ctx: Contexto = Depends(perm(COMP, "incluir")),
                      db: Session = Depends(get_db)):
    c = svc.salvar_competencia(db, ctx.coligada.id, dados)
    db.commit()
    return _competencia(c)


@router.put("/competencias/{id}")
def alterar_competencia(id: int, dados: CompetenciaIn, ctx: Contexto = Depends(perm(COMP, "alterar")),
                        db: Session = Depends(get_db)):
    c = svc.salvar_competencia(db, ctx.coligada.id, dados, _get(db, Competencia, id, "Competência", ctx.coligada.id))
    db.commit()
    return _competencia(c)


@router.post("/competencias/{id}/status")
def status_competencia(id: int, dados: StatusIn, ctx: Contexto = Depends(perm(COMP, "alterar")),
                       db: Session = Depends(get_db)):
    c = svc.mudar_status_competencia(db, _get(db, Competencia, id, "Competência", ctx.coligada.id), dados.ativa,
                                     dados.versao)
    db.commit()
    return _competencia(c)


@router.get("/cargos/{cargo_id}/competencias")
def perfil_cargo(cargo_id: int, ctx: Contexto = Depends(perm(COMP, "consultar")), db: Session = Depends(get_db)):
    if db.get(Cargo, cargo_id) is None:
        raise HTTPException(404, "Cargo não encontrado")
    return [{"competencia_id": p.competencia_id, "competencia": db.get(Competencia, p.competencia_id).nome,
             "nivel_esperado": p.nivel_esperado}
            for p in db.scalars(select(CompetenciaCargo).where(CompetenciaCargo.cargo_id == cargo_id))]


@router.put("/cargos/{cargo_id}/competencias")
def salvar_perfil_cargo(cargo_id: int, dados: PerfilCargoIn, ctx: Contexto = Depends(perm(COMP, "alterar")),
                        db: Session = Depends(get_db)):
    if db.get(Cargo, cargo_id) is None:
        raise HTTPException(404, "Cargo não encontrado")
    svc.salvar_perfil_cargo(db, ctx.coligada.id, cargo_id, dados.itens)
    db.commit()
    return perfil_cargo(cargo_id, ctx, db)


# ---- proficiência ------------------------------------------------------------------------------

def _proficiencia(db: Session, p: Proficiencia) -> dict:
    escala = db.get(EscalaProficiencia, p.escala_id)
    f = db.get(Funcionario, p.funcionario_id)
    return {"id": p.id, "funcionario_id": p.funcionario_id, "funcionario": f.nome if f else None,
            "competencia_id": p.competencia_id, "competencia": db.get(Competencia, p.competencia_id).nome,
            "nivel": p.nivel, "escala": f"{escala.codigo} v{escala.versao}", "origem": p.origem,
            "origem_id": p.origem_id, "metodo": p.metodo, "avaliador": _nome(db, p.avaliador_id),
            "evidencias": p.evidencias, "validada_em": p.validada_em, "validade": p.validade, "status": p.status,
            "motivo_revogacao": p.motivo_revogacao}


@router.get("/proficiencias")
def listar_proficiencias(funcionario_id: int | None = None, competencia_id: int | None = None,
                         historico: bool = False, ctx: Contexto = Depends(perm(PROF, "consultar")),
                         db: Session = Depends(get_db)):
    stmt = (select(Proficiencia).join(Funcionario, Funcionario.id == Proficiencia.funcionario_id)
            .where(Funcionario.filial_id.in_(ctx.filiais_ids)).order_by(Proficiencia.validada_em.desc()))
    if funcionario_id:
        stmt = stmt.where(Proficiencia.funcionario_id == funcionario_id)
    if competencia_id:
        stmt = stmt.where(Proficiencia.competencia_id == competencia_id)
    if not historico:
        stmt = stmt.where(Proficiencia.status == "VALIDA")
    return [_proficiencia(db, p) for p in db.scalars(stmt.limit(500))]


@router.post("/proficiencias", status_code=201)
def registrar_proficiencia(dados: ProficienciaIn, ctx: Contexto = Depends(perm(PROF, "incluir")),
                           db: Session = Depends(get_db)):
    """Comprovação fora do PDI (nível inicial, certificação externa, avaliação de desempenho), com evidência."""
    from app.modules.folha.rh_comum import funcionario_do_escopo
    f = funcionario_do_escopo(db, dados.funcionario_id, ctx, ativo=True)
    c = _get(db, Competencia, dados.competencia_id, "Competência", ctx.coligada.id)
    p = svc.gravar_proficiencia(db, f, c, dados.nivel, dados.origem, None, dados.metodo, ctx.usuario.id,
                                dados.evidencias, dados.data)
    db.commit()
    return _proficiencia(db, p)


@router.post("/proficiencias/{id}/revogar")
def revogar_proficiencia(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(PROF, "revogar")),
                         db: Session = Depends(get_db)):
    p = db.get(Proficiencia, id)
    f = db.get(Funcionario, p.funcionario_id) if p else None
    if f is None or f.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Proficiência não encontrada")
    svc.revogar_proficiencia(db, p, dados.motivo)
    db.commit()
    return _proficiencia(db, p)


@router.get("/minhas-competencias")
def minhas_competencias(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """Portal do colaborador: as próprias competências comprovadas e PDIs."""
    from app.modules.folha.models import IdentidadeFuncionario
    fid = db.scalar(select(IdentidadeFuncionario.funcionario_id).where(
        IdentidadeFuncionario.usuario_id == ctx.usuario.id, IdentidadeFuncionario.status == "VINCULADA"))
    if fid is None:
        return {"vinculado": False, "proficiencias": [], "pdis": []}
    profs = db.scalars(select(Proficiencia).where(Proficiencia.funcionario_id == fid, Proficiencia.status == "VALIDA"))
    pdis = db.scalars(select(PlanoDesenvolvimento).where(PlanoDesenvolvimento.funcionario_id == fid)
                      .order_by(PlanoDesenvolvimento.id.desc()))
    return {"vinculado": True, "proficiencias": [_proficiencia(db, p) for p in profs],
            "pdis": [_resumo(db, p) for p in pdis]}


# ---- ciclos ------------------------------------------------------------------------------------

def _ciclo(c: CicloDesenvolvimento) -> dict:
    return {"id": c.id, "codigo": c.codigo, "nome": c.nome, "inicio": c.inicio, "fim": c.fim, "status": c.status}


@router.get("/ciclos")
def listar_ciclos(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return [_ciclo(c) for c in db.scalars(select(CicloDesenvolvimento).where(
        CicloDesenvolvimento.coligada_id == ctx.coligada.id).order_by(CicloDesenvolvimento.inicio.desc()))]


@router.post("/ciclos", status_code=201)
def criar_ciclo(dados: CicloIn, ctx: Contexto = Depends(perm(PDI, "incluir")), db: Session = Depends(get_db)):
    c = svc.salvar_ciclo(db, ctx.coligada.id, dados)
    db.commit()
    return _ciclo(c)


@router.post("/ciclos/{id}/encerrar")
def encerrar_ciclo(id: int, ctx: Contexto = Depends(perm(PDI, "alterar")), db: Session = Depends(get_db)):
    c = svc.encerrar_ciclo(db, _get(db, CicloDesenvolvimento, id, "Ciclo", ctx.coligada.id))
    db.commit()
    return _ciclo(c)


# ---- PDI ---------------------------------------------------------------------------------------

def _resumo(db: Session, p: PlanoDesenvolvimento) -> dict:
    f = db.get(Funcionario, p.funcionario_id)
    c = db.get(Competencia, p.competencia_id)
    ciclo = db.get(CicloDesenvolvimento, p.ciclo_id)
    concluidas = sum(1 for a in p.acoes if a.status == "CONCLUIDA")
    return {"id": p.id, "numero": p.numero, "status": p.status, "revisao": p.revisao, "versao": p.versao,
            "funcionario_id": p.funcionario_id, "funcionario": f.nome if f else None,
            "gestor_id": p.gestor_id, "gestor": _nome(db, p.gestor_id), "ciclo_id": p.ciclo_id,
            "ciclo": ciclo.codigo if ciclo else None, "competencia_id": p.competencia_id,
            "competencia": c.nome if c else None, "nivel_atual": p.nivel_atual, "nivel_alvo": p.nivel_alvo,
            "inicio": p.inicio, "fim": p.fim, "acoes": len(p.acoes), "acoes_concluidas": concluidas, "origem": p.origem,
            "atrasado": p.status not in svc.FINAIS and p.fim < svc.date.today()}


def _detalhe(db: Session, ctx, p: PlanoDesenvolvimento, papeis: set[str]) -> dict:
    ve_avaliacao = bool(papeis & {"RH", "GESTOR", "COLABORADOR", "AVALIADOR"})
    docs = db.scalars(select(DocumentoPDI).where(DocumentoPDI.pdi_id == p.id).order_by(DocumentoPDI.id))
    eventos = db.scalars(select(EventoPDI).where(EventoPDI.pdi_id == p.id).order_by(EventoPDI.id))
    return {
        **_resumo(db, p), "papeis": sorted(papeis), "objetivo": p.objetivo, "indicador": p.indicador,
        "avaliacao_origem_id": p.avaliacao_origem_id, "requisito_id": p.requisito_id, "motivo": p.motivo,
        "pactuado_em": p.pactuado_em, "pacto_gestor": _nome(db, p.pacto_gestor_id),
        "pacto_colaborador_em": p.pacto_colaborador_em, "replanejado_de_id": p.replanejado_de_id,
        "colaborador_tem_acesso": svc.usuario_do_funcionario(db, p.funcionario_id) is not None,
        "concluido_em": p.concluido_em,
        "acoes_lista": [{"id": a.id, "tipo": a.tipo, "descricao": a.descricao, "responsavel_id": a.responsavel_id,
                         "responsavel": _nome(db, a.responsavel_id), "prazo": a.prazo, "treinamento_id": a.treinamento_id,
                         "obrigatoria": a.obrigatoria, "status": a.status, "conclusao": a.conclusao,
                         "evidencia": a.evidencia, "historico": a.historico} for a in p.acoes],
        "checkins": [{"id": c.id, "data": c.data, "participantes": c.participantes, "feedback": c.feedback,
                      "proximos_passos": c.proximos_passos, "autor": _nome(db, c.autor_id)} for c in p.checkins],
        "avaliacoes": [{"id": a.id, "metodo": a.metodo, "avaliador": _nome(db, a.avaliador_id),
                        "nivel_observado": a.nivel_observado, "resultado": a.resultado, "evidencias": a.evidencias,
                        "data": a.data} for a in p.avaliacoes] if ve_avaliacao else [],
        "documentos": [{"id": d.id, "acao_id": d.acao_id, "nome": d.nome, "tamanho": d.tamanho, "sha256": d.sha256,
                        "enviado_por": _nome(db, d.enviado_por_id), "enviado_em": d.enviado_em} for d in docs],
        "eventos": [{"data": e.data, "usuario": _nome(db, e.usuario_id), "acao": e.acao, "de": e.de_status,
                     "para": e.para_status, "detalhe": e.detalhe} for e in eventos],
        "pode_avaliar": p.status == svc.EM_REVISAO and ctx.pode(PDI, "avaliar") and "COLABORADOR" not in papeis,
    }


@router.get("/pdis")
def listar_pdis(status: str | None = None, ciclo_id: int | None = None, funcionario_id: int | None = None,
                escopo: str = Query("meus", pattern="^(meus|todos)$"), ctx: Contexto = Depends(get_ctx),
                db: Session = Depends(get_db)):
    """'todos' exige ver_todos (RH). 'meus': em que sou gestor, colaborador ou responsável por ação."""
    from app.modules.desenvolvimento.models import AcaoPDI
    from app.modules.folha.models import IdentidadeFuncionario
    stmt = select(PlanoDesenvolvimento).where(PlanoDesenvolvimento.coligada_id == ctx.coligada.id)
    if escopo == "todos":
        ctx.exigir(PDI, "ver_todos")
        stmt = stmt.where(PlanoDesenvolvimento.filial_id.in_(ctx.filiais_ids))
    else:
        fid = db.scalar(select(IdentidadeFuncionario.funcionario_id).where(
            IdentidadeFuncionario.usuario_id == ctx.usuario.id, IdentidadeFuncionario.status == "VINCULADA"))
        acoes = select(AcaoPDI.pdi_id).where(AcaoPDI.responsavel_id == ctx.usuario.id)
        stmt = stmt.where(or_(PlanoDesenvolvimento.gestor_id == ctx.usuario.id,
                              PlanoDesenvolvimento.funcionario_id == (fid or 0),
                              PlanoDesenvolvimento.id.in_(acoes)))
    if status:
        stmt = stmt.where(PlanoDesenvolvimento.status == status)
    if ciclo_id:
        stmt = stmt.where(PlanoDesenvolvimento.ciclo_id == ciclo_id)
    if funcionario_id:
        stmt = stmt.where(PlanoDesenvolvimento.funcionario_id == funcionario_id)
    return [_resumo(db, p) for p in db.scalars(stmt.order_by(PlanoDesenvolvimento.id.desc()).limit(500))]


@router.get("/aguardando-avaliacao")
def aguardando_avaliacao(ctx: Contexto = Depends(perm(PDI, "avaliar")), db: Session = Depends(get_db)):
    return [_resumo(db, p) for p in db.scalars(select(PlanoDesenvolvimento).where(
        PlanoDesenvolvimento.coligada_id == ctx.coligada.id, PlanoDesenvolvimento.status == svc.EM_REVISAO,
        PlanoDesenvolvimento.filial_id.in_(ctx.filiais_ids)).order_by(PlanoDesenvolvimento.id))]


@router.post("/pdis", status_code=201)
def criar_pdi(dados: PDIIn, ctx: Contexto = Depends(perm(PDI, "incluir")), db: Session = Depends(get_db)):
    p = svc.criar_pdi(db, ctx, dados)
    db.commit()
    return _detalhe(db, ctx, p, svc.papeis_no_pdi(db, ctx, p))


@router.get("/gestor-sugerido")
def gestor_sugerido(funcionario_id: int, ctx: Contexto = Depends(perm(PDI, "incluir")), db: Session = Depends(get_db)):
    """Chefe da área do funcionário no organograma (o substituto quando o chefe falta)."""
    return svc.gestor_sugerido(db, ctx.coligada.id, funcionario_id)


@router.get("/meu-pdi/opcoes")
def opcoes_meu_pdi(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return svc.opcoes_meu_pdi(db, ctx)


@router.post("/meu-pdi", status_code=201)
def propor_meu_pdi(dados: MeuPDIIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """O próprio colaborador monta a proposta; o gestor da área revisa e pactua."""
    p = svc.criar_meu_pdi(db, ctx, dados)
    db.commit()
    return _detalhe(db, ctx, p, svc.papeis_no_pdi(db, ctx, p))


@router.post("/pdis/lote", status_code=201)
def gerar_lote(dados: LotePDIIn, ctx: Contexto = Depends(perm(PDI, "incluir")), db: Session = Depends(get_db)):
    """RH: um PDI em rascunho por pessoa do departamento (ou da lista), com o gestor do organograma."""
    ctx.exigir(PDI, "ver_todos")
    resultado = svc.gerar_lote(db, ctx, dados)
    db.commit()
    return resultado


@router.get("/pdis/{id}")
def obter_pdi(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    p, papeis = svc.pdi_visivel(db, ctx, id)
    return _detalhe(db, ctx, p, papeis)


@router.put("/pdis/{id}")
def alterar_pdi(id: int, dados: PDIIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    p, papeis = svc.pdi_visivel(db, ctx, id)
    proposta_propria = ("COLABORADOR" in papeis and p.origem == "COLABORADOR" and p.status == svc.RASCUNHO)
    if not ("GESTOR" in papeis or ctx.pode(PDI, "alterar") or proposta_propria):
        raise HTTPException(403, "Só o gestor do PDI ou o RH alteram o plano (o colaborador ajusta a própria proposta em rascunho)")
    if proposta_propria and "GESTOR" not in papeis and not ctx.pode(PDI, "alterar"):
        dados.gestor_id = p.gestor_id  # o colaborador não escolhe o próprio gestor
    svc.atualizar_pdi(db, ctx, p, dados)
    db.commit()
    return _detalhe(db, ctx, p, svc.papeis_no_pdi(db, ctx, p))


def _comando(id: int, ctx, db, papeis_aceitos: tuple[str, ...], fn, mensagem: str):
    p, papeis = svc.pdi_visivel(db, ctx, id)
    if papeis_aceitos and not papeis.intersection(papeis_aceitos):
        raise HTTPException(403, mensagem)
    fn(p, papeis)
    db.commit()
    db.refresh(p)
    return _detalhe(db, ctx, p, svc.papeis_no_pdi(db, ctx, p))


@router.post("/pdis/{id}/propor")
def propor(id: int, dados: VersaoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _comando(id, ctx, db, ("RH", "GESTOR", "COLABORADOR"),
                    lambda p, _: svc.propor(db, ctx, p, dados.versao), "Só o gestor, o colaborador ou o RH propõem")


@router.post("/pdis/{id}/devolver-proposta")
def devolver_proposta(id: int, dados: MotivoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _comando(id, ctx, db, ("RH", "GESTOR"),
                    lambda p, _: svc.devolver_proposta(db, ctx, p, dados.versao, dados.motivo),
                    "Só o gestor do PDI ou o RH devolvem a proposta")


@router.post("/pdis/{id}/pactuar")
def pactuar(id: int, dados: PactoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _comando(id, ctx, db, ("RH", "GESTOR", "COLABORADOR"),
                    lambda p, papeis: svc.pactuar(db, ctx, p, papeis, dados.versao, dados.justificativa),
                    "Só o gestor, o colaborador ou o RH registram o pacto")


@router.post("/pdis/{id}/reabrir-pacto")
def reabrir_pacto(id: int, dados: MotivoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _comando(id, ctx, db, ("RH", "GESTOR"), lambda p, _: svc.reabrir_pacto(db, ctx, p, dados.versao, dados.motivo),
                    "Só o gestor ou o RH reabrem o pacto")


@router.post("/pdis/{id}/iniciar")
def iniciar(id: int, dados: VersaoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _comando(id, ctx, db, ("RH", "GESTOR"), lambda p, _: svc.iniciar(db, ctx, p, dados.versao),
                    "Só o gestor ou o RH iniciam o PDI")


@router.post("/pdis/{id}/suspender")
def suspender(id: int, dados: MotivoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _comando(id, ctx, db, ("RH", "GESTOR"), lambda p, _: svc.suspender(db, ctx, p, dados.versao, dados.motivo),
                    "Só o gestor ou o RH suspendem o PDI")


@router.post("/pdis/{id}/retomar")
def retomar(id: int, dados: VersaoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _comando(id, ctx, db, ("RH", "GESTOR"), lambda p, _: svc.retomar(db, ctx, p, dados.versao),
                    "Só o gestor ou o RH retomam o PDI")


@router.post("/pdis/{id}/cancelar")
def cancelar(id: int, dados: MotivoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    def fn(p, papeis):
        if "GESTOR" not in papeis and not ctx.pode(PDI, "cancelar"):
            raise HTTPException(403, "Só o gestor do PDI ou o RH com permissão de cancelar")
        svc.cancelar(db, ctx, p, dados.versao, dados.motivo)
    return _comando(id, ctx, db, (), fn, "")


@router.post("/pdis/{id}/acoes/{acao_id}/concluir")
def concluir_acao(id: int, acao_id: int, dados: ConcluirAcaoIn, ctx: Contexto = Depends(get_ctx),
                  db: Session = Depends(get_db)):
    return _comando(id, ctx, db, (), lambda p, papeis: svc.concluir_acao(db, ctx, p, papeis, acao_id, dados), "")


@router.post("/pdis/{id}/acoes/{acao_id}/corrigir")
def corrigir_evidencia(id: int, acao_id: int, dados: CorrigirEvidenciaIn, ctx: Contexto = Depends(get_ctx),
                       db: Session = Depends(get_db)):
    return _comando(id, ctx, db, (), lambda p, papeis: svc.corrigir_evidencia(db, ctx, p, papeis, acao_id, dados), "")


@router.post("/pdis/{id}/acoes/{acao_id}/cancelar")
def cancelar_acao(id: int, acao_id: int, dados: MotivoIn, ctx: Contexto = Depends(get_ctx),
                  db: Session = Depends(get_db)):
    return _comando(id, ctx, db, (), lambda p, papeis: svc.cancelar_acao(db, ctx, p, papeis, acao_id, dados.versao,
                                                                          dados.motivo), "")


@router.post("/pdis/{id}/checkins", status_code=201)
def checkin(id: int, dados: CheckinIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _comando(id, ctx, db, (), lambda p, papeis: svc.checkin(db, ctx, p, papeis, dados), "")


@router.post("/pdis/{id}/documentos", status_code=201)
async def anexar(id: int, arquivo: UploadFile = File(...), acao_id: int | None = Form(None),
                 ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    p, papeis = svc.pdi_visivel(db, ctx, id)
    try:
        conteudo = await arquivo.read(svc.LIMITE_ARQUIVO + 1)
        svc.anexar(db, ctx, p, papeis, arquivo.filename or "arquivo", arquivo.content_type or "", conteudo, acao_id)
    finally:
        await arquivo.close()
    db.commit()
    return _detalhe(db, ctx, p, papeis)


@router.get("/documentos/{id}/arquivo")
def baixar(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    d = db.get(DocumentoPDI, id)
    if d is None:
        raise HTTPException(404, "Documento não encontrado")
    svc.pdi_visivel(db, ctx, d.pdi_id)
    return Response(d.conteudo, media_type=d.tipo_mime, headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(d.nome)}", "X-Content-Type-Options": "nosniff"})


@router.post("/pdis/{id}/solicitar-avaliacao")
def solicitar_avaliacao(id: int, dados: VersaoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _comando(id, ctx, db, (), lambda p, papeis: svc.solicitar_avaliacao(db, ctx, p, papeis, dados.versao), "")


@router.post("/pdis/{id}/devolver")
def devolver(id: int, dados: MotivoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _comando(id, ctx, db, ("RH", "GESTOR", "AVALIADOR"),
                    lambda p, _: svc.devolver(db, ctx, p, dados.versao, dados.motivo),
                    "Só o gestor, o RH ou o avaliador devolvem")


@router.post("/pdis/{id}/avaliar")
def avaliar(id: int, dados: AvaliacaoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _comando(id, ctx, db, (), lambda p, _: svc.avaliar(db, ctx, p, dados), "")


@router.post("/pdis/{id}/replanejar", status_code=201)
def replanejar(id: int, dados: ReplanejarIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    p, papeis = svc.pdi_visivel(db, ctx, id)
    novo = svc.replanejar(db, ctx, p, papeis, dados)
    db.commit()
    return _detalhe(db, ctx, novo, svc.papeis_no_pdi(db, ctx, novo))


# ---- painel, lacunas e referências -------------------------------------------------------------

@router.get("/painel")
def painel(ctx: Contexto = Depends(perm(PDI, "ver_todos")), db: Session = Depends(get_db)):
    return svc.painel(db, ctx.coligada.id, ctx.filiais_ids)


@router.get("/lacunas")
def lacunas(ctx: Contexto = Depends(perm(PDI, "ver_todos")), db: Session = Depends(get_db)):
    return svc.lacunas(db, ctx.coligada.id, ctx.filiais_ids)


@router.get("/referencias")
def referencias(ctx: Contexto = Depends(perm(PDI, "consultar")), db: Session = Depends(get_db)):
    from app.modules.folha.rh_models import AvaliacaoDesempenho, Treinamento
    funcs = db.scalars(select(Funcionario).where(Funcionario.filial_id.in_(ctx.filiais_ids),
                                                 Funcionario.situacao == "ATIVO").order_by(Funcionario.nome))
    usuarios = db.scalars(select(Usuario).where(Usuario.ativo.is_(True)).order_by(Usuario.nome))
    treinos = db.scalars(select(Treinamento).where(Treinamento.filial_id.in_(ctx.filiais_ids),
                                                   Treinamento.status != "CANCELADO").order_by(Treinamento.data_inicio.desc()))
    avaliacoes = db.scalars(select(AvaliacaoDesempenho).where(AvaliacaoDesempenho.filial_id.in_(ctx.filiais_ids),
                                                              AvaliacaoDesempenho.status.in_(("CONCLUIDA", "CIENTE"))))
    return {
        "funcionarios": [{"id": f.id, "nome": f.nome, "matricula": f.matricula, "cargo": f.cargo.descricao} for f in funcs],
        "usuarios": [{"id": u.id, "nome": u.nome, "email": u.email} for u in usuarios],
        "treinamentos": [{"id": t.id, "curso": t.curso, "status": t.status, "data_inicio": t.data_inicio} for t in treinos],
        "avaliacoes_desempenho": [{"id": a.id, "funcionario_id": a.funcionario_id, "ciclo": a.ciclo} for a in avaliacoes],
        "departamentos": [{"id": d.id, "descricao": d.descricao} for d in db.scalars(
            select(Departamento).order_by(Departamento.descricao))],
        "metodos": svc.METODOS, "tipos_acao": svc.TIPOS_ACAO,
    }


# ---- F01: requisitos de competência dos projetos -----------------------------------------------

def _requisito(db: Session, r: RequisitoCompetencia) -> dict:
    from app.modules.projetos.models import Projeto
    prj = db.get(Projeto, r.projeto_id)
    return {"id": r.id, "projeto_id": r.projeto_id, "projeto": f"{prj.codigo} — {prj.nome}" if prj else None,
            "competencia_id": r.competencia_id, "competencia": db.get(Competencia, r.competencia_id).nome,
            "nivel_minimo": r.nivel_minimo, "quantidade": r.quantidade, "periodo_inicio": r.periodo_inicio,
            "periodo_fim": r.periodo_fim, "solicitante": _nome(db, r.solicitante_id), "justificativa": r.justificativa,
            "status": r.status, "correlation_id": r.correlation_id}


@router.get("/requisitos")
def listar_requisitos(projeto_id: int | None = None, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    if not (ctx.pode(REQ, "consultar") or ctx.pode(PDI, "ver_todos")):
        raise HTTPException(403, "Sem permissão para requisitos de competência")
    stmt = select(RequisitoCompetencia).where(RequisitoCompetencia.coligada_id == ctx.coligada.id)
    if projeto_id:
        stmt = stmt.where(RequisitoCompetencia.projeto_id == projeto_id)
    return [_requisito(db, r) for r in db.scalars(stmt.order_by(RequisitoCompetencia.id.desc()))]


@router.post("/requisitos", status_code=201)
def criar_requisito(dados: RequisitoIn, ctx: Contexto = Depends(perm(REQ, "incluir")), db: Session = Depends(get_db)):
    r = svc.criar_requisito(db, ctx, dados)
    db.commit()
    return _requisito(db, r)


@router.get("/requisitos/{id}/elegibilidade")
def elegibilidade(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    if not (ctx.pode(REQ, "consultar") or ctx.pode(PDI, "ver_todos")):
        raise HTTPException(403, "Sem permissão para requisitos de competência")
    r = _get(db, RequisitoCompetencia, id, "Requisito", ctx.coligada.id)
    svc.atualizar_requisito(db, r)
    db.commit()
    return {**svc.elegibilidade(db, r), "status": r.status}


@router.post("/requisitos/{id}/cancelar")
def cancelar_requisito(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(REQ, "cancelar")),
                       db: Session = Depends(get_db)):
    r = svc.cancelar_requisito(db, _get(db, RequisitoCompetencia, id, "Requisito", ctx.coligada.id), dados.motivo)
    db.commit()
    return _requisito(db, r)


@router.get("/eventos")
def eventos_dominio(agregado: str = Query(..., pattern="^(hr_skill_requirement|hr_proficiency)$"), id: int = 1,
                    ctx: Contexto = Depends(perm(PDI, "ver_todos")), db: Session = Depends(get_db)):
    from app.modules.integracoes.dominio import eventos_do_agregado
    return eventos_do_agregado(db, agregado, id)
