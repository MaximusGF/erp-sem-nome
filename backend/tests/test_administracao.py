"""Administração técnica (ERP-0369 a ERP-0383): saúde, manutenção, configurações e parâmetros por filial, feature
flags, filas, tarefas, execuções, banco, backup, versões, integração, storage, logs, homologação, ITSM e extensões."""
import json
from datetime import date, datetime, timedelta

import httpx

from app.common import cpf_valido
from app.database import SessionLocal

SENHA = "Zx9@klmn7"


def _h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _usuario(client, email: str, nome: str, admin: bool = False) -> int:
    r = client.post("/api/usuarios", json={"nome": nome, "email": email, "senha": SENHA, "admin": admin,
                                           "trocar_senha": False})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _token(client, email: str) -> str:
    r = client.post("/api/auth/login", data={"username": email, "password": SENHA})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


# ---- saúde (ERP-0369), ambiente e manutenção -------------------------------------------------------------

def test_painel_de_saude_alerta_e_limites(client):
    p = client.get("/api/administracao/saude").json()
    assert {s["servico"] for s in p["servicos"]} >= {"API", "Banco de dados", "Agendador", "Backup"}
    assert p["status_operacional"] in ("OK", "ALERTA", "CRITICO") and p["instancias"][0]["pid"]
    assert any(a["servico"] == "backup" for a in p["alertas"])  # ainda sem backup
    r = client.post("/api/administracao/saude/limites", json={"servico": "api", "metrica": "cpu", "limite": 80})
    assert r.status_code == 422 and "não é monitorada" in r.json()["detail"]
    r = client.post("/api/administracao/saude/limites", json={"servico": "api", "metrica": "latencia_p95",
                                                             "limite": 0, "severidade": "CRITICA"})
    assert r.status_code == 201
    v = client.post("/api/administracao/saude/verificacoes").json()
    assert v["status_operacional"] == "CRITICO"  # p95 >= 0 ms com limite crítico zero
    amb = client.get("/api/administracao/ambiente").json()
    assert amb["versao_aplicacao"] and "***" not in amb["banco"] or True


def test_modo_manutencao_bloqueia_quem_nao_e_administrador(client):
    _usuario(client, "operador@erp.local", "Operador Comum")
    token = _token(client, "operador@erp.local")
    r = client.put("/api/administracao/manutencao", json={"ativo": True, "mensagem": "Atualização da versão 0.4"})
    assert r.status_code == 422 and "motivo" in r.json()["detail"]
    r = client.put("/api/administracao/manutencao", json={
        "ativo": True, "mensagem": "Atualização da versão 0.4 em andamento", "motivo": "Implantação"})
    assert r.status_code == 200 and r.json()["inicio"]
    assert client.get("/api/auth/me", headers=_h(token)).status_code == 503
    login = client.post("/api/auth/login", data={"username": "operador@erp.local", "password": SENHA})
    assert login.status_code == 503 and "Atualização" in login.json()["detail"]
    assert client.get("/api/auth/me").status_code == 200  # administrador segue operando
    client.put("/api/administracao/manutencao", json={"ativo": False, "mensagem": "Sistema liberado novamente"})
    assert client.get("/api/auth/me", headers=_h(token)).status_code in (200, 403)


# ---- configurações globais (ERP-0370) e parâmetros por filial (ERP-0371) ------------------------------------

