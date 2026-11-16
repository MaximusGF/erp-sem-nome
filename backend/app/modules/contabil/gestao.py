"""Gestão contábil: lotes, competência, conciliação com auxiliares, reabertura com trilha, DFC, DMPL,
consolidação, fechamento assistido e painel (Atlas ERP-0154, 0157, 0164 a 0167, 0169).

Nada aqui grava no razão por fora: todo lançamento passa por `contabil.service.lancar`, que valida período,
conta analítica, centro de custo e o equilíbrio débito = crédito.
"""
import json
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, ultimo_dia_mes
from app.modules.contabil import service as contabil
from app.modules.contabil.models import (
    CompetenciaLancada, ConciliacaoContabil, EliminacaoConsolidacao, ItemLote, Lancamento, LoteContabil, Partida,
    PeriodoContabil, PlanoConta, ProgramacaoCompetencia, ReaberturaPeriodo,
)
from app.modules.contabil.service import PartidaDados


def _competencia(texto: str) -> tuple[int, int]:
    try:
        ano, mes = (int(x) for x in texto.split("-"))
        date(ano, mes, 1)
        return ano, mes
    except (ValueError, TypeError):
        raise RegraNegocio("Competência no formato AAAA-MM") from None


# ---- lotes ------------------------------------------------------------------------------------

def criar_lote(db: Session, coligada_id: int, descricao: str, itens: list[dict], usuario_id: int | None,
               origem: str = "MANUAL") -> LoteContabil:
    if not itens:
        raise RegraNegocio("Lote sem lançamentos")
    numero = (db.scalar(select(func.max(LoteContabil.numero)).where(LoteContabil.coligada_id == coligada_id)) or 0) + 1
    lote = LoteContabil(coligada_id=coligada_id, numero=numero, descricao=descricao, origem=origem,
                        criado_por=usuario_id)
    for it in itens:
        lote.itens.append(ItemLote(filial_id=it.get("filial_id"), data=it["data"], historico=it["historico"][:250],
                                   partidas=json.dumps(it["partidas"], default=str)))
    db.add(lote)
    db.flush()
    return lote


def conferir_lote(db: Session, lote: LoteContabil, usuario_id: int | None) -> dict:
    """Valida cada lançamento sem gravar (savepoint desfeito). Lote sem erro fica CONFERIDO."""
    if lote.estado not in ("ABERTO", "CONFERIDO"):
        raise RegraNegocio(f"Lote {lote.estado.lower()}")
    erros, debitos = [], ZERO
    for n, item in enumerate(lote.itens, start=1):
        partidas = [PartidaDados(p["conta_id"], p["tipo"], Decimal(str(p["valor"])), p.get("centro_custo_id"),
                                 p.get("historico")) for p in json.loads(item.partidas)]
        ponto = db.begin_nested()
        try:
            contabil.lancar(db, coligada_id=lote.coligada_id, filial_id=item.filial_id, data=item.data,
                            historico=item.historico, partidas=partidas, origem="LOTE", origem_id=lote.id)
            debitos += sum((p.valor for p in partidas if p.tipo == "D"), ZERO)
        except RegraNegocio as e:
            erros.append({"item": n, "data": item.data, "historico": item.historico, "erro": str(e)})
        finally:
            ponto.rollback()
    if not erros:
        lote.estado, lote.conferido_por = "CONFERIDO", usuario_id
    db.flush()
    return {"lote_id": lote.id, "lancamentos": len(lote.itens), "total_debitos": q(debitos), "erros": erros,
            "conferido": not erros}


def efetivar_lote(db: Session, lote: LoteContabil, usuario_id: int | None) -> LoteContabil:
    if lote.estado != "CONFERIDO":
        raise RegraNegocio("Confira o lote antes de efetivar")
    for item in lote.itens:
        partidas = [PartidaDados(p["conta_id"], p["tipo"], Decimal(str(p["valor"])), p.get("centro_custo_id"),
                                 p.get("historico")) for p in json.loads(item.partidas)]
        lanc = contabil.lancar(db, coligada_id=lote.coligada_id, filial_id=item.filial_id, data=item.data,
                               historico=item.historico, partidas=partidas, origem="LOTE", origem_id=lote.id)
        item.lancamento_id = lanc.id if lanc else None
    lote.estado, lote.efetivado_por, lote.efetivado_em = "EFETIVADO", usuario_id, datetime.now()
    db.flush()
    return lote


