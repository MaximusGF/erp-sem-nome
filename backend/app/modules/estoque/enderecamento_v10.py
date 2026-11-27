"""Endereçamento dirigido (V10 pacote A — AUT-022 e V10-EST-02).

- Classe de armazenagem do produto (FRAGIL, PESADO, QUIMICO...) x classes permitidas no endereço: a sugestão e a
  validação de capacidade (`nucleo.validar_capacidade`) recusam endereço incompatível.
- `sequencia_rota` no endereço ordena a sugestão pela rota de coleta/armazenagem.
- Confirmação por leitura do código do endereço: se o lido difere do sugerido, exige motivo.
- Movimentação dirigida (celular): bipar origem, produto e destino; a transferência usa a regra de sempre
  (`wms.mover_no_endereco`: capacidade, bloqueio, quarentena e saldo travado).
"""
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.cadastros.models import Produto
from app.modules.estoque import nucleo, wms
from app.modules.estoque.leitura_v10 import endereco_por_leitura, produto_por_leitura
from app.modules.estoque.models import LocalEstoque
from app.modules.estoque.models_wms import Endereco, ProdutoWms
from app.modules.estoque.schemas_wms import MoverIn
from app.modules.seguranca.service import Contexto, perm

END = "EST_ENDERECOS"
router = APIRouter(prefix="/estoque", tags=["Estoque — endereçamento dirigido (V10)"])


def _norm(classes: list[str]) -> str | None:
    return ",".join(sorted({c.strip().upper() for c in classes if c.strip()})) or None


class ArmazenagemIn(BaseModel):
    classes_permitidas: list[str] = Field(default_factory=list, max_length=10)
    sequencia_rota: int | None = Field(default=None, ge=0, le=999999)


class ClasseIn(BaseModel):
    classe: str | None = Field(default=None, max_length=20)


def _local(db: Session, ctx: Contexto, local_id: int) -> LocalEstoque:
    local = db.get(LocalEstoque, local_id)
    if local is None or local.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Local não encontrado")
    return local


@router.put("/enderecos/{id}/armazenagem")
def configurar_endereco(id: int, dados: ArmazenagemIn, ctx: Contexto = Depends(perm(END, "alterar")),
                        db: Session = Depends(get_db)):
    e = db.get(Endereco, id)
    if e is None:
        raise HTTPException(404, "Endereço não encontrado")
    _local(db, ctx, e.local_id)
    e.classes_permitidas, e.sequencia_rota = _norm(dados.classes_permitidas), dados.sequencia_rota
    db.commit()
    return {"id": e.id, "codigo": e.codigo, "classes_permitidas": e.classes_permitidas,
            "sequencia_rota": e.sequencia_rota}


@router.put("/produtos/{produto_id}/classe-armazenagem")
def classe_do_produto(produto_id: int, dados: ClasseIn, ctx: Contexto = Depends(perm(END, "alterar")),
                      db: Session = Depends(get_db)):
    if db.get(Produto, produto_id) is None:
        raise HTTPException(404, "Produto não encontrado")
    c = db.get(ProdutoWms, produto_id)
    if c is None:
        c = ProdutoWms(produto_id=produto_id, controla_lote=False, controla_validade=False, controla_serie=False,
                       exige_inspecao=False, volume_unitario=0, dias_garantia=0)
        db.add(c)
    c.classe_armazenagem = (dados.classe or "").strip().upper() or None
    db.commit()
    return {"produto_id": produto_id, "classe_armazenagem": c.classe_armazenagem}


class ConfirmarIn(BaseModel):
    local_id: int
    produto_id: int
    quantidade: Decimal = Field(gt=0)
    codigo_lido: str = Field(min_length=1, max_length=40)
    motivo: str | None = Field(default=None, max_length=255)


@router.post("/enderecos/confirmar-leitura")
def confirmar_leitura(dados: ConfirmarIn, ctx: Contexto = Depends(perm(END, "consultar")),
                      db: Session = Depends(get_db)):
    _local(db, ctx, dados.local_id)
    lido = endereco_por_leitura(db, dados.local_id, dados.codigo_lido)
    sug = nucleo.sugerir_endereco(db, dados.local_id, dados.produto_id, dados.quantidade)
    if sug is not None and sug.id == lido.id:
        return {"conforme": True, "endereco_id": lido.id, "codigo": lido.codigo}
    if not (dados.motivo or "").strip():
        raise RegraNegocio(f"O endereço lido ({lido.codigo}) não é o sugerido ({sug.codigo if sug else 'nenhum'}): "
                           "informe o motivo para usar outro endereço")
    nucleo.validar_capacidade(db, lido, dados.produto_id, dados.quantidade)  # mesmas regras de classe/capacidade
    return {"conforme": False, "endereco_id": lido.id, "codigo": lido.codigo, "motivo": dados.motivo}


class MovimentoDirigidoIn(BaseModel):
    local_id: int
    origem_codigo: str = Field(min_length=1, max_length=40)
    produto_leitura: str = Field(min_length=1, max_length=40)
    destino_codigo: str = Field(min_length=1, max_length=40)
    quantidade: Decimal = Field(gt=0)
    lote_id: int | None = None
    motivo_destino_diferente: str | None = Field(default=None, max_length=255)


@router.post("/movimentacao-dirigida")
def movimentacao_dirigida(dados: MovimentoDirigidoIn, ctx: Contexto = Depends(perm(END, "movimentar")),
                          db: Session = Depends(get_db)):
    _local(db, ctx, dados.local_id)
    origem = endereco_por_leitura(db, dados.local_id, dados.origem_codigo)
    produto = produto_por_leitura(db, dados.produto_leitura)
    destino = endereco_por_leitura(db, dados.local_id, dados.destino_codigo)
    sug = nucleo.sugerir_endereco(db, dados.local_id, produto.id, dados.quantidade)
    if (sug is None or sug.id != destino.id) and not (dados.motivo_destino_diferente or "").strip():
        raise RegraNegocio(f"O destino lido ({destino.codigo}) não é o sugerido ({sug.codigo if sug else 'nenhum'}): "
                           "confirme com o motivo")
    wms.mover_no_endereco(db, origem, MoverIn(produto_id=produto.id, lote_id=dados.lote_id,
                                              endereco_destino_id=destino.id, quantidade=dados.quantidade),
                          ctx.usuario.id)
    db.commit()
    return {"ok": True, "origem": origem.codigo, "destino": destino.codigo, "produto": produto.codigo,
            "destino_sugerido": sug.codigo if sug else None}
