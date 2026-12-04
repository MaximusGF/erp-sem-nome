"""Engenharia de Sistemas (04/12/2026): o fluxo do Setor de Dados e Sistemas de ponta a ponta — portal, gestor da área,
triagem com as 8 decisões, classificação auditável, SLA, fila equilibrada (1·2·1·3), quadro com gates, emergencial,
sprints e cerimônias, qualidade e rastreabilidade, release, pós-implantação, conhecimento, problemas, configuração,
papéis e isolamento por empresa."""
from datetime import date, timedelta

from sqlalchemy import select

from app.database import SessionLocal
from app.modules.administracao.models import Mudanca, Release
from app.modules.ti_projetos.regras import PAPEIS
from pentest_v10 import _empresa, _empresa_atual, _usuario

T = "/api/ti"


def _papel(codigo: str) -> dict:
    return {k: list(v) for k, v in PAPEIS[codigo][1].items()}


def _u(client, codigo: str, papel: str, empresa=None):
    u, h, _ = _usuario(client, codigo, empresa or _empresa_atual(client), _papel(papel), sistema="TI")
    return u, h


def _ok(r, codigo=200):
    assert r.status_code == codigo, r.text
    return r.json()


def _demanda(client, h=None, **extra) -> dict:
    corpo = {"tipo_codigo": "MELHORIA", "area": "Comercial — loja Manaus", "titulo": "Carteira de orçamentos no ERP",
             "descricao": "Trazer a carteira de orçamentos do Collab para dentro do ERP.",
             "resultado_esperado": "O vendedor vê a carteira dele na tela do ERP", **extra}
    return _ok(client.post(f"{T}/demandas", headers=h or {}, json=corpo), 201)


def _aprovar_em_projeto(client, d: dict, nome="Collab dentro do ERP") -> dict:
    _ok(client.post(f"{T}/demandas/{d['id']}/classificar", json={}))
    return _ok(client.post(f"{T}/demandas/{d['id']}/decidir", json={
        "decisao": "APROVADA_PLANEJAMENTO", "parecer": "Prioridade da diretoria",
        "novo_projeto": {"nome": nome, "objetivo": "Replicar o Collab no ERP, tela por tela."}}))


def _mover(client, h, item_id, para, comentario=None, codigo=200):
    r = client.post(f"{T}/itens/{item_id}/mover", headers=h, json={"para": para, "comentario": comentario})
    assert r.status_code == codigo, r.text
    return r


def _release(numero="2026.12.1"):
    with SessionLocal() as db:
        r = Release(release=numero, commit_hash="a" * 40, ambiente_destino="PRODUCAO", status="IMPLANTADA")
        db.add(r)
        db.commit()
        return r.id


def _status_release(release_id, status):
    with SessionLocal() as db:
        db.get(Release, release_id).status = status
        db.commit()


# ---- padrões ------------------------------------------------------------------------------------------------------

def test_padroes_papeis_tipos_e_rotina(client):
    from app.agendador import ROTINAS
    from app.modules.seguranca.models import Perfil
    with SessionLocal() as db:
        codigos = set(db.scalars(select(Perfil.codigo).where(Perfil.sistema == "TI")))
    assert set(PAPEIS) <= codigos  # os 10 papéis da especificação
    assert "ti_prazos" in ROTINAS
    tipos = _ok(client.get(f"{T}/tipos"))
    assert len(tipos) == 10 and {t["codigo"] for t in tipos} >= {"INCIDENTE", "CORRECAO_BUG", "NOVA_APLICACAO"}
    _, h = _u(client, "SOL1", "TI_SOLICITANTE")
    restritos = {t["codigo"]: t["pode_abrir"] for t in _ok(client.get(f"{T}/tipos", headers=h))}
    assert restritos["PESQUISA_INOVACAO"] is False and restritos["MELHORIA"] is True
    cfg = _ok(client.get(f"{T}/configuracao"))
    assert len(cfg["papeis"]) == len(PAPEIS) == 13 and cfg["configuracao"]["proporcao_baixo"] == 3
    assert client.get(f"{T}/configuracao", headers=h).status_code == 403


# ---- portal --------------------------------------------------------------------------------------------------------

def test_portal_aprovacao_automatica_incidente_e_visibilidade(client):
    sol, h = _u(client, "SOL1", "TI_SOLICITANTE")
    _, h2 = _u(client, "SOL2", "TI_SOLICITANTE")

    inc = _demanda(client, h, tipo_codigo="INCIDENTE", titulo="ERP fora do ar na loja", criticidade="CRITICA",
                   urgencia="IMEDIATA", descricao="Ninguém consegue faturar desde as 9h.")
    assert inc["status"] == "EM_BACKLOG" and inc["aprovada_automaticamente"] and inc["prioridade"] == "EXTRA_ALTO"
    assert inc["incidente"]["numero"].startswith("INC") and inc["projeto"]["categoria"] == "SUSTENTACAO"
    item = _ok(client.get(f"{T}/itens/{inc['itens'][0]['id']}"))
    assert item["tipo"] == "INCIDENTE" and item["emergencial"] is True
    assert inc["sla"]["primeira_resposta"] == "CUMPRIDO"  # respondida pela regra automática

    bug = _demanda(client, h, tipo_codigo="CORRECAO_BUG", titulo="Desconto errado no orçamento", criticidade="ALTA")
    assert bug["status"] == "AGUARDANDO_TRIAGEM"  # acima da criticidade da regra automática: vai à triagem
    assert bug["prazo_primeira_resposta"] and bug["sla"]["primeira_resposta"] in ("NO_PRAZO", "EM_RISCO")
    assert "av_problema_existe" not in bug  # a avaliação técnica fica no setor

    r = client.post(f"{T}/demandas", headers=h, json={"tipo_codigo": "PESQUISA_INOVACAO", "area": "Comercial",
                                                       "titulo": "Estudar IA no atendimento", "descricao": "Ver se IA ajuda."})
    assert r.status_code == 403  # tipo restrito
    sigilo = _demanda(client, tipo_codigo="PESQUISA_INOVACAO", titulo="Projeto sigiloso da diretoria")
    fila = {x["id"]: x for x in _ok(client.get(f"{T}/demandas/fila-publica", headers=h))}
    assert fila[sigilo["id"]]["titulo"] == "Demanda restrita" and fila[bug["id"]]["minha"]
    # fechada (fora da fila pública), a restrita continua sem título nas sugestões de quem não é do setor
    _ok(client.post(f"{T}/demandas/{sigilo['id']}/decidir", json={"decisao": "REJEITADA", "parecer": "Fora do escopo agora."}))
    sug = {x["id"]: x for x in _ok(client.get(f"{T}/demandas/similares", headers=h,
                                              params={"titulo": "Projeto sigiloso da diretoria"}))["demandas"]}
    assert sug[sigilo["id"]]["titulo"] == "Demanda restrita"

    # cada um vê as suas; o setor vê todas
    assert {x["id"] for x in _ok(client.get(f"{T}/demandas", headers=h))} == {inc["id"], bug["id"]}
    assert client.get(f"{T}/demandas/{bug['id']}", headers=h2).status_code == 404
    assert client.get(f"{T}/demandas?escopo=todas", headers=h).status_code == 403
    assert len(_ok(client.get(f"{T}/demandas?escopo=todas"))) == 3

    # comentário interno só o setor vê e escreve
    _ok(client.post(f"{T}/demandas/{bug['id']}/comentarios", json={"texto": "Parece cache", "interno": True}), 201)
    _ok(client.post(f"{T}/demandas/{bug['id']}/comentarios", headers=h, json={"texto": "Acontece toda manhã"}), 201)
    assert client.post(f"{T}/demandas/{bug['id']}/comentarios", headers=h,
                       json={"texto": "x x", "interno": True}).status_code == 403
    assert [c["texto"] for c in _ok(client.get(f"{T}/demandas/{bug['id']}", headers=h))["comentarios"]] == \
        ["Acontece toda manhã"]
    assert len(_ok(client.get(f"{T}/demandas/{bug['id']}"))["comentarios"]) == 2

    # anexo na demanda: quem pede anexa e baixa; o vizinho não
    a = _ok(client.post(f"{T}/anexos/DEMANDA/{bug['id']}", headers=h,
                        files={"arquivo": ("print.txt", b"erro 500", "text/plain")}), 201)
    assert client.get(f"{T}/anexos/{a['id']}/arquivo", headers=h).content == b"erro 500"
    assert client.get(f"{T}/anexos/{a['id']}/arquivo", headers=h2).status_code == 404

    assert {x["mes"] for x in _ok(client.get(f"{T}/demandas/por-mes", headers=h))}  # contagem mensal (PDF)
    meu = _ok(client.get(f"{T}/painel/meu", headers=h))
    assert meu["total"] == 2 and meu["abertas"] == 2