def cancelar_lote(lote: LoteContabil) -> LoteContabil:
    if lote.estado not in ("ABERTO", "CONFERIDO"):
        raise RegraNegocio("Só lote não efetivado pode ser cancelado; efetivado se estorna")
    lote.estado = "CANCELADO"
    return lote


def estornar_lote(db: Session, lote: LoteContabil, data: date) -> LoteContabil:
    if lote.estado != "EFETIVADO":
        raise RegraNegocio("Só lote efetivado pode ser estornado")
    contabil.estornar_origem(db, "LOTE", lote.id, data)
    lote.estado = "ESTORNADO"
    db.flush()
    return lote


# ---- provisões e apropriação ----------------------------------------------------------------

def gerar_competencia(db: Session, coligada_id: int, competencia: str) -> list[CompetenciaLancada]:
    """Lança a parcela da competência de cada programação ativa. Rodar de novo não duplica."""
    ano, mes = _competencia(competencia)
    data = ultimo_dia_mes(ano, mes)
    feitos = []
    for prog in db.scalars(select(ProgramacaoCompetencia).where(ProgramacaoCompetencia.coligada_id == coligada_id,
                                                               ProgramacaoCompetencia.ativa)):
        a0, m0 = _competencia(prog.competencia_inicial)
        parcela = (ano * 12 + mes) - (a0 * 12 + m0) + 1
        if not 1 <= parcela <= prog.parcelas:
            continue
        if db.scalar(select(CompetenciaLancada.id).where(CompetenciaLancada.programacao_id == prog.id,
                                                         CompetenciaLancada.competencia == competencia)):
            continue
        base = q(prog.valor_total / prog.parcelas)
        valor = q(prog.valor_total - base * (prog.parcelas - 1)) if parcela == prog.parcelas else base
        verbo = "Provisão" if prog.tipo == "PROVISAO" else "Apropriação"
        lanc = contabil.lancar(db, coligada_id=coligada_id, filial_id=prog.filial_id, data=data,
                               historico=f"{verbo} {parcela}/{prog.parcelas} — {prog.descricao} — {competencia}",
                               origem="COMPETENCIA", origem_id=prog.id,
                               partidas=[PartidaDados(prog.conta_debito_id, "D", valor, prog.centro_custo_id),
                                         PartidaDados(prog.conta_credito_id, "C", valor)])
        reg = CompetenciaLancada(programacao_id=prog.id, competencia=competencia, parcela=parcela, valor=valor,
                                 lancamento_id=lanc.id if lanc else None)
        db.add(reg)
        feitos.append(reg)
    db.flush()
    return feitos


# ---- conciliação com auxiliares ---------------------------------------------------------------

def _saldo_conta(db: Session, conta_id: int, data: date) -> Decimal:
    mov = contabil._movimento_por_conta(db, db.get(PlanoConta, conta_id).coligada_id, None, None, data)
    d, c = mov.get(conta_id, (ZERO, ZERO))
    return q(d - c)


def _saldo_titulos(db: Session, coligada_id: int, tipo: str, adiantamento: bool, data: date) -> Decimal:
    from app.modules.core.models import Filial
    from app.modules.financeiro.models import Baixa, Titulo
    filiais = [f.id for f in db.scalars(select(Filial).where(Filial.coligada_id == coligada_id))]
    total = ZERO
    for t in db.scalars(select(Titulo).where(Titulo.filial_id.in_(filiais), Titulo.tipo == tipo,
                                             Titulo.adiantamento.is_(adiantamento), Titulo.emissao <= data)):
        if t.data_cancelamento and t.data_cancelamento <= data:
            continue
        baixado = Decimal(db.scalar(select(func.coalesce(func.sum(Baixa.valor), 0)).where(
            Baixa.titulo_id == t.id, Baixa.estornada.is_(False), Baixa.data <= data)) or 0)
        if adiantamento:
            usado = Decimal(db.scalar(select(func.coalesce(func.sum(Baixa.valor), 0)).where(
                Baixa.adiantamento_id == t.id, Baixa.tipo == "ADIANTAMENTO", Baixa.estornada.is_(False),
                Baixa.data <= data)) or 0)
            total += baixado - usado
        else:
            total += t.valor - baixado
    return q(total)


