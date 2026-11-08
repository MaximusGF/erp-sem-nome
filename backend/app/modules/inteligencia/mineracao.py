"""Mineração de processos (INT-006) sobre os eventos já registrados pelo ERP — sem tabela paralela.

Processos e fontes:
- P2P (compras): eventos de compras (`cmp_eventos`) agrupados pela requisição (case id = requisição);
- DOMINIO: eventos de domínio do outbox (`int_eventos_saida`) agrupados pelo agregado.
Para cada caso: sequência de atividades com horário, duração entre etapas em horas corridas e em horas úteis
(calendário corporativo), variante (caminho), desvio do modelo aprovado (atividade fora de ordem ou faltando) e
casos ainda abertos marcados — o viés de casos abertos fica explícito na cobertura.
"""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

MODELOS = {
    "P2P": ["Criada", "Submetida", "Aprovada", "Cotação", "Ordem emitida", "Recebimento", "Nota", "Liquidada"],
}
FINAIS = {"P2P": ("Liquidada", "Encerrada", "Cancelada", "Recebida")}


def _horas_uteis(db: Session, ini: datetime, fim: datetime) -> float:
    from app.modules.corporativo.service import eh_dia_util
    if fim <= ini:
        return 0.0
    total, cur, cache = 0.0, ini, {}
    while cur < fim:
        prox = min(fim, datetime.combine(cur.date() + timedelta(days=1), datetime.min.time()))
        d = cur.date()
        if d not in cache:
            try:
                cache[d] = eh_dia_util(db, None, d)
            except Exception:  # noqa: BLE001
                cache[d] = True
        if cache[d]:
            total += (prox - cur).total_seconds() / 3600
        cur = prox
    return round(total, 2)


def _casos(db: Session, processo: str, inicio: date, fim: date) -> dict[str, list[dict]]:
    casos: dict[str, list[dict]] = defaultdict(list)
    ini_dt, fim_dt = datetime.combine(inicio, datetime.min.time()), datetime.combine(fim + timedelta(days=1), datetime.min.time())
    if processo == "P2P":
        from app.modules.compras.models_p2p import EventoCompras
        for e in db.scalars(select(EventoCompras).where(EventoCompras.requisicao_id.is_not(None), EventoCompras.data_hora >= ini_dt,
                                                        EventoCompras.data_hora < fim_dt).order_by(EventoCompras.data_hora, EventoCompras.id)):
            casos[f"REQ-{e.requisicao_id}"].append({"atividade": e.acao, "em": e.data_hora, "ator": e.usuario_id, "documento": e.documento_tipo})
    else:
        from app.modules.integracoes.models import EventoSaida
        for e in db.scalars(select(EventoSaida).where(EventoSaida.criado_em >= ini_dt, EventoSaida.criado_em < fim_dt)
                            .order_by(EventoSaida.criado_em, EventoSaida.id)):
            agregado = e.chave_agregado.rsplit(":v", 1)[0]
            casos[agregado].append({"atividade": e.tipo, "em": e.criado_em, "ator": None, "documento": agregado.split(":")[0]})
    return casos


def _normalizar(processo: str, atividade: str) -> str:
    if processo != "P2P":
        return atividade
    a = atividade.lower()
    for chave, nome in (("criad", "Criada"), ("submet", "Submetida"), ("aprova", "Aprovada"), ("cota", "Cotação"), ("rfq", "Cotação"),
                        ("adjudic", "Cotação"), ("ordem", "Ordem emitida"), ("oc ", "Ordem emitida"), ("receb", "Recebimento"),
                        ("nota", "Nota"), ("liquid", "Liquidada"), ("cancel", "Cancelada"), ("encerr", "Encerrada")):
        if chave in a:
            return nome
    return atividade


def analisar(db: Session, processo: str, inicio: date, fim: date, limite_casos: int = 2000) -> dict:
    processo = processo.upper()
    casos = _casos(db, processo, inicio, fim)
    modelo = MODELOS.get(processo)
    variantes, duracoes, desvios, linhas = Counter(), defaultdict(list), [], []
    abertos = 0
    for case_id, eventos in list(casos.items())[:limite_casos]:
        seq = []
        for e in eventos:
            nome = _normalizar(processo, e["atividade"])
            if not seq or seq[-1]["atividade"] != nome:
                seq.append({**e, "atividade": nome})
        caminho = " → ".join(x["atividade"] for x in seq)
        variantes[caminho] += 1
        for a, b in zip(seq, seq[1:]):
            duracoes[f"{a['atividade']} → {b['atividade']}"].append(((b["em"] - a["em"]).total_seconds() / 3600, _horas_uteis(db, a["em"], b["em"])))
        aberto = processo in FINAIS and seq and seq[-1]["atividade"] not in FINAIS[processo]
        abertos += 1 if aberto else 0
        if modelo:
            idx = [modelo.index(x["atividade"]) for x in seq if x["atividade"] in modelo]
            fora_ordem = any(b < a for a, b in zip(idx, idx[1:]))
            pulou = [m for m in modelo[:max(idx) + 1] if m not in {x["atividade"] for x in seq}] if idx else []
            if fora_ordem or pulou:
                desvios.append({"case_id": case_id, "fora_de_ordem": fora_ordem, "etapas_puladas": pulou})
        linhas.append({"case_id": case_id, "variante": caminho, "inicio": seq[0]["em"] if seq else None, "fim": seq[-1]["em"] if seq else None,
                       "eventos": len(eventos), "aberto": bool(aberto)})
    etapas = [{"transicao": k, "casos": len(v), "media_horas": round(sum(x[0] for x in v) / len(v), 2),
               "media_horas_uteis": round(sum(x[1] for x in v) / len(v), 2)} for k, v in duracoes.items()]
    etapas.sort(key=lambda x: -x["media_horas_uteis"])
    return {"processo": processo, "periodo": {"inicio": inicio, "fim": fim}, "casos": len(casos), "casos_abertos": abertos,
            "cobertura": {"casos_analisados": min(len(casos), limite_casos), "aviso_vies": "Casos abertos ainda não terminaram: durações finais subestimadas" if abertos else None},
            "variantes": [{"caminho": c, "casos": n} for c, n in variantes.most_common(20)], "etapas": etapas,
            "desvios": desvios[:200], "modelo_aprovado": modelo, "casos_detalhe": linhas[:300], "atualizado_em": datetime.now()}
