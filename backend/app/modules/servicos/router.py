import json
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.paginacao import Pagina, pagina
from app.modules.servicos import service
from app.modules.servicos.models import (
    AtividadeOS, Chamado, Escalonamento, EventoChamado, ExecucaoOS, FaturamentoServico, Garantia, MaterialOS,
    ModeloChecklist, OrcamentoServico, OrdemServico, PoliticaSla, ServicoCatalogo, Tecnico, Triagem, Visita,
)
from app.modules.seguranca import escopo
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/servicos", tags=["Serviços"])
CAT, CHA, ORC, OS, AGE, FAT, GAR, SLA, POR = ("SRV_CATALOGO", "SRV_CHAMADOS", "SRV_ORCAMENTOS", "SRV_ORDENS",
                                              "SRV_AGENDA", "SRV_FATURAMENTO", "SRV_GARANTIAS", "SRV_SLA", "SRV_PORTAL")
Prioridade = Literal["CRITICA", "ALTA", "MEDIA", "BAIXA"]
Categoria = Literal["INSTALACAO", "MONTAGEM", "MANUTENCAO_PREVENTIVA", "MANUTENCAO_CORRETIVA", "VISTORIA", "CONSULTORIA"]
Canal = Literal["TELEFONE", "EMAIL", "PORTAL", "WHATSAPP", "PRESENCIAL"]


def _out(obj, **extra) -> dict:
    d = {}
    for c in obj.__table__.columns:
        v = getattr(obj, c.name)
        d[c.name] = float(v) if isinstance(v, Decimal) else v
    d.update(extra)
    return d


def _nome(db: Session, modelo, id_: int | None, campo: str = "nome"):
    obj = db.get(modelo, id_) if id_ else None
    return getattr(obj, campo) if obj else None


# ---- schemas ---------------------------------------------------------------------------------

class ComponenteIn(BaseModel):
    tipo: Literal["MATERIAL", "MAO_OBRA"]
    produto_id: int | None = None
    descricao: str | None = Field(default=None, max_length=120)
    quantidade: Decimal = Field(default=Decimal(1), gt=0)
    custo_unitario: Decimal = Field(default=Decimal(0), ge=0)
    preco_unitario: Decimal = Field(default=Decimal(0), ge=0)


class CatalogoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=3, max_length=120)
    categoria: Categoria
    prazo_padrao_horas: Decimal = Field(default=Decimal(1), gt=0)
    garantia_dias: int = Field(default=90, ge=0, le=3650)
    preco_base: Decimal = Field(default=Decimal(0), ge=0)
    unidade_cobranca: Literal["HORA", "SERVICO", "VISITA", "M2"] = "SERVICO"
    codigo_tributacao_nacional: str = Field(min_length=6, max_length=6)
    codigo_nbs: str | None = Field(default=None, max_length=9)
    aliquota_iss: Decimal = Field(default=Decimal(5), ge=0, le=5)
    iss_retido: bool = False
    retem_inss: bool = False
    checklist_id: int | None = None
    ativo: bool = True
    exige_previsita: bool = False  # claude-2 — V10-SER-02
    componentes: list[ComponenteIn] = []


class ItemChecklistModeloIn(BaseModel):
    criterio: str = Field(min_length=3, max_length=160)
    tipo: Literal["OK_NOK", "MEDICAO"] = "OK_NOK"
    obrigatorio: bool = True
    exige_evidencia: bool = False
    minimo: Decimal | None = None
    maximo: Decimal | None = None
    unidade: str | None = Field(default=None, max_length=10)


class ChecklistIn(BaseModel):
    descricao: str = Field(min_length=3, max_length=120)
    categoria: Categoria | None = None
    itens: list[ItemChecklistModeloIn] = Field(min_length=1)
    ativo: bool = True


class RegraSlaIn(BaseModel):
    prioridade: Prioridade
    resposta_horas: Decimal = Field(gt=0)
    resolucao_horas: Decimal = Field(gt=0)


class NivelIn(BaseModel):
    nivel: int = Field(ge=1, le=9)
    percentual: Decimal = Field(gt=0, le=1000)
    responsavel: str = Field(min_length=3, max_length=120)


class PoliticaIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=3, max_length=120)
    contrato: str | None = Field(default=None, max_length=60)
    cliente_id: int | None = None
    expediente_inicio: str = Field(default="08:00", pattern=r"^\d{2}:\d{2}$")
    expediente_fim: str = Field(default="18:00", pattern=r"^\d{2}:\d{2}$")
    usa_calendario: bool = True
    regras: list[RegraSlaIn] = Field(min_length=4, max_length=4)
    niveis: list[NivelIn] = []
    ativo: bool = True


class ChamadoIn(BaseModel):
    cliente_id: int
    contato: str | None = Field(default=None, max_length=120)
    canal: Canal = "TELEFONE"
    assunto: str = Field(min_length=3, max_length=120)
    descricao: str = Field(min_length=5)
    produto_id: int | None = None
    servico_id: int | None = None
    numero_serie: str | None = Field(default=None, max_length=60)
    nf_origem_id: int | None = None
    formalizacao_id: int | None = None
    foto: str | None = Field(default=None, max_length=500)
    prioridade: Prioridade = "MEDIA"
    politica_id: int | None = None
    aberto_em: datetime | None = None
    motivo_codigo: str | None = Field(default=None, max_length=30)  # claude-2 — V10 AUT-011


class MoverIn(BaseModel):
    estado: Literal["ABERTO", "EM_TRIAGEM", "EM_ATENDIMENTO", "AGUARDANDO_CLIENTE", "RESOLVIDO", "ENCERRADO", "CANCELADO"]
    observacao: str | None = Field(default=None, max_length=1000)


class InteracaoIn(BaseModel):
    tipo: Literal["INTERACAO", "RESPOSTA"] = "INTERACAO"
    canal: Canal | None = None
    resumo: str = Field(min_length=3, max_length=500)


class EscalonarIn(BaseModel):
    responsavel: str = Field(min_length=3, max_length=120)
    motivo: str = Field(min_length=5, max_length=255)


class PecaIn(BaseModel):
    produto_id: int
    quantidade: Decimal = Field(gt=0)


class CriterioIn(BaseModel):
    validacao: str = Field(min_length=3, max_length=120)
    resultado: Literal["PENDENTE", "OK", "NOK", "NA"] = "PENDENTE"
    observacao: str | None = Field(default=None, max_length=255)


class TriagemIn(BaseModel):
    chamado_id: int
    sintoma: str = Field(min_length=3)
    diagnostico_inicial: str | None = None
    pecas: list[PecaIn] = []
    contrato_ativo: str | None = Field(default=None, max_length=60)
    tecnico_id: int | None = None
    criterios: list[CriterioIn] = []


class TriagemAlterarIn(BaseModel):
    sintoma: str = Field(min_length=3)
    diagnostico_inicial: str | None = None
    pecas: list[PecaIn] = []
    contrato_ativo: str | None = Field(default=None, max_length=60)
    tecnico_id: int | None = None
    criterios: list[CriterioIn] = []


class ConcluirTriagemIn(BaseModel):
    decisao: Literal["GARANTIA", "ORCAMENTO", "IMPROCEDENTE"]
    justificativa: str | None = Field(default=None, max_length=500)
    validade_dias: int = Field(default=15, ge=1, le=180)


class ItemOrcamentoIn(BaseModel):
    tipo: Literal["SERVICO", "MATERIAL"]
    servico_id: int | None = None
    produto_id: int | None = None
    descricao: str | None = Field(default=None, max_length=120)
    quantidade: Decimal = Field(gt=0)
    preco_unitario: Decimal | None = Field(default=None, ge=0)


class OrcamentoIn(BaseModel):
    cliente_id: int
    chamado_id: int | None = None
    validade: date
    desconto: Decimal = Field(default=Decimal(0), ge=0)
    observacao: str | None = None
    itens: list[ItemOrcamentoIn] = Field(min_length=1)


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=255)


class AtividadeIn(BaseModel):
    tarefa: str = Field(min_length=3, max_length=160)
    responsavel: str | None = Field(default=None, max_length=120)
    servico_id: int | None = None
    quantidade: Decimal = Field(default=Decimal(1), gt=0)
    horas_previstas: Decimal = Field(default=Decimal(0), ge=0)
    preco_unitario: Decimal = Field(default=Decimal(0), ge=0)


class MaterialIn(BaseModel):
    produto_id: int
    quantidade_prevista: Decimal = Field(gt=0)
    preco_unitario: Decimal | None = Field(default=None, ge=0)
    cobrar: bool = True


class OrdemIn(BaseModel):
    tipo: Literal["AVULSA", "CONTRATO"] = "AVULSA"
    cliente_id: int
    chamado_id: int | None = None
    servico_id: int | None = None
    endereco: str | None = Field(default=None, max_length=255)
    descricao_escopo: str = Field(min_length=5)
    local_id: int | None = None
    atividades: list[AtividadeIn] = []
    materiais: list[MaterialIn] = []


class AgendarIn(BaseModel):
    tecnico_id: int
    inicio: datetime
    fim: datetime
    deslocamento_min: int | None = Field(default=None, ge=0, le=600)


class IniciarIn(BaseModel):
    checklist_id: int | None = None


class ApontamentoIn(BaseModel):
    horas_realizadas: Decimal = Field(ge=0)
    concluida: bool = False
    responsavel: str | None = Field(default=None, max_length=120)


class ConsumoIn(BaseModel):
    itens: list[PecaIn] = Field(min_length=1)


