"""Saldos e custo médio ponderado móvel.

`entrada`, `saida`, `quantidade_disponivel`, `custo_medio`, `validar_local` e `estornar_movimento` são a interface
dos outros módulos (movimentos, compras, portal, importação) e mantêm as assinaturas. Sobre elas o WMS acrescenta:

- `quantidade_disponivel` = físico − reservado (reservas do estoque e reservas comerciais vigentes, V10 AUT-025) −
  bloqueado (lote em quarentena/bloqueado/vencido ou endereço bloqueado);
- `saida` recusa consumir saldo reservado por outro documento ("Estoque reservado") e consome a reserva do próprio
  pedido; baixa as posições na ordem expedição → FEFO → não endereçado;
- o estorno de uma saída devolve as posições (lote/endereço) consumidas.
"""
from datetime import date
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Produto
from app.modules.estoque import nucleo
from app.modules.estoque.models import Kardex, LocalEstoque, SaldoEstoque


def _saldo(db: Session, produto_id: int, local_id: int) -> SaldoEstoque:
    saldo = db.scalar(select(SaldoEstoque).where(
        SaldoEstoque.produto_id == produto_id, SaldoEstoque.local_id == local_id).with_for_update(of=SaldoEstoque))
    if saldo is None:
        saldo = SaldoEstoque(produto_id=produto_id, local_id=local_id, quantidade=ZERO, custo_medio=ZERO)
        db.add(saldo)
        db.flush()
    return saldo


def quantidade_fisica(db: Session, produto_id: int, local_id: int) -> Decimal:
    return db.scalar(select(SaldoEstoque.quantidade).where(
        SaldoEstoque.produto_id == produto_id, SaldoEstoque.local_id == local_id)) or ZERO


def travar_saldo(db: Session, produto_id: int, local_id: int) -> None:
    """Trava a linha de saldo do produto no local até o fim da transação (SELECT ... FOR UPDATE).

    Quem reserva (reserva comercial e reserva do estoque) e quem baixa (`baixar` via `_saldo`) travam a mesma
    linha: duas reservas simultâneas do último saldo ficam em fila e a segunda já enxerga a primeira."""
    db.execute(select(SaldoEstoque.id).where(
        SaldoEstoque.produto_id == produto_id, SaldoEstoque.local_id == local_id).with_for_update())


def quantidade_disponivel(db: Session, produto_id: int, local_id: int, *, comercial: bool = True,
                          movimentos: set[int] | None = None, clientes: set[int] | None = None) -> Decimal:
    """Saldo que pode ser consumido: físico menos reservas ativas (do estoque e, com `comercial`, as reservas
    comerciais vigentes) e quantidades bloqueadas. `movimentos`/`clientes` excluem as reservas comerciais do
    próprio pedido/cliente (o próprio documento pode usar o que foi reservado para ele)."""
    fisico = quantidade_fisica(db, produto_id, local_id)
    if fisico <= 0:
        return fisico
    retido = nucleo.quantidade_reservada(db, produto_id, local_id) + nucleo.quantidade_bloqueada(
        db, produto_id, local_id)
    if comercial:
        retido += nucleo.quantidade_reservada_comercial(db, produto_id, local_id, movimentos=movimentos,
                                                        clientes=clientes)
    return fisico - min(fisico, retido)


def disponivel_a_prometer(db: Session, produto_id: int, local_id: int, data: date | None = None) -> dict:
    """ATP do produto no local até `data`: disponível hoje + transferências em trânsito para o local + saldo
    pendente das ordens de compra abertas com entrega prevista até a data (sem previsão não entra).

    Interface do comercial (orçamento e reserva comercial); só lê, não reserva.
    """
    from app.modules.compras.models import OC_ABERTAS, OrdemCompra
    from app.modules.compras.models_p2p import OrdemCompraItem
    from app.modules.estoque.models_wms import Transferencia, TransferenciaItem

    data = data or date.today()
    fisico = quantidade_fisica(db, produto_id, local_id)
    reservado = nucleo.quantidade_reservada(db, produto_id, local_id)
    bloqueado = nucleo.quantidade_bloqueada(db, produto_id, local_id)
    disponivel = quantidade_disponivel(db, produto_id, local_id)
    transito = db.scalar(select(func.coalesce(func.sum(TransferenciaItem.quantidade), 0)).join(
        Transferencia, Transferencia.id == TransferenciaItem.transferencia_id).where(
        TransferenciaItem.produto_id == produto_id, Transferencia.local_destino_id == local_id,
        Transferencia.status == "EM_TRANSITO")) or ZERO
    compras = ZERO
    for item, oc in db.execute(select(OrdemCompraItem, OrdemCompra).join(
            OrdemCompra, OrdemCompra.id == OrdemCompraItem.ordem_id).where(
            OrdemCompraItem.produto_id == produto_id, OrdemCompra.local_id == local_id,
            OrdemCompra.status.in_(OC_ABERTAS))):
        previsao = item.data_prevista or oc.data_prometida
        if previsao is not None and previsao <= data:
            compras += item.saldo_pendente
    return {"produto_id": produto_id, "local_id": local_id, "data": data, "fisico": fisico,
            "reservado": reservado, "bloqueado": bloqueado, "disponivel": disponivel,
            "reservado_comercial": nucleo.quantidade_reservada_comercial(db, produto_id, local_id),
            "em_transito": Decimal(transito), "compras_previstas": compras,
            "atp": disponivel + Decimal(transito) + compras}