def test_gestor_da_area_aprova_ou_recusa(client):
    from app.modules.folha.models import Departamento, Funcionario, IdentidadeFuncionario
    emp = _empresa_atual(client)
    sol, h_sol = _u(client, "SOL1", "TI_SOLICITANTE")
    ges, h_ges = _u(client, "GES1", "TI_GESTOR_AREA")
    with SessionLocal() as db:
        pai = Departamento(codigo="TIT-COM", descricao="Comercial", coligada_id=emp)
        db.add(pai)
        db.flush()
        filho = Departamento(codigo="TIT-LJ1", descricao="Loja Manaus", coligada_id=emp, pai_id=pai.id)
        db.add(filho)
        db.flush()
        ligados = select(IdentidadeFuncionario.funcionario_id)
        f1, f2 = db.scalars(select(Funcionario).where(Funcionario.id.not_in(ligados)).order_by(Funcionario.id).limit(2))
        f1.departamento_id, f2.departamento_id = filho.id, pai.id
        for f, u in ((f1, sol), (f2, ges)):
            db.add(IdentidadeFuncionario(funcionario_id=f.id, usuario_id=u["id"], vinculado_por_id=1, motivo="Teste",
                                         status="VINCULADA", acessos_revogados=[]))
        db.commit()
        filho_id = filho.id

    d = _demanda(client, h_sol, tipo_codigo="NOVA_APLICACAO", titulo="App de vistoria de obra")
    assert d["status"] == "AGUARDANDO_GESTOR" and d["departamento_id"] == filho_id and d["departamento"] == "Loja Manaus"
    assert client.post(f"{T}/demandas/{d['id']}/gestor", headers=h_sol, json={"aprovado": True}).status_code == 403
    assert [x["id"] for x in _ok(client.get(f"{T}/demandas?escopo=area", headers=h_ges))] == [d["id"]]
    assert any(x["acao"] == "Aprovar como gestor da área"
               for x in _ok(client.get(f"{T}/painel/meu", headers=h_ges))["esperando_por_mim"])
    r = _ok(client.post(f"{T}/demandas/{d['id']}/gestor", headers=h_ges, json={"aprovado": True, "parecer": "Ok"}))
    assert r["status"] == "AGUARDANDO_TRIAGEM" and r["gestor_aprovador"] == "GES1"

    d2 = _demanda(client, h_sol, tipo_codigo="INTEGRACAO", titulo="Integrar com o banco")
    assert client.post(f"{T}/demandas/{d2['id']}/gestor", headers=h_ges, json={"aprovado": False, "parecer": "não"}
                       ).status_code == 422
    r = _ok(client.post(f"{T}/demandas/{d2['id']}/gestor", headers=h_ges,
                        json={"aprovado": False, "parecer": "Não é prioridade da área neste trimestre"}))
    assert r["status"] == "REJEITADA"


# ---- triagem -------------------------------------------------------------------------------------------------------

