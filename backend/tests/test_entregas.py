"""Entregas por módulo (claude-2 — 07/12/2026): núcleo comum com as particularidades de cada setor."""
from datetime import timedelta

from sqlalchemy import select

from app.database import SessionLocal
from app.modules.entregas.modulos import SETORES, TIPOS
from pentest_v10 import _empresa_atual, _usuario

E = "/api/entregas"
PAG = {"favorecido": "Marcenaria Silva", "valor": "1500.00", "vencimento": "2026-12-20"}


def _ok(r, codigo=200):
    assert r.status_code == codigo, r.text
    return r.json()


def _papel(client, codigo, modulo, gestor=False, sistema=None):
    p = SETORES[modulo][0]
    perms = {f"{p}_ENTREGAS": ["consultar", "incluir"],
             f"{p}_ENT_ATENDER": ["consultar", "triar", "atender"]}
    if gestor:
        perms.update({f"{p}_ENT_APROVAR": ["consultar", "aprovar"], f"{p}_ENT_CONFIG": ["consultar", "alterar"]})
    u, h, _ = _usuario(client, codigo, _empresa_atual(client), perms, sistema=sistema or SETORES[modulo][2])
    return u, h


def _colaborador(client, codigo):
    u, h, _ = _usuario(client, codigo, _empresa_atual(client), {"PAINEL": ["consultar"]})
    return u, h


def _pedido(client, h, modulo="financeiro", tipo="PAGAMENTO", campos=None, **extra):
    corpo = {"tipo_codigo": tipo, "titulo": "Pagar a marcenaria do showroom",
             "descricao": "Serviço de ajuste nos painéis do showroom, nota já recebida.",
             "campos_valores": PAG if campos is None else campos, **extra}
    return client.post(f"{E}/{modulo}/pedidos", headers=h, json=corpo)


def test_catalogo_padroes_e_perfis(client):
    from app.modules.seguranca.models import Perfil
    _, h = _colaborador(client, "COL1")
    cat = _ok(client.get(f"{E}/catalogo", headers=h))
    assert {x["modulo"] for x in cat} == set(SETORES)  # todo colaborador pede a qualquer setor
    fin = next(x for x in cat if x["modulo"] == "FINANCEIRO")
    assert [t["codigo"] for t in fin["tipos"]] == [t[0] for t in TIPOS["FINANCEIRO"]]
    assert any(c["chave"] == "valor" and c["tipo"] == "valor" for c in fin["tipos"][0]["campos"])
    with SessionLocal() as db:
        codigos = set(db.scalars(select(Perfil.codigo).where(Perfil.codigo.like("ENT_%"))))
    assert {f"ENT_{p}_ATEND" for p, _, _ in SETORES.values()} <= codigos
    assert {f"ENT_{p}_GESTOR" for p, _, _ in SETORES.values()} <= codigos
    me = _ok(client.get("/api/auth/me", headers=h))
    assert set(me["permissoes"]["FIN_ENTREGAS"]) == {"consultar", "incluir"} and "FIN_ENT_ATENDER" not in me["permissoes"]


