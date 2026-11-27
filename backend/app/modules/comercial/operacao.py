"""Pós-pedido comercial: reserva com prazo, separação, faturamento agrupado, carga (romaneio), troca com nova
entrega, contratos com reajuste e renovação, e garantia por item vendido.

Estoque, fiscal e financeiro mudam **só** pelos serviços dos donos: saldo por `estoque.service`, notas e
devoluções por `movimentos.service`, índices por `tesouraria.service` e garantias por `servicos.service`.
"""
from calendar import monthrange
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.comercial import service as crm
from app.modules.comercial.models import (
    Carga, CargaNota, Contrato, ReajusteContratoCrm, Faturamento, GarantiaItem, Orcamento, PoliticaGarantia, Reserva,
    Separacao, SeparacaoItem, Troca, TrocaItem,
)
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero, proximo_numero_coligada
from app.modules.estoque import service as estoque
from app.modules.movimentos import service as movimentos
from app.modules.movimentos.models import (
    ABERTO, APROVADO, ATENDIDO_PARCIAL, CONCLUIDO, Movimento, MovimentoItem,
)
from app.modules.movimentos.schemas import AtenderIn, ItemAtender, ItemIn, MovimentoIn

PRAZO_MAXIMO_RESERVA = 30  # dias
MAX_PRORROGACOES = 2
PRAZO_TROCA_DIAS = 30
GARANTIA_LEGAL_DIAS = 90  # CDC, art. 26, II (bens duráveis)
SEPARACAO_ATIVA = ("ABERTA", "EM_SEPARACAO", "SEPARADA", "CONFERIDA")


def somar_meses(d: date, meses: int) -> date:
    ano, mes = divmod(d.month - 1 + meses, 12)
    ano, mes = d.year + ano, mes + 1
    return date(ano, mes, min(d.day, monthrange(ano, mes)[1]))


def nota_de_venda(db: Session, nota_id: int, filiais: list[int]) -> Movimento:
    nota = db.get(Movimento, nota_id)
    if nota is None or nota.filial_id not in filiais:
        raise RegraNegocio("Nota não encontrada nas filiais permitidas")
    t = nota.tipo
    if t.classe != "VENDA" or t.efeito_estoque != "SAIDA" or t.devolucao:
        raise RegraNegocio(f"Documento {nota.numero} não é uma nota de venda")
    if nota.status != CONCLUIDO:
        raise RegraNegocio(f"Nota {nota.numero} não está concluída (situação {nota.status})")
    return nota


def pedido_de_venda(db: Session, pedido_id: int, filial_id: int) -> Movimento:
    pedido = db.get(Movimento, pedido_id)
    if pedido is None or pedido.filial_id != filial_id:
        raise RegraNegocio(f"Pedido {pedido_id} não encontrado na filial")
    if pedido.tipo.classe != "VENDA" or not pedido.tipo.tipo_destino_id:
        raise RegraNegocio(f"Documento {pedido.numero} não é um pedido de venda")
    return pedido


def _pedido_liberado(pedido: Movimento) -> None:
    liberados = (APROVADO, ATENDIDO_PARCIAL) if pedido.tipo.exige_aprovacao else (ABERTO, APROVADO, ATENDIDO_PARCIAL)
    if pedido.status not in liberados:
        raise RegraNegocio(f"Pedido {pedido.numero} em {pedido.status}: só pedido aprovado e pendente segue para "
                           "separação e faturamento")


# ---- reserva comercial com prazo -------------------------------------------------------------------------------

def expirar_reservas(db: Session) -> int:
    vencidas = list(db.scalars(select(Reserva).where(Reserva.estado == "ATIVA", Reserva.validade < date.today())))
    for r in vencidas:
        r.estado, r.motivo = "EXPIRADA", f"Validade {r.validade:%d/%m/%Y} encerrada"
        crm.evento(db, r.coligada_id, "RESERVA", r.id, "EXPIRAR", "ATIVA", "EXPIRADA")
    db.flush()
    return len(vencidas)


def reservado(db: Session, produto_id: int, local_id: int, excluir: tuple[str, int] | None = None) -> Decimal:
    stmt = select(Reserva).where(Reserva.produto_id == produto_id, Reserva.local_id == local_id,
                                 Reserva.estado == "ATIVA", Reserva.validade >= date.today())
    return sum((r.quantidade for r in db.scalars(stmt)
                if excluir is None or (r.origem, r.origem_id) != excluir), ZERO)


def disponibilidade(db: Session, produto_id: int, local_id: int, excluir: tuple[str, int] | None = None) -> dict:
    """Disponível do estoque menos as reservas comerciais vigentes.

    Usa o "disponível a prometer" do estoque (`estoque.service.disponivel_a_prometer`) quando existir — ele já
    desconta o reservado e o bloqueado do próprio estoque; sem ele, parte do saldo físico atual."""
    res = reservado(db, produto_id, local_id, excluir)
    atp = getattr(estoque, "disponivel_a_prometer", None)
    if atp is not None:
        a = atp(db, produto_id, local_id)
        # o disponível do estoque já desconta as reservas comerciais (V10 AUT-025): aqui elas saem uma vez só
        base = estoque.quantidade_disponivel(db, produto_id, local_id, comercial=False)
        return {"produto_id": produto_id, "local_id": local_id, "fonte": "DISPONIVEL_A_PROMETER",
                "saldo_fisico": Decimal(str(a.get("fisico", 0))),
                "bloqueado_estoque": Decimal(str(a.get("reservado", 0))) + Decimal(str(a.get("bloqueado", 0))),
                "em_transito": a.get("em_transito"), "compras_previstas": a.get("compras_previstas"),
                "atp": a.get("atp"), "reservado": res, "disponivel": base - res}
    saldo = estoque.quantidade_disponivel(db, produto_id, local_id, comercial=False)
    return {"produto_id": produto_id, "local_id": local_id, "fonte": "SALDO_FISICO", "saldo_fisico": saldo,
            "bloqueado_estoque": ZERO, "em_transito": None, "compras_previstas": None, "atp": None,
            "reservado": res, "disponivel": saldo - res}


