"""Apoio comum da Produção e MRP: parâmetros, trilha, validações e contabilização.

Integrações (sempre pelo serviço do outro módulo):
- estoque: `estoque.service.baixar`/`entrada`/`quantidade_disponivel`/`disponivel_a_prometer`/`custo_medio`;
  reserva dos componentes por `estoque.wms.criar_reserva`/`liberar_reserva`; lote do acabado por
  `estoque.wms.obter_ou_criar_lote`;
- contábil: `contabil.service.lancar` e `estornar_origem`;
- compras: `compras.service.salvar` (requisição de compra das necessidades do MRP).
"""
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Produto
from app.modules.core.models import Filial
from app.modules.estoque.models import LocalEstoque
from app.modules.producao.models import CentroTrabalho, EventoProducao, OrdemProducao, ParametroProducao


def evento(db: Session, documento_tipo: str, documento_id: int, acao: str, descricao: str, *,
           filial_id: int | None = None, usuario_id: int | None = None) -> None:
    db.add(EventoProducao(filial_id=filial_id, documento_tipo=documento_tipo, documento_id=documento_id, acao=acao,
                          descricao=descricao[:500], usuario_id=usuario_id or db.info.get("usuario_id")))


def coligada_da_filial(db: Session, filial_id: int) -> int:
    return db.get(Filial, filial_id).coligada_id


def parametros(db: Session, coligada_id: int) -> ParametroProducao:
    p = db.query(ParametroProducao).filter_by(coligada_id=coligada_id).one_or_none()
    if p is None:
        p = ParametroProducao(coligada_id=coligada_id, tolerancia_consumo=Decimal(10), tolerancia_producao=Decimal(10))
        db.add(p)
        db.flush()
    return p


def salvar_parametros(db: Session, coligada_id: int, dados) -> ParametroProducao:
    from app.modules.contabil import service as contabil
    p = parametros(db, coligada_id)
    for campo, valor in dados.model_dump().items():
        if campo.startswith("conta_"):
            valor = contabil.conta_da_coligada(db, valor, coligada_id, campo.replace("conta_", "").replace("_id", ""))
        setattr(p, campo, valor)
    db.flush()
    return p


def produto_valido(db: Session, produto_id: int | None, coligada_id: int, rotulo: str = "Produto") -> Produto:
    p = db.get(Produto, produto_id) if produto_id else None
    if p is None or not p.ativo or p.coligada_id not in (None, coligada_id):
        raise RegraNegocio(f"{rotulo} não encontrado ou inativo")
    if p.tipo != "PRODUTO" or not p.controla_estoque:
        raise RegraNegocio(f"{rotulo} {p.codigo} não é material de estoque")
    return p


def local_valido(db: Session, local_id: int | None, filial_id: int, rotulo: str = "Local de estoque") -> LocalEstoque:
    local = db.get(LocalEstoque, local_id) if local_id else None
    if local is None or local.filial_id != filial_id:
        raise RegraNegocio(f"{rotulo} não encontrado na filial")
    if not local.ativo:
        raise RegraNegocio(f"{rotulo} {local.codigo} inativo")
    return local


def centro_valido(db: Session, centro_id: int | None, filial_id: int, rotulo: str = "Centro de trabalho"
                  ) -> CentroTrabalho:
    c = db.get(CentroTrabalho, centro_id) if centro_id else None
    if c is None or c.filial_id != filial_id:
        raise RegraNegocio(f"{rotulo} não encontrado na filial")
    if not c.ativo:
        raise RegraNegocio(f"{rotulo} {c.codigo} inativo")
    return c


def centro_da_coligada(db: Session, centro_id: int, coligada_id: int) -> CentroTrabalho:
    c = db.get(CentroTrabalho, centro_id)
    if c is None or coligada_da_filial(db, c.filial_id) != coligada_id:
        raise RegraNegocio("Centro de trabalho não encontrado na coligada")
    if not c.ativo:
        raise RegraNegocio(f"Centro de trabalho {c.codigo} inativo")
    return c


def centro_custo_valido(db: Session, centro_custo_id: int | None, coligada_id: int) -> int | None:
    if centro_custo_id is None:
        return None
    from app.modules.contabil.models import CentroCusto
    cc = db.get(CentroCusto, centro_custo_id)
    if cc is None or cc.coligada_id != coligada_id:
        raise RegraNegocio("Centro de custo não encontrado na coligada")
    return cc.id


def lote_do_produto(db: Session, lote_id: int | None, produto_id: int, rotulo: str = "") -> int | None:
    if lote_id is None:
        return None
    from app.modules.estoque.models_wms import Lote
    lote = db.get(Lote, lote_id)
    if lote is None or lote.produto_id != produto_id:
        raise RegraNegocio(f"{rotulo}lote não é do produto")
    return lote.id


def contabilizar(db: Session, *, filial_id: int, data: date, historico: str, origem: str, origem_id: int,
                 debitos: list[tuple[int | None, Decimal]], creditos: list[tuple[int | None, Decimal]],
                 centro_custo_id: int | None = None):
    """Lança quando todas as contas com valor estão configuradas; sem configuração não contabiliza (como o estoque)."""
    from app.modules.contabil import service as contabil
    debitos = [(c, q(v)) for c, v in debitos if v and q(v) > 0]
    creditos = [(c, q(v)) for c, v in creditos if v and q(v) > 0]
    if not debitos or not creditos or any(c is None for c, _ in debitos + creditos):
        return None
    partidas = [contabil.PartidaDados(c, "D", v, centro_custo_id=centro_custo_id) for c, v in debitos]
    partidas += [contabil.PartidaDados(c, "C", v) for c, v in creditos]
    return contabil.lancar(db, data=data, historico=historico[:200], partidas=partidas, filial_id=filial_id,
                           origem=origem, origem_id=origem_id)


def estornar_contabil(db: Session, origem: str, origem_id: int, data: date | None = None) -> None:
    from app.modules.contabil import service as contabil
    contabil.estornar_origem(db, origem, origem_id, data or date.today())


def ordem_da_filial(db: Session, ordem_id: int | None, filial_id: int) -> OrdemProducao:
    op = db.get(OrdemProducao, ordem_id) if ordem_id else None
    if op is None or op.filial_id != filial_id:
        raise RegraNegocio("Ordem de produção não encontrada na filial")
    return op


def fmt(v: Decimal, casas: int = 4) -> str:
    s = f"{q(v or ZERO, casas):f}"
    return s.rstrip("0").rstrip(".") if "." in s else s
