"""Contabilidade avançada.

- Dimensões livres: eixos de análise (projeto, unidade de negócio, canal...) informados por partida, com
  obrigatoriedade por prefixo de conta e saldo por valor de dimensão.
- Eventos de baixa e encargos: conta de principal, juros, multa e desconto por tipo de título, natureza e forma de
  pagamento; sem evento, vale o parâmetro contábil.
- Reconhecimento de receita (CPC 47): contrato com obrigações de desempenho, preço alocado pelo preço de venda
  isolado, reconhecimento linear (pro rata dia), por percentual concluído ou no ponto do tempo; faturamento contra
  passivo de contrato e receita antes da fatura em ativo de contrato.
- Espelhos intercompany: casa o a receber de uma coligada com o a pagar da outra para eliminar os dois lados juntos
  e aponta a diferença.
- Drill-down: do saldo da conta ao lançamento e do lançamento ao documento de origem.
"""
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, ultimo_dia_mes
from app.modules.contabil.avancado_models import (
    CAMPOS_BAIXA, ContratoReceita, DimensaoContabil, EspelhoConsolidacao, EventoBaixa, ObrigacaoDesempenho,
    PartidaDimensao, ReconhecimentoReceita, ValorDimensao,
)
from app.modules.contabil.models import Lancamento, Partida, PlanoConta

TOLERANCIA = Decimal("0.01")


# ---- dimensões livres -----------------------------------------------------------------------------

def validar_dimensoes(db: Session, coligada_id: int, partidas) -> None:
    """Cada valor informado pertence à dimensão e à coligada; dimensão obrigatória na conta não pode faltar."""
    dimensoes = {d.id: d for d in db.scalars(select(DimensaoContabil).where(DimensaoContabil.coligada_id == coligada_id,
                                                                             DimensaoContabil.ativa.is_(True)))}
    informadas = [p for p in partidas if getattr(p, "dimensoes", None)]
    if not dimensoes and not informadas:
        return
    for p in partidas:
        dims = {int(k): int(v) for k, v in (getattr(p, "dimensoes", None) or {}).items()}
        for dim_id, valor_id in dims.items():
            d = dimensoes.get(dim_id)
            if d is None:
                raise RegraNegocio(f"Dimensão {dim_id} não existe, está inativa ou é de outra coligada")
            v = db.get(ValorDimensao, valor_id)
            if v is None or v.dimensao_id != dim_id or not v.ativo:
                raise RegraNegocio(f"Valor {valor_id} não pertence à dimensão {d.codigo} ou está inativo")
        conta = db.get(PlanoConta, p.conta_id)
        if conta is None:
            continue
        for d in dimensoes.values():
            if d.obrigatoria_para(conta.codigo) and d.id not in dims:
                raise RegraNegocio(f"Conta {conta.codigo} exige a dimensão {d.descricao}")


def gravar_dimensoes(db: Session, lanc: Lancamento, partidas) -> None:
    for dados, partida in zip(partidas, lanc.partidas):
        for dim_id, valor_id in (getattr(dados, "dimensoes", None) or {}).items():
            db.add(PartidaDimensao(partida_id=partida.id, dimensao_id=int(dim_id), valor_id=int(valor_id)))
    db.flush()


def dimensoes_das_partidas(db: Session, partida_ids: list[int]) -> dict[int, list[dict]]:
    if not partida_ids:
        return {}
    saida = defaultdict(list)
    for pd, d, v in db.execute(select(PartidaDimensao, DimensaoContabil, ValorDimensao)
                               .join(DimensaoContabil, DimensaoContabil.id == PartidaDimensao.dimensao_id)
                               .join(ValorDimensao, ValorDimensao.id == PartidaDimensao.valor_id)
                               .where(PartidaDimensao.partida_id.in_(partida_ids))):
        saida[pd.partida_id].append({"dimensao": d.codigo, "valor": v.codigo, "descricao": v.descricao})
    return saida