def criar_reserva(db: Session, coligada_id: int, filial: Filial, dados, origem: str = "AVULSA",
                  origem_id: int | None = None) -> Reserva:
    from app.modules.modulos_empresa import service as modulos  # claude-2 — estoque desligado: não há o que reservar
    modulos.exigir(db, filial.id, "ESTOQUE", "reservar produto")  # claude-2
    expirar_reservas(db)
    crm.cliente(db, dados.cliente_id, coligada_id)
    p = crm.produto(db, dados.produto_id, coligada_id)
    if not p.controla_estoque:
        raise RegraNegocio(f"{p.codigo} não controla estoque: não há saldo a reservar")
    estoque.validar_local(db, dados.local_id, filial.id)
    hoje = date.today()
    if dados.validade < hoje:
        raise RegraNegocio("Validade da reserva não pode estar no passado")
    limite = hoje + timedelta(days=PRAZO_MAXIMO_RESERVA)
    if dados.validade > limite:
        raise RegraNegocio(f"Reserva comercial vale no máximo {PRAZO_MAXIMO_RESERVA} dias (até {limite:%d/%m/%Y})")
    estoque.travar_saldo(db, p.id, dados.local_id)  # V10 AUT-025: reservas simultâneas do mesmo saldo em fila
    d = disponibilidade(db, p.id, dados.local_id)
    if dados.quantidade > d["disponivel"]:
        raise RegraNegocio(f"Disponível de {p.codigo} no local é {crm.num(d['disponivel'])}: saldo físico "
                           f"{crm.num(d['saldo_fisico'])}, já reservado {crm.num(d['reservado'])}")
    r = Reserva(coligada_id=coligada_id, filial_id=filial.id, numero=proximo_numero(db, filial.id, "CRM-RES"),
                cliente_id=dados.cliente_id, produto_id=p.id, local_id=dados.local_id, quantidade=dados.quantidade,
                origem=origem, origem_id=origem_id, validade=dados.validade, estado="ATIVA", motivo=dados.motivo)
    db.add(r)
    db.flush()
    crm.evento(db, coligada_id, "RESERVA", r.id, "RESERVAR", None, "ATIVA", f"Válida até {r.validade:%d/%m/%Y}")
    return r


def prorrogar_reserva(db: Session, r: Reserva, validade: date, motivo: str) -> Reserva:
    expirar_reservas(db)
    if r.estado != "ATIVA":
        raise RegraNegocio(f"Reserva {r.estado.lower()} não pode ser prorrogada")
    if r.prorrogacoes >= MAX_PRORROGACOES:
        raise RegraNegocio(f"Reserva já prorrogada {MAX_PRORROGACOES} vezes: faça o pedido ou libere o saldo")
    if validade <= r.validade:
        raise RegraNegocio("A nova validade deve ser posterior à atual")
    limite = date.today() + timedelta(days=PRAZO_MAXIMO_RESERVA)
    if validade > limite:
        raise RegraNegocio(f"Prorrogação limitada a {PRAZO_MAXIMO_RESERVA} dias a partir de hoje ({limite:%d/%m/%Y})")
    anterior = r.validade
    r.validade, r.prorrogacoes = validade, r.prorrogacoes + 1
    crm.evento(db, r.coligada_id, "RESERVA", r.id, "PRORROGAR", f"{anterior:%d/%m/%Y}", f"{validade:%d/%m/%Y}", motivo)
    db.flush()
    return r


def cancelar_reserva(db: Session, r: Reserva, motivo: str) -> Reserva:
    if r.estado != "ATIVA":
        raise RegraNegocio(f"Reserva {r.estado.lower()} não pode ser cancelada")
    r.estado, r.motivo = "CANCELADA", motivo
    crm.evento(db, r.coligada_id, "RESERVA", r.id, "CANCELAR", "ATIVA", "CANCELADA", motivo)
    db.flush()
    return r


def consumir_reserva(db: Session, r: Reserva, nota_id: int, filiais: list[int]) -> Reserva:
    if r.estado != "ATIVA":
        raise RegraNegocio(f"Reserva {r.estado.lower()} não pode ser consumida")
    nota = nota_de_venda(db, nota_id, filiais)
    if nota.parceiro_id != r.cliente_id:
        raise RegraNegocio("A nota é de outro cliente")
    if not any(i.produto_id == r.produto_id for i in nota.itens):
        raise RegraNegocio("A nota não contém o produto reservado")
    r.estado, r.movimento_id = "CONSUMIDA", nota.id
    crm.evento(db, r.coligada_id, "RESERVA", r.id, "CONSUMIR", "ATIVA", "CONSUMIDA", f"Nota {nota.numero}")
    db.flush()
    return r


