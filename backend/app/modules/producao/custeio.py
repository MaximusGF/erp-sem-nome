"""Custeio industrial (ERP-0255), reprocessamento e retrabalho (ERP-0256), encerramento da OP com variação (ERP-0257)
e painel da produção (ERP-0244).

Custo real da OP = materiais baixados (líquidos de devoluções e estornos) + mão de obra e indiretos dos apontamentos
ativos + custos adicionais ativos (diretos ou rateados) + retrabalhos concluídos ainda com a OP aberta. O padrão
absorvido é o valor das entradas de produto acabado (custo padrão × quantidade). No encerramento, real − absorvido é
a variação: D variação / C produção em elaboração quando desfavorável (o inverso quando favorável), se as contas
estiverem nos parâmetros.
"""
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Produto
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero
from app.modules.estoque import service as estoque
from app.modules.estoque.models_wms import Lote
from app.modules.producao import engenharia
from app.modules.producao.execucao import liberar_reserva_da_ordem, saldo_reservado
from app.modules.producao.models import (
    OP_ABERTAS, OP_CANCELADA, OP_CONCLUIDA, OP_EM_PROCESSO, OP_ENCERRADA, OP_FIRME, OP_LIBERADA,
    OP_PLANEJADA, Apontamento, CentroTrabalho, CustoAdicional, EncerramentoOrdem, EncerramentoPendencia,
    EntradaProducao, InspecaoProcesso, OrdemProducao, Parada, RequisicaoMaterial, Retrabalho, RetrabalhoEtapa,
)
from app.modules.producao.service import (
    centro_valido, contabilizar, estornar_contabil, evento, fmt, local_valido, ordem_da_filial, parametros,
)

CEM = Decimal(100)
COM_CUSTO = (OP_LIBERADA, OP_EM_PROCESSO, OP_CONCLUIDA)  # OP que recebe custo adicional
RETRABALHO_ABERTO = ("SOLICITADO", "APROVADO", "EM_EXECUCAO")


# ==== Custeio real da OP (ERP-0255) ======================================================================

def _ativos(db: Session, modelo, op_id: int, campo_status: str = "status", valor: str = "ATIVO"):
    return list(db.scalars(select(modelo).where(modelo.ordem_id == op_id, getattr(modelo, campo_status) == valor)))


