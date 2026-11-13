"""V10 pacote B — F08: ECO publicada gera a nova versão da ficha e lista as OPs abertas na versão anterior."""
from test_expansao import HOJE, _acao, _item, _novo, _ok, _segundo
from test_producao import _engenharia, _estoque_componentes, _ordem


def _eco_ate_aprovada(client, produto_id):
    _, h2 = _segundo(client, "plm2@erp.local")
    eco = _novo(client, "eco", {"titulo": "Troca de componente", "produto_id": produto_id, "versao_base": "R1",
                                "motivo": "QUALIDADE", "descricao": "Componente com melhor desempenho", "impacto": "MEDIO"})
    eco = _item(client, "eco", eco, "alteracoes", componente="A", antes="x", depois="y", justificativa="Qualidade")
    eco = _item(client, "eco", eco, "impactos", pedido="1 OP aberta", custo=1)
    for a in ("analisar", "desenvolver", "testar"):
        eco = _ok(_acao(client, "eco", eco, a, **({"h": h2} if a == "desenvolver" else {})))
    eco = _item(client, "eco", eco, "testes", metodo="Bancada", resultado="APROVADO", evidencia="Laudo 1")
    return _ok(_acao(client, "eco", eco, "aprovar", h=h2)), h2


def test_publicar_eco_cria_ficha_v2_e_op_liberada_mantem_a_anterior(client):
    eng = _engenharia(client)
    _estoque_componentes(client, eng)
    op = _ordem(client, eng, 10)
    eco, h2 = _eco_ate_aprovada(client, eng["acabado"])
    eco = _ok(_acao(client, "eco", eco, "publicar", nova_versao="R2", vigencia=str(HOJE), h=h2))
    d = eco["dados"]
    assert d["ficha_nova_versao"] == eng["ficha"]["versao"] + 1 and d["ops_afetadas"] == [op["numero"]]
    fichas = _ok(client.get(f"/api/producao/fichas?produto_id={eng['acabado']}"))
    nova = next(f for f in fichas if f["id"] == d["ficha_nova_id"])
    assert nova["status"] == "RASCUNHO" and len(nova["itens"]) == 2
    assert _ok(client.get(f"/api/producao/ordens/{op['id']}"))["ficha_id"] == eng["ficha"]["id"]


def test_eco_de_produto_sem_ficha_ativa_publica_com_nota(client):
    prod = client.get("/api/cadastros/produtos").json()[0]["id"]
    eco, h2 = _eco_ate_aprovada(client, prod)
    eco = _ok(_acao(client, "eco", eco, "publicar", nova_versao="R2", vigencia=str(HOJE), h=h2))
    assert "sem ficha técnica ativa" in eco["dados"]["ficha_nota"]
