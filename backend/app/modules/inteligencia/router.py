"""API do IJP Intelligence (INT-001 a INT-008, COM-005) e vista pública do passaporte."""
from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.core.models import Usuario
from app.modules.inteligencia import compromissos as cmp
from app.modules.inteligencia import configurador as cfg
from app.modules.inteligencia import mineracao as mnr
from app.modules.inteligencia import promessa as prm
from app.modules.inteligencia.models import (Compromisso, ConfiguracaoProduto, DependenciaCompromisso, PassaporteProduto, PromessaEntrega,
                                             RegraConfigurador, RiscoNegocio, SimulacaoImpacto, VersaoGrafo)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/inteligencia", tags=["IJP Intelligence"])
publico = APIRouter(prefix="/publico", tags=["Passaporte digital (público)"])
COMP, RISCO, PROM, MIN, CONF, PASS = ("INT_COMPROMISSOS", "INT_RISCOS", "INT_PROMESSAS", "INT_MINERACAO", "INT_CONFIGURADOR", "INT_PASSAPORTE")


def _nome(db, uid):
    u = db.get(Usuario, uid) if uid else None
    return u.nome if u else None


# ---- compromissos e dependências ------------------------------------------------------------------------------

class CompromissoIn(BaseModel):
    dossie_id: int
    tipo: str
    descricao: str
    area_responsavel: str
    executor_id: int | None = None
    prazo: datetime | None = None
    regra_cumprimento: str | None = None
    criticidade: str = "MEDIA"
    origem: dict | None = None


class AcaoCompromissoIn(BaseModel):
    versao: int
    novo_prazo: datetime | None = None
    justificativa: str | None = None
    evidencia: str | None = None


class DependenciaIn(BaseModel):
    predecessor_id: int
    sucessor_id: int
    tipo: str = "FS"
    espera_minutos: int = 0
    condicao: str | None = None
    bloqueante: bool = True
    escopo_item: dict | None = None


def _comp_out(db, c: Compromisso) -> dict:
    preds = [{"id": d.predecessor_id, "tipo": d.tipo, "bloqueante": d.bloqueante, "espera_minutos": d.espera_minutos}
             for d in db.scalars(select(DependenciaCompromisso).where(DependenciaCompromisso.sucessor_id == c.id))]
    return {"id": c.id, "uuid": c.uuid, "dossie_id": c.dossie_id, "origem": c.origem, "tipo": c.tipo, "descricao": c.descricao,
            "area_responsavel": c.area_responsavel, "executor": _nome(db, c.executor_id), "executor_id": c.executor_id,
            "prazo_original": c.prazo_original, "prazo_vigente": c.prazo_vigente, "baselinado": c.baselinado,
            "regra_cumprimento": c.regra_cumprimento, "status": c.status, "criticidade": c.criticidade, "evidencia": c.evidencia,
            "predecessores": preds, "historico": c.historico, "versao": c.versao}


