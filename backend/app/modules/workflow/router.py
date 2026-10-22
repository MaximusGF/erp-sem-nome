from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.seguranca.service import Contexto, perm
from app.modules.workflow import service
from app.modules.workflow.models import (
    DelegacaoAprovacao, ExcecaoWorkflow, InstanciaWorkflow, NivelAlcada, ProcessoWorkflow, TarefaWorkflow,
)
from app.modules.workflow.schemas import (
    DecisaoIn, DelegacaoIn, DelegacaoOut, ExcecaoIn, ExcecaoOut, InstanciaOut, ProcessoIn, ProcessoOut, SimulacaoIn,
)

router = APIRouter(prefix="/workflow", tags=["Workflow e aprovações"])
PROC, TAR, DEL = "WKF_PROCESSOS", "WKF_TAREFAS", "WKF_DELEGACOES"


# ---- Processos e alçadas (ERP-0343, ERP-0345) ---------------------------------------

@router.get("/processos", response_model=list[ProcessoOut])
def listar_processos(ctx: Contexto = Depends(perm(PROC, "consultar")), db: Session = Depends(get_db)):
    processos = db.scalars(select(ProcessoWorkflow).order_by(ProcessoWorkflow.codigo, ProcessoWorkflow.versao)).all()
    saida = []
    for p in processos:
        dados = ProcessoOut.model_validate(p)
        # os níveis são por coligada: mostra os da coligada atual
        dados.niveis = [n for n in dados.niveis if db.get(NivelAlcada, n.id).coligada_id == ctx.coligada.id]
        saida.append(dados)
    return saida


def _aplicar_processo(db: Session, p: ProcessoWorkflow, dados: ProcessoIn, coligada_id: int) -> None:
    for campo, valor in dados.model_dump(exclude={"niveis"}).items():
        setattr(p, campo, valor)
    db.flush()
    # níveis são substituídos apenas na coligada atual; as outras coligadas mantêm os seus
    for antigo in list(p.niveis):
        if antigo.coligada_id == coligada_id:
            db.delete(antigo)
    db.flush()
    for n in dados.niveis:
        db.add(NivelAlcada(processo_id=p.id, coligada_id=coligada_id, **n.model_dump()))


@router.post("/processos", response_model=ProcessoOut, status_code=201)
def criar_processo(dados: ProcessoIn, ctx: Contexto = Depends(perm(PROC, "incluir")), db: Session = Depends(get_db)):
    if db.scalar(select(ProcessoWorkflow).where(ProcessoWorkflow.codigo == dados.codigo,
                                                ProcessoWorkflow.versao == dados.versao)):
        raise RegraNegocio(f"Processo {dados.codigo} versão {dados.versao} já existe — crie uma nova versão")
    p = ProcessoWorkflow(codigo=dados.codigo, versao=dados.versao, descricao=dados.descricao,
                         entidade=dados.entidade)
    db.add(p)
    db.flush()
    _aplicar_processo(db, p, dados, ctx.coligada.id)
    db.commit()
    db.refresh(p)
    return ProcessoOut.model_validate(p)


@router.put("/processos/{id}", response_model=ProcessoOut)
def atualizar_processo(id: int, dados: ProcessoIn, ctx: Contexto = Depends(perm(PROC, "alterar")),
                       db: Session = Depends(get_db)):
    p = db.get(ProcessoWorkflow, id)
    if p is None:
        raise HTTPException(404, "Processo não encontrado")
    if p.codigo != dados.codigo or p.versao != dados.versao:
        if db.scalar(select(ProcessoWorkflow).where(ProcessoWorkflow.codigo == dados.codigo,
                                                    ProcessoWorkflow.versao == dados.versao,
                                                    ProcessoWorkflow.id != id)):
            raise RegraNegocio("Já existe um processo com esse código e versão")
    _aplicar_processo(db, p, dados, ctx.coligada.id)
    db.commit()
    db.refresh(p)
    return ProcessoOut.model_validate(p)


