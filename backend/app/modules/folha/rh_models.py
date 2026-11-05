"""Tabelas do ciclo de pessoas (lane B): posições, vagas, seleção, admissão, remuneração, jornada e ponto,
afastamentos, benefícios, eSocial, SST, treinamentos, desempenho, portal e integração da folha."""
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import JSON, ForeignKey, Numeric, String, Text, Time, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


# ---- posições e remuneração -------------------------------------------------

class Sindicato(Timestamped, Base):
    __tablename__ = "rh_sindicatos"

    codigo: Mapped[str] = mapped_column(String(10), unique=True)
    nome: Mapped[str] = mapped_column(String(120))
    cnpj: Mapped[str] = mapped_column(String(14))
    data_base_mes: Mapped[int] = mapped_column(default=1)  # mês da data-base da categoria
    piso_salarial: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    ativo: Mapped[bool] = mapped_column(default=True)


class FaixaSalarial(Base):
    __tablename__ = "rh_faixas_salariais"
    __table_args__ = (UniqueConstraint("cargo_id", "nivel", "vigencia"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    cargo_id: Mapped[int] = mapped_column(ForeignKey("cargos.id", ondelete="CASCADE"), index=True)
    nivel: Mapped[str] = mapped_column(String(10))
    salario_minimo: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    salario_maximo: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    vigencia: Mapped[date]


class QuadroLotacao(Timestamped, Base):
    """Posições previstas por filial, departamento e cargo (gestão de posições e planejamento de pessoal)."""
    __tablename__ = "rh_quadro_lotacao"
    __table_args__ = (UniqueConstraint("filial_id", "departamento_id", "cargo_id"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    departamento_id: Mapped[int] = mapped_column(ForeignKey("departamentos.id"))
    cargo_id: Mapped[int] = mapped_column(ForeignKey("cargos.id"))
    quantidade_prevista: Mapped[int]
    observacao: Mapped[str | None] = mapped_column(String(200))


# ---- requisição de vaga, seleção e admissão ---------------------------------

class RequisicaoVaga(Timestamped, Base):
    __tablename__ = "rh_requisicoes_vaga"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    departamento_id: Mapped[int] = mapped_column(ForeignKey("departamentos.id"))
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    cargo_id: Mapped[int] = mapped_column(ForeignKey("cargos.id"))
    gestor_solicitante: Mapped[str] = mapped_column(String(120))
    responsavel_rh_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo: Mapped[str] = mapped_column(String(20))  # SUBSTITUICAO | AUMENTO_QUADRO | NOVA_POSICAO
    justificativa: Mapped[str] = mapped_column(Text)
    quantidade_vagas: Mapped[int]
    salario_minimo: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    salario_maximo: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    tipo_contratacao: Mapped[str] = mapped_column(String(15))  # INDETERMINADO | EXPERIENCIA | APRENDIZ
    aprovacao_orcamento: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO")
    preenchidas: Mapped[int] = mapped_column(default=0)
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    motivo_cancelamento: Mapped[str | None] = mapped_column(Text)

    etapas: Mapped[list["EtapaVaga"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                     order_by="EtapaVaga.nivel")


class EtapaVaga(Base):
    __tablename__ = "rh_vaga_etapas"

    id: Mapped[int] = mapped_column(primary_key=True)
    requisicao_id: Mapped[int] = mapped_column(ForeignKey("rh_requisicoes_vaga.id", ondelete="CASCADE"), index=True)
    nivel: Mapped[int]
    descricao: Mapped[str] = mapped_column(String(60))
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | APROVADA | REPROVADA
    decidido_em: Mapped[datetime | None]
    parecer: Mapped[str | None] = mapped_column(String(500))


class Candidatura(Timestamped, Base):
    __tablename__ = "rh_candidaturas"

    requisicao_id: Mapped[int] = mapped_column(ForeignKey("rh_requisicoes_vaga.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    cpf: Mapped[str] = mapped_column(String(11))
    email: Mapped[str | None] = mapped_column(String(160))
    telefone: Mapped[str | None] = mapped_column(String(30))
    fonte: Mapped[str] = mapped_column(String(12))
    curriculo: Mapped[str | None] = mapped_column(Text)
    etapa: Mapped[str] = mapped_column(String(16), default="TRIAGEM")
    data_etapa: Mapped[date]
    entrevistador: Mapped[str | None] = mapped_column(String(120))
    avaliacao_tecnica: Mapped[str | None] = mapped_column(Text)
    pretensao_salarial: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    salario_proposto: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    resultado: Mapped[str] = mapped_column(String(12), default="EM_ANDAMENTO")
    motivo_resultado: Mapped[str | None] = mapped_column(Text)
    admissao_id: Mapped[int | None] = mapped_column(ForeignKey("rh_admissoes.id"))

    entrevistas: Mapped[list["Entrevista"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                           order_by="Entrevista.data")


class Entrevista(Base):
    __tablename__ = "rh_entrevistas"

    id: Mapped[int] = mapped_column(primary_key=True)
    candidatura_id: Mapped[int] = mapped_column(ForeignKey("rh_candidaturas.id", ondelete="CASCADE"), index=True)
    data: Mapped[date]
    entrevistador: Mapped[str] = mapped_column(String(120))
    nota: Mapped[Decimal] = mapped_column(Numeric(4, 2))
    parecer: Mapped[str] = mapped_column(Text)


class Admissao(Timestamped, Base):
    __tablename__ = "rh_admissoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    requisicao_id: Mapped[int | None] = mapped_column(ForeignKey("rh_requisicoes_vaga.id"))
    candidatura_id: Mapped[int | None] = mapped_column(ForeignKey("rh_candidaturas.id", use_alter=True))
    cpf: Mapped[str] = mapped_column(String(11))
    nome: Mapped[str] = mapped_column(String(120))
    data_nascimento: Mapped[date]
    sexo: Mapped[str] = mapped_column(String(1))
    pis: Mapped[str] = mapped_column(String(11))
    matricula: Mapped[str] = mapped_column(String(10))
    cargo_id: Mapped[int] = mapped_column(ForeignKey("cargos.id"))
    departamento_id: Mapped[int] = mapped_column(ForeignKey("departamentos.id"))
    nivel_salarial: Mapped[str | None] = mapped_column(String(10))
    sindicato_id: Mapped[int | None] = mapped_column(ForeignKey("rh_sindicatos.id"))
    escala_id: Mapped[int | None] = mapped_column(ForeignKey("rh_escalas.id"))
    tipo_salario: Mapped[str] = mapped_column(String(10), default="MENSALISTA")
    salario: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    horas_mensais: Mapped[int] = mapped_column(default=220)
    regime_contrato: Mapped[str] = mapped_column(String(15), default="INDETERMINADO")
    data_admissao: Mapped[date]
    data_fim_experiencia: Mapped[date | None]
    dependentes_irrf: Mapped[int] = mapped_column(default=0)
    email_acesso: Mapped[str | None] = mapped_column(String(160))
    perfil_acesso_id: Mapped[int | None] = mapped_column(ForeignKey("perfis.id"))
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO")  # RASCUNHO | CONCLUIDA | CANCELADA
    funcionario_id: Mapped[int | None] = mapped_column(ForeignKey("funcionarios.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    responsavel_rh_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo_cancelamento: Mapped[str | None] = mapped_column(Text)

    documentos: Mapped[list["DocumentoAdmissao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                 order_by="DocumentoAdmissao.id")


class DocumentoAdmissao(Base):
    __tablename__ = "rh_admissao_documentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    admissao_id: Mapped[int] = mapped_column(ForeignKey("rh_admissoes.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(25))
    arquivo: Mapped[str] = mapped_column(String(200))
    validade: Mapped[date | None]
    validado: Mapped[bool] = mapped_column(default=False)


# ---- escalas, ponto e banco de horas ----------------------------------------

class Escala(Timestamped, Base):
    __tablename__ = "rh_escalas"

    codigo: Mapped[str] = mapped_column(String(10), unique=True)
    descricao: Mapped[str] = mapped_column(String(80))
    tipo_jornada: Mapped[str] = mapped_column(String(12))  # SEMANAL | 12X36 | PARCIAL
    carga_semanal: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    turno_inicio: Mapped[time] = mapped_column(Time)
    turno_fim: Mapped[time] = mapped_column(Time)
    intervalo_minutos: Mapped[int] = mapped_column(default=60)
    trabalha_feriados: Mapped[bool] = mapped_column(default=False)
    tolerancia_minutos: Mapped[int] = mapped_column(default=5)   # por marcação (CLT art. 58 §1º)
    tolerancia_diaria: Mapped[int] = mapped_column(default=10)   # teto diário
    banco_horas: Mapped[bool] = mapped_column(default=False)
    banco_validade_meses: Mapped[int] = mapped_column(default=6)
    data_base_ciclo: Mapped[date | None]  # 12x36: primeiro dia trabalhado do ciclo
    ativa: Mapped[bool] = mapped_column(default=True)

    dias: Mapped[list["EscalaDia"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                   order_by="EscalaDia.dia_semana")


class EscalaDia(Base):
    __tablename__ = "rh_escala_dias"

    id: Mapped[int] = mapped_column(primary_key=True)
    escala_id: Mapped[int] = mapped_column(ForeignKey("rh_escalas.id", ondelete="CASCADE"), index=True)
    dia_semana: Mapped[int]  # 0 = segunda ... 6 = domingo
    entrada: Mapped[time] = mapped_column(Time)
    saida: Mapped[time] = mapped_column(Time)
    intervalo_minutos: Mapped[int] = mapped_column(default=0)


class EscalaFuncionario(Base):
    __tablename__ = "rh_escala_funcionarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    escala_id: Mapped[int] = mapped_column(ForeignKey("rh_escalas.id"))
    inicio: Mapped[date]
    fim: Mapped[date | None]


class MarcacaoAjuste(Timestamped, Base):
    """Marcação manual ou desconsideração de uma marcação importada (a original do REP nunca é alterada)."""
    __tablename__ = "rh_marcacoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    data_hora: Mapped[datetime] = mapped_column(index=True)
    operacao: Mapped[str] = mapped_column(String(14))  # INCLUSAO | DESCONSIDERACAO
    tipo: Mapped[str] = mapped_column(String(8), default="ENTRADA")  # ENTRADA | SAIDA
    origem: Mapped[str] = mapped_column(String(8), default="MANUAL")
    coletor: Mapped[str | None] = mapped_column(String(30))
    marcacao_importada_id: Mapped[int | None] = mapped_column(ForeignKey("imp_marcacoes_ponto.id"))
    justificativa: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(9), default="PENDENTE")  # PENDENTE | APROVADA | REJEITADA
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class ApuracaoPonto(Timestamped, Base):
    __tablename__ = "rh_apuracoes_ponto"
    __table_args__ = (UniqueConstraint("funcionario_id", "ano", "mes"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    ano: Mapped[int]
    mes: Mapped[int]
    status: Mapped[str] = mapped_column(String(10), default="CALCULADA")  # CALCULADA | APROVADA | INTEGRADA
    escala_id: Mapped[int | None] = mapped_column(ForeignKey("rh_escalas.id"))
    jornada_esperada: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)
    horas_trabalhadas: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)
    faltas: Mapped[int] = mapped_column(default=0)
    atrasos: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)
    horas_extras_50: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)
    horas_extras_100: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)
    adicional_noturno: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)  # horas noturnas reduzidas
    intervalo_suprimido: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)
    dsr_perdidos: Mapped[int] = mapped_column(default=0)
    banco_credito: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)
    banco_debito: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)
    banco_pago: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None]
    integrado_em: Mapped[datetime | None]

    ocorrencias: Mapped[list["OcorrenciaPonto"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                order_by="OcorrenciaPonto.data")


class OcorrenciaPonto(Base):
    __tablename__ = "rh_ocorrencias_ponto"

    id: Mapped[int] = mapped_column(primary_key=True)
    apuracao_id: Mapped[int] = mapped_column(ForeignKey("rh_apuracoes_ponto.id", ondelete="CASCADE"), index=True)
    data: Mapped[date]
    tipo: Mapped[str] = mapped_column(String(20))
    horas: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)
    justificativa: Mapped[str | None] = mapped_column(Text)
    abonada: Mapped[bool] = mapped_column(default=False)


class BancoHoras(Base):
    __tablename__ = "rh_banco_horas"

    id: Mapped[int] = mapped_column(primary_key=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    data: Mapped[date]
    horas: Mapped[Decimal] = mapped_column(Numeric(7, 2))  # positivo = crédito do empregado
    origem: Mapped[str] = mapped_column(String(12))  # APURACAO | PAGAMENTO | COMPENSACAO
    apuracao_id: Mapped[int | None] = mapped_column(ForeignKey("rh_apuracoes_ponto.id", ondelete="CASCADE"))
    validade: Mapped[date | None]
    descricao: Mapped[str] = mapped_column(String(120))


# ---- afastamentos e benefícios ----------------------------------------------

class Afastamento(Timestamped, Base):
    __tablename__ = "rh_afastamentos"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))
    data_inicio: Mapped[date]
    previsao_retorno: Mapped[date | None]
    data_retorno: Mapped[date | None]
    codigo_esocial: Mapped[str | None] = mapped_column(String(2))
    numero_beneficio: Mapped[str | None] = mapped_column(String(20))
    documento_suporte: Mapped[str | None] = mapped_column(String(200))
    cid: Mapped[str | None] = mapped_column(String(8))
    motivo: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="ABERTO")  # ABERTO | ENCERRADO | CANCELADO

    prorrogacoes: Mapped[list["ProrrogacaoAfastamento"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="ProrrogacaoAfastamento.id")


class ProrrogacaoAfastamento(Base):
    __tablename__ = "rh_afastamento_prorrogacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    afastamento_id: Mapped[int] = mapped_column(ForeignKey("rh_afastamentos.id", ondelete="CASCADE"), index=True)
    data: Mapped[date]
    novo_retorno: Mapped[date]
    justificativa: Mapped[str] = mapped_column(Text)


class Beneficio(Timestamped, Base):
    __tablename__ = "rh_beneficios"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))
    operadora: Mapped[str | None] = mapped_column(String(80))
    plano: Mapped[str] = mapped_column(String(80))
    competencia_inicio: Mapped[date]
    fim: Mapped[date | None]
    valor_empresa: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_empregado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    status: Mapped[str] = mapped_column(String(10), default="ATIVO")  # ATIVO | ENCERRADO

    beneficiarios: Mapped[list["Beneficiario"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                               order_by="Beneficiario.id")


class Beneficiario(Base):
    __tablename__ = "rh_beneficiarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    beneficio_id: Mapped[int] = mapped_column(ForeignKey("rh_beneficios.id", ondelete="CASCADE"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    cpf: Mapped[str | None] = mapped_column(String(11))
    parentesco: Mapped[str] = mapped_column(String(15))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)


