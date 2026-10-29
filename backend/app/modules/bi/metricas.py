"""Catálogo de métricas do BI: cada métrica sabe calcular o valor e listar os documentos de origem.

Todas as consultas são somente leitura, sobre as tabelas dos módulos, e sempre limitadas ao escopo
(coligada ativa e filiais permitidas ao usuário). Há dois tipos de métrica:

- **fluxo** — soma no período (faturamento, recebimentos, CMV...): admite série mensal e previsão;
- **posição** — fotografia na data de corte ou no momento (saldo a receber, estoque, headcount...).

O rastreio (drill-down) devolve, para o mesmo filtro do valor, a lista de documentos com o link para a tela
de origem, de modo que a soma dos documentos confere com o número do indicador.
"""
from calendar import monthrange
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Parceiro
from app.modules.movimentos.models import Movimento, MovimentoItem, TipoMovimento

M, T, I = Movimento, TipoMovimento, MovimentoItem
PEDIDO_PENDENTE = ("ABERTO", "APROVADO", "ATENDIDO_PARCIAL")


@dataclass
class Escopo:
    coligada_id: int
    filiais: list[int]

    def __post_init__(self):
        self.filiais = list(self.filiais) or [0]  # lista vazia nunca vira "todas"


@dataclass
class Metrica:
    codigo: str
    nome: str
    modulo: str
    unidade: str  # MOEDA | PERCENTUAL | NUMERO | DIAS
    recursos: tuple[str, ...]  # permissões de consulta exigidas para ver o número
    fonte: str  # tabelas/serviço de origem
    formula: str  # explicação do cálculo
    posicao: bool
    valor: Callable[[Session, Escopo, date, date], Decimal]
    documentos: Callable[[Session, Escopo, date, date, int], list[dict]] | None = None


def _doc(tipo: str, id_: int | None, documento: str, data, parceiro: str | None, valor, link: str,
         detalhe: str = "") -> dict:
    return {"tipo": tipo, "id": id_, "documento": documento, "data": data, "parceiro": parceiro,
            "valor": float(q(Decimal(valor or 0))), "link": link, "detalhe": detalhe}


def _soma(db: Session, stmt) -> Decimal:
    return q(Decimal(db.scalar(stmt) or 0))


def _div(a: Decimal, b: Decimal, fator: int = 1) -> Decimal:
    return q(a * fator / b) if b else ZERO


# ---- Vendas, fiscal e compras (movimentos) ---------------------------------------------------------------------

def _filtro_notas(esc: Escopo, classe: str, efeito: str, devolucao: bool, ini: date, fim: date, data=M.data_emissao):
    return [M.filial_id.in_(esc.filiais), T.classe == classe, T.efeito_fiscal == efeito,
            T.devolucao.is_(devolucao), M.status == "CONCLUIDO", data >= ini, data <= fim]


def _valor_notas(classe, efeito, devolucao, data=M.data_emissao, coluna=M.valor_total):
    def valor(db, esc, ini, fim):
        return _soma(db, select(func.sum(coluna)).select_from(M).join(T, M.tipo_id == T.id)
                     .where(*_filtro_notas(esc, classe, efeito, devolucao, ini, fim, data)))
    return valor


def _docs_notas(classe, efeito, devolucao, data=M.data_emissao, coluna=M.valor_total, rotulo="NF"):
    def documentos(db, esc, ini, fim, limite):
        stmt = (select(M.id, M.numero, M.serie, data, Parceiro.nome, coluna).select_from(M)
                .join(T, M.tipo_id == T.id).outerjoin(Parceiro, M.parceiro_id == Parceiro.id)
                .where(*_filtro_notas(esc, classe, efeito, devolucao, ini, fim, data)).order_by(data, M.id).limit(limite))
        return [_doc("MOVIMENTO", i, f"{rotulo} {n or i}/{s or ''}".rstrip("/"), d, p, v, f"/movimentos/{i}")
                for i, n, s, d, p, v in db.execute(stmt)]
    return documentos


RECEITA_ITEM = I.valor_bruto - I.valor_desconto - I.valor_icms - I.valor_pis - I.valor_cofins
CUSTO_ITEM = I.quantidade * I.custo_unitario
IMPOSTOS_ITEM = I.valor_icms + I.valor_pis + I.valor_cofins + I.valor_ipi + I.valor_icms_st


def _valor_itens_venda(expr):
    def valor(db, esc, ini, fim):
        return _soma(db, select(func.sum(expr)).select_from(I).join(M, I.movimento_id == M.id)
                     .join(T, M.tipo_id == T.id).where(*_filtro_notas(esc, "VENDA", "SAIDA", False, ini, fim)))
    return valor


def _docs_itens_venda(expr):
    def documentos(db, esc, ini, fim, limite):
        stmt = (select(M.id, M.numero, M.serie, M.data_emissao, Parceiro.nome, func.sum(expr)).select_from(I)
                .join(M, I.movimento_id == M.id).join(T, M.tipo_id == T.id)
                .outerjoin(Parceiro, M.parceiro_id == Parceiro.id)
                .where(*_filtro_notas(esc, "VENDA", "SAIDA", False, ini, fim))
                .group_by(M.id, M.numero, M.serie, M.data_emissao, Parceiro.nome)
                .order_by(M.data_emissao, M.id).limit(limite))
        return [_doc("MOVIMENTO", i, f"NF {n or i}/{s or ''}".rstrip("/"), d, p, v, f"/movimentos/{i}")
                for i, n, s, d, p, v in db.execute(stmt)]
    return documentos


