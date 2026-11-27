import json
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.core.models import Usuario
from app.modules.seguranca.service import Contexto, get_ctx, perm
from app.modules.workflow import fluxos, formularios, notificacoes, service
from app.modules.workflow.models import (
    DelegacaoAprovacao, DocumentoFluxo, ExcecaoWorkflow, ExecucaoRotina, FormularioDinamico, InstanciaWorkflow,
    NivelAlcada, Notificacao, PreferenciaNotificacao, ProcessoWorkflow, RespostaFormulario, TarefaWorkflow,
)
from app.security import get_current_user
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


@router.get("/caixa")
def caixa_unica(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """V10-MEU-01: tarefas do workflow + pendências de ponto, PDI, chamados, políticas e NC, sem duplicar."""
    from app.modules.workflow import caixa
    return caixa.montar(db, ctx)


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
    if dados.versao_documento is not None and inst.doc_versao and dados.versao_documento != inst.doc_versao:
        raise HTTPException(409, "O documento mudou depois que você o abriu; recarregue e decida de novo")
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
    service.validar_delegacao(db, ctx, dados)
    d = DelegacaoAprovacao(coligada_id=ctx.coligada.id, criada_por_id=ctx.usuario.id, **dados.model_dump())
    # o próprio titular (ou quem aprova delegações) ativa na hora; outra pessoa só propõe
    if ctx.usuario.id == dados.usuario_origem_id or ctx.pode(DEL, "aprovar"):
        d.estado = "ATIVA" if dados.ativa else "PROPOSTA"
        d.aprovada_por_id = ctx.usuario.id if dados.ativa else None
    else:
        d.estado, d.ativa = "PROPOSTA", False
    db.add(d)
    db.commit()
    db.refresh(d)
    return d


def _delegacao(db: Session, id: int, ctx: Contexto) -> DelegacaoAprovacao:
    d = db.get(DelegacaoAprovacao, id)
    if d is None or d.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Delegação não encontrada")
    return d


@router.put("/delegacoes/{id}", response_model=DelegacaoOut)
def atualizar_delegacao(id: int, dados: DelegacaoIn, ctx: Contexto = Depends(perm(DEL, "alterar")),
                        db: Session = Depends(get_db)):
    d = _delegacao(db, id, ctx)
    if d.estado == "REVOGADA":
        raise RegraNegocio("Delegação revogada não volta: crie outra")
    service.validar_delegacao(db, ctx, dados)
    for campo, valor in dados.model_dump().items():
        setattr(d, campo, valor)
    if not (ctx.usuario.id == d.usuario_origem_id or ctx.pode(DEL, "aprovar")):
        d.estado, d.ativa, d.aprovada_por_id = "PROPOSTA", False, None  # alteração por terceiro volta para aprovação
    elif dados.ativa:
        d.estado, d.aprovada_por_id = "ATIVA", ctx.usuario.id
    else:
        d.estado = "PROPOSTA"
    db.commit()
    db.refresh(d)
    return d


@router.post("/delegacoes/{id}/aprovar", response_model=DelegacaoOut)
def aprovar_delegacao(id: int, ctx: Contexto = Depends(perm(DEL, "consultar")), db: Session = Depends(get_db)):
    d = _delegacao(db, id, ctx)
    if d.estado != "PROPOSTA":
        raise RegraNegocio("Só delegação proposta é aprovada")
    if not (ctx.usuario.id == d.usuario_origem_id or ctx.pode(DEL, "aprovar")):
        raise HTTPException(403, "Só o titular ou quem aprova delegações ativa esta delegação")
    if ctx.usuario.id == d.substituto_id or (ctx.usuario.id == d.criada_por_id and ctx.usuario.id != d.usuario_origem_id):
        raise HTTPException(403, "O substituto ou quem propôs não aprova a delegação")
    if d.fim < date.today():
        raise RegraNegocio("Período da delegação já terminou")
    d.estado, d.ativa, d.aprovada_por_id = "ATIVA", True, ctx.usuario.id
    db.commit()
    db.refresh(d)
    return d


class RevogacaoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=255)


