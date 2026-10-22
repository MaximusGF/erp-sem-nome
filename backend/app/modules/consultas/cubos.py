"""Cubos de análise (modelo do TOTVS Analytics do RM BackOffice): fatos x dimensões x medidas.

A consulta é montada só com expressões declaradas aqui (sem SQL livre), agrupando pelas dimensões
escolhidas e somando as medidas, sempre limitada à coligada e às filiais permitidas do usuário.
"""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Callable

from sqlalchemy import and_, case, distinct, func, literal, or_, select
from sqlalchemy.orm import Session, aliased

from app.common import RegraNegocio
from app.modules.cadastros.models import (
    CondicaoPagamento, GrupoEstoque, GrupoParceiro, NaturezaFinanceira, Parceiro, Produto, Regiao, Vendedor,
)
from app.modules.contabil.models import CentroCusto, Lancamento, OrcamentoContabil, Partida, PlanoConta
from app.modules.core.models import Coligada, Filial
from app.modules.estoque.models import LocalEstoque, SaldoEstoque
from app.modules.financeiro.models import Baixa, ContaBancaria, TipoDocumento, Titulo
from app.modules.movimentos.models import Movimento, MovimentoItem, TipoMovimento


@dataclass
class Cubo:
    chave: str
    nome: str
    descricao: str
    recurso: str
    fonte: Callable  # (filiais, coligada_id) -> (from_clause, [condições])
    dimensoes: dict[str, tuple[str, object]]
    medidas: dict[str, tuple[str, object, str]]  # rótulo, expressão agregada, formato
    data: object  # coluna de data usada no filtro de período
    padrao: dict = field(default_factory=dict)


def _datas(prefixo: str, rotulo: str, coluna) -> dict:
    return {f"{prefixo}_ano": (f"{rotulo} (ano)", func.extract("year", coluna)),
            f"{prefixo}_mes": (f"{rotulo} (mês)", func.extract("month", coluna)),
            f"{prefixo}_dia": (rotulo, coluna)}


# ---- Movimentos (faturamento, compras, pedidos, devoluções) -------------------------

M, T, I, P = Movimento, TipoMovimento, MovimentoItem, Produto
PARC = aliased(Parceiro)
FIL = aliased(Filial)


def _fonte_mov(*condicoes):
    def fonte(filiais, coligada_id):
        origem = (I.__table__.join(M.__table__, I.movimento_id == M.id).join(T.__table__, M.tipo_id == T.id)
                  .join(P.__table__, I.produto_id == P.id).join(FIL, M.filial_id == FIL.id)
                  .outerjoin(PARC, M.parceiro_id == PARC.id)
                  .outerjoin(Regiao.__table__, PARC.regiao_id == Regiao.id)
                  .outerjoin(GrupoParceiro.__table__, PARC.grupo_id == GrupoParceiro.id)
                  .outerjoin(Vendedor.__table__, M.vendedor_id == Vendedor.id)
                  .outerjoin(GrupoEstoque.__table__, P.grupo_id == GrupoEstoque.id)
                  .outerjoin(CondicaoPagamento.__table__, M.condicao_pagamento_id == CondicaoPagamento.id))
        return origem, [M.filial_id.in_(filiais), *condicoes]
    return fonte


def _dims_mov(papel: str) -> dict:
    return {
        "filial": ("Filial", FIL.nome_fantasia), **_datas("emissao", "Emissão", M.data_emissao),
        "parceiro": (papel, PARC.nome), "uf": ("UF", PARC.uf), "cidade": ("Cidade", PARC.cidade),
        "regiao": ("Região", Regiao.descricao), "grupo_parceiro": (f"Grupo de {papel.lower()}", GrupoParceiro.descricao),
        "vendedor": ("Vendedor", Vendedor.nome), "produto": ("Produto", P.descricao),
        "codigo_produto": ("Código do produto", P.codigo), "grupo_estoque": ("Grupo de estoque", GrupoEstoque.descricao),
        "unidade": ("Unidade de medida", P.unidade), "cfop": ("CFOP", I.cfop), "tipo_movimento": ("Tipo de movimento", T.descricao),
        "condicao_pagamento": ("Condição de pagamento", CondicaoPagamento.descricao), "status": ("Status", M.status),
        "documento": ("Número do documento", M.numero),
    }


