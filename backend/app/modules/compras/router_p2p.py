"""Rotas do ciclo P2P (Atlas ERP-0037 a ERP-0054): painel, fila/triagem, categorias, RFQ, propostas, mapa,
negociação, aprovação, acompanhamento de OC, recebimento, notas em três vias, divergências, devolução,
contratos, emergenciais, homologação, avaliação, savings e visão P2P."""
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.cadastros.models import Parceiro
from app.modules.compras import execucao, gestao, service, sourcing
from app.modules.compras.models import (
    APROVADA, EM_APROVACAO, OC_ABERTAS, Cotacao, OrdemCompra, Requisicao,
)
from app.modules.compras.models_p2p import (
    AvaliacaoCompras, CategoriaCompra, CompraEmergencial, ContratoFornecimento, ContratoLiberacao,
    ContratoReajuste, CustoAdicional, Devolucao, Divergencia, FollowUp, HomologacaoCategoria, Negociacao,
    NotaFornecedor, Recebimento, Rfq, Saving,
)
from app.modules.core.models import Filial
from app.modules.seguranca.service import Contexto, perm

router = APIRouter()
(PAINEL, TRI, CAT, RFQ, CTR, EMG, OCS, REC, NFS, DEV, HOM, AVA, SAV, REQ) = (
    "CMP_PAINEL", "CMP_TRIAGEM", "CMP_CATEGORIAS", "CMP_RFQ", "CMP_CONTRATOS", "CMP_EMERGENCIAIS", "CMP_ORDENS",
    "CMP_RECEBIMENTOS", "CMP_NOTAS", "CMP_DEVOLUCOES", "CMP_HOMOLOGACAO", "CMP_AVALIACAO", "CMP_SAVINGS",
    "CMP_COTACOES")


def _col(o, *rel: str, **extra) -> dict:
    d = {c.key: getattr(o, c.key) for c in o.__table__.columns}
    for r in rel:
        d[r] = [_col(x) for x in getattr(o, r)]
    d.update(extra)
    return d


def _nome(db: Session, parceiro_id: int | None) -> str:
    p = db.get(Parceiro, parceiro_id) if parceiro_id else None
    return p.nome if p else ""


def _filiais(ctx: Contexto) -> list[int]:
    return [f.id for f in ctx.filiais_permitidas]


def _req(db: Session, id: int, ctx: Contexto) -> Requisicao:
    r = db.get(Requisicao, id)
    if r is None or r.filial_id not in _filiais(ctx):
        raise HTTPException(404, "Requisição não encontrada nas filiais permitidas")
    return r


def _da_filial(db: Session, modelo, id: int, ctx: Contexto, nome: str):
    o = db.get(modelo, id)
    if o is None or o.filial_id not in _filiais(ctx):
        raise HTTPException(404, f"{nome} não encontrado(a)")
    return o


def _da_coligada(db: Session, modelo, id: int, ctx: Contexto, nome: str):
    o = db.get(modelo, id)
    if o is None or o.coligada_id != ctx.coligada.id:
        raise HTTPException(404, f"{nome} não encontrado(a)")
    return o


# ==== schemas ========================================================================

class CategoriaIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    nome: str = Field(min_length=2, max_length=80)
    comprador_id: int | None = None
    estrategia: str | None = None
    minimo_fornecedores: int = Field(default=1, ge=1, le=20)
    exige_homologacao: bool = False
    documentos_exigidos: str | None = Field(default=None, max_length=300)
    tolerancia_preco: Decimal = Field(default=Decimal(0), ge=0, le=50)
    tolerancia_recebimento: Decimal = Field(default=Decimal(0), ge=0, le=50)
    ativo: bool = True


class MetaIn(BaseModel):
    indicador: str = Field(min_length=3, max_length=30)
    periodo: str = Field(pattern=r"^\d{4}-\d{2}$")
    meta: Decimal = Field(ge=0)


class ChecklistIn(BaseModel):
    criterio: str = Field(min_length=2, max_length=120)
    resultado: Literal["OK", "NOK", "NA"]
    observacao: str | None = Field(default=None, max_length=255)


class TriagemIn(BaseModel):
    decisao: Literal["COMPRAR", "ATENDER_ESTOQUE", "CONTRATO", "DEVOLVER"]
    checklist: list[ChecklistIn] = Field(min_length=1)
    motivo_devolucao: str | None = Field(default=None, max_length=255)
    alternativa: str | None = Field(default=None, max_length=255)
    local_id: int | None = None
    contrato_id: int | None = None
    comprador_id: int | None = None


class ConsolidarIn(BaseModel):
    requisicoes: list[int] = Field(min_length=2)
    titulo: str = Field(min_length=3, max_length=150)


class AtribuirIn(BaseModel):
    comprador_id: int | None = None
    prioridade: Literal["BAIXA", "MEDIA", "ALTA", "URGENTE"] | None = None


class RfqIn(BaseModel):
    requisicao_id: int
    prazo_resposta: date
    especificacao_tecnica: str = Field(min_length=5)
    condicoes_comerciais: str | None = None
    modelo_proposta: str | None = Field(default=None, max_length=60)
    moeda: str = Field(default="BRL", min_length=3, max_length=3)
    anexos: str | None = Field(default=None, max_length=500)
    peso_preco: int = Field(default=70, ge=0, le=100)
    peso_prazo: int = Field(default=20, ge=0, le=100)
    peso_qualidade: int = Field(default=10, ge=0, le=100)
    taxa_financeira_mensal: Decimal = Field(default=Decimal(1), ge=0, le=20)
    recupera_icms: bool = True
    max_rodadas: int = Field(default=3, ge=1, le=10)
    comprador_id: int | None = None
    fornecedores: list[int] = Field(min_length=1)
    emails: dict[str, str] | None = None


class PropostaItemIn(BaseModel):
    requisicao_item_id: int
    preco_unitario: Decimal = Field(ge=0)
    aliquota_ipi: Decimal = Field(default=Decimal(0), ge=0, le=100)
    aliquota_icms: Decimal = Field(default=Decimal(0), ge=0, le=100)


class PropostaIn(BaseModel):
    fornecedor_id: int
    condicao_pagamento_id: int | None = None
    forma_pagamento: str = Field(min_length=2, max_length=40)
    prazo_entrega_dias: int = Field(ge=0, le=3650)
    valor_frete: Decimal = Field(default=Decimal(0), ge=0)
    validade: date
    moeda: str = Field(default="BRL", min_length=3, max_length=3)
    condicoes_garantia: str | None = Field(default=None, max_length=255)
    arquivo_nome: str | None = Field(default=None, max_length=150)
    observacao: str | None = Field(default=None, max_length=255)
    itens: list[PropostaItemIn] = Field(min_length=1)


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=500)


class DeclinarIn(BaseModel):
    fornecedor_id: int
    motivo: str = Field(min_length=3, max_length=255)


class EscolhaItemIn(BaseModel):
    requisicao_item_id: int
    cotacao_id: int


class AdjudicarIn(BaseModel):
    cotacao_id: int | None = None
    itens: list[EscolhaItemIn] = []
    justificativa: str = Field(min_length=10)


class RodadaIn(BaseModel):
    fornecedores: list[int] = Field(min_length=1)
    prazo_resposta: date


class ContrapropostaItemIn(BaseModel):
    requisicao_item_id: int
    preco_unitario: Decimal = Field(ge=0)


class ContrapropostaIn(BaseModel):
    fornecedor_id: int
    itens: list[ContrapropostaItemIn] = Field(min_length=1)
    novo_prazo_dias: int = Field(ge=0, le=3650)
    valor_frete: Decimal | None = Field(default=None, ge=0)
    validade: date | None = None
    concessoes: str | None = Field(default=None, max_length=255)
    acordo_comercial: str | None = Field(default=None, max_length=255)
    observacao: str = Field(min_length=3, max_length=500)
    data_negociacao: date | None = None


class ContratoDeRfqIn(BaseModel):
    vigencia_inicio: date
    vigencia_fim: date
    objeto: str | None = Field(default=None, max_length=200)
    indice_reajuste: str | None = Field(default=None, max_length=20)
    data_reajuste: date | None = None
    tolerancia_consumo: Decimal = Field(default=Decimal(0), ge=0, le=50)
    multiplicador: Decimal = Field(default=Decimal(1), gt=0, le=1000)


class ConfirmacaoIn(BaseModel):
    confirmada: bool
    data_prometida: date | None = None
    observacao: str | None = Field(default=None, max_length=300)


class FollowUpIn(BaseModel):
    tipo: Literal["CONTATO", "REPROGRAMACAO", "ATRASO", "ESCALONAMENTO"]
    ocorrencia: str = Field(min_length=3, max_length=500)
    nova_previsao: date | None = None
    escalonado_para: int | None = None


class JustificativaIn(BaseModel):
    justificativa: str = Field(min_length=10, max_length=255)


