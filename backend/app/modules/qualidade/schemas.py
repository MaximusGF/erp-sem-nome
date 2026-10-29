"""Entradas da API de qualidade (Pydantic). Tamanho e domínio validados aqui; regras de negócio no serviço."""
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

Severidade = Literal["BAIXA", "MEDIA", "ALTA", "CRITICA"]


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=300)


# ---- ERP-0258 plano de controle ----------------------------------------------------------------------------

class ParametroPlanoIn(BaseModel):
    variavel: str = Field(min_length=1, max_length=80)
    unidade: str = Field(min_length=1, max_length=10)
    nominal: Decimal | None = None
    limite_inferior: Decimal | None = None
    limite_superior: Decimal | None = None


class PlanoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=3, max_length=120)
    tipo: Literal["RECEBIMENTO", "PROCESSO", "FINAL", "ESTOQUE"]
    produto_id: int | None = None
    processo_origem: str | None = Field(None, max_length=80)
    norma_aplicavel: str | None = Field(None, max_length=80)
    etapa_inspecao: str = Field(min_length=1, max_length=60)
    caracteristica: str = Field(min_length=1, max_length=120)
    metodo_ensaio: Literal["VISUAL", "DIMENSIONAL", "FUNCIONAL", "LABORATORIAL", "DESTRUTIVO"]
    tamanho_amostra: int = Field(ge=1, le=100000)
    criterio_aceite: str = Field(min_length=3, max_length=200)
    frequencia: Literal["POR_LOTE", "POR_PECA", "TURNO", "DIARIA", "SEMANAL", "MENSAL"]
    parametros: list[ParametroPlanoIn] = Field(default_factory=list, max_length=100)


# ---- ERP-0260 inspeção em estoque / processo / final -------------------------------------------------------

class InspecaoIn(BaseModel):
    tipo: Literal["ESTOQUE", "PROCESSO", "FINAL"] = "ESTOQUE"
    plano_id: int | None = None
    produto_id: int
    local_id: int | None = None
    localizacao: str | None = Field(None, max_length=60)
    lote_id: int | None = None
    ordem_ref: str | None = Field(None, max_length=60)
    etapa: str | None = Field(None, max_length=60)
    motivo: Literal["ROTINA", "PERIODICA", "VALIDADE", "SUSPEITA", "RECLAMACAO", "AUDITORIA", "DEVOLUCAO"]
    plano_amostragem: str | None = Field(None, max_length=120)
    tamanho_amostra: int | None = Field(None, ge=1, le=100000)
    instrumento_id: int | None = None
    inspetor_id: int | None = None
    bloquear_lote: bool = True


class AmostraIn(BaseModel):
    codigo_amostra: str = Field(min_length=1, max_length=30)
    parametro: str | None = Field(None, max_length=80)
    medida: Decimal | None = None
    observacao: str | None = Field(None, max_length=200)
    status: Literal["CONFORME", "NAO_CONFORME"] | None = None


class AmostrasIn(BaseModel):
    amostras: list[AmostraIn] = Field(min_length=1, max_length=1000)


class ConcluirInspecaoIn(BaseModel):
    resultado: str | None = Field(None, max_length=500)
    severidade: Severidade = "MEDIA"


# ---- ERP-0261 não conformidade ------------------------------------------------------------------------------

class EvidenciaIn(BaseModel):
    arquivo: str = Field(min_length=3, max_length=300)
    tipo: Literal["FOTO", "LAUDO", "DOCUMENTO", "VIDEO", "OUTRO"]
    coletado_em: date
    descricao: str | None = Field(None, max_length=200)


class NaoConformidadeIn(BaseModel):
    origem: Literal["RECEBIMENTO", "ESTOQUE", "PROCESSO", "PRODUTO_FINAL", "CLIENTE", "AUDITORIA", "FORNECEDOR",
                    "INTERNA"]
    data: date | None = None
    descricao: str = Field(min_length=1, max_length=1000)
    severidade: Severidade
    produto_id: int | None = None
    lote_id: int | None = None
    servico_afetado: str | None = Field(None, max_length=120)
    quantidade: Decimal = Field(Decimal(0), ge=0)
    responsavel_id: int
    fornecedor_id: int | None = None
    cliente_id: int | None = None
    bloqueio_estoque: bool = False
    causa_provavel: str | None = Field(None, max_length=500)
    custo: Decimal = Field(Decimal(0), ge=0)
    evidencias: list[EvidenciaIn] = Field(default_factory=list, max_length=50)


