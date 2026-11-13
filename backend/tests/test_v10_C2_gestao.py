"""V10 pacote C2 — Gestão: impactos da ECO calculados e ficha nova em rascunho (V10-PROD-04), benefício da iniciativa
medido pelo indicador do BI (V10-PROJ-06)."""
from datetime import date

from app.database import SessionLocal
from tests.test_expansao import HOJE, X, _acao, _erro, _item, _novo, _ok, _segundo


def _ficha_ativa(produto_id: int, versao: int = 1):
    from app.modules.cadastros.models import Produto
    from app.modules.producao.models import FichaItem, FichaTecnica
    with SessionLocal() as db:
        comp = db.query(Produto).filter(Produto.id != produto_id).first()
        f = FichaTecnica(coligada_id=1, produto_id=produto_id, versao=versao, validade_inicio=date(2024, 1, 1), status="ATIVA")
        f.itens.append(FichaItem(sequencia=1, componente_id=comp.id, quantidade=2, unidade="UN"))
        db.add(f)
        db.commit()
        return f.id


def test_prod04_eco_calcula_impactos_e_publicar_cria_ficha_em_rascunho(client):
    from app.modules.producao.models import FichaTecnica
    _, h2 = _segundo(client, "plm3@erp.local")
    prod = client.get("/api/cadastros/produtos").json()[0]["id"]
    base_id = _ficha_ativa(prod)
    eco = _novo(client, "eco", {"titulo": "Troca de puxador", "produto_id": prod, "versao_base": "R1", "motivo": "QUALIDADE",
                                "descricao": "Puxador em alumínio escovado", "impacto": "MEDIO"})
    _erro(_acao(client, "eco", eco, "analisar"), "alterações")  # a regra de antes continua
    eco = _item(client, "eco", eco, "alteracoes", componente="Puxador", antes="Plástico", depois="Alumínio", justificativa="Quebra")
    assert eco["grades"]["impactos"] == []
    eco = _ok(_acao(client, "eco", eco, "analisar"))  # sem digitar: o sistema calcula
    imp = _ok(client.get(f"{X}/eco/{eco['id']}"))["grades"]["impactos"]
    assert len(imp) == 1 and imp[0]["origem"] == "AUTO"
    assert "pedido" in imp[0]["pedido"].lower() and "Saldo físico" in imp[0]["estoque"]
    for a in ("desenvolver", "testar"):
        eco = _ok(_acao(client, "eco", eco, a))
    eco = _item(client, "eco", eco, "testes", metodo="Ciclos", resultado="APROVADO", evidencia="Laudo 9")
    eco = _ok(_acao(client, "eco", eco, "aprovar", h=h2))
    eco = _ok(_acao(client, "eco", eco, "publicar", nova_versao="R2", vigencia=str(HOJE)))
    novo_id = eco["dados"]["ficha_rascunho_id"]
    assert eco["dados"]["ficha_rascunho_versao"] == 2
    with SessionLocal() as db:
        nova, base = db.get(FichaTecnica, novo_id), db.get(FichaTecnica, base_id)
        assert nova.status == "RASCUNHO" and nova.versao == 2 and nova.validade_inicio == HOJE and len(nova.itens) == 1
        assert "ECO" in nova.observacao and base.status == "ATIVA"  # a ficha em uso não é tocada
    # produto sem ficha ativa: publica sem criar nada, e avisa no registro
    prod2 = client.get("/api/cadastros/produtos").json()[1]["id"]
    eco2 = _novo(client, "eco", {"titulo": "Troca sem ficha", "produto_id": prod2, "versao_base": "R1", "motivo": "CUSTO",
                                 "descricao": "Ajuste de custo sem ficha", "impacto": "BAIXO"})
    eco2 = _item(client, "eco", eco2, "alteracoes", componente="X", antes="a", depois="b", justificativa="c")
    eco2 = _item(client, "eco", eco2, "impactos", pedido="Nenhum", custo=1)
    for a in ("analisar", "desenvolver", "testar"):
        eco2 = _ok(_acao(client, "eco", eco2, a))
    eco2 = _item(client, "eco", eco2, "testes", metodo="Bancada", resultado="APROVADO", evidencia="Laudo 10")
    eco2 = _ok(_acao(client, "eco", eco2, "aprovar", h=h2))
    eco2 = _ok(_acao(client, "eco", eco2, "publicar", nova_versao="R2", vigencia=str(HOJE)))
    assert "ficha_rascunho_id" not in eco2["dados"] and "não tem ficha técnica ativa" in eco2["dados"]["ficha_rascunho"]


