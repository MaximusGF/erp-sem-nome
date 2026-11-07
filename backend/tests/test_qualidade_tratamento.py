"""Qualidade — tratamento da NC (contenção, causa, correção, eficácia, reabertura) e CAPA eficaz (v6 IJPX-007/008)."""
from datetime import date, datetime, timedelta

from app.database import SessionLocal
from tests.test_qualidade import _entrar_lote, _erro, _eu, _lote, _ok, _produto, _segundo

Q = "/api/qualidade"
HOJE = date.today()


def _nc(client, severidade="ALTA"):
    eu = _eu(client)
    return _ok(client.post(f"{Q}/nao-conformidades", json={
        "origem": "INTERNA", "descricao": "Painel com empenamento acima da tolerância", "severidade": severidade,
        "responsavel_id": eu, "servico_afetado": "Linha de corte",
        "evidencias": [{"arquivo": "foto-empenamento.jpg", "tipo": "FOTO", "coletado_em": str(HOJE)}]}), 201)


def _lote_controlado(client, numero):
    produto = _produto(client, "1001")
    _ok(client.put(f"/api/estoque/produtos-wms/{produto}", json={"controla_lote": True}))
    _, lote_id = _entrar_lote(client, produto, 10, numero)
    return produto, lote_id


def test_fluxo_wf06_contencao_bloqueia_lote_eficacia_libera_e_recorrencia_reabre(client):
    segundo_id, h2 = _segundo(client)
    terceiro_id, h3 = _segundo(client, "qualidade3@erp.local")
    produto, lote_id = _lote_controlado(client, "WF1")
    nc = _nc(client)
    _erro(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento", json={"detectado_em": datetime.now().isoformat(), "itens": []}),
          "itens afetados")
    t = _ok(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento", json={
        "detectado_em": datetime.now().isoformat(), "itens": [{"produto_id": produto, "lote_id": lote_id, "quantidade": 10}]}), 201)
    assert t["fase"] == "REGISTRADA" and _lote(client, lote_id)["status"] != "BLOQUEADO"
    _erro(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/investigar", json={"versao": t["versao"]}), "hipótese")
    t = _ok(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/conter", json={"versao": t["versao"], "contencoes": [
        {"acao": "Segregar os painéis do lote", "responsavel_id": segundo_id, "prazo": str(HOJE)}]}))
    assert t["fase"] == "CONTIDA" and t["itens"][0]["bloqueou"]
    assert _lote(client, lote_id)["status"] == "BLOQUEADO"  # só o lote afetado
    _erro(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/investigar", json={"versao": t["versao"]}), "hipótese")
    t = _ok(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/causas", json={
        "metodo": "ISHIKAWA", "hipotese": "Umidade do depósito acima de 70%", "prova": "Registro do higrômetro em 75%"}), 201)
    t = _ok(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/investigar", json={"versao": t["versao"]}))
    assert t["fase"] == "EM_INVESTIGACAO"
    capa = _ok(client.post(f"{Q}/capas", json={
        "tipo": "CORRETIVA", "nao_conformidade_id": nc["id"], "titulo": "Controle de umidade do depósito",
        "causa_raiz": "Umidade acima do limite do fabricante", "metodo_analise": "ISHIKAWA", "acao_imediata": "Desumidificador",
        "acao_corretiva": "Controle diário de umidade", "dono_id": segundo_id, "data_limite": str(HOJE + timedelta(days=30)),
        "criterio_eficacia": "Zero empenamento em 5 lotes", "acoes": [
            {"descricao": "Instalar desumidificador", "responsavel_id": segundo_id, "prazo": str(HOJE + timedelta(days=5))}]}), 201)
    _erro(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/plano", json={"capa_id": capa["id"], "versao": t["versao"]}),
          "Confirme a causa")
    t = _ok(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/causas/{t['causas'][0]['id']}/avaliar", json={"confirmada": True}))
    t = _ok(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/plano", json={"capa_id": capa["id"], "versao": t["versao"]}))
    assert t["fase"] == "EM_CORRECAO"
    _erro(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/liberar", json={"motivo": "Liberação antecipada do lote",
                                                                                   "versao": t["versao"]}), "eficaz")
    acao = _ok(client.get(f"{Q}/capas/{capa['id']}"))["acoes"][0]
    _ok(client.post(f"{Q}/capas/{capa['id']}/acoes/{acao['id']}/concluir", json={"evidencia": "Desumidificador instalado"}))
    t = _ok(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/submeter-eficacia", json={"versao": t["versao"]}))
    assert t["fase"] == "AGUARDANDO_EFICACIA"
    with SessionLocal() as db:  # a ação foi concluída há 20 dias (observação já decorrida)
        from app.modules.qualidade.models import AcaoCapa
        db.get(AcaoCapa, acao["id"]).concluida_em = HOJE - timedelta(days=20)
        db.commit()
    verif = {"periodo_inicio": str(HOJE - timedelta(days=15)), "periodo_fim": str(HOJE), "amostra": 5, "ocorrencias": 0,
             "resultado": "EFICAZ", "evidencia": "Cinco lotes sem empenamento"}
    assert client.post(f"{Q}/capas/{capa['id']}/verificacoes", json=verif, headers=h2).status_code == 403  # dono
    assert client.post(f"{Q}/capas/{capa['id']}/verificacoes", json=verif).status_code == 403  # responsável pela NC
    _erro(client.post(f"{Q}/capas/{capa['id']}/verificacoes", json={**verif, "amostra": 2}, headers=h3), "insuficientes")
    _erro(client.post(f"{Q}/capas/{capa['id']}/verificacoes", json={**verif, "ocorrencias": 1}, headers=h3), "recorrência")
    ef = _ok(client.post(f"{Q}/capas/{capa['id']}/verificacoes", json=verif, headers=h3), 201)
    assert ef["eficaz"] and ef["verificacoes"][0]["amostra"] == 5
    t = _ok(client.get(f"{Q}/nao-conformidades/{nc['id']}/tratamento"))
    assert t["fase"] == "EFICAZ" and t["liberacao_autorizada"]
    _erro(client.post(f"{Q}/nao-conformidades/{nc['id']}/encerrar", json={"disposicao": "RETRABALHO"}), "lotes contidos")
    t = _ok(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/liberar", json={
        "motivo": "CAPA eficaz: lote reinspecionado e conforme", "versao": t["versao"]}))
    assert _lote(client, lote_id)["status"] == "LIBERADO"
    _ok(client.post(f"{Q}/nao-conformidades/{nc['id']}/encerrar", json={"disposicao": "USO_COMO_ESTA"}))
    t = _ok(client.get(f"{Q}/nao-conformidades/{nc['id']}/tratamento"))
    assert t["fase"] == "ENCERRADA"
    # recorrência: reabre CAPA e NC e volta a conter o lote
    t = _ok(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/reabrir", json={
        "motivo": "Novo lote empenado depois de chuva forte", "versao": t["versao"]}))
    assert t["fase"] == "REABERTA" and t["reaberturas"] == 1 and t["capa_status"] == "EM_EXECUCAO"
    assert _lote(client, lote_id)["status"] == "BLOQUEADO"
    assert _ok(client.get(f"{Q}/nao-conformidades/{nc['id']}"))["status"] == "EM_TRATAMENTO"