def test_triagem_classificacao_auditavel_e_as_oito_decisoes(client):
    sol, h = _u(client, "SOL1", "TI_SOLICITANTE")
    sol2, h2 = _u(client, "SOL2", "TI_SOLICITANTE")
    _, h_an = _u(client, "ANA1", "TI_ANALISTA")

    d = _demanda(client, h)
    assert d["status"] == "AGUARDANDO_TRIAGEM" and d["prioridade_sugerida"] == "BAIXO"
    t = _ok(client.post(f"{T}/demandas/{d['id']}/assumir", headers=h_an))
    assert t["status"] == "EM_TRIAGEM" and t["primeira_resposta_em"] and t["triador"] == "ANA1"
    assert any(x["id"] == d["id"] for x in _ok(client.get(f"{T}/triagem", headers=h_an)))

    r = client.post(f"{T}/demandas/{d['id']}/decidir", headers=h_an, json={"decisao": "APROVADA_PLANEJAMENTO",
                                                                          "sustentacao": True})
    assert r.status_code == 422 and "Classifique" in r.text
    # mudar a prioridade recomendada exige permissão e justificativa; a memória do cálculo fica registrada
    assert client.post(f"{T}/demandas/{d['id']}/classificar", headers=h_an,
                       json={"prioridade": "ALTO", "justificativa": "Diretoria pediu"}).status_code == 403
    assert client.post(f"{T}/demandas/{d['id']}/classificar", json={"prioridade": "ALTO", "justificativa": "curta"}
                       ).status_code == 422
    c = _ok(client.post(f"{T}/demandas/{d['id']}/classificar", json={
        "prioridade": "ALTO", "justificativa": "Fechamento do mês depende disto", "pessoas_afetadas": 30}))
    assert c["prioridade"] == "ALTO" and c["prioridade_sugerida"] == "MEDIO"
    assert "Definida ALTO" in c["justificativa_prioridade"] and "30 pessoas afetadas" in c["justificativa_prioridade"]
    _ok(client.post(f"{T}/demandas/{d['id']}/avaliar", headers=h_an, json={
        "av_problema_existe": True, "av_sistema_existente": "Collab", "av_custo_horas": 120}))

    # aguardando informações: pausa o SLA e volta quando o solicitante responde
    assert client.post(f"{T}/demandas/{d['id']}/decidir", headers=h_an,
                       json={"decisao": "AGUARDANDO_INFORMACOES", "parecer": "curto"}).status_code == 422
    p = _ok(client.post(f"{T}/demandas/{d['id']}/decidir", headers=h_an, json={
        "decisao": "AGUARDANDO_INFORMACOES", "parecer": "Quais lojas usam a carteira hoje?"}))
    assert p["status"] == "AGUARDANDO_INFORMACOES" and p["pausado_em"]
    p = _ok(client.post(f"{T}/demandas/{d['id']}/responder", headers=h, json={"texto": "Manaus e Belém"}))
    assert p["status"] == "EM_TRIAGEM" and p["pausado_em"] is None

    # aprovada: exatamente um destino; projeto quem aprova é o gestor de TI (a triagem só recomenda)
    _, h_gti = _u(client, "GTI1", "TI_GESTOR")
    assert client.post(f"{T}/demandas/{d['id']}/decidir", headers=h_an, json={
        "decisao": "APROVADA_PLANEJAMENTO", "sustentacao": True, "projeto_id": 999999}).status_code == 422
    rec = _ok(client.post(f"{T}/demandas/{d['id']}/decidir", headers=h_an, json={
        "decisao": "APROVADA_PLANEJAMENTO", "parecer": "Vale um projeto próprio", "prazo_compromisso": "2027-03-31",
        "novo_projeto": {"nome": "Collab no ERP", "objetivo": "Trazer o Collab.", "previsao_fim": "2027-03-31"}}))
    assert rec["status"] == "AGUARDANDO_APROVACAO" and rec["projeto"] is None and not rec["itens"]
    assert "projeto novo “Collab no ERP”" in rec["pedido_aprovacao"]["resumo"] and rec["pedido_aprovacao_por"] == "ANA1"
    assert "pedido_aprovacao" in _ok(client.get(f"{T}/demandas/{d['id']}", headers=h)) \
        and _ok(client.get(f"{T}/demandas/{d['id']}", headers=h))["pedido_aprovacao"] is None  # fica no setor
    assert client.post(f"{T}/demandas/{d['id']}/aprovacao", headers=h_an, json={"aprovado": True}).status_code == 403
    fila = _ok(client.get(f"{T}/aprovacoes", headers=h_gti))
    assert [x["id"] for x in fila["demandas"]] == [d["id"]] and fila["pode_aprovar"] is True
    a = _ok(client.post(f"{T}/demandas/{d['id']}/aprovacao", headers=h_gti, json={"aprovado": True, "parecer": "Ok"}))
    assert a["status"] == "EM_BACKLOG" and a["decisao"] == "APROVADA_PLANEJAMENTO" and a["aprovador_ti"] == "GTI1"
    assert a["triador"] == "ANA1" and a["prazo_compromisso"] == "2027-03-31"
    prj = _ok(client.get(f"{T}/projetos/{a['projeto']['id']}"))
    assert prj["patrocinador"] == "SOL1" and prj["status"] == "PROPOSTO" and a["itens"][0]["status"] == "BACKLOG"
    assert prj["aprovado_por"] == "GTI1" and prj["aguardando_aprovacao"] is False and prj["previsao_fim"] == "2027-03-31"

    # duplicada: quem pediu passa a acompanhar a original
    parecidas = _ok(client.get(f"{T}/demandas/similares", headers=h2,
                               params={"titulo": "Carteira de orçamentos dentro do ERP"}))["demandas"]
    assert parecidas and parecidas[0]["id"] == d["id"]  # antes de abrir, o portal mostra a parecida
    dup = _demanda(client, h2, titulo="Carteira de orçamentos dentro do ERP")
    r = _ok(client.post(f"{T}/demandas/{dup['id']}/decidir", headers=h_an,
                        json={"decisao": "DUPLICADA", "duplicada_de_id": d["id"]}))
    assert r["status"] == "DUPLICADA" and r["duplicada_de"]["numero"] == d["numero"]
    assert d["id"] in {x["id"] for x in _ok(client.get(f"{T}/demandas", headers=h2))}

    # transformada em outro tipo
    tr = _demanda(client, h, titulo="Relatório de vendas por loja")
    r = _ok(client.post(f"{T}/demandas/{tr['id']}/decidir", headers=h_an,
                        json={"decisao": "TRANSFORMADA", "novo_tipo": "RELATORIO_BI"}))
    nova = _ok(client.get(f"{T}/demandas/{r['transformada_em']['id']}", headers=h))
    assert r["status"] == "TRANSFORMADA" and nova["tipo_codigo"] == "RELATORIO_BI" and nova["origem"]["id"] == tr["id"]
    assert client.post(f"{T}/demandas/{nova['id']}/cancelar", headers=h2, json={}).status_code == 404
    assert _ok(client.post(f"{T}/demandas/{nova['id']}/cancelar", headers=h, json={"motivo": "Já resolvi"}))["status"] \
        == "CANCELADA"

    # rejeitada e devolvida
    rj = _demanda(client, h, titulo="Trocar a cor do sistema")
    assert client.post(f"{T}/demandas/{rj['id']}/decidir", headers=h_an,
                       json={"decisao": "REJEITADA", "parecer": "Não"}).status_code == 422
    assert _ok(client.post(f"{T}/demandas/{rj['id']}/decidir", headers=h_an, json={
        "decisao": "REJEITADA", "parecer": "Fora do escopo do setor de sistemas"}))["status"] == "REJEITADA"
    dv = _demanda(client, h, titulo="Melhorar o cadastro")
    _ok(client.post(f"{T}/demandas/{dv['id']}/decidir", headers=h_an, json={
        "decisao": "DEVOLVIDA", "parecer": "Descreva qual cadastro e o que melhorar"}))
    r = _ok(client.put(f"{T}/demandas/{dv['id']}/complementar", headers=h,
                       json={"descricao": "Cadastro de clientes: buscar pelo CPF na tela de orçamento."}))
    assert r["status"] == "AGUARDANDO_TRIAGEM"

    # estudo técnico → conclusão → vinculada ao projeto existente
    es = _demanda(client, h, titulo="Assinatura digital do contrato")
    _ok(client.post(f"{T}/demandas/{es['id']}/classificar", headers=h_an, json={}))
    e = _ok(client.post(f"{T}/demandas/{es['id']}/decidir", headers=h_an, json={"decisao": "APROVADA_ESTUDO"}))
    assert e["status"] == "EM_ESTUDO" and e["itens"][0]["tipo"] == "ESTUDO"
    assert client.post(f"{T}/demandas/{es['id']}/concluir-estudo", headers=h_an, json={"texto": "ok"}).status_code == 422
    e = _ok(client.post(f"{T}/demandas/{es['id']}/concluir-estudo", headers=h_an,
                        json={"texto": "Viável com o provedor que já usamos, cerca de 40 horas."}))
    assert e["status"] == "EM_TRIAGEM" and e["itens"][0]["status"] == "PUBLICADO"
    assert client.post(f"{T}/demandas/{es['id']}/decidir", headers=h_an,
                       json={"decisao": "VINCULADA", "sustentacao": True}).status_code == 422
    v = _ok(client.post(f"{T}/demandas/{es['id']}/decidir", headers=h_an,
                        json={"decisao": "VINCULADA", "projeto_id": prj["id"]}))
    assert v["status"] == "AGUARDANDO_APROVACAO"  # entrar em projeto também passa pelo gestor de TI
    assert client.post(f"{T}/demandas/{es['id']}/aprovacao", headers=h_gti,
                       json={"aprovado": False, "parecer": "curto"}).status_code == 422
    v = _ok(client.post(f"{T}/demandas/{es['id']}/aprovacao", headers=h_gti,
                        json={"aprovado": False, "parecer": "Primeiro termine a fase 1 do projeto"}))
    assert v["status"] == "EM_TRIAGEM" and not v["itens"][1:]
    v = _ok(client.post(f"{T}/demandas/{es['id']}/decidir", headers=h_gti,
                        json={"decisao": "VINCULADA", "projeto_id": prj["id"]}))  # o gestor decide direto
    assert v["status"] == "EM_BACKLOG" and v["projeto"]["id"] == prj["id"]
    # correção no fluxo contínuo (sustentação) segue com a equipe, sem passar pelo gestor
    sus = _demanda(client, h, titulo="Ajustar a máscara do CPF")
    _ok(client.post(f"{T}/demandas/{sus['id']}/classificar", headers=h_an, json={}))
    assert _ok(client.post(f"{T}/demandas/{sus['id']}/decidir", headers=h_an, json={
        "decisao": "APROVADA_PLANEJAMENTO", "sustentacao": True}))["status"] == "EM_BACKLOG"