CUSTO = I.quantidade * I.custo_unitario
MEDIDAS_NOTA = {
    "quantidade": ("Quantidade", func.sum(I.quantidade), "numero"),
    "valor_bruto": ("Valor bruto", func.sum(I.valor_bruto), "moeda"),
    "desconto": ("Desconto", func.sum(I.valor_desconto), "moeda"),
    "valor_total": ("Valor total", func.sum(I.valor_total), "moeda"),
    "icms": ("ICMS", func.sum(I.valor_icms), "moeda"),
    "icms_st": ("ICMS-ST", func.sum(I.valor_icms_st), "moeda"),
    "ipi": ("IPI", func.sum(I.valor_ipi), "moeda"),
    "pis": ("PIS", func.sum(I.valor_pis), "moeda"),
    "cofins": ("COFINS", func.sum(I.valor_cofins), "moeda"),
    "custo": ("Custo (CMV)", func.sum(CUSTO), "moeda"),
    "documentos": ("Documentos", func.count(distinct(M.id)), "numero"),
}
MARGEM = ("Margem bruta", func.sum(I.valor_bruto - I.valor_desconto - I.valor_icms - I.valor_pis - I.valor_cofins - CUSTO),
          "moeda")
PENDENTE = case((M.status.in_(["ABERTO", "APROVADO", "ATENDIDO_PARCIAL"]), I.quantidade - I.quantidade_atendida),
                else_=0)
MEDIDAS_PEDIDO = {
    "quantidade": ("Quantidade pedida", func.sum(I.quantidade), "numero"),
    "atendida": ("Quantidade atendida", func.sum(I.quantidade_atendida), "numero"),
    "pendente": ("Quantidade pendente", func.sum(PENDENTE), "numero"),
    "valor_total": ("Valor total", func.sum(I.valor_total), "moeda"),
    "valor_pendente": ("Valor pendente", func.sum(PENDENTE * I.preco_unitario), "moeda"),
    "documentos": ("Pedidos", func.count(distinct(M.id)), "numero"),
}
NOTA_OK = (M.status == "CONCLUIDO",)


def _cubos_movimento() -> list[Cubo]:
    venda = (T.classe == "VENDA",)
    compra = (T.classe == "COMPRA",)
    return [
        Cubo("faturamento", "Faturamento (notas de saída)", "Itens das notas fiscais de venda concluídas", "MOV_VENDA",
             _fonte_mov(*venda, T.efeito_fiscal == "SAIDA", T.devolucao.is_(False), *NOTA_OK), _dims_mov("Cliente"),
             {**MEDIDAS_NOTA, "margem": MARGEM}, M.data_emissao, {"linhas": ["emissao_mes"], "medidas": ["valor_total"]}),
        Cubo("devolucoes_venda", "Devoluções de vendas", "Notas de devolução de clientes", "MOV_VENDA",
             _fonte_mov(*venda, T.devolucao.is_(True), *NOTA_OK), _dims_mov("Cliente"), MEDIDAS_NOTA, M.data_emissao),
        Cubo("pedidos_venda", "Pedidos de venda", "Itens de pedidos de venda (quantidades pedidas/atendidas)", "MOV_VENDA",
             _fonte_mov(*venda, T.tipo_destino_id.is_not(None), M.status != "CANCELADO"), _dims_mov("Cliente"),
             MEDIDAS_PEDIDO, M.data_emissao),
        Cubo("compras", "Compras (notas de entrada)", "Itens das notas fiscais de compra", "MOV_COMPRA",
             _fonte_mov(*compra, T.efeito_fiscal == "ENTRADA", T.devolucao.is_(False), *NOTA_OK),
             _dims_mov("Fornecedor"), MEDIDAS_NOTA, M.data_entrada_saida),
        Cubo("devolucoes_compra", "Devoluções de compras", "Notas de devolução a fornecedores", "MOV_COMPRA",
             _fonte_mov(*compra, T.devolucao.is_(True), *NOTA_OK), _dims_mov("Fornecedor"), MEDIDAS_NOTA,
             M.data_emissao),
        Cubo("pedidos_compra", "Pedidos de compra", "Itens de pedidos de compra", "MOV_COMPRA",
             _fonte_mov(*compra, T.tipo_destino_id.is_not(None), M.status != "CANCELADO"), _dims_mov("Fornecedor"),
             MEDIDAS_PEDIDO, M.data_emissao),
    ]