def reservar_orcamento(db: Session, o: Orcamento, local_id: int) -> list[Reserva]:
    if o.estado not in ("RASCUNHO", "EM_APROVACAO", "ENVIADO", "ACEITO"):
        raise RegraNegocio(f"Orçamento {o.estado.lower()} não reserva estoque")
    if db.scalar(select(func.count()).select_from(Reserva).where(
            Reserva.origem == "ORCAMENTO", Reserva.origem_id == o.id, Reserva.estado == "ATIVA")):
        raise RegraNegocio("Este orçamento já tem reservas ativas")
    from app.modules.comercial.schemas import ReservaIn
    validade = min(o.validade, date.today() + timedelta(days=PRAZO_MAXIMO_RESERVA))
    filial = db.get(Filial, o.filial_id)
    reservas = []
    for i in o.itens:
        if not db.get(Produto, i.produto_id).controla_estoque:
            continue
        reservas.append(criar_reserva(db, o.coligada_id, filial, ReservaIn(
            cliente_id=o.cliente_id, produto_id=i.produto_id, local_id=local_id, quantidade=i.quantidade,
            validade=validade, motivo=f"Orçamento {o.numero} v{o.versao}"), "ORCAMENTO", o.id))
    if not reservas:
        raise RegraNegocio("Nenhum item do orçamento controla estoque")
    return reservas


def consumir_reservas_do_pedido(db: Session, pedido_id: int, nota: Movimento) -> int:
    reservas = list(db.scalars(select(Reserva).where(Reserva.origem == "PEDIDO", Reserva.origem_id == pedido_id,
                                                     Reserva.estado == "ATIVA")))
    for r in reservas:
        if any(i.produto_id == r.produto_id for i in nota.itens):
            r.estado, r.movimento_id = "CONSUMIDA", nota.id
            crm.evento(db, r.coligada_id, "RESERVA", r.id, "CONSUMIR", "ATIVA", "CONSUMIDA", f"Nota {nota.numero}")
    db.flush()
    return len(reservas)


# ---- separação de vendas (picking) ----------------------------------------------------------------------------

def criar_separacao(db: Session, filial: Filial, dados) -> Separacao:
    pedido = pedido_de_venda(db, dados.movimento_id, filial.id)
    _pedido_liberado(pedido)
    ativa = db.scalar(select(Separacao).where(Separacao.movimento_id == pedido.id,
                                              Separacao.estado.in_(SEPARACAO_ATIVA)))
    if ativa:
        raise RegraNegocio(f"Pedido {pedido.numero} já tem a separação {ativa.numero} em andamento")
    itens = [i for i in pedido.itens if i.quantidade_pendente > 0 and i.produto.controla_estoque]
    if not itens:
        raise RegraNegocio(f"Pedido {pedido.numero} não tem saldo pendente de produtos com estoque")
    s = Separacao(filial_id=filial.id, numero=proximo_numero(db, filial.id, "CRM-SEP"), movimento_id=pedido.id,
                  local_id=pedido.local_id, estado="ABERTA", separador=dados.separador, observacao=dados.observacao)
    s.itens.extend(SeparacaoItem(movimento_item_id=i.id, produto_id=i.produto_id,
                                 quantidade_solicitada=i.quantidade_pendente) for i in itens)
    db.add(s)
    db.flush()
    return s


def _por_item(s: Separacao, linhas) -> list[tuple[SeparacaoItem, object]]:
    por_id = {i.id: i for i in s.itens}
    ids = [l.item_id for l in linhas]
    if len(ids) != len(set(ids)):
        raise RegraNegocio("Item repetido no apontamento")
    faltando = set(por_id) - set(ids)
    if faltando:
        raise RegraNegocio("Aponte todos os itens da separação (inclusive os com quantidade zero)")
    saida = []
    for l in linhas:
        if l.item_id not in por_id:
            raise RegraNegocio(f"Item {l.item_id} não pertence à separação")
        saida.append((por_id[l.item_id], l))
    return saida


def apontar_separacao(db: Session, s: Separacao, dados) -> Separacao:
    if s.estado not in ("ABERTA", "EM_SEPARACAO"):
        raise RegraNegocio(f"Separação {s.estado.lower()} não aceita apontamento")
    total = ZERO
    for item, l in _por_item(s, dados.itens):
        p = db.get(Produto, item.produto_id)
        if l.quantidade > item.quantidade_solicitada:
            raise RegraNegocio(f"{p.codigo}: separado {crm.num(l.quantidade)} acima do pedido "
                               f"({crm.num(item.quantidade_solicitada)})")
        if l.quantidade < item.quantidade_solicitada and not (l.divergencia or "").strip():
            raise RegraNegocio(f"{p.codigo}: separado a menor — informe a divergência (falta, avaria, local)")
        if l.quantidade > 0 and s.local_id:
            d = disponibilidade(db, item.produto_id, s.local_id, excluir=("PEDIDO", s.movimento_id))
            if l.quantidade > d["disponivel"]:
                raise RegraNegocio(f"{p.codigo}: disponível no local é {crm.num(d['disponivel'])} "
                                   f"(saldo {crm.num(d['saldo_fisico'])}, reservado a outros "
                                   f"{crm.num(d['reservado'])})")
        item.quantidade_separada, item.divergencia = l.quantidade, l.divergencia
        total += l.quantidade
    if total <= 0:
        raise RegraNegocio("Nada foi separado: cancele a separação ou aponte as quantidades")
    s.estado, s.separador = "SEPARADA", dados.separador or s.separador
    s.iniciada_em = s.iniciada_em or datetime.now()
    s.separada_em = datetime.now()
    db.flush()
    return s


