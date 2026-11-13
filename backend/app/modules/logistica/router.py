"""Rotas da logística e transportes (Atlas ERP-0080 a ERP-0091)."""
import json
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.cadastros.models import Parceiro
from app.modules.logistica import service
from app.modules.logistica.models import (
    ComprovanteEntrega, Consolidacao, Container, ContratacaoFrete, CustoFrete, EventoRastreio,
    FaixaFrete, OcorrenciaTransporte, OrdemTransporte, ParadaEntrega, Romaneio, Roteiro, TabelaFrete,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/logistica", tags=["Logística"])
FRE, TRA, ENT, CON, CUS, IND = "LOG_FRETES", "LOG_TRANSPORTES", "LOG_ENTREGAS", "LOG_CONTAINERS", "LOG_CUSTOS", "LOG_INDICADORES"
Modal = Literal["RODOVIARIO", "AEREO", "MARITIMO", "FERROVIARIO", "CABOTAGEM"]
Hora = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


# ---- schemas ------------------------------------------------------------------------------------------

class FaixaIn(BaseModel):
    peso_ate: Decimal = Field(gt=0)
    valor: Decimal = Field(ge=0)


class TabelaIn(BaseModel):
    transportadora_id: int
    descricao: str = Field(min_length=3, max_length=120)
    modal: Modal = "RODOVIARIO"
    uf_origem: str | None = Field(default=None, max_length=2)
    uf_destino: str | None = Field(default=None, max_length=2)
    vigencia_inicio: date
    vigencia_fim: date | None = None
    prazo_dias: int = Field(default=1, ge=0, le=180)
    frete_minimo: Decimal = Field(default=Decimal(0), ge=0)
    ad_valorem_percentual: Decimal = Field(default=Decimal(0), ge=0, le=100)
    gris_percentual: Decimal = Field(default=Decimal(0), ge=0, le=100)
    pedagio_fracao_100kg: Decimal = Field(default=Decimal(0), ge=0)
    valor_km: Decimal = Field(default=Decimal(0), ge=0)
    excedente_kg: Decimal = Field(default=Decimal(0), ge=0)
    fator_cubagem: Decimal = Field(default=Decimal(300), gt=0)
    ativo: bool = True
    faixas: list[FaixaIn] = Field(min_length=1)


class SimulacaoIn(BaseModel):
    peso: Decimal = Field(gt=0)
    volume_m3: Decimal = Field(default=Decimal(0), ge=0)
    valor_mercadoria: Decimal = Field(default=Decimal(0), ge=0)
    distancia_km: Decimal = Field(default=Decimal(0), ge=0)


class ContratacaoIn(BaseModel):
    pedido_id: int | None = None
    referencia_pedido: str | None = Field(default=None, max_length=40)
    origem: str = Field(min_length=2, max_length=120)
    destino: str = Field(min_length=2, max_length=120)
    uf_origem: str = Field(min_length=2, max_length=2)
    uf_destino: str = Field(min_length=2, max_length=2)
    distancia_km: Decimal = Field(default=Decimal(0), ge=0)
    modal: Modal = "RODOVIARIO"
    tipo_carga: Literal["FRACIONADA", "LOTACAO", "PERIGOSA", "REFRIGERADA", "GRANEL"] = "FRACIONADA"
    peso_estimado: Decimal = Field(gt=0)
    volume_estimado: Decimal = Field(default=Decimal(0), ge=0)
    valor_mercadoria: Decimal = Field(default=Decimal(0), ge=0)
    seguro: bool = False
    apolice_seguro: str | None = Field(default=None, max_length=40)
    data_coleta: date


class CotacaoManualIn(BaseModel):
    transportadora_id: int
    modal: Modal = "RODOVIARIO"
    preco: Decimal = Field(gt=0)
    prazo_dias: int = Field(ge=0, le=180)
    observacao: str | None = Field(default=None, max_length=255)


class ContratarIn(BaseModel):
    cotacao_id: int
    justificativa: str | None = Field(default=None, max_length=255)


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=255)


class OrdemIn(BaseModel):
    contratacao_id: int | None = None
    transportadora_id: int | None = None
    modal: Modal = "RODOVIARIO"
    veiculo_placa: str | None = Field(default=None, max_length=7)
    capacidade_kg: Decimal = Field(default=Decimal(0), ge=0)
    motorista_nome: str | None = Field(default=None, max_length=120)
    motorista_cpf: str | None = Field(default=None, max_length=11)
    origem: str | None = Field(default=None, max_length=120)
    rota_prevista: str | None = None
    entrega_prevista: date | None = None
    valor_frete_previsto: Decimal = Field(default=Decimal(0), ge=0)


class ItemQtdIn(BaseModel):
    movimento_item_id: int
    quantidade: Decimal = Field(ge=0)


class DocumentoIn(BaseModel):
    movimento_id: int
    janela_inicio: str | None = Hora
    janela_fim: str | None = Hora
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)
    volumes: int | None = Field(default=None, ge=1, le=9999)
    itens: list[ItemQtdIn] | None = None  # entrega parcial: quantidades por item


class SequenciaIn(BaseModel):
    paradas: list[int] = Field(min_length=1)


class FiscaisIn(BaseModel):
    cte_id: int | None = None
    chave_cte: str | None = Field(default=None, max_length=60)
    mdfe_id: int | None = None
    chave_mdfe: str | None = Field(default=None, max_length=60)


class EventoIn(BaseModel):
    status: str = Field(min_length=3, max_length=20)
    local: str = Field(min_length=2, max_length=120)
    data_hora: datetime | None = None
    descricao: str | None = Field(default=None, max_length=255)
    evidencia: str | None = None
    previsao_chegada: datetime | None = None
    origem: Literal["MANUAL", "TRANSPORTADORA"] = "MANUAL"


class ParadaRoteiroIn(BaseModel):
    movimento_id: int
    latitude: Decimal = Field(ge=-90, le=90)
    longitude: Decimal = Field(ge=-180, le=180)
    janela_inicio: str | None = Hora
    janela_fim: str | None = Hora
    volume_m3: Decimal = Field(default=Decimal(0), ge=0)


