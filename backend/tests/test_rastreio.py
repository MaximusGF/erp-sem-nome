"""claude-2 — Rastreio do pedido do cliente e pós-venda (11/12/2026).

Venda Bontempo (planejados, item da fábrica) liberada → pedido à fábrica → confirmação, nota da fábrica (DF-e com
xPed), status do integrador e da planilha, pacote do Promob → entrega, montagem, pesquisa. O cliente vê só o que é
dele, na empresa do portal; a equipe comunica a nova data; a reclamação com fotos vai para o setor certo."""
import base64
import io
import zipfile
from datetime import date, datetime, timedelta

from app.database import SessionLocal
from tests.test_formalizacao_compras import _fornecedor, _liberada
from tests.test_portais import _conta, _erro, _ok

HOJE = date.today()
R, P = "/api/rastreio", "/api/portal-cliente/rastreio"
JPG = base64.b64encode(b"\xff\xd8\xff\xe0" + b"\x00" * 200).decode()


def _venda(client):
    f_id = _liberada(client)
    f = client.get(f"/api/comercial/formalizacoes/{f_id}").json()["formalizacao"]
    return f_id, f


def _pedido_erp(client, f_id, previsao=None):
    cond = next(c["id"] for c in client.get("/api/cadastros/condicoes-pagamento").json() if c["codigo"] == "003")
    r = client.post(f"/api/comercial/formalizacoes/{f_id}/pedido-fornecedor", json={
        "item": 1, "quantidade": 1, "fornecedor_id": _fornecedor(client), "condicao_pagamento_id": cond,
        "previsao": str(previsao or HOJE + timedelta(days=40))})
    assert r.status_code == 200, r.text
    return client.get(f"/api/compras/ordens/{r.json()['ordem_compra_id']}").json()


def _portal(client, cliente_id, email="rastreio@cliente.com.br"):
    return _conta(client, "CLIENTE", cliente_id, email)[1]


def _etapa(d, codigo):
    return next(e for e in d["etapas"] if e["codigo"] == codigo)