# ---- Financeiro ------------------------------------------------------------------------

TT = Titulo
PT = aliased(Parceiro)
FT = aliased(Filial)


def _fonte_titulos(tipo: str):
    def fonte(filiais, coligada_id):
        origem = (TT.__table__.join(PT, TT.parceiro_id == PT.id).join(FT, TT.filial_id == FT.id)
                  .outerjoin(NaturezaFinanceira.__table__, TT.natureza_id == NaturezaFinanceira.id)
                  .outerjoin(TipoDocumento.__table__, TT.tipo_documento_id == TipoDocumento.id)
                  .outerjoin(Regiao.__table__, PT.regiao_id == Regiao.id))
        return origem, [TT.filial_id.in_(filiais), TT.tipo == tipo]
    return fonte


def _dims_titulo(papel: str) -> dict:
    return {
        "filial": ("Filial", FT.nome_fantasia), "status": ("Status", TT.status), "origem": ("Origem", TT.origem),
        **_datas("vencimento", "Vencimento", TT.vencimento), **_datas("emissao", "Emissão", TT.emissao),
        **_datas("previsao", "Previsão de baixa", TT.data_previsao_baixa), **_datas("baixa", "Baixa", TT.data_baixa),
        "parceiro": (papel, PT.nome), "uf": ("UF", PT.uf), "regiao": ("Região", Regiao.descricao),
        "natureza": ("Natureza", NaturezaFinanceira.descricao), "tipo_documento": ("Espécie do documento",
                                                                                  TipoDocumento.descricao),
    }


def _medidas_titulo() -> dict:
    vencido = case((and_(TT.status.in_(["ABERTO", "PARCIAL"]), TT.vencimento < func.current_date()), TT.saldo),
                   else_=0)
    return {
        "quantidade": ("Títulos", func.count(TT.id), "numero"), "valor": ("Valor original", func.sum(TT.valor), "moeda"),
        "saldo": ("Saldo em aberto", func.sum(TT.saldo), "moeda"), "vencido": ("Saldo vencido", func.sum(vencido), "moeda"),
        "baixado": ("Valor baixado", func.sum(TT.valor_baixado), "moeda"),
        "juros": ("Juros e multa recebidos/pagos", func.sum(TT.juros_baixados + TT.multa_baixada), "moeda"),
        "desconto": ("Descontos", func.sum(TT.desconto_baixado), "moeda"),
    }


B = Baixa


def _fonte_baixas(tipo: str):
    def fonte(filiais, coligada_id):
        origem = (B.__table__.join(TT.__table__, B.titulo_id == TT.id).join(PT, TT.parceiro_id == PT.id)
                  .join(FT, TT.filial_id == FT.id)
                  .outerjoin(ContaBancaria.__table__, B.conta_bancaria_id == ContaBancaria.id)
                  .outerjoin(NaturezaFinanceira.__table__, TT.natureza_id == NaturezaFinanceira.id)
                  .outerjoin(TipoDocumento.__table__, TT.tipo_documento_id == TipoDocumento.id))
        return origem, [TT.filial_id.in_(filiais), TT.tipo == tipo, B.estornada.is_(False)]
    return fonte


def _dims_baixa(papel: str) -> dict:
    return {
        "filial": ("Filial", FT.nome_fantasia), **_datas("baixa", "Data da baixa", B.data),
        **_datas("vencimento", "Vencimento", TT.vencimento), "parceiro": (papel, PT.nome),
        "banco": ("Conta/caixa", ContaBancaria.descricao), "forma": ("Forma de pagamento", B.forma_pagamento),
        "tipo_baixa": ("Tipo de baixa", B.tipo), "natureza": ("Natureza", NaturezaFinanceira.descricao),
        "tipo_documento": ("Espécie do documento", TipoDocumento.descricao),
    }


MEDIDAS_BAIXA = {
    "quantidade": ("Baixas", func.count(B.id), "numero"), "valor": ("Principal", func.sum(B.valor), "moeda"),
    "juros": ("Juros", func.sum(B.juros), "moeda"), "multa": ("Multa", func.sum(B.multa), "moeda"),
    "desconto": ("Desconto", func.sum(B.desconto), "moeda"),
    "movimento": ("Valor movimentado", func.sum(B.valor_movimento), "moeda"),
}


