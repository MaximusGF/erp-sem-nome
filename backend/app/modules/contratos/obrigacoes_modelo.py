"""Obrigações em rascunho geradas das cláusulas padrão do contrato (V10 AUT-085).

Quando o contrato vigora, cada cláusula que veio de um modelo com `gera_obrigacao` vira uma obrigação em RASCUNHO
(prazo = início da vigência + N dias do modelo), com o responsável jurídico do contrato. O rascunho não alerta nem
é cumprível até o jurídico revisar e confirmar. Idempotente: não duplica por (contrato, cláusula)."""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.contratos.models import ClausulaContrato, ClausulaModelo, Contrato, Obrigacao

RASCUNHO = "RASCUNHO"


def gerar_rascunhos(db: Session, c: Contrato) -> list[Obrigacao]:
    existentes = {o.clausula for o in db.scalars(select(Obrigacao).where(Obrigacao.contrato_id == c.id))}
    novas = []
    for cl in c.clausulas:
        m = db.get(ClausulaModelo, cl.modelo_id) if cl.modelo_id else None
        if m is None or not m.gera_obrigacao:
            continue
        ref = m.codigo
        if ref in existentes:
            continue
        prazo = c.vigencia_inicio + timedelta(days=m.obrigacao_prazo_dias or 0)
        if c.vigencia_fim and prazo > c.vigencia_fim:
            prazo = c.vigencia_fim
        o = Obrigacao(contrato_id=c.id, clausula=ref, versao=c.versao, obrigacao=(m.obrigacao_texto or m.titulo),
                      responsavel_id=c.responsavel_juridico_id, prazo=prazo,
                      recorrencia=m.obrigacao_recorrencia or "UNICA", estado=RASCUNHO,
                      observacao="Gerada da cláusula padrão; revisar responsável, prazo e evidência")
        db.add(o)
        existentes.add(ref)
        novas.append(o)
    db.flush()
    return novas


def confirmar(db: Session, c: Contrato, o: Obrigacao, responsavel_id: int | None = None,
              prazo: date | None = None) -> Obrigacao:
    from app.modules.contratos.service import validar_obrigacao
    if o.estado != RASCUNHO:
        raise RegraNegocio("Só obrigação em rascunho precisa ser confirmada")
    if responsavel_id:
        o.responsavel_id = responsavel_id
    if prazo:
        o.prazo = prazo
    validar_obrigacao(db, c, o)
    o.estado = "PENDENTE"
    db.flush()
    return o
