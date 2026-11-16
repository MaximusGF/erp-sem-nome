"""Central de importações — entidades de migração (estrutura, contábil, fiscal, processos, configurações, histórico,
ponto e XML), conectores de banco legado e API, agendamento, aprovação da carga e pendências com de-para."""
import io
import json
import zipfile
from datetime import date, datetime, timedelta

import httpx

from tests.test_importacao import _enviar

HOJE = date.today()
ONTEM = HOJE - timedelta(days=1)


def _cnpj(base12: str) -> str:
    def dv(n):
        pesos = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2][-len(n):]
        r = sum(int(a) * b for a, b in zip(n, pesos)) % 11
        return "0" if r < 2 else str(11 - r)
    d1 = dv(base12)
    return base12 + d1 + dv(base12 + d1)


def _executar(client, job):
    r = client.post(f"/api/importacao/jobs/{job['id']}/executar")
    assert r.status_code == 200, r.text
    return r.json()


def _outro(client, email="aprovador.imp@erp.local"):
    r = client.post("/api/usuarios", json={"nome": "Aprovador de Cargas", "email": email, "senha": "Teste@1234",
                                           "admin": True, "trocar_senha": False})
    assert r.status_code == 201, r.text
    token = client.post("/api/auth/login", data={"username": email, "password": "Teste@1234"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_estrutura_plano_centros_e_saldos_de_abertura(client):
    nova = _cnpj("112223330002")
    csv_f = ("codigo;razao_social;cnpj;uf;cidade;codigo_ibge\n"
             f"02;Empresa Demonstração Filial Norte;{nova};AM;Manaus;1302603\n"
             f"03;Fora da raiz;{_cnpj('998887770001')};AM;Manaus;1302603\n")
    job = _enviar(client, "FILIAIS", csv_f, idempotency_key="fil-1").json()
    assert job["validas"] == 1 and "raiz" in next(l["erros"] for l in job["linhas"] if l["estado"] == "INVALIDA")
    assert _executar(client, job)["criadas"] == 1
    assert any(f["cnpj"] == nova for f in client.get("/api/filiais").json())

    csv_p = ("codigo;descricao;tipo;natureza;grupo\n"
             "6.9;Despesas migradas;S;D;DESPESA\n"
             "6.9.01;Despesa do legado;A;D;DESPESA\n"
             "7.7.01;Sem conta superior;A;D;DESPESA\n")
    job = _enviar(client, "PLANO_CONTAS", csv_p, idempotency_key="pc-1").json()
    feito = _executar(client, job)
    assert feito["criadas"] == 2 and feito["estado"] == "PARCIAL"
    assert "superior 7.7 não cadastrada" in next(l["erros"] for l in feito["linhas"] if l["estado"] == "INVALIDA")
    job = _enviar(client, "CENTROS_CUSTO", "codigo;descricao\nCC-MIG;Centro migrado\n", idempotency_key="cc-1").json()
    assert _executar(client, job)["criadas"] == 1

    csv_s = ("conta;saldo;natureza;data_corte;contrapartida;centro_custo\n"
             f"6.9.01;1.500,00;D;{HOJE:%d/%m/%Y};3.2.01;CC-MIG\n"
             f"2.1.01.001;800,00;C;{HOJE:%d/%m/%Y};3.2.01;\n"
             f"6.9;10,00;D;{HOJE:%d/%m/%Y};3.2.01;\n")
    job = _enviar(client, "SALDOS_CONTABEIS", csv_s, modo="ABERTURA", idempotency_key="sal-1").json()
    assert job["validas"] == 2 and "sintética" in next(l["erros"] for l in job["linhas"] if l["estado"] == "INVALIDA")
    assert _executar(client, job)["criadas"] == 2
    conta = next(c["id"] for c in client.get("/api/contabil/contas").json() if c["codigo"] == "6.9.01")
    razao = client.get(f"/api/contabil/razao?conta_id={conta}&inicio={HOJE}&fim={HOJE}").json()
    assert razao["saldo_final"] == 1500
    r = client.post(f"/api/importacao/jobs/{job['id']}/reverter", json={"motivo": "Saldos errados na planilha"}).json()
    assert r["revertidas"] == 2
    assert client.get(f"/api/contabil/razao?conta_id={conta}&inicio={HOJE}&fim={HOJE}").json()["saldo_final"] == 0


def test_regras_fiscais_obrigacoes_processos_e_configuracoes_com_reversao(client):
    csv_r = ("descricao;operacao;cfop_interno;cfop_interestadual;cst_icms;aliq_icms;ncm_prefixo;tipo_movimento\n"
             "Migrada venda cimento;SAIDA;5102;6102;00;18;2523;2.1.01\n"
             "CFOP errado;SAIDA;1102;6102;00;18;;\n")
    job = _enviar(client, "REGRAS_FISCAIS", csv_r, idempotency_key="rf-1").json()
    assert job["validas"] == 1 and "CFOP interno 1102" in next(l["erros"] for l in job["linhas"] if l["estado"] == "INVALIDA")
    assert _executar(client, job)["criadas"] == 1
    assert any(r["descricao"] == "Migrada venda cimento" for r in client.get("/api/fiscal/regras").json())

    csv_o = ("codigo;descricao;esfera;periodicidade;dia_vencimento;meses_apos;mes_vencimento\n"
             "EFD-CONTRIB;EFD-Contribuições;FEDERAL;MENSAL;10;2;\n"
             "ECD;Escrituração Contábil Digital;FEDERAL;ANUAL;31;0;5\n"
             "SEM-MES;Anual sem mês;FEDERAL;ANUAL;31;0;\n")
    job = _enviar(client, "OBRIGACOES", csv_o, idempotency_key="ob-1").json()
    assert job["validas"] == 2 and _executar(client, job)["criadas"] == 2
    cal = client.get(f"/api/fiscal/obrigacoes-acessorias/calendario?inicio={HOJE.replace(day=1)}&fim={HOJE + timedelta(days=400)}").json()
    efd = [c for c in cal if c["codigo"] == "EFD-CONTRIB"]
    assert efd and all(c["prazo"][8:10] == "10" for c in efd)
    assert any(c["codigo"] == "ECD" and c["prazo"][5:7] == "05" for c in cal)

    csv_w = ("processo;sequencia;nivel;aprovador;valor_minimo;valor_limite;documento\n"
             "PAG-MIGRADO;1;Gerente;admin@erp.local;0;5000;SOLICITACAO_PAGAMENTO\n"
             "PAG-MIGRADO;2;Diretor;admin@erp.local;5000;;SOLICITACAO_PAGAMENTO\n"
             "PAG-MIGRADO;3;Sem quem aprove;;0;;SOLICITACAO_PAGAMENTO\n")
    job = _enviar(client, "PROCESSOS", csv_w, idempotency_key="wk-1").json()
    assert job["validas"] == 2 and _executar(client, job)["criadas"] == 2
    sim = client.get("/api/workflow/processos").json()
    assert any(p["codigo"] == "PAG-MIGRADO" for p in sim)

    antes = client.get("/api/financeiro/parametros").json()
    csv_c = ("modulo;chave;valor;fcp\n"
             "FINANCEIRO;juros_mes_padrao;2,5;\n"
             "FINANCEIRO;exige_natureza;sim;\n"
             "FISCAL_UF;RR;20;1\n"
             "FINANCEIRO;coligada_id;9;\n"
             "CONTABIL;CLIENTES;9.9.9;\n")
    job = _enviar(client, "CONFIGURACOES", csv_c, idempotency_key="cfg-1").json()
    assert job["validas"] == 3 and job["invalidas"] == 2, [(l["dados"], l["erros"]) for l in job["linhas"]]
    _executar(client, job)
    depois = client.get("/api/financeiro/parametros").json()
    assert float(depois["juros_mes_padrao"]) == 2.5 and depois["exige_natureza"] is True
    assert any(a["uf"] == "RR" and float(a["aliquota_interna"]) == 20 for a in client.get("/api/fiscal/aliquotas-uf").json())
    r = client.post(f"/api/importacao/jobs/{job['id']}/reverter", json={"motivo": "Parâmetros de teste"}).json()
    assert r["revertidas"] == 3, (r, client.get(f"/api/importacao/jobs/{job['id']}").json()["linhas"])
    voltou = client.get("/api/financeiro/parametros").json()
    assert float(voltou["juros_mes_padrao"]) == float(antes["juros_mes_padrao"]) and voltou["exige_natureza"] == antes["exige_natureza"]
    assert not any(a["uf"] == "RR" for a in client.get("/api/fiscal/aliquotas-uf").json())


def test_historico_legado_e_marcacoes_de_ponto_por_afd(client):
    csv_h = ("sistema;entidade;chave;data;descricao;valor;referencia;vendedor\n"
             "RM;PEDIDO;P-1001;10/01/2020;Pedido 1001 - Construtora Alfa;1.234,50;12345678000195;João\n"
             "RM;PEDIDO;P-1002;11/01/2020;Pedido 1002;99,90;12345678000195;Maria\n")
    job = _enviar(client, "HISTORICO_LEGADO", csv_h, modo="HISTORICA", idempotency_key="hist-1").json()
    assert _executar(client, job)["criadas"] == 2
    h = client.get("/api/importacao/historico-legado?referencia=12345678000195").json()
    assert len(h) == 2 and h[0]["dados"]["vendedor"] in ("João", "Maria")
    assert len(client.get("/api/importacao/historico-legado?q=Alfa").json()) == 1
    # reenviar o mesmo histórico não duplica
    job2 = _enviar(client, "HISTORICO_LEGADO", csv_h, modo="HISTORICA", idempotency_key="hist-2").json()
    assert _executar(client, job2)["ignoradas"] == 2

    cab = ("000000000" + "1").ljust(187) + "00004000700000123" + " " * 30  # cabeçalho com o nº de fabricação do REP
    afd_1510 = "\r\n".join([cab, f"000000002{3}{ONTEM:%d%m%Y}0801012052235673",
                            f"000000003{3}{ONTEM:%d%m%Y}1202012052235673", "999999999"])
    r = client.post("/api/importacao/jobs", data={"entidade": "MARCACOES_PONTO", "idempotency_key": "afd-1"},
                    files={"arquivo": ("relogio.txt", afd_1510.encode("latin-1"), "text/plain")})
    assert r.status_code == 201, r.text
    job = r.json()
    assert job["formato"] == "AFD" and job["validas"] == 2
    assert _executar(client, job)["criadas"] == 2
    afd_671 = "\n".join([("000000000" + "1").ljust(300),
                         f"000000010{3}{ONTEM:%Y-%m-%d}T18:00:00-0300098765432100ABCD",
                         f"000000011{3}{ONTEM:%Y-%m-%d}T18:05:00-0300000000000000ABCD"])
    job = client.post("/api/importacao/jobs", data={"entidade": "MARCACOES_PONTO", "idempotency_key": "afd-2"},
                      files={"arquivo": ("rep.afd", afd_671.encode(), "text/plain")}).json()
    assert job["validas"] == 1 and job["invalidas"] == 1  # CPF zerado não é de funcionário
    _executar(client, job)
    marc = client.get(f"/api/importacao/marcacoes-ponto?inicio={ONTEM}&fim={ONTEM}").json()
    assert [(m["matricula"], m["data_hora"][11:16]) for m in marc] == [("0002", "18:00"), ("0001", "08:01"), ("0001", "12:02")] \
        or sorted((m["matricula"], m["data_hora"][11:16]) for m in marc) == [("0001", "08:01"), ("0001", "12:02"), ("0002", "18:00")]
    assert next(m for m in marc if m["matricula"] == "0001")["rep"] == "00004000700000123"


def test_nfe_de_entrada_pela_central_com_job_e_reversao(client):
    from tests.test_apuracao_fiscal import _xml_fornecedor
    from tests.test_nfe import _id
    client.post("/api/fiscal/regras-entrada", json={"descricao": "Beta", "tipo_movimento_id": _id(client, "/api/movimentos/tipos", "codigo", "1.2.01"),
                                                    "condicao_id": _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")})
    chave1, xml1 = _xml_fornecedor(7001, cprod="CIM-50")
    _, xml2 = _xml_fornecedor(7002, cprod="SEM-AMARRACAO")
    _, outra = _xml_fornecedor(7003, dest="99888777000166")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("7001.xml", xml1)
        z.writestr("7002.xml", xml2)
        z.writestr("7003.xml", outra)
    r = client.post("/api/importacao/jobs", data={"entidade": "NFE_ENTRADA", "idempotency_key": "xml-1"},
                    files={"arquivo": ("notas.zip", buf.getvalue(), "application/zip")})
    assert r.status_code == 201, r.text
    job = r.json()
    assert job["formato"] == "ZIP" and job["total_linhas"] == 3 and job["validas"] == 2
    feito = _executar(client, job)
    assert feito["criadas"] == 2
    fila = client.get("/api/fiscal/entradas-xml").json()
    assert fila["resumo"] == {"ESCRITURADA": 1, "RECEBIDA": 1}  # a sem amarração fica na fila com pendência
    escriturada = next(e for e in fila["entradas"] if e["chave"] == chave1)
    r = client.post(f"/api/importacao/jobs/{job['id']}/reverter", json={"motivo": "Lote enviado em duplicidade"}).json()
    assert r["revertidas"] == 2
    assert client.get(f"/api/movimentos/{escriturada['movimento_id']}").json()["status"] == "CANCELADO"
    assert client.get("/api/fiscal/entradas-xml").json()["resumo"] == {"REJEITADA": 2}


def test_conector_de_banco_legado_somente_leitura(client, tmp_path, monkeypatch):
    import sqlite3
    monkeypatch.setenv("IMPORTACAO_PERMITIR_SQLITE", "true")  # pentest PT11: SQLite só liberado explicitamente
    caminho = tmp_path / "legado.db"
    con = sqlite3.connect(caminho)
    con.execute("create table centros (cod text, nome text)")
    con.executemany("insert into centros values (?, ?)", [("LEG-1", "Legado um"), ("LEG-2", "Legado dois")])
    con.commit()
    con.close()
    dsn = f"sqlite:///{caminho.as_posix()}"
    base = {"nome": "ERP antigo", "tipo": "BANCO", "entidade": "CENTROS_CUSTO", "endereco": dsn,
            "mapeamento": {"cod": "codigo", "nome": "descricao"}}
    r = client.post("/api/importacao/conectores", json={**base, "consulta": "delete from centros"})
    assert r.status_code == 422 and "SELECT" in r.text
    assert client.post("/api/importacao/conectores", json={**base, "consulta": "select * from centros; drop table centros"}).status_code == 422
    r = client.post("/api/importacao/conectores", json={**base, "consulta": "select cod, nome from centros order by cod",
                                                         "executar_automatico": True})
    assert r.status_code == 201, r.text
    c = r.json()
    assert "endereco" not in c and c["endereco_cadastrado"] is True
    t = client.post(f"/api/importacao/conectores/{c['id']}/testar").json()
    assert t["linhas"] == 2 and t["colunas"] == ["cod", "nome"]
    ex = client.post(f"/api/importacao/conectores/{c['id']}/executar").json()
    assert ex["sucesso"] is True and ex["linhas"] == 2 and "executada" in ex["mensagem"], ex
    job = client.get(f"/api/importacao/jobs/{ex['job_id']}").json()
    assert job["estado"] == "CONCLUIDO" and job["formato"] == "BANCO"
    assert {"LEG-1", "LEG-2"} <= {cc["codigo"] for cc in client.get("/api/contabil/centros-custo").json()}
    # limite de linhas protege a carga
    client.put(f"/api/importacao/conectores/{c['id']}", json={**base, "endereco": None, "consulta": "select cod, nome from centros",
                                                               "limite_linhas": 1})
    ex = client.post(f"/api/importacao/conectores/{c['id']}/executar").json()
    assert ex["sucesso"] is False and "mais de 1 linhas" in ex["mensagem"]


def test_conector_de_api_paginado_e_agendamento(client):
    from app.database import SessionLocal
    from app.modules.importacao import extra
    from app.modules.importacao.extra_models import ConectorOrigem
    paginas = {
        "https://legado.exemplo/api/centros": {"dados": {"itens": [{"codigo": "API-1", "descricao": "Da API um"}]},
                                               "proxima": "https://legado.exemplo/api/centros?p=2"},
        "https://legado.exemplo/api/centros?p=2": {"dados": {"itens": [{"codigo": "API-2", "descricao": "Da API dois"}]},
                                                   "proxima": None},
    }
    vistos = []

    def resposta(req: httpx.Request):
        vistos.append(req.headers.get("authorization"))
        return httpx.Response(200, json=paginas[str(req.url)])

    r = client.post("/api/importacao/conectores", json={
        "nome": "API legado", "tipo": "API", "entidade": "CENTROS_CUSTO", "endereco": "https://legado.exemplo/api/centros",
        "consulta": "dados.itens", "campo_proxima_pagina": "proxima", "cabecalhos": {"Authorization": "Bearer segredo-legado"},
        "frequencia": "DIARIA", "hora": 3})
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["proxima_execucao"] and c["proxima_execucao"][11:13] == "03" and "segredo-legado" not in json.dumps(c)
    extra.TRANSPORTES_TESTE[c["id"]] = httpx.MockTransport(resposta)
    try:
        with SessionLocal() as db:
            db.get(ConectorOrigem, c["id"]).proxima_execucao = datetime.now() - timedelta(minutes=1)
            db.commit()
        from app import agendador
        res = agendador.executar("importacoes_agendadas", "TESTE")
        assert res["sucesso"] and "1 conector" in res["resultado"], res
        assert vistos == ["Bearer segredo-legado"] * 2
        ex = client.get(f"/api/importacao/conectores/{c['id']}/execucoes").json()[0]
        assert ex["origem"] == "AGENDA" and ex["linhas"] == 2 and ex["job_id"]
        job = client.get(f"/api/importacao/jobs/{ex['job_id']}").json()
        assert job["estado"] == "VALIDADO"  # sem executar_automatico, para na validação
        depois = next(x for x in client.get("/api/importacao/conectores").json() if x["id"] == c["id"])
        assert depois["proxima_execucao"] > datetime.now().isoformat()
    finally:
        extra.TRANSPORTES_TESTE.pop(c["id"], None)


def test_aprovacao_da_carga_com_segregacao(client):
    assert client.post("/api/importacao/regras-aprovacao", json={"entidade": "CENTROS_CUSTO", "linhas_minimas": 2}).status_code == 201
    job = _enviar(client, "CENTROS_CUSTO", "codigo;descricao\nAP-1;Um\nAP-2;Dois\n", idempotency_key="ap-1").json()
    r = client.post(f"/api/importacao/jobs/{job['id']}/executar")
    assert r.status_code == 422 and "aprovação" in r.text
    assert client.get(f"/api/importacao/jobs/{job['id']}/aprovacao").json()["exige"] is True
    client.post(f"/api/importacao/jobs/{job['id']}/aprovacao/solicitar")
    r = client.post(f"/api/importacao/jobs/{job['id']}/aprovacao/decidir", json={"aprovar": True})
    assert r.status_code == 422 and "própria carga" in r.text
    outro = _outro(client)
    assert len(client.get("/api/importacao/aprovacoes", headers=outro).json()) == 1
    assert client.post(f"/api/importacao/jobs/{job['id']}/aprovacao/decidir", json={"aprovar": False},
                       headers=outro).status_code == 422  # rejeitar exige motivo
    r = client.post(f"/api/importacao/jobs/{job['id']}/aprovacao/decidir", json={"aprovar": True, "comentario": "ok"}, headers=outro)
    assert r.json()["aprovacao"]["estado"] == "APROVADA"
    assert _executar(client, job)["criadas"] == 2
    # carga pequena (1 linha) não exige
    pequeno = _enviar(client, "CENTROS_CUSTO", "codigo;descricao\nAP-3;Três\n", idempotency_key="ap-2").json()
    assert _executar(client, pequeno)["criadas"] == 1


def test_pendencias_de_para_e_correcao_de_linha(client):
    csv_t = ("tipo;cpf_cnpj;numero_documento;vencimento;valor_original;natureza\n"
             f"PAGAR;12345678000195;L-1;{HOJE:%d/%m/%Y};100,00;DESP-LEGADO\n"
             f"PAGAR;12345678000195;L-2;{HOJE:%d/%m/%Y};200,00;DESP-LEGADO\n"
             f"PAGAR;00000000000000;L-3;{HOJE:%d/%m/%Y};300,00;\n")
    job = _enviar(client, "TITULOS", csv_t, idempotency_key="pend-1").json()
    assert job["invalidas"] == 3
    pend = client.get("/api/importacao/pendencias?entidade=TITULOS").json()
    natureza = next(p for p in pend if "DESP-LEGADO" in p["causa"])
    assert natureza["ocorrencias"] == 2 and natureza["valor_sugerido"] == "DESP-LEGADO" and natureza["campo_sugerido"] == "natureza"
    d = client.post("/api/importacao/de-para", json={"entidade": "TITULOS", "campo": "natureza", "valor_origem": "DESP-LEGADO",
                                                     "valor_destino": "2.02"}).json()
    assert d["cargas_revalidadas"] == 1
    job = client.get(f"/api/importacao/jobs/{job['id']}").json()
    assert job["validas"] == 2 and job["invalidas"] == 1
    linha = next(p for p in client.get("/api/importacao/pendencias?entidade=TITULOS").json())["linhas"][0]
    r = client.put(f"/api/importacao/linhas/{linha['linha_id']}", json={"dados": {"cpf_cnpj": "12345678000195"}})
    assert r.json()["estado"] == "VALIDA"
    feito = _executar(client, job)
    assert feito["criadas"] == 3 and feito["estado"] == "CONCLUIDO"
    assert client.get("/api/importacao/pendencias?entidade=TITULOS").json() == []
    assert len(client.get("/api/importacao/de-para?entidade=TITULOS").json()) == 1
