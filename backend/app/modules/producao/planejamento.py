"""Planejamento: parâmetros de planejamento por produto, plano mestre MPS (ERP-0248) e MRP (ERP-0247).

O MRP processa os produtos pelo código de nível mais baixo: necessidade bruta (pedidos de venda abertos, previsão
informada, MPS firme e componentes das OPs ainda não liberadas) − disponível do estoque − recebimentos planejados
(OPs abertas, compras com entrega prevista e trânsito, pelo ATP do estoque) + estoque de segurança = necessidade
líquida, ajustada ao lote (L4L, fixo, mínimo, múltiplo) e deslocada pelo lead time. A recomendação FABRICAR explode
para os componentes; a conversão gera OP planejada e requisição de compra pelo serviço de Compras.
"""
from datetime import date, timedelta
from decimal import ROUND_CEILING, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Produto
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero
from app.modules.estoque import service as estoque
from app.modules.producao import engenharia, execucao
from app.modules.producao.models import (
    OP_ABERTAS, OP_FIRME, OP_PLANEJADA, CentroTrabalho, EntradaProducao, ExecucaoMrp, MrpDemanda, MrpRecomendacao,
    OrdemProducao, ParametroPlanejamento, PlanoMestre, PlanoMestreSemana,
)
from app.modules.producao.service import centro_valido, evento, fmt, local_valido, produto_valido


# ---- parâmetros de planejamento por produto ------------------------------------------------------

def parametro_planejamento(db: Session, coligada_id: int, produto_id: int) -> ParametroPlanejamento:
    p = db.scalar(select(ParametroPlanejamento).where(ParametroPlanejamento.coligada_id == coligada_id,
                                                      ParametroPlanejamento.produto_id == produto_id))
    return p if p is not None else ParametroPlanejamento(
        coligada_id=coligada_id, produto_id=produto_id, origem="AUTO", politica_lote="L4L", lote=ZERO,
        lote_multiplo=ZERO, lead_time_dias=0, estoque_seguranca=ZERO)


def salvar_planejamento(db: Session, coligada_id: int, produto_id: int, dados) -> ParametroPlanejamento:
    produto_valido(db, produto_id, coligada_id)
    if dados.politica_lote in ("FIXO", "MINIMO") and dados.lote <= 0:
        raise RegraNegocio("Lote fixo ou mínimo exige a quantidade do lote")
    p = db.scalar(select(ParametroPlanejamento).where(ParametroPlanejamento.coligada_id == coligada_id,
                                                      ParametroPlanejamento.produto_id == produto_id))
    if p is None:
        p = ParametroPlanejamento(coligada_id=coligada_id, produto_id=produto_id)
        db.add(p)
    for campo, valor in dados.model_dump().items():
        setattr(p, campo, valor)
    db.flush()
    return p


def pedidos_abertos(db: Session, filial_id: int, ate: date, produto_id: int | None = None,
                    de: date | None = None) -> list[dict]:
    """Saldo dos pedidos de venda abertos da filial com entrega até `ate` (só leitura de movimentos)."""
    from app.modules.movimentos.models import (
        ABERTO, APROVADO, ATENDIDO_PARCIAL, Movimento, MovimentoItem, TipoMovimento,
    )
    st = (select(Movimento, MovimentoItem).join(MovimentoItem, MovimentoItem.movimento_id == Movimento.id)
          .join(TipoMovimento, TipoMovimento.id == Movimento.tipo_id)
          .where(Movimento.filial_id == filial_id, TipoMovimento.classe == "VENDA",
                 TipoMovimento.efeito_estoque == "NENHUM", TipoMovimento.devolucao.is_(False),
                 Movimento.status.in_((ABERTO, APROVADO, ATENDIDO_PARCIAL)),
                 Movimento.data_entrada_saida <= ate))
    if produto_id is not None:
        st = st.where(MovimentoItem.produto_id == produto_id)
    if de is not None:
        st = st.where(Movimento.data_entrada_saida >= de)
    linhas = []
    for mov, item in db.execute(st):
        saldo = Decimal(item.quantidade) - Decimal(item.quantidade_atendida or 0)
        if saldo > 0:
            linhas.append({"produto_id": item.produto_id, "quantidade": saldo, "data": mov.data_entrada_saida,
                           "referencia": f"Pedido {mov.numero or mov.id}"})
    return linhas