def custo_medio(db: Session, produto_id: int, local_id: int) -> Decimal:
    return db.scalar(select(SaldoEstoque.custo_medio).where(
        SaldoEstoque.produto_id == produto_id, SaldoEstoque.local_id == local_id)) or ZERO


def validar_local(db: Session, local_id: int, filial_id: int) -> LocalEstoque:
    local = db.get(LocalEstoque, local_id)
    if local is None or not local.ativo:
        raise RegraNegocio("Local de estoque não encontrado ou inativo")
    if local.filial_id != filial_id:
        raise RegraNegocio("Local de estoque pertence a outra filial")
    return local


# claude-2 — módulos em uso por filial: com o estoque desligado, entrada/baixa não gravam nada e devolvem um registro
# só em memória (não vai ao banco), com o custo informado ou o do cadastro do produto, para quem chama seguir igual.
def _estoque_em_uso(db: Session, local_id: int | None) -> bool:
    from app.modules.modulos_empresa import service as modulos
    return modulos.estoque_ativo_no_local(db, local_id)


def _sem_estoque(produto: Produto, local_id, data, tipo: str, quantidade, custo_unitario, movimento_id, item_id,
                 historico: str) -> Kardex:
    custo = q(custo_unitario if custo_unitario is not None else (produto.custo or ZERO), 4)
    return Kardex(produto_id=produto.id, local_id=local_id, data=data, tipo=tipo, quantidade=quantidade,
                  custo_unitario=custo, valor=q(quantidade * custo), saldo_quantidade=ZERO, custo_medio=custo,
                  movimento_id=movimento_id, movimento_item_id=item_id, estorno=False, historico=(historico or "")[:200])
# claude-2 — fim


def entrada(db: Session, *, produto: Produto, local_id: int, data: date, quantidade: Decimal, custo_unitario: Decimal,
            historico: str, movimento_id: int | None = None, item_id: int | None = None,
            estorno: bool = False) -> Kardex:
    if not _estoque_em_uso(db, local_id):  # claude-2 — estoque desligado na filial: nada entra no saldo
        return _sem_estoque(produto, local_id, data, "E", quantidade, custo_unitario, movimento_id, item_id, historico)
    if not produto.controla_estoque:
        raise RegraNegocio(f"Produto {produto.codigo} não controla estoque")
    if quantidade <= 0:
        raise RegraNegocio("Quantidade de entrada deve ser positiva")
    saldo = _saldo(db, produto.id, local_id)
    nova_qtd = saldo.quantidade + quantidade
    if saldo.quantidade <= 0 or nova_qtd <= 0:
        # saldo anterior zerado/negativo: o custo médio passa a ser o da entrada
        saldo.custo_medio = q(custo_unitario, 4)
    else:
        saldo.custo_medio = q((saldo.quantidade * saldo.custo_medio + quantidade * custo_unitario) / nova_qtd, 4)
    saldo.quantidade = nova_qtd
    k = Kardex(produto_id=produto.id, local_id=local_id, data=data, tipo="E", quantidade=quantidade,
               custo_unitario=q(custo_unitario, 4), valor=q(quantidade * custo_unitario), saldo_quantidade=nova_qtd,
               custo_medio=saldo.custo_medio, movimento_id=movimento_id, movimento_item_id=item_id, estorno=estorno,
               historico=historico[:200])
    db.add(k)
    if estorno and movimento_id is not None:
        # estorno de saída de um movimento: o saldo volta para os mesmos lotes/endereços
        nucleo.restaurar(db, "MOVIMENTO", movimento_id, item_id, local_id)
    return k


def _movimentos_do_documento(db: Session, movimento_id: int | None) -> set[int]:
    """O documento e o pedido que o originou (a nota faturada consome a reserva do pedido)."""
    if movimento_id is None:
        return set()
    from app.modules.movimentos.models import Movimento
    mov = db.get(Movimento, movimento_id)
    ids = {movimento_id}
    if mov is not None and mov.movimento_origem_id:
        ids.add(mov.movimento_origem_id)
    return ids


