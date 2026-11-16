"""Leitura de código (teclado-cunha ou câmera) resolvida no servidor — peça comum do WMS (V10 pacote A).

O leitor só digita um texto; aqui o texto vira produto (GTIN ou código) ou endereço (código). Código desconhecido
é sempre recusado (nunca soma nem move "no chute").
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.cadastros.models import Produto
from app.modules.estoque.models_wms import Endereco


def produto_por_leitura(db: Session, texto: str) -> Produto:
    t = (texto or "").strip()
    p = db.scalar(select(Produto).where(Produto.gtin == t).limit(1)) if t else None
    if p is None and t:
        p = db.scalar(select(Produto).where(Produto.codigo == t).limit(1))
    if p is None:
        raise RegraNegocio(f"Código lido '{t}' não corresponde a nenhum produto (GTIN ou código)")
    return p


def endereco_por_leitura(db: Session, local_id: int, texto: str) -> Endereco:
    t = (texto or "").strip().upper()
    e = db.scalar(select(Endereco).where(Endereco.local_id == local_id, Endereco.codigo == t)) if t else None
    if e is None:
        raise RegraNegocio(f"Endereço '{t}' não existe neste local")
    return e
