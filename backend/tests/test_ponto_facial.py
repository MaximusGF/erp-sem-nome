"""Ponto facial (claude-2) — piloto: cadastro do rosto, prova de vida (um giro sorteado), tablet que reconhece quem é,
4 batidas, almoço por área e reajuste gestor → RH.

O aparelho envia fotos; o servidor analisa com OpenCV (visao.py). Nos testes de regra, `visao.analisar` é trocado por um
simulador: cada "foto" diz de quem é o rosto e para onde está virado. O OpenCV de verdade é testado à parte."""
import base64
import json
import math
import random

import pytest

from app.modules.ponto_facial import visao
from test_folha_apoio import funcionario
from test_v10_D2_ponto import _registrador, _vincular

P = "/api/folha/ponto-facial"


def _pessoa(semente):
    r = random.Random(semente)
    v = [r.uniform(-0.15, 0.15) for _ in range(128)]
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v]


A, B = _pessoa(1), _pessoa(2)
PESSOAS = {"A": A, "B": B, "GEMEA": [x + 0.004 for x in A], "ESTRANHO": [-x for x in A]}


def _simulado(jpeg: bytes):
    d = json.loads(jpeg[3:].decode())
    if d.get("p") is None:
        return None
    r = random.Random(d["n"])
    v = [x + r.uniform(-0.01, 0.01) for x in PESSOAS[d["p"]]]
    n = math.sqrt(sum(x * x for x in v))
    return visao.Analise(giro=d["g"], vetor=[x / n for x in v], largura=0.4, rostos=1, confianca=0.95,
                         real=d.get("r", 0.95) if abs(d["g"]) < 0.15 else None)


@pytest.fixture(autouse=True)
def opencv_simulado(monkeypatch):
    monkeypatch.setattr(visao, "analisar", _simulado)


def _foto(pessoa, giro, n, real=0.95):
    return "data:image/jpeg;base64," + base64.b64encode(
        b"\xff\xd8\xff" + json.dumps({"p": pessoa, "g": giro, "n": str(n), "r": real}).encode()).decode()


def _quadros(d, pessoa="A", semente=0, frente=3, quem_vira=None, giro=0.35, lado=None, real=0.95):
    """~3 s de câmera: olha de frente, vira para o lado pedido, volta. `real`: nota do MiniFASNet nas fotos de frente."""
    lado = lado or d["acao"]
    g = giro if lado == "ESQUERDA" else -giro
    return ([_foto(pessoa, 0.02, f"{semente}-f{i}", real) for i in range(frente)]
            + [_foto(quem_vira or pessoa, g, f"{semente}-g")]
            + [_foto(pessoa, -0.03, f"{semente}-v", real)])


@pytest.fixture
def piloto(monkeypatch):
    monkeypatch.setenv("PONTO_FACIAL_ATIVO", "true")
    monkeypatch.setenv("PONTO_FACIAL_PESSOAL", "true")  # bater pelo próprio aparelho (no piloto real, só no tablet)


@pytest.fixture
def tablet(monkeypatch):
    monkeypatch.setenv("PONTO_FACIAL_ATIVO", "true")
    monkeypatch.delenv("PONTO_FACIAL_PESSOAL", raising=False)


