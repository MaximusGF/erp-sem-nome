"""Tabelas de Estoque e WMS (Atlas ERP-0063 a ERP-0079).

Saldo físico continua em `saldos_estoque` (produto × local) e o kardex em `kardex`. Sobre eles:

- posições (`est_posicoes`): o saldo detalhado por endereço e lote; o que não está em posição é "não endereçado";
- reservas com expiração que bloqueiam o disponível; lotes e séries com rastreio; quarentena e inspeção;
- documentos operacionais: entrada/armazenagem, requisição de consumo, conferência física cega, separação
  (picking), packing/expedição, transferência entre filiais com trânsito, inventário com recontagem, ajuste
  aprovado por outro usuário, reposição mínimo/máximo e reavaliação de custo auditada.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

__all__ = [
    "ParametroEstoque", "ProdutoWms", "Endereco", "Lote", "NumeroSerie", "EventoSerie", "Posicao", "Rastreio",
    "Reserva", "ReservaItem", "EntradaMaterial", "EntradaLinha", "RequisicaoConsumo", "RequisicaoLinha",
    "Conferencia", "ConferenciaItem", "ConferenciaContagem", "Separacao", "SeparacaoLinha", "Expedicao",
    "ExpedicaoVolume", "VolumeItem", "OcorrenciaExpedicao", "Inventario", "InventarioItem", "AjusteInventario",
    "AjusteItem", "PlanoInspecao", "CriterioInspecao", "Inspecao", "Ensaio", "ParametroReposicao",
    "SugestaoReposicao", "Reavaliacao", "Transferencia", "TransferenciaItem", "EventoEstoque",
]


class ParametroEstoque(Base):
    """Parâmetros do estoque por coligada: contas contábeis e limites das regras."""
    __tablename__ = "est_parametros"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), primary_key=True)
    conta_estoque_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    conta_perdas_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    conta_sobras_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    conta_transito_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    conta_reavaliacao_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    conta_consumo_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    tolerancia_inventario: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=2)  # % que dispara recontagem
    dias_alerta_validade: Mapped[int] = mapped_column(default=30)
    dias_reserva_padrao: Mapped[int] = mapped_column(default=7)


class ProdutoWms(Base):
    """Controles de WMS do produto (rastreabilidade, inspeção, volume e garantia)."""
    __tablename__ = "est_produtos_wms"

    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), primary_key=True)
    controla_lote: Mapped[bool] = mapped_column(default=False)
    controla_validade: Mapped[bool] = mapped_column(default=False)
    controla_serie: Mapped[bool] = mapped_column(default=False)
    exige_inspecao: Mapped[bool] = mapped_column(default=False)  # entrada vai para quarentena
    plano_inspecao_id: Mapped[int | None] = mapped_column(ForeignKey("est_planos_inspecao.id"))
    volume_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 6), default=0)  # m³ por unidade
    dias_garantia: Mapped[int] = mapped_column(default=0)
    classe_armazenagem: Mapped[str | None] = mapped_column(String(20))  # V10 AUT-022: FRAGIL, PESADO, QUIMICO...


class Endereco(Timestamped, Base):
    """Endereço (posição) de armazenagem: depósito/zona, rua, módulo, nível e posição."""
    __tablename__ = "est_enderecos"
    __table_args__ = (UniqueConstraint("local_id", "codigo", name="uq_est_endereco"),)

    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(30))
    zona: Mapped[str] = mapped_column(String(20))  # depósito/zona
    rua: Mapped[str] = mapped_column(String(5))
    modulo: Mapped[str] = mapped_column(String(5))
    nivel: Mapped[str] = mapped_column(String(5))
    posicao: Mapped[str] = mapped_column(String(5))
    tipo: Mapped[str] = mapped_column(String(12), default="PULMAO")
    # PICKING | PULMAO | RECEBIMENTO | EXPEDICAO | QUARENTENA
    capacidade_peso: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # kg; 0 = sem limite
    capacidade_volume: Mapped[Decimal] = mapped_column(Numeric(15, 6), default=0)  # m³; 0 = sem limite
    bloqueado: Mapped[bool] = mapped_column(default=False)
    motivo_bloqueio: Mapped[str | None] = mapped_column(String(255))
    estrategia_putaway: Mapped[str] = mapped_column(String(14), default="LIVRE")  # LIVRE | FIXO | MESMO_PRODUTO
    produto_fixo_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    ativo: Mapped[bool] = mapped_column(default=True)
    classes_permitidas: Mapped[str | None] = mapped_column(String(120))  # V10 AUT-022: "FRAGIL,PESADO"; vazio = qualquer
    sequencia_rota: Mapped[int | None] = mapped_column()  # V10 EST-02: ordem na rota de coleta/armazenagem


class Lote(Timestamped, Base):
    __tablename__ = "est_lotes"
    __table_args__ = (UniqueConstraint("produto_id", "numero", name="uq_est_lote"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    numero: Mapped[str] = mapped_column(String(40))
    data_fabricacao: Mapped[date | None]
    data_validade: Mapped[date | None] = mapped_column(index=True)
    fornecedor_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    nf_origem: Mapped[str | None] = mapped_column(String(20))
    recebimento_id: Mapped[int | None]  # recebimento de compras (cmp_recebimentos)
    documento_origem: Mapped[str | None] = mapped_column(String(60))
    controle_qualidade: Mapped[bool] = mapped_column(default=False)
    status: Mapped[str] = mapped_column(String(12), default="LIBERADO", index=True)
    # LIBERADO | QUARENTENA | BLOQUEADO | REJEITADO
    motivo_bloqueio: Mapped[str | None] = mapped_column(String(255))
    tonalidade: Mapped[str | None] = mapped_column(String(20))  # V10 EST-05
    calibre: Mapped[str | None] = mapped_column(String(20))  # V10 EST-05


class NumeroSerie(Timestamped, Base):
    __tablename__ = "est_series"
    __table_args__ = (UniqueConstraint("produto_id", "numero", name="uq_est_serie"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    numero: Mapped[str] = mapped_column(String(60))
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))
    fornecedor_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    nf_compra: Mapped[str | None] = mapped_column(String(20))
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    garantia_inicio: Mapped[date | None]
    garantia_fim: Mapped[date | None]
    situacao: Mapped[str] = mapped_column(String(12), default="EM_ESTOQUE", index=True)
    # EM_ESTOQUE | EXPEDIDO | CONSUMIDO | DEVOLVIDO | BLOQUEADO | BAIXADO
    local_id: Mapped[int | None] = mapped_column(ForeignKey("locais_estoque.id"))
    endereco_id: Mapped[int | None] = mapped_column(ForeignKey("est_enderecos.id"))
    motivo: Mapped[str | None] = mapped_column(String(255))


class EventoSerie(Base):
    __tablename__ = "est_eventos_serie"

    id: Mapped[int] = mapped_column(primary_key=True)
    serie_id: Mapped[int] = mapped_column(ForeignKey("est_series.id", ondelete="CASCADE"), index=True)
    evento: Mapped[str] = mapped_column(String(30))
    documento: Mapped[str | None] = mapped_column(String(60))
    data: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    local_id: Mapped[int | None] = mapped_column(ForeignKey("locais_estoque.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class Posicao(Base):
    """Saldo por endereço e lote dentro de um local. A soma não passa do saldo físico do local."""
    __tablename__ = "est_posicoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"), index=True)
    endereco_id: Mapped[int | None] = mapped_column(ForeignKey("est_enderecos.id"), index=True)
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"), index=True)
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)


class Rastreio(Base):
    """Cada movimento de posição (lote/endereço/série): base da rastreabilidade para frente e para trás."""
    __tablename__ = "est_rastreio"

    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    endereco_id: Mapped[int | None] = mapped_column(ForeignKey("est_enderecos.id"))
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"), index=True)
    serie_id: Mapped[int | None] = mapped_column(ForeignKey("est_series.id"), index=True)
    sentido: Mapped[str] = mapped_column(String(1))  # E entrada | S saída | T transferência interna
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    documento_tipo: Mapped[str] = mapped_column(String(20), index=True)
    documento_id: Mapped[int | None] = mapped_column(index=True)
    documento_item: Mapped[int | None]
    documento_ref: Mapped[str | None] = mapped_column(String(80))
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    estornado: Mapped[bool] = mapped_column(default=False)


class Reserva(Timestamped, Base):
    """Reserva de estoque: bloqueia o disponível até ser consumida, liberada ou expirar."""
    __tablename__ = "est_reservas"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    origem_tipo: Mapped[str] = mapped_column(String(20), default="MANUAL")
    # PEDIDO_VENDA | FORMALIZACAO | REQUISICAO_CONSUMO | SEPARACAO | TRANSFERENCIA | MANUAL
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"), index=True)  # pedido de origem
    documento_id: Mapped[int | None] = mapped_column(index=True)  # documento interno de origem
    documento_ref: Mapped[str | None] = mapped_column(String(80))
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    prioridade: Mapped[int] = mapped_column(default=3)  # 1 (alta) a 5 (baixa)
    data_expiracao: Mapped[date | None]
    liberacao_automatica: Mapped[bool] = mapped_column(default=True)
    parcial: Mapped[bool] = mapped_column(default=False)  # aceitou reservar só o disponível
    status: Mapped[str] = mapped_column(String(12), default="ATIVA", index=True)
    # ATIVA | ATENDIDA | LIBERADA | EXPIRADA
    motivo: Mapped[str | None] = mapped_column(String(255))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    encerrada_em: Mapped[datetime | None]

    itens: Mapped[list["ReservaItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                      order_by="ReservaItem.id")


class ReservaItem(Base):
    __tablename__ = "est_reserva_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    reserva_id: Mapped[int] = mapped_column(ForeignKey("est_reservas.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    quantidade_solicitada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_consumida: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    data_expiracao: Mapped[date | None]
    status: Mapped[str] = mapped_column(String(12), default="ATIVA", index=True)
    # ATIVA | CONSUMIDA | LIBERADA | EXPIRADA

    @property
    def saldo(self) -> Decimal:
        return max(Decimal(0), (self.quantidade or 0) - (self.quantidade_consumida or 0))


class EntradaMaterial(Timestamped, Base):
    """Entrada de materiais: pré-recebimento (conferência) e armazenagem (lote, validade, série, endereço)."""
    __tablename__ = "est_entradas"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    tipo_entrada: Mapped[str] = mapped_column(String(20))
    # RECEBIMENTO_COMPRA | AVULSA | BONIFICACAO | DEVOLUCAO_INTERNA
    fornecedor_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    recebimento_id: Mapped[int | None] = mapped_column(index=True)  # recebimento de compras: uma armazenagem ativa
    documento_origem: Mapped[str | None] = mapped_column(String(60))
    data: Mapped[date]
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    status: Mapped[str] = mapped_column(String(14), default="RASCUNHO", index=True)
    # RASCUNHO | EM_CONFERENCIA | CONFERIDA | ARMAZENADA | CANCELADA | ESTORNADA
    conferencia_id: Mapped[int | None] = mapped_column(ForeignKey("est_conferencias.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    anexos: Mapped[str | None] = mapped_column(String(500))
    observacao: Mapped[str | None] = mapped_column(String(500))
    armazenada_em: Mapped[datetime | None]

    linhas: Mapped[list["EntradaLinha"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                        order_by="EntradaLinha.id")


class EntradaLinha(Base):
    __tablename__ = "est_entrada_linhas"

    id: Mapped[int] = mapped_column(primary_key=True)
    entrada_id: Mapped[int] = mapped_column(ForeignKey("est_entradas.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    recebimento_item_id: Mapped[int | None]  # cmp_recebimento_itens
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    lote: Mapped[str | None] = mapped_column(String(40))
    data_fabricacao: Mapped[date | None]
    data_validade: Mapped[date | None]
    series: Mapped[str | None] = mapped_column(Text)  # uma por linha
    endereco_id: Mapped[int | None] = mapped_column(ForeignKey("est_enderecos.id"))
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))


class RequisicaoConsumo(Timestamped, Base):
    """Requisição de consumo interno: reserva na aprovação, baixa no atendimento e despesa no contábil."""
    __tablename__ = "est_requisicoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    data: Mapped[date]
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    destino: Mapped[str] = mapped_column(String(80))
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    conta_despesa_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))  # natureza da saída
    responsavel_retirada: Mapped[str | None] = mapped_column(String(80))
    ordem_producao: Mapped[str | None] = mapped_column(String(30))
    reserva_id: Mapped[int | None] = mapped_column(ForeignKey("est_reservas.id"))
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO", index=True)
    # RASCUNHO | APROVADA | ATENDIDA | CANCELADA | ESTORNADA
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    atendida_em: Mapped[datetime | None]
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    motivo: Mapped[str | None] = mapped_column(String(255))

    linhas: Mapped[list["RequisicaoLinha"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                           order_by="RequisicaoLinha.id")


class RequisicaoLinha(Base):
    __tablename__ = "est_requisicao_linhas"

    id: Mapped[int] = mapped_column(primary_key=True)
    requisicao_id: Mapped[int] = mapped_column(ForeignKey("est_requisicoes.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)


class Conferencia(Timestamped, Base):
    """Conferência física cega de um documento (entrada avulsa, transferência recebida, expedição)."""
    __tablename__ = "est_conferencias"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    documento_tipo: Mapped[str] = mapped_column(String(20))  # ENTRADA | TRANSFERENCIA
    documento_id: Mapped[int] = mapped_column(index=True)
    documento_ref: Mapped[str] = mapped_column(String(80))
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    status: Mapped[str] = mapped_column(String(22), default="EM_CONFERENCIA", index=True)
    # EM_CONFERENCIA | CONFERIDA | DIVERGENTE | ACEITA_COM_DIVERGENCIA | CANCELADA
    justificativa: Mapped[str | None] = mapped_column(String(500))
    comprovante: Mapped[str | None] = mapped_column(String(255))
    finalizada_em: Mapped[datetime | None]

    itens: Mapped[list["ConferenciaItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                          order_by="ConferenciaItem.id")


class ConferenciaItem(Base):
    __tablename__ = "est_conferencia_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    conferencia_id: Mapped[int] = mapped_column(ForeignKey("est_conferencias.id", ondelete="CASCADE"), index=True)
    documento_item_id: Mapped[int | None]
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    qtd_documental: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    qtd_contada: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    lote_documental: Mapped[str | None] = mapped_column(String(40))
    lote_verificado: Mapped[str | None] = mapped_column(String(40))
    serie_verificada: Mapped[str | None] = mapped_column(Text)
    dano_identificado: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(12), default="PENDENTE")  # PENDENTE | OK | RECONTAGEM | DIVERGENTE

    contagens: Mapped[list["ConferenciaContagem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                  order_by="ConferenciaContagem.id")


class ConferenciaContagem(Base):
    __tablename__ = "est_conferencia_contagens"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("est_conferencia_itens.id", ondelete="CASCADE"), index=True)
    operador_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    data: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    foto: Mapped[str | None] = mapped_column(String(255))


class Separacao(Timestamped, Base):
    """Ordem de separação (picking) com sugestão FEFO de lote e endereço."""
    __tablename__ = "est_separacoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    origem_tipo: Mapped[str] = mapped_column(String(20), default="PEDIDO_VENDA")  # PEDIDO_VENDA | RESERVA | MANUAL
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"), index=True)
    reserva_id: Mapped[int | None] = mapped_column(ForeignKey("est_reservas.id"))
    documento_ref: Mapped[str | None] = mapped_column(String(80))
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    prioridade: Mapped[int] = mapped_column(default=3)
    operador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    status: Mapped[str] = mapped_column(String(14), default="ABERTA", index=True)
    # ABERTA | EM_SEPARACAO | SEPARADA | EXPEDIDA | CANCELADA
    inicio: Mapped[datetime | None]
    fim: Mapped[datetime | None]
    motivo: Mapped[str | None] = mapped_column(String(255))

    linhas: Mapped[list["SeparacaoLinha"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                          order_by="SeparacaoLinha.id")


class SeparacaoLinha(Base):
    __tablename__ = "est_separacao_linhas"

    id: Mapped[int] = mapped_column(primary_key=True)
    separacao_id: Mapped[int] = mapped_column(ForeignKey("est_separacoes.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    endereco_id: Mapped[int | None] = mapped_column(ForeignKey("est_enderecos.id"))  # sugerido
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))  # sugerido (FEFO)
    quantidade_solicitada: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    quantidade_separada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    endereco_coletado_id: Mapped[int | None] = mapped_column(ForeignKey("est_enderecos.id"))
    lote_coletado_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))
    motivo_falta: Mapped[str | None] = mapped_column(String(255))


class Expedicao(Timestamped, Base):
    """Packing e expedição: volumes conferidos, romaneio, etiqueta, transportadora, ocorrências e entrega."""
    __tablename__ = "est_expedicoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    separacao_id: Mapped[int] = mapped_column(ForeignKey("est_separacoes.id"), unique=True)
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))
    romaneio: Mapped[str | None] = mapped_column(String(20))
    embalagem: Mapped[str | None] = mapped_column(String(60))
    transportadora_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    etiqueta_transporte: Mapped[str | None] = mapped_column(String(40))
    codigo_rastreio: Mapped[str | None] = mapped_column(String(40))
    # claude-1 — fechamento: rota da logística e entrega prevista pelo prazo dela
    rota_id: Mapped[int | None] = mapped_column(ForeignKey("log_rotas.id"))
    previsao_entrega: Mapped[date | None]
    peso_bruto: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    peso_liquido: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    cubagem: Mapped[Decimal] = mapped_column(Numeric(15, 6), default=0)  # m³
    comprovante_conferencia: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(12), default="EM_PACKING", index=True)
    # EM_PACKING | FECHADA | EXPEDIDA | ENTREGUE | CANCELADA
    expedida_em: Mapped[datetime | None]
    entregue_em: Mapped[datetime | None]
    recebedor: Mapped[str | None] = mapped_column(String(80))
    comprovante_entrega: Mapped[str | None] = mapped_column(String(255))
    motivo: Mapped[str | None] = mapped_column(String(255))

    volumes: Mapped[list["ExpedicaoVolume"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                            order_by="ExpedicaoVolume.id")
    ocorrencias: Mapped[list["OcorrenciaExpedicao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                    order_by="OcorrenciaExpedicao.id")


class ExpedicaoVolume(Base):
    __tablename__ = "est_expedicao_volumes"

    id: Mapped[int] = mapped_column(primary_key=True)
    expedicao_id: Mapped[int] = mapped_column(ForeignKey("est_expedicoes.id", ondelete="CASCADE"), index=True)
    id_volume: Mapped[str] = mapped_column(String(30))
    tipo_caixa: Mapped[str] = mapped_column(String(30))
    peso: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    altura: Mapped[Decimal] = mapped_column(Numeric(10, 2))  # cm
    largura: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    comprimento: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    itens: Mapped[list["VolumeItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                     order_by="VolumeItem.id")


class VolumeItem(Base):
    __tablename__ = "est_volume_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    volume_id: Mapped[int] = mapped_column(ForeignKey("est_expedicao_volumes.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    series: Mapped[str | None] = mapped_column(Text)


class OcorrenciaExpedicao(Base):
    __tablename__ = "est_expedicao_ocorrencias"

    id: Mapped[int] = mapped_column(primary_key=True)
    expedicao_id: Mapped[int] = mapped_column(ForeignKey("est_expedicoes.id", ondelete="CASCADE"), index=True)
    data: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    tipo: Mapped[str] = mapped_column(String(14))  # COLETA | EM_TRANSITO | TENTATIVA | AVARIA | ENTREGUE | DEVOLVIDO
    descricao: Mapped[str] = mapped_column(String(255))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class Inventario(Timestamped, Base):
    """Inventário geral ou rotativo: contagem cega, recontagem acima da tolerância e ajuste aprovado."""
    __tablename__ = "est_inventarios"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    tipo: Mapped[str] = mapped_column(String(10), default="ROTATIVO")  # GERAL | ROTATIVO
    plano_contagem: Mapped[str] = mapped_column(String(120))
    data: Mapped[date]
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    areas_incluidas: Mapped[str | None] = mapped_column(String(200))  # zonas separadas por vírgula
    produtos_incluidos: Mapped[str | None] = mapped_column(String(500))  # ids separados por vírgula (rotativo)
    tolerancia_percentual: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=2)
    status: Mapped[str] = mapped_column(String(14), default="ABERTO", index=True)
    # ABERTO | EM_CONTAGEM | EM_RECONTAGEM | CONTADO | AJUSTADO | CANCELADO
    ajuste_id: Mapped[int | None]
    acuracidade: Mapped[Decimal | None] = mapped_column(Numeric(7, 2))
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    itens: Mapped[list["InventarioItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                         order_by="InventarioItem.id")


class InventarioItem(Base):
    __tablename__ = "est_inventario_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    inventario_id: Mapped[int] = mapped_column(ForeignKey("est_inventarios.id", ondelete="CASCADE"), index=True)
    endereco_id: Mapped[int | None] = mapped_column(ForeignKey("est_enderecos.id"))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))
    qtd_sistema: Mapped[Decimal] = mapped_column(Numeric(15, 4))  # congelada no início da contagem
    contagem_1: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    operador_1_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    contagem_2: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    operador_2_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    requer_recontagem: Mapped[bool] = mapped_column(default=False)
    qtd_final: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))


class AjusteInventario(Timestamped, Base):
    """Ajuste de inventário: aprovado por outro usuário, movimenta estoque e lança perda/sobra no contábil."""
    __tablename__ = "est_ajustes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    inventario_id: Mapped[int | None] = mapped_column(ForeignKey("est_inventarios.id"))
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    competencia_contabil: Mapped[date]
    motivo: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO", index=True)
    # RASCUNHO | EM_APROVACAO | APROVADO | REJEITADO
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None]
    parecer: Mapped[str | None] = mapped_column(String(255))
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)

    itens: Mapped[list["AjusteItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                     order_by="AjusteItem.id")


class AjusteItem(Base):
    __tablename__ = "est_ajuste_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    ajuste_id: Mapped[int] = mapped_column(ForeignKey("est_ajustes.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))
    endereco_id: Mapped[int | None] = mapped_column(ForeignKey("est_enderecos.id"))
    qtd_sistema: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    qtd_aceita: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    diferenca: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    conta_contabil_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))


class PlanoInspecao(Timestamped, Base):
    __tablename__ = "est_planos_inspecao"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_est_plano_inspecao"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(120))
    amostra_percentual: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=10)
    ativo: Mapped[bool] = mapped_column(default=True)

    criterios: Mapped[list["CriterioInspecao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                               order_by="CriterioInspecao.id")


class CriterioInspecao(Base):
    __tablename__ = "est_criterios_inspecao"

    id: Mapped[int] = mapped_column(primary_key=True)
    plano_id: Mapped[int] = mapped_column(ForeignKey("est_planos_inspecao.id", ondelete="CASCADE"), index=True)
    criterio: Mapped[str] = mapped_column(String(80))
    unidade: Mapped[str | None] = mapped_column(String(10))
    minimo: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    maximo: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))


class Inspecao(Timestamped, Base):
    """Inspeção de recebimento: lote em quarentena até a decisão (liberar, liberar com desvio ou rejeitar)."""
    __tablename__ = "est_inspecoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    plano_id: Mapped[int | None] = mapped_column(ForeignKey("est_planos_inspecao.id"))
    lote_id: Mapped[int] = mapped_column(ForeignKey("est_lotes.id"), index=True)
    entrada_id: Mapped[int | None] = mapped_column(ForeignKey("est_entradas.id"))
    recebimento_ref: Mapped[str | None] = mapped_column(String(60))
    quantidade_lote: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    amostra: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    status: Mapped[str] = mapped_column(String(20), default="PENDENTE", index=True)
    # PENDENTE | EM_ANALISE | LIBERADA | LIBERADA_COM_DESVIO | REJEITADA
    nao_conformidade: Mapped[str | None] = mapped_column(String(500))
    resultado_medicao: Mapped[str | None] = mapped_column(String(10))  # APROVADO | REPROVADO
    decidido_em: Mapped[datetime | None]
    decidido_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    ensaios: Mapped[list["Ensaio"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                   order_by="Ensaio.id")


class Ensaio(Base):
    __tablename__ = "est_ensaios"

    id: Mapped[int] = mapped_column(primary_key=True)
    inspecao_id: Mapped[int] = mapped_column(ForeignKey("est_inspecoes.id", ondelete="CASCADE"), index=True)
    criterio: Mapped[str] = mapped_column(String(80))
    minimo: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    maximo: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    valor_medido: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    resultado: Mapped[str | None] = mapped_column(String(4))  # OK | NOK


class ParametroReposicao(Timestamped, Base):
    """Política de reposição por produto e local: mínimo, máximo, segurança, ponto de pedido e lead time."""
    __tablename__ = "est_reposicao_parametros"
    __table_args__ = (UniqueConstraint("local_id", "produto_id", name="uq_est_reposicao"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    estoque_minimo: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    estoque_maximo: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    estoque_seguranca: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    ponto_pedido: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))  # vazio = segurança + demanda no lead time
    lead_time_dias: Mapped[int] = mapped_column(default=7)
    ativo: Mapped[bool] = mapped_column(default=True)


class SugestaoReposicao(Timestamped, Base):
    __tablename__ = "est_reposicao_sugestoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    parametro_id: Mapped[int] = mapped_column(ForeignKey("est_reposicao_parametros.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    data: Mapped[date]
    disponivel: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    pendente: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    demanda_prevista: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    ponto_pedido: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    necessidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    qtd_sugerida: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    status: Mapped[str] = mapped_column(String(12), default="PENDENTE", index=True)
    # PENDENTE | REQUISITADA | DESCARTADA
    requisicao_id: Mapped[int | None] = mapped_column(ForeignKey("requisicoes.id"))
    motivo: Mapped[str | None] = mapped_column(String(255))


class Reavaliacao(Timestamped, Base):
    """Reavaliação do custo médio com aprovação segregada, trilha e lançamento contábil da diferença."""
    __tablename__ = "est_reavaliacoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    metodo_custeio: Mapped[str] = mapped_column(String(20), default="MEDIO_PONDERADO")
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    custo_medio_anterior: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    custo_recalculado: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor_diferenca: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    conta_contrapartida_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    competencia: Mapped[date]
    motivo: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(12), default="EM_APROVACAO", index=True)
    # EM_APROVACAO | APLICADA | REJEITADA
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None]
    parecer: Mapped[str | None] = mapped_column(String(255))


class Transferencia(Timestamped, Base):
    """Transferência entre filiais: solicitação, autorização, expedição (trânsito), conferência e recebimento."""
    __tablename__ = "est_transferencias"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    filial_origem_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    local_origem_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    filial_destino_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    local_destino_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    status: Mapped[str] = mapped_column(String(24), default="SOLICITADA", index=True)
    # SOLICITADA | AUTORIZADA | EM_TRANSITO | RECEBIDA | RECEBIDA_COM_DIVERGENCIA | CANCELADA
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    autorizador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    transportadora_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    rota_id: Mapped[int | None] = mapped_column(ForeignKey("log_rotas.id"))  # claude-1 — fechamento
    previsao_chegada: Mapped[date | None]  # claude-1 — fechamento: saída + prazo da rota
    data_envio: Mapped[date | None]
    data_recebimento: Mapped[date | None]
    conferencia_id: Mapped[int | None] = mapped_column(ForeignKey("est_conferencias.id"))
    motivo: Mapped[str | None] = mapped_column(String(255))
    valor_transito: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_divergencia: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)

    itens: Mapped[list["TransferenciaItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                            order_by="TransferenciaItem.id")


class TransferenciaItem(Base):
    __tablename__ = "est_transferencia_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    transferencia_id: Mapped[int] = mapped_column(ForeignKey("est_transferencias.id", ondelete="CASCADE"),
                                                  index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    quantidade_recebida: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)


class EventoEstoque(Base):
    """Trilha dos documentos do estoque (linha do tempo e auditoria das ações de estado)."""
    __tablename__ = "est_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_tipo: Mapped[str] = mapped_column(String(20), index=True)
    documento_id: Mapped[int] = mapped_column(index=True)
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    acao: Mapped[str] = mapped_column(String(40))
    descricao: Mapped[str] = mapped_column(String(500))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data_hora: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)