def custo_real(db: Session, op: OrdemProducao) -> dict:
    """Custo real × padrão da OP por natureza, com horas, refugo e o desvio de cada componente."""
    apontamentos = _ativos(db, Apontamento, op.id)
    adicionais = _ativos(db, CustoAdicional, op.id)
    entradas = _ativos(db, EntradaProducao, op.id, valor="ATIVA")
    retrabalhos = list(db.scalars(select(Retrabalho).where(Retrabalho.ordem_origem_id == op.id,
                                                           Retrabalho.status == "CONCLUIDO")))
    material = q(sum((Decimal(c.custo_real) for c in op.componentes), ZERO))
    mao_obra = q(sum((Decimal(a.custo_mao_obra) for a in apontamentos), ZERO))
    indireto_apont = q(sum((Decimal(a.custo_indireto) for a in apontamentos), ZERO))
    adicional = q(sum((Decimal(c.valor) for c in adicionais), ZERO))
    retrabalho = q(sum((Decimal(r.custo_real) for r in retrabalhos), ZERO))
    indireto = q(indireto_apont + adicional + retrabalho)
    total = q(material + mao_obra + indireto)
    absorvido = q(sum((Decimal(e.valor) for e in entradas), ZERO))
    produzida = Decimal(op.quantidade_produzida)
    horas = q(sum((Decimal(a.horas) for a in apontamentos), ZERO), 4)
    boa_refugo = Decimal(op.quantidade_apontada) + Decimal(op.quantidade_refugo)
    padrao_total = q(Decimal(op.custo_padrao_material) + Decimal(op.custo_padrao_mao_obra)
                     + Decimal(op.custo_padrao_indireto))
    por_natureza = defaultdict(lambda: ZERO)
    for c in adicionais:
        por_natureza[c.natureza] += Decimal(c.valor)
    componentes = []
    for c in op.componentes:
        produto = db.get(Produto, c.produto_id)
        padrao = q(Decimal(c.custo_padrao_unitario) * Decimal(c.quantidade_prevista))
        componentes.append({"componente_id": c.id, "produto_id": c.produto_id, "produto": f"{produto.codigo} - {produto.descricao}",
                            "quantidade_prevista": c.quantidade_prevista, "quantidade_consumida": c.quantidade_consumida,
                            "custo_padrao": padrao, "custo_real": q(c.custo_real),
                            "desvio_quantidade": q(Decimal(c.quantidade_consumida) - Decimal(c.quantidade_prevista), 4),
                            "desvio_valor": q(Decimal(c.custo_real) - padrao)})
    operacoes = [{"id": o.id, "sequencia": o.sequencia, "descricao": o.descricao, "centro_trabalho_id": o.centro_trabalho_id,
                  "horas_previstas": o.horas_previstas, "horas_realizadas": o.horas_realizadas,
                  "desvio_horas": q(Decimal(o.horas_realizadas) - Decimal(o.horas_previstas), 4),
                  "quantidade_boa": o.quantidade_boa, "quantidade_refugo": o.quantidade_refugo, "status": o.status}
                 for o in op.operacoes]
    return {
        "ordem_id": op.id, "numero": op.numero, "status": op.status,
        "quantidade_planejada": op.quantidade, "quantidade_produzida": produzida, "quantidade_refugo": op.quantidade_refugo,
        "refugo_percentual": q(Decimal(op.quantidade_refugo) * CEM / boa_refugo) if boa_refugo > 0 else ZERO,
        "horas_aplicadas": horas,
        "custo_materiais": material, "custo_mao_de_obra": mao_obra, "custos_indiretos": indireto,
        "indireto_apontamentos": indireto_apont, "custos_adicionais": adicional, "custo_retrabalho": retrabalho,
        "custo_total": total, "custo_unitario": q(total / produzida, 4) if produzida > 0 else None,
        "custo_padrao_unitario": op.custo_padrao_unitario,
        "padrao_material": op.custo_padrao_material, "padrao_mao_obra": op.custo_padrao_mao_obra,
        "padrao_indireto": op.custo_padrao_indireto, "padrao_total": padrao_total,
        "padrao_absorvido": absorvido, "variacao": q(total - absorvido),
        "desvio_padrao": q(total - padrao_total), "desvio_percentual": q((total - padrao_total) * CEM / padrao_total)
        if padrao_total > 0 else None,
        "componentes_custo": [{"natureza": "MATERIAIS", "base_rateio": "CONSUMO", "valor": material},
                              {"natureza": "MAO_DE_OBRA", "base_rateio": "HORAS", "valor": mao_obra},
                              {"natureza": "INDIRETOS_APONTADOS", "base_rateio": "HORAS_MAQUINA", "valor": indireto_apont}]
                             + [{"natureza": k, "base_rateio": "ADICIONAL", "valor": q(v)} for k, v in sorted(por_natureza.items())]
                             + ([{"natureza": "RETRABALHO", "base_rateio": "ETAPAS", "valor": retrabalho}] if retrabalho else []),
        "componentes": componentes, "operacoes": operacoes,
    }


# ---- custos adicionais (diretos e rateados) ----------------------------------------------------------

def _ordem_para_custo(db: Session, filial_id: int, ordem_id: int) -> OrdemProducao:
    op = ordem_da_filial(db, ordem_id, filial_id)
    if op.status not in COM_CUSTO:
        raise RegraNegocio(f"OP {op.numero} {op.status.lower()} não recebe custo: só ordem liberada, em processo ou "
                           "concluída e ainda não encerrada")
    return op


def _contabilizar_adicional(db: Session, c: CustoAdicional, op: OrdemProducao) -> bool:
    param = parametros(db, db.get(Filial, c.filial_id).coligada_id)
    lanc = contabilizar(db, filial_id=c.filial_id, data=c.data, origem="PRD_CUSTO", origem_id=c.id,
                        historico=f"Custo adicional {c.natureza.lower()} — OP {op.numero}",
                        debitos=[(param.conta_processo_id, c.valor)], creditos=[(c.conta_credito_id, c.valor)],
                        centro_custo_id=op.centro_custo_id)
    return lanc is not None


def _conta_credito(db: Session, conta_id: int | None, coligada_id: int) -> int | None:
    if conta_id is None:
        return None
    from app.modules.contabil import service as contabil
    return contabil.conta_da_coligada(db, conta_id, coligada_id, "contrapartida do custo")


