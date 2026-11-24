"""claude-2 — Studio de projetos: projeto privado (dono, administrador e convidados), cena em árvore e em mm, comandos
com versão (409), repetição segura, desfazer e refazer exatos, travar, trocar de pai sem ciclo, duplicar subárvore,
material por parte, ajuste de componente, versões salvas (sem aprovação) e arquivos.
Cenários de referência: T-001 a T-004 da especificação mestra; T21–T23, T28 e T36 do aditivo."""
import math
import uuid

S = "/api/studio"
SENHA = "Zx9@klmn7"


def _projeto(client, **extra):
    r = client.post(f"{S}/projetos", json={"nome": "Apartamento Ponta Negra", "cliente_provisorio": "Cliente em prospecção", **extra})
    assert r.status_code == 201, r.text
    return r.json()


def _cena(client, rev):
    return client.get(f"{S}/revisoes/{rev}/cena").json()


def _cmd(client, rev, versao, tipo, dados, cid=None, h=None):
    return client.post(f"{S}/revisoes/{rev}/comandos", headers=h or {},
                       json={"comando_id": cid or uuid.uuid4().hex, "tipo": tipo, "dados": dados, "versao_base": versao})


def _no(cena, tipo=None, nome=None):
    return next(n for n in cena["nos"] if (tipo is None or n["tipo"] == tipo) and (nome is None or n["nome"] == nome))


SALA = {"contorno_mm": [[0, 0], [5000, 0], [5000, 4000], [0, 4000]], "pe_direito_mm": 2700}


def test_projeto_nasce_com_imovel_e_pavimento_e_idempotencia(client):
    p = _projeto(client)
    assert p["codigo"].startswith("ST") and p["meu_papel"] == "DONO" and p["revisao_atual"]["status"] == "EM_EDICAO"
    c = _cena(client, p["revisao_atual"]["id"])
    assert sorted(n["tipo"] for n in c["nos"]) == ["IMOVEL", "PAVIMENTO"] and c["editavel"]
    corpo = {"nome": "Casa do lago", "cliente_provisorio": "Fulano", "chave_idempotencia": "chave-casa-lago-1"}
    a = client.post(f"{S}/projetos", json=corpo).json()
    assert client.post(f"{S}/projetos", json=corpo).json()["id"] == a["id"]
    assert client.post(f"{S}/projetos", json={**corpo, "nome": "Outra casa"}).status_code == 409
    assert client.post(f"{S}/projetos", json={"nome": "Sem cliente"}).status_code == 422
    assert client.post(f"{S}/projetos", json={"nome": "Outra filial", "cliente_provisorio": "X", "filial_id": 99999}).status_code == 422


def test_cena_em_mm_comandos_conflito_desfazer_e_refazer(client):
    p = _projeto(client)
    rev = p["revisao_atual"]["id"]
    pav = _no(_cena(client, rev), "PAVIMENTO")["chave"]
    r = _cmd(client, rev, 1, "no.criar", {"tipo": "AMBIENTE", "pai": pav, "nome": "Living", "propriedades": SALA})
    assert r.status_code == 200, r.text
    sala = r.json()["chave"]
    sofa = _cmd(client, rev, 2, "no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Sofá", "modelo": "movel:SOFA",
                                             "posicao_mm": [2500, 800, 0], "dimensoes_mm": [2200, 950, 820]}).json()["chave"]
    # T-003: mesma versão de base em duas telas → a segunda recebe 409 e nada muda
    assert _cmd(client, rev, 3, "no.transformar", {"chave": sofa, "posicao_mm": [2501, 800, 0]}).status_code == 200
    conflito = _cmd(client, rev, 3, "no.transformar", {"chave": sofa, "posicao_mm": [9999, 800, 0]})
    assert conflito.status_code == 409 and conflito.json()["detail"][0]["type"] == "VERSAO_CONFLITO"
    # movimento fino: 0,5 mm e giro de 0,1° ficam gravados exatamente
    ang = math.radians(0.1) / 2
    ok = _cmd(client, rev, 4, "no.transformar", {"chave": sofa, "posicao_mm": [2501.5, 800, 0], "rotacao_q": [0, 0, math.sin(ang), math.cos(ang)]})
    assert ok.json()["posicao_mm"] == [2501.5, 800, 0] and abs(ok.json()["rotacao_q"][2] - math.sin(ang)) < 1e-9
    # repetir o mesmo comando devolve o mesmo resultado; dados diferentes com o mesmo id → 409
    cid = uuid.uuid4().hex
    assert _cmd(client, rev, 5, "no.renomear", {"chave": sofa, "nome": "Sofá 3 lugares"}, cid).json()["versao"] == 6
    assert _cmd(client, rev, 5, "no.renomear", {"chave": sofa, "nome": "Sofá 3 lugares"}, cid).json()["repetido"]
    assert _cmd(client, rev, 6, "no.renomear", {"chave": sofa, "nome": "Outro"}, cid).status_code == 409
    # T23: desfazer e refazer exatos
    assert client.post(f"{S}/revisoes/{rev}/desfazer", json={"versao_base": 6}).json()["versao"] == 7
    assert _no(_cena(client, rev), nome="Sofá")["posicao_mm"] == [2501.5, 800, 0]
    assert client.post(f"{S}/revisoes/{rev}/desfazer", json={"versao_base": 7}).json()["versao"] == 8
    assert _no(_cena(client, rev), nome="Sofá")["posicao_mm"] == [2501, 800, 0]
    client.post(f"{S}/revisoes/{rev}/refazer", json={"versao_base": 8})
    assert _no(_cena(client, rev), nome="Sofá")["posicao_mm"] == [2501.5, 800, 0]
    client.post(f"{S}/revisoes/{rev}/refazer", json={"versao_base": 9})
    assert _no(_cena(client, rev), nome="Sofá 3 lugares")
    assert client.post(f"{S}/revisoes/{rev}/refazer", json={"versao_base": 10}).status_code == 422  # nada mais a refazer
    # valores inválidos: 422 sem mudar a versão
    for dados in ({"chave": sofa, "posicao_mm": [1, 2]}, {"chave": sofa, "rotacao_q": [0, 0, 0, 0]},
                  {"chave": sofa, "posicao_mm": [float("1e9"), 0, 0]}):
        assert _cmd(client, rev, 10, "no.transformar", dados).status_code == 422
    assert _cmd(client, rev, 10, "no.criar", {"tipo": "AMBIENTE", "pai": pav, "nome": "Cruzado",
                                             "propriedades": {"contorno_mm": [[0, 0], [1000, 1000], [1000, 0], [0, 1000]]}}).status_code == 422
    assert _cena(client, rev)["revisao"]["versao_cena"] == 10