class CustoIn(BaseModel):
    tipo: Literal["FRETE", "SEGURO", "IMPOSTO_IMPORTACAO", "DESPESA_ADUANEIRA", "ARMAZENAGEM", "OUTROS"]
    descricao: str = Field(min_length=2, max_length=120)
    valor: Decimal = Field(gt=0)
    criterio: Literal["VALOR", "QUANTIDADE"] = "VALOR"
    fornecedor_id: int | None = None
    vencimento: date | None = None


class RecebimentoItemIn(BaseModel):
    oc_item_id: int
    quantidade_enviada: Decimal | None = Field(default=None, ge=0)
    quantidade_entregue: Decimal = Field(gt=0)
    quantidade_aceita: Decimal = Field(ge=0)
    lote: str | None = Field(default=None, max_length=40)
    motivo_avaria: str | None = Field(default=None, max_length=255)


class RecebimentoIn(BaseModel):
    ordem_id: int
    local_id: int | None = None
    nota_fiscal: str | None = Field(default=None, max_length=20)
    chave_idempotencia: str | None = Field(default=None, max_length=60)
    data_conferencia: date | None = None
    motivo_avaria: str | None = Field(default=None, max_length=255)
    observacao: str | None = Field(default=None, max_length=500)
    itens: list[RecebimentoItemIn] = Field(min_length=1)


class NotaItemIn(BaseModel):
    oc_item_id: int
    quantidade: Decimal = Field(gt=0)
    preco_unitario: Decimal = Field(ge=0)
    aliquota_ipi: Decimal = Field(default=Decimal(0), ge=0, le=100)
    aliquota_icms: Decimal = Field(default=Decimal(0), ge=0, le=100)


class NotaIn(BaseModel):
    ordem_id: int
    entrada_xml_id: int | None = None  # importa da fila de XML do Fiscal
    numero: int | None = Field(default=None, ge=1)
    serie: str = Field(default="1", max_length=3)
    chave: str | None = Field(default=None, min_length=44, max_length=44)
    emissao: date | None = None
    condicao_pagamento_id: int | None = None
    natureza_id: int | None = None
    valor_frete: Decimal = Field(default=Decimal(0), ge=0)
    valor_total: Decimal | None = Field(default=None, ge=0)
    itens: list[NotaItemIn] = []


class NotaAjusteIn(BaseModel):
    condicao_pagamento_id: int | None = None
    natureza_id: int | None = None


class DecisaoDivergenciaIn(BaseModel):
    decisao: Literal["ACEITAR", "RECUSAR", "DEVOLVER", "COBRAR_FORNECEDOR"]
    observacao: str = Field(min_length=5, max_length=500)


class TratamentoIn(BaseModel):
    tratamento_proposto: str = Field(min_length=3, max_length=255)


class DevolucaoItemIn(BaseModel):
    recebimento_item_id: int
    quantidade: Decimal = Field(gt=0)
    lote: str | None = Field(default=None, max_length=40)
    motivo: str | None = Field(default=None, max_length=255)


class DevolucaoIn(BaseModel):
    recebimento_id: int
    motivo: str = Field(min_length=5, max_length=255)
    tratamento: Literal["CREDITO", "REPOSICAO"] = "CREDITO"
    local_id: int | None = None
    itens: list[DevolucaoItemIn] = Field(min_length=1)


class DevolucaoAjusteIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=255)
    tratamento: Literal["CREDITO", "REPOSICAO"] = "CREDITO"
    local_id: int | None = None


class InspecaoIn(BaseModel):
    procedente: bool
    resultado: str = Field(min_length=5, max_length=500)


class AutorizacaoIn(BaseModel):
    autorizacao: str = Field(min_length=3, max_length=40)


class ExpedicaoIn(BaseModel):
    documento_fiscal_retorno: str = Field(min_length=1, max_length=44)
    data: date | None = None


class ContratoItemIn(BaseModel):
    produto_id: int | None = None
    descricao: str = Field(min_length=2, max_length=200)
    unidade: str = Field(default="UN", min_length=1, max_length=6)
    quantidade_contratada: Decimal = Field(gt=0)
    preco_negociado: Decimal = Field(gt=0)
    aliquota_ipi: Decimal = Field(default=Decimal(0), ge=0, le=100)


class ContratoIn(BaseModel):
    fornecedor_id: int
    categoria_id: int | None = None
    objeto: str = Field(min_length=3, max_length=200)
    vigencia_inicio: date
    vigencia_fim: date
    indice_reajuste: str | None = Field(default=None, max_length=20)
    data_reajuste: date | None = None
    tolerancia_consumo: Decimal = Field(default=Decimal(0), ge=0, le=50)
    condicao_pagamento_id: int | None = None
    prazo_entrega_dias: int = Field(default=0, ge=0, le=3650)
    itens: list[ContratoItemIn] = Field(min_length=1)


class SituacaoContratoIn(BaseModel):
    situacao: Literal["SUSPENSO", "ENCERRADO"]
    motivo: str = Field(min_length=5, max_length=255)


class ReajusteIn(BaseModel):
    percentual: Decimal = Field(gt=-100, le=100)
    motivo: str = Field(min_length=5, max_length=255)


class LiberacaoIn(BaseModel):
    requisicao_id: int
    data: date | None = None
    natureza_id: int | None = None
    local_id: int | None = None


class EvidenciaIn(BaseModel):
    documento: str = Field(min_length=2, max_length=150)
    motivo: str = Field(min_length=2, max_length=255)
    responsavel: str = Field(min_length=2, max_length=120)


class EmergencialIn(BaseModel):
    requisicao: "RequisicaoEmergencialIn"
    justificativa: str = Field(min_length=10)
    urgencia_maxima: bool = False
    risco_interrupcao: str = Field(min_length=5, max_length=255)
    fornecedor_id: int
    fornecedor_excepcional: bool = False
    cotacao_dispensada: bool = True
    motivo_dispensa: str | None = Field(default=None, max_length=255)
    prazo_resposta_horas: int = Field(default=4, ge=1, le=240)
    condicao_pagamento_id: int | None = None
    evidencias: list[EvidenciaIn] = []


class RequisicaoEmergencialItemIn(BaseModel):
    produto_id: int | None = None
    descricao: str = Field(min_length=1, max_length=200)
    unidade: str = Field(default="UN", min_length=1, max_length=6)
    quantidade: Decimal = Field(gt=0)
    valor_estimado: Decimal = Field(default=Decimal(0), ge=0)


class RequisicaoEmergencialIn(BaseModel):
    titulo: str = Field(min_length=2, max_length=150)
    setor: str | None = Field(default=None, max_length=80)
    categoria: str | None = None
    justificativa: str | None = None
    urgente: bool = True
    data_necessidade: date | None = None
    observacao: str | None = None
    categoria_id: int | None = None
    centro_custo_id: int | None = None
    natureza_id: int | None = None
    itens: list[RequisicaoEmergencialItemIn] = Field(min_length=1)


EmergencialIn.model_rebuild()


class DecisaoEmergencialIn(BaseModel):
    aprovar: bool
    parecer: str | None = Field(default=None, max_length=500)


class EmitirEmergencialIn(BaseModel):
    itens: list[PropostaItemIn] = []
    valor_frete: Decimal = Field(default=Decimal(0), ge=0)
    prazo_entrega_dias: int = Field(default=1, ge=0, le=365)
    natureza_id: int | None = None
    local_id: int | None = None


class DocumentoHomologacaoIn(BaseModel):
    tipo: str = Field(min_length=2, max_length=40)
    validade: date | None = None
    arquivo_nome: str | None = Field(default=None, max_length=150)


class HomologacaoIn(BaseModel):
    fornecedor_id: int
    categoria_id: int
    risco_compliance: Literal["BAIXO", "MEDIO", "ALTO"] = "MEDIO"
    avaliacao_qualidade: int | None = Field(default=None, ge=0, le=100)
    dados_bancarios_confirmados: bool = False
    parecer: str | None = Field(default=None, max_length=500)
    documentos: list[DocumentoHomologacaoIn] = []


class AprovarHomologacaoIn(BaseModel):
    parecer: str | None = Field(default=None, max_length=500)


class SituacaoHomologacaoIn(BaseModel):
    situacao: Literal["REPROVADA", "SUSPENSA", "EM_ANALISE"]
    motivo: str = Field(min_length=5, max_length=500)


class AvaliacaoIn(BaseModel):
    fornecedor_id: int
    inicio: date
    fim: date


class MetricaIn(BaseModel):
    metrica: Literal["PRAZO", "QUALIDADE", "PRECO", "REINCIDENCIA"]
    peso: int = Field(ge=0, le=100)
    nota: Decimal | None = Field(default=None, ge=0, le=100)
    evidencia: str | None = Field(default=None, max_length=255)