def conciliacao(db: Session, coligada_id: int, data: date) -> list[dict]:
    """Saldo contábil × auxiliar nas contas que têm controle auxiliar no ERP."""
    from app.modules.financeiro import service as financeiro
    from app.modules.financeiro.models import ContaBancaria
    pares = []
    for chave, auxiliar, sinal, calcular in (
            ("CLIENTES", "Títulos a receber em aberto", 1, lambda: _saldo_titulos(db, coligada_id, "RECEBER", False, data)),
            ("FORNECEDORES", "Títulos a pagar em aberto", -1, lambda: _saldo_titulos(db, coligada_id, "PAGAR", False, data)),
            ("ADIANTAMENTO_FORNECEDORES", "Adiantamentos a fornecedores não alocados", 1,
             lambda: _saldo_titulos(db, coligada_id, "PAGAR", True, data)),
            ("ADIANTAMENTO_CLIENTES", "Adiantamentos de clientes não alocados", -1,
             lambda: _saldo_titulos(db, coligada_id, "RECEBER", True, data)),
            ("ESTOQUE", "Estoque valorizado ao custo médio (posição atual)", 1, lambda: _estoque(db, coligada_id))):
        conta_id = contabil.conta_parametro(db, coligada_id, chave)
        if conta_id:
            pares.append((conta_id, auxiliar, sinal, calcular))
    saldos = financeiro.saldos_contas(db, data)
    for cb in db.scalars(select(ContaBancaria).where(ContaBancaria.coligada_id == coligada_id,
                                                     ContaBancaria.conta_contabil_id.is_not(None))):
        pares.append((cb.conta_contabil_id, f"Saldo financeiro de {cb.descricao}", 1,
                      lambda cb=cb: q(saldos.get(cb.id, {}).get("saldo", ZERO))))
    agrupado: dict[int, dict] = {}
    for conta_id, auxiliar, sinal, calcular in pares:
        a = agrupado.setdefault(conta_id, {"auxiliar": [], "valor": ZERO, "sinal": sinal})
        a["auxiliar"].append(auxiliar)
        a["valor"] += calcular()
    registros = {(c.conta_id): c for c in db.scalars(select(ConciliacaoContabil).where(
        ConciliacaoContabil.coligada_id == coligada_id, ConciliacaoContabil.data_base == data))}
    saida = []
    for conta_id, a in agrupado.items():
        conta = db.get(PlanoConta, conta_id)
        contabil_ = q(_saldo_conta(db, conta_id, data) * a["sinal"])
        diferenca = q(contabil_ - a["valor"])
        reg = registros.get(conta_id)
        saida.append({"conta_id": conta_id, "conta": f"{conta.codigo} - {conta.descricao}",
                      "auxiliar": " + ".join(a["auxiliar"]), "saldo_contabil": contabil_, "saldo_auxiliar": q(a["valor"]),
                      "diferenca": diferenca,
                      "situacao": "CONCILIADA" if diferenca == 0 else (reg.situacao if reg else "PENDENTE"),
                      "justificativa": reg.justificativa if reg else None})
    return sorted(saida, key=lambda x: x["conta"])


def _estoque(db: Session, coligada_id: int) -> Decimal:
    from app.modules.estoque.models import LocalEstoque, SaldoEstoque
    from app.modules.core.models import Filial
    filiais = [f.id for f in db.scalars(select(Filial).where(Filial.coligada_id == coligada_id))]
    total = ZERO
    for s in db.scalars(select(SaldoEstoque).join(LocalEstoque).where(LocalEstoque.filial_id.in_(filiais))):
        total += s.quantidade * s.custo_medio
    return q(total)


def justificar(db: Session, coligada_id: int, conta_id: int, data: date, justificativa: str,
               usuario_id: int | None) -> ConciliacaoContabil:
    linha = next((l for l in conciliacao(db, coligada_id, data) if l["conta_id"] == conta_id), None)
    if linha is None:
        raise RegraNegocio("Conta sem controle auxiliar para conciliar")
    reg = db.scalar(select(ConciliacaoContabil).where(ConciliacaoContabil.coligada_id == coligada_id,
                                                      ConciliacaoContabil.conta_id == conta_id,
                                                      ConciliacaoContabil.data_base == data))
    if reg is None:
        reg = ConciliacaoContabil(coligada_id=coligada_id, conta_id=conta_id, data_base=data)
        db.add(reg)
    reg.auxiliar, reg.saldo_contabil, reg.saldo_auxiliar = linha["auxiliar"][:30], linha["saldo_contabil"], linha["saldo_auxiliar"]
    reg.diferenca = linha["diferenca"]
    reg.situacao = "CONCILIADA" if linha["diferenca"] == 0 else "JUSTIFICADA"
    reg.justificativa, reg.usuario_id = justificativa[:500], usuario_id
    db.flush()
    return reg