def conferir_separacao(db: Session, s: Separacao, dados) -> Separacao:
    if s.estado != "SEPARADA":
        raise RegraNegocio(f"Separação {s.estado.lower()} não pode ser conferida")
    if s.separador and s.separador.strip().lower() == dados.conferente.strip().lower():
        raise RegraNegocio("A conferência deve ser feita por outra pessoa, não por quem separou")
    for item, l in _por_item(s, dados.itens):
        p = db.get(Produto, item.produto_id)
        if l.quantidade > item.quantidade_separada:
            raise RegraNegocio(f"{p.codigo}: conferido acima do separado ({crm.num(item.quantidade_separada)})")
        if l.quantidade != item.quantidade_separada and not (l.divergencia or "").strip():
            raise RegraNegocio(f"{p.codigo}: conferência diverge da separação — informe a divergência")
        item.quantidade_conferida = l.quantidade
        if l.divergencia:
            item.divergencia = l.divergencia
    if not any(i.quantidade_conferida > 0 for i in s.itens):
        raise RegraNegocio("Nada conferido para faturar")
    s.estado, s.conferente, s.conferida_em = "CONFERIDA", dados.conferente, datetime.now()
    db.flush()
    return s


def faturar_separacao(db: Session, s: Separacao) -> Movimento:
    if s.estado != "CONFERIDA":
        raise RegraNegocio("Só separação conferida vai para o faturamento")
    pedido = db.get(Movimento, s.movimento_id)
    _pedido_liberado(pedido)
    filial = db.get(Filial, s.filial_id)
    nota = movimentos.atender(db, filial, pedido, AtenderIn(itens=[
        ItemAtender(item_id=i.movimento_item_id, quantidade=i.quantidade_conferida)
        for i in s.itens if i.quantidade_conferida > 0]))
    s.nota_id, s.estado = nota.id, "FATURADA"
    consumir_reservas_do_pedido(db, pedido.id, nota)
    db.flush()
    return nota


def cancelar_separacao(db: Session, s: Separacao, motivo: str) -> Separacao:
    if s.estado in ("FATURADA", "CANCELADA"):
        raise RegraNegocio(f"Separação {s.estado.lower()} não pode ser cancelada")
    s.estado, s.observacao = "CANCELADA", motivo
    db.flush()
    return s


# ---- faturamento agrupado ---------------------------------------------------------------------------------------

def pedidos_agrupaveis(db: Session, filiais: list[int]) -> list[dict]:
    """Pedidos de venda pendentes que podem virar uma nota só: mesmo cliente, condição, tipo, local e frete."""
    pedidos = [m for m in db.scalars(select(Movimento).where(
        Movimento.filial_id.in_(filiais), Movimento.status.in_((ABERTO, APROVADO, ATENDIDO_PARCIAL))))
        if m.tipo.classe == "VENDA" and m.tipo.tipo_destino_id
        and not (m.status == ABERTO and m.tipo.exige_aprovacao)]
    grupos: dict[tuple, list[Movimento]] = {}
    for m in pedidos:
        if any(i.quantidade_pendente > 0 for i in m.itens):
            chave = (m.filial_id, m.parceiro_id, m.condicao_pagamento_id, m.tipo_id, m.local_id, m.modalidade_frete)
            grupos.setdefault(chave, []).append(m)
    saida = []
    for (filial_id, parceiro_id, condicao_id, tipo_id, local_id, _), lista in grupos.items():
        saida.append({"filial_id": filial_id, "cliente_id": parceiro_id, "cliente": lista[0].parceiro_nome,
                      "condicao_pagamento_id": condicao_id, "tipo_id": tipo_id, "local_id": local_id,
                      "agrupavel": len(lista) > 1,
                      "valor_pendente": q(sum((q(i.quantidade_pendente * i.preco_unitario) for m in lista
                                               for i in m.itens), ZERO)),
                      "pedidos": [{"id": m.id, "numero": m.numero, "data_emissao": m.data_emissao, "status": m.status,
                                   "valor_total": m.valor_total} for m in lista]})
    return sorted(saida, key=lambda g: (not g["agrupavel"], g["cliente"] or ""))


def faturar_agrupado(db: Session, filial: Filial, pedidos_ids: list[int], data: date) -> Faturamento:
    pedidos = [pedido_de_venda(db, i, filial.id) for i in pedidos_ids]
    nota = movimentos.atender_agrupado(db, filial, pedidos, data)
    f = Faturamento(filial_id=filial.id, nota_id=nota.id, cliente_id=nota.parceiro_id,
                    pedidos=",".join(str(p.id) for p in pedidos), valor_total=nota.valor_total,
                    usuario_id=crm.usuario_id(db))
    db.add(f)
    for p in pedidos:
        consumir_reservas_do_pedido(db, p.id, nota)
    db.flush()
    return f


# ---- expedição comercial: carga e romaneio -----------------------------------------------------------------------

def peso_da_nota(nota: Movimento) -> Decimal:
    return q(sum((i.quantidade * (i.produto.peso_bruto or ZERO) for i in nota.itens), ZERO), 4)


def _nota_livre(db: Session, nota: Movimento, carga_id: int | None) -> None:
    outra = db.scalar(select(Carga).join(CargaNota).where(
        CargaNota.nota_id == nota.id, Carga.estado.in_(("MONTAGEM", "EXPEDIDA", "ENTREGUE")),
        Carga.id != (carga_id or 0)))
    if outra:
        raise RegraNegocio(f"Nota {nota.numero} já está na carga {outra.numero}")


