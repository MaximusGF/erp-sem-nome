"""SST como registros próprios (v5/v6 14-10): CAT (S-2210) e exposição a agentes nocivos (S-2240).
Dados médicos (CID, diagnóstico, atendimento) só para quem tem RH_SST_MEDICO."""
from datetime import date, datetime, time

from sqlalchemy import JSON, Boolean, ForeignKey, String, Text, Time
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


class ComunicacaoAcidente(Timestamped, Base):
    __tablename__ = "rh_cats"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    numero: Mapped[str] = mapped_column(String(20), index=True)
    tipo_cat: Mapped[str] = mapped_column(String(10))  # INICIAL | REABERTURA | OBITO
    cat_origem_id: Mapped[int | None] = mapped_column(ForeignKey("rh_cats.id"))  # reabertura/óbito
    tipo_acidente: Mapped[str] = mapped_column(String(8))  # TIPICO | DOENCA | TRAJETO
    data_acidente: Mapped[date]
    hora_acidente: Mapped[time | None] = mapped_column(Time)
    horas_trabalhadas: Mapped[str | None] = mapped_column(String(5))  # HH:MM antes do acidente
    houve_afastamento: Mapped[bool] = mapped_column(Boolean, default=False)
    obito: Mapped[bool] = mapped_column(Boolean, default=False)
    data_obito: Mapped[date | None]
    local_tipo: Mapped[str] = mapped_column(String(16))  # ESTABELECIMENTO | TERCEIRO | VIA_PUBLICA | AREA_RURAL
    local_descricao: Mapped[str] = mapped_column(String(200))
    parte_corpo: Mapped[str] = mapped_column(String(80))
    lateralidade: Mapped[str] = mapped_column(String(10))  # NAO_APLICA | ESQUERDA | DIREITA | AMBAS
    agente_causador: Mapped[str] = mapped_column(String(120))
    situacao_geradora: Mapped[str] = mapped_column(String(200))
    descricao: Mapped[str] = mapped_column(Text)
    testemunhas: Mapped[list] = mapped_column(JSON, default=list)
    # dados médicos (restritos)
    atendimento_data: Mapped[date | None]
    atendimento_internacao: Mapped[bool] = mapped_column(Boolean, default=False)
    medico_nome: Mapped[str | None] = mapped_column(String(120))
    medico_crm: Mapped[str | None] = mapped_column(String(12))
    cid: Mapped[str | None] = mapped_column(String(6))
    natureza_lesao: Mapped[str | None] = mapped_column(String(120))
    diagnostico: Mapped[str | None] = mapped_column(Text)
    dias_afastamento: Mapped[int | None]
    # controle
    emitida_em: Mapped[datetime | None]
    prazo_legal: Mapped[date | None]
    emitida_no_prazo: Mapped[bool | None]
    justificativa_atraso: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO")  # RASCUNHO | EMITIDA | CANCELADA
    motivo_cancelamento: Mapped[str | None] = mapped_column(Text)
    evento_id: Mapped[int | None] = mapped_column(ForeignKey("rh_esocial_eventos.id"))
    versao: Mapped[int] = mapped_column(default=1)

    __mapper_args__ = {"version_id_col": versao}


class ExposicaoAgente(Timestamped, Base):
    """Condição ambiental do trabalho por trabalhador (S-2240), com início, fim e retificação."""
    __tablename__ = "rh_exposicoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    inicio: Mapped[date]
    fim: Mapped[date | None]
    setor: Mapped[str] = mapped_column(String(120))
    atividade: Mapped[str] = mapped_column(Text)
    agentes: Mapped[list] = mapped_column(JSON, default=list)
    # [{codigo, descricao, avaliacao: QUALITATIVA|QUANTITATIVA, intensidade, limite, unidade, epc, epi, ca_epi, eficaz}]
    responsavel_nome: Mapped[str] = mapped_column(String(120))
    responsavel_conselho: Mapped[str] = mapped_column(String(10))  # CREA | CRM | OUTRO
    responsavel_registro: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO")  # RASCUNHO | VIGENTE | ENCERRADA | RETIFICADA
    substituida_por_id: Mapped[int | None] = mapped_column(ForeignKey("rh_exposicoes.id"))
    evento_id: Mapped[int | None] = mapped_column(ForeignKey("rh_esocial_eventos.id"))
    evento_fim_id: Mapped[int | None] = mapped_column(ForeignKey("rh_esocial_eventos.id"))
    versao: Mapped[int] = mapped_column(default=1)

    __mapper_args__ = {"version_id_col": versao}
