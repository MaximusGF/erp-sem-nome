"""Regras do fluxo de caixa diário (claude-2). Veja models.py para o desenho.

Quem faz o quê (recurso FIN_FLUXO_DIARIO, por empresa):
- consultar: vê o dia das empresas a que tem acesso e participa da conversa do dia;
- incluir/alterar: monta o dia (pagamentos ainda não lançados, observações);
- aprovar: só o diretor financeiro — autoriza, paga, transfere, adia e fecha o dia.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.models import Filial, Usuario
from app.modules.fluxo_diario.models import (ABERTO, ADIADO, AUTORIZADO, AVULSO, CAIXA, CANCELADO, EMPRESTIMO,
                                             FECHADO, PAGO, PENDENTE, TITULO, TRANSFERENCIA, FluxoDia, FluxoItem,
                                             FluxoMensagem)

RECURSO = "FIN_FLUXO_DIARIO"
PARAM_TRANSFERENCIA = "TRANSFERENCIAS_COLIGADAS"
CENT = Decimal("0.01")


def _q(v) -> Decimal:
    return Decimal(str(v or 0)).quantize(CENT)


# ---- alcance do usuário ---------------------------------------------------------------------------------------

def alcance(db: Session, usuario: Usuario) -> dict[int, dict]:
    """{coligada_id: {"acoes": {...}, "filiais": [ids]}} das empresas em que o usuário pode ao menos consultar."""
    from app.modules.seguranca import service as seg
    saida = {}
    for c in seg.coligadas_permitidas(db, usuario):
        acoes = seg.permissoes(db, usuario, c.id)[0].get(RECURSO, set())
        if usuario.admin or "consultar" in acoes:
            saida[c.id] = {"nome": c.nome_fantasia or c.razao_social, "acoes": set(acoes) | ({"consultar", "incluir",
                           "alterar", "aprovar"} if usuario.admin else set()),
                           "filiais": [f.id for f in seg.filiais_permitidas(db, usuario, c.id)]}
    if not saida:
        raise HTTPException(403, "Sem permissão para o fluxo de caixa diário")
    return saida


def exigir(alc: dict, coligada_id: int, acao: str) -> None:
    if acao not in alc.get(coligada_id, {}).get("acoes", set()):
        raise HTTPException(403, "Esta ação no fluxo diário é do diretor financeiro" if acao == "aprovar"
                            else f"Sem permissão para '{acao}' no fluxo diário desta empresa")


def _filiais(alc: dict) -> list[int]:
    return [f for a in alc.values() for f in a["filiais"]]


# ---- dia ------------------------------------------------------------------------------------------------------

def dia_por_data(db: Session, data: date) -> FluxoDia | None:
    return db.scalar(select(FluxoDia).where(FluxoDia.data == data))


def exigir_aberto(dia: FluxoDia) -> None:
    if dia.estado != ABERTO:
        raise RegraNegocio(f"O dia {dia.data:%d/%m/%Y} já foi fechado: correções entram como ajuste no dia atual")


def abrir(db: Session, data: date, usuario: Usuario, alc: dict) -> FluxoDia:
    if not any("incluir" in a["acoes"] or "aprovar" in a["acoes"] for a in alc.values()):
        raise HTTPException(403, "Sem permissão para montar o fluxo do dia")
    dia = dia_por_data(db, data)
    if dia is None:
        dia = FluxoDia(data=data, estado=ABERTO, aberto_por_id=usuario.id, aberto_em=datetime.now())
        db.add(dia)
        db.flush()
    if dia.estado == ABERTO:
        importar_titulos(db, dia, usuario, alc)
    return dia


def importar_titulos(db: Session, dia: FluxoDia, usuario: Usuario, alc: dict) -> int:
    """Títulos a pagar pendentes que vencem até o dia (ou previstos para ele) entram no fluxo — uma vez por dia."""
    from app.modules.financeiro.models import Titulo
    from app.modules.financeiro.models import PENDENTES
    ja = set(db.scalars(select(FluxoItem.titulo_id).where(FluxoItem.dia_id == dia.id, FluxoItem.titulo_id.isnot(None))))
    filiais = _filiais(alc)
    if not filiais:
        return 0
    coligada_da = dict(db.execute(select(Filial.id, Filial.coligada_id).where(Filial.id.in_(filiais))).all())
    novos = 0
    for t in db.scalars(select(Titulo).where(
            Titulo.tipo == "PAGAR", Titulo.status.in_(PENDENTES), Titulo.filial_id.in_(filiais),
            or_(Titulo.vencimento <= dia.data, Titulo.data_previsao_baixa == dia.data)).order_by(Titulo.vencimento)):
        if t.id in ja:
            continue
        db.add(FluxoItem(dia_id=dia.id, tipo=TITULO, situacao=PENDENTE, coligada_id=coligada_da[t.filial_id],
                         filial_id=t.filial_id, natureza_id=t.natureza_id, titulo_id=t.id, parceiro_id=t.parceiro_id,
                         conta_bancaria_id=t.conta_prevista_id, descricao=(t.historico or f"Título {t.numero}")[:200],
                         documento=f"{t.prefixo}{t.numero}/{t.parcela}"[:40], vencimento=t.vencimento,
                         valor=_q(t.saldo), incluido_por_id=usuario.id, incluido_em=datetime.now()))
        novos += 1
    db.flush()
    return novos


def _sincronizar_titulos(db: Session, itens: list[FluxoItem]) -> None:
    """Título pago fora do fluxo (baixa normal) aparece como pago; valor acompanha o saldo enquanto pendente."""
    from app.modules.financeiro.models import Titulo
    from app.modules.financeiro.models import PENDENTES
    for i in itens:
        if i.tipo != TITULO or i.situacao in (PAGO, CANCELADO):
            continue
        t = db.get(Titulo, i.titulo_id)
        if t is None:
            continue
        if t.status not in PENDENTES:
            i.situacao = PAGO
        elif i.situacao == PENDENTE:
            i.valor = _q(t.saldo)


# ---- leitura ----------------------------------------------------------------------------------------------------

def _saldos(db: Session, data: date, coligadas: list[int]) -> list[dict]:
    from app.modules.financeiro.models import ContaBancaria
    from app.modules.financeiro.service import saldos_contas
    antes, depois = saldos_contas(db, data - timedelta(days=1)), saldos_contas(db, data)
    return [{"id": c.id, "descricao": c.descricao, "coligada_id": c.coligada_id, "filial_id": c.filial_id,
             "tipo": c.tipo, "abertura": float(antes.get(c.id, {}).get("saldo", 0)),
             "atual": float(depois.get(c.id, {}).get("saldo", 0))}
            for c in db.scalars(select(ContaBancaria).where(ContaBancaria.coligada_id.in_(coligadas),
                                                            ContaBancaria.ativa).order_by(ContaBancaria.descricao))]


def item_saida(db: Session, i: FluxoItem, data: date) -> dict:
    from app.modules.cadastros.models import Parceiro
    p = db.get(Parceiro, i.parceiro_id) if i.parceiro_id else None
    atrasado = i.situacao in (PENDENTE, AUTORIZADO) and i.vencimento is not None and i.vencimento < data
    return {"id": i.id, "tipo": i.tipo, "situacao": i.situacao, "atrasado": atrasado, "coligada_id": i.coligada_id,
            "filial_id": i.filial_id, "natureza_id": i.natureza_id, "titulo_id": i.titulo_id,
            "parceiro_id": i.parceiro_id, "parceiro": p.nome if p else None, "conta_bancaria_id": i.conta_bancaria_id,
            "conta_destino_id": i.conta_destino_id, "modalidade": i.modalidade, "descricao": i.descricao,
            "documento": i.documento, "vencimento": i.vencimento, "valor": float(i.valor), "observacao": i.observacao,
            "adiado_para": i.adiado_para, "resultado": json.loads(i.resultado) if i.resultado else None}


def visao(db: Session, data: date, usuario: Usuario, alc: dict) -> dict:
    from app.modules.cadastros.models import NaturezaFinanceira
    dia = dia_por_data(db, data)
    coligadas = list(alc)
    itens = []
    if dia is not None:
        itens = list(db.scalars(select(FluxoItem).where(FluxoItem.dia_id == dia.id, FluxoItem.coligada_id.in_(coligadas))
                                .order_by(FluxoItem.id)))
        if dia.estado == ABERTO:
            _sincronizar_titulos(db, itens)
            db.flush()
    filiais = db.scalars(select(Filial).where(Filial.id.in_(_filiais(alc))).order_by(Filial.coligada_id, Filial.codigo))
    naturezas = db.scalars(select(NaturezaFinanceira).where(NaturezaFinanceira.tipo == "DESPESA").order_by(NaturezaFinanceira.codigo))
    nomes = {u.id: u.nome for u in db.scalars(select(Usuario).where(Usuario.id.in_(
        [x for x in (dia.aberto_por_id if dia else None, dia.fechado_por_id if dia else None) if x])))}
    return {
        "data": data, "existe": dia is not None, "estado": dia.estado if dia else None,
        "aberto_por": nomes.get(dia.aberto_por_id) if dia else None, "fechado_por": nomes.get(dia.fechado_por_id) if dia else None,
        "fechado_em": dia.fechado_em if dia else None, "observacao": dia.observacao if dia else None,
        "resumo": json.loads(dia.resumo) if dia and dia.resumo else None,
        "empresas": [{"id": cid, "nome": a["nome"], "acoes": sorted(a["acoes"])} for cid, a in alc.items()],
        "filiais": [{"id": f.id, "coligada_id": f.coligada_id, "nome": f.nome_fantasia or f.razao_social,
                     "codigo": f.codigo} for f in filiais],
        "categorias": [{"id": n.id, "codigo": n.codigo, "descricao": n.descricao} for n in naturezas],
        "contas": _saldos(db, data, coligadas),
        "itens": [item_saida(db, i, data) for i in itens],
    }


# ---- itens ------------------------------------------------------------------------------------------------------

def _item(db: Session, item_id: int, alc: dict) -> tuple[FluxoItem, FluxoDia]:
    i = db.get(FluxoItem, item_id)
    if i is None or i.coligada_id not in alc:
        raise HTTPException(404, "Item do fluxo não encontrado")
    return i, db.get(FluxoDia, i.dia_id)


def _conta(db: Session, conta_id: int | None, alc: dict):
    from app.modules.financeiro.models import ContaBancaria
    c = db.get(ContaBancaria, conta_id) if conta_id else None
    if c is None or c.coligada_id not in alc:
        raise RegraNegocio("Escolha a conta bancária (ou caixa) de onde sai o pagamento")
    return c


def _filial_da(db: Session, filial_id: int, alc: dict) -> Filial:
    f = db.get(Filial, filial_id)
    if f is None or f.id not in _filiais(alc):
        raise HTTPException(404, "Filial não encontrada")
    return f


def incluir_avulso(db: Session, dia: FluxoDia, usuario: Usuario, alc: dict, dados) -> FluxoItem:
    exigir_aberto(dia)
    f = _filial_da(db, dados.filial_id, alc)
    exigir(alc, f.coligada_id, "incluir")
    if dados.conta_bancaria_id:
        _conta(db, dados.conta_bancaria_id, alc)
    i = FluxoItem(dia_id=dia.id, tipo=AVULSO, situacao=PENDENTE, coligada_id=f.coligada_id, filial_id=f.id,
                  natureza_id=dados.natureza_id, parceiro_id=dados.parceiro_id, conta_bancaria_id=dados.conta_bancaria_id,
                  descricao=dados.descricao, documento=dados.documento, vencimento=dia.data, valor=_q(dados.valor),
                  observacao=dados.observacao, incluido_por_id=usuario.id, incluido_em=datetime.now())
    db.add(i)
    db.flush()
    return i


def alterar(db: Session, item_id: int, alc: dict, dados) -> FluxoItem:
    i, dia = _item(db, item_id, alc)
    exigir_aberto(dia)
    exigir(alc, i.coligada_id, "alterar")
    if i.situacao not in (PENDENTE, AUTORIZADO):
        raise RegraNegocio("Item já pago, adiado ou cancelado não muda")
    campos = dados.model_dump(exclude_unset=True)
    if i.tipo == TITULO:  # título lançado: no fluxo só muda a conta de saída, o valor a pagar hoje e a observação
        campos = {k: v for k, v in campos.items() if k in ("conta_bancaria_id", "valor", "observacao")}
        if "valor" in campos:
            from app.modules.financeiro.models import Titulo
            t = db.get(Titulo, i.titulo_id)
            if _q(campos["valor"]) > _q(t.saldo):
                raise RegraNegocio(f"Valor maior que o saldo do título ({_q(t.saldo)})")
    if campos.get("conta_bancaria_id"):
        _conta(db, campos["conta_bancaria_id"], alc)
    for k, v in campos.items():
        setattr(i, k, _q(v) if k == "valor" else v)
    db.flush()
    return i


def _decidir(i: FluxoItem, usuario: Usuario, situacao: str) -> None:
    i.situacao, i.decidido_por_id, i.decidido_em = situacao, usuario.id, datetime.now()


def autorizar(db: Session, item_id: int, usuario: Usuario, alc: dict, sim: bool = True) -> FluxoItem:
    i, dia = _item(db, item_id, alc)
    exigir_aberto(dia)
    exigir(alc, i.coligada_id, "aprovar")
    if i.situacao not in (PENDENTE, AUTORIZADO):
        raise RegraNegocio("Só item pendente pode ser autorizado")
    _decidir(i, usuario, AUTORIZADO if sim else PENDENTE)
    db.flush()
    return i


def pagar(db: Session, item_id: int, usuario: Usuario, alc: dict) -> FluxoItem:
    """O pagamento de verdade: baixa do título (ou título + baixa, se ainda não estava lançado)."""
    from app.modules.financeiro import service as fin
    from app.modules.financeiro.models import Titulo
    from app.modules.financeiro.schemas import BaixaIn, TituloIn
    i, dia = _item(db, item_id, alc)
    exigir_aberto(dia)
    exigir(alc, i.coligada_id, "aprovar")
    if i.tipo == TRANSFERENCIA or i.situacao not in (PENDENTE, AUTORIZADO):
        raise RegraNegocio("Só pagamento pendente ou autorizado pode ser pago")
    conta = _conta(db, i.conta_bancaria_id, alc)
    exigir(alc, conta.coligada_id, "aprovar")
    resultado = {}
    if i.tipo == AVULSO:
        if not i.parceiro_id or not i.natureza_id:
            raise RegraNegocio("Para lançar o pagamento informe o fornecedor e a categoria (natureza financeira)")
        t = fin.criar_titulo(db, i.filial_id, TituloIn(
            tipo="PAGAR", prefixo="FXD", numero=f"{dia.data:%Y%m%d}-{i.id}", parceiro_id=i.parceiro_id,
            natureza_id=i.natureza_id, conta_prevista_id=conta.id if conta.coligada_id == i.coligada_id else None,
            emissao=dia.data, vencimento=dia.data, valor=i.valor,
            historico=f"Fluxo diário {dia.data:%d/%m/%Y}: {i.descricao}"[:200]))
        i.titulo_id, resultado["titulo_criado"] = t.id, t.id
    else:
        t = db.get(Titulo, i.titulo_id)
    if conta.coligada_id == i.coligada_id:
        b = fin.baixar(db, t, BaixaIn(conta_bancaria_id=conta.id, data=dia.data, valor=i.valor,
                                      historico=f"Fluxo diário {dia.data:%d/%m/%Y}"), usuario.id)
        resultado["baixa"] = b.id
    else:  # paga pela conta de outra empresa do grupo: dívida entre as coligadas (mútuo), como no pagamento intercompany
        from app.modules.tesouraria import service as tes
        op = tes.pagar_por_outra_coligada(db, conta.coligada_id, conta, t, i.valor, dia.data)
        resultado["pagamento_intercompany"] = op.id
    i.resultado = json.dumps(resultado)
    _decidir(i, usuario, PAGO)
    db.flush()
    return i


def adiar(db: Session, item_id: int, usuario: Usuario, alc: dict, para: date, motivo: str) -> FluxoItem:
    i, dia = _item(db, item_id, alc)
    exigir_aberto(dia)
    exigir(alc, i.coligada_id, "aprovar")
    if i.situacao not in (PENDENTE, AUTORIZADO):
        raise RegraNegocio("Só item pendente ou autorizado pode ser adiado")
    if para <= dia.data:
        raise RegraNegocio("Adie para uma data depois deste dia")
    i.adiado_para, i.observacao = para, f"Adiado para {para:%d/%m/%Y}: {motivo}"[:500]
    _decidir(i, usuario, ADIADO)
    if i.tipo == AVULSO:  # não lançado ainda: o item reaparece no dia escolhido
        destino = dia_por_data(db, para) or FluxoDia(data=para, estado=ABERTO, aberto_por_id=usuario.id,
                                                     aberto_em=datetime.now())
        if destino.id is None:
            db.add(destino)
            db.flush()
        if destino.estado == ABERTO:
            db.add(FluxoItem(dia_id=destino.id, tipo=AVULSO, situacao=PENDENTE, coligada_id=i.coligada_id,
                             filial_id=i.filial_id, natureza_id=i.natureza_id, parceiro_id=i.parceiro_id,
                             conta_bancaria_id=i.conta_bancaria_id, descricao=i.descricao, documento=i.documento,
                             vencimento=i.vencimento, valor=i.valor, observacao=f"Adiado de {dia.data:%d/%m/%Y}",
                             incluido_por_id=usuario.id, incluido_em=datetime.now()))
    db.flush()  # título lançado volta sozinho: continua pendente e é importado no dia em que vencer de novo
    return i


def cancelar(db: Session, item_id: int, usuario: Usuario, alc: dict, motivo: str) -> FluxoItem:
    i, dia = _item(db, item_id, alc)
    exigir_aberto(dia)
    exigir(alc, i.coligada_id, "aprovar" if i.tipo == TITULO else "alterar")
    if i.situacao not in (PENDENTE, AUTORIZADO):
        raise RegraNegocio("Só item pendente ou autorizado pode ser retirado do dia")
    i.observacao = f"Retirado do dia: {motivo}"[:500]
    _decidir(i, usuario, CANCELADO)
    db.flush()
    return i


# ---- transferências ---------------------------------------------------------------------------------------------

def transferir(db: Session, dia: FluxoDia, usuario: Usuario, alc: dict, dados) -> FluxoItem:
    """Mesma empresa: transferência bancária. Entre empresas, conforme a escolha:
    - CAIXA: só movimentação de caixa — sai de uma, entra na outra, cada lado contra a conta contábil de
      transferências entre coligadas (parâmetro TRANSFERENCIAS_COLIGADAS), sem dívida;
    - EMPRESTIMO: mútuo — além do dinheiro, nasce o a receber na que empresta e o a pagar na que recebe."""
    from app.modules.contabil import service as contabil
    from app.modules.financeiro import service as fin
    from app.modules.financeiro.schemas import MovimentoIn, TransferenciaIn
    exigir_aberto(dia)
    de, para = _conta(db, dados.conta_origem_id, alc), _conta(db, dados.conta_destino_id, alc)
    if de.id == para.id:
        raise RegraNegocio("Conta de origem e destino devem ser diferentes")
    exigir(alc, de.coligada_id, "aprovar")
    exigir(alc, para.coligada_id, "aprovar")
    valor = _q(dados.valor)
    hist = (dados.historico or f"Transferência {de.descricao} → {para.descricao}")[:200]
    mesma = de.coligada_id == para.coligada_id
    modalidade = None if mesma else dados.modalidade
    if not mesma and modalidade not in (CAIXA, EMPRESTIMO):
        raise RegraNegocio("Entre empresas diferentes escolha: movimentação de caixa ou empréstimo entre coligadas")
    filial = de.filial_id or db.scalar(select(Filial.id).where(Filial.coligada_id == de.coligada_id).order_by(Filial.codigo))
    item = FluxoItem(dia_id=dia.id, tipo=TRANSFERENCIA, situacao=PAGO, coligada_id=de.coligada_id, filial_id=filial,
                     conta_bancaria_id=de.id, conta_destino_id=para.id, modalidade=modalidade, descricao=hist,
                     valor=valor, observacao=dados.observacao, incluido_por_id=usuario.id, incluido_em=datetime.now(),
                     decidido_por_id=usuario.id, decidido_em=datetime.now())
    db.add(item)
    db.flush()
    if mesma:
        movs = fin.transferir(db, TransferenciaIn(conta_origem_id=de.id, conta_destino_id=para.id, data=dia.data,
                                                  valor=valor, historico=hist), de.coligada_id, de.filial_id, usuario.id)
        resultado = {"saida": movs[0].id, "entrada": movs[1].id}
    elif modalidade == EMPRESTIMO:
        from app.modules.tesouraria import service as tes
        resultado = tes._mutuo_transferencia(db, de, para, valor, dia.data, f"Fluxo diário: {hist}", item.id)
    else:
        contas = {}
        for c in (de, para):
            contas[c.id] = contabil.conta_parametro(db, c.coligada_id, PARAM_TRANSFERENCIA)
            from app.modules.modulos_empresa import service as modulos  # claude-2
            if c.conta_contabil_id and not contas[c.id] and modulos.contabil_ativo(db, coligada_id=c.coligada_id):  # claude-2
                raise RegraNegocio("Para movimentar caixa entre empresas sem empréstimo, a contabilidade precisa da "
                                   f"conta {PARAM_TRANSFERENCIA} nos parâmetros contábeis de cada empresa. "
                                   "Cadastre-a ou registre como empréstimo entre coligadas")
        saida = fin.lancar_movimento(db, MovimentoIn(conta_bancaria_id=de.id, data=dia.data, tipo="DEBITO", valor=valor,
                                                     historico=hist, conta_contabil_id=contas[de.id]),
                                     de.coligada_id, de.filial_id, usuario.id)
        entrada = fin.lancar_movimento(db, MovimentoIn(conta_bancaria_id=para.id, data=dia.data, tipo="CREDITO",
                                                       valor=valor, historico=hist, conta_contabil_id=contas[para.id]),
                                       para.coligada_id, para.filial_id, usuario.id)
        saida.origem = entrada.origem = "FLUXO_COLIGADAS"
        resultado = {"saida": saida.id, "entrada": entrada.id}
    item.resultado = json.dumps(resultado)
    db.flush()
    return item


# ---- fechamento, cópia e histórico ------------------------------------------------------------------------------

def fechar(db: Session, dia: FluxoDia, usuario: Usuario, alc: dict, observacao: str | None) -> FluxoDia:
    exigir_aberto(dia)
    for cid in alc:
        exigir(alc, cid, "aprovar")
    itens = list(db.scalars(select(FluxoItem).where(FluxoItem.dia_id == dia.id)))
    _sincronizar_titulos(db, itens)
    autorizados = [i for i in itens if i.situacao == AUTORIZADO]
    if autorizados:
        raise RegraNegocio(f"{len(autorizados)} pagamento(s) autorizado(s) ainda sem baixa: pague ou adie antes de fechar")
    pagos = [i for i in itens if i.situacao == PAGO]
    por = lambda campo: defaultdict(Decimal)  # noqa: E731
    tot_col, tot_fil, tot_nat, tot_conta = por(0), por(0), por(0), por(0)
    for i in pagos:
        if i.tipo == TRANSFERENCIA:
            continue
        tot_col[i.coligada_id] += i.valor
        tot_fil[i.filial_id] += i.valor
        tot_nat[i.natureza_id or 0] += i.valor
        tot_conta[i.conta_bancaria_id or 0] += i.valor
    resumo = {
        "pago_total": float(sum(tot_col.values(), Decimal(0))),
        "por_empresa": {str(k): float(v) for k, v in tot_col.items()},
        "por_filial": {str(k): float(v) for k, v in tot_fil.items()},
        "por_categoria": {str(k): float(v) for k, v in tot_nat.items()},
        "por_conta": {str(k): float(v) for k, v in tot_conta.items()},
        "transferencias": [{"de": i.conta_bancaria_id, "para": i.conta_destino_id, "modalidade": i.modalidade,
                            "valor": float(i.valor), "descricao": i.descricao} for i in pagos if i.tipo == TRANSFERENCIA],
        "pagamentos": [{"empresa": i.coligada_id, "filial": i.filial_id, "categoria": i.natureza_id,
                        "fornecedor": item_saida(db, i, dia.data)["parceiro"], "descricao": i.descricao,
                        "documento": i.documento, "conta": i.conta_bancaria_id, "valor": float(i.valor)}
                       for i in pagos if i.tipo != TRANSFERENCIA],
        "pendentes": len([i for i in itens if i.situacao == PENDENTE]),
        "adiados": len([i for i in itens if i.situacao == ADIADO]),
        "contas": _saldos(db, dia.data, list(alc)),
    }
    dia.resumo, dia.observacao = json.dumps(resumo, default=str), observacao
    dia.estado, dia.fechado_por_id, dia.fechado_em = FECHADO, usuario.id, datetime.now()
    db.flush()
    return dia


def copiar(db: Session, dia: FluxoDia, origem: date, usuario: Usuario, alc: dict) -> int:
    """Traz os pagamentos não lançados de outro dia como sugestão (os títulos já entram sozinhos)."""
    exigir_aberto(dia)
    od = dia_por_data(db, origem)
    if od is None:
        raise RegraNegocio(f"Não há fluxo em {origem:%d/%m/%Y}")
    n = 0
    for i in db.scalars(select(FluxoItem).where(FluxoItem.dia_id == od.id, FluxoItem.tipo == AVULSO,
                                                FluxoItem.situacao != CANCELADO, FluxoItem.coligada_id.in_(list(alc)))):
        if "incluir" not in alc[i.coligada_id]["acoes"] and "aprovar" not in alc[i.coligada_id]["acoes"]:
            continue
        db.add(FluxoItem(dia_id=dia.id, tipo=AVULSO, situacao=PENDENTE, coligada_id=i.coligada_id, filial_id=i.filial_id,
                         natureza_id=i.natureza_id, parceiro_id=i.parceiro_id, conta_bancaria_id=i.conta_bancaria_id,
                         descricao=i.descricao, documento=i.documento, vencimento=dia.data, valor=i.valor,
                         observacao=f"Copiado de {origem:%d/%m/%Y}", incluido_por_id=usuario.id, incluido_em=datetime.now()))
        n += 1
    db.flush()
    return n


def historico(db: Session, de: date, ate: date, alc: dict) -> list[dict]:
    saida = []
    for d in db.scalars(select(FluxoDia).where(FluxoDia.data >= de, FluxoDia.data <= ate).order_by(FluxoDia.data.desc())):
        itens = list(db.scalars(select(FluxoItem).where(FluxoItem.dia_id == d.id, FluxoItem.coligada_id.in_(list(alc)))))
        pagos = [i for i in itens if i.situacao == PAGO and i.tipo != TRANSFERENCIA]
        saida.append({"data": d.data, "estado": d.estado, "pagamentos": len(pagos),
                      "valor_pago": float(sum((i.valor for i in pagos), Decimal(0))),
                      "transferencias": len([i for i in itens if i.tipo == TRANSFERENCIA]),
                      "pendentes": len([i for i in itens if i.situacao in (PENDENTE, AUTORIZADO)]),
                      "fechado_em": d.fechado_em})
    return saida


# ---- conversa do dia ------------------------------------------------------------------------------------------

def mensagens(db: Session, dia: FluxoDia) -> list[dict]:
    nomes = {}
    saida = []
    for m in db.scalars(select(FluxoMensagem).where(FluxoMensagem.dia_id == dia.id).order_by(FluxoMensagem.id)):
        if m.autor_id not in nomes:
            nomes[m.autor_id] = db.get(Usuario, m.autor_id).nome
        saida.append({"id": m.id, "autor": nomes[m.autor_id], "autor_id": m.autor_id, "texto": m.texto,
                      "item_id": m.item_id, "criada_em": m.criada_em})
    return saida


def enviar_mensagem(db: Session, dia: FluxoDia, usuario: Usuario, texto: str, item_id: int | None) -> FluxoMensagem:
    from sqlalchemy import func
    from app.modules.comunicacao.service import emails_mencionados
    from app.modules.workflow.notificacoes import notificar
    texto = texto.strip()
    if not texto:
        raise RegraNegocio("Escreva a mensagem")
    m = FluxoMensagem(dia_id=dia.id, item_id=item_id, autor_id=usuario.id, texto=texto[:4000], criada_em=datetime.now())
    db.add(m)
    db.flush()
    for email in emails_mencionados(texto):
        u = db.scalar(select(Usuario).where(func.lower(Usuario.email) == email, Usuario.ativo))
        if u is None or u.id == usuario.id:
            continue
        try:
            alcance(db, u)
        except HTTPException:
            raise RegraNegocio(f"@{email} não tem acesso ao fluxo de caixa diário") from None
        notificar(db, u.id, "FLUXO_DIARIO", f"{usuario.nome} mencionou você no fluxo de {dia.data:%d/%m/%Y}"[:150],
                  texto[:500], link=f"/financeiro/fluxo-diario?data={dia.data.isoformat()}")
    return m
