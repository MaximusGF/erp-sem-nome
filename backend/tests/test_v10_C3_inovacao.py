"""V10 pacote C3 — inovação: F10, AUT-041, AUT-044, AUT-045, V10-MKT-05 e V10-BI-04."""
from datetime import date, timedelta

from tests.test_expansao import X, _acao, _erro, _item, _novo, _ok
from tests.test_qualidade import _segundo

HOJE = date.today()


def _exp(client, **extra):
    return _novo(client, "experimento", {"titulo": "Agenda online", "problema": "Clientes desistem de agendar", "hipotese": "Agenda online aumenta visitas",
                                         "metrica_sucesso": "Visitas agendadas", "baseline": "40/mês", "limite_risco": "BAIXO",
                                         "inicio": str(HOJE), "fim": str(HOJE + timedelta(days=30)), **extra})


def _piloto(client, exp, **extra):
    return _novo(client, "piloto", {"titulo": "Piloto loja 1", "experimento_id": exp["id"], "area": "Showroom", "escopo": "Loja 1 por 2 semanas",
                                    "participantes": 20, "consentimento_participantes": True,
                                    "plano_rollback": "Desligar a agenda e voltar ao telefone", **extra})


def _put(client, tipo, r, **dados):
    return _ok(client.put(f"{X}/{tipo}/{r['id']}", json={"versao": r["versao"], "dados": {**r["dados"], **dados}}))


def test_f10_piloto_exige_matriz_de_risco_e_dados_reais_exigem_autorizacao(client):
    _, h2 = _segundo(client, "c3pil@erp.local")
    pil = _piloto(client, _exp(client), dados_reais=True)
    _erro(_acao(client, "piloto", pil, "autorizar", h=h2), "matriz de riscos")
    r = client.post(f"{X}/piloto/{pil['id']}/itens/riscos", json={"versao": pil["versao"], "dados": {"risco": "x", "probabilidade": 9, "impacto": 2, "mitigacao": "y"}})
    assert r.status_code == 422
    pil = _item(client, "piloto", pil, "riscos", risco="Cliente não acha o botão", probabilidade=3, impacto=2, mitigacao="Aviso na tela inicial")
    _erro(_acao(client, "piloto", pil, "autorizar", h=h2), "dados reais")
    pil = _put(client, "piloto", pil, autorizacao_dados="Dono da base de clientes: Comercial (e-mail de 10/11)")
    assert _ok(_acao(client, "piloto", pil, "autorizar", h=h2))["estado"] == "AUTORIZADO"


def test_aut044_experimento_exige_criterio_de_parada_e_avaliacao_lgpd(client):
    exp = _exp(client)
    _erro(_acao(client, "experimento", exp, "executar"), "critério de parada")
    exp = _put(client, "experimento", exp, criterio_parada="Parar se as visitas caírem 20% por 3 dias", envolve_pessoas=True)
    _erro(_acao(client, "experimento", exp, "executar"), "LGPD")
    exp = _put(client, "experimento", exp, avaliacao_risco_lgpd="Dados mínimos, sem identificação; base legal legítimo interesse")
    assert _ok(_acao(client, "experimento", exp, "executar"))["estado"] == "EM_EXECUCAO"


def test_aut041_selecionar_ideia_cria_experimento_planejado(client):
    ide = _novo(client, "ideia", {"titulo": "Agenda online do showroom", "problema": "Clientes desistem de ligar", "proposta": "Link de agendamento no site"})
    ide = _ok(_acao(client, "ideia", ide, "triagem"))
    _erro(_acao(client, "ideia", ide, "selecionar"), "faltam")
    # a ideia só se edita enquanto SUBMETIDA: a triagem completa vem antes
    ide2 = _novo(client, "ideia", {"titulo": "Totem de amostras", "problema": "Clientes não veem as amostras", "proposta": "Totem na entrada",
                                   "hipotese": "O totem aumenta pedidos de amostra", "esforco": "M", "custo_estimado": 1500, "evidencia": "Pesquisa com 20 clientes"})
    ide2 = _ok(_acao(client, "ideia", ide2, "triagem"))
    ide2 = _ok(_acao(client, "ideia", ide2, "selecionar"))
    assert ide2["estado"] == "SELECIONADA" and ide2["dados"]["experimento_id"]
    exp = _ok(client.get(f"{X}/experimento/{ide2['dados']['experimento_id']}"))
    assert exp["estado"] == "PLANEJADO" and exp["dados"]["ideia_id"] == ide2["id"] and exp["dados"]["limite_risco"] == "MEDIO"
    assert len(_ok(client.get(f"{X}/experimento"))) >= 1
    _erro(_acao(client, "experimento", exp, "executar"), "critério de parada")  # executar continua exigindo as guardas


def _piloto_em_avaliacao(client, h2):
    pil = _piloto(client, _exp(client))
    pil = _item(client, "piloto", pil, "riscos", risco="Fila", probabilidade=2, impacto=2, mitigacao="Voltar ao telefone")
    pil = _ok(_acao(client, "piloto", pil, "autorizar", h=h2))
    pil = _ok(_acao(client, "piloto", pil, "iniciar"))
    return _ok(_acao(client, "piloto", pil, "encerrar", resultado_medido="Visitas subiram de 40 para 52 no mês"))