class AvaliacaoAjusteIn(BaseModel):
    metricas: list[MetricaIn] = Field(min_length=1)
    plano_de_acao: str | None = None


class ConcluirAvaliacaoIn(BaseModel):
    aplicar_suspensao: bool = False


class SavingIn(BaseModel):
    ordem_id: int


class ValidarSavingIn(BaseModel):
    aprovar: bool
    motivo: str | None = Field(default=None, max_length=255)


# ==== painel (ERP-0037) ============================================================

@router.get("/painel")
def painel(periodo: str = Query(default_factory=lambda: f"{date.today():%Y-%m}", pattern=r"^\d{4}-\d{2}$"),
           comprador_id: int | None = None, categoria_id: int | None = None, fornecedor_id: int | None = None,
           ctx: Contexto = Depends(perm(PAINEL, "consultar")), db: Session = Depends(get_db)):
    return gestao.painel(db, ctx.coligada.id, ctx.filiais_ids, periodo, comprador_id, categoria_id, fornecedor_id)


@router.get("/metas")
def listar_metas(periodo: str | None = None, ctx: Contexto = Depends(perm(PAINEL, "consultar")),
                 db: Session = Depends(get_db)):
    from app.modules.compras.models_p2p import MetaCompras
    st = select(MetaCompras).where(MetaCompras.coligada_id == ctx.coligada.id)
    if periodo:
        st = st.where(MetaCompras.periodo == periodo)
    return [_col(m) for m in db.scalars(st.order_by(MetaCompras.periodo, MetaCompras.indicador))]


@router.put("/metas")
def salvar_metas(metas: list[MetaIn], ctx: Contexto = Depends(perm(PAINEL, "alterar")), db: Session = Depends(get_db)):
    n = gestao.salvar_metas(db, ctx.coligada.id, metas)
    db.commit()
    return {"metas": n}


# ==== categorias =====================================================================

@router.get("/categorias")
def listar_categorias(ativo: bool | None = None, ctx: Contexto = Depends(perm(CAT, "consultar")),
                      db: Session = Depends(get_db)):
    st = select(CategoriaCompra).where(CategoriaCompra.coligada_id == ctx.coligada.id)
    if ativo is not None:
        st = st.where(CategoriaCompra.ativo.is_(ativo))
    return [_col(c) for c in db.scalars(st.order_by(CategoriaCompra.codigo))]


@router.get("/categorias/{id}")
def obter_categoria(id: int, ctx: Contexto = Depends(perm(CAT, "consultar")), db: Session = Depends(get_db)):
    return _col(_da_coligada(db, CategoriaCompra, id, ctx, "Categoria"))


def _salvar_categoria(db: Session, ctx: Contexto, dados: CategoriaIn, c: CategoriaCompra | None) -> CategoriaCompra:
    dup = db.scalar(select(CategoriaCompra).where(CategoriaCompra.coligada_id == ctx.coligada.id,
                                                  CategoriaCompra.codigo == dados.codigo.upper(),
                                                  CategoriaCompra.id != (c.id if c else 0)))
    if dup is not None:
        raise RegraNegocio(f"Já existe a categoria {dados.codigo.upper()}")
    if c is None:
        c = CategoriaCompra(coligada_id=ctx.coligada.id)
        db.add(c)
    for k, v in dados.model_dump().items():
        setattr(c, k, v)
    c.codigo = dados.codigo.upper()
    db.flush()
    return c


@router.post("/categorias", status_code=201)
def criar_categoria(dados: CategoriaIn, ctx: Contexto = Depends(perm(CAT, "incluir")), db: Session = Depends(get_db)):
    c = _salvar_categoria(db, ctx, dados, None)
    db.commit()
    return _col(c)


@router.put("/categorias/{id}")
def alterar_categoria(id: int, dados: CategoriaIn, ctx: Contexto = Depends(perm(CAT, "alterar")),
                      db: Session = Depends(get_db)):
    c = _salvar_categoria(db, ctx, dados, _da_coligada(db, CategoriaCompra, id, ctx, "Categoria"))
    db.commit()
    return _col(c)


# ==== fila, triagem e consolidação (ERP-0038, ERP-0039) ================================

def _linha_fila(db: Session, r: Requisicao) -> dict:
    hoje = date.today()
    alcada = service.alcada_atual(db, r) if r.status == EM_APROVACAO else None
    pendencia = None
    if r.status == EM_APROVACAO:
        pendencia = f"Aguardando nível {r.nivel_atual}"
    elif r.status == APROVADA and r.triagem == "PENDENTE":
        pendencia = "Aguardando triagem do comprador"
    elif r.triagem == "DEVOLVIDA":
        pendencia = f"Devolvida: {r.motivo_devolucao}"
    return {**_col(r), "quantidade_itens": len(r.itens),
            "prazo_atendimento_dias": (r.data_necessidade - hoje).days if r.data_necessidade else None,
            "aprovador_atual": alcada.descricao if alcada else None, "pendencia": pendencia,
            "itens": [_col(i) for i in r.itens]}


@router.get("/fila")
def fila(status: str | None = "EM_APROVACAO,APROVADA,EM_COTACAO", categoria_id: int | None = None,
         comprador_id: int | None = None, prioridade: str | None = None,
         ctx: Contexto = Depends(perm(TRI, "consultar")), db: Session = Depends(get_db)):
    st = select(Requisicao).where(Requisicao.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Requisicao.status.in_(status.split(",")))
    if categoria_id:
        st = st.where(Requisicao.categoria_id == categoria_id)
    if comprador_id:
        st = st.where(Requisicao.comprador_id == comprador_id)
    if prioridade:
        st = st.where(Requisicao.prioridade == prioridade)
    ordem = {"URGENTE": 0, "ALTA": 1, "MEDIA": 2, "BAIXA": 3}
    linhas = [_linha_fila(db, r) for r in db.scalars(st.limit(1000))]
    return sorted(linhas, key=lambda l: (ordem.get(l["prioridade"], 2), l["data_necessidade"] or date.max, l["id"]))


@router.put("/fila/{id}/atribuir")
def atribuir(id: int, dados: AtribuirIn, ctx: Contexto = Depends(perm(TRI, "alterar")), db: Session = Depends(get_db)):
    r = _req(db, id, ctx)
    if r.status not in (EM_APROVACAO, APROVADA, "EM_COTACAO"):
        raise RegraNegocio("Só requisição na fila recebe comprador/prioridade")
    if dados.comprador_id is not None:
        r.comprador_id = dados.comprador_id
    if dados.prioridade:
        r.prioridade = dados.prioridade
        r.urgente = dados.prioridade == "URGENTE"
    service.evento(db, "REQUISICAO", r.id, "Atribuída", f"Comprador {r.comprador_id} · prioridade {r.prioridade}",
                   filial_id=r.filial_id, requisicao_id=r.id, usuario_id=ctx.usuario.id)
    db.commit()
    return _linha_fila(db, r)


@router.post("/fila/consolidar", status_code=201)
def consolidar(dados: ConsolidarIn, ctx: Contexto = Depends(perm(TRI, "consolidar")), db: Session = Depends(get_db)):
    nova = sourcing.consolidar(db, ctx.exigir_filial(), dados.requisicoes, dados.titulo, ctx.usuario.id)
    db.commit()
    return _linha_fila(db, nova)


@router.get("/triagem/{id}")
def analise_triagem(id: int, ctx: Contexto = Depends(perm(TRI, "consultar")), db: Session = Depends(get_db)):
    return sourcing.analise_triagem(db, _req(db, id, ctx))


@router.post("/triagem/{id}")
def triar(id: int, dados: TriagemIn, ctx: Contexto = Depends(perm(TRI, "triar")), db: Session = Depends(get_db)):
    r = sourcing.triar(db, _req(db, id, ctx), dados, ctx.usuario.id)
    db.commit()
    return sourcing.analise_triagem(db, r)


# ==== aprovação da compra (ERP-0044) ===================================================

@router.get("/aprovacoes")
def aprovacoes(pendentes: bool = True, ctx: Contexto = Depends(perm(REQ, "consultar")), db: Session = Depends(get_db)):
    st = select(Requisicao).where(Requisicao.filial_id.in_(ctx.filiais_ids))
    st = st.where(Requisicao.status == EM_APROVACAO) if pendentes else st.where(Requisicao.status != "RASCUNHO")
    saida = []
    for r in db.scalars(st.order_by(Requisicao.id.desc()).limit(500)):
        alcada = service.alcada_atual(db, r) if r.status == EM_APROVACAO else None
        pode = service.pode_aprovar(db, r, ctx.usuario, ctx.coligada.id)[0] if alcada is not None else False
        votos = service.votos(db, r)
        cot = db.get(Cotacao, r.cotacao_vencedora_id) if r.cotacao_vencedora_id else None
        orc = sourcing.verificacao_orcamento(db, r)
        saida.append({**_col(r), "alcada_aplicavel": alcada.descricao if alcada else None,
                      "quorum": alcada.quorum if alcada else None,
                      "votos_nivel": sum(1 for v in votos if v.ordem == r.nivel_atual and v.decisao == "APROVADO"),
                      "posso_decidir": pode and r.solicitante_id != ctx.usuario.id or (pode and ctx.usuario.admin),
                      "orcamento": orc, "fornecedor_homologado": _nome(db, cot.fornecedor_id) if cot else None,
                      "decisoes": [_col(v) for v in votos],
                      "trilha": [_col(a) for a in r.aprovacoes]})
    return saida