def test_cliente_acompanha_do_pedido_a_fabrica_ate_chegar(client):
    f_id, f = _venda(client)
    h = _portal(client, f["cliente_id"])
    # antes do pedido à fábrica: compra confirmada, data prometida pelo prazo da Bontempo (120 dias corridos)
    d = _ok(client.get(f"{P}/pedidos/{f_id}", headers=h))
    assert _etapa(d, "VENDA")["situacao"] == "CONCLUIDA" and d["etapa_atual"] == "VENDA" and d["proxima_etapa"] == "PEDIDO_FABRICA"
    assert d["data_prometida"] == str(HOJE + timedelta(days=120))  # assinada hoje
    assert "margem_percentual" not in str(d) and "custo" not in str(d) and "comissao" not in str(d)

    oc = _pedido_erp(client, f_id)
    # a fábrica confirma no Compras → em produção
    _ok(client.post(f"/api/compras/ordens/{oc['id']}/confirmar", json={"confirmada": True,
                                                                       "data_prometida": str(HOJE + timedelta(days=45))}))
    d = _ok(client.get(f"{P}/pedidos/{f_id}", headers=h))
    assert _etapa(d, "PEDIDO_FABRICA")["situacao"] == "CONCLUIDA" and _etapa(d, "EM_PRODUCAO")["situacao"] == "CONCLUIDA"
    assert d["etapa_atual"] == "EM_PRODUCAO" and d["proxima_etapa"] == "FATURADO" and d["itens"][0]["previsao_chegada"] == str(HOJE + timedelta(days=45))
    avisos = _ok(client.get(f"{P}/avisos", headers=h))
    assert avisos and avisos[0]["tipo"] == "ETAPA" and avisos[0]["etapa"] == "EM_PRODUCAO"

    # a NF-e da fábrica chega pela distribuição DF-e com o nº do pedido (xPed): faturado, sem ninguém digitar
    from app.modules.cadastros.models import Parceiro
    from app.modules.fiscal.models import DocumentoRecebido
    with SessionLocal() as db:
        forn = db.get(Parceiro, oc["fornecedor_id"])
        xml = (f'<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe><infNFe><det nItem="1"><prod>'
               f'<xPed>{oc["numero"]}</xPed></prod></det></infNFe></NFe></nfeProc>')
        db.add(DocumentoRecebido(filial_id=oc["filial_id"], chave="1" * 44, origem="DFE", cnpj_emitente=forn.cpf_cnpj,
                                 nome_emitente=forn.nome, data_emissao=HOJE, xml=xml))
        db.commit()
    d = _ok(client.get(f"{P}/pedidos/{f_id}", headers=h))
    assert _etapa(d, "FATURADO")["situacao"] == "CONCLUIDA" and d["etapa_atual"] == "FATURADO" and d["proxima_etapa"] == "EMBARCADO"

    # o integrador (Focco/Linx/fábrica) manda "embarcado" pela API com o token da empresa
    token = _ok(client.post(f"{R}/config/token"), 201)["token"]
    assert client.post(f"{R}/integracao/status", json=[{"pedido": str(oc["numero"]), "situacao": "Embarcado"}]).status_code == 401
    r = _ok(client.post(f"{R}/integracao/status", headers={"X-Token-Rastreio": token},
                        json=[{"pedido": str(oc["numero"]), "situacao": "Em trânsito", "sistema": "FOCCO"},
                              {"pedido": "999999", "situacao": "faturado"}, {"pedido": "1", "situacao": "xyz"}]))
    assert r["recebidos"] == 2 and r["sem_venda"] == ["999999"] and r["erros"][0]["indice"] == 2
    d = _ok(client.get(f"{P}/pedidos/{f_id}", headers=h))
    assert _etapa(d, "EMBARCADO")["situacao"] == "CONCLUIDA" and d["etapa_atual"] == "EMBARCADO" and d["proxima_etapa"] == "CHEGOU"

    # outro cliente não vê a venda; a lista do dono tem a venda com o progresso
    outro = next(x["id"] for x in client.get("/api/cadastros/parceiros?eh_cliente=true").json() if x["id"] != f["cliente_id"])
    h2 = _portal(client, outro, "outro.rastreio@cliente.com.br")
    assert client.get(f"{P}/pedidos/{f_id}", headers=h2).status_code == 404
    assert _ok(client.get(f"{P}/pedidos", headers=h2)) == []
    lista = _ok(client.get(f"{P}/pedidos", headers=h))
    assert lista[0]["id"] == f_id and lista[0]["proxima_etapa"] == "CHEGOU" and 0 < lista[0]["progresso"] < 100


def test_atraso_avisa_o_vendedor_e_a_nova_data_pede_ciencia_do_cliente(client):
    f_id, f = _venda(client)
    h = _portal(client, f["cliente_id"], "prazo.rastreio@cliente.com.br")
    oc = _pedido_erp(client, f_id)
    prometida = date.fromisoformat(_ok(client.get(f"{P}/pedidos/{f_id}", headers=h))["data_prometida"])
    # a planilha da fábrica traz previsão depois da data prometida
    csv = f"pedido;situação;previsão\n{oc['numero']};Em produção;{(prometida + timedelta(days=20)):%d/%m/%Y}\n"
    r = _ok(client.post(f"{R}/status/planilha", files={"arquivo": ("status.csv", csv.encode(), "text/csv")}))
    assert r["importados"] == 1 and r["ignorados"] == []
    v = _ok(client.get(f"{R}/vendas/{f_id}"))
    assert v["atrasado"] and v["previsao_chegada"] == str(prometida + timedelta(days=20))
    assert any(s["sistema"] is None and s["fonte"] == "PLANILHA" for s in v["status_externos"])
    assert any(x["id"] == f_id for x in _ok(client.get(f"{R}/vendas?so_atrasadas=true")))
    # a data do cliente não muda sozinha: a equipe comunica
    assert _ok(client.get(f"{P}/pedidos/{f_id}", headers=h))["data_prometida"] == str(prometida)
    _erro(client.post(f"{R}/vendas/{f_id}/comunicar-prazo", json={"data": str(prometida), "motivo": "Atraso no embarque"}),
          "igual")
    nova = prometida + timedelta(days=21)
    a = _ok(client.post(f"{R}/vendas/{f_id}/comunicar-prazo", json={"data": str(nova), "motivo": "A fábrica atrasou a produção"}),
            201)
    d = _ok(client.get(f"{P}/pedidos/{f_id}", headers=h))
    assert d["data_prometida"] == str(nova) and d["prazo_aviso_pendente"] == a["id"]
    _erro(client.post(f"{P}/avisos/{a['id']}/ciencia", headers=h, json={"decisao": "DISCORDO"}), "motivo")
    r = _ok(client.post(f"{P}/avisos/{a['id']}/ciencia", headers=h, json={"decisao": "CONCORDO"}))
    assert r["ciencia"] == "CONCORDOU"
    _erro(client.post(f"{P}/avisos/{a['id']}/ciencia", headers=h, json={"decisao": "CIENTE"}), "já tem resposta")


