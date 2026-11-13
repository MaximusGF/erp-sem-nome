"""Regras do BI: catálogo de métricas, KPIs com metas e desvios, painel executivo com rastreio até o documento,
relatórios gerenciais (construtor visual e relatórios prontos), aging, margem, projeção de caixa e dashboards.

Leitura apenas: os números vêm das tabelas e serviços dos módulos; aqui só se gravam as definições do BI.
Toda função recebe o contexto do usuário (coligada, filiais permitidas e permissões).
"""
import json
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.bi import expressoes
from app.modules.bi import metricas as mt
from app.modules.bi.models import CardDashboard, DashboardBI, IndicadorBI, RelatorioBI
from app.modules.seguranca.service import Contexto

UNIDADES = ("MOEDA", "PERCENTUAL", "NUMERO", "DIAS")
CODIGO = re.compile(r"^[A-Z][A-Z0-9_]{1,29}$")


def escopo(ctx: Contexto) -> mt.Escopo:
    return mt.Escopo(ctx.coligada.id, ctx.filiais_ids)


def pode_metrica(ctx: Contexto, m: mt.Metrica) -> bool:
    return all(ctx.pode(r, "consultar") for r in m.recursos)


def exigir_metrica(ctx: Contexto, codigo: str) -> mt.Metrica:
    m = mt.metrica(codigo)
    for r in m.recursos:
        ctx.exigir(r, "consultar")
    return m


def _f(v) -> float | None:
    return None if v is None else float(q(Decimal(v)))


# ---- catálogo e rastreio --------------------------------------------------------------------------------------

# métricas em que a soma dos documentos do rastreio reproduz o valor (as demais são razões ou vêm da DRE)
ADITIVAS = {"FATURAMENTO", "DEVOLUCOES", "RECEITA_LIQUIDA", "CMV", "MARGEM_BRUTA", "IMPOSTOS_VENDAS", "PEDIDOS_ABERTOS",
            "CARTEIRA_PEDIDOS", "ATRASOS_ENTREGA", "PIPELINE", "PIPELINE_PONDERADO", "CONTAS_RECEBER", "CONTAS_PAGAR",
            "RECEBER_VENCIDO", "RECEBIMENTOS", "PAGAMENTOS", "CAIXA_DISPONIVEL", "ESTOQUE_VALOR", "COMPRAS", "SAVING",
            "HEADCOUNT", "CHAMADOS_ABERTOS", "CONTRATOS_VIGENTES", "CONTRATOS_A_VENCER"}

def catalogo(ctx: Contexto) -> list[dict]:
    return [{"codigo": m.codigo, "nome": m.nome, "modulo": m.modulo, "unidade": m.unidade, "fonte": m.fonte,
             "formula": m.formula, "posicao": m.posicao, "recursos": list(m.recursos), "permitida": pode_metrica(ctx, m),
             "rastreavel": m.documentos is not None} for m in mt.METRICAS.values()]


def valor_metrica(db: Session, ctx: Contexto, codigo: str, ini: date, fim: date) -> Decimal | None:
    m = mt.metrica(codigo)
    return m.valor(db, escopo(ctx), ini, fim) if pode_metrica(ctx, m) else None


def rastrear(db: Session, ctx: Contexto, codigo: str, ini: date, fim: date, limite: int = 500) -> dict:
    """Do valor ao documento: o número da métrica e a lista dos documentos que o compõem."""
    m = exigir_metrica(ctx, codigo)
    esc = escopo(ctx)
    valor = m.valor(db, esc, ini, fim)
    docs = m.documentos(db, esc, ini, fim, limite) if m.documentos else []
    soma = q(sum((Decimal(str(d["valor"])) for d in docs), ZERO))
    aditiva = m.codigo in ADITIVAS
    return {"metrica": m.codigo, "nome": m.nome, "unidade": m.unidade, "formula": m.formula, "fonte": m.fonte,
            "posicao": m.posicao, "inicio": ini, "fim": fim, "valor": _f(valor), "documentos": docs,
            "quantidade": len(docs), "truncado": len(docs) >= limite, "soma_documentos": float(soma),
            "confere": (abs(soma - q(valor)) <= Decimal("0.01") * max(1, len(docs)))
            if aditiva and len(docs) < limite else None}


def serie(db: Session, ctx: Contexto, codigo: str, meses: int, ate: date | None = None) -> list[dict]:
    exigir_metrica(ctx, codigo)
    if not 2 <= meses <= 36:
        raise RegraNegocio("Série mensal entre 2 e 36 meses")
    ate = ate or date.today()
    pontos = mt.serie_mensal(db, codigo, escopo(ctx), mt.competencias(ate.year, ate.month, meses))
    return [{"competencia": p["competencia"], "valor": _f(p["valor"])} for p in pontos]


# ---- KPIs (indicadores com metas e desvios) ------------------------------------------------------------------

def validar_indicador(db: Session, coligada_id: int, dados: dict, atual: IndicadorBI | None = None) -> list[str]:
    codigo = (dados.get("codigo") or "").strip().upper()
    if not CODIGO.match(codigo):
        raise RegraNegocio("Código do indicador: letras maiúsculas, números e _ (2 a 30), começando por letra")
    if codigo in mt.METRICAS:
        raise RegraNegocio(f"O código {codigo} já é uma métrica do catálogo; escolha outro")
    duplicado = db.scalar(select(IndicadorBI.id).where(IndicadorBI.coligada_id == coligada_id,
                                                       IndicadorBI.codigo == codigo))
    if duplicado and (atual is None or duplicado != atual.id):
        raise RegraNegocio(f"Já existe o indicador {codigo}")
    if dados.get("unidade") not in UNIDADES:
        raise RegraNegocio("Unidade inválida")
    if dados.get("sentido") not in ("MAIOR", "MENOR"):
        raise RegraNegocio("Sentido inválido: MAIOR ou MENOR é melhor")
    tol = Decimal(str(dados.get("tolerancia_percentual") or 0))
    if not ZERO <= tol <= 100:
        raise RegraNegocio("Tolerância entre 0 e 100%")
    meta = dados.get("meta")
    if meta is not None and dados.get("unidade") == "PERCENTUAL" and not -1000 <= Decimal(str(meta)) <= 1000:
        raise RegraNegocio("Meta percentual fora da faixa de −1.000% a 1.000%")
    dados["codigo"] = codigo
    return expressoes.nomes_da_formula(dados.get("formula", ""), set(mt.METRICAS))


def situacao(valor: Decimal | None, meta: Decimal | None, sentido: str, tolerancia: Decimal) -> tuple[str, Decimal | None, Decimal | None]:
    """(situação, desvio absoluto, desvio %): OK sem desvio desfavorável; ATENCAO até a tolerância; CRITICO além."""
    if valor is None:
        return "SEM_VALOR", None, None
    if meta is None:
        return "SEM_META", None, None
    desvio = q(valor - meta)
    pct = q(desvio * 100 / abs(meta)) if meta else (ZERO if desvio == 0 else Decimal(100) * (1 if desvio > 0 else -1))
    ruim = -pct if sentido == "MAIOR" else pct
    return ("OK" if ruim <= 0 else "ATENCAO" if ruim <= tolerancia else "CRITICO"), desvio, pct