# ==== RFQ, propostas, mapa e negociação (ERP-0040 a ERP-0043) ==========================

def _rfq(db: Session, id: int, ctx: Contexto) -> Rfq:
    return _da_filial(db, Rfq, id, ctx, "RFQ")


def _rfq_out(db: Session, r: Rfq) -> dict:
    req = db.get(Requisicao, r.requisicao_id)
    return {**_col(r), "requisicao_numero": req.numero, "requisicao_titulo": req.titulo,
            "convidados": [{**_col(c), "fornecedor": _nome(db, c.fornecedor_id)} for c in r.convidados],
            "itens": [{"id": i.id, "item": i.item, "descricao": i.descricao, "unidade": i.unidade,
                       "quantidade": i.quantidade_comprar} for i in service.itens_a_comprar(req).values()],
            "propostas": len(sourcing.propostas(db, r))}


def _cot_out(db: Session, c: Cotacao) -> dict:
    return {**_col(c), "fornecedor": _nome(db, c.fornecedor_id), "total_com_ipi": service.total_com_ipi(c),
            "expirada": bool(c.validade and c.validade < date.today()), "itens": [_col(i) for i in c.itens]}


@router.get("/rfqs")
def listar_rfqs(status: str | None = None, requisicao_id: int | None = None,
                ctx: Contexto = Depends(perm(RFQ, "consultar")), db: Session = Depends(get_db)):
    st = select(Rfq).where(Rfq.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Rfq.status.in_(status.split(",")))
    if requisicao_id:
        st = st.where(Rfq.requisicao_id == requisicao_id)
    return [_rfq_out(db, r) for r in db.scalars(st.order_by(Rfq.id.desc()).limit(500))]


@router.get("/rfqs/{id}")
def obter_rfq(id: int, ctx: Contexto = Depends(perm(RFQ, "consultar")), db: Session = Depends(get_db)):
    return _rfq_out(db, _rfq(db, id, ctx))


@router.post("/rfqs", status_code=201)
def criar_rfq(dados: RfqIn, ctx: Contexto = Depends(perm(RFQ, "incluir")), db: Session = Depends(get_db)):
    r = sourcing.salvar_rfq(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _rfq_out(db, r)


@router.put("/rfqs/{id}")
def alterar_rfq(id: int, dados: RfqIn, ctx: Contexto = Depends(perm(RFQ, "alterar")), db: Session = Depends(get_db)):
    r = _rfq(db, id, ctx)
    sourcing.salvar_rfq(db, db.get(Filial, r.filial_id), dados, ctx.usuario.id, r)
    db.commit()
    return _rfq_out(db, r)


@router.post("/rfqs/{id}/enviar")
def enviar_rfq(id: int, ctx: Contexto = Depends(perm(RFQ, "enviar")), db: Session = Depends(get_db)):
    r = sourcing.enviar_rfq(db, _rfq(db, id, ctx), ctx.usuario.id)
    db.commit()
    return _rfq_out(db, r)


@router.post("/rfqs/{id}/cancelar")
def cancelar_rfq(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(RFQ, "cancelar")),
                 db: Session = Depends(get_db)):
    r = sourcing.cancelar_rfq(db, _rfq(db, id, ctx), dados.motivo, ctx.usuario.id)
    db.commit()
    return _rfq_out(db, r)


@router.get("/propostas")
def listar_propostas(rfq_id: int | None = None, fornecedor_id: int | None = None, todas: bool = False,
                     ctx: Contexto = Depends(perm(RFQ, "consultar")), db: Session = Depends(get_db)):
    rfqs = [r.id for r in db.scalars(select(Rfq).where(Rfq.filial_id.in_(ctx.filiais_ids)))]
    st = select(Cotacao).where(Cotacao.rfq_id.in_(rfqs or [0]))
    if rfq_id:
        st = st.where(Cotacao.rfq_id == rfq_id)
    if fornecedor_id:
        st = st.where(Cotacao.fornecedor_id == fornecedor_id)
    if not todas:
        st = st.where(Cotacao.situacao == "VALIDA")
    return [_cot_out(db, c) for c in db.scalars(st.order_by(Cotacao.rfq_id.desc(), Cotacao.rodada, Cotacao.id))]


@router.get("/propostas/{id}")
def obter_proposta(id: int, ctx: Contexto = Depends(perm(RFQ, "consultar")), db: Session = Depends(get_db)):
    c = db.get(Cotacao, id)
    if c is None or c.rfq_id is None:
        raise HTTPException(404, "Proposta não encontrada")
    _rfq(db, c.rfq_id, ctx)
    return _cot_out(db, c)


@router.post("/rfqs/{id}/propostas", status_code=201)
def registrar_proposta(id: int, dados: PropostaIn, ctx: Contexto = Depends(perm(RFQ, "alterar")),
                       db: Session = Depends(get_db)):
    c = sourcing.registrar_proposta(db, _rfq(db, id, ctx), dados, ctx.usuario.id)
    db.commit()
    return _cot_out(db, c)


@router.post("/rfqs/{id}/declinar")
def declinar(id: int, dados: DeclinarIn, ctx: Contexto = Depends(perm(RFQ, "alterar")), db: Session = Depends(get_db)):
    r = sourcing.declinar(db, _rfq(db, id, ctx), dados.fornecedor_id, dados.motivo, ctx.usuario.id)
    db.commit()
    return _rfq_out(db, r)


@router.post("/rfqs/{id}/propostas/{cotacao_id}/desclassificar")
def desclassificar(id: int, cotacao_id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(RFQ, "alterar")),
                   db: Session = Depends(get_db)):
    r = _rfq(db, id, ctx)
    c = db.get(Cotacao, cotacao_id)
    if c is None:
        raise HTTPException(404, "Proposta não encontrada")
    sourcing.desclassificar(db, r, c, dados.motivo, ctx.usuario.id)
    db.commit()
    return _cot_out(db, c)


@router.get("/rfqs/{id}/mapa")
def mapa(id: int, ctx: Contexto = Depends(perm(RFQ, "consultar")), db: Session = Depends(get_db)):
    from app.modules.portal_fornecedor.dominio05 import envelope_fechado, mascarar_mapa
    r = _rfq(db, id, ctx)
    m = sourcing.mapa(db, r)
    return mascarar_mapa(m) if envelope_fechado(db, r.id) else {**m, "envelope_fechado": False}


@router.post("/rfqs/{id}/adjudicar")
def adjudicar(id: int, dados: AdjudicarIn, ctx: Contexto = Depends(perm(RFQ, "adjudicar")),
              db: Session = Depends(get_db)):
    r = sourcing.adjudicar(db, _rfq(db, id, ctx), dados, ctx.usuario.id)
    db.commit()
    return sourcing.mapa(db, r)


@router.post("/rfqs/{id}/rodadas")
def nova_rodada(id: int, dados: RodadaIn, ctx: Contexto = Depends(perm(RFQ, "negociar")),
                db: Session = Depends(get_db)):
    r = sourcing.nova_rodada(db, _rfq(db, id, ctx), dados, ctx.usuario.id)
    db.commit()
    return _rfq_out(db, r)


@router.post("/rfqs/{id}/contrapropostas", status_code=201)
def contraproposta(id: int, dados: ContrapropostaIn, ctx: Contexto = Depends(perm(RFQ, "negociar")),
                   db: Session = Depends(get_db)):
    n = sourcing.contraproposta(db, _rfq(db, id, ctx), dados, ctx.usuario.id)
    db.commit()
    return _col(n)


@router.get("/rfqs/{id}/negociacoes")
def negociacoes(id: int, ctx: Contexto = Depends(perm(RFQ, "consultar")), db: Session = Depends(get_db)):
    r = _rfq(db, id, ctx)
    return {"rfq": _rfq_out(db, r),
            "negociacoes": [{**_col(n), "fornecedor": _nome(db, n.fornecedor_id)} for n in db.scalars(
                select(Negociacao).where(Negociacao.rfq_id == r.id).order_by(Negociacao.id))],
            "historico": [_cot_out(db, c) for c in sourcing.propostas(db, r, todas=True)]}


@router.post("/rfqs/{id}/contrato", status_code=201)
def contrato_de_rfq(id: int, dados: ContratoDeRfqIn, ctx: Contexto = Depends(perm(CTR, "incluir")),
                    db: Session = Depends(get_db)):
    c = sourcing.contrato_de_rfq(db, _rfq(db, id, ctx), dados, ctx.usuario.id)
    db.commit()
    return _contrato_out(db, c)


