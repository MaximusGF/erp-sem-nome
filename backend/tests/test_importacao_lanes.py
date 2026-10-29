"""Entidades de migração dos domínios operacionais: perfis, folha histórica, férias e rescisões, preços,
fornecedores e o histórico de compras, vendas e orçamentos."""
from datetime import date, timedelta

from tests.test_importacao import _enviar

HOJE = date.today()


def _executar(client, entidade, csv_texto, chave, modo="OPERACIONAL", atualizar=False):
    job = _enviar(client, entidade, csv_texto, idempotency_key=chave, modo=modo)
    assert job.status_code == 201, job.text
    job = job.json()
    r = client.post(f"/api/importacao/jobs/{job['id']}/executar" + ("?atualizar=true" if atualizar else ""))
    assert r.status_code == 200, r.text
    return job, r.json()


def _reverter(client, job):
    r = client.post(f"/api/importacao/jobs/{job['id']}/reverter", json={"motivo": "Carga de teste revertida"})
    assert r.status_code == 200, r.text
    return r.json()


def _perfil(client, codigo):
    return next((p for p in client.get("/api/perfis").json() if p["codigo"] == codigo), None)


def test_perfis_somam_acoes_e_a_reversao_devolve(client):
    csv_texto = ("codigo;nome;recurso;acoes\n"
                 "COMPRADOR;Comprador migrado;CAD_PARCEIROS;consultar,incluir\n"
                 "COMPRADOR;Comprador migrado;CAD_PRODUTOS;voar\n"
                 "COMPRADOR;Comprador migrado;NAO_EXISTE;consultar\n")
    job, r = _executar(client, "PERFIS", csv_texto, "perfis-1")
    assert job["validas"] == 1 and job["invalidas"] == 2 and r["criadas"] == 1
    rejeitados = client.get(f"/api/importacao/jobs/{job['id']}/rejeitados").json()
    assert any("voar" in x["erros"] for x in rejeitados) and any("NAO_EXISTE" in x["erros"] for x in rejeitados)

    job2, r2 = _executar(client, "PERFIS", "codigo;nome;recurso;acoes\nCOMPRADOR;Comprador migrado;CAD_PARCEIROS;alterar\n",
                         "perfis-2")
    assert r2["atualizadas"] == 1
    perfil = _perfil(client, "COMPRADOR")
    assert perfil["sistema"] == "CADASTROS"
    assert set(perfil["permissoes"][0]["acoes"]) == {"consultar", "incluir", "alterar"}

    assert _reverter(client, job2)["revertidas"] == 1
    assert set(_perfil(client, "COMPRADOR")["permissoes"][0]["acoes"]) == {"consultar", "incluir"}
    assert _reverter(client, job)["revertidas"] == 1
    assert _perfil(client, "COMPRADOR")["permissoes"] == []


def test_folha_historica_grava_holerite_e_rejeita_mes_aberto(client):
    passado = HOJE.replace(day=1) - timedelta(days=40)
    csv_texto = ("matricula;competencia;proventos;descontos;liquido\n"
                 f"0001;{passado:%m/%Y};5000,00;800,00;4200,00\n"
                 f"0001;{HOJE:%Y-%m};5000,00;800,00;4200,00\n"
                 f"0002;{passado:%Y-%m};3000,00;300,00;2500,00\n"
                 f"9999;{passado:%Y-%m};1000,00;0;1000,00\n")
    job, r = _executar(client, "FOLHA_HISTORICA", csv_texto, "folha-hist-1", modo="HISTORICA")
    assert job["validas"] == 1 and job["invalidas"] == 3 and r["criadas"] == 1
    erros = " ".join(x["erros"] for x in client.get(f"/api/importacao/jobs/{job['id']}/rejeitados").json())
    assert "mês já encerrado" in erros and "proventos − descontos" in erros and "não encontrado" in erros

    _, r2 = _executar(client, "FOLHA_HISTORICA", csv_texto.replace("0001;", "0001;", 1) + "\n", "folha-hist-2",
                      modo="HISTORICA")
    assert r2["criadas"] == 0 and r2["ignoradas"] == 1
    assert _reverter(client, job)["revertidas"] == 1