def _filtro_pedidos(esc: Escopo):
    return [M.filial_id.in_(esc.filiais), T.classe == "VENDA", T.tipo_destino_id.is_not(None),
            M.status.in_(PEDIDO_PENDENTE)]


PENDENTE_ITEM = (I.quantidade - I.quantidade_atendida) * I.preco_unitario


def _pedidos(apenas_atrasados: bool, contar: bool):
    def condicoes(esc):
        c = _filtro_pedidos(esc)
        if apenas_atrasados:
            c.append(M.data_entrada_saida < date.today())
        return c

    def valor(db, esc, ini, fim):
        if contar:
            return Decimal(db.scalar(select(func.count(func.distinct(M.id))).select_from(M).join(T, M.tipo_id == T.id)
                                     .where(*condicoes(esc))) or 0)
        return _soma(db, select(func.sum(PENDENTE_ITEM)).select_from(I).join(M, I.movimento_id == M.id)
                     .join(T, M.tipo_id == T.id).where(*condicoes(esc)))

    def documentos(db, esc, ini, fim, limite):
        stmt = (select(M.id, M.numero, M.data_emissao, M.data_entrada_saida, Parceiro.nome, func.sum(PENDENTE_ITEM))
                .select_from(I).join(M, I.movimento_id == M.id).join(T, M.tipo_id == T.id)
                .outerjoin(Parceiro, M.parceiro_id == Parceiro.id).where(*condicoes(esc))
                .group_by(M.id, M.numero, M.data_emissao, M.data_entrada_saida, Parceiro.nome)
                .order_by(M.data_entrada_saida, M.id).limit(limite))
        return [_doc("MOVIMENTO", i, f"Pedido {n or i}", d, p, v, f"/movimentos/{i}",
                     f"entrega prevista {e:%d/%m/%Y}" if e else "") for i, n, d, e, p, v in db.execute(stmt)]
    return valor, documentos


def _ticket_medio(db, esc, ini, fim):
    total = _valor_notas("VENDA", "SAIDA", False)(db, esc, ini, fim)
    notas = db.scalar(select(func.count(M.id)).select_from(M).join(T, M.tipo_id == T.id)
                      .where(*_filtro_notas(esc, "VENDA", "SAIDA", False, ini, fim))) or 0
    return _div(total, Decimal(notas))


# ---- Comercial (CRM) -------------------------------------------------------------------------------------------

def _crm():
    from app.modules.comercial.models import Oportunidade
    return Oportunidade


def _pipeline(ponderado: bool):
    def valor(db, esc, ini, fim):
        O = _crm()
        expr = O.valor_estimado * O.probabilidade / 100 if ponderado else O.valor_estimado
        return _soma(db, select(func.sum(expr)).where(O.coligada_id == esc.coligada_id, O.filial_id.in_(esc.filiais),
                                                      O.estado == "ABERTA"))

    def documentos(db, esc, ini, fim, limite):
        O = _crm()
        stmt = (select(O.id, O.numero, O.titulo, O.data_fechamento_prevista, Parceiro.nome, O.valor_estimado,
                       O.probabilidade).join(Parceiro, O.cliente_id == Parceiro.id)
                .where(O.coligada_id == esc.coligada_id, O.filial_id.in_(esc.filiais), O.estado == "ABERTA")
                .order_by(O.valor_estimado.desc()).limit(limite))
        return [_doc("OPORTUNIDADE", i, f"Oportunidade {n} — {t}"[:120], d, p,
                     v * pr / 100 if ponderado else v, "/crm/oportunidades", f"probabilidade {pr}%")
                for i, n, t, d, p, v, pr in db.execute(stmt)]
    return valor, documentos


def _fechadas(db, esc, ini, fim, limite=None):
    O = _crm()
    stmt = (select(O.id, O.numero, O.titulo, O.fechada_em, Parceiro.nome, O.valor_estimado, O.estado)
            .join(Parceiro, O.cliente_id == Parceiro.id)
            .where(O.coligada_id == esc.coligada_id, O.filial_id.in_(esc.filiais), O.estado.in_(("GANHA", "PERDIDA")),
                   O.fechada_em >= datetime.combine(ini, time.min), O.fechada_em <= datetime.combine(fim, time.max))
            .order_by(O.fechada_em))
    return db.execute(stmt.limit(limite) if limite else stmt).all()


def _conversao(db, esc, ini, fim):
    linhas = _fechadas(db, esc, ini, fim)
    ganhas = sum(1 for r in linhas if r[6] == "GANHA")
    return _div(Decimal(ganhas), Decimal(len(linhas)), 100)


def _docs_conversao(db, esc, ini, fim, limite):
    return [_doc("OPORTUNIDADE", i, f"Oportunidade {n} — {t}"[:120], d.date() if d else None, p, v,
                 "/crm/oportunidades", e) for i, n, t, d, p, v, e in _fechadas(db, esc, ini, fim, limite)]