def test_travar_reparentar_duplicar_remover_material_e_componente(client):
    p = _projeto(client)
    rev = p["revisao_atual"]["id"]
    pav = _no(_cena(client, rev), "PAVIMENTO")["chave"]
    v = 1

    def c(tipo, dados):
        nonlocal v
        r = _cmd(client, rev, v, tipo, dados)
        if r.status_code == 200:
            v = r.json()["versao"]
        return r
    sala = c("no.criar", {"tipo": "AMBIENTE", "pai": pav, "nome": "Cozinha", "propriedades": SALA}).json()["chave"]
    grupo = c("no.criar", {"tipo": "GRUPO", "pai": sala, "nome": "Ilha"}).json()["chave"]
    gel = c("no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Geladeira", "modelo": "generico:geladeira",
                         "posicao_mm": [400, 3500, 0], "dimensoes_mm": [900, 700, 1800]}).json()["chave"]
    leite = c("no.criar", {"tipo": "OBJETO", "pai": gel, "nome": "Leite", "posicao_mm": [100, 0, 900]}).json()["chave"]
    # travado não se mexe (destravar libera)
    c("no.bloquear", {"chave": gel, "bloqueado": True})
    assert c("no.transformar", {"chave": gel, "posicao_mm": [0, 0, 0]}).status_code == 422
    c("no.bloquear", {"chave": gel, "bloqueado": False})
    # pai não vira filho do próprio filho; tipo errado de pai é recusado
    assert c("no.reparentar", {"chave": gel, "pai": leite}).status_code == 422
    assert c("no.reparentar", {"chave": sala, "pai": grupo}).status_code == 422
    assert c("no.reparentar", {"chave": gel, "pai": grupo, "posicao_mm": [10, 20, 0]}).status_code == 200
    assert _no(_cena(client, rev), nome="Geladeira")["pai"] == grupo
    # T22: duplicar leva a subárvore com chaves novas; o original fica intacto
    dup = c("no.duplicar", {"chave": gel, "deslocamento_mm": [1000, 0, 0]}).json()
    nos = _cena(client, rev)["nos"]
    copia = next(n for n in nos if n["chave"] == dup["chave"])
    assert copia["nome"] == "Geladeira (cópia)" and copia["posicao_mm"][0] == 1010
    assert any(n["pai"] == dup["chave"] and n["nome"] == "Leite" for n in nos) and len(dup["chaves"]) == 2
    # T36: material de uma instância não altera a outra
    c("no.material", {"chave": gel, "slot": "corpo", "material": {"cor": "#202020", "metalico": 0.9, "rugosidade": 0.3}})
    nos = {n["chave"]: n for n in _cena(client, rev)["nos"]}
    assert nos[gel]["materiais"]["corpo"]["cor"] == "#202020" and nos[dup["chave"]]["materiais"] == {}
    assert c("no.material", {"chave": gel, "slot": "corpo", "material": {"cor": "vermelho"}}).status_code == 422
    # componente: só a porta esquerda gira 75° e o puxador muda de cor; desfazer volta ao estado anterior exato
    q = [0, 0, math.sin(math.radians(75) / 2), math.cos(math.radians(75) / 2)]
    c("componente.ajustar", {"chave": gel, "componente": "porta-esquerda", "alteracoes": {"rotacao_q": q}})
    c("componente.ajustar", {"chave": gel, "componente": "porta-esquerda/puxador", "alteracoes": {"materiais": {"metal": {"cor": "#000000"}}}})
    comps = _no(_cena(client, rev), nome="Geladeira")["componentes"]
    assert set(comps) == {"porta-esquerda", "porta-esquerda/puxador"}
    assert c("componente.ajustar", {"chave": gel, "componente": "/x", "alteracoes": {}}).status_code == 422
    client.post(f"{S}/revisoes/{rev}/desfazer", json={"versao_base": v})
    v += 1
    assert set(_no(_cena(client, rev), nome="Geladeira")["componentes"]) == {"porta-esquerda"}
    # remover leva a subárvore para a lixeira; desfazer restaura tudo
    rem = c("no.remover", {"chave": gel}).json()
    assert set(rem["chaves"]) == {gel, leite}
    assert not any(n["nome"] == "Leite" and n["pai"] == gel for n in _cena(client, rev)["nos"])
    client.post(f"{S}/revisoes/{rev}/desfazer", json={"versao_base": v})
    assert any(n["chave"] == leite for n in _cena(client, rev)["nos"])
    assert _cmd(client, rev, v + 1, "no.remover", {"chave": _no(_cena(client, rev), "IMOVEL")["chave"]}).status_code == 422


