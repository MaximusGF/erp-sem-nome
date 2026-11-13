"""Núcleo do WMS: posições (endereço × lote), bloqueios, reservas efetivas e rastreio.

Não depende de `service.py` (que o usa em `entrada`/`saida`). Funções sem commit.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.estoque.models_wms import (
    Endereco, EventoEstoque, Lote, ParametroEstoque, Posicao, ProdutoWms, Rastreio, Reserva, ReservaItem,
)

ATIVA = "ATIVA"
LOTE_LIBERADO = "LIBERADO"


def evento(db: Session, documento_tipo: str, documento_id: int, acao: str, descricao: str,
           filial_id: int | None = None, usuario_id: int | None = None) -> None:
    db.add(EventoEstoque(documento_tipo=documento_tipo, documento_id=documento_id, filial_id=filial_id,
                         acao=acao[:40], descricao=descricao[:500],
                         usuario_id=usuario_id or db.info.get("usuario_id"), data_hora=datetime.now()))


def _parametros_padrao(coligada_id: int) -> ParametroEstoque:
    return ParametroEstoque(coligada_id=coligada_id, tolerancia_inventario=Decimal(2), dias_alerta_validade=30,
                            dias_reserva_padrao=7)


def parametros(db: Session, coligada_id: int) -> ParametroEstoque:
    p = db.get(ParametroEstoque, coligada_id)
    if p is None:
        # na primeira consulta duas requisições ao mesmo tempo podem criar o padrão: quem perder relê o que a outra gravou
        try:
            with db.begin_nested():
                p = _parametros_padrao(coligada_id)
                db.add(p)
                db.flush()
        except IntegrityError:
            # se a releitura ainda não enxergar a linha da outra transação, os valores são os mesmos padrões
            p = db.get(ParametroEstoque, coligada_id, populate_existing=True) or _parametros_padrao(coligada_id)
    return p


def controles(db: Session, produto_id: int) -> ProdutoWms:
    c = db.get(ProdutoWms, produto_id)
    return c if c is not None else ProdutoWms(produto_id=produto_id, controla_lote=False, controla_validade=False,
                                              controla_serie=False, exige_inspecao=False,
                                              volume_unitario=ZERO, dias_garantia=0)


# ---- bloqueios ------------------------------------------------------------------------

def lote_bloqueado(lote: Lote | None, hoje: date | None = None) -> str | None:
    """Motivo do bloqueio do lote (quarentena, bloqueio, rejeição ou validade vencida) ou None."""
    if lote is None:
        return None
    if lote.status != LOTE_LIBERADO:
        return f"lote {lote.numero} {lote.status.lower()}"
    if lote.data_validade and lote.data_validade < (hoje or date.today()):
        return f"lote {lote.numero} vencido em {lote.data_validade:%d/%m/%Y}"
    return None


def _bloqueada(db: Session, p: Posicao, hoje: date | None = None) -> bool:
    if p.lote_id and lote_bloqueado(db.get(Lote, p.lote_id), hoje):
        return True
    if p.endereco_id:
        e = db.get(Endereco, p.endereco_id)
        # v5 06-03: endereço bloqueado ou de quarentena não entra no disponível
        return bool(e and (e.bloqueado or e.tipo == "QUARENTENA"))
    return False


def posicoes(db: Session, produto_id: int, local_id: int) -> list[Posicao]:
    return list(db.scalars(select(Posicao).where(Posicao.produto_id == produto_id, Posicao.local_id == local_id,
                                                 Posicao.quantidade > 0).order_by(Posicao.id)))


def quantidade_bloqueada(db: Session, produto_id: int, local_id: int, hoje: date | None = None) -> Decimal:
    from app.modules.estoque.retorno import quantidade_retida  # v5 07-08: devolução aguardando inspeção
    return sum((p.quantidade for p in posicoes(db, produto_id, local_id) if _bloqueada(db, p, hoje)), ZERO) +         quantidade_retida(db, produto_id, local_id)


def quantidade_enderecada(db: Session, produto_id: int, local_id: int) -> Decimal:
    return sum((p.quantidade for p in posicoes(db, produto_id, local_id)), ZERO)


# ---- reservas -------------------------------------------------------------------------

def _expirada(reserva: Reserva, item: ReservaItem, hoje: date) -> bool:
    limite = item.data_expiracao or reserva.data_expiracao
    return bool(reserva.liberacao_automatica and limite and limite < hoje)


def itens_reservados(db: Session, produto_id: int, local_id: int, hoje: date | None = None
                     ) -> list[tuple[Reserva, ReservaItem]]:
    """Itens de reserva que bloqueiam o saldo agora (ativos e não vencidos com liberação automática)."""
    hoje = hoje or date.today()
    linhas = db.execute(select(Reserva, ReservaItem).join(ReservaItem, ReservaItem.reserva_id == Reserva.id).where(
        Reserva.local_id == local_id, Reserva.status == ATIVA, ReservaItem.produto_id == produto_id,
        ReservaItem.status == ATIVA)).all()
    return [(r, i) for r, i in linhas if not _expirada(r, i, hoje) and i.saldo > 0]


def quantidade_reservada(db: Session, produto_id: int, local_id: int, *, movimentos: set[int] | None = None,
                         reservas: set[int] | None = None, hoje: date | None = None) -> Decimal:
    """Reservado por terceiros: exclui as reservas do próprio documento (pedido ou reserva informada)."""
    movimentos, reservas = movimentos or set(), reservas or set()
    return sum((i.saldo for r, i in itens_reservados(db, produto_id, local_id, hoje)
                if r.id not in reservas and (r.movimento_id is None or r.movimento_id not in movimentos)), ZERO)


def quantidade_reservada_comercial(db: Session, produto_id: int, local_id: int, *, movimentos: set[int] | None = None,
                                   clientes: set[int] | None = None, hoje: date | None = None) -> Decimal:
    """Reserva comercial vigente (crm_reservas ATIVA e não vencida) que segura o saldo do local (V10 AUT-025).

    Não conta as reservas do próprio documento: as de origem PEDIDO cujo pedido está em `movimentos` e as do
    cliente do documento (`clientes`) — a nota do cliente consome o que foi reservado para ele."""
    from app.modules.comercial.models import Reserva as ReservaComercial
    hoje = hoje or date.today()
    movimentos, clientes = movimentos or set(), clientes or set()
    linhas = db.execute(select(ReservaComercial.quantidade, ReservaComercial.origem, ReservaComercial.origem_id,
                               ReservaComercial.cliente_id).where(
        ReservaComercial.produto_id == produto_id, ReservaComercial.local_id == local_id,
        ReservaComercial.estado == "ATIVA", ReservaComercial.validade >= hoje)).all()
    return sum((qtd for qtd, origem, origem_id, cliente_id in linhas
                if not (origem == "PEDIDO" and origem_id in movimentos) and cliente_id not in clientes), ZERO)


def consumir_reservas(db: Session, produto_id: int, local_id: int, quantidade: Decimal, *,
                      movimentos: set[int] | None = None, reservas: set[int] | None = None) -> None:
    """A saída do próprio documento consome a reserva dele (total ou parcial)."""
    movimentos, reservas = movimentos or set(), reservas or set()
    if not movimentos and not reservas:
        return
    restante = quantidade
    for r, i in itens_reservados(db, produto_id, local_id):
        if restante <= 0:
            break
        if r.id not in reservas and (r.movimento_id is None or r.movimento_id not in movimentos):
            continue
        usar = min(restante, i.saldo)
        i.quantidade_consumida = (i.quantidade_consumida or ZERO) + usar
        restante -= usar
        if i.saldo <= 0:
            i.status = "CONSUMIDA"
        if all(x.status != ATIVA for x in r.itens):
            r.status, r.encerrada_em = "ATENDIDA", datetime.now()
            evento(db, "RESERVA", r.id, "Atendida", f"Reserva {r.numero} consumida pela saída do documento",
                   filial_id=r.filial_id)


def expirar_reservas(db: Session, hoje: date | None = None) -> int:
    """Rotina: libera os itens vencidos das reservas com liberação automática."""
    hoje = hoje or date.today()
    total = 0
    for r in db.scalars(select(Reserva).where(Reserva.status == ATIVA, Reserva.liberacao_automatica.is_(True))):
        vencidos = [i for i in r.itens if i.status == ATIVA and _expirada(r, i, hoje)]
        for i in vencidos:
            i.status = "EXPIRADA"
            total += 1
        if vencidos and all(i.status != ATIVA for i in r.itens):
            r.status, r.encerrada_em = "EXPIRADA", datetime.now()
            evento(db, "RESERVA", r.id, "Expirada", f"Reserva {r.numero} liberada pela expiração",
                   filial_id=r.filial_id)
    db.flush()
    return total


# ---- posições e rastreio --------------------------------------------------------------

def _rastrear(db: Session, p: Posicao, sentido: str, quantidade: Decimal, documento: tuple, parceiro_id=None,
              serie_id=None) -> Rastreio:
    tipo, doc_id, item, ref = (tuple(documento) + (None, None, None, None))[:4]
    r = Rastreio(data=datetime.now(), produto_id=p.produto_id, local_id=p.local_id, endereco_id=p.endereco_id,
                 lote_id=p.lote_id, serie_id=serie_id, sentido=sentido, quantidade=q(quantidade, 4),
                 documento_tipo=tipo, documento_id=doc_id, documento_item=item,
                 documento_ref=(ref or "")[:80] or None, parceiro_id=parceiro_id)
    db.add(r)
    return r


def obter_posicao(db: Session, produto_id: int, local_id: int, endereco_id: int | None,
                  lote_id: int | None) -> Posicao:
    st = select(Posicao).where(Posicao.produto_id == produto_id, Posicao.local_id == local_id)
    st = st.where(Posicao.endereco_id.is_(None) if endereco_id is None else Posicao.endereco_id == endereco_id)
    st = st.where(Posicao.lote_id.is_(None) if lote_id is None else Posicao.lote_id == lote_id)
    p = db.scalar(st.limit(1))
    if p is None:
        p = Posicao(produto_id=produto_id, local_id=local_id, endereco_id=endereco_id, lote_id=lote_id,
                    quantidade=ZERO)
        db.add(p)
        db.flush()
    return p


def adicionar(db: Session, produto_id: int, local_id: int, quantidade: Decimal, *, endereco_id: int | None,
              lote_id: int | None, documento: tuple, parceiro_id: int | None = None) -> Posicao:
    """Endereça quantidade que já está no saldo físico do local (sem tocar no kardex)."""
    if quantidade <= 0:
        raise RegraNegocio("Quantidade a endereçar deve ser positiva")
    p = obter_posicao(db, produto_id, local_id, endereco_id, lote_id)
    p.quantidade = (p.quantidade or ZERO) + quantidade
    _rastrear(db, p, "E", quantidade, documento, parceiro_id)
    db.flush()
    return p


def _ordem_fefo(db: Session, p: Posicao):
    e = db.get(Endereco, p.endereco_id) if p.endereco_id else None
    lote = db.get(Lote, p.lote_id) if p.lote_id else None
    return (0 if e is not None and e.tipo == "EXPEDICAO" else 1,
            lote.data_validade if lote and lote.data_validade else date.max, p.id)


def _mesmo_tom(db: Session, produto_id: int, livres: list, quantidade: Decimal) -> list:
    """Produto que rastreia tonalidade: a separação sai de um único tom/calibre (o primeiro na ordem FEFO que atende);
    lote sem tom informado não é vendido."""
    from app.modules.cadastros.complementos_one import ComplementoProduto
    comp = db.scalar(select(ComplementoProduto).where(ComplementoProduto.produto_id == produto_id))
    if comp is None or not comp.rastreia_lote_tonalidade:
        return livres
    grupos: dict[tuple, list] = {}
    for p in livres:
        lote = db.get(Lote, p.lote_id) if p.lote_id else None
        if lote is None or not lote.tonalidade or not lote.calibre:
            continue
        grupos.setdefault((lote.tonalidade, lote.calibre), []).append(p)
    if not grupos:
        return []
    for g in grupos.values():
        if sum((p.quantidade for p in g), ZERO) >= quantidade:
            return g
    return max(grupos.values(), key=lambda g: sum((p.quantidade for p in g), ZERO))


def sugerir_fefo(db: Session, produto_id: int, local_id: int, quantidade: Decimal,
                 hoje: date | None = None) -> list[tuple[Posicao, Decimal]]:
    """Sugestão FEFO (primeiro que vence, primeiro que sai) entre as posições liberadas fora da expedição."""
    livres = [p for p in posicoes(db, produto_id, local_id) if not _bloqueada(db, p, hoje)
              and not (p.endereco_id and db.get(Endereco, p.endereco_id).tipo == "EXPEDICAO")]
    livres.sort(key=lambda p: _ordem_fefo(db, p)[1:])
    livres = _mesmo_tom(db, produto_id, livres, quantidade)  # V10 EST-05: um só tom/calibre por pedido
    plano, restante = [], quantidade
    for p in livres:
        if restante <= 0:
            break
        usar = min(restante, p.quantidade)
        plano.append((p, usar))
        restante -= usar
    return plano


def consumir(db: Session, produto_id: int, local_id: int, quantidade: Decimal, *, documento: tuple,
             lote_id: int | None = None, endereco_id: int | None = None, incluir_bloqueadas: bool = False,
             parceiro_id: int | None = None, fisico_antes: Decimal | None = None) -> list[tuple[Posicao, Decimal]]:
    """Baixa das posições na ordem expedição → FEFO → não endereçado. Com lote/endereço informado, só deles."""
    todas = posicoes(db, produto_id, local_id)
    if lote_id is not None or endereco_id is not None:
        candidatas = [p for p in todas if (lote_id is None or p.lote_id == lote_id)
                      and (endereco_id is None or p.endereco_id == endereco_id)]
        if sum((p.quantidade for p in candidatas), ZERO) < quantidade:
            raise RegraNegocio("Quantidade insuficiente no lote/endereço informado")
    else:
        # o não endereçado (saldo físico fora das posições) é usado por último
        candidatas = [p for p in todas if incluir_bloqueadas or not _bloqueada(db, p)]
    candidatas.sort(key=lambda p: (_bloqueada(db, p),) + _ordem_fefo(db, p))
    usado, restante = [], quantidade
    nao_enderecado = (fisico_antes - sum((p.quantidade for p in todas), ZERO)) if fisico_antes is not None else None
    for p in candidatas:
        if restante <= 0:
            break
        usar = min(restante, p.quantidade)
        p.quantidade -= usar
        restante -= usar
        usado.append((p, usar))
        _rastrear(db, p, "S", usar, documento, parceiro_id)
    if restante > 0 and nao_enderecado is not None and restante > max(nao_enderecado, ZERO) \
            and not incluir_bloqueadas and lote_id is None and endereco_id is None:
        raise RegraNegocio("Saldo liberado insuficiente: parte do estoque está em lote bloqueado, vencido ou em "
                           "quarentena")
    db.flush()
    return usado


def mover(db: Session, p: Posicao, quantidade: Decimal, endereco_destino_id: int | None, documento: tuple) -> Posicao:
    """Transferência interna de endereço (o saldo do local não muda)."""
    if quantidade <= 0 or quantidade > p.quantidade:
        raise RegraNegocio("Quantidade a movimentar inválida para a posição")
    p.quantidade -= quantidade
    _rastrear(db, p, "S", quantidade, documento)
    destino = obter_posicao(db, p.produto_id, p.local_id, endereco_destino_id, p.lote_id)
    destino.quantidade = (destino.quantidade or ZERO) + quantidade
    _rastrear(db, destino, "E", quantidade, documento)
    db.flush()
    return destino


def restaurar(db: Session, documento_tipo: str, documento_id: int, documento_item: int | None = None,
              local_id: int | None = None) -> None:
    """Estorno: devolve às posições de origem o que a saída do documento consumiu."""
    st = select(Rastreio).where(Rastreio.documento_tipo == documento_tipo, Rastreio.documento_id == documento_id,
                                Rastreio.sentido == "S", Rastreio.estornado.is_(False))
    if documento_item is not None:
        st = st.where(Rastreio.documento_item == documento_item)
    if local_id is not None:
        st = st.where(Rastreio.local_id == local_id)
    for r in db.scalars(st):
        p = obter_posicao(db, r.produto_id, r.local_id, r.endereco_id, r.lote_id)
        p.quantidade = (p.quantidade or ZERO) + r.quantidade
        r.estornado = True
        db.add(Rastreio(data=datetime.now(), produto_id=r.produto_id, local_id=r.local_id, endereco_id=r.endereco_id,
                        lote_id=r.lote_id, sentido="E", quantidade=r.quantidade, documento_tipo=documento_tipo,
                        documento_id=documento_id, documento_item=documento_item,
                        documento_ref=f"Estorno {r.documento_ref or ''}"[:80], estornado=True))
    db.flush()


def ocupacao(db: Session, endereco: Endereco) -> dict:
    """Peso e volume ocupados no endereço (peso bruto do produto e volume unitário do WMS)."""
    from app.modules.cadastros.models import Produto
    peso = volume = ZERO
    for p in db.scalars(select(Posicao).where(Posicao.endereco_id == endereco.id, Posicao.quantidade > 0)):
        produto = db.get(Produto, p.produto_id)
        peso += p.quantidade * (produto.peso_bruto or ZERO)
        volume += p.quantidade * (controles(db, p.produto_id).volume_unitario or ZERO)
    return {"peso": q(peso, 4), "volume": q(volume, 6)}


def validar_capacidade(db: Session, endereco: Endereco, produto_id: int, quantidade: Decimal) -> None:
    from app.modules.cadastros.models import Produto
    if not endereco.ativo:
        raise RegraNegocio(f"Endereço {endereco.codigo} inativo")
    if endereco.bloqueado:
        raise RegraNegocio(f"Endereço {endereco.codigo} bloqueado: {endereco.motivo_bloqueio or 'sem motivo'}")
    classes = {c.strip().upper() for c in (endereco.classes_permitidas or "").split(",") if c.strip()}
    if classes:  # V10 AUT-022: compatibilidade de classe de armazenagem
        classe = (controles(db, produto_id).classe_armazenagem or "").upper()
        if classe not in classes:
            raise RegraNegocio(f"Endereço {endereco.codigo} só aceita classe {', '.join(sorted(classes))}; "
                               f"o produto é {classe or 'sem classe de armazenagem'}")
    if endereco.estrategia_putaway == "FIXO" and endereco.produto_fixo_id not in (None, produto_id):
        raise RegraNegocio(f"Endereço {endereco.codigo} é fixo de outro produto")
    if endereco.estrategia_putaway == "MESMO_PRODUTO" and db.scalar(select(Posicao.id).where(
            Posicao.endereco_id == endereco.id, Posicao.quantidade > 0, Posicao.produto_id != produto_id).limit(1)):
        raise RegraNegocio(f"Endereço {endereco.codigo} aceita um só produto e já tem outro armazenado")
    ocup = ocupacao(db, endereco)
    produto = db.get(Produto, produto_id)
    peso = quantidade * (produto.peso_bruto or ZERO)
    volume = quantidade * (controles(db, produto_id).volume_unitario or ZERO)
    if endereco.capacidade_peso and ocup["peso"] + peso > endereco.capacidade_peso:
        raise RegraNegocio(f"Endereço {endereco.codigo}: capacidade de peso excedida "
                           f"({q(ocup['peso'] + peso, 2)} kg de {q(endereco.capacidade_peso, 2)} kg)")
    if endereco.capacidade_volume and ocup["volume"] + volume > endereco.capacidade_volume:
        raise RegraNegocio(f"Endereço {endereco.codigo}: capacidade de volume excedida "
                           f"({q(ocup['volume'] + volume, 4)} m³ de {q(endereco.capacidade_volume, 4)} m³)")


def sugerir_endereco(db: Session, local_id: int, produto_id: int, quantidade: Decimal,
                     quarentena: bool = False) -> Endereco | None:
    """Putaway: quarentena → endereço de quarentena; senão fixo do produto → mesmo produto → livre com capacidade."""
    enderecos = list(db.scalars(select(Endereco).where(Endereco.local_id == local_id, Endereco.ativo.is_(True),
                                                       Endereco.bloqueado.is_(False)).order_by(Endereco.codigo)))
    enderecos.sort(key=lambda e: (e.sequencia_rota is None, e.sequencia_rota or 0))  # V10 EST-02: ordem da rota
    if quarentena:
        alvo = [e for e in enderecos if e.tipo == "QUARENTENA"]
    else:
        armazenagem = [e for e in enderecos if e.tipo in ("PICKING", "PULMAO")]
        fixos = [e for e in armazenagem if e.estrategia_putaway == "FIXO" and e.produto_fixo_id == produto_id]
        com_produto = [e for e in armazenagem if e.estrategia_putaway != "FIXO" and db.scalar(
            select(Posicao.id).where(Posicao.endereco_id == e.id, Posicao.produto_id == produto_id,
                                     Posicao.quantidade > 0).limit(1))]
        livres = [e for e in armazenagem if e.estrategia_putaway == "LIVRE" or (
            e.estrategia_putaway == "MESMO_PRODUTO" and not db.scalar(
                select(Posicao.id).where(Posicao.endereco_id == e.id, Posicao.quantidade > 0).limit(1)))]
        alvo = fixos + com_produto + livres
    for e in alvo:
        try:
            validar_capacidade(db, e, produto_id, quantidade)
            return e
        except RegraNegocio:
            continue
    return None