def salvar_carga(db: Session, filial: Filial, dados, c: Carga | None = None) -> Carga:
    if c is not None and c.estado != "MONTAGEM":
        raise RegraNegocio(f"Carga {c.estado.lower()} não pode ser alterada")
    if dados.transportadora_id:
        t = db.get(Parceiro, dados.transportadora_id)
        if t is None or not t.ativo:
            raise RegraNegocio("Transportadora não encontrada ou inativa")
    ids = [n.nota_id for n in dados.notas]
    if len(ids) != len(set(ids)):
        raise RegraNegocio("Nota repetida na carga")
    linhas = []
    for ordem, n in enumerate(dados.notas, start=1):
        nota = nota_de_venda(db, n.nota_id, [filial.id])
        _nota_livre(db, nota, c.id if c else None)
        linhas.append(CargaNota(nota_id=nota.id, ordem=ordem, volumes=n.volumes,
                                peso=n.peso if n.peso is not None else peso_da_nota(nota)))
    peso = q(sum((l.peso for l in linhas), ZERO), 4)
    if dados.capacidade_kg and peso > dados.capacidade_kg:
        raise RegraNegocio(f"Peso da carga ({crm.num(peso)} kg) passa da capacidade do veículo "
                           f"({crm.num(dados.capacidade_kg)} kg)")
    if c is None:
        c = Carga(filial_id=filial.id, numero=proximo_numero(db, filial.id, "CRM-CAR"), estado="MONTAGEM")
        db.add(c)
    for campo in ("data_prevista", "transportadora_id", "veiculo", "motorista", "capacidade_kg", "observacao"):
        setattr(c, campo, getattr(dados, campo))
    c.notas.clear()
    db.flush()
    c.notas.extend(linhas)
    c.peso_total, c.volumes_total = peso, sum(l.volumes for l in linhas)
    db.flush()
    return c


def expedir_carga(db: Session, c: Carga, dados) -> Carga:
    if c.estado != "MONTAGEM":
        raise RegraNegocio(f"Carga {c.estado.lower()} não pode ser expedida")
    if not (c.veiculo and c.motorista):
        raise RegraNegocio("Informe veículo e motorista antes de expedir")
    conferidos = {x.nota_id: x.volumes_conferidos for x in dados.conferencias}
    for linha in c.notas:
        nota = db.get(Movimento, linha.nota_id)
        if nota.status != CONCLUIDO:
            raise RegraNegocio(f"Nota {nota.numero} foi cancelada: retire-a da carga")
        linha.volumes_conferidos = conferidos.get(linha.nota_id, linha.volumes_conferidos)
        if linha.volumes_conferidos != linha.volumes:
            raise RegraNegocio(f"Nota {nota.numero}: conferidos {linha.volumes_conferidos} de {linha.volumes} volumes")
    c.estado, c.lacre, c.expedida_em = "EXPEDIDA", dados.lacre, datetime.now()
    db.flush()
    return c


def registrar_entrega(db: Session, c: Carga, dados) -> Carga:
    if c.estado != "EXPEDIDA":
        raise RegraNegocio(f"Carga {c.estado.lower()}: entrega só se registra em carga expedida")
    linha = next((l for l in c.notas if l.nota_id == dados.nota_id), None)
    if linha is None:
        raise RegraNegocio("Nota não pertence à carga")
    if linha.entregue_em:
        raise RegraNegocio("Entrega desta nota já registrada")
    linha.entregue_em, linha.recebedor, linha.ocorrencia = datetime.now(), dados.recebedor, dados.ocorrencia
    if all(l.entregue_em for l in c.notas):
        c.estado = "ENTREGUE"
    db.flush()
    return c


def cancelar_carga(db: Session, c: Carga, motivo: str) -> Carga:
    if c.estado != "MONTAGEM":
        raise RegraNegocio(f"Carga {c.estado.lower()} não pode ser cancelada")
    c.estado, c.observacao = "CANCELADA", motivo
    db.flush()
    return c


def romaneio(db: Session, c: Carga) -> dict:
    linhas = []
    for l in c.notas:
        nota = db.get(Movimento, l.nota_id)
        p = nota.parceiro
        linhas.append({"ordem": l.ordem, "nota_id": nota.id, "numero": nota.numero, "serie": nota.serie,
                       "chave_acesso": nota.chave_acesso, "cliente": p.nome if p else None,
                       "destino": f"{p.logradouro or ''}, {p.numero or ''} — {p.cidade or ''}/{p.uf}" if p else None,
                       "volumes": l.volumes, "peso": l.peso, "valor": nota.valor_total,
                       "itens": [{"produto": i.produto_codigo, "descricao": i.produto_descricao,
                                  "quantidade": i.quantidade} for i in nota.itens],
                       "entregue_em": l.entregue_em, "recebedor": l.recebedor})
    return {"carga": c.numero, "data_prevista": c.data_prevista, "veiculo": c.veiculo, "motorista": c.motorista,
            "lacre": c.lacre, "peso_total": c.peso_total, "volumes_total": c.volumes_total, "estado": c.estado,
            "notas": linhas}


# ---- trocas com nova entrega ---------------------------------------------------------------------------------------

def _em_troca(db: Session, item_id: int, excluir_troca: int | None = None) -> Decimal:
    return sum((ti.quantidade for ti in db.scalars(select(TrocaItem).join(Troca).where(
        TrocaItem.item_origem_id == item_id, Troca.estado.in_(("ABERTA", "APROVADA")),
        Troca.id != (excluir_troca or 0)))), ZERO)