def lancar_custo_adicional(db: Session, filial: Filial, dados, usuario_id: int) -> CustoAdicional:
    op = _ordem_para_custo(db, filial.id, dados.ordem_id)
    data = dados.data or date.today()
    if data > date.today():
        raise RegraNegocio("Data do custo no futuro")
    c = CustoAdicional(filial_id=filial.id, ordem_id=op.id, natureza=dados.natureza, base_rateio="DIRETO",
                       valor=q(dados.valor), data=data, historico=dados.historico, status="ATIVO",
                       conta_credito_id=_conta_credito(db, dados.conta_credito_id, filial.coligada_id))
    db.add(c)
    db.flush()
    contab = _contabilizar_adicional(db, c, op)
    evento(db, "CUSTO", c.id, "Lançado", f"OP {op.numero}: {c.natureza.lower()} {c.valor}"
           + ("; contabilizado" if contab else ""), filial_id=filial.id, usuario_id=usuario_id)
    evento(db, "ORDEM", op.id, "Custo adicional", f"{c.natureza.lower()} {c.valor}", filial_id=filial.id,
           usuario_id=usuario_id)
    return c


def ratear_custo(db: Session, filial: Filial, dados, usuario_id: int) -> list[CustoAdicional]:
    """Rateia um valor entre OPs pelas horas apontadas ou pela quantidade boa apontada."""
    ids = list(dict.fromkeys(dados.ordens))
    if len(ids) != len(dados.ordens):
        raise RegraNegocio("OP repetida no rateio")
    ordens = [_ordem_para_custo(db, filial.id, i) for i in ids]
    if dados.base_rateio == "HORAS":
        bases = [Decimal(db.scalar(select(func.coalesce(func.sum(Apontamento.horas), 0)).where(
            Apontamento.ordem_id == op.id, Apontamento.status == "ATIVO")) or 0) for op in ordens]
    else:
        bases = [Decimal(op.quantidade_apontada) for op in ordens]
    total_base = sum(bases, ZERO)
    if total_base <= 0:
        raise RegraNegocio("As OPs do rateio não têm " + ("horas apontadas" if dados.base_rateio == "HORAS"
                                                          else "quantidade apontada") + ": sem base para ratear")
    data = dados.data or date.today()
    if data > date.today():
        raise RegraNegocio("Data do custo no futuro")
    valor = q(dados.valor)
    lote = f"R{proximo_numero(db, filial.id, 'PRD-RAT')}"
    conta = _conta_credito(db, dados.conta_credito_id, filial.coligada_id)
    linhas, acumulado = [], ZERO
    for n, (op, base) in enumerate(zip(ordens, bases)):
        parte = valor - acumulado if n == len(ordens) - 1 else q(valor * base / total_base)
        acumulado += parte
        if parte <= 0:
            continue
        c = CustoAdicional(filial_id=filial.id, ordem_id=op.id, natureza=dados.natureza, base_rateio=dados.base_rateio,
                           valor=parte, data=data, historico=dados.historico, conta_credito_id=conta, lote_rateio=lote,
                           status="ATIVO")
        db.add(c)
        db.flush()
        _contabilizar_adicional(db, c, op)
        evento(db, "CUSTO", c.id, "Rateado", f"Rateio {lote} por {dados.base_rateio.lower()}: OP {op.numero} {parte} "
               f"(base {fmt(base)} de {fmt(total_base)})", filial_id=filial.id, usuario_id=usuario_id)
        linhas.append(c)
    return linhas


def alterar_custo_adicional(db: Session, c: CustoAdicional, dados, usuario_id: int) -> CustoAdicional:
    if c.status != "ATIVO":
        raise RegraNegocio("Custo estornado não pode ser alterado")
    c.natureza, c.historico = dados.natureza, dados.historico
    evento(db, "CUSTO", c.id, "Alterado", f"Natureza {c.natureza.lower()}", filial_id=c.filial_id, usuario_id=usuario_id)
    db.flush()
    return c


def estornar_custo_adicional(db: Session, c: CustoAdicional, motivo: str, usuario_id: int) -> CustoAdicional:
    if c.status != "ATIVO":
        raise RegraNegocio("Custo já estornado")
    op = db.get(OrdemProducao, c.ordem_id)
    if op.status in (OP_ENCERRADA, OP_CANCELADA):
        raise RegraNegocio(f"OP {op.numero} {op.status.lower()}: reabra a ordem antes de estornar o custo")
    estornar_contabil(db, "PRD_CUSTO", c.id)
    c.status, c.motivo_estorno = "ESTORNADO", motivo
    evento(db, "CUSTO", c.id, "Estornado", motivo, filial_id=c.filial_id, usuario_id=usuario_id)
    db.flush()
    return c


# ==== Reprocessamento e retrabalho (ERP-0256) ===============================================================

