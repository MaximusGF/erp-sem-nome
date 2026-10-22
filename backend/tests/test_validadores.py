from datetime import date
from decimal import Decimal as D

import pytest

from app.common import (
    RegraNegocio, cfop_valido, chave_nfe_valida, cnpj_valido, cpf_valido, dividir, gtin_valido, ie_valida, pascoa,
    pis_valido, ratear,
)
from app.modules.fiscal import calculo as fc
from app.modules.fiscal.nfe import montar_chave
from app.modules.folha import calculo as rh


def test_documentos():
    assert cpf_valido("529.982.247-25") and not cpf_valido("529.982.247-26") and not cpf_valido("111.111.111-11")
    assert cnpj_valido("11.222.333/0001-81") and not cnpj_valido("11.222.333/0001-82")
    assert cnpj_valido("12.ABC.345/01DE-35")  # exemplo oficial da Receita (CNPJ alfanumérico)
    assert pis_valido("120.52235.67-3") and not pis_valido("120.52235.67-4")
    assert gtin_valido("7891000315507") and not gtin_valido("7891000315508") and gtin_valido("SEM GTIN")


def test_inscricao_estadual():
    assert ie_valida("110.042.490.114", "SP") and not ie_valida("110.042.490.115", "SP")
    assert ie_valida("123.45678-50", "PR") and not ie_valida("123.45678-51", "PR")
    assert ie_valida("251.040.852", "SC") and ie_valida("06000001-5", "CE")
    assert ie_valida("ISENTO", "RJ") and not ie_valida("123", "MG")


def test_cfop_e_chave():
    assert cfop_valido("5102", "SAIDA", False) and not cfop_valido("5102", "ENTRADA")
    assert not cfop_valido("5102", "SAIDA", True) and cfop_valido("6102", "SAIDA", True)
    assert not cfop_valido("4102")
    chave = montar_chave("SP", date(2026, 10, 1), "11222333000181", "55", "1", 123, codigo_numerico="12345678")
    assert len(chave) == 44 and chave.startswith("352610") and chave_nfe_valida(chave)
    assert not chave_nfe_valida(chave[:-1] + str((int(chave[-1]) + 1) % 10))


def test_calendario_e_rateio():
    assert pascoa(2026) == date(2026, 4, 5)
    assert dividir(D("100.00"), 3) == [D("33.33"), D("33.33"), D("33.34")]
    assert sum(ratear(D("10.00"), [D(1), D(1), D(1)])) == D("10.00")


def _ctx(**kw):
    base = dict(operacao="SAIDA", uf_origem="SP", uf_destino="SP", crt_filial=3, regime_pis_cofins="NAO_CUMULATIVO",
                contribuinte_ipi=False, dest_contribuinte=1, dest_consumidor_final=False,
                aliq_interna_origem=D(18), aliq_interna_destino=D(18))
    base.update(kw)
    return fc.Contexto(**base)


def test_aliquota_interestadual():
    assert fc.aliquota_interestadual("SP", "BA", 0) == 7
    assert fc.aliquota_interestadual("SP", "ES", 0) == 7
    assert fc.aliquota_interestadual("SP", "RJ", 0) == 12
    assert fc.aliquota_interestadual("BA", "SP", 0) == 12
    assert fc.aliquota_interestadual("SP", "BA", 1) == 4


def test_icms_pis_cofins_interno():
    r = fc.calcular(_ctx(), fc.Regra("5102", "6102", "00"), 0, fc.Valores(D(1000), desconto=D(100), frete=D(50)))
    assert r.bc_icms == 950 and r.valor_icms == D("171.00")
    # PIS/COFINS não cumulativos com exclusão do ICMS da base
    assert r.bc_pis == D("779.00") and r.valor_pis == D("12.85") and r.valor_cofins == D("59.20")
    assert r.valor_cbs == D("6.36") and r.valor_total == 950


def test_icms_st_com_mva_ajustada():
    ctx = _ctx(uf_destino="BA", aliq_interna_destino=D("20.5"))
    r = fc.calcular(ctx, fc.Regra("5403", "6403", "10", mva_st=D(40)), 0, fc.Valores(D(1000)))
    assert r.aliq_icms == 7 and r.valor_icms == 70
    assert r.mva_st == fc.mva_ajustada(D(40), D(7), D("20.5")) == D("63.77")
    assert r.bc_icms_st == D("1637.70") and r.valor_icms_st == D("265.73")
    assert r.valor_total == D("1265.73")