# ==== acompanhamento de OCs (ERP-0046) =================================================

def _oc(db: Session, id: int, ctx: Contexto) -> OrdemCompra:
    return _da_filial(db, OrdemCompra, id, ctx, "Ordem de compra")


def _oc_resumo(db: Session, o: OrdemCompra) -> dict:
    return {**{k: v for k, v in _col(o).items()}, "fornecedor": _nome(db, o.fornecedor_id),
            "atrasada": execucao.atrasada(o),
            "quantidade_pedida": sum((i.quantidade for i in o.itens), Decimal(0)),
            "quantidade_recebida": sum((i.quantidade_aceita for i in o.itens), Decimal(0)),
            "quantidade_faturada": sum((i.quantidade_faturada for i in o.itens), Decimal(0)),
            "saldo_pendente": sum((i.saldo_pendente for i in o.itens), Decimal(0))}


def _oc_detalhe(db: Session, o: OrdemCompra) -> dict:
    from app.modules.financeiro import service as financeiro
    custos = execucao.custos_unitarios(db, o) if o.itens else {}
    return {**_oc_resumo(db, o),
            "itens": [{**_col(i), "saldo_pendente": i.saldo_pendente, "custo_entrada": custos.get(i.id)} for i in o.itens],
            "followups": [_col(f) for f in db.scalars(select(FollowUp).where(FollowUp.ordem_id == o.id)
                                                      .order_by(FollowUp.id))],
            "custos": [_col(c) for c in db.scalars(select(CustoAdicional).where(CustoAdicional.ordem_id == o.id))],
            "recebimentos": [_col(r, "itens") for r in db.scalars(select(Recebimento).where(
                Recebimento.ordem_id == o.id).order_by(Recebimento.id))],
            "notas": [_col(n) for n in db.scalars(select(NotaFornecedor).where(NotaFornecedor.ordem_id == o.id))],
            "titulos": [{"id": t.id, "numero": t.numero, "parcela": t.parcela, "valor": t.valor, "saldo": t.saldo,
                         "status": t.status, "vencimento": t.vencimento}
                        for t in financeiro.titulos_da_origem(db, service.ORIGEM_OC, o.id)]}


@router.get("/ordens")
def listar_ordens(status: str | None = None, fornecedor_id: int | None = None, atrasadas: bool = False,
                  abertas: bool = False, ctx: Contexto = Depends(perm(OCS, "consultar")), db: Session = Depends(get_db)):
    st = select(OrdemCompra).where(OrdemCompra.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(OrdemCompra.status.in_(status.split(",")))
    if abertas or atrasadas:
        st = st.where(OrdemCompra.status.in_(OC_ABERTAS))
    if fornecedor_id:
        st = st.where(OrdemCompra.fornecedor_id == fornecedor_id)
    linhas = [_oc_resumo(db, o) for o in db.scalars(st.order_by(OrdemCompra.id.desc()).limit(1000))]
    return [l for l in linhas if l["atrasada"]] if atrasadas else linhas


@router.get("/ordens/{id}")
def obter_ordem(id: int, ctx: Contexto = Depends(perm(OCS, "consultar")), db: Session = Depends(get_db)):
    return _oc_detalhe(db, _oc(db, id, ctx))


@router.post("/ordens/{id}/confirmar")
def confirmar_ordem(id: int, dados: ConfirmacaoIn, ctx: Contexto = Depends(perm(OCS, "confirmar")),
                    db: Session = Depends(get_db)):
    o = execucao.confirmar(db, _oc(db, id, ctx), dados, ctx.usuario.id)
    db.commit()
    return _oc_detalhe(db, o)


@router.post("/ordens/{id}/followups", status_code=201)
def followup(id: int, dados: FollowUpIn, ctx: Contexto = Depends(perm(OCS, "alterar")), db: Session = Depends(get_db)):
    o = _oc(db, id, ctx)
    execucao.registrar_followup(db, o, dados, ctx.usuario.id)
    db.commit()
    return _oc_detalhe(db, o)


@router.post("/ordens/{id}/encerrar-saldo")
def encerrar_saldo(id: int, dados: JustificativaIn, ctx: Contexto = Depends(perm(OCS, "encerrar")),
                   db: Session = Depends(get_db)):
    o = execucao.encerrar_saldo(db, _oc(db, id, ctx), dados.justificativa, ctx.usuario.id)
    db.commit()
    return _oc_detalhe(db, o)


@router.post("/ordens/{id}/custos", status_code=201)
def adicionar_custo(id: int, dados: CustoIn, ctx: Contexto = Depends(perm(OCS, "alterar")),
                    db: Session = Depends(get_db)):
    o = _oc(db, id, ctx)
    execucao.adicionar_custo(db, o, dados, ctx.usuario.id)
    db.commit()
    return _oc_detalhe(db, o)


@router.delete("/ordens/{id}/custos/{custo_id}")
def remover_custo(id: int, custo_id: int, ctx: Contexto = Depends(perm(OCS, "alterar")),
                  db: Session = Depends(get_db)):
    o = _oc(db, id, ctx)
    c = db.get(CustoAdicional, custo_id)
    if c is None or c.ordem_id != o.id:
        raise HTTPException(404, "Custo não encontrado")
    execucao.remover_custo(db, o, c)
    db.commit()
    return _oc_detalhe(db, o)


# ==== recebimento (ERP-0049) ===========================================================

def _rec_out(db: Session, r: Recebimento) -> dict:
    o = db.get(OrdemCompra, r.ordem_id)
    itens_oc = {i.id: i for i in o.itens}
    return {**_col(r), "ordem_numero": o.numero, "fornecedor": _nome(db, o.fornecedor_id),
            "itens": [{**_col(i), "item": itens_oc[i.oc_item_id].item, "descricao": itens_oc[i.oc_item_id].descricao,
                       "produto_id": itens_oc[i.oc_item_id].produto_id,
                       "quantidade_oc": itens_oc[i.oc_item_id].quantidade,
                       "divergencia": (i.quantidade_entregue - i.quantidade_enviada) or i.quantidade_rejeitada or None}
                      for i in r.itens]}


@router.get("/recebimentos")
def listar_recebimentos(status: str | None = None, ordem_id: int | None = None,
                        ctx: Contexto = Depends(perm(REC, "consultar")), db: Session = Depends(get_db)):
    st = select(Recebimento).where(Recebimento.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Recebimento.status == status)
    if ordem_id:
        st = st.where(Recebimento.ordem_id == ordem_id)
    return [_rec_out(db, r) for r in db.scalars(st.order_by(Recebimento.id.desc()).limit(500))]


@router.get("/recebimentos/{id}")
def obter_recebimento(id: int, ctx: Contexto = Depends(perm(REC, "consultar")), db: Session = Depends(get_db)):
    return _rec_out(db, _da_filial(db, Recebimento, id, ctx, "Recebimento"))


@router.post("/recebimentos", status_code=201)
def registrar_recebimento(dados: RecebimentoIn, ctx: Contexto = Depends(perm(REC, "incluir")),
                          db: Session = Depends(get_db)):
    r = execucao.registrar_recebimento(db, _oc(db, dados.ordem_id, ctx), dados, ctx.usuario.id)
    db.commit()
    return _rec_out(db, r)


@router.put("/recebimentos/{id}")
def alterar_recebimento(id: int, dados: RecebimentoIn, ctx: Contexto = Depends(perm(REC, "incluir")),
                        db: Session = Depends(get_db)):
    r = _da_filial(db, Recebimento, id, ctx, "Recebimento")
    if dados.ordem_id != r.ordem_id:
        raise RegraNegocio("O recebimento não muda de OC")
    execucao.registrar_recebimento(db, _oc(db, r.ordem_id, ctx), dados, ctx.usuario.id, r)
    db.commit()
    return _rec_out(db, r)


@router.post("/recebimentos/{id}/aceitar")
def aceitar_recebimento(id: int, ctx: Contexto = Depends(perm(REC, "aceitar")), db: Session = Depends(get_db)):
    r = execucao.aceitar_recebimento(db, _da_filial(db, Recebimento, id, ctx, "Recebimento"), ctx.usuario.id)
    db.commit()
    return _rec_out(db, r)


@router.post("/recebimentos/{id}/estornar")
def estornar_recebimento(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(REC, "estornar")),
                         db: Session = Depends(get_db)):
    r = execucao.estornar_recebimento(db, _da_filial(db, Recebimento, id, ctx, "Recebimento"), dados.motivo,
                                      ctx.usuario.id)
    db.commit()
    return _rec_out(db, r)


# ==== notas do fornecedor e divergências (ERP-0050) =====================================