def saldos_por_dimensao(db: Session, coligada_id: int, dimensao_id: int, inicio: date, fim: date,
                        conta_prefixo: str | None = None) -> dict:
    d = db.get(DimensaoContabil, dimensao_id)
    if d is None or d.coligada_id != coligada_id:
        raise RegraNegocio("Dimensão não encontrada")
    filtro = [Lancamento.coligada_id == coligada_id, Lancamento.data >= inicio, Lancamento.data <= fim]
    if conta_prefixo:
        filtro.append(PlanoConta.codigo.startswith(conta_prefixo))
    deb = func.coalesce(func.sum(case((Partida.tipo == "D", Partida.valor), else_=0)), 0)
    cred = func.coalesce(func.sum(case((Partida.tipo == "C", Partida.valor), else_=0)), 0)
    linhas = []
    stmt = (select(PartidaDimensao.valor_id, PlanoConta.codigo, PlanoConta.descricao, deb, cred)
            .select_from(Partida).join(Lancamento, Lancamento.id == Partida.lancamento_id)
            .join(PlanoConta, PlanoConta.id == Partida.conta_id)
            .outerjoin(PartidaDimensao, (PartidaDimensao.partida_id == Partida.id)
                       & (PartidaDimensao.dimensao_id == dimensao_id))
            .where(*filtro).group_by(PartidaDimensao.valor_id, PlanoConta.codigo, PlanoConta.descricao)
            .order_by(PlanoConta.codigo))
    valores = {v.id: v for v in d.valores}
    por_valor = defaultdict(lambda: {"debitos": ZERO, "creditos": ZERO, "contas": []})
    for valor_id, codigo, descricao, debitos, creditos in db.execute(stmt):
        g = por_valor[valor_id]
        g["debitos"] += Decimal(debitos)
        g["creditos"] += Decimal(creditos)
        g["contas"].append({"codigo": codigo, "descricao": descricao, "debitos": q(Decimal(debitos)),
                            "creditos": q(Decimal(creditos)), "saldo": q(Decimal(debitos) - Decimal(creditos))})
    for valor_id, g in sorted(por_valor.items(), key=lambda x: (x[0] is None, valores[x[0]].codigo if x[0] else "")):
        v = valores.get(valor_id)
        linhas.append({"valor_id": valor_id, "codigo": v.codigo if v else None,
                       "descricao": v.descricao if v else "(sem a dimensão)", "debitos": q(g["debitos"]),
                       "creditos": q(g["creditos"]), "saldo": q(g["debitos"] - g["creditos"]), "contas": g["contas"]})
    return {"dimensao": d.descricao, "periodo": {"de": inicio, "ate": fim}, "linhas": linhas}


# ---- eventos de baixa -----------------------------------------------------------------------------

def evento_baixa(db: Session, coligada_id: int, titulo, forma: str | None, campo: str) -> EventoBaixa | None:
    """O mais específico vence: natureza + forma, natureza, forma, geral."""
    melhor, pontos_melhor = None, -1
    for ev in db.scalars(select(EventoBaixa).where(EventoBaixa.coligada_id == coligada_id, EventoBaixa.ativo.is_(True),
                                                   EventoBaixa.tipo_titulo == titulo.tipo, EventoBaixa.campo == campo)):
        if ev.natureza_id is not None and ev.natureza_id != titulo.natureza_id:
            continue
        if ev.forma_pagamento and ev.forma_pagamento != forma:
            continue
        pontos = (ev.natureza_id is not None) * 2 + bool(ev.forma_pagamento)
        if pontos > pontos_melhor:
            melhor, pontos_melhor = ev, pontos
    return melhor


def validar_evento_baixa(db: Session, coligada_id: int, dados: dict) -> None:
    if dados["campo"] not in CAMPOS_BAIXA:
        raise RegraNegocio(f"Campo deve ser um de {', '.join(CAMPOS_BAIXA)}")
    conta = db.get(PlanoConta, dados["conta_id"])
    if conta is None or conta.coligada_id != coligada_id or conta.tipo != "ANALITICA":
        raise RegraNegocio("Conta deve ser analítica e da coligada")
    duplicado = db.scalar(select(EventoBaixa.id).where(
        EventoBaixa.coligada_id == coligada_id, EventoBaixa.tipo_titulo == dados["tipo_titulo"],
        EventoBaixa.campo == dados["campo"], EventoBaixa.ativo.is_(True),
        (EventoBaixa.natureza_id == dados.get("natureza_id")) if dados.get("natureza_id") else EventoBaixa.natureza_id.is_(None),
        (EventoBaixa.forma_pagamento == dados.get("forma_pagamento")) if dados.get("forma_pagamento")
        else EventoBaixa.forma_pagamento.is_(None), EventoBaixa.id != (dados.get("id") or 0)))
    if duplicado:
        raise RegraNegocio("Já existe evento ativo para esse tipo, natureza, forma e campo")


