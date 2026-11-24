"""claude-2 — Studio de projetos (Design Studio, fase F1): projeto com revisão inicial e idempotência, comandos com
versão (409 em conflito), desfazer, fluxo da revisão (envio, decisão pelo hash, revisão filha), comparação e arquivos.
Cenários de referência da especificação: T-001, T-002, T-003, T-004."""
import uuid

S = "/api/studio"
A = "/api/ambientes3d"


def _projeto(client, **extra):
    corpo = {"nome": "Apartamento Ponta Negra", "cliente_provisorio": "Cliente em prospecção", **extra}
    r = client.post(f"{S}/projetos", json=corpo)
    assert r.status_code == 201, r.text
    return r.json()


def _cmd(client, rev, versao, tipo, dados, cid=None):
    return client.post(f"{S}/revisoes/{rev}/comandos",
                       json={"comando_id": cid or uuid.uuid4().hex, "tipo": tipo, "dados": dados, "versao_base": versao})


def test_projeto_nasce_com_revisao_e_respeita_idempotencia(client):
    p = _projeto(client)
    assert p["codigo"].startswith("ST") and p["status"] == "ABERTO"
    assert [r["status"] for r in p["revisoes"]] == ["RASCUNHO"] and p["revisao_atual"]["sequencia"] == 1
    # T-002: mesma chave e mesmos dados → o mesmo projeto; dados diferentes → 409
    corpo = {"nome": "Casa do lago", "cliente_provisorio": "Fulano"}
    a = client.post(f"{S}/projetos", json=corpo, headers={"Idempotency-Key": "chave-casa-lago-1"}).json()
    b = client.post(f"{S}/projetos", json=corpo, headers={"Idempotency-Key": "chave-casa-lago-1"}).json()
    assert a["id"] == b["id"]
    c = client.post(f"{S}/projetos", json={**corpo, "nome": "Outra casa"}, headers={"Idempotency-Key": "chave-casa-lago-1"})
    assert c.status_code == 409
    # sem cliente nenhum, ou filial fora do acesso (T-001): recusado e nada criado
    antes = len(client.get(f"{S}/projetos").json())
    assert client.post(f"{S}/projetos", json={"nome": "Sem cliente"}).status_code == 422
    assert client.post(f"{S}/projetos", json={"nome": "Outra filial", "cliente_provisorio": "X", "filial_id": 99999}).status_code == 422
    assert len(client.get(f"{S}/projetos").json()) == antes