# ---- Financeiro --------------------------------------------------------------------------------------------------

def _fin():
    from app.modules.financeiro.models import Baixa, ContaBancaria, Titulo
    return Titulo, Baixa, ContaBancaria


def _abertos(esc: Escopo, tipo: str, vencidos: bool = False):
    Titulo, _, _ = _fin()
    c = [Titulo.filial_id.in_(esc.filiais), Titulo.tipo == tipo, Titulo.status.in_(("ABERTO", "PARCIAL")),
         Titulo.adiantamento.is_(False)]
    if vencidos:
        c.append(Titulo.vencimento < date.today())
    return c


def _carteira(tipo: str, vencidos: bool = False):
    def valor(db, esc, ini, fim):
        Titulo, _, _ = _fin()
        return _soma(db, select(func.sum(Titulo.saldo)).where(*_abertos(esc, tipo, vencidos)))

    def documentos(db, esc, ini, fim, limite):
        Titulo, _, _ = _fin()
        stmt = (select(Titulo.id, Titulo.prefixo, Titulo.numero, Titulo.parcela, Titulo.vencimento, Parceiro.nome,
                       Titulo.saldo).join(Parceiro, Titulo.parceiro_id == Parceiro.id)
                .where(*_abertos(esc, tipo, vencidos)).order_by(Titulo.vencimento, Titulo.id).limit(limite))
        link = "/financeiro/receber" if tipo == "RECEBER" else "/financeiro/pagar"
        return [_doc("TITULO", i, f"{pf}{n}/{pc}", v, p, s, link,
                     f"{(date.today() - v).days} dia(s) de atraso" if v < date.today() else "a vencer")
                for i, pf, n, pc, v, p, s in db.execute(stmt)]
    return valor, documentos


def _inadimplencia(db, esc, ini, fim):
    total = _carteira("RECEBER")[0](db, esc, ini, fim)
    return _div(_carteira("RECEBER", True)[0](db, esc, ini, fim), total, 100)


def _baixas(tipo: str):
    def condicoes(esc, ini, fim):
        Titulo, Baixa, _ = _fin()
        return [Titulo.filial_id.in_(esc.filiais), Titulo.tipo == tipo, Baixa.estornada.is_(False),
                Baixa.data >= ini, Baixa.data <= fim]

    def valor(db, esc, ini, fim):
        Titulo, Baixa, _ = _fin()
        return _soma(db, select(func.sum(Baixa.valor)).select_from(Baixa).join(Titulo, Baixa.titulo_id == Titulo.id)
                     .where(*condicoes(esc, ini, fim)))

    def documentos(db, esc, ini, fim, limite):
        Titulo, Baixa, _ = _fin()
        stmt = (select(Titulo.id, Titulo.prefixo, Titulo.numero, Titulo.parcela, Baixa.data, Parceiro.nome, Baixa.valor,
                       Baixa.forma_pagamento).select_from(Baixa).join(Titulo, Baixa.titulo_id == Titulo.id)
                .join(Parceiro, Titulo.parceiro_id == Parceiro.id).where(*condicoes(esc, ini, fim))
                .order_by(Baixa.data, Baixa.id).limit(limite))
        link = "/financeiro/receber" if tipo == "RECEBER" else "/financeiro/pagar"
        return [_doc("TITULO", i, f"{pf}{n}/{pc}", d, p, v, link, f"baixa {fp}")
                for i, pf, n, pc, d, p, v, fp in db.execute(stmt)]
    return valor, documentos


def _contas(db, esc):
    _, _, ContaBancaria = _fin()
    return list(db.scalars(select(ContaBancaria).where(
        ContaBancaria.ativa, ContaBancaria.coligada_id == esc.coligada_id,
        or_(ContaBancaria.filial_id.is_(None), ContaBancaria.filial_id.in_(esc.filiais))).order_by(ContaBancaria.id)))


def _caixa(db, esc, ini, fim):
    from app.modules.financeiro.service import saldos_contas
    saldos = saldos_contas(db)
    return q(sum((saldos[c.id]["saldo"] for c in _contas(db, esc) if c.id in saldos), ZERO))


def _docs_caixa(db, esc, ini, fim, limite):
    from app.modules.financeiro.service import saldos_contas
    saldos = saldos_contas(db)
    return [_doc("CONTA", c.id, c.descricao, date.today(), None, saldos.get(c.id, {}).get("saldo", ZERO),
                 "/financeiro/contas", c.tipo) for c in _contas(db, esc)[:limite]]


# ---- Contábil (DRE) ---------------------------------------------------------------------------------------------

def _dre(db, esc, ini, fim) -> dict:
    from app.modules.contabil.service import dre
    return dre(db, esc.coligada_id, ini, fim, esc.filiais)


def _linha_dre(descricao: str):
    def valor(db, esc, ini, fim):
        return q(next((l["valor"] for l in _dre(db, esc, ini, fim)["linhas"] if l["descricao"] == descricao), ZERO))
    return valor


