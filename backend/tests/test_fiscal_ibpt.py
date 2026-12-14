"""claude-2 — Tributos aproximados (Lei 12.741/2012) pela API do IBPT, sem carregar CSV (11/12/2026).

A consulta à API é simulada (o contrato é o do NFePHP/sped-ibpt e do ACBr): guarda por NCM/UF/versão com a vigência,
não consulta de novo enquanto vale, usa a versão anterior por alguns dias se a API cair, e a NF-e a consumidor final
sai com vTotTrib por item, no total e o texto da lei — passando no esquema oficial."""
from datetime import date, timedelta
from decimal import Decimal

from app.config import settings
from app.database import SessionLocal
from app.modules.fiscal import esquema, ibpt
from app.modules.movimentos.models import Movimento

HOJE = date.today()


def _resposta(codigo="94036000", versao="26.2.D", fim=None, nacional="13.45", importado="20.10", estadual="18.00"):
    fim = fim or HOJE + timedelta(days=20)
    return {"Codigo": codigo, "UF": "AM", "EX": 0, "Descricao": "Móveis de madeira", "Nacional": nacional,
            "Estadual": estadual, "Importado": importado, "Municipal": "0", "Tipo": "0",
            "VigenciaInicio": f"{HOJE - timedelta(days=30):%d/%m/%Y}", "VigenciaFim": f"{fim:%d/%m/%Y}",
            "Chave": "A1B2C3", "Versao": versao, "Fonte": "IBPT/empresometro.com.br"}


def _ligar(monkeypatch, respostas):
    monkeypatch.setattr(settings, "ibpt_token", "token-de-teste", raising=False)
    monkeypatch.setattr(settings, "ibpt_cnpj", "11222333000181", raising=False)
    chamadas = []

    def falso(tipo, codigo, uf, ex, timeout):
        chamadas.append((tipo, codigo, uf, ex))
        r = respostas(codigo) if callable(respostas) else respostas
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(ibpt, "_buscar", falso)
    return chamadas


def test_consulta_guarda_por_vigencia_e_nao_repete(client, monkeypatch):
    chamadas = _ligar(monkeypatch, lambda c: _resposta(codigo=c))
    with SessionLocal() as db:
        a = ibpt.vigente(db, "9403.60.00", "am")
        assert a.nacional == Decimal("13.4500") and a.versao == "26.2.D" and a.vigencia_fim == HOJE + timedelta(days=20)
        assert ibpt.vigente(db, "94036000", "AM").id == a.id and len(chamadas) == 1  # guardada: não consulta de novo
        v = ibpt.valores_item(a, Decimal("1000.00"), "0")
        assert (v["federal"], v["estadual"], v["total"]) == (Decimal("134.50"), Decimal("180.00"), Decimal("314.50"))
        assert ibpt.valores_item(a, Decimal("1000.00"), "1")["federal"] == Decimal("201.00")  # importado
        assert "Fonte: IBPT A1B2C3 26.2.D" in ibpt.texto_nota(v) and "Municipal" not in ibpt.texto_nota(v)
        db.rollback()


def test_api_fora_do_ar_usa_a_versao_anterior_por_alguns_dias_e_nunca_trava(client, monkeypatch):
    _ligar(monkeypatch, _resposta(fim=HOJE - timedelta(days=3), versao="26.1.A"))
    with SessionLocal() as db:
        assert ibpt.vigente(db, "94036000", "AM").versao == "26.1.A"  # vencida há 3 dias: ainda serve
        _ligar(monkeypatch, RuntimeError("timeout"))
        assert ibpt.vigente(db, "94036000", "AM").versao == "26.1.A"
        assert ibpt.vigente(db, "99999999", "AM") is None  # nunca vista e API fora: sem valor, sem exceção
        _ligar(monkeypatch, None)  # Codigo vazio = NCM fora da tabela
        assert ibpt.vigente(db, "11111111", "AM") is None
        db.rollback()


def test_sem_token_nao_consulta_e_a_rotina_explica_o_que_falta(client, monkeypatch):
    monkeypatch.setattr(settings, "ibpt_token", "", raising=False)
    with SessionLocal() as db:
        assert ibpt.vigente(db, "94036000", "AM") is None
        assert "sem token" in ibpt.rotina(db)
    s = client.get("/api/fiscal/ibpt").json()
    assert s["configurado"] is False and "deolhonoimposto" in s["como_configurar"]


def test_rotina_busca_os_ncms_dos_produtos_ativos(client, monkeypatch):
    chamadas = _ligar(monkeypatch, lambda c: _resposta(codigo=c))
    r = client.post("/api/fiscal/ibpt/atualizar").json()
    assert r["configurado"] and r["tabelas"] and r["ncms_sem_aliquota"] == 0, r
    n = len(chamadas)
    assert n >= 1
    client.post("/api/fiscal/ibpt/atualizar")
    assert len(chamadas) == n  # tudo vigente: a segunda rodada não consulta nada


def test_nfe_a_consumidor_final_sai_com_vtottrib_e_passa_no_esquema(client, monkeypatch):
    from app.modules.cadastros.models import Parceiro
    from tests.test_nfe import _emitir_nf, _subir_certificado
    _ligar(monkeypatch, lambda c: _resposta(codigo=c))
    with SessionLocal() as db:
        p = db.query(Parceiro).filter(Parceiro.nome == "Construtora Alfa Ltda").one()
        p.consumidor_final = True
        db.commit()
    _subir_certificado(client)
    nf = _emitir_nf(client)
    r = client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir")
    assert r.status_code == 200 and r.json()["status_nfe"] == "AUTORIZADA", r.text
    with SessionLocal() as db:
        xml = db.get(Movimento, nf["id"]).xml_autorizado
    assert "<imposto><vTotTrib>" in xml and xml.count("<vTotTrib>") == 2 and "Lei 12.741/2012" in xml
    assert esquema.erros(xml) == []
