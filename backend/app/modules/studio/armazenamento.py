"""claude-2 — Studio: onde ficam os arquivos dos projetos (capturas, modelos 3D, texturas, renders, PDFs, pacotes de
fábrica). Arquivo nunca vai para o banco: o banco guarda a chave, o hash e o tamanho.

Dois destinos, escolhidos pelo ambiente:
  - S3 (Storage Bucket do Railway, ou qualquer S3 compatível) quando STUDIO_S3_BUCKET estiver definido, com
    STUDIO_S3_ENDPOINT, STUDIO_S3_REGIAO (padrão "auto"), STUDIO_S3_CHAVE e STUDIO_S3_SEGREDO;
  - disco local (STUDIO_ARQUIVOS_DIR; padrão: pasta "studio" ao lado da pasta de backups) nos testes e no
    desenvolvimento.

O S3 é falado direto em HTTP com assinatura AWS SigV4 (o ERP já usa httpx; nenhuma biblioteca nova). A chave do
objeto é o próprio SHA-256 do conteúdo, por coligada: o mesmo arquivo enviado duas vezes é guardado uma vez só, e
nunca há colisão entre empresas.
"""
from __future__ import annotations

import hashlib
import hmac
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import httpx

from app.config import settings


def chave_para(coligada_id: int, sha256: str) -> str:
    return f"c{coligada_id}/{sha256[:2]}/{sha256}"


# ---- assinatura AWS SigV4 ------------------------------------------------------------------------------------------

def _hmac(chave: bytes, msg: str) -> bytes:
    return hmac.new(chave, msg.encode(), hashlib.sha256).digest()


def _chave_assinatura(segredo: str, dia: str, regiao: str) -> bytes:
    k = _hmac(("AWS4" + segredo).encode(), dia)
    k = _hmac(k, regiao)
    k = _hmac(k, "s3")
    return _hmac(k, "aws4_request")


def _uri(caminho: str) -> str:
    return quote(caminho, safe="/-_.~")


def _query(params: dict[str, str]) -> str:
    return "&".join(f"{quote(k, safe='-_.~')}={quote(v, safe='-_.~')}" for k, v in sorted(params.items()))


def assinar(metodo: str, host: str, caminho: str, cabecalhos: dict[str, str], hash_corpo: str, chave: str, segredo: str,
            regiao: str, quando: datetime, query: dict[str, str] | None = None) -> str:
    """Devolve o cabeçalho Authorization (SigV4). `cabecalhos` já deve conter host, x-amz-date e x-amz-content-sha256."""
    dia, momento = quando.strftime("%Y%m%d"), quando.strftime("%Y%m%dT%H%M%SZ")
    nomes = sorted(k.lower() for k in cabecalhos)
    canon_cab = "".join(f"{k}:{' '.join(str(cabecalhos[k_orig]).split())}\n"
                        for k in nomes for k_orig in cabecalhos if k_orig.lower() == k)
    assinados = ";".join(nomes)
    canonico = "\n".join([metodo, _uri(caminho), _query(query or {}), canon_cab, assinados, hash_corpo])
    escopo = f"{dia}/{regiao}/s3/aws4_request"
    texto = "\n".join(["AWS4-HMAC-SHA256", momento, escopo, hashlib.sha256(canonico.encode()).hexdigest()])
    assinatura = hmac.new(_chave_assinatura(segredo, dia, regiao), texto.encode(), hashlib.sha256).hexdigest()
    return f"AWS4-HMAC-SHA256 Credential={chave}/{escopo}, SignedHeaders={assinados}, Signature={assinatura}"


def url_pre_assinada(host: str, caminho: str, chave: str, segredo: str, regiao: str, quando: datetime, segundos: int,
                     esquema: str = "https") -> str:
    """URL de GET pré-assinada (a assinatura vai na query; só o host é cabeçalho assinado)."""
    dia, momento = quando.strftime("%Y%m%d"), quando.strftime("%Y%m%dT%H%M%SZ")
    escopo = f"{dia}/{regiao}/s3/aws4_request"
    q = {"X-Amz-Algorithm": "AWS4-HMAC-SHA256", "X-Amz-Credential": f"{chave}/{escopo}", "X-Amz-Date": momento,
         "X-Amz-Expires": str(segundos), "X-Amz-SignedHeaders": "host"}
    canonico = "\n".join(["GET", _uri(caminho), _query(q), f"host:{host}\n", "host", "UNSIGNED-PAYLOAD"])
    texto = "\n".join(["AWS4-HMAC-SHA256", momento, escopo, hashlib.sha256(canonico.encode()).hexdigest()])
    q["X-Amz-Signature"] = hmac.new(_chave_assinatura(segredo, dia, regiao), texto.encode(), hashlib.sha256).hexdigest()
    return f"{esquema}://{host}{_uri(caminho)}?{_query(q)}"