# ---- reabertura com trilha --------------------------------------------------------------------

def reabrir(db: Session, coligada_id: int, ano: int, mes: int, motivo: str, usuario_id: int | None) -> ReaberturaPeriodo:
    if len(motivo.strip()) < 10:
        raise RegraNegocio("Informe o motivo da reabertura (mínimo 10 caracteres)")
    if not contabil.periodo_fechado(db, coligada_id, date(ano, mes, 1)):
        raise RegraNegocio("Período não está fechado")
    contabil.definir_periodo(db, coligada_id, ano, mes, False)
    r = ReaberturaPeriodo(coligada_id=coligada_id, ano=ano, mes=mes, motivo=motivo, usuario_id=usuario_id,
                          reaberto_em=datetime.now())
    db.add(r)
    db.flush()
    return r


def refechar(db: Session, coligada_id: int, ano: int, mes: int) -> ReaberturaPeriodo | None:
    r = db.scalars(select(ReaberturaPeriodo).where(ReaberturaPeriodo.coligada_id == coligada_id,
                                                   ReaberturaPeriodo.ano == ano, ReaberturaPeriodo.mes == mes,
                                                   ReaberturaPeriodo.refechado_em.is_(None))
                   .order_by(ReaberturaPeriodo.id.desc())).first()
    contabil.definir_periodo(db, coligada_id, ano, mes, True)
    if r:
        ids = db.scalars(select(Lancamento.id).where(
            Lancamento.coligada_id == coligada_id, Lancamento.data.between(date(ano, mes, 1), ultimo_dia_mes(ano, mes)),
            Lancamento.criado_em >= r.reaberto_em)).all()
        r.refechado_em, r.lancamentos = datetime.now(), ",".join(str(i) for i in ids) or None
        db.flush()
    return r


# ---- demonstrações: DFC e DMPL ------------------------------------------------------------------

def _atividade(conta: PlanoConta) -> str:
    if conta.grupo == "PATRIMONIO_LIQUIDO" or conta.codigo.startswith("2.2"):
        return "FINANCIAMENTO"
    if conta.codigo.startswith("1.2"):
        return "INVESTIMENTO"
    return "OPERACIONAL"


def dfc(db: Session, coligada_id: int, inicio: date, fim: date) -> dict:
    """DFC pelo método direto: cada movimento das contas de caixa é classificado pela contrapartida."""
    from app.modules.financeiro.models import ContaBancaria
    caixa = {c.conta_contabil_id for c in db.scalars(select(ContaBancaria).where(
        ContaBancaria.coligada_id == coligada_id, ContaBancaria.conta_contabil_id.is_not(None)))}
    if not caixa:
        raise RegraNegocio("Nenhuma conta/caixa do financeiro está ligada a conta contábil")
    atividades: dict[str, dict[str, Decimal]] = {a: defaultdict(lambda: ZERO) for a in
                                                 ("OPERACIONAL", "INVESTIMENTO", "FINANCIAMENTO")}
    lancs = db.scalars(select(Lancamento).where(Lancamento.coligada_id == coligada_id,
                                                Lancamento.data.between(inicio, fim))).unique().all()
    for lanc in lancs:
        no_caixa = [p for p in lanc.partidas if p.conta_id in caixa]
        fora = [p for p in lanc.partidas if p.conta_id not in caixa]
        if not no_caixa or not fora:
            continue  # transferência entre caixas ou lançamento sem caixa
        efeito = sum(((p.valor if p.tipo == "D" else -p.valor) for p in no_caixa), ZERO)
        total_fora = sum((p.valor for p in fora), ZERO)
        for p in fora:
            parte = q(efeito * p.valor / total_fora) if total_fora else ZERO
            atividades[_atividade(p.conta)][f"{p.conta.codigo} - {p.conta.descricao}"] += parte
    saida = {}
    for atividade, contas in atividades.items():
        itens = [{"conta": k, "valor": q(v)} for k, v in sorted(contas.items()) if q(v)]
        saida[atividade] = {"itens": itens, "total": q(sum((i["valor"] for i in itens), ZERO))}
    mov_ini = contabil._movimento_por_conta(db, coligada_id, None, None, date.fromordinal(inicio.toordinal() - 1))
    mov_fim = contabil._movimento_por_conta(db, coligada_id, None, None, fim)
    inicial = q(sum((mov_ini.get(c, (ZERO, ZERO))[0] - mov_ini.get(c, (ZERO, ZERO))[1] for c in caixa), ZERO))
    final = q(sum((mov_fim.get(c, (ZERO, ZERO))[0] - mov_fim.get(c, (ZERO, ZERO))[1] for c in caixa), ZERO))
    variacao = q(sum((v["total"] for v in saida.values()), ZERO))
    return {"periodo": {"de": inicio, "ate": fim}, "atividades": saida, "variacao_caixa": variacao,
            "caixa_inicial": inicial, "caixa_final": final, "confere": q(inicial + variacao) == final}