def test_fluxo_completo_com_aprovacao_checklist_e_aceite(client):
    sol, h = _colaborador(client, "COL1")
    _, h2 = _colaborador(client, "COL2")
    _, h_at = _papel(client, "FINAT", "FINANCEIRO")
    _, h_ge = _papel(client, "FINGE", "FINANCEIRO", gestor=True)

    r = _pedido(client, h, campos={"favorecido": "Marcenaria Silva"})
    assert r.status_code == 422 and "Valor" in r.text and "Vencimento" in r.text  # campos do tipo
    p = _ok(_pedido(client, h), 201)
    assert p["numero"].startswith("ENT-FIN-") and p["status"] == "AGUARDANDO_TRIAGEM"  # sem gestor imediato cadastrado
    assert p["prazo_resposta"] and p["sla"]["resposta"] in ("NO_PRAZO", "EM_RISCO")
    pid, base = p["id"], f"{E}/financeiro/pedidos/{p['id']}"
    assert client.get(base, headers=h2).status_code == 404  # outro colaborador não vê
    assert [x["id"] for x in _ok(client.get(f"{E}/financeiro/pedidos", headers=h2))] == []
    assert client.get(f"{E}/financeiro/quadro", headers=h).status_code == 403

    _ok(client.post(f"{base}/assumir", headers=h_at))
    # pergunta pausa o prazo e volta para a triagem com a resposta
    assert client.post(f"{base}/perguntar", headers=h_at, json={"texto": "curto"}).status_code == 422
    q = _ok(client.post(f"{base}/perguntar", headers=h_at, json={"texto": "Qual o centro de custo do showroom?"}))
    assert q["status"] == "AGUARDANDO_SOLICITANTE" and q["pausado_em"] and q["sla"]["solucao"] == "PAUSADO"
    assert client.post(f"{base}/responder", headers=h2, json={"texto": "x"}).status_code == 404
    q = _ok(client.post(f"{base}/responder", headers=h, json={"texto": "Centro 4.2 — Showroom Manaus"}))
    assert q["status"] == "EM_TRIAGEM" and q["pausado_em"] is None

    # pagamento exige o gestor do setor: o atendente só recomenda
    a = _ok(client.post(f"{base}/decidir", headers=h_at, json={"decisao": "APROVAR", "criticidade": "ALTA",
                                                                "urgencia": "ALTA"}))
    assert a["status"] == "AGUARDANDO_APROVACAO" and a["prioridade"] == "ALTA"
    assert client.post(f"{base}/aprovacao", headers=h_at, json={"aprovado": True}).status_code == 403
    fila = _ok(client.get(f"{E}/financeiro/aprovacoes", headers=h_ge))
    assert [x["id"] for x in fila["pedidos"]] == [pid] and "FINGE" in fila["aprovadores"]
    a = _ok(client.post(f"{base}/aprovacao", headers=h_ge, json={"aprovado": True, "parecer": "Dentro do orçamento"}))
    assert a["status"] == "NA_FILA" and a["aprovador"] == "FINGE"

    # quadro: inicia, checklist obrigatório antes de entregar
    q = _ok(client.get(f"{E}/financeiro/quadro", headers=h_at))
    assert [x["id"] for x in next(c for c in q["colunas"] if c["status"] == "NA_FILA")["itens"]] == [pid]
    a = _ok(client.post(f"{base}/iniciar", headers=h_at, json={}))
    assert a["status"] == "EM_ANDAMENTO" and a["responsavel"] == "FINAT"
    r = client.post(f"{base}/entregar", headers=h_at, json={"texto": "Pagamento agendado para o dia 20"})
    assert r.status_code == 422 and "checklist" in r.text and "Comprovante anexado" in r.text
    total = len(a["checklist"])
    a = _ok(client.put(f"{base}/checklist", headers=h_at, json={"feitos": list(range(total))}))
    assert all(i["feito"] for i in a["checklist"])
    a = _ok(client.post(f"{base}/entregar", headers=h_at, json={"texto": "Pagamento agendado para o dia 20, comprovante anexo"}))
    assert a["status"] == "EM_VALIDACAO" and a["entregue_em"]

    # quem pediu reabre ou aceita com nota
    assert client.post(f"{base}/aceite", headers=h_at, json={"aceito": True, "satisfacao": 5}).status_code == 403
    assert client.post(f"{base}/aceite", headers=h, json={"aceito": True}).status_code == 422
    a = _ok(client.post(f"{base}/aceite", headers=h, json={"aceito": False, "comentario": "Faltou o comprovante no e-mail"}))
    assert a["status"] == "EM_ANDAMENTO" and a["reaberto_vezes"] == 1
    _ok(client.post(f"{base}/entregar", headers=h_at, json={"texto": "Comprovante reenviado por e-mail"}))
    a = _ok(client.post(f"{base}/aceite", headers=h, json={"aceito": True, "satisfacao": 5, "comentario": "Ótimo"}))
    assert a["status"] == "CONCLUIDO" and a["satisfacao"] == 5
    assert [h_["para"] for h_ in a["historico"]][-1] == "CONCLUIDO"

    pn = _ok(client.get(f"{E}/financeiro/painel", headers=h_at))
    assert pn["concluidos"] == 1 and pn["satisfacao"] == 5 and pn["reabertos"] == 1 and pn["por_tipo"]["Pagamento"] == 1
    meus = _ok(client.get(f"{E}/meus", headers=h))
    assert [x["numero"] for x in meus["meus"]] == [p["numero"]]


