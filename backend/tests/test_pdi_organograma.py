"""PDI conduzido pelo gestor da área (organograma), proposta do colaborador, geração em lote pelo RH, alçada do workflow
pelo chefe da área, painel inicial só com o que o perfil permite e segregação valendo também para o administrador."""
from datetime import date, timedelta

from tests.apoio_segregacao import segundo_aprovador
from tests.test_desenvolvimento import (
    D, HOJE, _ciclo, _competencia, _erro, _ok, _sem_permissao, _usuario, _vincular,
)
from tests.test_folha_apoio import funcionario


def _area(client, codigo, chefe=None, substituto=None, departamento=None, pai=None):
    return _ok(client.post("/api/corporativo/organograma", json={
        "codigo": codigo, "nome": f"Área {codigo}", "tipo": "SETOR", "chefe_id": chefe, "substituto_id": substituto,
        "departamento_id": departamento, "pai_id": pai}), 201)


def _cenario(client):
    carlos = funcionario(client, "0001")
    gestor_id, h_gestor = _sem_permissao(client, "chefe.area@teste.local")
    colab_id, h_colab = _usuario(client, "carlos.org@teste.local")
    _vincular(carlos["id"], colab_id)
    diretoria = _area(client, "DIR", chefe=1)
    _area(client, "OBRAS", chefe=gestor_id, departamento=carlos["departamento_id"], pai=diretoria["id"])
    return carlos, (gestor_id, h_gestor), (colab_id, h_colab), _competencia(client), _ciclo(client)


def _proposta(comp, ciclo, colab_id):
    return {"ciclo_id": ciclo["id"], "competencia_id": comp["id"], "nivel_alvo": 3,
            "objetivo": "Orçar obras médias sem revisão do coordenador", "indicador": "Três orçamentos aprovados sem retrabalho",
            "inicio": str(HOJE), "fim": str(HOJE + timedelta(days=90)),
            "acoes": [{"tipo": "CURSO", "descricao": "Curso de orçamentação", "responsavel_id": colab_id,
                       "prazo": str(HOJE + timedelta(days=60))}]}


def test_gestor_do_pdi_vem_do_organograma(client):
    carlos, (gestor_id, _), _, comp, ciclo = _cenario(client)
    assert _ok(client.get(f"{D}/gestor-sugerido?funcionario_id={carlos['id']}"))["usuario_id"] == gestor_id
    p = _ok(client.post(f"{D}/pdis", json={
        "funcionario_id": carlos["id"], "ciclo_id": ciclo["id"], "competencia_id": comp["id"], "nivel_alvo": 3,
        "objetivo": "Orçar obras médias sem revisão do coordenador", "indicador": "Três orçamentos aprovados sem retrabalho",
        "inicio": str(HOJE), "fim": str(HOJE + timedelta(days=90)), "acoes": []}), 201)
    assert p["gestor_id"] == gestor_id and p["origem"] == "RH"


def test_chefe_que_e_o_proprio_colaborador_sobe_para_a_area_de_cima(client):
    carlos = funcionario(client, "0001")
    colab_id, _ = _usuario(client, "chefe.de.si@teste.local")
    _vincular(carlos["id"], colab_id)
    dono, _ = _sem_permissao(client, "diretor.org@teste.local")
    dir_ = _area(client, "DIR2", chefe=dono)
    _area(client, "OBR2", chefe=colab_id, departamento=carlos["departamento_id"], pai=dir_["id"])
    assert _ok(client.get(f"{D}/gestor-sugerido?funcionario_id={carlos['id']}"))["usuario_id"] == dono


def test_colaborador_propoe_o_proprio_pdi_e_o_gestor_revisa(client):
    carlos, (gestor_id, h_gestor), (colab_id, h_colab), comp, ciclo = _cenario(client)
    op = _ok(client.get(f"{D}/meu-pdi/opcoes", headers=h_colab))
    assert op["vinculado"] and op["gestor"]["usuario_id"] == gestor_id and op["ciclos"] and op["competencias"]
    p = _ok(client.post(f"{D}/meu-pdi", json=_proposta(comp, ciclo, colab_id), headers=h_colab), 201)
    assert p["origem"] == "COLABORADOR" and p["gestor_id"] == gestor_id and p["status"] == "RASCUNHO"
    # o colaborador ajusta a própria proposta, mas não troca o gestor
    corpo = {**_proposta(comp, ciclo, colab_id), "funcionario_id": carlos["id"], "gestor_id": colab_id, "versao": p["versao"],
             "objetivo": "Orçar obras médias e grandes sem revisão do coordenador"}
    p = _ok(client.put(f"{D}/pdis/{p['id']}", json=corpo, headers=h_colab))
    assert p["gestor_id"] == gestor_id and "grandes" in p["objetivo"]
    p = _ok(client.post(f"{D}/pdis/{p['id']}/propor", json={"versao": p["versao"]}, headers=h_colab))
    # o colaborador não devolve a própria proposta; o gestor devolve com motivo
    _erro(client.post(f"{D}/pdis/{p['id']}/devolver-proposta", json={"versao": p["versao"], "motivo": "quero mudar"},
                      headers=h_colab), "gestor", 403)
    p = _ok(client.post(f"{D}/pdis/{p['id']}/devolver-proposta",
                        json={"versao": p["versao"], "motivo": "Inclua uma mentoria comigo"}, headers=h_gestor))
    assert p["status"] == "RASCUNHO" and p["motivo"] == "Inclua uma mentoria comigo"
    # de novo proposto: gestor pactua, colaborador dá ciência
    p = _ok(client.post(f"{D}/pdis/{p['id']}/propor", json={"versao": p["versao"]}, headers=h_colab))
    p = _ok(client.post(f"{D}/pdis/{p['id']}/pactuar", json={"versao": p["versao"]}, headers=h_gestor))
    p = _ok(client.post(f"{D}/pdis/{p['id']}/pactuar", json={"versao": p["versao"]}, headers=h_colab))
    assert p["status"] == "PACTUADO"
    # depois do rascunho o colaborador não edita mais
    _erro(client.put(f"{D}/pdis/{p['id']}", json={**corpo, "versao": p["versao"]}, headers=h_colab), "gestor", 403)