def _compromisso(db, ctx, id) -> Compromisso:
    c = db.get(Compromisso, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Compromisso não encontrado")
    return c


@router.get("/compromissos")
def listar_compromissos(dossie_id: int | None = None, ctx: Contexto = Depends(perm(COMP, "consultar")), db: Session = Depends(get_db)):
    st = select(Compromisso).where(Compromisso.coligada_id == ctx.coligada.id)
    if dossie_id:
        st = st.where(Compromisso.dossie_id == dossie_id)
    return [_comp_out(db, c) for c in db.scalars(st.order_by(Compromisso.prazo_vigente.is_(None), Compromisso.prazo_vigente).limit(1000))]


@router.post("/compromissos", status_code=201)
def criar_compromisso(dados: CompromissoIn, ctx: Contexto = Depends(perm(COMP, "incluir")), db: Session = Depends(get_db)):
    from app.modules.formalizacao import service as _fs
    _fs.dossie_visivel(db, ctx, dados.dossie_id)  # claude-2 — PT09 (27/11)
    c = cmp.novo_compromisso(db, ctx.coligada.id, dados, ctx.usuario.nome)
    cmp.snapshot_grafo(db, c.dossie_id, ctx.usuario.id)
    db.commit()
    return _comp_out(db, c)


@router.post("/compromissos/{id}/{acao}")
def agir_compromisso(id: int, acao: str, dados: AcaoCompromissoIn, ctx: Contexto = Depends(perm(COMP, "alterar")), db: Session = Depends(get_db)):
    c = _compromisso(db, ctx, id)
    if dados.versao != c.versao:
        raise HTTPException(409, "O compromisso foi alterado por outra pessoa: recarregue")
    try:
        cmp.agir(db, c, acao, dados, ctx.usuario.nome)
    except RegraNegocio:
        if c.status == "BLOQUEADO":
            db.commit()  # o bloqueio por predecessor fica registrado
        raise
    if acao in ("reprogramar", "concluir", "cancelar"):
        cmp.snapshot_grafo(db, c.dossie_id, ctx.usuario.id)
    db.commit()
    return _comp_out(db, c)


@router.post("/dependencias", status_code=201)
def criar_dependencia(dados: DependenciaIn, ctx: Contexto = Depends(perm(COMP, "alterar")), db: Session = Depends(get_db)):
    a = _compromisso(db, ctx, dados.predecessor_id)
    _compromisso(db, ctx, dados.sucessor_id)
    d = cmp.nova_dependencia(db, dados, ctx.usuario.id)
    db.commit()
    return {"id": d.id, "predecessor_id": d.predecessor_id, "sucessor_id": d.sucessor_id, "tipo": d.tipo, "bloqueante": d.bloqueante,
            "versao_grafo": db.scalar(select(VersaoGrafo.numero).where(VersaoGrafo.dossie_id == a.dossie_id).order_by(VersaoGrafo.numero.desc()))}


@router.delete("/dependencias/{id}", status_code=204)
def remover_dependencia(id: int, ctx: Contexto = Depends(perm(COMP, "alterar")), db: Session = Depends(get_db)):
    d = db.get(DependenciaCompromisso, id)
    if d is None:
        raise HTTPException(404, "Dependência não encontrada")
    c = _compromisso(db, ctx, d.predecessor_id)
    s = db.get(Compromisso, d.sucessor_id)
    db.delete(d)
    db.flush()
    if s and s.status == "BLOQUEADO" and not cmp.predecessores_bloqueantes_abertos(db, s):
        s.status = "PENDENTE"
    cmp.snapshot_grafo(db, c.dossie_id, ctx.usuario.id)
    db.commit()


@router.get("/dossies/{dossie_id}/grafo")
def grafo(dossie_id: int, ctx: Contexto = Depends(perm(COMP, "consultar")), db: Session = Depends(get_db)):
    from app.modules.formalizacao import service as _fs
    _fs.dossie_visivel(db, ctx, dossie_id)  # claude-2 — PT09 (27/11)
    v = db.scalar(select(VersaoGrafo).where(VersaoGrafo.dossie_id == dossie_id).order_by(VersaoGrafo.numero.desc()))
    return {"versao": v.numero if v else None, "estado_validacao": v.estado_validacao if v else None,
            "compromissos": v.compromissos if v else [], "dependencias": v.dependencias if v else [], **cmp.saude_dossie(db, dossie_id)}


@router.get("/dossies/{dossie_id}/saude")
def saude(dossie_id: int, ctx: Contexto = Depends(perm(COMP, "consultar")), db: Session = Depends(get_db)):
    from app.modules.formalizacao import service as _fs
    _fs.dossie_visivel(db, ctx, dossie_id)  # claude-2 — PT09 (27/11)
    return cmp.saude_dossie(db, dossie_id)


# ---- simulações ---------------------------------------------------------------------------------------------

class SimulacaoIn(BaseModel):
    dossie_id: int
    tipo_mudanca: str
    alteracoes: list[dict]
    premissas: list[dict] = []


def _sim_out(s: SimulacaoImpacto) -> dict:
    return {"id": s.id, "uuid": s.uuid, "dossie_id": s.dossie_id, "versao_grafo": s.versao_grafo, "tipo_mudanca": s.tipo_mudanca,
            "alteracoes": s.alteracoes, "premissas": s.premissas, "resultado": s.resultado, "documentos_atingidos": s.documentos_atingidos,
            "restricoes": s.restricoes, "qualidade_dados": s.qualidade_dados, "revisao": s.revisao, "solicitacao_alteracao": s.solicitacao_alteracao,
            "criado_em": s.criado_em}


@router.get("/simulacoes")
def listar_simulacoes(dossie_id: int | None = None, ctx: Contexto = Depends(perm(COMP, "consultar")), db: Session = Depends(get_db)):
    st = select(SimulacaoImpacto)
    if dossie_id:
        st = st.where(SimulacaoImpacto.dossie_id == dossie_id)
    return [_sim_out(s) for s in db.scalars(st.order_by(SimulacaoImpacto.id.desc()).limit(200))]


@router.post("/simulacoes", status_code=201)
def simular(dados: SimulacaoIn, ctx: Contexto = Depends(perm(COMP, "consultar")), db: Session = Depends(get_db)):
    s = cmp.simular(db, dados.dossie_id, dados.tipo_mudanca, dados.alteracoes, dados.premissas, ctx.usuario.id)
    db.commit()
    return _sim_out(s)


class RevisaoSimIn(BaseModel):
    acao: str  # REVISAR | DESCARTAR | SOLICITAR_ALTERACAO
    justificativa: str = Field(min_length=10)


@router.post("/simulacoes/{id}/revisao")
def revisar_simulacao(id: int, dados: RevisaoSimIn, ctx: Contexto = Depends(perm(COMP, "alterar")), db: Session = Depends(get_db)):
    s = db.get(SimulacaoImpacto, id)
    if s is None:
        raise HTTPException(404, "Simulação não encontrada")
    if dados.acao == "REVISAR":
        s.revisao = "REVISADA"
    elif dados.acao == "DESCARTAR":
        s.revisao = "DESCARTADA"
    elif dados.acao == "SOLICITAR_ALTERACAO":
        if s.restricoes:
            raise RegraNegocio("Há restrições bloqueantes na simulação: resolva antes de pedir a alteração")
        if s.solicitacao_alteracao:
            raise RegraNegocio("Pedido de alteração já registrado para esta simulação")
        s.solicitacao_alteracao = {"por": ctx.usuario.nome, "em": datetime.now().isoformat(timespec="seconds"), "justificativa": dados.justificativa,
                                   "situacao": "ABERTA", "observacao": "Os compromissos só mudam pela reprogramação com evidência"}
        s.revisao = "REVISADA"
    else:
        raise RegraNegocio("Ação: REVISAR, DESCARTAR ou SOLICITAR_ALTERACAO")
    db.commit()
    return _sim_out(s)


# ---- riscos -------------------------------------------------------------------------------------------------

class RiscoIn(BaseModel):
    dossie_id: int | None = None
    compromisso_id: int | None = None
    categoria: str
    sinais: list[dict] = []
    severidade: str
    impacto: dict = {}
    confianca: str = "MEDIA"
    responsavel_id: int | None = None


class AcaoRiscoIn(BaseModel):
    versao: int
    texto: str | None = None
    responsavel: str | None = None
    prazo: date | None = None
    indice: int | None = None
    evidencia: str | None = None
    probabilidade: Decimal | None = None
    fonte: str | None = None


def _risco_out(db, r: RiscoNegocio) -> dict:
    return {"id": r.id, "uuid": r.uuid, "referencia": r.referencia, "categoria": r.categoria, "sinais": r.sinais, "severidade": r.severidade,
            "probabilidade": r.probabilidade, "fonte_probabilidade": r.fonte_probabilidade, "impacto": r.impacto, "confianca": r.confianca,
            "detectado_em": r.detectado_em, "responsavel": _nome(db, r.responsavel_id), "acoes": r.acoes, "status": r.status,
            "motivo_encerramento": r.motivo_encerramento, "automatico": bool(r.chave_deteccao), "versao": r.versao}


@router.get("/riscos")
def listar_riscos(status: str | None = None, ctx: Contexto = Depends(perm(RISCO, "consultar")), db: Session = Depends(get_db)):
    st = select(RiscoNegocio).where(RiscoNegocio.coligada_id == ctx.coligada.id)
    if status:
        st = st.where(RiscoNegocio.status == status)
    return [_risco_out(db, r) for r in db.scalars(st.order_by(RiscoNegocio.id.desc()).limit(500))]


@router.post("/riscos/detectar")
def detectar(ctx: Contexto = Depends(perm(RISCO, "incluir")), db: Session = Depends(get_db)):
    n = cmp.detectar_riscos(db, ctx.coligada.id)
    db.commit()
    return {"novos": n}


@router.post("/riscos", status_code=201)
def criar_risco(dados: RiscoIn, ctx: Contexto = Depends(perm(RISCO, "incluir")), db: Session = Depends(get_db)):
    import uuid as uuidlib
    if dados.categoria not in ("PRAZO", "MARGEM", "CAIXA", "CREDITO", "SUPRIMENTO", "QUALIDADE"):
        raise RegraNegocio("Categoria inválida")
    if dados.severidade not in ("BAIXA", "MEDIA", "ALTA", "CRITICA") or dados.confianca not in ("ALTA", "MEDIA", "BAIXA", "DESCONHECIDA"):
        raise RegraNegocio("Severidade ou confiança inválida")
    if not dados.sinais:
        raise RegraNegocio("Informe os sinais (dados) que indicam o risco")
    r = RiscoNegocio(uuid=str(uuidlib.uuid4()), coligada_id=ctx.coligada.id, referencia={"dossie_id": dados.dossie_id, "compromisso_id": dados.compromisso_id},
                     categoria=dados.categoria, sinais=dados.sinais, severidade=dados.severidade, impacto=dados.impacto, confianca=dados.confianca,
                     detectado_em=datetime.now(), responsavel_id=dados.responsavel_id or ctx.usuario.id, acoes=[], status="ABERTO")
    db.add(r)
    db.commit()
    return _risco_out(db, r)


@router.post("/riscos/{id}/{acao}")
def agir_risco(id: int, acao: str, dados: AcaoRiscoIn, ctx: Contexto = Depends(perm(RISCO, "alterar")), db: Session = Depends(get_db)):
    r = db.get(RiscoNegocio, id)
    if r is None or r.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Risco não encontrado")
    if dados.versao != r.versao:
        raise HTTPException(409, "O risco foi alterado por outra pessoa: recarregue")
    cmp.agir_risco(db, r, acao, dados, ctx.usuario.nome)
    db.commit()
    return _risco_out(db, r)


# ---- promessa CTP -------------------------------------------------------------------------------------------

class PromessaIn(BaseModel):
    produto_id: int
    local_id: int
    quantidade: Decimal = Field(gt=0)
    uf_entrega: str | None = None
    com_instalacao: bool = False
    formalizacao_id: int | None = None
    item_id: int | None = None


class AprovarPromessaIn(BaseModel):
    data_prometida: date | None = None
    motivo: str | None = Field(default=None, max_length=300)  # claude-2 — V10-COM-06: vai no aviso ao cliente


def _prom_out(p: PromessaEntrega) -> dict:
    obsoleto = datetime.now() - p.atualizado_em > prm.VALIDADE_CALCULO
    return {"id": p.id, "produto_id": p.produto_id, "local_id": p.local_id, "quantidade": p.quantidade, "uf_entrega": p.uf_entrega,
            "com_instalacao": p.com_instalacao, "item_venda": p.item_venda, "calculo": p.calculo, "data_estimada": p.data_estimada,
            "faixa": p.faixa, "alternativas": p.alternativas, "data_prometida": p.data_prometida, "versao_promessa": p.versao_promessa,
            "atualizado_em": p.atualizado_em, "calculo_obsoleto": obsoleto}


@router.get("/promessas")
def listar_promessas(ctx: Contexto = Depends(perm(PROM, "consultar")), db: Session = Depends(get_db)):
    return [_prom_out(p) for p in db.scalars(select(PromessaEntrega).where(PromessaEntrega.coligada_id == ctx.coligada.id)
                                             .order_by(PromessaEntrega.id.desc()).limit(300))]


@router.post("/promessas", status_code=201)
def calcular_promessa(dados: PromessaIn, ctx: Contexto = Depends(perm(PROM, "incluir")), db: Session = Depends(get_db)):
    from app.modules.estoque.models import LocalEstoque
    local = db.get(LocalEstoque, dados.local_id)
    if local is None or local.filial_id not in ctx.filiais_ids:
        raise RegraNegocio("Local de estoque inválido")
    p = PromessaEntrega(coligada_id=ctx.coligada.id, filial_id=local.filial_id, produto_id=dados.produto_id, local_id=local.id,
                        quantidade=dados.quantidade, uf_entrega=(dados.uf_entrega or "AM").upper()[:2], com_instalacao=dados.com_instalacao,
                        item_venda={"formalizacao_id": dados.formalizacao_id, "item_id": dados.item_id}, criado_por_id=ctx.usuario.id,
                        atualizado_em=datetime.now(), versao_promessa=0)
    db.add(p)
    db.flush()
    prm.calcular(db, p)
    db.commit()
    return _prom_out(p)


@router.post("/promessas/{id}/recalcular")
def recalcular(id: int, ctx: Contexto = Depends(perm(PROM, "incluir")), db: Session = Depends(get_db)):
    p = db.get(PromessaEntrega, id)
    if p is None or p.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Promessa não encontrada")
    prm.calcular(db, p)
    db.commit()
    return _prom_out(p)


@router.post("/promessas/{id}/aprovar")
def aprovar_promessa(id: int, dados: AprovarPromessaIn, ctx: Contexto = Depends(perm(PROM, "aprovar")), db: Session = Depends(get_db)):
    p = db.get(PromessaEntrega, id)
    if p is None or p.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Promessa não encontrada")
    prm.aprovar(db, p, dados.data_prometida, ctx.usuario.id, dados.motivo)
    db.commit()
    return _prom_out(p)


# ---- mineração ----------------------------------------------------------------------------------------------

@router.get("/mineracao")
def mineracao(processo: str = "P2P", inicio: date | None = None, fim: date | None = None,
              ctx: Contexto = Depends(perm(MIN, "consultar")), db: Session = Depends(get_db)):
    from datetime import timedelta
    fim = fim or date.today()
    inicio = inicio or fim - timedelta(days=90)
    if processo.upper() not in ("P2P", "DOMINIO"):
        raise RegraNegocio("Processo: P2P ou DOMINIO")
    return mnr.analisar(db, processo, inicio, fim)


# ---- configurador -------------------------------------------------------------------------------------------

class RegraIn(BaseModel):
    familia: str
    marca_id: int | None = None
    modelos: list[dict]
    dimensoes: dict = {}
    acabamentos: dict = {}
    acessorios: list[dict] = []
    acionamentos: list[str] = []
    preco_m2: Decimal
    custo_m2: Decimal = Decimal(0)
    desperdicio_percentual: Decimal = Decimal(0)
    embalagem_m2: Decimal | None = None
    vigencia_inicio: date | None = None
    vigencia_fim: date | None = None


class ConfigIn(BaseModel):
    regra_id: int
    escolhas: dict


def _regra_out(r: RegraConfigurador, ver_custo: bool) -> dict:
    d = {"id": r.id, "familia": r.familia, "versao": r.versao, "marca_id": r.marca_id, "modelos": r.modelos, "dimensoes": r.dimensoes,
         "acabamentos": r.acabamentos, "acionamentos": r.acionamentos, "preco_m2": r.preco_m2, "desperdicio_percentual": r.desperdicio_percentual,
         "embalagem_m2": r.embalagem_m2, "estado": r.estado,
         "vigencia_inicio": r.vigencia_inicio, "vigencia_fim": r.vigencia_fim,
         "acessorios": [{k: v for k, v in a.items() if ver_custo or k != "custo"} for a in r.acessorios]}
    if ver_custo:
        d["custo_m2"] = r.custo_m2
    return d


def _config_out(c: ConfiguracaoProduto, ver_custo: bool) -> dict:
    d = {"id": c.id, "regra_id": c.regra_id, "produto_base_id": c.produto_base_id, "escolhas": c.escolhas, "validacao": c.validacao,
         "quantidade_tecnica": c.quantidade_tecnica, "memoria_calculo": c.memoria_calculo, "preco": c.preco, "hash_snapshot": c.hash_snapshot,
         "estado": c.estado, "criada_em": c.criada_em}
    if ver_custo:
        d["custo"] = c.custo
    return d


@router.get("/configurador/regras")
def listar_regras(ctx: Contexto = Depends(perm(CONF, "consultar")), db: Session = Depends(get_db)):
    ver = ctx.pode(CONF, "custo")
    return [_regra_out(r, ver) for r in db.scalars(select(RegraConfigurador).where(RegraConfigurador.coligada_id == ctx.coligada.id)
                                                   .order_by(RegraConfigurador.familia, RegraConfigurador.versao.desc()))]


@router.post("/configurador/regras", status_code=201)
def criar_regra(dados: RegraIn, ctx: Contexto = Depends(perm(CONF, "regras")), db: Session = Depends(get_db)):
    cfg.validar_regra(dados)
    anteriores = list(db.scalars(select(RegraConfigurador).where(RegraConfigurador.coligada_id == ctx.coligada.id,
                                                                 RegraConfigurador.familia == dados.familia)))
    if any(a.estado == "RASCUNHO" for a in anteriores):
        raise RegraNegocio("Já existe uma versão em rascunho desta família")
    r = RegraConfigurador(coligada_id=ctx.coligada.id, versao=max((a.versao for a in anteriores), default=0) + 1, estado="RASCUNHO",
                          criada_por_id=ctx.usuario.id, criada_em=datetime.now(), **dados.model_dump())
    db.add(r)
    db.commit()
    return _regra_out(r, True)


@router.post("/configurador/regras/{id}/publicar")
def publicar_regra(id: int, ctx: Contexto = Depends(perm(CONF, "regras")), db: Session = Depends(get_db)):
    r = db.get(RegraConfigurador, id)
    if r is None or r.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Regra não encontrada")
    if r.estado != "RASCUNHO":
        raise RegraNegocio("Só rascunho é publicado (versão publicada é imutável)")
    if ctx.usuario.id == r.criada_por_id:
        raise HTTPException(403, "Quem redigiu a regra não a publica")
    for a in db.scalars(select(RegraConfigurador).where(RegraConfigurador.coligada_id == r.coligada_id, RegraConfigurador.familia == r.familia,
                                                        RegraConfigurador.estado == "PUBLICADA")):
        a.estado = "SUBSTITUIDA"
    r.estado, r.publicada_por_id = "PUBLICADA", ctx.usuario.id
    db.commit()
    return _regra_out(r, ctx.pode(CONF, "custo"))


@router.get("/configurador/configuracoes")
def listar_configuracoes(ctx: Contexto = Depends(perm(CONF, "consultar")), db: Session = Depends(get_db)):
    ver = ctx.pode(CONF, "custo")
    return [_config_out(c, ver) for c in db.scalars(select(ConfiguracaoProduto).where(ConfiguracaoProduto.coligada_id == ctx.coligada.id)
                                                    .order_by(ConfiguracaoProduto.id.desc()).limit(300))]


@router.post("/configurador/configuracoes", status_code=201)
def configurar(dados: ConfigIn, ctx: Contexto = Depends(perm(CONF, "incluir")), db: Session = Depends(get_db)):
    r = db.get(RegraConfigurador, dados.regra_id)
    if r is None or r.coligada_id != ctx.coligada.id or r.estado != "PUBLICADA":
        raise RegraNegocio("Use uma regra publicada do configurador")
    if any(k in dados.escolhas for k in ("preco", "preco_manual", "desconto")):
        raise RegraNegocio("O preço vem da regra do configurador: não há override na configuração")
    res = cfg.configurar(db, r, dados.escolhas)
    c = ConfiguracaoProduto(coligada_id=ctx.coligada.id, regra_id=r.id, produto_base_id=dados.escolhas.get("produto_base_id") or 0,
                            escolhas=dados.escolhas, validacao={"valido": res["valido"], "erros": res["erros"]},
                            quantidade_tecnica=res.get("quantidade_tecnica"), memoria_calculo=res.get("memoria"), preco=res.get("preco"),
                            custo=res.get("custo"), estado="RASCUNHO", criada_por_id=ctx.usuario.id, criada_em=datetime.now())
    if not res["valido"]:
        return {"valido": False, "erros": res["erros"]}
    db.add(c)
    db.commit()
    return _config_out(c, ctx.pode(CONF, "custo"))


@router.post("/configurador/configuracoes/{id}/fechar")
def fechar_configuracao(id: int, ctx: Contexto = Depends(perm(CONF, "incluir")), db: Session = Depends(get_db)):
    c = db.get(ConfiguracaoProduto, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Configuração não encontrada")
    if c.estado == "FECHADA":
        raise RegraNegocio("Configuração já fechada (snapshot preservado)")
    r = db.get(RegraConfigurador, c.regra_id)
    c.hash_snapshot, c.estado = cfg.hash_configuracao(c, r), "FECHADA"
    db.commit()
    return _config_out(c, ctx.pode(CONF, "custo"))


# ---- passaporte ---------------------------------------------------------------------------------------------

class PassaporteIn(BaseModel):
    produto_id: int
    gtin: str | None = None
    rastreio: dict = {}
    variante: dict = {}
    documentos: list[dict] = []
    fornecedor_id: int | None = None
    referencias_comerciais: dict = {}
    servicos: list[dict] = []
    garantia: dict = {}
    visibilidade: dict = {}
    cliente_id: int | None = None


@router.get("/passaportes")
def listar_passaportes(ctx: Contexto = Depends(perm(PASS, "consultar")), db: Session = Depends(get_db)):
    return [{"id": p.id, "token": p.token, **cfg.vista_passaporte(db, p, "INTERNO"), "visibilidade": p.visibilidade}
            for p in db.scalars(select(PassaporteProduto).where(PassaporteProduto.coligada_id == ctx.coligada.id).order_by(PassaporteProduto.id.desc()).limit(300))]


@router.post("/passaportes", status_code=201)
def criar_passaporte(dados: PassaporteIn, ctx: Contexto = Depends(perm(PASS, "incluir")), db: Session = Depends(get_db)):
    p = cfg.novo_passaporte(db, ctx.coligada.id, dados)
    db.commit()
    return {"id": p.id, "token": p.token, **cfg.vista_passaporte(db, p, "INTERNO"), "visibilidade": p.visibilidade}


@publico.get("/passaporte/{token}")
def passaporte_publico(token: str, db: Session = Depends(get_db)):
    p = db.scalar(select(PassaporteProduto).where(PassaporteProduto.token == token))
    if p is None:
        raise HTTPException(404, "Passaporte não encontrado")
    return cfg.vista_passaporte(db, p, "PUBLICO")


# claude-2 — V10 pacote C2: avisos de mudança de prazo e versões da promessa
@router.get("/promessas/{id}/versoes")
def versoes_promessa(id: int, ctx: Contexto = Depends(perm(PROM, "consultar")), db: Session = Depends(get_db)):
    from app.modules.inteligencia.models import PromessaVersao
    p = db.get(PromessaEntrega, id)
    if p is None or p.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Promessa não encontrada")
    return [{"versao": v.versao, "data_estimada": v.data_estimada, "data_prometida": v.data_prometida, "motivo": v.motivo, "criado_em": v.criado_em}
            for v in db.scalars(select(PromessaVersao).where(PromessaVersao.promessa_id == id).order_by(PromessaVersao.id))]


@router.get("/comunicados-prazo")
def comunicados_prazo(estado: str | None = None, ctx: Contexto = Depends(perm(PROM, "consultar")), db: Session = Depends(get_db)):
    """Avisos de mudança de prazo ao cliente; `estado=PENDENTE` mostra os sem ciência."""
    from app.modules.inteligencia.models import ComunicadoPrazo
    st = select(ComunicadoPrazo).where(ComunicadoPrazo.coligada_id == ctx.coligada.id)
    if estado:
        st = st.where(ComunicadoPrazo.estado == estado)
    return [{"id": c.id, "promessa_id": c.promessa_id, "versao_promessa": c.versao_promessa, "cliente_id": c.cliente_id,
             "data_anterior": c.data_anterior, "data_nova": c.data_nova, "origem": c.origem, "motivo": c.motivo, "canais": c.canais,
             "estado": c.estado, "ciencia_em": c.ciencia_em, "ciencia_versao": c.ciencia_versao, "resposta": c.resposta}
            for c in db.scalars(st.order_by(ComunicadoPrazo.id.desc()).limit(300))]