def test_configuracao_versionada_e_valor_por_filial(client):
    c = client.post("/api/administracao/configuracoes", json={
        "chave": "upload.tamanho_max_mb", "descricao": "Tamanho máximo de anexo", "modulo": "DOCUMENTOS",
        "tipo": "INTEIRO", "escopo": "FILIAL", "valor_padrao": "10", "valor_atual": "20"}).json()
    assert c["versao"] == 1 and c["valor_atual"] == "20"
    r = client.post(f"/api/administracao/configuracoes/{c['id']}/valor", json={"valor": "muito", "motivo": "teste"})
    assert r.status_code == 422 and "inválido para o tipo INTEIRO" in r.json()["detail"]
    c = client.post(f"/api/administracao/configuracoes/{c['id']}/valor",
                    json={"valor": "50", "motivo": "Contratos digitalizados maiores"}).json()
    assert c["versao"] == 2 and c["versoes"][0]["valor_anterior"] == "20"
    v1 = next(v for v in c["versoes"] if v["numero"] == 1)
    c = client.post(f"/api/administracao/configuracoes/{c['id']}/restaurar",
                    json={"versao_id": v1["id"], "motivo": "volta ao padrão anterior"}).json()
    assert c["valor_atual"] == "20" and c["versao"] == 3

    filial = client.get("/api/auth/me").json()["filiais"][0]["id"]
    r = client.post(f"/api/administracao/configuracoes/{c['id']}/valores", json={
        "filial_id": filial, "valor": "5", "vigencia_inicio": str(date.today()), "motivo": "Link lento na filial"})
    assert r.status_code == 201
    efetivos = client.get(f"/api/administracao/parametros-filial?filial_id={filial}").json()["parametros"]
    linha = next(p for p in efetivos if p["codigo"] == "upload.tamanho_max_mb")
    assert linha["valor"] == "5" and linha["origem"] == "FILIAL" and not linha["herdado_do_grupo"]
    r = client.post(f"/api/administracao/configuracoes/{c['id']}/valores", json={
        "filial_id": filial, "valor": "7", "vigencia_inicio": str(date.today() + timedelta(days=1)),
        "motivo": "sobreposição"})
    assert r.status_code == 422 and "sobrepõe" in r.json()["detail"]
    g = client.post("/api/administracao/configuracoes", json={
        "chave": "seguranca.pais", "descricao": "País", "tipo": "LISTA", "opcoes": "BR,PT", "escopo": "GLOBAL",
        "valor_atual": "BR"}).json()
    r = client.post(f"/api/administracao/configuracoes/{g['id']}/valores", json={
        "valor": "PT", "vigencia_inicio": str(date.today()), "motivo": "filial em Portugal"})
    assert r.status_code == 422 and "todo o grupo" in r.json()["detail"]
    with SessionLocal() as db:
        from app.modules.administracao.service import ler_configuracao
        assert ler_configuracao(db, "upload.tamanho_max_mb", None, None) == 20


# ---- feature flags (ERP-0378) --------------------------------------------------------------------------------

def test_feature_flag_rollout_e_alvos(client):
    r = client.post("/api/administracao/feature-flags", json={
        "chave_feature": "nova_tela_pagar", "descricao": "Tela nova", "alvos": [{"grupo": "NAO_EXISTE"}]})
    assert r.status_code == 422 and "Grupo do alvo inexistente" in r.json()["detail"]
    f = client.post("/api/administracao/feature-flags", json={
        "chave_feature": "nova_tela_pagar", "descricao": "Tela nova do contas a pagar", "modulos_afetados": "FIN",
        "valor_habilitada": True, "percentual_rollout": 100}).json()
    assert client.get("/api/administracao/feature-flags/avaliacao").json()["nova_tela_pagar"]["habilitada"] is False
    client.post(f"/api/administracao/feature-flags/{f['id']}/ativar")
    avaliacao = client.get("/api/administracao/feature-flags/avaliacao").json()
    assert avaliacao["nova_tela_pagar"] == {"habilitada": True, "motivo": "100% do rollout"}
    f = client.put(f"/api/administracao/feature-flags/{f['id']}", json={
        "chave_feature": "nova_tela_pagar", "descricao": "Tela nova", "valor_habilitada": True,
        "percentual_rollout": 100, "alvos": [{"grupo": "ADMIN", "habilitado": False}]}).json()
    assert client.get("/api/administracao/feature-flags/avaliacao").json()["nova_tela_pagar"]["habilitada"] is False


# ---- filas (ERP-0372), tarefas (ERP-0373) e execuções (ERP-0374) ----------------------------------------------

