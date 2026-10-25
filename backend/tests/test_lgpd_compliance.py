"""Governança LGPD e compliance: bases legais, operadores, evidências, retenção/anonimização, RIPD,
auditoria de compliance e due diligence anticorrupção (ERP-0409 a 0415)."""
from datetime import date, datetime, timedelta
from hashlib import sha256

from sqlalchemy import select, update

from app.database import SessionLocal
from app.modules.cadastros.mestres_models import ContatoParceiro
from app.modules.cadastros.models import Parceiro
from app.modules.folha.models import Funcionario
from app.modules.seguranca.models import AuditoriaAlteracao

HOJE = date.today()


def _cpf(base: str) -> str:
    def dv(d):
        s = sum(int(c) * p for c, p in zip(d, range(len(d) + 1, 1, -1)))
        r = (s * 10) % 11
        return "0" if r == 10 else str(r)
    d1 = dv(base)
    return base + d1 + dv(base + d1)


def _novo(client, entidade, dados, headers=None):
    r = client.post(f"/api/lgpd/{entidade}", json=dados, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def _acao(client, entidade, obj, acao, headers=None, **extra):
    return client.post(f"/api/lgpd/{entidade}/{obj['id']}/{acao}", headers=headers, json={
        "versao": obj["versao"], "motivo": "Decisão analisada pelo responsável", "evidencia": "EV-1", **extra})


def _ok(r):
    assert r.status_code == 200, r.text
    return r.json()


def _outro(client, email="dpo@erp.local"):
    r = client.post("/api/usuarios", json={"nome": "Encarregado", "email": email, "senha": "Teste@1234",
                                           "admin": True, "trocar_senha": False})
    assert r.status_code == 201, r.text
    r = client.post("/api/auth/login", data={"username": email, "password": "Teste@1234"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _tratamento(client):
    t = _novo(client, "tratamentos", {
        "processo_tratamento": "Cadastro de clientes", "area_responsavel": "Comercial", "classificacao_risco": "BAIXO",
        "data_revisao": str(HOJE), "sistema": "ERP", "categoria_titulares": "Clientes",
        "categoria_dados": "Nome, CPF e contato", "finalidade": "Faturamento e entrega", "base_legal": "Contrato",
        "medidas_protecao": "Acesso por perfil", "retencao": "Cinco anos após o último movimento",
        "campos_pessoais": [{"entidade": "parceiros", "campo": "cpf_cnpj", "classificacao": "Identificação",
                             "acesso_permitido": "Comercial e fiscal"}]})
    return _ok(_acao(client, "tratamentos", t, "ativar"))


# ---- 0409 ---------------------------------------------------------------------------------------------

def _base(t, **extra):
    return {"tratamento_id": t["id"], "processo": "Prospecção comercial", "finalidade_especifica": "Ofertar produtos",
            "base_legal": "LEGITIMO_INTERESSE", "necessidade_dados": "Somente nome e e-mail",
            "avaliacao_legitimo_interesse": "Expectativa legítima do cliente, opt-out em toda mensagem",
            "prazo_retencao": "Até a oposição do titular",
            "campos": [{"campo": "email", "finalidade": "Envio de ofertas", "condicao": "Sem oposição"}], **extra}


def test_base_legal_regras_art7_art11_e_validacao_segregada(client):
    t = _tratamento(client)
    r = client.post("/api/lgpd/bases", json=_base(t, avaliacao_legitimo_interesse=""))
    assert r.status_code == 422 and "LIA" in r.text
    r = client.post("/api/lgpd/bases", json=_base(t, dados_sensiveis=True))
    assert r.status_code == 422 and "art. 11" in r.text
    r = client.post("/api/lgpd/bases", json=_base(t, transferencia_internacional=True))
    assert r.status_code == 422 and "art. 33" in r.text
    b = _novo(client, "bases", _base(t))
    assert b["processo_tratamento"] == "Cadastro de clientes"
    b = _ok(_acao(client, "bases", b, "enviar"))
    r = _acao(client, "bases", b, "validar")
    assert r.status_code == 422 and "outra pessoa" in r.text
    h = _outro(client)
    b = _ok(_acao(client, "bases", b, "validar", headers=h))
    assert b["estado"] == "VALIDADO" and b["validado_por"] and b["parecer_validacao"]
    assert client.put(f"/api/lgpd/bases/{b['id']}", json={**_base(t), "versao": b["versao"]}).status_code == 422
    b = _ok(_acao(client, "bases", b, "revogar", headers=h))
    assert [x["acao"] for x in b["historico"]] == ["CRIAR", "ENVIAR", "VALIDAR", "REVOGAR"]


# ---- 0410 ---------------------------------------------------------------------------------------------

def _operador(t, **extra):
    return {"prestador": "Nuvem Segura Ltda", "cnpj": "11.444.777/0001-61", "tratamento_contratado": "Hospedagem do ERP",
            "categoria_dados": "Cadastro de clientes", "contrato_dpa": "DPA-2026-01",
            "dpa_vigencia_fim": str(HOJE + timedelta(days=365)), "local_armazenamento": "Data center São Paulo",
            "medidas_seguranca": "Criptografia em repouso e MFA",
            "suboperadores": [{"nome": "Backup SA", "pais": "Brasil", "servico": "Backup", "autorizado": False}],
            "tratamentos": [{"tratamento_id": t["id"], "finalidade": "Hospedagem", "dados": "Cadastro",
                             "acesso": "Administradores", "retencao": "Contrato"}], **extra}


def test_operador_dpa_suboperadores_e_transferencia(client):
    t = _tratamento(client)
    r = client.post("/api/lgpd/operadores", json=_operador(t, cnpj="11444777000100"))
    assert r.status_code == 422 and "inválido" in r.text
    r = client.post("/api/lgpd/operadores", json=_operador(t, transferencia_internacional=True))
    assert r.status_code == 422 and "art. 33" in r.text
    o = _novo(client, "operadores", _operador(t))
    assert o["cnpj"] == "11444777000161" and o["dpa_vencido"] is False
    r = _acao(client, "operadores", o, "ativar")
    assert r.status_code == 422 and "Backup SA" in r.text
    dados = _operador(t)
    dados["suboperadores"][0]["autorizado"] = True
    o = _ok(client.put(f"/api/lgpd/operadores/{o['id']}", json={**dados, "versao": o["versao"]}))
    o = _ok(_acao(client, "operadores", o, "ativar"))
    assert o["estado"] == "ATIVO"
    o = _ok(_acao(client, "operadores", o, "suspender"))
    assert o["estado"] == "SUSPENSO"
    vencido = _novo(client, "operadores", _operador(t, dpa_vigencia_fim=str(HOJE - timedelta(days=1)), suboperadores=[]))
    assert vencido["dpa_vencido"] is True
    assert "vigente" in _acao(client, "operadores", vencido, "ativar").text


# ---- 0411 evidências ------------------------------------------------------------------------------------

def test_incidente_evidencia_com_hash_e_prazo_anpd(client):
    t = _tratamento(client)
    i = _novo(client, "incidentes", {"tratamento_id": t["id"], "incidente": "E-mail enviado ao destinatário errado",
                                     "data_ciencia": str(HOJE), "tipo_exposicao": "Envio indevido",
                                     "risco_relevante": "Baixo, dados de contato"})
    assert i["prazo_comunicacao_anpd"] > str(HOJE)
    url = f"/api/lgpd/incidentes/{i['id']}/evidencias"
    r = client.post(url, data={"evento": "Contenção"}, files={"arquivo": ("log.exe", b"x", "text/plain")})
    assert r.status_code == 422 and "Formato" in r.text
    r = client.post(url, data={"evento": "Log de envio"}, files={"arquivo": ("log.txt", b"registro do envio", "text/plain")})
    assert r.status_code == 201, r.text
    ev = r.json()["evidencias"][0]
    assert ev["sha256"] == sha256(b"registro do envio").hexdigest()
    d = client.get(f"{url}/{ev['id']}/arquivo")
    assert d.content == b"registro do envio" and d.headers["X-Content-SHA256"] == ev["sha256"]
    assert r.json()["historico"][-1]["acao"] == "EVIDENCIA"


# ---- 0412 retenção e anonimização ---------------------------------------------------------------------------

def _pessoa(db, cpf, nome, atualizado):
    p = Parceiro(tipo_pessoa="F", cpf_cnpj=cpf, nome=nome, uf="SP", email=f"{cpf}@mail.com", telefone="11999999999",
                 logradouro="Rua A", numero="10", bairro="Centro", cidade="São Paulo", ativo=False)
    db.add(p)
    db.flush()
    return p


def test_retencao_simula_executa_anonimizacao_irreversivel(client):
    regra = {"nome": "Clientes inativos", "entidade": "PARCEIRO", "classificacao_dado": "Cadastro de cliente PF",
             "base_guarda": "Prazo prescricional do CDC", "prazo_meses": 60, "evento_inicio": "INATIVACAO",
             "campos": ["nome", "contato"]}
    r = client.post("/api/lgpd/retencao", json=regra)
    assert r.status_code == 422 and "nome e documento" in r.text
    regra["campos"] = ["nome", "nome_fantasia", "cpf_cnpj", "contato", "endereco", "contatos_adicionais"]
    rg = _ok(_acao(client, "retencao", _novo(client, "retencao", regra), "ativar"))
    cpf_antigo, cpf_recente = _cpf("714602380"), _cpf("398136146")
    with SessionLocal() as db:
        antigo = _pessoa(db, cpf_antigo, "Maria Antiga", None)
        recente = _pessoa(db, cpf_recente, "João Recente", None)
        db.add(ContatoParceiro(parceiro_id=antigo.id, nome="Maria Contato", email="contato@mail.com"))
        db.commit()
        antigo.email = "maria@novo.com"  # gera histórico no log de alterações
        db.commit()
        db.execute(update(Parceiro).where(Parceiro.id == antigo.id).values(atualizado_em=datetime(2015, 1, 1)))
        db.commit()
        antigo_id, recente_id = antigo.id, recente.id
    r = client.post(f"/api/lgpd/retencao/{rg['id']}/executar", json={
        "versao": rg["versao"], "simulacao_id": 999999, "confirmacao": "ANONIMIZAR", "motivo": "Execução sem simular"})
    assert r.status_code == 422 and "simulação" in r.text
    rg = _ok(_acao(client, "retencao", rg, "simular"))
    sim = rg["execucoes"][0]
    itens = {i["registro_id"]: i for i in sim["itens"]}
    assert itens[antigo_id]["resultado"] == "ELEGIVEL" and itens[recente_id]["resultado"] == "BLOQUEADO"
    assert cpf_antigo not in str(sim["itens"]) and "Maria" not in str(sim["itens"])
    corpo = {"versao": rg["versao"], "simulacao_id": sim["id"], "motivo": "Prazo de guarda vencido"}
    r = client.post(f"/api/lgpd/retencao/{rg['id']}/executar", json={**corpo, "confirmacao": "SIM"})
    assert r.status_code == 422 and "ANONIMIZAR" in r.text
    rg = _ok(client.post(f"/api/lgpd/retencao/{rg['id']}/executar", json={**corpo, "confirmacao": "ANONIMIZAR"}))
    ex = rg["execucoes"][0]
    assert ex["modo"] == "EXECUCAO" and ex["anonimizados"] == 1 and len(ex["hash_log"]) == 64
    with SessionLocal() as db:
        p = db.get(Parceiro, antigo_id)
        assert p.nome.startswith("ANONIMIZADO-") and p.cpf_cnpj.startswith("ANON") and p.email is None
        assert p.logradouro is None and p.uf == "SP"
        assert db.scalar(select(ContatoParceiro).where(ContatoParceiro.parceiro_id == antigo_id)).email is None
        log = list(db.scalars(select(AuditoriaAlteracao).where(
            AuditoriaAlteracao.tabela == "parceiros", AuditoriaAlteracao.registro_id == str(antigo_id))))
        assert log and not any("maria" in (a.valor_anterior or "") + (a.valor_novo or "") for a in log)
        assert db.get(Parceiro, recente_id).nome == "João Recente"
    rg2 = _ok(_acao(client, "retencao", rg, "simular"))
    assert antigo_id not in {i["registro_id"] for i in rg2["execucoes"][0]["itens"]}


def test_retencao_funcionario_desligado(client):
    with SessionLocal() as db:
        f = db.scalars(select(Funcionario)).first()
        f.situacao, f.data_demissao = "DEMITIDO", date(2010, 5, 1)
        db.commit()
        fid, nascimento = f.id, f.data_nascimento
    rg = _novo(client, "retencao", {"nome": "Ex-colaboradores", "entidade": "FUNCIONARIO",
                                    "classificacao_dado": "Dados funcionais", "base_guarda": "Prazos trabalhistas",
                                    "prazo_meses": 120, "evento_inicio": "DESLIGAMENTO",
                                    "campos": ["nome", "cpf", "pis", "data_nascimento", "dados_bancarios"]})
    assert client.post("/api/lgpd/retencao", json={**{k: rg[k] for k in (
        "nome", "entidade", "classificacao_dado", "base_guarda", "prazo_meses", "campos")},
        "evento_inicio": "INATIVACAO"}).status_code == 422
    rg = _ok(_acao(client, "retencao", rg, "ativar"))
    rg = _ok(_acao(client, "retencao", rg, "simular"))
    rg = _ok(client.post(f"/api/lgpd/retencao/{rg['id']}/executar", json={
        "versao": rg["versao"], "simulacao_id": rg["execucoes"][0]["id"], "confirmacao": "ANONIMIZAR",
        "motivo": "Guarda trabalhista encerrada"}))
    assert rg["execucoes"][0]["anonimizados"] == 1
    with SessionLocal() as db:
        f = db.get(Funcionario, fid)
        assert f.cpf.startswith("AN") and f.nome.startswith("ANONIMIZADO-") and f.data_nascimento == date(nascimento.year, 1, 1)


# ---- 0413 RIPD ----------------------------------------------------------------------------------------------

def test_ripd_parecer_aprovacao_atualiza_risco_do_tratamento(client):
    t = _tratamento(client)
    dados = {"tratamento_id": t["id"], "processo": "Monitoramento por câmeras", "dados_tratados": "Imagem",
             "necessidade": "Segurança patrimonial", "mitigacao": "Retenção curta",
             "riscos": [{"risco": "Acesso indevido às imagens", "probabilidade": 4, "impacto": 4}]}
    rp = _novo(client, "ripds", dados)
    assert rp["riscos"][0]["nivel"] == "ALTO"
    r = _acao(client, "ripds", rp, "enviar")
    assert r.status_code == 422 and "medida e prazo" in r.text
    dados["riscos"][0].update(medida="Controle de acesso", prazo=str(HOJE + timedelta(days=30)),
                              probabilidade_residual=2, impacto_residual=4)
    rp = _ok(client.put(f"/api/lgpd/ripds/{rp['id']}", json={**dados, "versao": rp["versao"]}))
    rp = _ok(_acao(client, "ripds", rp, "enviar"))
    assert "encarregado" in _acao(client, "ripds", rp, "parecer").text
    h = _outro(client)
    rp = _ok(_acao(client, "ripds", rp, "parecer", headers=h))
    assert rp["estado"] == "AGUARDANDO_APROVACAO" and rp["parecer_encarregado"]
    assert _acao(client, "ripds", rp, "aprovar").status_code == 422
    rp = _ok(_acao(client, "ripds", rp, "aprovar", headers=h))
    assert rp["estado"] == "APROVADO" and rp["nivel_residual"] == "MEDIO"
    t2 = client.get(f"/api/lgpd/tratamentos/{t['id']}").json()
    assert t2["classificacao_risco"] == "MEDIO" and t2["historico"][-1]["acao"] == "RIPD_APROVADO"


# ---- 0414 auditoria ------------------------------------------------------------------------------------------

def test_auditoria_compliance_testes_achados_remediacao(client):
    dados = {"codigo": "AUD-01", "titulo": "Auditoria LGPD anual", "normativo": "LGPD", "escopo": "Cadastro e RH",
             "data_inicio": str(HOJE), "testes": [
                 {"controle": "Acesso por perfil", "procedimento": "Amostra de 10 usuários"},
                 {"controle": "Descarte de dados", "procedimento": "Conferir regra de retenção"}]}
    a = _novo(client, "auditorias", dados)
    assert client.post("/api/lgpd/auditorias", json=dados).status_code == 422
    a = _ok(_acao(client, "auditorias", a, "iniciar"))
    assert "pendentes" in _acao(client, "auditorias", a, "concluir").text
    t1, t2 = a["testes"][0]["id"], a["testes"][1]["id"]
    url = f"/api/lgpd/auditorias/{a['id']}/testes"
    r = client.post(f"{url}/{t1}/resultado", json={"versao": a["versao"], "resultado": "EFETIVO", "data_teste": str(HOJE)})
    assert r.status_code == 422 and "evidência" in r.text
    a = _ok(client.post(f"{url}/{t1}/resultado", json={"versao": a["versao"], "resultado": "EFETIVO",
                                                      "data_teste": str(HOJE), "evidencia": "PT-01"}))
    r = client.post(f"{url}/{t2}/resultado", json={"versao": a["versao"], "resultado": "DEFICIENTE", "data_teste": str(HOJE)})
    assert r.status_code == 422 and "plano" in r.text
    a = _ok(client.post(f"{url}/{t2}/resultado", json={
        "versao": a["versao"], "resultado": "DEFICIENTE", "data_teste": str(HOJE), "achado": "Regra inexistente",
        "plano_remediacao": "Criar regra de retenção", "prazo": str(HOJE + timedelta(days=30))}))
    assert "remediação" in _acao(client, "auditorias", a, "concluir").text
    a = _ok(_acao(client, "auditorias", a, "remediacao"))
    a = _ok(client.post(f"{url}/{t2}/remediar", json={"versao": a["versao"], "motivo": "Regra criada e ativa",
                                                      "evidencia": "RET-1"}))
    a = _ok(_acao(client, "auditorias", a, "concluir"))
    assert a["estado"] == "CONCLUIDA" and a["resultado"] == "CONFORME_COM_RESSALVAS" and a["parecer_final"]


# ---- 0415 terceiros -----------------------------------------------------------------------------------------

def _dd(**extra):
    return {"terceiro": "Despachante Rápido Ltda", "cnpj_cpf": "11444777000161", "tipo_relacao": "PRESTADOR",
            "beneficiario_final": "Sócio único identificado",
            "declaracoes": {"pep": False, "agente_publico": True, "sancoes_anteriores": False,
                            "programa_integridade": False, "subcontratacao": True, "pagamento_terceiros": False},
            "listas_restricao": [{"lista": "CEIS", "consultada_em": str(HOJE), "resultado": "NADA_CONSTA",
                                  "fonte": "Portal da Transparência"},
                                 {"lista": "CNEP", "consultada_em": str(HOJE), "resultado": "NADA_CONSTA",
                                  "fonte": "Portal da Transparência"}],
            "avaliacoes": [{"criterio": "Reputação", "resultado": "ATENCAO", "fonte": "Mídia", "data": str(HOJE)}],
            **extra}


def test_due_diligence_score_listas_ciencia_e_aprovacao(client):
    h = _outro(client)
    incompleta = _novo(client, "terceiros", _dd(declaracoes={"pep": False}))
    assert "questionário" in _acao(client, "terceiros", incompleta, "enviar").text
    d = _novo(client, "terceiros", _dd())
    assert d["score"] == 45 and d["risco_terceiro"] == "ALTO"
    d = _ok(_acao(client, "terceiros", d, "enviar"))
    assert "outra pessoa" in _acao(client, "terceiros", d, "aprovar").text
    assert "ciência" in _acao(client, "terceiros", d, "aprovar", headers=h).text
    d = _ok(client.post(f"/api/lgpd/terceiros/{d['id']}/ciencia", json={
        "versao": d["versao"], "nome": "Representante legal", "evidencia": "Termo assinado TA-1"}))
    assert "ressalvas" in _acao(client, "terceiros", d, "aprovar", headers=h).text
    d = _ok(_acao(client, "terceiros", d, "aprovar", headers=h, ressalvas="Monitorar contatos com órgãos públicos"))
    assert d["estado"] == "APROVADO_COM_RESSALVAS" and d["validade"] and not d["vencido"]
    sancionado = _dd()
    sancionado["listas_restricao"][0]["resultado"] = "CONSTA"
    s = _ok(_acao(client, "terceiros", _novo(client, "terceiros", sancionado), "enviar"))
    assert "vedada" in _acao(client, "terceiros", s, "aprovar", headers=h).text
    assert _ok(_acao(client, "terceiros", s, "reprovar", headers=h))["estado"] == "REPROVADO"
    r = client.post("/api/lgpd/terceiros", json=_dd(cnpj_cpf="12345678000100"))
    assert r.status_code == 422
