"""Domínio 14, demais telas: universidade e trilhas, capacidade, carreira, onboarding, ciclo de desempenho,
Pessoas 360, vagas (perfil e base legal) e SST (CAT S-2210 e exposição S-2240)."""
from datetime import date, timedelta

import pytest

from tests.test_desenvolvimento import _competencia, _erro, _ok, _sem_permissao, _usuario, _vincular
from tests.test_folha_apoio import cpf, funcionario, usuario

D = "/api/desenvolvimento"
HOJE = date.today()


def _curso(client, codigo="NR35-B", **extra):
    c = _ok(client.post(f"{D}/cursos", json={
        "codigo": codigo, "nome": f"Curso {codigo}", "descricao": "Curso de formação com prova final",
        "modalidade": "EAD", "carga_horaria": 8, "nota_minima": 7, "frequencia_minima": 75,
        "aulas": [{"ordem": 1, "titulo": "Introdução", "duracao_min": 60}], **extra}), 201)
    return _ok(client.post(f"{D}/cursos/{c['id']}/publicar", json={"versao": c["versao"]}))


# ---- universidade e trilhas ----------------------------------------------------------------------

def test_trilha_certificado_exige_frequencia_e_nota_e_nova_versao_preserva_progresso(client):
    carlos = funcionario(client, "0001")
    comp = _competencia(client, "ALT")
    rascunho = _ok(client.post(f"{D}/cursos", json={"codigo": "RASC", "nome": "Rascunho", "descricao": "Ainda não publicado",
                                                    "modalidade": "EAD", "carga_horaria": 2, "aulas": []}), 201)
    _erro(client.post(f"{D}/cursos/{rascunho['id']}/publicar", json={}), "ao menos uma aula")
    c1, c2 = _curso(client, "C1"), _curso(client, "C2")
    _erro(client.post(f"{D}/trilhas", json={"codigo": "T1", "nome": "Trilha altura", "competencia_id": comp["id"],
                                            "vigencia_inicio": str(HOJE), "etapas": [
                                                {"ordem": 1, "curso_id": rascunho["id"]}]}), "não está publicado")
    t = _ok(client.post(f"{D}/trilhas", json={"codigo": "T1", "nome": "Trilha altura", "competencia_id": comp["id"],
                                              "vigencia_inicio": str(HOJE), "etapas": [
                                                  {"ordem": 1, "curso_id": c1["id"]},
                                                  {"ordem": 2, "curso_id": c2["id"], "dependencia_ordem": 1}]}), 201)
    _erro(client.post(f"{D}/trilhas/{t['id']}/matricular", json={"funcionarios": [carlos["id"]]}), "publicada")
    t = _ok(client.post(f"{D}/trilhas/{t['id']}/publicar", json={"versao": t["versao"]}))
    m = _ok(client.post(f"{D}/trilhas/{t['id']}/matricular", json={"funcionarios": [carlos["id"]]}), 201)[0]
    _erro(client.post(f"{D}/trilhas/{t['id']}/matricular", json={"funcionarios": [carlos["id"]]}), "já está matriculado")
    e1, e2 = m["etapas"]
    _erro(client.post(f"{D}/matriculas/{m['id']}/etapas/{e2['id']}/resultado", json={"frequencia": 100, "nota": 9,
                                                                                     "versao": m["versao"]}), "bloqueada")
    _erro(client.post(f"{D}/matriculas/{m['id']}/etapas/{e1['id']}/resultado", json={"frequencia": 100,
                                                                                     "versao": m["versao"]}), "exige avaliação")
    m = _ok(client.post(f"{D}/matriculas/{m['id']}/etapas/{e1['id']}/resultado", json={"frequencia": 100, "nota": 5,
                                                                                       "versao": m["versao"]}))
    assert m["etapas"][0]["status"] == "REPROVADO" and m["etapas"][0]["certificado"] is None
    m = _ok(client.post(f"{D}/matriculas/{m['id']}/etapas/{e1['id']}/resultado", json={"frequencia": 60, "nota": 9,
                                                                                       "versao": m["versao"]}))
    assert m["etapas"][0]["status"] == "REPROVADO"  # frequência abaixo de 75%
    m = _ok(client.post(f"{D}/matriculas/{m['id']}/etapas/{e1['id']}/resultado", json={"frequencia": 90, "nota": 8,
                                                                                       "versao": m["versao"]}))
    cert = m["etapas"][0]["certificado"]
    assert cert and _ok(client.get(f"{D}/certificados/verificar/{cert}"))["sha256"]
    # nova versão da trilha: a matrícula continua na v1
    nova = _ok(client.post(f"{D}/trilhas/{t['id']}/nova-versao"), 201)
    _ok(client.post(f"{D}/trilhas/{nova['id']}/publicar", json={"versao": nova["versao"]}))
    versoes = {x["versao_trilha"]: x["status"] for x in _ok(client.get(f"{D}/trilhas")) if x["codigo"] == "T1"}
    assert versoes == {1: "ENCERRADA", 2: "PUBLICADA"}
    m = _ok(client.post(f"{D}/matriculas/{m['id']}/etapas/{e2['id']}/resultado", json={"frequencia": 100, "nota": 10,
                                                                                       "versao": m["versao"]}))
    assert m["estado"] == "CONCLUIDA" and "v1" in m["trilha"]
    assert _ok(client.get(f"{D}/proficiencias?funcionario_id={carlos['id']}")) == []  # trilha não dá nível