def test_papeis_colaborador_sem_perfil_projeto_proposto_e_observador(client):
    """Qualquer colaborador abre demanda; projeto proposto pelo PO só anda com a aprovação do gestor de TI."""
    from pentest_v10 import _usuario as usuario_global
    emp = _empresa_atual(client)
    _, h_col, _ = usuario_global(client, "COLAB1", emp, {"PAINEL": ["consultar"]})
    me = _ok(client.get("/api/auth/me", headers=h_col))
    assert set(me["permissoes"]["TIP_DEMANDAS"]) == {"consultar", "incluir"}
    assert "gerir_area" not in me["permissoes"]["TIP_DEMANDAS"] and "TIP_TRIAGEM" not in me["permissoes"]
    d = _demanda(client, h_col, tipo_codigo="CORRECAO_BUG", titulo="Erro ao imprimir o pedido")
    assert d["solicitante"] == "COLAB1" and d["id"] in {x["id"] for x in _ok(client.get(f"{T}/demandas", headers=h_col))}
    assert client.get(f"{T}/triagem", headers=h_col).status_code == 403
    assert client.get(f"{T}/aprovacoes", headers=h_col).status_code == 403

    _, h_po = _u(client, "PO1", "TI_PO")
    _, h_gti = _u(client, "GTI2", "TI_GESTOR")
    prj = _ok(client.post(f"{T}/projetos", headers=h_po, json={"nome": "App de vendas", "objetivo": "Vender pelo celular"}),
              201)
    assert prj["aguardando_aprovacao"] is True and prj["aprovado_por"] is None
    item = _ok(client.post(f"{T}/projetos/{prj['id']}/itens", headers=h_po, json={"titulo": "Tela de login",
                                                                                  "tipo": "HISTORIA"}), 201)
    r = _mover(client, h_po, item["id"], "PRONTO_PARA_FAZER", codigo=422)
    assert "aprovação do gestor de TI" in r.text
    assert client.post(f"{T}/projetos/{prj['id']}/acao/iniciar", headers=h_po, json={}).status_code == 422
    assert client.post(f"{T}/projetos/{prj['id']}/aprovar", headers=h_po, json={}).status_code == 403
    assert prj["id"] in {x["id"] for x in _ok(client.get(f"{T}/aprovacoes", headers=h_gti))["projetos"]}
    ap = _ok(client.post(f"{T}/projetos/{prj['id']}/aprovar", headers=h_gti, json={"motivo": "Alinhado à meta do ano"}))
    assert ap["aprovado_por"] == "GTI2" and ap["aguardando_aprovacao"] is False
    _mover(client, h_po, item["id"], "PRONTO_PARA_FAZER")
    assert client.post(f"{T}/projetos/{prj['id']}/aprovar", headers=h_gti, json={}).status_code == 422
    # projeto criado pelo próprio gestor de TI já nasce aprovado
    assert _ok(client.post(f"{T}/projetos", headers=h_gti, json={"nome": "Portal do cliente", "objetivo": "Segunda via"}),
               201)["aguardando_aprovacao"] is False

    _, h_obs = _u(client, "OBS1", "TI_OBSERVADOR")
    assert _ok(client.get(f"{T}/painel/gerencial", headers=h_obs)) and _ok(client.get(f"{T}/aprovacoes", headers=h_obs))
    assert client.post(f"{T}/projetos/{prj['id']}/aprovar", headers=h_obs, json={}).status_code == 403
    assert client.post(f"{T}/projetos", headers=h_obs, json={"nome": "X", "objetivo": "Y"}).status_code == 403

    # o setor promove outra pessoa a aprovar junto com o gestor de TI, e tira quando quiser (só pelo perfil)
    u_apr, h_apr = _u(client, "APR1", "TI_APROVADOR")
    assert {"APR1", "GTI2"} <= set(_ok(client.get(f"{T}/aprovacoes", headers=h_apr))["aprovadores"])
    p2 = _ok(client.post(f"{T}/projetos", headers=h_po, json={"nome": "BI de vendas", "objetivo": "Painel diário"}), 201)
    assert _ok(client.post(f"{T}/projetos/{p2['id']}/aprovar", headers=h_apr, json={}))["aprovado_por"] == "APR1"
    _, h_an2 = _u(client, "ANA2", "TI_ANALISTA")
    nd = _demanda(client, h_col, titulo="App de estoque para vendedores")
    _ok(client.post(f"{T}/demandas/{nd['id']}/classificar", headers=h_an2, json={}))
    assert _ok(client.post(f"{T}/demandas/{nd['id']}/decidir", headers=h_an2, json={
        "decisao": "APROVADA_PLANEJAMENTO", "novo_projeto": {"nome": "Estoque no celular", "objetivo": "Vendedor consulta"}
    }))["status"] == "AGUARDANDO_APROVACAO"
    ok = _ok(client.post(f"{T}/demandas/{nd['id']}/aprovacao", headers=h_apr, json={"aprovado": True}))
    assert ok["status"] == "EM_BACKLOG" and ok["aprovador_ti"] == "APR1"  # sem precisar do cadastro de portfólio
    _ok(client.put(f"/api/usuarios/{u_apr['id']}/acessos", json={"acessos": [], "filiais": []}))
    p3 = _ok(client.post(f"{T}/projetos", headers=h_po, json={"nome": "App de entregas", "objetivo": "Rastrear as entregas na rua"}), 201)
    assert client.post(f"{T}/projetos/{p3['id']}/aprovar", headers=h_apr, json={}).status_code == 403
    assert "APR1" not in _ok(client.get(f"{T}/aprovacoes", headers=h_gti))["aprovadores"]


# ---- quadro e entrega --------------------------------------------------------------------------------------------