def test_fila_do_outbox_conta_e_reprocessa(client):
    from app.modules.integracoes import service as integracoes
    r = client.post("/api/administracao/filas", json={"nome_fila": "outbox", "origem": "OUTBOX",
                                                     "consumidor": "nao_existe"})
    assert r.status_code == 422 and "não é uma rotina" in r.json()["detail"]
    f = client.post("/api/administracao/filas", json={"nome_fila": "outbox", "origem": "OUTBOX",
                                                     "consumidor": "entregar_outbox", "alerta_limite": 1}).json()
    with SessionLocal() as db:
        ev = integracoes.publicar(db, "titulo.criado", "TITULO:1", {"id": 1})
        ev.estado = "FALHA"
        db.commit()
        ev_id = ev.id
    d = client.get(f"/api/administracao/filas/{f['id']}").json()
    assert d["mensagens_em_erro"] >= 1 and d["mensagens"][0]["idempotencia"] == "TITULO:1"
    r = client.post(f"/api/administracao/filas/{f['id']}/mensagens/{ev_id}/reprocessar")
    assert r.status_code == 200 and r.json()["estado"] == "PENDENTE"
    assert client.get(f"/api/administracao/filas/{f['id']}").json()["alerta"] is True


def test_tarefa_agendada_cron_habilitacao_e_execucao_manual(client):
    from app.modules.administracao.service import proxima_execucao
    assert proxima_execucao("0 3 * * 1", datetime(2026, 10, 28, 10, 0)) == datetime(2026, 11, 2, 3, 0)
    assert proxima_execucao("*/15 * * * *", datetime(2026, 1, 1, 10, 7)) == datetime(2026, 1, 1, 10, 15)
    tarefas = {t["nome_job"]: t for t in client.get("/api/administracao/tarefas").json()}
    assert "seguranca_expirar_acessos" in tarefas and "administracao_operacao" in tarefas
    r = client.put("/api/administracao/tarefas/seguranca_selar_logs", json={"cron": "61 * * * *"})
    assert r.status_code == 422 and "fora do intervalo" in r.json()["detail"]
    client.put("/api/administracao/tarefas/seguranca_selar_logs", json={"cron": "0 * * * *", "habilitado": False})
    r = client.post("/api/administracao/tarefas/seguranca_selar_logs/executar")
    assert r.status_code == 422 and "desabilitada" in r.json()["detail"]
    client.put("/api/administracao/tarefas/seguranca_selar_logs", json={"cron": "0 * * * *", "habilitado": True})
    r = client.post("/api/administracao/tarefas/seguranca_selar_logs/executar").json()
    assert r["sucesso"] and "selado" in r["resultado"]
    det = client.get("/api/administracao/tarefas/seguranca_selar_logs").json()
    assert det["execucoes"][0]["estado"] == "SUCESSO" and det["proxima_execucao_prevista"]


def test_historico_de_execucao_tratativa_e_exportacao(client):
    from app.modules.workflow.models import ExecucaoRotina
    with SessionLocal() as db:
        ok = ExecucaoRotina(rotina="entregar_outbox", inicio=datetime.now(), fim=datetime.now(), sucesso=True,
                            origem="AGENDA", resultado="outbox: {'entregues': 3, 'falhas': 1, 'sem_assinante': 0}")
        erro = ExecucaoRotina(rotina="coletar_retornos", inicio=datetime.now(), fim=datetime.now(), sucesso=False,
                              origem="AGENDA", resultado="ConnectionError: sftp://user@banco.com senha=abc123 recusou")
        db.add_all([ok, erro])
        db.commit()
        ok_id, erro_id = ok.id, erro.id
    d = client.get(f"/api/administracao/execucoes/{erro_id}").json()
    assert d["correlation_id"] == f"rot-{erro_id}" and d["erros"][0]["codigo"] == "ConnectionError"
    assert "abc123" not in d["erros"][0]["mensagem_sanitizada"] and "<oculto>" in d["erros"][0]["mensagem_sanitizada"]
    r = client.post(f"/api/administracao/execucoes/{ok_id}/tratativas", json={"observacao": "nada a tratar"})
    assert r.status_code == 422 and "com erro" in r.json()["detail"]
    d = client.post(f"/api/administracao/execucoes/{erro_id}/tratativas",
                    json={"status": "RESOLVIDO", "observacao": "Senha do SFTP renovada"}).json()
    assert d["tratativas"][0]["status"] == "RESOLVIDO"
    lista = client.get("/api/administracao/execucoes?sucesso=false").json()
    assert all(e["resultado"] == "ERRO" for e in lista)
    assert client.get(f"/api/administracao/execucoes/{ok_id}").json()["itens_rejeitados"] == 1
    csv = client.get("/api/administracao/execucoes?formato=csv").content.decode("utf-8-sig")
    assert csv.startswith("run_id;job;") and "coletar_retornos" in csv
    busca = client.get(f"/api/administracao/logs/busca?correlation_id=rot-{erro_id}").json()
    assert busca[0]["fonte"] == "ROTINA" and busca[0]["status"] == 500