class RoteiroIn(BaseModel):
    data: date
    centro_distribuicao: str = Field(min_length=2, max_length=120)
    cd_latitude: Decimal = Field(ge=-90, le=90)
    cd_longitude: Decimal = Field(ge=-180, le=180)
    hora_saida: str = Field(default="08:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    velocidade_media_kmh: Decimal = Field(default=Decimal(40), gt=0, le=120)
    tempo_parada_min: int = Field(default=15, ge=0, le=480)
    capacidade_kg: Decimal = Field(gt=0)
    capacidade_m3: Decimal = Field(default=Decimal(0), ge=0)
    retorna_cd: bool = True
    restricoes: str | None = Field(default=None, max_length=500)
    paradas: list[ParadaRoteiroIn] = []


class AprovarRoteiroIn(BaseModel):
    justificativa: str | None = Field(default=None, max_length=255)


class VeiculoIn(BaseModel):
    transportadora_id: int | None = None
    veiculo_placa: str | None = Field(default=None, max_length=7)
    motorista_nome: str | None = Field(default=None, max_length=120)
    motorista_cpf: str | None = Field(default=None, max_length=11)
    capacidade_kg: Decimal | None = Field(default=None, ge=0)


class RomaneioIn(BaseModel):
    ordem_id: int


class RomaneioAltIn(BaseModel):
    lacre: str | None = Field(default=None, max_length=40)
    conferente_nome: str | None = Field(default=None, max_length=120)


class EtiquetaIn(BaseModel):
    etiqueta: str = Field(min_length=3, max_length=30)


class FecharRomaneioIn(BaseModel):
    conferente: str = Field(min_length=3, max_length=120)
    assinatura: str = Field(min_length=3)
    lacre: str = Field(min_length=3, max_length=40)


class ContainerIn(BaseModel):
    codigo: str = Field(min_length=11, max_length=11)
    tipo: Literal["20DC", "40DC", "40HC", "20RF", "40RF"]
    fornecedor_id: int
    booking: str | None = Field(default=None, max_length=40)
    navio: str | None = Field(default=None, max_length=80)
    porto_embarque: str = Field(min_length=2, max_length=80)
    porto_destino: str = Field(min_length=2, max_length=80)
    capacidade_kg: Decimal | None = Field(default=None, gt=0)
    capacidade_m3: Decimal | None = Field(default=None, gt=0)
    etd: date
    eta: date
    eta_fonte: Literal["ARMADOR", "TRANSPORTADORA", "GPS", "MANUAL", "ESTIMADA"] | None = None  # V10-LOG-01


class CargaIn(BaseModel):
    movimento_id: int | None = None
    referencia_oc: str | None = Field(default=None, max_length=40)
    produto_id: int
    quantidade: Decimal = Field(gt=0)
    peso: Decimal | None = Field(default=None, ge=0)
    volume_m3: Decimal = Field(default=Decimal(0), ge=0)


class StatusContainerIn(BaseModel):
    status: Literal["EMBARCADO", "EM_TRANSITO", "NO_PORTO", "LIBERADO", "RECEBIDO", "CANCELADO"]
    numero_di: str | None = Field(default=None, max_length=20)
    local: str | None = Field(default=None, max_length=120)


class ConsolidacaoIn(BaseModel):
    origem: str = Field(min_length=2, max_length=120)
    destino_uf: str = Field(min_length=2, max_length=2)
    destino_cidade: str | None = Field(default=None, max_length=80)
    capacidade_kg: Decimal = Field(gt=0)
    capacidade_m3: Decimal = Field(default=Decimal(0), ge=0)
    criterio_rateio: Literal["PESO", "VALOR", "VOLUME"] = "PESO"
    custo_total: Decimal = Field(default=Decimal(0), ge=0)


class VolumeItemIn(BaseModel):
    movimento_item_id: int
    volume_m3: Decimal = Field(ge=0)


class PedidoConsolidacaoIn(BaseModel):
    movimento_id: int
    volumes: list[VolumeItemIn] = []


class FecharConsolidacaoIn(BaseModel):
    custo_total: Decimal | None = Field(default=None, ge=0)


class OcorrenciaIn(BaseModel):
    ordem_id: int
    parada_id: int | None = None
    tipo: Literal["ATRASO", "AVARIA", "EXTRAVIO", "RECUSA", "CLIENTE_AUSENTE", "ENDERECO_NAO_LOCALIZADO", "ROUBO", "OUTRA"]
    data: datetime | None = None
    local: str = Field(min_length=2, max_length=120)
    descricao: str = Field(min_length=5, max_length=500)
    impacto_prazo_horas: int = Field(default=0, ge=0, le=2400)
    responsavel_tratativa: str | None = Field(default=None, max_length=120)
    previsao_resolucao: date | None = None
    foto: str | None = None
    valor_prejuizo: Decimal = Field(default=Decimal(0), ge=0)
    cobrar_transportadora: bool = False


class OcorrenciaAltIn(BaseModel):
    responsavel_tratativa: str | None = Field(default=None, max_length=120)
    previsao_resolucao: date | None = None
    descricao: str = Field(min_length=5, max_length=500)
    foto: str | None = None
    valor_prejuizo: Decimal = Field(default=Decimal(0), ge=0)
    cobrar_transportadora: bool = False


class AcaoIn(BaseModel):
    responsavel: str = Field(min_length=2, max_length=120)
    acao: str = Field(min_length=3, max_length=255)
    prazo: date


class SolucaoIn(BaseModel):
    solucao: str = Field(min_length=5, max_length=500)


class ConferenciaIn(BaseModel):
    item_id: int
    quantidade_entregue: Decimal = Field(ge=0)
    quantidade_aceita: Decimal = Field(ge=0)
    ocorrencia: str | None = Field(default=None, max_length=255)


class PodIn(BaseModel):
    data_efetiva: datetime | None = None
    recebedor_nome: str = Field(min_length=3, max_length=120)
    recebedor_documento: str = Field(min_length=11, max_length=18)
    assinatura: str | None = None
    imagem_comprovante: str | None = None
    documento_recebedor: str | None = None
    ressalvas: str | None = Field(default=None, max_length=500)
    geolocalizacao_consentida: bool = False
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)
    itens: list[ConferenciaIn] = []


class CustoIn(BaseModel):
    ordem_id: int | None = None
    consolidacao_id: int | None = None
    transportadora_id: int
    chave_cte: str = Field(min_length=44, max_length=60)
    numero_cte: str = Field(min_length=1, max_length=10)
    emissao: date
    vencimento: date
    valor_frete: Decimal = Field(ge=0)
    ad_valorem: Decimal = Field(default=Decimal(0), ge=0)
    pedagio: Decimal = Field(default=Decimal(0), ge=0)
    seguro: Decimal = Field(default=Decimal(0), ge=0)
    despesa_adicional: Decimal = Field(default=Decimal(0), ge=0)
    tolerancia_percentual: Decimal = Field(default=Decimal(2), ge=0, le=100)
    justificativa_divergencia: str | None = Field(default=None, max_length=500)
    criterio_rateio: Literal["PESO", "VALOR"] = "PESO"
    centro_custo_id: int | None = None
    natureza_id: int | None = None
    documento_transporte: str | None = None


class CustoAltIn(BaseModel):
    vencimento: date
    valor_frete: Decimal = Field(ge=0)
    ad_valorem: Decimal = Field(default=Decimal(0), ge=0)
    pedagio: Decimal = Field(default=Decimal(0), ge=0)
    seguro: Decimal = Field(default=Decimal(0), ge=0)
    despesa_adicional: Decimal = Field(default=Decimal(0), ge=0)
    tolerancia_percentual: Decimal = Field(default=Decimal(2), ge=0, le=100)
    justificativa_divergencia: str | None = Field(default=None, max_length=500)
    criterio_rateio: Literal["PESO", "VALOR"] = "PESO"
    centro_custo_id: int | None = None
    natureza_id: int | None = None
    documento_transporte: str | None = None


# ---- helpers ------------------------------------------------------------------------------------------

def _linha(obj, excluir: tuple[str, ...] = ()) -> dict:
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns if c.name not in excluir}


def _nome(db: Session, parceiro_id: int | None) -> str | None:
    p = db.get(Parceiro, parceiro_id) if parceiro_id else None
    return p.nome if p else None


def _da_filial(db: Session, modelo, id: int, ctx: Contexto, rotulo: str):
    obj = db.get(modelo, id)
    if obj is None or obj.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, f"{rotulo} não encontrado(a)")
    return obj


def _tabela(db: Session, id: int, ctx: Contexto) -> TabelaFrete:
    t = db.get(TabelaFrete, id)
    if t is None or t.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Tabela de frete não encontrada")
    return t