def historico_evento(ev: EventoBaixa | None, padrao: str, **ctx) -> str:
    if ev is None or not ev.historico:
        return padrao
    try:
        return ev.historico.format(**ctx)[:250]
    except (KeyError, IndexError, ValueError):
        return ev.historico[:250]


# ---- reconhecimento de receita --------------------------------------------------------------------

def _conta_valida(db: Session, coligada_id: int, conta_id: int | None, papel: str) -> None:
    if conta_id is None:
        return
    conta = db.get(PlanoConta, conta_id)
    if conta is None or conta.coligada_id != coligada_id or conta.tipo != "ANALITICA" or not conta.ativo:
        raise RegraNegocio(f"Conta de {papel} deve ser analítica, ativa e da coligada")


def alocar(valor_total: Decimal, precos: list[Decimal]) -> list[Decimal]:
    """Preço do contrato rateado pelo preço de venda isolado de cada obrigação; o arredondamento vai na última."""
    soma = sum(precos, ZERO)
    if soma <= 0:
        raise RegraNegocio("Informe o preço de venda isolado das obrigações")
    alocados = [q(valor_total * p / soma) for p in precos]
    alocados[-1] += q(valor_total - sum(alocados, ZERO))
    return alocados


def criar_contrato(db: Session, coligada_id: int, filial_id: int, dados: dict) -> ContratoReceita:
    obrigacoes = dados.pop("obrigacoes")
    if not obrigacoes:
        raise RegraNegocio("O contrato precisa de ao menos uma obrigação de desempenho")
    for papel, chave in (("receita", "conta_receita_id"), ("passivo de contrato", "conta_diferida_id"),
                         ("ativo de contrato", "conta_ativo_contrato_id")):
        _conta_valida(db, coligada_id, dados.get(chave), papel)
    if dados["conta_receita_id"] == dados["conta_diferida_id"]:
        raise RegraNegocio("Receita e passivo de contrato devem ser contas diferentes")
    for o in obrigacoes:
        if o["metodo"] == "LINEAR":
            if not o.get("inicio") or not o.get("fim") or o["fim"] < o["inicio"]:
                raise RegraNegocio(f"Obrigação '{o['descricao']}': reconhecimento linear exige início e fim")
        if o["metodo"] not in ("LINEAR", "PERCENTUAL", "PONTO"):
            raise RegraNegocio("Método deve ser LINEAR, PERCENTUAL ou PONTO")
    c = ContratoReceita(coligada_id=coligada_id, filial_id=filial_id, **dados)
    alocados = alocar(Decimal(str(dados["valor_total"])), [Decimal(str(o["preco_individual"])) for o in obrigacoes])
    for o, alocado in zip(obrigacoes, alocados):
        c.obrigacoes.append(ObrigacaoDesempenho(preco_alocado=alocado, **o))
    db.add(c)
    db.flush()
    return c


def _alvo(o: ObrigacaoDesempenho, ate: date) -> Decimal:
    """Receita acumulada que a obrigação deveria ter reconhecido até a data."""
    if o.metodo == "PONTO":
        return o.preco_alocado if o.concluida_em and o.concluida_em <= ate else ZERO
    if o.metodo == "PERCENTUAL":
        return q(o.preco_alocado * o.percentual_concluido / 100)
    if ate < o.inicio:
        return ZERO
    dias_total = (o.fim - o.inicio).days + 1
    dias = (min(ate, o.fim) - o.inicio).days + 1
    return q(o.preco_alocado * dias / dias_total)