def test_quadro_com_gates_homologacao_release_e_pos_implantacao(client):
    sol, h_sol = _u(client, "SOL1", "TI_SOLICITANTE")
    dev, h = _u(client, "DEV1", "TI_DEV")
    dev2, h2 = _u(client, "DEV2", "TI_DEV")
    d = _aprovar_em_projeto(client, _demanda(client, h_sol, tipo_codigo="NOVA_FUNCIONALIDADE"))
    prj_id, item = d["projeto"]["id"], d["itens"][0]["id"]

    _mover(client, h, item, "PRONTO_PARA_FAZER")
    assert "esforço" in _mover(client, h, item, "EM_DESENVOLVIMENTO", codigo=422).text
    assert client.put(f"{T}/itens/{item}", headers=h, json={"esforco": 4}).status_code == 422  # Fibonacci
    _ok(client.put(f"{T}/itens/{item}", headers=h, json={"esforco": 5, "responsavel_id": dev["id"]}))

    # dependência: não começa antes; ciclo é recusado
    b = _ok(client.post(f"{T}/projetos/{prj_id}/itens", headers=h, json={"tipo": "TAREFA", "titulo": "Preparar a API"}), 201)
    dep = _ok(client.post(f"{T}/itens/{item}/dependencias", headers=h, json={"id": b["id"]}), 201)["dependencias"][0]
    assert client.post(f"{T}/itens/{b['id']}/dependencias", headers=h, json={"id": item}).status_code == 422
    assert "Depende" in _mover(client, h, item, "EM_DESENVOLVIMENTO", codigo=422).text
    assert client.delete(f"{T}/dependencias/{dep['id']}", headers=h).status_code == 204
    i = _mover(client, h, item, "EM_DESENVOLVIMENTO").json()
    assert i["etapa_dev"] == "DISCUSSAO"
    assert _ok(client.get(f"{T}/projetos/{prj_id}"))["status"] == "EM_ANDAMENTO"  # o projeto acompanha o quadro
    assert _ok(client.get(f"{T}/demandas/{d['id']}", headers=h_sol))["status"] == "EM_EXECUCAO"

    # revisão de código por outra pessoa
    assert "Próxima etapa" in _mover(client, h, item, "EM_TESTES", codigo=422).text
    _mover(client, h, item, "EM_REVISAO")
    assert "revisão de código" in _mover(client, h, item, "EM_TESTES", codigo=422).text
    assert client.post(f"{T}/itens/{item}/revisoes", headers=h, json={"pull_request": "PR 12", "revisor_id": dev["id"]}
                       ).status_code == 422
    assert client.post(f"{T}/itens/{item}/revisoes", headers=h, json={"revisor_id": dev2["id"]}).status_code == 422
    rv = _ok(client.post(f"{T}/itens/{item}/revisoes", headers=h, json={
        "pull_request": "https://github.com/grupo/erp/pull/12", "revisor_id": dev2["id"]}), 201)["revisoes"][0]
    assert _ok(client.get(f"{T}/painel/equipe", headers=h2))["revisoes_para_mim"][0]["id"] == rv["id"]
    assert client.post(f"{T}/revisoes/{rv['id']}/responder", headers=h, json={"aprovado": True}).status_code == 403
    assert client.post(f"{T}/revisoes/{rv['id']}/responder", headers=h2, json={"aprovado": False, "parecer": "não"}
                       ).status_code == 422
    _ok(client.post(f"{T}/revisoes/{rv['id']}/responder", headers=h2, json={"aprovado": True}))
    assert _mover(client, h, item, "EM_TESTES").json()["etapa_dev"] == "TESTAR"

    # testes: caso ligado com a última execução aprovada; falha abre defeito
    assert "caso de teste" in _mover(client, h, item, "EM_HOMOLOGACAO", codigo=422).text
    ct = _ok(client.post(f"{T}/projetos/{prj_id}/casos", headers=h, json={
        "titulo": "Vendedor vê a própria carteira", "item_id": item, "passos": "Entrar como vendedor e abrir a carteira",
        "resultado_esperado": "Lista só os orçamentos dele"}), 201)
    assert ct["codigo"] == "CT-001"
    ex = _ok(client.post(f"{T}/casos/{ct['id']}/executar", headers=h, json={
        "resultado": "FALHOU", "item_id": item, "observacao": "Mostrou orçamentos de outro vendedor",
        "abrir_defeito": True}), 201)
    defeito = _ok(client.get(f"{T}/itens/{ex['defeito_id']}", headers=h))
    assert defeito["tipo"] == "DEFEITO" and defeito["origem_defeito"] == "TESTE" and defeito["pai_id"] == item
    assert "Testes sem aprovação" in _mover(client, h, item, "EM_HOMOLOGACAO", codigo=422).text
    _ok(client.post(f"{T}/casos/{ct['id']}/executar", headers=h, json={"resultado": "PASSOU", "item_id": item}), 201)
    _mover(client, h, defeito["id"], "CANCELADO", "Corrigido no próprio item")

    # Definição de Pronto conferida antes da homologação
    assert "Definição de Pronto" in _mover(client, h, item, "EM_HOMOLOGACAO", codigo=422).text
    dod = _ok(client.get(f"{T}/itens/{item}", headers=h))["definicao_pronto"]
    _ok(client.put(f"{T}/itens/{item}", headers=h, json={"pronto_confirmado": [x["indice"] for x in dod]}))
    assert _mover(client, h, item, "EM_HOMOLOGACAO").json()["etapa_dev"] == "COMPARTILHAR"
    assert _ok(client.get(f"{T}/demandas/{d['id']}", headers=h_sol))["status"] == "EM_HOMOLOGACAO"

    # homologação por quem pediu; quem desenvolveu não aceita a própria entrega
    hs = _ok(client.get(f"{T}/homologacoes", headers=h_sol))
    assert [x["id"] for x in hs] == [item] and hs[0]["para_mim"]
    assert client.post(f"{T}/itens/{item}/homologar", headers=h, json={"aprovado": True}).status_code == 403
    assert client.post(f"{T}/itens/{item}/homologar", headers=h_sol, json={"aprovado": False, "parecer": "não"}
                       ).status_code == 422
    r = _ok(client.post(f"{T}/itens/{item}/homologar", headers=h_sol,
                        json={"aprovado": False, "parecer": "Falta o filtro por loja na carteira"}))
    assert r["status"] == "EM_DESENVOLVIMENTO"  # ajustes: volta a criar
    for para in ("EM_REVISAO", "EM_TESTES", "EM_HOMOLOGACAO"):
        _mover(client, h, item, para)
    assert _ok(client.post(f"{T}/itens/{item}/homologar", headers=h_sol, json={"aprovado": True}))["status"] == \
        "PRONTO_PARA_PUBLICAR"

    # publicar exige permissão e prova de implantação; o pacote de release exige itens aceitos e rollback
    assert client.post(f"{T}/itens/{item}/publicar", headers=h, json={}).status_code == 403
    assert client.post(f"{T}/itens/{item}/publicar", json={}).status_code == 422
    assert [x["id"] for x in _ok(client.get(f"{T}/releases/prontos"))] == [item]
    pacote = {"release": "2026.12.4", "commit_hash": "abc1234", "plano_rollback": "Voltar para a release anterior"}
    assert client.post(f"{T}/releases", json={**pacote, "item_ids": [item, b["id"]]}).status_code == 422
    rel = _ok(client.post(f"{T}/releases", json={**pacote, "item_ids": [item]}), 201)
    assert rel["status"] == "PLANEJADA"
    assert client.post(f"{T}/releases/{rel['release_id']}/sincronizar").status_code == 422
    _status_release(rel["release_id"], "IMPLANTADA")
    assert _ok(client.post(f"{T}/releases/{rel['release_id']}/sincronizar"))["publicados"] == 1
    dm = _ok(client.get(f"{T}/demandas/{d['id']}", headers=h_sol))
    assert dm["status"] == "IMPLANTADA" and dm["verificacao_prevista"]
    assert any(x["acao"] == "Confirmar se resolveu" for x in _ok(client.get(f"{T}/painel/meu", headers=h_sol))
               ["esperando_por_mim"])

    # rollback: a release revertida devolve o item e a demanda volta à execução
    _status_release(rel["release_id"], "REVERTIDA")
    assert _ok(client.post(f"{T}/releases/{rel['release_id']}/sincronizar"))["revertidos"] == 1
    assert _ok(client.get(f"{T}/demandas/{d['id']}", headers=h_sol))["status"] == "EM_EXECUCAO"
    _status_release(rel["release_id"], "IMPLANTADA")
    _ok(client.post(f"{T}/releases/{rel['release_id']}/sincronizar"))
    assert _ok(client.get(f"{T}/demandas/{d['id']}", headers=h_sol))["status"] == "IMPLANTADA"

    # pós-implantação: defeito encontrado em produção e reabertura
    df = _ok(client.post(f"{T}/demandas/{d['id']}/defeito", headers=h_sol, json={
        "titulo": "Total da carteira errado", "descricao": "Soma inclui orçamentos cancelados."}), 201)
    assert _ok(client.get(f"{T}/itens/{df['item_id']}"))["origem_defeito"] == "POS_IMPLANTACAO"
    assert client.post(f"{T}/demandas/{d['id']}/confirmar", headers=h_sol,
                       json={"resolveu": False, "comentario": "não"}).status_code == 422
    r = _ok(client.post(f"{T}/demandas/{d['id']}/confirmar", headers=h_sol, json={
        "resolveu": False, "comentario": "O total ainda soma os cancelados"}))
    assert r["status"] == "AGUARDANDO_TRIAGEM" and r["reaberta_vezes"] == 1
    g = _ok(client.get(f"{T}/painel/gerencial"))
    assert g["bugs_pos_implantacao"] == 1 and g["taxa_reabertura_pct"] == 100.0 and g["publicados_no_periodo"] == 1
    assert client.get(f"{T}/painel/gerencial", headers=h_sol).status_code == 403