def _lote_afetado(db: Session, coligada_id: int, produto_id: int, numero: str | None) -> Lote | None:
    if not numero:
        return None
    lote = db.scalar(select(Lote).where(Lote.produto_id == produto_id, Lote.numero == numero.strip().upper(),
                                        Lote.coligada_id == coligada_id))
    if lote is None:
        raise RegraNegocio(f"Lote {numero.strip().upper()} não encontrado para o produto da OP")
    return lote


def _custo_etapas(db: Session, r: Retrabalho) -> Decimal:
    total = ZERO
    for e in r.etapas:
        if e.centro_trabalho_id and e.horas_realizadas:
            c = db.get(CentroTrabalho, e.centro_trabalho_id)
            total += Decimal(e.horas_realizadas) * (Decimal(c.custo_hora) + Decimal(c.custo_indireto_hora))
    return q(total)


def salvar_retrabalho(db: Session, filial: Filial, dados, usuario_id: int, r: Retrabalho | None = None) -> Retrabalho:
    if r is not None and r.status != "SOLICITADO":
        raise RegraNegocio(f"Retrabalho {r.status.lower()} não pode ser alterado")
    op = ordem_da_filial(db, dados.ordem_origem_id, filial.id)
    if op.status in (OP_PLANEJADA, OP_FIRME, OP_CANCELADA):
        raise RegraNegocio(f"OP {op.numero} {op.status.lower()} não tem produção a retrabalhar")
    em_curso = sum((Decimal(x.quantidade) for x in db.scalars(select(Retrabalho).where(
        Retrabalho.ordem_origem_id == op.id, Retrabalho.status.in_(RETRABALHO_ABERTO)))
        if r is None or x.id != r.id), ZERO)
    if Decimal(dados.quantidade) + em_curso > Decimal(op.quantidade_produzida):
        raise RegraNegocio(f"Quantidade acima da produzida pela OP {op.numero} e ainda não retrabalhada "
                           f"(produzido {fmt(op.quantidade_produzida)}, em retrabalho {fmt(em_curso)})")
    if dados.aprovador_id == usuario_id:
        raise RegraNegocio("Aprovação segregada: o aprovador do retrabalho deve ser outro usuário")
    from app.modules.core.models import Usuario
    aprovador = db.get(Usuario, dados.aprovador_id)
    if aprovador is None or not aprovador.ativo:
        raise RegraNegocio("Aprovador não encontrado ou inativo")
    local = local_valido(db, dados.local_id or op.local_destino_id, filial.id, "Local do lote afetado")
    lote = _lote_afetado(db, filial.coligada_id, op.produto_id, dados.lote_afetado)
    seqs = [e.sequencia for e in dados.etapas]
    if len(set(seqs)) != len(seqs):
        raise RegraNegocio("Sequência de etapa repetida")
    for e in dados.etapas:
        if e.centro_trabalho_id is not None:
            centro_valido(db, e.centro_trabalho_id, filial.id, f"Etapa {e.sequencia}: centro de trabalho")
    if r is None:
        r = Retrabalho(filial_id=filial.id, numero=proximo_numero(db, filial.id, "PRD-RET"), status="SOLICITADO",
                       solicitante_id=usuario_id)
        db.add(r)
    r.ordem_origem_id, r.produto_id, r.local_id = op.id, op.produto_id, local.id
    r.lote_afetado = lote.numero if lote else None
    for campo in ("quantidade", "motivo_retrabalho", "plano_correcao", "custo_extra_estimado", "exige_inspecao_final",
                  "aprovador_id"):
        setattr(r, campo, getattr(dados, campo))
    r.etapas.clear()
    db.flush()
    for e in sorted(dados.etapas, key=lambda x: x.sequencia):
        r.etapas.append(RetrabalhoEtapa(**e.model_dump(), horas_realizadas=ZERO))
    db.flush()
    evento(db, "RETRABALHO", r.id, "Solicitado", f"Retrabalho {r.numero}: {fmt(r.quantidade)} da OP {op.numero}"
           + (f" lote {r.lote_afetado}" if r.lote_afetado else ""), filial_id=filial.id, usuario_id=usuario_id)
    return r


def decidir_retrabalho(db: Session, r: Retrabalho, dados, usuario_id: int) -> Retrabalho:
    if r.status != "SOLICITADO":
        raise RegraNegocio(f"Retrabalho {r.status.lower()} já decidido")
    if usuario_id != r.aprovador_id:
        raise RegraNegocio("Só o aprovador designado decide o retrabalho")
    if not dados.aprovar and not (dados.motivo or "").strip():
        raise RegraNegocio("Informe o motivo da reprovação")
    r.status = "APROVADO" if dados.aprovar else "REPROVADO"
    r.aprovado_em, r.motivo_decisao = datetime.now(), dados.motivo
    evento(db, "RETRABALHO", r.id, r.status.title(), dados.motivo or "Retrabalho aprovado", filial_id=r.filial_id,
           usuario_id=usuario_id)
    db.flush()
    return r


