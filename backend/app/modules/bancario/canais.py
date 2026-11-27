"""Canais de comunicação com o banco (ERP-0121, 0122, 0125 e cadernos de integração bancária).

- PASTA: diretório compartilhado ou VAN (Nexxera, Finnet, Accesstage): a remessa é gravada na pasta de saída e
  os retornos são lidos da pasta de entrada. É o mesmo contrato do SFTP, sem rede.
- SFTP: host-to-host com usuário + senha ou chave privada, conferindo a impressão digital do servidor.
- API: OAuth2 (client credentials) com mTLS opcional; cada operação (pagar, consultar, cobrança Pix) é um
  mapeamento configurável de método, caminho, corpo e campos de resposta, porque cada banco tem o seu contrato.
  Para a cobrança Pix vale o padrão do Banco Central (API Pix v2): PUT /cob/{txid}, GET /cob/{txid}.
- AGREGADOR: Open Finance por agregador contratado (contas e transações), que vira extrato para conciliação.

As credenciais ficam cifradas (Fernet, a mesma chave dos certificados digitais) e nunca voltam pela API.
"""
import base64
import hashlib
import json
import os
import re
import secrets
import ssl
import tempfile
import time
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import httpx

from app.common import RegraNegocio


@dataclass
class Credencial:
    canal: str
    host: str | None = None
    porta: int | None = None
    usuario: str | None = None
    senha: str | None = None
    chave_privada: str | None = None  # PEM (SFTP)
    impressao_servidor: str | None = None  # SHA256:xxxx do host key (SFTP)
    diretorio_remessa: str | None = None
    diretorio_retorno: str | None = None
    base_url: str | None = None
    token_url: str | None = None
    client_id: str | None = None
    client_secret: str | None = None
    escopos: str | None = None
    certificado_pem: str | None = None  # mTLS: certificado + chave em PEM
    chave_pem: str | None = None
    mapeamentos: dict = field(default_factory=dict)
    coligada_id: int | None = None  # claude-2 — pentest (item 5): a pasta do canal fica dentro da área da empresa


# ---- PASTA e SFTP --------------------------------------------------------------------------------

def pasta_permitida(caminho: str | None, coligada_id: int | None) -> Path:
    """claude-2 — pentest (item 5): quem tinha permissão de canais escolhia QUALQUER pasta do servidor — a remessa
    gravava lá e a coleta de retornos lia e MOVIA para `processados` todos os arquivos dela (inclusive os do próprio
    sistema), e duas empresas podiam usar a mesma pasta. Agora a pasta fica dentro de BANCO_PASTA_RAIZ/empresa-<id>,
    definida pela TI; caminho relativo é entendido a partir dali."""
    raiz = (os.getenv("BANCO_PASTA_RAIZ") or "").strip()
    if not raiz:
        raise RegraNegocio("Canal por pasta desligado: a TI precisa definir BANCO_PASTA_RAIZ (pasta do servidor "
                           "onde ficam as pastas trocadas com o banco/VAN)")
    if not caminho or not str(caminho).strip():
        raise RegraNegocio("Informe as pastas de remessa e de retorno")
    if coligada_id is None:
        raise RegraNegocio("Credencial sem empresa")
    base = (Path(raiz) / f"empresa-{coligada_id}").resolve()
    p = Path(caminho)
    p = (p if p.is_absolute() else base / p).resolve()
    if p != base and not p.is_relative_to(base):
        raise RegraNegocio(f"A pasta do banco precisa ficar dentro da área desta empresa: {base}")
    return p


class TransportePasta:
    def __init__(self, cred: Credencial):
        if not cred.diretorio_remessa or not cred.diretorio_retorno:
            raise RegraNegocio("Informe as pastas de remessa e de retorno")
        self.saida = pasta_permitida(cred.diretorio_remessa, cred.coligada_id)
        self.entrada = pasta_permitida(cred.diretorio_retorno, cred.coligada_id)

    def enviar(self, nome: str, conteudo: bytes) -> str:
        self.saida.mkdir(parents=True, exist_ok=True)
        destino = self.saida / nome
        tmp = destino.with_suffix(destino.suffix + ".tmp")
        tmp.write_bytes(conteudo)
        os.replace(tmp, destino)  # o banco/VAN só vê o arquivo completo
        return f"PASTA:{hashlib.sha256(conteudo).hexdigest()[:16]}"

    def listar_retornos(self) -> list[str]:
        if not self.entrada.exists():
            return []
        return sorted(p.name for p in self.entrada.iterdir() if p.is_file() and not p.name.endswith(".tmp"))

    def baixar(self, nome: str) -> bytes:
        return (self.entrada / nome).read_bytes()

    def arquivar(self, nome: str) -> None:
        processados = self.entrada / "processados"
        processados.mkdir(exist_ok=True)
        os.replace(self.entrada / nome, processados / nome)