# ---- capacidade ----------------------------------------------------------------------------------

def test_plano_de_capacidade_simula_valida_publica_e_replaneja(client):
    carlos = funcionario(client, "0001")
    comp = _competencia(client, "SOLDA")
    _ok(client.post(f"{D}/proficiencias", json={"funcionario_id": carlos["id"], "competencia_id": comp["id"], "nivel": 3,
                                                "origem": "CERTIFICACAO", "metodo": "CERTIFICACAO_EXTERNA",
                                                "evidencias": "Certificado de soldador emitido pelo SENAI", "data": str(HOJE)}), 201)
    eu = client.get("/api/auth/me").json()["usuario"]["id"]
    _erro(client.post(f"{D}/capacidade", json={"filial_id": carlos["filial_id"], "periodo": "2026", "responsavel_id": eu,
                                               "demandas": [{"competencia_id": comp["id"], "nivel_minimo": 3, "quantidade": 3}]}),
          "Período")
    p = _ok(client.post(f"{D}/capacidade", json={"filial_id": carlos["filial_id"], "periodo": "2026-T4", "responsavel_id": eu,
                                                 "demandas": [{"competencia_id": comp["id"], "nivel_minimo": 3, "quantidade": 3}]}), 201)
    s = p["simulacao"][0]
    assert s["oferta"] == 1 and s["lacuna"] == 2 and s["acao"] == "CONTRATAR" and "nomes" not in s
    _erro(client.post(f"{D}/capacidade/{p['id']}/publicar", json={"versao": p["versao"]}), "depois de validar")
    p = _ok(client.post(f"{D}/capacidade/{p['id']}/validar", json={"versao": p["versao"]}))
    p = _ok(client.post(f"{D}/capacidade/{p['id']}/publicar", json={"versao": p["versao"]}))
    assert p["status"] == "PUBLICADO"
    from app.database import SessionLocal
    from app.modules.integracoes.dominio import eventos_do_agregado
    with SessionLocal() as db:
        ev = eventos_do_agregado(db, "hr_workforce_plan", p["id"])
    assert ev[0]["event_type"] == "staffing_requirement_published" and ev[0]["data"]["lacunas"][0]["lacuna"] == 2
    novo = _ok(client.post(f"{D}/capacidade/{p['id']}/replanejar", json={"motivo": "Obra adiada para o próximo trimestre",
                                                                       "versao": p["versao"]}), 201)
    assert novo["status"] == "SIMULADO"
    assert _ok(client.get(f"{D}/capacidade/{p['id']}"))["status"] == "REPLANEJADO"


# ---- carreira ------------------------------------------------------------------------------------

