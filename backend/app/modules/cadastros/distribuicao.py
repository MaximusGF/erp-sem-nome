"""Distribuição dos cadastros do grupo entre as empresas (decisão do usuário em 27/11/2026, pentest PT10).

Cada empresa vê e mexe só nos próprios cadastros; o que já existia ficou "do grupo" (coligada vazia), visível a todas e
alterável só pelo administrador. Aqui o ADMINISTRADOR GERAL decide, cadastro a cadastro (ou em lote), se ele continua do
grupo ou passa a ser de uma empresa — e pode devolver ao grupo. Ninguém mais distribui.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.seguranca.service import Contexto, get_ctx

router = APIRouter(prefix="/grupo/distribuicao", tags=["Cadastros do grupo"])


def _entidades() -> dict:
    """chave → (nome na tela, modelo, coluna exibida). Só cadastros com a regra do grupo (`app/grupo.py`)."""
    from app.modules.cadastros import mestres_models as mm
    from app.modules.cadastros import models as m
    from app.modules.financeiro.models import TipoDocumento
    from app.modules.fiscal.models import RegraFiscal
    from app.modules.folha.models import Cargo, Departamento
    from app.modules.movimentos.models import TipoMovimento
    from app.modules.seguranca.models import Perfil
    return {
        "parceiros": ("Clientes e fornecedores", m.Parceiro, m.Parceiro.nome),
        "produtos": ("Produtos", m.Produto, m.Produto.descricao),
        "vendedores": ("Vendedores", m.Vendedor, m.Vendedor.nome),
        "condicoes-pagamento": ("Condições de pagamento", m.CondicaoPagamento, m.CondicaoPagamento.descricao),
        "naturezas": ("Naturezas financeiras", m.NaturezaFinanceira, m.NaturezaFinanceira.descricao),
        "grupos-parceiro": ("Grupos de parceiro", m.GrupoParceiro, m.GrupoParceiro.descricao),
        "regioes": ("Regiões", m.Regiao, m.Regiao.descricao),
        "grupos-estoque": ("Grupos de estoque", m.GrupoEstoque, m.GrupoEstoque.descricao),
        "marcas": ("Marcas de produto", mm.Marca, mm.Marca.nome),
        "familias": ("Famílias de produto", mm.FamiliaProduto, mm.FamiliaProduto.nome),
        "colecoes": ("Coleções", mm.Colecao, mm.Colecao.nome),
        "tipos-documento": ("Tipos de documento financeiro", TipoDocumento, TipoDocumento.descricao),
        "regras-fiscais": ("Regras fiscais", RegraFiscal, RegraFiscal.descricao),
        "departamentos": ("Departamentos", Departamento, Departamento.descricao),
        "cargos": ("Cargos", Cargo, Cargo.descricao),
        "tipos-movimento": ("Tipos de movimento", TipoMovimento, TipoMovimento.descricao),
        "perfis": ("Perfis de acesso", Perfil, Perfil.nome),
    }


def _admin(ctx: Contexto = Depends(get_ctx)) -> Contexto:
    if not ctx.usuario.admin:
        raise HTTPException(403, "Só o administrador geral distribui os cadastros entre as empresas")
    return ctx


def _entidade(chave: str):
    e = _entidades().get(chave)
    if e is None:
        raise HTTPException(404, "Tipo de cadastro não encontrado")
    return e


@router.get("")
def resumo(ctx: Contexto = Depends(_admin), db: Session = Depends(get_db)):
    """Por tipo de cadastro: quantos são do grupo e quantos de cada empresa."""
    saida = []
    for chave, (nome, model, _) in _entidades().items():
        contagem = dict(db.execute(select(model.coligada_id, func.count()).group_by(model.coligada_id)).all())
        saida.append({"entidade": chave, "nome": nome, "do_grupo": contagem.pop(None, 0),
                      "por_empresa": [{"coligada_id": k, "quantidade": v} for k, v in sorted(contagem.items())]})
    return saida


@router.get("/{entidade}")
def listar(entidade: str, situacao: str = Query("GRUPO", pattern="^(GRUPO|EMPRESA|TODOS)$"),
           coligada_id: int | None = None, q: str | None = Query(None, max_length=80),
           limite: int = Query(200, ge=1, le=1000), ctx: Contexto = Depends(_admin), db: Session = Depends(get_db)):
    _, model, rotulo = _entidade(entidade)
    stmt = select(model.id, rotulo, model.coligada_id)
    if situacao == "GRUPO":
        stmt = stmt.where(model.coligada_id.is_(None))
    elif situacao == "EMPRESA":
        stmt = stmt.where(model.coligada_id.is_not(None) if coligada_id is None else model.coligada_id == coligada_id)
    if q:
        filtros = [rotulo.ilike(f"%{q}%")] + ([model.codigo.ilike(f"%{q}%")] if hasattr(model, "codigo") else [])
        stmt = stmt.where(or_(*filtros))
    return [{"id": i, "descricao": d, "coligada_id": c}
            for i, d, c in db.execute(stmt.order_by(rotulo).limit(limite))]


class DistribuirIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=1000)
    coligada_id: int | None = None  # null = devolve ao grupo


@router.put("/{entidade}")
def distribuir(entidade: str, dados: DistribuirIn, ctx: Contexto = Depends(_admin), db: Session = Depends(get_db)):
    from app.modules.core.models import Coligada
    _, model, _ = _entidade(entidade)
    if dados.coligada_id is not None and db.get(Coligada, dados.coligada_id) is None:
        raise HTTPException(422, "Empresa não encontrada")
    achados = list(db.scalars(select(model).where(model.id.in_(set(dados.ids)))))
    faltando = sorted(set(dados.ids) - {o.id for o in achados})
    if faltando:
        raise HTTPException(404, f"Registros não encontrados: {faltando[:20]}")
    for o in achados:
        o.coligada_id = dados.coligada_id
    db.commit()
    return {"entidade": entidade, "alterados": len(achados), "coligada_id": dados.coligada_id}
