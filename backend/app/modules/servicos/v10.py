"""V10 — Serviços: motivo do chamado e sugestão de solução (AUT-011), busca por série (AUT-011), reincidência na
abertura e histórico do item na triagem (V10-SER-01) e indicador de reincidência (V10-SER-05).

Tudo aqui é leitura ou marcação: não muda alçada, SLA nem a decisão de cobertura (continua humana na triagem).
"""
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.servicos.models import Chamado, Garantia, OrdemServico

MOTIVOS = {
    "DEFEITO_FABRICA": "Defeito de fabricação",
    "AVARIA_TRANSPORTE": "Avaria no transporte/entrega",
    "MONTAGEM_INSTALACAO": "Problema de montagem ou instalação",
    "ACABAMENTO": "Acabamento, cor ou medida divergente",
    "PECA_FALTANTE": "Peça ou componente faltante",
    "MAU_USO": "Uso inadequado / manutenção",
    "DUVIDA_USO": "Dúvida de uso ou conservação",
    "OUTRO": "Outro motivo",
}
REINCIDENCIA_DIAS = 90
LIMITE_REINCIDENCIA = 3  # ocorrências do mesmo item/série na janela (usado pelo indicador)
FECHADOS_NAO_CONTAM = ("CANCELADO",)


def validar_motivo(codigo: str | None) -> None:
    if codigo and codigo not in MOTIVOS:
        raise RegraNegocio(f"Motivo inválido: use {', '.join(MOTIVOS)}")


def _mesmo_item(c: Chamado):
    """Critério de "mesmo item": a série, quando há; senão produto + cliente."""
    if c.numero_serie:
        return Chamado.numero_serie == c.numero_serie
    if c.produto_id:
        return (Chamado.produto_id == c.produto_id) & (Chamado.cliente_id == c.cliente_id)
    return None


def anteriores_do_item(db: Session, c: Chamado, dias: int | None = None) -> list[Chamado]:
    crit = _mesmo_item(c)
    if crit is None:
        return []
    st = select(Chamado).where(crit, Chamado.coligada_id == c.coligada_id, Chamado.id != (c.id or 0),
                               Chamado.estado.not_in(FECHADOS_NAO_CONTAM))
    if dias:
        st = st.where(Chamado.aberto_em >= (c.aberto_em or datetime.now()) - timedelta(days=dias))
    return list(db.scalars(st.order_by(Chamado.aberto_em.desc(), Chamado.id.desc())))


def marcar_reincidencia(db: Session, c: Chamado) -> None:
    """Na abertura: mesmo item/série em até 90 dias liga ao chamado anterior e nasce reincidente."""
    ant = anteriores_do_item(db, c, REINCIDENCIA_DIAS)
    if ant:
        c.reincidente, c.chamado_anterior_id = True, ant[0].id
        from app.modules.servicos.service import evento
        evento(db, c, "INTERACAO", f"Reincidência: o chamado {ant[0].numero} ({ant[0].aberto_em:%d/%m/%Y}) é do mesmo item"
                                   f" — {len(ant)} ocorrência(s) em {REINCIDENCIA_DIAS} dias")


def historico_do_item(db: Session, c: Chamado) -> dict:
    ant = anteriores_do_item(db, c)
    ids = [x.id for x in ant]
    os_ = list(db.scalars(select(OrdemServico).where(OrdemServico.chamado_id.in_(ids)).order_by(OrdemServico.id.desc()))) if ids else []
    return {"reincidente": c.reincidente, "chamado_anterior_id": c.chamado_anterior_id,
            "chamados": [{"id": x.id, "numero": x.numero, "aberto_em": x.aberto_em, "assunto": x.assunto, "estado": x.estado,
                          "motivo_codigo": x.motivo_codigo, "resolucao": x.resolucao} for x in ant[:20]],
            "ordens": [{"id": o.id, "numero": o.numero, "tipo": o.tipo, "estado": o.estado, "chamado_id": o.chamado_id} for o in os_[:20]]}


def sugestoes_solucao(db: Session, coligada_id: int, produto_id: int | None, motivo_codigo: str | None, limite: int = 3) -> list[dict]:
    """As últimas soluções registradas em chamados resolvidos do mesmo produto (e motivo, quando informado)."""
    if not produto_id:
        raise RegraNegocio("Informe o produto para sugerir soluções")
    validar_motivo(motivo_codigo)
    st = select(Chamado).where(Chamado.coligada_id == coligada_id, Chamado.produto_id == produto_id,
                               Chamado.resolucao.is_not(None), Chamado.estado.in_(("RESOLVIDO", "ENCERRADO")))
    if motivo_codigo:
        st = st.where(Chamado.motivo_codigo == motivo_codigo)
    return [{"chamado_id": x.id, "numero": x.numero, "motivo_codigo": x.motivo_codigo, "assunto": x.assunto, "solucao": x.resolucao,
             "resolvido_em": x.resolvido_em} for x in db.scalars(st.order_by(Chamado.resolvido_em.desc()).limit(limite))]