def _lancar_receita(db: Session, c: ContratoReceita, valor: Decimal, data: date, historico: str, recon_id: int):
    """Receita reconhecida: consome o passivo de contrato (já faturado) e o excedente vai ao ativo de contrato."""
    from app.modules.contabil.service import PartidaDados, lancar
    passivo = max(ZERO, c.faturado - c.reconhecido)  # antes de somar este reconhecimento
    if valor > 0:
        do_passivo = min(valor, passivo)
        do_ativo = valor - do_passivo
        if do_ativo > 0 and not c.conta_ativo_contrato_id:
            raise RegraNegocio("Receita antes do faturamento exige a conta de ativo de contrato")
        partidas = [PartidaDados(c.conta_diferida_id, "D", do_passivo), PartidaDados(c.conta_ativo_contrato_id or 0, "D", do_ativo),
                    PartidaDados(c.conta_receita_id, "C", valor, c.centro_custo_id)]
    else:
        valor = -valor  # estorno de receita (percentual revisto para baixo)
        ativo = max(ZERO, c.reconhecido - c.faturado)
        do_ativo = min(valor, ativo)
        partidas = [PartidaDados(c.conta_receita_id, "D", valor, c.centro_custo_id),
                    PartidaDados(c.conta_ativo_contrato_id or 0, "C", do_ativo),
                    PartidaDados(c.conta_diferida_id, "C", valor - do_ativo)]
    partidas = [p for p in partidas if p.valor > 0]
    return lancar(db, filial_id=c.filial_id, data=data, historico=historico, partidas=partidas,
                  origem="CONTRATO_RECEITA", origem_id=recon_id)


def reconhecer(db: Session, c: ContratoReceita, ate: date) -> list[ReconhecimentoReceita]:
    if c.estado != "ATIVO":
        raise RegraNegocio(f"Contrato {c.estado.lower()}")
    feitos = []
    for o in c.obrigacoes:
        delta = q(_alvo(o, ate) - o.reconhecido)
        if abs(delta) < TOLERANCIA:
            continue
        tipo = "RECONHECIMENTO" if delta > 0 else "ESTORNO"
        r = ReconhecimentoReceita(contrato_id=c.id, obrigacao_id=o.id, tipo=tipo, data=ate, valor=delta,
                                  historico=f"Receita {c.numero} - {o.descricao}"[:200])
        db.add(r)
        db.flush()
        lanc = _lancar_receita(db, c, delta, ate, f"{'Reconhecimento' if delta > 0 else 'Estorno'} de receita "
                               f"{c.numero} - {o.descricao}", r.id)
        r.lancamento_id = lanc.id if lanc else None
        o.reconhecido = q(o.reconhecido + delta)
        c.reconhecido = q(c.reconhecido + delta)
        feitos.append(r)
    _atualizar_estado(c)
    db.flush()
    return feitos


def reconhecer_competencia(db: Session, coligada_id: int, competencia: str) -> dict:
    ano, mes = map(int, competencia.split("-"))
    ate = ultimo_dia_mes(ano, mes)
    total, contratos, falhas = ZERO, 0, []
    for c in list(db.scalars(select(ContratoReceita).where(ContratoReceita.coligada_id == coligada_id,
                                                           ContratoReceita.estado == "ATIVO"))):
        try:
            with db.begin_nested():  # um contrato com problema não impede os outros
                feitos = reconhecer(db, c, ate)
        except RegraNegocio as exc:
            db.refresh(c)
            falhas.append({"contrato_id": c.id, "numero": c.numero, "erro": str(exc)})
            continue
        if feitos:
            contratos += 1
            total += sum((r.valor for r in feitos), ZERO)
    return {"competencia": competencia, "contratos": contratos, "reconhecido": q(total), "falhas": falhas}