def _clientes_do_documento(db: Session, movimentos: set[int]) -> set[int]:
    """Parceiros do documento e do pedido de origem (donos das reservas comerciais que o documento pode usar)."""
    if not movimentos:
        return set()
    from app.modules.movimentos.models import Movimento
    return {p for p in db.scalars(select(Movimento.parceiro_id).where(Movimento.id.in_(movimentos))) if p}


def baixar(db: Session, *, produto: Produto, local_id: int, data: date, quantidade: Decimal, historico: str,
           permite_negativo: bool = False, movimento_id: int | None = None, item_id: int | None = None,
           custo_unitario: Decimal | None = None, estorno: bool = False, reservas: set[int] | None = None,
           ignorar_reservas: bool = False, lote_id: int | None = None, endereco_id: int | None = None,
           documento: tuple | None = None, parceiro_id: int | None = None, forcar: bool = False,
           exata: bool = False) -> Kardex:
    """Saída completa: saldo físico, reservas de terceiros, bloqueios, posições (FEFO) e consumo da reserva própria.

    `forcar` (ajuste de inventário aprovado): só exige o saldo físico e pode baixar posição bloqueada.
    `exata`: baixa só da posição informada; sem lote e sem endereço, baixa do saldo não endereçado.
    """
    if not _estoque_em_uso(db, local_id):  # claude-2 — estoque desligado na filial: nada sai do saldo, nada trava
        return _sem_estoque(produto, local_id, data, "S", quantidade, custo_unitario, movimento_id, item_id, historico)
    if not produto.controla_estoque:
        raise RegraNegocio(f"Produto {produto.codigo} não controla estoque")
    if quantidade <= 0:
        raise RegraNegocio("Quantidade de saída deve ser positiva")
    saldo = _saldo(db, produto.id, local_id)
    if not permite_negativo and saldo.quantidade < quantidade:
        raise RegraNegocio(f"Estoque insuficiente de {produto.codigo} - {produto.descricao}: "
                           f"disponível {q(saldo.quantidade, 4).normalize():f}, solicitado {q(quantidade, 4).normalize():f}")
    movimentos = _movimentos_do_documento(db, movimento_id)
    if lote_id is not None and not (estorno or forcar):
        from app.modules.estoque.models_wms import Lote
        motivo = nucleo.lote_bloqueado(db.get(Lote, lote_id))
        if motivo:
            raise RegraNegocio(f"Saída recusada: {motivo}")
    if not permite_negativo and not estorno and not forcar:
        reservado = ZERO if ignorar_reservas else nucleo.quantidade_reservada(
            db, produto.id, local_id, movimentos=movimentos, reservas=reservas)
        if not ignorar_reservas:  # V10 AUT-025: a reserva comercial de outro cliente também segura o saldo
            reservado += nucleo.quantidade_reservada_comercial(
                db, produto.id, local_id, movimentos=movimentos, clientes=_clientes_do_documento(db, movimentos))
        bloqueado = nucleo.quantidade_bloqueada(db, produto.id, local_id)
        livre = saldo.quantidade - reservado - bloqueado
        if livre < quantidade:
            raise RegraNegocio(
                f"Estoque reservado ou bloqueado de {produto.codigo} - {produto.descricao}: livre "
                f"{q(max(livre, ZERO), 4).normalize()} (físico {q(saldo.quantidade, 4).normalize()}, reservado "
                f"{q(reservado, 4).normalize()}, bloqueado {q(bloqueado, 4).normalize()}), solicitado "
                f"{q(quantidade, 4).normalize()}")
    fisico_antes = saldo.quantidade
    custo = saldo.custo_medio if custo_unitario is None else custo_unitario
    nova_qtd = saldo.quantidade - quantidade
    if custo_unitario is not None and nova_qtd > 0:
        # estorno de entrada: retira o valor exato que entrou
        saldo.custo_medio = q(max(ZERO, saldo.quantidade * saldo.custo_medio - quantidade * custo_unitario) / nova_qtd, 4)
    saldo.quantidade = nova_qtd
    k = Kardex(produto_id=produto.id, local_id=local_id, data=data, tipo="S", quantidade=quantidade,
               custo_unitario=q(custo, 4), valor=q(quantidade * custo), saldo_quantidade=nova_qtd,
               custo_medio=saldo.custo_medio, movimento_id=movimento_id, movimento_item_id=item_id, estorno=estorno,
               historico=historico[:200])
    db.add(k)
    if documento is None:
        tipo_doc = "ESTORNO_MOV" if estorno else "MOVIMENTO"
        documento = (tipo_doc, movimento_id, item_id, historico) if movimento_id else ("SAIDA", None, None, historico)
    if not (exata and lote_id is None and endereco_id is None):
        nucleo.consumir(db, produto.id, local_id, quantidade, documento=documento, lote_id=lote_id,
                        endereco_id=endereco_id, incluir_bloqueadas=estorno or permite_negativo or forcar,
                        parceiro_id=parceiro_id, fisico_antes=fisico_antes)
    if not estorno:
        nucleo.consumir_reservas(db, produto.id, local_id, quantidade, movimentos=movimentos, reservas=reservas)
    return k