def buscar_serie(db: Session, coligada_id: int, serie: str) -> dict:
    """Preenche cliente, produto, NF e garantia a partir do número de série (garantia, passaporte ou chamado anterior)."""
    from app.modules.inteligencia.models import PassaporteProduto
    from app.modules.servicos.service import elegibilidade
    serie = (serie or "").strip()
    if not serie:
        raise RegraNegocio("Informe o número de série")
    achado = {"numero_serie": serie, "cliente_id": None, "produto_id": None, "nf_origem_id": None, "fontes": []}
    g = db.scalar(select(Garantia).where(Garantia.coligada_id == coligada_id, Garantia.numero_serie == serie).order_by(Garantia.id.desc()))
    if g is not None:
        achado.update(cliente_id=g.cliente_id, produto_id=g.produto_id)
        achado["fontes"].append("garantia")
    for p in db.scalars(select(PassaporteProduto).where(PassaporteProduto.coligada_id == coligada_id)):
        if (p.rastreio or {}).get("serie") == serie:
            nf = (p.referencias_comerciais or {}).get("nf")
            achado["cliente_id"] = achado["cliente_id"] or p.cliente_id
            achado["produto_id"] = achado["produto_id"] or p.produto_id
            if isinstance(nf, int):
                achado["nf_origem_id"] = nf
            achado["fontes"].append("passaporte")
            break
    ult = db.scalar(select(Chamado).where(Chamado.coligada_id == coligada_id, Chamado.numero_serie == serie).order_by(Chamado.id.desc()))
    if ult is not None:
        achado["cliente_id"] = achado["cliente_id"] or ult.cliente_id
        achado["produto_id"] = achado["produto_id"] or ult.produto_id
        achado["nf_origem_id"] = achado["nf_origem_id"] or ult.nf_origem_id
        achado["fontes"].append("chamado_anterior")
    if not achado["fontes"]:
        raise RegraNegocio("Série desconhecida: preencha cliente, produto e nota manualmente")
    achado["garantia"] = (elegibilidade(db, coligada_id, achado["cliente_id"], achado["produto_id"], None, serie, achado["nf_origem_id"])
                          if achado["cliente_id"] else None)
    return achado


def indicador_reincidencia(db: Session, coligada_id: int, dias: int = 180) -> dict:
    """Reincidência por série/produto-cliente: chamados reincidentes, reabertos e itens que passaram do limite."""
    desde = datetime.now() - timedelta(days=dias)
    chamados = list(db.scalars(select(Chamado).where(Chamado.coligada_id == coligada_id, Chamado.aberto_em >= desde,
                                                     Chamado.estado.not_in(FECHADOS_NAO_CONTAM))))
    grupos: dict[tuple, list[Chamado]] = {}
    for c in chamados:
        chave = ("serie", c.numero_serie) if c.numero_serie else (("produto", c.produto_id, c.cliente_id) if c.produto_id else None)
        if chave:
            grupos.setdefault(chave, []).append(c)
    itens = [{"chave": list(k), "ocorrencias": len(v), "chamados": [c.numero for c in v], "reaberturas": sum(c.reaberturas for c in v),
              "acima_do_limite": len(v) >= LIMITE_REINCIDENCIA}
             for k, v in grupos.items() if len(v) > 1 or any(c.reaberturas for c in v)]
    itens.sort(key=lambda i: (-i["ocorrencias"], -i["reaberturas"]))
    total = len(chamados)
    reinc = sum(1 for c in chamados if c.reincidente)
    return {"janela_dias": dias, "chamados": total, "reincidentes": reinc, "reabertos": sum(1 for c in chamados if c.reaberturas),
            "taxa_reincidencia": round(reinc / total, 4) if total else 0, "limite": LIMITE_REINCIDENCIA, "itens": itens[:50]}


# ---- ordenação do alerta de SLA por criticidade e recorrência (V10-SER-05) -------------------------------------
PESO_PRIORIDADE = {"CRITICA": 40, "ALTA": 30, "MEDIA": 20, "BAIXA": 10}


def pontuar_alerta_sla(c: Chamado, sla: dict) -> dict:
    """Pontuação do alerta: prioridade + violação do prazo + consumo do prazo (criticidade) e reincidência/reaberturas
    (recorrência). Só ordena o painel; não muda prazo, escalonamento nem estado do chamado."""
    criticidade = (PESO_PRIORIDADE.get(c.prioridade, 20) + (50 if sla["violacao_resolucao"] else 0)
                   + (25 if sla["violacao_resposta"] else 0) + min(float(sla["percentual_consumido"]), 100) * 0.3)
    recorrencia = (15 if c.reincidente else 0) + min(c.reaberturas, 3) * 10
    nivel = "CRITICO" if criticidade + recorrencia >= 100 else "ALTO" if criticidade + recorrencia >= 60 else "NORMAL"
    return {"pontuacao": round(criticidade + recorrencia, 1), "criticidade": round(criticidade, 1), "recorrencia": recorrencia,
            "reincidente": bool(c.reincidente), "reaberturas": c.reaberturas, "nivel_alerta": nivel}