@router.delete("/processos/{id}", status_code=204)
def excluir_processo(id: int, ctx: Contexto = Depends(perm(PROC, "excluir")), db: Session = Depends(get_db)):
    p = db.get(ProcessoWorkflow, id)
    if p is None:
        raise HTTPException(404, "Processo não encontrado")
    if db.scalar(select(InstanciaWorkflow).where(InstanciaWorkflow.processo_id == id)):
        raise RegraNegocio("Processo com instâncias registradas: inative-o em vez de excluir")
    db.delete(p)
    db.commit()


@router.post("/simular")
def simular(dados: SimulacaoIn, ctx: Contexto = Depends(perm(PROC, "consultar")), db: Session = Depends(get_db)):
    """ERP-0354: quais alçadas um documento acionaria, sem criar nada."""
    return service.simular(db, dados.codigo_processo, ctx.coligada.id, dados.valor, dados.centro_custo_id,
                           dados.natureza_id)


# ---- Instâncias e tarefas (ERP-0346, ERP-0347, ERP-0351, ERP-0353) ------------------

@router.get("/tarefas")
def minhas_tarefas(todas: bool = False, ctx: Contexto = Depends(perm(TAR, "consultar")),
                   db: Session = Depends(get_db)):
    """Central de tarefas: o que depende de mim, com prazo e marcação de vencida/delegada."""
    return service.minhas_tarefas(db, ctx.usuario, ctx.coligada.id, somente_pendentes=not todas)


@router.get("/instancias", response_model=list[InstanciaOut])
def listar_instancias(estado: str | None = None, documento_tipo: str | None = None,
                      documento_id: int | None = None, limit: int = Query(200, le=2000),
                      ctx: Contexto = Depends(perm(TAR, "consultar")), db: Session = Depends(get_db)):
    stmt = select(InstanciaWorkflow).where(InstanciaWorkflow.coligada_id == ctx.coligada.id)
    if estado:
        stmt = stmt.where(InstanciaWorkflow.estado == estado)
    if documento_tipo:
        stmt = stmt.where(InstanciaWorkflow.documento_tipo == documento_tipo)
    if documento_id:
        stmt = stmt.where(InstanciaWorkflow.documento_id == documento_id)
    return db.scalars(stmt.order_by(InstanciaWorkflow.id.desc()).limit(limit)).all()


@router.get("/instancias/{id}", response_model=InstanciaOut)
def obter_instancia(id: int, ctx: Contexto = Depends(perm(TAR, "consultar")), db: Session = Depends(get_db)):
    inst = db.get(InstanciaWorkflow, id)
    if inst is None or inst.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Instância não encontrada")
    return inst


@router.post("/tarefas/{id}/decidir", response_model=InstanciaOut)
def decidir(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(TAR, "aprovar")),
            db: Session = Depends(get_db)):
    tarefa = db.get(TarefaWorkflow, id)
    if tarefa is None:
        raise HTTPException(404, "Tarefa não encontrada")
    inst = db.get(InstanciaWorkflow, tarefa.instancia_id)
    if inst is None or inst.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Tarefa não encontrada nesta coligada")
    service.decidir(db, tarefa, dados.decisao, ctx.usuario, dados.comentario)
    db.commit()
    db.refresh(inst)
    return inst


@router.post("/escalonar")
def escalonar(ctx: Contexto = Depends(perm(TAR, "escalonar")), db: Session = Depends(get_db)):
    """ERP-0352: passa ao nível seguinte as etapas com prazo vencido."""
    resultado = service.escalonar_vencidas(db, ctx.coligada.id, ctx.usuario.id)
    db.commit()
    return {"processadas": len(resultado), "itens": resultado}


# ---- Delegação (ERP-0348) ----------------------------------------------------------

