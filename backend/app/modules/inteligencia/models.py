"""IJP Intelligence (IJP_One_Novas_Telas_Campos: INT-001 a INT-008 e COM-005).

Compromissos verificáveis por dossiê, dependências entre eles (grafo versionado, sem ciclo bloqueante), simulações
que nunca gravam nada oficial, radar de riscos derivado dos compromissos, promessa de entrega CTP explicável,
configurador técnico multimarcas com regra versionada e snapshot assinado, e passaporte digital do produto com
exposição segmentada (público / cliente / interno).
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Compromisso(Base):
    __tablename__ = "int_compromissos"

    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[str] = mapped_column(String(36), unique=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    dossie_id: Mapped[int] = mapped_column(ForeignKey("cml_dossies.id"), index=True)
    origem: Mapped[dict] = mapped_column(JSON, default=dict)  # {tipo, id, versao, item_id}
    tipo: Mapped[str] = mapped_column(String(10))  # ENTREGA | PAGAMENTO | REVISAO | APROVACAO | INSTALACAO
    descricao: Mapped[str] = mapped_column(Text)
    area_responsavel: Mapped[str] = mapped_column(String(40))
    executor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    prazo_original: Mapped[datetime | None] = mapped_column(DateTime)
    prazo_vigente: Mapped[datetime | None] = mapped_column(DateTime)
    baselinado: Mapped[bool] = mapped_column(Boolean, default=False)
    regra_cumprimento: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(12), default="PLANEJADO")
    # PLANEJADO | PENDENTE | BLOQUEADO | EM_EXECUCAO | CONCLUIDO | CANCELADO
    criticidade: Mapped[str] = mapped_column(String(7), default="MEDIA")  # BAIXA | MEDIA | ALTA | CRITICA
    evidencia: Mapped[str | None] = mapped_column(String(300))
    historico: Mapped[list] = mapped_column(JSON, default=list)
    criado_em: Mapped[datetime] = mapped_column(DateTime)
    versao: Mapped[int] = mapped_column(Integer, default=1)

    __mapper_args__ = {"version_id_col": versao}


class DependenciaCompromisso(Base):
    __tablename__ = "int_dependencias"
    __table_args__ = (UniqueConstraint("predecessor_id", "sucessor_id", name="uq_dependencia_par"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    predecessor_id: Mapped[int] = mapped_column(ForeignKey("int_compromissos.id"), index=True)
    sucessor_id: Mapped[int] = mapped_column(ForeignKey("int_compromissos.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(11), default="FS")  # FS | SS | FF | CONDICIONAL
    espera_minutos: Mapped[int] = mapped_column(Integer, default=0)
    condicao: Mapped[str | None] = mapped_column(String(200))
    bloqueante: Mapped[bool] = mapped_column(Boolean, default=True)
    escopo_item: Mapped[dict | None] = mapped_column(JSON)
    criado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime)


class VersaoGrafo(Base):
    """Snapshot imutável do grafo do dossiê a cada mudança (base das simulações)."""
    __tablename__ = "int_grafo_versoes"
    __table_args__ = (UniqueConstraint("dossie_id", "numero", name="uq_grafo_versao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dossie_id: Mapped[int] = mapped_column(ForeignKey("cml_dossies.id"), index=True)
    numero: Mapped[int] = mapped_column(Integer)
    compromissos: Mapped[list] = mapped_column(JSON, default=list)
    dependencias: Mapped[list] = mapped_column(JSON, default=list)
    estado_validacao: Mapped[str] = mapped_column(String(8), default="VALIDO")
    criado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime)


class SimulacaoImpacto(Base):
    __tablename__ = "int_simulacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[str] = mapped_column(String(36), unique=True)
    dossie_id: Mapped[int] = mapped_column(ForeignKey("cml_dossies.id"), index=True)
    versao_grafo: Mapped[int] = mapped_column(Integer)
    tipo_mudanca: Mapped[str] = mapped_column(String(10))  # PRODUTO | PRAZO | FORNECEDOR | PRECO | PAGAMENTO
    alteracoes: Mapped[list] = mapped_column(JSON, default=list)
    premissas: Mapped[list] = mapped_column(JSON, default=list)
    resultado: Mapped[dict] = mapped_column(JSON, default=dict)
    documentos_atingidos: Mapped[list] = mapped_column(JSON, default=list)
    restricoes: Mapped[list] = mapped_column(JSON, default=list)
    qualidade_dados: Mapped[str] = mapped_column(String(11), default="ALTA")  # ALTA | MEDIA | BAIXA | DESCONHECIDA
    revisao: Mapped[str] = mapped_column(String(10), default="SIMULADA")  # SIMULADA | REVISADA | DESCARTADA
    solicitacao_alteracao: Mapped[dict | None] = mapped_column(JSON)  # criada só por ação explícita
    criado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime)


class RiscoNegocio(Base):
    __tablename__ = "int_riscos"

    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[str] = mapped_column(String(36), unique=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    referencia: Mapped[dict] = mapped_column(JSON, default=dict)  # {dossie_id, compromisso_id}
    chave_deteccao: Mapped[str | None] = mapped_column(String(80), index=True)  # evita duplicar a detecção automática
    categoria: Mapped[str] = mapped_column(String(11))  # PRAZO | MARGEM | CAIXA | CREDITO | SUPRIMENTO | QUALIDADE
    sinais: Mapped[list] = mapped_column(JSON, default=list)
    severidade: Mapped[str] = mapped_column(String(7))
    probabilidade: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    fonte_probabilidade: Mapped[str | None] = mapped_column(String(200))
    impacto: Mapped[dict] = mapped_column(JSON, default=dict)
    confianca: Mapped[str] = mapped_column(String(11), default="MEDIA")  # ALTA | MEDIA | BAIXA | DESCONHECIDA
    detectado_em: Mapped[datetime] = mapped_column(DateTime)
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    acoes: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(9), default="ABERTO")  # ABERTO | MITIGANDO | ACEITO | ENCERRADO
    motivo_encerramento: Mapped[str | None] = mapped_column(Text)
    versao: Mapped[int] = mapped_column(Integer, default=1)

    __mapper_args__ = {"version_id_col": versao}


class PromessaEntrega(Base):
    __tablename__ = "int_promessas"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    item_venda: Mapped[dict] = mapped_column(JSON, default=dict)  # {formalizacao_id, item_id}
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    uf_entrega: Mapped[str | None] = mapped_column(String(2))
    com_instalacao: Mapped[bool] = mapped_column(Boolean, default=False)
    calculo: Mapped[dict] = mapped_column(JSON, default=dict)
    data_estimada: Mapped[date | None] = mapped_column(Date)
    faixa: Mapped[dict] = mapped_column(JSON, default=dict)
    alternativas: Mapped[list] = mapped_column(JSON, default=list)
    data_prometida: Mapped[date | None] = mapped_column(Date)
    aprovada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    versao_promessa: Mapped[int] = mapped_column(Integer, default=0)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime)
    criado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))


class RegraConfigurador(Base):
    __tablename__ = "int_regras_configurador"
    __table_args__ = (UniqueConstraint("coligada_id", "familia", "versao", name="uq_regra_config_versao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    familia: Mapped[str] = mapped_column(String(14))  # MODULO | REVESTIMENTO | PERSIANA | MOBILIARIO
    versao: Mapped[int] = mapped_column(Integer, default=1)
    marca_id: Mapped[int | None] = mapped_column(ForeignKey("cad_marcas.id"))
    modelos: Mapped[list] = mapped_column(JSON, default=list)  # [{produto_id, colecoes:[...]}]
    dimensoes: Mapped[dict] = mapped_column(JSON, default=dict)  # {largura:{min,max}, altura:{min,max}, unidade, tolerancia_mm}
    acabamentos: Mapped[dict] = mapped_column(JSON, default=dict)  # {colecao: [acabamentos]}
    acessorios: Mapped[list] = mapped_column(JSON, default=list)  # [{codigo, preco, custo, exige:[codigos]}]
    acionamentos: Mapped[list] = mapped_column(JSON, default=list)  # MANUAL | MOTOR_RF | MOTOR_WIFI
    preco_m2: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custo_m2: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    desperdicio_percentual: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    embalagem_m2: Mapped[Decimal | None] = mapped_column(Numeric(10, 4))  # arredonda a quantidade técnica
    estado: Mapped[str] = mapped_column(String(9), default="RASCUNHO")  # RASCUNHO | PUBLICADA | SUBSTITUIDA
    vigencia_inicio: Mapped[date | None] = mapped_column(Date)  # V10-COM-02: preço da regra só vale dentro da vigência
    vigencia_fim: Mapped[date | None] = mapped_column(Date)
    publicada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criada_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criada_em: Mapped[datetime] = mapped_column(DateTime)


class ConfiguracaoProduto(Base):
    __tablename__ = "int_configuracoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    regra_id: Mapped[int] = mapped_column(ForeignKey("int_regras_configurador.id"))
    produto_base_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    escolhas: Mapped[dict] = mapped_column(JSON, default=dict)
    validacao: Mapped[dict] = mapped_column(JSON, default=dict)
    quantidade_tecnica: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    memoria_calculo: Mapped[str | None] = mapped_column(Text)
    preco: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    custo: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    hash_snapshot: Mapped[str | None] = mapped_column(String(64))
    estado: Mapped[str] = mapped_column(String(8), default="RASCUNHO")  # RASCUNHO | FECHADA
    criada_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criada_em: Mapped[datetime] = mapped_column(DateTime)


class PassaporteProduto(Base):
    __tablename__ = "int_passaportes"

    id: Mapped[int] = mapped_column(primary_key=True)
    token: Mapped[str] = mapped_column(String(40), unique=True)  # vai no QR; sem dado pessoal
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    gtin: Mapped[str | None] = mapped_column(String(20))
    rastreio: Mapped[dict] = mapped_column(JSON, default=dict)  # {lote, serie}
    variante: Mapped[dict] = mapped_column(JSON, default=dict)
    documentos: Mapped[list] = mapped_column(JSON, default=list)  # [{tipo, titulo, url}]
    fornecedor_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    referencias_comerciais: Mapped[dict] = mapped_column(JSON, default=dict)  # {pedido, nf}
    servicos: Mapped[list] = mapped_column(JSON, default=list)  # instalação/entrega/OS
    garantia: Mapped[dict] = mapped_column(JSON, default=dict)  # {inicio, fim, politica}
    visibilidade: Mapped[dict] = mapped_column(JSON, default=dict)  # campo -> PUBLICO | CLIENTE | INTERNO
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime)


# claude-2 — V10 pacote C2 (COM-04, COM-06)
class PromessaVersao(Base):
    """Foto de cada versão da promessa (o recálculo não apaga a anterior)."""
    __tablename__ = "int_promessas_versoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    promessa_id: Mapped[int] = mapped_column(ForeignKey("int_promessas.id"), index=True)
    versao: Mapped[int] = mapped_column(Integer)
    data_estimada: Mapped[date | None] = mapped_column(Date)
    data_prometida: Mapped[date | None] = mapped_column(Date)
    calculo: Mapped[dict] = mapped_column(JSON, default=dict)
    motivo: Mapped[str] = mapped_column(String(200))
    criado_em: Mapped[datetime] = mapped_column(DateTime)


class ComunicadoPrazo(Base):
    """Aviso ao cliente de que o prazo prometido mudou, com origem, motivo e a ciência/concordância dele."""
    __tablename__ = "int_comunicados_prazo"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    promessa_id: Mapped[int] = mapped_column(ForeignKey("int_promessas.id"), index=True)
    versao_promessa: Mapped[int] = mapped_column(Integer)
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"), index=True)
    formalizacao_id: Mapped[int | None] = mapped_column(Integer, index=True)
    data_anterior: Mapped[date | None] = mapped_column(Date)
    data_nova: Mapped[date | None] = mapped_column(Date)
    origem: Mapped[str] = mapped_column(String(60))
    motivo: Mapped[str] = mapped_column(String(300))
    canais: Mapped[list] = mapped_column(JSON, default=list)  # PORTAL | EMAIL (simulado: sem envio real)
    estado: Mapped[str] = mapped_column(String(10), default="PENDENTE", index=True)  # PENDENTE | CIENTE | CONCORDOU | DISCORDOU
    ciencia_em: Mapped[datetime | None] = mapped_column(DateTime)
    ciencia_versao: Mapped[int | None] = mapped_column(Integer)
    ciencia_por: Mapped[str | None] = mapped_column(String(150))
    resposta: Mapped[str | None] = mapped_column(String(300))
    criado_em: Mapped[datetime] = mapped_column(DateTime)
