"""claude-2 — Central de importações lê a planilha pelo conteúdo: XLSX, XLS do Excel antigo e XLS que é página HTML.
Antes, um .xls era lido como texto CSV e todas as linhas eram rejeitadas ("tipo: obrigatório" com bytes no lugar)."""
import io
from datetime import date, datetime, timedelta

import pytest

from app.modules.importacao import planilhas

HOJE = date.today()


def test_reconhece_o_formato_pelo_conteudo():
    assert planilhas.tipo("x.XLS", planilhas.OLE2 + b"\x00" * 100) == "XLS"
    assert planilhas.tipo("relatorio.xls", b"PK\x03\x04resto") == "XLSX"  # xlsx com nome .xls
    assert planilhas.tipo("dados.xlsx", b"qualquer") == "XLSX"
    assert planilhas.tipo("exportado.xls", b"<html><body><table><tr><td>a</td></tr></table>") == "HTML"
    assert planilhas.tipo("carga.csv", b"tipo;numero\nPAGAR;1\n") is None


def test_xls_em_html_vira_linhas():
    html = ("<html><body><h1>Relatório</h1><table><tr><th>Tipo</th><th>Valor</th><th colspan='2'>Obs</th></tr>"
            "<tr><td>PAGAR</td><td>1.000,00</td><td>a<br>b</td><td></td></tr></table>"
            "<table><tr><td>outra tabela</td></tr></table></body></html>").encode("cp1252")
    bruto = planilhas.linhas("HTML", html)
    assert bruto == [("Tipo", "Valor", "Obs", None), ("PAGAR", "1.000,00", "a b", None)]
    assert planilhas.montar(bruto) == [{"tipo": "PAGAR", "valor": "1.000,00", "obs": "a b", "": None}]


def _xls(linhas: list[list]) -> bytes:
    xlwt = pytest.importorskip("xlwt")
    wb = xlwt.Workbook()
    ws = wb.add_sheet("Titulos")
    data = xlwt.easyxf(num_format_str="DD/MM/YYYY")
    for r, linha in enumerate(linhas):
        for c, v in enumerate(linha):
            ws.write(r, c, v, data) if isinstance(v, date) else ws.write(r, c, v)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_xls_do_excel_antigo_traz_numeros_e_datas():
    pytest.importorskip("xlrd")
    conteudo = _xls([["Tipo", "Numero", "Valor", "Vencimento"], ["PAGAR", 15, 1500.5, date(2026, 12, 10)], [], ["RECEBER", 16, 10, None]])
    assert conteudo[:8] == planilhas.OLE2
    linhas = planilhas.montar(planilhas.linhas("XLS", conteudo))
    assert linhas[0] == {"tipo": "PAGAR", "numero": 15, "valor": 1500.5, "vencimento": datetime(2026, 12, 10)}
    assert linhas[1]["tipo"] == "RECEBER" and linhas[1]["valor"] == 10 and len(linhas) == 2  # linha vazia some


def test_arquivo_ole2_que_nao_e_planilha_da_mensagem_clara():
    pytest.importorskip("xlrd")
    from app.common import RegraNegocio
    with pytest.raises(RegraNegocio, match="planilha|xlsx"):
        planilhas.linhas("XLS", planilhas.OLE2 + b"\x00" * 600)


def test_carga_de_titulos_em_xls_pela_central(client):
    pytest.importorskip("xlrd")
    fornecedor = client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()[0]
    filial = client.get("/api/filiais").json()[0]
    venc = HOJE + timedelta(days=30)
    conteudo = _xls([["tipo", "cpf_cnpj", "numero_documento", "parcela", "vencimento", "valor_original", "filial", "historico"],
                     ["PAGAR", fornecedor["cpf_cnpj"], "XLS-001", 1, venc, 1000.0, filial["codigo"], "Aluguel"],
                     ["PAGAR", fornecedor["cpf_cnpj"], "XLS-001", 2, venc, 1500.5, filial["codigo"], "Aluguel"]])
    r = client.post("/api/importacao/jobs", data={"entidade": "TITULOS", "modo": "OPERACIONAL", "idempotency_key": "xls-1"},
                    files={"arquivo": ("teste subir no erp.XLS", conteudo, "application/vnd.ms-excel")})
    assert r.status_code in (200, 201), r.text
    job = r.json()
    assert job["formato"] == "XLS" and job["validas"] == 2 and job["total_linhas"] == 2 and job["valor_total"] == 2500.5, job


# ---- reconhecimento automático de colunas (TOTVS RM, Protheus, Omie...) e títulos com situação pela baixa ----------