def test_emergencial_fura_wip_e_dispensa_homologacao_com_justificativa(client):
    sol, h_sol = _u(client, "SOL1", "TI_SOLICITANTE")
    dev, h = _u(client, "DEV1", "TI_DEV")
    b1 = _demanda(client, h_sol, tipo_codigo="CORRECAO_BUG", titulo="Erro ao salvar cliente")
    b2 = _demanda(client, h_sol, tipo_codigo="CORRECAO_BUG", titulo="Erro ao imprimir pedido")
    inc = _demanda(client, h_sol, tipo_codigo="INCIDENTE", titulo="Faturamento parado", criticidade="CRITICA",
                   urgencia="IMEDIATA")
    assert b1["status"] == b2["status"] == "EM_BACKLOG"  # correção de criticidade média: entra direto no Kanban
    sust = b1["projeto"]["id"]
    assert inc["projeto"]["id"] == sust
    _ok(client.put(f"{T}/projetos/{sust}", json={"colunas": {"EM_DESENVOLVIMENTO": {"wip": 1}},
                                                  "exige_revisao_codigo": False}))
    i1, i2, ie = b1["itens"][0]["id"], b2["itens"][0]["id"], inc["itens"][0]["id"]

    fila = _ok(client.get(f"{T}/fila-equilibrada", params={"projeto_id": sust}))["itens"]
    assert fila[0]["item_id"] == ie and fila[0]["motivo"].startswith("Emergencial")

    for k in (i1, i2, ie):
        _ok(client.put(f"{T}/itens/{k}", headers=h, json={"esforco": 2, "responsavel_id": dev["id"]}))
        _mover(client, h, k, "PRONTO_PARA_FAZER")
    _mover(client, h, i1, "EM_DESENVOLVIMENTO")
    assert "Limite de trabalho" in _mover(client, h, i2, "EM_DESENVOLVIMENTO", codigo=422).text
    _mover(client, h, ie, "EM_DESENVOLVIMENTO")  # emergencial passa, com registro
    item = _ok(client.get(f"{T}/itens/{ie}", headers=h))
    assert "WIP" in item["historico"][-1]["comentario"]
    quadro = _ok(client.get(f"{T}/projetos/{sust}/quadro", headers=h))
    col = next(c for c in quadro["colunas"] if c["status"] == "EM_DESENVOLVIMENTO")
    assert col["acima_wip"] and col["rotulo"] == "Em andamento" and quadro["projeto"]["metodo"] == "KANBAN"
    assert next(c for c in quadro["colunas"] if c["status"] == "EM_REVISAO").get("oculta")

    _mover(client, h, ie, "EM_TESTES")  # revisão desligada no projeto
    ct = _ok(client.post(f"{T}/projetos/{sust}/casos", headers=h, json={
        "titulo": "Faturar pedido", "item_id": ie, "passos": "Faturar", "resultado_esperado": "Nota emitida",
        "tipo": "REGRESSAO"}), 201)
    _ok(client.post(f"{T}/casos/{ct['id']}/executar", headers=h, json={"resultado": "PASSOU", "item_id": ie}), 201)
    assert "justifique" in _mover(client, h, ie, "PRONTO_PARA_PUBLICAR", codigo=422).text
    item = _mover(client, h, ie, "PRONTO_PARA_PUBLICAR", "Loja parada: correção vai direto").json()
    assert item["homologacao_dispensada"] == "Loja parada: correção vai direto"

    with SessionLocal() as db:
        mu = Mudanca(numero="MUD-2026-9999", titulo="Hotfix", plano_implantacao="deploy", status="IMPLANTADA")
        db.add(mu)
        db.commit()
        mid = mu.id
    assert _ok(client.post(f"{T}/itens/{ie}/publicar", json={"mudanca_id": mid}))["status"] == "PUBLICADO"
    assert _ok(client.get(f"{T}/demandas/{inc['id']}", headers=h_sol))["status"] == "IMPLANTADA"
    r = _ok(client.post(f"{T}/demandas/{inc['id']}/confirmar", headers=h_sol,
                        json={"resolveu": True, "satisfacao": 5, "comentario": "Rápido"}))
    assert r["status"] == "CONCLUIDA" and r["sla"]["solucao"] == "CUMPRIDO"
    g = _ok(client.get(f"{T}/painel/gerencial"))
    assert g["satisfacao_media"] == 5.0 and g["entregas_concluidas_mes"] == 1


# ---- fila, sprints e cerimônias ----------------------------------------------------------------------------------

def test_fila_equilibrada_sprint_sugestao_burndown_e_cerimonias(client):
    dev, h = _u(client, "DEV1", "TI_DEV")
    prj = _ok(client.post(f"{T}/projetos", json={"nome": "Carteira", "objetivo": "Carteira de orçamentos no ERP"}), 201)
    ids = {}
    for nome, prio in (("E1", "EXTRA_ALTO"), ("E2", "EXTRA_ALTO"), ("A1", "ALTO"), ("A2", "ALTO"), ("A3", "ALTO"),
                       ("M1", "MEDIO"), ("M2", "MEDIO"), ("B1", "BAIXO"), ("B2", "BAIXO"), ("B3", "BAIXO"),
                       ("B4", "BAIXO")):
        ids[nome] = _ok(client.post(f"{T}/projetos/{prj['id']}/itens", headers=h,
                                    json={"titulo": f"Item {nome}", "prioridade": prio}), 201)["id"]
    fila = _ok(client.get(f"{T}/fila-equilibrada", params={"projeto_id": prj["id"]}))
    assert fila["ciclo"] == ["EXTRA_ALTO", "ALTO", "MEDIO", "BAIXO", "ALTO", "BAIXO", "BAIXO"]  # 1 · 2 · 1 · 3
    assert [x["nivel_efetivo"][0] for x in fila["itens"]] == list("EAMBABBEAMB")

    # sprint de até 1 mês; sugestão dentro da capacidade, pulando bloqueado e sem estimativa
    hoje = date.today()
    assert client.post(f"{T}/projetos/{prj['id']}/iteracoes", json={
        "nome": "Sprint 1", "inicio": str(hoje), "fim": str(hoje + timedelta(days=40))}).status_code == 422
    it = _ok(client.post(f"{T}/projetos/{prj['id']}/iteracoes", json={
        "nome": "Sprint 1", "inicio": str(hoje), "fim": str(hoje + timedelta(days=13)), "capacidade_pontos": 10}), 201)
    for nome, pts in (("E1", 5), ("A1", 3), ("M1", 8), ("E2", 2)):
        _ok(client.put(f"{T}/itens/{ids[nome]}", headers=h, json={"esforco": pts}))
    _ok(client.post(f"{T}/itens/{ids['E2']}/bloquear", headers=h, json={"bloqueado": True, "motivo": "Sem acesso à API"}))
    sug = _ok(client.get(f"{T}/iteracoes/{it['id']}/sugestao"))
    assert [x["item_id"] for x in sug["sugeridos"]] == [ids["E1"], ids["A1"]] and sug["total_sugerido"] == 8
    fora = {x["item_id"]: x["fora_por"] for x in sug["fora"]}
    assert fora[ids["M1"]] == "não cabe na capacidade" and fora[ids["E2"]] == "bloqueado" \
        and fora[ids["B1"]] == "sem estimativa"

    _ok(client.post(f"{T}/iteracoes/{it['id']}/itens", json={"adicionar": [ids["E1"], ids["A1"]]}))
    assert "Meta" in client.post(f"{T}/iteracoes/{it['id']}/iniciar").text
    _ok(client.put(f"{T}/iteracoes/{it['id']}", json={"objetivo": "Vendedor vê a carteira no ERP"}))
    s = _ok(client.post(f"{T}/iteracoes/{it['id']}/iniciar"))
    assert s["status"] == "EM_ANDAMENTO" and s["pontos_comprometidos"] == 8
    assert {x["status"] for x in s["itens"]} == {"PRONTO_PARA_FAZER"} and len(s["burndown"]) == 14
    it2 = _ok(client.post(f"{T}/projetos/{prj['id']}/iteracoes", json={
        "nome": "Sprint 2", "objetivo": "Outra", "inicio": str(hoje), "fim": str(hoje + timedelta(days=13))}), 201)
    _ok(client.post(f"{T}/iteracoes/{it2['id']}/itens", json={"adicionar": [ids["M1"]]}))
    assert "Já há uma sprint" in client.post(f"{T}/iteracoes/{it2['id']}/iniciar").text

    # cerimônias com timebox (proporcional à sprint de 2 semanas); revisão vira backlog; retro vira ação
    cer = {"iteracao_id": it["id"], "data": str(hoje)}
    assert client.post(f"{T}/cerimonias", headers=h, json={**cer, "tipo": "DAILY", "duracao_min": 20}).status_code == 422
    _ok(client.post(f"{T}/cerimonias", headers=h, json={**cer, "tipo": "DAILY", "duracao_min": 15}), 201)
    assert client.post(f"{T}/cerimonias", headers=h, json={**cer, "tipo": "REVISAO", "duracao_min": 60}).status_code == 403
    assert client.post(f"{T}/cerimonias", json={**cer, "tipo": "PLANEJAMENTO", "duracao_min": 300}).status_code == 422
    _ok(client.post(f"{T}/cerimonias", json={**cer, "tipo": "REVISAO", "duracao_min": 60,
                                             "feedbacks": ["Exportar a carteira em Excel"]}), 201)
    _ok(client.post(f"{T}/cerimonias", json={**cer, "tipo": "RETROSPECTIVA", "duracao_min": 45, "acoes": [
        {"descricao": "Daily às 9h em ponto", "responsavel_id": dev["id"]}]}), 201)
    # o aprendizado contínuo saiu do módulo (04/12/2026): o encontro de aprendizado não é mais cerimônia
    assert client.post(f"{T}/cerimonias", json={"tipo": "ENCONTRO_APRENDIZADO", "data": str(hoje),
                                                "duracao_min": 60}).status_code == 422
    assert client.get(f"{T}/aprendizado/minhas").status_code == 404
    quadro = _ok(client.get(f"{T}/projetos/{prj['id']}/quadro"))
    assert any(i["titulo"] == "Exportar a carteira em Excel" for c in quadro["colunas"] for i in c["itens"])
    acao = _ok(client.get(f"{T}/acoes-melhoria", headers=h))[0]
    assert acao["responsavel"] == "DEV1"
    assert _ok(client.put(f"{T}/acoes-melhoria/{acao['id']}", headers=h, json={"status": "CONCLUIDA"}))["status"] == \
        "CONCLUIDA"
    assert len(_ok(client.get(f"{T}/iteracoes/{it['id']}"))["cerimonias"]) == 3  # daily, revisão e retro (o planejamento acima do timebox foi recusado)

    fim = _ok(client.post(f"{T}/iteracoes/{it['id']}/encerrar", json={"meta_atingida": False}))
    assert fim["resumo"]["voltaram_ao_backlog"] == 2 and fim["pontos_entregues"] == 0
    assert _ok(client.get(f"{T}/itens/{ids['E1']}"))["iteracao_id"] is None