def _container(db: Session, id: int, ctx: Contexto) -> Container:
    c = db.get(Container, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Container não encontrado")
    return c


def _tabela_out(db: Session, t: TabelaFrete) -> dict:
    return {**_linha(t), "transportadora": _nome(db, t.transportadora_id),
            "faixas": [{"peso_ate": f.peso_ate, "valor": f.valor} for f in t.faixas]}


def _contratacao_out(db: Session, c: ContratacaoFrete) -> dict:
    return {**_linha(c), "transportadora": _nome(db, c.transportadora_id),
            "cotacoes": [{**_linha(x), "componentes": json.loads(x.componentes or "[]"),
                          "transportadora": _nome(db, x.transportadora_id)} for x in c.cotacoes]}


def _parada_out(db: Session, p: ParadaEntrega) -> dict:
    pod = db.scalar(select(ComprovanteEntrega.id).where(ComprovanteEntrega.parada_id == p.id))
    return {**_linha(p), "cliente": _nome(db, p.parceiro_id), "comprovante_id": pod,
            "itens": [_linha(i) for i in p.itens]}


def _ordem_out(db: Session, o: OrdemTransporte, detalhe: bool = True) -> dict:
    base = {**_linha(o), "transportadora": _nome(db, o.transportadora_id) or "Frota própria",
            "entregas": len(o.paradas), "peso_total": sum((p.peso for p in o.paradas), Decimal(0)),
            "valor_total": sum((p.valor for p in o.paradas), Decimal(0)),
            "entregues": sum(1 for p in o.paradas if p.status in service.FINAIS)}
    if detalhe:
        base["paradas"] = [_parada_out(db, p) for p in o.paradas]
        base["romaneio"] = db.scalar(select(Romaneio.id).where(Romaneio.ordem_id == o.id, Romaneio.estado != "CANCELADO"))
        base["ocorrencias_abertas"] = len(list(db.scalars(select(OcorrenciaTransporte.id).where(
            OcorrenciaTransporte.ordem_id == o.id, OcorrenciaTransporte.estado.in_(("ABERTA", "EM_TRATATIVA"))))))
    return base


def _eventos(db: Session, filtro) -> list[dict]:
    return [_linha(e) for e in db.scalars(select(EventoRastreio).where(filtro).order_by(EventoRastreio.data_hora.desc(),
                                                                                       EventoRastreio.id.desc()))]


def _roteiro_out(r: Roteiro, db: Session) -> dict:
    return {**_linha(r), "peso_total": sum((p.peso for p in r.paradas), Decimal(0)),
            "paradas": [{**_linha(p), "cliente": _nome(db, p.parceiro_id)}
                        for p in sorted(r.paradas, key=lambda x: (x.sequencia or 999, x.id))]}


def _romaneio_out(db: Session, r: Romaneio) -> dict:
    o = db.get(OrdemTransporte, r.ordem_id)
    return {**_linha(r), "ordem_numero": o.numero, "transportadora": _nome(db, r.transportadora_id) or "Frota própria",
            "pedidos": sorted({p.documento for p in o.paradas if p.documento}),
            "conferidos": sum(1 for v in r.volumes if v.conferido), "volumes": [_linha(v) for v in r.volumes]}


def _container_out(db: Session, c: Container) -> dict:
    return {**_linha(c), **service.ocupacao(c), **service.eta_info(c.eta_fonte), "fornecedor": _nome(db, c.fornecedor_id),
            "cargas": [_linha(x) for x in c.cargas]}


def _consolidacao_out(db: Session, c: Consolidacao) -> dict:
    return {**_linha(c), "peso_total": sum((i.peso for i in c.itens), Decimal(0)),
            "volume_total": sum((i.volume_m3 for i in c.itens), Decimal(0)),
            "capacidade_disponivel_kg": c.capacidade_kg - sum((i.peso for i in c.itens), Decimal(0)),
            "pedidos": len({i.movimento_id for i in c.itens}), "itens": [_linha(i) for i in c.itens]}


def _ocorrencia_out(db: Session, oc: OcorrenciaTransporte) -> dict:
    o = db.get(OrdemTransporte, oc.ordem_id)
    return {**_linha(oc), "ordem_numero": o.numero, "transportadora": _nome(db, oc.transportadora_id) or "Frota própria",
            "acoes": [_linha(a) for a in oc.acoes]}


def _pod_out(db: Session, pod: ComprovanteEntrega) -> dict:
    p = db.get(ParadaEntrega, pod.parada_id)
    return {**_linha(pod), "documento": p.documento, "cliente": _nome(db, p.parceiro_id), "status": p.status,
            "ordem_id": p.ordem_id, "itens": [_linha(i) for i in p.itens]}


def _custo_out(db: Session, c: CustoFrete) -> dict:
    return {**_linha(c), "transportadora": _nome(db, c.transportadora_id), "rateios": [_linha(r) for r in c.rateios]}


# ---- tabelas de frete e contratação (ERP-0081) ----------------------------------------------------------

@router.get("/tabelas-frete")
def listar_tabelas(ctx: Contexto = Depends(perm(FRE, "consultar")), db: Session = Depends(get_db)):
    st = select(TabelaFrete).where(TabelaFrete.coligada_id == ctx.coligada.id).order_by(TabelaFrete.descricao)
    return [_tabela_out(db, t) for t in db.scalars(st)]


def _aplicar_tabela(db: Session, t: TabelaFrete, dados: TabelaIn, ctx: Contexto) -> None:
    service._parceiro(db, dados.transportadora_id, ctx.coligada.id)
    for k, v in dados.model_dump(exclude={"faixas"}).items():
        setattr(t, k, v.upper() if k in ("uf_origem", "uf_destino") and v else v)
    t.faixas = [FaixaFrete(peso_ate=f.peso_ate, valor=f.valor) for f in sorted(dados.faixas, key=lambda f: f.peso_ate)]
    service.validar_tabela(t)


@router.post("/tabelas-frete", status_code=201)
def criar_tabela(dados: TabelaIn, ctx: Contexto = Depends(perm(FRE, "incluir")), db: Session = Depends(get_db)):
    t = TabelaFrete(coligada_id=ctx.coligada.id)
    _aplicar_tabela(db, t, dados, ctx)
    db.add(t)
    db.commit()
    return _tabela_out(db, t)


@router.get("/tabelas-frete/{id}")
def obter_tabela(id: int, ctx: Contexto = Depends(perm(FRE, "consultar")), db: Session = Depends(get_db)):
    return _tabela_out(db, _tabela(db, id, ctx))


@router.put("/tabelas-frete/{id}")
def alterar_tabela(id: int, dados: TabelaIn, ctx: Contexto = Depends(perm(FRE, "alterar")), db: Session = Depends(get_db)):
    t = _tabela(db, id, ctx)
    _aplicar_tabela(db, t, dados, ctx)
    db.commit()
    return _tabela_out(db, t)


@router.post("/tabelas-frete/{id}/simular")
def simular_frete(id: int, dados: SimulacaoIn, ctx: Contexto = Depends(perm(FRE, "consultar")), db: Session = Depends(get_db)):
    return service.calcular_frete(_tabela(db, id, ctx), dados.peso, dados.volume_m3, dados.valor_mercadoria, dados.distancia_km)


@router.get("/contratacoes")
def listar_contratacoes(estado: str | None = None, ctx: Contexto = Depends(perm(FRE, "consultar")),
                        db: Session = Depends(get_db)):
    st = select(ContratacaoFrete).where(ContratacaoFrete.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(ContratacaoFrete.estado == estado)
    return [_contratacao_out(db, c) for c in db.scalars(st.order_by(ContratacaoFrete.id.desc()).limit(500))]


def _aplicar_contratacao(db: Session, c: ContratacaoFrete, dados: ContratacaoIn, ctx: Contexto) -> None:
    if dados.pedido_id:
        classe = "COMPRA" if _classe(db, dados.pedido_id) == "COMPRA" else "VENDA"
        m = service._movimento(db, dados.pedido_id, ctx.filiais_ids, classe)
        c.referencia_pedido = dados.referencia_pedido or service._documento(m)
    for k, v in dados.model_dump().items():
        if k == "referencia_pedido" and not v:
            continue
        setattr(c, k, v.upper() if k in ("uf_origem", "uf_destino") else v)
    service.validar_contratacao(c)


def _classe(db: Session, movimento_id: int) -> str | None:
    from app.modules.movimentos.models import Movimento
    m = db.get(Movimento, movimento_id)
    return m.tipo.classe if m else None


@router.post("/contratacoes", status_code=201)
def criar_contratacao(dados: ContratacaoIn, ctx: Contexto = Depends(perm(FRE, "incluir")), db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    from app.modules.core.service import proximo_numero
    c = ContratacaoFrete(filial_id=filial.id, numero=proximo_numero(db, filial.id, "LOG-FRETE"),
                         responsavel_id=ctx.usuario.id)
    _aplicar_contratacao(db, c, dados, ctx)
    db.add(c)
    db.commit()
    return _contratacao_out(db, c)


@router.get("/contratacoes/{id}")
def obter_contratacao(id: int, ctx: Contexto = Depends(perm(FRE, "consultar")), db: Session = Depends(get_db)):
    return _contratacao_out(db, _da_filial(db, ContratacaoFrete, id, ctx, "Contratação"))


@router.put("/contratacoes/{id}")
def alterar_contratacao(id: int, dados: ContratacaoIn, ctx: Contexto = Depends(perm(FRE, "alterar")),
                        db: Session = Depends(get_db)):
    c = _da_filial(db, ContratacaoFrete, id, ctx, "Contratação")
    if c.estado not in ("RASCUNHO", "COTADA"):
        raise RegraNegocio(f"Contratação {c.estado.lower()} não pode ser alterada")
    _aplicar_contratacao(db, c, dados, ctx)
    for x in [x for x in c.cotacoes if x.origem == "TABELA"]:
        c.cotacoes.remove(x)  # dados mudaram: a cotação por tabela precisa ser refeita
    c.estado = "COTADA" if c.cotacoes else "RASCUNHO"
    db.commit()
    return _contratacao_out(db, c)


@router.post("/contratacoes/{id}/cotar")
def cotar(id: int, ctx: Contexto = Depends(perm(FRE, "alterar")), db: Session = Depends(get_db)):
    c = service.cotar(db, _da_filial(db, ContratacaoFrete, id, ctx, "Contratação"))
    db.commit()
    return _contratacao_out(db, c)


@router.post("/contratacoes/{id}/cotacoes", status_code=201)
def cotacao_manual(id: int, dados: CotacaoManualIn, ctx: Contexto = Depends(perm(FRE, "alterar")),
                   db: Session = Depends(get_db)):
    c = _da_filial(db, ContratacaoFrete, id, ctx, "Contratação")
    service.cotacao_manual(db, c, dados.model_dump())
    db.commit()
    return _contratacao_out(db, c)


@router.post("/contratacoes/{id}/contratar")
def contratar(id: int, dados: ContratarIn, ctx: Contexto = Depends(perm(FRE, "aprovar")), db: Session = Depends(get_db)):
    c = service.contratar(db, _da_filial(db, ContratacaoFrete, id, ctx, "Contratação"), dados.cotacao_id, dados.justificativa)
    db.commit()
    return _contratacao_out(db, c)


@router.post("/contratacoes/{id}/cancelar")
def cancelar_contratacao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(FRE, "cancelar")),
                         db: Session = Depends(get_db)):
    c = service.cancelar_contratacao(db, _da_filial(db, ContratacaoFrete, id, ctx, "Contratação"), dados.motivo)
    db.commit()
    return _contratacao_out(db, c)


# ---- ordens de transporte (ERP-0082) ------------------------------------------------------------------

@router.get("/ordens")
def listar_ordens(estado: str | None = None, ctx: Contexto = Depends(perm(TRA, "consultar")), db: Session = Depends(get_db)):
    st = select(OrdemTransporte).where(OrdemTransporte.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(OrdemTransporte.estado == estado)
    return [_ordem_out(db, o, False) for o in db.scalars(st.order_by(OrdemTransporte.id.desc()).limit(500))]


@router.post("/ordens", status_code=201)
def criar_ordem(dados: OrdemIn, ctx: Contexto = Depends(perm(TRA, "incluir")), db: Session = Depends(get_db)):
    o = service.criar_ordem(db, ctx.exigir_filial(), dados.model_dump())
    db.commit()
    return _ordem_out(db, o)


@router.get("/ordens/{id}")
def obter_ordem(id: int, ctx: Contexto = Depends(perm(TRA, "consultar")), db: Session = Depends(get_db)):
    o = _da_filial(db, OrdemTransporte, id, ctx, "Ordem de transporte")
    return {**_ordem_out(db, o), "eventos": _eventos(db, EventoRastreio.ordem_id == o.id)}


@router.put("/ordens/{id}")
def alterar_ordem(id: int, dados: OrdemIn, ctx: Contexto = Depends(perm(TRA, "alterar")), db: Session = Depends(get_db)):
    o = service.alterar_ordem(db, _da_filial(db, OrdemTransporte, id, ctx, "Ordem de transporte"),
                              dados.model_dump(exclude={"contratacao_id"}))
    db.commit()
    return _ordem_out(db, o)


@router.post("/ordens/{id}/documentos", status_code=201)
def incluir_documento(id: int, dados: DocumentoIn, ctx: Contexto = Depends(perm(TRA, "alterar")),
                      db: Session = Depends(get_db)):
    o = _da_filial(db, OrdemTransporte, id, ctx, "Ordem de transporte")
    itens = {i.movimento_item_id: i.quantidade for i in dados.itens} if dados.itens is not None else None
    service.incluir_documento(db, o, dados.movimento_id, ctx.filiais_ids, janela_inicio=dados.janela_inicio,
                              janela_fim=dados.janela_fim, latitude=dados.latitude, longitude=dados.longitude,
                              volumes=dados.volumes, itens=itens)
    db.commit()
    return _ordem_out(db, o)


@router.delete("/ordens/{id}/paradas/{parada_id}", status_code=204)
def remover_parada(id: int, parada_id: int, ctx: Contexto = Depends(perm(TRA, "alterar")), db: Session = Depends(get_db)):
    service.remover_parada(db, _da_filial(db, OrdemTransporte, id, ctx, "Ordem de transporte"), parada_id)
    db.commit()


@router.put("/ordens/{id}/sequencia")
def reordenar(id: int, dados: SequenciaIn, ctx: Contexto = Depends(perm(TRA, "alterar")), db: Session = Depends(get_db)):
    o = _da_filial(db, OrdemTransporte, id, ctx, "Ordem de transporte")
    service.reordenar_paradas(db, o, dados.paradas)
    db.commit()
    db.refresh(o)
    return _ordem_out(db, o)


@router.post("/ordens/{id}/documentos-fiscais")
def vincular_fiscais(id: int, dados: FiscaisIn, ctx: Contexto = Depends(perm(TRA, "alterar")), db: Session = Depends(get_db)):
    o = service.vincular_documentos_fiscais(db, _da_filial(db, OrdemTransporte, id, ctx, "Ordem de transporte"),
                                            dados.model_dump())
    db.commit()
    return _ordem_out(db, o)


@router.post("/ordens/{id}/despachar")
def despachar(id: int, ctx: Contexto = Depends(perm(TRA, "despachar")), db: Session = Depends(get_db)):
    o = service.despachar(db, _da_filial(db, OrdemTransporte, id, ctx, "Ordem de transporte"))
    db.commit()
    return _ordem_out(db, o)


@router.post("/ordens/{id}/cancelar")
def cancelar_ordem(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(TRA, "cancelar")), db: Session = Depends(get_db)):
    o = service.cancelar_ordem(db, _da_filial(db, OrdemTransporte, id, ctx, "Ordem de transporte"), dados.motivo)
    db.commit()
    return _ordem_out(db, o)


@router.get("/saldo-entrega/{movimento_id}")
def saldo_entrega(movimento_id: int, ctx: Contexto = Depends(perm(TRA, "consultar")), db: Session = Depends(get_db)):
    from app.modules.cadastros.models import Produto
    from app.modules.movimentos.models import Movimento
    m = db.get(Movimento, movimento_id)
    if m is None or m.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Documento não encontrado")
    return {"movimento_id": m.id, "documento": service._documento(m), "cliente": m.parceiro_nome,
            "itens": [{"movimento_item_id": mi.id, "item": mi.item, "produto": db.get(Produto, mi.produto_id).descricao,
                       "quantidade": mi.quantidade, "saldo": service.saldo_item(db, mi)} for mi in m.itens]}


# ---- rastreamento (ERP-0085) ---------------------------------------------------------------------------

@router.get("/rastreamento")
def rastreamento(codigo: str | None = None, ctx: Contexto = Depends(perm(TRA, "consultar")), db: Session = Depends(get_db)):
    st = select(OrdemTransporte).where(OrdemTransporte.filial_id.in_(ctx.filiais_ids),
                                       OrdemTransporte.estado.in_(("EM_TRANSITO", "ENTREGUE", "ENTREGUE_PARCIAL")))
    if codigo:
        st = st.where(OrdemTransporte.codigo_rastreio == codigo.strip().upper())
    saida = []
    for o in db.scalars(st.order_by(OrdemTransporte.data_saida.desc()).limit(300)):
        oc = db.scalar(select(OcorrenciaTransporte).where(OcorrenciaTransporte.ordem_id == o.id,
                                                          OcorrenciaTransporte.estado.in_(("ABERTA", "EM_TRATATIVA")))
                       .order_by(OcorrenciaTransporte.id.desc()))
        atrasada = o.estado == "EM_TRANSITO" and o.previsao_chegada is not None and o.previsao_chegada < datetime.now()
        saida.append({"id": o.id, "codigo_rastreio": o.codigo_rastreio, "numero": o.numero, "estado": o.estado,
                      "transportadora": _nome(db, o.transportadora_id) or "Frota própria",
                      "pedidos": [p.documento for p in o.paradas], "ultimo_local": o.ultimo_local,
                      "ultimo_evento_em": o.ultimo_evento_em, "previsao_chegada": o.previsao_chegada,
                      "atrasada": atrasada, "ocorrencia": f"{oc.tipo}: {oc.descricao}" if oc else None})
    return saida


@router.get("/ordens/{id}/eventos")
def eventos_ordem(id: int, ctx: Contexto = Depends(perm(TRA, "consultar")), db: Session = Depends(get_db)):
    o = _da_filial(db, OrdemTransporte, id, ctx, "Ordem de transporte")
    return _eventos(db, EventoRastreio.ordem_id == o.id)


@router.post("/ordens/{id}/eventos", status_code=201)
def registrar_evento(id: int, dados: EventoIn, ctx: Contexto = Depends(perm(TRA, "alterar")), db: Session = Depends(get_db)):
    e = service.registrar_evento(db, ordem=_da_filial(db, OrdemTransporte, id, ctx, "Ordem de transporte"),
                                 dados=dados.model_dump())
    db.commit()
    return _linha(e)


# ---- roteirização (ERP-0083) ---------------------------------------------------------------------------

@router.get("/roteiros")
def listar_roteiros(estado: str | None = None, ctx: Contexto = Depends(perm(TRA, "consultar")), db: Session = Depends(get_db)):
    st = select(Roteiro).where(Roteiro.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(Roteiro.estado == estado)
    return [_roteiro_out(r, db) for r in db.scalars(st.order_by(Roteiro.data.desc(), Roteiro.id.desc()).limit(300))]


@router.post("/roteiros", status_code=201)
def criar_roteiro(dados: RoteiroIn, ctx: Contexto = Depends(perm(TRA, "incluir")), db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    from app.modules.core.service import proximo_numero
    r = Roteiro(filial_id=filial.id, numero=proximo_numero(db, filial.id, "LOG-ROT"), **dados.model_dump(exclude={"paradas"}))
    db.add(r)
    db.flush()
    service.definir_paradas_roteiro(db, r, [p.model_dump() for p in dados.paradas], ctx.filiais_ids)
    db.commit()
    return _roteiro_out(r, db)


@router.get("/roteiros/{id}")
def obter_roteiro(id: int, ctx: Contexto = Depends(perm(TRA, "consultar")), db: Session = Depends(get_db)):
    return _roteiro_out(_da_filial(db, Roteiro, id, ctx, "Roteiro"), db)


@router.put("/roteiros/{id}")
def alterar_roteiro(id: int, dados: RoteiroIn, ctx: Contexto = Depends(perm(TRA, "alterar")), db: Session = Depends(get_db)):
    r = _da_filial(db, Roteiro, id, ctx, "Roteiro")
    if r.estado not in ("RASCUNHO", "SUGERIDO"):
        raise RegraNegocio(f"Roteiro {r.estado.lower()} não é alterado")
    for k, v in dados.model_dump(exclude={"paradas"}).items():
        setattr(r, k, v)
    service.definir_paradas_roteiro(db, r, [p.model_dump() for p in dados.paradas], ctx.filiais_ids)
    db.commit()
    return _roteiro_out(r, db)


@router.post("/roteiros/{id}/otimizar")
def otimizar(id: int, ctx: Contexto = Depends(perm(TRA, "alterar")), db: Session = Depends(get_db)):
    r = service.otimizar(db, _da_filial(db, Roteiro, id, ctx, "Roteiro"))
    db.commit()
    return _roteiro_out(r, db)


@router.post("/roteiros/{id}/aprovar")
def aprovar_roteiro(id: int, dados: AprovarRoteiroIn, ctx: Contexto = Depends(perm(TRA, "aprovar")),
                    db: Session = Depends(get_db)):
    r = service.aprovar_roteiro(db, _da_filial(db, Roteiro, id, ctx, "Roteiro"), dados.justificativa)
    db.commit()
    return _roteiro_out(r, db)


@router.post("/roteiros/{id}/gerar-ordem", status_code=201)
def gerar_ordem_roteiro(id: int, dados: VeiculoIn, ctx: Contexto = Depends(perm(TRA, "incluir")),
                        db: Session = Depends(get_db)):
    r = _da_filial(db, Roteiro, id, ctx, "Roteiro")
    from app.modules.core.models import Filial
    o = service.gerar_ordem_do_roteiro(db, r, db.get(Filial, r.filial_id),
                                       dados.model_dump(exclude={"capacidade_kg"}, exclude_none=True))
    db.commit()
    return _ordem_out(db, o)


@router.post("/roteiros/{id}/cancelar")
def cancelar_roteiro(id: int, ctx: Contexto = Depends(perm(TRA, "cancelar")), db: Session = Depends(get_db)):
    r = _da_filial(db, Roteiro, id, ctx, "Roteiro")
    if r.estado in ("PROGRAMADO", "CANCELADO"):
        raise RegraNegocio(f"Roteiro {r.estado.lower()} não é cancelado; cancele a ordem gerada")
    r.estado = "CANCELADO"
    db.commit()
    return _roteiro_out(r, db)


# ---- romaneio (ERP-0084) -------------------------------------------------------------------------------

@router.get("/romaneios")
def listar_romaneios(estado: str | None = None, ctx: Contexto = Depends(perm(TRA, "consultar")), db: Session = Depends(get_db)):
    st = select(Romaneio).where(Romaneio.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(Romaneio.estado == estado)
    return [_romaneio_out(db, r) for r in db.scalars(st.order_by(Romaneio.id.desc()).limit(300))]


@router.post("/romaneios", status_code=201)
def gerar_romaneio(dados: RomaneioIn, ctx: Contexto = Depends(perm(TRA, "incluir")), db: Session = Depends(get_db)):
    r = service.gerar_romaneio(db, _da_filial(db, OrdemTransporte, dados.ordem_id, ctx, "Ordem de transporte"))
    db.commit()
    return _romaneio_out(db, r)


@router.get("/romaneios/{id}")
def obter_romaneio(id: int, ctx: Contexto = Depends(perm(TRA, "consultar")), db: Session = Depends(get_db)):
    return _romaneio_out(db, _da_filial(db, Romaneio, id, ctx, "Romaneio"))


@router.put("/romaneios/{id}")
def alterar_romaneio(id: int, dados: RomaneioAltIn, ctx: Contexto = Depends(perm(TRA, "alterar")), db: Session = Depends(get_db)):
    r = _da_filial(db, Romaneio, id, ctx, "Romaneio")
    if r.estado != "ABERTO":
        raise RegraNegocio(f"Romaneio {r.estado.lower()} não é alterado")
    r.lacre, r.conferente_nome = (dados.lacre or "").upper() or None, dados.conferente_nome
    db.commit()
    return _romaneio_out(db, r)


@router.post("/romaneios/{id}/conferir")
def conferir_volume(id: int, dados: EtiquetaIn, ctx: Contexto = Depends(perm(TRA, "alterar")), db: Session = Depends(get_db)):
    r = _da_filial(db, Romaneio, id, ctx, "Romaneio")
    service.conferir_volume(db, r, dados.etiqueta)
    db.commit()
    return _romaneio_out(db, r)


@router.post("/romaneios/{id}/fechar")
def fechar_romaneio(id: int, dados: FecharRomaneioIn, ctx: Contexto = Depends(perm(TRA, "alterar")),
                    db: Session = Depends(get_db)):
    r = service.fechar_conferencia(db, _da_filial(db, Romaneio, id, ctx, "Romaneio"), conferente=dados.conferente,
                                   assinatura=dados.assinatura, lacre=dados.lacre)
    db.commit()
    return _romaneio_out(db, r)


@router.post("/romaneios/{id}/expedir")
def expedir(id: int, ctx: Contexto = Depends(perm(TRA, "despachar")), db: Session = Depends(get_db)):
    r = service.expedir(db, _da_filial(db, Romaneio, id, ctx, "Romaneio"))
    db.commit()
    return _romaneio_out(db, r)


@router.post("/romaneios/{id}/cancelar")
def cancelar_romaneio(id: int, ctx: Contexto = Depends(perm(TRA, "cancelar")), db: Session = Depends(get_db)):
    r = _da_filial(db, Romaneio, id, ctx, "Romaneio")
    if r.estado in ("EXPEDIDO", "CANCELADO"):
        raise RegraNegocio(f"Romaneio {r.estado.lower()} não é cancelado")
    r.estado = "CANCELADO"
    db.commit()
    return _romaneio_out(db, r)


# ---- containers (ERP-0086) -----------------------------------------------------------------------------

@router.get("/containers")
def listar_containers(status: str | None = None, ctx: Contexto = Depends(perm(CON, "consultar")), db: Session = Depends(get_db)):
    st = select(Container).where(Container.coligada_id == ctx.coligada.id)
    if status:
        st = st.where(Container.status == status)
    return [_container_out(db, c) for c in db.scalars(st.order_by(Container.eta.desc()).limit(300))]


def _aplicar_container(db: Session, c: Container, dados: ContainerIn, ctx: Contexto) -> None:
    service._parceiro(db, dados.fornecedor_id, ctx.coligada.id, "Fornecedor")
    for k, v in dados.model_dump(exclude={"eta_fonte"}).items():
        setattr(c, k, v)
    service.validar_container(c)


@router.post("/containers", status_code=201)
def criar_container(dados: ContainerIn, ctx: Contexto = Depends(perm(CON, "incluir")), db: Session = Depends(get_db)):
    c = Container(coligada_id=ctx.coligada.id)
    _aplicar_container(db, c, dados, ctx)
    db.add(c)
    db.commit()
    return _container_out(db, c)


@router.get("/containers/{id}")
def obter_container(id: int, ctx: Contexto = Depends(perm(CON, "consultar")), db: Session = Depends(get_db)):
    c = _container(db, id, ctx)
    return {**_container_out(db, c), "eventos": _eventos(db, EventoRastreio.container_id == c.id)}


@router.put("/containers/{id}")
def alterar_container(id: int, dados: ContainerIn, ctx: Contexto = Depends(perm(CON, "alterar")), db: Session = Depends(get_db)):
    c = _container(db, id, ctx)
    if c.status in ("RECEBIDO", "CANCELADO"):
        raise RegraNegocio(f"Container {c.status.lower()} não é alterado")
    if c.status != "PLANEJADO" and (dados.codigo.upper() != c.codigo or dados.tipo != c.tipo):
        raise RegraNegocio("Depois do embarque só datas, navio e portos mudam")
    eta_antes = c.eta
    _aplicar_container(db, c, dados, ctx)
    if service.ocupacao(c)["peso_carregado"] > c.capacidade_kg:
        raise RegraNegocio("Capacidade menor que o peso já carregado")
    if dados.eta != eta_antes or dados.eta_fonte:  # V10-LOG-01: ETA com fonte; avisa Compras e Comercial
        nova, c.eta = c.eta, eta_antes
        service.atualizar_eta_container(db, c, nova, dados.eta_fonte or "MANUAL")
        from app.modules.integracoes import reacoes
        reacoes.processar_agora(db, "container_eta_changed")
    db.commit()
    return _container_out(db, c)


@router.post("/containers/{id}/cargas", status_code=201)
def adicionar_carga(id: int, dados: CargaIn, ctx: Contexto = Depends(perm(CON, "alterar")), db: Session = Depends(get_db)):
    c = _container(db, id, ctx)
    service.adicionar_carga(db, c, dados.model_dump(), ctx.filiais_ids)
    db.commit()
    return _container_out(db, c)


@router.delete("/containers/{id}/cargas/{carga_id}", status_code=204)
def remover_carga(id: int, carga_id: int, ctx: Contexto = Depends(perm(CON, "alterar")), db: Session = Depends(get_db)):
    c = _container(db, id, ctx)
    carga = next((x for x in c.cargas if x.id == carga_id), None)
    if carga is None:
        raise HTTPException(404, "Carga não encontrada")
    if c.status != "PLANEJADO":
        raise RegraNegocio("Carga embarcada não é removida")
    c.cargas.remove(carga)
    db.commit()


@router.post("/containers/{id}/status")
def status_container(id: int, dados: StatusContainerIn, ctx: Contexto = Depends(perm(CON, "alterar")),
                     db: Session = Depends(get_db)):
    c = service.avancar_container(db, _container(db, id, ctx), dados.status, numero_di=dados.numero_di, local=dados.local)
    db.commit()
    return _container_out(db, c)


@router.post("/containers/{id}/eventos", status_code=201)
def evento_container(id: int, dados: EventoIn, ctx: Contexto = Depends(perm(CON, "alterar")), db: Session = Depends(get_db)):
    e = service.registrar_evento(db, container=_container(db, id, ctx), dados=dados.model_dump())
    db.commit()
    return _linha(e)


# ---- consolidação (ERP-0087) ---------------------------------------------------------------------------

@router.get("/consolidacoes")
def listar_consolidacoes(estado: str | None = None, ctx: Contexto = Depends(perm(TRA, "consultar")),
                         db: Session = Depends(get_db)):
    st = select(Consolidacao).where(Consolidacao.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(Consolidacao.estado == estado)
    return [_consolidacao_out(db, c) for c in db.scalars(st.order_by(Consolidacao.id.desc()).limit(300))]


@router.post("/consolidacoes", status_code=201)
def criar_consolidacao(dados: ConsolidacaoIn, ctx: Contexto = Depends(perm(TRA, "incluir")), db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    from app.modules.core.service import proximo_numero
    c = Consolidacao(filial_id=filial.id, numero=proximo_numero(db, filial.id, "LOG-CONS"),
                     **{**dados.model_dump(), "destino_uf": dados.destino_uf.upper()})
    db.add(c)
    db.commit()
    return _consolidacao_out(db, c)


@router.get("/consolidacoes/{id}")
def obter_consolidacao(id: int, ctx: Contexto = Depends(perm(TRA, "consultar")), db: Session = Depends(get_db)):
    return _consolidacao_out(db, _da_filial(db, Consolidacao, id, ctx, "Consolidação"))


@router.put("/consolidacoes/{id}")
def alterar_consolidacao(id: int, dados: ConsolidacaoIn, ctx: Contexto = Depends(perm(TRA, "alterar")),
                         db: Session = Depends(get_db)):
    c = _da_filial(db, Consolidacao, id, ctx, "Consolidação")
    if c.estado != "ABERTA":
        raise RegraNegocio(f"Consolidação {c.estado.lower()} não é alterada")
    if c.itens and (dados.destino_uf.upper() != c.destino_uf or (dados.destino_cidade or "") != (c.destino_cidade or "")):
        raise RegraNegocio("Destino não muda com pedidos já consolidados")
    if dados.capacidade_kg < sum((i.peso for i in c.itens), Decimal(0)):
        raise RegraNegocio("Capacidade menor que o peso já consolidado")
    for k, v in dados.model_dump().items():
        setattr(c, k, v.upper() if k == "destino_uf" else v)
    db.commit()
    return _consolidacao_out(db, c)


@router.post("/consolidacoes/{id}/pedidos", status_code=201)
def consolidar_pedido(id: int, dados: PedidoConsolidacaoIn, ctx: Contexto = Depends(perm(TRA, "alterar")),
                      db: Session = Depends(get_db)):
    c = _da_filial(db, Consolidacao, id, ctx, "Consolidação")
    service.adicionar_pedido_consolidacao(db, c, dados.movimento_id, ctx.filiais_ids,
                                          {v.movimento_item_id: v.volume_m3 for v in dados.volumes})
    db.commit()
    return _consolidacao_out(db, c)


@router.delete("/consolidacoes/{id}/pedidos/{movimento_id}", status_code=204)
def retirar_pedido(id: int, movimento_id: int, ctx: Contexto = Depends(perm(TRA, "alterar")), db: Session = Depends(get_db)):
    c = _da_filial(db, Consolidacao, id, ctx, "Consolidação")
    itens = [i for i in c.itens if i.movimento_id == movimento_id]
    if not itens:
        raise HTTPException(404, "Pedido não está na consolidação")
    if c.estado != "ABERTA":
        raise RegraNegocio(f"Consolidação {c.estado.lower()}")
    for i in itens:
        c.itens.remove(i)
    db.commit()


@router.post("/consolidacoes/{id}/fechar")
def fechar_consolidacao(id: int, dados: FecharConsolidacaoIn, ctx: Contexto = Depends(perm(TRA, "alterar")),
                        db: Session = Depends(get_db)):
    c = service.fechar_consolidacao(db, _da_filial(db, Consolidacao, id, ctx, "Consolidação"), dados.custo_total)
    db.commit()
    return _consolidacao_out(db, c)


@router.post("/consolidacoes/{id}/programar", status_code=201)
def programar_consolidacao(id: int, dados: VeiculoIn, ctx: Contexto = Depends(perm(TRA, "incluir")),
                           db: Session = Depends(get_db)):
    c = _da_filial(db, Consolidacao, id, ctx, "Consolidação")
    from app.modules.core.models import Filial
    o = service.programar_consolidacao(db, c, db.get(Filial, c.filial_id), dados.model_dump(exclude_none=True))
    db.commit()
    return _ordem_out(db, o)


@router.post("/consolidacoes/{id}/cancelar")
def cancelar_consolidacao(id: int, ctx: Contexto = Depends(perm(TRA, "cancelar")), db: Session = Depends(get_db)):
    c = _da_filial(db, Consolidacao, id, ctx, "Consolidação")
    if c.estado not in ("ABERTA", "FECHADA"):
        raise RegraNegocio(f"Consolidação {c.estado.lower()} não é cancelada; cancele a ordem gerada")
    c.estado = "CANCELADA"
    db.commit()
    return _consolidacao_out(db, c)


# ---- ocorrências (ERP-0088) ----------------------------------------------------------------------------

@router.get("/ocorrencias")
def listar_ocorrencias(estado: str | None = None, ordem_id: int | None = None, ctx: Contexto = Depends(perm(ENT, "consultar")),
                       db: Session = Depends(get_db)):
    st = select(OcorrenciaTransporte).where(OcorrenciaTransporte.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(OcorrenciaTransporte.estado == estado)
    if ordem_id:
        st = st.where(OcorrenciaTransporte.ordem_id == ordem_id)
    return [_ocorrencia_out(db, oc) for oc in db.scalars(st.order_by(OcorrenciaTransporte.id.desc()).limit(500))]


@router.post("/ocorrencias", status_code=201)
def registrar_ocorrencia(dados: OcorrenciaIn, ctx: Contexto = Depends(perm(ENT, "incluir")), db: Session = Depends(get_db)):
    o = _da_filial(db, OrdemTransporte, dados.ordem_id, ctx, "Ordem de transporte")
    oc = service.registrar_ocorrencia(db, o, dados.model_dump(exclude={"ordem_id"}))
    db.commit()
    return _ocorrencia_out(db, oc)


@router.get("/ocorrencias/{id}")
def obter_ocorrencia(id: int, ctx: Contexto = Depends(perm(ENT, "consultar")), db: Session = Depends(get_db)):
    return _ocorrencia_out(db, _da_filial(db, OcorrenciaTransporte, id, ctx, "Ocorrência"))


@router.put("/ocorrencias/{id}")
def alterar_ocorrencia(id: int, dados: OcorrenciaAltIn, ctx: Contexto = Depends(perm(ENT, "alterar")),
                       db: Session = Depends(get_db)):
    oc = _da_filial(db, OcorrenciaTransporte, id, ctx, "Ocorrência")
    if oc.estado in ("RESOLVIDA", "CANCELADA"):
        raise RegraNegocio(f"Ocorrência {oc.estado.lower()} não é alterada")
    if dados.cobrar_transportadora and not oc.transportadora_id:
        raise RegraNegocio("Frota própria: não há transportadora a cobrar")
    for k, v in dados.model_dump().items():
        setattr(oc, k, v)
    db.commit()
    return _ocorrencia_out(db, oc)


@router.post("/ocorrencias/{id}/acoes", status_code=201)
def adicionar_acao(id: int, dados: AcaoIn, ctx: Contexto = Depends(perm(ENT, "alterar")), db: Session = Depends(get_db)):
    oc = _da_filial(db, OcorrenciaTransporte, id, ctx, "Ocorrência")
    service.adicionar_acao(db, oc, dados.model_dump())
    db.commit()
    return _ocorrencia_out(db, oc)


@router.post("/ocorrencias/{id}/acoes/{acao_id}/concluir")
def concluir_acao(id: int, acao_id: int, ctx: Contexto = Depends(perm(ENT, "alterar")), db: Session = Depends(get_db)):
    oc = _da_filial(db, OcorrenciaTransporte, id, ctx, "Ocorrência")
    service.concluir_acao(db, oc, acao_id)
    db.commit()
    return _ocorrencia_out(db, oc)


@router.post("/ocorrencias/{id}/resolver")
def resolver_ocorrencia(id: int, dados: SolucaoIn, ctx: Contexto = Depends(perm(ENT, "encerrar")),
                        db: Session = Depends(get_db)):
    oc = service.resolver_ocorrencia(db, _da_filial(db, OcorrenciaTransporte, id, ctx, "Ocorrência"), dados.solucao)
    db.commit()
    return _ocorrencia_out(db, oc)


@router.post("/ocorrencias/{id}/cancelar")
def cancelar_ocorrencia(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(ENT, "encerrar")),
                        db: Session = Depends(get_db)):
    oc = _da_filial(db, OcorrenciaTransporte, id, ctx, "Ocorrência")
    if oc.estado in ("RESOLVIDA", "CANCELADA"):
        raise RegraNegocio(f"Ocorrência {oc.estado.lower()}")
    oc.estado, oc.solucao = "CANCELADA", f"Cancelada: {dados.motivo}"
    db.commit()
    return _ocorrencia_out(db, oc)


# ---- entregas e comprovantes POD (ERP-0089) ---------------------------------------------------------

@router.get("/entregas")
def listar_entregas(status: str | None = None, ctx: Contexto = Depends(perm(ENT, "consultar")), db: Session = Depends(get_db)):
    st = (select(ParadaEntrega, OrdemTransporte).join(OrdemTransporte, OrdemTransporte.id == ParadaEntrega.ordem_id)
          .where(OrdemTransporte.filial_id.in_(ctx.filiais_ids), OrdemTransporte.estado != "CANCELADA"))
    if status:
        st = st.where(ParadaEntrega.status == status)
    return [{**_parada_out(db, p), "ordem_numero": o.numero, "ordem_estado": o.estado, "codigo_rastreio": o.codigo_rastreio}
            for p, o in db.execute(st.order_by(ParadaEntrega.id.desc()).limit(500))]


@router.post("/paradas/{id}/comprovante", status_code=201)
def registrar_pod(id: int, dados: PodIn, ctx: Contexto = Depends(perm(ENT, "incluir")), db: Session = Depends(get_db)):
    p = db.get(ParadaEntrega, id)
    o = db.get(OrdemTransporte, p.ordem_id) if p else None
    if o is None or o.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Entrega não encontrada")
    pod = service.registrar_pod(db, p, {**dados.model_dump(exclude={"itens"}), "itens": [i.model_dump() for i in dados.itens]})
    db.commit()
    return _pod_out(db, pod)


def _pod(db: Session, id: int, ctx: Contexto) -> ComprovanteEntrega:
    pod = db.get(ComprovanteEntrega, id)
    p = db.get(ParadaEntrega, pod.parada_id) if pod else None
    if p is None or db.get(OrdemTransporte, p.ordem_id).filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Comprovante não encontrado")
    return pod


@router.get("/comprovantes")
def listar_comprovantes(ctx: Contexto = Depends(perm(ENT, "consultar")), db: Session = Depends(get_db)):
    st = (select(ComprovanteEntrega).join(ParadaEntrega, ParadaEntrega.id == ComprovanteEntrega.parada_id)
          .join(OrdemTransporte, OrdemTransporte.id == ParadaEntrega.ordem_id)
          .where(OrdemTransporte.filial_id.in_(ctx.filiais_ids)).order_by(ComprovanteEntrega.id.desc()).limit(500))
    return [{**_pod_out(db, pod), "assinatura": None, "imagem_comprovante": None, "documento_recebedor": None}
            for pod in db.scalars(st)]


@router.get("/comprovantes/{id}")
def obter_comprovante(id: int, ctx: Contexto = Depends(perm(ENT, "consultar")), db: Session = Depends(get_db)):
    return _pod_out(db, _pod(db, id, ctx))


@router.get("/comprovantes/{id}/verificar")
def verificar_comprovante(id: int, ctx: Contexto = Depends(perm(ENT, "consultar")), db: Session = Depends(get_db)):
    return service.verificar_pod(db, _pod(db, id, ctx))


# ---- custos de frete (ERP-0090) ------------------------------------------------------------------------

@router.get("/custos")
def listar_custos(estado: str | None = None, ctx: Contexto = Depends(perm(CUS, "consultar")), db: Session = Depends(get_db)):
    st = select(CustoFrete).where(CustoFrete.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(CustoFrete.estado == estado)
    return [_custo_out(db, c) for c in db.scalars(st.order_by(CustoFrete.id.desc()).limit(500))]


@router.post("/custos", status_code=201)
def lancar_custo(dados: CustoIn, ctx: Contexto = Depends(perm(CUS, "incluir")), db: Session = Depends(get_db)):
    c = service.lancar_custo(db, ctx.exigir_filial(), dados.model_dump(), ctx.filiais_ids)
    db.commit()
    return _custo_out(db, c)


@router.get("/custos/{id}")
def obter_custo(id: int, ctx: Contexto = Depends(perm(CUS, "consultar")), db: Session = Depends(get_db)):
    return _custo_out(db, _da_filial(db, CustoFrete, id, ctx, "Custo de frete"))


@router.put("/custos/{id}")
def alterar_custo(id: int, dados: CustoAltIn, ctx: Contexto = Depends(perm(CUS, "alterar")), db: Session = Depends(get_db)):
    c = _da_filial(db, CustoFrete, id, ctx, "Custo de frete")
    if c.estado != "LANCADO":
        raise RegraNegocio(f"Custo {c.estado.lower()} não é alterado")
    if dados.vencimento < c.emissao:
        raise RegraNegocio("Vencimento anterior à emissão do CT-e")
    for k, v in dados.model_dump().items():
        setattr(c, k, v)
    service.calcular_custo(db, c)
    db.commit()
    return _custo_out(db, c)


@router.post("/custos/{id}/aprovar")
def aprovar_custo(id: int, ctx: Contexto = Depends(perm(CUS, "aprovar")), db: Session = Depends(get_db)):
    c = service.aprovar_custo(db, _da_filial(db, CustoFrete, id, ctx, "Custo de frete"), ctx.usuario.id)
    db.commit()
    return _custo_out(db, c)


@router.post("/custos/{id}/cancelar")
def cancelar_custo(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(CUS, "cancelar")), db: Session = Depends(get_db)):
    c = service.cancelar_custo(db, _da_filial(db, CustoFrete, id, ctx, "Custo de frete"), dados.motivo)
    db.commit()
    return _custo_out(db, c)


# ---- painel e indicadores (ERP-0080, 0091) -------------------------------------------------------------

@router.get("/painel")
def painel(modal: str | None = None, transportadora_id: int | None = None,
           ctx: Contexto = Depends(perm(IND, "consultar")), db: Session = Depends(get_db)):
    return service.painel(db, ctx.filiais_ids, ctx.coligada.id, modal, transportadora_id)


@router.get("/indicadores")
def indicadores(inicio: date, fim: date, transportadora_id: int | None = None,
                canal: Literal["PROPRIA", "TERCEIROS"] | None = None,
                ctx: Contexto = Depends(perm(IND, "consultar")), db: Session = Depends(get_db)):
    return service.indicadores(db, ctx.filiais_ids, inicio, fim, transportadora_id, canal)