def dmpl(db: Session, coligada_id: int, inicio: date, fim: date) -> dict:
    """Mutações do patrimônio líquido: saldo inicial, movimentos do período por conta e resultado não apurado."""
    contas = db.scalars(select(PlanoConta).where(PlanoConta.coligada_id == coligada_id,
                                                 PlanoConta.grupo == "PATRIMONIO_LIQUIDO",
                                                 PlanoConta.tipo == "ANALITICA").order_by(PlanoConta.codigo)).all()
    antes = contabil._movimento_por_conta(db, coligada_id, None, None, date.fromordinal(inicio.toordinal() - 1))
    periodo = contabil._movimento_por_conta(db, coligada_id, None, inicio, fim)
    linhas, tot_ini, tot_fim = [], ZERO, ZERO
    for c in contas:
        d0, c0 = antes.get(c.id, (ZERO, ZERO))
        d1, c1 = periodo.get(c.id, (ZERO, ZERO))
        inicial, mov = q(c0 - d0), q(c1 - d1)
        if inicial or mov:
            linhas.append({"conta": f"{c.codigo} - {c.descricao}", "saldo_inicial": inicial, "aumentos": q(c1),
                           "reducoes": q(d1), "saldo_final": q(inicial + mov)})
            tot_ini += inicial
            tot_fim += inicial + mov
    resultado = contabil.dre(db, coligada_id, inicio, fim)["resultado"]
    apurado = any(l.origem == "APURACAO" for l in db.scalars(select(Lancamento).where(
        Lancamento.coligada_id == coligada_id, Lancamento.data.between(inicio, fim))).unique())
    return {"periodo": {"de": inicio, "ate": fim}, "linhas": linhas, "saldo_inicial": q(tot_ini),
            "saldo_final": q(tot_fim), "resultado_do_periodo": resultado, "resultado_apurado": apurado,
            "patrimonio_com_resultado": q(tot_fim + (ZERO if apurado else resultado))}


# ---- consolidação --------------------------------------------------------------------------