def test_carreira_simula_prontidao_e_parecer_nao_promove(client):
    carlos = funcionario(client, "0001")
    colab_id, h_colab = _usuario(client, "carlos.carreira@teste.local")
    _vincular(carlos["id"], colab_id)
    comp = _competencia(client, "GEST")
    cargos = client.get("/api/folha/cargos").json()
    destino = next(c for c in cargos if c["id"] != carlos["cargo_id"])
    t = _ok(client.post(f"{D}/carreira/trilhas", json={"nome": "Para supervisor", "cargo_origem_id": carlos["cargo_id"],
                                                       "cargo_destino_id": destino["id"], "tempo_minimo_meses": 0,
                                                       "requisitos": [{"competencia_id": comp["id"], "nivel": 3}]}), 201)
    sim = _ok(client.get(f"{D}/carreira/simular?trilha_id={t['id']}", headers=h_colab))
    assert sim["prontidao"] == 50.0 and sim["requisitos"][0]["atende"] is False  # tempo ok, competência não
    i = _ok(client.post(f"{D}/carreira/interesses", json={"trilha_id": t["id"], "motivacao": "Quero liderar a equipe de obra"},
                        headers=h_colab), 201)
    assert client.post(f"{D}/carreira/interesses/{i['id']}/avaliar", json={
        "resultado": "APTO", "parecer": "Autoavaliação não vale como parecer", "versao": i["versao"]}, headers=h_colab).status_code == 403
    i = _ok(client.post(f"{D}/carreira/interesses/{i['id']}/avaliar", json={
        "resultado": "APTO", "parecer": "Apto após comprovar a competência de gestão", "versao": i["versao"]}))
    assert i["status"] == "APTO"
    assert funcionario(client, "0001")["cargo_id"] == carlos["cargo_id"]  # nenhuma promoção automática


# ---- onboarding ----------------------------------------------------------------------------------

def test_onboarding_so_conclui_com_itens_criticos(client):
    ana = funcionario(client, "0002")
    colab_id, h_colab = _usuario(client, "ana.onb@teste.local")
    _vincular(ana["id"], colab_id)
    _erro(client.post(f"{D}/onboarding/modelos", json={"nome": "Padrão", "itens": [
        {"descricao": "Apresentar a equipe", "area": "GESTOR"}]}), "item crítico")
    m = _ok(client.post(f"{D}/onboarding/modelos", json={"nome": "Padrão loja", "itens": [
        {"descricao": "ASO admissional arquivado", "area": "SST", "critico": True, "exige_evidencia": True},
        {"descricao": "Apresentar a equipe", "area": "GESTOR", "prazo_dias": 2}]}), 201)
    o = _ok(client.post(f"{D}/onboarding", json={"funcionario_id": ana["id"], "modelo_id": m["id"], "inicio": str(HOJE)}), 201)
    critico, social = o["itens"]
    _erro(client.post(f"{D}/onboarding/{o['id']}/itens/{critico['id']}/dispensar", json={"motivo": "Sem necessidade",
                                                                                       "versao": o["versao"]}), "não pode ser dispensado")
    _erro(client.post(f"{D}/onboarding/{o['id']}/concluir", json={"versao": o["versao"]}), "críticos pendentes")
    _erro(client.post(f"{D}/onboarding/{o['id']}/itens/{critico['id']}/concluir", json={"versao": o["versao"]}), "exige evidência")
    o = _ok(client.post(f"{D}/onboarding/{o['id']}/itens/{critico['id']}/concluir", json={
        "evidencia": "ASO 123 arquivado na pasta", "versao": o["versao"]}))
    o = _ok(client.post(f"{D}/onboarding/{o['id']}/itens/{social['id']}/dispensar", json={
        "motivo": "Equipe em férias coletivas", "versao": o["versao"]}))
    o = _ok(client.post(f"{D}/onboarding/{o['id']}/concluir", json={"versao": o["versao"]}))
    assert o["status"] == "CONCLUIDO"
    assert client.post(f"{D}/onboarding/{o['id']}/avaliar", json={"nota": 5}).status_code == 403  # só a colaboradora
    o = _ok(client.post(f"{D}/onboarding/{o['id']}/avaliar", json={"nota": 4, "comentario": "Bem recebida"}, headers=h_colab))
    assert o["avaliacao_nota"] == 4