def test_versoes_salvas_sem_aprovacao_restaurar_e_comparar(client):
    p = _projeto(client)
    rev = p["revisao_atual"]["id"]
    pav = _no(_cena(client, rev), "PAVIMENTO")["chave"]
    sala = _cmd(client, rev, 1, "no.criar", {"tipo": "AMBIENTE", "pai": pav, "nome": "Suíte", "propriedades": SALA}).json()["chave"]
    cama = _cmd(client, rev, 2, "no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Cama", "posicao_mm": [2500, 2000, 0]}).json()["chave"]
    d = client.post(f"{S}/revisoes/{rev}/salvar-versao", json={"nome": "Primeira proposta"}).json()
    assert [x["nome"] for x in d["versoes"]] == ["Primeira proposta"] and len(d["versoes"][0]["hash_conteudo"]) == 64
    nova = d["revisao_atual"]["id"]
    assert nova != rev and d["revisao_atual"]["status"] == "EM_EDICAO"
    # versão salva não se altera; a cópia em edição mantém as mesmas chaves
    assert _cmd(client, rev, 3, "no.renomear", {"chave": cama, "nome": "X"}).status_code == 422
    assert _cmd(client, nova, 1, "no.transformar", {"chave": cama, "posicao_mm": [1200, 2000, 0]}).status_code == 200
    cmp = client.get(f"{S}/revisoes/{rev}/comparar/{nova}").json()["itens"]
    assert cmp[0]["nome"] == "Cama" and cmp[0]["mudancas"][0]["detalhe"] == "movido 1300,0 mm"
    # restaurar a versão 1: o estado atual vira uma versão antes, nada se perde
    d = client.post(f"{S}/revisoes/{rev}/restaurar").json()
    nomes = [x["nome"] for x in d["versoes"]]
    assert "Antes de restaurar a versão 1" in nomes and "Primeira proposta" in nomes
    assert _no(_cena(client, d["revisao_atual"]["id"]), nome="Cama")["posicao_mm"] == [2500, 2000, 0]
    # o histórico do projeto junta todas as versões: as 3 alterações aparecem, cada uma com onde aconteceu
    h = client.get(f"{S}/projetos/{p['id']}/historico").json()
    assert [c["tipo"] for c in h] == ["no.transformar", "no.criar", "no.criar"]
    assert h[0]["revisao"] == "Antes de restaurar a versão 1" and h[1]["revisao"] == "Primeira proposta"


def test_projeto_privado_dono_administrador_e_convidados(client):
    """T28 do aditivo: quem não é dono, convidado ou administrador não enxerga nada."""
    col = client.get("/api/auth/me").json()["coligada"]["id"]
    perfil = client.post("/api/perfis", json={"sistema": "STUDIO", "codigo": "PROJ_STU", "nome": "Projetista",
                                              "permissoes": [{"recurso": "STU_PROJETOS", "acoes": ["consultar", "incluir", "alterar", "arquivar"]},
                                                             {"recurso": "STU_CENA", "acoes": ["consultar", "alterar"]},
                                                             {"recurso": "STU_ARQUIVOS", "acoes": ["consultar", "incluir", "excluir"]}]})
    assert perfil.status_code == 201, perfil.text
    tokens = {}
    for email in ("ana.studio@erp.local", "bruno.studio@erp.local", "carla.studio@erp.local"):
        u = client.post("/api/usuarios", json={"nome": email.split("@")[0], "email": email, "senha": SENHA, "admin": False, "trocar_senha": False})
        assert u.status_code == 201, u.text
        client.put(f"/api/usuarios/{u.json()['id']}/acessos", json={"acessos": [{"coligada_id": col, "sistema": "STUDIO", "perfil_id": perfil.json()["id"]}]})
        tokens[email] = {"id": u.json()["id"], "h": {"Authorization": "Bearer " + client.post("/api/auth/login", data={"username": email, "password": SENHA}).json()["access_token"]}}
    ana, bruno, carla = (tokens[e] for e in ("ana.studio@erp.local", "bruno.studio@erp.local", "carla.studio@erp.local"))
    p = client.post(f"{S}/projetos", json={"nome": "Casa da Ana", "cliente_provisorio": "Ana"}, headers=ana["h"]).json()
    rev = p["revisao_atual"]["id"]
    # Bruno não vê na lista, nem pelo endereço, nem a cena, nem consegue mandar comando
    assert p["id"] not in [x["id"] for x in client.get(f"{S}/projetos", headers=bruno["h"]).json()]
    assert client.get(f"{S}/projetos/{p['id']}", headers=bruno["h"]).status_code == 404
    assert client.get(f"{S}/revisoes/{rev}/cena", headers=bruno["h"]).status_code == 404
    pav = _no(_cena(client, rev), "PAVIMENTO")["chave"]  # o administrador (cliente de teste) vê
    assert _cmd(client, rev, 1, "no.criar", {"tipo": "GRUPO", "pai": pav, "nome": "X"}, h=bruno["h"]).status_code == 404
    # convidado para VER: vê, mas não edita; convidado para EDITAR: edita; só o dono convida
    client.put(f"{S}/projetos/{p['id']}/participantes", json={"usuario_id": bruno["id"], "papel": "VER"}, headers=ana["h"])
    assert client.get(f"{S}/projetos/{p['id']}", headers=bruno["h"]).json()["meu_papel"] == "VER"
    assert _cmd(client, rev, 1, "no.criar", {"tipo": "GRUPO", "pai": pav, "nome": "X"}, h=bruno["h"]).status_code == 403
    assert client.put(f"{S}/projetos/{p['id']}/participantes", json={"usuario_id": carla["id"], "papel": "EDITAR"}, headers=bruno["h"]).status_code == 403
    client.put(f"{S}/projetos/{p['id']}/participantes", json={"usuario_id": carla["id"], "papel": "EDITAR"}, headers=ana["h"])
    assert _cmd(client, rev, 1, "no.criar", {"tipo": "GRUPO", "pai": pav, "nome": "Da Carla"}, h=carla["h"]).status_code == 200
    # o administrador também edita
    assert _cmd(client, rev, 2, "no.criar", {"tipo": "GRUPO", "pai": pav, "nome": "Do admin"}).status_code == 200
    # tirar o convite corta o acesso
    client.delete(f"{S}/projetos/{p['id']}/participantes/{bruno['id']}", headers=ana["h"])
    assert client.get(f"{S}/projetos/{p['id']}", headers=bruno["h"]).status_code == 404