def test_encaminhar_duplicado_rejeitar_cancelar_e_aceite_automatico(client):
    _, h = _colaborador(client, "COL1")
    _, h_cmp = _papel(client, "CMPAT", "COMPRAS")
    _, h_fin = _papel(client, "FINAT", "FINANCEIRO")
    req = {"item": "Parafusos e dobradiças", "quantidade": "200", "data_necessaria": "2026-12-30"}
    p = _ok(client.post(f"{E}/compras/pedidos", headers=h, json={
        "tipo_codigo": "REQUISICAO_COMPRA", "titulo": "Comprar ferragens para a montagem",
        "descricao": "Acabou o estoque de ferragens para as montagens da semana.", "campos_valores": req}), 201)
    base = f"{E}/compras/pedidos/{p['id']}"
    # encaminhar: vira pedido no outro setor, com a origem ligada
    r = _ok(client.post(f"{base}/decidir", headers=h_cmp, json={
        "decisao": "ENCAMINHAR", "modulo_destino": "FINANCEIRO", "tipo_destino": "CONSULTA_FINANCEIRA",
        "parecer": "É reembolso, não compra"}))
    assert r["status"] == "ENCAMINHADO" and r["ligados"]["encaminhado_para"]["modulo"] == "FINANCEIRO"
    novo = _ok(client.get(f"{E}/financeiro/pedidos/{r['ligados']['encaminhado_para']['id']}", headers=h_fin))
    assert novo["status"] == "AGUARDANDO_TRIAGEM" and novo["ligados"]["origem"]["numero"] == p["numero"]
    # duplicado e rejeitado
    d = _ok(client.post(f"{E}/financeiro/pedidos", headers=h, json={
        "tipo_codigo": "CONSULTA_FINANCEIRA", "titulo": "Reembolso das ferragens",
        "descricao": "Mesma coisa do pedido de compras de ferragens.", "campos_valores": {"assunto": "reembolso"}}), 201)
    dd = _ok(client.post(f"{E}/financeiro/pedidos/{d['id']}/decidir", headers=h_fin,
                         json={"decisao": "DUPLICADO", "duplicado_de_id": novo["id"]}))
    assert dd["status"] == "DUPLICADO" and dd["ligados"]["duplicado_de"]["id"] == novo["id"]
    assert client.post(f"{E}/financeiro/pedidos/{novo['id']}/decidir", headers=h_fin,
                       json={"decisao": "REJEITAR", "parecer": "curto"}).status_code == 422
    # cancelar: só quem pediu, antes do trabalho começar
    c = _ok(client.post(f"{E}/financeiro/pedidos", headers=h, json={
        "tipo_codigo": "CONSULTA_FINANCEIRA", "titulo": "Segunda via de boleto",
        "descricao": "Preciso da segunda via do boleto do cliente X.", "campos_valores": {"assunto": "boleto"}}), 201)
    assert client.post(f"{E}/financeiro/pedidos/{c['id']}/cancelar", headers=h_fin, json={"texto": "x"}).status_code == 403
    assert _ok(client.post(f"{E}/financeiro/pedidos/{c['id']}/cancelar", headers=h, json={"texto": "Já resolvi"}))[
        "status"] == "CANCELADO"
    # aceite automático depois dos dias configurados, pela rotina do agendador
    _ok(client.post(f"{E}/financeiro/pedidos/{novo['id']}/decidir", headers=h_fin, json={"decisao": "APROVAR"}))
    _ok(client.post(f"{E}/financeiro/pedidos/{novo['id']}/iniciar", headers=h_fin, json={}))
    _ok(client.put(f"{E}/financeiro/pedidos/{novo['id']}/checklist", headers=h_fin, json={"feitos": [0, 1]}))
    _ok(client.post(f"{E}/financeiro/pedidos/{novo['id']}/entregar", headers=h_fin, json={"texto": "Reembolso feito no dia 10"}))
    from app.modules.entregas.models import PedidoEntrega
    from app.modules.entregas.service import verificar_prazos
    with SessionLocal() as db:
        x = db.get(PedidoEntrega, novo["id"])
        x.entregue_em = x.entregue_em - timedelta(days=6)
        db.commit()
        assert "1 pedido(s) concluído(s)" in verificar_prazos(db)
    fim = _ok(client.get(f"{E}/financeiro/pedidos/{novo['id']}", headers=h))
    assert fim["status"] == "CONCLUIDO" and fim["aceite_automatico"] is True


