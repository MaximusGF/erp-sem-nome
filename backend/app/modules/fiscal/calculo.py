"""Motor de cálculo de tributos por item (funções puras, sem banco).

Regras implementadas:
- Alíquota interestadual de ICMS: 4% para importados (origens 1, 2, 3 e 8 — Res. Senado 13/2012);
  7% de S/SE (exceto ES) para N/NE/CO/ES; 12% nas demais (Res. Senado 22/1989).
- IPI integra a base do ICMS quando o destinatário é consumidor final (CF art. 155 §2º XI).
- ICMS-ST: BC = (valor + IPI + despesas - desconto) x (1 + MVA) x (1 - redução); ST = BC x alíq. interna - ICMS próprio.
  MVA ajustada nas operações interestaduais de remetente do regime normal (Conv. ICMS 142/2018).
- DIFAL para consumidor final não contribuinte (EC 87/2015, LC 190/2022), base única ou dupla conforme a UF.
  Não se aplica a remetente do Simples Nacional (ADI 5464).
- PIS/COFINS: cumulativo 0,65%/3% e não cumulativo 1,65%/7,6%, com exclusão do ICMS da base
  (RE 574.706 / Lei 14.592/2023, inclusive para créditos).
- Simples Nacional: CSOSN, sem destaque de ICMS (exceto 900), crédito do art. 23 LC 123 no CSOSN 101.
- IBS/CBS (LC 214/2025): alíquotas do ano e reduções por NCM vêm do contexto (`reforma.campos_contexto`);
  sem parâmetro, o ano-teste 2026 (CBS 0,9% e IBS 0,1%), informativo, só no regime normal.
"""
from dataclasses import dataclass, field
from decimal import Decimal

from app.common import ZERO, RegraNegocio, q

SUL_SUDESTE_EXCETO_ES = {"SP", "RJ", "MG", "PR", "SC", "RS"}
ORIGENS_IMPORTADAS = {1, 2, 3, 8}
CST_TRIBUTADOS = {"00", "10", "20", "70", "90"}
CST_COM_ST = {"10", "30", "70", "201", "202", "203"}
CST_COM_REDUCAO = {"20", "70"}
CSOSN_VALIDOS = {"101", "102", "103", "201", "202", "203", "300", "400", "500", "900"}
CST_ICMS_VALIDOS = {"00", "10", "20", "30", "40", "41", "50", "51", "60", "70", "90"}
CST_PIS_SAIDA = {"01", "02", "03", "04", "05", "06", "07", "08", "09", "49", "99"}
CST_PIS_ENTRADA = {"50", "51", "52", "53", "54", "55", "56", "60", "61", "62", "63", "64", "65", "66", "67",
                   "70", "71", "72", "73", "74", "75", "98", "99"}
CBS_2026, IBS_2026 = Decimal("0.9"), Decimal("0.1")

# CST que admitem ICMS desonerado com motivo (grupos ICMS40/41/50 da NF-e)
CST_DESONERAVEIS = {"40", "41", "50"}
# motDesICMS (tabela da NF-e). 7 = SUFRAMA, usado na Zona Franca de Manaus e Áreas de Livre Comércio.
MOTIVO_SUFRAMA = "7"
MOTIVOS_DESONERACAO = {"1", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "16", "17"}


def aliquota_interestadual(uf_origem: str, uf_destino: str, origem_produto: int) -> Decimal:
    if origem_produto in ORIGENS_IMPORTADAS:
        return Decimal(4)
    if uf_origem in SUL_SUDESTE_EXCETO_ES and uf_destino not in SUL_SUDESTE_EXCETO_ES:
        return Decimal(7)
    return Decimal(12)


def mva_ajustada(mva: Decimal, aliq_inter: Decimal, aliq_intra: Decimal) -> Decimal:
    """MVA ajustada = [(1 + MVA) x (1 - ALQ inter) / (1 - ALQ intra)] - 1, em percentual com 2 casas."""
    fator = (1 + mva / 100) * (1 - aliq_inter / 100) / (1 - aliq_intra / 100)
    return q((fator - 1) * 100, 2)