def abrir_troca(db: Session, filial: Filial, dados) -> Troca:
    nota = nota_de_venda(db, dados.nota_origem_id, [filial.id])
    limite = nota.data_emissao + timedelta(days=PRAZO_TROCA_DIAS)
    if date.today() > limite:
        raise RegraNegocio(f"Prazo de troca de {PRAZO_TROCA_DIAS} dias encerrado em {limite:%d/%m/%Y}: "
                           "trate como devolução ou assistência")
    por_id = {i.id: i for i in nota.itens}
    t = Troca(filial_id=filial.id, numero=proximo_numero(db, filial.id, "CRM-TRC"), nota_origem_id=nota.id,
              cliente_id=nota.parceiro_id, motivo=dados.motivo, observacao=dados.observacao, estado="ABERTA")
    devolvido = novo = ZERO
    somas: dict[int, Decimal] = {}
    for n, d in enumerate(dados.itens, start=1):
        item = por_id.get(d.item_origem_id)
        if item is None:
            raise RegraNegocio(f"Linha {n}: item não pertence à nota {nota.numero}")
        somas[item.id] = somas.get(item.id, ZERO) + d.quantidade
        saldo = item.quantidade - item.quantidade_devolvida - _em_troca(db, item.id)
        if somas[item.id] > saldo:
            raise RegraNegocio(f"Linha {n}: quantidade a trocar {crm.num(somas[item.id])} maior que o saldo "
                               f"{crm.num(saldo)} de {item.produto_codigo}")
        p = crm.produto(db, d.produto_novo_id, filial.coligada_id, n)
        preco = d.preco_novo if d.preco_novo is not None else p.preco_venda
        if preco <= 0:
            raise RegraNegocio(f"Linha {n}: {p.codigo} sem preço de venda")
        t.itens.append(TrocaItem(item_origem_id=item.id, produto_id=item.produto_id, quantidade=d.quantidade,
                                 produto_novo_id=p.id, quantidade_nova=d.quantidade_nova, preco_novo=preco))
        devolvido += q(item.valor_total * d.quantidade / item.quantidade)
        novo += q(d.quantidade_nova * preco)
    t.valor_devolvido, t.valor_novo = q(devolvido), q(novo)
    db.add(t)
    db.flush()
    crm.evento(db, filial.coligada_id, "TROCA", t.id, "ABRIR", None, "ABERTA", dados.motivo)
    return t


def aprovar_troca(db: Session, t: Troca, usuario_id: int) -> Troca:
    if t.estado != "ABERTA":
        raise RegraNegocio(f"Troca {t.estado.lower()} não pode ser aprovada")
    t.estado, t.aprovado_por = "APROVADA", usuario_id
    db.flush()
    return t


def executar_troca(db: Session, t: Troca) -> Troca:
    """Devolução da nota de origem (crédito ao cliente pelo financeiro) e nova entrega faturada."""
    if t.estado != "APROVADA":
        raise RegraNegocio("Só troca aprovada pode ser executada")
    filial = db.get(Filial, t.filial_id)
    nota = nota_de_venda(db, t.nota_origem_id, [filial.id])
    hoje = date.today()
    dev = movimentos.devolver(db, filial, nota, AtenderIn(data=hoje, itens=[
        ItemAtender(item_id=i.item_origem_id, quantidade=i.quantidade) for i in t.itens]))
    tipo = crm.tipo_pedido_venda(db)
    pedido = movimentos.salvar(db, filial, MovimentoIn(
        tipo_id=tipo.id, parceiro_id=t.cliente_id, vendedor_id=nota.vendedor_id,
        condicao_pagamento_id=nota.condicao_pagamento_id, local_id=nota.local_id,
        observacao=f"Troca {t.numero} ref. NF {nota.numero}",
        itens=[ItemIn(produto_id=i.produto_novo_id, quantidade=i.quantidade_nova, preco_unitario=i.preco_novo)
               for i in t.itens]))
    if pedido.tipo.exige_aprovacao:
        movimentos.aprovar(db, pedido)
    nova = movimentos.atender(db, filial, pedido, AtenderIn(data=hoje))
    t.devolucao_id, t.pedido_id, t.nota_nova_id = dev.id, pedido.id, nova.id
    t.valor_devolvido, t.valor_novo, t.estado = dev.valor_total, nova.valor_total, "CONCLUIDA"
    crm.evento(db, filial.coligada_id, "TROCA", t.id, "EXECUTAR", "APROVADA", "CONCLUIDA",
               f"Devolução {dev.numero}, nova nota {nova.numero}")
    db.flush()
    return t


def cancelar_troca(db: Session, t: Troca, motivo: str) -> Troca:
    if t.estado not in ("ABERTA", "APROVADA"):
        raise RegraNegocio(f"Troca {t.estado.lower()} não pode ser cancelada")
    t.estado, t.observacao = "CANCELADA", motivo
    db.flush()
    return t


# ---- contratos comerciais: reajuste e renovação -----------------------------------------------------------------

