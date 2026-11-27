"""V10 pacote D2 — V10-PES-04: calibração antes da devolutiva (guarda a nota original), distribuição, avaliador
impedido, e plano de sucessão só com prontidão simulada."""
from datetime import timedelta

from tests.test_desenvolvimento import _competencia, _erro, _ok, _sem_permissao, _usuario, _vincular
from tests.test_folha_apoio import HOJE, funcionario, usuario

D = "/api/desenvolvimento"


def _ciclo_ate_avaliado(client, calibracao=True):
    carlos = funcionario(client, "0001")
    colab_id, h_colab = _usuario(client, "carlos.cal@teste.local")
    _vincular(carlos["id"], colab_id)
    gestor_id, h_gestor = _sem_permissao(client, "gestor.cal@teste.local")
    criterios = [{"codigo": "RES", "nome": "Resultados", "peso": 60}, {"codigo": "COL", "nome": "Colaboração", "peso": 40}]
    c = _ok(client.post(f"{D}/desempenho/ciclos", json={"codigo": "CAL26", "nome": "Ciclo calibrado", "inicio": str(HOJE),
                                                        "fim": str(HOJE + timedelta(days=90)), "criterios": criterios}), 201)
    if calibracao:
        assert client.post(f"{D}/desempenho/ciclos/{c['id']}/calibracao", json={"ativo": True}).json()["calibracao"]
    c = _ok(client.post(f"{D}/desempenho/ciclos/{c['id']}/participantes", json={"participantes": [
        {"funcionario_id": carlos["id"], "gestor_id": gestor_id}]}), 201)
    c = _ok(client.post(f"{D}/desempenho/ciclos/{c['id']}/abrir", json={"versao": c["versao"]}))
    p = _ok(client.get(f"{D}/desempenho/participacoes?ciclo_id={c['id']}", headers=h_gestor))[0]
    notas = {"notas": [{"codigo": "RES", "nota": 3}, {"codigo": "COL", "nota": 5}], "versao": p["versao"]}
    p = _ok(client.post(f"{D}/desempenho/participacoes/{p['id']}/autoavaliar", json=notas, headers=h_colab))
    p = _ok(client.post(f"{D}/desempenho/participacoes/{p['id']}/avaliar", json={**notas, "versao": p["versao"]},
                        headers=h_gestor))
    return c, p, carlos, h_colab, h_gestor


def test_calibracao_guarda_original_justifica_e_so_depois_vem_a_devolutiva(client):
    c, p, carlos, h_colab, h_gestor = _ciclo_ate_avaliado(client)
    assert p["status"] == "CALIBRACAO" and float(p["nota_final"]) == 3.8
    # o colaborador não vê a nota provisória; o gestor não faz devolutiva antes do comitê
    vis = _ok(client.get(f"{D}/desempenho/participacoes/{p['id']}", headers=h_colab))
    assert vis["nota_final"] is None and vis["avaliacao_gestor"] == []
    _erro(client.post(f"{D}/desempenho/participacoes/{p['id']}/devolutiva", json={
        "texto": "Devolutiva antecipada sem passar pela calibração do comitê", "versao": p["versao"]}, headers=h_gestor),
        "depois da avaliação")
    _, cab = usuario(client, "COMITE1", {"RH_CALIBRACAO": ["consultar", "calibrar"]})
    pid = p["id"]
    _erro(client.post(f"{D}/desempenho/participacoes/{pid}/calibrar", json={"nota": 4.2, "justificativa": "curta"},
                      headers=cab), "30 caracteres")
    _erro(client.post(f"{D}/desempenho/participacoes/{pid}/calibrar", json={"nota": 9, "justificativa": "x" * 40},
                      headers=cab), "1 a 5")
    r = _ok(client.post(f"{D}/desempenho/participacoes/{pid}/calibrar", headers=cab, json={
        "nota": 4.2, "justificativa": "Entregou acima da média da equipe no trimestre, com evidências de obra"}))
    assert float(r["nota_original"]) == 3.8 and float(r["nota_final"]) == 4.2 and len(r["calibracoes"]) == 1
    painel = _ok(client.get(f"{D}/desempenho/ciclos/{c['id']}/calibracao", headers=cab))
    assert sum(x["quantidade"] for x in painel["distribuicao"]) == 1
    assert next(x for x in painel["distribuicao"] if x["faixa"] == "de_4_a_5")["quantidade"] == 1
    _ok(client.post(f"{D}/desempenho/participacoes/{pid}/calibracao/concluir", headers=cab))
    _erro(client.post(f"{D}/desempenho/participacoes/{pid}/calibrar", headers=cab, json={
        "nota": 3, "justificativa": "Tentando recalibrar depois de concluída a calibração do comitê"}), "calibração")
    pr = _ok(client.get(f"{D}/desempenho/participacoes/{pid}", headers=h_gestor))
    _ok(client.post(f"{D}/desempenho/participacoes/{pid}/devolutiva", json={
        "texto": "Resultado calibrado pelo comitê; foco em autonomia para o próximo ciclo.", "versao": pr["versao"]},
        headers=h_gestor))


