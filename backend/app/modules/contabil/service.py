"""Regras da contabilidade (por coligada): partidas dobradas, períodos, integração e relatórios."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.contabil.models import (
    GRUPOS_RESULTADO, CentroCusto, EventoContabil, Lancamento, OrcamentoContabil, ParametroContabil, Partida,
    PeriodoContabil, PlanoConta,
)
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero_coligada


@dataclass
class PartidaDados:
    conta_id: int
    tipo: str  # D | C
    valor: Decimal
    centro_custo_id: int | None = None
    historico: str | None = None
    dimensoes: dict | None = None  # {dimensao_id: valor_id}


def _coligada(db: Session, coligada_id: int | None, filial_id: int | None) -> int:
    if coligada_id:
        return coligada_id
    if filial_id:
        return db.get(Filial, filial_id).coligada_id
    raise RegraNegocio("Lançamento sem coligada")


# ---- Plano de contas --------------------------------------------------------

def validar_conta(db: Session, conta: PlanoConta, nova: bool) -> None:
    """Regras de estrutura do plano: pai sintético e do mesmo grupo, analítica sem filhas, conta com movimento."""
    do_plano = (PlanoConta.coligada_id == conta.coligada_id)
    if conta.codigo_pai:
        pai = db.scalar(select(PlanoConta).where(do_plano, PlanoConta.codigo == conta.codigo_pai))
        if pai is None:
            raise RegraNegocio(f"Conta superior {conta.codigo_pai} não cadastrada")
        if pai.tipo != "SINTETICA":
            raise RegraNegocio(f"Conta superior {pai.codigo} é analítica; só contas sintéticas podem ter subcontas")
        if pai.grupo != conta.grupo:
            raise RegraNegocio(f"Grupo da conta deve ser o mesmo da conta superior ({pai.grupo})")
    if not nova and conta.tipo == "ANALITICA" and db.scalar(select(func.count()).select_from(PlanoConta).where(
            do_plano, PlanoConta.codigo.like(conta.codigo + ".%"))):
        raise RegraNegocio("Conta com subcontas não pode ser analítica")
    if not nova and conta.tipo == "SINTETICA" and conta.id and db.scalar(
            select(func.count()).select_from(Partida).where(Partida.conta_id == conta.id)):
        raise RegraNegocio("Conta com lançamentos não pode ser sintética")
    if conta.grupo_dre and conta.grupo not in GRUPOS_RESULTADO:
        raise RegraNegocio("Classificação de DRE só se aplica a contas de resultado")


def conta_parametro(db: Session, coligada_id: int, chave: str) -> int | None:
    param = db.get(ParametroContabil, (coligada_id, chave))
    return param.conta_id if param else None


def conta_da_coligada(db: Session, conta_id: int | None, coligada_id: int, origem: str) -> int | None:
    if conta_id is None:
        return None
    conta = db.get(PlanoConta, conta_id)
    if conta is not None and conta.coligada_id != coligada_id:
        # cadastro compartilhado pelo grupo (natureza, grupo de produto…) apontando para a conta de outra empresa:
        # vale a conta de mesmo código no plano desta empresa (os planos do grupo seguem o mesmo modelo)
        equivalente = db.scalar(select(PlanoConta.id).where(PlanoConta.coligada_id == coligada_id,
                                                            PlanoConta.codigo == conta.codigo))
        if equivalente:
            return equivalente
    if conta is None or conta.coligada_id != coligada_id:
        raise RegraNegocio(f"Conta contábil de {origem} pertence a outra coligada e não há conta de mesmo código "
                           "no plano desta empresa")
    return conta_id


# ---- Períodos ---------------------------------------------------------------

def periodo_fechado(db: Session, coligada_id: int, data: date) -> bool:
    return bool(db.scalar(select(PeriodoContabil.fechado).where(
        PeriodoContabil.coligada_id == coligada_id, PeriodoContabil.ano == data.year,
        PeriodoContabil.mes == data.month)))


def exigir_periodo_aberto(db: Session, coligada_id: int, data: date) -> None:
    if periodo_fechado(db, coligada_id, data):
        raise RegraNegocio(f"Período contábil {data.month:02d}/{data.year} está fechado")


def definir_periodo(db: Session, coligada_id: int, ano: int, mes: int, fechado: bool) -> PeriodoContabil:
    periodo = db.scalar(select(PeriodoContabil).where(
        PeriodoContabil.coligada_id == coligada_id, PeriodoContabil.ano == ano, PeriodoContabil.mes == mes))
    if periodo is None:
        periodo = PeriodoContabil(coligada_id=coligada_id, ano=ano, mes=mes)
        db.add(periodo)
    if fechado:
        # fechamento sequencial: não se fecha um mês com mês anterior (com lançamentos) aberto
        primeiro = db.scalar(select(func.min(Lancamento.data)).where(Lancamento.coligada_id == coligada_id))
        if primeiro and (primeiro.year, primeiro.month) < (ano, mes):
            a, m = (ano, mes - 1) if mes > 1 else (ano - 1, 12)
            if (a, m) >= (primeiro.year, primeiro.month) and not periodo_fechado(db, coligada_id, date(a, m, 1)):
                raise RegraNegocio(f"Feche antes o período {m:02d}/{a}")
    else:
        posterior = db.scalar(select(func.count()).select_from(PeriodoContabil).where(
            PeriodoContabil.coligada_id == coligada_id, PeriodoContabil.fechado,
            (PeriodoContabil.ano * 100 + PeriodoContabil.mes) > ano * 100 + mes))
        if posterior:
            raise RegraNegocio("Reabra antes os períodos posteriores")
    periodo.fechado = fechado
    db.commit()
    return periodo


# ---- Lançamentos ------------------------------------------------------------

def lancar(db: Session, *, data: date, historico: str, partidas: list[PartidaDados], filial_id: int | None = None,
           coligada_id: int | None = None, origem: str = "MANUAL", origem_id: int | None = None,
           _estorno: bool = False) -> Lancamento | None:  # claude-2 — _estorno: o inverso de um lançamento existente
    """Valida e grava um lançamento (sem commit). Partidas zeradas são ignoradas; sem partidas, retorna None."""
    partidas = [p for p in partidas if p.valor and q(p.valor) != 0]
    if not partidas:
        return None
    from app.modules.modulos_empresa import service as modulos  # claude-2 — módulos em uso por filial
    if not _estorno and not modulos.lancamento_permitido(db, origem, filial_id, coligada_id):  # claude-2
        return None  # claude-2 — contabilidade desligada: os outros módulos não lançam (o que é dela continua)
    coligada_id = _coligada(db, coligada_id, filial_id)
    exigir_periodo_aberto(db, coligada_id, data)
    if any(p.valor < 0 for p in partidas):
        raise RegraNegocio("Partidas não podem ter valor negativo")
    debitos = sum((q(p.valor) for p in partidas if p.tipo == "D"), ZERO)
    creditos = sum((q(p.valor) for p in partidas if p.tipo == "C"), ZERO)
    if not debitos or not creditos:
        raise RegraNegocio("Lançamento deve ter ao menos um débito e um crédito")
    if debitos != creditos:
        raise RegraNegocio(f"Lançamento desbalanceado: débitos {debitos} x créditos {creditos}")
    for p in partidas:
        conta = db.get(PlanoConta, p.conta_id)
        if conta is None or not conta.ativo:
            raise RegraNegocio(f"Conta contábil {p.conta_id} não encontrada ou inativa")
        if conta.coligada_id != coligada_id:
            raise RegraNegocio(f"Conta {conta.codigo} pertence a outra coligada")
        if conta.tipo != "ANALITICA":
            raise RegraNegocio(f"Conta {conta.codigo} é sintética e não recebe lançamentos")
        if conta.exige_centro_custo and not p.centro_custo_id:
            raise RegraNegocio(f"Conta {conta.codigo} exige centro de custo")
        if p.centro_custo_id:
            cc = db.get(CentroCusto, p.centro_custo_id)
            if cc is None or not cc.ativo or cc.coligada_id != coligada_id:
                raise RegraNegocio("Centro de custo não encontrado, inativo ou de outra coligada")
    from app.modules.contabil import avancado
    avancado.validar_dimensoes(db, coligada_id, partidas)
    lanc = Lancamento(coligada_id=coligada_id, filial_id=filial_id,
                      numero=proximo_numero_coligada(db, coligada_id, "LCT"), data=data, historico=historico[:250],
                      origem=origem, origem_id=origem_id,
                      partidas=[Partida(conta_id=p.conta_id, tipo=p.tipo, valor=q(p.valor),
                                        centro_custo_id=p.centro_custo_id, historico=p.historico)
                                for p in partidas])
    db.add(lanc)
    db.flush()
    if any(p.dimensoes for p in partidas):
        avancado.gravar_dimensoes(db, lanc, partidas)
    return lanc


def estornar(db: Session, lanc: Lancamento, data: date | None = None) -> Lancamento:
    """Gera o lançamento inverso (sem commit) na data informada (padrão: data do original)."""
    if lanc.estornado:
        raise RegraNegocio("Lançamento já estornado")
    if lanc.estorno_de_id:
        raise RegraNegocio("Não é possível estornar um lançamento de estorno")
    data = data or lanc.data
    if data < lanc.data:
        raise RegraNegocio("Data do estorno anterior à do lançamento")
    inverso = lancar(db, coligada_id=lanc.coligada_id, filial_id=lanc.filial_id, data=data,
                     historico=f"Estorno: {lanc.historico}", origem=lanc.origem, origem_id=lanc.origem_id,
                     partidas=[PartidaDados(p.conta_id, "C" if p.tipo == "D" else "D", p.valor, p.centro_custo_id,
                                            p.historico) for p in lanc.partidas],
                     _estorno=True)  # claude-2 — desfazer o que já foi lançado vale sempre
    inverso.estorno_de_id = lanc.id
    lanc.estornado = True
    inverso.estornado = True
    return inverso


def estornar_origem(db: Session, origem: str, origem_id: int, data: date | None = None) -> None:
    for lanc in db.scalars(select(Lancamento).where(
            Lancamento.origem == origem, Lancamento.origem_id == origem_id,
            Lancamento.estornado.is_(False), Lancamento.estorno_de_id.is_(None))):
        estornar(db, lanc, max(data, lanc.data) if data else None)


def possui_lancamento(db: Session, origem: str, origem_id: int) -> bool:
    return bool(db.scalar(select(func.count()).select_from(Lancamento).where(
        Lancamento.origem == origem, Lancamento.origem_id == origem_id, Lancamento.estornado.is_(False))))


def contabilizar_eventos(db: Session, *, tipo_movimento_id: int, filial_id: int, data: date,
                         valores: dict[str, Decimal], contexto: dict, origem: str, origem_id: int) -> Lancamento | None:
    """Aplica os eventos contábeis do tipo de movimento configurados para a coligada da filial."""
    from app.modules.modulos_empresa import service as modulos  # claude-2
    if not modulos.contabil_ativo(db, filial_id):  # claude-2 — contabilidade desligada: nem exige parâmetros
        return None  # claude-2
    coligada_id = _coligada(db, None, filial_id)
    eventos = list(db.scalars(select(EventoContabil).where(
        EventoContabil.tipo_movimento_id == tipo_movimento_id, EventoContabil.coligada_id == coligada_id)
        .order_by(EventoContabil.sequencia)))
    if not eventos:
        return None

    def resolver(conta_id, parametro):
        if conta_id:
            return conta_id
        conta = conta_parametro(db, coligada_id, parametro)
        if conta is None:
            raise RegraNegocio(f"Parâmetro contábil {parametro} não configurado")
        return conta

    partidas, historico = [], None
    for ev in eventos:
        valor = q(valores.get(ev.campo, ZERO))
        if valor <= 0:
            continue
        hist = ev.historico.format(**contexto)
        historico = historico or hist
        partidas.append(PartidaDados(resolver(ev.conta_debito_id, ev.debito_parametro), "D", valor, historico=hist))
        partidas.append(PartidaDados(resolver(ev.conta_credito_id, ev.credito_parametro), "C", valor, historico=hist))
    return lancar(db, filial_id=filial_id, data=data, historico=historico or "", partidas=partidas,
                  origem=origem, origem_id=origem_id)


# ---- Relatórios -------------------------------------------------------------

def _movimento_por_conta(db: Session, coligada_id: int, filiais: list[int] | None, inicio: date | None, fim: date,
                         excluir_apuracao: bool = False) -> dict[int, tuple[Decimal, Decimal]]:
    stmt = (select(Partida.conta_id, Partida.tipo, func.sum(Partida.valor))
            .join(Lancamento).where(Lancamento.coligada_id == coligada_id, Lancamento.data <= fim)
            .group_by(Partida.conta_id, Partida.tipo))
    if filiais:  # lançamentos da coligada sem filial (ex.: apuração) entram em qualquer recorte
        stmt = stmt.where(Lancamento.filial_id.in_(filiais) | Lancamento.filial_id.is_(None))
    if inicio:
        stmt = stmt.where(Lancamento.data >= inicio)
    if excluir_apuracao:
        stmt = stmt.where(Lancamento.origem != "APURACAO")
    res: dict[int, list[Decimal]] = defaultdict(lambda: [ZERO, ZERO])
    for conta_id, tipo, total in db.execute(stmt):
        res[conta_id][0 if tipo == "D" else 1] += Decimal(total)
    return {k: (v[0], v[1]) for k, v in res.items()}


def balancete(db: Session, coligada_id: int, inicio: date, fim: date, filiais: list[int] | None = None) -> list[dict]:
    """Saldos (positivo = devedor) com totalização nas contas sintéticas."""
    anterior = _movimento_por_conta(db, coligada_id, filiais, None, inicio - timedelta(days=1))
    periodo = _movimento_por_conta(db, coligada_id, filiais, inicio, fim)
    contas = list(db.scalars(select(PlanoConta).where(PlanoConta.coligada_id == coligada_id)
                             .order_by(PlanoConta.codigo)))
    analiticas = {c.id: c for c in contas if c.tipo == "ANALITICA"}
    linhas = []
    for conta in contas:
        ids = [conta.id] if conta.tipo == "ANALITICA" else [
            i for i, a in analiticas.items() if a.codigo.startswith(conta.codigo + ".")]
        sa = sum((anterior.get(i, (ZERO, ZERO))[0] - anterior.get(i, (ZERO, ZERO))[1] for i in ids), ZERO)
        deb = sum((periodo.get(i, (ZERO, ZERO))[0] for i in ids), ZERO)
        cred = sum((periodo.get(i, (ZERO, ZERO))[1] for i in ids), ZERO)
        if not (sa or deb or cred):
            continue
        linhas.append({"conta_id": conta.id, "codigo": conta.codigo, "descricao": conta.descricao,
                       "tipo": conta.tipo, "nivel": conta.nivel, "natureza": conta.natureza,
                       "saldo_anterior": q(sa), "debitos": q(deb), "creditos": q(cred),
                       "saldo_atual": q(sa + deb - cred)})
    return linhas


def razao(db: Session, coligada_id: int, conta_id: int, inicio: date, fim: date,
          filiais: list[int] | None = None) -> dict:
    conta = db.get(PlanoConta, conta_id)
    if conta is None or conta.coligada_id != coligada_id:
        raise RegraNegocio("Conta não encontrada")
    filtro = [Lancamento.coligada_id == coligada_id, Partida.conta_id == conta_id]
    if filiais:
        filtro.append(Lancamento.filial_id.in_(filiais) | Lancamento.filial_id.is_(None))
    sinal = case((Partida.tipo == "D", Partida.valor), else_=-Partida.valor)
    sa = Decimal(db.scalar(select(func.coalesce(func.sum(sinal), 0)).select_from(Partida).join(Lancamento)
                           .where(*filtro, Lancamento.data < inicio)) or 0)
    saldo = sa
    linhas = []
    for partida, lanc in db.execute(select(Partida, Lancamento).join(Lancamento)
                                    .where(*filtro, Lancamento.data >= inicio, Lancamento.data <= fim)
                                    .order_by(Lancamento.data, Lancamento.numero, Partida.id)):
        saldo += partida.valor if partida.tipo == "D" else -partida.valor
        linhas.append({"data": lanc.data, "numero": lanc.numero, "historico": partida.historico or lanc.historico,
                       "debito": partida.valor if partida.tipo == "D" else ZERO,
                       "credito": partida.valor if partida.tipo == "C" else ZERO, "saldo": q(saldo)})
    return {"conta": f"{conta.codigo} - {conta.descricao}", "saldo_anterior": q(sa), "linhas": linhas,
            "saldo_final": q(saldo)}


def dre(db: Session, coligada_id: int, inicio: date, fim: date, filiais: list[int] | None = None) -> dict:
    """DRE do período (valores positivos = credor/receita), sem os lançamentos de apuração do resultado."""
    mov = _movimento_por_conta(db, coligada_id, filiais, inicio, fim, excluir_apuracao=True)
    grupos: dict[str, Decimal] = defaultdict(lambda: ZERO)
    detalhe: dict[str, list] = defaultdict(list)
    for conta in db.scalars(select(PlanoConta).where(PlanoConta.coligada_id == coligada_id,
                                                     PlanoConta.grupo_dre.is_not(None),
                                                     PlanoConta.tipo == "ANALITICA").order_by(PlanoConta.codigo)):
        d, c = mov.get(conta.id, (ZERO, ZERO))
        if d or c:
            grupos[conta.grupo_dre] += c - d
            detalhe[conta.grupo_dre].append({"codigo": conta.codigo, "descricao": conta.descricao, "valor": q(c - d)})
    rb, ded = grupos["RECEITA_BRUTA"], grupos["DEDUCOES"]
    rl = rb + ded
    lb = rl + grupos["CUSTOS"]
    lo = lb + grupos["DESPESAS_OPERACIONAIS"]
    lair = lo + grupos["RESULTADO_FINANCEIRO"]
    ll = lair + grupos["IR_CSLL"]
    linhas = [
        ("Receita bruta", rb, "RECEITA_BRUTA"), ("(-) Deduções da receita", ded, "DEDUCOES"),
        ("= Receita líquida", rl, None), ("(-) Custos", grupos["CUSTOS"], "CUSTOS"), ("= Lucro bruto", lb, None),
        ("(-) Despesas operacionais", grupos["DESPESAS_OPERACIONAIS"], "DESPESAS_OPERACIONAIS"),
        ("= Resultado operacional", lo, None),
        ("(+/-) Resultado financeiro", grupos["RESULTADO_FINANCEIRO"], "RESULTADO_FINANCEIRO"),
        ("= Resultado antes do IR/CSLL", lair, None), ("(-) IR e CSLL", grupos["IR_CSLL"], "IR_CSLL"),
        ("= Resultado líquido", ll, None),
    ]
    return {"linhas": [{"descricao": d, "valor": q(v), "total": g is None, "contas": detalhe.get(g, []) if g else []}
                       for d, v, g in linhas], "resultado": q(ll)}


def balanco(db: Session, coligada_id: int, data: date, filiais: list[int] | None = None) -> dict:
    mov = _movimento_por_conta(db, coligada_id, filiais, None, data)
    tot: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for conta in db.scalars(select(PlanoConta).where(PlanoConta.coligada_id == coligada_id,
                                                     PlanoConta.tipo == "ANALITICA")):
        d, c = mov.get(conta.id, (ZERO, ZERO))
        tot[conta.grupo] += d - c
    resultado = -(tot["RECEITA"] + tot["CUSTO"] + tot["DESPESA"])
    ativo, passivo, pl = tot["ATIVO"], -tot["PASSIVO"], -tot["PATRIMONIO_LIQUIDO"]
    return {"ativo": q(ativo), "passivo": q(passivo), "patrimonio_liquido": q(pl),
            "resultado_nao_apurado": q(resultado), "total_passivo_pl": q(passivo + pl + resultado),
            "fechado": q(ativo) == q(passivo + pl + resultado)}


def apurar_resultado(db: Session, coligada_id: int, data: date) -> Lancamento:
    """Encerra as contas de resultado do exercício contra a conta RESULTADO_EXERCICIO (PL)."""
    destino = conta_parametro(db, coligada_id, "RESULTADO_EXERCICIO")
    if destino is None:
        raise RegraNegocio("Configure o parâmetro contábil RESULTADO_EXERCICIO")
    mov = _movimento_por_conta(db, coligada_id, None, date(data.year, 1, 1), data)
    partidas, liquido = [], ZERO
    for conta in db.scalars(select(PlanoConta).where(PlanoConta.coligada_id == coligada_id,
                                                     PlanoConta.tipo == "ANALITICA",
                                                     PlanoConta.grupo.in_(GRUPOS_RESULTADO))):
        d, c = mov.get(conta.id, (ZERO, ZERO))
        saldo = q(d - c)
        if saldo > 0:
            partidas.append(PartidaDados(conta.id, "C", saldo))
        elif saldo < 0:
            partidas.append(PartidaDados(conta.id, "D", -saldo))
        liquido += saldo
    if not partidas:
        raise RegraNegocio("Não há saldo em contas de resultado para apurar")
    if q(liquido):
        partidas.append(PartidaDados(destino, "D" if liquido > 0 else "C", abs(q(liquido))))
    lanc = lancar(db, coligada_id=coligada_id, data=data, partidas=partidas, origem="APURACAO",
                  historico=f"Apuração do resultado do exercício até {data:%d/%m/%Y}")
    db.commit()
    return lanc


def orcado_realizado(db: Session, coligada_id: int, ano: int) -> list[dict]:
    orc: dict[tuple[int, int], Decimal] = defaultdict(lambda: ZERO)
    for o in db.scalars(select(OrcamentoContabil).where(OrcamentoContabil.coligada_id == coligada_id,
                                                        OrcamentoContabil.ano == ano)):
        orc[(o.conta_id, o.mes)] += o.valor
    if not orc:
        return []
    real: dict[tuple[int, int], Decimal] = defaultdict(lambda: ZERO)
    stmt = (select(Partida.conta_id, Lancamento.data, Partida.tipo, Partida.valor).join(Lancamento)
            .where(Lancamento.coligada_id == coligada_id, Lancamento.origem != "APURACAO",
                   Lancamento.data >= date(ano, 1, 1), Lancamento.data <= date(ano, 12, 31),
                   Partida.conta_id.in_({k[0] for k in orc})))
    for conta_id, dt, tipo, valor in db.execute(stmt):
        real[(conta_id, dt.month)] += valor if tipo == "D" else -valor
    contas = {c.id: c for c in db.scalars(select(PlanoConta).where(PlanoConta.id.in_({k[0] for k in orc})))}
    linhas = []
    for (conta_id, mes), orcado in sorted(orc.items(), key=lambda x: (contas[x[0][0]].codigo, x[0][1])):
        conta = contas[conta_id]
        realizado = real[(conta_id, mes)] * (-1 if conta.natureza == "CREDORA" else 1)
        linhas.append({"conta": f"{conta.codigo} - {conta.descricao}", "mes": mes, "orcado": q(orcado),
                       "realizado": q(realizado), "variacao": q(realizado - orcado),
                       "percentual": q(realizado / orcado * 100) if orcado else None})
    return linhas