def registrar_etapas(db: Session, r: Retrabalho, dados, usuario_id: int) -> Retrabalho:
    if r.status not in ("APROVADO", "EM_EXECUCAO"):
        raise RegraNegocio("Execute o retrabalho só depois de aprovado")
    etapas = {e.id: e for e in r.etapas}
    for x in dados.etapas:
        e = etapas.get(x.etapa_id)
        if e is None:
            raise RegraNegocio("Etapa não pertence ao retrabalho")
        e.horas_realizadas, e.resultado = x.horas_realizadas, x.resultado
    r.status = "EM_EXECUCAO"
    r.custo_real = _custo_etapas(db, r)
    evento(db, "RETRABALHO", r.id, "Etapas", f"{len(dados.etapas)} etapa(s) registrada(s); custo {r.custo_real}",
           filial_id=r.filial_id, usuario_id=usuario_id)
    db.flush()
    return r


def concluir_retrabalho(db: Session, r: Retrabalho, dados, usuario_id: int) -> Retrabalho:
    if r.status != "EM_EXECUCAO":
        raise RegraNegocio("Registre a execução das etapas antes de concluir")
    pendentes = [str(e.sequencia) for e in r.etapas if not (e.resultado or "").strip()]
    if pendentes:
        raise RegraNegocio(f"Etapa(s) sem resultado: {', '.join(pendentes)}")
    if r.exige_inspecao_final and dados.resultado_inspecao is None:
        raise RegraNegocio("Retrabalho exige inspeção final: informe o resultado")
    if Decimal(dados.quantidade_recuperada) + Decimal(dados.quantidade_sucata) != Decimal(r.quantidade):
        raise RegraNegocio(f"Recuperado + sucata deve somar a quantidade do retrabalho ({fmt(r.quantidade)})")
    if dados.resultado_inspecao == "REPROVADO" and dados.quantidade_recuperada > 0:
        raise RegraNegocio("Inspeção final reprovada: nada é recuperado (toda a quantidade vai para sucata)")
    op = db.get(OrdemProducao, r.ordem_origem_id)
    param = parametros(db, db.get(Filial, r.filial_id).coligada_id)
    r.custo_real = _custo_etapas(db, r)
    valor_sucata = ZERO
    if dados.quantidade_sucata > 0:
        produto = db.get(Produto, r.produto_id)
        lote = _lote_afetado(db, db.get(Filial, r.filial_id).coligada_id, r.produto_id, r.lote_afetado)
        k = estoque.baixar(db, produto=produto, local_id=r.local_id, data=date.today(), quantidade=dados.quantidade_sucata,
                           historico=f"Sucata do retrabalho {r.numero} — OP {op.numero}", lote_id=lote.id if lote else None,
                           documento=("PRD_RETRABALHO", r.id, None, f"Sucata retrabalho {r.numero}"))
        valor_sucata = q(k.valor)
    # custo do retrabalho: com a OP aberta entra na elaboração (vira variação no encerramento); encerrada, é variação
    debito_mo = param.conta_processo_id if op.status != OP_ENCERRADA else param.conta_variacao_id
    contabilizar(db, filial_id=r.filial_id, data=date.today(), origem="PRD_RETRABALHO", origem_id=r.id,
                 historico=f"Retrabalho {r.numero} — OP {op.numero}",
                 debitos=[(debito_mo, r.custo_real), (param.conta_variacao_id, valor_sucata)],
                 creditos=[(param.conta_mao_obra_id, r.custo_real), (param.conta_acabados_id, valor_sucata)],
                 centro_custo_id=op.centro_custo_id)
    r.resultado_inspecao = dados.resultado_inspecao
    r.quantidade_recuperada, r.quantidade_sucata, r.valor_sucata = (dados.quantidade_recuperada,
                                                                    dados.quantidade_sucata, valor_sucata)
    r.status = "CONCLUIDO"
    evento(db, "RETRABALHO", r.id, "Concluído", f"Recuperado {fmt(r.quantidade_recuperada)}, sucata "
           f"{fmt(r.quantidade_sucata)} ({valor_sucata}); custo {r.custo_real}", filial_id=r.filial_id,
           usuario_id=usuario_id)
    evento(db, "ORDEM", op.id, "Retrabalho", f"Retrabalho {r.numero} concluído", filial_id=r.filial_id,
           usuario_id=usuario_id)
    db.flush()
    return r


