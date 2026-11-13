"""Checklist fiscal do período (V10 AUT-060): junta as pendências antes de gerar SPED/Reinf.

Críticas (bloqueiam a geração, salvo liberação com motivo registrada): XML de entrada não escriturado, NF-e emitida
rejeitada no mês, auditoria com achado de severidade ALTA. Avisos (não bloqueiam): DF-e sem manifestação e
obrigações vencidas/vencendo. Só consulta e registra liberação; a transmissão oficial segue sujeita a aprovação."""
from datetime import date, datetime, timedelta

from sqlalchemy import DateTime, ForeignKey, Integer, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base
from app.modules.core.models import Filial


class LiberacaoGeracaoFiscal(Base):
    __tablename__ = "fis_liberacoes_geracao"

    id: Mapped[int] = mapped_column(primary_key=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    competencia: Mapped[str] = mapped_column(String(7), index=True)
    motivo: Mapped[str] = mapped_column(String(300))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    pendencias: Mapped[int] = mapped_column(Integer, default=0)
    em: Mapped[datetime] = mapped_column(DateTime)


def _ultimo_dia(ano: int, mes: int) -> date:
    return (date(ano + (mes == 12), mes % 12 + 1, 1)) - timedelta(days=1)


def checklist(db: Session, filial: Filial, ano: int, mes: int, hoje: date | None = None) -> dict:
    from app.modules.fiscal import gestao, obrigacoes
    from app.modules.fiscal.apuracao_models import EntradaXml
    from app.modules.fiscal.models import DocumentoRecebido
    from app.modules.movimentos.models import Movimento
    hoje = hoje or date.today()
    inicio, fim = date(ano, mes, 1), _ultimo_dia(ano, mes)
    comp = f"{ano}-{mes:02d}"
    passos = []

    def passo(codigo, descricao, qtd, gravidade, link):
        passos.append({"codigo": codigo, "descricao": descricao, "ok": qtd == 0, "quantidade": qtd,
                       "gravidade": gravidade, "detalhe": f"{qtd} pendente(s)" if qtd else "em dia", "link": link})

    xml = db.scalar(select(func.count()).select_from(EntradaXml).where(
        EntradaXml.filial_id == filial.id, EntradaXml.emissao.between(inicio, fim),
        EntradaXml.estado.in_(("RECEBIDA", "CLASSIFICADA"))))
    passo("XML_NAO_ESCRITURADO", "XML de entrada ainda não escriturado", xml, "CRITICA", "/fiscal/entradas-xml")
    rej = db.scalar(select(func.count()).select_from(Movimento).where(
        Movimento.filial_id == filial.id, Movimento.data_emissao.between(inicio, fim), Movimento.status_nfe == "REJEITADA"))
    passo("NFE_REJEITADA", "NF-e emitida rejeitada e sem solução", rej, "CRITICA", "/fiscal/rejeicoes")
    aud = gestao.auditar(db, filial, inicio, fim)["por_severidade"].get("ALTA", 0)
    passo("AUDITORIA_ALTA", "Achados de auditoria fiscal de severidade alta", aud, "CRITICA", "/fiscal/auditoria")
    dfe = db.scalar(select(func.count()).select_from(DocumentoRecebido).where(
        DocumentoRecebido.filial_id == filial.id, DocumentoRecebido.data_emissao.between(inicio, fim),
        DocumentoRecebido.situacao_sefaz == "AUTORIZADA", DocumentoRecebido.manifestacao == "NENHUMA"))
    passo("DFE_SEM_MANIFESTACAO", "Documentos recebidos (DF-e) sem manifestação", dfe, "AVISO", "/fiscal/recebidos")
    venc = [x for x in obrigacoes.calendario(db, filial.id, inicio, fim + timedelta(days=90), hoje)
            if x["competencia"] == comp and (x["situacao"] in ("VENCIDA", "VENCE_HOJE")
                                              or (x["situacao"] == "A_ENTREGAR" and x["dias_para_prazo"] <= 7))]
    passo("OBRIGACOES_VENCENDO", "Obrigações acessórias vencidas ou vencendo em 7 dias", len(venc), "AVISO",
          "/fiscal/obrigacoes")
    liberacao = db.scalar(select(LiberacaoGeracaoFiscal).where(
        LiberacaoGeracaoFiscal.filial_id == filial.id, LiberacaoGeracaoFiscal.competencia == comp
    ).order_by(LiberacaoGeracaoFiscal.id.desc()).limit(1))
    criticas = [p for p in passos if not p["ok"] and p["gravidade"] == "CRITICA"]
    return {"competencia": comp, "passos": passos, "pendencias_criticas": len(criticas),
            "pronto": not criticas, "geracao_liberada": bool(not criticas or liberacao),
            "liberacao": {"motivo": liberacao.motivo, "usuario_id": liberacao.usuario_id, "em": liberacao.em}
            if liberacao else None}


def liberar_geracao(db: Session, filial: Filial, ano: int, mes: int, motivo: str, usuario_id: int | None) -> dict:
    if len((motivo or "").strip()) < 10:
        raise RegraNegocio("Informe o motivo da liberação (10+ caracteres)")
    chk = checklist(db, filial, ano, mes)
    if chk["pronto"]:
        raise RegraNegocio("Não há pendência crítica: a geração já está liberada")
    db.add(LiberacaoGeracaoFiscal(filial_id=filial.id, competencia=chk["competencia"], motivo=motivo.strip(),
                                  usuario_id=usuario_id, pendencias=chk["pendencias_criticas"], em=datetime.now()))
    db.flush()
    return checklist(db, filial, ano, mes)


def exigir_liberada(db: Session, filial: Filial, ano: int, mes: int) -> None:
    chk = checklist(db, filial, ano, mes)
    if not chk["geracao_liberada"]:
        lista = ", ".join(p["descricao"] for p in chk["passos"] if not p["ok"] and p["gravidade"] == "CRITICA")
        raise RegraNegocio(f"Geração bloqueada por pendência crítica do período ({lista}). Resolva ou libere com motivo "
                           f"em /fiscal/fechamento/{chk['competencia']}/liberar-geracao")