def test_reclamacao_com_fotos_vai_para_o_setor_com_garantia_e_reclamacao_a_fabrica(client):
    f_id, f = _venda(client)
    h = _portal(client, f["cliente_id"], "reclama@cliente.com.br")
    _pedido_erp(client, f_id)
    url = f"{P}/pedidos/{f_id}/reclamacoes"
    _erro(client.post(url, headers=h, json={"item": 1, "motivo": "AVARIA_TRANSPORTE", "descricao": "Porta chegou riscada"}),
          "foto")
    _erro(client.post(url, headers=h, json={"item": 1, "motivo": "AVARIA_TRANSPORTE", "descricao": "Porta chegou riscada",
                                            "fotos": [{"nome": "x.jpg", "conteudo": base64.b64encode(b"<html>").decode()}]}),
          "JPG")
    c = _ok(client.post(url, headers=h, json={"item": 1, "motivo": "AVARIA_TRANSPORTE", "descricao": "Porta chegou riscada",
                                              "fotos": [{"nome": "porta.jpg", "conteudo": JPG}]}), 201)
    assert c["setor"] == "Logística" and c["prazo_resolucao"]
    fila = _ok(client.get(f"{R}/posvenda?setor=LOGISTICA"))
    pv = next(x for x in fila["chamados"] if x["chamado_id"] == c["chamado_id"])
    assert pv["motivo"] == "AVARIA_TRANSPORTE" and pv["item"] == 1 and len(pv["fotos"]) == 1 and pv["venda"] == f["numero"]
    # foto: a equipe e o dono veem; outro cliente não
    assert client.get(f"{R}/fotos/{pv['fotos'][0]}").content.startswith(b"\xff\xd8\xff")
    assert client.get(f"{P}/fotos/{pv['fotos'][0]}", headers=h).status_code == 200
    outro = next(x["id"] for x in client.get("/api/cadastros/parceiros?eh_cliente=true").json() if x["id"] != f["cliente_id"])
    assert client.get(f"{P}/fotos/{pv['fotos'][0]}", headers=_portal(client, outro, "x.foto@cliente.com.br")).status_code == 404
    # a venda recebe a pendência do setor
    pend = client.get(f"/api/comercial/formalizacoes/{f_id}").json()["pendencias"]
    assert any(p["setor"] == "LOGISTICA" and p["tipo"].startswith("RECLAMACAO_") for p in pend)
    # encaminha para o pós-venda e abre a reclamação com a fábrica (fornecedor e pedido saem da venda)
    pv = _ok(client.post(f"{R}/posvenda/{pv['id']}/encaminhar", json={"setor": "POS_VENDA", "motivo": "É defeito do painel"}))
    assert pv["setor"] == "POS_VENDA"
    rf = _ok(client.post(f"{R}/posvenda/{pv['id']}/fabrica", json={"descricao": "Painel com defeito de pintura na porta"}), 201)
    assert rf["fornecedor_id"] == _fornecedor(client) and rf["pedido_fabrica"] and rf["situacao"] == "ABERTA"
    _erro(client.put(f"{R}/posvenda/fabrica/{rf['id']}", json={"situacao": "RESPONDIDA"}), "resposta")
    rf = _ok(client.put(f"{R}/posvenda/fabrica/{rf['id']}", json={"situacao": "RESPONDIDA", "protocolo_fabrica": "BT-1",
                                                                  "resposta": "Troca do painel em 20 dias"}))
    assert rf["protocolo_fabrica"] == "BT-1"
    # o cliente vê o chamado com o encaminhamento, mas não as anotações internas da equipe
    ch = _ok(client.get(f"/api/portal-cliente/chamados/{c['chamado_id']}", headers=h))
    textos = [e["resumo"] for e in ch["eventos"]]
    assert any("pós-venda" in t for t in textos) and any("fábrica" in t for t in textos)
    _ok(client.post(f"/api/servicos/chamados/{c['chamado_id']}/eventos", json={"tipo": "INTERACAO", "resumo": "Cliente difícil, cuidado"}), 201)
    _ok(client.post(f"/api/servicos/chamados/{c['chamado_id']}/eventos", json={"tipo": "RESPOSTA", "resumo": "Vamos trocar o painel"}), 201)
    textos = [e["resumo"] for e in _ok(client.get(f"/api/portal-cliente/chamados/{c['chamado_id']}", headers=h))["eventos"]]
    assert "Vamos trocar o painel" in textos and "Cliente difícil, cuidado" not in textos