class AnaliseNcIn(BaseModel):
    causa_provavel: str = Field(min_length=1, max_length=500)


class EncerrarNcIn(BaseModel):
    disposicao: Literal["USO_COMO_ESTA", "RETRABALHO", "SUCATA", "DEVOLUCAO", "REJEICAO"]
    custo: Decimal | None = Field(None, ge=0)


class NcDaInspecaoIn(BaseModel):
    severidade: Severidade = "MEDIA"
    descricao: str | None = Field(None, max_length=1000)
    responsavel_id: int | None = None
    custo: Decimal = Field(Decimal(0), ge=0)


# ---- ERP-0262 quarentena e liberação ------------------------------------------------------------------------

class ItemRetidoIn(BaseModel):
    lote_id: int
    quantidade: Decimal = Field(gt=0)


class QuarentenaIn(BaseModel):
    local_quarentena: str = Field(min_length=1, max_length=60)
    motivo: str = Field(min_length=3, max_length=300)
    quantidade_bloqueada: Decimal | None = Field(None, ge=0)
    liberacao_permitida: str | None = Field(None, max_length=300)
    laudo: str | None = Field(None, max_length=300)
    documento_qualidade: str = Field(min_length=1, max_length=120)
    itens: list[ItemRetidoIn] = Field(default_factory=list, max_length=200)


class DestinoIn(BaseModel):
    item_id: int
    destino: Literal["LIBERAR", "RETRABALHAR", "DEVOLVER", "SUCATEAR"]


class DecisaoQuarentenaIn(BaseModel):
    itens: list[DestinoIn] = Field(min_length=1, max_length=200)
    laudo: str | None = Field(None, max_length=300)
    observacao: str | None = Field(None, max_length=500)


# ---- ERP-0263 CAPA ------------------------------------------------------------------------------------------

class AcaoCapaIn(BaseModel):
    descricao: str = Field(min_length=3, max_length=300)
    responsavel_id: int
    prazo: date
    evidencia: str | None = Field(None, max_length=300)


class CapaIn(BaseModel):
    tipo: Literal["CORRETIVA", "PREVENTIVA"]
    nao_conformidade_id: int | None = None
    titulo: str = Field(min_length=3, max_length=200)
    causa_raiz: str = Field(min_length=1, max_length=1000)
    metodo_analise: Literal["CINCO_PORQUES", "ISHIKAWA", "PDCA", "A3", "OITO_D", "FMEA"]
    acao_imediata: str = Field(min_length=1, max_length=500)
    acao_corretiva: str = Field(min_length=1, max_length=1000)
    dono_id: int
    data_limite: date
    criterio_eficacia: str = Field(min_length=1, max_length=500)
    acoes: list[AcaoCapaIn] = Field(default_factory=list, max_length=100)


class ConcluirAcaoIn(BaseModel):
    evidencia: str = Field(min_length=1, max_length=300)


class VerificacaoIn(BaseModel):
    eficaz: bool
    verificacao: str = Field(min_length=1, max_length=500)
    nova_acao: AcaoCapaIn | None = None


# ---- ERP-0264 auditoria interna -----------------------------------------------------------------------------

class AchadoIn(BaseModel):
    requisito: str = Field(min_length=1, max_length=120)
    descricao: str = Field(min_length=3, max_length=500)
    evidencia: str = Field(min_length=1, max_length=300)
    gravidade: Literal["OBSERVACAO", "MELHORIA", "NC_MENOR", "NC_MAIOR"]


class AuditoriaIn(BaseModel):
    programa_auditoria: str = Field(min_length=1, max_length=80)
    norma_criterio: str = Field(min_length=1, max_length=120)
    processo: str = Field(min_length=1, max_length=80)
    auditor: str = Field(min_length=1, max_length=120)
    auditado: str = Field(min_length=1, max_length=120)
    data_prevista: date
    escopo: str = Field(min_length=3, max_length=500)
    achados: list[AchadoIn] = Field(default_factory=list, max_length=200)


class ConcluirAuditoriaIn(BaseModel):
    achados_resumo: str = Field(min_length=1, max_length=1000)
    plano_tratamento: str | None = Field(None, max_length=1000)


# ---- ERP-0265 homologação de fornecedor ---------------------------------------------------------------------

class CriterioHomologacaoIn(BaseModel):
    criterio: str = Field(min_length=1, max_length=80)
    peso: Decimal = Field(gt=0, le=100)
    nota: Decimal = Field(ge=0, le=10)
    evidencia: str | None = Field(None, max_length=300)