def _ebitda(db, esc, ini, fim):
    """Resultado operacional somado de volta à depreciação e amortização (contas de despesa operacional cuja
    descrição contém "deprecia" ou "amortiza")."""
    linhas = _dre(db, esc, ini, fim)["linhas"]
    operacional = next(l["valor"] for l in linhas if l["descricao"] == "= Resultado operacional")
    despesas = next(l for l in linhas if l["descricao"] == "(-) Despesas operacionais")
    da = sum((Decimal(c["valor"]) for c in despesas["contas"]
              if any(p in c["descricao"].lower() for p in ("deprecia", "amortiza", "exaust"))), ZERO)
    return q(operacional - da)


def _docs_dre(db, esc, ini, fim, limite):
    from app.modules.contabil.models import Lancamento, Partida, PlanoConta
    stmt = (select(Lancamento.id, Lancamento.numero, Lancamento.data, Lancamento.historico, Lancamento.origem,
                   func.sum(case((Partida.tipo == "C", Partida.valor), else_=-Partida.valor)))
            .join(Partida, Partida.lancamento_id == Lancamento.id).join(PlanoConta, Partida.conta_id == PlanoConta.id)
            .where(Lancamento.coligada_id == esc.coligada_id,
                   or_(Lancamento.filial_id.is_(None), Lancamento.filial_id.in_(esc.filiais)),
                   PlanoConta.grupo_dre.is_not(None), PlanoConta.tipo == "ANALITICA", Lancamento.origem != "APURACAO",
                   Lancamento.data >= ini, Lancamento.data <= fim)
            .group_by(Lancamento.id, Lancamento.numero, Lancamento.data, Lancamento.historico, Lancamento.origem)
            .order_by(Lancamento.data, Lancamento.id).limit(limite))
    return [_doc("LANCAMENTO", i, f"Lançamento {n}", d, None, v, "/contabil/lancamentos", f"{o} — {h}"[:150])
            for i, n, d, h, o, v in db.execute(stmt)]


# ---- Estoque ----------------------------------------------------------------------------------------------------

def _estoque_valor(db, esc, ini, fim):
    from app.modules.estoque.models import LocalEstoque, SaldoEstoque
    return _soma(db, select(func.sum(SaldoEstoque.quantidade * SaldoEstoque.custo_medio))
                 .join(LocalEstoque, SaldoEstoque.local_id == LocalEstoque.id)
                 .where(LocalEstoque.filial_id.in_(esc.filiais)))


def _docs_estoque(db, esc, ini, fim, limite):
    from app.modules.cadastros.models import Produto
    from app.modules.estoque.models import LocalEstoque, SaldoEstoque
    stmt = (select(SaldoEstoque.id, Produto.codigo, Produto.descricao, LocalEstoque.descricao, SaldoEstoque.quantidade,
                   SaldoEstoque.quantidade * SaldoEstoque.custo_medio)
            .join(Produto, SaldoEstoque.produto_id == Produto.id)
            .join(LocalEstoque, SaldoEstoque.local_id == LocalEstoque.id)
            .where(LocalEstoque.filial_id.in_(esc.filiais), SaldoEstoque.quantidade != 0)
            .order_by((SaldoEstoque.quantidade * SaldoEstoque.custo_medio).desc()).limit(limite))
    return [_doc("SALDO", i, f"{c} {d}"[:120], date.today(), None, v, "/estoque/saldos", f"{l}: {q(qt, 4)} un")
            for i, c, d, l, qt, v in db.execute(stmt)]


def _giro(db, esc, ini, fim):
    return _div(_valor_itens_venda(CUSTO_ITEM)(db, esc, ini, fim), _estoque_valor(db, esc, ini, fim))


def _cobertura(db, esc, ini, fim):
    cmv = _valor_itens_venda(CUSTO_ITEM)(db, esc, ini, fim)
    dias = (fim - ini).days + 1
    return _div(_estoque_valor(db, esc, ini, fim) * dias, cmv)


# ---- Compras (savings) ------------------------------------------------------------------------------------------

def _saving_cond(esc, ini, fim):
    from app.modules.compras.models_p2p import Saving
    return Saving, [Saving.filial_id.in_(esc.filiais), Saving.status != "CONTESTADO",
                    Saving.criado_em >= datetime.combine(ini, time.min),
                    Saving.criado_em <= datetime.combine(fim, time.max)]


def _saving(db, esc, ini, fim):
    Saving, c = _saving_cond(esc, ini, fim)
    return _soma(db, select(func.sum(Saving.saving_realizado)).where(*c))


def _docs_saving(db, esc, ini, fim, limite):
    Saving, c = _saving_cond(esc, ini, fim)
    stmt = select(Saving.id, Saving.ordem_id, Saving.criado_em, Saving.saving_realizado, Saving.status).where(*c)
    return [_doc("SAVING", i, f"Saving da OC {o}", d.date(), None, v, "/compras/savings", s)
            for i, o, d, v, s in db.execute(stmt.order_by(Saving.criado_em).limit(limite))]


# ---- RH ---------------------------------------------------------------------------------------------------------

def _func():
    from app.modules.folha.models import Funcionario
    return Funcionario


def _ativos_em(esc: Escopo, dia: date):
    F = _func()
    return [F.filial_id.in_(esc.filiais), F.data_admissao <= dia, or_(F.data_demissao.is_(None), F.data_demissao > dia)]