# ---- eSocial -----------------------------------------------------------------

class EventoESocial(Timestamped, Base):
    __tablename__ = "rh_esocial_eventos"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(6))  # S-2200, S-2206, ...
    descricao: Mapped[str] = mapped_column(String(120))
    empregador: Mapped[str] = mapped_column(String(14))
    trabalhador_cpf: Mapped[str | None] = mapped_column(String(11))
    funcionario_id: Mapped[int | None] = mapped_column(ForeignKey("funcionarios.id"))
    versao_leiaute: Mapped[str] = mapped_column(String(10), default="S-1.3")
    identificador: Mapped[str] = mapped_column(String(36), unique=True)
    competencia: Mapped[date | None]
    origem: Mapped[str] = mapped_column(String(20))
    origem_id: Mapped[int | None]
    xml: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE")
    recibo: Mapped[str | None] = mapped_column(String(40))
    retificado_id: Mapped[int | None] = mapped_column(ForeignKey("rh_esocial_eventos.id"))
    lote: Mapped[str | None] = mapped_column(String(30))
    certificado: Mapped[str | None] = mapped_column(String(80))
    enviado_em: Mapped[datetime | None]

    retornos: Mapped[list["RetornoESocial"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                            order_by="RetornoESocial.id")


class RetornoESocial(Base):
    __tablename__ = "rh_esocial_retornos"

    id: Mapped[int] = mapped_column(primary_key=True)
    evento_id: Mapped[int] = mapped_column(ForeignKey("rh_esocial_eventos.id", ondelete="CASCADE"), index=True)
    codigo: Mapped[str] = mapped_column(String(6))
    mensagem: Mapped[str] = mapped_column(Text)
    recibo: Mapped[str | None] = mapped_column(String(40))
    data: Mapped[datetime]


# ---- SST, treinamentos e desempenho -----------------------------------------

class ExameOcupacional(Timestamped, Base):
    __tablename__ = "rh_exames"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    tipo_exame: Mapped[str] = mapped_column(String(18))
    numero_aso: Mapped[str] = mapped_column(String(20))
    data_exame: Mapped[date]
    medico_nome: Mapped[str] = mapped_column(String(120))
    medico_crm: Mapped[str] = mapped_column(String(15))
    resultado: Mapped[str] = mapped_column(String(14))  # APTO | APTO_RESTRICAO | INAPTO
    riscos_ocupacionais: Mapped[str | None] = mapped_column(Text)
    epi_entregue: Mapped[str | None] = mapped_column(Text)
    evento_sst: Mapped[str | None] = mapped_column(String(80))
    validade: Mapped[date | None]
    status: Mapped[str] = mapped_column(String(10), default="VALIDO")  # VALIDO | CANCELADO

    riscos: Mapped[list["RiscoExame"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                      order_by="RiscoExame.id")


class RiscoExame(Base):
    __tablename__ = "rh_exame_riscos"

    id: Mapped[int] = mapped_column(primary_key=True)
    exame_id: Mapped[int] = mapped_column(ForeignKey("rh_exames.id", ondelete="CASCADE"), index=True)
    agente: Mapped[str] = mapped_column(String(80))
    exposicao: Mapped[str] = mapped_column(String(80))
    epi: Mapped[str | None] = mapped_column(String(80))
    medida_controle: Mapped[str] = mapped_column(String(200))


class Treinamento(Timestamped, Base):
    __tablename__ = "rh_treinamentos"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    curso: Mapped[str] = mapped_column(String(120))
    norma: Mapped[str | None] = mapped_column(String(20))  # ex.: NR-35
    fornecedor_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    instrutor: Mapped[str | None] = mapped_column(String(120))
    data_inicio: Mapped[date]
    data_fim: Mapped[date]
    carga_horaria: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    validade_meses: Mapped[int | None]
    nota_minima: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=7)
    frequencia_minima: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=75)
    custo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    status: Mapped[str] = mapped_column(String(12), default="PLANEJADO")
    resultado_avaliacao: Mapped[str | None] = mapped_column(Text)

    presencas: Mapped[list["PresencaTreinamento"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="PresencaTreinamento.data")
    resultados: Mapped[list["ResultadoTreinamento"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="ResultadoTreinamento.id")


class PresencaTreinamento(Base):
    __tablename__ = "rh_treinamento_presencas"

    id: Mapped[int] = mapped_column(primary_key=True)
    treinamento_id: Mapped[int] = mapped_column(ForeignKey("rh_treinamentos.id", ondelete="CASCADE"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"))
    data: Mapped[date]
    status: Mapped[str] = mapped_column(String(11))  # PRESENTE | AUSENTE | JUSTIFICADO
    nota: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))


class ResultadoTreinamento(Base):
    __tablename__ = "rh_treinamento_resultados"

    id: Mapped[int] = mapped_column(primary_key=True)
    treinamento_id: Mapped[int] = mapped_column(ForeignKey("rh_treinamentos.id", ondelete="CASCADE"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"))
    frequencia: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    nota: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    resultado: Mapped[str] = mapped_column(String(10))  # APROVADO | REPROVADO
    certificado_validade: Mapped[date | None]


class AvaliacaoDesempenho(Timestamped, Base):
    __tablename__ = "rh_avaliacoes"
    __table_args__ = (UniqueConstraint("ciclo", "funcionario_id"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    ciclo: Mapped[str] = mapped_column(String(20))
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    gestor_avaliador: Mapped[str] = mapped_column(String(120))
    avaliador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    metas: Mapped[str] = mapped_column(Text)
    prazo_metas: Mapped[date]
    nota_final: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    classificacao: Mapped[str | None] = mapped_column(String(30))
    feedback: Mapped[str] = mapped_column(Text)
    plano_desenvolvimento: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO")  # RASCUNHO | CONCLUIDA | CIENTE | CANCELADA
    ciencia_em: Mapped[datetime | None]

    competencias: Mapped[list["CompetenciaAvaliada"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="CompetenciaAvaliada.id")


class CompetenciaAvaliada(Base):
    __tablename__ = "rh_avaliacao_competencias"

    id: Mapped[int] = mapped_column(primary_key=True)
    avaliacao_id: Mapped[int] = mapped_column(ForeignKey("rh_avaliacoes.id", ondelete="CASCADE"), index=True)
    item: Mapped[str] = mapped_column(String(120))
    peso: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    nota: Mapped[Decimal] = mapped_column(Numeric(4, 2))
    evidencia: Mapped[str | None] = mapped_column(String(200))


# ---- portal do colaborador e integração da folha ----------------------------

class SolicitacaoColaborador(Timestamped, Base):
    __tablename__ = "rh_solicitacoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))
    data: Mapped[date]
    descricao: Mapped[str] = mapped_column(Text)
    dados: Mapped[dict | None] = mapped_column(JSON)
    estado: Mapped[str] = mapped_column(String(10), default="ABERTA")  # ABERTA | ATENDIDA | RECUSADA | CANCELADA
    resposta: Mapped[str | None] = mapped_column(Text)
    atendente_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    atendido_em: Mapped[datetime | None]


class Comunicado(Timestamped, Base):
    __tablename__ = "rh_comunicados"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    titulo: Mapped[str] = mapped_column(String(120))
    texto: Mapped[str] = mapped_column(Text)
    publicado_em: Mapped[date]
    expira_em: Mapped[date | None]
    autor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))


class IntegracaoFolha(Timestamped, Base):
    """Favorecidos e natureza dos títulos que a folha fechada gera no contas a pagar."""
    __tablename__ = "rh_integracao_folha"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), unique=True)
    parceiro_salarios_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    parceiro_inss_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    parceiro_fgts_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    parceiro_irrf_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    dia_vencimento_guias: Mapped[int] = mapped_column(default=20)
    titulo_por_funcionario: Mapped[bool] = mapped_column(default=True)
