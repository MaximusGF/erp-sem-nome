"""Compras — desenvolvimento e homologação de fornecedor (v6 IJPX-009/010, WF-05)."""
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.common import RegraNegocio
from app.database import SessionLocal
from tests.test_compras_p2p import _fornecedor
from tests.test_qualidade import _segundo

C = "/api/compras"
HOJE = date.today()
PDF = b"%PDF-1.4 documento"


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho, status=422):
    assert r.status_code == status, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def _convite(client, risco="ALTO"):
    forn = _fornecedor(client)
    cat = _ok(client.post(f"{C}/categorias", json={"codigo": "MDF", "nome": "Chapas de MDF", "exige_homologacao": True,
                                                   "documentos_exigidos": "CNPJ,CERTIDAO_FGTS"}), 201)
    c = _ok(client.post(f"{C}/fornecedores-ciclo/convites", json={"fornecedor_id": forn, "categorias": [cat["id"]], "risco": risco}), 201)
    return forn, cat, c


def _doc(client, token, tipo, validade=None):
    corpo = {"tipo": tipo, "emissao": str(HOJE - timedelta(days=10))}
    if validade:
        corpo["validade"] = str(validade)
    return client.post(f"{C}/convites-fornecedor/{token}/documentos", data=corpo, files={"arquivo": (f"{tipo}.pdf", PDF, "application/pdf")})


def test_convite_limitado_documentos_qualificacao_e_aprovacao_conjunta(client):
    segundo_id, h2 = _segundo(client, "qualidade.forn@erp.local")
    forn, cat, c = _convite(client)
    token = c["token_convite"]
    assert c["estado"] == "CADASTRO_SOLICITADO" and c["documentos_exigidos"] == ["CERTIDAO_FGTS", "CNPJ"]
    assert client.post(f"{C}/convites-fornecedor/token-invalido/documentos", data={"tipo": "CNPJ", "emissao": str(HOJE)},
                       files={"arquivo": ("x.pdf", PDF, "application/pdf")}).status_code == 404
    _erro(_doc(client, token, "CERTIDAO_FGTS", HOJE - timedelta(days=1)), "vencido")
    _ok(_doc(client, token, "CNPJ"), 201)
    _erro(client.post(f"{C}/convites-fornecedor/{token}/concluir"), "CERTIDAO_FGTS")
    r = _ok(_doc(client, token, "CERTIDAO_FGTS", HOJE + timedelta(days=90)), 201)
    assert len(r["sha256"]) == 64
    assert _ok(client.post(f"{C}/convites-fornecedor/{token}/concluir"))["estado"] == "EM_ANALISE"
    c = _ok(client.get(f"{C}/fornecedores-ciclo/{c['id']}"))
    q = c["qualificacoes"][0]
    assert q["status"] == "EM_AVALIACAO"
    _erro(client.post(f"{C}/fornecedores-ciclo/{c['id']}/qualificacoes/{q['id']}/aprovar", json={
        "papel": "COMPRAS", "parecer": "Fornecedor apto", "versao": c["versao"]}), "Avalie")
    crit = [{"criterio": "Capacidade produtiva", "peso": 60, "nota": 85, "evidencia": "Visita à fábrica"},
            {"criterio": "Sistema da qualidade", "peso": 30, "nota": 80, "evidencia": "Certificado ISO 9001"}]
    _erro(client.post(f"{C}/fornecedores-ciclo/{c['id']}/qualificacoes/{q['id']}/avaliar", json={"criterios": crit, "versao": c["versao"]}),
          "soma dos pesos")
    crit[1]["peso"] = 40
    _erro(client.post(f"{C}/fornecedores-ciclo/{c['id']}/qualificacoes/{q['id']}/avaliar", json={"criterios": crit, "versao": c["versao"]}),
          "visita")
    c = _ok(client.post(f"{C}/fornecedores-ciclo/{c['id']}/qualificacoes/{q['id']}/avaliar", json={
        "criterios": crit, "visitas": [{"data": str(HOJE), "resultado": "Fábrica organizada, controle de umidade ok"}],
        "versao": c["versao"]}))
    assert c["qualificacoes"][0]["pontuacao"] == 83.0
    _erro(client.post(f"{C}/fornecedores-ciclo/{c['id']}/qualificacoes/{q['id']}/aprovar", json={
        "papel": "COMPRAS", "parecer": "Fornecedor apto", "versao": c["versao"]}), "sem validação")
    for d in c["documentos"]:
        c = _ok(client.post(f"{C}/fornecedores-ciclo/{c['id']}/documentos/{d['id']}/revisar", json={"valido": True}))
    c = _ok(client.post(f"{C}/fornecedores-ciclo/{c['id']}/qualificacoes/{q['id']}/aprovar", json={
        "papel": "COMPRAS", "parecer": "Fornecedor apto pela compra", "versao": c["versao"]}))
    assert c["qualificacoes"][0]["status"] == "AGUARDANDO_QUALIDADE"  # risco alto
    _erro(client.post(f"{C}/fornecedores-ciclo/{c['id']}/qualificacoes/{q['id']}/aprovar", json={
        "papel": "QUALIDADE", "parecer": "Ok pela qualidade", "versao": c["versao"]}), "outra pessoa", 403)
    c = _ok(client.post(f"{C}/fornecedores-ciclo/{c['id']}/qualificacoes/{q['id']}/aprovar", json={
        "papel": "QUALIDADE", "parecer": "Sistema da qualidade adequado", "versao": c["versao"]}, headers=h2))
    q = c["qualificacoes"][0]
    assert q["status"] == "APROVADA" and c["estado"] == "HABILITADO"
    assert q["validade"] <= str(HOJE + timedelta(days=90))  # vigência limitada pela certidão
    from app.modules.compras.sourcing import homologado
    with SessionLocal() as db:
        assert homologado(db, forn, cat["id"])  # RFQ/OC liberadas na categoria