# ---- ciclo de desempenho -------------------------------------------------------------------------

def test_ciclo_de_desempenho_privado_com_autoavaliacao_e_devolutiva(client):
    carlos = funcionario(client, "0001")
    colab_id, h_colab = _usuario(client, "carlos.des@teste.local")
    _vincular(carlos["id"], colab_id)
    gestor_id, h_gestor = _sem_permissao(client, "gestor.des@teste.local")
    _, h_fora = _usuario(client, "fora.des@teste.local")
    criterios = [{"codigo": "RES", "nome": "Resultados", "peso": 60}, {"codigo": "COL", "nome": "Colaboração", "peso": 30}]
    _erro(client.post(f"{D}/desempenho/ciclos", json={"codigo": "D26", "nome": "Ciclo 2026", "inicio": str(HOJE),
                                                      "fim": str(HOJE + timedelta(days=90)), "criterios": criterios}), "soma dos pesos")
    criterios[1]["peso"] = 40
    c = _ok(client.post(f"{D}/desempenho/ciclos", json={"codigo": "D26", "nome": "Ciclo 2026", "inicio": str(HOJE),
                                                        "fim": str(HOJE + timedelta(days=90)), "criterios": criterios}), 201)
    _erro(client.post(f"{D}/desempenho/ciclos/{c['id']}/abrir", json={"versao": c["versao"]}), "participantes")
    c = _ok(client.post(f"{D}/desempenho/ciclos/{c['id']}/participantes", json={"participantes": [
        {"funcionario_id": carlos["id"], "gestor_id": gestor_id}]}), 201)
    c = _ok(client.post(f"{D}/desempenho/ciclos/{c['id']}/abrir", json={"versao": c["versao"]}))
    _erro(client.put(f"{D}/desempenho/ciclos/{c['id']}/criterios", json={"criterios": criterios, "versao": c["versao"]}), "congelam")
    p = _ok(client.get(f"{D}/desempenho/participacoes?ciclo_id={c['id']}", headers=h_gestor))[0]
    assert client.get(f"{D}/desempenho/participacoes/{p['id']}", headers=h_fora).status_code == 404  # privada
    notas = {"notas": [{"codigo": "RES", "nota": 4}, {"codigo": "COL", "nota": 5}], "versao": p["versao"]}
    _erro(client.post(f"{D}/desempenho/participacoes/{p['id']}/avaliar", json=notas, headers=h_gestor), "depois da autoavaliação")
    assert client.post(f"{D}/desempenho/participacoes/{p['id']}/autoavaliar", json=notas, headers=h_gestor).status_code == 403
    p = _ok(client.post(f"{D}/desempenho/participacoes/{p['id']}/autoavaliar", json=notas, headers=h_colab))
    p = _ok(client.post(f"{D}/desempenho/participacoes/{p['id']}/avaliar", json={
        "notas": [{"codigo": "RES", "nota": 3}, {"codigo": "COL", "nota": 5}], "versao": p["versao"]}, headers=h_gestor))
    assert float(p["nota_final"]) == 3.8  # 3×60% + 5×40%
    _erro(client.post(f"{D}/desempenho/ciclos/{c['id']}/encerrar", json={"versao": c["versao"]}), "sem devolutiva")
    p = _ok(client.post(f"{D}/desempenho/participacoes/{p['id']}/devolutiva", json={
        "texto": "Bons resultados na obra; meta é ganhar autonomia no orçamento.", "versao": p["versao"]}, headers=h_gestor))
    p = _ok(client.post(f"{D}/desempenho/participacoes/{p['id']}/ciencia", json={"comentario": "De acordo"}, headers=h_colab))
    assert p["status"] == "CONCLUIDA" and p["ciencia_em"]
    c = _ok(client.get(f"{D}/desempenho/ciclos"))[0]
    assert _ok(client.post(f"{D}/desempenho/ciclos/{c['id']}/encerrar", json={"versao": c["versao"]}))["status"] == "ENCERRADO"


