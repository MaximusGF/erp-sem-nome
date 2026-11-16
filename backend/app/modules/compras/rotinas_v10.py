"""Rotinas agendadas de Compras (V10 pacote A). Chamadas pelo agendador (`app/agendador.py`, bloco do pacote A).

Todas são idempotentes pelos próprios dados: rodar de novo no mesmo dia/mês não duplica nada.

- `scorecards_mensais` (AUT-020): no mês corrente, calcula o scorecard do mês anterior (rascunho CALCULADO ou
  SEM_BASE) para todo fornecedor habilitado/monitorado que ainda não tem scorecard daquele período. Contestação e
  publicação seguem manuais, como antes.
- `reavaliar_fornecedores` (F05): qualificação APROVADA com validade vencendo em até `DIAS_AVISO_VALIDADE` dias abre
  uma reavaliação (nova qualificação EM_AVALIACAO na categoria) e avisa o responsável do ciclo. A homologação atual
  continua valendo até a validade; nada é bloqueado aqui.
"""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

DIAS_AVISO_VALIDADE = 30
ESTADOS_SCORECARD = ("HABILITADO", "EM_MONITORAMENTO", "SOB_ACOMPANHAMENTO")


def mes_anterior(hoje: date | None = None) -> tuple[date, date]:
    hoje = hoje or date.today()
    fim = hoje.replace(day=1) - timedelta(days=1)
    return fim.replace(day=1), fim


def scorecards_mensais(db: Session, hoje: date | None = None) -> dict:
    from app.modules.compras import fornecedor_ciclo as fc
    inicio, fim = mes_anterior(hoje)
    criados = existentes = 0
    for c in db.scalars(select(fc.CicloFornecedor).where(fc.CicloFornecedor.estado.in_(ESTADOS_SCORECARD))):
        if db.scalar(select(fc.Scorecard.id).where(fc.Scorecard.ciclo_id == c.id, fc.Scorecard.periodo_inicio == inicio,
                                                   fc.Scorecard.periodo_fim == fim)):
            existentes += 1
            continue
        fc.calcular(db, None, c, inicio, fim)
        fc._hist(c, None, "SCORECARD_AUTOMATICO", f"{inicio:%m/%Y}")
        criados += 1
    db.flush()
    return {"periodo": f"{inicio:%m/%Y}", "criados": criados, "existentes": existentes}


def reavaliar_fornecedores(db: Session, hoje: date | None = None) -> dict:
    from app.modules.compras import fornecedor_ciclo as fc
    from app.modules.workflow import notificacoes
    hoje = hoje or date.today()
    limite = hoje + timedelta(days=DIAS_AVISO_VALIDADE)
    abertas = 0
    for c in db.scalars(select(fc.CicloFornecedor).where(fc.CicloFornecedor.estado != "BLOQUEADO")):
        andamento = {q.categoria_id for q in c.qualificacoes if q.status in ("EM_AVALIACAO", "AGUARDANDO_QUALIDADE")}
        for q in list(c.qualificacoes):
            if q.status != "APROVADA" or q.validade is None or q.validade > limite or q.categoria_id in andamento:
                continue
            nova = fc.QualificacaoCategoria(
                categoria_id=q.categoria_id, status="EM_AVALIACAO", criterios=[], visitas=[], criada_em=fc.agora(),
                parecer=f"Reavaliação periódica: homologação vale até {q.validade:%d/%m/%Y}")
            c.qualificacoes.append(nova)
            andamento.add(q.categoria_id)
            fc._hist(c, None, "REAVALIACAO_PERIODICA", f"categoria {q.categoria_id} vence {q.validade:%d/%m/%Y}")
            notificacoes.notificar(
                db, c.responsavel_id, "COMPRAS", "Reavaliação de fornecedor aberta",
                f"A homologação do fornecedor {c.fornecedor_id} na categoria {q.categoria_id} vence em "
                f"{q.validade:%d/%m/%Y}: avalie de novo (critérios e documentos) antes do vencimento.",
                "/compras/fornecedores", f"reavaliacao:{c.id}:{q.categoria_id}:{q.validade}")
            abertas += 1
    db.flush()
    return {"reavaliacoes": abertas}