def faturar(db: Session, c: ContratoReceita, valor: Decimal, data: date, vencimento: date,
            natureza_id: int | None = None) -> ReconhecimentoReceita:
    """Fatura parte do contrato: título a receber; D Clientes, C ativo de contrato (até o reconhecido a faturar)
    e o resto C passivo de contrato."""
    from app.modules.contabil.service import PartidaDados, conta_parametro, lancar
    from app.modules.financeiro import service as financeiro
    from app.modules.financeiro.schemas import TituloIn
    if c.estado != "ATIVO":
        raise RegraNegocio(f"Contrato {c.estado.lower()}")
    valor = q(valor)
    if valor <= 0 or valor > c.valor_total - c.faturado + TOLERANCIA:
        raise RegraNegocio(f"Valor a faturar deve estar entre 0 e o saldo do contrato ({q(c.valor_total - c.faturado)})")
    clientes = conta_parametro(db, c.coligada_id, "CLIENTES")
    if clientes is None:
        raise RegraNegocio("Parâmetro contábil CLIENTES não configurado")
    r = ReconhecimentoReceita(contrato_id=c.id, tipo="FATURAMENTO", data=data, valor=valor,
                              historico=f"Faturamento {c.numero}"[:200])
    db.add(r)
    db.flush()
    parcela = db.scalar(select(func.count()).select_from(ReconhecimentoReceita).where(
        ReconhecimentoReceita.contrato_id == c.id, ReconhecimentoReceita.tipo == "FATURAMENTO")) or 1
    titulo = financeiro.criar_titulo(db, c.filial_id, TituloIn(
        tipo="RECEBER", prefixo="CTR", numero=c.numero[:20], parcela=parcela, parceiro_id=c.parceiro_id,
        natureza_id=natureza_id, emissao=data, vencimento=vencimento, valor=valor,
        historico=f"Contrato {c.numero} - {c.descricao}"[:200]), origem="CONTRATO_RECEITA", contabilizar=False)
    titulo.origem_id = r.id
    ativo = max(ZERO, c.reconhecido - c.faturado)
    do_ativo = min(valor, ativo)
    partidas = [PartidaDados(clientes, "D", valor), PartidaDados(c.conta_ativo_contrato_id or 0, "C", do_ativo),
                PartidaDados(c.conta_diferida_id, "C", valor - do_ativo)]
    lanc = lancar(db, filial_id=c.filial_id, data=data, historico=f"Faturamento do contrato {c.numero}",
                  partidas=[p for p in partidas if p.valor > 0], origem="CONTRATO_RECEITA", origem_id=r.id)
    r.titulo_id, r.lancamento_id = titulo.id, lanc.id if lanc else None
    c.faturado = q(c.faturado + valor)
    _atualizar_estado(c)
    db.flush()
    return r


def _atualizar_estado(c: ContratoReceita) -> None:
    if c.estado == "ATIVO" and abs(c.faturado - c.valor_total) < TOLERANCIA and \
            abs(c.reconhecido - c.valor_total) < TOLERANCIA:
        c.estado = "CONCLUIDO"


def atualizar_obrigacao(db: Session, o: ObrigacaoDesempenho, percentual: Decimal | None = None,
                        concluida_em: date | None = None) -> ObrigacaoDesempenho:
    if percentual is not None:
        if o.metodo != "PERCENTUAL":
            raise RegraNegocio("Percentual concluído só vale para o método PERCENTUAL")
        if not 0 <= percentual <= 100:
            raise RegraNegocio("Percentual entre 0 e 100")
        o.percentual_concluido = percentual
    if concluida_em is not None:
        if o.metodo != "PONTO":
            raise RegraNegocio("Conclusão em data só vale para o método PONTO")
        o.concluida_em = concluida_em
    db.flush()
    return o


def cancelar_contrato(c: ContratoReceita) -> ContratoReceita:
    if c.faturado or c.reconhecido:
        raise RegraNegocio("Contrato com faturamento ou receita reconhecida não se cancela: estorne antes")
    c.estado = "CANCELADO"
    return c


def resumo_contrato(c: ContratoReceita) -> dict:
    saldo = q(c.faturado - c.reconhecido)
    return {"passivo_contrato": max(ZERO, saldo), "ativo_contrato": max(ZERO, -saldo),
            "a_faturar": q(c.valor_total - c.faturado), "a_reconhecer": q(c.valor_total - c.reconhecido)}


# ---- espelhos intercompany ------------------------------------------------------------------------