def test_entrega_montagem_e_pesquisa_que_vira_chamado(client):
    f_id, f = _venda(client)
    h = _portal(client, f["cliente_id"], "pesquisa@cliente.com.br")
    _pedido_erp(client, f_id)
    e = _ok(client.post(f"/api/comercial/formalizacoes/{f_id}/agendamentos",
                        json={"tipo": "ENTREGA", "data_prevista": str(HOJE + timedelta(days=3)), "janela": "manhã"}), 201)
    d = _ok(client.get(f"{P}/pedidos/{f_id}", headers=h))
    assert _etapa(d, "ENTREGA_AGENDADA")["situacao"] == "CONCLUIDA" and d["agenda"][0]["id"] == e["execucao_id"]
    # o cliente confirma quem recebe; e diz quando prefere a montagem (vira pendência da montagem)
    _erro(client.post(f"{P}/pedidos/{f_id}/agenda", headers=h, json={"acao": "CONFIRMA", "execucao_id": e["execucao_id"]}), "quem")
    _ok(client.post(f"{P}/pedidos/{f_id}/agenda", headers=h, json={"acao": "CONFIRMA", "execucao_id": e["execucao_id"],
                                                                    "quem_recebe": "Zelador Carlos"}), 201)
    _ok(client.post(f"{P}/pedidos/{f_id}/agenda", headers=h, json={"acao": "PREFERE", "tipo": "MONTAGEM",
                                                                    "data": str(HOJE + timedelta(days=10)), "periodo": "TARDE"}), 201)
    assert any(p["tipo"] == "PREFERENCIA_MONTAGEM" for p in client.get(f"/api/comercial/formalizacoes/{f_id}").json()["pendencias"])
    _ok(client.post(f"/api/comercial/execucoes/{e['execucao_id']}/executar", json={"itens": [{"item": 1, "quantidade_entregue": 1,
                                                                                     "quantidade_aceita": 1}]}))
    m = _ok(client.post(f"/api/comercial/formalizacoes/{f_id}/agendamentos",
                        json={"tipo": "MONTAGEM", "data_prevista": str(HOJE + timedelta(days=10))}), 201)
    from app.modules.formalizacao.models import Execucao
    with SessionLocal() as db:  # montagem registrada (a execução da montagem não muda quantidade entregue)
        x = db.get(Execucao, m["execucao_id"])
        x.situacao, x.data_execucao = "EXECUTADA", HOJE
        db.commit()
    d = _ok(client.get(f"{P}/pedidos/{f_id}", headers=h))
    assert _etapa(d, "ENTREGUE")["situacao"] == "CONCLUIDA" and _etapa(d, "MONTADO")["situacao"] == "CONCLUIDA"
    assert d["pesquisa_pendente"]["momento"] == "MONTAGEM"
    pid = d["pesquisa_pendente"]["id"]
    _erro(client.post(f"{P}/pesquisas/{pid}", headers=h, json={"nota": 4}), "conte")
    r = _ok(client.post(f"{P}/pesquisas/{pid}", headers=h, json={"nota": 4, "comentario": "Montador atrasou duas horas"}))
    assert r["chamado_id"]
    nps = _ok(client.get(f"{R}/pesquisas"))
    assert nps["nps"] == -100 and nps["respondidas"] == 1


