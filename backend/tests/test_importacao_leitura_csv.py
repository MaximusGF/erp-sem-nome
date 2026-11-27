"""claude-2: leitura de CSV exportado do TOTVS (quebra de linha \r, Windows-1252) e rotina diária do agendador."""
import csv

import pytest

from app.common import RegraNegocio
from app.modules.importacao.service import ler


def test_csv_com_quebra_de_linha_cr_e_windows_1252():
    conteudo = "tipo;cpf_cnpj;historico\rPAGAR;11222333000181;Fábrica de móveis\rRECEBER;11444777000161;Ação\r".encode("cp1252")
    formato, linhas = ler("lancamentos.csv", conteudo)
    assert formato == "CSV" and len(linhas) == 2
    assert linhas[0]["historico"] == "Fábrica de móveis" and linhas[1]["historico"] == "Ação"


def test_csv_com_crlf_e_bom_utf8():
    conteudo = "﻿tipo;valor\r\nPAGAR;10,50\r\n".encode("utf-8")
    _, linhas = ler("x.csv", conteudo)
    assert list(linhas[0]) == ["tipo", "valor"] and linhas[0]["valor"] == "10,50"


def test_separador_informado_nao_altera_o_csv_excel_global():
    antes = csv.excel.delimiter
    _, linhas = ler("x.csv", b"a|b\n1|2\n", separador="|")
    assert linhas == [{"a": "1", "b": "2"}] and csv.excel.delimiter == antes


def test_csv_malformado_vira_mensagem_e_nao_erro_500(monkeypatch):
    import app.modules.importacao.service as svc

    class Quebra:
        def __init__(self, *a, **k):
            raise csv.Error("linha quebrada")
    monkeypatch.setattr(svc.csv, "DictReader", Quebra)
    with pytest.raises(RegraNegocio, match="Excel"):
        ler("x.csv", b"a;b\n1;2\n")


def test_rotina_diaria_sabe_se_ja_rodou_hoje(client):
    from app.agendador import _ja_rodou_hoje
    from app.database import SessionLocal
    with SessionLocal() as db:
        assert _ja_rodou_hoje(db, "rotina_que_nunca_rodou") is False