# ---- destinos ------------------------------------------------------------------------------------------------------

class Local:
    nome = "local"

    def __init__(self, pasta: Path):
        self.pasta = pasta

    def _arquivo(self, chave: str) -> Path:
        p = (self.pasta / chave).resolve()
        if self.pasta.resolve() not in p.parents:
            raise ValueError("Chave de arquivo inválida")
        return p

    def gravar(self, chave: str, dados: bytes, tipo: str) -> None:
        p = self._arquivo(chave)
        if p.exists():
            return
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".parcial")
        tmp.write_bytes(dados)
        tmp.replace(p)

    def ler(self, chave: str) -> bytes:
        return self._arquivo(chave).read_bytes()

    def caminho(self, chave: str) -> Path:
        return self._arquivo(chave)

    def apagar(self, chave: str) -> None:
        self._arquivo(chave).unlink(missing_ok=True)

    def existe(self, chave: str) -> bool:
        return self._arquivo(chave).exists()


class S3:
    nome = "s3"

    def __init__(self, endpoint: str, bucket: str, chave: str, segredo: str, regiao: str = "auto"):
        endpoint = endpoint.rstrip("/")
        self.esquema, self.host = endpoint.split("://", 1) if "://" in endpoint else ("https", endpoint)
        self.bucket, self.chave, self.segredo, self.regiao = bucket, chave, segredo, regiao

    def _pedido(self, metodo: str, chave: str, dados: bytes = b"", tipo: str | None = None) -> httpx.Response:
        caminho = f"/{self.bucket}/{chave}"
        quando = datetime.now(timezone.utc)
        hash_corpo = hashlib.sha256(dados).hexdigest()
        cab = {"host": self.host, "x-amz-date": quando.strftime("%Y%m%dT%H%M%SZ"), "x-amz-content-sha256": hash_corpo}
        if tipo:
            cab["content-type"] = tipo
        cab["Authorization"] = assinar(metodo, self.host, caminho, {k: v for k, v in cab.items()}, hash_corpo,
                                       self.chave, self.segredo, self.regiao, quando)
        return httpx.request(metodo, f"{self.esquema}://{self.host}{_uri(caminho)}", headers=cab, content=dados or None,
                             timeout=600)

    def gravar(self, chave: str, dados: bytes, tipo: str) -> None:
        r = self._pedido("PUT", chave, dados, tipo)
        if r.status_code >= 300:
            raise RuntimeError(f"Armazenamento recusou o arquivo ({r.status_code})")

    def ler(self, chave: str) -> bytes:
        r = self._pedido("GET", chave)
        if r.status_code != 200:
            raise FileNotFoundError(chave)
        return r.content

    def apagar(self, chave: str) -> None:
        self._pedido("DELETE", chave)

    def existe(self, chave: str) -> bool:
        return self._pedido("HEAD", chave).status_code == 200

    def url(self, chave: str, segundos: int = 900) -> str:
        return url_pre_assinada(self.host, f"/{self.bucket}/{chave}", self.chave, self.segredo, self.regiao,
                                datetime.now(timezone.utc), segundos, self.esquema)


def destino() -> Local | S3:
    bucket = os.getenv("STUDIO_S3_BUCKET")
    if bucket:
        return S3(os.getenv("STUDIO_S3_ENDPOINT", "https://t3.storageapi.dev"), bucket, os.getenv("STUDIO_S3_CHAVE", ""),
                  os.getenv("STUDIO_S3_SEGREDO", ""), os.getenv("STUDIO_S3_REGIAO", "auto"))
    base = os.getenv("STUDIO_ARQUIVOS_DIR") or str(Path(settings.backup_dir).parent / "studio")
    pasta = Path(base)
    pasta.mkdir(parents=True, exist_ok=True)
    return Local(pasta)
