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
    moveis = [n for n in nos if n["pai"] == sala["chave"]]
    assert len(moveis) == len(amb["itens"]) and all(m["dimensoes_mm"] for m in moveis)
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
