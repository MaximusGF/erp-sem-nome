"""Domínios de expansão (31 a 35, BPM e TI): regras principais de cada entidade pelo motor comum."""
from datetime import date, datetime, timedelta

from app.database import SessionLocal
from tests.test_qualidade import _segundo

X = "/api/expansao"
HOJE = date.today()
PNG = ("arte.png", b"\x89PNG\r\n\x1a\narte", "image/png")


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho, status=422):
    assert r.status_code == status, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def _novo(client, tipo, dados, h=None, **extra):
    return _ok(client.post(f"{X}/{tipo}", json={"dados": dados, **extra}, headers=h or {}), 201)


def _acao(client, tipo, r, acao, h=None, motivo=None, **dados):
    return client.post(f"{X}/{tipo}/{r['id']}/acoes/{acao}", json={"versao": r["versao"], "motivo": motivo, "dados": dados}, headers=h or {})


def _item(client, tp, r, grade, **dados):
    return _ok(client.post(f"{X}/{tp}/{r['id']}/itens/{grade}", json={"versao": r["versao"], "dados": dados}), 201)


def test_meta_lista_as_32_entidades(client):
    meta = _ok(client.get(f"{X}/meta"))
    assert len(meta) == 32 and all(m["transicoes"] for m in meta)


def test_marketing_marca_consentimento_e_denominador(client):
    _, h2 = _segundo(client, "marketing2@erp.local")
    mat = _novo(client, "material_marca", {"titulo": "Arte Bontempo", "marca": "Bontempo", "tipo_peca": "ARTE"})
    _erro(_acao(client, "material_marca", mat, "revisar"), "Anexe")
    mat = _ok(client.post(f"{X}/material_marca/{mat['id']}/anexos", files={"arquivo": PNG}), 201)
    assert len(mat["anexos"][0]["sha256"]) == 64
    mat = _ok(_acao(client, "material_marca", mat, "revisar"))
    _erro(_acao(client, "material_marca", mat, "aprovar"), "não a aprova")
    mat = _ok(_acao(client, "material_marca", mat, "aprovar", h=h2))
    seg = _novo(client, "segmento", {"titulo": "Arquitetos Manaus", "criterios": "Arquitetos ativos em Manaus", "base_legal": "CONSENTIMENTO",
                                     "canais_permitidos": ["EMAIL"]})
    seg = _ok(_acao(client, "segmento", seg, "simular", tamanho_estimado=100, com_consentimento=0))
    _erro(_acao(client, "segmento", seg, "ativar"), "consentimento")
    seg = _ok(_acao(client, "segmento", seg, "simular", tamanho_estimado=100, com_consentimento=60))
    seg = _ok(_acao(client, "segmento", seg, "ativar"))
    camp = _novo(client, "campanha", {"codigo": "C1", "titulo": "Lançamento cozinhas", "objetivo": "Gerar visitas ao showroom",
                                      "marca": "Artefacto", "segmento_id": seg["id"], "inicio": str(HOJE), "fim": str(HOJE + timedelta(days=30))})
    r = client.post(f"{X}/campanha/{camp['id']}/itens/canais", json={"versao": camp["versao"], "dados": {"canal": "EMAIL", "material_id": mat["id"]}})
    _erro(r, "uma marca não usa arte de outra")
    camp = _ok(client.put(f"{X}/campanha/{camp['id']}", json={"versao": camp["versao"], "dados": {**camp["dados"], "marca": "Bontempo"}}))
    camp = _item(client, "campanha", camp, "canais", canal="EMAIL", material_id=mat["id"])
    camp = _ok(_acao(client, "campanha", camp, "revisar"))
    camp = _ok(_acao(client, "campanha", camp, "publicar"))
    camp = _item(client, "campanha", camp, "leads", nome="Ana", origem="FORMULARIO", consentimento=True, base_legal="CONSENTIMENTO", status="QUALIFICADO")
    camp = _item(client, "campanha", camp, "leads", nome="Bruno", origem="EVENTO", consentimento=False, status="QUALIFICADO")
    camp = _ok(_acao(client, "campanha", camp, "executar"))
    assert camp["dados"]["disparo_elegiveis"] == 1 and camp["dados"]["disparo_excluidos_sem_consentimento"] == 1
    _erro(_acao(client, "campanha", camp, "encaminhar_leads"), "sem consentimento")
    _erro(_acao(client, "campanha", camp, "medir"), "resultados")
    camp = _item(client, "campanha", camp, "resultados", indicador="Conversão", formula="visitas/leads", numerador=3, denominador=0, janela_dias=30)
    _erro(_acao(client, "campanha", camp, "medir"), "denominador zero")