def test_difal_base_dupla_e_unica():
    ctx = _ctx(uf_destino="MG", dest_contribuinte=9, dest_consumidor_final=True, aliq_interna_destino=D(18),
               fcp_destino=D(2))
    r = fc.calcular(ctx, fc.Regra("5102", "6102", "00"), 0, fc.Valores(D(1000)))
    assert r.aliq_icms == 12 and r.valor_icms == 120
    assert r.bc_difal == D("1073.17") and r.valor_difal == D("73.17") and r.valor_fcp_destino == D("21.46")
    r2 = fc.calcular(_ctx(uf_destino="MG", dest_contribuinte=9, dest_consumidor_final=True,
                          aliq_interna_destino=D(18), difal_base_dupla=False),
                     fc.Regra("5102", "6102", "00"), 0, fc.Valores(D(1000)))
    assert r2.valor_difal == 60


def test_simples_nacional():
    r = fc.calcular(_ctx(crt_filial=1, regime_pis_cofins="CUMULATIVO"), fc.Regra("5102", "6102", "102"), 0,
                    fc.Valores(D(500)))
    assert r.valor_icms == 0 and r.cst_pis == "49" and r.valor_pis == 0 and r.valor_cbs == 0
    with pytest.raises(RegraNegocio):
        fc.calcular(_ctx(crt_filial=1), fc.Regra("5102", "6102", "00"), 0, fc.Valores(D(500)))
    with pytest.raises(RegraNegocio):
        fc.validar_regra(fc.Regra("5102", "6102", "20"))  # CST 20 sem redução


PIR = rh.ParametrosIR(D("189.59"), D("607.20"), D(5000), D(7350), D("312.89"), D("978.62"), D("0.133145"), D(10))
FAIXAS_INSS = [(D("1621.00"), D("7.5")), (D("2902.84"), D(9)), (D("4354.27"), D(12)), (D("8475.55"), D(14))]
FAIXAS_IR = [rh.FaixaIRRF(D("2428.80"), D(0), D(0)), rh.FaixaIRRF(D("2826.65"), D("7.5"), D("182.16")),
             rh.FaixaIRRF(D("3751.05"), D(15), D("394.16")), rh.FaixaIRRF(D("4664.68"), D("22.5"), D("675.49")),
             rh.FaixaIRRF(None, D("27.5"), D("908.73"))]


def test_inss_2026():
    assert rh.inss_progressivo(D(3000), FAIXAS_INSS) == D("248.60")
    assert rh.inss_progressivo(D(10000), FAIXAS_INSS) == D("988.09")  # teto
    assert rh.inss_progressivo(D(1621), FAIXAS_INSS) == D("121.58")


def test_irrf_2026_com_reducao_lei_15270():
    ate_5mil = rh.irrf(D(4000), D("368.60"), 0, FAIXAS_IR, PIR)
    assert ate_5mil.simplificado and ate_5mil.imposto_tabela == D("114.76") and ate_5mil.irrf == 0
    faixa_reducao = rh.irrf(D(6000), D("641.51"), 0, FAIXAS_IR, PIR)
    assert faixa_reducao.imposto_tabela == D("564.85") and faixa_reducao.reducao == D("179.75")
    assert faixa_reducao.irrf == D("385.10")
    acima = rh.irrf(D(10000), D("988.09"), 0, FAIXAS_IR, PIR)
    assert acima.reducao == 0 and acima.irrf == D("1569.55")
    com_dep = rh.irrf(D(10000), D("988.09"), 2, FAIXAS_IR, PIR)
    assert com_dep.irrf == D("1465.27")


def test_regras_trabalhistas():
    assert rh.dias_ferias_direito(5) == 30 and rh.dias_ferias_direito(6) == 24 and rh.dias_ferias_direito(33) == 0
    assert rh.aviso_previo_dias(date(2020, 1, 10), date(2026, 1, 9)) == 45
    assert rh.aviso_previo_dias(date(2000, 1, 1), date(2026, 1, 1)) == 90
    assert rh.avos_13(date(2026, 3, 17), 2026, date(2026, 12, 31)) == 10  # 15 dias em março -> conta
    assert rh.avos_13(date(2026, 3, 18), 2026, date(2026, 12, 31)) == 9   # 14 dias em março -> não conta
    assert rh.avos_ferias(date(2026, 1, 10), date(2026, 7, 24)) == 7
    assert rh.dias_comerciais_trabalhados(date(2026, 2, 15), 2026, 2) == 16
    assert rh.dias_comerciais_trabalhados(date(2020, 1, 1), 2026, 2) == 30