def avaliar_indicador(db: Session, ctx: Contexto, ind: IndicadorBI, ini: date, fim: date,
                      cache: dict | None = None) -> dict:
    cache = {} if cache is None else cache
    nomes = expressoes.nomes_da_formula(ind.formula, set(mt.METRICAS))
    componentes, valores, bloqueado = [], {}, False
    for nome in nomes:
        m = mt.METRICAS[nome]
        if not pode_metrica(ctx, m):
            bloqueado = True
            valores[nome] = None
        else:
            chave = (nome, ini, fim)
            if chave not in cache:
                cache[chave] = m.valor(db, escopo(ctx), ini, fim)
            valores[nome] = cache[chave]
        componentes.append({"codigo": nome, "nome": m.nome, "unidade": m.unidade, "valor": _f(valores[nome]),
                            "posicao": m.posicao, "permitida": valores[nome] is not None or not bloqueado})
    valor = None if bloqueado else expressoes.avaliar(ind.formula, valores)
    valor = q(valor) if valor is not None else None
    sit, desvio, pct = situacao(valor, ind.meta, ind.sentido, ind.tolerancia_percentual)
    if bloqueado:
        sit = "SEM_PERMISSAO"
    return {"id": ind.id, "codigo": ind.codigo, "nome": ind.nome, "modulo": ind.modulo, "formula": ind.formula,
            "unidade": ind.unidade, "sentido": ind.sentido, "tolerancia_percentual": float(ind.tolerancia_percentual),
            "valor": _f(valor), "meta": _f(ind.meta), "desvio": _f(desvio), "desvio_percentual": _f(pct),
            "situacao": sit, "componentes": componentes, "exibir_painel": ind.exibir_painel, "ativo": ind.ativo}


def indicador_da_coligada(db: Session, ctx: Contexto, id_ou_codigo) -> IndicadorBI:
    if isinstance(id_ou_codigo, int):
        ind = db.get(IndicadorBI, id_ou_codigo)
    else:
        ind = db.scalar(select(IndicadorBI).where(IndicadorBI.coligada_id == ctx.coligada.id,
                                                  IndicadorBI.codigo == id_ou_codigo))
    if ind is None or ind.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Indicador não encontrado")
    return ind


def desvios(db: Session, ctx: Contexto, ini: date, fim: date, somente_painel: bool = False) -> list[dict]:
    stmt = select(IndicadorBI).where(IndicadorBI.coligada_id == ctx.coligada.id, IndicadorBI.ativo)
    if somente_painel:
        stmt = stmt.where(IndicadorBI.exibir_painel)
    cache: dict = {}
    return [avaliar_indicador(db, ctx, i, ini, fim, cache) for i in db.scalars(stmt.order_by(IndicadorBI.codigo))]


def historico_indicador(db: Session, ctx: Contexto, ind: IndicadorBI, meses: int) -> list[dict]:
    """Análise de desvio mês a mês (realizado × meta) — só para indicadores feitos de métricas de fluxo."""
    nomes = expressoes.nomes_da_formula(ind.formula, set(mt.METRICAS))
    posicoes = [n for n in nomes if mt.METRICAS[n].posicao]
    if posicoes:
        raise RegraNegocio(f"Histórico mensal indisponível: {', '.join(posicoes)} é posição atual, sem série")
    if not 2 <= meses <= 24:
        raise RegraNegocio("Histórico entre 2 e 24 meses")
    hoje = date.today()
    cache: dict = {}
    saida = []
    for a, m in mt.competencias(hoje.year, hoje.month, meses):
        ini, fim = date(a, m, 1), min(mt.ultimo_dia(a, m), hoje)
        r = avaliar_indicador(db, ctx, ind, ini, fim, cache)
        saida.append({"competencia": f"{a:04d}-{m:02d}", "valor": r["valor"], "meta": r["meta"], "desvio": r["desvio"],
                      "desvio_percentual": r["desvio_percentual"], "situacao": r["situacao"]})
    return saida


def rastreio_indicador(db: Session, ctx: Contexto, ind: IndicadorBI, ini: date, fim: date) -> dict:
    avaliado = avaliar_indicador(db, ctx, ind, ini, fim)
    avaliado["rastreio"] = [rastrear(db, ctx, c["codigo"], ini, fim, 200) for c in avaliado["componentes"]
                            if pode_metrica(ctx, mt.METRICAS[c["codigo"]])]
    return avaliado


PADRAO = [
    ("FATURAMENTO_MES", "Faturamento do período", "VENDAS", "FATURAMENTO", "MOEDA", "MAIOR"),
    ("MARGEM_BRUTA_PCT", "Margem bruta sobre a receita líquida", "VENDAS", "MARGEM_BRUTA / RECEITA_LIQUIDA * 100",
     "PERCENTUAL", "MAIOR"),
    ("DEVOLUCAO_PCT", "Devoluções sobre o faturamento", "VENDAS", "DEVOLUCOES / FATURAMENTO * 100", "PERCENTUAL",
     "MENOR"),
    ("INADIMPLENCIA_PCT", "Inadimplência da carteira", "FINANCEIRO", "INADIMPLENCIA", "PERCENTUAL", "MENOR"),
    ("COBERTURA_CAIXA", "Caixa sobre contas a pagar", "FINANCEIRO", "CAIXA_DISPONIVEL / CONTAS_PAGAR * 100",
     "PERCENTUAL", "MAIOR"),
    ("EBITDA_MARGEM", "Margem EBITDA", "CONTABIL", "EBITDA / RECEITA_DRE * 100", "PERCENTUAL", "MAIOR"),
    ("GIRO_ESTOQUE_KPI", "Giro do estoque", "ESTOQUE", "GIRO_ESTOQUE", "NUMERO", "MAIOR"),
    ("CONVERSAO_KPI", "Conversão de oportunidades", "COMERCIAL", "TAXA_CONVERSAO", "PERCENTUAL", "MAIOR"),
    ("SLA_KPI", "SLA de atendimento cumprido", "SERVICOS", "SLA_CUMPRIDO", "PERCENTUAL", "MAIOR"),
    ("TURNOVER_KPI", "Turnover de pessoal", "RH", "TURNOVER", "PERCENTUAL", "MENOR"),
]


def carregar_padrao(db: Session, coligada_id: int) -> list[str]:
    criados = []
    for codigo, nome, modulo, formula, unidade, sentido in PADRAO:
        if db.scalar(select(IndicadorBI.id).where(IndicadorBI.coligada_id == coligada_id, IndicadorBI.codigo == codigo)):
            continue
        db.add(IndicadorBI(coligada_id=coligada_id, codigo=codigo, nome=nome, modulo=modulo, formula=formula,
                           unidade=unidade, sentido=sentido, tolerancia_percentual=Decimal(10)))
        criados.append(codigo)
    db.flush()
    return criados


# ---- painel executivo ----------------------------------------------------------------------------------------

