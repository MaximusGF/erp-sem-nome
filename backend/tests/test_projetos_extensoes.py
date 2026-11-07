"""Projetos — linha de base, entregável com versão e hash, aceite técnico antes do cliente, revisão por mudança e vínculos."""
import hashlib

from tests.test_projetos import HOJE, _cliente, _em_andamento, _erro, _eu, _ok, _segundo

P = "/api/projetos"


def _entrega(client, p, a1):
    ent = {"projeto_id": p["id"], "atividade_id": a1["id"], "entregavel": "Loja montada", "versao": "1",
           "data_entrega": str(HOJE), "responsavel_entrega_id": _eu(client), "aceitador": "Lojista",
           "criterio_aceite": "Vistoria sem pendências", "checkpoints": [{"criterio": "Elétrica", "evidencia": "laudo.pdf"}]}
    e = _ok(client.post(f"{P}/entregas", json=ent), 201)
    return _ok(client.post(f"{P}/entregas/{e['id']}/registrar"))


def test_linha_de_base_compara_com_o_cronograma_atual(client):
    p, a1 = _em_andamento(client)
    _erro(client.post(f"{P}/projetos/{p['id']}/linhas-base", json={"nome": "Inicial", "motivo": "curto"}), "10+")
    lb = _ok(client.post(f"{P}/projetos/{p['id']}/linhas-base", json={"nome": "Inicial", "motivo": "Aprovação do cronograma"}), 201)
    assert lb["linha_base"] == 1 and lb["maior_atraso_dias"] == 0
    lbs = _ok(client.get(f"{P}/projetos/{p['id']}/linhas-base"))
    from app.database import SessionLocal
    from app.modules.projetos.models import Atividade
    from datetime import timedelta
    with SessionLocal() as db:  # o cronograma andou: a atividade terminou 5 dias depois
        a = db.get(Atividade, a1["id"])
        a.fim_previsto = a.fim_previsto + timedelta(days=5)
        db.commit()
    cmp = _ok(client.get(f"{P}/linhas-base/{lbs[0]['id']}/comparacao"))
    assert cmp["maior_atraso_dias"] == 5 and cmp["atrasadas"] == 1


def test_aceite_tecnico_por_versao_do_arquivo_antes_do_cliente_e_revisao_por_mudanca(client):
    segundo_id, h2 = _segundo(client)
    p, a1 = _em_andamento(client)
    e = _entrega(client, p, a1)
    v1, v2 = b"%PDF as-built v1", b"%PDF as-built v2"
    _ok(client.post(f"{P}/entregas/{e['id']}/arquivos", files={"arquivo": ("asbuilt.pdf", v1, "application/pdf")}), 201)
    arqs = _ok(client.post(f"{P}/entregas/{e['id']}/arquivos", files={"arquivo": ("asbuilt.pdf", v2, "application/pdf")}), 201)
    assert [a["versao_arquivo"] for a in arqs["arquivos"]] == [1, 2]
    aceite = {"termo_assinado": "termo.pdf", "resultados": [{"id": e["checkpoints"][0]["id"], "resultado": "CONFORME"}]}
    _erro(client.post(f"{P}/entregas/{e['id']}/aceitar", json=aceite), "aceite técnico")
    # o responsável pela entrega não faz o próprio aceite técnico; hash da v1 não vale para a v2
    assert client.post(f"{P}/entregas/{e['id']}/aceite-tecnico", json={
        "resultado": "APROVADO", "parecer": "Conferido em campo", "sha256": hashlib.sha256(v2).hexdigest()}).status_code == 403
    r = client.post(f"{P}/entregas/{e['id']}/aceite-tecnico", json={
        "resultado": "APROVADO", "parecer": "Conferido em campo", "sha256": hashlib.sha256(v1).hexdigest()}, headers=h2)
    assert r.status_code == 409 and "versão 2" in r.text
    _ok(client.post(f"{P}/entregas/{e['id']}/aceite-tecnico", json={
        "resultado": "APROVADO", "parecer": "Conferido em campo, conforme projeto", "sha256": hashlib.sha256(v2).hexdigest()},
        headers=h2), 201)
    e = _ok(client.post(f"{P}/entregas/{e['id']}/aceitar", json=aceite))
    assert e["status"] == "ACEITA"
    _erro(client.post(f"{P}/entregas/{e['id']}/arquivos", files={"arquivo": ("x.pdf", b"%PDF", "application/pdf")}), "congelados")
    mud = {"projeto_id": p["id"], "solicitante": "Cliente", "descricao": "Trocar vitrine", "justificativa": "Pedido do lojista",
           "aprovacao_patrocinador": "Diretor, e-mail de 10/10",
           "itens": [{"entregavel": "Loja montada", "atividade_id": a1["id"], "custo_delta": 1000, "prazo_delta": 2}]}
    m = _ok(client.post(f"{P}/mudancas", json=mud), 201)
    _erro(client.post(f"{P}/entregas/{e['id']}/revisar", json={"mudanca_id": m["id"]}), "aprovada")
    _ok(client.post(f"{P}/mudancas/{m['id']}/submeter"))
    _ok(client.post(f"{P}/mudancas/{m['id']}/aprovar", headers=h2))
    n = _ok(client.post(f"{P}/entregas/{e['id']}/revisar", json={"mudanca_id": m["id"]}), 201)
    assert n["versao"] == "2" and n["status"] == "RASCUNHO"
    _erro(client.post(f"{P}/entregas/{e['id']}/revisar", json={"mudanca_id": m["id"]}), "já gerou revisão")
    hist = _ok(client.get(f"{P}/entregas/{e['id']}/arquivos"))
    assert hist["status"] == "ACEITA" and hist["revisoes"][0]["entrega_id"] == n["entrega_id"]


def test_projeto_com_varios_contratos_e_empresas(client):
    p, _ = _em_andamento(client)
    v = _ok(client.post(f"{P}/projetos/{p['id']}/empresas", json={"parceiro_id": _cliente(client), "papel": "CONTRATANTE",
                                                                   "inicio": str(HOJE)}), 201)
    assert v["empresas"][0]["papel"] == "CONTRATANTE"
    _erro(client.post(f"{P}/projetos/{p['id']}/empresas", json={"parceiro_id": _cliente(client), "papel": "CONTRATANTE",
                                                                 "inicio": str(HOJE)}), "já vinculada")