def test_ferias_e_rescisao_historicas(client):
    ini = HOJE - timedelta(days=500)
    csv_texto = ("evento;matricula;aquisitivo_inicio;aquisitivo_fim;inicio_gozo;dias;data_desligamento;tipo;dias_aviso\n"
                 f"FERIAS;0001;{ini:%d/%m/%Y};{ini + timedelta(days=364):%d/%m/%Y};{ini + timedelta(days=400):%d/%m/%Y};30;;;\n"
                 f"RESCISAO;0002;;;;;{HOJE - timedelta(days=10):%d/%m/%Y};SEM_JUSTA_CAUSA;30\n"
                 f"RESCISAO;0001;;;;;{HOJE + timedelta(days=10):%d/%m/%Y};SEM_JUSTA_CAUSA;30\n")
    job, r = _executar(client, "FERIAS_RESCISOES", csv_texto, "fer-res-1", modo="HISTORICA")
    assert job["validas"] == 2 and job["invalidas"] == 1 and r["criadas"] == 2
    ana = next(f for f in client.get("/api/folha/funcionarios").json() if f["matricula"] == "0002")
    assert ana["situacao"] == "DEMITIDO"

    assert _reverter(client, job)["revertidas"] == 2
    ana = next(f for f in client.get("/api/folha/funcionarios").json() if f["matricula"] == "0002")
    assert ana["situacao"] == "ATIVO"


def test_precos_criam_tabela_e_atualizacao_e_revertida(client):
    sku = client.get("/api/cadastros/produtos").json()[0]["codigo"]
    _, r = _executar(client, "PRECOS", f"tabela;sku;preco\nMIGRA;{sku};10,50\n", "preco-1")
    assert r["criadas"] == 1
    job2, r2 = _executar(client, "PRECOS", f"tabela;sku;preco\nMIGRA;{sku};12,00\n", "preco-2", atualizar=True)
    assert r2["atualizadas"] == 1

    def preco():
        tabela = next(t for t in client.get("/api/movimentos/tabelas-preco").json() if t["codigo"] == "MIGRA")
        return float(tabela["itens"][0]["preco"])
    assert preco() == 12.0
    assert _reverter(client, job2)["revertidas"] == 1
    assert preco() == 10.5


def test_fornecedores_e_historico_de_documentos(client):
    cliente = client.get("/api/cadastros/parceiros?eh_cliente=true").json()
    cliente = next(p for p in cliente if not p["eh_fornecedor"])
    csv_texto = ("cpf_cnpj;nome;uf\n"
                 f"{cliente['cpf_cnpj']};{cliente['nome']};{cliente['uf']}\n"
                 "19131243000197;Fornecedor Migrado Ltda;AM\n")
    _, r = _executar(client, "FORNECEDORES", csv_texto, "forn-1")
    assert r["criadas"] == 1 and r["atualizadas"] == 1
    fornecedores = {p["cpf_cnpj"] for p in client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()}
    assert {cliente["cpf_cnpj"], "19131243000197"} <= fornecedores

    for entidade in ("COMPRAS_HISTORICO", "VENDAS_HISTORICO", "ORCAMENTOS_HISTORICO"):
        csv_doc = ("numero;data;cpf_cnpj;valor_total;situacao;vendedor\n"
                   f"D-1;{HOJE - timedelta(days=90):%d/%m/%Y};19131243000197;1500,00;FATURADO;Joana\n"
                   f"D-2;{HOJE - timedelta(days=60):%d/%m/%Y};123;10,00;;\n")
        job, r = _executar(client, entidade, csv_doc, f"hist-{entidade}", modo="HISTORICA")
        assert job["validas"] == 1 and r["criadas"] == 1, entidade
        _, de_novo = _executar(client, entidade, csv_doc.replace("10,00", "11,00"), f"hist-{entidade}-2", modo="HISTORICA")
        assert de_novo["ignoradas"] == 1, entidade