EXECUTIVO = {
    "VENDAS": ("FATURAMENTO", "RECEITA_LIQUIDA", "MARGEM_BRUTA", "TICKET_MEDIO", "PEDIDOS_ABERTOS", "ATRASOS_ENTREGA"),
    "COMERCIAL": ("PIPELINE", "PIPELINE_PONDERADO", "TAXA_CONVERSAO"),
    "FINANCEIRO": ("CAIXA_DISPONIVEL", "CONTAS_RECEBER", "CONTAS_PAGAR", "INADIMPLENCIA", "RECEBIMENTOS", "PAGAMENTOS"),
    "FISCAL": ("IMPOSTOS_VENDAS",),
    "CONTABIL": ("RECEITA_DRE", "EBITDA", "RESULTADO_LIQUIDO"),
    "ESTOQUE": ("ESTOQUE_VALOR", "GIRO_ESTOQUE", "COBERTURA_ESTOQUE"),
    "COMPRAS": ("COMPRAS", "SAVING"),
    "RH": ("HEADCOUNT", "TURNOVER"),
    "SERVICOS": ("SLA_CUMPRIDO", "CHAMADOS_ABERTOS"),
    "CONTRATOS": ("CONTRATOS_VIGENTES", "CONTRATOS_A_VENCER"),
}


def periodo_anterior(ini: date, fim: date) -> tuple[date, date]:
    dias = (fim - ini).days + 1
    return ini - timedelta(days=dias), ini - timedelta(days=1)


def painel_executivo(db: Session, ctx: Contexto, ini: date, fim: date, modulo: str | None = None) -> dict:
    if fim < ini:
        raise RegraNegocio("Data final anterior à inicial")
    if modulo and modulo not in EXECUTIVO:
        raise RegraNegocio(f"Módulo inválido: {modulo}")
    a_ini, a_fim = periodo_anterior(ini, fim)
    esc = escopo(ctx)
    modulos, falhas = [], []
    for nome, codigos in EXECUTIVO.items():
        if modulo and nome != modulo:
            continue
        itens = []
        for codigo in codigos:
            m = mt.METRICAS[codigo]
            if not pode_metrica(ctx, m):
                continue
            try:  # claude-2 — V10-BI-02: indicador que falha não derruba o painel; marca a fonte como parcial
                atual = m.valor(db, esc, ini, fim)
                anterior = None if m.posicao else m.valor(db, esc, a_ini, a_fim)
            except Exception:  # noqa: BLE001
                falhas.append(codigo)
                continue
            variacao = q((atual - anterior) * 100 / abs(anterior)) if anterior else None
            itens.append({"codigo": codigo, "nome": m.nome, "unidade": m.unidade, "valor": _f(atual),
                          "anterior": _f(anterior), "variacao_percentual": _f(variacao), "posicao": m.posicao,
                          "rastreavel": m.documentos is not None})
        if itens:
            modulos.append({"modulo": nome, "metricas": itens})
    serie_fat = None
    if modulo in (None, "VENDAS") and pode_metrica(ctx, mt.METRICAS["FATURAMENTO"]):
        hoje = date.today()
        try:
            serie_fat = [{"competencia": p["competencia"], "valor": _f(p["valor"])} for p in mt.serie_mensal(
                db, "FATURAMENTO", esc, mt.competencias(hoje.year, hoje.month, 12))]
        except Exception:  # noqa: BLE001 — claude-2 V10-BI-02: série fora do ar = fonte parcial
            falhas.append("FATURAMENTO_SERIE")
    try:  # claude-2 — V10-BI-02: falha nos indicadores com meta também só marca a fonte como parcial
        indicadores = desvios(db, ctx, ini, fim, somente_painel=True)
    except Exception:  # noqa: BLE001
        indicadores = []
        falhas.append("INDICADORES")
    return {"inicio": ini, "fim": fim, "anterior": {"inicio": a_ini, "fim": a_fim}, "atualizado_em": datetime.now(),
            "coligada": ctx.coligada.nome_fantasia or ctx.coligada.razao_social,
            "filiais": ctx.filiais_ids, "modulos": modulos,
            "indicadores": indicadores, "serie_faturamento": serie_fat,
            "fonte_parcial": bool(falhas), "falhas": falhas}


# ---- aging gerencial -------------------------------------------------------------------------------------------

def aging(db: Session, ctx: Contexto, tipo: str, corte: date, faixas: list[int], encargos: bool = True,
          parceiro_id: int | None = None) -> dict:
    """Saldo na data de corte (valor − baixas até o corte), por faixa de atraso configurável, com encargos."""
    from app.modules.financeiro import service as financeiro
    from app.modules.financeiro.models import Baixa, Titulo
    ctx.exigir("FIN_TITULOS", "consultar")
    if tipo not in ("RECEBER", "PAGAR"):
        raise RegraNegocio("Informe RECEBER ou PAGAR")
    if not faixas or len(faixas) > 8:
        raise RegraNegocio("Informe de 1 a 8 limites de faixa (dias)")
    if any(f <= 0 for f in faixas) or any(b <= a for a, b in zip(faixas, faixas[1:])):
        raise RegraNegocio("Faixas de atraso devem ser positivas e em ordem crescente, sem repetição")
    nomes = ["A vencer"] + [f"{a + 1} a {b}" for a, b in zip([0] + faixas, faixas)] + [f"Acima de {faixas[-1]}"]
    pagos = dict(db.execute(select(Baixa.titulo_id, func.sum(Baixa.valor)).join(Titulo, Baixa.titulo_id == Titulo.id)
                            .where(Titulo.filial_id.in_(ctx.filiais_ids or [0]), Titulo.tipo == tipo,
                                   Baixa.estornada.is_(False), Baixa.data <= corte).group_by(Baixa.titulo_id)).all())
    stmt = select(Titulo).where(Titulo.filial_id.in_(ctx.filiais_ids or [0]), Titulo.tipo == tipo,
                                Titulo.emissao <= corte, Titulo.status.not_in(("CANCELADO", "ACORDO")),
                                Titulo.adiantamento.is_(False))
    if parceiro_id:
        stmt = stmt.where(Titulo.parceiro_id == parceiro_id)
    resumo = {n: {"faixa": n, "quantidade": 0, "saldo": ZERO, "encargos": ZERO, "saldo_atualizado": ZERO} for n in nomes}
    parceiros: dict[int, dict] = {}
    titulos, total = [], {"saldo_principal": ZERO, "juros": ZERO, "multa": ZERO, "descontos": ZERO,
                          "saldo_atualizado": ZERO}
    link = "/financeiro/receber" if tipo == "RECEBER" else "/financeiro/pagar"
    for t in db.scalars(stmt.order_by(Titulo.vencimento, Titulo.id)):
        saldo = q(t.valor - Decimal(pagos.get(t.id) or 0))
        if saldo <= 0:
            continue
        atraso = (corte - t.vencimento).days
        indice = 0 if atraso <= 0 else next((i + 1 for i, f in enumerate(faixas) if atraso <= f), len(faixas) + 1)
        enc = financeiro.encargos(t, corte, saldo) if encargos else {"juros": ZERO, "multa": ZERO, "desconto": ZERO}
        atualizado = q(saldo + enc["juros"] + enc["multa"] - enc["desconto"])
        faixa = nomes[indice]
        r = resumo[faixa]
        r["quantidade"] += 1
        r["saldo"] += saldo
        r["encargos"] += enc["juros"] + enc["multa"] - enc["desconto"]
        r["saldo_atualizado"] += atualizado
        p = parceiros.setdefault(t.parceiro_id, {"parceiro_id": t.parceiro_id, "parceiro": t.parceiro.nome,
                                                 "titulos": 0, "saldo": ZERO, "vencido": ZERO})
        p["titulos"] += 1
        p["saldo"] += saldo
        if atraso > 0:
            p["vencido"] += saldo
        for k, v in (("saldo_principal", saldo), ("juros", enc["juros"]), ("multa", enc["multa"]),
                     ("descontos", enc["desconto"]), ("saldo_atualizado", atualizado)):
            total[k] += v
        titulos.append({"id": t.id, "documento": f"{t.prefixo}{t.numero}/{t.parcela}", "parceiro": t.parceiro.nome,
                        "emissao": t.emissao, "vencimento": t.vencimento, "atraso": max(atraso, 0), "faixa": faixa,
                        "saldo": _f(saldo), "juros": _f(enc["juros"]), "multa": _f(enc["multa"]),
                        "desconto": _f(enc["desconto"]), "saldo_atualizado": _f(atualizado), "link": link})
    soma = total["saldo_principal"]
    faixas_out = [{**r, "saldo": _f(r["saldo"]), "encargos": _f(r["encargos"]),
                   "saldo_atualizado": _f(r["saldo_atualizado"]),
                   "percentual": _f(r["saldo"] * 100 / soma) if soma else 0.0} for r in resumo.values()]
    return {"tipo": tipo, "data_corte": corte, "faixas_dias": faixas, "faixas": faixas_out,
            "totais": {k: _f(v) for k, v in total.items()},
            "percentual_vencido": _f((soma - resumo["A vencer"]["saldo"]) * 100 / soma) if soma else 0.0,
            "parceiros": sorted(({**p, "saldo": _f(p["saldo"]), "vencido": _f(p["vencido"])}
                                 for p in parceiros.values()), key=lambda x: -x["saldo"])[:50],
            "titulos": titulos}