def _headcount_em(db, esc, dia: date) -> Decimal:
    F = _func()
    return Decimal(db.scalar(select(func.count(F.id)).where(*_ativos_em(esc, dia))) or 0)


def _headcount(db, esc, ini, fim):
    return _headcount_em(db, esc, fim)


def _docs_headcount(db, esc, ini, fim, limite):
    F = _func()
    stmt = select(F.id, F.matricula, F.nome, F.data_admissao).where(*_ativos_em(esc, fim)).order_by(F.nome).limit(limite)
    return [_doc("FUNCIONARIO", i, f"{m} {n}", a, None, 1, "/folha/funcionarios", "ativo")
            for i, m, n, a in db.execute(stmt)]


def _movimentacao_rh(db, esc, ini, fim) -> tuple[int, int]:
    F = _func()
    adm = db.scalar(select(func.count(F.id)).where(F.filial_id.in_(esc.filiais), F.data_admissao >= ini,
                                                   F.data_admissao <= fim)) or 0
    desl = db.scalar(select(func.count(F.id)).where(F.filial_id.in_(esc.filiais), F.data_demissao >= ini,
                                                    F.data_demissao <= fim)) or 0
    return adm, desl


def _turnover(db, esc, ini, fim):
    """((admissões + desligamentos) / 2) / headcount médio (início e fim do período) × 100."""
    adm, desl = _movimentacao_rh(db, esc, ini, fim)
    medio = (_headcount_em(db, esc, ini - timedelta(days=1)) + _headcount_em(db, esc, fim)) / 2
    return _div(Decimal(adm + desl) / 2, medio, 100)


def _docs_turnover(db, esc, ini, fim, limite):
    F = _func()
    stmt = (select(F.id, F.matricula, F.nome, F.data_admissao, F.data_demissao)
            .where(F.filial_id.in_(esc.filiais), or_(and_(F.data_admissao >= ini, F.data_admissao <= fim),
                                                     and_(F.data_demissao >= ini, F.data_demissao <= fim)))
            .order_by(F.nome).limit(limite))
    saida = []
    for i, m, n, a, d in db.execute(stmt):
        desligado = d is not None and ini <= d <= fim
        saida.append(_doc("FUNCIONARIO", i, f"{m} {n}", d if desligado else a, None, 1, "/folha/funcionarios",
                          "desligamento" if desligado else "admissão"))
    return saida


# ---- Serviços (SLA) ---------------------------------------------------------------------------------------------

def _chamados_resolvidos(db, esc, ini, fim):
    from app.modules.servicos.models import Chamado
    return db.execute(select(Chamado.id, Chamado.numero, Chamado.assunto, Chamado.resolvido_em, Parceiro.nome,
                             Chamado.prazo_resolucao).join(Parceiro, Chamado.cliente_id == Parceiro.id)
                      .where(Chamado.coligada_id == esc.coligada_id, Chamado.filial_id.in_(esc.filiais),
                             Chamado.resolvido_em >= datetime.combine(ini, time.min),
                             Chamado.resolvido_em <= datetime.combine(fim, time.max),
                             Chamado.prazo_resolucao.is_not(None)).order_by(Chamado.resolvido_em)).all()


def _sla(db, esc, ini, fim):
    linhas = _chamados_resolvidos(db, esc, ini, fim)
    return _div(Decimal(sum(1 for r in linhas if r[3] <= r[5])), Decimal(len(linhas)), 100)


def _docs_sla(db, esc, ini, fim, limite):
    return [_doc("CHAMADO", i, f"Chamado {n} — {a}"[:120], r.date(), p, 1, "/servicos/chamados",
                 "no prazo" if r <= pz else f"fora do prazo ({pz:%d/%m %H:%M})")
            for i, n, a, r, p, pz in _chamados_resolvidos(db, esc, ini, fim)[:limite]]


def _chamados_abertos():
    def cond(esc):
        from app.modules.servicos.models import Chamado
        return Chamado, [Chamado.coligada_id == esc.coligada_id, Chamado.filial_id.in_(esc.filiais),
                         Chamado.estado.not_in(("RESOLVIDO", "ENCERRADO", "CANCELADO"))]

    def valor(db, esc, ini, fim):
        C, c = cond(esc)
        return Decimal(db.scalar(select(func.count(C.id)).where(*c)) or 0)

    def documentos(db, esc, ini, fim, limite):
        C, c = cond(esc)
        stmt = (select(C.id, C.numero, C.assunto, C.aberto_em, Parceiro.nome, C.estado)
                .join(Parceiro, C.cliente_id == Parceiro.id).where(*c).order_by(C.aberto_em).limit(limite))
        return [_doc("CHAMADO", i, f"Chamado {n} — {a}"[:120], d.date(), p, 1, "/servicos/chamados", e)
                for i, n, a, d, p, e in db.execute(stmt)]
    return valor, documentos


# ---- Contratos --------------------------------------------------------------------------------------------------

