"""Execução da produção: ordem de produção (ERP-0249), requisição de materiais (ERP-0250), apontamento (ERP-0251),
paradas e perdas (ERP-0252), inspeção em processo (ERP-0253) e entrada do produto acabado (ERP-0254).

Fluxo contábil (quando as contas estão nos parâmetros): consumo D produção em elaboração / C materiais;
apontamento D elaboração / C mão de obra aplicada e C indiretos aplicados; entrada do acabado pelo custo padrão
D acabados / C elaboração. A diferença que sobra na elaboração é a variação lançada no encerramento (ERP-0257).
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Produto
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero
from app.modules.estoque import nucleo, wms
from app.modules.estoque import service as estoque
from app.modules.estoque.models_wms import Reserva
from app.modules.producao import engenharia
from app.modules.producao.models import (
    OP_CANCELADA, OP_CONCLUIDA, OP_EM_PROCESSO, OP_ENCERRADA, OP_EXECUCAO, OP_FIRME, OP_LIBERADA,
    OP_PLANEJADA, Apontamento, ApontamentoConsumo, CentroTrabalho, EntradaProducao, FichaTecnica, InspecaoMedicao,
    InspecaoProcesso, OrdemComponente, OrdemOperacao, OrdemProducao, Parada, ParadaOcorrencia, RequisicaoMaterial,
    RequisicaoMaterialItem, Roteiro,
)
from app.modules.producao.service import (
    centro_custo_valido, centro_valido, coligada_da_filial, contabilizar, estornar_contabil, evento, fmt,
    local_valido, lote_do_produto, ordem_da_filial, parametros, produto_valido,
)

CEM = Decimal(100)


# ==== Ordem de produção (ERP-0249) ===================================================================

def _ficha_da_ordem(db: Session, coligada_id: int, produto_id: int, ficha_id: int | None, data: date) -> FichaTecnica:
    if ficha_id is None:
        ficha = engenharia.ficha_vigente(db, coligada_id, produto_id, data)
        if ficha is None:
            raise RegraNegocio("Produto sem ficha técnica ativa na data de início: cadastre e ative a ficha (BOM)")
        return ficha
    ficha = db.get(FichaTecnica, ficha_id)
    if ficha is None or ficha.coligada_id != coligada_id or ficha.produto_id != produto_id:
        raise RegraNegocio("Ficha técnica não é do produto")
    if ficha.status != "ATIVA":
        raise RegraNegocio(f"Ficha técnica versão {ficha.versao} {ficha.status.lower()}: use uma versão ativa")
    return ficha


def _roteiro_da_ordem(db: Session, coligada_id: int, produto_id: int, roteiro_id: int | None, data: date
                      ) -> Roteiro | None:
    if roteiro_id is None:
        return engenharia.roteiro_vigente(db, coligada_id, produto_id, data)
    r = db.get(Roteiro, roteiro_id)
    if r is None or r.coligada_id != coligada_id or r.produto_id != produto_id:
        raise RegraNegocio("Roteiro não é do produto")
    if r.status != "ATIVO":
        raise RegraNegocio(f"Roteiro versão {r.versao} {r.status.lower()}: use uma versão ativa")
    return r


def salvar_ordem(db: Session, filial: Filial, dados, usuario_id: int, op: OrdemProducao | None = None, *,
                 origem: str = "MANUAL", mrp_id: int | None = None) -> OrdemProducao:
    if op is not None and op.status != OP_PLANEJADA:
        raise RegraNegocio(f"Ordem {op.status.lower()} não pode ser alterada: só a planejada")
    coligada_id = filial.coligada_id
    produto = produto_valido(db, dados.produto_id, coligada_id, "Produto acabado")
    if dados.data_fim_prevista < dados.data_inicio_prevista:
        raise RegraNegocio("Data fim prevista anterior à data de início")
    origem_local = local_valido(db, dados.local_origem_id, filial.id, "Depósito de origem")
    destino = local_valido(db, dados.local_destino_id, filial.id, "Depósito de destino")
    ficha = _ficha_da_ordem(db, coligada_id, produto.id, dados.ficha_id, dados.data_inicio_prevista)
    roteiro = _roteiro_da_ordem(db, coligada_id, produto.id, dados.roteiro_id, dados.data_inicio_prevista)
    if op is None:
        op = OrdemProducao(filial_id=filial.id, numero=proximo_numero(db, filial.id, "PRD-OP"), status=OP_PLANEJADA,
                           origem=origem, mrp_id=mrp_id)
        db.add(op)
    op.produto_id, op.quantidade, op.unidade = produto.id, dados.quantidade, ficha.unidade or produto.unidade
    op.ficha_id, op.roteiro_id = ficha.id, roteiro.id if roteiro else None
    op.planta = dados.planta or ficha.planta
    op.projeto_id = getattr(dados, "projeto_id", None) if getattr(dados, "projeto_id", None) is not None else op.projeto_id
    op.data_inicio_prevista, op.data_fim_prevista = dados.data_inicio_prevista, dados.data_fim_prevista
    op.local_origem_id, op.local_destino_id = origem_local.id, destino.id
    op.centro_custo_id = centro_custo_valido(db, dados.centro_custo_id, coligada_id)
    op.prioridade, op.observacao = dados.prioridade, dados.observacao
    op.componentes.clear()
    op.operacoes.clear()
    db.flush()
    for item in ficha.itens:
        op.componentes.append(OrdemComponente(
            produto_id=item.componente_id, quantidade_prevista=q(dados.quantidade * engenharia.coeficiente(ficha, item), 4),
            perda_percentual=item.perda_percentual, quantidade_reservada=ZERO, quantidade_consumida=ZERO,
            custo_real=ZERO, custo_padrao_unitario=ZERO))
    for o in (roteiro.operacoes if roteiro else []):
        op.operacoes.append(OrdemOperacao(
            sequencia=o.sequencia, descricao=o.descricao, centro_trabalho_id=o.centro_trabalho_id,
            horas_previstas=engenharia.horas_operacao(o, dados.quantidade, roteiro.quantidade_referencia),
            inspecao=o.inspecao, status="PENDENTE"))
    db.flush()
    evento(db, "ORDEM", op.id, "Salva", f"OP {op.numero}: {fmt(op.quantidade)} {op.unidade} de {produto.codigo} "
           f"(ficha v{ficha.versao}{f', roteiro v{roteiro.versao}' if roteiro else ''})", filial_id=filial.id,
           usuario_id=usuario_id)
    return op


def firmar_ordem(db: Session, op: OrdemProducao, usuario_id: int) -> OrdemProducao:
    """Planejada → firme: congela o custo padrão (vigente aprovado ou roll-up da ficha e do roteiro da OP)."""
    if op.status != OP_PLANEJADA:
        raise RegraNegocio(f"Ordem {op.status.lower()} não pode ser firmada")
    coligada_id = coligada_da_filial(db, op.filial_id)
    r = engenharia.rollup(db, coligada_id, op.produto_id, op.local_origem_id, ficha=db.get(FichaTecnica, op.ficha_id),
                          roteiro=db.get(Roteiro, op.roteiro_id) if op.roteiro_id else None)
    vigente = engenharia.custo_padrao_vigente(db, coligada_id, op.produto_id)
    base = vigente if vigente is not None else None
    mat = Decimal(base.custo_material) if base else r["custo_material"]
    mo = Decimal(base.custo_mao_obra) if base else r["custo_mao_obra"]
    cif = Decimal(base.custo_indireto) if base else r["custo_indireto"]
    op.custo_padrao_material, op.custo_padrao_mao_obra = q(mat * op.quantidade), q(mo * op.quantidade)
    op.custo_padrao_indireto = q(cif * op.quantidade)
    op.custo_padrao_unitario = q(mat + mo + cif, 4)
    custos = {c["produto_id"]: c["custo_unitario"] for c in r["componentes"]}
    for c in op.componentes:
        c.custo_padrao_unitario = custos.get(c.produto_id, ZERO)
    op.status = OP_FIRME
    evento(db, "ORDEM", op.id, "Firmada", f"Custo padrão {op.custo_padrao_unitario} por unidade"
           + (" (custo padrão aprovado)" if base else " (roll-up)"), filial_id=op.filial_id, usuario_id=usuario_id)
    db.flush()
    return op


def liberar_ordem(db: Session, op: OrdemProducao, parcial: bool, usuario_id: int) -> OrdemProducao:
    """Firme → liberada: reserva os componentes no almoxarifado pela rotina de reservas do estoque."""
    from app.modules.estoque.schemas_wms import ReservaIn, ReservaItemIn
    if op.status != OP_FIRME:
        raise RegraNegocio(f"Ordem {op.status.lower()} não pode ser liberada: firme a ordem antes")
    itens = [c for c in op.componentes if c.quantidade_prevista > 0]
    if itens:
        filial = db.get(Filial, op.filial_id)
        validade = max(op.data_fim_prevista, date.today())
        r = wms.criar_reserva(db, filial, ReservaIn(
            local_id=op.local_origem_id, documento_ref=f"OP {op.numero}", liberacao_automatica=False,
            parcial=parcial, data_expiracao=validade, prioridade=2,
            itens=[ReservaItemIn(produto_id=c.produto_id, quantidade=c.quantidade_prevista, lote_id=c.lote_id)
                   for c in itens]), usuario_id, origem_tipo="ORDEM_PRODUCAO", documento_id=op.id)
        for c, ri in zip(itens, r.itens):
            c.quantidade_reservada = ri.quantidade
        op.reserva_id = r.id
    op.status, op.liberada_em = OP_LIBERADA, datetime.now()
    faltas = [c for c in itens if c.quantidade_reservada < c.quantidade_prevista]
    evento(db, "ORDEM", op.id, "Liberada", "Componentes reservados"
           + (f"; {len(faltas)} componente(s) com reserva parcial" if faltas else ""), filial_id=op.filial_id,
           usuario_id=usuario_id)
    db.flush()
    return op


def _iniciar(op: OrdemProducao) -> None:
    if op.status == OP_LIBERADA:
        op.status, op.iniciada_em = OP_EM_PROCESSO, datetime.now()


def liberar_reserva_da_ordem(db: Session, op: OrdemProducao, motivo: str, usuario_id: int) -> None:
    if op.reserva_id:
        r = db.get(Reserva, op.reserva_id)
        if r is not None and r.status == "ATIVA":
            wms.liberar_reserva(db, r, motivo, usuario_id)


def saldo_reservado(db: Session, op: OrdemProducao) -> dict[int, Decimal]:
    """Saldo ainda reservado por produto (a reserva é consumida pelas baixas da própria OP)."""
    if not op.reserva_id:
        return {}
    r = db.get(Reserva, op.reserva_id)
    saldo: dict[int, Decimal] = {}
    for i in (r.itens if r else []):
        if i.status == "ATIVA":
            saldo[i.produto_id] = saldo.get(i.produto_id, ZERO) + i.saldo
    return saldo


def concluir_ordem(db: Session, op: OrdemProducao, usuario_id: int) -> OrdemProducao:
    if op.status not in OP_EXECUCAO:
        raise RegraNegocio(f"Ordem {op.status.lower()} não pode ser concluída")
    if op.quantidade_produzida <= 0:
        raise RegraNegocio("Ordem sem entrada de produto acabado: registre a entrada no estoque antes de concluir")
    op.status, op.concluida_em = OP_CONCLUIDA, datetime.now()
    from app.modules.producao import qualidade_v10 as _q  # claude-2 — V10 F22
    _q.publicar_op_concluida(db, op)
    evento(db, "ORDEM", op.id, "Concluída", f"Produzido {fmt(op.quantidade_produzida)} de {fmt(op.quantidade)}",
           filial_id=op.filial_id, usuario_id=usuario_id)
    db.flush()
    return op


def cancelar_ordem(db: Session, op: OrdemProducao, motivo: str, usuario_id: int) -> OrdemProducao:
    if op.status not in (OP_PLANEJADA, OP_FIRME, OP_LIBERADA):
        raise RegraNegocio(f"Ordem {op.status.lower()} não pode ser cancelada: encerre a ordem")
    if any(c.quantidade_consumida > 0 for c in op.componentes) or db.scalar(
            select(func.count()).select_from(Apontamento).where(Apontamento.ordem_id == op.id,
                                                                Apontamento.status == "ATIVO")):
        raise RegraNegocio("Ordem com consumo ou apontamento não se cancela: estorne ou encerre a ordem")
    liberar_reserva_da_ordem(db, op, f"OP {op.numero} cancelada", usuario_id)
    op.status, op.motivo_cancelamento = OP_CANCELADA, motivo
    evento(db, "ORDEM", op.id, "Cancelada", motivo, filial_id=op.filial_id, usuario_id=usuario_id)
    db.flush()
    return op


def _componente(op: OrdemProducao, componente_id: int, rotulo: str) -> OrdemComponente:
    comp = next((c for c in op.componentes if c.id == componente_id), None)
    if comp is None:
        raise RegraNegocio(f"{rotulo}componente não pertence à OP {op.numero}")
    return comp


def _limite_consumo(db: Session, op: OrdemProducao, comp: OrdemComponente) -> Decimal:
    tol = parametros(db, coligada_da_filial(db, op.filial_id)).tolerancia_consumo
    return q(comp.quantidade_prevista * (1 + Decimal(tol) / CEM), 4)


def _consumir(db: Session, op: OrdemProducao, comp: OrdemComponente, quantidade: Decimal, local_id: int,
              lote_id: int | None, documento: tuple, historico: str):
    produto = db.get(Produto, comp.produto_id)
    reservas = {op.reserva_id} if op.reserva_id and local_id == op.local_origem_id else None
    k = estoque.baixar(db, produto=produto, local_id=local_id, data=date.today(), quantidade=quantidade,
                       historico=historico, reservas=reservas, lote_id=lote_id, documento=documento)
    comp.quantidade_consumida = (comp.quantidade_consumida or ZERO) + quantidade
    comp.custo_real = q((comp.custo_real or ZERO) + k.valor)
    return k


def _devolver_estoque(db: Session, comp: OrdemComponente, quantidade: Decimal, custo: Decimal, local_id: int,
                      historico: str) -> None:
    """Estorno de consumo: o saldo volta pelo mesmo custo baixado."""
    produto = db.get(Produto, comp.produto_id)
    estoque.entrada(db, produto=produto, local_id=local_id, data=date.today(), quantidade=quantidade,
                    custo_unitario=custo, historico=historico, estorno=True)
    comp.quantidade_consumida = max(ZERO, comp.quantidade_consumida - quantidade)
    comp.custo_real = max(ZERO, q(comp.custo_real - quantidade * custo))


# ==== Requisição de materiais (ERP-0250) ==============================================================

def salvar_requisicao(db: Session, filial: Filial, dados, usuario_id: int,
                      req: RequisicaoMaterial | None = None) -> RequisicaoMaterial:
    if req is not None and req.status != "ABERTA":
        raise RegraNegocio(f"Requisição {req.status.lower()} não pode ser alterada")
    op = ordem_da_filial(db, dados.ordem_id, filial.id)
    if op.status not in OP_EXECUCAO:
        raise RegraNegocio(f"Ordem {op.status.lower()} não aceita requisição de materiais: libere a ordem")
    local = local_valido(db, dados.local_id or op.local_origem_id, filial.id, "Almoxarifado")
    excesso = []
    for n, it in enumerate(dados.itens, start=1):
        comp = _componente(op, it.componente_id, f"Item {n}: ")
        lote_do_produto(db, it.lote_id, comp.produto_id, f"Item {n}: ")
        if dados.tipo == "DEVOLUCAO":
            if it.quantidade > comp.quantidade_consumida:
                raise RegraNegocio(f"Item {n}: devolução de {fmt(it.quantidade)} acima do consumido "
                                   f"({fmt(comp.quantidade_consumida)})")
        elif comp.quantidade_consumida + it.quantidade > _limite_consumo(db, op, comp):
            excesso.append(n)
    if excesso and not (dados.justificativa_excesso or "").strip():
        raise RegraNegocio(f"Item(ns) {', '.join(map(str, excesso))} acima do previsto na OP além da tolerância: "
                           "informe a justificativa do excesso")
    if req is None:
        req = RequisicaoMaterial(filial_id=filial.id, numero=proximo_numero(db, filial.id, "PRD-REQ"), status="ABERTA")
        db.add(req)
    req.ordem_id, req.tipo, req.local_id = op.id, dados.tipo, local.id
    req.local_aplicacao, req.data_retirada = dados.local_aplicacao, dados.data_retirada or date.today()
    req.operador, req.justificativa_excesso = dados.operador, dados.justificativa_excesso
    req.itens.clear()
    db.flush()
    for it in dados.itens:
        comp = _componente(op, it.componente_id, "")
        req.itens.append(RequisicaoMaterialItem(componente_id=comp.id, produto_id=comp.produto_id,
                                                quantidade_requerida=it.quantidade, quantidade_liberada=ZERO,
                                                lote_id=it.lote_id, custo_unitario=ZERO, valor=ZERO))
    db.flush()
    evento(db, "REQUISICAO", req.id, "Salva", f"{req.tipo.title()} {req.numero} da OP {op.numero}",
           filial_id=filial.id, usuario_id=usuario_id)
    return req


def atender_requisicao(db: Session, req: RequisicaoMaterial, usuario_id: int) -> RequisicaoMaterial:
    if req.status != "ABERTA":
        raise RegraNegocio(f"Requisição {req.status.lower()} não pode ser atendida")
    op = db.get(OrdemProducao, req.ordem_id)
    if op.status not in OP_EXECUCAO:
        raise RegraNegocio(f"Ordem {op.status.lower()} não aceita movimentação de materiais")
    param = parametros(db, coligada_da_filial(db, req.filial_id))
    total = ZERO
    for it in req.itens:
        comp = _componente(op, it.componente_id, "")
        if req.tipo == "REQUISICAO":
            k = _consumir(db, op, comp, it.quantidade_requerida, req.local_id, it.lote_id,
                          ("PRD_REQUISICAO", req.id, it.id, f"Requisição {req.numero} OP {op.numero}"),
                          f"Requisição de materiais {req.numero} — OP {op.numero}")
            it.custo_unitario, it.valor = k.custo_unitario, k.valor
        else:
            custo = q(comp.custo_real / comp.quantidade_consumida, 4) if comp.quantidade_consumida > 0 else ZERO
            if it.quantidade_requerida > comp.quantidade_consumida:
                raise RegraNegocio("Devolução acima do consumido pela OP")
            produto = db.get(Produto, comp.produto_id)
            estoque.entrada(db, produto=produto, local_id=req.local_id, data=date.today(),
                            quantidade=it.quantidade_requerida, custo_unitario=custo,
                            historico=f"Devolução de materiais {req.numero} — OP {op.numero}")
            if it.lote_id:
                nucleo.adicionar(db, produto.id, req.local_id, it.quantidade_requerida, endereco_id=None,
                                 lote_id=it.lote_id, documento=("PRD_DEVOLUCAO", req.id, it.id, f"Devolução {req.numero}"))
            comp.quantidade_consumida -= it.quantidade_requerida
            comp.custo_real = max(ZERO, q(comp.custo_real - it.quantidade_requerida * custo))
            it.custo_unitario, it.valor = custo, q(it.quantidade_requerida * custo)
        it.quantidade_liberada = it.quantidade_requerida
        total += it.valor
    req.valor_total = q(total)
    req.status, req.atendida_em, req.atendida_por = "ATENDIDA", datetime.now(), usuario_id
    if req.tipo == "REQUISICAO":
        _iniciar(op)
        deb, cred = param.conta_processo_id, param.conta_materiais_id
    else:
        deb, cred = param.conta_materiais_id, param.conta_processo_id
    lanc = contabilizar(db, filial_id=req.filial_id, data=date.today(), origem="PRD_REQUISICAO", origem_id=req.id,
                        historico=f"{'Consumo' if req.tipo == 'REQUISICAO' else 'Devolução'} de materiais "
                                  f"{req.numero} — OP {op.numero}",
                        debitos=[(deb, total)], creditos=[(cred, total)], centro_custo_id=op.centro_custo_id)
    evento(db, "REQUISICAO", req.id, "Atendida", f"Valor {q(total)}" + ("; contabilizado" if lanc else ""),
           filial_id=req.filial_id, usuario_id=usuario_id)
    db.flush()
    return req


def cancelar_requisicao(db: Session, req: RequisicaoMaterial, motivo: str, usuario_id: int) -> RequisicaoMaterial:
    if req.status != "ABERTA":
        raise RegraNegocio(f"Requisição {req.status.lower()} não pode ser cancelada")
    req.status, req.motivo = "CANCELADA", motivo
    evento(db, "REQUISICAO", req.id, "Cancelada", motivo, filial_id=req.filial_id, usuario_id=usuario_id)
    db.flush()
    return req


def estornar_requisicao(db: Session, req: RequisicaoMaterial, motivo: str, usuario_id: int) -> RequisicaoMaterial:
    if req.status != "ATENDIDA":
        raise RegraNegocio("Só requisição atendida pode ser estornada")
    if req.tipo != "REQUISICAO":
        raise RegraNegocio("Devolução não se estorna: faça uma nova requisição do material")
    op = db.get(OrdemProducao, req.ordem_id)
    if op.status in (OP_ENCERRADA, OP_CANCELADA):
        raise RegraNegocio(f"Ordem {op.status.lower()}: reabra a ordem antes de estornar")
    for it in req.itens:
        _devolver_estoque(db, _componente(op, it.componente_id, ""), it.quantidade_liberada, it.custo_unitario,
                          req.local_id, f"Estorno da requisição {req.numero} — OP {op.numero}")
    nucleo.restaurar(db, "PRD_REQUISICAO", req.id)
    estornar_contabil(db, "PRD_REQUISICAO", req.id)
    req.status, req.motivo = "ESTORNADA", motivo
    evento(db, "REQUISICAO", req.id, "Estornada", motivo, filial_id=req.filial_id, usuario_id=usuario_id)
    db.flush()
    return req


# ==== Apontamento de produção (ERP-0251) ==============================================================

def inspecao_aprovada(db: Session, operacao_id: int) -> bool:
    return bool(db.scalar(select(func.count()).select_from(InspecaoProcesso).where(
        InspecaoProcesso.operacao_id == operacao_id, InspecaoProcesso.resultado == "APROVADO")))


def _ultima(op: OrdemProducao, operacao: OrdemOperacao | None) -> bool:
    return operacao is None or operacao.sequencia == max(o.sequencia for o in op.operacoes)


def _anterior(op: OrdemProducao, operacao: OrdemOperacao) -> OrdemOperacao | None:
    anteriores = [o for o in op.operacoes if o.sequencia < operacao.sequencia]
    return max(anteriores, key=lambda o: o.sequencia) if anteriores else None


def _seguinte(op: OrdemProducao, operacao: OrdemOperacao) -> OrdemOperacao | None:
    seguintes = [o for o in op.operacoes if o.sequencia > operacao.sequencia]
    return min(seguintes, key=lambda o: o.sequencia) if seguintes else None


def registrar_apontamento(db: Session, filial: Filial, dados, usuario_id: int) -> Apontamento:
    op = ordem_da_filial(db, dados.ordem_id, filial.id)
    if op.status not in OP_EXECUCAO:
        raise RegraNegocio(f"Ordem {op.status.lower()} não aceita apontamento: libere a ordem")
    operacao = None
    if op.operacoes:
        operacao = next((o for o in op.operacoes if o.id == dados.operacao_id), None)
        if operacao is None:
            raise RegraNegocio("Informe a etapa (operação) da OP")
        if operacao.status == "CONCLUIDA":
            raise RegraNegocio(f"Operação {operacao.sequencia} já concluída")
        centro = db.get(CentroTrabalho, operacao.centro_trabalho_id)
    else:
        centro = centro_valido(db, dados.centro_trabalho_id, filial.id)
    from app.modules.producao import manutencao_v10  # claude-2 — V10-PROD-05
    manutencao_v10.exigir_centro_liberado(db, centro.id)
    # claude-2 — V10 pacote D2 (AUT-065): aptidão do operador no dia apontado.
    from app.modules.folha.v10_sst import exigir_usuario
    funcionario_id = exigir_usuario(db, filial.coligada_id, usuario_id,
        [f"CENTRO:{centro.id}", "PAPEL:OPERADOR_PRODUCAO"], dados.data_inicio.date(),
        getattr(dados, "funcionario_id", None), filial.id)
    if dados.data_fim <= dados.data_inicio:
        raise RegraNegocio("Data fim do apontamento deve ser posterior ao início")
    horas = q(Decimal((dados.data_fim - dados.data_inicio).total_seconds()) / 3600 - Decimal(dados.parada_minutos) / 60, 4)
    if horas <= 0:
        raise RegraNegocio("Parada maior ou igual ao intervalo apontado")
    if dados.quantidade_refugo > 0 and not (dados.justificativa_perda or "").strip():
        raise RegraNegocio("Informe a justificativa da perda (refugo)")
    if operacao is not None:
        ant = _anterior(op, operacao)
        if ant is not None and operacao.quantidade_boa + dados.quantidade_boa > ant.quantidade_boa:
            raise RegraNegocio(f"Quantidade boa acima da que saiu da operação {ant.sequencia} "
                               f"({fmt(ant.quantidade_boa)} disponível, {fmt(operacao.quantidade_boa)} já apontado)")
        if dados.finaliza_operacao and operacao.inspecao and not inspecao_aprovada(db, operacao.id):
            raise RegraNegocio(f"Operação {operacao.sequencia} é ponto de controle: exige inspeção em processo aprovada")
    ultima = _ultima(op, operacao)
    param = parametros(db, filial.coligada_id)
    if ultima and op.quantidade_apontada + dados.quantidade_boa > op.quantidade * (1 + Decimal(param.tolerancia_producao) / CEM):
        raise RegraNegocio(f"Quantidade boa acima da OP além da tolerância de {fmt(param.tolerancia_producao, 2)}%")
    from app.modules.producao import amostragem_v10  # claude-2 — V10-PROD-03
    serie = amostragem_v10.validar_serie(db, op, dados.numero_serie)
    ap = Apontamento(filial_id=filial.id, ordem_id=op.id, operacao_id=operacao.id if operacao else None,
                     funcionario_id=funcionario_id,
                     centro_trabalho_id=centro.id, operador=dados.operador, data_inicio=dados.data_inicio,
                     data_fim=dados.data_fim, horas=horas,
                     horas_maquina=dados.horas_maquina if dados.horas_maquina is not None else horas,
                     quantidade_boa=dados.quantidade_boa, quantidade_refugo=dados.quantidade_refugo,
                     parada_minutos=dados.parada_minutos, justificativa_perda=dados.justificativa_perda,
                     finaliza_operacao=dados.finaliza_operacao, observacao=dados.observacao, status="ATIVO",
                     numero_serie=serie)
    ap.custo_mao_obra = q(horas * Decimal(centro.custo_hora))
    ap.custo_indireto = q(Decimal(ap.horas_maquina) * Decimal(centro.custo_indireto_hora))
    db.add(ap)
    for n, c in enumerate(dados.consumos, start=1):
        comp = _componente(op, c.componente_id, f"Consumo {n}: ")
        lote_do_produto(db, c.lote_id, comp.produto_id, f"Consumo {n}: ")
        ap.consumos.append(ApontamentoConsumo(componente_id=comp.id, produto_id=comp.produto_id, lote_id=c.lote_id,
                                              quantidade=c.quantidade, custo_unitario=ZERO, valor=ZERO))
    db.flush()
    material = ZERO
    for c in ap.consumos:
        comp = _componente(op, c.componente_id, "")
        if comp.quantidade_consumida + c.quantidade > _limite_consumo(db, op, comp):
            raise RegraNegocio(f"Consumo de {db.get(Produto, comp.produto_id).codigo} acima do previsto além da "
                               "tolerância: use a requisição de materiais com justificativa")
        k = _consumir(db, op, comp, c.quantidade, op.local_origem_id, c.lote_id,
                      ("PRD_APONTAMENTO", ap.id, c.id, f"Apontamento OP {op.numero}"),
                      f"Consumo real no apontamento — OP {op.numero}")
        c.custo_unitario, c.valor = k.custo_unitario, k.valor
        material += k.valor
    if operacao is not None:
        operacao.horas_realizadas += horas
        operacao.quantidade_boa += dados.quantidade_boa
        operacao.quantidade_refugo += dados.quantidade_refugo
        operacao.status = "CONCLUIDA" if dados.finaliza_operacao else "EM_ANDAMENTO"
    op.quantidade_refugo += dados.quantidade_refugo
    if ultima:
        op.quantidade_apontada += dados.quantidade_boa
    _iniciar(op)
    lanc = contabilizar(db, filial_id=filial.id, data=date.today(), origem="PRD_APONTAMENTO", origem_id=ap.id,
                        historico=f"Apontamento OP {op.numero} — {centro.codigo}",
                        debitos=[(param.conta_processo_id, material + ap.custo_mao_obra + ap.custo_indireto)],
                        creditos=[(param.conta_materiais_id, material), (param.conta_mao_obra_id, ap.custo_mao_obra),
                                  (param.conta_indiretos_id, ap.custo_indireto)], centro_custo_id=op.centro_custo_id)
    evento(db, "APONTAMENTO", ap.id, "Registrado",
           f"OP {op.numero}{f' op. {operacao.sequencia}' if operacao else ''}: boa {fmt(ap.quantidade_boa)}, refugo "
           f"{fmt(ap.quantidade_refugo)}, {fmt(horas, 2)} h" + ("; contabilizado" if lanc else ""),
           filial_id=filial.id, usuario_id=usuario_id)
    db.flush()
    from app.modules.producao import qualidade_v10  # claude-2 — V10-PROD-03
    qualidade_v10.refugo_acima_do_limite(db, filial, op, operacao, ap, usuario_id)
    return ap


def alterar_apontamento(db: Session, ap: Apontamento, dados, usuario_id: int) -> Apontamento:
    if ap.status != "ATIVO":
        raise RegraNegocio("Apontamento estornado não pode ser alterado")
    if ap.quantidade_refugo > 0 and not (dados.justificativa_perda or "").strip():
        raise RegraNegocio("Informe a justificativa da perda (refugo)")
    ap.operador, ap.justificativa_perda, ap.observacao = dados.operador, dados.justificativa_perda, dados.observacao
    evento(db, "APONTAMENTO", ap.id, "Alterado", "Operador/justificativa/observação", filial_id=ap.filial_id,
           usuario_id=usuario_id)
    db.flush()
    return ap


def estornar_apontamento(db: Session, ap: Apontamento, motivo: str, usuario_id: int) -> Apontamento:
    if ap.status != "ATIVO":
        raise RegraNegocio("Apontamento já estornado")
    op = db.get(OrdemProducao, ap.ordem_id)
    if op.status not in OP_EXECUCAO:
        raise RegraNegocio(f"Ordem {op.status.lower()}: reabra a ordem antes de estornar")
    operacao = db.get(OrdemOperacao, ap.operacao_id) if ap.operacao_id else None
    if _ultima(op, operacao) and op.quantidade_apontada - ap.quantidade_boa < op.quantidade_produzida:
        raise RegraNegocio("Quantidade já entrou no estoque: estorne antes a entrada do produto acabado")
    if operacao is not None:
        seg = _seguinte(op, operacao)
        if seg is not None and seg.quantidade_boa > operacao.quantidade_boa - ap.quantidade_boa:
            raise RegraNegocio(f"Estorne antes os apontamentos da operação {seg.sequencia}")
    for c in ap.consumos:
        _devolver_estoque(db, _componente(op, c.componente_id, ""), c.quantidade, c.custo_unitario,
                          op.local_origem_id, f"Estorno do apontamento — OP {op.numero}")
    nucleo.restaurar(db, "PRD_APONTAMENTO", ap.id)
    if operacao is not None:
        operacao.horas_realizadas = max(ZERO, operacao.horas_realizadas - ap.horas)
        operacao.quantidade_boa = max(ZERO, operacao.quantidade_boa - ap.quantidade_boa)
        operacao.quantidade_refugo = max(ZERO, operacao.quantidade_refugo - ap.quantidade_refugo)
        operacao.status = "EM_ANDAMENTO" if operacao.horas_realizadas > 0 else "PENDENTE"
    op.quantidade_refugo = max(ZERO, op.quantidade_refugo - ap.quantidade_refugo)
    if _ultima(op, operacao):
        op.quantidade_apontada = max(ZERO, op.quantidade_apontada - ap.quantidade_boa)
    estornar_contabil(db, "PRD_APONTAMENTO", ap.id)
    ap.status, ap.motivo_estorno = "ESTORNADO", motivo
    evento(db, "APONTAMENTO", ap.id, "Estornado", motivo, filial_id=ap.filial_id, usuario_id=usuario_id)
    db.flush()
    return ap


# ==== Paradas e perdas (ERP-0252) ======================================================================

def _calcular_parada(db: Session, p: Parada) -> None:
    centro = db.get(CentroTrabalho, p.centro_trabalho_id)
    p.duracao_minutos = int((p.fim - p.inicio).total_seconds() // 60) if p.fim else 0
    soma = sum(o.duracao_minutos for o in p.ocorrencias)
    if p.fim and soma > p.duracao_minutos:
        raise RegraNegocio(f"Soma das ocorrências ({soma} min) maior que a duração da parada ({p.duracao_minutos} min)")
    custo_ocorrencias = sum((Decimal(o.custo) for o in p.ocorrencias), ZERO)
    p.custo = q(custo_ocorrencias) if custo_ocorrencias > 0 else q(
        Decimal(p.duracao_minutos) / 60 * (Decimal(centro.custo_hora) + Decimal(centro.custo_indireto_hora)))


def salvar_parada(db: Session, filial: Filial, dados, usuario_id: int, p: Parada | None = None) -> Parada:
    if p is not None and p.status not in ("ABERTA", "ENCERRADA"):
        raise RegraNegocio(f"Parada {p.status.lower()} não pode ser alterada")
    centro = centro_valido(db, dados.centro_trabalho_id, filial.id)
    if dados.ordem_id is not None:
        ordem_da_filial(db, dados.ordem_id, filial.id)
    if dados.fim is not None and dados.fim <= dados.inicio:
        raise RegraNegocio("Fim da parada deve ser posterior ao início")
    if p is None:
        p = Parada(filial_id=filial.id, numero=proximo_numero(db, filial.id, "PRD-PAR"))
        db.add(p)
    for campo in ("ordem_id", "equipamento", "equipamento_id", "inicio", "fim", "planejada", "categoria_perda", "motivo_parada",
                  "responsavel_tratamento"):
        setattr(p, campo, getattr(dados, campo))
    p.centro_trabalho_id = centro.id
    p.ocorrencias.clear()
    for o in dados.ocorrencias:
        p.ocorrencias.append(ParadaOcorrencia(**o.model_dump()))
    _calcular_parada(db, p)
    p.status = "ENCERRADA" if p.fim else "ABERTA"
    db.flush()
    from app.modules.producao import manutencao_v10  # claude-2 — V10-PROD-05
    manutencao_v10.avisar_manutencao(db, filial, p, usuario_id)
    evento(db, "PARADA", p.id, "Salva", f"Parada {p.numero} {centro.codigo} — {p.motivo_parada}"
           + (f", {p.duracao_minutos} min" if p.fim else " (em aberto)"), filial_id=filial.id, usuario_id=usuario_id)
    return p


def encerrar_parada(db: Session, p: Parada, fim: datetime, usuario_id: int) -> Parada:
    if p.status != "ABERTA":
        raise RegraNegocio(f"Parada {p.status.lower()} não pode ser encerrada")
    if fim <= p.inicio:
        raise RegraNegocio("Fim da parada deve ser posterior ao início")
    p.fim = fim
    _calcular_parada(db, p)
    p.status = "ENCERRADA"
    evento(db, "PARADA", p.id, "Encerrada", f"{p.duracao_minutos} min; custo {p.custo}", filial_id=p.filial_id,
           usuario_id=usuario_id)
    db.flush()
    return p


def tratar_parada(db: Session, p: Parada, dados, usuario_id: int) -> Parada:
    if p.status != "ENCERRADA":
        raise RegraNegocio("Só parada encerrada recebe tratativa")
    p.responsavel_tratamento, p.tratativa, p.status = dados.responsavel_tratamento, dados.tratativa, "TRATADA"
    evento(db, "PARADA", p.id, "Tratada", f"{dados.responsavel_tratamento}: {dados.tratativa}", filial_id=p.filial_id,
           usuario_id=usuario_id)
    db.flush()
    return p


def cancelar_parada(db: Session, p: Parada, motivo: str, usuario_id: int) -> Parada:
    if p.status not in ("ABERTA", "ENCERRADA"):
        raise RegraNegocio(f"Parada {p.status.lower()} não pode ser cancelada")
    p.status, p.motivo_cancelamento = "CANCELADA", motivo
    evento(db, "PARADA", p.id, "Cancelada", motivo, filial_id=p.filial_id, usuario_id=usuario_id)
    db.flush()
    return p


# ==== Inspeção em processo (ERP-0253) ===================================================================

def salvar_inspecao(db: Session, filial: Filial, dados, usuario_id: int,
                    insp: InspecaoProcesso | None = None) -> InspecaoProcesso:
    if insp is not None and insp.resultado != "PENDENTE":
        raise RegraNegocio("Inspeção com resultado registrado não pode ser alterada")
    op = ordem_da_filial(db, dados.ordem_id, filial.id)
    if op.status not in OP_EXECUCAO + ("SUSPENSA",):
        raise RegraNegocio(f"Ordem {op.status.lower()} não aceita inspeção em processo")
    operacao = next((o for o in op.operacoes if o.id == dados.operacao_id), None)
    if operacao is None:
        raise RegraNegocio("Etapa (operação) não pertence à OP")
    for m in dados.medicoes:
        if m.limite_inferior is not None and m.limite_superior is not None and m.limite_inferior > m.limite_superior:
            raise RegraNegocio(f"Medição {m.caracteristica}: limite inferior acima do superior")
    if insp is None:
        insp = InspecaoProcesso(filial_id=filial.id, numero=proximo_numero(db, filial.id, "PRD-INS"),
                                resultado="PENDENTE")
        db.add(insp)
    from app.modules.producao import amostragem_v10 as _am  # claude-2 — V10 AUT-029
    _am.exigir_amostra(db, op, dados.amostra)
    for campo in ("ordem_id", "operacao_id", "ponto_controle", "amostra", "parametro_medido", "limite_especificacao",
                  "inspetor", "evidencia", "observacao"):
        setattr(insp, campo, getattr(dados, campo))
    insp.medicoes.clear()
    for m in dados.medicoes:
        insp.medicoes.append(InspecaoMedicao(**m.model_dump()))
    db.flush()
    evento(db, "INSPECAO", insp.id, "Salva", f"Inspeção {insp.numero}: OP {op.numero} op. {operacao.sequencia} — "
           f"{insp.ponto_controle}", filial_id=filial.id, usuario_id=usuario_id)
    return insp


def registrar_inspecao(db: Session, insp: InspecaoProcesso, dados, usuario_id: int) -> InspecaoProcesso:
    if insp.resultado != "PENDENTE":
        raise RegraNegocio(f"Inspeção já {insp.resultado.lower()}")
    op = db.get(OrdemProducao, insp.ordem_id)
    if op.status not in OP_EXECUCAO + ("SUSPENSA",):
        raise RegraNegocio(f"Ordem {op.status.lower()} não aceita inspeção em processo")
    valores = {v.medicao_id: v.valor for v in dados.valores}
    ids = {m.id for m in insp.medicoes}
    if set(valores) - ids:
        raise RegraNegocio("Valor informado para medição de outra inspeção")
    for m in insp.medicoes:
        if m.id in valores:
            m.valor = valores[m.id]
        if m.valor is None:
            raise RegraNegocio(f"Medição sem valor: {m.caracteristica}")
        m.conforme = ((m.limite_inferior is None or m.valor >= m.limite_inferior)
                      and (m.limite_superior is None or m.valor <= m.limite_superior))
    resultado = "APROVADO" if all(m.conforme for m in insp.medicoes) else "REPROVADO"
    evidencia = dados.evidencia or insp.evidencia
    if resultado == "REPROVADO" and not (evidencia or "").strip():
        raise RegraNegocio("Inspeção reprovada exige evidência (foto, laudo ou registro)")
    insp.inspetor, insp.evidencia = dados.inspetor, evidencia
    insp.observacao = dados.observacao or insp.observacao
    insp.resultado, insp.registrada_em, insp.registrada_por = resultado, datetime.now(), usuario_id
    fora = [m.caracteristica for m in insp.medicoes if not m.conforme]
    evento(db, "INSPECAO", insp.id, resultado.title(), "Fora de especificação: " + ", ".join(fora) if fora
           else "Todas as medições conformes", filial_id=insp.filial_id, usuario_id=usuario_id)
    db.flush()
    from app.modules.producao import qualidade_v10  # claude-2 — V10-AUT-029
    qualidade_v10.apos_inspecao(db, insp, op, fora, usuario_id)
    return insp


def cancelar_inspecao(db: Session, insp: InspecaoProcesso, motivo: str, usuario_id: int) -> InspecaoProcesso:
    if insp.resultado != "PENDENTE":
        raise RegraNegocio("Só inspeção pendente pode ser cancelada")
    insp.resultado, insp.observacao = "CANCELADO", motivo
    evento(db, "INSPECAO", insp.id, "Cancelada", motivo, filial_id=insp.filial_id, usuario_id=usuario_id)
    db.flush()
    return insp


# ==== Produto acabado e entrada no estoque (ERP-0254) ====================================================

def registrar_entrada(db: Session, filial: Filial, dados, usuario_id: int) -> EntradaProducao:
    op = ordem_da_filial(db, dados.ordem_id, filial.id)
    if op.status not in OP_EXECUCAO:
        raise RegraNegocio(f"Ordem {op.status.lower()} não aceita entrada de produto acabado")
    saldo = op.quantidade_apontada - op.quantidade_produzida
    if dados.quantidade > saldo:
        raise RegraNegocio(f"Quantidade acima do produzido apontado e ainda não entregue ao estoque "
                           f"(saldo {fmt(max(saldo, ZERO))})")
    local = local_valido(db, dados.local_id or op.local_destino_id, filial.id, "Depósito de destino")
    produto = db.get(Produto, op.produto_id)
    controles = nucleo.controles(db, produto.id)
    numero_lote = (dados.lote or "").strip().upper() or None
    if controles.controla_lote and not numero_lote:
        raise RegraNegocio(f"Produto {produto.codigo} controla lote: informe o lote produzido")
    if controles.controla_validade and dados.data_validade is None:
        raise RegraNegocio(f"Produto {produto.codigo} controla validade: informe a data de validade")
    producao = dados.data_producao or date.today()
    if producao > date.today():
        raise RegraNegocio("Data de produção no futuro")
    if dados.data_validade and dados.data_validade < producao:
        raise RegraNegocio("Validade anterior à data de produção")
    custo = Decimal(op.custo_padrao_unitario)
    ent = EntradaProducao(filial_id=filial.id, numero=proximo_numero(db, filial.id, "PRD-ENT"), ordem_id=op.id,
                          produto_id=produto.id, quantidade=dados.quantidade, lote=numero_lote,
                          data_producao=producao, data_validade=dados.data_validade, local_id=local.id,
                          custo_unitario=custo, valor=q(dados.quantidade * custo), status="ATIVA",
                          observacao=dados.observacao)
    db.add(ent)
    db.flush()
    estoque.entrada(db, produto=produto, local_id=local.id, data=date.today(), quantidade=dados.quantidade,
                    custo_unitario=custo, historico=f"Entrada da produção {ent.numero} — OP {op.numero}")
    if numero_lote:
        lote = wms.obter_ou_criar_lote(db, filial.coligada_id, produto.id, numero_lote, validade=dados.data_validade,
                                       fabricacao=producao, documento=f"OP {op.numero}")
        ent.lote_id = lote.id
        nucleo.adicionar(db, produto.id, local.id, dados.quantidade, endereco_id=None, lote_id=lote.id,
                         documento=("PRD_ENTRADA", ent.id, None, f"Produção OP {op.numero}"))
    op.quantidade_produzida += dados.quantidade
    if op.quantidade_produzida >= op.quantidade:
        op.status, op.concluida_em = OP_CONCLUIDA, datetime.now()
        from app.modules.producao import qualidade_v10 as _q  # claude-2 — V10 F22
        _q.publicar_op_concluida(db, op)
        evento(db, "ORDEM", op.id, "Concluída", "Quantidade da OP entregue ao estoque", filial_id=filial.id,
               usuario_id=usuario_id)
    param = parametros(db, filial.coligada_id)
    lanc = contabilizar(db, filial_id=filial.id, data=date.today(), origem="PRD_ENTRADA", origem_id=ent.id,
                        historico=f"Entrada de produto acabado {ent.numero} — OP {op.numero}",
                        debitos=[(param.conta_acabados_id, ent.valor)], creditos=[(param.conta_processo_id, ent.valor)])
    evento(db, "ENTRADA", ent.id, "Registrada", f"{fmt(ent.quantidade)} de {produto.codigo}"
           + (f" lote {numero_lote}" if numero_lote else "") + f" a {custo}" + ("; contabilizada" if lanc else ""),
           filial_id=filial.id, usuario_id=usuario_id)
    db.flush()
    return ent


def estornar_entrada(db: Session, ent: EntradaProducao, motivo: str, usuario_id: int) -> EntradaProducao:
    if ent.status != "ATIVA":
        raise RegraNegocio("Entrada já estornada")
    op = db.get(OrdemProducao, ent.ordem_id)
    if op.status in (OP_ENCERRADA, OP_CANCELADA):
        raise RegraNegocio(f"Ordem {op.status.lower()}: reabra a ordem antes de estornar")
    produto = db.get(Produto, ent.produto_id)
    estoque.baixar(db, produto=produto, local_id=ent.local_id, data=date.today(), quantidade=ent.quantidade,
                   historico=f"Estorno da entrada da produção {ent.numero} — OP {op.numero}",
                   custo_unitario=ent.custo_unitario, estorno=True, lote_id=ent.lote_id,
                   documento=("PRD_ENTRADA_ESTORNO", ent.id, None, f"Estorno OP {op.numero}"))
    op.quantidade_produzida = max(ZERO, op.quantidade_produzida - ent.quantidade)
    if op.status == OP_CONCLUIDA:
        op.status = OP_EM_PROCESSO
    estornar_contabil(db, "PRD_ENTRADA", ent.id)
    ent.status, ent.motivo_estorno = "ESTORNADA", motivo
    evento(db, "ENTRADA", ent.id, "Estornada", motivo, filial_id=ent.filial_id, usuario_id=usuario_id)
    db.flush()
    return ent