# ---- margem e rentabilidade ---------------------------------------------------------------------------------

AGRUPAR_MARGEM = ("SKU", "MARCA", "CANAL", "VENDEDOR", "CLIENTE", "NOTA")


def margem(db: Session, ctx: Contexto, ini: date, fim: date, agrupar: str = "SKU", canal_id: int | None = None,
           marca_id: int | None = None, produto_id: int | None = None, vendedor_id: int | None = None) -> dict:
    """Margem de contribuição por item das notas de venda concluídas: receita líquida − CMV − frete − comissão.

    Receita líquida = bruto − desconto − ICMS − PIS − COFINS. Comissão: a apurada no comercial para a nota
    (crm_comissoes, origem NOTA); sem apuração, a estimada pelo percentual do vendedor sobre (bruto − desconto).
    Frete destacado na nota tratado como custo de entrega (CIF)."""
    from app.modules.cadastros.mestres_models import Marca, ProdutoClassificacao
    from app.modules.cadastros.models import Parceiro, Produto, Vendedor
    from app.modules.comercial.models import Canal, ComissaoLancamento, Equipe, EquipeMembro
    from app.modules.movimentos.models import Movimento, MovimentoItem, TipoMovimento
    ctx.exigir("MOV_VENDA", "consultar")
    if agrupar not in AGRUPAR_MARGEM:
        raise RegraNegocio(f"Agrupamento inválido: use {', '.join(AGRUPAR_MARGEM)}")
    if fim < ini:
        raise RegraNegocio("Data final anterior à inicial")
    if (fim - ini).days > 731:
        raise RegraNegocio("Período máximo de 2 anos")
    M, T, I = Movimento, TipoMovimento, MovimentoItem
    canal_por_vendedor: dict[int, tuple[int, str]] = {}
    for vid, cid, cnome in db.execute(select(EquipeMembro.vendedor_id, Canal.id, Canal.nome)
                                      .join(Equipe, EquipeMembro.equipe_id == Equipe.id)
                                      .join(Canal, Equipe.canal_id == Canal.id)
                                      .where(Equipe.coligada_id == ctx.coligada.id).order_by(Equipe.id)):
        canal_por_vendedor.setdefault(vid, (cid, cnome))
    stmt = (select(I, M.id, M.numero, M.serie, M.data_emissao, M.vendedor_id, Parceiro.nome, Produto.codigo,
                   Produto.descricao, Marca.id, Marca.nome, Vendedor.nome, Vendedor.comissao_percentual)
            .join(M, I.movimento_id == M.id).join(T, M.tipo_id == T.id).join(Produto, I.produto_id == Produto.id)
            .outerjoin(Parceiro, M.parceiro_id == Parceiro.id).outerjoin(Vendedor, M.vendedor_id == Vendedor.id)
            .outerjoin(ProdutoClassificacao, ProdutoClassificacao.produto_id == Produto.id)
            .outerjoin(Marca, ProdutoClassificacao.marca_id == Marca.id)
            .where(*mt._filtro_notas(escopo(ctx), "VENDA", "SAIDA", False, ini, fim)).order_by(M.data_emissao, M.id, I.item))
    if marca_id:
        stmt = stmt.where(ProdutoClassificacao.marca_id == marca_id)
    if produto_id:
        stmt = stmt.where(I.produto_id == produto_id)
    if vendedor_id:
        stmt = stmt.where(M.vendedor_id == vendedor_id)
    linhas = db.execute(stmt).all()
    notas = {r[1] for r in linhas}
    comissoes = defaultdict(lambda: ZERO)
    if notas:
        for origem_id, valor in db.execute(select(ComissaoLancamento.origem_id, func.sum(ComissaoLancamento.valor))
                                           .where(ComissaoLancamento.origem == "NOTA",
                                                  ComissaoLancamento.origem_id.in_(notas),
                                                  ComissaoLancamento.estado != "ESTORNADA")
                                           .group_by(ComissaoLancamento.origem_id)):
            comissoes[origem_id] = Decimal(valor)
    base_nota = defaultdict(lambda: ZERO)
    for r in linhas:
        base_nota[r[1]] += r[0].valor_bruto - r[0].valor_desconto
    itens, grupos = [], {}
    total = defaultdict(lambda: ZERO)
    for (it, mov_id, numero, serie, emissao, vend_id, cliente, sku, produto, mar_id, marca, vendedor,
         pct_comissao) in linhas:
        canal = canal_por_vendedor.get(vend_id) if vend_id else None
        if canal_id and (not canal or canal[0] != canal_id):
            continue
        base = it.valor_bruto - it.valor_desconto
        impostos = it.valor_icms + it.valor_pis + it.valor_cofins
        receita = q(base - impostos)
        cmv = q(it.quantidade * it.custo_unitario)
        frete = q(it.valor_frete)
        if mov_id in comissoes:
            comissao = q(comissoes[mov_id] * base / base_nota[mov_id]) if base_nota[mov_id] else ZERO
            estimada = False
        else:
            comissao = q(base * (pct_comissao or ZERO) / 100)
            estimada = bool(pct_comissao)
        mc = q(receita - cmv - frete - comissao)
        chave = {"SKU": sku, "MARCA": marca or "(sem marca)", "CANAL": canal[1] if canal else "(sem canal)",
                 "VENDEDOR": vendedor or "(sem vendedor)", "CLIENTE": cliente or "(sem cliente)",
                 "NOTA": f"NF {numero or mov_id}"}[agrupar]
        rotulo = f"{sku} {produto}" if agrupar == "SKU" else chave
        g = grupos.setdefault(chave, {"chave": chave, "rotulo": rotulo, "receita_bruta": ZERO, "receita_liquida": ZERO,
                                      "impostos": ZERO, "cmv": ZERO, "frete": ZERO, "comissoes": ZERO,
                                      "margem_contribuicao": ZERO, "quantidade": ZERO})
        for k, v in (("receita_bruta", base), ("receita_liquida", receita), ("impostos", impostos), ("cmv", cmv),
                     ("frete", frete), ("comissoes", comissao), ("margem_contribuicao", mc),
                     ("quantidade", it.quantidade)):
            g[k] += v
            total[k] += v
        itens.append({"movimento_id": mov_id, "venda": f"NF {numero or mov_id}", "data": emissao, "sku": sku,
                      "produto": produto, "cliente": cliente, "quantidade": float(it.quantidade),
                      "receita": _f(receita), "custo": _f(cmv), "frete": _f(frete), "comissao": _f(comissao),
                      "comissao_estimada": estimada, "margem": _f(mc),
                      "margem_percentual": _f(mc * 100 / receita) if receita else None,
                      "link": f"/movimentos/{mov_id}"})

    def saida(g: dict) -> dict:
        r = {k: (_f(v) if isinstance(v, Decimal) else v) for k, v in g.items()}
        r["margem_percentual"] = _f(g["margem_contribuicao"] * 100 / g["receita_liquida"]) if g["receita_liquida"] else None
        return r
    tot = saida({"chave": "TOTAL", "rotulo": "Total", **{k: total[k] for k in (
        "receita_bruta", "receita_liquida", "impostos", "cmv", "frete", "comissoes", "margem_contribuicao",
        "quantidade")}})
    return {"inicio": ini, "fim": fim, "agrupar": agrupar, "totais": tot,
            "grupos": sorted((saida(g) for g in grupos.values()), key=lambda x: -(x["margem_contribuicao"] or 0)),
            "itens": itens[:2000], "itens_truncados": len(itens) > 2000}