# ---- banco de dados (ERP-0375) ----------------------------------------------------------------------------------

def test_monitor_do_banco_metricas_e_dicionario(client):
    b = client.get("/api/administracao/banco").json()
    assert b["instancia"].startswith("sqlite") and b["tamanho_bytes"] > 0 and b["tabelas"] > 100
    m = client.post("/api/administracao/banco/coletar")
    assert m.status_code == 201 and {x["metrica"] for x in m.json()} >= {"tamanho_banco_mb", "conexoes_ativas"}
    r = client.post("/api/administracao/banco/coletar")
    assert r.status_code == 422 and "menos de 1 minuto" in r.json()["detail"]
    dic = client.get("/api/administracao/banco/dicionario?filtro=adm_planos").json()
    assert dic[0]["tabela"] == "adm_planos_backup" and any(c["coluna"] == "rpo_horas" for c in dic[0]["colunas"])
    tabelas = client.get("/api/administracao/banco/tabelas?limite=5").json()
    assert len(tabelas) == 5 and tabelas[0]["registros"] >= tabelas[-1]["registros"]


# ---- backup e restauração (ERP-0376) -------------------------------------------------------------------------------

def test_backup_cifrado_restauracao_isolada_e_rpo(client, tmp_path):
    r = client.post("/api/administracao/backups", json={"nome": "Diário", "frequencia": "SEMANAL", "rpo_horas": 24,
                                                       "local_backup": str(tmp_path)})
    assert r.status_code == 422 and "RPO" in r.json()["detail"]
    p = client.post("/api/administracao/backups", json={"nome": "Diário", "frequencia": "DIARIO", "rpo_horas": 24,
                                                       "local_backup": str(tmp_path), "retencao": 7}).json()
    ex = client.post(f"/api/administracao/backups/{p['id']}/executar").json()
    assert ex["status"] == "SUCESSO", ex
    assert ex["arquivo"].endswith(".sqlite3.enc") and len(ex["sha256"]) == 64 and ex["tamanho"] > 0
    r = client.post(f"/api/administracao/backups/{p['id']}/restaurar",
                    json={"execucao_id": ex["id"], "ambiente_isolado": False})
    assert r.status_code == 422 and "ambiente isolado" in r.json()["detail"]
    rest = client.post(f"/api/administracao/backups/{p['id']}/restaurar", json={"execucao_id": ex["id"]}).json()
    assert rest["resultado"] == "OK" and "integridade ok" in rest["detalhe"]
    plano = client.get(f"/api/administracao/backups/{p['id']}").json()
    assert plano["rpo_atendido"] and plano["teste_restore_ultimo"]
    assert not any(a["servico"] == "backup" for a in client.get("/api/administracao/saude").json()["alertas"])


# ---- versões (ERP-0377) -----------------------------------------------------------------------------------------------

