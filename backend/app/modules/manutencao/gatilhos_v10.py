"""V10 AUT-030 / V10-SUP-01 — gatilho de manutenção por uso e por incidentes (além do calendário).

* Leitura de contador (horímetro/ciclos/km) por equipamento, digitada ou importada: não pode ser menor que a anterior.
* Plano ATIVO com `gatilho_uso_intervalo`: quando o contador avança o intervalo desde a última OS por uso, gera uma
  única OS preventiva (enquanto houver OS aberta do plano, nova leitura não gera outra).
* Incidentes: `LIMITE_PARADAS` paradas não planejadas do equipamento em `JANELA_DIAS` dias geram uma OS PREDITIVA
  para avaliação técnica (uma por vez enquanto houver OS preditiva aberta).
Sensores/IoT de vibração dependem de contratação externa; aqui a entrada é a leitura registrada.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio
from app.modules.core.service import proximo_numero
from app.modules.manutencao import service as svc
from app.modules.manutencao.models import (
    Equipamento, LeituraEquipamento, OrdemManutencao, ParadaEquipamento, PlanoPreventivo,
)

LIMITE_PARADAS, JANELA_DIAS = 3, 30


def ultima_leitura(db: Session, equipamento_id: int) -> LeituraEquipamento | None:
    return db.scalar(select(LeituraEquipamento).where(LeituraEquipamento.equipamento_id == equipamento_id)
                     .order_by(LeituraEquipamento.valor.desc(), LeituraEquipamento.id.desc()).limit(1))


def registrar_leitura(db: Session, filiais: list[int], equipamento_id: int, dados, usuario_id: int | None):
    e = svc.equipamento_da_filial(db, equipamento_id, filiais)
    if dados.data > date.today():
        raise RegraNegocio("Leitura com data futura")
    ant = ultima_leitura(db, e.id)
    if ant is not None and dados.valor < ant.valor:
        raise RegraNegocio(f"Leitura menor que a anterior ({ant.valor} {ant.unidade.lower()} em {ant.data:%d/%m/%Y}): "
                           "o contador não anda para trás")
    if ant is not None and dados.unidade != ant.unidade:
        raise RegraNegocio(f"A unidade do contador deste equipamento é {ant.unidade.lower()}")
    l = LeituraEquipamento(equipamento_id=e.id, data=dados.data, valor=dados.valor, unidade=dados.unidade,
                           origem=dados.origem, observacao=dados.observacao, registrado_por=usuario_id,
                           criado_em=datetime.now())
    db.add(l)
    db.flush()
    svc.evento(db, "EQUIPAMENTO", e.id, "Leitura", f"{dados.valor} {dados.unidade.lower()} em {dados.data:%d/%m/%Y}",
               e.filial_id, usuario_id)
    gerar_por_uso(db, e, l, ant, usuario_id)
    return l


def gerar_por_uso(db: Session, e: Equipamento, leitura: LeituraEquipamento, anterior: LeituraEquipamento | None,
                  usuario_id: int | None) -> list[OrdemManutencao]:
    criadas = []
    for p in db.scalars(select(PlanoPreventivo).where(
            PlanoPreventivo.equipamento_id == e.id, PlanoPreventivo.status == "ATIVO",
            PlanoPreventivo.gatilho_uso_intervalo.is_not(None))):
        if p.gatilho_uso_unidade != leitura.unidade:
            continue
        if p.leitura_ultima_os is None:  # o intervalo conta a partir da primeira leitura vista com o plano ativo
            p.leitura_ultima_os = anterior.valor if anterior is not None else leitura.valor
        if leitura.valor - p.leitura_ultima_os < p.gatilho_uso_intervalo:
            continue
        if db.scalar(select(OrdemManutencao.id).where(OrdemManutencao.plano_id == p.id,
                                                      OrdemManutencao.status.in_(svc.OS_ABERTAS))) or e.status == "INATIVO":
            continue
        o = svc.os_do_plano(db, p, e, datetime.combine(date.today(), time(8, 0)), usuario_id, origem="PLANO")
        p.leitura_ultima_os = leitura.valor
        svc.evento(db, "ORDEM", o.id, "Gerada", f"OS {o.numero} pelo plano {p.numero}: contador em {leitura.valor} "
                   f"{leitura.unidade.lower()} (intervalo {p.gatilho_uso_intervalo})", o.filial_id, usuario_id)
        svc.evento(db, "PLANO", p.id, "OS gerada por uso", f"OS {o.numero} com a leitura {leitura.valor}", p.filial_id,
                   usuario_id)
        criadas.append(o)
    return criadas


def gerar_por_incidentes(db: Session, limite: int = LIMITE_PARADAS, janela_dias: int = JANELA_DIAS,
                         hoje: datetime | None = None) -> list[OrdemManutencao]:
    """Rotina: equipamento com `limite` paradas por falha na janela ganha uma OS preditiva de avaliação."""
    agora = hoje or datetime.now()
    desde = agora - timedelta(days=janela_dias)
    criadas = []
    for eid, filial_id, n in db.execute(select(ParadaEquipamento.equipamento_id, ParadaEquipamento.filial_id,
                                               func.count(ParadaEquipamento.id)).where(
            ParadaEquipamento.tipo == "NAO_PLANEJADA", ParadaEquipamento.status != "CANCELADA",
            ParadaEquipamento.inicio >= desde).group_by(ParadaEquipamento.equipamento_id,
                                                         ParadaEquipamento.filial_id)):
        if n < limite:
            continue
        e = db.get(Equipamento, eid)
        if e is None or e.status == "INATIVO":
            continue
        if db.scalar(select(OrdemManutencao.id).where(
                OrdemManutencao.equipamento_id == eid, OrdemManutencao.tipo == "PREDITIVA",
                OrdemManutencao.origem == "INCIDENTES", OrdemManutencao.status.in_(svc.OS_ABERTAS)).limit(1)):
            continue
        inicio = datetime.combine(agora.date(), time(8, 0))
        o = OrdemManutencao(filial_id=filial_id, numero=proximo_numero(db, filial_id, "MAN-OS"), tipo="PREDITIVA",
                            origem="INCIDENTES", equipamento_id=eid, prioridade="ALTA",
                            descricao_servico=f"Avaliação técnica: {n} paradas por falha do equipamento {e.codigo} "
                                              f"em {janela_dias} dias",
                            equipe_designada="Manutenção", inicio_previsto=inicio, fim_previsto=inicio + timedelta(hours=4),
                            status="ABERTA", valor_terceiros=ZERO)
        db.add(o)
        db.flush()
        svc.evento(db, "ORDEM", o.id, "Gerada", f"OS preditiva {o.numero}: {n} paradas em {janela_dias} dias",
                   filial_id, None)
        criadas.append(o)
    return criadas