class TransporteSftp:
    def __init__(self, cred: Credencial):
        try:
            import paramiko  # noqa: F401
        except ImportError:
            raise RegraNegocio("Biblioteca paramiko não instalada no servidor") from None
        if not (cred.host and cred.usuario and (cred.senha or cred.chave_privada)):
            raise RegraNegocio("SFTP exige host, usuário e senha ou chave privada")
        if not cred.impressao_servidor:
            raise RegraNegocio("Informe a impressão digital (SHA256) do servidor SFTP do banco")
        self.cred = cred

    def _conectar(self):
        import io

        import paramiko
        transporte = paramiko.Transport((self.cred.host, self.cred.porta or 22))
        transporte.start_client(timeout=30)
        chave = transporte.get_remote_server_key()
        impressao = "SHA256:" + base64.b64encode(hashlib.sha256(chave.asbytes()).digest()).decode().rstrip("=")
        if impressao != self.cred.impressao_servidor.rstrip("="):
            transporte.close()
            raise RegraNegocio(f"Impressão digital do servidor não confere ({impressao}): conexão recusada")
        if self.cred.chave_privada:
            pkey = None
            for tipo in (paramiko.Ed25519Key, paramiko.ECDSAKey, paramiko.RSAKey):
                try:
                    pkey = tipo.from_private_key(io.StringIO(self.cred.chave_privada))
                    break
                except paramiko.SSHException:
                    continue
            if pkey is None:
                raise RegraNegocio("Chave privada SFTP inválida")
            transporte.auth_publickey(self.cred.usuario, pkey)
        else:
            transporte.auth_password(self.cred.usuario, self.cred.senha)
        return transporte, paramiko.SFTPClient.from_transport(transporte)

    def enviar(self, nome: str, conteudo: bytes) -> str:
        import io
        transporte, sftp = self._conectar()
        try:
            destino = f"{(self.cred.diretorio_remessa or '.').rstrip('/')}/{nome}"
            sftp.putfo(io.BytesIO(conteudo), destino + ".tmp")
            sftp.posix_rename(destino + ".tmp", destino)
            return f"SFTP:{hashlib.sha256(conteudo).hexdigest()[:16]}"
        finally:
            sftp.close()
            transporte.close()

    def listar_retornos(self) -> list[str]:
        transporte, sftp = self._conectar()
        try:
            return sorted(n for n in sftp.listdir(self.cred.diretorio_retorno or ".") if not n.endswith(".tmp"))
        finally:
            sftp.close()
            transporte.close()

    def baixar(self, nome: str) -> bytes:
        import io
        transporte, sftp = self._conectar()
        try:
            buf = io.BytesIO()
            sftp.getfo(f"{(self.cred.diretorio_retorno or '.').rstrip('/')}/{nome}", buf)
            return buf.getvalue()
        finally:
            sftp.close()
            transporte.close()

    def arquivar(self, nome: str) -> None:
        transporte, sftp = self._conectar()
        try:
            base = (self.cred.diretorio_retorno or ".").rstrip("/")
            try:
                sftp.mkdir(f"{base}/processados")
            except OSError:
                pass
            sftp.posix_rename(f"{base}/{nome}", f"{base}/processados/{nome}")
        finally:
            sftp.close()
            transporte.close()


def transporte_arquivo(cred: Credencial):
    if cred.canal == "PASTA":
        return TransportePasta(cred)
    if cred.canal == "SFTP":
        return TransporteSftp(cred)
    raise RegraNegocio(f"Canal {cred.canal} não transmite arquivo")


# ---- API (OAuth2 + mTLS) -------------------------------------------------------------------------

_TOKENS: dict[str, tuple[str, float]] = {}


def _valor(obj, caminho: str):
    """Lê `a.b.0.c` de um JSON."""
    for parte in caminho.split("."):
        if obj is None:
            return None
        obj = obj[int(parte)] if isinstance(obj, list) and parte.isdigit() else obj.get(parte) if isinstance(obj, dict) else None
    return obj


def _preencher(modelo, dados: dict):
    """Substitui {campo} em strings de um modelo JSON; um valor sozinho mantém o tipo (número continua número)."""
    if isinstance(modelo, dict):
        return {k: _preencher(v, dados) for k, v in modelo.items()}
    if isinstance(modelo, list):
        return [_preencher(v, dados) for v in modelo]
    if isinstance(modelo, str):
        m = re.fullmatch(r"\{(\w+)\}", modelo)
        if m:
            return dados.get(m.group(1))
        return re.sub(r"\{(\w+)\}", lambda x: str(dados.get(x.group(1), "")), modelo)
    return modelo


