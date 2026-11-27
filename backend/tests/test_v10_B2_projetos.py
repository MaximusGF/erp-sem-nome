"""V10 pacote B2 — V10-PROJ-04 propagação de atraso; AUT-035 eventos movem atividades/compromissos."""
from datetime import date, datetime, timedelta

from tests.test_projetos import HOJE, INICIO, _atividade, _em_andamento, _erro, _ok, _corpo_projeto  # noqa: F401

P = "/api/projetos"


def _par(client, **extra_a1):
    """A1 (já atrasada em relação ao previsto) → A2 (FS) → A3 (FS+2)."""
    p, a1 = None, None
    p = _ok(client.post(f"{P}/projetos", json=_corpo_projeto(client)), 201)
    a1 = _atividade(client, p["id"], "A1", 10000, fim_previsto=str(INICIO + timedelta(days=5)), **extra_a1)
    a2 = _atividade(client, p["id"], "A2", 10000, inicio_previsto=str(INICIO + timedelta(days=6)),
                    fim_previsto=str(INICIO + timedelta(days=15)),
                    dependencias=[{"antecessora_id": a1["id"], "tipo": "FS"}])
    a3 = _atividade(client, p["id"], "A3", 10000, inicio_previsto=str(INICIO + timedelta(days=18)),
                    fim_previsto=str(INICIO + timedelta(days=25)),
                    dependencias=[{"antecessora_id": a2["id"], "tipo": "FS", "defasagem_dias": 2}])
    _ok(client.post(f"{P}/projetos/{p['id']}/iniciar"))
    return p, a1, a2, a3


def _avisos(titulo_parte):
    from sqlalchemy import select
    from app.database import SessionLocal
    from app.modules.workflow.models import Notificacao
    with SessionLocal() as db:
        return [n for n in db.scalars(select(Notificacao)) if titulo_parte in n.titulo]


def test_atraso_na_conclusao_empurra_sucessoras_sem_tocar_na_linha_de_base_e_avisa_uma_vez(client):
    p, a1, a2, a3 = _par(client)
    _ok(client.post(f"{P}/projetos/{p['id']}/linhas-base", json={"nome": "Inicial", "motivo": "Aprovação do cronograma"}), 201)
    _ok(client.post(f"{P}/atividades/{a1['id']}/iniciar", json={"data": str(INICIO)}))
    antes = len(_avisos("cronograma replanejado"))
    _ok(client.post(f"{P}/atividades/{a1['id']}/concluir", json={"data": str(HOJE)}))  # 5 dias além do previsto
    b2 = _ok(client.get(f"{P}/atividades/{a2['id']}"))
    b3 = _ok(client.get(f"{P}/atividades/{a3['id']}"))
    assert b2["inicio_previsto"] == str(HOJE + timedelta(days=1))
    assert b2["fim_previsto"] == str(INICIO + timedelta(days=15) + timedelta(days=5))
    assert b3["inicio_previsto"] == str(INICIO + timedelta(days=18) + timedelta(days=5))  # em cascata
    assert len(_avisos("cronograma replanejado")) == antes + 1  # um aviso por replanejamento
    lbs = _ok(client.get(f"{P}/projetos/{p['id']}/linhas-base"))
    cmp = _ok(client.get(f"{P}/linhas-base/{lbs[0]['id']}/comparacao"))
    assert cmp["maior_atraso_dias"] >= 5  # a comparação mostra o desvio: a linha de base continua a original


def test_concluir_no_prazo_nao_move_nada_e_replanejar_antecessora_empurra(client):
    p, a1, a2, a3 = _par(client)
    antes = len(_avisos("cronograma replanejado"))
    _ok(client.post(f"{P}/atividades/{a1['id']}/iniciar", json={"data": str(INICIO)}))
    _ok(client.post(f"{P}/atividades/{a1['id']}/concluir", json={"data": str(INICIO + timedelta(days=4))}))
    assert _ok(client.get(f"{P}/atividades/{a2['id']}"))["inicio_previsto"] == str(INICIO + timedelta(days=6))
    assert len(_avisos("cronograma replanejado")) == antes
    # replanejar A2 para 3 dias depois empurra A3
    corpo = {"projeto_id": p["id"], "codigo": "A2", "descricao": "Atividade A2", "entregavel": "Entrega A2",
             "custo_previsto": 10000, "inicio_previsto": str(INICIO + timedelta(days=9)),
             "fim_previsto": str(INICIO + timedelta(days=22)), "dependencias": [{"antecessora_id": a1["id"], "tipo": "FS"}]}
    _ok(client.put(f"{P}/atividades/{a2['id']}", json=corpo))
    assert _ok(client.get(f"{P}/atividades/{a3['id']}"))["inicio_previsto"] == str(INICIO + timedelta(days=25))
    assert len(_avisos("cronograma replanejado")) == antes + 1


