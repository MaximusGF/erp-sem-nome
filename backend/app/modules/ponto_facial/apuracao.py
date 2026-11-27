"""claude-2 — Jornada do ponto pelo rosto: atrasos, horas a mais e banco de horas, dia a dia e por área.

Usa o mesmo motor da apuração da folha (`folha.ponto.apurar_dia`), com a escala de cada colaborador (Pessoas › Escalas
e jornadas): a tolerância por marcação e a diária (CLT art. 58 §1º), o limite de 2 horas a mais por dia (art. 59) e o
banco de horas quando a escala tem banco. As batidas são as do tablet e os reajustes já deferidos.

É uma PRÉVIA para o RH e o gestor acompanharem no dia: a apuração oficial do mês continua sendo a da folha. Com o relógio
SIMULADO do piloto, as batidas não entram na base legal do ponto (ver `folha.v10_ponto._confirmar`).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from app.modules.folha import ponto as motor
from app.modules.folha.models import Funcionario
from app.modules.ponto_facial import jornada

VALIDAS = ("REGISTRADA", "DEFERIDA")  # rosto no tablet ou reajuste já aprovado pelo RH


def horario(minutos: int) -> str:
    """180 → '3h00'; -15 → '-0h15'."""
    sinal = "-" if minutos < 0 else ""
    m = abs(int(minutos))
    return f"{sinal}{m // 60}h{m % 60:02d}"


def _batidas(db: Session, f: Funcionario, dia: date) -> list[datetime]:
    bs = jornada.batidas(db, f, dia)
    horas = [b["hora"] for t, b in bs.items() if t != "EXTRAS" and b.get("hora") and b.get("estado") in VALIDAS]
    horas += bs.get("EXTRAS", {}).get("lista", [])
    return sorted(horas)


def dia(db: Session, f: Funcionario, d: date, feriados: set[date] | None = None, ate: datetime | None = None) -> dict:
    """Resultado do dia em minutos. `ate`: conta o trecho aberto até essa hora (para avisar na hora da batida)."""
    escala = motor.escala_vigente(db, f.id, d)
    if escala is None:
        return {"data": d, "sem_jornada": True}
    fer = feriados if feriados is not None else motor._feriados(db, d.year)
    previsto = motor.jornada_do_dia(escala, d, fer)
    batidas = _batidas(db, f, d)
    if ate is not None and len(batidas) % 2:
        batidas = batidas + [ate]
    r = motor.apurar_dia(d, previsto, batidas, escala, fer, None)
    if d >= date.today() and ate is None:  # hoje ainda não acabou: não conta falta nem saída antecipada
        r["falta"] = False
        if not batidas or len(batidas) % 2:
            r["atraso"] = r["debito"] = 0
    entrada_atrasada = 0
    if previsto and batidas:
        entrada_atrasada = max(0, int((batidas[0] - previsto[0]).total_seconds() // 60))
        if entrada_atrasada <= escala.tolerancia_minutos:
            entrada_atrasada = 0
    return {"data": d, "sem_jornada": False, "escala": escala.descricao, "banco": escala.banco_horas,
            "previsto": r["previsto"], "trabalhado": r["trabalhado"], "descanso": r["descanso"], "falta": r["falta"],
            "atraso": r["atraso"] + r["debito"], "extra": r["he50"] + r["he100"] + r["credito"],
            "acima_limite": r["he_acima_limite"], "entrada_atrasada": entrada_atrasada, "batidas": len(batidas),
            "saldo": (r["he50"] + r["he100"] + r["credito"]) - (r["atraso"] + r["debito"])}


def periodo(db: Session, f: Funcionario, de: date, ate: date) -> dict:
    """Soma do período (até hoje) e os dias com atraso ou acima do limite."""
    fer: dict[int, set[date]] = {}
    tot = {"previsto": 0, "trabalhado": 0, "atraso": 0, "extra": 0, "acima_limite": 0, "faltas": 0, "atrasos": 0,
           "dias_previstos": 0, "dias_no_horario": 0, "saldo": 0}
    dias, escala, banco, sem_jornada = [], None, False, True
    d = de
    while d <= min(ate, date.today()):
        r = dia(db, f, d, fer.setdefault(d.year, motor._feriados(db, d.year)))
        if not r["sem_jornada"]:
            sem_jornada, escala, banco = False, r["escala"], r["banco"]
            for k in ("previsto", "trabalhado", "atraso", "extra", "acima_limite", "saldo"):
                tot[k] += r[k]
            if r["previsto"]:
                tot["dias_previstos"] += 1
                tot["faltas"] += 1 if r["falta"] else 0
                if not r["falta"] and r["batidas"]:
                    tot["dias_no_horario"] += 0 if r["entrada_atrasada"] else 1
            if r["entrada_atrasada"] or r["atraso"]:
                tot["atrasos"] += 1
            if r["atraso"] or r["acima_limite"] or r["falta"] or r["entrada_atrasada"]:
                dias.append(r)
        d += timedelta(days=1)
    presentes = tot["dias_previstos"] - tot["faltas"]
    return {**tot, "sem_jornada": sem_jornada, "escala": escala, "banco": banco, "dias": dias,
            "pontualidade": round(100 * tot["dias_no_horario"] / presentes, 1) if presentes else None,
            "absenteismo": round(100 * tot["faltas"] / tot["dias_previstos"], 1) if tot["dias_previstos"] else None}


def aviso_na_batida(db: Session, f: Funcionario, tipo: str, hora: datetime) -> tuple[str | None, bool, str | None]:
    """(texto para o tablet, alerta em vermelho, tipo do aviso ao colaborador/gestor: ATRASO | HE_ACIMA_LIMITE | None)."""
    r = dia(db, f, hora.date(), ate=hora)
    if r["sem_jornada"] or not r["previsto"]:
        return None, False, None
    destino = "vai para o banco de horas" if r["banco"] else "conta como hora extra"
    if tipo == "ENTRADA" and r["entrada_atrasada"]:
        desconto = "sai do banco de horas" if r["banco"] else "conta como atraso"
        return f"Entrada com {horario(r['entrada_atrasada'])} de atraso: {desconto}.", True, "ATRASO"
    if tipo in ("SAIDA", "EXTRA") and r["acima_limite"]:
        return (f"Você passou {horario(r['extra'])} da jornada de hoje, acima do limite de 2h por dia. "
                "Fale com o seu gestor."), True, "HE_ACIMA_LIMITE"
    if tipo in ("SAIDA", "EXTRA") and r["extra"]:
        return f"Você passou {horario(r['extra'])} da jornada de hoje: {destino}.", True, None
    if tipo == "SAIDA" and r["atraso"]:
        return f"Faltaram {horario(r['atraso'])} para completar a jornada de hoje.", True, "ATRASO"
    return None, False, None


def avisar(db: Session, f: Funcionario, d: date, tipo: str, texto: str) -> None:
    """Reaproveita o aviso de divergência do ponto oficial (`folha.v10_ponto.AvisoPonto`, um por pessoa+dia+tipo):
    avisa o colaborador e quem aprova os pedidos dele (gestor imediato → responsável da área → RH)."""
    from sqlalchemy import select
    from app.modules.folha import gestor_imediato
    from app.modules.folha.v10_ponto import AvisoPonto
    from app.modules.workflow import notificacoes
    if db.scalar(select(AvisoPonto.id).where(AvisoPonto.funcionario_id == f.id, AvisoPonto.data == d,
                                             AvisoPonto.tipo == tipo)):
        return
    colaborador = gestor_imediato.usuario_do_funcionario(db, f.id)
    db.add(AvisoPonto(funcionario_id=f.id, data=d, tipo=tipo, usuario_id=colaborador))
    titulo = f"{'Atraso' if tipo == 'ATRASO' else 'Jornada acima do limite'} em {d:%d/%m/%Y}"
    if colaborador:
        notificacoes.notificar(db, colaborador, "PONTO", titulo, f"{texto} Confira em Minha jornada.",
                               "/meu-espaco/jornada", chave=f"ponto:{f.id}:{d}:{tipo}")
    quem = gestor_imediato.aprovador(db, f, excluir_usuario=colaborador)
    if quem["usuario_id"]:
        notificacoes.notificar(db, quem["usuario_id"], "PONTO", f"{f.nome}: {titulo.lower()}", texto,
                               "/folha/ponto-facial/minha-area", chave=f"ponto-gestor:{f.id}:{d}:{tipo}")
    db.flush()
