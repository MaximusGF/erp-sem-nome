"""Resposta de download de arquivo enviado por usuário (claude-2 — pentest PT13).

O tipo do anexo era o que o navegador declarou no envio e a resposta saía `inline`: um "comprovante.pdf" enviado como
`text/html` voltava como página do próprio domínio do ERP — onde fica o token de login — e o frontend o abria numa
aba. Aqui o tipo só é respeitado se estiver na lista do que o navegador mostra sem executar código; o resto vai como
download genérico. `nosniff` e CSP `sandbox` fecham o que sobrar.
"""
from urllib.parse import quote

from fastapi.responses import Response

TIPOS_EXIBIVEIS = {"application/pdf", "image/png", "image/jpeg", "image/gif", "image/webp", "image/bmp", "text/plain"}


def tipo_seguro(tipo: str | None) -> str:
    base = (tipo or "").split(";")[0].strip().lower()
    return base if base in TIPOS_EXIBIVEIS else "application/octet-stream"


def resposta_arquivo(conteudo: bytes, nome: str | None, tipo: str | None, inline: bool = True,
                     cabecalhos: dict | None = None) -> Response:
    final = tipo_seguro(tipo)
    modo = "inline" if inline and final != "application/octet-stream" else "attachment"
    nome = nome or "arquivo"
    ascii_ = nome.encode("ascii", "replace").decode().replace('"', "'").replace("\\", "_")
    cab = {"Content-Disposition": f"{modo}; filename=\"{ascii_}\"; filename*=UTF-8''{quote(nome)}",
           "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'; sandbox",
           **(cabecalhos or {})}
    if final == "text/plain":
        final = "text/plain; charset=utf-8"
    return Response(conteudo, media_type=final, headers=cab)


_INICIO_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def celula_segura(valor):
    """Pentest PT17: texto que começa com = + - @ vira fórmula ao abrir a exportação no Excel (pode buscar dados
    externos ou executar comando). Números continuam números; só texto recebe o apóstrofo de "trate como texto"."""
    if isinstance(valor, str) and valor.startswith(_INICIO_FORMULA):
        return "'" + valor
    return valor


def linha_segura(valores):
    """Lista (csv.writer) ou dicionário (csv.DictWriter): mantém o formato recebido."""
    if isinstance(valores, dict):
        return {k: celula_segura(v) for k, v in valores.items()}
    return [celula_segura(v) for v in valores]