# ---- Pessoas 360 e vagas -------------------------------------------------------------------------

def test_pessoas_360_esconde_blocos_sem_permissao_e_vinculo_principal_unico(client):
    carlos = funcionario(client, "0001")
    _ok(client.post(f"{D}/pessoas/{carlos['id']}/vinculos", json={"filial_id": carlos["filial_id"], "tipo": "PRINCIPAL",
                                                                  "inicio": str(HOJE - timedelta(days=100))}), 201)
    _erro(client.post(f"{D}/pessoas/{carlos['id']}/vinculos", json={"filial_id": carlos["filial_id"], "tipo": "PRINCIPAL",
                                                                    "inicio": str(HOJE)}), "vínculo principal")
    v = _ok(client.post(f"{D}/pessoas/{carlos['id']}/papeis", json={"papel": "Brigadista", "inicio": str(HOJE)}), 201)
    assert v["papeis"][0]["vigente"] and v["blocos_ocultos"] == []
    _, h = usuario(client, "P360", {"RH_PESSOAS360": ["consultar"]})
    vis = _ok(client.get(f"{D}/pessoas/{carlos['id']}", headers=h))
    assert {"PDI", "Desempenho", "SST", "Universidade"} <= set(vis["blocos_ocultos"]) and "pdis" not in vis


def test_vaga_com_perfil_de_competencias_e_base_legal_do_candidato(client):
    from tests.test_folha_pessoas import _vaga_aprovada
    v = _vaga_aprovada(client)
    comp = _competencia(client, "VEND")
    perfil = _ok(client.put(f"{D}/vagas/{v['id']}/competencias", json={"itens": [
        {"competencia_id": comp["id"], "nivel_minimo": 3, "eliminatoria": True}]}))
    assert perfil[0]["eliminatoria"]
    c = _ok(client.post("/api/folha/candidaturas", json={"requisicao_id": v["id"], "nome": "Marina Lopes",
                                                         "cpf": cpf(123456781), "email": "marina@teste.local",
                                                         "fonte": "LINKEDIN", "curriculo": "Vendedora há 5 anos"}), 201)
    _erro(client.put(f"{D}/candidaturas/{c['id']}/base-legal", json={
        "base_legal": "PROCEDIMENTO_PRECONTRATUAL", "finalidade": "Processo seletivo da vaga", "banco_talentos": True,
        "retencao_ate": str(HOJE + timedelta(days=180))}), "consentimento")
    _erro(client.put(f"{D}/candidaturas/{c['id']}/base-legal", json={
        "base_legal": "CONSENTIMENTO", "finalidade": "Banco de talentos da empresa", "banco_talentos": True,
        "retencao_ate": str(HOJE + timedelta(days=900))}), "24 meses")
    b = _ok(client.put(f"{D}/candidaturas/{c['id']}/base-legal", json={
        "base_legal": "CONSENTIMENTO", "finalidade": "Banco de talentos da empresa", "banco_talentos": True,
        "retencao_ate": str(HOJE + timedelta(days=365))}))
    assert b["base_legal"] == "CONSENTIMENTO"


# ---- SST: CAT e exposição --------------------------------------------------------------------------

def _cat(funcionario_id, **extra):
    return {"funcionario_id": funcionario_id, "tipo_acidente": "TIPICO", "data_acidente": str(HOJE - timedelta(days=10)),
            "local_tipo": "ESTABELECIMENTO", "local_descricao": "Galpão de montagem", "parte_corpo": "Mão",
            "lateralidade": "DIREITA", "agente_causador": "Serra circular", "situacao_geradora": "Corte de chapa",
            "descricao": "Ao cortar a chapa de MDF, a mão escorregou e tocou a serra.", **extra}