@router.post("/delegacoes/{id}/revogar", response_model=DelegacaoOut)
def revogar_delegacao(id: int, dados: RevogacaoIn, ctx: Contexto = Depends(perm(DEL, "consultar")), db: Session = Depends(get_db)):
    d = _delegacao(db, id, ctx)
    if d.estado == "REVOGADA":
        raise RegraNegocio("Delegação já revogada")
    if not (ctx.usuario.id == d.usuario_origem_id or ctx.pode(DEL, "alterar")):
        raise HTTPException(403, "Só o titular ou quem administra delegações revoga")
    d.estado, d.ativa, d.revogada_por_id = "REVOGADA", False, ctx.usuario.id
    d.revogada_em, d.motivo_revogacao = datetime.now(), dados.motivo.strip()
    db.commit()
    db.refresh(d)
    return d


@router.delete("/delegacoes/{id}", status_code=204)
def excluir_delegacao(id: int, ctx: Contexto = Depends(perm(DEL, "excluir")), db: Session = Depends(get_db)):
    d = _delegacao(db, id, ctx)
    if d.estado != "PROPOSTA" or d.aprovada_por_id:
        raise RegraNegocio("Delegação que já vigorou não é excluída: revogue (o histórico fica)")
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


# ---- Fluxo desenhado: estados e transições (ERP-0343, editor visual) --------------------------

class EstadoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=30, pattern=r"^[A-Z0-9_]+$")
    nome: str = Field(min_length=1, max_length=80)
    tipo: Literal["INICIAL", "INTERMEDIARIO", "FINAL"] = "INTERMEDIARIO"
    responsavel_perfil_id: int | None = None
    sla_horas: int | None = Field(default=None, ge=1, le=24 * 90)
    x: int = Field(default=40, ge=0, le=4000)
    y: int = Field(default=40, ge=0, le=4000)


class TransicaoIn(BaseModel):
    origem: str = Field(min_length=1, max_length=30)
    destino: str = Field(min_length=1, max_length=30)
    acao: str = Field(min_length=1, max_length=40)
    condicao: str | None = Field(default=None, max_length=255)
    perfil_id: int | None = None
    exige_motivo: bool = False
    formulario_id: int | None = None


class DesenhoIn(BaseModel):
    estados: list[EstadoIn] = Field(min_length=2, max_length=60)
    transicoes: list[TransicaoIn] = Field(min_length=1, max_length=200)


class IniciarFluxoIn(BaseModel):
    processo_codigo: str
    documento_tipo: str = Field(min_length=1, max_length=40)
    documento_id: int
    contexto: dict = {}


class TransicionarIn(BaseModel):
    acao: str = Field(min_length=1, max_length=40)
    motivo: str | None = Field(default=None, max_length=2000)
    contexto: dict | None = None
    resposta_formulario_id: int | None = None


def _processo(db: Session, id: int) -> ProcessoWorkflow:
    p = db.get(ProcessoWorkflow, id)
    if p is None:
        raise HTTPException(404, "Processo não encontrado")
    return p


@router.get("/processos/{id}/fluxo")
def obter_fluxo(id: int, ctx: Contexto = Depends(perm(PROC, "consultar")), db: Session = Depends(get_db)):
    return fluxos.desenho(db, _processo(db, id))


@router.post("/processos/{id}/fluxo/validar")
def validar_fluxo(id: int, dados: DesenhoIn, ctx: Contexto = Depends(perm(PROC, "consultar")),
                  db: Session = Depends(get_db)):
    _processo(db, id)
    problemas = fluxos.validar_desenho([e.model_dump() for e in dados.estados],
                                       [t.model_dump() for t in dados.transicoes])
    return {"valido": not problemas, "problemas": problemas}


@router.put("/processos/{id}/fluxo")
def salvar_fluxo(id: int, dados: DesenhoIn, ctx: Contexto = Depends(perm(PROC, "alterar")),
                 db: Session = Depends(get_db)):
    d = fluxos.salvar_desenho(db, _processo(db, id), [e.model_dump() for e in dados.estados],
                              [t.model_dump() for t in dados.transicoes])
    db.commit()
    return d


