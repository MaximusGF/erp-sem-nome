"""Tabelas da gestão patrimonial (Atlas ERP-0220 a ERP-0231).

Sobre `bens`, `grupos_patrimoniais` e `depreciacoes` (que continuam como estão):

- parâmetros contábeis por coligada (contrapartida da aquisição, obras em andamento, reserva de reavaliação,
  perda por redução ao valor recuperável e receita de alienação);
- complemento do bem (responsável e situação de uso) e saldo inicial de depreciação importado;
- histórico de valor do bem (aquisição, benfeitoria, reavaliação, redução ao valor recuperável);
- aquisição pela nota, avulsa ou por obra (custos incorporados), plano de depreciação por bem (depreciação,
  amortização ou exaustão, linear, soma dos dígitos ou unidades), transferência com aceite, inventário
  patrimonial, ajustes e reavaliações aprovados pela controladoria, baixa e alienação, seguros;
- manutenção do bem (preventiva/corretiva com serviços) e o registro das importações de bens.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

__all__ = [
    "ParametroPatrimonio", "BemInfo", "SaldoInicialBem", "HistoricoValor", "Aquisicao", "CustoAquisicao",
    "PlanoDepreciacao", "ApontamentoUso", "TransferenciaBem", "ItemTransferenciaBem", "AceiteTransferencia",
    "InventarioPatrimonial", "ItemInventarioPatrimonial", "AjustePatrimonial", "BaixaPatrimonial", "Seguro",
    "CoberturaSeguro", "EventoPatrimonio", "ManutencaoBem", "ServicoManutencao", "ImportacaoPatrimonio",
]


class ParametroPatrimonio(Base):
    __tablename__ = "pat_parametros"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), primary_key=True)
    conta_contrapartida_aquisicao_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    conta_obras_andamento_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    conta_reserva_reavaliacao_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    conta_perda_valor_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    conta_receita_alienacao_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    dias_alerta_seguro: Mapped[int] = mapped_column(default=30)
    exige_segregacao: Mapped[bool] = mapped_column(default=True)  # aprovador diferente do solicitante


class BemInfo(Base):
    """Complemento do bem sem mexer na tabela `bens`: responsável e situação de uso."""
    __tablename__ = "pat_bens_info"

    bem_id: Mapped[int] = mapped_column(ForeignKey("bens.id", ondelete="CASCADE"), primary_key=True)
    responsavel: Mapped[str | None] = mapped_column(String(80))
    situacao_uso: Mapped[str] = mapped_column(String(14), default="EM_USO")  # EM_USO | OCIOSO | EM_MANUTENCAO | CEDIDO
    numero_serie: Mapped[str | None] = mapped_column(String(60))
    observacao: Mapped[str | None] = mapped_column(String(255))


class SaldoInicialBem(Base):
    """Depreciação acumulada trazida do sistema anterior (importação de abertura)."""
    __tablename__ = "pat_saldos_iniciais"

    bem_id: Mapped[int] = mapped_column(ForeignKey("bens.id", ondelete="CASCADE"), primary_key=True)
    data_corte: Mapped[date]
    depreciacao_acumulada: Mapped[Decimal] = mapped_column(Numeric(15, 2))


class HistoricoValor(Base):
    """Linha do tempo do valor do bem. O valor bruto é a aquisição + os deltas de ajuste."""
    __tablename__ = "pat_historicos_valor"

    id: Mapped[int] = mapped_column(primary_key=True)
    bem_id: Mapped[int] = mapped_column(ForeignKey("bens.id", ondelete="CASCADE"), index=True)
    data: Mapped[date]
    tipo: Mapped[str] = mapped_column(String(20))
    # AQUISICAO | BENFEITORIA | REAVALIACAO | IMPAIRMENT | REVERSAO_IMPAIRMENT | REVISAO_VIDA_UTIL | REVISAO_RESIDUAL
    delta: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    conta_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    documento: Mapped[str | None] = mapped_column(String(80))
    origem: Mapped[str] = mapped_column(String(20))
    origem_id: Mapped[int | None]
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Aquisicao(Timestamped, Base):
    __tablename__ = "pat_aquisicoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    tipo: Mapped[str] = mapped_column(String(8))  # NOTA | AVULSA | OBRA
    status: Mapped[str] = mapped_column(String(14), default="RASCUNHO", index=True)
    # RASCUNHO | EM_ANDAMENTO (obra) | EM_APROVACAO | INCORPORADA | CANCELADA | ESTORNADA
    descricao: Mapped[str] = mapped_column(String(120))
    plaqueta: Mapped[str] = mapped_column(String(20))
    quantidade: Mapped[int] = mapped_column(default=1)  # lote: gera um bem por unidade
    grupo_id: Mapped[int] = mapped_column(ForeignKey("grupos_patrimoniais.id"))
    conta_patrimonial_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    fornecedor_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    pedido_compra: Mapped[str | None] = mapped_column(String(30))
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))
    movimento_item_id: Mapped[int | None] = mapped_column(ForeignKey("movimento_itens.id"), index=True)
    nota_fiscal: Mapped[str | None] = mapped_column(String(20))
    data_incorporacao: Mapped[date]
    data_inicio_depreciacao: Mapped[date | None]
    valor_residual: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    localizacao: Mapped[str | None] = mapped_column(String(80))
    responsavel: Mapped[str | None] = mapped_column(String(80))
    baixar_estoque: Mapped[bool] = mapped_column(default=False)
    local_id: Mapped[int | None] = mapped_column(ForeignKey("locais_estoque.id"))
    custo_estoque_unitario: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))  # da saída do estoque
    gerar_titulo: Mapped[bool] = mapped_column(default=False)
    vencimento: Mapped[date | None]
    titulo_id: Mapped[int | None]
    observacao: Mapped[str | None] = mapped_column(Text)
    motivo: Mapped[str | None] = mapped_column(String(255))
    solicitante_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)

    custos: Mapped[list["CustoAquisicao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                          order_by="CustoAquisicao.id")


class CustoAquisicao(Base):
    __tablename__ = "pat_aquisicao_custos"

    id: Mapped[int] = mapped_column(primary_key=True)
    aquisicao_id: Mapped[int] = mapped_column(ForeignKey("pat_aquisicoes.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(24))
    # MERCADORIA | FRETE | SEGURO | IMPOSTO_NAO_RECUPERAVEL | IMPOSTO_RECUPERAVEL | INSTALACAO | MAO_DE_OBRA |
    # MATERIAL | SERVICO | OUTROS
    documento: Mapped[str] = mapped_column(String(60))
    data: Mapped[date | None]
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    elegivel: Mapped[bool] = mapped_column(default=True)
    observacao: Mapped[str | None] = mapped_column(String(200))
    lancado: Mapped[bool] = mapped_column(default=False)  # obra: custo já levado a obras em andamento


class PlanoDepreciacao(Timestamped, Base):
    __tablename__ = "pat_planos"

    bem_id: Mapped[int] = mapped_column(ForeignKey("bens.id"), unique=True)
    natureza: Mapped[str] = mapped_column(String(12), default="DEPRECIACAO")  # DEPRECIACAO | AMORTIZACAO | EXAUSTAO
    metodo: Mapped[str] = mapped_column(String(12), default="LINEAR")  # LINEAR | SOMA_DIGITOS | UNIDADES
    data_inicio: Mapped[date]
    vida_util_meses: Mapped[int]
    periodicidade: Mapped[str] = mapped_column(String(10), default="MENSAL")  # MENSAL | TRIMESTRAL | ANUAL
    valor_residual: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    unidades_totais: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))  # unidades / reserva estimada
    conta_despesa_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    conta_acumulada_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    livro_contabil: Mapped[str] = mapped_column(String(12), default="SOCIETARIO")  # SOCIETARIO | FISCAL | GERENCIAL
    status: Mapped[str] = mapped_column(String(10), default="ATIVO")  # ATIVO | ENCERRADO
    observacao: Mapped[str | None] = mapped_column(String(255))


class ApontamentoUso(Base):
    """Unidades produzidas/extraídas no mês (método UNIDADES — exaustão e depreciação por uso)."""
    __tablename__ = "pat_apontamentos_uso"
    __table_args__ = (UniqueConstraint("bem_id", "ano", "mes", name="uq_pat_apontamento"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    bem_id: Mapped[int] = mapped_column(ForeignKey("bens.id"), index=True)
    ano: Mapped[int]
    mes: Mapped[int]
    unidades: Mapped[Decimal] = mapped_column(Numeric(15, 4))


class TransferenciaBem(Timestamped, Base):
    __tablename__ = "pat_transferencias"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    data_efetiva: Mapped[date]
    filial_destino_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    local_origem: Mapped[str | None] = mapped_column(String(80))
    local_destino: Mapped[str | None] = mapped_column(String(80))
    responsavel_origem: Mapped[str | None] = mapped_column(String(80))
    responsavel_destino: Mapped[str | None] = mapped_column(String(80))
    centro_custo_destino_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    termo_transferencia: Mapped[str | None] = mapped_column(Text)
    motivo: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)
    # RASCUNHO | ENVIADA | EFETIVADA | RECUSADA | CANCELADA
    solicitante_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo_recusa: Mapped[str | None] = mapped_column(String(255))

    itens: Mapped[list["ItemTransferenciaBem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                            order_by="ItemTransferenciaBem.id")
    aceites: Mapped[list["AceiteTransferencia"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                order_by="AceiteTransferencia.id")


class ItemTransferenciaBem(Base):
    __tablename__ = "pat_transferencia_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    transferencia_id: Mapped[int] = mapped_column(ForeignKey("pat_transferencias.id", ondelete="CASCADE"), index=True)
    bem_id: Mapped[int] = mapped_column(ForeignKey("bens.id"), index=True)
    filial_anterior_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    localizacao_anterior: Mapped[str | None] = mapped_column(String(80))
    centro_custo_anterior_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    responsavel_anterior: Mapped[str | None] = mapped_column(String(80))


class AceiteTransferencia(Base):
    __tablename__ = "pat_transferencia_aceites"

    id: Mapped[int] = mapped_column(primary_key=True)
    transferencia_id: Mapped[int] = mapped_column(ForeignKey("pat_transferencias.id", ondelete="CASCADE"), index=True)
    papel: Mapped[str] = mapped_column(String(8))  # ORIGEM | DESTINO
    decisao: Mapped[str] = mapped_column(String(8), default="ACEITE")  # ACEITE | RECUSA
    origem: Mapped[str] = mapped_column(String(120))
    destino: Mapped[str] = mapped_column(String(120))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    nome: Mapped[str] = mapped_column(String(120))
    data: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    assinatura: Mapped[str] = mapped_column(String(64))  # SHA-256 do termo + usuário + instante


class InventarioPatrimonial(Timestamped, Base):
    __tablename__ = "pat_inventarios"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    campanha: Mapped[str] = mapped_column(String(80))
    data_corte: Mapped[date]
    metodo_coleta: Mapped[str] = mapped_column(String(14), default="PLAQUETA")
    # PLAQUETA | CODIGO_BARRAS | QRCODE | RFID | MANUAL
    equipe_conferente: Mapped[str] = mapped_column(String(200))
    localizacao_filtro: Mapped[str | None] = mapped_column(String(80))
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    status: Mapped[str] = mapped_column(String(12), default="ABERTO", index=True)
    # ABERTO | EM_CONTAGEM | CONCLUIDO | CANCELADO
    aplicou_localizacao: Mapped[bool] = mapped_column(default=False)
    concluido_em: Mapped[datetime | None] = mapped_column(DateTime)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo: Mapped[str | None] = mapped_column(String(255))

    itens: Mapped[list["ItemInventarioPatrimonial"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="ItemInventarioPatrimonial.id")


class ItemInventarioPatrimonial(Base):
    __tablename__ = "pat_inventario_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    inventario_id: Mapped[int] = mapped_column(ForeignKey("pat_inventarios.id", ondelete="CASCADE"), index=True)
    bem_id: Mapped[int | None] = mapped_column(ForeignKey("bens.id"))
    tombo: Mapped[str] = mapped_column(String(20))
    esperado: Mapped[bool] = mapped_column(default=True)  # veio do cadastro no início da contagem
    descricao: Mapped[str | None] = mapped_column(String(120))
    local_esperado: Mapped[str | None] = mapped_column(String(80))
    local_fisico: Mapped[str | None] = mapped_column(String(80))
    situacao: Mapped[str] = mapped_column(String(16), default="PENDENTE")
    # PENDENTE | LOCALIZADO | LOCAL_DIVERGENTE | NAO_LOCALIZADO | NAO_CADASTRADO | AVARIADO
    responsavel: Mapped[str | None] = mapped_column(String(80))
    evidencia: Mapped[str | None] = mapped_column(String(255))
    observacao: Mapped[str | None] = mapped_column(String(255))
    coletado_em: Mapped[datetime | None] = mapped_column(DateTime)
    coletado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class AjustePatrimonial(Timestamped, Base):
    __tablename__ = "pat_ajustes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    bem_id: Mapped[int] = mapped_column(ForeignKey("bens.id"), index=True)
    tipo_alteracao: Mapped[str] = mapped_column(String(20))
    # BENFEITORIA | REAVALIACAO | IMPAIRMENT | REVERSAO_IMPAIRMENT | REVISAO_VIDA_UTIL | REVISAO_RESIDUAL
    data_vigencia: Mapped[date]
    laudo: Mapped[str | None] = mapped_column(String(255))
    justificativa: Mapped[str] = mapped_column(Text)
    valor_anterior: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # valor contábil líquido
    valor_proposto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # novo valor contábil líquido
    nova_vida_util_meses: Mapped[int | None]
    novo_valor_residual: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    conta_contrapartida_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    origem: Mapped[str] = mapped_column(String(12), default="MANUAL")  # MANUAL | MANUTENCAO
    origem_id: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO", index=True)
    # RASCUNHO | EM_APROVACAO | APROVADO | REJEITADO | CANCELADO
    solicitante_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)
    motivo: Mapped[str | None] = mapped_column(String(255))


class BaixaPatrimonial(Timestamped, Base):
    __tablename__ = "pat_baixas"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    bem_id: Mapped[int] = mapped_column(ForeignKey("bens.id"), index=True)
    tipo_baixa: Mapped[str] = mapped_column(String(14))
    # VENDA | DOACAO | SINISTRO | FURTO | PERDA | OBSOLESCENCIA | SUCATA
    data_baixa: Mapped[date]
    comprador_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    preco_venda: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    documento_fiscal: Mapped[str | None] = mapped_column(String(44))
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))
    gerar_titulo: Mapped[bool] = mapped_column(default=False)
    vencimento: Mapped[date | None]
    titulo_id: Mapped[int | None]
    motivo: Mapped[str] = mapped_column(String(255))
    valor_contabil_liquido: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    depreciacao_acumulada: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    resultado: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO", index=True)
    # RASCUNHO | EM_APROVACAO | BAIXADA | CANCELADA | ESTORNADA
    solicitante_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)


class Seguro(Timestamped, Base):
    __tablename__ = "pat_seguros"
    __table_args__ = (UniqueConstraint("coligada_id", "apolice", name="uq_pat_apolice"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    apolice: Mapped[str] = mapped_column(String(30))
    seguradora: Mapped[str] = mapped_column(String(120))
    seguradora_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    inicio_vigencia: Mapped[date]
    fim_vigencia: Mapped[date]
    franquia: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    premio_total: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    parcelas: Mapped[int] = mapped_column(default=1)
    cobertura: Mapped[str] = mapped_column(String(200))
    beneficiario: Mapped[str | None] = mapped_column(String(120))
    gerar_titulos: Mapped[bool] = mapped_column(default=False)
    primeiro_vencimento: Mapped[date | None]
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)
    # RASCUNHO | VIGENTE | CANCELADA | RENOVADA
    apolice_anterior_id: Mapped[int | None] = mapped_column(ForeignKey("pat_seguros.id"))
    motivo: Mapped[str | None] = mapped_column(String(255))

    coberturas: Mapped[list["CoberturaSeguro"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                               order_by="CoberturaSeguro.id")


class CoberturaSeguro(Base):
    __tablename__ = "pat_seguro_coberturas"

    id: Mapped[int] = mapped_column(primary_key=True)
    seguro_id: Mapped[int] = mapped_column(ForeignKey("pat_seguros.id", ondelete="CASCADE"), index=True)
    bem_id: Mapped[int] = mapped_column(ForeignKey("bens.id"), index=True)
    valor_segurado: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    risco: Mapped[str] = mapped_column(String(40))
    franquia: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)


class EventoPatrimonio(Base):
    """Trilha dos documentos patrimoniais (linha do tempo)."""
    __tablename__ = "pat_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_tipo: Mapped[str] = mapped_column(String(20), index=True)
    documento_id: Mapped[int] = mapped_column(index=True)
    acao: Mapped[str] = mapped_column(String(40))
    descricao: Mapped[str] = mapped_column(String(500))
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data_hora: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)


class ManutencaoBem(Timestamped, Base):
    """Manutenção do patrimônio (ERP-0229): programação, execução e resultado por bem."""
    __tablename__ = "pat_manutencoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    bem_id: Mapped[int] = mapped_column(ForeignKey("bens.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(10))  # PREVENTIVA | CORRETIVA
    periodicidade: Mapped[str] = mapped_column(String(10), default="NENHUMA")
    # NENHUMA | MENSAL | BIMESTRAL | TRIMESTRAL | SEMESTRAL | ANUAL
    equipe: Mapped[str] = mapped_column(String(120))
    data_programada: Mapped[date]
    pecas_previstas: Mapped[str | None] = mapped_column(Text)
    custo_estimado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custo_real: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    valor_capitalizar: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # melhoria → benfeitoria
    resultado: Mapped[str | None] = mapped_column(Text)
    proxima_execucao: Mapped[date | None]
    status: Mapped[str] = mapped_column(String(12), default="PROGRAMADA", index=True)
    # PROGRAMADA | EM_EXECUCAO | CONCLUIDA | CANCELADA
    situacao_anterior: Mapped[str | None] = mapped_column(String(14))  # situação de uso antes da execução
    iniciada_em: Mapped[datetime | None] = mapped_column(DateTime)
    concluida_em: Mapped[date | None]
    anterior_id: Mapped[int | None] = mapped_column(ForeignKey("pat_manutencoes.id"))  # preventiva que gerou esta
    ajuste_id: Mapped[int | None] = mapped_column(ForeignKey("pat_ajustes.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo: Mapped[str | None] = mapped_column(String(255))

    servicos: Mapped[list["ServicoManutencao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                               order_by="ServicoManutencao.id")


class ServicoManutencao(Base):
    __tablename__ = "pat_manutencao_servicos"

    id: Mapped[int] = mapped_column(primary_key=True)
    manutencao_id: Mapped[int] = mapped_column(ForeignKey("pat_manutencoes.id", ondelete="CASCADE"), index=True)
    tarefa: Mapped[str] = mapped_column(String(200))
    responsavel: Mapped[str] = mapped_column(String(80))
    prazo: Mapped[date | None]
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | CONCLUIDO | CANCELADO
    observacao: Mapped[str | None] = mapped_column(String(255))


class ImportacaoPatrimonio(Base):
    """Registro de cada carga de bens (simulação ou execução) com o resultado por linha."""
    __tablename__ = "pat_importacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    arquivo: Mapped[str] = mapped_column(String(120))
    simulacao: Mapped[bool] = mapped_column(default=True)
    linhas: Mapped[int] = mapped_column(default=0)
    criadas: Mapped[int] = mapped_column(default=0)
    rejeitadas: Mapped[int] = mapped_column(default=0)
    resultado: Mapped[str] = mapped_column(Text, default="[]")
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data_hora: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)