# ---- projeção de fluxo de caixa ---------------------------------------------------------------------------------

CENARIOS = ("OTIMISTA", "REALISTA", "PESSIMISTA")


def projecao_fluxo(db: Session, ctx: Contexto, horizonte_dias: int, cenario: str = "REALISTA",
                   probabilidade_recebimento: Decimal | None = None, saldo_minimo: Decimal = ZERO,
                   conta_bancaria_id: int | None = None, incluir_pedidos: bool = True,
                   incluir_recorrentes: bool = True) -> dict:
    """Projeção diária: títulos pela previsão de baixa + pedidos aprovados + recorrências (tesouraria.fluxo_projetado),
    com as entradas ajustadas pela probabilidade de recebimento do cenário.

    Probabilidade padrão: OTIMISTA 100%; REALISTA 100% − inadimplência atual; PESSIMISTA 100% − 2 × inadimplência."""
    from app.modules.financeiro.models import ContaBancaria, Titulo
    from app.modules.financeiro.service import saldos_contas
    from app.modules.tesouraria.service import fluxo_projetado
    ctx.exigir("FIN_FLUXO", "consultar")
    if not 1 <= horizonte_dias <= 365:
        raise RegraNegocio("Horizonte entre 1 e 365 dias")
    if cenario not in CENARIOS:
        raise RegraNegocio(f"Cenário inválido: use {', '.join(CENARIOS)}")
    esc = escopo(ctx)
    inad = mt.METRICAS["INADIMPLENCIA"].valor(db, esc, date.today(), date.today())
    if probabilidade_recebimento is None:
        probabilidade_recebimento = {"OTIMISTA": Decimal(100), "REALISTA": 100 - inad,
                                     "PESSIMISTA": max(ZERO, 100 - 2 * inad)}[cenario]
    prob = Decimal(str(probabilidade_recebimento))
    if not ZERO <= prob <= 100:
        raise RegraNegocio("Probabilidade de recebimento entre 0 e 100%")
    inicio = date.today()
    fim = inicio + timedelta(days=horizonte_dias - 1)
    contas = mt._contas(db, esc)
    if conta_bancaria_id:
        conta = db.get(ContaBancaria, conta_bancaria_id)
        if conta is None or conta.coligada_id != ctx.coligada.id or conta not in contas:
            raise HTTPException(404, "Conta bancária não encontrada")
        contas = [conta]
    saldos = saldos_contas(db, inicio - timedelta(days=1))
    saldo_inicial = q(sum((saldos[c.id]["saldo"] for c in contas if c.id in saldos), ZERO))
    base = fluxo_projetado(db, ctx.coligada.id, esc.filiais, inicio, fim, incluir_pedidos, incluir_recorrentes)
    por_dia = {d["data"]: d for d in base["dias"]}
    saldo, dias, alertas = saldo_inicial, [], []
    tot_e = tot_s = ZERO
    menor = (saldo_inicial, inicio)
    d = inicio
    while d <= fim:
        b = por_dia.get(d)
        entradas = q(b["entradas"] * prob / 100) if b else ZERO
        saidas = q(b["saidas"]) if b else ZERO
        saldo = q(saldo + entradas - saidas)
        tot_e += entradas
        tot_s += saidas
        if saldo < menor[0]:
            menor = (saldo, d)
        abaixo = saldo < saldo_minimo
        if abaixo:
            alertas.append({"dia": d, "saldo": _f(saldo), "falta": _f(saldo_minimo - saldo)})
        if b or abaixo or d in (inicio, fim):
            dias.append({"dia": d, "entradas": _f(entradas), "entradas_brutas": _f(b["entradas"]) if b else 0.0,
                         "saidas": _f(saidas), "saldo": _f(saldo), "abaixo_minimo": abaixo,
                         "origens": {k: _f(v) for k, v in b["origens"].items()} if b else {}})
        d += timedelta(days=1)
    previstos = [{"id": t.id, "tipo": t.tipo, "documento": f"{t.prefixo}{t.numero}/{t.parcela}",
                  "parceiro": t.parceiro.nome, "previsao": t.data_previsao_baixa, "saldo": _f(t.saldo),
                  "link": "/financeiro/receber" if t.tipo == "RECEBER" else "/financeiro/pagar"}
                 for t in db.scalars(select(Titulo).where(
                     Titulo.filial_id.in_(esc.filiais), Titulo.status.in_(("ABERTO", "PARCIAL")),
                     Titulo.data_previsao_baixa <= fim).order_by(Titulo.data_previsao_baixa).limit(300))]
    return {"inicio": inicio, "fim": fim, "cenario": cenario, "probabilidade_recebimento": _f(prob),
            "inadimplencia_atual": _f(inad), "saldo_inicial": _f(saldo_inicial), "saldo_minimo": _f(saldo_minimo),
            "entradas": _f(tot_e), "saidas": _f(tot_s), "saldo_final": _f(saldo), "menor_saldo": _f(menor[0]),
            "dia_menor_saldo": menor[1], "contas": [c.descricao for c in contas], "dias": dias, "alertas": alertas,
            "titulos_previstos": previstos}


# ---- relatórios gerenciais (construtor visual e relatórios prontos) -------------------------------------------

TIPOS_RELATORIO = ("CONSULTA", "AGING", "MARGEM", "FLUXO", "INDICADORES", "EXECUTIVO")
OPERADORES_FILTRO = ("=", "!=", "in", "contem", ">", ">=", "<", "<=")


