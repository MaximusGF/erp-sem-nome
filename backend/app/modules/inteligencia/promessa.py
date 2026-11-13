"""Motor de promessa ATP/CTP (INT-004): data estimada por item, explicável e com faixa de incerteza.

- estoque elegível = disponível (sem bloqueado/avariado/quarentena) menos reservas; recebimentos só de OC
  **confirmada** pelo fornecedor (previsão sem confirmação entra só no limite superior da faixa);
- com instalação, soma a capacidade de equipes por dia (parâmetro) descontando instalações já prometidas;
- prazo de transporte por UF de destino (parâmetro) e calendário da filial (dias úteis);
- a data prometida só é aprovada sobre cálculo recente (até 24 h) e cada aprovação versiona a promessa;
  cálculo antigo não é apresentado como firme.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.inteligencia.models import PromessaEntrega

PRAZO_UF_PADRAO = {"AM": 1, "RR": 4, "PA": 6, "AC": 7, "RO": 6, "AP": 7}  # dias úteis a partir de Manaus
PRAZO_OUTRAS_UF = 10
EQUIPES_INSTALACAO_DIA = 3
VALIDADE_CALCULO = timedelta(hours=24)


def _uteis(db: Session, filial_id: int, inicio: date, dias: int) -> date:
    from app.modules.corporativo.service import eh_dia_util
    d, n = inicio, 0
    while n < dias:
        d += timedelta(days=1)
        try:
            if eh_dia_util(db, filial_id, d):
                n += 1
        except Exception:  # noqa: BLE001 — sem calendário: dias corridos
            n += 1
    return d


def calcular(db: Session, p: PromessaEntrega) -> None:
    from app.modules.compras.models import OC_ABERTAS, OrdemCompra
    from app.modules.compras.models_p2p import OrdemCompraItem
    from app.modules.estoque import nucleo, service as estoque
    hoje = date.today()
    fisico = estoque.quantidade_fisica(db, p.produto_id, p.local_id)
    bloqueado = nucleo.quantidade_bloqueada(db, p.produto_id, p.local_id)
    reservado = nucleo.quantidade_reservada(db, p.produto_id, p.local_id)
    elegivel = estoque.quantidade_disponivel(db, p.produto_id, p.local_id)
    falta = max(Decimal(0), Decimal(p.quantidade) - elegivel)
    confirmados, previstos = [], []
    for item, oc in db.execute(select(OrdemCompraItem, OrdemCompra).join(OrdemCompra, OrdemCompra.id == OrdemCompraItem.ordem_id).where(
            OrdemCompraItem.produto_id == p.produto_id, OrdemCompra.local_id == p.local_id, OrdemCompra.status.in_(OC_ABERTAS))):
        saldo = Decimal(item.saldo_pendente or 0)
        if saldo <= 0:
            continue
        data = item.data_prevista or oc.data_prometida
        linha = {"oc": oc.numero, "quantidade": float(saldo), "data": data.isoformat() if data else None}
        (confirmados if oc.confirmacao == "CONFIRMADA" and data else previstos).append((data, saldo, linha))
    confirmados.sort(key=lambda x: x[0])
    previstos.sort(key=lambda x: (x[0] is None, x[0] or hoje))

    def cobrir(lista, falta_):
        acum = Decimal(0)
        for data, saldo, _ in lista:
            acum += saldo
            if acum >= falta_:
                return data
        return None

    if falta == 0:
        disponivel_em, base = hoje, "estoque elegível"
    else:
        disponivel_em = cobrir(confirmados, falta)
        base = "recebimento confirmado" if disponivel_em else None
    pior_suprimento = disponivel_em or cobrir(confirmados + previstos, falta)
    transito = PRAZO_UF_PADRAO.get((p.uf_entrega or "AM").upper(), PRAZO_OUTRAS_UF)
    observacoes = []
    if disponivel_em is None:
        observacoes.append("Sem estoque elegível nem recebimento confirmado que cubra a quantidade: data não pode ser firmada")
    estimada = _uteis(db, p.filial_id, max(disponivel_em, hoje), transito) if disponivel_em else None
    instalacao = None
    if p.com_instalacao and estimada:
        dia = estimada
        for _ in range(60):
            ocupadas = db.scalar(select(func.count()).select_from(PromessaEntrega).where(
                PromessaEntrega.filial_id == p.filial_id, PromessaEntrega.com_instalacao.is_(True),
                PromessaEntrega.data_prometida == dia, PromessaEntrega.id != (p.id or 0))) or 0
            if ocupadas < EQUIPES_INSTALACAO_DIA:
                break
            dia = _uteis(db, p.filial_id, dia, 1)
        instalacao = {"equipes_dia": EQUIPES_INSTALACAO_DIA, "data_instalacao": dia.isoformat()}
        estimada = dia
    maximo = _uteis(db, p.filial_id, max(pior_suprimento, hoje), transito + 3) if pior_suprimento else None
    p.calculo = {"fisico": float(fisico), "bloqueado": float(bloqueado), "reservado": float(reservado), "elegivel": float(elegivel),
                 "falta": float(falta), "suprimento_confirmado": [l for _, _, l in confirmados],
                 "suprimento_previsto_sem_confirmacao": [l for _, _, l in previstos], "base_disponibilidade": base,
                 "transito_dias_uteis": transito, "instalacao": instalacao, "observacoes": observacoes}
    p.data_estimada = estimada
    p.faixa = {"minima": estimada.isoformat() if estimada else None, "maxima": maximo.isoformat() if maximo else None}
    alternativas = []
    if falta > 0 and previstos and not disponivel_em:
        alternativas.append({"opcao": "Confirmar com o fornecedor a OC prevista", "prazo": maximo.isoformat() if maximo else None})
    if falta > 0:
        alternativas.append({"opcao": "Entrega parcial do estoque elegível", "quantidade": float(elegivel),
                             "prazo": _uteis(db, p.filial_id, hoje, transito).isoformat() if elegivel > 0 else None})
    p.alternativas = alternativas
    p.atualizado_em = datetime.now()


def aprovar(db: Session, p: PromessaEntrega, data_prometida: date | None, usuario_id: int, motivo: str | None = None) -> None:
    if datetime.now() - p.atualizado_em > VALIDADE_CALCULO:
        raise RegraNegocio("Cálculo com mais de 24 h: recalcule antes de prometer (prazo obsoleto não é firme)")
    if p.data_estimada is None:
        raise RegraNegocio("Sem data estimada firme (falta estoque/recebimento confirmado): não há o que prometer")
    alvo = data_prometida or p.data_estimada
    if alvo < p.data_estimada:
        raise RegraNegocio(f"A data prometida não pode ser anterior à estimada ({p.data_estimada:%d/%m/%Y})")
    anterior = p.data_prometida
    p.data_prometida, p.aprovada_por_id, p.versao_promessa = alvo, usuario_id, p.versao_promessa + 1
    # claude-2 — V10-COM-04/06: guarda a versão e avisa o cliente quando um prazo já prometido mudou
    from app.modules.inteligencia import prazos
    prazos.registrar_versao(db, p, motivo or "Aprovação da promessa")
    prazos.comunicar_mudanca(db, p, anterior, motivo or "Revisão da promessa de entrega", "Promessa de entrega")
