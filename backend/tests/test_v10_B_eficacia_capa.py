"""V10 pacote B — AUT-081: a verificação de eficácia da CAPA é agendada e cobrada."""
from datetime import date, timedelta

from app.database import SessionLocal
from test_qualidade_tratamento import HOJE, Q, _nc, _ok, _segundo
from test_qualidade import _eu


def _capa(client, nc_id, dono_id):
    corpo = {"tipo": "CORRETIVA", "titulo": "Controle de umidade do depósito",
             "causa_raiz": "Umidade acima do limite", "metodo_analise": "ISHIKAWA", "acao_imediata": "Desumidificador",
             "acao_corretiva": "Controle diário", "dono_id": dono_id, "data_limite": str(HOJE + timedelta(days=60)),
             "criterio_eficacia": "Zero empenamento", "acoes": [
                 {"descricao": "Instalar desumidificador", "responsavel_id": dono_id, "prazo": str(HOJE + timedelta(days=5))}]}
    if nc_id:
        _ok(client.post(f"{Q}/nao-conformidades/{nc_id}/analisar", json={"causa_provavel": "Umidade do depósito acima do limite"}))
        corpo["nao_conformidade_id"] = nc_id
    capa = _ok(client.post(f"{Q}/capas", json=corpo), 201)
    _ok(client.post(f"{Q}/capas/{capa['id']}/executar"))
    acao = _ok(client.get(f"{Q}/capas/{capa['id']}"))["acoes"][0]
    return _ok(client.post(f"{Q}/capas/{capa['id']}/acoes/{acao['id']}/concluir", json={"evidencia": "Equipamento instalado"}))


def test_capa_grave_agenda_verificacao_para_14_dias(client):
    dono, _ = _segundo(client)
    c = _capa(client, _nc(client, "ALTA")["id"], dono)
    assert c["status"] == "EM_VERIFICACAO" and c["data_verificacao_prevista"] == str(HOJE + timedelta(days=14))


def test_capa_leve_agenda_para_o_dia_seguinte(client):
    dono, _ = _segundo(client)
    c = _capa(client, _nc(client, "BAIXA")["id"], dono)
    assert c["data_verificacao_prevista"] == str(HOJE + timedelta(days=1))


def test_atraso_gera_uma_cobranca_por_dia_e_nao_cobra_antes_do_prazo(client):
    from app.modules.qualidade.eficacia_v10 import cobrar_eficacia_vencida, verificadores
    from app.modules.qualidade.models import Capa
    dono, _ = _segundo(client)
    c = _capa(client, _nc(client, "ALTA")["id"], dono)
    with SessionLocal() as db:
        assert cobrar_eficacia_vencida(db).startswith("0 CAPA")  # ainda no período de observação
        assert dono not in verificadores(db, db.get(Capa, c["id"]))
        db.get(Capa, c["id"]).data_verificacao_prevista = date.today() - timedelta(days=3)
        db.commit()
        assert cobrar_eficacia_vencida(db).startswith("1 CAPA")
        db.commit()
        assert cobrar_eficacia_vencida(db).startswith("0 CAPA")  # mesma data: não repete
        db.get(Capa, c["id"]).ultima_cobranca_eficacia = date.today() - timedelta(days=1)
        db.commit()
        assert cobrar_eficacia_vencida(db).startswith("1 CAPA")  # no dia seguinte cobra de novo
    assert client.get(f"{Q}/capas/{c['id']}").status_code == 200 and _eu(client)