def _contratos(a_vencer: bool):
    def cond(esc, ini, fim):
        from app.modules.contratos.models import Contrato
        c = [Contrato.coligada_id == esc.coligada_id, Contrato.filial_id.in_(esc.filiais), Contrato.estado == "VIGENTE"]
        if a_vencer:
            c += [Contrato.vigencia_fim >= ini, Contrato.vigencia_fim <= fim]
        else:
            c.append(Contrato.natureza == "RECEITA")
        return Contrato, c

    def valor(db, esc, ini, fim):
        C, c = cond(esc, ini, fim)
        if a_vencer:
            return Decimal(db.scalar(select(func.count(C.id)).where(*c)) or 0)
        return _soma(db, select(func.sum(C.valor_atual)).where(*c))

    def documentos(db, esc, ini, fim, limite):
        C, c = cond(esc, ini, fim)
        stmt = (select(C.id, C.numero_interno, C.objeto, C.vigencia_fim, Parceiro.nome, C.valor_atual)
                .join(Parceiro, C.contraparte_id == Parceiro.id).where(*c).order_by(C.vigencia_fim).limit(limite))
        return [_doc("CONTRATO", i, f"Contrato {n}", f, p, 1 if a_vencer else v, "/contratos/central",
                     (o or "")[:80]) for i, n, o, f, p, v in db.execute(stmt)]
    return valor, documentos


# ---- Catálogo ---------------------------------------------------------------------------------------------------