def test_mudanca_de_prazo_e_encerramento_do_projeto(client):
    dev, h = _u(client, "DEV1", "TI_DEV")
    _, h_po = _u(client, "PO1", "TI_PO")
    prj = _ok(client.post(f"{T}/projetos", headers=h_po, json={
        "nome": "Portal do cliente", "objetivo": "Cliente acompanha o pedido", "previsao_fim": "2027-03-31",
        "orcamento_horas": 300}), 201)
    assert "aprovação do gestor de TI" in client.post(f"{T}/projetos/{prj['id']}/acao/iniciar", headers=h_po, json={}).text
    _ok(client.post(f"{T}/projetos/{prj['id']}/aprovar", json={"motivo": "Prioridade do comercial"}))
    _ok(client.post(f"{T}/projetos/{prj['id']}/acao/iniciar", headers=h_po, json={}))
    assert "solicitação de mudança" in client.put(f"{T}/projetos/{prj['id']}", headers=h_po,
                                                  json={"previsao_fim": "2027-05-31"}).text
    mu = _ok(client.post(f"{T}/projetos/{prj['id']}/mudancas", headers=h, json={
        "tipo": "PRAZO", "nova_data": "2027-05-31", "descricao": "Integração com o banco atrasou",
        "justificativa": "O banco mudou a API em dezembro"}), 201)
    assert mu["valor_anterior"] == "2027-03-31" and mu["status"] == "SOLICITADA"
    assert client.post(f"{T}/mudancas/{mu['id']}/decidir", headers=h, json={"aprovado": True}).status_code == 403
    _ok(client.post(f"{T}/mudancas/{mu['id']}/decidir", json={"aprovado": True, "parecer": "De acordo"}))
    p = _ok(client.get(f"{T}/projetos/{prj['id']}"))
    assert p["previsao_fim"] == "2027-05-31" and p["mudancas"][0]["status"] == "APROVADA"
    mo = _ok(client.post(f"{T}/projetos/{prj['id']}/mudancas", headers=h, json={
        "tipo": "ORCAMENTO", "novas_horas": 500, "descricao": "Mais telas no portal", "justificativa": "Pedido da diretoria"
    }), 201)
    assert client.post(f"{T}/mudancas/{mo['id']}/decidir", json={"aprovado": False}).status_code == 422
    _ok(client.post(f"{T}/mudancas/{mo['id']}/decidir", json={"aprovado": False, "parecer": "Fica para a fase 2"}))
    assert _ok(client.get(f"{T}/projetos/{prj['id']}"))["orcamento_horas"] == 300

    _ok(client.post(f"{T}/projetos/{prj['id']}/itens", headers=h, json={"titulo": "Tela de pedidos"}), 201)
    assert client.post(f"{T}/projetos/{prj['id']}/acao/encerrar", headers=h_po, json={}).status_code == 403
    assert "sem publicar" in client.post(f"{T}/projetos/{prj['id']}/acao/encerrar", json={}).text
    _ok(client.post(f"{T}/projetos/{prj['id']}/membros", headers=h_po, json={
        "usuario_id": dev["id"], "papel": "DEV", "horas_semana": 30}), 201)
    assert any(x["papel"] == "DEV" and x["horas_semana"] == 30
               for x in _ok(client.get(f"{T}/projetos/{prj['id']}"))["membros"])


# ---- qualidade, conhecimento, problemas ---------------------------------------------------------------------------

def test_requisitos_testes_e_rastreabilidade(client):
    prj = _ok(client.post(f"{T}/projetos", json={"nome": "Carteira", "objetivo": "Carteira de orçamentos no ERP"}), 201)
    q = _ok(client.post(f"{T}/projetos/{prj['id']}/requisitos", json={
        "titulo": "Vendedor vê só a própria carteira", "descricao": "Filtro pelo vendedor logado", "tipo": "PERMISSAO"}),
        201)
    assert q["codigo"] == "REQ-001"
    a = _ok(client.post(f"{T}/projetos/{prj['id']}/itens", json={"titulo": "Filtro da carteira"}), 201)
    b = _ok(client.post(f"{T}/projetos/{prj['id']}/itens", json={"titulo": "Exportar Excel"}), 201)
    _ok(client.post(f"{T}/itens/{a['id']}/requisitos", json={"id": q["id"]}), 201)
    assert "casos de teste" in client.post(f"{T}/requisitos/{q['id']}/status", json={"status": "VALIDADO"}).text
    ct = _ok(client.post(f"{T}/projetos/{prj['id']}/casos", json={
        "titulo": "Outro vendedor não aparece", "requisito_id": q["id"], "passos": "Abrir a carteira",
        "resultado_esperado": "Só os meus", "tipo": "SEGURANCA", "automatizado": True}), 201)
    _ok(client.post(f"{T}/casos/{ct['id']}/executar", json={"resultado": "PASSOU", "versao": "2026.12.4"}), 201)
    assert _ok(client.post(f"{T}/requisitos/{q['id']}/status", json={"status": "VALIDADO"}))["status"] == "VALIDADO"

    matriz = _ok(client.get(f"{T}/projetos/{prj['id']}/rastreabilidade"))
    linha = next(x for x in matriz if x["requisito"])
    assert linha["itens"][0]["id"] == a["id"] and linha["testes"][0]["ultimo"] == "PASSOU" and linha["lacuna"] is None
    assert any(x["lacuna"] == "sem requisito" and x["itens"][0]["id"] == b["id"] for x in matriz)
    ql = _ok(client.get(f"{T}/projetos/{prj['id']}/qualidade"))
    assert ql["cobertura_pct"] == 100 and ql["resultados"]["PASSOU"] == 1 and ql["automatizados"] == 1

    q2 = _ok(client.post(f"{T}/projetos/{prj['id']}/requisitos", json={"titulo": "Exportar", "descricao": "Excel"}), 201)
    _ok(client.post(f"{T}/requisitos/{q2['id']}/status", json={"status": "APROVADO"}))
    r = _ok(client.put(f"{T}/requisitos/{q2['id']}", json={"titulo": "Exportar", "descricao": "Excel e PDF"}))
    assert r["status"] == "RASCUNHO"  # texto mudou: volta a precisar de aprovação