class AceiteIn(BaseModel):
    responsavel_cliente: str = Field(min_length=3, max_length=120)
    assinatura: str = Field(min_length=3)
    pendencias: str | None = Field(default=None, max_length=500)
    observacao: str | None = Field(default=None, max_length=500)


class ItemExecucaoIn(BaseModel):
    id: int
    resultado: Literal["PENDENTE", "OK", "NOK", "NA"] | None = None
    valor_medido: Decimal | None = None
    evidencia: str | None = Field(default=None, max_length=500)


class ExecucaoIn(BaseModel):
    chegada: datetime | None = None
    saida: datetime | None = None
    procedimentos: str | None = None
    medicoes: str | None = None
    fotos_antes: str | None = None
    fotos_depois: str | None = None
    itens: list[ItemExecucaoIn] = []


class TecnicoIn(BaseModel):
    nome: str = Field(min_length=3, max_length=120)
    funcionario_id: int | None = None
    telefone: str | None = Field(default=None, max_length=30)
    regiao_ufs: str = Field(default="", max_length=80)
    habilidades: str = Field(default="", max_length=255)
    jornada_inicio: str = Field(default="08:00", pattern=r"^\d{2}:\d{2}$")
    jornada_fim: str = Field(default="17:00", pattern=r"^\d{2}:\d{2}$")
    deslocamento_padrao_min: int = Field(default=30, ge=0, le=600)
    atende_fim_semana: bool = False
    ativo: bool = True
    local_id: int | None = None  # claude-2 — V10-SER-04: local de estoque do técnico (veículo/kit)


class VisitaIn(BaseModel):
    tecnico_id: int
    cliente_id: int
    endereco: str | None = Field(default=None, max_length=255)
    inicio: datetime
    fim: datetime
    deslocamento_min: int | None = Field(default=None, ge=0, le=600)
    observacao: str | None = Field(default=None, max_length=255)


class FaturarIn(BaseModel):
    os_id: int
    documento: Literal["NFSE", "RECIBO"] = "NFSE"
    condicao_pagamento_id: int | None = None
    natureza_id: int | None = None
    aplicar_retencoes: bool = True


class FaturamentoAlterarIn(BaseModel):
    municipio_servico: str = Field(pattern=r"^\d{7}$")
    discriminacao: str = Field(min_length=5)
    condicao_pagamento_id: int | None = None
    natureza_id: int | None = None
    desconto: Decimal = Field(default=Decimal(0), ge=0)
    iss_retido: bool = False
    retencao_irrf: Decimal = Field(default=Decimal(0), ge=0)
    retencao_pis: Decimal = Field(default=Decimal(0), ge=0)
    retencao_cofins: Decimal = Field(default=Decimal(0), ge=0)
    retencao_csll: Decimal = Field(default=Decimal(0), ge=0)
    retencao_inss: Decimal = Field(default=Decimal(0), ge=0)


class CancelarFatIn(BaseModel):
    motivo: str = Field(min_length=15, max_length=255)


class GarantiaIn(BaseModel):
    cliente_id: int
    servico_id: int | None = None
    produto_id: int | None = None
    numero_serie: str | None = Field(default=None, max_length=60)
    data_inicio: date
    prazo_dias: int = Field(gt=0, le=3650)
    cobertura: str = Field(min_length=5)
    exclusoes: str | None = None


class GarantiaAlterarIn(BaseModel):
    cobertura: str = Field(min_length=5)
    exclusoes: str | None = None


class OcorrenciaIn(BaseModel):
    problema: str = Field(min_length=5, max_length=500)
    data: date = Field(default_factory=date.today)
    chamado_id: int | None = None


class DecisaoIn(BaseModel):
    decisao: Literal["COBERTA", "NAO_COBERTA"]
    justificativa: str | None = Field(default=None, max_length=500)


class PortalChamadoIn(BaseModel):
    assunto: str = Field(min_length=3, max_length=120)
    descricao: str = Field(min_length=5)
    contato: str | None = Field(default=None, max_length=120)
    produto_id: int | None = None
    numero_serie: str | None = Field(default=None, max_length=60)
    prioridade: Prioridade = "MEDIA"
    foto: str | None = Field(default=None, max_length=500)


# ---- carregadores com escopo ---------------------------------------------------------------------

def _da_coligada(db: Session, modelo, id: int, ctx: Contexto, nome: str):
    obj = db.get(modelo, id)
    if obj is None or obj.coligada_id != ctx.coligada.id:
        raise HTTPException(404, f"{nome} não encontrado")
    return obj


def _da_filial(db: Session, modelo, id: int, ctx: Contexto, nome: str):
    obj = db.get(modelo, id)
    if obj is None or obj.coligada_id != ctx.coligada.id or obj.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, f"{nome} não encontrado")
    return obj


def _chamado(db, id, ctx) -> Chamado:
    c = _da_filial(db, Chamado, id, ctx, "Chamado")
    escopo.exigir(db, ctx, "CHAMADOS", Chamado, c.id, {"responsavel_id": Chamado.responsavel_id},
                  "Chamado não encontrado")
    return c


def _ordem(db, id, ctx) -> OrdemServico:
    return _da_filial(db, OrdemServico, id, ctx, "Ordem de serviço")


def _triagem(db: Session, id: int, ctx: Contexto) -> Triagem:
    t = db.get(Triagem, id)
    if t is None:
        raise HTTPException(404, "Triagem não encontrada")
    _chamado(db, t.chamado_id, ctx)
    return t


def _execucao(db: Session, id: int, ctx: Contexto) -> tuple[ExecucaoOS, OrdemServico]:
    e = db.get(ExecucaoOS, id)
    if e is None:
        raise HTTPException(404, "Execução não encontrada")
    return e, _ordem(db, e.os_id, ctx)


def _visita(db: Session, id: int, ctx: Contexto) -> Visita:
    v = db.get(Visita, id)
    if v is None:
        raise HTTPException(404, "Visita não encontrada")
    _da_coligada(db, Tecnico, v.tecnico_id, ctx, "Visita")
    return v


# ---- serialização -----------------------------------------------------------------------------------

def _parceiro_nome(db, id_):
    from app.modules.cadastros.models import Parceiro
    return _nome(db, Parceiro, id_)


def _catalogo_out(s: ServicoCatalogo) -> dict:
    custo = service.custo_catalogo(s)
    return _out(s, custo_componentes=float(custo),
                margem_percentual=float((s.preco_base - custo) * 100 / s.preco_base) if s.preco_base else None,
                componentes=[_out(c) for c in s.componentes])


def _chamado_out(db: Session, c: Chamado, completo: bool = False) -> dict:
    d = _out(c, cliente=_parceiro_nome(db, c.cliente_id), sla=service.situacao_sla(db, c),
             transicoes=list(service.TRANSICOES.get(c.estado, ())))
    if completo:
        d["eventos"] = [_out(e) for e in db.scalars(select(EventoChamado).where(EventoChamado.chamado_id == c.id)
                                                    .order_by(EventoChamado.id))]
        d["escalonamentos"] = [_out(e) for e in db.scalars(select(Escalonamento).where(Escalonamento.chamado_id == c.id)
                                                           .order_by(Escalonamento.id))]
        t = db.scalar(select(Triagem).where(Triagem.chamado_id == c.id))
        d["triagem_id"] = t.id if t else None
        d["ordens"] = [{"id": o.id, "numero": o.numero, "estado": o.estado}
                       for o in db.scalars(select(OrdemServico).where(OrdemServico.chamado_id == c.id))]
    return d


def _triagem_out(db: Session, t: Triagem) -> dict:
    c = db.get(Chamado, t.chamado_id)
    from app.modules.servicos import v10  # claude-2 — V10-SER-01: histórico do item na triagem
    return _out(t, pecas=json.loads(t.pecas or "[]"), chamado_numero=c.numero, cliente=_parceiro_nome(db, c.cliente_id),
                criterios=[_out(x) for x in t.criterios], historico_item=v10.historico_do_item(db, c))


def _orcamento_out(db: Session, o: OrcamentoServico) -> dict:
    return _out(o, cliente=_parceiro_nome(db, o.cliente_id), vencido=o.validade < date.today(),
                itens=[_out(i) for i in o.itens])


def _ordem_out(db: Session, o: OrdemServico, completo: bool = False) -> dict:
    d = _out(o, cliente=_parceiro_nome(db, o.cliente_id), tecnico=_nome(db, Tecnico, o.tecnico_id),
             atividades=[_out(a) for a in o.atividades], materiais=[_out(m) for m in o.materiais])
    if completo:
        d["execucoes"] = [_execucao_out(e) for e in db.scalars(select(ExecucaoOS).where(ExecucaoOS.os_id == o.id)
                                                               .order_by(ExecucaoOS.id))]
        d["visitas"] = [_out(v) for v in db.scalars(select(Visita).where(Visita.os_id == o.id).order_by(Visita.id))]
        d["faltas_material"] = [{**f, "necessario": float(f["necessario"]), "disponivel": float(f["disponivel"])}
                                for f in service.disponibilidade_materiais(db, o)] if o.estado in ("ABERTA", "AGENDADA") else []
        d["faturamentos"] = [{"id": f.id, "numero": f.numero, "estado": f.estado} for f in db.scalars(
            select(FaturamentoServico).where(FaturamentoServico.os_id == o.id))]
    return d


def _execucao_out(e: ExecucaoOS) -> dict:
    return _out(e, itens=[_out(i) for i in e.itens])