def consolidar(db: Session, coligadas: list[int], data: date, grupo: str = "PADRAO") -> dict:
    """Soma os balancetes por código de conta e elimina saldos entre as empresas do grupo."""
    from app.modules.core.models import Coligada, Filial
    from app.modules.financeiro.models import Titulo
    if len(coligadas) < 2:
        raise RegraNegocio("Consolidação exige ao menos duas coligadas")
    inicio = date(data.year, 1, 1)
    por_codigo: dict[str, dict] = {}
    for col in coligadas:
        for l in contabil.balancete(db, col, inicio, data):
            if l["tipo"] != "ANALITICA":
                continue
            item = por_codigo.setdefault(l["codigo"], {"codigo": l["codigo"], "descricao": l["descricao"],
                                                       "por_empresa": {}, "soma": ZERO, "eliminacao": ZERO})
            item["por_empresa"][col] = l["saldo_atual"]
            item["soma"] += l["saldo_atual"]
    # intercompany: com espelhos gerados para a data, elimina os pares casados (os dois lados juntos);
    # sem espelho, título a título (parceiro com CNPJ de filial de outra coligada)
    from app.modules.contabil import avancado
    espelhadas = avancado.eliminacoes_dos_espelhos(db, grupo, data)
    cnpjs = {f.cnpj: f.coligada_id for f in db.scalars(select(Filial).where(Filial.coligada_id.in_(coligadas)))}
    eliminacoes = list(espelhadas or [])
    for col in (coligadas if espelhadas is None else []):
        filiais = [f.id for f in db.scalars(select(Filial).where(Filial.coligada_id == col))]
        for t in db.scalars(select(Titulo).where(Titulo.filial_id.in_(filiais), Titulo.status.in_(("ABERTO", "PARCIAL")),
                                                 Titulo.emissao <= data)):
            outra = cnpjs.get(t.parceiro.cpf_cnpj)
            if outra and outra != col:
                chave = "CLIENTES" if t.tipo == "RECEBER" else "FORNECEDORES"
                conta_id = contabil.conta_parametro(db, col, chave)
                if conta_id:
                    codigo = db.get(PlanoConta, conta_id).codigo
                    valor = t.saldo if t.tipo == "RECEBER" else -t.saldo
                    eliminacoes.append({"codigo_conta": codigo, "valor": q(valor), "origem": "INTERCOMPANY",
                                        "historico": f"{t.tipo} {t.prefixo}{t.numero}/{t.parcela} entre coligadas {col}→{outra}"})
    for e in db.scalars(select(EliminacaoConsolidacao).where(EliminacaoConsolidacao.grupo == grupo,
                                                            EliminacaoConsolidacao.data_base == data)):
        eliminacoes.append({"codigo_conta": e.codigo_conta, "valor": e.valor, "origem": "MANUAL",
                            "historico": e.historico})
    for e in eliminacoes:
        item = por_codigo.get(e["codigo_conta"])
        if item:
            item["eliminacao"] -= e["valor"]
    linhas = []
    for item in sorted(por_codigo.values(), key=lambda x: x["codigo"]):
        item["consolidado"] = q(item["soma"] + item["eliminacao"])
        item["soma"], item["eliminacao"] = q(item["soma"]), q(item["eliminacao"])
        linhas.append(item)
    nomes = {c.id: c.nome_fantasia or c.razao_social
             for c in db.scalars(select(Coligada).where(Coligada.id.in_(coligadas)))}
    return {"data_base": data, "coligadas": nomes, "linhas": linhas, "eliminacoes": eliminacoes,
            "total_eliminado": q(sum((e["valor"] for e in eliminacoes), ZERO))}


# ---- fechamento assistido e painel ---------------------------------------------------------------