def _cubo(ctx: Contexto, chave: str | None):
    from app.modules.consultas import cubos as cb
    cubo = cb.CUBOS.get(chave or "")
    if cubo is None:
        raise RegraNegocio(f"Dataset inválido: {chave}")
    ctx.exigir(cubo.recurso, "consultar")
    return cubo


def validar_relatorio(ctx: Contexto, dados: dict) -> None:
    tipo = dados.get("tipo", "CONSULTA")
    if tipo not in TIPOS_RELATORIO:
        raise RegraNegocio(f"Tipo de relatório inválido: {tipo}")
    if dados.get("periodo") not in mt.PERIODOS:
        raise RegraNegocio(f"Período inválido: {dados.get('periodo')}")
    mt.resolver_periodo(dados["periodo"], dados.get("data_de"), dados.get("data_ate"))
    if not 1 <= int(dados.get("limite_linhas") or 0) <= 20000:
        raise RegraNegocio("Limite de linhas entre 1 e 20.000")
    if tipo != "CONSULTA":
        _parametros_prontos(tipo, dados.get("parametros") or {})
        return
    cubo = _cubo(ctx, dados.get("dataset"))
    campos, medidas = dados.get("campos") or [], dados.get("metricas") or []
    if not medidas:
        raise RegraNegocio("Escolha ao menos uma métrica (medida)")
    for c in campos:
        if c not in cubo.dimensoes:
            raise RegraNegocio(f"Campo {c} não pertence ao dataset {cubo.nome}")
    for m in medidas:
        if m not in cubo.medidas:
            raise RegraNegocio(f"Métrica {m} não pertence ao dataset {cubo.nome}")
    for f in dados.get("filtros") or []:
        if f.get("campo") not in cubo.dimensoes:
            raise RegraNegocio(f"Filtro sobre campo inexistente: {f.get('campo')}")
        if f.get("operador") not in OPERADORES_FILTRO:
            raise RegraNegocio(f"Operador de filtro inválido: {f.get('operador')}")
        if f.get("valor") in (None, ""):
            raise RegraNegocio(f"Informe o valor do filtro de {f.get('campo')}")
        if f.get("tipo", "TEXTO") not in ("TEXTO", "NUMERO", "DATA"):
            raise RegraNegocio("Tipo de filtro inválido: TEXTO, NUMERO ou DATA")
        if f.get("tipo") == "NUMERO" and f["operador"] != "in":
            try:
                Decimal(str(f["valor"]))
            except Exception:  # noqa: BLE001
                raise RegraNegocio(f"Valor numérico inválido no filtro de {f['campo']}") from None
    ordem = (dados.get("ordenacao") or "").lstrip("-")
    if ordem and ordem not in campos + medidas:
        raise RegraNegocio("Ordenação deve usar um campo ou métrica escolhidos")


def _parametros_prontos(tipo: str, p: dict) -> dict:
    if tipo == "AGING":
        if p.get("tipo", "RECEBER") not in ("RECEBER", "PAGAR"):
            raise RegraNegocio("Aging: informe RECEBER ou PAGAR")
        faixas = p.get("faixas") or [30, 60, 90, 180]
        if any(int(f) <= 0 for f in faixas) or any(int(b) <= int(a) for a, b in zip(faixas, faixas[1:])):
            raise RegraNegocio("Faixas de atraso devem ser positivas e crescentes")
    if tipo == "MARGEM" and p.get("agrupar", "SKU") not in AGRUPAR_MARGEM:
        raise RegraNegocio("Margem: agrupamento inválido")
    if tipo == "FLUXO" and not 1 <= int(p.get("horizonte_dias", 30)) <= 365:
        raise RegraNegocio("Fluxo: horizonte entre 1 e 365 dias")
    return p


def relatorio_out(r: RelatorioBI) -> dict:
    return {"id": r.id, "nome": r.nome, "tipo": r.tipo, "dataset": r.dataset, "campos": json.loads(r.campos),
            "metricas": json.loads(r.metricas), "filtros": json.loads(r.filtros), "ordenacao": r.ordenacao,
            "limite_linhas": r.limite_linhas, "periodo": r.periodo, "data_de": r.data_de, "data_ate": r.data_ate,
            "parametros": json.loads(r.parametros or "{}"), "exportacao_autorizada": r.exportacao_autorizada,
            "compartilhado": r.compartilhado, "proprietario_id": r.proprietario_id,
            "atualizado_em": r.atualizado_em}


def aplicar_relatorio(r: RelatorioBI, dados: dict) -> None:
    r.nome, r.tipo, r.dataset = dados["nome"], dados.get("tipo", "CONSULTA"), dados.get("dataset")
    r.campos, r.metricas = json.dumps(dados.get("campos") or []), json.dumps(dados.get("metricas") or [])
    r.filtros = json.dumps(dados.get("filtros") or [], default=str)
    r.ordenacao, r.limite_linhas = dados.get("ordenacao") or None, int(dados.get("limite_linhas") or 1000)
    r.periodo, r.data_de, r.data_ate = dados["periodo"], dados.get("data_de"), dados.get("data_ate")
    r.parametros = json.dumps(dados.get("parametros") or {}, default=str)
    r.exportacao_autorizada, r.compartilhado = bool(dados.get("exportacao_autorizada")), bool(dados.get("compartilhado"))


def relatorio_visivel(db: Session, ctx: Contexto, id: int) -> RelatorioBI:
    r = db.get(RelatorioBI, id)
    if r is None or r.coligada_id != ctx.coligada.id or not (
            r.compartilhado or r.proprietario_id == ctx.usuario.id or ctx.usuario.admin):
        raise HTTPException(404, "Relatório não encontrado")
    return r


def _filtros_cubo(filtros: list[dict]) -> list[dict]:
    saida = []
    for f in filtros:
        valor = f["valor"]
        valores = [v.strip() for v in str(valor).split(";") if v.strip()] if f["operador"] == "in" else [valor]
        if f.get("tipo") == "NUMERO":
            valores = [float(v) for v in valores]
        saida.append({"dimensao": f["campo"], "operador": f["operador"], "valores": valores})
    return saida


