"""claude-2 — V10 F27: incidente de integração (abrir, consultar o destino, classificar, fechar).

Timeout não é falha: não se sabe se o destino recebeu. O incidente nasce INDETERMINADO e o reprocessamento da
operação fica bloqueado até que o destino seja consultado (`consultar_destino`). A consulta usa um adaptador por
integração; a implementação padrão é SIMULADA (devolve SEM_RESPOSTA). A consulta real a cada destino (banco, PSP,
SEFAZ) depende de contratação/credencial externa: basta registrar um consultor com `registrar_consultor`.
"""
from __future__ import annotations

from datetime import datetime
from typing import Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.seguranca.service import Contexto, perm

MON = "INT_MONITOR"
ABERTO, INDETERMINADO, CONSULTADO, FECHADO = "ABERTO", "INDETERMINADO", "CONSULTADO", "FECHADO"
CLASSES = ("TIMEOUT", "REJEICAO", "DUPLICIDADE", "DADO_INVALIDO", "INDISPONIBILIDADE", "OUTRO")
RESULTADOS = ("RECEBIDO", "NAO_RECEBIDO", "SEM_RESPOSTA")


class IncidenteIntegracao(Timestamped, Base):
    __tablename__ = "int_incidentes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    integracao: Mapped[str] = mapped_column(String(40), index=True)
    origem_tipo: Mapped[str] = mapped_column(String(30), index=True)  # OPERACAO | EVENTO | ...
    origem_id: Mapped[int] = mapped_column(index=True)
    estado: Mapped[str] = mapped_column(String(14), default=ABERTO, index=True)
    classificacao: Mapped[str] = mapped_column(String(18), default="OUTRO")
    descricao: Mapped[str] = mapped_column(Text, default="")
    consultado_em: Mapped[datetime | None] = mapped_column(DateTime)
    resultado_consulta: Mapped[str | None] = mapped_column(String(14))
    detalhe_consulta: Mapped[str | None] = mapped_column(String(255))
    fechado_em: Mapped[datetime | None] = mapped_column(DateTime)
    fechado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    resolucao: Mapped[str | None] = mapped_column(String(255))


# Alias público preservado; evita colisão com o modelo de incidente da LGPD.
Incidente = IncidenteIntegracao


Consultor = Callable[[Incidente], tuple[str, str]]  # devolve (RESULTADO, detalhe)


def _simulado(inc: Incidente) -> tuple[str, str]:
    return "SEM_RESPOSTA", "Consulta simulada: nenhum conector real configurado para este destino"


_CONSULTORES: dict[str, Consultor] = {}


def registrar_consultor(integracao: str, fn: Consultor) -> None:
    _CONSULTORES[integracao] = fn


def abrir(db: Session, coligada_id: int, integracao: str, origem_tipo: str, origem_id: int, descricao: str = "",
          classificacao: str = "OUTRO", timeout: bool = False) -> tuple[Incidente, bool]:
    """Idempotente: um incidente não fechado por origem. Timeout nasce INDETERMINADO (bloqueia reprocessar)."""
    # claude-2 — pentest PT03: a chave inclui empresa e integração; antes, outra empresa recebia o incidente alheio
    ja = db.scalar(select(Incidente).where(Incidente.coligada_id == coligada_id, Incidente.integracao == integracao,
                                           Incidente.origem_tipo == origem_tipo, Incidente.origem_id == origem_id,
                                           Incidente.estado != FECHADO))
    if ja:
        return ja, False
    if classificacao not in CLASSES:
        raise RegraNegocio(f"Classificação: {', '.join(CLASSES)}")
    inc = Incidente(coligada_id=coligada_id, integracao=integracao, origem_tipo=origem_tipo, origem_id=origem_id,
                    descricao=descricao, classificacao="TIMEOUT" if timeout else classificacao,
                    estado=INDETERMINADO if timeout else ABERTO)
    db.add(inc)
    db.flush()
    return inc, True


def consultar_destino(db: Session, inc: Incidente) -> Incidente:
    if inc.estado == FECHADO:
        raise RegraNegocio("Incidente já fechado")
    resultado, detalhe = _CONSULTORES.get(inc.integracao, _simulado)(inc)
    if resultado not in RESULTADOS:
        raise RegraNegocio(f"O consultor devolveu resultado inválido: {resultado}")
    inc.consultado_em, inc.resultado_consulta, inc.detalhe_consulta = datetime.now(), resultado, detalhe[:255]
    inc.estado = CONSULTADO
    db.flush()
    return inc