def _faturamento_out(db: Session, f: FaturamentoServico) -> dict:
    from app.modules.fiscal.documentos_models import NotaServico
    n = db.get(NotaServico, f.nfse_id) if f.nfse_id else None
    o = db.get(OrdemServico, f.os_id)
    return _out(f, tomador=_parceiro_nome(db, f.tomador_id), os_numero=o.numero, titulos=json.loads(f.titulos or "[]"),
                nfse={"id": n.id, "estado": n.estado, "numero_nfse": n.numero_nfse, "chave": n.chave} if n else None,
                itens=[_out(i) for i in f.itens])


def _garantia_out(db: Session, g: Garantia) -> dict:
    return _out(g, situacao=service.situacao_garantia(g), cliente=_parceiro_nome(db, g.cliente_id),
                dias_restantes=max(0, (g.data_fim - date.today()).days), ocorrencias=[_out(o) for o in g.ocorrencias])


# ---- catálogo (ERP-0279) --------------------------------------------------------------------------------

@router.get("/catalogo")
def listar_catalogo(ativo: bool | None = None, categoria: str | None = None, q: str | None = None,
                    ctx: Contexto = Depends(perm(CAT, "consultar")), db: Session = Depends(get_db)):
    st = select(ServicoCatalogo).where(ServicoCatalogo.coligada_id == ctx.coligada.id)
    if ativo is not None:
        st = st.where(ServicoCatalogo.ativo.is_(ativo))
    if categoria:
        st = st.where(ServicoCatalogo.categoria == categoria)
    if q:
        st = st.where(or_(ServicoCatalogo.codigo.ilike(f"%{q}%"), ServicoCatalogo.descricao.ilike(f"%{q}%")))
    return [_catalogo_out(s) for s in db.scalars(st.order_by(ServicoCatalogo.codigo))]


@router.get("/catalogo/{id}")
def obter_catalogo(id: int, ctx: Contexto = Depends(perm(CAT, "consultar")), db: Session = Depends(get_db)):
    return _catalogo_out(_da_coligada(db, ServicoCatalogo, id, ctx, "Serviço"))


def _gravar_catalogo(db: Session, s: ServicoCatalogo, dados: CatalogoIn, ctx: Contexto) -> None:
    for k, v in dados.model_dump(exclude={"componentes"}).items():
        setattr(s, k, v)
    if s.checklist_id:
        _da_coligada(db, ModeloChecklist, s.checklist_id, ctx, "Checklist")
    service.montar_componentes(db, s, [c.model_dump() for c in dados.componentes])
    service.validar_catalogo(s)


@router.post("/catalogo", status_code=201)
def criar_catalogo(dados: CatalogoIn, ctx: Contexto = Depends(perm(CAT, "incluir")), db: Session = Depends(get_db)):
    if db.scalar(select(ServicoCatalogo.id).where(ServicoCatalogo.coligada_id == ctx.coligada.id,
                                                  ServicoCatalogo.codigo == dados.codigo)):
        raise RegraNegocio(f"Código {dados.codigo} já existe no catálogo")
    s = ServicoCatalogo(coligada_id=ctx.coligada.id)
    _gravar_catalogo(db, s, dados, ctx)
    db.add(s)
    db.commit()
    return _catalogo_out(s)


@router.put("/catalogo/{id}")
def alterar_catalogo(id: int, dados: CatalogoIn, ctx: Contexto = Depends(perm(CAT, "alterar")),
                     db: Session = Depends(get_db)):
    s = _da_coligada(db, ServicoCatalogo, id, ctx, "Serviço")
    _gravar_catalogo(db, s, dados, ctx)
    db.commit()
    return _catalogo_out(s)


@router.delete("/catalogo/{id}", status_code=204)
def excluir_catalogo(id: int, ctx: Contexto = Depends(perm(CAT, "excluir")), db: Session = Depends(get_db)):
    s = _da_coligada(db, ServicoCatalogo, id, ctx, "Serviço")
    if service.servico_em_uso(db, s):
        raise RegraNegocio(f"Serviço {s.codigo} já usado em chamado, orçamento ou OS: inative em vez de excluir")
    db.delete(s)
    db.commit()
    return Response(status_code=204)


@router.get("/checklists")
def listar_checklists(ctx: Contexto = Depends(perm(CAT, "consultar")), db: Session = Depends(get_db)):
    return [_out(c, itens=json.loads(c.itens)) for c in db.scalars(
        select(ModeloChecklist).where(ModeloChecklist.coligada_id == ctx.coligada.id).order_by(ModeloChecklist.descricao))]


@router.get("/checklists/{id}")
def obter_checklist(id: int, ctx: Contexto = Depends(perm(CAT, "consultar")), db: Session = Depends(get_db)):
    c = _da_coligada(db, ModeloChecklist, id, ctx, "Checklist")
    return _out(c, itens=json.loads(c.itens))


@router.post("/checklists", status_code=201)
def criar_checklist(dados: ChecklistIn, ctx: Contexto = Depends(perm(CAT, "incluir")), db: Session = Depends(get_db)):
    itens = [i.model_dump(mode="json") for i in dados.itens]
    service.validar_checklist(itens)
    c = ModeloChecklist(coligada_id=ctx.coligada.id, descricao=dados.descricao, categoria=dados.categoria,
                        ativo=dados.ativo, itens=json.dumps(itens, ensure_ascii=False))
    db.add(c)
    db.commit()
    return _out(c, itens=itens)


@router.put("/checklists/{id}")
def alterar_checklist(id: int, dados: ChecklistIn, ctx: Contexto = Depends(perm(CAT, "alterar")),
                      db: Session = Depends(get_db)):
    c = _da_coligada(db, ModeloChecklist, id, ctx, "Checklist")
    itens = [i.model_dump(mode="json") for i in dados.itens]
    service.validar_checklist(itens)
    c.descricao, c.categoria, c.ativo, c.itens = dados.descricao, dados.categoria, dados.ativo, json.dumps(itens, ensure_ascii=False)
    db.commit()
    return _out(c, itens=itens)


# ---- SLA (ERP-0289) ------------------------------------------------------------------------------------

def _politica_out(p: PoliticaSla) -> dict:
    return _out(p, regras=json.loads(p.regras), niveis=json.loads(p.niveis or "[]"))


def _gravar_politica(db: Session, p: PoliticaSla, dados: PoliticaIn, ctx: Contexto) -> None:
    regras = [{**r.model_dump(), "resposta_horas": float(r.resposta_horas), "resolucao_horas": float(r.resolucao_horas)}
              for r in dados.regras]
    niveis = [{**n.model_dump(), "percentual": float(n.percentual)} for n in dados.niveis]
    service.validar_politica([{**r, "resposta_horas": Decimal(str(r["resposta_horas"])),
                               "resolucao_horas": Decimal(str(r["resolucao_horas"]))} for r in regras],
                             [{**n, "percentual": Decimal(str(n["percentual"]))} for n in niveis])
    if dados.cliente_id:
        service.parceiro(db, dados.cliente_id, ctx.coligada.id)
    service.Calendario(db, None, dados.expediente_inicio, dados.expediente_fim, True)
    for k, v in dados.model_dump(exclude={"regras", "niveis"}).items():
        setattr(p, k, v)
    p.regras, p.niveis = json.dumps(regras), json.dumps(niveis, ensure_ascii=False)


@router.get("/sla/politicas")
def listar_politicas(ctx: Contexto = Depends(perm(SLA, "consultar")), db: Session = Depends(get_db)):
    return [_politica_out(p) for p in db.scalars(select(PoliticaSla).where(PoliticaSla.coligada_id == ctx.coligada.id)
                                                 .order_by(PoliticaSla.codigo))]


@router.get("/sla/politicas/{id}")
def obter_politica(id: int, ctx: Contexto = Depends(perm(SLA, "consultar")), db: Session = Depends(get_db)):
    return _politica_out(_da_coligada(db, PoliticaSla, id, ctx, "Política"))


@router.post("/sla/politicas", status_code=201)
def criar_politica(dados: PoliticaIn, ctx: Contexto = Depends(perm(SLA, "incluir")), db: Session = Depends(get_db)):
    if db.scalar(select(PoliticaSla.id).where(PoliticaSla.coligada_id == ctx.coligada.id,
                                              PoliticaSla.codigo == dados.codigo)):
        raise RegraNegocio(f"Política {dados.codigo} já existe")
    p = PoliticaSla(coligada_id=ctx.coligada.id)
    _gravar_politica(db, p, dados, ctx)
    db.add(p)
    db.commit()
    return _politica_out(p)


@router.put("/sla/politicas/{id}")
def alterar_politica(id: int, dados: PoliticaIn, ctx: Contexto = Depends(perm(SLA, "alterar")),
                     db: Session = Depends(get_db)):
    p = _da_coligada(db, PoliticaSla, id, ctx, "Política")
    _gravar_politica(db, p, dados, ctx)
    db.commit()
    return _politica_out(p)


@router.get("/sla/painel")
def painel_sla(ctx: Contexto = Depends(perm(SLA, "consultar")), db: Session = Depends(get_db)):
    abertos = db.scalars(select(Chamado).where(Chamado.coligada_id == ctx.coligada.id,
                                               Chamado.filial_id.in_(ctx.filiais_ids),
                                               Chamado.estado.not_in(service.CHAMADO_FECHADO)))
    linhas = [{"id": c.id, "numero": c.numero, "assunto": c.assunto, "cliente": _parceiro_nome(db, c.cliente_id),
               "prioridade": c.prioridade, "estado": c.estado, "contrato": _nome(db, PoliticaSla, c.politica_id, "contrato"),
               **service.situacao_sla(db, c)} for c in abertos]
    from app.modules.servicos import v10  # claude-2 — V10-SER-05: criticidade e recorrência ordenam o alerta
    for x in linhas:
        x["alerta"] = v10.pontuar_alerta_sla(db.get(Chamado, x["id"]), x)
    linhas.sort(key=lambda x: (-x["alerta"]["pontuacao"], -x["percentual_consumido"]))
    return {"chamados": linhas, "violados": sum(1 for x in linhas if x["violacao_resolucao"] or x["violacao_resposta"]),
            "em_risco": sum(1 for x in linhas if 80 <= x["percentual_consumido"] < 100)}