def _desafio(client, h, finalidade):
    r = client.post(f"{P}/desafios", json={"finalidade": finalidade}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def _cadastrar(client, h, pessoa="A", semente=10):
    d = _desafio(client, h, "CADASTRO")
    return client.post(f"{P}/cadastro", headers=h, json={"nonce": d["nonce"], "aceite_termo": True,
                                                        "quadros": _quadros(d, pessoa, semente, frente=5)})


def _marcar(client, h, pessoa="A", semente=20, tipo=None, **kw):
    d = _desafio(client, h, "MARCACAO")
    corpo = {"nonce": d["nonce"], "quadros": _quadros(d, pessoa, semente, **kw)}
    if tipo:
        corpo["tipo_batida"] = tipo
    return client.post(f"{P}/marcar", headers=h, json=corpo)


def _colaborador(client, codigo, matricula):
    f = funcionario(client, matricula)
    _u, cab = _vincular(client, f, codigo)
    return f, cab


def test_desligado_por_padrao(client):
    _f, h = _colaborador(client, "FACEOFF", "0001")
    assert client.get(f"{P}/meu", headers=h).json()["ativo"] is False
    assert client.post(f"{P}/desafios", json={"finalidade": "CADASTRO"}, headers=h).status_code == 422


def test_meu_rosto_bate_o_ponto_e_o_de_outra_pessoa_nao(client, piloto):
    f, h = _colaborador(client, "FACEA", "0001")
    _registrador(client, f["filial_id"], "SIMFACE000000001")
    meu = client.get(f"{P}/meu", headers=h).json()
    assert meu["vinculado"] and not meu["cadastrado"] and meu["pode_cadastrar"] and "LGPD" in meu["termo"]
    d = _desafio(client, h, "CADASTRO")
    assert d["acao"] in ("ESQUERDA", "DIREITA") and d["quadros_frente"] == 5
    r = client.post(f"{P}/cadastro", headers=h, json={"nonce": d["nonce"], "quadros": _quadros(d, "A", 1, frente=5)})
    assert r.status_code == 422 and "termo" in r.text
    r = _cadastrar(client, h)
    assert r.status_code == 200 and r.json()["resultado"] == "CADASTRADA", r.text
    ok = _marcar(client, h)
    assert ok.status_code == 200, ok.text
    assert ok.json()["resultado"] == "APROVADA" and ok.json()["ponto"]["estado"] == "CONFIRMADA"
    assert ok.json()["ponto"]["comprovante_ref"] and ok.json()["distancia"] < ok.json()["limiar"]
    outro = _marcar(client, h, pessoa="B", semente=30)
    assert outro.json()["resultado"] == "ROSTO_DIFERENTE" and "ponto" not in outro.json()
    assert outro.json()["distancia"] > outro.json()["limiar"]
    assert len(client.get("/api/folha/portal/ponto/comprovantes", headers=h).json()) == 1
    ts = client.get(f"{P}/tentativas").json()
    assert {t["resultado"] for t in ts} >= {"CADASTRADA", "APROVADA", "ROSTO_DIFERENTE"}
    recusa = next(t for t in ts if t["resultado"] == "ROSTO_DIFERENTE")
    foto = client.get(f"{P}/tentativas/{recusa['id']}/foto")
    assert foto.status_code == 200 and foto.headers["content-type"] == "image/jpeg"
    assert client.get(f"{P}/tentativas", headers=h).status_code == 403
    assert client.get(f"{P}/biometrias").json()[0]["estado"] == "ATIVA"


def test_prova_de_vida_desafio_e_reenvio(client, piloto):
    f, h = _colaborador(client, "FACEB", "0001")
    _registrador(client, f["filial_id"], "SIMFACE000000002")
    assert _cadastrar(client, h).json()["resultado"] == "CADASTRADA"
    # foto parada (não gira) e giro para o lado errado não passam
    contrario = {"ESQUERDA": "DIREITA", "DIREITA": "ESQUERDA"}
    assert _marcar(client, h, semente=40, giro=0.05).json()["resultado"] == "SEM_PROVA_DE_VIDA"
    d = _desafio(client, h, "MARCACAO")
    r = client.post(f"{P}/marcar", headers=h, json={"nonce": d["nonce"],
                                                    "quadros": _quadros(d, "A", 41, lado=contrario[d["acao"]])})
    assert r.json()["resultado"] == "SEM_PROVA_DE_VIDA" and "lado pedido" in r.json()["mensagem"]
    # sem rosto de frente suficiente
    d = _desafio(client, h, "MARCACAO")
    sem = [_foto(None, 0, "x1"), _foto(None, 0, "x2"), _foto("A", 0.4, "x3")]
    assert client.post(f"{P}/marcar", headers=h, json={"nonce": d["nonce"], "quadros": sem}).json()["resultado"] == \
        "SEM_PROVA_DE_VIDA"
    # foto da pessoa de frente e outra cabeça virando: recusado
    r = _marcar(client, h, semente=42, quem_vira="B").json()
    assert r["resultado"] == "CAPTURA_INCONSISTENTE" and "virou" in r["mensagem"]
    # aprovado; o mesmo desafio e as mesmas fotos não servem de novo
    d = _desafio(client, h, "MARCACAO")
    fotos = _quadros(d, "A", 77)
    assert client.post(f"{P}/marcar", headers=h, json={"nonce": d["nonce"], "quadros": fotos}).json()["resultado"] == "APROVADA"
    assert client.post(f"{P}/marcar", headers=h, json={"nonce": d["nonce"], "quadros": _quadros(d, "A", 78)}).json()[
        "resultado"] == "DESAFIO_INVALIDO"
    d2 = _desafio(client, h, "MARCACAO")
    assert client.post(f"{P}/marcar", headers=h, json={"nonce": d2["nonce"], "quadros": fotos}).json()["resultado"] == "REPETIDA"
    # fotos que não são JPEG, ou poucas fotos: recusado na entrada
    d3 = _desafio(client, h, "MARCACAO")
    png = "data:image/png;base64," + base64.b64encode(b"\x89PNG" + b"0" * 50).decode()
    assert client.post(f"{P}/marcar", headers=h, json={"nonce": d3["nonce"], "quadros": [png] * 3}).status_code == 422
    assert client.post(f"{P}/marcar", headers=h, json={"nonce": d3["nonce"], "quadros": fotos[:2]}).status_code == 422
    # desafio de outro usuário não serve
    _g, h2 = _colaborador(client, "FACEC", "0002")
    alheio = _desafio(client, h2, "CADASTRO")
    r = client.post(f"{P}/marcar", headers=h, json={"nonce": alheio["nonce"], "quadros": _quadros(alheio, "A", 90)})
    assert r.json()["resultado"] == "DESAFIO_INVALIDO"


def test_recadastro_so_com_rh_e_bloqueio_por_tentativas(client, piloto):
    f, h = _colaborador(client, "FACED", "0001")
    _registrador(client, f["filial_id"], "SIMFACE000000003")
    assert _cadastrar(client, h).json()["resultado"] == "CADASTRADA"
    assert client.post(f"{P}/desafios", json={"finalidade": "CADASTRO"}, headers=h).status_code == 422
    # o colaborador NÃO exclui a própria biometria: pede ao RH (LGPD), e quem exclui é o RH
    assert client.delete(f"{P}/meu", headers=h).status_code == 405
    r = client.post(f"{P}/meu/pedir-exclusao", headers=h, json={"motivo": "Não quero mais usar o rosto"})
    assert r.status_code == 200, r.text
    assert client.get(f"{P}/meu", headers=h).json()["cadastrado"] is True
    avisos = client.get("/api/workflow/notificacoes").json()["itens"]
    assert any("exclusão da biometria" in a["titulo"] for a in avisos)
    bio = next(b for b in client.get(f"{P}/biometrias").json() if b["funcionario_id"] == f["id"])
    assert client.post(f"{P}/biometrias/{bio['id']}/revogar", headers=h, json={"motivo": "teste"}).status_code == 403
    assert client.post(f"{P}/biometrias/{bio['id']}/revogar", json={"motivo": "Exclusão pedida pelo colaborador",
                                                                    "liberar_recadastro": False}).status_code == 200
    assert client.get(f"{P}/meu", headers=h).json()["pode_cadastrar"] is False
    assert client.post(f"{P}/desafios", json={"finalidade": "MARCACAO"}, headers=h).status_code == 422
    assert client.post(f"{P}/biometrias/{bio['id']}/revogar", json={"motivo": "Novo cadastro autorizado",
                                                                    "liberar_recadastro": True}).status_code == 200
    assert _cadastrar(client, h, semente=11).json()["resultado"] == "CADASTRADA"
    for i in range(5):
        assert _marcar(client, h, pessoa="B", semente=100 + i).json()["resultado"] == "ROSTO_DIFERENTE"
    r = client.post(f"{P}/desafios", json={"finalidade": "MARCACAO"}, headers=h)
    assert r.status_code == 422 and "15 minutos" in r.text


def test_cadastro_do_motor_anterior_pede_novo_cadastro(client, piloto):
    from app.database import SessionLocal
    from app.modules.ponto_facial.models import BiometriaFacial
    f, h = _colaborador(client, "FACEVELHO", "0001")
    assert _cadastrar(client, h).json()["resultado"] == "CADASTRADA"
    with SessionLocal() as db:
        b = db.query(BiometriaFacial).filter_by(funcionario_id=f["id"]).one()
        b.versao_modelo = "face-api 1.7.15 / recognition-128"
        db.commit()
    meu = client.get(f"{P}/meu", headers=h).json()
    assert meu["cadastrado"] is False and meu["pode_cadastrar"] is True
    assert _cadastrar(client, h, semente=12).json()["resultado"] == "CADASTRADA"
    estados = sorted(b["estado"] for b in client.get(f"{P}/biometrias").json() if b["funcionario_id"] == f["id"])
    assert estados == ["ATIVA", "REVOGADA"]


def test_biometria_nao_entra_em_consulta_sql(client):
    from test_consultas_modulos_claude2 import _modulo_de, _previa
    dic = client.get("/api/consultas/dicionario").json()
    tabelas = {"rh_biometrias_faciais", "rh_ponto_facial_desafios", "rh_ponto_facial_tentativas"}
    assert not tabelas & set(_modulo_de(dic))
    for t in tabelas:
        r = _previa(client, f"SELECT * FROM {t}")
        assert r.status_code in (403, 422), r.text


# ---- jornada: 4 batidas, tempo de almoço por área/cargo, reajuste gestor → RH, indicadores -----------------------

def _bater(client, h, semente, tipo=None):
    r = _marcar(client, h, semente=semente, tipo=tipo)
    assert r.status_code == 200 and r.json()["resultado"] == "APROVADA", r.text
    return r.json()


def _gestor_da_area(client, f_colab):
    """Ana (0002) vira responsável pelo departamento do Carlos (0001), com usuário vinculado."""
    from app.database import SessionLocal
    from app.modules.folha.models import Departamento
    ana = funcionario(client, "0002")
    _u, hg = _vincular(client, ana, "GESTORAREA")
    with SessionLocal() as db:
        db.get(Departamento, f_colab["departamento_id"]).responsavel_id = ana["id"]
        db.commit()
    return hg


def test_quatro_batidas_e_almoco_pela_regra_da_area(client, piloto):
    f, h = _colaborador(client, "FACEJOR", "0001")
    _registrador(client, f["filial_id"], "SIMFACE000000010")
    assert _cadastrar(client, h).json()["resultado"] == "CADASTRADA"
    hoje = client.get(f"{P}/meu", headers=h).json()["hoje"]
    assert [b["tipo"] for b in hoje["batidas"]] == ["ENTRADA", "SAIDA_ALMOCO", "VOLTA_ALMOCO", "SAIDA"]
    assert hoje["proxima"] == "ENTRADA" and hoje["intervalo"]["minutos"] == 60
    hg = _gestor_da_area(client, f)
    corpo = {"departamento_id": f["departamento_id"], "cargo_id": f["cargo_id"], "minutos": 15,
             "motivo": "Estagiários da área: almoço de 15 minutos"}
    assert client.post(f"{P}/regras", headers=h, json=corpo).status_code == 422
    r = client.post(f"{P}/regras", headers=hg, json=corpo)
    assert r.status_code == 201 and r.json()["estado"] == "PENDENTE", r.text
    assert client.get(f"{P}/meu", headers=h).json()["hoje"]["intervalo"]["minutos"] == 60
    assert client.post(f"{P}/regras/{r.json()['id']}/decidir", headers=hg,
                       json={"aprovar": True, "parecer": "ok gestor"}).status_code == 403
    ok = client.post(f"{P}/regras/{r.json()['id']}/decidir", json={"aprovar": True, "parecer": "Aprovado pelo RH"})
    assert ok.status_code == 200 and ok.json()["estado"] == "APROVADA", ok.text
    assert client.get(f"{P}/meu", headers=h).json()["hoje"]["intervalo"]["minutos"] == 15
    assert _bater(client, h, 200)["tipo_batida"] == "ENTRADA"
    assert _bater(client, h, 210)["tipo_batida"] == "SAIDA_ALMOCO"
    volta = _bater(client, h, 220)
    assert volta["tipo_batida"] == "VOLTA_ALMOCO" and volta["intervalo_previsto"] == 15 and volta["aviso"]
    assert _bater(client, h, 230)["tipo_batida"] == "SAIDA"
    assert _bater(client, h, 240)["tipo_batida"] == "EXTRA"
    hoje = client.get(f"{P}/meu", headers=h).json()["hoje"]
    assert all(b["origem"] == "ROSTO" for b in hoje["batidas"]) and hoje["proxima"] == "EXTRA"
    area = next(i for i in client.get(f"{P}/indicadores").json() if i["departamento_id"] == f["departamento_id"])
    assert area["batidas"] == 5 and area["intervalos_curtos"] == 1


def test_batida_esquecida_vai_ao_gestor_e_depois_ao_rh(client, piloto):
    from datetime import date, datetime, timedelta
    f, h = _colaborador(client, "FACEESQ", "0001")
    _registrador(client, f["filial_id"], "SIMFACE000000011")
    assert _cadastrar(client, h).json()["resultado"] == "CADASTRADA"
    hg = _gestor_da_area(client, f)
    ontem = date.today() - timedelta(days=1)
    pedido = {"tipo": "ESQUECIMENTO", "data": str(ontem), "tipo_batida": "ENTRADA",
              "hora_marcacao": f"{ontem}T08:02:00", "motivo": "Esqueci de bater ao chegar", "enviar": True}
    r = client.post("/api/folha/portal/justificativas", headers=h, json=pedido)
    assert r.status_code == 201 and r.json()["estado"] == "COM_GESTOR", r.text
    j = r.json()
    assert client.post("/api/folha/portal/justificativas", headers=h, json=pedido).status_code == 422
    futuro = {**pedido, "data": str(date.today()), "tipo_batida": "SAIDA",
              "hora_marcacao": (datetime.now() + timedelta(hours=2)).isoformat(timespec="seconds")}
    assert client.post("/api/folha/portal/justificativas", headers=h, json=futuro).status_code == 422
    dia = next(d for d in client.get(f"{P}/meu", headers=h).json()["dias"] if d["data"] == str(ontem))
    entrada = dia["batidas"][0]
    assert entrada["origem"] == "REAJUSTE" and entrada["estado"] == "COM_GESTOR" and not entrada["pode_pedir"]
    assert dia["batidas"][1]["pode_pedir"]
    assert all(x["id"] != j["id"] for x in client.get("/api/folha/ponto/justificativas").json()
               if x["estado"] == "ENVIADA")
    fila = client.get("/api/folha/ponto/minha-area/justificativas", headers=hg).json()
    assert [x["id"] for x in fila] == [j["id"]]
    assert client.post(f"/api/folha/ponto/minha-area/justificativas/{j['id']}/decidir", headers=h,
                       json={"aprovar": True, "parecer": "eu mesmo aprovo"}).status_code == 404
    area = client.get(f"{P}/minha-area", headers=hg).json()
    assert area["gestor"] and any(e["funcionario_id"] == f["id"] for e in area["equipe"])
    ok = client.post(f"/api/folha/ponto/minha-area/justificativas/{j['id']}/decidir", headers=hg,
                     json={"aprovar": True, "parecer": "Confirmo, estava na loja às 8h"})
    assert ok.status_code == 200 and ok.json()["estado"] == "ENVIADA", ok.text
    rh = client.post(f"/api/folha/ponto/justificativas/{j['id']}/decidir",
                     json={"acao": "DEFERIR", "resposta": "Deferido com o parecer do gestor"})
    assert rh.status_code == 200 and rh.json()["estado"] == "DEFERIDA", rh.text
    from app.database import SessionLocal
    from app.modules.folha.rh_models import MarcacaoAjuste
    with SessionLocal() as db:
        aj = db.get(MarcacaoAjuste, rh.json()["ajuste_id"])
        assert aj.status == "PENDENTE" and aj.tipo == "ENTRADA" and aj.data_hora.hour == 8
    p2 = client.post("/api/folha/portal/justificativas", headers=h, json={
        **pedido, "tipo_batida": "SAIDA", "hora_marcacao": f"{ontem}T18:00:00", "motivo": "Saí sem bater o ponto"}).json()
    nao = client.post(f"/api/folha/ponto/minha-area/justificativas/{p2['id']}/decidir", headers=hg,
                      json={"aprovar": False, "parecer": "Saiu às 17h, não às 18h"})
    assert nao.json()["estado"] == "INDEFERIDA"
    ind = next(i for i in client.get(f"{P}/indicadores?de={ontem}").json() if i["departamento_id"] == f["departamento_id"])
    assert ind["reajustes"] == 2 and ind["aprovados_gestor"] == 1 and ind["recusados_gestor"] == 1
    assert ind["deferidos_rh"] == 1 and ind["taxa_esquecimento"] > 0


# ---- tablet da empresa: identifica quem é (1:N) e registra a próxima batida --------------------------------------------

def _no_tablet(client, codigo, pessoa, semente):
    ht = {"X-Totem-Token": codigo, "Authorization": ""}
    d = client.post(f"{P}/totem/desafio", headers=ht)
    assert d.status_code == 201, d.text
    d = d.json()
    return client.post(f"{P}/totem/marcar", headers=ht, json={"nonce": d["nonce"], "quadros": _quadros(d, pessoa, semente)})


def test_tablet_reconhece_quem_e_e_registra_a_batida(client, tablet):
    carlos, hc = _colaborador(client, "TABCARLOS", "0001")
    ana, ha = _colaborador(client, "TABANA", "0002")
    _registrador(client, carlos["filial_id"], "SIMFACE000000020")
    assert _cadastrar(client, hc, "A", 10).json()["resultado"] == "CADASTRADA"
    assert _cadastrar(client, ha, "B", 20).json()["resultado"] == "CADASTRADA"
    r = client.post(f"{P}/desafios", headers=hc, json={"finalidade": "MARCACAO"})
    assert r.status_code == 422 and "tablet" in r.text
    assert client.get(f"{P}/meu", headers=hc).json()["pessoal"] is False
    t = client.post(f"{P}/totens", json={"nome": "Recepção", "filial_id": carlos["filial_id"]})
    assert t.status_code == 201 and t.json()["codigo"].startswith("tablet-"), t.text
    codigo = t.json()["codigo"]
    assert "codigo" not in client.get(f"{P}/totens").json()[0]
    for cab in ({"Authorization": ""}, {"X-Totem-Token": "tablet-falso", "Authorization": ""}):
        assert client.get(f"{P}/totem/estado", headers=cab).status_code == 401
        assert client.post(f"{P}/totem/desafio", headers=cab).status_code == 401
    assert client.post(f"{P}/totens", headers=hc, json={"nome": "X", "filial_id": carlos["filial_id"]}).status_code == 403
    assert client.get(f"{P}/totem/estado", headers={"X-Totem-Token": codigo, "Authorization": ""}).json()["nome"] == "Recepção"
    r = _no_tablet(client, codigo, "A", 100).json()
    assert r["resultado"] == "APROVADA" and r["nome"] == "Carlos Pereira" and r["tipo_batida"] == "ENTRADA", r
    assert r["cargo"] == "Vendedor de comércio varejista"  # o tablet mostra o cargo junto do nome
    assert r["batidas"][0]["hora"] and r["nsr"]
    de_novo = _no_tablet(client, codigo, "A", 110).json()
    assert de_novo["resultado"] == "JA_REGISTRADA" and de_novo["nome"] == "Carlos Pereira"
    r = _no_tablet(client, codigo, "B", 120).json()
    assert r["resultado"] == "APROVADA" and r["nome"] == "Ana Souza" and r["tipo_batida"] == "ENTRADA"
    r = _no_tablet(client, codigo, "ESTRANHO", 130).json()
    assert r["resultado"] == "NAO_RECONHECIDO" and "nome" not in r
    ts = client.get(f"{P}/tentativas").json()
    nr = next(x for x in ts if x["resultado"] == "NAO_RECONHECIDO")
    assert nr["funcionario"] == "Rosto não reconhecido" and nr["pelo_tablet"]
    assert client.get(f"{P}/tentativas/{nr['id']}/foto").status_code == 200
    comp = client.get("/api/folha/portal/ponto/comprovantes", headers=hc).json()
    assert len(comp) == 1 and comp[0]["tipo_batida"] == "ENTRADA" and comp[0]["origem"] == "TABLET"
    assert client.get(f"{P}/meu", headers=hc).json()["hoje"]["batidas"][0]["origem"] == "ROSTO"
    assert client.post(f"{P}/totens/{t.json()['id']}/desativar").status_code == 200
    assert client.post(f"{P}/totem/desafio", headers={"X-Totem-Token": codigo, "Authorization": ""}).status_code == 401


def test_tablet_nao_escolhe_entre_dois_rostos_muito_parecidos(client, tablet):
    carlos, hc = _colaborador(client, "TABGEM1", "0001")
    ana, ha = _colaborador(client, "TABGEM2", "0002")
    _registrador(client, carlos["filial_id"], "SIMFACE000000021")
    assert _cadastrar(client, hc, "A", 30).json()["resultado"] == "CADASTRADA"
    # o cadastro recusa o mesmo rosto para outra pessoa (cadastro trocado ou duplicado)
    dup = _cadastrar(client, ha, "GEMEA", 40).json()
    assert dup["resultado"] == "ROSTO_DUPLICADO" and "Carlos Pereira" in dup["mensagem"]
    # se mesmo assim houver dois cadastros muito parecidos (gravados à parte), o tablet não chuta quem é
    import json as _json
    from app.database import SessionLocal
    from app.modules.fiscal.certificados import cifrar
    from app.modules.ponto_facial import service as svc
    from app.modules.ponto_facial.models import BiometriaFacial
    with SessionLocal() as db:
        v = PESSOAS["GEMEA"]
        n = math.sqrt(sum(x * x for x in v))
        v = [x / n for x in v]
        db.add(BiometriaFacial(funcionario_id=ana["id"], usuario_id=1, modelo=cifrar(_json.dumps({"media": v, "amostras": [v]}).encode()),
                               amostras=1, versao_modelo=svc.VERSAO_MODELO, termo_versao=svc.TERMO_VERSAO,
                               consentimento_em=svc._agora()))
        db.commit()
    codigo = client.post(f"{P}/totens", json={"nome": "Loja", "filial_id": carlos["filial_id"]}).json()["codigo"]
    r = _no_tablet(client, codigo, "A", 200).json()
    assert r["resultado"] == "AMBIGUO" and "nome" not in r
    assert client.get("/api/folha/portal/ponto/comprovantes", headers=hc).json() == []


def test_rh_cadastra_o_rosto_de_quem_nao_tem_usuario_e_o_tablet_registra(client, tablet):
    from app.database import SessionLocal
    from app.modules.folha.v10_ponto import TentativaPonto
    ana = funcionario(client, "0002")  # sem usuário no ERP
    _registrador(client, ana["filial_id"], "SIMFACE000000040")
    lista = {c["id"]: c for c in client.get(f"{P}/colaboradores").json()}
    assert lista[ana["id"]]["tem_usuario"] is False and lista[ana["id"]]["tem_rosto"] is False
    assert any(c["nome"] == "Ana Souza" for c in client.get(f"{P}/colaboradores?busca=ana").json())
    assert "LGPD" in client.get(f"{P}/termo").json()["termo"]
    d = client.post(f"{P}/biometrias/desafio", json={"funcionario_id": ana["id"]})
    assert d.status_code == 201, d.text
    d = d.json()
    corpo = {"funcionario_id": ana["id"], "nonce": d["nonce"], "quadros": _quadros(d, "B", 50, frente=5)}
    r = client.post(f"{P}/biometrias/cadastrar", json=corpo)
    assert r.status_code == 422 and "termo" in r.text
    r = client.post(f"{P}/biometrias/cadastrar", json={**corpo, "aceite_termo": True})
    assert r.status_code == 200 and r.json()["resultado"] == "CADASTRADA" and r.json()["nome"] == "Ana Souza", r.text
    assert client.get(f"{P}/colaboradores").json() and \
        next(c for c in client.get(f"{P}/colaboradores").json() if c["id"] == ana["id"])["tem_rosto"] is True
    bio = next(b for b in client.get(f"{P}/biometrias").json() if b["funcionario_id"] == ana["id"])
    assert bio["estado"] == "ATIVA"
    # já tem rosto: refazer só depois de excluir
    r = client.post(f"{P}/biometrias/desafio", json={"funcionario_id": ana["id"]})
    assert r.status_code == 422 and "já tem rosto" in r.text
    assert client.post(f"{P}/biometrias/desafio", json={"funcionario_id": 999999}).status_code == 422
    # quem não é do RH não cadastra rosto de ninguém
    carlos, hc = _colaborador(client, "TABRHC", "0001")
    assert client.get(f"{P}/colaboradores", headers=hc).status_code == 403
    assert client.post(f"{P}/biometrias/desafio", headers=hc, json={"funcionario_id": ana["id"]}).status_code == 403
    # no tablet, Ana (sem usuário) bate o ponto normalmente
    codigo = client.post(f"{P}/totens", json={"nome": "Recepção", "filial_id": ana["filial_id"]}).json()["codigo"]
    r = _no_tablet(client, codigo, "B", 60).json()
    assert r["resultado"] == "APROVADA" and r["nome"] == "Ana Souza" and r["tipo_batida"] == "ENTRADA", r
    with SessionLocal() as db:
        tp = db.query(TentativaPonto).filter_by(funcionario_id=ana["id"]).one()
        assert tp.estado == "CONFIRMADA" and tp.nsr
    # a batida não aparece nos comprovantes de quem autorizou o tablet; quando Ana ganha usuário, ela vê a dela
    assert client.get("/api/folha/portal/ponto/comprovantes").json() == []
    _ua, hana = _vincular(client, ana, "ANAGANHAUSUARIO")
    comp = client.get("/api/folha/portal/ponto/comprovantes", headers=hana).json()
    assert len(comp) == 1 and comp[0]["tipo_batida"] == "ENTRADA" and comp[0]["origem"] == "TABLET"
    assert client.get(f"{P}/meu", headers=hana).json()["hoje"]["batidas"][0]["origem"] == "ROSTO"
    # o mesmo rosto não pode ser cadastrado para outra pessoa
    dup = _cadastrar(client, hc, "B", 70).json()
    assert dup["resultado"] == "ROSTO_DUPLICADO" and "Ana Souza" in dup["mensagem"]


def test_foto_ou_tela_e_recusada_pela_prova_de_vida_passiva(client, piloto, monkeypatch):
    f, h = _colaborador(client, "FACEFAS", "0001")
    _registrador(client, f["filial_id"], "SIMFACE000000030")
    assert _cadastrar(client, h).json()["resultado"] == "CADASTRADA"
    # rosto exibido no celular de outra pessoa / foto impressa: o MiniFASNet dá nota baixa
    r = _marcar(client, h, semente=300, real=0.12).json()
    assert r["resultado"] == "SEM_PROVA_DE_VIDA" and "foto ou tela" in r["mensagem"]
    t = next(x for x in client.get(f"{P}/tentativas").json() if x["resultado"] == "SEM_PROVA_DE_VIDA")
    assert t["vivacidade"] == 0.12
    assert _marcar(client, h, semente=301).json()["resultado"] == "APROVADA"
    # modo de calibração: não barra, só registra a nota (para ajustar o corte com os rostos reais da empresa)
    monkeypatch.setenv("PONTO_FACIAL_ANTIFRAUDE", "OBSERVAR")
    assert _marcar(client, h, semente=302, real=0.12, tipo="SAIDA").json()["resultado"] == "APROVADA"
    assert client.get(f"{P}/tentativas").json()[0]["vivacidade"] == 0.12


# ---- OpenCV de verdade (só onde está instalado) ---------------------------------------------------------------------

def test_opencv_de_verdade_carrega_e_nao_ve_rosto_em_imagem_vazia(monkeypatch):
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    monkeypatch.undo()  # usa o visao.analisar real
    assert visao.disponivel()
    ok, jpg = cv2.imencode(".jpg", np.full((360, 480, 3), 200, np.uint8))
    assert ok and visao.analisar(jpg.tobytes()) is None
    assert visao.analisar(b"\xff\xd8\xffnao-e-imagem") is None
    # a prova de vida passiva (MiniFASNet) carrega e devolve uma probabilidade
    _det, _rec, fas = visao._carregar()
    assert len(fas) == 2
    nota = visao._real(np.full((360, 480, 3), 128, np.uint8), (180, 100, 120, 150), fas)
    assert 0.0 <= nota <= 1.0


# ---- claude-2 — sem relógio de ponto (REP) na filial: avisa antes da câmera e guarda a tentativa ---------------------

def test_tablet_sem_relogio_de_ponto_avisa_e_guarda_a_tentativa(client, tablet):
    carlos, hc = _colaborador(client, "TABSEMREP", "0001")
    assert _cadastrar(client, hc, "A", 10).json()["resultado"] == "CADASTRADA"
    t = client.post(f"{P}/totens", json={"nome": "Loja", "filial_id": carlos["filial_id"]}).json()
    ht = {"X-Totem-Token": t["codigo"], "Authorization": ""}
    from app.database import SessionLocal
    from app.modules.folha.v10_ponto import RegistradorPonto
    with SessionLocal() as db:  # a carga de demonstração pode ter relógio: aqui a filial fica sem nenhum ativo
        for r in db.query(RegistradorPonto).filter(RegistradorPonto.filial_id == carlos["filial_id"]):
            r.ativo = False
        db.commit()
    e = client.get(f"{P}/totem/estado", headers=ht).json()
    assert e["registrador"] is False and "relógio de ponto" in e["aviso_registrador"]
    assert next(x for x in client.get(f"{P}/totens").json() if x["id"] == t["id"])["registrador"] is False
    d = client.post(f"{P}/totem/desafio", headers=ht)
    assert d.status_code == 422 and "relógio de ponto" in d.text  # recusa antes de a pessoa olhar para a câmera
    rep = _registrador(client, carlos["filial_id"], "SIMFACE000000099")
    assert client.get(f"{P}/totem/estado", headers=ht).json()["registrador"] is True
    d = client.post(f"{P}/totem/desafio", headers=ht).json()
    client.put(f"/api/folha/ponto/registradores/{rep['id']}", json={"filial_id": carlos["filial_id"], "modalidade": "SIMULADO",
                                                                     "identificador": "SIMFACE000000099", "ativo": False})
    r = client.post(f"{P}/totem/marcar", headers=ht, json={"nonce": d["nonce"], "quadros": _quadros(d, "A", 100)})
    assert r.status_code == 200, r.text  # reconheceu: a falha do registro não some
    r = r.json()
    assert r["resultado"] == "SEM_REGISTRO" and r["nome"] == "Carlos Pereira" and "NÃO foi registrada" in r["mensagem"]
    assert any(x["resultado"] == "SEM_REGISTRO" for x in client.get(f"{P}/tentativas").json())


def test_relogio_do_piloto_e_numerado_sozinho_e_rep_sem_conector_nao_conta(client, tablet):
    carlos, _ = _colaborador(client, "TABREPC", "0001")
    f = carlos["filial_id"]
    from app.database import SessionLocal
    from app.modules.folha.v10_ponto import RegistradorPonto
    with SessionLocal() as db:
        for r in db.query(RegistradorPonto).filter(RegistradorPonto.filial_id == f):
            r.ativo = False
        db.commit()
    t = client.post(f"{P}/totens", json={"nome": "Loja", "filial_id": f}).json()
    ht = {"X-Totem-Token": t["codigo"], "Authorization": ""}
    sem_numero = client.post("/api/folha/ponto/registradores", json={"filial_id": f, "modalidade": "REP-C"})
    assert sem_numero.status_code == 422 and "número de fabricação" in sem_numero.text
    assert client.post("/api/folha/ponto/registradores", json={"filial_id": f, "modalidade": "REP-C",
                                                                "identificador": "00004004330012345"}).status_code == 201
    assert client.get(f"{P}/totem/estado", headers=ht).json()["registrador"] is False  # REP-C ainda sem conector
    with SessionLocal() as db:
        for r in db.query(RegistradorPonto).filter(RegistradorPonto.filial_id == f):
            r.ativo = False
        db.commit()
    piloto = client.post("/api/folha/ponto/registradores", json={"filial_id": f})  # o RH só escolhe a empresa
    assert piloto.status_code == 201 and piloto.json()["modalidade"] == "SIMULADO"
    assert piloto.json()["identificador"] == f"PILOTO-{f}-1"
    assert client.post("/api/folha/ponto/registradores", json={"filial_id": f}).json()["identificador"] == f"PILOTO-{f}-2"
    assert client.get(f"{P}/totem/estado", headers=ht).json()["registrador"] is True


# ---- claude-2 — jornada: atraso, horas a mais, limite de 2h e banco de horas (prévia do ponto pelo rosto) -------------

def _escala_comercial(client, codigo, banco):
    dias = [{"dia_semana": d, "entrada": "08:00", "saida": "17:00", "intervalo_minutos": 60} for d in range(5)]
    r = client.post("/api/folha/escalas", json={"codigo": codigo, "descricao": f"Comercial {codigo}", "tipo_jornada": "SEMANAL",
                                                "carga_semanal": 40, "turno_inicio": "08:00", "turno_fim": "17:00",
                                                "intervalo_minutos": 60, "banco_horas": banco, "dias": dias})
    assert r.status_code == 201, r.text
    return r.json()


def test_jornada_atraso_extra_limite_e_banco(client, monkeypatch):
    from datetime import date as D, datetime as DT, timedelta as TD
    from app.database import SessionLocal
    from app.modules.folha.models import Funcionario
    from app.modules.ponto_facial import apuracao
    carlos, _ = _colaborador(client, "JORNADA1", "0001")
    seg = D(2026, 11, 9)  # segunda-feira de uma semana sem feriado
    e = _escala_comercial(client, "JBANCO", True)
    assert client.post(f"/api/folha/escalas/{e['id']}/atribuir", json={"funcionario_id": carlos["id"], "inicio": str(seg)}).status_code in (200, 201)
    em = lambda d, h: DT.combine(d, DT.strptime(h, "%H:%M").time())  # noqa: E731
    marcas = {seg: ["08:20", "12:00", "13:00", "17:00"],              # 20 min de atraso na entrada
              seg + TD(days=1): ["08:00", "12:00", "13:00", "20:00"],  # 3h a mais: acima do limite de 2h
              seg + TD(days=2): ["08:02", "12:00", "13:00", "17:03"]}  # dentro da tolerância
    monkeypatch.setattr(apuracao, "_batidas", lambda db, f, d: [em(d, h) for h in marcas.get(d, [])])
    with SessionLocal() as db:
        f = db.get(Funcionario, carlos["id"])
        d1 = apuracao.dia(db, f, seg)
        assert d1["entrada_atrasada"] == 20 and d1["atraso"] == 20 and d1["banco"] and d1["saldo"] == -20
        d2 = apuracao.dia(db, f, seg + TD(days=1))
        assert d2["extra"] == 180 and d2["acima_limite"] == 60 and d2["saldo"] == 180
        d3 = apuracao.dia(db, f, seg + TD(days=2))
        assert d3["atraso"] == 0 and d3["extra"] == 0 and d3["entrada_atrasada"] == 0
        p = apuracao.periodo(db, f, seg, seg + TD(days=4))
        assert p["faltas"] == 2 and p["atrasos"] == 1 and p["saldo"] == 160  # quinta e sexta sem batida: falta, que não entra no saldo
        assert p["absenteismo"] == 40.0 and p["pontualidade"] == round(100 * 2 / 3, 1)
        txt, alerta, tipo = apuracao.aviso_na_batida(db, f, "SAIDA", em(seg + TD(days=1), "20:00"))
        assert tipo == "HE_ACIMA_LIMITE" and alerta and "3h00" in txt and "limite" in txt
        txt, alerta, tipo = apuracao.aviso_na_batida(db, f, "ENTRADA", em(seg, "08:20"))
        assert tipo == "ATRASO" and alerta and "0h20 de atraso" in txt and "banco de horas" in txt
    lista = client.get(f"{P}/jornada?de={seg}&ate={seg + TD(days=4)}").json()
    eu = next(x for x in lista if x["funcionario_id"] == carlos["id"])
    assert eu["banco"] and eu["atraso"] == 20 and eu["faltas"] == 2 and eu["cargo"] and len(eu["dias"]) == 4
    ind = client.get(f"{P}/indicadores?de={seg}&ate={seg + TD(days=4)}").json()
    area = next(i for i in ind if i["departamento_id"] == carlos["departamento_id"])
    assert area["atrasos"] >= 1 and area["acima_limite"] >= 1 and area["absenteismo"] is not None


def test_aviso_de_atraso_do_tablet_reaproveita_o_aviso_do_ponto_oficial(client):
    from datetime import date as D
    from sqlalchemy import select
    from app.database import SessionLocal
    from app.modules.folha.models import Funcionario
    from app.modules.folha.v10_ponto import AvisoPonto
    from app.modules.ponto_facial import apuracao
    carlos, hc = _colaborador(client, "AVISO1", "0001")
    with SessionLocal() as db:
        f = db.get(Funcionario, carlos["id"])
        apuracao.avisar(db, f, D(2026, 11, 9), "ATRASO", "Carlos: entrada com 0h20 de atraso.")
        apuracao.avisar(db, f, D(2026, 11, 9), "ATRASO", "de novo")  # um por pessoa + dia + tipo
        db.commit()
        assert len(list(db.scalars(select(AvisoPonto).where(AvisoPonto.funcionario_id == f.id)))) == 1
    avisos = client.get("/api/workflow/notificacoes", headers=hc).json()
    lista = avisos if isinstance(avisos, list) else avisos.get("itens", avisos.get("notificacoes", []))
    assert any("Atraso em 09/11/2026" in a["titulo"] for a in lista)