def cancelar_retrabalho(db: Session, r: Retrabalho, motivo: str, usuario_id: int) -> Retrabalho:
    if r.status not in ("SOLICITADO", "APROVADO"):
        raise RegraNegocio(f"Retrabalho {r.status.lower().replace('_', ' ')} não pode ser cancelado")
    r.status, r.motivo_decisao = "CANCELADO", motivo
    evento(db, "RETRABALHO", r.id, "Cancelado", motivo, filial_id=r.filial_id, usuario_id=usuario_id)
    db.flush()
    return r


# ==== Encerramento da OP (ERP-0257) ===========================================================================

def pendencias_bloqueantes(db: Session, op: OrdemProducao) -> list[tuple[str, str]]:
    """(tipo, descrição) do que impede encerrar a OP."""
    saida = []
    sem_entrada = Decimal(op.quantidade_apontada) - Decimal(op.quantidade_produzida)
    if sem_entrada > 0:
        saida.append(("APONTADO_SEM_ENTRADA", f"{fmt(sem_entrada)} apontado(s) sem entrada no estoque"))

    def conta(modelo, *cond):
        return db.scalar(select(func.count()).select_from(modelo).where(modelo.ordem_id == op.id, *cond)) or 0

    for n, texto in ((conta(RequisicaoMaterial, RequisicaoMaterial.status == "ABERTA"), "requisição(ões) de materiais em aberto"),
                     (conta(InspecaoProcesso, InspecaoProcesso.resultado == "PENDENTE"), "inspeção(ões) em processo pendente(s)"),
                     (conta(Parada, Parada.status == "ABERTA"), "parada(s) em aberto")):
        if n:
            saida.append(("DOCUMENTO", f"{n} {texto}"))
    retr = db.scalar(select(func.count()).select_from(Retrabalho).where(
        Retrabalho.ordem_origem_id == op.id, Retrabalho.status.in_(RETRABALHO_ABERTO))) or 0
    if retr:
        saida.append(("DOCUMENTO", f"{retr} retrabalho(s) em aberto"))
    return saida


def previa_encerramento(db: Session, op: OrdemProducao) -> dict:
    c = custo_real(db, op)
    lotes = sorted({e.lote for e in _ativos(db, EntradaProducao, op.id, valor="ATIVA") if e.lote})
    reservado = saldo_reservado(db, op)
    return {"ordem_id": op.id, "numero": op.numero, "status": op.status, "quantidade_planejada": op.quantidade,
            "quantidade_produzida": op.quantidade_produzida, "quantidade_refugo": op.quantidade_refugo,
            "saldo_aberto": max(ZERO, Decimal(op.quantidade) - Decimal(op.quantidade_produzida)),
            "lotes_gerados": lotes, "reserva_a_liberar": {str(k): v for k, v in reservado.items() if v > 0},
            "custo_material": c["custo_materiais"], "custo_mao_obra": c["custo_mao_de_obra"],
            "custo_indireto": c["custos_indiretos"], "custo_final": c["custo_total"],
            "custo_padrao_absorvido": c["padrao_absorvido"], "variacao": c["variacao"],
            "pendencias_bloqueantes": [{"tipo": t, "descricao": d} for t, d in pendencias_bloqueantes(db, op)]}