def test_comandos_com_versao_conflito_idempotencia_e_desfazer(client):
    p = _projeto(client)
    rev = p["revisao_atual"]["id"]
    # validar não grava nada
    v = client.post(f"{S}/revisoes/{rev}/comandos/validar",
                    json={"comando_id": uuid.uuid4().hex, "tipo": "ambiente.criar", "dados": {"nome": "Sala"}, "versao_base": 1})
    assert v.status_code == 200 and v.json()["valido"]
    assert client.get(f"{S}/projetos/{p['id']}").json()["ambientes"] == []
    cid = uuid.uuid4().hex
    r1 = _cmd(client, rev, 1, "ambiente.criar", {"nome": "Sala de estar", "largura": 5, "profundidade": 4}, cid)
    assert r1.status_code == 200 and r1.json()["versao"] == 2
    # o mesmo comando repetido devolve o mesmo resultado, sem criar outro ambiente
    rep = _cmd(client, rev, 1, "ambiente.criar", {"nome": "Sala de estar", "largura": 5, "profundidade": 4}, cid)
    assert rep.json()["repetido"] and rep.json()["ambiente_id"] == r1.json()["ambiente_id"]
    assert _cmd(client, rev, 2, "ambiente.criar", {"nome": "Outro nome"}, cid).status_code == 409
    # T-003: duas telas com a mesma versão de base: a segunda recebe 409 e nada é gravado
    ok = _cmd(client, rev, 2, "ambiente.criar", {"nome": "Cozinha", "tipo": "COZINHA"})
    conflito = _cmd(client, rev, 2, "ambiente.criar", {"nome": "Varanda"})
    assert ok.status_code == 200 and conflito.status_code == 409
    assert conflito.json()["detail"][0]["type"] == "VERSAO_CONFLITO" and conflito.json()["detail"][0]["versao_atual"] == 3
    nomes = sorted(a["nome"] for a in client.get(f"{S}/projetos/{p['id']}").json()["ambientes"])
    assert nomes == ["Cozinha", "Sala de estar"]
    # renomear e desfazer: o nome volta; desfazer de novo desfaz a criação da cozinha
    cozinha = ok.json()["ambiente_id"]
    assert _cmd(client, rev, 3, "ambiente.renomear", {"ambiente_id": cozinha, "nome": "Cozinha gourmet"}).json()["versao"] == 4
    assert client.post(f"{S}/revisoes/{rev}/desfazer", json={"versao_base": 4}).json()["versao"] == 5
    assert "Cozinha" in [a["nome"] for a in client.get(f"{S}/projetos/{p['id']}").json()["ambientes"]]
    client.post(f"{S}/revisoes/{rev}/desfazer", json={"versao_base": 5})
    assert [a["nome"] for a in client.get(f"{S}/projetos/{p['id']}").json()["ambientes"]] == ["Sala de estar"]
    hist = client.get(f"{S}/revisoes/{rev}/comandos").json()
    assert [h["tipo"] for h in hist][:2] == ["ambiente.remover", "ambiente.renomear"]
    # dados inválidos: 422 e a versão não muda
    assert _cmd(client, rev, 6, "ambiente.criar", {"nome": "X"}).status_code == 422
    assert _cmd(client, rev, 6, "comando.inexistente", {}).status_code == 422
    assert client.get(f"{S}/projetos/{p['id']}").json()["revisao_atual"]["versao_cena"] == 6


