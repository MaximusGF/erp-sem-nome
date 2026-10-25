"""Contratos de entrada da governança: bases legais, operadores, retenção, RIPD, auditoria e terceiros."""
from datetime import date
from typing import Literal

from pydantic import Field

from .schemas import AcaoIn, Entrada

BASES_LEGAIS = ("CONSENTIMENTO", "OBRIGACAO_LEGAL", "POLITICAS_PUBLICAS", "ESTUDOS_PESQUISA", "EXECUCAO_CONTRATO",
                "EXERCICIO_DIREITOS", "PROTECAO_VIDA", "TUTELA_SAUDE", "LEGITIMO_INTERESSE", "PROTECAO_CREDITO",
                "PREVENCAO_FRAUDE")
MECANISMOS = ("", "PAIS_ADEQUADO", "CLAUSULAS_PADRAO", "CLAUSULAS_ESPECIFICAS", "NORMAS_CORPORATIVAS",
              "SELOS_CERTIFICADOS", "COOPERACAO_JURIDICA", "CONSENTIMENTO_ESPECIFICO", "AUTORIZACAO_ANPD")
BaseLegalT = Literal["CONSENTIMENTO", "OBRIGACAO_LEGAL", "POLITICAS_PUBLICAS", "ESTUDOS_PESQUISA", "EXECUCAO_CONTRATO",
                     "EXERCICIO_DIREITOS", "PROTECAO_VIDA", "TUTELA_SAUDE", "LEGITIMO_INTERESSE", "PROTECAO_CREDITO",
                     "PREVENCAO_FRAUDE"]
MecanismoT = Literal["", "PAIS_ADEQUADO", "CLAUSULAS_PADRAO", "CLAUSULAS_ESPECIFICAS", "NORMAS_CORPORATIVAS",
                     "SELOS_CERTIFICADOS", "COOPERACAO_JURIDICA", "CONSENTIMENTO_ESPECIFICO", "AUTORIZACAO_ANPD"]


# ---- 0409 bases legais -------------------------------------------------------------------------------

class CampoBase(Entrada):
    campo: str = Field(min_length=2, max_length=100)
    finalidade: str = Field(min_length=3, max_length=255)
    condicao: str = Field(default="", max_length=255)


class BaseLegalIn(Entrada):
    tratamento_id: int = Field(gt=0)
    processo: str = Field(min_length=3, max_length=180)
    finalidade_especifica: str = Field(min_length=5, max_length=4000)
    base_legal: BaseLegalT
    dados_sensiveis: bool = False
    necessidade_dados: str = Field(min_length=5, max_length=4000)
    avaliacao_legitimo_interesse: str = Field(default="", max_length=8000)
    transferencia_internacional: bool = False
    paises: str = Field(default="", max_length=255)
    mecanismo_transferencia: MecanismoT = ""
    responsavel_validacao_id: int | None = Field(default=None, gt=0)
    prazo_retencao: str = Field(min_length=3, max_length=255)
    campos: list[CampoBase] = Field(default_factory=list, max_length=200)


class BaseLegalEdicao(BaseLegalIn):
    versao: int = Field(ge=1)


# ---- 0410 operadores ---------------------------------------------------------------------------------

class Suboperador(Entrada):
    nome: str = Field(min_length=2, max_length=180)
    pais: str = Field(min_length=2, max_length=60)
    servico: str = Field(min_length=2, max_length=255)
    autorizado: bool = False


class TratamentoOperador(Entrada):
    tratamento_id: int = Field(gt=0)
    finalidade: str = Field(min_length=3, max_length=255)
    dados: str = Field(min_length=2, max_length=255)
    acesso: str = Field(min_length=2, max_length=255)
    retencao: str = Field(min_length=2, max_length=255)


class OperadorIn(Entrada):
    prestador: str = Field(min_length=3, max_length=180)
    cnpj: str = Field(min_length=11, max_length=18)
    parceiro_id: int | None = Field(default=None, gt=0)
    tratamento_contratado: str = Field(min_length=5, max_length=4000)
    categoria_dados: str = Field(min_length=3, max_length=4000)
    contrato_dpa: str = Field(default="", max_length=255)
    documento_id: int | None = Field(default=None, gt=0)
    dpa_vigencia_fim: date | None = None
    local_armazenamento: str = Field(min_length=2, max_length=255)
    pais: str = Field(default="Brasil", min_length=2, max_length=60)
    transferencia_internacional: bool = False
    mecanismo_transferencia: MecanismoT = ""
    suboperadores: list[Suboperador] = Field(default_factory=list, max_length=100)
    medidas_seguranca: str = Field(default="", max_length=4000)
    tratamentos: list[TratamentoOperador] = Field(default_factory=list, max_length=100)
    data_revisao: date | None = None


class OperadorEdicao(OperadorIn):
    versao: int = Field(ge=1)


# ---- 0412 retenção e anonimização ----------------------------------------------------------------------