class ClienteApi:
    """Cliente REST do banco. `transport` existe para os testes (httpx.MockTransport)."""

    def __init__(self, cred: Credencial, transport: httpx.BaseTransport | None = None):
        if not cred.base_url:
            raise RegraNegocio("Informe a URL base da API do banco")
        self.cred, self.transport = cred, transport
        self._arquivos_tls: list[str] = []

    def _cert(self):
        if not (self.cred.certificado_pem and self.cred.chave_pem):
            return None
        caminhos = []
        for conteudo in (self.cred.certificado_pem, self.cred.chave_pem):
            f = tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False)
            f.write(conteudo)
            f.close()
            caminhos.append(f.name)
        self._arquivos_tls = caminhos
        return tuple(caminhos)

    def _cliente(self) -> httpx.Client:
        kwargs = {"timeout": 30, "transport": self.transport}
        if self.transport is None:
            cert = self._cert()
            if cert:
                ctx = ssl.create_default_context()
                ctx.load_cert_chain(*cert)
                kwargs["verify"] = ctx
        return httpx.Client(**kwargs)

    def _limpar(self) -> None:
        for c in self._arquivos_tls:
            try:
                os.unlink(c)
            except OSError:
                pass
        self._arquivos_tls = []

    def token(self) -> str | None:
        if not self.cred.token_url:
            return None
        chave = f"{self.cred.token_url}|{self.cred.client_id}"
        atual = _TOKENS.get(chave)
        if atual and atual[1] > time.time() + 30:
            return atual[0]
        with self._cliente() as c:
            r = c.post(self.cred.token_url, data={"grant_type": "client_credentials",
                                                  **({"scope": self.cred.escopos} if self.cred.escopos else {})},
                       auth=(self.cred.client_id or "", self.cred.client_secret or ""))
        self._limpar()
        if r.status_code >= 400:
            raise RegraNegocio(f"Banco recusou a autenticação ({r.status_code}): {r.text[:200]}")
        corpo = r.json()
        _TOKENS[chave] = (corpo["access_token"], time.time() + int(corpo.get("expires_in", 300)))
        return corpo["access_token"]

    def chamar(self, operacao: str, dados: dict, padrao: dict | None = None, cabecalhos: dict | None = None) -> dict:
        m = {**(padrao or {}), **self.cred.mapeamentos.get(operacao, {})}
        if not m.get("caminho"):
            raise RegraNegocio(f"Operação {operacao} sem mapeamento na API deste banco")
        url = self.cred.base_url.rstrip("/") + "/" + _preencher(m["caminho"], dados).lstrip("/")
        corpo = _preencher(m["corpo"], dados) if m.get("corpo") is not None else None
        headers = {"Content-Type": "application/json", "x-idempotency-key": dados.get("idempotencia") or secrets.token_hex(12)}
        headers.update(cabecalhos or {})
        tok = self.token()
        if tok:
            headers["Authorization"] = f"Bearer {tok}"
        with self._cliente() as c:
            r = c.request(m.get("metodo", "POST"), url, json=corpo, headers=headers)
        self._limpar()
        if r.status_code >= 400:
            raise RegraNegocio(f"Banco respondeu {r.status_code} em {operacao}: {r.text[:300]}")
        resposta = r.json() if r.content else {}
        return {"resposta": resposta, **{k: _valor(resposta, v) for k, v in (m.get("campos") or {}).items()}}