def checklist_fechamento(db: Session, coligada_id: int, ano: int, mes: int) -> dict:
    from app.modules.core.models import Filial
    from app.modules.fiscal.models import ApuracaoFiscal
    from app.modules.folha.models import Folha
    from app.modules.patrimonio.models import CalculoDepreciacao
    filiais = list(db.scalars(select(Filial).where(Filial.coligada_id == coligada_id, Filial.ativa)))
    passos = []

    def passo(codigo, descricao, ok, detalhe, link):
        passos.append({"codigo": codigo, "descricao": descricao, "ok": bool(ok), "detalhe": detalhe, "link": link})

    for f in filiais:
        fiscal = db.scalar(select(func.count()).select_from(ApuracaoFiscal).where(
            ApuracaoFiscal.filial_id == f.id, ApuracaoFiscal.ano == ano, ApuracaoFiscal.mes == mes))
        passo(f"FISCAL_{f.codigo}", f"Apuração fiscal fechada — filial {f.codigo}", fiscal,
              f"{fiscal} imposto(s) fechado(s)", "/fiscal/apuracao")
        folha = db.scalars(select(Folha).where(Folha.filial_id == f.id, Folha.ano == ano, Folha.mes == mes,
                                               Folha.tipo == "MENSAL")).first()
        passo(f"FOLHA_{f.codigo}", f"Folha do mês fechada — filial {f.codigo}", folha is None or folha.status == "FECHADA",
              "sem folha no mês" if folha is None else folha.status, "/folha/calculo")
        dep = db.scalar(select(func.count()).select_from(CalculoDepreciacao).where(
            CalculoDepreciacao.filial_id == f.id, CalculoDepreciacao.ano == ano, CalculoDepreciacao.mes == mes))
        passo(f"DEPRECIACAO_{f.codigo}", f"Depreciação calculada — filial {f.codigo}", dep, f"{dep} cálculo(s)",
              "/patrimonio/depreciacao")
    lotes = db.scalar(select(func.count()).select_from(LoteContabil).where(
        LoteContabil.coligada_id == coligada_id, LoteContabil.estado.in_(("ABERTO", "CONFERIDO"))))
    passo("LOTES", "Nenhum lote contábil pendente de efetivação", lotes == 0, f"{lotes} lote(s) pendente(s)",
          "/contabil/lotes")
    competencia = f"{ano}-{mes:02d}"
    progs = db.scalars(select(ProgramacaoCompetencia).where(ProgramacaoCompetencia.coligada_id == coligada_id,
                                                           ProgramacaoCompetencia.ativa)).all()
    devidas = 0
    for p in progs:
        a0, m0 = _competencia(p.competencia_inicial)
        parcela = (ano * 12 + mes) - (a0 * 12 + m0) + 1
        if 1 <= parcela <= p.parcelas and not db.scalar(select(CompetenciaLancada.id).where(
                CompetenciaLancada.programacao_id == p.id, CompetenciaLancada.competencia == competencia)):
            devidas += 1
    passo("COMPETENCIA", "Provisões e apropriações da competência lançadas", devidas == 0,
          f"{devidas} programação(ões) sem lançamento", "/contabil/competencia")
    pendentes = [l for l in conciliacao(db, coligada_id, ultimo_dia_mes(ano, mes)) if l["situacao"] == "PENDENTE"]
    passo("CONCILIACAO", "Contas com auxiliar conciliadas ou justificadas", not pendentes,
          f"{len(pendentes)} conta(s) com diferença sem justificativa", "/contabil/conciliacao")
    balanco = contabil.balanco(db, coligada_id, ultimo_dia_mes(ano, mes))
    passo("BALANCO", "Balanço fecha (ativo = passivo + PL + resultado)", balanco["fechado"],
          f"ativo {balanco['ativo']} × {balanco['total_passivo_pl']}", "/contabil/balanco")
    from app.modules.contabil import tarefas_fechamento  # claude-2 — V10-CONT-03: tarefas manuais obrigatórias
    passos.extend(tarefas_fechamento.passos_obrigatorios(db, coligada_id, competencia))
    fechado = contabil.periodo_fechado(db, coligada_id, date(ano, mes, 1))
    return {"competencia": competencia, "periodo_fechado": fechado, "passos": passos,
            "pronto": all(p["ok"] for p in passos)}


def fechar_assistido(db: Session, coligada_id: int, ano: int, mes: int, forcar: bool, motivo: str | None) -> dict:
    chk = checklist_fechamento(db, coligada_id, ano, mes)
    if chk["periodo_fechado"]:
        raise RegraNegocio("Período já fechado")
    if not chk["pronto"] and not (forcar and motivo and len(motivo.strip()) >= 10):
        pendentes = ", ".join(p["descricao"] for p in chk["passos"] if not p["ok"])
        raise RegraNegocio(f"Pendências no fechamento: {pendentes}. Para fechar assim, informe o motivo")
    conc = next((p for p in chk["passos"] if p["codigo"] == "CONCILIACAO"), None)
    if conc is not None and not conc["ok"]:  # v5 11-03/11-05: conciliação é dependência obrigatória, não se força
        raise RegraNegocio(f"Conciliação pendente ({conc['detalhe']}): concilie ou justifique formalmente antes de fechar")
    tarefas = [p for p in chk["passos"] if p["codigo"].startswith("TAREFA_") and not p["ok"]]  # claude-2 — V10-CONT-03
    if tarefas:  # tarefa obrigatória do calendário de fechamento não se força
        raise RegraNegocio("Tarefas obrigatórias do fechamento abertas: " + "; ".join(p["descricao"] for p in tarefas))
    reaberto = db.scalar(select(ReaberturaPeriodo.id).where(
        ReaberturaPeriodo.coligada_id == coligada_id, ReaberturaPeriodo.ano == ano, ReaberturaPeriodo.mes == mes,
        ReaberturaPeriodo.refechado_em.is_(None)))
    if reaberto:
        refechar(db, coligada_id, ano, mes)
    else:
        contabil.definir_periodo(db, coligada_id, ano, mes, True)
    return {**checklist_fechamento(db, coligada_id, ano, mes), "fechado_com_pendencias": not chk["pronto"],
            "motivo": motivo if not chk["pronto"] else None}


