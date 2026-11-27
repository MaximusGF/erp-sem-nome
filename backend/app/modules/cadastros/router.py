from fastapi import APIRouter
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.crud import crud_router
from app.modules.cadastros import models as m
from app.modules.cadastros import schemas as s
from app.modules.seguranca.service import Contexto

router = APIRouter(prefix="/cadastros")


def _registrar(model, schema_in, schema_out, prefix, recurso, busca=(), filtros_bool=(), ordem=None,
               escopo=False, validar=None, escopo_registro=None, grupo=True):
    router.include_router(crud_router(model=model, schema_in=schema_in, schema_out=schema_out, prefix=prefix,
                                      tag="Cadastros", recurso=recurso, busca=busca, filtros_bool=filtros_bool,
                                      ordem=ordem, escopo_coligada=escopo, grupo=grupo, validar=validar,
                                      escopo_registro=escopo_registro))


def _escopo_clientes() -> dict:
    """Escopo por registro dos clientes: o vendedor vê os clientes do perfil comercial ou da carteira vigente dele.
    Parceiro que não é cliente (só fornecedor) não é filtrado."""
    from sqlalchemy import or_, select

    from app.modules.cadastros.mestres_models import PerfilCliente
    from app.modules.comercial import service as comercial

    def clausula(vendedores: list[int]):
        return or_(m.Parceiro.eh_cliente.is_(False),
                   m.Parceiro.id.in_(select(PerfilCliente.parceiro_id).where(PerfilCliente.vendedor_id.in_(vendedores))),
                   m.Parceiro.id.in_(comercial.clientes_dos_vendedores(vendedores)))
    return {"vendedor_id": clausula}


def _visivel(obj, ctx: Contexto) -> bool:
    return obj is not None and getattr(obj, "coligada_id", None) in (None, ctx.coligada.id)


def _validar_amarracao(db: Session, ctx: Contexto, obj: m.ProdutoFornecedor) -> None:
    parceiro, produto = db.get(m.Parceiro, obj.parceiro_id), db.get(m.Produto, obj.produto_id)
    if not _visivel(parceiro, ctx) or not parceiro.eh_fornecedor:
        raise RegraNegocio("Fornecedor inválido para a coligada")
    if not _visivel(produto, ctx):
        raise RegraNegocio("Produto inválido para a coligada")


def _validar_parceiro(db: Session, ctx: Contexto, obj: m.Parceiro) -> None:
    from app.modules.financeiro.credito_v5 import validar_parceiro_limite
    validar_parceiro_limite(db, ctx, obj)  # v5 08-03: limite só sobe por solicitação aprovada


_registrar(m.Parceiro, s.ParceiroIn, s.ParceiroOut, "/parceiros", "CAD_PARCEIROS",
           ("nome", "nome_fantasia", "cpf_cnpj"), ("eh_cliente", "eh_fornecedor", "ativo"), m.Parceiro.nome, True,
           escopo_registro=("CLIENTES", _escopo_clientes), validar=_validar_parceiro)
_registrar(m.GrupoParceiro, s.CodigoDescricaoIn, s.CodigoDescricaoOut, "/grupos-parceiro", "CAD_AUXILIARES",
           ("codigo", "descricao"))
_registrar(m.Regiao, s.CodigoDescricaoIn, s.CodigoDescricaoOut, "/regioes", "CAD_AUXILIARES", ("codigo", "descricao"))
_registrar(m.Produto, s.ProdutoIn, s.ProdutoOut, "/produtos", "CAD_PRODUTOS", ("codigo", "descricao", "gtin"),
           ("ativo",), m.Produto.descricao, True)
_registrar(m.GrupoEstoque, s.CodigoDescricaoIn, s.CodigoDescricaoOut, "/grupos-estoque", "CAD_PRODUTOS",
           ("codigo", "descricao"))
_registrar(m.ProdutoFornecedor, s.ProdutoFornecedorIn, s.ProdutoFornecedorOut, "/produtos-fornecedor", "CAD_PRODUTOS",
           ("codigo_fornecedor",), validar=_validar_amarracao, grupo=False)  # segue o produto e o parceiro
_registrar(m.CondicaoPagamento, s.CondicaoPagamentoIn, s.CondicaoPagamentoOut, "/condicoes-pagamento",
           "CAD_AUXILIARES", ("codigo", "descricao"), ("ativo",), escopo=True)
_registrar(m.NaturezaFinanceira, s.NaturezaIn, s.NaturezaOut, "/naturezas", "CAD_AUXILIARES", ("codigo", "descricao"),
           ("ativo",), m.NaturezaFinanceira.codigo, True)
_registrar(m.Vendedor, s.VendedorIn, s.VendedorOut, "/vendedores", "CAD_AUXILIARES", ("nome",), ("ativo",),
           m.Vendedor.nome, True)
