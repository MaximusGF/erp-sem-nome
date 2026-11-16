"""Logística e transportes (Atlas ERP-0080 a ERP-0091).

Fluxo: tabela de frete → contratação com cotações → ordem de transporte com paradas (NF/pedido de venda) →
roteirização → romaneio conferido → despacho → rastreio e ocorrências → comprovante de entrega (POD) assinado →
custo do frete conferido contra o previsto, rateado entre os pedidos e provisionado no Financeiro.

CT-e e MDF-e são do módulo Fiscal: a ordem guarda o vínculo (id do documento próprio ou chave do documento da
transportadora), sem reemitir nada aqui.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


# ---- tabelas de frete e contratação (ERP-0081) ------------------------------------------------------

class TabelaFrete(Timestamped, Base):
    """Tabela de preço de uma transportadora: faixas de peso + ad valorem, GRIS, pedágio, km e mínimo."""
    __tablename__ = "log_tabelas_frete"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    transportadora_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    descricao: Mapped[str] = mapped_column(String(120))
    modal: Mapped[str] = mapped_column(String(12), default="RODOVIARIO")
    uf_origem: Mapped[str | None] = mapped_column(String(2))  # vazio = qualquer
    uf_destino: Mapped[str | None] = mapped_column(String(2))
    vigencia_inicio: Mapped[date]
    vigencia_fim: Mapped[date | None]
    prazo_dias: Mapped[int] = mapped_column(default=1)  # dias úteis
    frete_minimo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    ad_valorem_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    gris_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    pedagio_fracao_100kg: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_km: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    excedente_kg: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # acima da última faixa
    fator_cubagem: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=300)  # kg por m³
    ativo: Mapped[bool] = mapped_column(default=True)

    faixas: Mapped[list["FaixaFrete"]] = relationship(cascade="all, delete-orphan", order_by="FaixaFrete.peso_ate",
                                                      lazy="selectin")


class FaixaFrete(Base):
    __tablename__ = "log_tabela_faixas"

    id: Mapped[int] = mapped_column(primary_key=True)
    tabela_id: Mapped[int] = mapped_column(ForeignKey("log_tabelas_frete.id", ondelete="CASCADE"), index=True)
    peso_ate: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))


class ContratacaoFrete(Timestamped, Base):
    """Pedido de transporte: cotado nas tabelas vigentes (ou manualmente) e contratado com uma transportadora."""
    __tablename__ = "log_contratacoes"
    __table_args__ = (UniqueConstraint("filial_id", "numero", name="uq_log_contratacao"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    pedido_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"), index=True)
    referencia_pedido: Mapped[str | None] = mapped_column(String(40))
    transportadora_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    origem: Mapped[str] = mapped_column(String(120))
    destino: Mapped[str] = mapped_column(String(120))
    uf_origem: Mapped[str] = mapped_column(String(2))
    uf_destino: Mapped[str] = mapped_column(String(2))
    distancia_km: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    modal: Mapped[str] = mapped_column(String(12), default="RODOVIARIO")
    tipo_carga: Mapped[str] = mapped_column(String(12), default="FRACIONADA")
    peso_estimado: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    volume_estimado: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # m³
    valor_mercadoria: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    seguro: Mapped[bool] = mapped_column(default=False)
    apolice_seguro: Mapped[str | None] = mapped_column(String(40))
    prazo_contratado: Mapped[int | None]  # dias úteis
    valor_frete: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    data_coleta: Mapped[date]
    data_prevista: Mapped[date | None]
    estado: Mapped[str] = mapped_column(String(12), default="RASCUNHO", index=True)  # RASCUNHO|COTADA|CONTRATADA|CANCELADA
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))

    cotacoes: Mapped[list["CotacaoFrete"]] = relationship(cascade="all, delete-orphan", order_by="CotacaoFrete.preco",
                                                          lazy="selectin")


class CotacaoFrete(Base):
    __tablename__ = "log_cotacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    contratacao_id: Mapped[int] = mapped_column(ForeignKey("log_contratacoes.id", ondelete="CASCADE"), index=True)
    transportadora_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    tabela_id: Mapped[int | None] = mapped_column(ForeignKey("log_tabelas_frete.id"))
    origem: Mapped[str] = mapped_column(String(8), default="TABELA")  # TABELA | MANUAL
    modal: Mapped[str] = mapped_column(String(12))
    preco: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    prazo_dias: Mapped[int]
    componentes: Mapped[str] = mapped_column(Text, default="[]")  # [{"nome", "valor"}]
    escolhida: Mapped[bool] = mapped_column(default=False)
    observacao: Mapped[str | None] = mapped_column(String(255))


# ---- ordem de transporte e entregas (ERP-0082, 0085, 0089) ---------------------------------------------

class OrdemTransporte(Timestamped, Base):
    __tablename__ = "log_ordens"
    __table_args__ = (UniqueConstraint("filial_id", "numero", name="uq_log_ordem"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    codigo_rastreio: Mapped[str] = mapped_column(String(20), unique=True)
    contratacao_id: Mapped[int | None] = mapped_column(ForeignKey("log_contratacoes.id"))
    roteiro_id: Mapped[int | None] = mapped_column(ForeignKey("log_roteiros.id"))
    consolidacao_id: Mapped[int | None] = mapped_column(ForeignKey("log_consolidacoes.id"))
    transportadora_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"), index=True)  # vazio = frota própria
    modal: Mapped[str] = mapped_column(String(12), default="RODOVIARIO")
    veiculo_placa: Mapped[str | None] = mapped_column(String(7))
    capacidade_kg: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    motorista_nome: Mapped[str | None] = mapped_column(String(120))
    motorista_cpf: Mapped[str | None] = mapped_column(String(11))
    cte_id: Mapped[int | None] = mapped_column(ForeignKey("fis_cte.id"))
    chave_cte: Mapped[str | None] = mapped_column(String(44))
    mdfe_id: Mapped[int | None] = mapped_column(ForeignKey("fis_mdfe.id"))
    chave_mdfe: Mapped[str | None] = mapped_column(String(44))
    origem: Mapped[str | None] = mapped_column(String(120))
    rota_prevista: Mapped[str | None] = mapped_column(Text)
    entrega_prevista: Mapped[date | None]
    valor_frete_previsto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    # ABERTA | EM_TRANSITO | ENTREGUE | ENTREGUE_PARCIAL | CANCELADA
    estado: Mapped[str] = mapped_column(String(16), default="ABERTA", index=True)
    data_saida: Mapped[datetime | None] = mapped_column(DateTime)
    concluida_em: Mapped[datetime | None] = mapped_column(DateTime)
    ultimo_local: Mapped[str | None] = mapped_column(String(120))
    ultimo_evento_em: Mapped[datetime | None] = mapped_column(DateTime)
    previsao_chegada: Mapped[datetime | None] = mapped_column(DateTime)
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))

    paradas: Mapped[list["ParadaEntrega"]] = relationship(cascade="all, delete-orphan",
                                                          order_by="ParadaEntrega.sequencia", lazy="selectin")


class ParadaEntrega(Base):
    """Uma entrega (destinatário + documento) dentro da ordem de transporte."""
    __tablename__ = "log_paradas"

    id: Mapped[int] = mapped_column(primary_key=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("log_ordens.id", ondelete="CASCADE"), index=True)
    sequencia: Mapped[int]
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"), index=True)
    documento: Mapped[str | None] = mapped_column(String(60))
    endereco: Mapped[str | None] = mapped_column(String(255))
    cidade: Mapped[str | None] = mapped_column(String(80))
    uf: Mapped[str] = mapped_column(String(2))
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    janela_inicio: Mapped[str | None] = mapped_column(String(5))  # HH:MM
    janela_fim: Mapped[str | None] = mapped_column(String(5))
    previsao: Mapped[date | None]
    peso: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    volumes: Mapped[int] = mapped_column(default=1)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    # PENDENTE | ENTREGUE | ENTREGUE_PARCIAL | RECUSADA | CANCELADA
    status: Mapped[str] = mapped_column(String(16), default="PENDENTE", index=True)
    entregue_em: Mapped[datetime | None] = mapped_column(DateTime)

    itens: Mapped[list["ItemEntrega"]] = relationship(cascade="all, delete-orphan", order_by="ItemEntrega.id",
                                                      lazy="selectin")


class ItemEntrega(Base):
    """Item do documento a entregar; a conferência do POD grava entregue, aceito e ocorrência por item."""
    __tablename__ = "log_entrega_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    parada_id: Mapped[int] = mapped_column(ForeignKey("log_paradas.id", ondelete="CASCADE"), index=True)
    movimento_item_id: Mapped[int | None] = mapped_column(ForeignKey("movimento_itens.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    descricao: Mapped[str] = mapped_column(String(160))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    quantidade_entregue: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_aceita: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    ocorrencia: Mapped[str | None] = mapped_column(String(255))


class EventoRastreio(Base):
    """Evento de tracking de uma ordem de transporte ou de um container."""
    __tablename__ = "log_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    ordem_id: Mapped[int | None] = mapped_column(ForeignKey("log_ordens.id", ondelete="CASCADE"), index=True)
    container_id: Mapped[int | None] = mapped_column(ForeignKey("log_containers.id", ondelete="CASCADE"), index=True)
    parada_id: Mapped[int | None] = mapped_column(ForeignKey("log_paradas.id"))
    data_hora: Mapped[datetime] = mapped_column(DateTime, index=True)
    local: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str | None] = mapped_column(String(255))
    evidencia: Mapped[str | None] = mapped_column(Text)
    origem: Mapped[str] = mapped_column(String(14), default="MANUAL")  # MANUAL | SISTEMA | TRANSPORTADORA
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class ComprovanteEntrega(Base):
    """POD: recebedor, assinatura, imagens e conferência, selados por hash SHA-256 e assinatura HMAC do servidor."""
    __tablename__ = "log_comprovantes"

    id: Mapped[int] = mapped_column(primary_key=True)
    parada_id: Mapped[int] = mapped_column(ForeignKey("log_paradas.id"), unique=True)
    data_efetiva: Mapped[datetime] = mapped_column(DateTime)
    recebedor_nome: Mapped[str] = mapped_column(String(120))
    recebedor_documento: Mapped[str] = mapped_column(String(14))
    assinatura: Mapped[str | None] = mapped_column(Text)  # traço da assinatura (data URL)
    imagem_comprovante: Mapped[str | None] = mapped_column(Text)
    documento_recebedor: Mapped[str | None] = mapped_column(Text)  # imagem do documento
    ressalvas: Mapped[str | None] = mapped_column(String(500))
    geolocalizacao_consentida: Mapped[bool] = mapped_column(default=False)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    hash_conteudo: Mapped[str] = mapped_column(String(64))
    assinatura_digital: Mapped[str] = mapped_column(String(64))
    registrado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    registrado_em: Mapped[datetime] = mapped_column(DateTime)


# ---- roteirização (ERP-0083) --------------------------------------------------------------------------

class Roteiro(Timestamped, Base):
    __tablename__ = "log_roteiros"
    __table_args__ = (UniqueConstraint("filial_id", "numero", name="uq_log_roteiro"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    data: Mapped[date]
    centro_distribuicao: Mapped[str] = mapped_column(String(120))
    cd_latitude: Mapped[Decimal] = mapped_column(Numeric(10, 6))
    cd_longitude: Mapped[Decimal] = mapped_column(Numeric(10, 6))
    hora_saida: Mapped[str] = mapped_column(String(5), default="08:00")
    velocidade_media_kmh: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=40)
    tempo_parada_min: Mapped[int] = mapped_column(default=15)
    capacidade_kg: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    capacidade_m3: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    retorna_cd: Mapped[bool] = mapped_column(default=True)
    restricoes: Mapped[str | None] = mapped_column(String(500))
    distancia_prevista_km: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    duracao_prevista_min: Mapped[int] = mapped_column(default=0)
    estado: Mapped[str] = mapped_column(String(12), default="RASCUNHO", index=True)  # RASCUNHO|SUGERIDO|APROVADO|PROGRAMADO|CANCELADO
    justificativa_fora_janela: Mapped[str | None] = mapped_column(String(255))
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)
    ordem_id: Mapped[int | None] = mapped_column(index=True)  # ordem gerada (sem FK: a ordem referencia esta tabela)

    paradas: Mapped[list["ParadaRoteiro"]] = relationship(cascade="all, delete-orphan", order_by="ParadaRoteiro.id",
                                                          lazy="selectin")


class ParadaRoteiro(Base):
    __tablename__ = "log_roteiro_paradas"

    id: Mapped[int] = mapped_column(primary_key=True)
    roteiro_id: Mapped[int] = mapped_column(ForeignKey("log_roteiros.id", ondelete="CASCADE"), index=True)
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    endereco: Mapped[str | None] = mapped_column(String(255))
    latitude: Mapped[Decimal] = mapped_column(Numeric(10, 6))
    longitude: Mapped[Decimal] = mapped_column(Numeric(10, 6))
    janela_inicio: Mapped[str | None] = mapped_column(String(5))
    janela_fim: Mapped[str | None] = mapped_column(String(5))
    peso: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    volume_m3: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    sequencia: Mapped[int | None]
    distancia_anterior_km: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    chegada_prevista: Mapped[str | None] = mapped_column(String(5))
    dentro_janela: Mapped[bool | None]


# ---- romaneio (ERP-0084) ------------------------------------------------------------------------------

class Romaneio(Timestamped, Base):
    __tablename__ = "log_romaneios"
    __table_args__ = (UniqueConstraint("filial_id", "numero", name="uq_log_romaneio"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    ordem_id: Mapped[int] = mapped_column(ForeignKey("log_ordens.id"), index=True)
    veiculo_placa: Mapped[str | None] = mapped_column(String(7))
    motorista_nome: Mapped[str | None] = mapped_column(String(120))
    transportadora_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    lacre: Mapped[str | None] = mapped_column(String(40))
    conferente_nome: Mapped[str | None] = mapped_column(String(120))
    assinatura_conferente: Mapped[str | None] = mapped_column(Text)
    conferido_em: Mapped[datetime | None] = mapped_column(DateTime)
    expedido_em: Mapped[datetime | None] = mapped_column(DateTime)
    total_volumes: Mapped[int] = mapped_column(default=0)
    peso_bruto: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    estado: Mapped[str] = mapped_column(String(10), default="ABERTO", index=True)  # ABERTO|CONFERIDO|EXPEDIDO|CANCELADO

    volumes: Mapped[list["VolumeCarga"]] = relationship(cascade="all, delete-orphan", order_by="VolumeCarga.id",
                                                        lazy="selectin")


class VolumeCarga(Base):
    __tablename__ = "log_volumes"

    id: Mapped[int] = mapped_column(primary_key=True)
    romaneio_id: Mapped[int] = mapped_column(ForeignKey("log_romaneios.id", ondelete="CASCADE"), index=True)
    parada_id: Mapped[int] = mapped_column(ForeignKey("log_paradas.id"))
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))
    etiqueta: Mapped[str] = mapped_column(String(30), index=True)
    peso: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    conferido: Mapped[bool] = mapped_column(default=False)
    conferido_em: Mapped[datetime | None] = mapped_column(DateTime)


# ---- containers (ERP-0086) ----------------------------------------------------------------------------

class Container(Timestamped, Base):
    __tablename__ = "log_containers"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", "etd", name="uq_log_container"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(11))  # ISO 6346, com dígito verificador
    tipo: Mapped[str] = mapped_column(String(4))  # 20DC | 40DC | 40HC | 20RF | 40RF
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    booking: Mapped[str | None] = mapped_column(String(40))
    navio: Mapped[str | None] = mapped_column(String(80))
    porto_embarque: Mapped[str] = mapped_column(String(80))
    porto_destino: Mapped[str] = mapped_column(String(80))
    capacidade_kg: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    capacidade_m3: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    etd: Mapped[date]
    eta: Mapped[date]
    # PLANEJADO | EMBARCADO | EM_TRANSITO | NO_PORTO | LIBERADO | RECEBIDO | CANCELADO
    status: Mapped[str] = mapped_column(String(12), default="PLANEJADO", index=True)
    numero_di: Mapped[str | None] = mapped_column(String(20))  # declaração de importação (DI/DUIMP)
    liberado_em: Mapped[datetime | None] = mapped_column(DateTime)
    recebido_em: Mapped[datetime | None] = mapped_column(DateTime)
    # V10-LOG-01: de onde veio a ETA (ARMADOR | TRANSPORTADORA | GPS | AVISO_FORNECEDOR | MANUAL | ESTIMADA); vazio = sem fonte
    eta_fonte: Mapped[str | None] = mapped_column(String(20))
    eta_atualizada_em: Mapped[datetime | None] = mapped_column(DateTime)

    cargas: Mapped[list["CargaContainer"]] = relationship(cascade="all, delete-orphan", order_by="CargaContainer.id",
                                                          lazy="selectin")


class CargaContainer(Base):
    __tablename__ = "log_container_cargas"

    id: Mapped[int] = mapped_column(primary_key=True)
    container_id: Mapped[int] = mapped_column(ForeignKey("log_containers.id", ondelete="CASCADE"), index=True)
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))  # ordem de compra
    referencia_oc: Mapped[str | None] = mapped_column(String(40))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    peso: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    volume_m3: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    # V10-LOG-01: carga criada a partir do aviso de embarque do fornecedor (uma vez por aviso) e a OC do portal
    aviso_id: Mapped[int | None] = mapped_column(index=True)
    ordem_compra_id: Mapped[int | None] = mapped_column(ForeignKey("ordens_compra.id"), index=True)


# ---- consolidação (ERP-0087) --------------------------------------------------------------------------

class Consolidacao(Timestamped, Base):
    __tablename__ = "log_consolidacoes"
    __table_args__ = (UniqueConstraint("filial_id", "numero", name="uq_log_consolidacao"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    origem: Mapped[str] = mapped_column(String(120))
    destino_uf: Mapped[str] = mapped_column(String(2))
    destino_cidade: Mapped[str | None] = mapped_column(String(80))
    capacidade_kg: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    capacidade_m3: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    criterio_rateio: Mapped[str] = mapped_column(String(6), default="PESO")  # PESO | VALOR | VOLUME
    custo_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    estado: Mapped[str] = mapped_column(String(10), default="ABERTA", index=True)  # ABERTA|FECHADA|PROGRAMADA|CANCELADA
    ordem_id: Mapped[int | None] = mapped_column(index=True)  # ordem gerada (sem FK: a ordem referencia esta tabela)

    itens: Mapped[list["ItemConsolidado"]] = relationship(cascade="all, delete-orphan",
                                                          order_by="ItemConsolidado.sequencia", lazy="selectin")


class ItemConsolidado(Base):
    __tablename__ = "log_consolidacao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    consolidacao_id: Mapped[int] = mapped_column(ForeignKey("log_consolidacoes.id", ondelete="CASCADE"), index=True)
    movimento_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"))
    movimento_item_id: Mapped[int] = mapped_column(ForeignKey("movimento_itens.id"))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    peso: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    volume_m3: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    sequencia: Mapped[int] = mapped_column(default=1)
    custo_rateado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)


# ---- ocorrências (ERP-0088) ---------------------------------------------------------------------------

class OcorrenciaTransporte(Timestamped, Base):
    __tablename__ = "log_ocorrencias"
    __table_args__ = (UniqueConstraint("filial_id", "numero", name="uq_log_ocorrencia"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    ordem_id: Mapped[int] = mapped_column(ForeignKey("log_ordens.id"), index=True)
    parada_id: Mapped[int | None] = mapped_column(ForeignKey("log_paradas.id"))
    transportadora_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    # ATRASO | AVARIA | EXTRAVIO | RECUSA | CLIENTE_AUSENTE | ENDERECO_NAO_LOCALIZADO | ROUBO | OUTRA
    tipo: Mapped[str] = mapped_column(String(24))
    data: Mapped[datetime] = mapped_column(DateTime)
    local: Mapped[str] = mapped_column(String(120))
    descricao: Mapped[str] = mapped_column(String(500))
    impacto_prazo_horas: Mapped[int] = mapped_column(default=0)
    responsavel_tratativa: Mapped[str | None] = mapped_column(String(120))
    previsao_resolucao: Mapped[date | None]
    foto: Mapped[str | None] = mapped_column(Text)
    valor_prejuizo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    cobrar_transportadora: Mapped[bool] = mapped_column(default=False)
    titulo_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))
    solucao: Mapped[str | None] = mapped_column(String(500))
    estado: Mapped[str] = mapped_column(String(12), default="ABERTA", index=True)  # ABERTA|EM_TRATATIVA|RESOLVIDA|CANCELADA
    resolvida_em: Mapped[datetime | None] = mapped_column(DateTime)

    acoes: Mapped[list["AcaoOcorrencia"]] = relationship(cascade="all, delete-orphan", order_by="AcaoOcorrencia.id",
                                                         lazy="selectin")


class AcaoOcorrencia(Base):
    __tablename__ = "log_ocorrencia_acoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    ocorrencia_id: Mapped[int] = mapped_column(ForeignKey("log_ocorrencias.id", ondelete="CASCADE"), index=True)
    responsavel: Mapped[str] = mapped_column(String(120))
    acao: Mapped[str] = mapped_column(String(255))
    prazo: Mapped[date]
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | CONCLUIDA
    concluida_em: Mapped[datetime | None] = mapped_column(DateTime)


# ---- custo do frete (ERP-0090) ------------------------------------------------------------------------

class CustoFrete(Timestamped, Base):
    """Fatura/CT-e da transportadora conferido contra o previsto, rateado entre pedidos e provisionado a pagar."""
    __tablename__ = "log_custos"
    __table_args__ = (UniqueConstraint("filial_id", "numero", name="uq_log_custo"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    ordem_id: Mapped[int | None] = mapped_column(ForeignKey("log_ordens.id"), index=True)
    consolidacao_id: Mapped[int | None] = mapped_column(ForeignKey("log_consolidacoes.id"))
    transportadora_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    chave_cte: Mapped[str] = mapped_column(String(44), index=True)
    numero_cte: Mapped[str] = mapped_column(String(10))
    emissao: Mapped[date]
    vencimento: Mapped[date]
    valor_frete: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    ad_valorem: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    pedagio: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    seguro: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    despesa_adicional: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    total: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    valor_previsto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    divergencia: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    tolerancia_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=2)
    justificativa_divergencia: Mapped[str | None] = mapped_column(String(500))
    criterio_rateio: Mapped[str] = mapped_column(String(6), default="PESO")  # PESO | VALOR
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    documento_transporte: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(10), default="LANCADO", index=True)  # LANCADO | APROVADO | CANCELADO
    lancado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)
    titulo_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))

    rateios: Mapped[list["RateioCusto"]] = relationship(cascade="all, delete-orphan", order_by="RateioCusto.id",
                                                        lazy="selectin")


class RateioCusto(Base):
    __tablename__ = "log_custo_rateios"

    id: Mapped[int] = mapped_column(primary_key=True)
    custo_id: Mapped[int] = mapped_column(ForeignKey("log_custos.id", ondelete="CASCADE"), index=True)
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))
    documento: Mapped[str | None] = mapped_column(String(60))
    base: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    percentual: Mapped[Decimal] = mapped_column(Numeric(9, 4))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