def encerrar_ordem(db: Session, filial: Filial, dados, usuario_id: int) -> EncerramentoOrdem:
    op = ordem_da_filial(db, dados.ordem_id, filial.id)
    if op.status not in (OP_LIBERADA, OP_EM_PROCESSO, OP_CONCLUIDA):
        raise RegraNegocio(f"OP {op.numero} {op.status.lower()} não pode ser encerrada")
    if Decimal(op.quantidade_produzida) <= 0:
        raise RegraNegocio("OP sem produto acabado no estoque: cancele a ordem em vez de encerrar")
    bloqueios = pendencias_bloqueantes(db, op)
    if bloqueios:
        raise RegraNegocio("Pendências impedem o encerramento: " + "; ".join(d for _, d in bloqueios))
    data = dados.data_fechamento or date.today()
    if data > date.today():
        raise RegraNegocio("Data de fechamento no futuro")
    if op.liberada_em and data < op.liberada_em.date():
        raise RegraNegocio("Data de fechamento anterior à liberação da OP")
    prev = previa_encerramento(db, op)
    saldo = prev["saldo_aberto"]
    if saldo > 0 and not any(p.tipo == "SALDO_ABERTO" for p in dados.pendencias):
        raise RegraNegocio(f"OP encerrada com saldo aberto de {fmt(saldo)}: registre a pendência SALDO_ABERTO com a "
                           "justificativa e o responsável")
    enc = EncerramentoOrdem(filial_id=filial.id, ordem_id=op.id, data_fechamento=data,
                            aprovacao_producao=dados.aprovacao_producao, quantidade_planejada=op.quantidade,
                            quantidade_produzida=op.quantidade_produzida, quantidade_refugo=op.quantidade_refugo,
                            saldo_aberto=saldo, lotes_gerados=", ".join(prev["lotes_gerados"])[:255] or None,
                            custo_material=prev["custo_material"], custo_mao_obra=prev["custo_mao_obra"],
                            custo_indireto=prev["custo_indireto"], custo_final=prev["custo_final"],
                            custo_padrao_absorvido=prev["custo_padrao_absorvido"], variacao=prev["variacao"],
                            aprovado_por=usuario_id, status="ENCERRADO", observacao=dados.observacao)
    diferencas = []
    if saldo > 0:
        diferencas.append(f"saldo aberto {fmt(saldo)}")
    if Decimal(op.quantidade_produzida) > Decimal(op.quantidade):
        diferencas.append(f"produzido {fmt(Decimal(op.quantidade_produzida) - Decimal(op.quantidade))} acima do planejado")
    if op.quantidade_refugo > 0:
        diferencas.append(f"refugo {fmt(op.quantidade_refugo)}")
    enc.diferencas = "; ".join(diferencas)[:255] or None
    db.add(enc)
    for p in dados.pendencias:
        enc.pendencias.append(EncerramentoPendencia(**p.model_dump(), automatica=False))
    if prev["reserva_a_liberar"]:
        enc.pendencias.append(EncerramentoPendencia(tipo="RESERVA", descricao="Saldo da reserva de componentes liberado "
                                                    "no encerramento", responsavel="sistema", automatica=True))
    db.flush()
    liberar_reserva_da_ordem(db, op, f"OP {op.numero} encerrada", usuario_id)
    param = parametros(db, filial.coligada_id)
    v = Decimal(enc.variacao)
    if v > 0:
        deb, cred = param.conta_variacao_id, param.conta_processo_id
    else:
        deb, cred = param.conta_processo_id, param.conta_variacao_id
    lanc = contabilizar(db, filial_id=filial.id, data=data, origem="PRD_ENCERRAMENTO", origem_id=enc.id,
                        historico=f"Variação de produção — OP {op.numero}", debitos=[(deb, abs(v))],
                        creditos=[(cred, abs(v))], centro_custo_id=op.centro_custo_id)
    enc.lancamento_id = lanc.id if lanc is not None else None
    op.status = OP_ENCERRADA
    if op.concluida_em is None:
        op.concluida_em = datetime.now()
    evento(db, "ENCERRAMENTO", enc.id, "Encerrada", f"OP {op.numero}: real {enc.custo_final}, padrão absorvido "
           f"{enc.custo_padrao_absorvido}, variação {enc.variacao}" + ("; contabilizada" if lanc else ""),
           filial_id=filial.id, usuario_id=usuario_id)
    evento(db, "ORDEM", op.id, "Encerrada", f"Variação {enc.variacao}", filial_id=filial.id, usuario_id=usuario_id)
    db.flush()
    return enc


def reabrir_ordem(db: Session, enc: EncerramentoOrdem, motivo: str, usuario_id: int) -> EncerramentoOrdem:
    if enc.status != "ENCERRADO":
        raise RegraNegocio("Encerramento já estornado")
    op = db.get(OrdemProducao, enc.ordem_id)
    estornar_contabil(db, "PRD_ENCERRAMENTO", enc.id)
    enc.status, enc.motivo_reabertura = "ESTORNADO", motivo
    op.status = OP_CONCLUIDA if Decimal(op.quantidade_produzida) >= Decimal(op.quantidade) else OP_EM_PROCESSO
    evento(db, "ENCERRAMENTO", enc.id, "Reaberta", motivo, filial_id=enc.filial_id, usuario_id=usuario_id)
    evento(db, "ORDEM", op.id, "Reaberta", motivo + " (a reserva liberada não é refeita)", filial_id=enc.filial_id,
           usuario_id=usuario_id)
    db.flush()
    return enc


# ==== Painel da produção (ERP-0244) ===============================================================================