def gerar_espelhos(db: Session, grupo: str, coligadas: list[int], data: date) -> list[EspelhoConsolidacao]:
    """Casa, por par de coligadas, o a receber da credora com o a pagar da devedora (títulos em aberto na data)."""
    from app.modules.contabil.service import conta_parametro
    from app.modules.core.models import Filial
    from app.modules.financeiro.models import Titulo
    if len(coligadas) < 2:
        raise RegraNegocio("Consolidação exige ao menos duas coligadas")
    cnpjs = {f.cnpj: f.coligada_id for f in db.scalars(select(Filial).where(Filial.coligada_id.in_(coligadas)))}
    pares = defaultdict(lambda: {"receber": ZERO, "pagar": ZERO, "titulos": []})
    for col in coligadas:
        filiais = [f.id for f in db.scalars(select(Filial).where(Filial.coligada_id == col))]
        for t in db.scalars(select(Titulo).where(Titulo.filial_id.in_(filiais), Titulo.status.in_(("ABERTO", "PARCIAL")),
                                                 Titulo.emissao <= data)):
            outra = cnpjs.get(t.parceiro.cpf_cnpj)
            if not outra or outra == col:
                continue
            if t.tipo == "RECEBER":
                chave, lado = (col, outra), "receber"
            else:
                chave, lado = (outra, col), "pagar"
            pares[chave][lado] += t.saldo
            pares[chave]["titulos"].append({"coligada_id": col, "titulo_id": t.id, "tipo": t.tipo,
                                            "documento": f"{t.prefixo}{t.numero}/{t.parcela}", "saldo": str(t.saldo)})
    for antigo in db.scalars(select(EspelhoConsolidacao).where(EspelhoConsolidacao.grupo == grupo,
                                                              EspelhoConsolidacao.data_base == data)):
        db.delete(antigo)
    db.flush()
    novos = []
    for (credora, devedora), p in sorted(pares.items()):
        cr = conta_parametro(db, credora, "CLIENTES")
        dv = conta_parametro(db, devedora, "FORNECEDORES")
        if cr is None or dv is None:
            raise RegraNegocio("Parâmetros contábeis CLIENTES/FORNECEDORES das coligadas são necessários")
        receber, pagar = q(p["receber"]), q(p["pagar"])
        e = EspelhoConsolidacao(grupo=grupo, data_base=data, coligada_credora_id=credora, coligada_devedora_id=devedora,
                                conta_receber=db.get(PlanoConta, cr).codigo, conta_pagar=db.get(PlanoConta, dv).codigo,
                                saldo_receber=receber, saldo_pagar=pagar, eliminado=min(receber, pagar),
                                diferenca=q(receber - pagar),
                                situacao="CONCILIADO" if abs(receber - pagar) < TOLERANCIA else "DIVERGENTE",
                                detalhes=json.dumps(p["titulos"]))
        db.add(e)
        novos.append(e)
    db.flush()
    return novos


def eliminacoes_dos_espelhos(db: Session, grupo: str, data: date) -> list[dict] | None:
    """Eliminações em pares (os dois lados de cada espelho); None quando não há espelho gerado para a data."""
    espelhos = list(db.scalars(select(EspelhoConsolidacao).where(EspelhoConsolidacao.grupo == grupo,
                                                                EspelhoConsolidacao.data_base == data)))
    if not espelhos:
        return None
    saida = []
    for e in espelhos:
        if e.eliminado <= 0:
            continue
        hist = f"Espelho intercompany {e.coligada_credora_id}→{e.coligada_devedora_id}"
        saida.append({"codigo_conta": e.conta_receber, "valor": e.eliminado, "origem": "ESPELHO", "espelho_id": e.id,
                      "historico": f"{hist}: a receber"})
        saida.append({"codigo_conta": e.conta_pagar, "valor": -e.eliminado, "origem": "ESPELHO", "espelho_id": e.id,
                      "historico": f"{hist}: a pagar"})
    return saida


# ---- drill-down -----------------------------------------------------------------------------------

