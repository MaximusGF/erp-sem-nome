"""claude-2 — Tabelas oficiais e regras aprovadas trazidas do emissor de NF-e do Grupo (projeto-nfe): CEST do
Convênio 142/2018, cClassTrib do IT 2025.002, texto oficial das rejeições, modelo da regra TRIB-AM-5405 v3, empate
entre regras e a conferência da rejeição 696."""
from decimal import Decimal as D

from app.modules.fiscal import calculo as fc
from app.modules.fiscal import referencias as ref
from test_modulos_empresa import _entrada, _nota


def test_cest_do_convenio_142():
    assert ref.conferir_cest("10.080.00", "70099100") is None  # espelho
    assert "não existe" in ref.conferir_cest("9999999", "70099100")
    assert "7009" in ref.conferir_cest("1008000", "94036000")  # CEST de espelho em móvel
    assert ref.conferir_cest(None, "70099100") is None
    assert any(s["cest"] == "10.080.00" for s in ref.cest_sugeridos("70099100"))
    assert ref.cest_sugeridos("33061000")  # capítulo 33 (porta a porta) também é sugerido


def test_cclasstrib_e_texto_oficial_das_rejeicoes():
    assert ref.conferir_cclass("000", "000001") is None
    assert "não vale" in ref.conferir_cclass("000", "999999")
    assert "Duplicidade" in ref.texto_oficial("539")
    from app.modules.fiscal.rejeicoes_causa import classificar
    assert classificar("539")["texto_oficial"] == ref.texto_oficial("539")


def test_regra_5405_v3_cst_60_e_pis_cofins_08_sem_imposto():
    from app.modules.fiscal.models import RegraFiscal
    from app.modules.fiscal.service import regra_calculo
    padroes = dict(red_bc_icms=D(0), mva_st=D(0), red_bc_st=D(0), aliq_ipi=D(0), ajusta_mva=True, credita_icms=True,
                   credita_pis_cofins=True, p_cred_sn=D(0))  # o banco preencheria ao gravar
    regra = regra_calculo(RegraFiscal(**{**padroes, **ref.MODELOS["TRIB-AM-5405"]["regra"]}))
    ctx = fc.Contexto(operacao="SAIDA", uf_origem="AM", uf_destino="AM", crt_filial=3, regime_pis_cofins="CUMULATIVO",
                      contribuinte_ipi=False, dest_contribuinte=1, dest_consumidor_final=False,
                      aliq_interna_origem=D(20), aliq_interna_destino=D(20))
    r = fc.calcular(ctx, regra, 0, fc.Valores(D(1000)))
    assert r.cst_icms == "60" and r.valor_icms == 0  # ICMS já cobrado por substituição tributária
    assert r.cst_pis == "08" and r.cst_cofins == "08" and r.valor_pis == 0 and r.valor_cofins == 0


def test_modelo_cria_a_regra_em_rascunho_sem_mudar_as_notas(client):
    modelos = client.get("/api/fiscal/regras/modelos").json()
    assert modelos[0]["codigo"] == "TRIB-AM-5405" and modelos[0]["versao"] == "3"
    r = client.post("/api/fiscal/regras/modelos/TRIB-AM-5405")
    assert r.status_code == 201 and r.json()["estado"] == "RASCUNHO", r.text
    esc = client.get(f"/api/fiscal/regras/{r.json()['id']}/escopo").json()
    assert esc["estado"] == "RASCUNHO" and esc["uf_origem"] == "AM" and esc["codigo"] == "TRIB-AM-5405-V3"
    assert client.post("/api/fiscal/regras/modelos/NAO-EXISTE").status_code == 404
    _entrada(client)
    assert _nota(client).status_code == 201  # em rascunho a regra não vale: nada muda nas notas


def test_duas_regras_iguais_param_a_nota(client):
    _entrada(client)
    base = {"descricao": "Venda A", "operacao": "SAIDA", "cfop_interno": "5102", "cfop_interestadual": "6102",
            "cst_icms": "00", "aliq_icms": 18, "prioridade": 99}
    assert client.post("/api/fiscal/regras", json=base).status_code == 201
    assert client.post("/api/fiscal/regras", json={**base, "descricao": "Venda B"}).status_code == 201
    r = _nota(client)
    assert r.status_code == 422 and "Duas regras fiscais" in r.text and "Venda A" in r.text and "Venda B" in r.text


def test_nao_contribuinte_de_outro_estado_precisa_ser_consumidor_final(client):
    from app.database import SessionLocal
    from app.modules.cadastros.models import Parceiro
    _entrada(client)
    with SessionLocal() as db:
        p = db.query(Parceiro).filter(Parceiro.nome == "Construtora Alfa Ltda").one()
        p.uf, p.contribuinte_icms, p.consumidor_final = "BA", 9, False
        p.inscricao_estadual = None
        db.commit()
    r = _nota(client)
    assert r.status_code == 422 and "696" in r.text, r.text
