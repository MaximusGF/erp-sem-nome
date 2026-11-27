"""Causa e sugestão de correção por cStat + fila de retentativa das rejeições transitórias (V10 AUT-059).

Nada aqui fala com a SEFAZ: classificar é consulta; a fila de retentativa só decide QUANDO uma rejeição transitória
pode ser reenviada (backoff e limite) e marca PRONTA — o reenvio continua sendo a ação do usuário/transmissão."""
from datetime import datetime, timedelta

from sqlalchemy import DateTime, ForeignKey, Integer, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.database import Base
from app.modules.fiscal.dominio10 import TRANSITORIAS, RejeicaoNFe

LIMITE_TENTATIVAS = 3
BACKOFF_MINUTOS = (5, 15, 60)  # espera antes da 1ª, 2ª e 3ª retentativa

# categoria -> (descrição, sugestão, link da tela de correção)
CATEGORIAS = {
    "SERVICO": ("Serviço da SEFAZ", "Indisponibilidade ou erro do serviço: aguardar e reenviar o mesmo XML", "/fiscal/nfe"),
    "DUPLICIDADE": ("Duplicidade", "A nota já existe ou a numeração foi usada: consulte a chave antes de reemitir; não retransmita",
                    "/fiscal/nfe"),
    "SCHEMA": ("Schema/XML", "XML fora do layout: revise campos obrigatórios e regere a NF-e", "/fiscal/nfe"),
    "CADASTRO": ("Cadastro", "Dado de emitente, destinatário ou produto inválido: corrija o cadastro e regere a NF-e",
                 "/cadastros/parceiros"),
    "TRIBUTACAO": ("Tributação", "CST/CFOP/NCM/base de cálculo divergente: revise a regra fiscal aplicada e regere",
                   "/fiscal/regras"),
    "CERTIFICADO": ("Certificado", "Certificado digital inválido, vencido ou sem cadeia: renove/reinstale", "/fiscal/certificados"),
    "OUTRA": ("Outra", "Leia o motivo informado pela SEFAZ e corrija a causa antes de regerar", "/fiscal/nfe"),
}
_POR_CODIGO = {
    **{c: "SERVICO" for c in ("108", "109", "999", "656")},
    **{c: "DUPLICIDADE" for c in ("204", "206", "218", "539")},
    **{c: "SCHEMA" for c in ("215", "225", "226", "227")},
    **{c: "CADASTRO" for c in ("207", "208", "209", "210", "233", "234", "235", "237", "245", "523", "529")},
    **{c: "TRIBUTACAO" for c in ("327", "328", "528", "530", "531", "532", "533", "610", "611", "612")},
    **{str(c): "CERTIFICADO" for c in range(280, 291)},
}


def classificar(cstat: str | None) -> dict:
    cat = _POR_CODIGO.get(str(cstat or ""), "OUTRA")
    desc, sugestao, link = CATEGORIAS[cat]
    from app.modules.fiscal.referencias import texto_oficial  # claude-2 — texto oficial do código (MOC 7.0)
    return {"categoria": cat, "categoria_descricao": desc, "sugestao": sugestao, "link": link,
            "transitoria": str(cstat) in TRANSITORIAS, "texto_oficial": texto_oficial(cstat)}


class RetentativaNFe(Base):
    __tablename__ = "fis_retentativas_nfe"

    id: Mapped[int] = mapped_column(primary_key=True)
    movimento_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"), unique=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    ultima_rejeicao_id: Mapped[int] = mapped_column(ForeignKey("fis_rejeicoes_nfe.id"))
    tentativas: Mapped[int] = mapped_column(Integer, default=0)
    proxima_em: Mapped[datetime] = mapped_column(DateTime)
    estado: Mapped[str] = mapped_column(String(12), default="AGUARDANDO", index=True)  # AGUARDANDO|PRONTA|ESGOTADA


def avaliar_retentativas(db: Session, agora: datetime | None = None) -> dict:
    """Para cada NF-e cuja última rejeição é transitória: cria/atualiza a retentativa com backoff.
    PRONTA = pode ser reenviada agora; ESGOTADA = passou do limite, exige análise humana. Idempotente."""
    agora = agora or datetime.now()
    resumo = {"novas": 0, "prontas": 0, "esgotadas": 0}
    ultimas: dict[int, RejeicaoNFe] = {}
    for r in db.scalars(select(RejeicaoNFe).order_by(RejeicaoNFe.id)):
        ultimas[r.movimento_id] = r
    from app.modules.movimentos.models import Movimento
    for mov_id, r in ultimas.items():
        if str(r.cstat) not in TRANSITORIAS:
            continue
        m = db.get(Movimento, mov_id)
        if m is None or m.status_nfe not in ("REJEITADA", None):
            continue
        tentativas = sum(1 for x in db.scalars(select(RejeicaoNFe).where(RejeicaoNFe.movimento_id == mov_id))
                         if str(x.cstat) in TRANSITORIAS) - 1  # a 1ª rejeição não é retentativa
        tentativas = max(tentativas, 0)
        rt = db.scalar(select(RetentativaNFe).where(RetentativaNFe.movimento_id == mov_id))
        if rt is None:
            rt = RetentativaNFe(movimento_id=mov_id, filial_id=r.filial_id, ultima_rejeicao_id=r.id, tentativas=0,
                                proxima_em=r.em + timedelta(minutes=BACKOFF_MINUTOS[0]))
            db.add(rt)
            resumo["novas"] += 1
        rt.ultima_rejeicao_id, rt.tentativas = r.id, tentativas
        if tentativas >= LIMITE_TENTATIVAS:
            rt.estado = "ESGOTADA"
            resumo["esgotadas"] += 1
            continue
        rt.proxima_em = r.em + timedelta(minutes=BACKOFF_MINUTOS[min(tentativas, len(BACKOFF_MINUTOS) - 1)])
        rt.estado = "PRONTA" if rt.proxima_em <= agora else "AGUARDANDO"
        resumo["prontas"] += rt.estado == "PRONTA"
    db.flush()
    return resumo