def test_importar_ambiente_3d_em_mm_e_arquivos(client, tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_ARQUIVOS_DIR", str(tmp_path))
    amb = client.post("/api/ambientes3d/exemplo").json()
    p = _projeto(client)
    rev = p["revisao_atual"]["id"]
    pav = _no(_cena(client, rev), "PAVIMENTO")["chave"]
    r = client.post(f"{S}/revisoes/{rev}/importar-ambiente", json={"ambiente_id": amb["id"], "pai": pav, "versao_base": 1, "comando_id": uuid.uuid4().hex})
    assert r.status_code == 200, r.text
    nos = _cena(client, rev)["nos"]
    sala = next(n for n in nos if n["tipo"] == "AMBIENTE")
    assert sala["propriedades"]["contorno_mm"][1] == [4820.0, 0.0] and sala["propriedades"]["pe_direito_mm"] == 2770.0
    moveis = [n for n in nos if n["pai"] == sala["chave"] and n["tipo"] == "OBJETO"]
    assert len(moveis) == len(amb["itens"]) and all(m["dimensoes_mm"] for m in moveis)
    # porta e janela do Ambientes 3D viram aberturas presas às paredes, em mm
    abs_ = {n["propriedades"]["tipo_abertura"]: n for n in nos if n["tipo"] == "ABERTURA"}
    assert abs_["PORTA"]["propriedades"]["parede"] == 0 and abs_["PORTA"]["propriedades"]["distancia_mm"] == 250.0
    assert abs_["JANELA"]["dimensoes_mm"] == [1470.0, 120, 1250.0] and abs_["JANELA"]["propriedades"]["peitoril_mm"] == 1000.0
    assert client.get(f"{S}/projetos/{p['id']}").json()["ambientes"][0]["area_m2"] == round(4.82 * 3.92, 2)
    client.post(f"{S}/revisoes/{rev}/desfazer", json={"versao_base": 2})
    assert not any(n["tipo"] == "AMBIENTE" for n in _cena(client, rev)["nos"])
    # arquivos: guardados por hash (uma vez só), baixáveis, remoção só desvincula
    conteudo = b"%PDF-1.4 planta"
    f = client.post(f"{S}/projetos/{p['id']}/arquivos", data={"finalidade": "PLANTA"},
                    files={"arquivo": ("../../planta.pdf", conteudo, "application/pdf")}).json()["arquivos"][0]
    assert f["nome"] == "planta.pdf" and client.get(f"{S}/arquivos/{f['id']}/baixar").content == conteudo
    client.post(f"{S}/projetos/{p['id']}/arquivos", data={"finalidade": "PLANTA"}, files={"arquivo": ("b.pdf", conteudo, "application/pdf")})
    assert len([x for x in tmp_path.rglob("*") if x.is_file()]) == 1
    client.post(f"{S}/arquivos/{f['id']}/remover", json={"motivo": "Planta antiga"})
    assert client.get(f"{S}/arquivos/{f['id']}/baixar").status_code == 404


def test_assinatura_s3_confere_com_os_exemplos_da_aws():
    from datetime import datetime, timezone
    from urllib.parse import parse_qs, urlparse

    from app.modules.studio.armazenamento import assinar, url_pre_assinada
    quando = datetime(2013, 5, 24, tzinfo=timezone.utc)
    k, s = "AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
    vazio = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    cab = {"host": "examplebucket.s3.amazonaws.com", "range": "bytes=0-9", "x-amz-content-sha256": vazio, "x-amz-date": "20130524T000000Z"}
    auth = assinar("GET", "examplebucket.s3.amazonaws.com", "/test.txt", cab, vazio, k, s, "us-east-1", quando)
    assert auth.endswith("Signature=f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41")
    url = url_pre_assinada("examplebucket.s3.amazonaws.com", "/test.txt", k, s, "us-east-1", quando, 86400)
    assert parse_qs(urlparse(url).query)["X-Amz-Signature"] == ["aeeed9bbccd4d02ee5c0109b86d86835f995330da4c265957d157751f604d404"]


def test_paredes_e_aberturas_mover_dividir_unir_e_desfazer(client):
    """Etapa 2 do aditivo: paredes reais (altura, espessura, cor por parede), arrastar a parede leva as aberturas
    junto, abertura não sai da parede nem passa da altura, e o desfazer volta tudo exatamente."""
    p = _projeto(client)
    rev = p["revisao_atual"]["id"]
    pav = _no(_cena(client, rev), "PAVIMENTO")["chave"]
    v = 1
    def cmd(tipo, dados, ok=True):
        nonlocal v
        r = _cmd(client, rev, v, tipo, dados)
        assert (r.status_code == 200) == ok, r.text
        if ok:
            v = r.json()["versao"]
        return r
    sala = cmd("no.criar", {"tipo": "AMBIENTE", "pai": pav, "nome": "Sala", "propriedades": SALA}).json()["chave"]
    # porta na parede 1 (x = 5000, de y = 0 a 4000), a 1000 mm do início; janela na parede 0
    porta = cmd("no.criar", {"tipo": "ABERTURA", "pai": sala, "nome": "Porta", "propriedades":
                             {"tipo_abertura": "PORTA", "parede": 1, "distancia_mm": 1000}}).json()["chave"]
    janela = cmd("no.criar", {"tipo": "ABERTURA", "pai": sala, "nome": "Janela", "dimensoes_mm": [1500, 120, 1200],
                              "propriedades": {"tipo_abertura": "JANELA", "parede": 0, "distancia_mm": 1000}}).json()["chave"]
    c = _cena(client, rev)
    assert _no(c, nome="Porta")["dimensoes_mm"] == [800, 40, 2100] and _no(c, nome="Janela")["propriedades"]["peitoril_mm"] == 1000
    # não cabe / sobrepõe / passa da altura → recusado
    cmd("no.criar", {"tipo": "ABERTURA", "pai": sala, "nome": "Grande", "dimensoes_mm": [4500, 120, 2100],
                     "propriedades": {"tipo_abertura": "PORTA", "parede": 1, "distancia_mm": 0}}, ok=False)
    r = cmd("no.criar", {"tipo": "ABERTURA", "pai": sala, "nome": "Outra", "propriedades":
                         {"tipo_abertura": "PORTA", "parede": 1, "distancia_mm": 1500}}, ok=False)
    assert "se sobrepõem" in r.json()["detail"]
    cmd("no.propriedades", {"chave": janela, "propriedades": {"peitoril_mm": 1600}}, ok=False)
    cmd("parede.ajustar", {"chave": sala, "parede": 0, "altura_mm": 2000}, ok=False)  # cortaria a janela
    # parede 0 (y = 0) vai 500 mm para fora: as vizinhas esticam; a porta (parede 1) fica no mesmo lugar do mundo
    cmd("parede.mover", {"chave": sala, "parede": 0, "deslocamento_mm": 500})
    c = _cena(client, rev)
    amb = _no(c, nome="Sala")["propriedades"]
    assert amb["contorno_mm"][:2] == [[0, -500], [5000, -500]]
    assert _no(c, nome="Porta")["propriedades"]["distancia_mm"] == 1500  # 500 a mais desde o novo início
    assert _no(c, nome="Janela")["propriedades"]["distancia_mm"] == 1000
    # altura, espessura e cor só da parede 2
    cmd("parede.ajustar", {"chave": sala, "parede": 2, "altura_mm": 1100, "espessura_mm": 150, "cor": "#AABBCC"})
    assert _no(_cena(client, rev), nome="Sala")["propriedades"]["paredes"][2] == {"altura_mm": 1100.0, "espessura_mm": 150.0, "cor": "#AABBCC"}
    cmd("parede.ajustar", {"chave": sala, "parede": 2, "altura_mm": 50}, ok=False)
    # dividir a parede 1 a 1000 mm: a porta (a 1500) passa para a parede nova; dividir no meio da porta é recusado
    cmd("parede.dividir", {"chave": sala, "parede": 1, "distancia_mm": 1800}, ok=False)
    cmd("parede.dividir", {"chave": sala, "parede": 1, "distancia_mm": 1000})
    c = _cena(client, rev)
    assert len(_no(c, nome="Sala")["propriedades"]["contorno_mm"]) == 5
    assert _no(c, nome="Porta")["propriedades"] | {} == {**_no(c, nome="Porta")["propriedades"], "parede": 2, "distancia_mm": 500}
    assert _no(c, nome="Sala")["propriedades"]["paredes"][3]["cor"] == "#AABBCC"  # a parede de cor andou um índice
    # canto novo empurrado 300 mm para fora (vira um nicho) e depois tirado: volta a ser uma parede só
    cmd("parede.vertice", {"chave": sala, "vertice": 2, "posicao_mm": [5300, 500]})
    cmd("parede.vertice", {"chave": sala, "vertice": 2, "posicao_mm": [5000, 500]})
    cmd("parede.unir", {"chave": sala, "vertice": 2})
    c = _cena(client, rev)
    assert len(_no(c, nome="Sala")["propriedades"]["contorno_mm"]) == 4
    assert _no(c, nome="Porta")["propriedades"]["parede"] == 1 and _no(c, nome="Porta")["propriedades"]["distancia_mm"] == 1500
    # mover a abertura pelo lado da parede; duplicar põe a cópia ao lado
    cmd("no.propriedades", {"chave": porta, "propriedades": {"distancia_mm": 300}})
    cmd("no.duplicar", {"chave": porta})
    assert sorted(n["propriedades"]["distancia_mm"] for n in _cena(client, rev)["nos"] if n["tipo"] == "ABERTURA" and n["propriedades"]["parede"] == 1) == [300, 1200]
    cmd("no.reparentar", {"chave": porta, "pai": pav}, ok=False)
    # desfazer tudo volta exatamente ao começo (sala retangular de 5000 x 4000, porta a 1000 mm)
    while True:
        r = client.post(f"{S}/revisoes/{rev}/desfazer", json={"versao_base": v})
        if r.status_code != 200:
            break
        v = r.json()["versao"]
        if len([n for n in _cena(client, rev)["nos"] if n["tipo"] == "ABERTURA"]) == 2 and                 _no(_cena(client, rev), nome="Sala")["propriedades"].get("paredes") is None and                 _no(_cena(client, rev), nome="Sala")["propriedades"]["contorno_mm"] == SALA["contorno_mm"]:
            break
    c = _cena(client, rev)
    assert _no(c, nome="Porta")["propriedades"]["distancia_mm"] == 1000 and _no(c, nome="Porta")["propriedades"]["parede"] == 1


def test_juntas_encaixes_variantes_luzes_e_colisao(client):
    """Etapa 3 do aditivo: articulações com limites e intertravamento, encaixes que acompanham a peça, variantes com
    compatibilidade, luzes/circuitos, colisão (avisar/impedir) e remover/duplicar com conteúdo (T05–T09, T14–T19,
    T22, T31)."""
    p = _projeto(client)
    rev = p["revisao_atual"]["id"]
    pav = _no(_cena(client, rev), "PAVIMENTO")["chave"]
    v = 1

    def cmd(tipo, dados, ok=True):
        nonlocal v
        r = _cmd(client, rev, v, tipo, dados)
        assert (r.status_code == 200) == ok, (tipo, r.text)
        if ok:
            v = r.json()["versao"]
        return r

    def no(chave):
        return next(n for n in _cena(client, rev)["nos"] if n["chave"] == chave)
    sala = cmd("no.criar", {"tipo": "AMBIENTE", "pai": pav, "nome": "Cozinha",
                            "propriedades": {"contorno_mm": [[0, 0], [6000, 0], [6000, 5000], [0, 5000]]}}).json()["chave"]
    gel = cmd("no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Geladeira", "modelo": "generico:GELADEIRA", "posicao_mm": [1000, 1000, 0]}).json()["chave"]
    d = no(gel)
    assert d["dimensoes_mm"] == [900, 700, 1800] and "ARTICULADO" in d["definicao"]["comportamentos"]
    assert d["definicao"]["juntas"]["porta-geladeira"]["max"] == 120
    # T05/T07: limites; a gaveta só abre com a porta a 90° e a porta não fecha com a gaveta aberta
    cmd("junta.definir", {"chave": gel, "junta": "porta-geladeira", "valor": 130}, ok=False)
    cmd("junta.definir", {"chave": gel, "junta": "porta-geladeira", "valor": 75})
    assert "90" in cmd("junta.definir", {"chave": gel, "junta": "gaveta-legumes", "valor": 200}, ok=False).json()["detail"]
    cmd("junta.definir", {"chave": gel, "junta": "porta-geladeira", "valor": 95})
    cmd("junta.definir", {"chave": gel, "junta": "gaveta-legumes", "valor": 200})
    assert "Feche" in cmd("junta.definir", {"chave": gel, "junta": "porta-geladeira", "valor": 30}, ok=False).json()["detail"]
    cmd("junta.definir", {"chave": gel, "junta": "porta-freezer", "valor": 60})  # folha independente
    cmd("junta.definir", {"chave": gel, "junta": "prateleira-2", "valor": 25}, ok=False)  # só de 20 em 20 mm
    cmd("junta.definir", {"chave": gel, "junta": "prateleira-2", "valor": 40})
    cmd("componente.ajustar", {"chave": gel, "componente": "porta-geladeira", "alteracoes": {"junta": 300}}, ok=False)
    comps = no(gel)["componentes"]
    assert comps["porta-geladeira"]["junta"] == 95 and comps["gaveta-legumes"]["junta"] == 200 and comps["porta-freezer"]["junta"] == 60
    client.post(f"{S}/revisoes/{rev}/desfazer", json={"versao_base": v})
    v += 1
    assert "prateleira-2" not in no(gel)["componentes"]
    # T08: garrafa vai no suporte da porta (acompanha a porta); leite na prateleira (fica no corpo)
    sk = no(gel)["definicao"]["sockets"]
    garrafa = cmd("no.criar", {"tipo": "OBJETO", "pai": gel, "nome": "Garrafa", "modelo": "generico:GARRAFA", "socket": "garrafas-porta",
                               "posicao_mm": [-450, 60, 0]}).json()["chave"]
    g = no(garrafa)
    assert g["propriedades"]["encaixe"] == {"socket": "garrafas-porta", "componente": "porta-geladeira"}
    assert g["posicao_mm"][2] == sk["garrafas-porta"]["z"]
    leite = cmd("no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Leite", "modelo": "generico:CAIXA_LEITE", "posicao_mm": [3000, 3000, 0]}).json()["chave"]
    cmd("no.encaixar", {"chave": leite, "pai": gel, "socket": "prateleira-1", "posicao_mm": [5000, 0, 0]}, ok=False)  # fora da prateleira
    cmd("no.encaixar", {"chave": leite, "pai": gel, "socket": "prateleira-1", "posicao_mm": [100, 50, 0]})
    assert no(leite)["propriedades"]["encaixe"]["componente"] == "prateleira-1" and no(leite)["pai"] == gel
    alta = cmd("no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Garrafa alta", "modelo": "generico:GARRAFA", "posicao_mm": [3000, 2000, 0]}).json()["chave"]
    cmd("no.dimensionar", {"chave": alta, "dimensoes_mm": [75, 75, 500]}, ok=False)  # garrafa é medida fixa
    talher = cmd("no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Garfo", "modelo": "generico:TALHER", "posicao_mm": [3000, 4000, 0]}).json()["chave"]
    assert "aceita" in cmd("no.encaixar", {"chave": talher, "pai": gel, "socket": "prateleira-2", "posicao_mm": [0, 0, 0]}, ok=False).json()["detail"]
    # T09: divisor na gaveta do balcão e talher no divisor (a gaveta leva tudo)
    bal = cmd("no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Balcão", "modelo": "generico:BALCAO", "posicao_mm": [4000, 400, 0]}).json()["chave"]
    sk_b = no(bal)["definicao"]["sockets"]["gaveta-1"]
    div = cmd("no.criar", {"tipo": "OBJETO", "pai": bal, "nome": "Divisor", "modelo": "generico:DIVISOR_TALHERES", "socket": "gaveta-1",
                           "posicao_mm": [0, (sk_b["y"][0] + sk_b["y"][1]) / 2, 0]}).json()["chave"]
    cmd("no.encaixar", {"chave": talher, "pai": div, "socket": "compartimento-2", "posicao_mm": [0, 0, 0]})
    assert no(talher)["pai"] == div and no(div)["propriedades"]["encaixe"]["componente"] == "gaveta-1"
    cmd("junta.definir", {"chave": bal, "junta": "gaveta-1", "valor": 300})
    # T16/T17: torneira de borda numa banheira sem borda é recusada; de piso com alcance, aceita; acabamentos independentes
    ban = cmd("no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Banheira", "modelo": "generico:BANHEIRA", "posicao_mm": [3000, 2500, 0]}).json()["chave"]
    cmd("no.variante", {"chave": ban, "opcao": "acabamento", "valor": "cobre"}, ok=False)  # minimalista não tem cobre
    cmd("no.variante", {"chave": ban, "opcao": "acabamento", "valor": "branco-fosco"})
    cmd("no.variante", {"chave": ban, "opcao": "estilo", "valor": "classica"}, ok=False)  # branco fosco não existe na clássica
    cmd("no.variante", {"chave": ban, "opcao": "acabamento", "valor": "branco-brilhante"})
    cmd("no.variante", {"chave": ban, "opcao": "estilo", "valor": "basica"})
    tb = cmd("no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Torneira de borda", "modelo": "generico:TORNEIRA", "posicao_mm": [500, 4000, 0]}).json()["chave"]
    cmd("no.variante", {"chave": tb, "opcao": "montagem", "valor": "BORDA"})
    cmd("no.encaixar", {"chave": tb, "pai": ban, "socket": "borda", "posicao_mm": [0, 0, 0]})
    cmd("no.variante", {"chave": tb, "opcao": "acabamento", "valor": "preto-fosco"})
    assert no(ban)["propriedades"]["variantes"]["acabamento"] == "branco-brilhante"  # trocar a torneira não muda a banheira
    # a clássica não tem borda: com a torneira de borda instalada, a troca é recusada com o conflito explicado
    assert "Não dá para trocar" in cmd("no.variante", {"chave": ban, "opcao": "estilo", "valor": "classica"}, ok=False).json()["detail"]
    lux = cmd("no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Banheira luxo", "modelo": "generico:BANHEIRA", "posicao_mm": [3000, 1200, 0]}).json()["chave"]
    cmd("no.variante", {"chave": lux, "opcao": "acabamento", "valor": "solid-surface"})
    cmd("no.variante", {"chave": lux, "opcao": "estilo", "valor": "luxo"})
    t2 = cmd("no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Torneira 2", "modelo": "generico:TORNEIRA", "posicao_mm": [800, 4000, 0]}).json()["chave"]
    cmd("no.variante", {"chave": t2, "opcao": "montagem", "valor": "BORDA"})
    assert "borda" in cmd("no.encaixar", {"chave": t2, "pai": lux, "socket": "borda", "posicao_mm": [0, 0, 0]}, ok=False).json()["detail"]
    cmd("no.variante", {"chave": t2, "opcao": "montagem", "valor": "PISO"})
    cmd("no.encaixar", {"chave": t2, "pai": lux, "socket": "piso-lateral", "posicao_mm": [0, 0, 0]})
    cmd("no.variante", {"chave": t2, "opcao": "montagem", "valor": "BORDA"}, ok=False)  # o encaixe de piso não aceita
    cmd("junta.definir", {"chave": lux, "junta": "agua", "valor": 300})
    # T14/T15: planta no vaso; trocar o formato do vaso e a espécie mantém o conjunto; vaso pequeno demais é sinalizado
    vaso = cmd("no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Vaso", "modelo": "generico:VASO", "posicao_mm": [5500, 4500, 0]}).json()["chave"]
    pl = cmd("no.criar", {"tipo": "OBJETO", "pai": vaso, "nome": "Planta", "modelo": "generico:PLANTA", "socket": "solo", "posicao_mm": [0, 0, 0]}).json()["chave"]
    assert isinstance(no(pl)["propriedades"]["semente"], int)
    cmd("no.variante", {"chave": vaso, "opcao": "formato", "valor": "conico"})
    cmd("no.variante", {"chave": pl, "opcao": "especie", "valor": "ficus-lira"})
    r = cmd("no.dimensionar", {"chave": vaso, "dimensoes_mm": [200, 200, 225]})
    assert any("não cabe" in a for a in r.json()["avisos"])
    cmd("no.dimensionar", {"chave": vaso, "dimensoes_mm": [200, 300, 225]}, ok=False)  # uniforme: mesma proporção
    # T18/T19: luz em Kelvin e interruptor do circuito
    lum = cmd("no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Luminária", "modelo": "generico:LUMINARIA", "posicao_mm": [5500, 500, 0]}).json()["chave"]
    cmd("luz.ajustar", {"chave": lum, "luz": {"temperatura_k": 6500, "circuito": "Cozinha"}})
    cmd("luz.ajustar", {"chave": lum, "luz": {"temperatura_k": 900}}, ok=False)
    cmd("luz.ajustar", {"chave": gel, "luz": {"modo": "LIGADA"}})
    cmd("circuito.definir", {"circuito": "Cozinha", "ligado": False})
    im = next(n for n in _cena(client, rev)["nos"] if n["tipo"] == "IMOVEL")
    assert im["propriedades"]["circuitos"] == {"Cozinha": False} and no(lum)["propriedades"]["luz"]["temperatura_k"] == 6500
    cmd("cena.iluminacao", {"preset": "NOITE"})
    # T06: colisão — avisa por padrão; em modo "impedir" o movimento é recusado
    s1 = cmd("no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Sofá 1", "modelo": "generico:SOFA", "posicao_mm": [2000, 4000, 0]}).json()["chave"]
    r = cmd("no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Sofá 2", "modelo": "generico:SOFA", "posicao_mm": [2500, 4100, 0]})
    s2 = r.json()["chave"]
    assert any("Sofá 1" in a for a in r.json()["avisos"])
    cmd("no.colisao", {"chave": s1, "modo": "ESTRITO"})
    cmd("no.transformar", {"chave": s2, "posicao_mm": [2600, 4100, 0]}, ok=False)
    cmd("no.transformar", {"chave": s2, "posicao_mm": [4500, 4400, 0]})
    assert "invade" in " ".join(cmd("no.transformar", {"chave": s2, "posicao_mm": [5500, 4400, 0]}).json()["avisos"])
    # T22: duplicar sem o conteúdo
    dup = cmd("no.duplicar", {"chave": gel, "deslocamento_mm": [0, 1200, 0], "com_conteudo": False}).json()
    assert len(dup["chaves"]) == 1
    # T31: excluir a geladeira com conteúdo exige decidir; "soltar" deixa os itens no ambiente; desfazer devolve
    assert "encaixado" in cmd("no.remover", {"chave": gel}, ok=False).json()["detail"]
    soltar = {garrafa: {"pai": sala, "posicao_mm": [1000, 600, 300], "rotacao_q": [0, 0, 0, 1]},
              leite: {"pai": sala, "posicao_mm": [1000, 1100, 400], "rotacao_q": [0, 0, 0, 1]}}
    cmd("no.remover", {"chave": gel, "conteudo": "SOLTAR", "soltar": soltar})
    assert no(garrafa)["pai"] == sala and "encaixe" not in no(garrafa)["propriedades"]
    client.post(f"{S}/revisoes/{rev}/desfazer", json={"versao_base": v})
    v += 1
    assert no(garrafa)["pai"] == gel and no(garrafa)["propriedades"]["encaixe"]["socket"] == "garrafas-porta"
    client.post(f"{S}/revisoes/{rev}/refazer", json={"versao_base": v})
    v += 1
    assert no(leite)["pai"] == sala
    # a definição é derivada do modelo e não entra no conteúdo comparado
    assert client.get(f"{S}/revisoes/{rev}/comparar/{rev}").json()["itens"] == []
