"""Promessa de entrega viva (V10-COM-04) e aviso de mudança de prazo ao cliente (V10-COM-06), mais a rotina de riscos
de prazo (AUT-010).

- `rotina_riscos`: diária; cria risco de PRAZO uma única vez por compromisso (inclusive "vence em 3 dias") e avisa
  o executor e o responsável comercial do dossiê.
- `rotina_promessas`: diária; recalcula as promessas aprovadas ainda em aberto (a OC/remessa pode ter mudado de
  data); guarda a foto da versão anterior (`int_promessas_versoes`), e quando a nova estimativa passa da data
  prometida (ou some) abre risco de SUPRIMENTO uma única vez (`chave_deteccao` PROMESSA:<id>) e avisa o vendedor.
- `comunicar_mudanca`: quando a data prometida muda, grava o comunicado ao cliente (portal; e-mail só registrado
  como canal, sem envio real) com origem e motivo, e fica PENDENTE até o cliente registrar ciência/concordância.
"""
import uuid as uuidlib
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.inteligencia import compromissos as cmp
from app.modules.inteligencia import promessa as prm
from app.modules.inteligencia.models import ComunicadoPrazo, PromessaEntrega, PromessaVersao, RiscoNegocio

DECISOES = {"CIENTE": "CIENTE", "CONCORDO": "CONCORDOU", "DISCORDO": "DISCORDOU"}


def ja_rodou_hoje(db: Session, rotina: str) -> bool:
    from app.modules.workflow.models import ExecucaoRotina
    inicio = datetime.combine(date.today(), datetime.min.time())
    return db.scalar(select(ExecucaoRotina.id).where(ExecucaoRotina.rotina == rotina, ExecucaoRotina.sucesso.is_(True),
                                                     ExecucaoRotina.inicio >= inicio).limit(1)) is not None


def _coligadas(db: Session) -> list[int]:
    from app.modules.core.models import Coligada
    return list(db.scalars(select(Coligada.id)))


def rotina_riscos(db: Session, antecedencia_dias: int = 3, forcar: bool = False) -> str:
    if not forcar and ja_rodou_hoje(db, "detectar_riscos"):
        return "riscos de prazo: já rodou hoje"
    novos = sum(cmp.detectar_riscos(db, c, antecedencia_dias=antecedencia_dias, notificar=True) for c in _coligadas(db))
    return f"riscos de prazo: {novos} novo(s)"


def registrar_versao(db: Session, p: PromessaEntrega, motivo: str) -> PromessaVersao:
    v = PromessaVersao(promessa_id=p.id, versao=p.versao_promessa, data_estimada=p.data_estimada, data_prometida=p.data_prometida,
                       calculo=dict(p.calculo or {}), motivo=motivo[:200], criado_em=datetime.now())
    db.add(v)
    return v


def _formalizacao(db: Session, p: PromessaEntrega):
    from app.modules.formalizacao.models import Formalizacao
    fid = (p.item_venda or {}).get("formalizacao_id")
    return db.get(Formalizacao, fid) if fid else None


def comunicar_mudanca(db: Session, p: PromessaEntrega, anterior: date | None, motivo: str, origem: str) -> ComunicadoPrazo | None:
    """Só comunica quando já havia prazo prometido e ele mudou (a primeira promessa não é "mudança")."""
    if anterior is None or anterior == p.data_prometida:
        return None
    f = _formalizacao(db, p)
    c = ComunicadoPrazo(coligada_id=p.coligada_id, promessa_id=p.id, versao_promessa=p.versao_promessa,
                        cliente_id=f.cliente_id if f else None, formalizacao_id=f.id if f else None, data_anterior=anterior,
                        data_nova=p.data_prometida, origem=origem[:60], motivo=motivo[:300], canais=["PORTAL", "EMAIL"],
                        estado="PENDENTE", criado_em=datetime.now())
    db.add(c)
    db.flush()
    return c


def registrar_ciencia(db: Session, c: ComunicadoPrazo, decisao: str, quem: str, resposta: str | None = None) -> ComunicadoPrazo:
    if decisao not in DECISOES:
        raise RegraNegocio("Decisão deve ser CIENTE, CONCORDO ou DISCORDO")
    if c.estado != "PENDENTE":
        raise RegraNegocio("Este aviso já tem resposta registrada")
    if decisao == "DISCORDO" and len((resposta or "").strip()) < 10:
        raise RegraNegocio("Ao discordar, explique o motivo (10+ caracteres)")
    p = db.get(PromessaEntrega, c.promessa_id)
    c.estado, c.ciencia_em, c.ciencia_por, c.resposta = DECISOES[decisao], datetime.now(), quem[:150], (resposta or None)
    c.ciencia_versao = p.versao_promessa if p else c.versao_promessa
    if decisao == "DISCORDO" and p is not None:
        f = _formalizacao(db, p)
        from app.modules.workflow.notificacoes import notificar
        if f is not None:
            notificar(db, f.vendedor_id, "PRAZO", "Cliente discordou do novo prazo", (resposta or "")[:300], link="/inteligencia")
    db.flush()
    return c


def rotina_promessas(db: Session, forcar: bool = False) -> str:
    if not forcar and ja_rodou_hoje(db, "recalcular_promessas"):
        return "promessas: já rodou hoje"
    hoje, recalculadas, riscos = date.today(), 0, 0
    from app.modules.workflow.notificacoes import notificar
    for p in db.scalars(select(PromessaEntrega).where(PromessaEntrega.data_prometida.is_not(None), PromessaEntrega.data_prometida >= hoje)):
        antes = p.data_estimada
        prm.calcular(db, p)
        recalculadas += 1
        if p.data_estimada != antes:
            registrar_versao(db, p, f"Recalculada: estimativa {antes or 'sem data'} → {p.data_estimada or 'sem data'}")
        estourou = p.data_estimada is None or p.data_estimada > p.data_prometida
        chave = f"PROMESSA:{p.id}"
        if not estourou or db.scalar(select(RiscoNegocio.id).where(RiscoNegocio.chave_deteccao == chave,
                                                                    RiscoNegocio.status.in_(("ABERTO", "MITIGANDO", "ACEITO")))):
            continue
        atraso = (p.data_estimada - p.data_prometida).days if p.data_estimada else None
        db.add(RiscoNegocio(uuid=str(uuidlib.uuid4()), coligada_id=p.coligada_id, referencia={"promessa_id": p.id}, chave_deteccao=chave,
                            categoria="SUPRIMENTO", sinais=[{"sinal": "eta_passou_da_promessa", "dias": atraso}],
                            severidade="ALTA" if atraso is None or atraso > 5 else "MEDIA", impacto={"prazo": f"promessa {p.data_prometida}"},
                            confianca="ALTA", detectado_em=datetime.now(), acoes=[], status="ABERTO"))
        riscos += 1
        f = _formalizacao(db, p)
        notificar(db, f.vendedor_id if f else p.criado_por_id, "PRAZO", "Promessa de entrega em risco",
                  f"Nova estimativa {p.data_estimada or 'sem data'} passa da data prometida {p.data_prometida}.",
                  link="/inteligencia", chave=chave)
    db.flush()
    return f"promessas: {recalculadas} recalculada(s), {riscos} risco(s) aberto(s)"