def _catalogo() -> list[Metrica]:
    venda = ("MOV_VENDA",)
    fat = _valor_notas("VENDA", "SAIDA", False), _docs_notas("VENDA", "SAIDA", False)
    pedidos, atrasos = _pedidos(False, False), _pedidos(True, True)
    contagem_pedidos = _pedidos(False, True)
    rec, pag = _carteira("RECEBER"), _carteira("PAGAR")
    receb, pagto = _baixas("RECEBER"), _baixas("PAGAR")
    pipe, pipe_p = _pipeline(False), _pipeline(True)
    abertos, vigentes, vencer = _chamados_abertos(), _contratos(False), _contratos(True)
    m = Metrica
    return [
        m("FATURAMENTO", "Faturamento (NF de venda)", "VENDAS", "MOEDA", venda, "movimentos",
          "Σ valor total das notas de venda concluídas, pela emissão, sem devoluções", False, *fat),
        m("DEVOLUCOES", "Devoluções de venda", "VENDAS", "MOEDA", venda, "movimentos",
          "Σ valor total das notas de devolução de clientes concluídas", False,
          _valor_notas("VENDA", "ENTRADA", True), _docs_notas("VENDA", "ENTRADA", True, rotulo="Devolução")),
        m("RECEITA_LIQUIDA", "Receita líquida de vendas", "VENDAS", "MOEDA", venda, "movimento_itens",
          "Σ (valor bruto − desconto − ICMS − PIS − COFINS) dos itens das notas de venda", False,
          _valor_itens_venda(RECEITA_ITEM), _docs_itens_venda(RECEITA_ITEM)),
        m("CMV", "Custo das mercadorias vendidas", "VENDAS", "MOEDA", venda, "movimento_itens",
          "Σ quantidade × custo unitário dos itens das notas de venda", False,
          _valor_itens_venda(CUSTO_ITEM), _docs_itens_venda(CUSTO_ITEM)),
        m("MARGEM_BRUTA", "Margem bruta", "VENDAS", "MOEDA", venda, "movimento_itens",
          "Receita líquida − CMV, por item das notas de venda", False,
          _valor_itens_venda(RECEITA_ITEM - CUSTO_ITEM), _docs_itens_venda(RECEITA_ITEM - CUSTO_ITEM)),
        m("TICKET_MEDIO", "Ticket médio", "VENDAS", "MOEDA", venda, "movimentos",
          "Faturamento ÷ número de notas de venda", False, _ticket_medio, fat[1]),
        m("PEDIDOS_ABERTOS", "Pedidos de venda em aberto", "VENDAS", "NUMERO", venda, "movimentos",
          "Pedidos aberto/aprovado/atendido parcial (posição atual)", True, *contagem_pedidos),
        m("CARTEIRA_PEDIDOS", "Carteira de pedidos (valor pendente)", "VENDAS", "MOEDA", venda, "movimento_itens",
          "Σ (quantidade − atendida) × preço dos pedidos em aberto (posição atual)", True, *pedidos),
        m("ATRASOS_ENTREGA", "Pedidos com entrega atrasada", "VENDAS", "NUMERO", venda, "movimentos",
          "Pedidos em aberto com data de entrega prevista anterior a hoje (posição atual)", True, *atrasos),
        m("IMPOSTOS_VENDAS", "Tributos sobre vendas", "FISCAL", "MOEDA", venda, "movimento_itens",
          "Σ ICMS + PIS + COFINS + IPI + ICMS-ST dos itens das notas de venda", False,
          _valor_itens_venda(IMPOSTOS_ITEM), _docs_itens_venda(IMPOSTOS_ITEM)),
        m("PIPELINE", "Pipeline comercial", "COMERCIAL", "MOEDA", ("CRM_OPORTUNIDADES",), "crm_oportunidades",
          "Σ valor estimado das oportunidades abertas (posição atual)", True, *pipe),
        m("PIPELINE_PONDERADO", "Pipeline ponderado", "COMERCIAL", "MOEDA", ("CRM_OPORTUNIDADES",),
          "crm_oportunidades", "Σ valor estimado × probabilidade das oportunidades abertas", True, *pipe_p),
        m("TAXA_CONVERSAO", "Taxa de conversão", "COMERCIAL", "PERCENTUAL", ("CRM_OPORTUNIDADES",),
          "crm_oportunidades", "Ganhas ÷ (ganhas + perdidas) fechadas no período × 100", False,
          _conversao, _docs_conversao),
        m("CONTAS_RECEBER", "Contas a receber em aberto", "FINANCEIRO", "MOEDA", ("FIN_TITULOS",), "titulos",
          "Σ saldo dos títulos a receber abertos/parciais, sem adiantamentos (posição atual)", True, *rec),
        m("CONTAS_PAGAR", "Contas a pagar em aberto", "FINANCEIRO", "MOEDA", ("FIN_TITULOS",), "titulos",
          "Σ saldo dos títulos a pagar abertos/parciais, sem adiantamentos (posição atual)", True, *pag),
        m("RECEBER_VENCIDO", "A receber vencido", "FINANCEIRO", "MOEDA", ("FIN_TITULOS",), "titulos",
          "Σ saldo dos títulos a receber vencidos antes de hoje (posição atual)", True, *_carteira("RECEBER", True)),
        m("INADIMPLENCIA", "Inadimplência", "FINANCEIRO", "PERCENTUAL", ("FIN_TITULOS",), "titulos",
          "A receber vencido ÷ a receber em aberto × 100 (posição atual)", True, _inadimplencia,
          _carteira("RECEBER", True)[1]),
        m("RECEBIMENTOS", "Recebimentos no período", "FINANCEIRO", "MOEDA", ("FIN_TITULOS",), "baixas",
          "Σ principal das baixas de títulos a receber não estornadas, pela data da baixa", False, *receb),
        m("PAGAMENTOS", "Pagamentos no período", "FINANCEIRO", "MOEDA", ("FIN_TITULOS",), "baixas",
          "Σ principal das baixas de títulos a pagar não estornadas, pela data da baixa", False, *pagto),
        m("CAIXA_DISPONIVEL", "Caixa disponível", "FINANCEIRO", "MOEDA", ("FIN_CONTAS",), "contas_bancarias",
          "Σ saldo compensado das contas ativas da coligada (financeiro.saldos_contas)", True, _caixa, _docs_caixa),
        m("RECEITA_DRE", "Receita bruta (DRE)", "CONTABIL", "MOEDA", ("CTB_RELATORIOS",), "contabil.dre",
          "Linha Receita bruta da DRE do período", False, _linha_dre("Receita bruta"), _docs_dre),
        m("RESULTADO_OPERACIONAL", "Resultado operacional (DRE)", "CONTABIL", "MOEDA", ("CTB_RELATORIOS",),
          "contabil.dre", "Linha = Resultado operacional da DRE", False, _linha_dre("= Resultado operacional"),
          _docs_dre),
        m("RESULTADO_LIQUIDO", "Resultado líquido (DRE)", "CONTABIL", "MOEDA", ("CTB_RELATORIOS",), "contabil.dre",
          "Linha = Resultado líquido da DRE", False, _linha_dre("= Resultado líquido"), _docs_dre),
        m("EBITDA", "EBITDA gerencial", "CONTABIL", "MOEDA", ("CTB_RELATORIOS",), "contabil.dre",
          "Resultado operacional + depreciação, amortização e exaustão das despesas operacionais", False,
          _ebitda, _docs_dre),
        m("ESTOQUE_VALOR", "Estoque a custo médio", "ESTOQUE", "MOEDA", ("EST_CONSULTAS",), "saldos_estoque",
          "Σ quantidade × custo médio dos saldos das filiais (posição atual)", True, _estoque_valor, _docs_estoque),
        m("GIRO_ESTOQUE", "Giro do estoque", "ESTOQUE", "NUMERO", ("EST_CONSULTAS", "MOV_VENDA"),
          "movimento_itens + saldos_estoque", "CMV do período ÷ estoque a custo médio atual", False, _giro,
          _docs_estoque),
        m("COBERTURA_ESTOQUE", "Cobertura do estoque", "ESTOQUE", "DIAS", ("EST_CONSULTAS", "MOV_VENDA"),
          "movimento_itens + saldos_estoque", "Estoque atual ÷ (CMV do período ÷ dias do período)", False,
          _cobertura, _docs_estoque),
        m("COMPRAS", "Compras (NF de entrada)", "COMPRAS", "MOEDA", ("MOV_COMPRA",), "movimentos",
          "Σ valor total das notas de compra concluídas, pela data de entrada", False,
          _valor_notas("COMPRA", "ENTRADA", False, M.data_entrada_saida),
          _docs_notas("COMPRA", "ENTRADA", False, M.data_entrada_saida)),
        m("SAVING", "Saving realizado", "COMPRAS", "MOEDA", ("CMP_SAVINGS",), "cmp_savings",
          "Σ saving realizado das OCs apuradas no período (sem os contestados)", False, _saving, _docs_saving),
        m("HEADCOUNT", "Headcount", "RH", "NUMERO", ("RH_FUNCIONARIOS",), "funcionarios",
          "Funcionários admitidos até o fim do período e não desligados até ele", True, _headcount, _docs_headcount),
        m("TURNOVER", "Turnover", "RH", "PERCENTUAL", ("RH_FUNCIONARIOS",), "funcionarios",
          "((admissões + desligamentos) ÷ 2) ÷ headcount médio × 100", False, _turnover, _docs_turnover),
        m("SLA_CUMPRIDO", "SLA cumprido", "SERVICOS", "PERCENTUAL", ("SRV_CHAMADOS",), "srv_chamados",
          "Chamados resolvidos no prazo ÷ chamados resolvidos com prazo no período × 100", False, _sla, _docs_sla),
        m("CHAMADOS_ABERTOS", "Chamados em aberto", "SERVICOS", "NUMERO", ("SRV_CHAMADOS",), "srv_chamados",
          "Chamados ainda não resolvidos, encerrados ou cancelados (posição atual)", True, *abertos),
        m("CONTRATOS_VIGENTES", "Contratos de receita vigentes", "CONTRATOS", "MOEDA", ("CTR_CONTRATOS",),
          "ctr_contratos", "Σ valor atual dos contratos de receita vigentes (posição atual)", True, *vigentes),
        m("CONTRATOS_A_VENCER", "Contratos a vencer no período", "CONTRATOS", "NUMERO", ("CTR_CONTRATOS",),
          "ctr_contratos", "Contratos vigentes com fim de vigência dentro do período", False, *vencer),
    ]