def test_configuracao_do_setor_e_wip(client):
    _, h_at = _papel(client, "RHAT", "RH")
    _, h_ge = _papel(client, "RHGE", "RH", gestor=True)
    _, h = _colaborador(client, "COL1")
    cfg = _ok(client.get(f"{E}/rh/configuracao", headers=h_ge))
    assert cfg["pode_alterar"] and {t["codigo"] for t in cfg["tipos"]} >= {"FERIAS", "VAGA"}
    assert client.get(f"{E}/rh/configuracao", headers=h_at).status_code == 403
    tipo = {"codigo": "CRACHA", "nome": "Crachá novo", "exige_gestor": False, "exige_aprovacao": False,
            "sla_resposta_horas": 4, "sla_solucao_horas": 48,
            "campos": [{"chave": "motivo", "rotulo": "Motivo", "tipo": "opcao", "opcoes": ["Perda", "Troca"]}],
            "checklist": ["Foto recebida", "Crachá impresso"]}
    assert client.put(f"{E}/rh/tipos/CRACHA", headers=h_at, json=tipo).status_code == 403
    cfg = _ok(client.put(f"{E}/rh/tipos/CRACHA", headers=h_ge, json=tipo))
    assert any(t["codigo"] == "CRACHA" for t in cfg["tipos"])
    assert any(t["codigo"] == "CRACHA" for s in _ok(client.get(f"{E}/catalogo", headers=h)) if s["modulo"] == "RH"
               for t in s["tipos"])
    _ok(client.put(f"{E}/rh/configuracao", headers=h_ge, json={"wip_andamento": 1, "dias_aceite_automatico": 3,
                                                                 "orientacao": "Pedidos ao RH respondidos em até 1 dia."}))
    ids = []
    for i in range(2):
        p = _ok(client.post(f"{E}/rh/pedidos", headers=h, json={"tipo_codigo": "CRACHA", "titulo": f"Crachá número {i}",
                                                               "descricao": "Perdi meu crachá na loja ontem.",
                                                               "campos_valores": {"motivo": "Perda"}}), 201)
        _ok(client.post(f"{E}/rh/pedidos/{p['id']}/decidir", headers=h_at, json={"decisao": "APROVAR"}))
        ids.append(p["id"])
    _ok(client.post(f"{E}/rh/pedidos/{ids[0]}/iniciar", headers=h_at, json={}))
    r = client.post(f"{E}/rh/pedidos/{ids[1]}/iniciar", headers=h_at, json={})
    assert r.status_code == 422 and "limite 1" in r.text  # limite de pedidos em andamento do setor