def _nota_out(db: Session, n: NotaFornecedor) -> dict:
    o = db.get(OrdemCompra, n.ordem_id)
    itens_oc = {i.id: i for i in o.itens}
    return {**_col(n), "ordem_numero": o.numero, "fornecedor": _nome(db, n.fornecedor_id),
            "itens": [{**_col(i), "item": itens_oc[i.oc_item_id].item, "descricao": itens_oc[i.oc_item_id].descricao,
                       "preco_oc": itens_oc[i.oc_item_id].preco_unitario,
                       "quantidade_aceita": itens_oc[i.oc_item_id].quantidade_aceita} for i in n.itens],
            "divergencias": [_col(d) for d in db.scalars(select(Divergencia).where(Divergencia.nota_id == n.id)
                                                         .order_by(Divergencia.id))]}


def _nota(db: Session, id: int, ctx: Contexto) -> NotaFornecedor:
    return _da_filial(db, NotaFornecedor, id, ctx, "Nota")


@router.get("/notas")
def listar_notas(status: str | None = None, ordem_id: int | None = None,
                 ctx: Contexto = Depends(perm(NFS, "consultar")), db: Session = Depends(get_db)):
    st = select(NotaFornecedor).where(NotaFornecedor.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(NotaFornecedor.status == status)
    if ordem_id:
        st = st.where(NotaFornecedor.ordem_id == ordem_id)
    return [_nota_out(db, n) for n in db.scalars(st.order_by(NotaFornecedor.id.desc()).limit(500))]


@router.get("/notas/{id}")
def obter_nota(id: int, ctx: Contexto = Depends(perm(NFS, "consultar")), db: Session = Depends(get_db)):
    return _nota_out(db, _nota(db, id, ctx))


@router.post("/notas", status_code=201)
def registrar_nota(dados: NotaIn, ctx: Contexto = Depends(perm(NFS, "incluir")), db: Session = Depends(get_db)):
    n = execucao.registrar_nota(db, _oc(db, dados.ordem_id, ctx), dados, ctx.usuario.id)
    db.commit()
    return _nota_out(db, n)


@router.put("/notas/{id}")
def ajustar_nota(id: int, dados: NotaAjusteIn, ctx: Contexto = Depends(perm(NFS, "incluir")),
                 db: Session = Depends(get_db)):
    n = _nota(db, id, ctx)
    if n.status in ("LIBERADA", "CANCELADA"):
        raise RegraNegocio(f"Nota {n.status.lower()} não pode ser alterada")
    n.condicao_pagamento_id = dados.condicao_pagamento_id or n.condicao_pagamento_id
    n.natureza_id = dados.natureza_id or n.natureza_id
    db.commit()
    return _nota_out(db, n)


@router.post("/notas/{id}/reconferir")
def reconferir_nota(id: int, ctx: Contexto = Depends(perm(NFS, "incluir")), db: Session = Depends(get_db)):
    n = execucao.conferir_nota(db, _nota(db, id, ctx))
    db.commit()
    return _nota_out(db, n)


@router.post("/notas/{id}/liberar")
def liberar_nota(id: int, ctx: Contexto = Depends(perm(NFS, "liberar")), db: Session = Depends(get_db)):
    n = execucao.liberar_nota(db, _nota(db, id, ctx), ctx.usuario.id)
    db.commit()
    return _nota_out(db, n)


@router.post("/notas/{id}/cancelar")
def cancelar_nota(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(NFS, "cancelar")),
                  db: Session = Depends(get_db)):
    n = execucao.cancelar_nota(db, _nota(db, id, ctx), dados.motivo, ctx.usuario.id)
    db.commit()
    return _nota_out(db, n)


def _div_out(db: Session, d: Divergencia) -> dict:
    o = db.get(OrdemCompra, d.ordem_id)
    rec = db.get(Recebimento, d.recebimento_id) if d.recebimento_id else None
    n = db.get(NotaFornecedor, d.nota_id) if d.nota_id else None
    item = next((i for i in o.itens if i.id == d.oc_item_id), None)
    return {**_col(d), "ordem_numero": o.numero, "fornecedor": _nome(db, o.fornecedor_id),
            "recebimento_numero": rec.numero if rec else None, "nota_numero": n.numero if n else None,
            "item": item.item if item else None, "descricao": item.descricao if item else None,
            "qtd_pedida": item.quantidade if item else None, "qtd_entregue": item.quantidade_recebida if item else None}


@router.get("/divergencias")
def listar_divergencias(status: str | None = None, tipo: str | None = None, ordem_id: int | None = None,
                        ctx: Contexto = Depends(perm(NFS, "consultar")), db: Session = Depends(get_db)):
    st = select(Divergencia).where(Divergencia.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Divergencia.status == status)
    if tipo:
        st = st.where(Divergencia.tipo == tipo)
    if ordem_id:
        st = st.where(Divergencia.ordem_id == ordem_id)
    return [_div_out(db, d) for d in db.scalars(st.order_by(Divergencia.id.desc()).limit(1000))]


@router.get("/divergencias/{id}")
def obter_divergencia(id: int, ctx: Contexto = Depends(perm(NFS, "consultar")), db: Session = Depends(get_db)):
    return _div_out(db, _da_filial(db, Divergencia, id, ctx, "Divergência"))


@router.put("/divergencias/{id}")
def tratar_divergencia(id: int, dados: TratamentoIn, ctx: Contexto = Depends(perm(NFS, "decidir")),
                       db: Session = Depends(get_db)):
    d = _da_filial(db, Divergencia, id, ctx, "Divergência")
    if d.status != "ABERTA":
        raise RegraNegocio("Divergência já resolvida")
    d.tratamento_proposto = dados.tratamento_proposto
    db.commit()
    return _div_out(db, d)


@router.post("/divergencias/{id}/decidir")
def decidir_divergencia(id: int, dados: DecisaoDivergenciaIn, ctx: Contexto = Depends(perm(NFS, "decidir")),
                        db: Session = Depends(get_db)):
    d = execucao.decidir_divergencia(db, _da_filial(db, Divergencia, id, ctx, "Divergência"), dados.decisao,
                                     dados.observacao, ctx.usuario.id)
    db.commit()
    return _div_out(db, d)


# ==== devolução ao fornecedor (ERP-0051) ===============================================

def _dev_out(db: Session, d: Devolucao) -> dict:
    o = db.get(OrdemCompra, d.ordem_id)
    rec = db.get(Recebimento, d.recebimento_id)
    return {**_col(d, "itens"), "ordem_numero": o.numero, "recebimento_numero": rec.numero,
            "fornecedor": _nome(db, d.fornecedor_id)}


def _dev(db: Session, id: int, ctx: Contexto) -> Devolucao:
    return _da_filial(db, Devolucao, id, ctx, "Devolução")


@router.get("/devolucoes")
def listar_devolucoes(status: str | None = None, ctx: Contexto = Depends(perm(DEV, "consultar")),
                      db: Session = Depends(get_db)):
    st = select(Devolucao).where(Devolucao.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Devolucao.status == status)
    return [_dev_out(db, d) for d in db.scalars(st.order_by(Devolucao.id.desc()).limit(500))]


@router.get("/devolucoes/{id}")
def obter_devolucao(id: int, ctx: Contexto = Depends(perm(DEV, "consultar")), db: Session = Depends(get_db)):
    return _dev_out(db, _dev(db, id, ctx))


@router.post("/devolucoes", status_code=201)
def solicitar_devolucao(dados: DevolucaoIn, ctx: Contexto = Depends(perm(DEV, "incluir")),
                        db: Session = Depends(get_db)):
    rec = _da_filial(db, Recebimento, dados.recebimento_id, ctx, "Recebimento")
    d = execucao.solicitar_devolucao(db, rec, dados, ctx.usuario.id)
    db.commit()
    return _dev_out(db, d)


@router.put("/devolucoes/{id}")
def alterar_devolucao(id: int, dados: DevolucaoAjusteIn, ctx: Contexto = Depends(perm(DEV, "incluir")),
                      db: Session = Depends(get_db)):
    d = _dev(db, id, ctx)
    if d.status != "SOLICITADA":
        raise RegraNegocio("Só devolução solicitada pode ser alterada")
    if dados.local_id:
        from app.modules.estoque import service as estoque
        estoque.validar_local(db, dados.local_id, d.filial_id)
        d.local_id = dados.local_id
    d.motivo, d.tratamento = dados.motivo, dados.tratamento
    db.commit()
    return _dev_out(db, d)


@router.post("/devolucoes/{id}/inspecionar")
def inspecionar(id: int, dados: InspecaoIn, ctx: Contexto = Depends(perm(DEV, "inspecionar")),
                db: Session = Depends(get_db)):
    d = execucao.inspecionar_devolucao(db, _dev(db, id, ctx), dados.procedente, dados.resultado, ctx.usuario)
    db.commit()
    return _dev_out(db, d)