def _doc_fluxo(db: Session, id: int, ctx: Contexto) -> DocumentoFluxo:
    d = db.get(DocumentoFluxo, id)
    if d is None or d.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Documento não encontrado no fluxo")
    return d


def _doc_out(db: Session, d: DocumentoFluxo, ctx: Contexto) -> dict:
    return {"id": d.id, "processo_id": d.processo_id, "documento_tipo": d.documento_tipo,
            "documento_id": d.documento_id, "estado": d.estado, "prazo": d.prazo, "encerrado": d.encerrado,
            "contexto": json.loads(d.contexto or "{}"),
            "acoes": fluxos.acoes_disponiveis(db, d, ctx.usuario), "historico": fluxos.historico(db, d)}


@router.post("/fluxos/documentos", status_code=201)
def iniciar_fluxo(dados: IniciarFluxoIn, ctx: Contexto = Depends(perm(TAR, "consultar")),
                  db: Session = Depends(get_db)):
    d = fluxos.iniciar(db, service.processo(db, dados.processo_codigo), ctx.coligada.id, dados.documento_tipo,
                       dados.documento_id, dados.contexto, ctx.usuario.id)
    db.commit()
    return _doc_out(db, d, ctx)


@router.get("/fluxos/documentos")
def listar_documentos_fluxo(processo_id: int | None = None, abertos: bool = True,
                            ctx: Contexto = Depends(perm(TAR, "consultar")), db: Session = Depends(get_db)):
    st = select(DocumentoFluxo).where(DocumentoFluxo.coligada_id == ctx.coligada.id)
    if processo_id:
        st = st.where(DocumentoFluxo.processo_id == processo_id)
    if abertos:
        st = st.where(DocumentoFluxo.encerrado.is_(False))
    return [{"id": d.id, "processo_id": d.processo_id, "documento_tipo": d.documento_tipo,
             "documento_id": d.documento_id, "estado": d.estado, "prazo": d.prazo, "encerrado": d.encerrado}
            for d in db.scalars(st.order_by(DocumentoFluxo.id.desc()).limit(500))]


@router.get("/fluxos/documentos/{id}")
def obter_documento_fluxo(id: int, ctx: Contexto = Depends(perm(TAR, "consultar")), db: Session = Depends(get_db)):
    return _doc_out(db, _doc_fluxo(db, id, ctx), ctx)


@router.post("/fluxos/documentos/{id}/transicionar")
def transicionar(id: int, dados: TransicionarIn, ctx: Contexto = Depends(perm(TAR, "consultar")),
                 db: Session = Depends(get_db)):
    d = fluxos.transicionar(db, _doc_fluxo(db, id, ctx), dados.acao, ctx.usuario, dados.motivo, dados.contexto,
                            dados.resposta_formulario_id)
    db.commit()
    return _doc_out(db, d, ctx)


# ---- Formulários (ERP-0344) ---------------------------------------------------------------

class CampoFormularioIn(BaseModel):
    nome: str
    rotulo: str
    tipo: str
    obrigatorio: bool = False
    opcoes: list[str] = []
    minimo: float | None = None
    maximo: float | None = None
    ajuda: str | None = None


class FormularioIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=30, pattern=r"^[A-Z0-9_]+$")
    nome: str = Field(min_length=2, max_length=120)
    descricao: str | None = Field(default=None, max_length=255)
    campos: list[CampoFormularioIn] = Field(min_length=1, max_length=80)


class RespostaIn(BaseModel):
    dados: dict
    documento_tipo: str | None = Field(default=None, max_length=40)
    documento_id: int | None = None


def _form_out(f: FormularioDinamico) -> dict:
    return {"id": f.id, "codigo": f.codigo, "versao": f.versao, "nome": f.nome, "descricao": f.descricao,
            "ativo": f.ativo, "campos": json.loads(f.campos)}