def test_reconhece_colunas_de_outros_sistemas():
    from app.modules.importacao.reconhecer import mapa_automatico, normalizar
    assert normalizar("Imagem - Natureza") == "imagem natureza" and normalizar("CNPJ/CPF") == "cnpj cpf"
    campos = ["tipo", "cpf_cnpj", "numero_documento", "vencimento", "valor_original", "valor_baixado", "data_baixa",
              "historico", "id_externo", "emissao"]
    rm = ["Imagem - Natureza", "Imagem - Status", "Ref. Lançamento", "Tipo de Documento", "Número do Documento",
          "Data de Emissão", "Data de Vencimento", "Valor Original", "Valor Baixado", "Original Baixado",
          "Data de Baixa", "Histórico", "CNPJ/CPF", "CPF/CNPJ do participante"]
    m = mapa_automatico(rm, campos)
    assert m["Imagem - Natureza"] == "tipo" and m["CNPJ/CPF"] == "cpf_cnpj" and m["Número do Documento"] == "numero_documento"
    assert m["Original Baixado"] == "valor_baixado" and "Valor Baixado" not in m  # o principal, sem juros
    assert m["Ref. Lançamento"] == "id_externo" and "Tipo de Documento" not in m and "CPF/CNPJ do participante" not in m
    omie = mapa_automatico(["Cliente", "CNPJ/CPF", "Data de Vencimento", "Valor da Conta", "Nota Fiscal"], campos)
    assert omie == {"CNPJ/CPF": "cpf_cnpj", "Data de Vencimento": "vencimento", "Valor da Conta": "valor_original",
                    "Nota Fiscal": "numero_documento"}
    # o que já vem com o nome do ERP ou foi mapeado à mão não é trocado
    assert mapa_automatico(["tipo", "Valor"], ["tipo", "valor_original"], {"Valor": "valor_original"}) == {}


def test_titulos_exportados_do_rm_entram_com_a_situacao_certa(client):
    pytest.importorskip("xlrd")
    fornecedor = client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()[0]
    filial = client.get("/api/filiais").json()[0]
    v = HOJE + timedelta(days=20)
    cab = ["Imagem - Natureza", "Imagem - Status", "Ref. Lançamento", "Filial", "Cliente/Fornecedor", "Tipo de Documento",
           "Número do Documento", "Data de Emissão", "Data de Vencimento", "Valor Original", "Valor Baixado",
           "Original Baixado", "Data de Baixa", "Data de Cancelamento", "Histórico", "CNPJ/CPF"]
    doc = fornecedor["cpf_cnpj"]
    linhas = [cab,
              ["2", "3", 9001, filial["codigo"], "0000585", "01", "RM-1", HOJE, v, 100.0, 103.5, 100.0, HOJE, "", "Baixado", doc],
              ["2", "4", 9002, filial["codigo"], "0000585", "01", "RM-2", HOJE, v, 200.0, 50.0, 50.0, HOJE, "", "Parcial", doc],
              ["2", "0", 9003, filial["codigo"], "0000585", "01", "RM-3", HOJE, v, 300.0, 0, 0, "", "", "Aberto", doc],
              ["2", "2", 9004, filial["codigo"], "0000585", "01", "RM-4", HOJE, v, 400.0, 0, 0, "", HOJE, "Cancelado", doc]]
    r = client.post("/api/importacao/jobs", data={"entidade": "TITULOS", "modo": "OPERACIONAL", "idempotency_key": "rm-1"},
                    files={"arquivo": ("lancamentos rm.XLS", _xls(linhas), "application/vnd.ms-excel")})
    assert r.status_code in (200, 201), r.text
    job = r.json()
    assert job["validas"] == 4, job
    assert job["mapeamento"]["reconhecidas"]["imagem - natureza"] == "tipo"  # o cabeçalho já vem em minúsculas
    ex = client.post(f"/api/importacao/jobs/{job['id']}/executar").json()
    assert ex["criadas"] == 3 and ex["ignoradas"] == 1, ex  # cancelado na origem não entra
    tit = {t["numero"]: t for t in client.get("/api/financeiro/titulos?tipo=PAGAR").json() if t["numero"].startswith("RM-")}
    assert set(tit) == {"RM-1", "RM-2", "RM-3"}
    assert tit["RM-1"]["status"] == "BAIXADO" and tit["RM-1"]["saldo"] == 0
    assert tit["RM-2"]["status"] == "PARCIAL" and tit["RM-2"]["saldo"] == 150
    assert tit["RM-3"]["status"] == "ABERTO" and tit["RM-3"]["saldo"] == 300