def test_showroom_agenda_sem_sobreposicao_e_amostra_indisponivel(client):
    filial = client.get("/api/filiais").json()[0]["id"]
    eu = client.get("/api/auth/me").json()["usuario"]["id"]
    base = {"titulo": "Visita", "espaco": "Sala Cozinhas", "consultor_id": eu, "finalidade": "PROJETO", "visitante": "Helena"}
    dia = (HOJE + timedelta(days=3)).isoformat()
    a1 = _novo(client, "agenda_showroom", {**base, "inicio": f"{dia}T10:00", "fim": f"{dia}T11:00"}, filial_id=filial)
    a2 = _novo(client, "agenda_showroom", {**base, "inicio": f"{dia}T10:30", "fim": f"{dia}T11:30"}, filial_id=filial)
    _ok(_acao(client, "agenda_showroom", a1, "confirmar"))
    _erro(_acao(client, "agenda_showroom", a2, "confirmar"), "já reservado")
    assert _acao(client, "agenda_showroom", a2, "confirmar", autorizar_sobreposicao=True).status_code == 200
    am = _novo(client, "amostra", {"titulo": "Porta laca branca", "codigo": "A1", "condicao": "NOVA"}, filial_id=filial)
    emp = {"titulo": "Empréstimo", "responsavel_id": eu, "data_retirada": str(HOJE), "data_prevista_retorno": str(HOJE + timedelta(days=5)),
           "condicao_saida": "NOVA"}
    e1 = _novo(client, "emprestimo_amostra", emp, filial_id=filial)
    e1 = _item(client, "emprestimo_amostra", e1, "itens", amostra_id=am["id"], qtd=1)
    e1 = _ok(_acao(client, "emprestimo_amostra", e1, "emprestar"))
    assert _ok(client.get(f"{X}/amostra/{am['id']}"))["estado"] == "EMPRESTADA"
    e2 = _novo(client, "emprestimo_amostra", emp, filial_id=filial)
    e2 = _item(client, "emprestimo_amostra", e2, "itens", amostra_id=am["id"], qtd=1)
    _erro(_acao(client, "emprestimo_amostra", e2, "emprestar"), "não está disponível")
    e1 = _ok(_acao(client, "emprestimo_amostra", e1, "receber", evidencia_retorno="Recebida na loja"))
    e1 = _item(client, "emprestimo_amostra", e1, "inspecoes", data=str(HOJE), estado="AVARIADA", fotos="foto1.jpg")
    _erro(_acao(client, "emprestimo_amostra", e1, "encerrar"), "ocorrência")
    e1 = _item(client, "emprestimo_amostra", e1, "ocorrencias", tipo="AVARIA", responsavel="Arquiteto", tratamento="Cobrança do reparo")
    _ok(_acao(client, "emprestimo_amostra", e1, "encerrar"))
    assert _ok(client.get(f"{X}/amostra/{am['id']}"))["estado"] == "AVARIADA"