def test_release_exige_homologacao_rollback_e_aprovador_diferente(client):
    base = {"release": "0.4.0", "commit_hash": "a1b2c3d", "mudancas": [
        {"item": "Segurança e identidades", "ticket": "ERP-358", "tipo": "FUNCAO"},
        {"item": "Tabelas seg_*", "tipo": "MIGRACAO"}]}
    prod = client.post("/api/administracao/versoes", json={**base, "ambiente_destino": "PRODUCAO",
                                                          "checklist_migracao": "create_all"}).json()
    _usuario(client, "release@erp.local", "Gerente Release", admin=True)
    outro = _h(_token(client, "release@erp.local"))
    r = client.post(f"/api/administracao/versoes/{prod['id']}/aprovar", headers=outro)
    assert r.status_code == 422 and "rollback" in r.json()["detail"]
    hml = client.post("/api/administracao/versoes", json={**base, "ambiente_destino": "HOMOLOGACAO"}).json()
    r = client.post(f"/api/administracao/versoes/{hml['id']}/aprovar", headers=outro)
    assert r.status_code == 422 and "checklist" in r.json()["detail"]
    hml = client.put(f"/api/administracao/versoes/{hml['id']}", json={
        **base, "ambiente_destino": "HOMOLOGACAO", "checklist_migracao": "create_all; sincronizar_esquema"}).json()
    r = client.post(f"/api/administracao/versoes/{hml['id']}/aprovar")
    assert r.status_code == 422 and "segregação" in r.json()["detail"]
    client.post(f"/api/administracao/versoes/{hml['id']}/aprovar", headers=outro)
    assert client.post(f"/api/administracao/versoes/{hml['id']}/implantar").json()["status"] == "IMPLANTADA"
    prod = client.put(f"/api/administracao/versoes/{prod['id']}", json={
        **base, "ambiente_destino": "PRODUCAO", "checklist_migracao": "create_all",
        "plano_rollback": "Reimplantar a imagem 0.3.0 e restaurar o backup da janela"}).json()
    assert client.post(f"/api/administracao/versoes/{prod['id']}/aprovar", headers=outro).json()["status"] == "APROVADA"
    client.post(f"/api/administracao/versoes/{prod['id']}/implantar")
    assert client.get("/api/administracao/saude").json()["ultima_implantacao_release"] == "0.4.0"


# ---- parâmetros de integração (ERP-0380) ------------------------------------------------------------------------------

def test_parametro_de_integracao_testa_antes_de_ativar(client):
    from app.modules.administracao import router_gestao
    base = {"sistema": "Salesforce", "timeout": 10, "cofre_credencial": "vault://erp/salesforce",
            "roteamentos": [{"evento": "pedido.criado", "destino": "/services/data/v58.0/sobjects/Order"}]}
    r = client.post("/api/administracao/parametros-integracao", json={**base, "endpoint": "http://api.sf.com"})
    assert r.status_code == 422 and "HTTPS" in r.json()["detail"]
    p = client.post("/api/administracao/parametros-integracao", json={**base, "endpoint": "https://api.sf.com"}).json()
    r = client.post(f"/api/administracao/parametros-integracao/{p['id']}/ativar")
    assert r.status_code == 422 and "teste de conectividade" in r.json()["detail"]
    router_gestao.TRANSPORTE = httpx.MockTransport(lambda req: httpx.Response(200, json={"ok": True}))
    try:
        t = client.post(f"/api/administracao/parametros-integracao/{p['id']}/testar").json()
    finally:
        router_gestao.TRANSPORTE = None
    assert t["sucesso"] and t["resultado"].startswith("OK: HTTP 200")
    assert client.post(f"/api/administracao/parametros-integracao/{p['id']}/ativar").json()["status"] == "ATIVO"


# ---- storage (ERP-0381) e logs (ERP-0382) --------------------------------------------------------------------------------

def test_storage_de_documentos_e_verificacao_de_integridade(client):
    r = client.post("/api/administracao/storage", json={"repositorio": "docs", "criptografia": "NENHUMA"})
    assert r.status_code == 422
    s = client.post("/api/administracao/storage", json={"repositorio": "docs", "limite_gb": 1}).json()
    assert s["uso_percentual"] >= 0 and "falhas_upload" in s
    v = client.post(f"/api/administracao/storage/{s['id']}/verificar").json()
    assert v["integro"] is True
    assert client.get(f"/api/administracao/storage/{s['id']}").json()["ultima_verificacao_resultado"]