def executar_relatorio(db: Session, ctx: Contexto, r: RelatorioBI) -> dict:
    """Roda o relatório com as permissões e o escopo do contexto; devolve colunas, linhas e totais."""
    ini, fim = mt.resolver_periodo(r.periodo, r.data_de, r.data_ate)
    subtitulo = f"Período {ini:%d/%m/%Y} a {fim:%d/%m/%Y}"
    p = json.loads(r.parametros or "{}")
    if r.tipo == "CONSULTA":
        from app.modules.consultas import cubos as cb
        cubo = _cubo(ctx, r.dataset)
        campos, medidas = json.loads(r.campos), json.loads(r.metricas)
        res = cb.consultar(db, cubo, ctx.filiais_ids, ctx.coligada.id, campos, [], medidas,
                           _filtros_cubo(json.loads(r.filtros)), ini if cubo.data is not None else None,
                           fim if cubo.data is not None else None, limite=20000)
        linhas = res["registros"]
        if r.ordenacao:
            campo = r.ordenacao.lstrip("-")
            linhas.sort(key=lambda x: (x.get(campo) is None, x.get(campo) if x.get(campo) is not None else 0),
                        reverse=r.ordenacao.startswith("-"))
        truncado = len(linhas) > r.limite_linhas or res["truncado"]
        linhas = linhas[:r.limite_linhas]
        colunas = [{"chave": c, "rotulo": res["rotulos"][c], "tipo": "texto"} for c in campos] + [
            {"chave": m, "rotulo": res["rotulos"][m], "tipo": "moeda" if res["formatos"][m] == "moeda" else "numero"}
            for m in medidas]
        totais = {m: round(sum((x.get(m) or 0) for x in linhas), 2) for m in medidas}
        return {"titulo": r.nome, "subtitulo": f"{cubo.nome} — {subtitulo}", "colunas": colunas, "linhas": linhas,
                "totais": totais, "truncado": truncado}
    if r.tipo == "AGING":
        res = aging(db, ctx, p.get("tipo", "RECEBER"), date.today(), [int(f) for f in p.get("faixas") or [30, 60, 90, 180]],
                    bool(p.get("encargos", True)))
        colunas = [{"chave": "documento", "rotulo": "Título", "tipo": "texto"},
                   {"chave": "parceiro", "rotulo": "Parceiro", "tipo": "texto"},
                   {"chave": "vencimento", "rotulo": "Vencimento", "tipo": "data"},
                   {"chave": "atraso", "rotulo": "Dias de atraso", "tipo": "numero"},
                   {"chave": "faixa", "rotulo": "Faixa", "tipo": "texto"},
                   {"chave": "saldo", "rotulo": "Saldo principal", "tipo": "moeda"},
                   {"chave": "saldo_atualizado", "rotulo": "Saldo atualizado", "tipo": "moeda"}]
        return {"titulo": r.nome, "subtitulo": f"Aging {res['tipo']} na data de corte {date.today():%d/%m/%Y}",
                "colunas": colunas, "linhas": res["titulos"][:r.limite_linhas],
                "totais": {"saldo": res["totais"]["saldo_principal"], "saldo_atualizado": res["totais"]["saldo_atualizado"]},
                "truncado": len(res["titulos"]) > r.limite_linhas}
    if r.tipo == "MARGEM":
        res = margem(db, ctx, ini, fim, p.get("agrupar", "SKU"))
        colunas = [{"chave": "rotulo", "rotulo": res["agrupar"].title(), "tipo": "texto"}] + [
            {"chave": k, "rotulo": rot, "tipo": "moeda"} for k, rot in (
                ("receita_liquida", "Receita líquida"), ("impostos", "Impostos"), ("cmv", "CMV"), ("frete", "Frete"),
                ("comissoes", "Comissões"), ("margem_contribuicao", "Margem de contribuição"))] + [
            {"chave": "margem_percentual", "rotulo": "Margem %", "tipo": "numero"}]
        return {"titulo": r.nome, "subtitulo": f"Margem por {res['agrupar'].lower()} — {subtitulo}", "colunas": colunas,
                "linhas": res["grupos"][:r.limite_linhas],
                "totais": {k: res["totais"][k] for k in ("receita_liquida", "impostos", "cmv", "frete", "comissoes",
                                                         "margem_contribuicao")},
                "truncado": len(res["grupos"]) > r.limite_linhas}
    if r.tipo == "FLUXO":
        res = projecao_fluxo(db, ctx, int(p.get("horizonte_dias", 30)), p.get("cenario", "REALISTA"),
                             saldo_minimo=Decimal(str(p.get("saldo_minimo", 0))))
        colunas = [{"chave": "dia", "rotulo": "Dia", "tipo": "data"}, {"chave": "entradas", "rotulo": "Entradas", "tipo": "moeda"},
                   {"chave": "saidas", "rotulo": "Saídas", "tipo": "moeda"}, {"chave": "saldo", "rotulo": "Saldo", "tipo": "moeda"}]
        return {"titulo": r.nome, "subtitulo": f"Projeção {res['cenario'].lower()} até {res['fim']:%d/%m/%Y}",
                "colunas": colunas, "linhas": [{**d, "dia": str(d["dia"])} for d in res["dias"]][:r.limite_linhas],
                "totais": {"entradas": res["entradas"], "saidas": res["saidas"]}, "truncado": False}
    if r.tipo == "INDICADORES":
        linhas = desvios(db, ctx, ini, fim)
        colunas = [{"chave": "codigo", "rotulo": "Código", "tipo": "texto"}, {"chave": "nome", "rotulo": "Indicador", "tipo": "texto"},
                   {"chave": "valor", "rotulo": "Valor", "tipo": "numero"}, {"chave": "meta", "rotulo": "Meta", "tipo": "numero"},
                   {"chave": "desvio", "rotulo": "Desvio", "tipo": "numero"},
                   {"chave": "desvio_percentual", "rotulo": "Desvio %", "tipo": "numero"},
                   {"chave": "situacao", "rotulo": "Situação", "tipo": "texto"}]
        return {"titulo": r.nome, "subtitulo": f"Indicadores — {subtitulo}", "colunas": colunas,
                "linhas": [{k: v for k, v in l.items() if k != "componentes"} for l in linhas][:r.limite_linhas],
                "totais": None, "truncado": False}
    # EXECUTIVO
    res = painel_executivo(db, ctx, ini, fim)
    linhas = [{"modulo": g["modulo"], **m} for g in res["modulos"] for m in g["metricas"]]
    colunas = [{"chave": "modulo", "rotulo": "Módulo", "tipo": "texto"}, {"chave": "nome", "rotulo": "Métrica", "tipo": "texto"},
               {"chave": "valor", "rotulo": "Valor", "tipo": "numero"}, {"chave": "anterior", "rotulo": "Período anterior", "tipo": "numero"},
               {"chave": "variacao_percentual", "rotulo": "Variação %", "tipo": "numero"}]
    return {"titulo": r.nome, "subtitulo": f"Painel executivo — {subtitulo}", "colunas": colunas,
            "linhas": linhas[:r.limite_linhas], "totais": None, "truncado": False}


def exportar_relatorio(db: Session, ctx: Contexto, r: RelatorioBI, formato: str) -> tuple[bytes, str, str]:
    from app.modules.consultas import exportacao
    if not r.exportacao_autorizada:
        raise RegraNegocio("Exportação não autorizada para este relatório")
    if formato not in ("xlsx", "pdf", "csv"):
        raise RegraNegocio("Formato inválido: xlsx, pdf ou csv")
    dados = executar_relatorio(db, ctx, r)
    return exportacao.exportar(dados["titulo"], dados["subtitulo"], dados["colunas"], dados["linhas"], formato,
                               ctx.usuario.nome, dados["totais"])


# ---- dashboards configuráveis ----------------------------------------------------------------------------------

TIPOS_GRAFICO = ("NUMERO", "BARRAS", "LINHA", "MEDIDOR", "TABELA")