METRICAS: dict[str, Metrica] = {m.codigo: m for m in _catalogo()}
MODULOS = ("VENDAS", "COMERCIAL", "FINANCEIRO", "FISCAL", "CONTABIL", "ESTOQUE", "COMPRAS", "RH", "SERVICOS",
           "CONTRATOS")


def metrica(codigo: str) -> Metrica:
    m = METRICAS.get(codigo)
    if m is None:
        raise RegraNegocio(f"Métrica desconhecida: {codigo}")
    return m


def calcular(db: Session, codigo: str, esc: Escopo, ini: date, fim: date) -> Decimal:
    return metrica(codigo).valor(db, esc, ini, fim)


def documentos(db: Session, codigo: str, esc: Escopo, ini: date, fim: date, limite: int = 500) -> list[dict]:
    m = metrica(codigo)
    return m.documentos(db, esc, ini, fim, limite) if m.documentos else []


# ---- Períodos ---------------------------------------------------------------------------------------------------

def ultimo_dia(ano: int, mes: int) -> date:
    return date(ano, mes, monthrange(ano, mes)[1])


def somar_meses(ano: int, mes: int, n: int) -> tuple[int, int]:
    total = ano * 12 + (mes - 1) + n
    return total // 12, total % 12 + 1


def competencias(fim_ano: int, fim_mes: int, quantidade: int) -> list[tuple[int, int]]:
    """As `quantidade` competências que terminam em fim_ano/fim_mes, em ordem cronológica."""
    return [somar_meses(fim_ano, fim_mes, -i) for i in range(quantidade - 1, -1, -1)]


def serie_mensal(db: Session, codigo: str, esc: Escopo, meses: list[tuple[int, int]]) -> list[dict]:
    m = metrica(codigo)
    if m.posicao:
        raise RegraNegocio(f"A métrica {codigo} é uma posição (fotografia atual) e não tem série mensal")
    return [{"competencia": f"{a:04d}-{mm:02d}", "valor": m.valor(db, esc, date(a, mm, 1), ultimo_dia(a, mm))}
            for a, mm in meses]


PERIODOS = ("HOJE", "MES_ATUAL", "MES_ANTERIOR", "ULTIMOS_7", "ULTIMOS_30", "ULTIMOS_90", "TRIMESTRE",
            "ANO_ATUAL", "ULTIMOS_12", "PERSONALIZADO")


def resolver_periodo(periodo: str, data_de: date | None = None, data_ate: date | None = None,
                     hoje: date | None = None) -> tuple[date, date]:
    hoje = hoje or date.today()
    if periodo == "PERSONALIZADO":
        if not data_de or not data_ate:
            raise RegraNegocio("Período personalizado exige data inicial e final")
        if data_ate < data_de:
            raise RegraNegocio("Data final anterior à inicial")
        if (data_ate - data_de).days > 3660:
            raise RegraNegocio("Período máximo de 10 anos")
        return data_de, data_ate
    if periodo == "HOJE":
        return hoje, hoje
    if periodo == "MES_ATUAL":
        return hoje.replace(day=1), hoje
    if periodo == "MES_ANTERIOR":
        a, mm = somar_meses(hoje.year, hoje.month, -1)
        return date(a, mm, 1), ultimo_dia(a, mm)
    if periodo in ("ULTIMOS_7", "ULTIMOS_30", "ULTIMOS_90"):
        return hoje - timedelta(days=int(periodo.split("_")[1]) - 1), hoje
    if periodo == "TRIMESTRE":
        mes = (hoje.month - 1) // 3 * 3 + 1
        return date(hoje.year, mes, 1), hoje
    if periodo == "ANO_ATUAL":
        return date(hoje.year, 1, 1), hoje
    if periodo == "ULTIMOS_12":
        a, mm = somar_meses(hoje.year, hoje.month, -11)
        return date(a, mm, 1), hoje
    raise RegraNegocio(f"Período inválido: {periodo}")