def test_atividade_iniciada_ou_erro_de_dependencia_continua_recusando(client):
    p, a1, a2, a3 = _par(client)
    _erro(client.post(f"{P}/atividades/{a2['id']}/iniciar", json={}), "antecessora a1")
    _erro(client.post(f"{P}/atividades", json={
        "projeto_id": p["id"], "codigo": "A9", "descricao": "Vinculada", "entregavel": "Entrega", "custo_previsto": 0,
        "origem_tipo": "ORDEM_COMPRA"}), "documento de origem")


# ---- AUT-035 ---------------------------------------------------------------------------------------------------

def _evento_oc(oc_id, nova):
    from sqlalchemy import select
    from app.database import SessionLocal
    from app.modules.core.models import Coligada
    from app.modules.integracoes.dominio import publicar_evento
    from app.modules.integracoes.reacoes import processar_agora
    with SessionLocal() as db:
        col = db.scalar(select(Coligada)).id
        publicar_evento(db, "supplier_eta_changed", "purchase_order", oc_id, 1, coligada_id=col,
                        dados={"oc": 77, "anterior": None, "nova": str(nova)})
        processar_agora(db, "supplier_eta_changed")
        db.commit()


def test_oc_reprogramada_desloca_atividade_vinculada_como_estimativa_e_avisa_o_gerente_uma_vez(client):
    p, a1, a2, a3 = _par(client, origem_tipo="ORDEM_COMPRA", origem_id=4321)
    antes = len(_avisos("cronograma replanejado"))
    nova = INICIO + timedelta(days=9)  # previsto era INICIO+5
    _evento_oc(4321, nova)
    b1 = _ok(client.get(f"{P}/atividades/{a1['id']}"))
    assert b1["fim_previsto"] == str(nova) and b1["previsao_estimada"] is True and b1["origem_id"] == 4321
    assert _ok(client.get(f"{P}/atividades/{a2['id']}"))["inicio_previsto"] == str(nova + timedelta(days=1))
    assert len(_avisos("cronograma replanejado")) == antes + 1
    _evento_oc(4321, nova)  # mesmo evento de novo: idempotente
    assert len(_avisos("cronograma replanejado")) == antes + 1


def test_oc_reprogramada_move_compromisso_do_dossie_e_ignora_oc_sem_vinculo(client):
    from sqlalchemy import select
    from app.database import SessionLocal
    from app.modules.inteligencia.models import Compromisso
    from tests.test_inteligencia import _comp, _dossie
    d = _dossie(client)
    c = _comp(client, d, "Entrega dos módulos da cozinha com romaneio assinado", 10)
    with SessionLocal() as db:
        cc = db.get(Compromisso, c["id"])
        cc.origem = {"tipo": "ORDEM_COMPRA", "id": 555}
        original = cc.prazo_vigente
        db.commit()
    _evento_oc(556, date.today() + timedelta(days=60))  # outra OC: nada acontece
    with SessionLocal() as db:
        assert db.get(Compromisso, c["id"]).prazo_vigente == original
    _evento_oc(555, date.today() + timedelta(days=60))
    with SessionLocal() as db:
        cc = db.get(Compromisso, c["id"])
        assert cc.prazo_vigente.date() == date.today() + timedelta(days=60)
        assert cc.historico[-1]["usuario"] == "sistema"


# ---- V10-PROJ-05: punch list do aceite e chamado no pós-venda ----------------------------------------------------