@router.post("/sla/verificar")
def verificar_sla(ctx: Contexto = Depends(perm(SLA, "alterar")), db: Session = Depends(get_db)):
    feitos = service.verificar_sla(db, ctx.coligada.id, ctx.filiais_ids)
    db.commit()
    return {"escalonados": feitos}


@router.get("/sla/simular")
def simular_prazo(a_partir: datetime, horas: Decimal, politica_id: int | None = None,
                  ctx: Contexto = Depends(perm(SLA, "consultar")), db: Session = Depends(get_db)):
    p = _da_coligada(db, PoliticaSla, politica_id, ctx, "Política") if politica_id else None
    cal = service.Calendario(db, ctx.filial.id if ctx.filial else None, p.expediente_inicio if p else "08:00",
                             p.expediente_fim if p else "18:00", p.usa_calendario if p else True)
    return {"a_partir": a_partir, "horas": float(horas), "prazo": cal.somar(a_partir, int(horas * 60))}


@router.post("/chamados/{id}/escalonar")
def escalonar(id: int, dados: EscalonarIn, ctx: Contexto = Depends(perm(SLA, "alterar")), db: Session = Depends(get_db)):
    c = _chamado(db, id, ctx)
    e = service.escalonar(db, c, c.nivel_escalonamento + 1, dados.responsavel, dados.motivo, False)
    db.commit()
    return _out(e)


# ---- chamados (ERP-0280) --------------------------------------------------------------------------------

@router.get("/chamados")
def listar_chamados(estado: str | None = None, prioridade: str | None = None, cliente_id: int | None = None,
                    q: str | None = None, pag: Pagina = Depends(pagina), ctx: Contexto = Depends(perm(CHA, "consultar")),
                    db: Session = Depends(get_db)):
    st = select(Chamado).where(Chamado.coligada_id == ctx.coligada.id, Chamado.filial_id.in_(ctx.filiais_ids))
    clausula = escopo.condicao(db, ctx, "CHAMADOS", {"responsavel_id": Chamado.responsavel_id})
    if clausula is not None:  # escopo por registro: o técnico só vê os chamados dele
        st = st.where(clausula)
    if estado:
        st = st.where(Chamado.estado == estado)
    if prioridade:
        st = st.where(Chamado.prioridade == prioridade)
    if cliente_id:
        st = st.where(Chamado.cliente_id == cliente_id)
    if q:
        st = st.where(or_(Chamado.assunto.ilike(f"%{q}%"), Chamado.numero_serie.ilike(f"%{q}%")))
    return [_chamado_out(db, c) for c in pag.aplicar(db, st.order_by(Chamado.id.desc()))]


@router.get("/chamados/kanban")
def kanban_chamados(ctx: Contexto = Depends(perm(CHA, "consultar")), db: Session = Depends(get_db)):
    chamados = [_chamado_out(db, c) for c in db.scalars(select(Chamado).where(
        Chamado.coligada_id == ctx.coligada.id, Chamado.filial_id.in_(ctx.filiais_ids),
        or_(Chamado.estado.not_in(("ENCERRADO", "CANCELADO")), Chamado.atualizado_em >= datetime.now().replace(day=1)))
        .order_by(Chamado.id))]
    ordem = {p: i for i, p in enumerate(("CRITICA", "ALTA", "MEDIA", "BAIXA"))}
    return {"transicoes": {k: list(v) for k, v in service.TRANSICOES.items()},
            "colunas": [{"estado": e, "cards": sorted([c for c in chamados if c["estado"] == e],
                                                      key=lambda c: (ordem[c["prioridade"]], c["id"]))}
                        for e in service.TRANSICOES]}


@router.get("/chamados/{id}")
def obter_chamado(id: int, ctx: Contexto = Depends(perm(CHA, "consultar")), db: Session = Depends(get_db)):
    return _chamado_out(db, _chamado(db, id, ctx), completo=True)


def _politica_valida(db: Session, politica_id: int | None, ctx: Contexto) -> None:
    if politica_id:
        p = db.get(PoliticaSla, politica_id)
        if p is None or p.coligada_id != ctx.coligada.id or not p.ativo:
            raise RegraNegocio("Política de SLA não encontrada ou inativa")