def _cubos_financeiro() -> list[Cubo]:
    return [
        Cubo("recebimentos", "Recebimentos (contas a receber)", "Títulos a receber", "FIN_TITULOS",
             _fonte_titulos("RECEBER"), _dims_titulo("Cliente"), _medidas_titulo(), TT.vencimento,
             {"linhas": ["vencimento_mes"], "medidas": ["saldo"]}),
        Cubo("pagamentos", "Pagamentos (contas a pagar)", "Títulos a pagar", "FIN_TITULOS", _fonte_titulos("PAGAR"),
             _dims_titulo("Fornecedor"), _medidas_titulo(), TT.vencimento),
        Cubo("recebimentos_baixados", "Recebimentos baixados", "Baixas de títulos a receber", "FIN_TITULOS",
             _fonte_baixas("RECEBER"), _dims_baixa("Cliente"), MEDIDAS_BAIXA, B.data),
        Cubo("pagamentos_baixados", "Pagamentos baixados", "Baixas de títulos a pagar", "FIN_TITULOS",
             _fonte_baixas("PAGAR"), _dims_baixa("Fornecedor"), MEDIDAS_BAIXA, B.data),
    ]


# ---- Contabilidade, orçamento e estoque ---------------------------------------------------

L, PA, PC = Lancamento, Partida, PlanoConta
FL = aliased(Filial)


def _fonte_contabil(filiais, coligada_id):
    origem = (PA.__table__.join(L.__table__, PA.lancamento_id == L.id).join(PC.__table__, PA.conta_id == PC.id)
              .join(Coligada.__table__, L.coligada_id == Coligada.id)
              .outerjoin(FL, L.filial_id == FL.id).outerjoin(CentroCusto.__table__, PA.centro_custo_id == CentroCusto.id))
    return origem, [L.coligada_id == coligada_id, or_(L.filial_id.in_(filiais), L.filial_id.is_(None))]


def _fonte_orcamento(filiais, coligada_id):
    origem = OrcamentoContabil.__table__.join(PC.__table__, OrcamentoContabil.conta_id == PC.id)
    return origem, [OrcamentoContabil.coligada_id == coligada_id]


def _fonte_estoque(filiais, coligada_id):
    LE = LocalEstoque
    origem = (SaldoEstoque.__table__.join(P.__table__, SaldoEstoque.produto_id == P.id)
              .join(LE.__table__, SaldoEstoque.local_id == LE.id).join(FIL, LE.filial_id == FIL.id)
              .outerjoin(GrupoEstoque.__table__, P.grupo_id == GrupoEstoque.id))
    return origem, [LE.filial_id.in_(filiais)]


DEBITO = case((PA.tipo == "D", PA.valor), else_=0)
CREDITO = case((PA.tipo == "C", PA.valor), else_=0)