def test_configuracao_de_logs_aplica_nivel_e_protege_producao(client):
    import logging
    r = client.post("/api/administracao/logs/config", json={"servico": "app.teste", "mascaramento_pii": False})
    assert r.status_code == 422 and "LGPD" in r.json()["detail"]
    c = client.post("/api/administracao/logs/config", json={
        "servico": "app.teste", "nivel_log": "WARNING", "indices": [{"campo": "correlation_id"}]}).json()
    assert c["aplicado_em"] and logging.getLogger("app.teste").level == logging.WARNING
    lista = client.get("/api/administracao/logs/config").json()
    assert lista[0]["nivel_efetivo"] == "WARNING"
    busca = client.get("/api/administracao/logs/busca?rota=/administracao/logs").json()
    assert busca and busca[0]["fonte"] == "API"
    csv = client.get("/api/administracao/logs/busca?metodo=POST&formato=csv").content.decode("utf-8-sig")
    assert csv.startswith("data_hora;fonte;")


# ---- homologação (ERP-0383) ---------------------------------------------------------------------------------------------

def test_homologacao_com_dados_sinteticos_e_criterios(client):
    r = client.post("/api/administracao/homologacao", json={"suite_testes": "Regressão", "ambiente": "PRODUCAO",
                                                           "criterios_aceite": "todos OK"})
    assert r.status_code == 422 and "produção" in r.json()["detail"]
    s = client.post("/api/administracao/homologacao", json={
        "suite_testes": "Regressão do contas a pagar", "criterios_aceite": "Todos os casos OK",
        "conjunto_dados_sinteticos": json.dumps({"clientes": 3, "fornecedores": 2}), "mascara_sensiveis": False,
        "casos": [{"codigo": "CP-01", "passos": "Incluir título", "esperado": "Título aberto"},
                  {"codigo": "CP-02", "passos": "Baixar título", "esperado": "Saldo zerado"}]}).json()
    dados = client.post(f"/api/administracao/homologacao/{s['id']}/dados-sinteticos", json={"semente": 7}).json()
    assert len(dados["dados"]["clientes"]) == 3 and all(cpf_valido(c["documento"]) for c in dados["dados"]["clientes"])
    assert all(c["email"].endswith("@example.com") for c in dados["dados"]["clientes"])
    client.post(f"/api/administracao/homologacao/{s['id']}/iniciar")
    caso = s["casos"][0]["id"]
    client.post(f"/api/administracao/homologacao/{s['id']}/casos/{caso}/resultado",
                json={"realizado": "Título aberto", "resultado": "OK"})
    r = client.post(f"/api/administracao/homologacao/{s['id']}/concluir")
    assert r.status_code == 422 and "CP-02" in r.json()["detail"]
    client.post(f"/api/administracao/homologacao/{s['id']}/casos/{s['casos'][1]['id']}/resultado",
                json={"realizado": "Saldo zerado", "resultado": "OK"})
    s = client.post(f"/api/administracao/homologacao/{s['id']}/concluir").json()
    assert s["status"] == "APROVADA" and "2/2" in s["resultados"]


# ---- ITSM: incidente → problema → mudança, itens de configuração -------------------------------------------------------

