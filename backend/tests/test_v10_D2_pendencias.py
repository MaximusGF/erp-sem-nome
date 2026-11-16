"""Fechamento interno D2: documentos privados, SST e calibração integrada."""
from datetime import time, timedelta

import pytest

from app.common import RegraNegocio
from app.database import SessionLocal
from tests.test_folha_apoio import HOJE, funcionario, usuario


def test_informe_publicado_aparece_so_para_o_colaborador(client):
    from test_v10_D_dossie import _vincular
    carlos, hc = _vincular(client, "0001", "INFCARLOS")
    _, ha = _vincular(client, "0002", "INFANA")
    conteudo = b"%PDF-1.4 informe de rendimentos de teste"
    r = client.post(f"/api/folha/dossie/{carlos['id']}/documentos",
                    files={"arquivo": ("informe-2025.pdf", conteudo, "application/pdf")},
                    data={"categoria": "INFORME_RENDIMENTOS", "descricao": "Ano-calendário 2025"})
    assert r.status_code == 201, r.text
    did = r.json()["id"]
    assert [d["id"] for d in client.get("/api/folha/portal/documentos", headers=hc).json()["informes_rendimentos"]] == [did]
    assert client.get("/api/folha/portal/documentos", headers=ha).json()["informes_rendimentos"] == []
    assert client.get(f"/api/folha/dossie-documentos/{did}/arquivo", headers=hc).content == conteudo
    assert client.get(f"/api/folha/dossie-documentos/{did}/arquivo", headers=ha).status_code == 404


def test_producao_exige_identidade_e_aso_do_operador(client):
    from tests.test_producao import _engenharia, _ordem, _apontar, _entrada, _local
    from tests.test_v10_D2_sst import _aso
    eng = _engenharia(client)
    for produto in (eng["c1"], eng["c2"]):
        _entrada(client, produto, _local(client), 100, 10)
    op = _ordem(client, eng)
    f = funcionario(client, "0001")
    r = client.post("/api/folha/sst/requisitos", json={"escopo": "CENTRO", "chave": str(eng["centro"]["id"]),
                                                     "exige_aso": True})
    assert r.status_code == 201, r.text
    assert _apontar(client, op, op["operacoes"][0], 1).status_code == 422
    bloqueado = _apontar(client, op, op["operacoes"][0], 1, funcionario_id=f["id"])
    assert bloqueado.status_code == 422 and "ASO" in bloqueado.text
    _aso(client, f)
    liberado = _apontar(client, op, op["operacoes"][0], 1, funcionario_id=f["id"])
    assert liberado.status_code == 201, liberado.text


def test_medicao_exige_sst_do_conferente(client):
    from app.modules.engenharia.visitas import verificar_vaga, MEDICAO
    from tests.test_v10_D2_sst import _aso
    me = client.get("/api/auth/me").json()
    coligada = me["coligada"]["id"]
    from tests.test_engenharia import _usuario
    uid, _ = _usuario(client, "confsst@teste.local", "CONFERENTE")
    f = funcionario(client, "0001")
    assert client.post("/api/folha/sst/requisitos", json={
        "escopo": "PAPEL", "chave": "CONFERENTE_MEDICAO", "exige_aso": True}).status_code == 201
    with SessionLocal() as db, pytest.raises(RegraNegocio, match="identificado"):
        verificar_vaga(db, coligada, HOJE + timedelta(days=1), time(9), MEDICAO, uid)
    assert client.post("/api/folha/identidades", json={"funcionario_id": f["id"], "usuario_id": uid,
        "motivo": "Conferente de medição de teste"}).status_code == 201
    with SessionLocal() as db, pytest.raises(RegraNegocio, match="ASO"):
        verificar_vaga(db, coligada, HOJE + timedelta(days=1), time(9), MEDICAO, uid)
    _aso(client, f)
    with SessionLocal() as db:
        verificar_vaga(db, coligada, HOJE + timedelta(days=1), time(9), MEDICAO, uid)


def test_nove_caixas_e_impedimento_por_parentesco(client):
    from tests.test_v10_D2_calibracao import _ciclo_ate_avaliado
    c, p, _, hc, hg = _ciclo_ate_avaliado(client)
    _, comite = usuario(client, "COMITEPOT", {"RH_CALIBRACAO": ["consultar", "calibrar"]})
    base = f"/api/desenvolvimento/desempenho/participacoes/{p['id']}"
    corpo = {"nota": 4.2, "potencial": 3, "justificativa": "Evidências do ciclo demonstram potencial para maior responsabilidade"}
    assert client.post(base + "/calibrar", json=corpo, headers=comite).status_code == 200
    painel = client.get(f"/api/desenvolvimento/desempenho/ciclos/{c['id']}/calibracao", headers=comite).json()
    assert len(painel["nove_caixas"]) == 9 and painel["sem_potencial"] == 0
    assert next(x for x in painel["nove_caixas"] if x["potencial"] == 3 and x["desempenho"] == 3)["quantidade"] == 1
    assert client.get(f"/api/desenvolvimento/desempenho/ciclos/{c['id']}/calibracao", headers=hc).status_code == 403
    assert client.post(base + "/impedimento", json={"motivo": "Parentesco com o colaborador avaliado"}, headers=comite).status_code == 200
    assert client.post(base + "/calibrar", json=corpo, headers=comite).status_code == 422
    assert client.post(base + "/calibracao/concluir", headers=comite).status_code == 422
    assert client.post(base + "/impedimento", json={"motivo": "Parentesco declarado pelo gestor"}, headers=hg).status_code == 200
    bloqueado = client.post(base + "/avaliar", json={"versao": p["versao"], "notas": [
        {"codigo": "RES", "nota": 3}, {"codigo": "COL", "nota": 5}]}, headers=hg)
    assert bloqueado.status_code == 422 and "impedido" in bloqueado.text