def test_gravidade_baixa_nao_bloqueia_e_reclassificar_para_alta_bloqueia(client):
    segundo_id, _ = _segundo(client)
    produto, lote_id = _lote_controlado(client, "WF2")
    nc = _nc(client, "BAIXA")
    t = _ok(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento", json={
        "detectado_em": datetime.now().isoformat(), "itens": [{"produto_id": produto, "lote_id": lote_id, "quantidade": 2}]}), 201)
    t = _ok(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/conter", json={"versao": t["versao"], "contencoes": [
        {"acao": "Separar duas peças para análise", "responsavel_id": segundo_id, "prazo": str(HOJE)}]}))
    assert not t["itens"][0]["bloqueou"] and _lote(client, lote_id)["status"] != "BLOQUEADO"
    _erro(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/reclassificar", json={
        "gravidade": "ALTA", "justificativa": "curta", "versao": t["versao"]}), "15 caracteres")
    t = _ok(client.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/reclassificar", json={
        "gravidade": "ALTA", "justificativa": "Defeito encontrado em mais peças do lote", "versao": t["versao"]}))
    assert t["gravidade"] == "ALTA" and t["itens"][0]["bloqueou"] and len(t["reclassificacoes"]) == 1
    assert _lote(client, lote_id)["status"] == "BLOQUEADO"