def test_plm_eco_segregada_e_lancamento_so_com_homologacao(client):
    u2, h2 = _segundo(client, "plm2@erp.local")
    prod = client.get("/api/cadastros/produtos").json()[0]["id"]
    eco = _novo(client, "eco", {"titulo": "Troca de dobradiça", "produto_id": prod, "versao_base": "R1", "motivo": "QUALIDADE",
                                "descricao": "Dobradiça com amortecedor", "impacto": "MEDIO"})
    _erro(_acao(client, "eco", eco, "analisar"), "alterações")
    eco = _item(client, "eco", eco, "alteracoes", componente="Dobradiça", antes="Comum", depois="Amortecida", justificativa="Ruído")
    eco = _item(client, "eco", eco, "impactos", pedido="12 pedidos em aberto", custo=3.5)
    for a in ("analisar", "desenvolver", "testar"):
        eco = _ok(_acao(client, "eco", eco, a))
    eco = _item(client, "eco", eco, "testes", metodo="Ciclos de abertura", resultado="APROVADO", evidencia="Laudo 55")
    _erro(_acao(client, "eco", eco, "aprovar"), "não a aprova")
    eco = _ok(_acao(client, "eco", eco, "aprovar", h=h2))
    eco = _ok(_acao(client, "eco", eco, "publicar", nova_versao="R2", vigencia=str(HOJE)))
    assert "mantêm a versão base" in eco["dados"]["nota_pedidos"]
    port = _novo(client, "portfolio_produto", {"titulo": "Linha Nova", "marca": "Bontempo", "categoria": "Cozinha",
                                               "racional": "Demanda por cozinhas compactas", "prioridade": "ALTA"})
    port = _ok(_acao(client, "portfolio_produto", port, "avaliar", nota_mercado=8, nota_viabilidade=7))
    port = _ok(_acao(client, "portfolio_produto", port, "priorizar"))
    bri = _novo(client, "briefing_produto", {"titulo": "Compacta", "portfolio_id": port["id"], "publico": "Apartamentos",
                                             "requisitos": "Módulos de 40 cm, acabamento laca, entrega em 20 dias"})
    bri = _ok(_acao(client, "briefing_produto", bri, "validar"))
    bri = _ok(_acao(client, "briefing_produto", bri, "aprovar", h=h2))
    prt = _novo(client, "prototipo", {"titulo": "Compacta P1", "briefing_id": bri["id"], "versao_prototipo": 1, "responsavel_tecnico_id": u2})  # V10 AUT-043
    prt = _ok(_acao(client, "prototipo", prt, "ensaiar"))
    prt = _item(client, "prototipo", prt, "testes", metodo="Carga", criterio="50 kg por prateleira", resultado="APROVADO", evidencia="Laudo 1")
    prt = _ok(_acao(client, "prototipo", prt, "aprovar", h=h2))
    hom = _novo(client, "homologacao_solucao", {"titulo": "Compacta", "prototipo_id": prt["id"]})
    lan = _novo(client, "lancamento", {"titulo": "Lançamento Compacta", "produto_id": prod, "homologacao_id": hom["id"], "data_lancamento": str(HOJE)})
    _erro(_acao(client, "lancamento", lan, "publicar"), "não foi liberada")
    hom = _item(client, "homologacao_solucao", hom, "requisitos", requisito="Carga", verificado=True, evidencia="Laudo 1")
    hom = _ok(_acao(client, "homologacao_solucao", hom, "aprovar"))
    _ok(_acao(client, "homologacao_solucao", hom, "liberar"))
    assert _ok(_acao(client, "lancamento", lan, "publicar"))["estado"] == "PUBLICADO"


def test_pmo_beneficio_medido_e_risco_sem_duplicar(client):
    _, h2 = _segundo(client, "pmo2@erp.local")
    eu = client.get("/api/auth/me").json()["usuario"]["id"]
    ini = _novo(client, "iniciativa", {"titulo": "Novo showroom", "objetivo": "Aumentar visitas qualificadas", "patrocinador_id": eu,
                                       "dono_negocio_id": eu, "beneficio_esperado": "Mais 30% de visitas", "prioridade": "ALTA"})
    ini = _item(client, "iniciativa", ini, "alternativas", cenario="Reforma")
    ini = _ok(_acao(client, "iniciativa", ini, "avaliar"))
    ini = _ok(_acao(client, "iniciativa", ini, "priorizar", pontuacao=80))
    ini = _ok(_acao(client, "iniciativa", ini, "aprovar", h=h2))
    ini = _ok(_acao(client, "iniciativa", ini, "iniciar", projeto_codigo="TST-OB2"))
    ini = _item(client, "iniciativa", ini, "marcos", nome="Inauguração", data=str(HOJE), aceite=True)
    ini = _item(client, "iniciativa", ini, "beneficios", indicador="Visitas/mês", baseline=100, meta=130)
    ini = _ok(_acao(client, "iniciativa", ini, "entregar"))
    _erro(_acao(client, "iniciativa", ini, "medir"), "projeto entregue não comprova benefício")
    _novo(client, "risco_portfolio", {"titulo": "Atraso de fornecedor de vidro", "descricao": "Fornecedor único de vidro temperado",
                                      "probabilidade": 4, "impacto": 4, "areas": ["Obras"]})
    r = client.post(f"{X}/risco_portfolio", json={"dados": {"titulo": "atraso de fornecedor de vidro!", "descricao": "Mesmo risco visto por compras",
                                                            "probabilidade": 3, "impacto": 3, "areas": ["Compras"]}})
    _erro(r, "em vez de duplicar")


