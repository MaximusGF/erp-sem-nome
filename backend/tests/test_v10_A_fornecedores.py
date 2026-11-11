"""V10 pacote A — AUT-020 (scorecard mensal + indicador RESPOSTA) e F05 (reavaliação periódica do fornecedor)."""
from datetime import date, timedelta

from app.database import SessionLocal
from app.modules.compras import rotinas_v10
from app.modules.compras.fornecedor_ciclo import CicloFornecedor, Scorecard
from app.modules.compras.gestao import apurar_metricas
from tests.test_compras_fornecedor_ciclo import C, _convite, _doc, _erro, _ok
from tests.test_compras_p2p import _oc_simples, _produto

HOJE = date.today()


def _habilitado(client, validade_certidao=200):
    forn, cat, c = _convite(client, risco="BAIXO")
    token = c["token_convite"]
    _ok(_doc(client, token, "CNPJ"), 201)
    _ok(_doc(client, token, "CERTIDAO_FGTS", HOJE + timedelta(days=validade_certidao)), 201)
    _ok(client.post(f"{C}/convites-fornecedor/{token}/concluir"))
    c = _ok(client.get(f"{C}/fornecedores-ciclo/{c['id']}"))
    for d in c["documentos"]:
        c = _ok(client.post(f"{C}/fornecedores-ciclo/{c['id']}/documentos/{d['id']}/revisar", json={"valido": True}))
    q = c["qualificacoes"][0]
    c = _ok(client.post(f"{C}/fornecedores-ciclo/{c['id']}/qualificacoes/{q['id']}/avaliar", json={
        "criterios": [{"criterio": "Capacidade", "peso": 100, "nota": 90, "evidencia": "Visita técnica"}],
        "versao": c["versao"]}))
    c = _ok(client.post(f"{C}/fornecedores-ciclo/{c['id']}/qualificacoes/{q['id']}/aprovar", json={
        "papel": "COMPRAS", "parecer": "Fornecedor apto", "versao": c["versao"]}))
    assert c["estado"] == "HABILITADO"
    return forn, cat, c


def test_rotina_mensal_cria_um_scorecard_por_fornecedor_sem_duplicar(client):
    _, _, c = _habilitado(client)
    with SessionLocal() as db:
        r1 = rotinas_v10.scorecards_mensais(db)
        r2 = rotinas_v10.scorecards_mensais(db)
        db.commit()
        assert r1["criados"] >= 1 and r2["criados"] == 0 and r2["existentes"] == r1["criados"] + r1["existentes"]
        s = db.query(Scorecard).filter(Scorecard.ciclo_id == c["id"]).one()
        inicio, fim = rotinas_v10.mes_anterior()
        assert (s.periodo_inicio, s.periodo_fim) == (inicio, fim) and s.estado == "SEM_BASE"
        resposta = next(m for m in s.metricas if m["indicador"] == "RESPOSTA")
        assert resposta["situacao"] == "NAO_AVALIADO" and resposta["peso"] == 0
    # contestação continua manual e mantém a versão do scorecard
    c = _ok(client.get(f"{C}/fornecedores-ciclo/{c['id']}"))
    s = c["scorecards"][0]
    _erro(client.post(f"{C}/fornecedores-ciclo/{c['id']}/scorecards/{s['id']}/publicar", json={"versao": s["versao"]}),
          "denominador zero")


def test_indicador_resposta_mede_confirmacao_da_oc(client):
    _, oc = _oc_simples(client, _produto(client), quantidade=5)
    _ok(client.post(f"/api/compras/ordens/{oc['id']}/confirmar", json={
        "confirmada": True, "data_prometida": str(HOJE + timedelta(days=10))}))
    with SessionLocal() as db:
        from app.modules.compras.models import OrdemCompra
        o = db.get(OrdemCompra, oc["id"])
        from app.modules.core.models import Filial
        coligada = db.get(Filial, o.filial_id).coligada_id
        m = apurar_metricas(db, coligada, o.fornecedor_id, HOJE - timedelta(days=1), HOJE)
        assert m["ocs_respondidas"] >= 1 and float(m["resposta"]) == 100
        vazio = apurar_metricas(db, coligada, o.fornecedor_id, HOJE - timedelta(days=400), HOJE - timedelta(days=300))
        assert vazio["resposta"] is None


def test_reavaliacao_periodica_abre_uma_vez_e_avisa(client):
    _, cat, c = _habilitado(client, validade_certidao=20)
    with SessionLocal() as db:
        assert rotinas_v10.reavaliar_fornecedores(db)["reavaliacoes"] == 1
        assert rotinas_v10.reavaliar_fornecedores(db)["reavaliacoes"] == 0
        db.commit()
        ciclo = db.get(CicloFornecedor, c["id"])
        assert [q.status for q in ciclo.qualificacoes] == ["APROVADA", "EM_AVALIACAO"]
        assert ciclo.estado == "HABILITADO"  # a homologação atual continua valendo
    c = _ok(client.get(f"{C}/fornecedores-ciclo/{c['id']}"))
    _erro(client.post(f"{C}/fornecedores-ciclo/{c['id']}/requalificar", json={
        "categoria_id": cat["id"], "motivo": "Requalificação manual em paralelo", "versao": c["versao"]}), "em andamento")
