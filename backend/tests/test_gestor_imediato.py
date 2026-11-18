"""Gestor imediato (claude-2): opcional por colaborador; vale antes do responsável da área para aprovar os pedidos
(ex.: reajuste de ponto). Ordem: gestor imediato → responsável da área (ou área superior) → RH."""
from datetime import date, timedelta

from test_folha_apoio import funcionario
from test_v10_D2_ponto import _vincular

G = "/api/folha/gestores"


def _novo_funcionario(matricula: str, nome: str, cpf: str) -> int:
    """Mais um colaborador na mesma área (copia o cadastro da Ana)."""
    from app.database import SessionLocal
    from app.modules.folha.models import Funcionario
    with SessionLocal() as db:
        base = db.query(Funcionario).filter_by(matricula="0002").one()
        f = Funcionario(filial_id=base.filial_id, matricula=matricula, nome=nome, cpf=cpf, pis=base.pis,
                        data_nascimento=base.data_nascimento, sexo=base.sexo, data_admissao=base.data_admissao,
                        cargo_id=base.cargo_id, departamento_id=base.departamento_id, salario=base.salario)
        db.add(f)
        db.commit()
        return f.id


def _responsavel_da_area(funcionario_id: int, area_de: int):
    from app.database import SessionLocal
    from app.modules.folha.models import Departamento, Funcionario
    with SessionLocal() as db:
        dep = db.get(Departamento, db.get(Funcionario, area_de).departamento_id)
        dep.responsavel_id = funcionario_id
        db.commit()


def _pedir_reajuste(client, h, batida="ENTRADA", hora="08:05"):
    ontem = date.today() - timedelta(days=1)
    r = client.post("/api/folha/portal/justificativas", headers=h, json={
        "tipo": "ESQUECIMENTO", "data": str(ontem), "tipo_batida": batida, "hora_marcacao": f"{ontem}T{hora}:00",
        "motivo": "Esqueci de bater o ponto", "enviar": True})
    assert r.status_code == 201, r.text
    return r.json()


def test_gestor_imediato_aprova_antes_do_responsavel_da_area(client):
    carlos = funcionario(client, "0001")
    _uc, hc = _vincular(client, carlos, "GICARLOS")
    ana = funcionario(client, "0002")
    ua, ha = _vincular(client, ana, "GIANA")
    bruna_id = _novo_funcionario("0003", "Bruna Lima", "52998224725")
    ub, hb = _vincular(client, {"id": bruna_id}, "GIBRUNA")
    _responsavel_da_area(bruna_id, carlos["id"])  # Bruna é a responsável da área (Vendas)

    # sem gestor imediato: o pedido de Carlos vai para a responsável da área
    j = _pedir_reajuste(client, hc)
    assert j["estado"] == "COM_GESTOR" and j["gestor_id"] == ub["id"]
    linha = next(x for x in client.get(G).json() if x["funcionario_id"] == carlos["id"])
    assert linha["responsavel_area"] == "Bruna Lima" and linha["gestor_imediato"] is None
    assert linha["aprovador"] == "Bruna Lima" and linha["aprovador_origem"] == "responsável da área"
    assert linha["cargo"] == "Vendedor de comércio varejista"

    # o RH indica Ana como gestora imediata de Carlos: o próximo pedido vai para Ana
    r = client.put(f"{G}/{carlos['id']}", json={"gestor_id": ana["id"], "motivo": "Supervisora do turno da manhã"})
    assert r.status_code == 200, r.text
    j2 = _pedir_reajuste(client, hc, "SAIDA", "18:00")
    assert j2["gestor_id"] == ua["id"]
    linha = next(x for x in client.get(G).json() if x["funcionario_id"] == carlos["id"])
    assert linha["gestor_imediato"]["nome"] == "Ana Souza" and linha["aprovador_origem"] == "gestor imediato"
    # Ana vê Carlos como equipe direta, mesmo sem ser responsável da área
    area = client.get("/api/folha/ponto-facial/minha-area", headers=ha).json()
    assert area["gestor"] and any(e["funcionario_id"] == carlos["id"] and e["direto"] for e in area["equipe"])
    assert [p["id"] for p in client.get("/api/folha/ponto/minha-area/justificativas", headers=ha).json()] == [j2["id"]]

    # troca de gestor guarda o histórico; retirar volta a valer a responsável da área
    assert client.put(f"{G}/{carlos['id']}", json={"gestor_id": bruna_id, "motivo": "Mudou de turno"}).status_code == 200
    hist = client.get(f"{G}/{carlos['id']}/historico").json()
    assert [h["gestor"] for h in hist] == ["Bruna Lima", "Ana Souza"] and hist[1]["fim"] and hist[0]["fim"] is None
    assert client.delete(f"{G}/{carlos['id']}").status_code == 204
    linha = next(x for x in client.get(G).json() if x["funcionario_id"] == carlos["id"])
    assert linha["gestor_imediato"] is None and linha["aprovador"] == "Bruna Lima"


def test_regras_do_gestor_imediato(client):
    carlos = funcionario(client, "0001")
    _uc, hc = _vincular(client, carlos, "GRCARLOS")
    ana = funcionario(client, "0002")
    _vincular(client, ana, "GRANA")
    # ninguém é gestor de si mesmo; ciclo é recusado
    r = client.put(f"{G}/{carlos['id']}", json={"gestor_id": carlos["id"], "motivo": "teste"})
    assert r.status_code == 422 and "si mesmo" in r.text
    assert client.put(f"{G}/{carlos['id']}", json={"gestor_id": ana["id"], "motivo": "Supervisora"}).status_code == 200
    r = client.put(f"{G}/{ana['id']}", json={"gestor_id": carlos["id"], "motivo": "Invertido"})
    assert r.status_code == 422 and "ciclo" in r.text
    # gestor imediato sem usuário no ERP: o pedido segue para o próximo da fila (aqui, ninguém → RH)
    sem_usuario = _novo_funcionario("0004", "Dario Sem Usuario", "11144477735")
    assert client.put(f"{G}/{carlos['id']}", json={"gestor_id": sem_usuario, "motivo": "Líder de loja"}).status_code == 200
    j = _pedir_reajuste(client, hc)
    assert j["estado"] == "ENVIADA" and j["gestor_id"] is None  # foi direto ao RH
    # só o RH (Funcionários: alterar) define gestor
    assert client.put(f"{G}/{ana['id']}", headers=hc, json={"gestor_id": sem_usuario, "motivo": "x" * 5}).status_code == 403
    assert client.get(G, headers=hc).status_code == 403
    assert client.put(f"{G}/999999", json={"gestor_id": ana["id"], "motivo": "Inexistente"}).status_code == 404
