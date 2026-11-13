"""claude-2 — V10-FIN-04: título em disputa (contestação) sai da régua e fica sem juros/multa até a decisão.

A abertura e a decisão ficam registradas na ocorrência de cobrança do título. Decisão favorável ao cliente cancela o
saldo contestado? Não: aqui só se retoma ou se mantém a cobrança; ajuste de valor segue pelo fluxo próprio do título.
"""
from datetime import date

from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.financeiro.models import Titulo
from app.modules.financeiro_gestao import service as fg


def abrir(db: Session, t: Titulo, motivo: str, responsavel_id: int, usuario_id: int, data: date | None = None) -> Titulo:
    if t.em_disputa:
        raise RegraNegocio("Título já está em disputa")
    if not (motivo or "").strip():
        raise RegraNegocio("Informe o motivo da contestação")
    data = data or date.today()
    fg.registrar_ocorrencia(db, titulo=t, tipo="OUTRA", descricao=f"[Disputa aberta] {motivo}"[:255], data=data,
                            contato=None, valor_prometido=None, data_promessa=None, proxima_acao=None,
                            acordo_id=None, usuario_id=usuario_id)
    t.em_disputa, t.motivo_disputa, t.responsavel_disputa_id, t.disputa_desde = True, motivo[:255], responsavel_id, data
    db.flush()
    return t


def decidir(db: Session, t: Titulo, decisao: str, observacao: str, usuario_id: int, data: date | None = None) -> Titulo:
    """FAVORAVEL (ao cliente: dívida contestada procede) ou DESFAVORAVEL (cobrança retomada, com a régua e os encargos)."""
    if not t.em_disputa:
        raise RegraNegocio("Título não está em disputa")
    if decisao not in ("FAVORAVEL", "DESFAVORAVEL"):
        raise RegraNegocio("Decisão: FAVORAVEL ou DESFAVORAVEL")
    data = data or date.today()
    fg.registrar_ocorrencia(db, titulo=t, tipo="OUTRA", descricao=f"[Disputa decidida: {decisao}] {observacao}"[:255],
                            data=data, contato=None, valor_prometido=None, data_promessa=None, proxima_acao=None,
                            acordo_id=None, usuario_id=usuario_id)
    t.em_disputa = False
    t.motivo_disputa = None
    db.flush()
    return t
