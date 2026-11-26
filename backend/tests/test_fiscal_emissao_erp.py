"""claude-2 — Emissão de NF-e dentro do ERP (decisão de 25/11/2026: o Fiscal é um módulo que funciona sozinho e entra
no fluxo quando os outros estão ligados). Ajustes vindos da comparação com o emissor que a empresa já usa."""
from datetime import datetime, timezone
from decimal import Decimal as D
from xml.etree import ElementTree as ET

import pytest

from app.modules.fiscal import calculo as fc
from app.modules.fiscal import fuso
from test_modulos_empresa import M, _desligar, _entrada, _filial, _nota


def test_hora_no_fuso_do_emitente():
    utc = datetime(2026, 11, 25, 18, 0, tzinfo=timezone.utc)
    assert fuso.iso("AM", utc) == "2026-11-25T14:00:00-04:00"  # Manaus
    assert fuso.iso("SP", utc) == "2026-11-25T15:00:00-03:00"
    assert fuso.iso("AC", utc) == "2026-11-25T13:00:00-05:00"


def test_base_do_ibs_cbs_tira_difal_e_fcp_do_destino():
    ctx = fc.Contexto(operacao="SAIDA", uf_origem="SP", uf_destino="BA", crt_filial=3, regime_pis_cofins="CUMULATIVO",
                      contribuinte_ipi=False, dest_contribuinte=9, dest_consumidor_final=True,
                      aliq_interna_origem=D(18), aliq_interna_destino=D("20.5"), fcp_destino=D(2))
    r = fc.calcular(ctx, fc.Regra("5102", "6108", "00"), 0, fc.Valores(D(1000)))
    assert r.valor_difal > 0 and r.valor_fcp_destino > 0
    assert r.bc_ibs_cbs == D(1000) - r.valor_icms - r.valor_difal - r.valor_fcp_destino - r.valor_pis - r.valor_cofins
    # PIS/COFINS sem o ICMS destacado na base (IN RFB 2.121/2022, art. 26, XII — também no cumulativo)
    assert r.bc_pis == D(1000) - r.valor_icms


def test_responsavel_tecnico_no_xml(monkeypatch):
    from app.common import RegraNegocio
    from app.config import settings
    from app.modules.fiscal import nfe
    inf = ET.Element("infNFe")
    monkeypatch.setattr(settings, "fiscal_sefaz_modo", "SIMULADO")
    for k in ("cnpj", "contato", "email", "fone"):
        monkeypatch.setattr(settings, f"fiscal_resp_tec_{k}", "")
    nfe._resp_tec(inf)
    assert inf.find(f"{{{nfe.NS}}}infRespTec") is None  # simulado sem configuração: segue sem a tag
    monkeypatch.setattr(settings, "fiscal_sefaz_modo", "REAL")
    with pytest.raises(RegraNegocio, match="(?i)responsável técnico"):
        nfe._resp_tec(inf)
    monkeypatch.setattr(settings, "fiscal_resp_tec_cnpj", "11222333000181")
    monkeypatch.setattr(settings, "fiscal_resp_tec_contato", "Equipe ERP")
    monkeypatch.setattr(settings, "fiscal_resp_tec_email", "erp@exemplo.com.br")
    monkeypatch.setattr(settings, "fiscal_resp_tec_fone", "92999990000")
    nfe._resp_tec(inf)
    rt = inf.find(f"{{{nfe.NS}}}infRespTec")
    assert [c.tag.split("}")[1] for c in rt] == ["CNPJ", "xContato", "email", "fone"]
    # sem CNPJ/telefone configurados: os da empresa emitente (o sistema é do próprio Grupo)
    from types import SimpleNamespace
    monkeypatch.setattr(settings, "fiscal_resp_tec_cnpj", "")
    monkeypatch.setattr(settings, "fiscal_resp_tec_fone", "")
    inf2 = ET.Element("infNFe")
    nfe._resp_tec(inf2, SimpleNamespace(cnpj="44555666000177", telefone="(92) 3000-1234"))
    rt = inf2.find(f"{{{nfe.NS}}}infRespTec")
    assert rt.find(f"{{{nfe.NS}}}CNPJ").text == "44555666000177" and rt.find(f"{{{nfe.NS}}}fone").text == "9230001234"
    with pytest.raises(RegraNegocio, match="telefone"):
        nfe._resp_tec(ET.Element("infNFe"), SimpleNamespace(cnpj="44555666000177", telefone=None))


def test_fiscal_sozinho_emite_a_nota_sem_o_comercial(client):
    f = _filial(client)
    _entrada(client)
    _desligar(client, f, "COMERCIAL")
    r = client.get(f"{M}/recursos").json()
    assert r["compartilhados"]["MOV_VENDA"] == ["COMERCIAL", "FISCAL"]
    nf = _nota(client).json()  # só com o Fiscal ligado a nota de venda continua sendo emitida
    c = client.post(f"/api/movimentos/{nf['id']}/concluir")
    assert c.status_code == 200 and c.json()["status_nfe"] == "GERADA", c.text
    filial = next(x for x in client.get("/api/filiais").json() if x["id"] == f)
    xml = client.get(f"/api/movimentos/{nf['id']}").json().get("xml_nfe") or ""
    if xml:
        assert fuso.iso(filial["uf"])[-6:] in xml  # dhEmi no fuso da UF da filial
    _desligar(client, f, "FISCAL")  # sem Comercial e sem Fiscal: nota de venda não é gravada
    sem = _nota(client)
    assert sem.status_code == 403 and "não está em uso" in sem.text


def test_substituicao_tributaria_exige_cest(client, monkeypatch):
    from app.database import SessionLocal
    from app.modules.cadastros.models import Produto
    from app.modules.movimentos import service as mov
    original = mov.calculo.calcular

    def com_st(*a, **kw):
        r = original(*a, **kw)
        r.cst_icms = "60"  # como na regra TRIB-AM-5405 (ICMS cobrado anteriormente por ST)
        return r
    monkeypatch.setattr(mov.calculo, "calcular", com_st)
    with SessionLocal() as db:
        p = db.query(Produto).filter(Produto.codigo == "1001").one()
        p.cest = None
        db.commit()
    _entrada(client)
    r = _nota(client)
    assert r.status_code == 422 and "CEST" in r.text and "1001" in r.text
    with SessionLocal() as db:
        prod = db.query(Produto).filter(Produto.codigo == "1001").one()
        ncm_original = prod.ncm
        prod.cest = "1008000"  # 10.080.00 = espelhos (NCM 7009) no Convênio 142/2018
        db.commit()
    errado = _nota(client)  # CEST que não combina com o NCM do produto: a SEFAZ rejeitaria
    assert errado.status_code == 422 and "10.080.00" in errado.text, errado.text
    with SessionLocal() as db:
        db.query(Produto).filter(Produto.codigo == "1001").one().ncm = "70099100"
        db.commit()
    assert _nota(client).status_code == 201
    with SessionLocal() as db:
        db.query(Produto).filter(Produto.codigo == "1001").one().ncm = ncm_original
        db.commit()