@dataclass
class Contexto:
    operacao: str               # ENTRADA | SAIDA
    uf_origem: str              # UF do emitente do documento
    uf_destino: str
    crt_filial: int             # CRT da nossa filial (1/2 Simples, 3 normal)
    regime_pis_cofins: str      # da filial: CUMULATIVO | NAO_CUMULATIVO
    contribuinte_ipi: bool      # filial industrial/equiparada
    dest_contribuinte: int      # indIEDest do parceiro destinatário (1, 2, 9)
    dest_consumidor_final: bool
    aliq_interna_origem: Decimal | None
    aliq_interna_destino: Decimal | None
    fcp_destino: Decimal = ZERO
    difal_base_dupla: bool = True
    calcula_ibs_cbs: bool = True
    dest_suframa: bool = False   # destinatário com inscrição SUFRAMA (ZFM / Área de Livre Comércio)
    aliq_cbs: Decimal = CBS_2026
    aliq_ibs: Decimal = IBS_2026  # UF + município
    reducoes_ibs_cbs: tuple = ()  # ((prefixo NCM, % redução), ...) do mais longo ao mais curto

    @property
    def interestadual(self) -> bool:
        return self.uf_origem != self.uf_destino


@dataclass
class Regra:
    cfop_interno: str
    cfop_interestadual: str
    cst_icms: str
    aliq_icms: Decimal | None = None
    red_bc_icms: Decimal = ZERO
    mva_st: Decimal = ZERO
    aliq_icms_st: Decimal | None = None
    red_bc_st: Decimal = ZERO
    ajusta_mva: bool = True
    cst_ipi: str | None = None
    aliq_ipi: Decimal = ZERO
    cst_pis: str | None = None
    aliq_pis: Decimal | None = None
    cst_cofins: str | None = None
    aliq_cofins: Decimal | None = None
    credita_icms: bool = True
    credita_pis_cofins: bool = True
    p_cred_sn: Decimal = ZERO
    # Desoneração do ICMS (ZFM/SUFRAMA — Conv. ICM 65/88 — e demais isenções com motivo)
    desonera_icms: bool = False
    motivo_desoneracao: str | None = None
    ncm: str | None = None  # NCM do produto (redução de IBS/CBS por classificação)


@dataclass
class Valores:
    produtos: Decimal
    desconto: Decimal = ZERO
    frete: Decimal = ZERO
    seguro: Decimal = ZERO
    outras: Decimal = ZERO


@dataclass
class Resultado:
    cfop: str
    cst_icms: str
    origem: int
    bc_icms: Decimal = ZERO
    aliq_icms: Decimal = ZERO
    red_bc_icms: Decimal = ZERO
    valor_icms: Decimal = ZERO
    credito_icms: Decimal = ZERO
    valor_icms_desonerado: Decimal = ZERO
    motivo_desoneracao: str | None = None
    mva_st: Decimal = ZERO
    bc_icms_st: Decimal = ZERO
    aliq_icms_st: Decimal = ZERO
    valor_icms_st: Decimal = ZERO
    cst_ipi: str | None = None
    bc_ipi: Decimal = ZERO
    aliq_ipi: Decimal = ZERO
    valor_ipi: Decimal = ZERO
    cst_pis: str | None = None
    bc_pis: Decimal = ZERO
    aliq_pis: Decimal = ZERO
    valor_pis: Decimal = ZERO
    cst_cofins: str | None = None
    bc_cofins: Decimal = ZERO
    aliq_cofins: Decimal = ZERO
    valor_cofins: Decimal = ZERO
    credito_pis_cofins: bool = False
    bc_difal: Decimal = ZERO
    aliq_interna_destino: Decimal = ZERO
    valor_difal: Decimal = ZERO
    valor_fcp_destino: Decimal = ZERO
    valor_cred_sn: Decimal = ZERO
    bc_ibs_cbs: Decimal = ZERO
    valor_cbs: Decimal = ZERO
    valor_ibs: Decimal = ZERO
    valor_total: Decimal = ZERO   # total do item na nota (com IPI e ST)
    avisos: list[str] = field(default_factory=list)