def test_fluxo_da_revisao_aprovada_e_imutavel(client):
    p = _projeto(client)
    rev = p["revisao_atual"]["id"]
    sala = _cmd(client, rev, 1, "ambiente.criar", {"nome": "Sala", "largura": 4, "profundidade": 3}).json()["ambiente_id"]
    # a edição pelo editor de ambientes conta na versão da revisão
    item = client.get(f"{A}/{sala}").json()
    assert item["studio"]["editavel"] and item["studio"]["revisao"] == 1
    assert client.put(f"{A}/{sala}/materiais", json={"materiais": {"piso": "PORCELANATO_CLARO", "paredes": "#EEE9E0",
                                                                   "teto": "#FFFFFF", "paredes_cor": {}}}).status_code == 200
    assert client.get(f"{S}/projetos/{p['id']}").json()["revisao_atual"]["versao_cena"] == 3
    enviado = client.post(f"{S}/revisoes/{rev}/enviar").json()
    hash_ = enviado["revisao_atual"]["hash_conteudo"]
    assert enviado["revisao_atual"]["status"] == "EM_ANALISE" and len(hash_) == 64
    # em análise: nem comando nem edição direta
    assert _cmd(client, rev, 3, "ambiente.criar", {"nome": "Quarto"}).status_code == 422
    assert client.put(f"{A}/{sala}/materiais", json={"materiais": {"piso": "MADEIRA_CLARA", "paredes": "#EEE9E0",
                                                                   "teto": "#FFFFFF", "paredes_cor": {}}}).status_code == 422
    # decidir sobre conteúdo diferente do que foi visto: 409
    assert client.post(f"{S}/revisoes/{rev}/decidir", json={"decisao": "APROVAR", "hash_conteudo": "0" * 64}).status_code == 409
    aprovado = client.post(f"{S}/revisoes/{rev}/decidir", json={"decisao": "APROVAR", "hash_conteudo": hash_}).json()
    assert aprovado["revisao_aprovada_id"] == rev and aprovado["revisao_rascunho_id"] is None
    # T-004: mudança depois da aprovação abre revisão filha; a aprovada não muda
    assert client.post(f"{S}/projetos/{p['id']}/revisoes", json={"motivo": "x"}).status_code == 422
    filho = client.post(f"{S}/projetos/{p['id']}/revisoes", json={"motivo": "Cliente pediu porcelanato"}).json()
    nova = filho["revisao_atual"]
    assert nova["sequencia"] == 2 and nova["revisao_pai_id"] == rev and nova["status"] == "RASCUNHO"
    copia = filho["ambientes"][0]["id"]
    assert copia != sala
    client.put(f"{A}/{copia}/materiais", json={"materiais": {"piso": "MADEIRA_ESCURA", "paredes": "#EEE9E0",
                                                             "teto": "#FFFFFF", "paredes_cor": {}}})
    assert client.get(f"{A}/{sala}").json()["materiais"]["piso"] == "PORCELANATO_CLARO"
    revs = {r["sequencia"]: r for r in client.get(f"{S}/projetos/{p['id']}").json()["revisoes"]}
    assert revs[1]["status"] == "APROVADA" and revs[1]["hash_conteudo"] == hash_
    cmp = client.get(f"{S}/revisoes/{rev}/comparar/{nova['id']}").json()
    assert cmp["ambientes"][0]["situacao"] == "ALTERADO"
    assert any(m["campo"] == "Material: piso" and m["depois"] == "MADEIRA_ESCURA" for m in cmp["ambientes"][0]["mudancas"])
    # devolver exige motivo e abre outra revisão em rascunho; aprovar a 3 substitui a 1
    h2 = client.post(f"{S}/revisoes/{nova['id']}/enviar").json()["revisao_atual"]["hash_conteudo"]
    assert client.post(f"{S}/revisoes/{nova['id']}/decidir", json={"decisao": "DEVOLVER", "hash_conteudo": h2}).status_code == 422
    dev = client.post(f"{S}/revisoes/{nova['id']}/decidir",
                      json={"decisao": "DEVOLVER", "motivo": "Faltou a medida da janela", "hash_conteudo": h2}).json()
    r3 = dev["revisao_atual"]
    assert r3["sequencia"] == 3 and r3["status"] == "RASCUNHO"
    h3 = client.post(f"{S}/revisoes/{r3['id']}/enviar").json()["revisao_atual"]["hash_conteudo"]
    fim = client.post(f"{S}/revisoes/{r3['id']}/decidir", json={"decisao": "APROVAR", "hash_conteudo": h3}).json()
    st = {r["sequencia"]: r["status"] for r in fim["revisoes"]}
    assert st == {1: "SUBSTITUIDA", 2: "DEVOLVIDA", 3: "APROVADA"}


def test_importar_ambiente_avulso_duplicar_e_arquivar(client):
    avulso = client.post(f"{A}/exemplo").json()
    assert avulso["studio"] is None
    p = _projeto(client)
    rev = p["revisao_atual"]["id"]
    assert avulso["id"] in [a["id"] for a in client.get(f"{S}/ambientes-avulsos").json()]
    r = _cmd(client, rev, 1, "ambiente.importar", {"ambiente_id": avulso["id"]})
    assert r.status_code == 200 and r.json()["ambiente_id"] == avulso["id"]
    assert client.get(f"{A}/{avulso['id']}").json()["studio"]["codigo"] == p["codigo"]
    # duplicar: projeto novo, revisão 1, cópia do conteúdo, sem aprovações
    d = client.post(f"{S}/projetos/{p['id']}/duplicar").json()
    assert d["nome"].startswith("Cópia de") and d["revisao_aprovada_id"] is None
    assert len(d["ambientes"]) == 1 and d["ambientes"][0]["id"] != avulso["id"]
    # arquivar exige motivo, some da lista padrão e bloqueia alterações
    assert client.post(f"{S}/projetos/{d['id']}/arquivar", json={"motivo": "ok"}).status_code == 422
    client.post(f"{S}/projetos/{d['id']}/arquivar", json={"motivo": "Cliente desistiu da reforma"})
    assert d["id"] not in [x["id"] for x in client.get(f"{S}/projetos").json()]
    assert d["id"] in [x["id"] for x in client.get(f"{S}/projetos", params={"arquivados": True}).json()]
    assert _cmd(client, d["revisao_atual"]["id"], 1, "ambiente.criar", {"nome": "Quarto"}).status_code == 422
    assert client.post(f"{S}/projetos/{d['id']}/reativar").json()["status"] == "EM_ANDAMENTO"