def test_aut045_validar_piloto_abre_mudanca_e_beneficio_e_vigente_so_com_aceite(client):
    _, h2 = _segundo(client, "c3dono@erp.local")
    eu = client.get("/api/auth/me").json()["usuario"]["id"]
    dono_id, hdono = _segundo(client, "c3dono2@erp.local")
    pil = _piloto_em_avaliacao(client, h2)
    _erro(_acao(client, "piloto", pil, "validar", h=h2), "obrigatório")  # sem métrica, baseline, resultado e dono
    pil = _ok(_acao(client, "piloto", pil, "validar", h=h2, metrica_impacto="Visitas/mês", baseline_metrica=40, resultado_metrica=52,
                    dono_operacional_id=dono_id))
    d = pil["dados"]
    assert pil["estado"] == "VALIDADO" and d["mudanca_interna_id"] and d["beneficio_id"] and d["iniciativa_id"]
    mud = _ok(client.get(f"{X}/mudanca_interna/{d['mudanca_interna_id']}"))
    ben = _ok(client.get(f"{X}/beneficio/{d['beneficio_id']}"))
    assert mud["estado"] == "PLANEJADA" and mud["dados"]["piloto_id"] == pil["id"] and ben["dados"]["iniciativa_id"] == d["iniciativa_id"]
    assert ben["dados"]["baseline"] == 40 and ben["dados"]["meta"] == 52
    assert len([m for m in _ok(client.get(f"{X}/mudanca_interna")) if m["id"] == mud["id"]]) == 1
    # mudança percorre o fluxo; vigente só com o aceite do dono operacional
    mud = _item(client, "mudanca_interna", mud, "comunicacoes", canal="Reunião", data=str(HOJE), publico="Recepção")
    mud = _put(client, "mudanca_interna", _ok(client.get(f"{X}/mudanca_interna/{mud['id']}")), data_vigencia=str(HOJE))
    mud = _ok(_acao(client, "mudanca_interna", mud, "comunicar"))
    mud = _ok(_acao(client, "mudanca_interna", mud, "treinar"))
    mud = _item(client, "mudanca_interna", mud, "treinamentos", publico="Recepção", concluido=True, evidencia="Lista de presença")
    mud = _ok(_acao(client, "mudanca_interna", mud, "homologar", h=h2))
    _erro(_acao(client, "mudanca_interna", mud, "tornar_vigente", h=h2), "não aceitou")
    _erro(_acao(client, "mudanca_interna", mud, "aceitar_transicao", h=h2), "dono operacional")
    mud = _ok(_acao(client, "mudanca_interna", mud, "aceitar_transicao", h=hdono))
    assert _ok(_acao(client, "mudanca_interna", mud, "tornar_vigente", h=h2))["estado"] == "VIGENTE"
    assert eu


def test_v10_mkt05_validar_piloto_sem_metrica_medida_e_recusado_e_cria_iniciativa(client):
    _, h2 = _segundo(client, "c3mkt5@erp.local")
    dono = _ok(client.get("/api/auth/me"))["usuario"]["id"]
    pil = _piloto_em_avaliacao(client, h2)
    _erro(_acao(client, "piloto", pil, "validar", h=h2, metrica_impacto="Visitas", dono_operacional_id=dono), "baseline")
    pil = _ok(_acao(client, "piloto", pil, "validar", h=h2, metrica_impacto="Visitas", baseline_metrica=40, resultado_metrica=52, dono_operacional_id=dono))
    ini = _ok(client.get(f"{X}/iniciativa/{pil['dados']['iniciativa_id']}"))
    assert ini["estado"] == "PROPOSTA" and "Visitas" in ini["dados"]["beneficio_esperado"] and len(ini["grades"]["alternativas"]) == 1


def test_v10_bi04_melhoria_le_indicador_do_catalogo(client):
    client.post("/api/bi/indicadores/padrao")
    des = client.get(f"/api/bi/indicadores/desvios?inicio={HOJE - timedelta(days=40)}&fim={HOJE}").json()["indicadores"]
    cod = next(d["codigo"] for d in des if d["valor"] is not None)
    base = {"titulo": "Fila do caixa", "problema": "Fila longa no sábado", "acao": "Segundo caixa no sábado", "indicador": "Espera (min)",
            "baseline": 15, "meta": 5}
    _erro(client.post(f"{X}/melhoria", json={"dados": {**base, "indicador_codigo": "NAO_EXISTE"}}), "não encontrado", 404)
    mel = _novo(client, "melhoria", {**base, "indicador_codigo": cod})
    _erro(client.get(f"{X}/melhoria/{mel['id']}/medicao"), "não implantada")
    mel = _ok(_acao(client, "melhoria", mel, "implantar"))
    med = _ok(client.get(f"{X}/melhoria/{mel['id']}/medicao"))
    assert med["indicador"] == cod and "baseline_observado" in med and "observado" in med
    aval = str(HOJE + timedelta(days=8))
    mel = _ok(_acao(client, "melhoria", mel, "verificar_eficaz", data_avaliacao=aval))
    assert mel["estado"] == "ENCERRADA" and mel["dados"].get("resultado_fonte") == "BI" and mel["dados"]["resultado"] is not None
    # indicador manual (sem catálogo): sem resultado digitado a melhoria não encerra
    m2 = _ok(_acao(client, "melhoria", _novo(client, "melhoria", base), "implantar"))
    _erro(_acao(client, "melhoria", m2, "verificar_eficaz", data_avaliacao=aval), "sem medição")
    assert _ok(_acao(client, "melhoria", m2, "verificar_eficaz", data_avaliacao=aval, resultado=4))["estado"] == "ENCERRADA"
