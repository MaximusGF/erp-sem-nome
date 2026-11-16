"""V10 pacote E2 — TI/administração: eficácia das rotinas (AUT-075)."""


def _registrar_rotina(monkeypatch, nome, fn):
    from app import agendador
    monkeypatch.setitem(agendador.ROTINAS, nome, ("Rotina de teste E2", fn))


def test_aut075_rotina_com_5_itens_e_3_min_padrao_poupa_15_e_falha_conta_excecao(client, monkeypatch):
    from app import agendador, eficacia_rotinas

    def cinco(db):
        eficacia_rotinas.medir(5)
        return "gerou"

    def quebra(db):
        raise RuntimeError("falha de teste")
    _registrar_rotina(monkeypatch, "teste_e2_ok", cinco)
    _registrar_rotina(monkeypatch, "teste_e2_falha", quebra)
    assert client.put("/api/administracao/rotinas/teste_e2_ok/medida",
                      json={"minutos_padrao_item": 3, "linha_base_minutos_mes": 600}).status_code == 200
    assert client.put("/api/administracao/rotinas/inexistente_e2/medida",
                      json={"minutos_padrao_item": 3}).status_code == 422
    assert client.put("/api/administracao/rotinas/teste_e2_ok/medida", json={"minutos_padrao_item": -1}).status_code == 422
    assert agendador.executar("teste_e2_ok")["sucesso"] is True
    assert agendador.executar("teste_e2_falha")["sucesso"] is False
    painel = {p["rotina"]: p for p in client.get("/api/administracao/rotinas/eficacia?dias=30").json()}
    ok, falha = painel["teste_e2_ok"], painel["teste_e2_falha"]
    assert ok["itens_processados"] == 5 and ok["minutos_poupados"] == 15 and ok["linha_base_minutos_mes"] == 600
    assert ok["cobertura_linha_base"] == 2.5
    assert falha["excecoes"] == 1 and falha["falhas"] == 1 and falha["minutos_poupados"] == 0


def test_aut075_sem_medida_explicita_le_a_quantidade_do_texto(client):
    from app.eficacia_rotinas import contar
    assert contar("3 OS geradas") == (3, 0)
    assert contar("regua: 4 executada(s), 2 com erro") == (4, 2)
    assert contar(None) == (0, 0)