def test_loja_desligada_promob_e_proposta(client):
    f_id, f = _venda(client)
    h = _portal(client, f["cliente_id"], "loja@cliente.com.br")
    cfg = _ok(client.get(f"{R}/config"))
    assert cfg["loja_ativa"] is True and any(p["padrao_dias"] == 120 for p in cfg["prazos"])
    _ok(client.put(f"{R}/config", json={**{k: cfg[k] for k in ("aviso_email", "aviso_whatsapp", "pesquisa_ativa")},
                                         "loja_ativa": False, "telefone_whatsapp_loja": "(92) 99999-0000"}))
    assert _ok(client.get(f"{P}/config", headers=h))["loja_ativa"] is False
    _erro(client.get("/api/portal-cliente/catalogo", headers=h), "loja virtual")
    _erro(client.get("/api/portal-cliente/carrinho", headers=h), "loja virtual")
    # pacote do Promob: liga o pedido à fábrica à venda; a planilha da fábrica passa a mover o rastreio
    listagem = ('<LISTING VERSION="5.60" ORDERNUMBER="AV-7781" TOTALPRICE="1.234,50"><ITEMS>'
                '<ITEM DESCRIPTION="Armario" REFERENCE="9100" QUANTITY="1" UNIT="un" AMBIENTE="Projeto - COZINHA" '
                'ORDERPRICE="110,00" BUDGETPRICE="429,30"/></ITEMS></LISTING>')
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("cozinha.xml", listagem)
    x = _ok(client.post(f"{R}/vendas/{f_id}/promob", files={"arquivo": ("cozinha.pct", b.getvalue(), "application/zip")}), 201)
    assert x["numero_pedido"] == "AV-7781" and x["ambiente"] == "COZINHA" and x["modulos"] == 1
    _erro(client.post(f"{R}/vendas/{f_id}/promob", files={"arquivo": ("cozinha.pct", b.getvalue(), "application/zip")}), "já foi")
    hostil = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "a">]><LISTING><ITEMS><ITEM DESCRIPTION="&a;"/></ITEMS></LISTING>'
    _erro(client.post(f"{R}/vendas/{f_id}/promob", files={"arquivo": ("x.xml", hostil, "text/xml")}), "não permitidas")
    _ok(client.post(f"{R}/status", json={"pedido": "AV-7781", "situacao": "Faturado"}), 201)
    d = _ok(client.get(f"{P}/pedidos/{f_id}", headers=h))
    assert _etapa(d, "FATURADO")["situacao"] == "CONCLUIDA" and d["whatsapp_loja"] == "92999990000"
    # o aviso da etapa espera o WhatsApp da equipe (o cliente do teste não tem telefone: nada a enviar)
    assert isinstance(_ok(client.get(f"{R}/whatsapp")), list)
    # proposta: só se aprova na fase de assinatura
    _erro(client.post(f"{P}/pedidos/{f_id}/aprovar-proposta", headers=h), "assinada")


def test_entrega_marcada_nao_prova_chegada_e_previsao_mais_recente_vale(client):
    """Erros vistos no navegador (14/12): agendar a entrega deduzia "chegou em Manaus"; a previsão era a mais distante."""
    f_id, f = _venda(client)
    h = _portal(client, f["cliente_id"], "agenda.cedo@cliente.com.br")
    oc = _pedido_erp(client, f_id, previsao=HOJE + timedelta(days=40))
    _ok(client.post(f"{R}/status", json={"pedido": str(oc["numero"]), "situacao": "Embarcado", "previsao": str(HOJE + timedelta(days=10))}), 201)
    _ok(client.post(f"/api/comercial/formalizacoes/{f_id}/agendamentos",
                    json={"tipo": "ENTREGA", "data_prevista": str(HOJE + timedelta(days=12)), "janela": "manhã"}), 201)
    d = _ok(client.get(f"{P}/pedidos/{f_id}", headers=h))
    assert _etapa(d, "CHEGOU")["situacao"] == "ATUAL" and _etapa(d, "ENTREGA_AGENDADA")["situacao"] == "CONCLUIDA"
    assert d["etapa_atual"] == "EMBARCADO" and d["proxima_etapa"] == "CHEGOU"
    assert d["itens"][0]["previsao_chegada"] == str(HOJE + timedelta(days=10))  # o aviso mais novo, não a OC de 40 dias
    aviso = next(a for a in d["avisos"] if a["etapa"] == "ENTREGA_AGENDADA")
    assert aviso["titulo"] == "Atualização do seu pedido: Entrega agendada"
    assert aviso["mensagem"] == f"A entrega está marcada para {HOJE + timedelta(days=12):%d/%m/%Y} (manhã)."