def _iniciativa_entregue(client, h2, beneficio: dict):
    eu = client.get("/api/auth/me").json()["usuario"]["id"]
    ini = _novo(client, "iniciativa", {"titulo": "Painel de vendas", "objetivo": "Acompanhar o faturamento", "patrocinador_id": eu,
                                       "dono_negocio_id": eu, "beneficio_esperado": "Faturamento acompanhado", "prioridade": "ALTA"})
    ini = _item(client, "iniciativa", ini, "alternativas", cenario="Painel")
    ini = _ok(_acao(client, "iniciativa", ini, "avaliar"))
    ini = _ok(_acao(client, "iniciativa", ini, "priorizar", pontuacao=70))
    ini = _ok(_acao(client, "iniciativa", ini, "aprovar", h=h2))
    ini = _ok(_acao(client, "iniciativa", ini, "iniciar", projeto_codigo="TST-BI"))
    ini = _item(client, "iniciativa", ini, "marcos", nome="Entrega", data=str(HOJE), aceite=True)
    ini = _item(client, "iniciativa", ini, "beneficios", **beneficio)
    return _ok(_acao(client, "iniciativa", ini, "entregar"))


def test_proj06_beneficio_le_o_realizado_do_indicador_do_bi(client):
    from tests.test_bi import API as BI, _estoque, _nota
    _, h2 = _segundo(client, "pmo3@erp.local")
    _estoque(client)
    _nota(client, 10)
    ind = _ok(client.post(f"{BI}/indicadores", json={"codigo": "RL_INI", "nome": "Receita líquida", "formula": "RECEITA_LIQUIDA",
                                                     "unidade": "MOEDA", "meta": 100}), 201)
    ini = _iniciativa_entregue(client, h2, {"indicador": "Receita", "baseline": 10, "meta": 100, "indicador_codigo": "RL_INI"})
    ini = _ok(_acao(client, "iniciativa", ini, "medir"))
    b = _ok(client.get(f"{X}/iniciativa/{ini['id']}"))["grades"]["beneficios"][0]
    esperado = next(i for i in _ok(client.get(f"{BI}/indicadores/desvios"))["indicadores"] if i["codigo"] == "RL_INI")["valor"]
    assert b["realizado"] == esperado and b["fonte_realizado"].startswith("BI RL_INI") and ini["estado"] == "BENEFICIO_MEDIDO"
    del ind


def test_proj06_indicador_inexistente_ou_data_futura_recusa_a_medicao(client):
    _, h2 = _segundo(client, "pmo4@erp.local")
    ini = _iniciativa_entregue(client, h2, {"indicador": "Receita", "baseline": 10, "meta": 100, "indicador_codigo": "NAO_EXISTE"})
    _erro(_acao(client, "iniciativa", ini, "medir"), "não existe")
    ini2 = _iniciativa_entregue(client, h2, {"indicador": "Receita", "baseline": 10, "meta": 100, "indicador_codigo": "NAO_EXISTE",
                                             "data_medicao": "2099-01-01"})
    _erro(_acao(client, "iniciativa", ini2, "medir"), "não existe")
    # benefício sem indicador do BI continua exigindo o realizado digitado
    ini3 = _iniciativa_entregue(client, h2, {"indicador": "Visitas", "baseline": 10, "meta": 100})
    _erro(_acao(client, "iniciativa", ini3, "medir"), "projeto entregue não comprova benefício")