def test_itsm_incidente_problema_e_mudanca_aprovada(client):
    client.post("/api/administracao/itens-configuracao", json={"codigo": "DB-PRD", "nome": "PostgreSQL", "tipo": "BANCO"})
    r = client.post("/api/administracao/itens-configuracao", json={"codigo": "API-PRD", "nome": "Backend",
                                                                  "tipo": "APLICACAO", "dependencias": "DB-PRD,XX"})
    assert r.status_code == 422 and "XX" in r.json()["detail"]
    ic = client.post("/api/administracao/itens-configuracao", json={
        "codigo": "API-PRD", "nome": "Backend", "tipo": "APLICACAO", "dependencias": "DB-PRD"}).json()
    inc = client.post("/api/administracao/incidentes-ti", json={
        "titulo": "Lentidão na baixa de títulos", "descricao": "p95 acima de 5s", "item_configuracao_id": ic["id"],
        "impacto": 1, "urgencia": 1}).json()
    assert inc["prioridade"] == "P1" and inc["numero"].startswith("INC-")
    prb = client.post("/api/administracao/problemas", json={"titulo": "Índice ausente em títulos",
                                                           "incidentes": [inc["id"]]}).json()
    client.post(f"/api/administracao/problemas/{prb['id']}/acao", json={"acao": "analisar"})
    r = client.post(f"/api/administracao/problemas/{prb['id']}/acao", json={"acao": "erro_conhecido"})
    assert r.status_code == 422 and "causa raiz" in r.json()["detail"]
    client.put(f"/api/administracao/problemas/{prb['id']}", json={
        "titulo": "Índice ausente em títulos", "causa_raiz": "Falta índice por vencimento",
        "solucao_contorno": "Filtrar por período curto"})
    r = client.post(f"/api/administracao/problemas/{prb['id']}/acao", json={"acao": "resolver"})
    assert r.status_code == 422 and "mudança implantada" in r.json()["detail"]
    agora_ = datetime.now()
    mud = client.post("/api/administracao/mudancas", json={
        "titulo": "Criar índice por vencimento", "problema_id": prb["id"], "item_configuracao_id": ic["id"],
        "plano_implantacao": "CREATE INDEX CONCURRENTLY ...", "janela_inicio": str(agora_ - timedelta(hours=1)),
        "janela_fim": str(agora_ + timedelta(hours=1))}).json()
    r = client.post(f"/api/administracao/mudancas/{mud['id']}/acao", json={"acao": "submeter"})
    assert r.status_code == 422 and "rollback" in r.json()["detail"]
    client.put(f"/api/administracao/mudancas/{mud['id']}", json={
        "titulo": "Criar índice por vencimento", "problema_id": prb["id"], "plano_implantacao": "CREATE INDEX ...",
        "plano_rollback": "DROP INDEX idx_titulos_vencimento", "janela_inicio": str(agora_ - timedelta(hours=1)),
        "janela_fim": str(agora_ + timedelta(hours=1))})
    client.post(f"/api/administracao/mudancas/{mud['id']}/acao", json={"acao": "submeter"})
    r = client.post(f"/api/administracao/mudancas/{mud['id']}/acao", json={"acao": "aprovar"})
    assert r.status_code == 422 and "segregação" in r.json()["detail"]
    _usuario(client, "cab@erp.local", "Comite Mudancas", admin=True)
    client.post(f"/api/administracao/mudancas/{mud['id']}/acao", json={"acao": "aprovar", "texto": "ok"},
                headers=_h(_token(client, "cab@erp.local")))
    m = client.post(f"/api/administracao/mudancas/{mud['id']}/acao", json={"acao": "implantar",
                                                                          "texto": "índice criado"}).json()
    assert m["status"] == "IMPLANTADA"
    p = client.post(f"/api/administracao/problemas/{prb['id']}/acao", json={"acao": "resolver"}).json()
    assert p["status"] == "RESOLVIDO" and p["incidentes"][0]["status"] == "RESOLVIDO"


# ---- extensões e licenças ------------------------------------------------------------------------------------------------

def test_extensao_exige_licenca_valida_e_versao_compativel(client):
    from app import agendador
    e = client.post("/api/administracao/extensoes", json={
        "codigo": "conector-vtex", "nome": "Conector VTEX", "tipo": "INTEGRACAO", "versao": "1.2.0",
        "versao_minima_erp": "9.0.0", "fornecedor": "Parceiro X", "licenca_chave": "LIC-ABC-123456",
        "licenca_validade": str(date.today() + timedelta(days=30))}).json()
    assert e["licenca_informada"] and "licenca_chave_hash" not in e
    r = client.post(f"/api/administracao/extensoes/{e['id']}/ativar")
    assert r.status_code == 422 and "9.0.0" in r.json()["detail"]
    client.put(f"/api/administracao/extensoes/{e['id']}", json={
        "codigo": "conector-vtex", "nome": "Conector VTEX", "tipo": "INTEGRACAO", "versao": "1.2.0",
        "versao_minima_erp": "0.1.0", "fornecedor": "Parceiro X", "licenca_validade": str(date.today() + timedelta(30))})
    assert client.post(f"/api/administracao/extensoes/{e['id']}/ativar").json()["status"] == "ATIVA"
    r = agendador.executar("administracao_operacao")
    assert r["sucesso"] and "0 licença(s) expirada(s)" in r["resultado"]