class RegraRetencaoIn(Entrada):
    nome: str = Field(min_length=3, max_length=120)
    tratamento_id: int | None = Field(default=None, gt=0)
    entidade: Literal["PARCEIRO", "FUNCIONARIO"]
    classificacao_dado: str = Field(min_length=3, max_length=120)
    base_guarda: str = Field(min_length=5, max_length=255)
    prazo_meses: int = Field(ge=1, le=1200)
    evento_inicio: Literal["INATIVACAO", "DESLIGAMENTO"]
    acao_expirado: Literal["ANONIMIZAR", "REVISAR"] = "ANONIMIZAR"
    anonimizacao_tecnica: Literal["PSEUDONIMIZACAO_IRREVERSIVEL", "SUPRESSAO", "GENERALIZACAO"] = \
        "PSEUDONIMIZACAO_IRREVERSIVEL"
    campos: list[str] = Field(default_factory=list, max_length=20)
    exclusao_permitida: bool = False


class RegraRetencaoEdicao(RegraRetencaoIn):
    versao: int = Field(ge=1)


class ExecucaoIn(Entrada):
    versao: int = Field(ge=1)
    simulacao_id: int = Field(gt=0)
    confirmacao: str = Field(min_length=1, max_length=20)
    motivo: str = Field(min_length=5, max_length=4000)


# ---- 0413 RIPD -----------------------------------------------------------------------------------------

class RiscoIn(Entrada):
    risco: str = Field(min_length=3, max_length=500)
    probabilidade: int = Field(ge=1, le=5)
    impacto: int = Field(ge=1, le=5)
    medida: str = Field(default="", max_length=2000)
    prazo: date | None = None
    evidencia: str = Field(default="", max_length=500)
    probabilidade_residual: int | None = Field(default=None, ge=1, le=5)
    impacto_residual: int | None = Field(default=None, ge=1, le=5)


class RipdIn(Entrada):
    tratamento_id: int = Field(gt=0)
    processo: str = Field(min_length=3, max_length=180)
    dados_tratados: str = Field(min_length=3, max_length=4000)
    necessidade: str = Field(min_length=5, max_length=4000)
    riscos: list[RiscoIn] = Field(default_factory=list, max_length=100)
    mitigacao: str = Field(default="", max_length=8000)
    responsavel_id: int | None = Field(default=None, gt=0)
    encarregado_id: int | None = Field(default=None, gt=0)


class RipdEdicao(RipdIn):
    versao: int = Field(ge=1)


# ---- 0414 auditoria de compliance ------------------------------------------------------------------------

class TesteIn(Entrada):
    controle: str = Field(min_length=3, max_length=255)
    procedimento: str = Field(min_length=5, max_length=2000)


class AuditoriaIn(Entrada):
    codigo: str = Field(min_length=2, max_length=30)
    titulo: str = Field(min_length=3, max_length=180)
    normativo: Literal["LGPD", "ANTICORRUPCAO", "ISO27001", "INTERNO"]
    escopo: str = Field(min_length=5, max_length=4000)
    responsavel_id: int | None = Field(default=None, gt=0)
    data_inicio: date
    data_fim: date | None = None
    testes: list[TesteIn] = Field(default_factory=list, max_length=200)


class AuditoriaEdicao(AuditoriaIn):
    versao: int = Field(ge=1)


class ResultadoTesteIn(Entrada):
    versao: int = Field(ge=1)
    resultado: Literal["EFETIVO", "DEFICIENTE", "NAO_APLICAVEL"]
    data_teste: date
    achado: str = Field(default="", max_length=4000)
    evidencia: str = Field(default="", max_length=500)
    plano_remediacao: str = Field(default="", max_length=4000)
    prazo: date | None = None


class ConclusaoIn(AcaoIn):
    pass


# ---- 0415 due diligence de terceiros ---------------------------------------------------------------------

class ListaRestricao(Entrada):
    lista: Literal["CEIS", "CNEP", "CEPIM", "OFAC", "ONU", "OUTRA"]
    consultada_em: date
    resultado: Literal["NADA_CONSTA", "CONSTA"]
    fonte: str = Field(min_length=3, max_length=255)


class Avaliacao(Entrada):
    criterio: str = Field(min_length=3, max_length=255)
    resultado: Literal["ADEQUADO", "ATENCAO", "INADEQUADO"]
    fonte: str = Field(min_length=2, max_length=255)
    data: date


class DueDiligenceIn(Entrada):
    terceiro: str = Field(min_length=3, max_length=180)
    cnpj_cpf: str = Field(min_length=11, max_length=18)
    parceiro_id: int | None = Field(default=None, gt=0)
    tipo_relacao: Literal["FORNECEDOR", "PRESTADOR", "REPRESENTANTE", "DISTRIBUIDOR", "CONSULTOR",
                          "PARCEIRO_COMERCIAL"]
    beneficiario_final: str = Field(min_length=3, max_length=4000)
    declaracoes: dict[str, bool | None] = Field(default_factory=dict)
    listas_restricao: list[ListaRestricao] = Field(default_factory=list, max_length=30)
    avaliacoes: list[Avaliacao] = Field(default_factory=list, max_length=100)


class DueDiligenceEdicao(DueDiligenceIn):
    versao: int = Field(ge=1)


class CienciaIn(Entrada):
    versao: int = Field(ge=1)
    nome: str = Field(min_length=3, max_length=180)
    evidencia: str = Field(min_length=3, max_length=500)


class DecisaoTerceiroIn(AcaoIn):
    ressalvas: str = Field(default="", max_length=4000)