def exigir_consulta(db: Session, origem_tipo: str, origem_id: int) -> None:
    """Chamado antes de reprocessar: INDETERMINADO exige consulta; destino que já recebeu bloqueia o reenvio."""
    inc = db.scalar(select(Incidente).where(Incidente.origem_tipo == origem_tipo, Incidente.origem_id == origem_id,
                                            Incidente.estado != FECHADO))
    if inc is None:
        return
    if inc.estado == INDETERMINADO:
        raise RegraNegocio("Resultado indeterminado (timeout): consulte o status no destino antes de reprocessar")
    if inc.estado == CONSULTADO and inc.resultado_consulta == "RECEBIDO":
        raise RegraNegocio("O destino informa que já recebeu: feche o incidente em vez de reprocessar")


def fechar(db: Session, inc: Incidente, usuario_id: int, resolucao: str) -> Incidente:
    if inc.estado == FECHADO:
        raise RegraNegocio("Incidente já fechado")
    if inc.estado == INDETERMINADO:
        raise RegraNegocio("Consulte o destino antes de fechar um incidente indeterminado")
    inc.estado, inc.fechado_em, inc.fechado_por, inc.resolucao = FECHADO, datetime.now(), usuario_id, resolucao[:255]
    db.flush()
    return inc


router = APIRouter(prefix="/integracoes/incidentes", tags=["Integrações e APIs"])


class IncidenteIn(BaseModel):
    integracao: str = Field(min_length=2, max_length=40)
    origem_tipo: str = Field(min_length=2, max_length=30)
    origem_id: int
    descricao: str = ""
    classificacao: str = "OUTRO"
    timeout: bool = False


def _out(i: Incidente) -> dict:
    return {c.name: getattr(i, c.name) for c in i.__table__.columns}


def _meu(db: Session, id: int, ctx: Contexto) -> Incidente:
    i = db.get(Incidente, id)
    if i is None or i.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Incidente não encontrado")
    return i


@router.get("")
def listar(abertos: bool = True, ctx: Contexto = Depends(perm(MON, "consultar")), db: Session = Depends(get_db)):
    st = select(Incidente).where(Incidente.coligada_id == ctx.coligada.id)
    if abertos:
        st = st.where(Incidente.estado != FECHADO)
    return [_out(i) for i in db.scalars(st.order_by(Incidente.id.desc()).limit(300))]


@router.post("", status_code=201)
def abrir_incidente(dados: IncidenteIn, ctx: Contexto = Depends(perm(MON, "reprocessar")),
                    db: Session = Depends(get_db)):
    inc, _ = abrir(db, ctx.coligada.id, dados.integracao, dados.origem_tipo, dados.origem_id, dados.descricao,
                   dados.classificacao, dados.timeout)
    db.commit()
    return _out(inc)


class ClassificarIn(BaseModel):
    classificacao: str


@router.post("/{id}/classificar")
def classificar(id: int, dados: ClassificarIn, ctx: Contexto = Depends(perm(MON, "reprocessar")),
                db: Session = Depends(get_db)):
    inc = _meu(db, id, ctx)
    if dados.classificacao not in CLASSES:
        raise RegraNegocio(f"Classificação: {', '.join(CLASSES)}")
    inc.classificacao = dados.classificacao
    db.commit()
    return _out(inc)


@router.post("/{id}/consultar-destino")
def consultar(id: int, ctx: Contexto = Depends(perm(MON, "reprocessar")), db: Session = Depends(get_db)):
    inc = consultar_destino(db, _meu(db, id, ctx))
    db.commit()
    return _out(inc)


class FecharIn(BaseModel):
    resolucao: str = Field(min_length=3, max_length=255)


@router.post("/{id}/fechar")
def fechar_incidente(id: int, dados: FecharIn, ctx: Contexto = Depends(perm(MON, "reprocessar")),
                     db: Session = Depends(get_db)):
    inc = fechar(db, _meu(db, id, ctx), ctx.usuario.id, dados.resolucao)
    db.commit()
    return _out(inc)