@router.post("/devolucoes/{id}/autorizar")
def autorizar(id: int, dados: AutorizacaoIn, ctx: Contexto = Depends(perm(DEV, "autorizar")),
              db: Session = Depends(get_db)):
    d = execucao.autorizar_devolucao(db, _dev(db, id, ctx), dados.autorizacao, ctx.usuario.id)
    db.commit()
    return _dev_out(db, d)


@router.post("/devolucoes/{id}/expedir")
def expedir(id: int, dados: ExpedicaoIn, ctx: Contexto = Depends(perm(DEV, "expedir")), db: Session = Depends(get_db)):
    d = execucao.expedir_devolucao(db, _dev(db, id, ctx), dados.documento_fiscal_retorno, dados.data, ctx.usuario.id)
    db.commit()
    return _dev_out(db, d)


@router.post("/devolucoes/{id}/cancelar")
def cancelar_devolucao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(DEV, "cancelar")),
                       db: Session = Depends(get_db)):
    d = execucao.cancelar_devolucao(db, _dev(db, id, ctx), dados.motivo, ctx.usuario.id)
    db.commit()
    return _dev_out(db, d)


# ==== contratos e catálogo (ERP-0047) ==================================================

def _contrato_out(db: Session, c: ContratoFornecimento) -> dict:
    return {**_col(c), "fornecedor": _nome(db, c.fornecedor_id),
            "itens": [{**_col(i), "saldo": sourcing.saldo_item_contrato(c, i)} for i in c.itens],
            "valor_contratado": sum((i.quantidade_contratada * i.preco_negociado for i in c.itens), Decimal(0)),
            "valor_consumido": sum((i.quantidade_consumida * i.preco_negociado for i in c.itens), Decimal(0)),
            "liberacoes": [_col(lb) for lb in db.scalars(select(ContratoLiberacao).where(
                ContratoLiberacao.contrato_id == c.id).order_by(ContratoLiberacao.numero))],
            "reajustes": [_col(r) for r in db.scalars(select(ContratoReajuste).where(
                ContratoReajuste.contrato_id == c.id).order_by(ContratoReajuste.id))]}


def _contrato(db: Session, id: int, ctx: Contexto) -> ContratoFornecimento:
    return _da_coligada(db, ContratoFornecimento, id, ctx, "Contrato")


@router.get("/contratos")
def listar_contratos(status: str | None = None, fornecedor_id: int | None = None,
                     ctx: Contexto = Depends(perm(CTR, "consultar")), db: Session = Depends(get_db)):
    st = select(ContratoFornecimento).where(ContratoFornecimento.coligada_id == ctx.coligada.id)
    if status:
        st = st.where(ContratoFornecimento.status == status)
    if fornecedor_id:
        st = st.where(ContratoFornecimento.fornecedor_id == fornecedor_id)
    return [_contrato_out(db, c) for c in db.scalars(st.order_by(ContratoFornecimento.numero.desc()))]


@router.get("/contratos/{id}")
def obter_contrato(id: int, ctx: Contexto = Depends(perm(CTR, "consultar")), db: Session = Depends(get_db)):
    return _contrato_out(db, _contrato(db, id, ctx))


@router.post("/contratos", status_code=201)
def criar_contrato(dados: ContratoIn, ctx: Contexto = Depends(perm(CTR, "incluir")), db: Session = Depends(get_db)):
    c = sourcing.salvar_contrato(db, ctx.coligada.id, dados)
    db.commit()
    return _contrato_out(db, c)


@router.put("/contratos/{id}")
def alterar_contrato(id: int, dados: ContratoIn, ctx: Contexto = Depends(perm(CTR, "alterar")),
                     db: Session = Depends(get_db)):
    c = sourcing.salvar_contrato(db, ctx.coligada.id, dados, _contrato(db, id, ctx))
    db.commit()
    return _contrato_out(db, c)


@router.post("/contratos/{id}/ativar")
def ativar_contrato(id: int, ctx: Contexto = Depends(perm(CTR, "ativar")), db: Session = Depends(get_db)):
    c = sourcing.ativar_contrato(db, _contrato(db, id, ctx), ctx.usuario.id)
    db.commit()
    return _contrato_out(db, c)


@router.post("/contratos/{id}/situacao")
def situacao_contrato(id: int, dados: SituacaoContratoIn, ctx: Contexto = Depends(perm(CTR, "encerrar")),
                      db: Session = Depends(get_db)):
    c = sourcing.mudar_situacao_contrato(db, _contrato(db, id, ctx), dados.situacao, dados.motivo, ctx.usuario.id)
    db.commit()
    return _contrato_out(db, c)


@router.post("/contratos/{id}/reajustar")
def reajustar_contrato(id: int, dados: ReajusteIn, ctx: Contexto = Depends(perm(CTR, "reajustar")),
                       db: Session = Depends(get_db)):
    c = sourcing.reajustar_contrato(db, _contrato(db, id, ctx), dados.percentual, dados.motivo, ctx.usuario.id)
    db.commit()
    return _contrato_out(db, c)


@router.post("/contratos/{id}/liberar", status_code=201)
def liberar_contrato(id: int, dados: LiberacaoIn, ctx: Contexto = Depends(perm(CTR, "liberar")),
                     db: Session = Depends(get_db)):
    c = _contrato(db, id, ctx)
    req = _req(db, dados.requisicao_id, ctx)
    lib = sourcing.liberar_contrato(db, c, req, dados, ctx.usuario.id)
    db.commit()
    return {**_col(lib), "contrato": _contrato_out(db, c)}


@router.get("/catalogo")
def catalogo(q: str | None = None, ctx: Contexto = Depends(perm(CTR, "consultar")), db: Session = Depends(get_db)):
    return sourcing.catalogo(db, ctx.coligada.id, q)


# ==== compras emergenciais (ERP-0048) ==================================================

def _emg_out(db: Session, e: CompraEmergencial) -> dict:
    req = db.get(Requisicao, e.requisicao_id)
    from app.modules.compras.models_p2p import EventoCompras
    trilha = db.scalars(select(EventoCompras).where(EventoCompras.documento_tipo == "EMERGENCIAL",
                                                    EventoCompras.documento_id == e.id).order_by(EventoCompras.id))
    return {**_col(e, "evidencias"), "fornecedor": _nome(db, e.fornecedor_id),
            "prazo_estourado": sourcing.prazo_emergencial_estourado(e),
            "requisicao": {**_col(req), "itens": [_col(i) for i in req.itens]},
            "ordens": [_col(o) for o in service.ordens_da_requisicao(db, req)],
            "trilha_de_auditoria": [_col(t) for t in trilha]}


def _emg(db: Session, id: int, ctx: Contexto) -> CompraEmergencial:
    return _da_filial(db, CompraEmergencial, id, ctx, "Compra emergencial")