def validar_regra(r: Regra, crt: int | None = None) -> None:
    """Coerência entre CST/CSOSN, alíquotas e reduções. `crt` = regime exigido do emitente (saídas próprias)."""
    csosn = len(r.cst_icms) == 3
    if crt is not None and csosn != (crt in (1, 2)):
        raise RegraNegocio("Filial do Simples Nacional usa CSOSN; regime normal usa CST de 2 dígitos "
                           f"(regra com '{r.cst_icms}')")
    if csosn:
        if r.cst_icms not in CSOSN_VALIDOS:
            raise RegraNegocio(f"Emitente do Simples Nacional exige CSOSN; '{r.cst_icms}' não é CSOSN válido")
    else:
        if r.cst_icms not in CST_ICMS_VALIDOS:
            raise RegraNegocio(f"CST de ICMS '{r.cst_icms}' inválido para regime normal")
        if r.cst_icms in CST_COM_REDUCAO and not r.red_bc_icms:
            raise RegraNegocio(f"CST {r.cst_icms} exige percentual de redução da base de cálculo")
        if r.cst_icms not in CST_COM_REDUCAO | {"90"} and r.red_bc_icms:
            raise RegraNegocio(f"CST {r.cst_icms} não admite redução de base de cálculo")
    if r.cst_icms in CST_COM_ST and r.mva_st <= 0 and r.aliq_icms_st is None:
        raise RegraNegocio(f"CST/CSOSN {r.cst_icms} exige MVA da substituição tributária")
    for nome, v in (("redução BC ICMS", r.red_bc_icms), ("redução BC ST", r.red_bc_st)):
        if not ZERO <= v < 100:
            raise RegraNegocio(f"Percentual de {nome} deve estar entre 0 e 100")
    if r.desonera_icms:
        if csosn or r.cst_icms not in CST_DESONERAVEIS:
            raise RegraNegocio("ICMS desonerado exige CST 40 (isenta), 41 (não tributada) ou 50 (suspensão) "
                               f"no regime normal; a regra está com '{r.cst_icms}'")
        if r.motivo_desoneracao and r.motivo_desoneracao not in MOTIVOS_DESONERACAO:
            raise RegraNegocio(f"Motivo da desoneração '{r.motivo_desoneracao}' não é um motDesICMS válido")