def test_edicao_do_cadastro_com_versao(client):
    p = _projeto(client)
    corpo = {"nome": "Apartamento Ponta Negra — torre 2", "cliente_provisorio": "Cliente em prospecção",
             "local_obra": {"cidade": "Manaus", "uf": "AM"}, "versao": p["versao"]}
    r = client.put(f"{S}/projetos/{p['id']}", json=corpo)
    assert r.status_code == 200 and r.json()["versao"] == p["versao"] + 1 and r.json()["local_obra"]["cidade"] == "Manaus"
    assert client.put(f"{S}/projetos/{p['id']}", json=corpo).status_code == 409  # versão velha


def test_arquivos_do_projeto(client, tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_ARQUIVOS_DIR", str(tmp_path))
    p = _projeto(client)
    conteudo = b"%PDF-1.4 planta de teste"
    r = client.post(f"{S}/projetos/{p['id']}/arquivos", data={"finalidade": "PLANTA"},
                    files={"arquivo": ("../../planta.pdf", conteudo, "application/pdf")})
    assert r.status_code == 201, r.text
    f = r.json()["arquivos"][0]
    assert f["nome"] == "planta.pdf" and f["status"] == "ATIVO" and len(f["sha256"]) == 64
    assert client.get(f"{S}/arquivos/{f['id']}/baixar").content == conteudo
    # o mesmo conteúdo enviado de novo é guardado uma vez só no armazenamento
    client.post(f"{S}/projetos/{p['id']}/arquivos", data={"finalidade": "PLANTA"}, files={"arquivo": ("copia.pdf", conteudo, "application/pdf")})
    assert len([x for x in tmp_path.rglob("*") if x.is_file()]) == 1
    assert client.post(f"{S}/projetos/{p['id']}/arquivos", data={"finalidade": "XYZ"},
                       files={"arquivo": ("a.txt", b"x", "text/plain")}).status_code == 422
    # remover exige motivo e só desvincula (o conteúdo fica guardado)
    assert client.post(f"{S}/arquivos/{f['id']}/remover", json={"motivo": "x"}).status_code == 422
    rem = client.post(f"{S}/arquivos/{f['id']}/remover", json={"motivo": "Planta antiga, substituída"}).json()
    assert next(x for x in rem["arquivos"] if x["id"] == f["id"])["status"] == "REMOVIDO"
    assert client.get(f"{S}/arquivos/{f['id']}/baixar").status_code == 404
    assert len([x for x in tmp_path.rglob("*") if x.is_file()]) == 1


def test_assinatura_s3_confere_com_os_exemplos_da_aws():
    """SigV4 do armazenamento (bucket S3 do Railway) contra os exemplos publicados pela AWS."""
    from datetime import datetime, timezone
    from urllib.parse import parse_qs, urlparse

    from app.modules.studio.armazenamento import assinar, url_pre_assinada
    quando = datetime(2013, 5, 24, tzinfo=timezone.utc)
    k, s = "AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
    vazio = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    cab = {"host": "examplebucket.s3.amazonaws.com", "range": "bytes=0-9", "x-amz-content-sha256": vazio,
           "x-amz-date": "20130524T000000Z"}
    auth = assinar("GET", "examplebucket.s3.amazonaws.com", "/test.txt", cab, vazio, k, s, "us-east-1", quando)
    assert auth.endswith("Signature=f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41")
    url = url_pre_assinada("examplebucket.s3.amazonaws.com", "/test.txt", k, s, "us-east-1", quando, 86400)
    assert parse_qs(urlparse(url).query)["X-Amz-Signature"] == ["aeeed9bbccd4d02ee5c0109b86d86835f995330da4c265957d157751f604d404"]