def test_cat_prazo_legal_dados_medicos_restritos_e_evento_s2210(client):
    carlos = funcionario(client, "0001")
    _, h_sst = usuario(client, "SSTBASICO", {"RH_SST": ["consultar", "incluir", "alterar"]})
    assert client.post("/api/folha/cats", json=_cat(carlos["id"], cid="S61.0"), headers=h_sst).status_code == 403
    c = _ok(client.post("/api/folha/cats", json=_cat(carlos["id"], houve_afastamento=True), headers=h_sst), 201)
    assert c["numero"].startswith("CAT-") and c["dados_medicos_visiveis"] is False
    c = _ok(client.put(f"/api/folha/cats/{c['id']}", json=_cat(carlos["id"], houve_afastamento=True, atendimento_data=str(HOJE - timedelta(days=10)),
                                                                medico_nome="Dra. Paula Reis", medico_crm="12345/AM", cid="S61.0",
                                                                dias_afastamento=15, versao=c["versao"])))
    assert c["cid"] == "S61.0"
    _erro(client.post(f"/api/folha/cats/{c['id']}/emitir", json={"versao": c["versao"]}), "justifique o atraso")
    c = _ok(client.post(f"/api/folha/cats/{c['id']}/emitir", json={
        "versao": c["versao"], "justificativa_atraso": "Acidente comunicado pelo encarregado só hoje"}))
    assert c["status"] == "EMITIDA" and c["emitida_no_prazo"] is False and c["evento_id"]
    basico = _ok(client.get(f"/api/folha/cats/{c['id']}", headers=h_sst))
    assert basico["cid"] is None and basico["diagnostico"] is None  # dado médico oculto
    eventos = client.get("/api/folha/esocial/eventos").json()
    lista = eventos if isinstance(eventos, list) else eventos.get("itens", [])
    assert any(e["tipo"] == "S-2210" for e in lista)
    _erro(client.put(f"/api/folha/cats/{c['id']}", json=_cat(carlos["id"], versao=c["versao"])), "não é alterada")


def test_exposicao_quantitativa_exige_limite_e_gera_s2240_no_inicio_e_no_fim(client):
    carlos = funcionario(client, "0001")
    base = {"funcionario_id": carlos["id"], "inicio": str(HOJE - timedelta(days=30)), "setor": "Marcenaria",
            "atividade": "Corte e usinagem de chapas", "responsavel_nome": "Eng. Marcos Lima", "responsavel_conselho": "CREA",
            "responsavel_registro": "AM-12345"}
    _erro(client.post("/api/folha/exposicoes", json={**base, "agentes": [
        {"codigo": "02.01.001", "descricao": "Ruído", "avaliacao": "QUANTITATIVA", "intensidade": 88}]}), "limite de tolerância")
    _erro(client.post("/api/folha/exposicoes", json={**base, "agentes": [
        {"codigo": "02.01.001", "descricao": "Ruído", "avaliacao": "QUANTITATIVA", "intensidade": 88, "limite": 85,
         "unidade": "dB(A)", "epi": "Protetor auricular"}]}), "CA")
    e = _ok(client.post("/api/folha/exposicoes", json={**base, "agentes": [
        {"codigo": "02.01.001", "descricao": "Ruído", "avaliacao": "QUANTITATIVA", "intensidade": 88, "limite": 85,
         "unidade": "dB(A)", "epi": "Protetor auricular", "ca_epi": "5745"}]}), 201)
    e = _ok(client.post(f"/api/folha/exposicoes/{e['id']}/ativar", json={"versao": e["versao"]}))
    assert e["status"] == "VIGENTE" and e["evento_id"]
    _erro(client.post("/api/folha/exposicoes", json={**base, "agentes": [
        {"codigo": "09.01.001", "descricao": "Ausência de agente nocivo"}]}), "vigente neste setor")
    e = _ok(client.post(f"/api/folha/exposicoes/{e['id']}/encerrar", json={"fim": str(HOJE), "versao": e["versao"]}))
    assert e["status"] == "ENCERRADA" and e["evento_fim_id"] and e["evento_fim_id"] != e["evento_id"]