@router.get("/formularios")
def listar_formularios(todos: bool = False, ctx: Contexto = Depends(perm(TAR, "consultar")),
                       db: Session = Depends(get_db)):
    st = select(FormularioDinamico)
    if not todos:
        st = st.where(FormularioDinamico.ativo)
    return [_form_out(f) for f in db.scalars(st.order_by(FormularioDinamico.codigo, FormularioDinamico.versao))]


@router.post("/formularios", status_code=201)
def publicar_formulario(dados: FormularioIn, ctx: Contexto = Depends(perm(PROC, "incluir")),
                        db: Session = Depends(get_db)):
    f = formularios.publicar(db, dados.codigo, dados.nome, dados.descricao, [c.model_dump() for c in dados.campos])
    db.commit()
    return _form_out(f)


@router.get("/formularios/{id}")
def obter_formulario(id: int, ctx: Contexto = Depends(perm(TAR, "consultar")), db: Session = Depends(get_db)):
    f = db.get(FormularioDinamico, id)
    if f is None:
        raise HTTPException(404, "Formulário não encontrado")
    return _form_out(f)


@router.post("/formularios/{id}/respostas", status_code=201)
def responder_formulario(id: int, dados: RespostaIn, ctx: Contexto = Depends(perm(TAR, "consultar")),
                         db: Session = Depends(get_db)):
    f = db.get(FormularioDinamico, id)
    if f is None:
        raise HTTPException(404, "Formulário não encontrado")
    r = formularios.responder(db, f, dados.dados, dados.documento_tipo, dados.documento_id, ctx.usuario.id)
    db.commit()
    return {"id": r.id, "formulario_id": f.id, "dados": json.loads(r.dados)}


@router.get("/formularios/{id}/respostas")
def listar_respostas(id: int, ctx: Contexto = Depends(perm(PROC, "consultar")), db: Session = Depends(get_db)):
    return [{"id": r.id, "documento_tipo": r.documento_tipo, "documento_id": r.documento_id,
             "dados": json.loads(r.dados), "usuario_id": r.usuario_id, "criado_em": r.criado_em}
            for r in db.scalars(select(RespostaFormulario).where(RespostaFormulario.formulario_id == id)
                                .order_by(RespostaFormulario.id.desc()).limit(500))]


# ---- Notificações (ERP-0349) ---------------------------------------------------------------

