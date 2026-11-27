from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import Money, OrmModel
from app.database import get_db
from app.paginacao import Pagina, pagina
from app.modules.cadastros.models import Produto
from app.modules.core.models import Filial
from app.modules.seguranca.service import Contexto, get_ctx, get_filial, perm_rotas
from app.modules.estoque.models import Kardex, LocalEstoque, SaldoEstoque

router = APIRouter(prefix="/estoque", tags=["Estoque"], dependencies=[Depends(perm_rotas({
    "/estoque/locais": "EST_LOCAIS", "/estoque/saldos": "EST_CONSULTAS", "/estoque/kardex": "EST_CONSULTAS"}))])


class LocalIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=10)
    descricao: str = Field(min_length=1, max_length=80)
    ativo: bool = True


class LocalOut(LocalIn, OrmModel):
    id: int
    filial_id: int


class SaldoOut(OrmModel):
    produto_id: int
    produto_codigo: str
    produto_descricao: str
    unidade: str
    local_id: int
    local_descricao: str
    quantidade: Money
    custo_medio: Money
    valor: Money
    estoque_minimo: Money
    abaixo_minimo: bool
    reservado: Money = 0
    bloqueado: Money = 0
    disponivel: Money = 0


class KardexOut(OrmModel):
    id: int
    data: date
    tipo: str
    quantidade: Money
    custo_unitario: Money
    valor: Money
    saldo_quantidade: Money
    custo_medio: Money
    movimento_id: int | None
    estorno: bool
    historico: str


@router.get("/locais", response_model=list[LocalOut])
def listar_locais(filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    return db.scalars(select(LocalEstoque).where(LocalEstoque.filial_id == filial.id)
                      .order_by(LocalEstoque.codigo)).all()


@router.post("/locais", response_model=LocalOut, status_code=201)
def criar_local(dados: LocalIn, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    local = LocalEstoque(filial_id=filial.id, **dados.model_dump())
    db.add(local)
    db.commit()
    return local


@router.put("/locais/{id}", response_model=LocalOut)
def atualizar_local(id: int, dados: LocalIn, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    local = db.get(LocalEstoque, id)
    if local is None or local.filial_id != filial.id:
        raise HTTPException(404, "Local não encontrado")
    for campo, valor in dados.model_dump().items():
        setattr(local, campo, valor)
    db.commit()
    return local


@router.delete("/locais/{id}", status_code=204)
def excluir_local(id: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    local = db.get(LocalEstoque, id)
    if local is None or local.filial_id != filial.id:
        raise HTTPException(404, "Local não encontrado")
    db.delete(local)
    db.commit()


@router.get("/saldos", response_model=list[SaldoOut])
def saldos(q: str | None = None, local_id: int | None = None, somente_com_saldo: bool = True,
           abaixo_minimo: bool = False, pag: Pagina = Depends(pagina),
           ctx: Contexto = Depends(perm_rotas({"/estoque": "EST_CONSULTAS"})), db: Session = Depends(get_db)):
    stmt = (select(SaldoEstoque).join(LocalEstoque).join(Produto)
            .where(LocalEstoque.filial_id.in_(ctx.filiais_ids)).order_by(Produto.descricao))
    if q:
        stmt = stmt.where(Produto.descricao.ilike(f"%{q}%") | Produto.codigo.ilike(f"%{q}%"))
    if local_id:
        stmt = stmt.where(SaldoEstoque.local_id == local_id)
    if somente_com_saldo:
        stmt = stmt.where(SaldoEstoque.quantidade != 0)
    if abaixo_minimo:  # no SQL, para a paginação contar certo
        stmt = stmt.where(SaldoEstoque.quantidade < Produto.estoque_minimo)
    from app.modules.estoque import nucleo
    linhas = []
    for s in pag.aplicar(db, stmt):
        reservado = nucleo.quantidade_reservada(db, s.produto_id, s.local_id)
        bloqueado = nucleo.quantidade_bloqueada(db, s.produto_id, s.local_id)
        disponivel = s.quantidade - min(s.quantidade, reservado + bloqueado) if s.quantidade > 0 else s.quantidade
        abaixo = s.quantidade < s.produto.estoque_minimo
        linhas.append(SaldoOut(produto_id=s.produto_id, produto_codigo=s.produto.codigo,
                               produto_descricao=s.produto.descricao, unidade=s.produto.unidade,
                               local_id=s.local_id, local_descricao=s.local.descricao, quantidade=s.quantidade,
                               custo_medio=s.custo_medio, valor=s.valor, estoque_minimo=s.produto.estoque_minimo,
                               abaixo_minimo=abaixo, reservado=reservado, bloqueado=bloqueado,
                               disponivel=disponivel))
    return linhas


@router.get("/kardex", response_model=list[KardexOut])
def kardex(produto_id: int, local_id: int, de: date | None = None, ate: date | None = None,
           pag: Pagina = Depends(pagina), ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    # claude-2 — pentest PT19: o kardex (quantidades e custos) de qualquer local era lido por outra empresa
    local = db.get(LocalEstoque, local_id)
    if local is None or local.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Local não encontrado")
    stmt = select(Kardex).where(Kardex.produto_id == produto_id, Kardex.local_id == local_id)
    if de:
        stmt = stmt.where(Kardex.data >= de)
    if ate:
        stmt = stmt.where(Kardex.data <= ate)
    return pag.aplicar(db, stmt.order_by(Kardex.id))