def painel(db: Session, filiais: list[int], coligada_id: int, inicio: date, fim: date) -> dict:
    hoje = date.today()
    ordens = list(db.scalars(select(OrdemProducao).where(OrdemProducao.filial_id.in_(filiais))))
    por_status = defaultdict(int)
    for op in ordens:
        por_status[op.status] += 1
    abertas = [op for op in ordens if op.status in OP_ABERTAS]
    atrasadas = [op for op in abertas if op.data_fim_prevista < hoje]
    apont = list(db.scalars(select(Apontamento).where(Apontamento.filial_id.in_(filiais), Apontamento.status == "ATIVO",
                                                      func.date(Apontamento.data_inicio) >= inicio,
                                                      func.date(Apontamento.data_inicio) <= fim)))
    boa = sum((Decimal(a.quantidade_boa) for a in apont), ZERO)
    refugo = sum((Decimal(a.quantidade_refugo) for a in apont), ZERO)
    horas = sum((Decimal(a.horas) for a in apont), ZERO)
    paradas = list(db.scalars(select(Parada).where(Parada.filial_id.in_(filiais), Parada.status != "CANCELADA",
                                                   func.date(Parada.inicio) >= inicio, func.date(Parada.inicio) <= fim)))
    entradas = list(db.scalars(select(EntradaProducao).where(EntradaProducao.filial_id.in_(filiais),
                                                             EntradaProducao.status == "ATIVA",
                                                             EntradaProducao.data_producao >= inicio,
                                                             EntradaProducao.data_producao <= fim)))
    # eficiência: horas padrão da quantidade boa ÷ horas apontadas, nas operações com roteiro
    padrao = ZERO
    for a in apont:
        if a.operacao_id:
            op = next(o for o in ordens if o.id == a.ordem_id)
            oper = next((o for o in op.operacoes if o.id == a.operacao_id), None)
            if oper is not None and op.quantidade > 0:
                padrao += Decimal(oper.horas_previstas) * Decimal(a.quantidade_boa) / Decimal(op.quantidade)
    horas_op = sum((Decimal(a.horas) for a in apont if a.operacao_id), ZERO)
    dias = (fim - inicio).days + 1
    centros = []
    for c in db.scalars(select(CentroTrabalho).where(CentroTrabalho.filial_id.in_(filiais), CentroTrabalho.ativo)
                        .order_by(CentroTrabalho.codigo)):
        capacidade = engenharia.capacidade_periodo(c, inicio, dias)
        carga = sum((Decimal(o.horas_previstas) - Decimal(o.horas_realizadas) for op in abertas for o in op.operacoes
                     if o.centro_trabalho_id == c.id and o.status != "CONCLUIDA"), ZERO)
        parado = sum((Decimal(p.duracao_minutos) / 60 for p in paradas if p.centro_trabalho_id == c.id
                      and not p.planejada), ZERO)
        centros.append({"centro_trabalho_id": c.id, "centro_trabalho": f"{c.codigo} - {c.descricao}",
                        "capacidade": q(capacidade, 2), "carga": q(max(carga, ZERO), 2),
                        "capacidade_usada": q(max(carga, ZERO) * CEM / capacidade, 1) if capacidade > 0 else None,
                        "horas_paradas": q(parado, 2),
                        "disponibilidade": q((capacidade - parado) * CEM / capacidade, 1) if capacidade > 0 else None})
    motivos = defaultdict(int)
    for p in paradas:
        motivos[p.motivo_parada] += p.duracao_minutos
    custo_industrial = q(sum((Decimal(e.valor) for e in entradas), ZERO))
    return {
        "periodo_inicio": inicio, "periodo_fim": fim,
        "ordens_por_status": dict(por_status), "ordens_abertas": len(abertas), "atrasos": len(atrasadas),
        "ordens_atrasadas": [{"id": op.id, "numero": op.numero, "data_fim_prevista": op.data_fim_prevista,
                              "status": op.status} for op in sorted(atrasadas, key=lambda o: o.data_fim_prevista)][:20],
        "quantidade_boa": boa, "sucata": refugo,
        "sucata_percentual": q(refugo * CEM / (boa + refugo), 2) if boa + refugo > 0 else ZERO,
        "horas_apontadas": q(horas, 2),
        "eficiencia": q(padrao * CEM / horas_op, 1) if horas_op > 0 else None,
        "paradas": len(paradas), "paradas_minutos": sum(p.duracao_minutos for p in paradas),
        "paradas_por_motivo": dict(motivos), "custo_paradas": q(sum((Decimal(p.custo) for p in paradas), ZERO)),
        "producao_quantidade": sum((Decimal(e.quantidade) for e in entradas), ZERO),
        "custo_industrial": custo_industrial, "centros": centros,
    }