def test_scorecard_sem_base_nao_avalia_e_bloqueio_exige_falha_recorrente(client):
    segundo_id, h2 = _segundo(client, "compras.gestor@erp.local")
    forn, cat, c = _convite(client, risco="BAIXO")
    token = c["token_convite"]
    _ok(_doc(client, token, "CNPJ"), 201)
    _ok(_doc(client, token, "CERTIDAO_FGTS", HOJE + timedelta(days=200)), 201)
    _ok(client.post(f"{C}/convites-fornecedor/{token}/concluir"))
    c = _ok(client.get(f"{C}/fornecedores-ciclo/{c['id']}"))
    for d in c["documentos"]:
        c = _ok(client.post(f"{C}/fornecedores-ciclo/{c['id']}/documentos/{d['id']}/revisar", json={"valido": True}))
    q = c["qualificacoes"][0]
    c = _ok(client.post(f"{C}/fornecedores-ciclo/{c['id']}/qualificacoes/{q['id']}/avaliar", json={
        "criterios": [{"criterio": "Capacidade", "peso": 100, "nota": 90, "evidencia": "Visita técnica"}], "versao": c["versao"]}))
    c = _ok(client.post(f"{C}/fornecedores-ciclo/{c['id']}/qualificacoes/{q['id']}/aprovar", json={
        "papel": "COMPRAS", "parecer": "Fornecedor apto", "versao": c["versao"]}))
    assert c["estado"] == "HABILITADO"
    # sem recebimentos no período: não avalia (nunca presume nota 100)
    c = _ok(client.post(f"{C}/fornecedores-ciclo/{c['id']}/scorecards", json={"inicio": str(HOJE.replace(year=HOJE.year - 5)),
                                                                              "fim": str(HOJE.replace(year=HOJE.year - 5) + timedelta(days=30))}), 201)
    s = c["scorecards"][0]
    assert s["estado"] == "SEM_BASE" and s["nota"] is None and all(m["situacao"] == "NAO_AVALIADO" for m in s["metricas"])
    _erro(client.post(f"{C}/fornecedores-ciclo/{c['id']}/scorecards/{s['id']}/publicar", json={"versao": s["versao"]}), "denominador zero")
    _erro(client.post(f"{C}/fornecedores-ciclo/{c['id']}/bloquear", json={"motivo": "Falhas graves e recorrentes no fornecimento",
                                                                         "versao": c["versao"]}), "recorrente")
    from app.modules.compras.fornecedor_ciclo import Scorecard, regra_vigente
    with SessionLocal() as db:  # dois períodos com nota crítica
        regra = regra_vigente(db, 1)
        for meses in (2, 1):
            db.add(Scorecard(ciclo_id=c["id"], periodo_inicio=HOJE - timedelta(days=30 * meses), periodo_fim=HOJE - timedelta(days=30 * meses - 29),
                             regra_id=regra.id, regra_numero=regra.numero, estado="CALCULADO", nota=Decimal("40"),
                             metricas=[{"indicador": "PRAZO", "peso": 100, "resultado": 40, "base": 10, "situacao": "AVALIADO"}], ocorrencias=[]))
        db.commit()
    c = _ok(client.get(f"{C}/fornecedores-ciclo/{c['id']}"))
    for s in [x for x in c["scorecards"] if x["estado"] == "CALCULADO"]:
        c = _ok(client.post(f"{C}/fornecedores-ciclo/{c['id']}/scorecards/{s['id']}/publicar", json={"versao": s["versao"]}))
    assert c["estado"] == "SOB_ACOMPANHAMENTO" and c["falhas"]["recorrente"]
    c = _ok(client.post(f"{C}/fornecedores-ciclo/{c['id']}/planos", json={"prazo": str(HOJE + timedelta(days=30)), "acoes": [
        {"acao": "Reforçar o planejamento de entregas", "responsavel": "Fornecedor", "prazo": str(HOJE + timedelta(days=20))}]}), 201)
    c = _ok(client.post(f"{C}/fornecedores-ciclo/{c['id']}/bloquear", json={"motivo": "Dois períodos seguidos com entrega crítica",
                                                                           "versao": c["versao"]}))
    assert c["estado"] == "BLOQUEADO" and c["qualificacoes"][0]["status"] == "SUSPENSA"
    from app.modules.compras.service import validar_fornecedor
    with SessionLocal() as db, pytest.raises(RegraNegocio, match="bloqueado"):
        validar_fornecedor(db, forn, 1)  # não recebe novos pedidos