def test_base_de_conhecimento_e_incidentes_agrupados_em_problema(client):
    _, h = _u(client, "SOL1", "TI_SOLICITANTE")
    art = _ok(client.post(f"{T}/artigos", json={
        "titulo": "Impressora fiscal não imprime", "sintomas": "Cupom não sai", "publico": True,
        "solucao": "Reiniciar o serviço de impressão e reenviar o cupom fiscal pelo caixa."}), 201)
    assert art["codigo"] == "KB-0001" and art["status"] == "RASCUNHO"
    assert _ok(client.get(f"{T}/artigos", headers=h)) == []
    assert client.get(f"{T}/artigos/{art['id']}", headers=h).status_code == 404
    assert client.post(f"{T}/artigos", headers=h, json={"titulo": "Meu artigo", "solucao": "x" * 30}).status_code == 403
    _ok(client.post(f"{T}/artigos/{art['id']}/status", json={"status": "PUBLICADO"}))
    assert [x["id"] for x in _ok(client.get(f"{T}/artigos", headers=h, params={"q": "impressora"}))] == [art["id"]]
    sug = _ok(client.get(f"{T}/demandas/similares", headers=h, params={"titulo": "impressora fiscal não imprime cupom"}))
    assert sug["artigos"][0]["id"] == art["id"]  # o portal sugere o artigo antes de abrir a demanda
    assert _ok(client.post(f"{T}/artigos/{art['id']}/util", headers=h, json={"util": True}))["util_sim"] == 1

    i1 = _demanda(client, h, tipo_codigo="INCIDENTE", titulo="Caixa 1 sem impressão", criticidade="ALTA")
    i2 = _demanda(client, h, tipo_codigo="INCIDENTE", titulo="Caixa 2 sem impressão", criticidade="ALTA")
    assert client.get(f"{T}/incidentes", headers=h).status_code == 403
    incs = _ok(client.get(f"{T}/incidentes"))
    assert {x["demanda_id"] for x in incs} == {i1["id"], i2["id"]}
    p = _ok(client.post(f"{T}/problemas", json={"titulo": "Serviço de impressão cai após atualização",
                                                "incidente_ids": [x["id"] for x in incs],
                                                "solucao_contorno": "Reiniciar o serviço"}), 201)
    assert p["incidentes"] == 2 and p["numero"].startswith("PRB")
    assert {x["problema"]["numero"] for x in _ok(client.get(f"{T}/incidentes"))} == {p["numero"]}
    assert client.post(f"{T}/problemas", json={"titulo": "Problema inventado", "incidente_ids": [999999]}).status_code == 422


# ---- configuração, isolamento e rotina -----------------------------------------------------------------------------

def test_configuracao_sla_isolamento_e_rotina_de_prazos(client):
    from app.modules.ti_projetos import painel
    from app.modules.ti_projetos.models import DemandaTI
    from app.modules.workflow.models import Notificacao
    sol, h = _u(client, "SOL1", "TI_SOLICITANTE")
    ana, _ = _u(client, "ANA1", "TI_ANALISTA")
    cfg = _ok(client.get(f"{T}/configuracao"))["configuracao"]
    corpo = {k: cfg[k] for k in ("envelhecimento_dias", "wip_padrao", "sprint_max_dias", "dias_verificacao_pos",
                                 "definicao_pronto")}
    assert "aprendizado_horas_semana" not in cfg
    zero = {"proporcao_extra_alto": 0, "proporcao_alto": 0, "proporcao_medio": 0, "proporcao_baixo": 0}
    assert client.put(f"{T}/configuracao", json={**corpo, **zero}).status_code == 422
    assert client.put(f"{T}/configuracao", json={**corpo, **zero, "proporcao_alto": 1,
                                                 "wip_padrao": {"INEXISTENTE": 2}}).status_code == 422
    _ok(client.put(f"{T}/configuracao", json={**corpo, **zero, "proporcao_extra_alto": 1, "proporcao_baixo": 1}))
    assert _ok(client.get(f"{T}/fila-equilibrada"))["ciclo"] == ["EXTRA_ALTO", "BAIXO"]

    sla = _ok(client.post(f"{T}/sla", json={"tipo_codigo": "MELHORIA", "criticidade": "MEDIA",
                                            "primeira_resposta_horas": 2, "solucao_horas": 48}), 201)
    assert client.post(f"{T}/sla", json={"tipo_codigo": "MELHORIA", "criticidade": "MEDIA",
                                         "primeira_resposta_horas": 3}).status_code == 422
    geral = next(x for x in _ok(client.get(f"{T}/configuracao"))["sla"] if x["tipo_codigo"] is None)
    assert client.delete(f"{T}/sla/{geral['id']}").status_code == 422
    d = _demanda(client, h)
    with SessionLocal() as db:
        x = db.get(DemandaTI, d["id"])
        assert round((x.prazo_primeira_resposta - x.criado_em).total_seconds() / 3600) == 2
        assert round((x.prazo_solucao - x.criado_em).total_seconds() / 3600) == 48
        x.prazo_primeira_resposta = x.criado_em - timedelta(hours=1)  # SLA vencido
        db.commit()
    assert _ok(client.get(f"{T}/demandas/{d['id']}", headers=h))["sla"]["primeira_resposta"] == "VENCIDO"
    assert client.delete(f"{T}/sla/{sla['id']}").status_code == 204

    # rotina: avisa quem tria, uma vez só
    with SessionLocal() as db:
        assert "aviso" in painel.verificar_prazos(db)
        db.commit()
        painel.verificar_prazos(db)
        db.commit()
        avisos = list(db.scalars(select(Notificacao).where(Notificacao.usuario_id == ana["id"],
                                                           Notificacao.titulo.contains("primeira resposta"))))
    assert len(avisos) == 1

    # isolamento: outra empresa, mesmo com todos os papéis, não enxerga nada daqui
    prj = _ok(client.post(f"{T}/projetos", json={"nome": "Carteira", "objetivo": "Carteira de orçamentos no ERP"}), 201)
    item = _ok(client.post(f"{T}/projetos/{prj['id']}/itens", json={"titulo": "Filtro"}), 201)
    outra = _empresa()
    from app.modules.ti_projetos.regras import _permissoes_admin
    _, hx, _ = _usuario(client, "VIZ1", outra, {k: list(v) for k, v in _permissoes_admin().items()}, sistema="TI")
    assert client.get(f"{T}/demandas/{d['id']}", headers=hx).status_code == 404
    assert client.get(f"{T}/projetos/{prj['id']}", headers=hx).status_code == 404
    assert client.get(f"{T}/itens/{item['id']}", headers=hx).status_code == 404
    assert client.post(f"{T}/itens/{item['id']}/mover", headers=hx, json={"para": "PRONTO_PARA_FAZER"}).status_code == 404
    assert _ok(client.get(f"{T}/demandas?escopo=todas", headers=hx)) == []
    assert _ok(client.get(f"{T}/demandas/fila-publica", headers=hx)) == []
    assert _ok(client.get(f"{T}/projetos", headers=hx)) == []
    assert len(_ok(client.get(f"{T}/tipos", headers=hx))) == 10  # a outra empresa tem os próprios padrões