def documento_origem(db: Session, origem: str, origem_id: int | None) -> dict:
    """Descrição e caminho do documento que gerou o lançamento."""
    if not origem_id:
        return {"descricao": "Lançamento manual" if origem == "MANUAL" else origem, "link": None, "titulo_id": None}
    if origem == "MOVIMENTO":
        from app.modules.movimentos.models import Movimento
        m = db.get(Movimento, origem_id)
        if m:
            return {"descricao": f"{m.tipo.codigo} {m.tipo.descricao} nº {m.numero or m.id} - {m.parceiro_nome or ''}",
                    "link": f"/movimentos/{m.id}", "titulo_id": None}
    if origem in ("TITULO", "BAIXA", "CONTRATO_RECEITA"):
        from app.modules.financeiro.models import Baixa, Titulo
        titulo = None
        if origem == "TITULO":
            titulo = db.get(Titulo, origem_id)
        elif origem == "BAIXA":
            b = db.get(Baixa, origem_id)
            titulo = b.titulo if b else None
        else:
            r = db.get(ReconhecimentoReceita, origem_id)
            if r:
                c = db.get(ContratoReceita, r.contrato_id)
                return {"descricao": f"Contrato {c.numero} - {r.historico}", "link": "/contabil/receitas",
                        "titulo_id": r.titulo_id}
        if titulo:
            rota = "receber" if titulo.tipo == "RECEBER" else "pagar"
            return {"descricao": f"{'Baixa do título' if origem == 'BAIXA' else 'Título'} {titulo.prefixo}{titulo.numero}/"
                                 f"{titulo.parcela} - {titulo.parceiro.nome}", "link": f"/financeiro/{rota}",
                    "titulo_id": titulo.id}
    if origem == "MOV_BANCARIO":
        return {"descricao": f"Movimento bancário {origem_id}", "link": "/financeiro/extrato", "titulo_id": None}
    if origem == "LOTE":
        return {"descricao": f"Lote de contabilização {origem_id}", "link": "/contabil/lotes", "titulo_id": None}
    if origem == "COMPETENCIA":
        return {"descricao": f"Provisão/apropriação {origem_id}", "link": "/contabil/competencia", "titulo_id": None}
    if origem == "FOLHA":
        return {"descricao": f"Folha de pagamento {origem_id}", "link": "/folha/calculo", "titulo_id": None}
    if origem == "ACORDO":
        return {"descricao": f"Acordo financeiro {origem_id}", "link": "/financeiro/receber", "titulo_id": None}
    return {"descricao": f"{origem} {origem_id}", "link": None, "titulo_id": None}


def drill(db: Session, coligada_id: int, conta_id: int, inicio: date, fim: date, filiais: list[int] | None = None) -> dict:
    """Razão da conta com cada lançamento aberto: contrapartidas, centro de custo, dimensões e documento de origem."""
    from app.modules.contabil.service import razao
    conta = db.get(PlanoConta, conta_id)
    if conta is None or conta.coligada_id != coligada_id:
        raise RegraNegocio("Conta não encontrada")
    if conta.tipo != "ANALITICA":
        filhas = [c.id for c in db.scalars(select(PlanoConta).where(PlanoConta.coligada_id == coligada_id,
                                                                    PlanoConta.codigo.startswith(conta.codigo),
                                                                    PlanoConta.tipo == "ANALITICA"))]
        return {"conta": f"{conta.codigo} - {conta.descricao}", "sintetica": True,
                "contas": [{"conta_id": cid, **{k: v for k, v in razao(db, coligada_id, cid, inicio, fim, filiais).items()
                                               if k in ("conta", "saldo_anterior", "saldo_final")}} for cid in filhas]}
    filtro = [Lancamento.coligada_id == coligada_id, Partida.conta_id == conta_id, Lancamento.data >= inicio,
              Lancamento.data <= fim]
    if filiais:
        filtro.append(Lancamento.filial_id.in_(filiais) | Lancamento.filial_id.is_(None))
    base = razao(db, coligada_id, conta_id, inicio, fim, filiais)
    pares = list(db.execute(select(Partida, Lancamento).join(Lancamento).where(*filtro)
                            .order_by(Lancamento.data, Lancamento.numero, Partida.id)))
    todas = [p.id for _, l in pares for p in l.partidas]
    dims = dimensoes_das_partidas(db, todas)
    origens: dict[tuple, dict] = {}
    for linha, (partida, lanc) in zip(base["linhas"], pares):
        chave = (lanc.origem, lanc.origem_id)
        if chave not in origens:
            origens[chave] = documento_origem(db, lanc.origem, lanc.origem_id)
        linha.update({
            "lancamento_id": lanc.id, "origem": lanc.origem, "origem_id": lanc.origem_id, "estornado": lanc.estornado,
            "documento": origens[chave], "centro_custo_id": partida.centro_custo_id, "dimensoes": dims.get(partida.id, []),
            "contrapartidas": [{"conta": f"{p.conta.codigo} - {p.conta.descricao}", "tipo": p.tipo, "valor": p.valor,
                                "dimensoes": dims.get(p.id, [])} for p in lanc.partidas if p.id != partida.id],
        })
    return {**base, "sintetica": False}
