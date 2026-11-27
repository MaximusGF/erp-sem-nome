"""V10 pacote D2 — elegibilidade SST antes de agendar/despachar/alocar (AUT-065, V10-PES-05): ASO e NR vigentes,
exceção só pelo SST, e a resposta de gestão nunca expõe o laudo."""
from datetime import timedelta

from app.database import SessionLocal
from app.modules.folha.rh_models import ResultadoTreinamento, Treinamento
from app.modules.servicos.models import Tecnico
from tests.test_folha_apoio import HOJE, funcionario, usuario
from tests.test_servicos import API, _cliente, _dia_util, _servico, _tecnico

S = "/api/folha/sst"


def _os_agendavel(client, codigo):
    s = _servico(client, codigo=codigo, garantia_dias=0)
    tec = _tecnico(client)
    carlos = funcionario(client, "0001")
    with SessionLocal() as db:
        db.get(Tecnico, tec["id"]).funcionario_id = carlos["id"]
        db.commit()
    os_ = client.post(f"{API}/ordens", json={"cliente_id": _cliente(client), "servico_id": s["id"],
                                             "descricao_escopo": "Instalação em altura",
                                             "atividades": [{"tarefa": "Instalar", "servico_id": s["id"],
                                                             "horas_previstas": 2}]}).json()
    dia = _dia_util(client, tec["id"])
    corpo = {"tecnico_id": tec["id"], "inicio": f"{dia}T09:00:00", "fim": f"{dia}T11:00:00"}
    return s, carlos, os_, corpo


def _aso(client, f, dias_atras=10, resultado="APTO"):
    r = client.post(f"{S}/exames", json={
        "funcionario_id": f["id"], "tipo_exame": "PERIODICO", "numero_aso": f"ASO{dias_atras}",
        "data_exame": str(HOJE - timedelta(days=dias_atras)), "medico_nome": "Dra. Helena Souza",
        "medico_crm": "123456/SP", "resultado": resultado, "epi_entregue": "Cinto e capacete"})
    assert r.status_code in (200, 201), r.text


def test_tecnico_sem_aso_ou_nr35_nao_e_agendado_e_o_sst_libera_a_excecao(client):
    s, carlos, os_, corpo = _os_agendavel(client, "ALT-01")
    r = client.post(f"{S}/requisitos", json={"escopo": "SERVICO", "chave": str(s["id"]), "norma": "NR-35",
                                             "exige_aso": True, "descricao": "trabalho em altura"})
    assert r.status_code == 201, r.text
    r = client.post(f"{API}/ordens/{os_['id']}/agendar", json=corpo)
    assert r.status_code == 422 and "ASO" in r.text and "NR-35" in r.text
    _aso(client, carlos)
    r = client.post(f"{API}/ordens/{os_['id']}/agendar", json=corpo)
    assert r.status_code == 422 and "NR-35" in r.text and "ASO" not in r.text
    # o gestor vê só apto/inapto e o motivo curto, nunca o laudo
    e = client.get(f"{S}/elegibilidade", params={"funcionario_id": carlos["id"], "escopo": "SERVICO",
                                                  "chave": s["id"]}).json()
    assert e["apto"] is False and set(e) == {"apto", "motivos", "liberado_por_excecao"}
    assert "APTO" not in str(e["motivos"]) and "Helena" not in str(e)
    # exceção: quem não é SST não libera; o SST libera por prazo curto
    lib = {"funcionario_id": carlos["id"], "escopo": "SERVICO", "chave": str(s["id"]),
           "motivo": "Curso NR-35 agendado para a próxima semana, acompanhado por supervisor",
           "valido_ate": str(HOJE + timedelta(days=7))}
    _, cab_rh = usuario(client, "SEMSST", {"RH_ELEGIBILIDADE": ["consultar"]})
    assert client.post(f"{S}/liberacoes", json=lib, headers=cab_rh).status_code == 403
    assert client.post(f"{S}/liberacoes", json={**lib, "valido_ate": str(HOJE + timedelta(days=90))}).status_code == 422
    _, cab_sst = usuario(client, "SSTLIB", {"RH_SST_LIBERACAO": ["consultar", "liberar"], "RH_FUNCIONARIOS": ["consultar"]})
    r = client.post(f"{S}/liberacoes", json=lib, headers=cab_sst)
    assert r.status_code == 201, r.text
    assert client.post(f"{API}/ordens/{os_['id']}/agendar", json=corpo).status_code == 200
    # revogada, a próxima checagem volta a recusar
    assert client.post(f"{S}/liberacoes/{r.json()['id']}/revogar", headers=cab_sst).status_code == 200
    assert client.get(f"{S}/elegibilidade", params={"funcionario_id": carlos["id"], "escopo": "SERVICO",
                                                     "chave": s["id"]}).json()["apto"] is False


def test_treinamento_vigente_e_aso_atual_deixam_apto_e_aso_vencido_nao(client):
    s, carlos, os_, corpo = _os_agendavel(client, "ALT-02")
    client.post(f"{S}/requisitos", json={"escopo": "SERVICO", "chave": str(s["id"]), "norma": "NR-35"})
    _aso(client, carlos, dias_atras=10)
    with SessionLocal() as db:  # ASO vencido ontem
        from app.modules.folha.rh_models import ExameOcupacional
        for ex in db.query(ExameOcupacional).all():
            ex.validade = HOJE - timedelta(days=1)
        db.commit()
    with SessionLocal() as db:
        t = Treinamento(filial_id=carlos["filial_id"], curso="NR-35 Altura", norma="NR-35",
                        data_inicio=HOJE - timedelta(days=30), data_fim=HOJE - timedelta(days=29), carga_horaria=8,
                        validade_meses=24, status="CONCLUIDO")
        db.add(t)
        db.flush()
        db.add(ResultadoTreinamento(treinamento_id=t.id, funcionario_id=carlos["id"], frequencia=100, nota=9,
                                    resultado="APROVADO", certificado_validade=HOJE + timedelta(days=700)))
        db.commit()
    e = client.get(f"{S}/elegibilidade", params={"funcionario_id": carlos["id"], "escopo": "SERVICO",
                                                  "chave": s["id"]}).json()
    assert e["apto"] is False and any("ASO" in m for m in e["motivos"]) and not any("NR-35" in m for m in e["motivos"])
    _aso(client, carlos, dias_atras=2)
    e = client.get(f"{S}/elegibilidade", params={"funcionario_id": carlos["id"], "escopo": "SERVICO",
                                                  "chave": s["id"]}).json()
    assert e["apto"] is True and e["motivos"] == []
    assert client.post(f"{API}/ordens/{os_['id']}/agendar", json=corpo).status_code == 200


def test_requisito_invalido_e_sem_requisito_continua_apto(client):
    assert client.post(f"{S}/requisitos", json={"escopo": "PLANETA", "chave": "X"}).status_code == 422
    assert client.post(f"{S}/requisitos", json={"escopo": "PAPEL", "chave": "X", "exige_aso": False}).status_code == 422
    carlos = funcionario(client, "0001")
    e = client.get(f"{S}/elegibilidade", params={"funcionario_id": carlos["id"], "escopo": "CATEGORIA",
                                                  "chave": "QUALQUER"}).json()
    assert e["apto"] is True