@router.post("/chamados", status_code=201)
def criar_chamado(dados: ChamadoIn, ctx: Contexto = Depends(perm(CHA, "incluir")), db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    _politica_valida(db, dados.politica_id, ctx)
    c = Chamado(coligada_id=ctx.coligada.id, filial_id=filial.id, responsavel_id=ctx.usuario.id,
                **dados.model_dump(exclude={"aberto_em"}))
    service.abrir_chamado(db, c, dados.aberto_em)
    db.commit()
    return _chamado_out(db, c, completo=True)


@router.put("/chamados/{id}")
def alterar_chamado(id: int, dados: ChamadoIn, ctx: Contexto = Depends(perm(CHA, "alterar")),
                    db: Session = Depends(get_db)):
    c = _chamado(db, id, ctx)
    _politica_valida(db, dados.politica_id, ctx)
    service.alterar_chamado(db, c, dados.model_dump(exclude={"aberto_em", "canal"}))
    db.commit()
    return _chamado_out(db, c, completo=True)


@router.post("/chamados/{id}/mover")
def mover_chamado(id: int, dados: MoverIn, ctx: Contexto = Depends(perm(CHA, "alterar")), db: Session = Depends(get_db)):
    c = _chamado(db, id, ctx)
    if dados.estado == "CANCELADO":
        ctx.exigir(CHA, "cancelar")
    if dados.estado == "ENCERRADO":
        ctx.exigir(CHA, "encerrar")
    service.mover_chamado(db, c, dados.estado, dados.observacao)
    db.commit()
    return _chamado_out(db, c, completo=True)


@router.post("/chamados/{id}/eventos", status_code=201)
def interagir(id: int, dados: InteracaoIn, ctx: Contexto = Depends(perm(CHA, "alterar")), db: Session = Depends(get_db)):
    c = _chamado(db, id, ctx)
    e = service.interagir(db, c, dados.tipo, dados.canal, dados.resumo)
    db.commit()
    return _out(e)


# ---- triagem (ERP-0281) -------------------------------------------------------------------------------------

@router.get("/triagens")
def listar_triagens(estado: str | None = None, ctx: Contexto = Depends(perm(CHA, "consultar")),
                    db: Session = Depends(get_db)):
    st = select(Triagem).join(Chamado, Chamado.id == Triagem.chamado_id).where(
        Chamado.coligada_id == ctx.coligada.id, Chamado.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(Triagem.estado == estado)
    return [_triagem_out(db, t) for t in db.scalars(st.order_by(Triagem.id.desc()))]


@router.get("/triagens/{id}")
def obter_triagem(id: int, ctx: Contexto = Depends(perm(CHA, "consultar")), db: Session = Depends(get_db)):
    return _triagem_out(db, _triagem(db, id, ctx))


@router.post("/triagens", status_code=201)
def criar_triagem(dados: TriagemIn, ctx: Contexto = Depends(perm(CHA, "alterar")), db: Session = Depends(get_db)):
    c = _chamado(db, dados.chamado_id, ctx)
    t = Triagem(chamado_id=c.id, sintoma=dados.sintoma, diagnostico_inicial=dados.diagnostico_inicial,
                pecas=json.dumps([p.model_dump(mode="json") for p in dados.pecas]),
                contrato_ativo=dados.contrato_ativo, tecnico_id=dados.tecnico_id)
    service.abrir_triagem(db, c, t, [x.model_dump() for x in dados.criterios])
    db.commit()
    return _triagem_out(db, t)


@router.put("/triagens/{id}")
def alterar_triagem(id: int, dados: TriagemAlterarIn, ctx: Contexto = Depends(perm(CHA, "alterar")),
                    db: Session = Depends(get_db)):
    t = _triagem(db, id, ctx)
    campos = dados.model_dump(exclude={"criterios", "pecas"})
    campos["pecas"] = json.dumps([p.model_dump(mode="json") for p in dados.pecas])
    service.atualizar_triagem(db, t, campos, [x.model_dump() for x in dados.criterios])
    db.commit()
    return _triagem_out(db, t)


@router.post("/triagens/{id}/concluir")
def concluir_triagem(id: int, dados: ConcluirTriagemIn, ctx: Contexto = Depends(perm(CHA, "alterar")),
                     db: Session = Depends(get_db)):
    t = _triagem(db, id, ctx)
    service.concluir_triagem(db, t, dados.decisao, dados.justificativa, dados.validade_dias, ctx.usuario.id)
    db.commit()
    return _triagem_out(db, t)


# ---- orçamento (ERP-0282) --------------------------------------------------------------------------------------

@router.get("/orcamentos")
def listar_orcamentos(estado: str | None = None, cliente_id: int | None = None,
                      ctx: Contexto = Depends(perm(ORC, "consultar")), db: Session = Depends(get_db)):
    st = select(OrcamentoServico).where(OrcamentoServico.coligada_id == ctx.coligada.id,
                                        OrcamentoServico.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(OrcamentoServico.estado == estado)
    if cliente_id:
        st = st.where(OrcamentoServico.cliente_id == cliente_id)
    return [_orcamento_out(db, o) for o in db.scalars(st.order_by(OrcamentoServico.id.desc()))]


@router.get("/orcamentos/{id}")
def obter_orcamento(id: int, ctx: Contexto = Depends(perm(ORC, "consultar")), db: Session = Depends(get_db)):
    return _orcamento_out(db, _da_filial(db, OrcamentoServico, id, ctx, "Orçamento"))


@router.post("/orcamentos", status_code=201)
def criar_orcamento(dados: OrcamentoIn, ctx: Contexto = Depends(perm(ORC, "incluir")), db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    o = OrcamentoServico(coligada_id=ctx.coligada.id, filial_id=filial.id,
                         **dados.model_dump(exclude={"itens"}))
    service.salvar_orcamento(db, o, [i.model_dump() for i in dados.itens], novo=True)
    db.commit()
    return _orcamento_out(db, o)


@router.put("/orcamentos/{id}")
def alterar_orcamento(id: int, dados: OrcamentoIn, ctx: Contexto = Depends(perm(ORC, "alterar")),
                      db: Session = Depends(get_db)):
    o = _da_filial(db, OrcamentoServico, id, ctx, "Orçamento")
    if o.estado != "RASCUNHO":
        raise RegraNegocio("Só orçamento em rascunho é alterado")
    for k, v in dados.model_dump(exclude={"itens"}).items():
        setattr(o, k, v)
    service.salvar_orcamento(db, o, [i.model_dump() for i in dados.itens])
    db.commit()
    return _orcamento_out(db, o)


@router.post("/orcamentos/{id}/enviar")
def enviar_orcamento(id: int, ctx: Contexto = Depends(perm(ORC, "alterar")), db: Session = Depends(get_db)):
    o = service.enviar_orcamento(_da_filial(db, OrcamentoServico, id, ctx, "Orçamento"))
    db.commit()
    return _orcamento_out(db, o)


@router.post("/orcamentos/{id}/aprovar")
def aprovar_orcamento(id: int, ctx: Contexto = Depends(perm(ORC, "aprovar")), db: Session = Depends(get_db)):
    o = _da_filial(db, OrcamentoServico, id, ctx, "Orçamento")
    os_ = service.aprovar_orcamento(db, o)
    db.commit()
    return {**_orcamento_out(db, o), "os": {"id": os_.id, "numero": os_.numero}}


@router.post("/orcamentos/{id}/reprovar")
def reprovar_orcamento(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(ORC, "aprovar")),
                       db: Session = Depends(get_db)):
    o = service.reprovar_orcamento(db, _da_filial(db, OrcamentoServico, id, ctx, "Orçamento"), dados.motivo)
    db.commit()
    return _orcamento_out(db, o)


@router.post("/orcamentos/{id}/cancelar")
def cancelar_orcamento(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(ORC, "cancelar")),
                       db: Session = Depends(get_db)):
    o = _da_filial(db, OrcamentoServico, id, ctx, "Orçamento")
    if o.estado not in ("RASCUNHO", "ENVIADO"):
        raise RegraNegocio(f"Orçamento {o.estado.lower()} não pode ser cancelado")
    o.estado, o.motivo = "CANCELADO", dados.motivo
    db.commit()
    return _orcamento_out(db, o)


# ---- ordens de serviço (ERP-0283) e execução (ERP-0285) ------------------------------------------------------------

@router.get("/ordens")
def listar_ordens(estado: str | None = None, tecnico_id: int | None = None, cliente_id: int | None = None,
                  ctx: Contexto = Depends(perm(OS, "consultar")), db: Session = Depends(get_db)):
    st = select(OrdemServico).where(OrdemServico.coligada_id == ctx.coligada.id,
                                    OrdemServico.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(OrdemServico.estado == estado)
    if tecnico_id:
        st = st.where(OrdemServico.tecnico_id == tecnico_id)
    if cliente_id:
        st = st.where(OrdemServico.cliente_id == cliente_id)
    return [_ordem_out(db, o) for o in db.scalars(st.order_by(OrdemServico.id.desc()).limit(500))]


@router.get("/ordens/{id}")
def obter_ordem(id: int, ctx: Contexto = Depends(perm(OS, "consultar")), db: Session = Depends(get_db)):
    return _ordem_out(db, _ordem(db, id, ctx), completo=True)


def _montar_os(db: Session, o: OrdemServico, dados: OrdemIn, ctx: Contexto) -> None:
    from app.modules.estoque.models import LocalEstoque
    if dados.chamado_id:
        c = _chamado(db, dados.chamado_id, ctx)
        if c.cliente_id != dados.cliente_id:
            raise RegraNegocio("O chamado é de outro cliente")
    if dados.local_id:
        local = db.get(LocalEstoque, dados.local_id)
        if local is None or local.filial_id != o.filial_id:
            raise RegraNegocio("Local de estoque não pertence à filial da OS")
    for k, v in dados.model_dump(exclude={"atividades", "materiais"}).items():
        setattr(o, k, v)
    o.local_id = o.local_id or service.local_padrao(db, o.filial_id)
    o.atividades.clear()
    o.materiais.clear()
    for a in dados.atividades:
        if a.servico_id:
            s = service.servico(db, a.servico_id, ctx.coligada.id)
            a.preco_unitario = a.preco_unitario or s.preco_base
            a.horas_previstas = a.horas_previstas or s.prazo_padrao_horas
        o.atividades.append(AtividadeOS(**a.model_dump()))
    for m in dados.materiais:
        p = service.produto(db, m.produto_id, ctx.coligada.id)
        o.materiais.append(MaterialOS(produto_id=p.id, quantidade_prevista=m.quantidade_prevista,
                                      preco_unitario=m.preco_unitario if m.preco_unitario is not None else p.preco_venda,
                                      cobrar=m.cobrar))


@router.post("/ordens", status_code=201)
def criar_ordem(dados: OrdemIn, ctx: Contexto = Depends(perm(OS, "incluir")), db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    o = OrdemServico(coligada_id=ctx.coligada.id, filial_id=filial.id)
    _montar_os(db, o, dados, ctx)
    service.criar_os(db, o)
    db.commit()
    return _ordem_out(db, o, completo=True)


@router.put("/ordens/{id}")
def alterar_ordem(id: int, dados: OrdemIn, ctx: Contexto = Depends(perm(OS, "alterar")), db: Session = Depends(get_db)):
    o = _ordem(db, id, ctx)
    if o.estado not in ("ABERTA", "AGENDADA"):
        raise RegraNegocio(f"OS {o.estado.lower()}: altere pelo apontamento")
    if o.tipo in ("GARANTIA", "ORCAMENTO"):
        raise RegraNegocio(f"OS de {o.tipo.lower()} segue a triagem/orçamento de origem")
    _montar_os(db, o, dados, ctx)
    db.commit()
    return _ordem_out(db, o, completo=True)


@router.post("/ordens/{id}/agendar")
def agendar_ordem(id: int, dados: AgendarIn, ctx: Contexto = Depends(perm(OS, "alterar")), db: Session = Depends(get_db)):
    o = _ordem(db, id, ctx)
    service.agendar_os(db, o, dados.tecnico_id, dados.inicio, dados.fim, dados.deslocamento_min)
    db.commit()
    return _ordem_out(db, o, completo=True)


@router.post("/ordens/{id}/iniciar")
def iniciar_ordem(id: int, dados: IniciarIn, ctx: Contexto = Depends(perm(OS, "executar")), db: Session = Depends(get_db)):
    o = _ordem(db, id, ctx)
    e = service.iniciar_os(db, o, dados.checklist_id)
    db.commit()
    return _execucao_out(e)


@router.put("/ordens/{id}/atividades/{atividade_id}")
def apontar(id: int, atividade_id: int, dados: ApontamentoIn, ctx: Contexto = Depends(perm(OS, "executar")),
            db: Session = Depends(get_db)):
    o = _ordem(db, id, ctx)
    a = next((x for x in o.atividades if x.id == atividade_id), None)
    if a is None:
        raise HTTPException(404, "Atividade não encontrada")
    service.apontar_atividade(o, a, dados.horas_realizadas, dados.concluida, dados.responsavel)
    db.commit()
    return _out(a)


@router.post("/ordens/{id}/consumir")
def consumir(id: int, dados: ConsumoIn, ctx: Contexto = Depends(perm(OS, "executar")), db: Session = Depends(get_db)):
    o = _ordem(db, id, ctx)
    service.consumir(db, o, [i.model_dump() for i in dados.itens])
    db.commit()
    return _ordem_out(db, o)


@router.post("/ordens/{id}/devolver-material")
def devolver_material(id: int, dados: PecaIn, ctx: Contexto = Depends(perm(OS, "executar")),
                      db: Session = Depends(get_db)):
    o = _ordem(db, id, ctx)
    service.devolver_material(db, o, dados.produto_id, dados.quantidade)
    db.commit()
    return _ordem_out(db, o)


@router.post("/ordens/{id}/aceitar")
def aceitar_ordem(id: int, dados: AceiteIn, ctx: Contexto = Depends(perm(OS, "aprovar")), db: Session = Depends(get_db)):
    o = _ordem(db, id, ctx)
    service.aceitar_os(db, o, dados.responsavel_cliente, dados.assinatura, dados.pendencias, dados.observacao)
    db.commit()
    return _ordem_out(db, o, completo=True)


@router.post("/ordens/{id}/cancelar")
def cancelar_ordem(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(OS, "cancelar")), db: Session = Depends(get_db)):
    o = _ordem(db, id, ctx)
    service.cancelar_os(db, o, dados.motivo)
    db.commit()
    return _ordem_out(db, o, completo=True)


@router.get("/execucoes")
def listar_execucoes(estado: str | None = None, ctx: Contexto = Depends(perm(OS, "consultar")),
                     db: Session = Depends(get_db)):
    st = select(ExecucaoOS, OrdemServico).join(OrdemServico, OrdemServico.id == ExecucaoOS.os_id).where(
        OrdemServico.coligada_id == ctx.coligada.id, OrdemServico.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(ExecucaoOS.estado == estado)
    return [{**_execucao_out(e), "os_numero": o.numero, "os_estado": o.estado, "cliente": _parceiro_nome(db, o.cliente_id),
             "tecnico": _nome(db, Tecnico, e.tecnico_id), "materiais": [_out(m) for m in o.materiais]}
            for e, o in db.execute(st.order_by(ExecucaoOS.id.desc()))]


@router.get("/execucoes/{id}")
def obter_execucao(id: int, ctx: Contexto = Depends(perm(OS, "consultar")), db: Session = Depends(get_db)):
    e, o = _execucao(db, id, ctx)
    return {**_execucao_out(e), "os_numero": o.numero, "os_estado": o.estado, "materiais": [_out(m) for m in o.materiais]}


@router.put("/execucoes/{id}")
def alterar_execucao(id: int, dados: ExecucaoIn, ctx: Contexto = Depends(perm(OS, "executar")),
                     db: Session = Depends(get_db)):
    e, _ = _execucao(db, id, ctx)
    service.atualizar_execucao(e, dados.model_dump(exclude={"itens"}, exclude_unset=True),
                               [i.model_dump(exclude_unset=True) for i in dados.itens])
    db.commit()
    return _execucao_out(e)


@router.post("/execucoes/{id}/concluir")
def concluir_execucao(id: int, ctx: Contexto = Depends(perm(OS, "executar")), db: Session = Depends(get_db)):
    e, o = _execucao(db, id, ctx)
    service.concluir_execucao(db, o, e)
    db.commit()
    return _ordem_out(db, o, completo=True)


# ---- técnicos e agenda (ERP-0284) ------------------------------------------------------------------------------

@router.get("/tecnicos")
def listar_tecnicos(ativo: bool | None = None, ctx: Contexto = Depends(perm(AGE, "consultar")),
                    db: Session = Depends(get_db)):
    st = select(Tecnico).where(Tecnico.coligada_id == ctx.coligada.id)
    if ativo is not None:
        st = st.where(Tecnico.ativo.is_(ativo))
    return [_out(t) for t in db.scalars(st.order_by(Tecnico.nome))]


@router.get("/tecnicos/{id}")
def obter_tecnico(id: int, ctx: Contexto = Depends(perm(AGE, "consultar")), db: Session = Depends(get_db)):
    return _out(_da_coligada(db, Tecnico, id, ctx, "Técnico"))


def _gravar_tecnico(db: Session, t: Tecnico, dados: TecnicoIn, ctx: Contexto) -> None:
    for k, v in dados.model_dump().items():
        if k == "local_id" and k not in dados.model_fields_set:
            continue  # claude-2 — V10-SER-04: quem não informa o local não apaga o já cadastrado
        setattr(t, k, v)
    if t.local_id:
        from app.modules.estoque.models import LocalEstoque
        loc = db.get(LocalEstoque, t.local_id)
        if loc is None or loc.filial_id not in [x.id for x in ctx.filiais_permitidas]:
            raise RegraNegocio("Local de estoque do técnico não encontrado nas suas filiais")
    t.regiao_ufs = ",".join(x.strip().upper() for x in t.regiao_ufs.split(",") if x.strip())
    t.habilidades = ",".join(x.strip().upper() for x in t.habilidades.split(",") if x.strip())
    if t.funcionario_id:
        from app.modules.folha.models import Funcionario
        f = db.get(Funcionario, t.funcionario_id)
        if f is None or f.filial_id not in [x.id for x in ctx.filiais_permitidas]:
            raise RegraNegocio("Funcionário não encontrado")
    service.validar_tecnico(t)


@router.post("/tecnicos", status_code=201)
def criar_tecnico(dados: TecnicoIn, ctx: Contexto = Depends(perm(AGE, "incluir")), db: Session = Depends(get_db)):
    t = Tecnico(coligada_id=ctx.coligada.id)
    _gravar_tecnico(db, t, dados, ctx)
    db.add(t)
    db.commit()
    return _out(t)


@router.put("/tecnicos/{id}")
def alterar_tecnico(id: int, dados: TecnicoIn, ctx: Contexto = Depends(perm(AGE, "alterar")),
                    db: Session = Depends(get_db)):
    t = _da_coligada(db, Tecnico, id, ctx, "Técnico")
    _gravar_tecnico(db, t, dados, ctx)
    db.commit()
    return _out(t)


@router.get("/tecnicos/{id}/disponibilidade")
def disponibilidade(id: int, data: date, ctx: Contexto = Depends(perm(AGE, "consultar")), db: Session = Depends(get_db)):
    t = _da_coligada(db, Tecnico, id, ctx, "Técnico")
    filial = ctx.filial or (ctx.filiais_permitidas[0] if ctx.filiais_permitidas else None)
    return service.disponibilidade(db, t, filial.id if filial else None, data)


@router.get("/visitas")
def listar_visitas(tecnico_id: int | None = None, de: date | None = None, ate: date | None = None,
                   estado: str | None = None, ctx: Contexto = Depends(perm(AGE, "consultar")),
                   db: Session = Depends(get_db)):
    st = select(Visita).join(Tecnico, Tecnico.id == Visita.tecnico_id).where(Tecnico.coligada_id == ctx.coligada.id)
    if tecnico_id:
        st = st.where(Visita.tecnico_id == tecnico_id)
    if de:
        st = st.where(Visita.inicio >= datetime.combine(de, datetime.min.time()))
    if ate:
        st = st.where(Visita.inicio <= datetime.combine(ate, datetime.max.time()))
    if estado:
        st = st.where(Visita.estado == estado)
    saida = []
    for v in db.scalars(st.order_by(Visita.inicio)):
        o = db.get(OrdemServico, v.os_id) if v.os_id else None
        saida.append(_out(v, tecnico=_nome(db, Tecnico, v.tecnico_id), cliente=_parceiro_nome(db, v.cliente_id),
                          os_numero=o.numero if o else None))
    return saida


@router.post("/visitas", status_code=201)
def criar_visita(dados: VisitaIn, ctx: Contexto = Depends(perm(AGE, "incluir")), db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    v = Visita(**dados.model_dump())
    service.agendar_visita(db, v, filial.id, ctx.coligada.id, None)
    db.commit()
    return _out(v)


@router.post("/visitas/{id}/cancelar")
def cancelar_visita(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(AGE, "alterar")), db: Session = Depends(get_db)):
    v = _visita(db, id, ctx)
    if v.estado != "AGENDADA":
        raise RegraNegocio(f"Visita {v.estado.lower()}")
    if v.os_id:
        o = db.get(OrdemServico, v.os_id)
        if o.estado == "AGENDADA":
            o.estado, o.agendamento_inicio, o.agendamento_fim = "ABERTA", None, None
    v.estado, v.observacao = "CANCELADA", dados.motivo
    db.commit()
    return _out(v)


# ---- faturamento (ERP-0287) -----------------------------------------------------------------------------------

@router.get("/faturamentos")
def listar_faturamentos(estado: str | None = None, ctx: Contexto = Depends(perm(FAT, "consultar")),
                        db: Session = Depends(get_db)):
    st = select(FaturamentoServico).where(FaturamentoServico.coligada_id == ctx.coligada.id,
                                          FaturamentoServico.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(FaturamentoServico.estado == estado)
    return [_faturamento_out(db, f) for f in db.scalars(st.order_by(FaturamentoServico.id.desc()))]


@router.get("/faturamentos/pendentes")
def os_a_faturar(ctx: Contexto = Depends(perm(FAT, "consultar")), db: Session = Depends(get_db)):
    return [_ordem_out(db, o) for o in db.scalars(select(OrdemServico).where(
        OrdemServico.coligada_id == ctx.coligada.id, OrdemServico.filial_id.in_(ctx.filiais_ids),
        OrdemServico.estado == "ACEITA").order_by(OrdemServico.id))]


@router.get("/faturamentos/{id}")
def obter_faturamento(id: int, ctx: Contexto = Depends(perm(FAT, "consultar")), db: Session = Depends(get_db)):
    return _faturamento_out(db, _da_filial(db, FaturamentoServico, id, ctx, "Faturamento"))


@router.post("/faturamentos", status_code=201)
def criar_faturamento(dados: FaturarIn, ctx: Contexto = Depends(perm(FAT, "incluir")), db: Session = Depends(get_db)):
    o = _ordem(db, dados.os_id, ctx)
    f = service.preparar_faturamento(db, o, dados.documento, dados.condicao_pagamento_id, dados.natureza_id,
                                     dados.aplicar_retencoes)
    db.commit()
    return _faturamento_out(db, f)


@router.put("/faturamentos/{id}")
def alterar_faturamento(id: int, dados: FaturamentoAlterarIn, ctx: Contexto = Depends(perm(FAT, "alterar")),
                        db: Session = Depends(get_db)):
    f = _da_filial(db, FaturamentoServico, id, ctx, "Faturamento")
    if f.estado not in ("RASCUNHO", "REJEITADO") or f.nfse_id:
        raise RegraNegocio("Só faturamento em rascunho, ainda sem NFS-e gerada, é alterado")
    for k, v in dados.model_dump().items():
        setattr(f, k, v)
    service.totalizar_faturamento(f)
    db.commit()
    return _faturamento_out(db, f)


@router.post("/faturamentos/{id}/emitir")
def emitir_faturamento(id: int, ctx: Contexto = Depends(perm(FAT, "faturar")), db: Session = Depends(get_db)):
    f = service.emitir_faturamento(db, _da_filial(db, FaturamentoServico, id, ctx, "Faturamento"))
    db.commit()
    return _faturamento_out(db, f)


@router.post("/faturamentos/{id}/cancelar")
def cancelar_faturamento(id: int, dados: CancelarFatIn, ctx: Contexto = Depends(perm(FAT, "cancelar")),
                         db: Session = Depends(get_db)):
    f = service.cancelar_faturamento(db, _da_filial(db, FaturamentoServico, id, ctx, "Faturamento"), dados.motivo)
    db.commit()
    return _faturamento_out(db, f)


# ---- garantias (ERP-0288) -----------------------------------------------------------------------------------

@router.get("/garantias")
def listar_garantias(situacao: str | None = None, cliente_id: int | None = None,
                     ctx: Contexto = Depends(perm(GAR, "consultar")), db: Session = Depends(get_db)):
    st = select(Garantia).where(Garantia.coligada_id == ctx.coligada.id)
    if cliente_id:
        st = st.where(Garantia.cliente_id == cliente_id)
    saida = [_garantia_out(db, g) for g in db.scalars(st.order_by(Garantia.data_fim))]
    return [g for g in saida if not situacao or g["situacao"] == situacao]


@router.get("/garantias/elegibilidade")
def elegibilidade(cliente_id: int, produto_id: int | None = None, servico_id: int | None = None,
                  numero_serie: str | None = None, ctx: Contexto = Depends(perm(GAR, "consultar")),
                  db: Session = Depends(get_db)):
    return service.elegibilidade(db, ctx.coligada.id, cliente_id, produto_id, servico_id, numero_serie)


@router.get("/garantias/{id}")
def obter_garantia(id: int, ctx: Contexto = Depends(perm(GAR, "consultar")), db: Session = Depends(get_db)):
    return _garantia_out(db, _da_coligada(db, Garantia, id, ctx, "Garantia"))


@router.post("/garantias", status_code=201)
def criar_garantia(dados: GarantiaIn, ctx: Contexto = Depends(perm(GAR, "incluir")), db: Session = Depends(get_db)):
    if dados.servico_id:
        service.servico(db, dados.servico_id, ctx.coligada.id, exigir_ativo=False)
    if dados.produto_id:
        service.produto(db, dados.produto_id, ctx.coligada.id)
    g = service.criar_garantia(db, Garantia(coligada_id=ctx.coligada.id, **dados.model_dump()))
    db.commit()
    return _garantia_out(db, g)


@router.put("/garantias/{id}")
def alterar_garantia(id: int, dados: GarantiaAlterarIn, ctx: Contexto = Depends(perm(GAR, "alterar")),
                     db: Session = Depends(get_db)):
    g = _da_coligada(db, Garantia, id, ctx, "Garantia")
    if g.estado == "CANCELADA":
        raise RegraNegocio("Garantia cancelada não se altera")
    g.cobertura, g.exclusoes = dados.cobertura, dados.exclusoes
    db.commit()
    return _garantia_out(db, g)


@router.post("/garantias/{id}/ocorrencias", status_code=201)
def ocorrencia_garantia(id: int, dados: OcorrenciaIn, ctx: Contexto = Depends(perm(GAR, "alterar")),
                        db: Session = Depends(get_db)):
    g = _da_coligada(db, Garantia, id, ctx, "Garantia")
    if dados.chamado_id:
        _chamado(db, dados.chamado_id, ctx)
    o = service.registrar_ocorrencia_garantia(db, g, dados.problema, dados.data, dados.chamado_id)
    db.commit()
    return _out(o)


@router.post("/garantias/{id}/ocorrencias/{ocorrencia_id}/decidir")
def decidir_ocorrencia(id: int, ocorrencia_id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(GAR, "alterar")),
                       db: Session = Depends(get_db)):
    g = _da_coligada(db, Garantia, id, ctx, "Garantia")
    o = next((x for x in g.ocorrencias if x.id == ocorrencia_id), None)
    if o is None:
        raise HTTPException(404, "Ocorrência não encontrada")
    service.decidir_ocorrencia(g, o, dados.decisao, dados.justificativa)
    db.commit()
    return _out(o)


@router.post("/garantias/{id}/cancelar")
def cancelar_garantia(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(GAR, "excluir")),
                      db: Session = Depends(get_db)):
    g = _da_coligada(db, Garantia, id, ctx, "Garantia")
    if g.estado == "CANCELADA":
        raise RegraNegocio("Garantia já cancelada")
    if any(o.decisao == "EM_ANALISE" for o in g.ocorrencias):
        raise RegraNegocio("Há ocorrência em análise: decida antes de cancelar")
    g.estado, g.motivo_cancelamento = "CANCELADA", dados.motivo
    db.commit()
    return _garantia_out(db, g)


# ---- portal de atendimento (ERP-0290) --------------------------------------------------------------------------

@router.get("/portal/{cliente_id}")
def portal(cliente_id: int, ctx: Contexto = Depends(perm(POR, "consultar")), db: Session = Depends(get_db)):
    try:
        cliente = service.parceiro(db, cliente_id, ctx.coligada.id)
    except RegraNegocio:
        raise HTTPException(404, "Cliente não encontrado") from None
    return service.portal(db, ctx.coligada.id, ctx.filiais_ids, cliente)


@router.post("/portal/{cliente_id}/chamados", status_code=201)
def abrir_pelo_portal(cliente_id: int, dados: PortalChamadoIn, ctx: Contexto = Depends(perm(POR, "incluir")),
                      db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    c = Chamado(coligada_id=ctx.coligada.id, filial_id=filial.id, cliente_id=cliente_id, canal="PORTAL",
                **dados.model_dump())
    service.abrir_chamado(db, c)
    db.commit()
    return {"id": c.id, "codigo": c.numero, "assunto": c.assunto, "status": c.estado,
            "prazo_resposta": c.prazo_resposta, "prazo_resolucao": c.prazo_resolucao}


# claude-2 — V10 pacote C2: motivos, sugestões, busca por série, histórico do item e indicador de reincidência
@router.get("/motivos")
def motivos_chamado(ctx: Contexto = Depends(perm(CHA, "consultar"))):
    from app.modules.servicos import v10
    return [{"codigo": k, "descricao": v} for k, v in v10.MOTIVOS.items()]


@router.get("/sugestoes-solucao")
def sugestoes_solucao(produto_id: int, motivo_codigo: str | None = None, ctx: Contexto = Depends(perm(CHA, "consultar")),
                      db: Session = Depends(get_db)):
    from app.modules.servicos import v10
    return v10.sugestoes_solucao(db, ctx.coligada.id, produto_id, motivo_codigo)


@router.get("/series/{serie}")
def buscar_serie(serie: str, ctx: Contexto = Depends(perm(CHA, "consultar")), db: Session = Depends(get_db)):
    from app.modules.servicos import v10
    return v10.buscar_serie(db, ctx.coligada.id, serie)


@router.get("/chamados/{id}/historico-item")
def historico_item(id: int, ctx: Contexto = Depends(perm(CHA, "consultar")), db: Session = Depends(get_db)):
    from app.modules.servicos import v10
    return v10.historico_do_item(db, _chamado(db, id, ctx))


@router.get("/indicadores/reincidencia")
def indicador_reincidencia(dias: int = 180, ctx: Contexto = Depends(perm(CHA, "consultar")), db: Session = Depends(get_db)):
    from app.modules.servicos import v10
    return v10.indicador_reincidencia(db, ctx.coligada.id, dias)


# claude-2 — V10 pacote C2: pré-visita, agenda sugerida, kit, relatório, pesquisa, fila offline e tarefas da liberação técnica
class RespostaPrevisitaIn(BaseModel):
    criterio: str
    resposta: Literal["SIM", "NAO", "NA"]
    evidencia: str | None = Field(default=None, max_length=300)


class PrevisitaIn(BaseModel):
    respostas: list[RespostaPrevisitaIn]


class SubstituirPecaIn(BaseModel):
    produto_id: int
    substituto_id: int
    quantidade: Decimal = Field(gt=0)
    motivo: str = Field(min_length=5, max_length=200)


class RespostaPesquisaIn(BaseModel):
    nota: int = Field(ge=1, le=5)
    comentario: str | None = Field(default=None, max_length=500)


class RelatorioIn(BaseModel):
    texto: str = Field(min_length=20, max_length=8000)


class VozIn(BaseModel):
    audio_base64: str = Field(min_length=4)


class AcaoOfflineIn(BaseModel):
    chave: str = Field(min_length=8, max_length=80)
    tipo: Literal["ENTRADA", "SAIDA", "PAUSAR", "RETOMAR", "CONSUMIR"]
    dados: dict = {}


def _previsita_out(v) -> dict:
    return {"id": v.id, "versao": v.versao, "respostas": v.respostas, "resultado": v.resultado, "pendencias": v.pendencias,
            "registrado_por": v.registrado_por, "criado_em": v.criado_em}


@router.get("/previsita/criterios")
def criterios_previsita(ctx: Contexto = Depends(perm(OS, "consultar"))):
    from app.modules.servicos import v10_os
    return v10_os.CRITERIOS_PREVISITA


@router.get("/ordens/{id}/previsita")
def listar_previsitas(id: int, ctx: Contexto = Depends(perm(OS, "consultar")), db: Session = Depends(get_db)):
    from app.modules.servicos import v10_os
    return [_previsita_out(v) for v in v10_os.previsitas(db, _ordem(db, id, ctx))]


@router.post("/ordens/{id}/previsita", status_code=201)
def registrar_previsita(id: int, dados: PrevisitaIn, ctx: Contexto = Depends(perm(OS, "alterar")), db: Session = Depends(get_db)):
    from app.modules.servicos import v10_os
    v = v10_os.registrar_previsita(db, _ordem(db, id, ctx), [r.model_dump() for r in dados.respostas], ctx.usuario.nome)
    db.commit()
    return _previsita_out(v)


@router.get("/ordens/{id}/sugestoes-agenda")
def sugestoes_agenda(id: int, dias: int = 7, contrato_id: int | None = None, ambiente: str | None = None, ctx: Contexto = Depends(perm(OS, "consultar")), db: Session = Depends(get_db)):
    from app.modules.servicos import v10_os
    return v10_os.sugestoes_agenda(db, _ordem(db, id, ctx), min(max(dias, 1), 30), contrato_id=contrato_id, ambiente=ambiente)


@router.post("/ordens/{id}/reservar-kit")
def reservar_kit(id: int, ctx: Contexto = Depends(perm(OS, "alterar")), db: Session = Depends(get_db)):
    from app.modules.servicos import v10_os
    r = v10_os.reservar_kit(db, _ordem(db, id, ctx), ctx.usuario.id)
    db.commit()
    return r


@router.get("/ordens/{id}/kit")
def conciliacao_kit(id: int, ctx: Contexto = Depends(perm(OS, "consultar")), db: Session = Depends(get_db)):
    from app.modules.servicos import v10_os
    return v10_os.conciliacao_kit(db, _ordem(db, id, ctx))


@router.post("/ordens/{id}/kit/retirar")
def retirar_kit(id: int, ctx: Contexto = Depends(perm(OS, "executar")), db: Session = Depends(get_db)):
    from app.modules.servicos import v10_os
    o = _ordem(db, id, ctx)
    v10_os.retirar_kit(db, o)
    db.commit()
    return v10_os.conciliacao_kit(db, o)


@router.post("/ordens/{id}/kit/devolver")
def devolver_kit(id: int, ctx: Contexto = Depends(perm(OS, "executar")), db: Session = Depends(get_db)):
    from app.modules.servicos import v10_os
    o = _ordem(db, id, ctx)
    v10_os.devolver_kit(db, o)
    db.commit()
    return v10_os.conciliacao_kit(db, o)


@router.post("/ordens/{id}/substituir-peca")
def substituir_peca(id: int, dados: SubstituirPecaIn, ctx: Contexto = Depends(perm(OS, "alterar")), db: Session = Depends(get_db)):
    from app.modules.servicos import v10_os
    o = _ordem(db, id, ctx)
    v10_os.substituir_peca(db, o, dados.produto_id, dados.substituto_id, dados.quantidade, dados.motivo)
    db.commit()
    return v10_os.conciliacao_kit(db, o)


def _pesquisa_out(p) -> dict:
    return {"id": p.id, "os_id": p.os_id, "chamado_id": p.chamado_id, "cliente_id": p.cliente_id, "estado": p.estado,
            "nota": p.nota, "comentario": p.comentario, "criada_em": p.criada_em, "respondida_em": p.respondida_em}


@router.get("/pesquisas-satisfacao")
def listar_pesquisas(estado: str | None = None, ctx: Contexto = Depends(perm(OS, "consultar")), db: Session = Depends(get_db)):
    from app.modules.servicos.models import PesquisaSatisfacao
    st = select(PesquisaSatisfacao).where(PesquisaSatisfacao.coligada_id == ctx.coligada.id)
    if estado:
        st = st.where(PesquisaSatisfacao.estado == estado)
    return [_pesquisa_out(p) for p in db.scalars(st.order_by(PesquisaSatisfacao.id.desc()).limit(300))]


@router.post("/pesquisas-satisfacao/{id}/responder")
def responder_pesquisa(id: int, dados: RespostaPesquisaIn, ctx: Contexto = Depends(perm(OS, "aprovar")), db: Session = Depends(get_db)):
    from app.modules.servicos import v10_os
    from app.modules.servicos.models import PesquisaSatisfacao
    p = db.get(PesquisaSatisfacao, id)
    if p is None or p.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Pesquisa não encontrada")
    v10_os.responder_pesquisa(db, p, dados.nota, dados.comentario)
    db.commit()
    return _pesquisa_out(p)


@router.get("/ordens/{id}/relatorio")
def obter_relatorio(id: int, ctx: Contexto = Depends(perm(OS, "consultar")), db: Session = Depends(get_db)):
    from app.modules.servicos import v10_os
    o = _ordem(db, id, ctx)
    versoes = v10_os.relatorios(db, o)
    return {"rascunho": v10_os.montar_rascunho(db, o), "exige_revisao": True,
            "versoes": [{"versao": r.versao, "origem": r.origem, "texto": r.texto, "revisado_por": r.revisado_por,
                         "criado_em": r.criado_em} for r in versoes]}


@router.post("/ordens/{id}/relatorio", status_code=201)
def revisar_relatorio(id: int, dados: RelatorioIn, ctx: Contexto = Depends(perm(OS, "executar")), db: Session = Depends(get_db)):
    from app.modules.servicos import v10_os
    r = v10_os.salvar_relatorio(db, _ordem(db, id, ctx), dados.texto, "REVISADO", ctx.usuario.nome)
    db.commit()
    return {"versao": r.versao, "origem": r.origem, "criado_em": r.criado_em}


@router.post("/ordens/{id}/relatorio/voz")
def relatorio_por_voz(id: int, dados: VozIn, ctx: Contexto = Depends(perm(OS, "executar")), db: Session = Depends(get_db)):
    """Transcrição SIMULADA (o provedor de fala não está contratado): devolve texto para o técnico revisar; não grava."""
    import base64
    from app.modules.servicos import v10_os
    _ordem(db, id, ctx)
    try:
        audio = base64.b64decode(dados.audio_base64, validate=True)
    except ValueError:
        raise RegraNegocio("Áudio inválido (base64)")
    return {"texto": v10_os.TranscritorSimulado().transcrever(audio), "simulado": True, "exige_revisao": True}


@router.get("/ordens/{id}/relatorio.pdf")
def relatorio_pdf(id: int, ctx: Contexto = Depends(perm(OS, "consultar")), db: Session = Depends(get_db)):
    from app.modules.servicos import v10_os
    o = _ordem(db, id, ctx)
    return Response(v10_os.relatorio_pdf(db, o), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="os-{o.numero}-relatorio.pdf"'})


@router.post("/ordens/{id}/acoes-offline")
def acao_offline(id: int, dados: AcaoOfflineIn, ctx: Contexto = Depends(perm(OS, "executar")), db: Session = Depends(get_db)):
    """Reenvio da fila offline do técnico: a mesma `chave` nunca repete o efeito (SER-03)."""
    from app.modules.servicos import campo, v10_os
    o = _ordem(db, id, ctx)

    def executar():
        d = dados.dados
        if dados.tipo == "ENTRADA":
            campo.registrar_entrada(db, ctx, o, campo.EntradaIn(**d))
        elif dados.tipo == "SAIDA":
            campo.registrar_saida(db, ctx, o, d.get("ocorrencia"))
        elif dados.tipo == "PAUSAR":
            campo.pausar(db, ctx, o, d.get("motivo", ""))
        elif dados.tipo == "RETOMAR":
            campo.retomar(db, ctx, o)
        else:
            service.consumir(db, o, [{"produto_id": int(d["produto_id"]), "quantidade": Decimal(str(d["quantidade"]))}])

    r = v10_os.registrar_acao_offline(db, dados.chave, o.id, dados.tipo, executar)
    db.commit()
    return r


@router.get("/tarefas-liberacao")
def tarefas_liberacao(estado: str | None = None, setor: str | None = None, ctx: Contexto = Depends(perm(OS, "consultar")),
                      db: Session = Depends(get_db)):
    from app.modules.servicos.models import TarefaLiberacao
    st = select(TarefaLiberacao).where(TarefaLiberacao.coligada_id == ctx.coligada.id)
    if estado:
        st = st.where(TarefaLiberacao.estado == estado)
    if setor:
        st = st.where(TarefaLiberacao.setor == setor)
    return [_out(t) for t in db.scalars(st.order_by(TarefaLiberacao.id.desc()).limit(300))]


@router.post("/tarefas-liberacao/{id}/concluir")
def concluir_tarefa_liberacao(id: int, ctx: Contexto = Depends(perm(OS, "alterar")), db: Session = Depends(get_db)):
    from app.modules.servicos.models import TarefaLiberacao
    t = db.get(TarefaLiberacao, id)
    if t is None or t.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Tarefa não encontrada")
    if t.estado != "ABERTA":
        raise RegraNegocio("Tarefa já concluída")
    t.estado, t.concluida_em, t.concluida_por = "CONCLUIDA", datetime.now(), ctx.usuario.nome
    db.commit()
    return _out(t)