def saida(db: Session, *, produto: Produto, local_id: int, data: date, quantidade: Decimal, historico: str,
          permite_negativo: bool = False, movimento_id: int | None = None, item_id: int | None = None,
          custo_unitario: Decimal | None = None, estorno: bool = False) -> Kardex:
    """Baixa pelo custo médio vigente (ou pelo custo informado, nos estornos de entrada)."""
    return baixar(db, produto=produto, local_id=local_id, data=data, quantidade=quantidade, historico=historico,
                  permite_negativo=permite_negativo, movimento_id=movimento_id, item_id=item_id,
                  custo_unitario=custo_unitario, estorno=estorno)


def em_transito(db: Session, filiais: list[int]) -> list[dict]:
    """Transferências entre filiais em trânsito e expedições despachadas ainda não entregues (para a logística)."""
    from app.modules.estoque.models_wms import Expedicao, Transferencia
    saida = []
    for t in db.scalars(select(Transferencia).where(Transferencia.status == "EM_TRANSITO", or_(
            Transferencia.filial_origem_id.in_(filiais), Transferencia.filial_destino_id.in_(filiais)))):
        saida.append({"origem": "TRANSFERENCIA", "id": t.id, "numero": t.numero, "filial_id": t.filial_origem_id,
                      "destino": f"filial {t.filial_destino_id}", "rota_id": t.rota_id,
                      "transportadora_id": t.transportadora_id, "saida": t.data_envio, "previsao": t.previsao_chegada,
                      "valor": t.valor_transito})
    for e in db.scalars(select(Expedicao).where(Expedicao.status == "EXPEDIDA", Expedicao.filial_id.in_(filiais))):
        saida.append({"origem": "EXPEDICAO", "id": e.id, "numero": e.numero, "filial_id": e.filial_id,
                      "destino": e.romaneio or "", "rota_id": e.rota_id, "transportadora_id": e.transportadora_id,
                      "saida": e.expedida_em.date() if e.expedida_em else None, "previsao": e.previsao_entrega,
                      "valor": None})
    return saida


def reavaliar(db: Session, *, produto_id: int, local_id: int, data: date, custo_novo: Decimal,
              historico: str) -> tuple[Decimal, Decimal, Decimal]:
    """Troca o custo médio do saldo e registra a linha R no kardex. Devolve (quantidade, custo anterior, diferença)."""
    saldo = _saldo(db, produto_id, local_id)
    if saldo.quantidade <= 0:
        raise RegraNegocio("Sem saldo no local para reavaliar")
    anterior = saldo.custo_medio
    diferenca = q(saldo.quantidade * (q(custo_novo, 4) - anterior))
    saldo.custo_medio = q(custo_novo, 4)
    db.add(Kardex(produto_id=produto_id, local_id=local_id, data=data, tipo="R", quantidade=ZERO,
                  custo_unitario=q(custo_novo, 4), valor=diferenca, saldo_quantidade=saldo.quantidade,
                  custo_medio=saldo.custo_medio, historico=historico[:200]))
    return saldo.quantidade, anterior, diferenca


def estornar_movimento(db: Session, movimento_id: int, data: date, historico: str) -> None:
    """Desfaz no estoque tudo o que um movimento fez (ordem inversa)."""
    registros = list(db.scalars(select(Kardex).where(Kardex.movimento_id == movimento_id, Kardex.estorno.is_(False))
                                .order_by(Kardex.id.desc())))
    for k in registros:
        produto = db.get(Produto, k.produto_id)
        if k.tipo == "E":
            saida(db, produto=produto, local_id=k.local_id, data=data, quantidade=k.quantidade,
                  custo_unitario=k.custo_unitario, permite_negativo=False, historico=historico,
                  movimento_id=movimento_id, item_id=k.movimento_item_id, estorno=True)
        else:
            entrada(db, produto=produto, local_id=k.local_id, data=data, quantidade=k.quantidade,
                    custo_unitario=k.custo_unitario, historico=historico, movimento_id=movimento_id,
                    item_id=k.movimento_item_id, estorno=True)
        k.estorno = True
