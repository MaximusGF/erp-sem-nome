"""Rotina da distribuição DF-e por filial e sugestão de ordem de compra para o XML recebido (V10 AUT-056).

- `rodar`: para cada filial com certificado ativo (ou em modo simulado) chama `dfe.consultar_distribuicao`, mas só se
  já passou o intervalo mínimo desde a última consulta (o Ambiente Nacional bloqueia consultas repetidas por consumo
  indevido). Falha de uma filial não derruba as outras.
- `sugerir_oc`: associação SUGERIDA entre o XML de entrada e uma ordem de compra aberta do mesmo fornecedor, por
  xPed e por valor. Não escritura nada nem altera a OC."""
import re
from datetime import datetime, timedelta
from decimal import Decimal

from lxml import etree
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.modules.core.models import Filial
from app.modules.fiscal import certificados, dfe
from app.modules.fiscal.apuracao_models import EntradaXml
from app.modules.fiscal.models import ControleNsu

INTERVALO_MINIMO = timedelta(minutes=65)  # a SEFAZ exige ~1 h após "nenhum documento localizado" (cStat 137)
OC_ABERTAS = ("EMITIDA", "CONFIRMADA", "PARCIAL")


def devida(db: Session, filial: Filial, agora: datetime | None = None) -> bool:
    agora = agora or datetime.now()
    controle = db.get(ControleNsu, filial.id)
    return controle is None or controle.ultima_consulta is None or agora - controle.ultima_consulta >= INTERVALO_MINIMO


def rodar(db: Session, agora: datetime | None = None) -> dict:
    agora = agora or datetime.now()
    resumo = {"consultadas": 0, "puladas_intervalo": 0, "sem_certificado": 0, "erros": 0, "documentos": 0}
    for filial in db.scalars(select(Filial).where(Filial.ativa)):
        if settings.fiscal_sefaz_modo == "REAL" and certificados.ativo_da_filial(db, filial.id) is None:
            resumo["sem_certificado"] += 1
            continue
        if not devida(db, filial, agora):
            resumo["puladas_intervalo"] += 1
            continue
        try:
            from app.modules.fiscal import transmissao
            with db.begin_nested():
                r = dfe.consultar_distribuicao(db, filial, transmissao._credencial(db, filial.id))
            resumo["consultadas"] += 1
            resumo["documentos"] += r.get("documentos", 0)
        except Exception:  # noqa: BLE001 — uma filial com erro não impede as demais; o status fica no ControleNsu
            resumo["erros"] += 1
    db.flush()
    return resumo


def _pedidos_do_xml(xml: str) -> list[str]:
    try:
        raiz = etree.fromstring(xml.encode())
    except Exception:  # noqa: BLE001
        return []
    vistos = []
    for el in raiz.iter():
        if isinstance(el.tag, str) and etree.QName(el).localname == "xPed" and el.text:
            if el.text.strip() not in vistos:
                vistos.append(el.text.strip())
    return vistos


def sugerir_oc(db: Session, entrada: EntradaXml) -> list[dict]:
    """Ordens de compra abertas do mesmo fornecedor que combinam com o XML (xPed primeiro, depois valor)."""
    from app.modules.cadastros.models import Parceiro
    from app.modules.compras.models import OrdemCompra
    forn = db.scalar(select(Parceiro.id).where(Parceiro.cpf_cnpj == entrada.emitente_cnpj))
    if forn is None:
        return []
    pedidos = {re.sub(r"\D", "", p) for p in _pedidos_do_xml(entrada.xml)} - {""}
    sugestoes = []
    for oc in db.scalars(select(OrdemCompra).where(
            OrdemCompra.filial_id == entrada.filial_id, OrdemCompra.fornecedor_id == forn,
            OrdemCompra.status.in_(OC_ABERTAS)).order_by(OrdemCompra.numero)):
        motivos = []
        if str(oc.numero) in pedidos:
            motivos.append("xPed do XML aponta para esta ordem")
        if entrada.valor and oc.valor_total and abs(oc.valor_total - entrada.valor) <= Decimal("0.01") * entrada.valor:
            motivos.append("valor da nota igual ao da ordem (até 1%)")
        if motivos:
            sugestoes.append({"ordem_id": oc.id, "numero": oc.numero, "valor": oc.valor_total, "status": oc.status,
                              "confianca": "ALTA" if "xPed do XML aponta para esta ordem" in motivos else "MEDIA",
                              "motivos": motivos})
    return sorted(sugestoes, key=lambda s: (s["confianca"] != "ALTA", s["numero"]))