def test_inovacao_piloto_rollback_melhoria_posterior_e_licao_anonima(client):
    _, h2 = _segundo(client, "ino2@erp.local")
    exp = _novo(client, "experimento", {"titulo": "Agenda online", "problema": "Clientes desistem de agendar", "hipotese": "Agenda online aumenta visitas",
                                        "metrica_sucesso": "Visitas agendadas", "baseline": "40/mês", "limite_risco": "BAIXO",
                                        "inicio": str(HOJE), "fim": str(HOJE + timedelta(days=30))})
    pil = _novo(client, "piloto", {"titulo": "Piloto loja 1", "experimento_id": exp["id"], "area": "Showroom", "escopo": "Loja 1 por 2 semanas",
                                   "participantes": 20, "plano_rollback": "Desligar a agenda e voltar ao telefone"})
    _erro(_acao(client, "piloto", pil, "autorizar", h=h2), "consentimento")
    pil = _ok(client.put(f"{X}/piloto/{pil['id']}", json={"versao": pil["versao"], "dados": {**pil["dados"], "consentimento_participantes": True}}))
    _erro(_acao(client, "piloto", pil, "autorizar", h=h2), "matriz de riscos")  # V10 F10
    pil = _item(client, "piloto", pil, "riscos", risco="Cliente desiste", probabilidade=2, impacto=2, mitigacao="Voltar ao telefone")
    _erro(_acao(client, "piloto", pil, "autorizar"), "não o autoriza")
    pil = _ok(_acao(client, "piloto", pil, "autorizar", h=h2))
    mel = _novo(client, "melhoria", {"titulo": "Fila do caixa", "problema": "Fila longa no sábado", "acao": "Segundo caixa no sábado",
                                     "indicador": "Espera (min)", "baseline": 15, "meta": 5})
    mel = _ok(_acao(client, "melhoria", mel, "implantar"))
    _erro(_acao(client, "melhoria", mel, "verificar_eficaz", data_avaliacao=str(HOJE), resultado=4), "7 dias")
    lic = _novo(client, "licao_aprendida", {"titulo": "Medição com chuva", "contexto": "Obra com chuva forte, contato maria@x.com",
                                            "licao": "Remarcar medições com chuva", "recomendacao": "Checar previsão do tempo",
                                            "escopo": "EMPRESA", "anonimizada": True})
    lic = _ok(_acao(client, "licao_aprendida", lic, "validar"))
    _erro(_acao(client, "licao_aprendida", lic, "publicar"), "e-mail")


def test_ti_mudanca_de_banco_exige_backup_e_segregacao(client):
    _, h2 = _segundo(client, "ti2@erp.local")
    eu = client.get("/api/auth/me").json()["usuario"]["id"]
    m = _novo(client, "mudanca_ti", {"titulo": "Índice novo", "servico": "ERP", "solicitante_id": eu, "impacto": "MEDIO", "risco": "MEDIO",
                                     "plano_rollback": "Remover o índice criado", "envolve_banco": True})
    m = _ok(_acao(client, "mudanca_ti", m, "analisar"))
    m = _item(client, "mudanca_ti", m, "testes", caso="Consulta lenta", resultado="OK", evidencia="Plano de execução")
    m = _ok(_acao(client, "mudanca_ti", m, "testar"))
    _erro(_acao(client, "mudanca_ti", m, "autorizar"), "não autoriza")
    m = _ok(_acao(client, "mudanca_ti", m, "autorizar", h=h2))
    m = _item(client, "mudanca_ti", m, "deploys", versao="1.2", ambiente="PRODUCAO", resultado="SUCESSO")
    _erro(_acao(client, "mudanca_ti", m, "publicar"), "backup validado")
    # versão: a segunda gravação com a versão antiga recebe 409
    r = client.post(f"{X}/mudanca_ti/{m['id']}/acoes/publicar", json={"versao": m["versao"] - 1, "dados": {}})
    assert r.status_code == 409