@router.get("/delegacoes", response_model=list[DelegacaoOut])
def listar_delegacoes(ctx: Contexto = Depends(perm(DEL, "consultar")), db: Session = Depends(get_db)):
    return db.scalars(select(DelegacaoAprovacao).where(DelegacaoAprovacao.coligada_id == ctx.coligada.id)
                      .order_by(DelegacaoAprovacao.id.desc())).all()


@router.post("/delegacoes", response_model=DelegacaoOut, status_code=201)
def criar_delegacao(dados: DelegacaoIn, ctx: Contexto = Depends(perm(DEL, "incluir")),
                    db: Session = Depends(get_db)):
    d = DelegacaoAprovacao(coligada_id=ctx.coligada.id, **dados.model_dump())
    db.add(d)
    db.commit()
    db.refresh(d)
    return d


@router.put("/delegacoes/{id}", response_model=DelegacaoOut)
def atualizar_delegacao(id: int, dados: DelegacaoIn, ctx: Contexto = Depends(perm(DEL, "alterar")),
                        db: Session = Depends(get_db)):
    d = db.get(DelegacaoAprovacao, id)
    if d is None or d.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Delegação não encontrada")
    for campo, valor in dados.model_dump().items():
        setattr(d, campo, valor)
    db.commit()
    db.refresh(d)
    return d


@router.delete("/delegacoes/{id}", status_code=204)
def excluir_delegacao(id: int, ctx: Contexto = Depends(perm(DEL, "excluir")), db: Session = Depends(get_db)):
    d = db.get(DelegacaoAprovacao, id)
    if d is None or d.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Delegação não encontrada")
    db.delete(d)
    db.commit()


# ---- Exceções / overrides (ERP-0350) -----------------------------------------------

@router.get("/excecoes", response_model=list[ExcecaoOut])
def listar_excecoes(ctx: Contexto = Depends(perm(PROC, "consultar")), db: Session = Depends(get_db)):
    return db.scalars(select(ExcecaoWorkflow).where(ExcecaoWorkflow.coligada_id == ctx.coligada.id)
                      .order_by(ExcecaoWorkflow.id.desc())).all()


@router.post("/excecoes", response_model=ExcecaoOut, status_code=201)
def criar_excecao(dados: ExcecaoIn, ctx: Contexto = Depends(perm(PROC, "alterar")),
                  db: Session = Depends(get_db)):
    """Autoriza o furo de uma regra, com prazo e evidência. Quem autoriza fica registrado."""
    if dados.validade < date.today():
        raise RegraNegocio("Validade da exceção já passou")
    e = ExcecaoWorkflow(coligada_id=ctx.coligada.id, solicitante_id=ctx.usuario.id, aprovador_id=ctx.usuario.id,
                        **dados.model_dump())
    db.add(e)
    db.commit()
    db.refresh(e)
    return e


@router.post("/excecoes/{id}/revogar", response_model=ExcecaoOut)
def revogar_excecao(id: int, ctx: Contexto = Depends(perm(PROC, "alterar")), db: Session = Depends(get_db)):
    e = db.get(ExcecaoWorkflow, id)
    if e is None or e.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Exceção não encontrada")
    e.revogada = True
    db.commit()
    db.refresh(e)
    return e


@router.get("/painel")
def painel(ctx: Contexto = Depends(perm(TAR, "consultar")), db: Session = Depends(get_db)):
    """Indicadores da central de tarefas: pendentes, vencidas e instâncias por estado."""
    tarefas = service.minhas_tarefas(db, ctx.usuario, ctx.coligada.id)
    por_estado: dict[str, int] = {}
    for inst in db.scalars(select(InstanciaWorkflow).where(InstanciaWorkflow.coligada_id == ctx.coligada.id)):
        por_estado[inst.estado] = por_estado.get(inst.estado, 0) + 1
    return {
        "minhas_pendentes": len(tarefas),
        "vencidas": sum(1 for t in tarefas if t["vencida"]),
        "delegadas": sum(1 for t in tarefas if t["delegada"]),
        "instancias_por_estado": por_estado,
        "agora": datetime.now(),
    }