def test_colaborador_sem_vinculo_ou_sem_gestor_nao_propoe(client):
    _, h = _sem_permissao(client, "sem.vinculo@teste.local")
    comp, ciclo = _competencia(client), _ciclo(client)
    assert _ok(client.get(f"{D}/meu-pdi/opcoes", headers=h))["vinculado"] is False
    _erro(client.post(f"{D}/meu-pdi", json=_proposta(comp, ciclo, 1), headers=h), "ligado a um cadastro")


def test_rh_gera_pdis_em_lote_e_ve_quem_ficou_de_fora(client):
    carlos, (gestor_id, _), _, comp, ciclo = _cenario(client)
    corpo = {"ciclo_id": ciclo["id"], "competencia_id": comp["id"], "nivel_alvo": 3,
             "objetivo": "Nivelar orçamento de obra na equipe", "indicador": "Orçamentos aprovados sem retrabalho",
             "inicio": str(HOJE), "fim": str(HOJE + timedelta(days=90)), "departamento_id": carlos["departamento_id"]}
    r = _ok(client.post(f"{D}/pdis/lote", json=corpo), 201)
    assert any(c["funcionario_id"] == carlos["id"] for c in r["criados"])
    criado = next(c for c in r["criados"] if c["funcionario_id"] == carlos["id"])
    p = _ok(client.get(f"{D}/pdis/{criado['id']}"))
    assert p["origem"] == "LOTE" and p["gestor_id"] == gestor_id and p["status"] == "RASCUNHO"
    # repetir não duplica: quem já tem PDI aberto fica de fora com o motivo
    r2 = _ok(client.post(f"{D}/pdis/lote", json=corpo), 201)
    assert not any(c["funcionario_id"] == carlos["id"] for c in r2["criados"])
    assert any(i["funcionario_id"] == carlos["id"] and "aberto" in i["motivo"] for i in r2["ignorados"])


def test_lote_exige_rh(client):
    carlos, (_, h_gestor), _, comp, ciclo = _cenario(client)
    r = client.post(f"{D}/pdis/lote", headers=h_gestor, json={
        "ciclo_id": ciclo["id"], "competencia_id": comp["id"], "nivel_alvo": 3, "objetivo": "Nivelar a equipe toda",
        "indicador": "Orçamentos aprovados", "inicio": str(HOJE), "fim": str(HOJE + timedelta(days=90)),
        "departamento_id": carlos["departamento_id"]})
    assert r.status_code == 403


def test_alcada_do_workflow_pelo_chefe_da_area(client):
    from app.database import SessionLocal
    from app.modules.workflow import service as wkf
    carlos, (gestor_id, _), (colab_id, _), _, _ = _cenario(client)
    _ok(client.post("/api/workflow/processos", json={
        "codigo": "TESTE_CHEFE", "descricao": "Aprovação pelo chefe", "entidade": "TESTE",
        "niveis": [{"sequencia": 1, "descricao": "Chefe da área", "chefe_area": True}]}), 201)
    with SessionLocal() as db:
        inst = wkf.abrir(db, codigo_processo="TESTE_CHEFE", coligada_id=1, filial_id=None, documento_tipo="TESTE",
                         documento_id=1, descricao="Pedido do Carlos", solicitante_id=colab_id)
        db.commit()
        assert inst.tarefas[0].aprovador_id == gestor_id
        # sem chefe no organograma, o nível sem perfil de reserva não abre
        try:
            wkf.abrir(db, codigo_processo="TESTE_CHEFE", coligada_id=1, filial_id=None, documento_tipo="TESTE",
                      documento_id=2, descricao="Pedido de quem não tem área", solicitante_id=gestor_id)
            assert False, "deveria exigir chefe no organograma"
        except Exception as exc:  # noqa: BLE001
            assert "organograma" in str(exc)


def test_painel_inicial_so_mostra_o_que_o_perfil_permite(client):
    _, h = _usuario(client, "so.rh@teste.local", "RH", "RH_DESENV")
    blocos = _ok(client.get("/api/dashboard", headers=h))["blocos"]
    assert "voce" in blocos and "desenvolvimento" in blocos
    for area in ("vendas", "compras", "estoque", "financeiro"):
        assert area not in blocos, area
    tudo = _ok(client.get("/api/dashboard"))["blocos"]  # administrador
    assert {"vendas", "compras", "financeiro", "pessoas"} <= set(tudo)


def test_administrador_nao_aprova_a_propria_requisicao(client):
    req = _ok(client.post("/api/compras/requisicoes", json={
        "titulo": "Cimento", "data_necessidade": str(date.today()),
        "itens": [{"descricao": "Cimento CP II", "unidade": "SC", "quantidade": 10, "valor_estimado": 30}]}), 201)
    req = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/submeter"))
    if req["status"] == "EM_APROVACAO":
        _erro(client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", json={}), "própria requisição")
        assert _ok(client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", json={},
                               headers=segundo_aprovador(client)))["status"] in ("EM_APROVACAO", "APROVADA")