def _entrega_registrada(client, p, a1):
    from tests.test_projetos import _eu
    ent = {"projeto_id": p["id"], "atividade_id": a1["id"], "entregavel": "Loja montada", "versao": "1",
           "data_entrega": str(HOJE), "responsavel_entrega_id": _eu(client), "aceitador": "Lojista",
           "criterio_aceite": "Vistoria sem pendências", "checkpoints": [{"criterio": "Acabamento", "evidencia": "fotos.zip"}]}
    e = _ok(client.post(f"{P}/entregas", json=ent), 201)
    return _ok(client.post(f"{P}/entregas/{e['id']}/registrar"))


def test_aceite_com_ressalva_gera_chamado_no_pos_venda_e_assinatura_recusada_mantem_pendente(client):
    from tests.test_projetos import _eu
    p, a1 = _em_andamento(client)
    e = _entrega_registrada(client, p, a1)
    cp = e["checkpoints"][0]
    nao = [{"id": cp["id"], "resultado": "NAO_CONFORME"}]
    _erro(client.post(f"{P}/entregas/{e['id']}/aceitar", json={"com_ressalva": True, "resultados": nao,
          "ressalvas": [{"descricao": "Rejunte do piso", "prazo": str(HOJE + timedelta(days=10))}]}), "termo de entrega")
    assert _ok(client.get(f"{P}/entregas/{e['id']}"))["status"] == "ENTREGUE"  # assinatura recusada: segue pendente
    _erro(client.post(f"{P}/entregas/{e['id']}/aceitar", json={"termo_assinado": "t.pdf", "com_ressalva": True,
          "resultados": nao, "ressalvas": [{"descricao": "Rejunte do piso", "prazo": str(HOJE - timedelta(days=1))}]}), "prazo")
    _erro(client.post(f"{P}/entregas/{e['id']}/aceitar", json={"termo_assinado": "t.pdf", "resultados": nao,
          "ressalvas": [{"descricao": "Rejunte do piso", "prazo": str(HOJE)}]}), "aceite só com ressalva")
    e = _ok(client.post(f"{P}/entregas/{e['id']}/aceitar", json={
        "termo_assinado": "t.pdf", "com_ressalva": True, "resultados": nao,
        "ressalvas": [{"descricao": "Rejunte do piso", "responsavel_id": _eu(client),
                       "prazo": str(HOJE + timedelta(days=10))}]}))
    assert e["status"] == "ACEITA_COM_RESSALVA" and len(e["ressalvas"]) == 1
    r = e["ressalvas"][0]
    assert r["chamado_id"] and r["estado"] == "ABERTA"
    ch = _ok(client.get(f"/api/servicos/chamados/{r['chamado_id']}"))
    assert p["codigo"] in ch["assunto"] and "Rejunte do piso" in ch["descricao"]
    e = _ok(client.post(f"{P}/entregas/ressalvas/{r['id']}/resolver"))
    assert e["ressalvas"][0]["estado"] == "RESOLVIDA"
    _erro(client.post(f"{P}/entregas/ressalvas/{r['id']}/resolver"), "aberta")


def test_encerramento_recusa_ressalva_aberta_sem_chamado(client):
    from app.database import SessionLocal
    from app.modules.projetos.governanca import pendencias_bloqueantes
    from app.modules.projetos.models import EntregaRessalva, Projeto
    p, a1 = _em_andamento(client)
    e = _entrega_registrada(client, p, a1)
    cp = e["checkpoints"][0]
    _ok(client.post(f"{P}/entregas/{e['id']}/aceitar", json={
        "termo_assinado": "t.pdf", "com_ressalva": True, "pendencias": "Retoque da pintura",
        "resultados": [{"id": cp["id"], "resultado": "NAO_CONFORME"}]}))  # texto livre antigo vira ressalva
    with SessionLocal() as db:
        r = db.query(EntregaRessalva).filter_by(entrega_id=e["id"]).one()
        assert r.chamado_id and r.prazo >= HOJE
        pj = db.get(Projeto, p["id"])
        assert not any("ressalva" in x for x in pendencias_bloqueantes(db, pj))
        r.chamado_id = None  # sem destino no pós-venda
        db.commit()
        assert any("ressalva" in x for x in pendencias_bloqueantes(db, pj))
    e = _ok(client.post(f"{P}/entregas/ressalvas/{r.id}/transferir"))
    assert e["ressalvas"][0]["chamado_id"]