@router.get("/notificacoes")
def minhas_notificacoes(response: Response, nao_lidas: bool = False, limite: int = Query(50, ge=1, le=1000),
                        severidade: str | None = None, resolvidas: bool = True,
                        usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    lista = [n for n in notificacoes.minhas(db, usuario.id, nao_lidas, limite)
             if (not severidade or n.severidade == severidade) and (resolvidas or n.resolvida_em is None)]
    pendentes = db.scalar(select(func.count()).select_from(Notificacao).where(
        Notificacao.usuario_id == usuario.id, Notificacao.lida_em.is_(None), Notificacao.resolvida_em.is_(None)))
    total = db.scalar(select(func.count()).select_from(Notificacao).where(Notificacao.usuario_id == usuario.id, *(
        [Notificacao.lida_em.is_(None)] if nao_lidas else [])))
    response.headers["X-Total-Count"] = str(total)  # claude-1 — produção
    return {"nao_lidas": pendentes,
            "itens": [{"id": n.id, "tipo": n.tipo, "titulo": n.titulo, "mensagem": n.mensagem, "link": n.link,
                       "criada_em": n.criada_em, "lida_em": n.lida_em, "email_enviado": n.email_enviado,
                       "severidade": n.severidade, "origem_tipo": n.origem_tipo, "origem_id": n.origem_id,
                       "resolvida_em": n.resolvida_em}
                      for n in lista]}


class PreferenciaIn(BaseModel):
    tipo: str = Field(min_length=2, max_length=30)
    silenciado: bool = False
    resumo: bool = False


@router.get("/notificacoes/preferencias")
def minhas_preferencias(usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    return [{"tipo": p.tipo, "silenciado": p.silenciado, "resumo": p.resumo} for p in db.scalars(
        select(PreferenciaNotificacao).where(PreferenciaNotificacao.usuario_id == usuario.id))]


@router.put("/notificacoes/preferencias")
def salvar_preferencia(dados: PreferenciaIn, usuario: Usuario = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    p = db.scalar(select(PreferenciaNotificacao).where(PreferenciaNotificacao.usuario_id == usuario.id,
                                                       PreferenciaNotificacao.tipo == dados.tipo.upper(),
                                                       PreferenciaNotificacao.canal == "TODOS"))
    if p is None:
        p = PreferenciaNotificacao(usuario_id=usuario.id, tipo=dados.tipo.upper())
        db.add(p)
    p.silenciado, p.resumo = dados.silenciado, dados.resumo
    db.commit()
    return {"tipo": p.tipo, "silenciado": p.silenciado, "resumo": p.resumo}


@router.post("/notificacoes/{id}/lida", status_code=204)
def marcar_lida(id: int, usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    n = db.get(Notificacao, id)
    if n is None or n.usuario_id != usuario.id:
        raise HTTPException(404, "Notificação não encontrada")
    n.lida_em = n.lida_em or datetime.now()
    db.commit()


@router.post("/notificacoes/lidas", status_code=204)
def marcar_todas(usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    for n in db.scalars(select(Notificacao).where(Notificacao.usuario_id == usuario.id,
                                                  Notificacao.lida_em.is_(None))):
        n.lida_em = datetime.now()
    db.commit()


# claude-2 — V10 pacote D (MEU-T02): reivindicar tarefa atribuída a perfil

def _tarefa_da_coligada(db: Session, ctx: Contexto, id: int) -> TarefaWorkflow:
    t = db.get(TarefaWorkflow, id)
    inst = db.get(InstanciaWorkflow, t.instancia_id) if t else None
    if inst is None or inst.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Tarefa não encontrada nesta coligada")
    return t


@router.post("/tarefas/{id}/reivindicar")
def reivindicar_tarefa(id: int, ctx: Contexto = Depends(perm(TAR, "aprovar")), db: Session = Depends(get_db)):
    t = _tarefa_da_coligada(db, ctx, id)
    try:
        service.reivindicar(db, t, ctx.usuario)
    except service.ConflitoReivindicacao as exc:
        db.rollback()
        raise HTTPException(409, str(exc))
    db.commit()
    return {"tarefa_id": t.id, "aprovador_id": t.aprovador_id, "reivindicada_em": t.reivindicada_em}


@router.post("/tarefas/{id}/liberar")
def liberar_tarefa(id: int, ctx: Contexto = Depends(perm(TAR, "aprovar")), db: Session = Depends(get_db)):
    t = service.liberar(db, _tarefa_da_coligada(db, ctx, id), ctx.usuario)
    db.commit()
    return {"tarefa_id": t.id, "perfil_id": t.perfil_id}


# claude-2 — V10 pacote D: reconferência de permissão ao abrir o aviso e agrupamento por objeto (V10-MEU-08)

@router.get("/notificacoes/agrupadas")
def notificacoes_agrupadas(nao_lidas: bool = False, limite: int = Query(100, ge=1, le=1000),
                           usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    """Avisos do mesmo objeto (origem_tipo + origem_id) viram um só item, com contagem e o aviso mais recente."""
    grupos: dict[tuple, dict] = {}
    for n in notificacoes.minhas(db, usuario.id, nao_lidas, limite):
        chave = (n.origem_tipo, n.origem_id) if n.origem_tipo and n.origem_id else ("AVISO", n.id)
        g = grupos.get(chave)
        if g is None:
            grupos[chave] = {"origem_tipo": n.origem_tipo, "origem_id": n.origem_id, "titulo": n.titulo,
                             "mensagem": n.mensagem, "link": n.link, "severidade": n.severidade,
                             "ultima_em": n.criada_em, "quantidade": 1, "nao_lidas": int(n.lida_em is None),
                             "resolvida": n.resolvida_em is not None, "ids": [n.id]}
        else:
            g["quantidade"] += 1
            g["nao_lidas"] += int(n.lida_em is None)
            g["ids"].append(n.id)
            g["resolvida"] = g["resolvida"] and n.resolvida_em is not None
            if n.severidade == "CRITICA":
                g["severidade"] = "CRITICA"
    return {"itens": list(grupos.values())}


@router.post("/notificacoes/{id}/abrir")
def abrir_notificacao(id: int, usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    """Confere de novo se o usuário ainda pode agir sobre o objeto do aviso (a permissão pode ter mudado desde o envio);
    se não puder, o aviso é encerrado e a abertura é recusada (403). Devolve o link e marca como lido."""
    n = db.get(Notificacao, id)
    if n is None or n.usuario_id != usuario.id:
        raise HTTPException(404, "Notificação não encontrada")
    motivo = None
    if n.origem_tipo == "TAREFA" and n.origem_id:
        t = db.get(TarefaWorkflow, n.origem_id)
        inst = db.get(InstanciaWorkflow, t.instancia_id) if t else None
        if t is None or inst is None:
            motivo = "A etapa não existe mais"
        elif t.estado != "PENDENTE":
            motivo = "A etapa já foi decidida ou cancelada"
        else:
            ok, porque, _ = service.pode_decidir(db, t, inst, usuario)
            motivo = None if ok else porque
    elif n.origem_tipo == "POLITICA" and n.origem_id:
        from app.modules.corporativo.models import Politica, VersaoPolitica
        from app.modules.corporativo.service import no_publico
        v = db.get(VersaoPolitica, n.origem_id)
        p = db.get(Politica, v.politica_id) if v else None
        if p is None or p.estado != "VIGENTE" or v.estado != "APROVADA":
            motivo = "A política não está mais vigente nesta versão"
        elif not no_publico(db, p, usuario.id):
            motivo = "Você não faz mais parte do público desta política"
    if motivo:
        n.resolvida_em = n.resolvida_em or datetime.now()
        n.lida_em = n.lida_em or datetime.now()
        db.commit()
        raise HTTPException(403, f"{motivo}. O aviso foi encerrado.")
    n.lida_em = n.lida_em or datetime.now()
    db.commit()
    return {"id": n.id, "link": n.link, "origem_tipo": n.origem_tipo, "origem_id": n.origem_id}


# ---- Rotinas agendadas (ERP-0352) ------------------------------------------------------------

@router.get("/rotinas")
def listar_rotinas(ctx: Contexto = Depends(perm(PROC, "consultar")), db: Session = Depends(get_db)):
    from app import agendador
    from app.config import settings
    saida = []
    for nome, (descricao, _) in agendador.ROTINAS.items():
        ultima = db.scalars(select(ExecucaoRotina).where(ExecucaoRotina.rotina == nome)
                            .order_by(ExecucaoRotina.id.desc())).first()
        saida.append({"rotina": nome, "descricao": descricao, "ultima_execucao": ultima.inicio if ultima else None,
                      "ultimo_sucesso": ultima.sucesso if ultima else None,
                      "ultimo_resultado": ultima.resultado if ultima else None})
    return {"agendador_ativo": settings.agendador_ativo, "intervalo_segundos": settings.agendador_intervalo,
            "rotinas": saida}


@router.get("/rotinas/execucoes")
def execucoes_rotinas(rotina: str | None = None, limit: int = Query(100, le=1000),
                      ctx: Contexto = Depends(perm(PROC, "consultar")), db: Session = Depends(get_db)):
    st = select(ExecucaoRotina)
    if rotina:
        st = st.where(ExecucaoRotina.rotina == rotina)
    return [{"id": e.id, "rotina": e.rotina, "inicio": e.inicio, "fim": e.fim, "sucesso": e.sucesso,
             "origem": e.origem, "resultado": e.resultado}
            for e in db.scalars(st.order_by(ExecucaoRotina.id.desc()).limit(limit))]


@router.post("/rotinas/{nome}/executar")
def executar_rotina(nome: str, ctx: Contexto = Depends(perm(PROC, "alterar"))):
    from app import agendador
    if nome not in agendador.ROTINAS:
        raise HTTPException(404, "Rotina não encontrada")
    return agendador.executar(nome, "MANUAL")