def test_tipo_com_gestor_imediato_passa_por_ele(client):
    """Reembolso passa pelo gestor imediato de quem pede (cadastro do RH) antes de chegar ao setor."""
    from test_folha_apoio import funcionario
    from test_gestor_imediato import _novo_funcionario
    from test_v10_D2_ponto import _vincular
    carlos = funcionario(client, "0001")
    _uc, hc = _vincular(client, carlos, "ENTCARLOS")
    ana = funcionario(client, "0002")
    ua, ha = _vincular(client, ana, "ENTANA")
    assert client.put(f"/api/folha/gestores/{carlos['id']}", json={"gestor_id": ana["id"],
                                                                   "motivo": "Supervisora do turno"}).status_code == 200
    _, h_at = _papel(client, "FINAT", "FINANCEIRO")
    reemb = {"valor": "80.50", "data_despesa": "2026-12-01", "motivo": "Táxi para visita ao cliente"}
    p = _ok(client.post(f"{E}/financeiro/pedidos", headers=hc, json={
        "tipo_codigo": "REEMBOLSO", "titulo": "Reembolso do táxi da visita", "descricao": "Táxi de ida e volta ao cliente.",
        "campos_valores": reemb}), 201)
    assert p["status"] == "AGUARDANDO_GESTOR" and p["gestor_id"] == ua["id"]
    base = f"{E}/financeiro/pedidos/{p['id']}"
    assert client.post(f"{base}/assumir", headers=h_at).status_code == 422  # ainda não chegou ao setor
    assert client.post(f"{base}/gestor", headers=hc, json={"aprovado": True}).status_code == 403  # quem pediu não aprova
    assert [x["id"] for x in _ok(client.get(f"{E}/meus", headers=ha))["para_aprovar"]] == [p["id"]]
    r = _ok(client.post(f"{base}/gestor", headers=ha, json={"aprovado": True, "parecer": "Visita combinada comigo"}))
    assert r["status"] == "AGUARDANDO_TRIAGEM" and r["gestor_decidido_em"]
    assert _ok(client.post(f"{base}/assumir", headers=h_at))["status"] == "EM_TRIAGEM"


def test_setor_com_modulo_desligado_nao_recebe_pedidos(client):
    """Módulo desligado na filial: o setor some do catálogo, não recebe pedido nem encaminhamento; o que já existe
    continua consultável e quem pediu ainda responde, aceita ou cancela."""
    from test_modulos_empresa import _desligar
    filial = client.get("/api/auth/me").json()["filiais"][0]["id"]
    _, h = _colaborador(client, "COL1")
    h = {**h, "X-Filial-Id": str(filial)}
    _, h_cmp = _papel(client, "CMPAT", "COMPRAS")
    h_cmp = {**h_cmp, "X-Filial-Id": str(filial)}
    antes = _ok(_pedido(client, h), 201)  # pedido ao Financeiro antes de desligar
    _desligar(client, filial, "FINANCEIRO")
    _desligar(client, filial, "RH")  # mais de um desligado ao mesmo tempo
    cat = {x["modulo"] for x in _ok(client.get(f"{E}/catalogo", headers=h))}
    assert "FINANCEIRO" not in cat and "RH" not in cat and {"COMPRAS", "COMERCIAL", "FISCAL"} <= cat
    r = _pedido(client, h)
    assert r.status_code in (403, 422) and "não está em uso" in r.text
    # o pedido antigo continua visível e quem pediu ainda pode cancelar
    assert _ok(client.get(f"{E}/financeiro/pedidos/{antes['id']}", headers=h))["status"] == "AGUARDANDO_TRIAGEM"
    assert _ok(client.post(f"{E}/financeiro/pedidos/{antes['id']}/cancelar", headers=h, json={"texto": "Desligaram"}))[
        "status"] == "CANCELADO"
    # compras não encaminha para um setor desligado
    req = {"item": "Cadeiras", "quantidade": "4", "data_necessaria": "2026-12-30"}
    p = _ok(client.post(f"{E}/compras/pedidos", headers=h, json={
        "tipo_codigo": "REQUISICAO_COMPRA", "titulo": "Comprar cadeiras para a loja", "descricao": "Quatro cadeiras novas.",
        "campos_valores": req}), 201)
    r = client.post(f"{E}/compras/pedidos/{p['id']}/decidir", headers=h_cmp, json={
        "decisao": "ENCAMINHAR", "modulo_destino": "FINANCEIRO", "tipo_destino": "PAGAMENTO"})
    assert r.status_code == 422 and "não está em uso" in r.text
    # religado, volta a receber
    _desligar(client, filial, "FINANCEIRO", ligar=True)
    assert "FINANCEIRO" in {x["modulo"] for x in _ok(client.get(f"{E}/catalogo", headers=h))}
    assert _pedido(client, h).status_code == 201