def salvar_contrato(db: Session, coligada_id: int, filial: Filial, dados, c: Contrato | None = None) -> Contrato:
    if c is not None and c.estado != "VIGENTE":
        raise RegraNegocio(f"Contrato {c.estado.lower()} não pode ser alterado")
    if c is not None and c.reajustes and c.valor_mensal != dados.valor_mensal:
        raise RegraNegocio("Contrato já reajustado: o valor só muda por reajuste ou renovação")
    crm.cliente(db, dados.cliente_id, coligada_id)
    if dados.formalizacao_id:
        from app.modules.formalizacao.models import Formalizacao
        f = db.get(Formalizacao, dados.formalizacao_id)
        if f is None or f.coligada_id != coligada_id or f.cliente_id != dados.cliente_id:
            raise RegraNegocio("Formalização não encontrada ou de outro cliente")
    if c is None:
        c = Contrato(coligada_id=coligada_id, filial_id=filial.id, versao=1, estado="VIGENTE",
                     numero=proximo_numero_coligada(db, coligada_id, "CRM-CTR"))
        db.add(c)
    for campo in ("cliente_id", "formalizacao_id", "objeto", "valor_mensal", "inicio", "fim", "indice",
                  "percentual_fixo", "periodicidade_meses", "renovacao_automatica", "prazo_renovacao_meses",
                  "aviso_previo_dias"):
        setattr(c, campo, getattr(dados, campo))
    if not c.reajustes:
        c.proximo_reajuste = None if c.indice == "NENHUM" else somar_meses(c.inicio, c.periodicidade_meses)
    db.flush()
    return c


def reajustar(db: Session, c: Contrato, dados) -> ReajusteContratoCrm:
    if c.estado != "VIGENTE":
        raise RegraNegocio(f"Contrato {c.estado.lower()} não pode ser reajustado")
    if c.indice == "NENHUM" or c.proximo_reajuste is None:
        raise RegraNegocio("Contrato sem cláusula de reajuste")
    if dados.data < c.proximo_reajuste:
        raise RegraNegocio(f"Reajuste só a partir de {c.proximo_reajuste:%d/%m/%Y} "
                           f"(periodicidade de {c.periodicidade_meses} meses)")
    if dados.data > c.fim:
        raise RegraNegocio("Data do reajuste fora da vigência do contrato: renove antes")
    periodo = None
    if dados.percentual is not None:
        if not (dados.justificativa or "").strip():
            raise RegraNegocio("Percentual informado manualmente exige justificativa")
        percentual = dados.percentual
        periodo = "manual"
    elif c.indice == "FIXO":
        percentual = c.percentual_fixo or ZERO
    else:
        from app.modules.tesouraria import service as tesouraria
        inicio = somar_meses(c.proximo_reajuste, -c.periodicidade_meses)
        fim = somar_meses(c.proximo_reajuste, -1)
        de, ate = f"{inicio:%Y-%m}", f"{fim:%Y-%m}"
        percentual = q(tesouraria.acumulado(db, c.indice, de, ate), 4)
        periodo = f"{de} a {ate}"
    anterior = c.valor_mensal
    novo = q(anterior * (1 + percentual / 100))
    r = ReajusteContratoCrm(data=dados.data, indice=c.indice if periodo != "manual" else "MANUAL", periodo=periodo,
                         percentual=percentual, valor_anterior=anterior, valor_novo=novo,
                         usuario_id=crm.usuario_id(db))
    c.reajustes.append(r)
    c.valor_mensal = novo
    c.proximo_reajuste = somar_meses(c.proximo_reajuste, c.periodicidade_meses)
    crm.evento(db, c.coligada_id, "CONTRATO", c.id, "REAJUSTAR", str(anterior), str(novo),
               dados.justificativa or f"{c.indice} {percentual}%")
    db.flush()
    return r


def renovar(db: Session, c: Contrato, dados, automatica: bool = False) -> Contrato:
    if c.estado != "VIGENTE":
        raise RegraNegocio(f"Contrato {c.estado.lower()} não pode ser renovado")
    janela = c.fim - timedelta(days=c.aviso_previo_dias)
    if date.today() < janela:
        raise RegraNegocio(f"Renovação só a partir de {janela:%d/%m/%Y} (aviso prévio de {c.aviso_previo_dias} dias)")
    meses = (dados.meses if dados else None) or c.prazo_renovacao_meses
    inicio = c.fim + timedelta(days=1)
    fim = somar_meses(inicio, meses) - timedelta(days=1)
    proximo = c.proximo_reajuste if c.proximo_reajuste and c.proximo_reajuste <= fim else (
        None if c.indice == "NENHUM" else somar_meses(inicio, c.periodicidade_meses))
    nova = Contrato(coligada_id=c.coligada_id, filial_id=c.filial_id, numero=c.numero, versao=c.versao + 1,
                    contrato_anterior_id=c.id, cliente_id=c.cliente_id, formalizacao_id=c.formalizacao_id,
                    objeto=c.objeto, valor_mensal=(dados.valor_mensal if dados and dados.valor_mensal else c.valor_mensal),
                    inicio=inicio, fim=fim, indice=c.indice, percentual_fixo=c.percentual_fixo,
                    periodicidade_meses=c.periodicidade_meses, proximo_reajuste=proximo,
                    renovacao_automatica=c.renovacao_automatica, prazo_renovacao_meses=c.prazo_renovacao_meses,
                    aviso_previo_dias=c.aviso_previo_dias, estado="VIGENTE")
    db.add(nova)
    c.estado = "RENOVADO"
    db.flush()
    crm.evento(db, c.coligada_id, "CONTRATO", c.id, "RENOVAR", "VIGENTE", "RENOVADO",
               f"{'Automática: ' if automatica else ''}versão {nova.versao} de {inicio:%d/%m/%Y} a {fim:%d/%m/%Y}")
    return nova


