from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, UniqueConstraint, JSON, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


class Departamento(Timestamped, Base):
    __tablename__ = "departamentos"
    # claude-2 — decisão de 27/11 (PT10): vazio = do grupo (só o administrador altera/distribui); preenchido = da empresa
    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)

    codigo: Mapped[str] = mapped_column(String(10), unique=True)
    descricao: Mapped[str] = mapped_column(String(80))
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    # lane B — organograma de departamentos
    pai_id: Mapped[int | None] = mapped_column(ForeignKey("departamentos.id"))
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("funcionarios.id", use_alter=True))


class Cargo(Timestamped, Base):
    __tablename__ = "cargos"
    # claude-2 — decisão de 27/11 (PT10): vazio = do grupo (só o administrador altera/distribui); preenchido = da empresa
    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)

    codigo: Mapped[str] = mapped_column(String(10), unique=True)
    descricao: Mapped[str] = mapped_column(String(80))
    cbo: Mapped[str] = mapped_column(String(6))
    piso_salarial: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    # lane B — cargos e remuneração
    nivel_hierarquico: Mapped[str | None] = mapped_column(String(15))  # OPERACIONAL | TECNICO | GERENCIAL...
    salario_referencia: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    unidade_negocio: Mapped[str | None] = mapped_column(String(80))
    competencias_exigidas: Mapped[str | None] = mapped_column(Text)
    # claude-2 — V10 D2 (AUT-079): perfil de acesso padrão do cargo, solicitado (não concedido) na mudança de cargo
    perfil_padrao_id: Mapped[int | None] = mapped_column(ForeignKey("perfis.id"))


