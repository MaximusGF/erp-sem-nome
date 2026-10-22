"""Cadastro de certificado digital A1: validações, guarda cifrada e uso na assinatura."""
from datetime import datetime, timedelta, timezone

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

CNPJ_FILIAL = "11222333000181"  # filial 01 da base de demonstração
SENHA = "Cert@12345"


def _pfx(cnpj: str = CNPJ_FILIAL, dias_validade: int = 365, inicio_em: int = -1, senha: str = SENHA) -> bytes:
    """Gera um .pfx autoassinado no formato do ICP-Brasil (CN = 'NOME:CNPJ')."""
    chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nome = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "BR"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "ICP-Brasil"),
        x509.NameAttribute(NameOID.COMMON_NAME, f"EMPRESA DEMONSTRACAO LTDA:{cnpj}"),
    ])
    agora = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder()
            .subject_name(nome).issuer_name(nome).public_key(chave.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(agora + timedelta(days=inicio_em))
            .not_valid_after(agora + timedelta(days=dias_validade))
            .sign(chave, hashes.SHA256()))
    return pkcs12.serialize_key_and_certificates(
        name=b"certificado", key=chave, cert=cert, cas=None,
        encryption_algorithm=serialization.BestAvailableEncryption(senha.encode()))


def _enviar(client, conteudo: bytes, senha: str = SENHA, filial_id=None):
    dados = {"senha": senha}
    if filial_id is not None:
        dados["filial_id"] = str(filial_id)
    return client.post("/api/fiscal/certificados", data=dados,
                       files={"arquivo": ("empresa.pfx", conteudo, "application/x-pkcs12")})


def test_envio_valido_e_listagem_nao_vaza_arquivo(client):
    r = _enviar(client, _pfx())
    assert r.status_code == 201, r.text
    cert = r.json()
    assert cert["cnpj"] == CNPJ_FILIAL and cert["ativo"] is True
    assert cert["titular"].startswith("EMPRESA DEMONSTRACAO")
    assert cert["dias_para_vencer"] > 300 and cert["vencido"] is False
    # o arquivo e a senha nunca saem pela API
    corpo = r.text.lower()
    assert "pfx_criptografado" not in corpo and "senha" not in corpo

    lista = client.get("/api/fiscal/certificados").json()
    assert len(lista) == 1 and lista[0]["id"] == cert["id"]
    assert all(k not in lista[0] for k in ("pfx_criptografado", "senha_criptografada"))


def test_senha_incorreta(client):
    r = _enviar(client, _pfx(), senha="errada")
    assert r.status_code == 422 and "senha incorreta" in r.json()["detail"]


def test_certificado_vencido(client):
    vencido = _pfx(dias_validade=-1, inicio_em=-400)
    r = _enviar(client, vencido)
    assert r.status_code == 422 and "vencido" in r.json()["detail"]


def test_cnpj_diferente_da_filial(client):
    r = _enviar(client, _pfx(cnpj="12345678000195"))
    assert r.status_code == 422
    assert "diferente do CNPJ da filial" in r.json()["detail"]


def test_arquivo_invalido(client):
    r = _enviar(client, b"isto nao e um pfx")
    assert r.status_code == 422 and "inv" in r.json()["detail"].lower()


def test_novo_envio_desativa_o_anterior(client):
    primeiro = _enviar(client, _pfx()).json()
    segundo = _enviar(client, _pfx()).json()
    lista = {c["id"]: c for c in client.get("/api/fiscal/certificados").json()}
    assert lista[primeiro["id"]]["ativo"] is False
    assert lista[segundo["id"]]["ativo"] is True
    # reativar o antigo desativa o novo
    assert client.post(f"/api/fiscal/certificados/{primeiro['id']}/ativar").json()["ativo"] is True
    lista = {c["id"]: c for c in client.get("/api/fiscal/certificados").json()}
    assert lista[segundo["id"]]["ativo"] is False


def test_excluir_certificado(client):
    cert = _enviar(client, _pfx()).json()
    assert client.delete(f"/api/fiscal/certificados/{cert['id']}").status_code == 204
    assert client.get("/api/fiscal/certificados").json() == []


def test_guarda_cifrada_e_recuperacao_para_assinatura(client):
    """O que vai para o banco é cifrado; a leitura devolve a chave privada utilizável."""
    from sqlalchemy import select

    from app.database import SessionLocal
    from app.modules.fiscal import certificados
    from app.modules.fiscal.models import CertificadoDigital

    conteudo = _pfx()
    assert _enviar(client, conteudo).status_code == 201
    with SessionLocal() as db:
        registro = db.scalar(select(CertificadoDigital))
        # nada é guardado em claro
        assert registro.pfx_criptografado != conteudo
        assert SENHA.encode() not in registro.senha_criptografada
        assert certificados.decifrar(registro.senha_criptografada).decode() == SENHA
        chave, cert, _ = certificados.carregar_para_assinatura(db, registro.filial_id)
        assert chave.key_size == 2048
        assert CNPJ_FILIAL in cert.subject.rfc4514_string()


def test_sem_certificado_a_assinatura_avisa(client):
    from app.common import RegraNegocio
    from app.database import SessionLocal
    from app.modules.fiscal import certificados

    with SessionLocal() as db:
        with pytest.raises(RegraNegocio) as erro:
            certificados.carregar_para_assinatura(db, 1)
    assert "sem certificado digital ativo" in str(erro.value)


def test_consulta_sql_nao_le_a_tabela_de_certificados(client):
    r = client.post("/api/consultas-sql/testar", json={"sentenca": "SELECT * FROM certificados_digitais"})
    assert r.status_code == 422 and "protegida" in r.json()["detail"]
