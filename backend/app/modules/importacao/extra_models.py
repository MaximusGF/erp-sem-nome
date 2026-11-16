"""Central de importações — conectores de origem (banco legado e API), agendamento, aprovação da carga,
de-para de pendências, histórico legado e marcações de ponto importadas."""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, LargeBinary, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


class ConectorOrigem(Timestamped, Base):
    """De onde vêm as linhas quando não é arquivo: consulta somente leitura num banco legado ou GET numa API."""
    __tablename__ = "imp_conectores"
    __table_args__ = (UniqueConstraint("coligada_id", "nome", name="uq_conector"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    nome: Mapped[str] = mapped_column(String(80))
    tipo: Mapped[str] = mapped_column(String(5))  # BANCO | API
    entidade: Mapped[str] = mapped_column(String(30))
    modo: Mapped[str] = mapped_column(String(12), default="OPERACIONAL")
    sistema_id: Mapped[int | None] = mapped_column(ForeignKey("int_sistemas.id"))
    endereco_cifrado: Mapped[bytes] = mapped_column(LargeBinary)  # DSN do banco ou URL da API (cifrado: pode ter senha)
    consulta: Mapped[str | None] = mapped_column(Text)  # SELECT (banco) ou caminho da lista no JSON (API)
    cabecalhos_cifrados: Mapped[bytes | None] = mapped_column(LargeBinary)  # API: JSON de cabeçalhos (token)
    campo_proxima_pagina: Mapped[str | None] = mapped_column(String(80))  # API paginada: caminho da próxima URL
    mapeamento: Mapped[str | None] = mapped_column(Text)  # JSON {coluna_origem: campo}
    padroes: Mapped[str | None] = mapped_column(Text)
    limite_linhas: Mapped[int] = mapped_column(default=5000)
    executar_automatico: Mapped[bool] = mapped_column(default=False)  # sem pendência e sem aprovação, já executa
    atualizar_existentes: Mapped[bool] = mapped_column(default=False)
    # agendamento
    frequencia: Mapped[str] = mapped_column(String(8), default="MANUAL")  # MANUAL | HORARIA | DIARIA | SEMANAL
    hora: Mapped[int] = mapped_column(default=2)
    dia_semana: Mapped[int] = mapped_column(default=0)  # 0 = segunda
    proxima_execucao: Mapped[datetime | None] = mapped_column(DateTime)
    ativo: Mapped[bool] = mapped_column(default=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))  # dono das cargas agendadas


class ExecucaoConector(Base):
    __tablename__ = "imp_conector_execucoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    conector_id: Mapped[int] = mapped_column(ForeignKey("imp_conectores.id", ondelete="CASCADE"), index=True)
    origem: Mapped[str] = mapped_column(String(8))  # MANUAL | AGENDA
    inicio: Mapped[datetime] = mapped_column(DateTime)
    fim: Mapped[datetime | None] = mapped_column(DateTime)
    linhas: Mapped[int] = mapped_column(default=0)
    job_id: Mapped[int | None] = mapped_column(ForeignKey("imp_jobs.id"))
    sucesso: Mapped[bool] = mapped_column(default=False)
    mensagem: Mapped[str | None] = mapped_column(Text)


class RegraAprovacaoCarga(Timestamped, Base):
    """Carga que precisa de aprovação de outra pessoa antes de executar (entidade, valor mínimo ou linhas)."""
    __tablename__ = "imp_regras_aprovacao"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    entidade: Mapped[str] = mapped_column(String(30))  # "*" = todas
    valor_minimo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    linhas_minimas: Mapped[int] = mapped_column(default=0)
    perfil_id: Mapped[int | None] = mapped_column(ForeignKey("perfis.id"))  # quem pode aprovar (vazio = IMP executar)
    ativo: Mapped[bool] = mapped_column(default=True)


class AprovacaoCarga(Base):
    __tablename__ = "imp_aprovacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("imp_jobs.id", ondelete="CASCADE"), unique=True)
    regra_id: Mapped[int | None] = mapped_column(ForeignKey("imp_regras_aprovacao.id"))
    estado: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | APROVADA | REJEITADA
    solicitado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    solicitado_em: Mapped[datetime] = mapped_column(DateTime)
    decidido_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime)
    comentario: Mapped[str | None] = mapped_column(String(300))
    checksum_aprovado: Mapped[str | None] = mapped_column(String(64))  # linhas que foram aprovadas


class DeParaImportacao(Timestamped, Base):
    """Valor da origem que o ERP não reconhece → valor que ele reconhece (código de cliente, conta, natureza...)."""
    __tablename__ = "imp_de_para"
    __table_args__ = (UniqueConstraint("coligada_id", "entidade", "campo", "valor_origem", name="uq_de_para"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    entidade: Mapped[str] = mapped_column(String(30))  # "*" = todas
    campo: Mapped[str] = mapped_column(String(60))
    valor_origem: Mapped[str] = mapped_column(String(200))
    valor_destino: Mapped[str] = mapped_column(String(200))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class HistoricoLegado(Base):
    """Registro do sistema antigo guardado só para consulta (não vira movimento no ERP)."""
    __tablename__ = "imp_historico_legado"
    __table_args__ = (UniqueConstraint("coligada_id", "sistema", "entidade", "chave_externa", name="uq_historico_legado"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    sistema: Mapped[str] = mapped_column(String(40))
    entidade: Mapped[str] = mapped_column(String(40), index=True)  # PEDIDO, NOTA, TITULO, OCORRENCIA...
    chave_externa: Mapped[str] = mapped_column(String(80))
    referencia: Mapped[str | None] = mapped_column(String(80), index=True)  # CPF/CNPJ, código do produto...
    data: Mapped[date | None] = mapped_column(Date, index=True)
    descricao: Mapped[str] = mapped_column(String(300))
    valor: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    dados: Mapped[str] = mapped_column(Text, default="{}")
    job_id: Mapped[int | None] = mapped_column(ForeignKey("imp_jobs.id"))


class MarcacaoPonto(Base):
    """Marcação importada do relógio (AFD da Portaria 671 ou da 1510) ou de planilha; a apuração da jornada é da
    folha."""
    __tablename__ = "imp_marcacoes_ponto"
    # claude-2 — V10 D2: o NSR é único por REP (MEU-T04.nsr); NULL não conflita
    __table_args__ = (UniqueConstraint("funcionario_id", "data_hora", name="uq_marcacao"),
                      UniqueConstraint("rep", "nsr", name="uq_marcacao_rep_nsr"))

    id: Mapped[int] = mapped_column(primary_key=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    data_hora: Mapped[datetime] = mapped_column(DateTime, index=True)
    nsr: Mapped[str | None] = mapped_column(String(9))
    rep: Mapped[str | None] = mapped_column(String(17))  # número de fabricação do REP
    origem: Mapped[str] = mapped_column(String(5), default="CSV")  # AFD | CSV
    job_id: Mapped[int | None] = mapped_column(ForeignKey("imp_jobs.id"))