class Funcionario(Timestamped, Base):
    __tablename__ = "funcionarios"
    __table_args__ = (UniqueConstraint("filial_id", "matricula"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    matricula: Mapped[str] = mapped_column(String(10))
    nome: Mapped[str] = mapped_column(String(120))
    cpf: Mapped[str] = mapped_column(String(11), unique=True)
    pis: Mapped[str] = mapped_column(String(11))
    data_nascimento: Mapped[date]
    sexo: Mapped[str] = mapped_column(String(1))
    data_admissao: Mapped[date]
    tipo_contrato: Mapped[str] = mapped_column(String(15), default="INDETERMINADO")  # INDETERMINADO|EXPERIENCIA|APRENDIZ
    data_fim_experiencia: Mapped[date | None]
    cargo_id: Mapped[int] = mapped_column(ForeignKey("cargos.id"))
    departamento_id: Mapped[int] = mapped_column(ForeignKey("departamentos.id"))
    tipo_salario: Mapped[str] = mapped_column(String(10), default="MENSALISTA")  # MENSALISTA | HORISTA
    salario: Mapped[Decimal] = mapped_column(Numeric(15, 2))  # mensal ou valor-hora
    horas_mensais: Mapped[int] = mapped_column(default=220)
    dependentes_irrf: Mapped[int] = mapped_column(default=0)
    vale_transporte: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # custo mensal do VT
    percentual_adiantamento: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    insalubridade_grau: Mapped[int] = mapped_column(default=0)  # 0, 10, 20 ou 40 (% do salário mínimo)
    periculosidade: Mapped[bool] = mapped_column(default=False)
    banco: Mapped[str | None] = mapped_column(String(3))
    agencia: Mapped[str | None] = mapped_column(String(10))
    conta: Mapped[str | None] = mapped_column(String(20))
    saldo_fgts_anterior: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    situacao: Mapped[str] = mapped_column(String(8), default="ATIVO")  # ATIVO | DEMITIDO
    data_demissao: Mapped[date | None]
    # lane B — remuneração, sindicato e favorecido do líquido no contas a pagar
    nivel_salarial: Mapped[str | None] = mapped_column(String(10))
    sindicato_id: Mapped[int | None] = mapped_column(ForeignKey("rh_sindicatos.id"))
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    email: Mapped[str | None] = mapped_column(String(160))
    telefone: Mapped[str | None] = mapped_column(String(30))

    cargo: Mapped[Cargo] = relationship(lazy="joined")
    departamento: Mapped[Departamento] = relationship(lazy="joined", foreign_keys=[departamento_id])

    @property
    def salario_mensal(self) -> Decimal:
        return self.salario if self.tipo_salario == "MENSALISTA" else self.salario * self.horas_mensais

    @property
    def valor_hora(self) -> Decimal:
        return self.salario / self.horas_mensais if self.tipo_salario == "MENSALISTA" else self.salario


class EventoFolha(Timestamped, Base):
    """Verba da folha com incidências (como os eventos do RM Labore)."""
    __tablename__ = "eventos_folha"

    codigo: Mapped[str] = mapped_column(String(4), unique=True)
    descricao: Mapped[str] = mapped_column(String(80))
    tipo: Mapped[str] = mapped_column(String(11))  # PROVENTO | DESCONTO | INFORMATIVO
    forma: Mapped[str] = mapped_column(String(10), default="VALOR")  # VALOR | HORA | DIA | PERCENTUAL
    fator: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=1)  # ex.: 1,5 para HE 50%
    incide_inss: Mapped[bool] = mapped_column(default=True)
    incide_irrf: Mapped[bool] = mapped_column(default=True)
    incide_fgts: Mapped[bool] = mapped_column(default=True)
    incide_dsr: Mapped[bool] = mapped_column(default=False)
    sistema: Mapped[bool] = mapped_column(default=False)  # calculado automaticamente; não aceita lançamento


class LancamentoFolha(Timestamped, Base):
    """Lançamento variável do mês (horas extras, faltas, comissões...)."""
    __tablename__ = "lancamentos_folha"
    __table_args__ = (UniqueConstraint("funcionario_id", "ano", "mes", "evento_id"),)

    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    ano: Mapped[int]
    mes: Mapped[int]
    evento_id: Mapped[int] = mapped_column(ForeignKey("eventos_folha.id"))
    referencia: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    # lane B — lançamentos gerados pela apuração de ponto (MANUAL | PONTO)
    origem: Mapped[str] = mapped_column(String(8), default="MANUAL")
    apuracao_id: Mapped[int | None] = mapped_column(ForeignKey("rh_apuracoes_ponto.id", ondelete="SET NULL"))

    evento: Mapped[EventoFolha] = relationship(lazy="joined")


class FaixaINSS(Base):
    __tablename__ = "faixas_inss"

    id: Mapped[int] = mapped_column(primary_key=True)
    vigencia: Mapped[date] = mapped_column(index=True)
    ate: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    aliquota: Mapped[Decimal] = mapped_column(Numeric(5, 2))


class FaixaIRRF(Base):
    __tablename__ = "faixas_irrf"

    id: Mapped[int] = mapped_column(primary_key=True)
    vigencia: Mapped[date] = mapped_column(index=True)
    ate: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    aliquota: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    deducao: Mapped[Decimal] = mapped_column(Numeric(15, 2))


class ParametroFolha(Base):
    __tablename__ = "parametros_folha"

    id: Mapped[int] = mapped_column(primary_key=True)
    vigencia: Mapped[date] = mapped_column(unique=True)
    salario_minimo: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    deducao_dependente: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    desconto_simplificado: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    reducao_limite_isencao: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    reducao_limite_final: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    reducao_maxima: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    reducao_a: Mapped[Decimal] = mapped_column(Numeric(15, 6), default=0)
    reducao_b: Mapped[Decimal] = mapped_column(Numeric(15, 6), default=0)
    irrf_minimo_retencao: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=10)
    fgts_aliquota: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=8)
    fgts_aprendiz: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=2)
    inss_patronal: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=20)
    rat: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=2)
    terceiros: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("5.8"))


class Feriado(Base):
    """Feriados estaduais/municipais (os nacionais são calculados)."""
    __tablename__ = "feriados"

    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[date] = mapped_column(unique=True)
    descricao: Mapped[str] = mapped_column(String(80))