# contrato padrão do Banco Central para cobrança Pix (API Pix v2)
API_PIX_BACEN = {
    "cob_criar": {"metodo": "PUT", "caminho": "/v2/cob/{txid}",
                  "corpo": {"calendario": {"expiracao": "{expiracao}"}, "devedor": {"cnpj": "{devedor_cnpj}",
                                                                                    "nome": "{devedor_nome}"},
                            "valor": {"original": "{valor}"}, "chave": "{chave}", "solicitacaoPagador": "{mensagem}"},
                  "campos": {"txid": "txid", "status": "status", "copia_cola": "pixCopiaECola", "location": "location"}},
    "cob_consultar": {"metodo": "GET", "caminho": "/v2/cob/{txid}", "corpo": None,
                      "campos": {"status": "status", "e2e_id": "pix.0.endToEndId", "valor_pago": "pix.0.valor",
                                 "horario": "pix.0.horario"}},
}
# modelo para pagamento Pix/TED/boleto por API (ajuste o mapeamento ao contrato do seu banco)
API_PAGAMENTO_PADRAO = {
    "pix_pagar": {"metodo": "POST", "caminho": "/pagamentos/pix",
                  "corpo": {"valor": "{valor}", "chave": "{chave}", "descricao": "{descricao}", "idempotencia": "{idempotencia}"},
                  "campos": {"protocolo": "id", "e2e_id": "endToEndId", "status": "status"}},
    "pix_consultar": {"metodo": "GET", "caminho": "/pagamentos/pix/{protocolo}", "corpo": None,
                      "campos": {"status": "status", "e2e_id": "endToEndId"}},
    "boleto_pagar": {"metodo": "POST", "caminho": "/pagamentos/boletos",
                     "corpo": {"codigoBarras": "{codigo_barras}", "valor": "{valor}", "dataPagamento": "{data}"},
                     "campos": {"protocolo": "id", "status": "status", "autenticacao": "autenticacao"}},
    "boleto_consultar": {"metodo": "GET", "caminho": "/pagamentos/boletos/{protocolo}", "corpo": None,
                         "campos": {"status": "status", "autenticacao": "autenticacao"}},
    "ted_pagar": {"metodo": "POST", "caminho": "/pagamentos/transferencias",
                  "corpo": {"valor": "{valor}", "banco": "{banco}", "agencia": "{agencia}", "conta": "{conta}",
                            "documento": "{documento}", "nome": "{nome}"},
                  "campos": {"protocolo": "id", "status": "status"}},
}
# agregador de Open Finance (modelo no formato do Pluggy; troque caminhos/campos para outro agregador)
API_AGREGADOR = {
    "auth": {"metodo": "POST", "caminho": "/auth", "corpo": {"clientId": "{client_id}", "clientSecret": "{client_secret}"},
             "campos": {"token": "apiKey"}},
    "transacoes": {"metodo": "GET", "caminho": "/transactions?accountId={conta_externa}&from={de}&to={ate}&pageSize=500",
                   "corpo": None, "campos": {"lista": "results"}},
}

# estados que cada banco devolve → estado da ordem no ERP
ESTADOS_API = {"LIQUIDADO": "LIQUIDADA", "CONCLUIDA": "LIQUIDADA", "CONCLUIDO": "LIQUIDADA", "PAGO": "LIQUIDADA",
               "EFETIVADO": "LIQUIDADA", "SETTLED": "LIQUIDADA", "COMPLETED": "LIQUIDADA",
               "REJEITADO": "REJEITADA", "REJECTED": "REJEITADA", "CANCELADO": "CANCELADA", "DEVOLVIDO": "DEVOLVIDA",
               "PENDENTE": "RECEBIDA_BANCO", "AGENDADO": "ACEITA", "EM_PROCESSAMENTO": "RECEBIDA_BANCO",
               "PROCESSING": "RECEBIDA_BANCO", "ACCEPTED": "ACEITA"}


def estado_erp(status_banco: str | None) -> str:
    return ESTADOS_API.get((status_banco or "").upper().replace(" ", "_"), "RESULTADO_DESCONHECIDO")


# ---- leitura do boleto em PDF/texto --------------------------------------------------------------------

def extrair_linhas_digitaveis(texto: str) -> list[str]:
    """Linhas digitáveis (47 ou 48 dígitos, com ou sem pontuação) encontradas num texto."""
    achados = []
    for m in re.finditer(r"(?:\d[\d.\s-]{44,70}\d)", texto):
        digitos = re.sub(r"\D", "", m.group(0))
        if len(digitos) in (47, 48) and digitos not in achados:
            achados.append(digitos)
    return achados


def texto_do_pdf(conteudo: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        raise RegraNegocio("Biblioteca pypdf não instalada no servidor") from None
    import io
    leitor = PdfReader(io.BytesIO(conteudo))
    return "\n".join((p.extract_text() or "") for p in leitor.pages)


def transacoes_agregador(lista: list[dict]) -> list[dict]:
    """Normaliza as transações do agregador: [{fitid, data, valor, descricao, documento}]."""
    saida = []
    for t in lista or []:
        valor = Decimal(str(t.get("amount", t.get("valor", 0))))
        if (t.get("type") or "").upper() == "DEBIT" and valor > 0:
            valor = -valor
        bruto = str(t.get("date", t.get("data", "")))[:10]
        saida.append({"fitid": str(t.get("id")), "data": date.fromisoformat(bruto), "valor": valor,
                      "descricao": (t.get("description") or t.get("descricao") or "")[:200],
                      "documento": (t.get("paymentData") or {}).get("referenceNumber") if isinstance(t.get("paymentData"), dict) else None})
    return saida


def cifrar_json(dados: dict) -> bytes:
    from app.modules.fiscal.certificados import cifrar
    return cifrar(json.dumps(dados).encode())


def decifrar_json(dado: bytes | None) -> dict:
    from app.modules.fiscal.certificados import decifrar
    return json.loads(decifrar(dado).decode()) if dado else {}


def agora() -> datetime:
    return datetime.now()