def test_catalogo_inclui_as_entidades_novas(client):
    chaves = {e["entidade"] for e in client.get("/api/importacao/entidades").json()}
    assert {"PERFIS", "FOLHA_HISTORICA", "FERIAS_RESCISOES", "PRECOS", "FORNECEDORES", "COMPRAS_HISTORICO",
            "VENDAS_HISTORICO", "ORCAMENTOS_HISTORICO"} <= chaves


def test_contratos_vigente_com_saldo_encerrado_no_historico_e_reversao(client):
    cliente = next(p for p in client.get("/api/cadastros/parceiros?eh_cliente=true").json() if len(p["cpf_cnpj"]) == 14)
    ini = HOJE.replace(day=1) - timedelta(days=200)
    fim = HOJE + timedelta(days=200)
    faturado_ate = f"{HOJE.replace(day=1) - timedelta(days=1):%Y-%m}"
    csv_texto = ("numero_interno;tipo_contrato;objeto;cpf_cnpj;representante;vigencia_inicio;vigencia_fim;"
                 "valor_contrato;valor_faturado;faturado_ate;periodicidade_faturamento\n"
                 f"LEG-001;PRESTACAO_SERVICO;Manutenção predial;{cliente['cpf_cnpj']};Fulano de Tal;{ini:%d/%m/%Y};"
                 f"{fim:%d/%m/%Y};12000,00;7000,00;{faturado_ate};MENSAL\n"
                 f"LEG-002;TIPO_RUIM;X;{cliente['cpf_cnpj']};Fulano;{ini:%d/%m/%Y};{fim:%d/%m/%Y};100;;;\n"
                 f"LEG-003;LOCACAO;Galpão;{cliente['cpf_cnpj']};Fulano;{ini:%d/%m/%Y};{HOJE - timedelta(days=5):%d/%m/%Y};"
                 "5000;;;\n")
    job, r = _executar(client, "CONTRATOS", csv_texto, "ctr-1")
    assert job["validas"] == 1 and job["invalidas"] == 2 and r["criadas"] == 1
    erros = " ".join(x["erros"] for x in client.get(f"/api/importacao/jobs/{job['id']}/rejeitados").json())
    assert "tipo_contrato" in erros and "modo HISTORICA" in erros

    c = next(x for x in client.get("/api/contratos/contratos").json() if x["numero_interno"] == "LEG-001")
    c = client.get(f"/api/contratos/contratos/{c['id']}").json()
    assert c["estado"] == "VIGENTE"
    faturadas = [p for p in c["parcelas"] if p["estado"] == "FATURADA"]
    previstas = [p for p in c["parcelas"] if p["estado"] == "PREVISTA"]
    assert len(faturadas) == 1 and float(faturadas[0]["valor"]) == 7000 and faturadas[0]["competencia"] == faturado_ate
    assert previstas and round(sum(float(p["valor"]) for p in previstas), 2) == 5000  # só o saldo
    assert min(p["competencia"] for p in previstas) > faturado_ate

    hist, rh = _executar(client, "CONTRATOS", csv_texto, "ctr-hist", modo="HISTORICA")
    assert rh["criadas"] == 1  # LEG-003 encerrado; LEG-001 em vigor é recusado no histórico
    encerrado = next(x for x in client.get("/api/contratos/contratos").json() if x["numero_interno"] == "LEG-003")
    assert encerrado["estado"] == "ENCERRADO"

    assert _reverter(client, job)["revertidas"] == 1
    assert not any(x["numero_interno"] == "LEG-001" for x in client.get("/api/contratos/contratos").json())