class Folha(Timestamped, Base):
    """Período de cálculo (MENSAL, ADIANTAMENTO, DECIMO_1, DECIMO_2)."""
    __tablename__ = "folhas"
    __table_args__ = (UniqueConstraint("filial_id", "ano", "mes", "tipo"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    ano: Mapped[int]
    mes: Mapped[int]
    tipo: Mapped[str] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(7), default="ABERTA")  # ABERTA | FECHADA
    data_pagamento: Mapped[date]


class Ferias(Timestamped, Base):
    __tablename__ = "ferias"

    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    aquisitivo_inicio: Mapped[date]
    aquisitivo_fim: Mapped[date]
    inicio_gozo: Mapped[date]
    dias: Mapped[int]
    abono_dias: Mapped[int] = mapped_column(default=0)
    faltas_periodo: Mapped[int] = mapped_column(default=0)
    data_pagamento: Mapped[date]
    em_dobro: Mapped[bool] = mapped_column(default=False)
    status: Mapped[str] = mapped_column(String(9), default="CALCULADA")  # CALCULADA | CANCELADA
    adiantamento_13: Mapped[bool] = mapped_column(default=False)  # 1ª parcela do 13º paga com as férias


class Rescisao(Timestamped, Base):
    __tablename__ = "rescisoes"

    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), unique=True)
    data_desligamento: Mapped[date]
    tipo: Mapped[str] = mapped_column(String(20))
    aviso: Mapped[str] = mapped_column(String(13))
    dias_aviso: Mapped[int] = mapped_column(default=0)
    data_projetada: Mapped[date]
    data_pagamento: Mapped[date]
    data_limite_pagamento: Mapped[date]
    saldo_fgts: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    multa_fgts: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)


class Holerite(Timestamped, Base):
    """Recibo de pagamento (folha, adiantamento, 13º, férias ou rescisão)."""
    __tablename__ = "holerites"

    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(12))
    ano: Mapped[int]
    mes: Mapped[int]
    folha_id: Mapped[int | None] = mapped_column(ForeignKey("folhas.id", ondelete="CASCADE"), index=True)
    ferias_id: Mapped[int | None] = mapped_column(ForeignKey("ferias.id", ondelete="CASCADE"))
    rescisao_id: Mapped[int | None] = mapped_column(ForeignKey("rescisoes.id", ondelete="CASCADE"))
    proventos: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    descontos: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    liquido: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    base_inss: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    base_irrf: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    base_fgts: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    inss: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    irrf: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    fgts: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)

    funcionario: Mapped[Funcionario] = relationship(lazy="joined")
    itens: Mapped[list["HoleriteItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                       order_by="HoleriteItem.id")

    @property
    def funcionario_nome(self) -> str:
        return self.funcionario.nome

    @property
    def matricula(self) -> str:
        return self.funcionario.matricula


class HoleriteItem(Base):
    __tablename__ = "holerite_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    holerite_id: Mapped[int] = mapped_column(ForeignKey("holerites.id", ondelete="CASCADE"), index=True)
    codigo: Mapped[str] = mapped_column(String(4))
    descricao: Mapped[str] = mapped_column(String(80))
    tipo: Mapped[str] = mapped_column(String(11))
    referencia: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))


# lane B — registros de processo preservam o antes/depois, sem alterar tabelas legadas.
class MovimentacaoFuncionario(Timestamped, Base):
    __tablename__ = "rh_movimentacoes"

    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    filial_origem_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    tipo: Mapped[str] = mapped_column(String(20))
    vigencia: Mapped[date]
    motivo: Mapped[str] = mapped_column(Text)
    anterior: Mapped[dict] = mapped_column(JSON)
    novo: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO")
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None]
    aplicado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aplicado_em: Mapped[datetime | None]
    cancelado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    cancelamento_motivo: Mapped[str | None] = mapped_column(Text)


class IdentidadeFuncionario(Timestamped, Base):
    __tablename__ = "rh_identidades"

    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), unique=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), unique=True)
    vinculado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    motivo: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), default="VINCULADA")
    revogado_em: Mapped[datetime | None]
    revogado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo_revogacao: Mapped[str | None] = mapped_column(Text)
    acessos_revogados: Mapped[list] = mapped_column(JSON, default=list)
    sessoes_revogadas: Mapped[int] = mapped_column(default=0)


class EventoControleFolha(Timestamped, Base):
    __tablename__ = "rh_controle_folha"

    folha_id: Mapped[int] = mapped_column(ForeignKey("folhas.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    acao: Mapped[str] = mapped_column(String(20))
    motivo: Mapped[str] = mapped_column(Text)


# tabelas do ciclo de pessoas referenciadas acima (sindicato) precisam estar no metadata
from app.modules.folha import rh_models  # noqa: E402,F401