def test_proposta_nao_assinada_nao_aparece_como_compra_confirmada(client):
    from tests.test_formalizacao import _formalizacao
    f = _formalizacao(client)["formalizacao"]
    for passo, corpo in (("enviar", None), ("conferir", {"documentacao_ok": True}), ("aprovar-comercial", {}),
                         ("aprovar-financeira", {"entrada_confirmada": True})):
        client.post(f"/api/comercial/formalizacoes/{f['id']}/{passo}", json=corpo)
    h = _portal(client, f["cliente_id"], "proposta.nova@cliente.com.br")
    d = _ok(client.get(f"{P}/pedidos/{f['id']}", headers=h))
    assert d["situacao"] == "Aguardando sua assinatura" and d["etapa_atual"] is None
    assert d["etapa_atual_nome"] == "Aguardando sua assinatura" and _etapa(d, "VENDA")["situacao"] == "ATUAL"
    assert "assinatura do contrato" in _etapa(d, "VENDA")["explicacao"] and d["pode_reclamar"] is False
    assert d["proposta"]["pode_aprovar"] is True and _ok(client.get(f"{P}/pedidos", headers=h))[0]["dossie_id"]


def test_cliente_assina_o_contrato_pelo_portal(client):
    f_id, f = _venda(client)
    h = _portal(client, f["cliente_id"], "assina@cliente.com.br")
    nome_cliente = _ok(client.get("/api/portal-cliente/auth/me", headers=h))["conta"]["nome"]
    # o contrato vai para Documentos e o envelope tem o cliente como signatário externo (como a equipe já faz)
    from tests.test_documentos_gestao import _doc, _upload
    pdf = b"%PDF-1.4 contrato de teste"
    doc = _doc(client, titulo="Contrato Bontempo", reter=365)
    _upload(client, doc, pdf, nome="contrato.pdf")
    env = _ok(client.post("/api/documentos/assinaturas", json={
        "documento_id": doc["id"], "titulo": "Contrato da cozinha", "prazo": str(HOJE + timedelta(days=10)),
        "fluxo": "PARALELO", "metodo_verificacao": "LOGIN",
        "signatarios": [{"nome": nome_cliente, "email": "assina@cliente.com.br", "canal": "LINK"}]}), 201)
    _ok(client.post(f"/api/documentos/assinaturas/{env['id']}/enviar"))
    _ok(client.post(f"{R}/vendas/{f_id}/contrato", json={"envelope_id": env["id"]}), 201)
    c = _ok(client.get(f"{P}/pedidos/{f_id}", headers=h))["contrato_assinatura"]
    assert c["pode_assinar"] and c["estado"] == "EM_ASSINATURA"
    assert client.get(f"{P}/pedidos/{f_id}/contrato", headers=h).content == pdf
    _erro(client.post(f"{P}/pedidos/{f_id}/contrato/assinar", headers=h, json={"nome": "Outra Pessoa", "aceite": True}), "nome")
    _erro(client.post(f"{P}/pedidos/{f_id}/contrato/assinar", headers=h, json={"nome": nome_cliente}), "Confirme")
    c = _ok(client.post(f"{P}/pedidos/{f_id}/contrato/assinar", headers=h, json={"nome": nome_cliente, "aceite": True}))
    assert c["estado"] == "CONCLUIDO" and c["codigo_verificacao"] and c["minha_situacao"] == "ASSINADO"
    v = _ok(client.get(f"{R}/vendas/{f_id}"))
    assert v["contratos_portal"][0]["signatarios"][0]["metodo"] == "PORTAL"
    pend = client.get(f"/api/comercial/formalizacoes/{f_id}").json()["pendencias"]
    assert any(p["tipo"] == "CONTRATO_ASSINADO_PORTAL" for p in pend)