def painel(db: Session, coligada_id: int, ano: int, mes: int) -> dict:
    inicio, fim = date(ano, mes, 1), ultimo_dia_mes(ano, mes)
    dre_mes = contabil.dre(db, coligada_id, inicio, fim)
    dre_ano = contabil.dre(db, coligada_id, date(ano, 1, 1), fim)
    balanco = contabil.balanco(db, coligada_id, fim)
    lancs = db.scalar(select(func.count()).select_from(Lancamento).where(
        Lancamento.coligada_id == coligada_id, Lancamento.data.between(inicio, fim)))
    abertos = db.scalar(select(func.count()).select_from(PeriodoContabil).where(
        PeriodoContabil.coligada_id == coligada_id, PeriodoContabil.fechado.is_(False)))
    lotes = db.scalar(select(func.count()).select_from(LoteContabil).where(
        LoteContabil.coligada_id == coligada_id, LoteContabil.estado.in_(("ABERTO", "CONFERIDO"))))
    return {"competencia": f"{mes:02d}/{ano}", "resultado_mes": dre_mes["resultado"], "resultado_ano": dre_ano["resultado"],
            "receita_bruta_mes": next(l["valor"] for l in dre_mes["linhas"] if l["descricao"] == "Receita bruta"),
            "ativo": balanco["ativo"], "passivo": balanco["passivo"], "patrimonio_liquido": balanco["patrimonio_liquido"],
            "balanco_fecha": balanco["fechado"], "lancamentos_mes": lancs, "periodos_abertos_registrados": abertos,
            "lotes_pendentes": lotes,
            "conciliacoes_pendentes": sum(1 for l in conciliacao(db, coligada_id, fim) if l["situacao"] == "PENDENTE")}


# claude-2 — V10 pacote E (AUT-053): provisões do mês como lote ABERTO para conferência
def gerar_competencia_em_lote(db: Session, coligada_id: int, competencia: str,
                              usuario_id: int | None = None) -> LoteContabil | None:
    """Mesma regra de parcelas de `gerar_competencia`, mas não toca o razão: prepara um lote ABERTO (conferir ->
    efetivar). Registra a parcela (único por programação + competência), então rodar de novo não duplica.
    A observação do lote guarda a versão (data de alteração) de cada programação usada."""
    ano, mes = _competencia(competencia)
    data = ultimo_dia_mes(ano, mes)
    itens, usadas = [], []
    for prog in db.scalars(select(ProgramacaoCompetencia).where(ProgramacaoCompetencia.coligada_id == coligada_id,
                                                               ProgramacaoCompetencia.ativa)):
        a0, m0 = _competencia(prog.competencia_inicial)
        parcela = (ano * 12 + mes) - (a0 * 12 + m0) + 1
        if not 1 <= parcela <= prog.parcelas:
            continue
        if db.scalar(select(CompetenciaLancada.id).where(CompetenciaLancada.programacao_id == prog.id,
                                                         CompetenciaLancada.competencia == competencia)):
            continue
        base = q(prog.valor_total / prog.parcelas)
        valor = q(prog.valor_total - base * (prog.parcelas - 1)) if parcela == prog.parcelas else base
        verbo = "Provisão" if prog.tipo == "PROVISAO" else "Apropriação"
        itens.append({"filial_id": prog.filial_id, "data": data,
                      "historico": f"{verbo} {parcela}/{prog.parcelas} — {prog.descricao} — {competencia}",
                      "partidas": [
                          {"conta_id": prog.conta_debito_id, "tipo": "D", "valor": valor,
                           "centro_custo_id": prog.centro_custo_id},
                          {"conta_id": prog.conta_credito_id, "tipo": "C", "valor": valor}]})
        db.add(CompetenciaLancada(programacao_id=prog.id, competencia=competencia, parcela=parcela, valor=valor))
        usadas.append(f"#{prog.id}@{prog.atualizado_em:%Y%m%d%H%M}")
    if not itens:
        return None
    lote = criar_lote(db, coligada_id, f"Provisões e apropriações {competencia}", itens, usuario_id,
                      origem="INTEGRACAO")
    lote.observacao = ("Gerado pela rotina mensal; programações " + ", ".join(usadas))[:255]
    return lote