# ---- Plano mestre (MPS) ----------------------------------------------------------------------

def segunda(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _gargalo(db: Session, coligada_id: int, produto_id: int) -> int | None:
    r = engenharia.roteiro_vigente(db, coligada_id, produto_id)
    if r is None or not r.operacoes:
        return None
    return max(r.operacoes, key=lambda o: o.tempo_setup + o.tempo_ciclo).centro_trabalho_id


def recalcular_mps(db: Session, mps: PlanoMestre) -> None:
    """Demanda confirmada (pedidos), estoque projetado, carga no gargalo e capacidade disponível por semana."""
    coligada_id = db.get(Filial, mps.filial_id).coligada_id
    roteiro = engenharia.roteiro_vigente(db, coligada_id, mps.produto_id)
    centro = db.get(CentroTrabalho, mps.centro_gargalo_id) if mps.centro_gargalo_id else None
    ops = [o for o in (roteiro.operacoes if roteiro else []) if centro and o.centro_trabalho_id == centro.id]
    saldo = estoque.quantidade_disponivel(db, mps.produto_id, mps.local_id)
    mps.estoque_inicial = saldo
    for s in sorted(mps.semanas, key=lambda x: x.semana):
        conf = sum((p["quantidade"] for p in pedidos_abertos(db, mps.filial_id, s.semana + timedelta(days=6),
                                                             mps.produto_id, s.semana)), ZERO)
        s.demanda_confirmada = q(conf, 4)
        saldo = saldo + s.quantidade_fabricar - max(Decimal(s.demanda_prevista), s.demanda_confirmada)
        s.estoque_projetado = q(saldo, 4)
        s.carga_horas = q(sum((engenharia.horas_operacao(o, s.quantidade_fabricar, roteiro.quantidade_referencia)
                               for o in ops), ZERO), 4) if s.quantidade_fabricar > 0 else ZERO
        if centro:  # v5 17-03: calendário da filial e manutenção planejada dos equipamentos do centro
            from app.modules.producao.capacidade_v5 import capacidade_planejada
            s.capacidade_disponivel = capacidade_planejada(db, centro, s.semana, 7)["capacidade_liquida"]
        else:
            s.capacidade_disponivel = ZERO


def realizado_semana(db: Session, mps: PlanoMestre, semana: date) -> Decimal:
    return sum((e.quantidade for e in db.scalars(select(EntradaProducao).where(
        EntradaProducao.filial_id == mps.filial_id, EntradaProducao.produto_id == mps.produto_id,
        EntradaProducao.status == "ATIVA", EntradaProducao.data_producao >= semana,
        EntradaProducao.data_producao <= semana + timedelta(days=6)))), ZERO)


def salvar_mps(db: Session, filial: Filial, dados, usuario_id: int, mps: PlanoMestre | None = None) -> PlanoMestre:
    if mps is not None and mps.status != "RASCUNHO":
        raise RegraNegocio(f"Plano mestre {mps.status.lower()} não pode ser alterado")
    produto = produto_valido(db, dados.produto_id, filial.coligada_id, "Produto")
    if engenharia.ficha_vigente(db, filial.coligada_id, produto.id) is None:
        raise RegraNegocio(f"Produto {produto.codigo} sem ficha técnica ativa: o MPS planeja itens fabricados")
    local = local_valido(db, dados.local_id, filial.id)
    centro_id = (centro_valido(db, dados.centro_gargalo_id, filial.id).id if dados.centro_gargalo_id
                 else _gargalo(db, filial.coligada_id, produto.id))
    semanas = [segunda(s.semana) for s in dados.semanas]
    if len(set(semanas)) != len(semanas):
        raise RegraNegocio("Semana repetida no plano mestre")
    if mps is None:
        mps = PlanoMestre(filial_id=filial.id, numero=proximo_numero(db, filial.id, "PRD-MPS"), status="RASCUNHO")
        db.add(mps)
    mps.produto_id, mps.local_id, mps.centro_gargalo_id = produto.id, local.id, centro_id
    mps.familia = dados.familia or parametro_planejamento(db, filial.coligada_id, produto.id).familia
    mps.planta, mps.observacao = dados.planta, dados.observacao
    mps.semanas.clear()
    db.flush()
    for s, inicio in zip(dados.semanas, semanas):
        mps.semanas.append(PlanoMestreSemana(semana=inicio, demanda_prevista=s.demanda_prevista,
                                             quantidade_fabricar=s.quantidade_fabricar))
    db.flush()
    recalcular_mps(db, mps)
    db.flush()
    evento(db, "MPS", mps.id, "Salvo", f"MPS {mps.numero} de {produto.codigo}: {len(semanas)} semana(s)",
           filial_id=filial.id, usuario_id=usuario_id)
    return mps


def firmar_mps(db: Session, mps: PlanoMestre, usuario_id: int) -> PlanoMestre:
    if mps.status != "RASCUNHO":
        raise RegraNegocio(f"Plano mestre {mps.status.lower()} não pode ser firmado")
    recalcular_mps(db, mps)
    if mps.centro_gargalo_id:
        centro = db.get(CentroTrabalho, mps.centro_gargalo_id)
        for s in mps.semanas:
            if s.carga_horas > s.capacidade_disponivel:
                raise RegraNegocio(f"Carga de {fmt(s.carga_horas, 2)} h acima da capacidade de "
                                   f"{fmt(s.capacidade_disponivel, 2)} h no centro {centro.codigo} na semana de "
                                   f"{s.semana:%d/%m/%Y}: reduza a quantidade ou redistribua")
    mps.status = "FIRME"
    evento(db, "MPS", mps.id, "Firmado", f"{fmt(sum((s.quantidade_fabricar for s in mps.semanas), ZERO))} a fabricar",
           filial_id=mps.filial_id, usuario_id=usuario_id)
    db.flush()
    return mps


def encerrar_mps(db: Session, mps: PlanoMestre, usuario_id: int) -> PlanoMestre:
    if mps.status != "FIRME":
        raise RegraNegocio("Só plano mestre firme pode ser encerrado")
    mps.status = "ENCERRADO"
    evento(db, "MPS", mps.id, "Encerrado", "Plano encerrado", filial_id=mps.filial_id, usuario_id=usuario_id)
    db.flush()
    return mps


def cancelar_mps(db: Session, mps: PlanoMestre, motivo: str, usuario_id: int) -> PlanoMestre:
    if mps.status not in ("RASCUNHO", "FIRME"):
        raise RegraNegocio(f"Plano mestre {mps.status.lower()} não pode ser cancelado")
    mps.status = "CANCELADO"
    mps.observacao = f"{mps.observacao or ''}\nCancelado: {motivo}".strip()
    evento(db, "MPS", mps.id, "Cancelado", motivo, filial_id=mps.filial_id, usuario_id=usuario_id)
    db.flush()
    return mps


# ---- MRP ---------------------------------------------------------------------------------------

def _arredondar_acima(valor: Decimal, multiplo: Decimal) -> Decimal:
    return (valor / multiplo).to_integral_value(rounding=ROUND_CEILING) * multiplo


def tamanho_lote(liquida: Decimal, param: ParametroPlanejamento) -> Decimal:
    if liquida <= 0:
        return ZERO
    qtd = liquida
    if param.politica_lote == "FIXO" and param.lote > 0:
        qtd = _arredondar_acima(liquida, Decimal(param.lote))
    elif param.politica_lote == "MINIMO":
        qtd = max(liquida, Decimal(param.lote))
    if param.lote_multiplo and param.lote_multiplo > 0:
        qtd = _arredondar_acima(qtd, Decimal(param.lote_multiplo))
    return q(qtd, 4)


def _recebimento_ordens(db: Session, filial_id: int, produto_id: int) -> Decimal:
    return sum((op.quantidade - op.quantidade_produzida for op in db.scalars(select(OrdemProducao).where(
        OrdemProducao.filial_id == filial_id, OrdemProducao.produto_id == produto_id,
        OrdemProducao.status.in_(OP_ABERTAS)))), ZERO)


def calcular_mrp(db: Session, filial: Filial, dados, usuario_id: int, mrp: ExecucaoMrp | None = None) -> ExecucaoMrp:
    if mrp is not None and mrp.status != "CALCULADO":
        raise RegraNegocio(f"MRP {mrp.status.lower()} não pode ser recalculado")
    coligada_id = filial.coligada_id
    local = local_valido(db, dados.local_id, filial.id)
    base = dados.data_base or date.today()
    fim = base + timedelta(days=dados.horizonte_dias)
    for n, d in enumerate(dados.demandas, start=1):
        produto_valido(db, d.produto_id, coligada_id, f"Demanda {n}: produto")
        if d.data > fim:
            raise RegraNegocio(f"Demanda {n} fora do horizonte (até {fim:%d/%m/%Y})")
    if mrp is None:
        mrp = ExecucaoMrp(filial_id=filial.id, numero=proximo_numero(db, filial.id, "PRD-MRP"), status="CALCULADO",
                          usuario_id=usuario_id)
        db.add(mrp)
    for campo in ("horizonte_dias", "considerar_pedidos", "considerar_mps", "considerar_ordens", "considerar_compras",
                  "observacao"):
        setattr(mrp, campo, getattr(dados, campo))
    mrp.local_id, mrp.data_base = local.id, base
    mrp.demandas.clear()
    mrp.recomendacoes.clear()
    db.flush()
    for d in dados.demandas:
        mrp.demandas.append(MrpDemanda(produto_id=d.produto_id, origem=d.origem, quantidade=d.quantidade,
                                       data=max(d.data, base), referencia=d.referencia))
    if dados.considerar_pedidos:
        for p in pedidos_abertos(db, filial.id, fim):
            mrp.demandas.append(MrpDemanda(produto_id=p["produto_id"], origem="PEDIDO", quantidade=p["quantidade"],
                                           data=max(p["data"], base), referencia=p["referencia"]))

    if getattr(dados, "considerar_formalizacoes", False):  # claude-2 — V10 pacote B (AUT-026)
        from app.modules.producao import mrp_v10
        for p in mrp_v10.demanda_formalizacoes(db, filial.id, base, fim):
            mrp.demandas.append(MrpDemanda(produto_id=p["produto_id"], origem="PEDIDO", quantidade=p["quantidade"],
                                           data=p["data"], referencia=p["referencia"]))

    bruta: dict[int, list] = {}  # produto → [quantidade, data mais cedo]

    def somar(produto_id: int, qtd: Decimal, data: date) -> None:
        atual = bruta.setdefault(produto_id, [ZERO, data])
        atual[0] += qtd
        atual[1] = min(atual[1], data)

    def explodir(produto_id: int, qtd: Decimal, data: date) -> None:
        ficha = engenharia.ficha_vigente(db, coligada_id, produto_id, data)
        for item in (ficha.itens if ficha else []):
            somar(item.componente_id, q(qtd * engenharia.coeficiente(ficha, item), 4), data)

    planejados_mps: set[int] = set()
    if dados.considerar_mps:
        for mps in db.scalars(select(PlanoMestre).where(PlanoMestre.filial_id == filial.id,
                                                        PlanoMestre.status == "FIRME")):
            param = parametro_planejamento(db, coligada_id, mps.produto_id)
            for s in mps.semanas:
                if s.quantidade_fabricar <= 0 or s.semana > fim or s.semana + timedelta(days=6) < base:
                    continue
                planejados_mps.add(mps.produto_id)
                necessaria = max(s.semana, base)
                liberacao = necessaria - timedelta(days=param.lead_time_dias)
                mrp.recomendacoes.append(MrpRecomendacao(
                    produto_id=mps.produto_id, nivel=0, origem="FABRICAR", fonte="MPS", politica_lote="MPS",
                    necessidade_bruta=s.quantidade_fabricar, estoque_disponivel=ZERO, recebimento_planejado=ZERO,
                    estoque_seguranca=ZERO, necessidade_liquida=s.quantidade_fabricar,
                    quantidade_sugerida=s.quantidade_fabricar, data_necessaria=necessaria, data_liberacao=liberacao,
                    lead_time_dias=param.lead_time_dias, atrasada=liberacao < base, status="SUGERIDA"))
                explodir(mps.produto_id, s.quantidade_fabricar, liberacao)
    for d in mrp.demandas:
        if d.produto_id not in planejados_mps:
            somar(d.produto_id, Decimal(d.quantidade), d.data)
    if dados.considerar_ordens:
        for op in db.scalars(select(OrdemProducao).where(OrdemProducao.filial_id == filial.id,
                                                         OrdemProducao.status.in_((OP_PLANEJADA, OP_FIRME)))):
            for c in op.componentes:  # componentes ainda não reservados no estoque
                if c.quantidade_prevista > c.quantidade_consumida:
                    somar(c.produto_id, c.quantidade_prevista - c.quantidade_consumida,
                          max(op.data_inicio_prevista, base))
    if not bruta and not mrp.recomendacoes:
        raise RegraNegocio("Sem demanda no horizonte: informe a previsão, os pedidos ou firme um plano mestre")

    nivel = engenharia.niveis(db, coligada_id, base)
    processados: set[int] = set()
    while True:
        pendentes = [p for p in bruta if p not in processados]
        if not pendentes:
            break
        produto_id = min(pendentes, key=lambda p: (nivel.get(p, 0), p))
        processados.add(produto_id)
        qtd, data_nec = bruta[produto_id]
        param = parametro_planejamento(db, coligada_id, produto_id)
        origem = param.origem
        if origem == "AUTO":
            origem = "FABRICAR" if engenharia.ficha_vigente(db, coligada_id, produto_id, base) else "COMPRAR"
        atp = estoque.disponivel_a_prometer(db, produto_id, local.id, fim)
        disponivel = max(Decimal(atp["disponivel"]), ZERO)
        receb = (Decimal(atp["em_transito"]) + Decimal(atp["compras_previstas"])) if dados.considerar_compras else ZERO
        if dados.considerar_ordens:
            receb += _recebimento_ordens(db, filial.id, produto_id)
        seguranca = Decimal(param.estoque_seguranca or 0)
        liquida = max(ZERO, qtd + seguranca - disponivel - receb)
        sugerida = tamanho_lote(liquida, param)
        liberacao = data_nec - timedelta(days=param.lead_time_dias)
        mrp.recomendacoes.append(MrpRecomendacao(
            produto_id=produto_id, nivel=nivel.get(produto_id, 0), origem=origem, fonte="MRP",
            politica_lote=param.politica_lote, necessidade_bruta=q(qtd, 4), estoque_disponivel=q(disponivel, 4),
            recebimento_planejado=q(receb, 4), estoque_seguranca=q(seguranca, 4), necessidade_liquida=q(liquida, 4),
            quantidade_sugerida=sugerida, data_necessaria=data_nec, data_liberacao=liberacao,
            lead_time_dias=param.lead_time_dias, atrasada=sugerida > 0 and liberacao < base,
            status="SUGERIDA" if sugerida > 0 else "SEM_ACAO"))
        if origem == "FABRICAR" and sugerida > 0:
            explodir(produto_id, sugerida, liberacao)
    db.flush()
    from app.modules.producao import mrp_v10  # claude-2 — V10 pacote B (AUT-026)
    mrp_v10.completar_recomendacoes(db, coligada_id, mrp, base)
    sugeridas = [r for r in mrp.recomendacoes if r.status == "SUGERIDA"]
    evento(db, "MRP", mrp.id, "Calculado", f"MRP {mrp.numero}: {len(mrp.recomendacoes)} item(ns), "
           f"{len(sugeridas)} recomendação(ões) — {sum(1 for r in sugeridas if r.atrasada)} atrasada(s)",
           filial_id=filial.id, usuario_id=usuario_id)
    return mrp


def converter_mrp(db: Session, filial: Filial, mrp: ExecucaoMrp, dados, usuario_id: int) -> ExecucaoMrp:
    """FABRICAR → OP planejada; COMPRAR → uma requisição de compra (rascunho) pelo serviço de Compras."""
    from app.modules.compras import service as compras
    from app.modules.compras.schemas import RequisicaoIn, RequisicaoItemIn
    from app.modules.producao.schemas import OrdemIn
    if mrp.status != "CALCULADO":
        raise RegraNegocio(f"MRP {mrp.status.lower()} não pode ser convertido")
    escolhidas = set(dados.recomendacoes)
    if escolhidas - {r.id for r in mrp.recomendacoes}:
        raise RegraNegocio("Recomendação não pertence a esta rodada do MRP")
    recs = [r for r in mrp.recomendacoes if r.status == "SUGERIDA" and (not escolhidas or r.id in escolhidas)]
    if not recs:
        raise RegraNegocio("Nenhuma recomendação sugerida a converter")
    hoje = date.today()
    compras_itens, compras_recs = [], []
    for r in recs:
        if r.origem == "FABRICAR":
            inicio = max(r.data_liberacao, hoje)
            op = execucao.salvar_ordem(db, filial, OrdemIn(
                produto_id=r.produto_id, quantidade=r.quantidade_sugerida, data_inicio_prevista=inicio,
                data_fim_prevista=max(r.data_necessaria, inicio), local_origem_id=mrp.local_id,
                local_destino_id=mrp.local_id, observacao=f"Gerada pelo MRP {mrp.numero}"), usuario_id,
                origem="MRP", mrp_id=mrp.id)
            r.ordem_id, r.status = op.id, "CONVERTIDA"
        else:
            produto = db.get(Produto, r.produto_id)
            custo = estoque.custo_medio(db, produto.id, mrp.local_id) or produto.custo or ZERO
            compras_itens.append(RequisicaoItemIn(produto_id=produto.id, descricao=produto.descricao[:200],
                                                  unidade=produto.unidade or "UN", quantidade=r.quantidade_sugerida,
                                                  valor_estimado=q(custo)))
            compras_recs.append(r)
    if compras_itens:
        req = compras.salvar(db, filial, RequisicaoIn(
            titulo=dados.titulo_requisicao, setor="Produção (MRP)",
            data_necessidade=max(min(r.data_necessaria for r in compras_recs), hoje),
            urgente=any(r.atrasada for r in compras_recs),
            justificativa=f"Necessidade líquida do MRP {mrp.numero}: " + ", ".join(
                f"{i.descricao} {fmt(i.quantidade, 2)}" for i in compras_itens), itens=compras_itens), usuario_id)
        for r in compras_recs:
            r.requisicao_id, r.status = req.id, "CONVERTIDA"
        mrp.requisicao_id = req.id
    if not any(r.status == "SUGERIDA" for r in mrp.recomendacoes):
        mrp.status = "CONVERTIDO"
    evento(db, "MRP", mrp.id, "Convertido", f"{sum(1 for r in recs if r.origem == 'FABRICAR')} OP(s), "
           f"{len(compras_itens)} item(ns) em requisição de compra", filial_id=filial.id, usuario_id=usuario_id)
    db.flush()
    return mrp


def descartar_recomendacao(db: Session, mrp: ExecucaoMrp, rec_id: int, usuario_id: int) -> ExecucaoMrp:
    if mrp.status != "CALCULADO":
        raise RegraNegocio(f"MRP {mrp.status.lower()} não aceita alteração")
    rec = next((r for r in mrp.recomendacoes if r.id == rec_id), None)
    if rec is None or rec.status != "SUGERIDA":
        raise RegraNegocio("Só recomendação sugerida pode ser descartada")
    rec.status = "DESCARTADA"
    if not any(r.status == "SUGERIDA" for r in mrp.recomendacoes):
        mrp.status = "CONVERTIDO"
    evento(db, "MRP", mrp.id, "Descartada", f"Recomendação de {db.get(Produto, rec.produto_id).codigo}",
           filial_id=mrp.filial_id, usuario_id=usuario_id)
    db.flush()
    return mrp


def cancelar_mrp(db: Session, mrp: ExecucaoMrp, motivo: str, usuario_id: int) -> ExecucaoMrp:
    if mrp.status != "CALCULADO":
        raise RegraNegocio(f"MRP {mrp.status.lower()} não pode ser cancelado")
    mrp.status = "CANCELADO"
    mrp.observacao = f"{mrp.observacao or ''}\nCancelado: {motivo}".strip()
    evento(db, "MRP", mrp.id, "Cancelado", motivo, filial_id=mrp.filial_id, usuario_id=usuario_id)
    db.flush()
    return mrp