def test_calibracao_exige_perfil_e_comite_nao_inclui_gestor_nem_ciclo_sem_calibracao(client):
    c, p, carlos, h_colab, h_gestor = _ciclo_ate_avaliado(client)
    assert client.post(f"{D}/desempenho/participacoes/{p['id']}/calibrar", headers=h_colab, json={
        "nota": 4, "justificativa": "x" * 40}).status_code == 403
    assert client.get(f"{D}/desempenho/ciclos/{c['id']}/calibracao", headers=h_gestor).status_code == 403


def test_ciclo_sem_calibracao_vai_direto_a_devolutiva(client):
    c, p, *_ = _ciclo_ate_avaliado(client, calibracao=False)
    assert p["status"] == "DEVOLUTIVA"


def test_sucessao_so_com_prontidao_simulada_e_trilha_coerente(client):
    carlos = funcionario(client, "0001")
    comp = _competencia(client, "SUC1")
    destino = next(x for x in client.get("/api/folha/cargos").json() if x["id"] != carlos["cargo_id"])
    t = _ok(client.post(f"{D}/carreira/trilhas", json={
        "nome": "Para o cargo crítico", "cargo_origem_id": carlos["cargo_id"], "cargo_destino_id": destino["id"],
        "tempo_minimo_meses": 0, "requisitos": [{"competencia_id": comp["id"], "nivel": 3}]}), 201)
    corpo = {"cargo_id": destino["id"], "funcionario_id": carlos["id"], "trilha_id": t["id"], "horizonte": "ATE_1_ANO",
             "observacao": "Candidato natural da equipe"}
    _erro(client.post(f"{D}/sucessao", json={**corpo, "horizonte": "IMEDIATO"}), "100%")
    _erro(client.post(f"{D}/sucessao", json={**corpo, "horizonte": "AMANHA"}), "Horizonte")
    _erro(client.post(f"{D}/sucessao", json={**corpo, "cargo_id": carlos["cargo_id"]}), "trilha precisa ir")
    s = _ok(client.post(f"{D}/sucessao", json=corpo), 201)
    assert float(s["prontidao"]) == 50.0 and s["status"] == "ATIVA"
    _erro(client.post(f"{D}/sucessao", json=corpo), "já está indicado")
    assert len(_ok(client.get(f"{D}/sucessao"))) == 1
    assert _ok(client.post(f"{D}/sucessao/{s['id']}/encerrar"))["status"] == "ENCERRADA"
    _, cab = usuario(client, "SEMSUC", {"RH_PORTAL": ["consultar"]})
    assert client.get(f"{D}/sucessao", headers=cab).status_code == 403