def calcular(ctx: Contexto, regra: Regra, origem_produto: int, v: Valores) -> Resultado:
    # nas saídas o emitente é a filial; nas entradas de terceiros, o regime do fornecedor vem do CST/CSOSN da nota
    validar_regra(regra, ctx.crt_filial if ctx.operacao == "SAIDA" else None)
    simples = len(regra.cst_icms) == 3
    filial_simples = ctx.crt_filial in (1, 2)
    cfop = regra.cfop_interestadual if ctx.interestadual else regra.cfop_interno
    r = Resultado(cfop=cfop, cst_icms=regra.cst_icms, origem=origem_produto)
    base_op = q(v.produtos - v.desconto + v.frete + v.seguro + v.outras)
    if base_op < 0:
        raise RegraNegocio("Desconto maior que o valor do item")

    # IPI: destacado por estabelecimento industrial/equiparado; nas entradas, vem da nota do fornecedor
    if regra.cst_ipi in ("00", "49", "50", "99") and regra.aliq_ipi and (
            ctx.operacao == "ENTRADA" or ctx.contribuinte_ipi):
        r.cst_ipi, r.bc_ipi, r.aliq_ipi = regra.cst_ipi, base_op, regra.aliq_ipi
        r.valor_ipi = q(base_op * regra.aliq_ipi / 100)
    else:
        r.cst_ipi = regra.cst_ipi

    # ICMS próprio
    if regra.aliq_icms is not None:
        aliq = regra.aliq_icms
    elif ctx.interestadual:
        aliq = aliquota_interestadual(ctx.uf_origem, ctx.uf_destino, origem_produto)
    else:
        if ctx.aliq_interna_origem is None:
            raise RegraNegocio(f"Alíquota interna de ICMS não cadastrada para {ctx.uf_origem}")
        aliq = ctx.aliq_interna_origem
    bc_cheia = base_op + (r.valor_ipi if ctx.dest_consumidor_final else ZERO)
    bc_icms = q(bc_cheia * (1 - regra.red_bc_icms / 100))
    destaca = (regra.cst_icms in CST_TRIBUTADOS) if not simples else regra.cst_icms == "900"
    if destaca:
        r.bc_icms, r.aliq_icms, r.red_bc_icms = bc_icms, aliq, regra.red_bc_icms
        r.valor_icms = q(bc_icms * aliq / 100)
        if ctx.operacao == "ENTRADA" and regra.credita_icms and not filial_simples:
            r.credito_icms = r.valor_icms
    if simples and regra.cst_icms in ("101", "201") and regra.p_cred_sn:
        r.valor_cred_sn = q(base_op * regra.p_cred_sn / 100)

    # ICMS desonerado (ZFM/SUFRAMA, Conv. ICM 65/88): o imposto não é destacado, mas o valor que
    # deixou de ser cobrado vai na nota (vICMSDeson + motDesICMS). Conv. 65/88 exige que esse valor
    # seja abatido do preço — o abatimento é comercial e entra como desconto no item.
    if regra.desonera_icms and not destaca and regra.cst_icms in CST_DESONERAVEIS:
        r.valor_icms_desonerado = q(bc_icms * aliq / 100)
        r.motivo_desoneracao = regra.motivo_desoneracao or MOTIVO_SUFRAMA
        if r.motivo_desoneracao == MOTIVO_SUFRAMA and not ctx.dest_suframa:
            r.avisos.append("Desoneração por SUFRAMA sem inscrição SUFRAMA no destinatário: "
                            "confira o cadastro antes de transmitir")

    # ICMS-ST
    if regra.cst_icms in CST_COM_ST or (regra.cst_icms in ("90", "900") and regra.mva_st):
        aliq_st = regra.aliq_icms_st if regra.aliq_icms_st is not None else ctx.aliq_interna_destino
        if aliq_st is None:
            raise RegraNegocio(f"Alíquota interna de ICMS não cadastrada para {ctx.uf_destino} (ST)")
        mva = regra.mva_st
        if ctx.interestadual and not simples and regra.ajusta_mva and aliq < aliq_st:
            mva = mva_ajustada(mva, aliq, aliq_st)
        bc_st = q((base_op + r.valor_ipi) * (1 + mva / 100) * (1 - regra.red_bc_st / 100))
        icms_proprio = r.valor_icms if destaca else q(bc_icms * aliq / 100)
        r.mva_st, r.bc_icms_st, r.aliq_icms_st = mva, bc_st, aliq_st
        r.valor_icms_st = max(ZERO, q(bc_st * aliq_st / 100) - icms_proprio)

    # DIFAL — venda interestadual a consumidor final não contribuinte
    if (ctx.operacao == "SAIDA" and ctx.interestadual and ctx.dest_contribuinte == 9 and not simples
            and destaca and regra.cst_icms not in CST_COM_ST):
        intra = ctx.aliq_interna_destino
        if intra is None:
            raise RegraNegocio(f"Alíquota interna de ICMS não cadastrada para {ctx.uf_destino} (DIFAL)")
        if intra > aliq:
            if ctx.difal_base_dupla:
                bc_dest = q((r.bc_icms - r.valor_icms) / (1 - intra / 100))
                r.valor_difal = q(bc_dest * intra / 100 - r.valor_icms)
            else:
                bc_dest = r.bc_icms
                r.valor_difal = q(bc_dest * (intra - aliq) / 100)
            r.bc_difal, r.aliq_interna_destino = bc_dest, intra
            r.valor_fcp_destino = q(bc_dest * ctx.fcp_destino / 100)

    # PIS/COFINS
    base_pc = q(base_op - r.valor_icms)
    if ctx.operacao == "SAIDA":
        if filial_simples:
            r.cst_pis = r.cst_cofins = "49"
        else:
            r.cst_pis = regra.cst_pis or "01"
            r.cst_cofins = regra.cst_cofins or "01"
            if r.cst_pis in ("01", "02"):
                padrao_pis, padrao_cof = ((Decimal("1.65"), Decimal("7.6")) if ctx.regime_pis_cofins == "NAO_CUMULATIVO"
                                          else (Decimal("0.65"), Decimal("3")))
                r.aliq_pis = regra.aliq_pis if regra.aliq_pis is not None else padrao_pis
                r.aliq_cofins = regra.aliq_cofins if regra.aliq_cofins is not None else padrao_cof
                r.bc_pis = r.bc_cofins = base_pc
                r.valor_pis = q(base_pc * r.aliq_pis / 100)
                r.valor_cofins = q(base_pc * r.aliq_cofins / 100)
    else:
        if ctx.regime_pis_cofins == "NAO_CUMULATIVO" and regra.credita_pis_cofins and not filial_simples:
            r.cst_pis = r.cst_cofins = "50"
            r.aliq_pis, r.aliq_cofins = Decimal("1.65"), Decimal("7.6")
            r.bc_pis = r.bc_cofins = base_pc
            r.valor_pis = q(base_pc * r.aliq_pis / 100)
            r.valor_cofins = q(base_pc * r.aliq_cofins / 100)
            r.credito_pis_cofins = True
        else:
            r.cst_pis = r.cst_cofins = "70" if ctx.regime_pis_cofins == "NAO_CUMULATIVO" else "98"

    # IBS/CBS — alíquotas do ano, com a redução da classificação do NCM (informativo; não compõe o total da nota)
    if ctx.calcula_ibs_cbs and not filial_simples:
        reducao = next((red for prefixo, red in ctx.reducoes_ibs_cbs if (regra.ncm or "").startswith(prefixo)), ZERO)
        fator = (Decimal(100) - reducao) / 100
        r.bc_ibs_cbs = q(base_op - r.valor_icms - r.valor_pis - r.valor_cofins)
        r.valor_cbs = q(r.bc_ibs_cbs * ctx.aliq_cbs * fator / 100)
        r.valor_ibs = q(r.bc_ibs_cbs * ctx.aliq_ibs * fator / 100)

    r.valor_total = q(base_op + r.valor_ipi + r.valor_icms_st)
    return r