def _cubos_diversos() -> list[Cubo]:
    return [
        Cubo("contabilidade", "Contabilidade", "Partidas dos lançamentos contábeis", "CTB_RELATORIOS", _fonte_contabil,
             {"coligada": ("Coligada", Coligada.nome_fantasia), "filial": ("Filial", FL.nome_fantasia),
              **_datas("data", "Data", L.data), "conta": ("Conta contábil", PC.codigo),
              "conta_descricao": ("Descrição da conta", PC.descricao), "grupo": ("Grupo", PC.grupo),
              "linha_dre": ("Linha da DRE", PC.grupo_dre), "centro_custo": ("Centro de custo", CentroCusto.descricao),
              "origem": ("Origem", L.origem), "historico": ("Histórico contábil", L.historico)},
             {"debito": ("Débito", func.sum(DEBITO), "moeda"), "credito": ("Crédito", func.sum(CREDITO), "moeda"),
              "saldo": ("Saldo (D - C)", func.sum(DEBITO - CREDITO), "moeda"),
              "lancamentos": ("Lançamentos", func.count(distinct(L.id)), "numero")}, L.data,
             {"linhas": ["grupo"], "medidas": ["debito", "credito"]}),
        Cubo("orcamento_contabil", "Orçamento contábil", "Valores orçados por conta e mês", "CTB_ORCAMENTO",
             _fonte_orcamento, {"conta": ("Conta contábil", PC.codigo), "conta_descricao": ("Descrição", PC.descricao),
                                "ano": ("Ano", OrcamentoContabil.ano), "mes": ("Mês", OrcamentoContabil.mes)},
             {"orcado": ("Orçado", func.sum(OrcamentoContabil.valor), "moeda")}, None),
        Cubo("estoque", "Posição de estoque", "Saldo atual por produto e local", "EST_CONSULTAS", _fonte_estoque,
             {"filial": ("Filial", FIL.nome_fantasia), "local": ("Local", LocalEstoque.descricao),
              "produto": ("Produto", P.descricao), "codigo_produto": ("Código", P.codigo),
              "grupo_estoque": ("Grupo de estoque", GrupoEstoque.descricao), "unidade": ("Unidade", P.unidade)},
             {"quantidade": ("Quantidade", func.sum(SaldoEstoque.quantidade), "numero"),
              "valor": ("Valor (custo médio)", func.sum(SaldoEstoque.quantidade * SaldoEstoque.custo_medio), "moeda"),
              "produtos": ("Produtos", func.count(distinct(P.id)), "numero")}, None),
    ]


CUBOS: dict[str, Cubo] = {c.chave: c for c in _cubos_movimento() + _cubos_financeiro() + _cubos_diversos()}

OPERADORES = ("=", "!=", "in", "contem", ">", ">=", "<", "<=")


def _numero(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, date):
        return v.isoformat()
    return v


def consultar(db: Session, cubo: Cubo, filiais: list[int], coligada_id: int, linhas: list[str], colunas: list[str],
              medidas: list[str], filtros: list[dict], data_de: date | None, data_ate: date | None,
              limite: int = 20000) -> dict:
    dims = list(dict.fromkeys(linhas + colunas))
    for d in dims:
        if d not in cubo.dimensoes:
            raise RegraNegocio(f"Dimensão inválida: {d}")
    if not medidas:
        raise RegraNegocio("Escolha ao menos uma medida")
    for m in medidas:
        if m not in cubo.medidas:
            raise RegraNegocio(f"Medida inválida: {m}")
    origem, condicoes = cubo.fonte(filiais, coligada_id)
    if cubo.data is not None:
        if data_de:
            condicoes.append(cubo.data >= data_de)
        if data_ate:
            condicoes.append(cubo.data <= data_ate)
    for f in filtros:
        dim, op, valores = f.get("dimensao"), f.get("operador", "="), f.get("valores") or []
        if dim not in cubo.dimensoes or op not in OPERADORES or not valores:
            raise RegraNegocio(f"Filtro inválido: {f}")
        expr = cubo.dimensoes[dim][1]
        v = valores[0]
        condicoes.append({"=": lambda: expr == v, "!=": lambda: expr != v, "in": lambda: expr.in_(valores),
                          "contem": lambda: expr.ilike(f"%{v}%"), ">": lambda: expr > v, ">=": lambda: expr >= v,
                          "<": lambda: expr < v, "<=": lambda: expr <= v}[op]())
    colunas_sel = [cubo.dimensoes[d][1].label(d) for d in dims] + [cubo.medidas[m][1].label(m) for m in medidas]
    stmt = select(*colunas_sel).select_from(origem).where(*condicoes)
    if dims:
        exprs = [cubo.dimensoes[d][1] for d in dims]
        stmt = stmt.group_by(*exprs).order_by(*exprs)
    else:
        stmt = stmt.add_columns(literal(1).label("_total"))
    resultado = db.execute(stmt.limit(limite + 1)).mappings().all()
    registros = [{k: _numero(v) for k, v in r.items() if k != "_total"} for r in resultado[:limite]]
    return {"cubo": cubo.chave, "dimensoes": dims, "linhas": linhas, "colunas": colunas, "medidas": medidas,
            "rotulos": {**{d: cubo.dimensoes[d][0] for d in dims}, **{m: cubo.medidas[m][0] for m in medidas}},
            "formatos": {m: cubo.medidas[m][2] for m in medidas}, "registros": registros,
            "truncado": len(resultado) > limite}