def validar_dashboard(db: Session, ctx: Contexto, dados: dict) -> None:
    if dados.get("layout") not in (1, 2, 3, 4):
        raise RegraNegocio("Layout de 1 a 4 colunas")
    if dados.get("periodicidade_atualizacao") not in ("MANUAL", "5MIN", "15MIN", "HORA"):
        raise RegraNegocio("Periodicidade de atualização inválida")
    if dados.get("periodo") not in mt.PERIODOS or dados.get("periodo") == "PERSONALIZADO":
        raise RegraNegocio("Período do dashboard inválido")
    if dados.get("compartilhamento") not in ("PRIVADO", "COLIGADA", "PERFIS"):
        raise RegraNegocio("Compartilhamento inválido")
    if dados["compartilhamento"] == "PERFIS" and not dados.get("perfis"):
        raise RegraNegocio("Compartilhamento por perfis exige ao menos um perfil")
    cards = dados.get("cards") or []
    if not 1 <= len(cards) <= 24:
        raise RegraNegocio("O dashboard precisa de 1 a 24 widgets")
    posicoes = [c["posicao"] for c in cards]
    if len(set(posicoes)) != len(posicoes):
        raise RegraNegocio("Dois widgets na mesma posição")
    for c in cards:
        if c["tipo_grafico"] not in TIPOS_GRAFICO:
            raise RegraNegocio(f"Tipo de gráfico inválido: {c['tipo_grafico']}")
        if not 1 <= c.get("largura", 1) <= dados["layout"]:
            raise RegraNegocio(f"Largura do widget {c['titulo']} maior que o layout")
        _validar_card(db, ctx, c)


def _validar_card(db: Session, ctx: Contexto, c: dict) -> None:
    ref, tipo = c["metrica"], c["tipo_grafico"]
    if ref.startswith("KPI:"):
        ind = indicador_da_coligada(db, ctx, ref[4:])
        if tipo == "MEDIDOR" and ind.meta is None:
            raise RegraNegocio(f"Medidor exige indicador com meta: {ind.codigo} não tem meta")
        if tipo == "TABELA":
            raise RegraNegocio("Indicador não se exibe em tabela; use número, medidor, linha ou barras")
        if tipo in ("LINHA", "BARRAS"):
            nomes = expressoes.nomes_da_formula(ind.formula, set(mt.METRICAS))
            if any(mt.METRICAS[n].posicao for n in nomes):
                raise RegraNegocio(f"{ind.codigo} usa métrica de posição: sem série para {tipo.lower()}")
        return
    if ref.startswith("REL:"):
        if not ref[4:].isdigit():
            raise RegraNegocio(f"Referência de relatório inválida: {ref}")
        relatorio_visivel(db, ctx, int(ref[4:]))
        if tipo not in ("TABELA", "BARRAS"):
            raise RegraNegocio("Relatório se exibe em tabela ou barras")
        return
    m = mt.metrica(ref)
    if tipo == "MEDIDOR":
        raise RegraNegocio("Medidor exige um indicador com meta (KPI:<código>)")
    if tipo in ("LINHA", "BARRAS") and m.posicao:
        raise RegraNegocio(f"{m.codigo} é posição atual: sem série para {tipo.lower()}")


def dashboard_visivel(db: Session, ctx: Contexto, d: DashboardBI) -> bool:
    if d.coligada_id != ctx.coligada.id:
        return False
    if d.proprietario_id == ctx.usuario.id or ctx.usuario.admin or d.compartilhamento == "COLIGADA":
        return True
    if d.compartilhamento == "PERFIS":
        from app.modules.seguranca.models import UsuarioAcesso
        meus = set(db.scalars(select(UsuarioAcesso.perfil_id).where(UsuarioAcesso.usuario_id == ctx.usuario.id,
                                                                   UsuarioAcesso.coligada_id == ctx.coligada.id)))
        return bool(meus & {int(p) for p in (d.perfis or "").split(",") if p})
    return False


def aplicar_dashboard(d: DashboardBI, dados: dict) -> None:
    d.nome, d.fonte_dados, d.layout = dados["nome"], dados.get("fonte_dados", "METRICAS"), dados["layout"]
    d.periodicidade_atualizacao, d.periodo = dados["periodicidade_atualizacao"], dados["periodo"]
    d.compartilhamento = dados["compartilhamento"]
    d.perfis = ",".join(str(p) for p in sorted(set(dados.get("perfis") or []))) or None
    d.cards.clear()
    for c in sorted(dados["cards"], key=lambda x: x["posicao"]):
        d.cards.append(CardDashboard(titulo=c["titulo"], tipo_grafico=c["tipo_grafico"], metrica=c["metrica"],
                                     filtros=json.dumps(c.get("filtros") or {}), posicao=c["posicao"],
                                     largura=c.get("largura", 1)))


def dashboard_out(d: DashboardBI, ctx: Contexto) -> dict:
    return {"id": d.id, "nome": d.nome, "proprietario_id": d.proprietario_id, "fonte_dados": d.fonte_dados,
            "layout": d.layout, "periodicidade_atualizacao": d.periodicidade_atualizacao, "periodo": d.periodo,
            "compartilhamento": d.compartilhamento, "perfis": [int(p) for p in (d.perfis or "").split(",") if p],
            "meu": d.proprietario_id == ctx.usuario.id, "atualizado_em": d.atualizado_em,
            "cards": [{"id": c.id, "titulo": c.titulo, "tipo_grafico": c.tipo_grafico, "metrica": c.metrica,
                       "filtros": json.loads(c.filtros or "{}"), "posicao": c.posicao, "largura": c.largura}
                      for c in d.cards]}


def dados_dashboard(db: Session, ctx: Contexto, d: DashboardBI) -> dict:
    ini, fim = mt.resolver_periodo(d.periodo)
    cache: dict = {}
    saida = []
    for c in d.cards:
        filtros = json.loads(c.filtros or "{}")
        meses = int(filtros.get("meses", 6))
        item = {"id": c.id, "titulo": c.titulo, "tipo_grafico": c.tipo_grafico, "metrica": c.metrica,
                "largura": c.largura, "posicao": c.posicao}
        try:
            c_ini, c_fim = mt.resolver_periodo(filtros["periodo"]) if filtros.get("periodo") else (ini, fim)
            if c.metrica.startswith("KPI:"):
                ind = indicador_da_coligada(db, ctx, c.metrica[4:])
                if c.tipo_grafico in ("LINHA", "BARRAS"):
                    item["serie"] = historico_indicador(db, ctx, ind, min(max(meses, 2), 24))
                    item["unidade"] = ind.unidade
                else:
                    item.update(avaliar_indicador(db, ctx, ind, c_ini, c_fim, cache))
                    item["titulo"], item["id"] = c.titulo, c.id
            elif c.metrica.startswith("REL:"):
                r = relatorio_visivel(db, ctx, int(c.metrica[4:]))
                item["relatorio"] = executar_relatorio(db, ctx, r)
                item["relatorio"]["linhas"] = item["relatorio"]["linhas"][:50]
            else:
                m = exigir_metrica(ctx, c.metrica)
                item["unidade"] = m.unidade
                if c.tipo_grafico in ("LINHA", "BARRAS"):
                    item["serie"] = serie(db, ctx, c.metrica, min(max(meses, 2), 36))
                elif c.tipo_grafico == "TABELA":
                    item["documentos"] = rastrear(db, ctx, c.metrica, c_ini, c_fim, 20)["documentos"]
                else:
                    item["valor"] = _f(m.valor(db, escopo(ctx), c_ini, c_fim))
        except (RegraNegocio, HTTPException) as exc:
            item["erro"] = str(getattr(exc, "detail", exc))
        saida.append(item)
    return {"id": d.id, "nome": d.nome, "inicio": ini, "fim": fim, "atualizado_em": datetime.now(), "cards": saida}