class HomologacaoIn(BaseModel):
    fornecedor_id: int
    categoria: Literal["MATERIA_PRIMA", "MATERIAL", "SERVICO", "EMBALAGEM", "LOGISTICA", "EQUIPAMENTO"]
    avaliacao_capacidade: str | None = Field(None, max_length=500)
    questionario: str | None = Field(None, max_length=1000)
    certificacao: str | None = Field(None, max_length=120)
    certificacao_validade: date | None = None
    criticidade: Literal["BAIXA", "MEDIA", "ALTA"]
    documentos_legais: str | None = Field(None, max_length=500)
    criterios: list[CriterioHomologacaoIn] = Field(min_length=1, max_length=50)


class AvaliarHomologacaoIn(BaseModel):
    justificativa: str | None = Field(None, max_length=500)


# ---- ERP-0266 calibração ------------------------------------------------------------------------------------

class InstrumentoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=3, max_length=120)
    tipo: str | None = Field(None, max_length=40)
    fabricante: str | None = Field(None, max_length=60)
    numero_serie: str | None = Field(None, max_length=40)
    faixa: str | None = Field(None, max_length=60)
    tolerancia: Decimal = Field(gt=0)
    periodicidade_meses: int = Field(12, ge=1, le=120)
    localizacao: str | None = Field(None, max_length=60)
    ativo: bool = True


class BloqueioInstrumentoIn(BaseModel):
    bloquear: bool
    motivo: str | None = Field(None, max_length=300)


class PontoIn(BaseModel):
    grandeza: str = Field(min_length=1, max_length=60)
    valor_padrao: Decimal = Field(ge=0)
    valor_medido: Decimal = Field(ge=0)


class CalibracaoIn(BaseModel):
    instrumento_id: int
    tipo_calibracao: Literal["INTERNA", "EXTERNA", "VERIFICACAO"]
    laboratorio: str = Field(min_length=2, max_length=120)
    acreditacao: str | None = Field(None, max_length=40)
    data_execucao: date
    proxima_validade: date | None = None
    incerteza: Decimal | None = Field(None, ge=0)
    certificado: str | None = Field(None, max_length=300)
    pontos: list[PontoIn] = Field(min_length=1, max_length=100)


# ---- ERP-0267 reclamação ------------------------------------------------------------------------------------

class EvidenciaReclamacaoIn(BaseModel):
    tipo: Literal["FOTO", "DOCUMENTO", "TESTE"]
    referencia: str = Field(min_length=3, max_length=300)
    descricao: str | None = Field(None, max_length=200)


class ReclamacaoIn(BaseModel):
    cliente_id: int
    produto_id: int
    nota_venda: str = Field(min_length=1, max_length=20)
    lote_id: int | None = None
    serie: str | None = Field(None, max_length=60)
    data_abertura: date | None = None
    descricao_falha: str = Field(min_length=1, max_length=1000)
    severidade: Severidade
    evidencias: list[EvidenciaReclamacaoIn] = Field(default_factory=list, max_length=50)


class AnaliseReclamacaoIn(BaseModel):
    procedente: bool
    analise: str = Field(min_length=1, max_length=1000)
    custo: Decimal | None = Field(None, ge=0)


class RespostaReclamacaoIn(BaseModel):
    tratativa: Literal["REPARO", "TROCA", "DEVOLUCAO", "CREDITO", "IMPROCEDENTE"]
    tratativa_descricao: str = Field(min_length=1, max_length=500)
    custo: Decimal | None = Field(None, ge=0)


class AceiteIn(BaseModel):
    aceite: bool
    observacao: str | None = Field(None, max_length=300)


# ---- ERP-0268 indicadores -----------------------------------------------------------------------------------

class IndicadorIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    indicador: str = Field(min_length=3, max_length=120)
    processo: str = Field(min_length=1, max_length=80)
    metrica: Literal["NC_REGISTRADAS", "CUSTO_NAO_QUALIDADE", "TAXA_REJEICAO_RECEBIMENTO", "RECLAMACOES",
                     "CAPA_NO_PRAZO", "CALIBRACOES_VENCIDAS", "MANUAL"]
    unidade: str = Field(min_length=1, max_length=10)
    sentido: Literal["MAIOR_MELHOR", "MENOR_MELHOR"]
    meta: Decimal = Field(ge=0)
    ativo: bool = True


class ApurarIn(BaseModel):
    competencia: date
    valor: Decimal | None = Field(None, ge=0)


class PlanoMelhoriaIn(BaseModel):
    plano_melhoria: str = Field(min_length=1, max_length=2000)
    abrir_capa: bool = False