def renovar_automaticos(db: Session, coligada_id: int) -> list[Contrato]:
    vencidos = db.scalars(select(Contrato).where(Contrato.coligada_id == coligada_id, Contrato.estado == "VIGENTE",
                                                 Contrato.renovacao_automatica, Contrato.fim < date.today()))
    return [renovar(db, c, None, automatica=True) for c in list(vencidos)]


def encerrar_contrato(db: Session, c: Contrato, motivo: str) -> Contrato:
    if c.estado != "VIGENTE":
        raise RegraNegocio(f"Contrato {c.estado.lower()} não pode ser encerrado")
    c.estado, c.motivo = "ENCERRADO", motivo
    crm.evento(db, c.coligada_id, "CONTRATO", c.id, "ENCERRAR", "VIGENTE", "ENCERRADO", motivo)
    db.flush()
    return c


# ---- garantia por item vendido -----------------------------------------------------------------------------------

def salvar_politica_garantia(db: Session, coligada_id: int, dados, p: PoliticaGarantia | None = None
                             ) -> PoliticaGarantia:
    if dados.produto_id:
        crm.produto(db, dados.produto_id, coligada_id)
    conflito = select(PoliticaGarantia.id).where(
        PoliticaGarantia.coligada_id == coligada_id, PoliticaGarantia.ativo,
        PoliticaGarantia.produto_id == dados.produto_id if dados.produto_id else PoliticaGarantia.produto_id.is_(None),
        PoliticaGarantia.grupo_estoque_id == dados.grupo_estoque_id if dados.grupo_estoque_id
        else PoliticaGarantia.grupo_estoque_id.is_(None))
    if p is not None:
        conflito = conflito.where(PoliticaGarantia.id != p.id)
    if dados.ativo and db.scalar(conflito):
        raise RegraNegocio("Já existe política de garantia ativa para este produto ou grupo")
    if p is None:
        p = PoliticaGarantia(coligada_id=coligada_id)
        db.add(p)
    for campo in ("produto_id", "grupo_estoque_id", "prazo_dias", "base", "cobertura", "exclusoes", "ativo"):
        setattr(p, campo, getattr(dados, campo))
    db.flush()
    return p


def politica_garantia(db: Session, coligada_id: int, p: Produto) -> PoliticaGarantia | None:
    ativas = list(db.scalars(select(PoliticaGarantia).where(PoliticaGarantia.coligada_id == coligada_id,
                                                            PoliticaGarantia.ativo)))
    return next((x for x in ativas if x.produto_id == p.id), None) or next(
        (x for x in ativas if p.grupo_id and x.grupo_estoque_id == p.grupo_id), None)


def _data_entrega(db: Session, nota_id: int) -> date | None:
    entregue = db.scalar(select(CargaNota.entregue_em).join(Carga).where(
        CargaNota.nota_id == nota_id, CargaNota.entregue_em.is_not(None), Carga.estado != "CANCELADA"))
    return entregue.date() if entregue else None


def gerar_garantias(db: Session, coligada_id: int, filiais: list[int], nota_id: int) -> dict:
    """Uma garantia (em Serviços → Garantias) por item da nota, com prazo e cobertura da política do produto."""
    from app.modules.servicos import service as servicos
    from app.modules.servicos.models import Garantia
    nota = nota_de_venda(db, nota_id, filiais)
    entrega = _data_entrega(db, nota.id)
    geradas, pendentes = [], []
    for it in nota.itens:
        if db.scalar(select(GarantiaItem.id).where(GarantiaItem.movimento_item_id == it.id)):
            continue
        pol = politica_garantia(db, coligada_id, it.produto)
        if pol and pol.base == "ENTREGA" and entrega is None:
            pendentes.append(f"{it.produto_codigo}: a garantia conta da entrega, ainda não registrada")
            continue
        inicio = entrega if pol and pol.base == "ENTREGA" else nota.data_emissao
        prazo = pol.prazo_dias if pol else GARANTIA_LEGAL_DIAS
        g = Garantia(coligada_id=coligada_id, cliente_id=nota.parceiro_id, produto_id=it.produto_id,
                     data_inicio=inicio, prazo_dias=prazo, data_fim=inicio,
                     cobertura=pol.cobertura if pol else "Garantia legal contra vícios do produto (CDC, art. 26, II)",
                     exclusoes=pol.exclusoes if pol else "Mau uso, instalação inadequada e desgaste natural",
                     estado="ATIVA")
        servicos.criar_garantia(db, g)
        gi = GarantiaItem(coligada_id=coligada_id, nota_id=nota.id, movimento_item_id=it.id, garantia_id=g.id,
                          politica_id=pol.id if pol else None, criado_em=datetime.now())
        db.add(gi)
        geradas.append(gi)
    if not geradas and not pendentes:
        raise RegraNegocio(f"As garantias da nota {nota.numero} já foram geradas")
    if not geradas:
        raise RegraNegocio("; ".join(pendentes))
    db.flush()
    return {"geradas": len(geradas), "pendentes": pendentes}


def acionar_garantia(db: Session, gi: GarantiaItem, dados):
    from app.modules.servicos import service as servicos
    from app.modules.servicos.models import Garantia
    g = db.get(Garantia, gi.garantia_id)
    if dados.data > date.today():
        raise RegraNegocio("Data da ocorrência não pode ser futura")
    return servicos.registrar_ocorrencia_garantia(db, g, dados.problema, dados.data, None)