@router.get("/emergenciais")
def listar_emergenciais(status: str | None = None, ctx: Contexto = Depends(perm(EMG, "consultar")),
                        db: Session = Depends(get_db)):
    st = select(CompraEmergencial).where(CompraEmergencial.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(CompraEmergencial.status == status)
    return [_emg_out(db, e) for e in db.scalars(st.order_by(CompraEmergencial.id.desc()).limit(500))]


@router.get("/emergenciais/{id}")
def obter_emergencial(id: int, ctx: Contexto = Depends(perm(EMG, "consultar")), db: Session = Depends(get_db)):
    return _emg_out(db, _emg(db, id, ctx))


@router.post("/emergenciais", status_code=201)
def solicitar_emergencial(dados: EmergencialIn, ctx: Contexto = Depends(perm(EMG, "incluir")),
                          db: Session = Depends(get_db)):
    e = sourcing.solicitar_emergencial(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _emg_out(db, e)


@router.put("/emergenciais/{id}")
def alterar_emergencial(id: int, dados: EmergencialIn, ctx: Contexto = Depends(perm(EMG, "alterar")),
                        db: Session = Depends(get_db)):
    e = sourcing.atualizar_emergencial(db, _emg(db, id, ctx), dados, ctx.usuario.id)
    db.commit()
    return _emg_out(db, e)


@router.post("/emergenciais/{id}/decidir")
def decidir_emergencial(id: int, dados: DecisaoEmergencialIn, ctx: Contexto = Depends(perm(EMG, "aprovar")),
                        db: Session = Depends(get_db)):
    e = sourcing.decidir_emergencial(db, _emg(db, id, ctx), dados.aprovar, dados.parecer, ctx.usuario)
    db.commit()
    return _emg_out(db, e)


@router.post("/emergenciais/{id}/emitir")
def emitir_emergencial(id: int, dados: EmitirEmergencialIn, ctx: Contexto = Depends(perm(EMG, "emitir")),
                       db: Session = Depends(get_db)):
    e = _emg(db, id, ctx)
    sourcing.emitir_emergencial(db, e, dados, ctx.usuario.id)
    db.commit()
    return _emg_out(db, e)


# ==== homologação (ERP-0052) ==========================================================

def _hom_out(db: Session, h: HomologacaoCategoria) -> dict:
    cat = db.get(CategoriaCompra, h.categoria_id)
    return {**_col(h), "fornecedor": _nome(db, h.fornecedor_id), "categoria": cat.nome if cat else "",
            "documentacao_exigida": sourcing.documentos_da_categoria(cat),
            "documentos": [{**_col(d), "status": gestao.situacao_documento(d)} for d in h.documentos]}


def _hom(db: Session, id: int, ctx: Contexto) -> HomologacaoCategoria:
    return _da_coligada(db, HomologacaoCategoria, id, ctx, "Homologação")


@router.get("/homologacoes")
def listar_homologacoes(status: str | None = None, fornecedor_id: int | None = None, categoria_id: int | None = None,
                        ctx: Contexto = Depends(perm(HOM, "consultar")), db: Session = Depends(get_db)):
    st = select(HomologacaoCategoria).where(HomologacaoCategoria.coligada_id == ctx.coligada.id)
    if status:
        st = st.where(HomologacaoCategoria.status == status)
    if fornecedor_id:
        st = st.where(HomologacaoCategoria.fornecedor_id == fornecedor_id)
    if categoria_id:
        st = st.where(HomologacaoCategoria.categoria_id == categoria_id)
    return [_hom_out(db, h) for h in db.scalars(st.order_by(HomologacaoCategoria.id.desc()))]


@router.get("/homologacoes/{id}")
def obter_homologacao(id: int, ctx: Contexto = Depends(perm(HOM, "consultar")), db: Session = Depends(get_db)):
    return _hom_out(db, _hom(db, id, ctx))


@router.post("/homologacoes", status_code=201)
def criar_homologacao(dados: HomologacaoIn, ctx: Contexto = Depends(perm(HOM, "incluir")),
                      db: Session = Depends(get_db)):
    h = gestao.salvar_homologacao(db, ctx.coligada.id, dados, ctx.usuario.id)
    db.commit()
    return _hom_out(db, h)


@router.put("/homologacoes/{id}")
def alterar_homologacao(id: int, dados: HomologacaoIn, ctx: Contexto = Depends(perm(HOM, "alterar")),
                        db: Session = Depends(get_db)):
    h = gestao.salvar_homologacao(db, ctx.coligada.id, dados, ctx.usuario.id, _hom(db, id, ctx))
    db.commit()
    return _hom_out(db, h)


@router.post("/homologacoes/{id}/aprovar")
def aprovar_homologacao(id: int, dados: AprovarHomologacaoIn, ctx: Contexto = Depends(perm(HOM, "aprovar")),
                        db: Session = Depends(get_db)):
    h = gestao.aprovar_homologacao(db, _hom(db, id, ctx), dados.parecer, ctx.usuario.id)
    db.commit()
    return _hom_out(db, h)


@router.post("/homologacoes/{id}/situacao")
def situacao_homologacao(id: int, dados: SituacaoHomologacaoIn, ctx: Contexto = Depends(perm(HOM, "aprovar")),
                         db: Session = Depends(get_db)):
    h = gestao.mudar_situacao_homologacao(db, _hom(db, id, ctx), dados.situacao, dados.motivo, ctx.usuario.id)
    db.commit()
    return _hom_out(db, h)


# ==== avaliação (ERP-0053) ============================================================

def _ava_out(db: Session, a: AvaliacaoCompras) -> dict:
    return {**_col(a, "metricas"), "fornecedor": _nome(db, a.fornecedor_id)}


def _ava(db: Session, id: int, ctx: Contexto) -> AvaliacaoCompras:
    return _da_coligada(db, AvaliacaoCompras, id, ctx, "Avaliação")


@router.get("/avaliacoes")
def listar_avaliacoes(fornecedor_id: int | None = None, ctx: Contexto = Depends(perm(AVA, "consultar")),
                      db: Session = Depends(get_db)):
    st = select(AvaliacaoCompras).where(AvaliacaoCompras.coligada_id == ctx.coligada.id)
    if fornecedor_id:
        st = st.where(AvaliacaoCompras.fornecedor_id == fornecedor_id)
    return [_ava_out(db, a) for a in db.scalars(st.order_by(AvaliacaoCompras.id.desc()))]


@router.get("/avaliacoes/previa")
def previa_avaliacao(fornecedor_id: int, inicio: date, fim: date, ctx: Contexto = Depends(perm(AVA, "consultar")),
                     db: Session = Depends(get_db)):
    return gestao.apurar_metricas(db, ctx.coligada.id, fornecedor_id, inicio, fim)


@router.get("/avaliacoes/{id}")
def obter_avaliacao(id: int, ctx: Contexto = Depends(perm(AVA, "consultar")), db: Session = Depends(get_db)):
    return _ava_out(db, _ava(db, id, ctx))


@router.post("/avaliacoes", status_code=201)
def criar_avaliacao(dados: AvaliacaoIn, ctx: Contexto = Depends(perm(AVA, "incluir")), db: Session = Depends(get_db)):
    a = gestao.criar_avaliacao(db, ctx.coligada.id, dados, ctx.usuario.id)
    db.commit()
    return _ava_out(db, a)


@router.put("/avaliacoes/{id}")
def alterar_avaliacao(id: int, dados: AvaliacaoAjusteIn, ctx: Contexto = Depends(perm(AVA, "alterar")),
                      db: Session = Depends(get_db)):
    a = gestao.atualizar_avaliacao(db, _ava(db, id, ctx), dados)
    db.commit()
    return _ava_out(db, a)


@router.post("/avaliacoes/{id}/concluir")
def concluir_avaliacao(id: int, dados: ConcluirAvaliacaoIn, ctx: Contexto = Depends(perm(AVA, "concluir")),
                       db: Session = Depends(get_db)):
    a = gestao.concluir_avaliacao(db, _ava(db, id, ctx), dados.aplicar_suspensao, ctx.usuario.id)
    db.commit()
    return _ava_out(db, a)


# ==== savings (ERP-0054) ==============================================================

def _sav_out(db: Session, s: Saving) -> dict:
    o = db.get(OrdemCompra, s.ordem_id)
    return {**_col(s, "itens"), "ordem_numero": o.numero, "fornecedor": _nome(db, o.fornecedor_id)}


def _sav(db: Session, id: int, ctx: Contexto) -> Saving:
    return _da_filial(db, Saving, id, ctx, "Saving")


@router.get("/savings")
def listar_savings(status: str | None = None, ctx: Contexto = Depends(perm(SAV, "consultar")),
                   db: Session = Depends(get_db)):
    st = select(Saving).where(Saving.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Saving.status == status)
    linhas = [_sav_out(db, s) for s in db.scalars(st.order_by(Saving.id.desc()).limit(1000))]
    return {"savings": linhas,
            "totais": {"negociado": sum((Decimal(l["saving_negociado"]) for l in linhas), Decimal(0)),
                       "realizado": sum((Decimal(l["saving_realizado"]) for l in linhas), Decimal(0)),
                       "validado": sum((Decimal(l["saving_realizado"]) for l in linhas if l["status"] == "VALIDADO"),
                                       Decimal(0))}}


@router.get("/savings/{id}")
def obter_saving(id: int, ctx: Contexto = Depends(perm(SAV, "consultar")), db: Session = Depends(get_db)):
    return _sav_out(db, _sav(db, id, ctx))


@router.post("/savings", status_code=201)
def apurar_saving(dados: SavingIn, ctx: Contexto = Depends(perm(SAV, "apurar")), db: Session = Depends(get_db)):
    s = gestao.apurar_saving(db, _oc(db, dados.ordem_id, ctx), ctx.usuario.id)
    db.commit()
    return _sav_out(db, s)


@router.post("/savings/{id}/reapurar")
def reapurar_saving(id: int, ctx: Contexto = Depends(perm(SAV, "apurar")), db: Session = Depends(get_db)):
    s = _sav(db, id, ctx)
    s = gestao.apurar_saving(db, _oc(db, s.ordem_id, ctx), ctx.usuario.id)
    db.commit()
    return _sav_out(db, s)


@router.post("/savings/{id}/validar")
def validar_saving(id: int, dados: ValidarSavingIn, ctx: Contexto = Depends(perm(SAV, "validar")),
                   db: Session = Depends(get_db)):
    s = gestao.validar_saving(db, _sav(db, id, ctx), dados.aprovar, dados.motivo, ctx.usuario.id)
    db.commit()
    return _sav_out(db, s)


# ==== visão P2P =======================================================================

@router.get("/p2p/{requisicao_id}")
def visao_p2p(requisicao_id: int, ctx: Contexto = Depends(perm(REQ, "consultar")), db: Session = Depends(get_db)):
    return gestao.visao_p2p(db, _req(db, requisicao_id, ctx))
