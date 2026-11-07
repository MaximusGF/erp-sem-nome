"""Saneamento cadastral multissistema (v6 F17): propostas de alteração de dados mestres, vínculo com registro de
sistema externo e inativação de duplicado — sempre com aprovação de outra pessoa e histórico, nunca só pelo nome.

- VINCULO_EXTERNO: o documento do registro externo precisa ser igual ao CPF/CNPJ do parceiro;
- INATIVAR_DUPLICADO: mesma raiz de CNPJ (8 dígitos) **e** e-mail ou telefone iguais; o duplicado é inativado com
  a referência ao principal (nada é apagado; as referências antigas não são reescritas sem processo);
- ALTERACAO: só campos permitidos; os valores anteriores ficam na proposta.
Aprovada, publica `master_data_change_approved` para as integrações.
"""
import re
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, get_db
from app.modules.cadastros.models import Parceiro
from app.modules.core.models import Usuario
from app.modules.seguranca.service import Contexto, perm

CAMPOS_ALTERAVEIS = ("nome", "email", "telefone", "logradouro", "numero", "bairro", "cidade", "uf", "cep")


class PropostaSaneamento(Base):
    __tablename__ = "cad_propostas_saneamento"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))  # ALTERACAO | VINCULO_EXTERNO | INATIVAR_DUPLICADO
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    principal_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))  # para duplicado
    sistema_id: Mapped[int | None] = mapped_column(ForeignKey("int_sistemas.id"))
    id_externo: Mapped[str | None] = mapped_column(String(80))
    documento_externo: Mapped[str | None] = mapped_column(String(14))
    alteracoes: Mapped[dict] = mapped_column(JSON, default=dict)  # campo: {anterior, novo}
    justificativa: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(9), default="PROPOSTA")  # PROPOSTA | APROVADA | RECUSADA
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    decidido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime)
    parecer: Mapped[str | None] = mapped_column(Text)
    criada_em: Mapped[datetime] = mapped_column(DateTime)


def _dig(v: str | None) -> str:
    return re.sub(r"\D", "", v or "")


def _parceiro(db, ctx, pid) -> Parceiro:
    p = db.get(Parceiro, pid)
    if p is None or p.coligada_id not in (None, ctx.coligada.id):
        raise HTTPException(404, "Parceiro não encontrado")
    return p


def propor(db: Session, ctx, dados) -> PropostaSaneamento:
    if len((dados.justificativa or "").strip()) < 15:
        raise RegraNegocio("Justificativa: 15+ caracteres")
    p = _parceiro(db, ctx, dados.parceiro_id)
    prop = PropostaSaneamento(coligada_id=ctx.coligada.id, tipo=dados.tipo, parceiro_id=p.id, justificativa=dados.justificativa.strip(),
                              status="PROPOSTA", solicitante_id=ctx.usuario.id, criada_em=datetime.now(), alteracoes={})
    if dados.tipo == "VINCULO_EXTERNO":
        from app.modules.integracoes.models import SistemaExterno
        if not dados.sistema_id or db.get(SistemaExterno, dados.sistema_id) is None or not (dados.id_externo or "").strip():
            raise RegraNegocio("Informe o sistema externo e o ID do registro externo")
        doc = _dig(dados.documento_externo)
        if not doc:
            raise RegraNegocio("Informe o CPF/CNPJ do registro externo: o vínculo nunca é feito só pelo nome")
        if doc != _dig(p.cpf_cnpj):
            raise RegraNegocio("O documento do registro externo é diferente do CPF/CNPJ do parceiro: não se vincula por nome parecido")
        prop.sistema_id, prop.id_externo, prop.documento_externo = dados.sistema_id, dados.id_externo.strip(), doc
    elif dados.tipo == "INATIVAR_DUPLICADO":
        principal = _parceiro(db, ctx, dados.principal_id) if dados.principal_id else None
        if principal is None or principal.id == p.id:
            raise RegraNegocio("Informe o cadastro principal (diferente do duplicado)")
        a, b = _dig(p.cpf_cnpj), _dig(principal.cpf_cnpj)
        mesma_raiz = len(a) == 14 and len(b) == 14 and a[:8] == b[:8]
        contato = ((p.email or "").strip().lower() and (p.email or "").strip().lower() == (principal.email or "").strip().lower()) or \
                  (_dig(p.telefone) and _dig(p.telefone) == _dig(principal.telefone))
        if not (mesma_raiz and contato):
            raise RegraNegocio("Duplicidade exige a mesma raiz de CNPJ e e-mail ou telefone iguais — nunca só o nome parecido")
        prop.principal_id = principal.id
    elif dados.tipo == "ALTERACAO":
        if not dados.alteracoes:
            raise RegraNegocio("Informe os campos a alterar")
        alt = {}
        for campo, novo in dados.alteracoes.items():
            if campo not in CAMPOS_ALTERAVEIS:
                raise RegraNegocio(f"Campo '{campo}' não é alterado por saneamento (documento e chaves seguem processo próprio)")
            alt[campo] = {"anterior": getattr(p, campo, None), "novo": novo}
        prop.alteracoes = alt
    else:
        raise RegraNegocio("Tipo de proposta inválido")
    db.add(prop)
    db.flush()
    return prop


def decidir(db: Session, ctx, prop: PropostaSaneamento, aprovar: bool, parecer: str) -> PropostaSaneamento:
    if prop.status != "PROPOSTA":
        raise RegraNegocio("Proposta já decidida")
    if ctx.usuario.id == prop.solicitante_id:
        raise HTTPException(403, "Quem propôs não aprova o saneamento")
    if len((parecer or "").strip()) < 10:
        raise RegraNegocio("Parecer: 10+ caracteres")
    prop.status, prop.decidido_por_id, prop.decidido_em, prop.parecer = ("APROVADA" if aprovar else "RECUSADA"), ctx.usuario.id, datetime.now(), parecer.strip()
    if aprovar:
        p = db.get(Parceiro, prop.parceiro_id)
        if prop.tipo == "VINCULO_EXTERNO":
            from app.modules.integracoes.service import vincular
            vincular(db, prop.sistema_id, "PARCEIRO", prop.id_externo, p.id, repontar=True)
        elif prop.tipo == "INATIVAR_DUPLICADO":
            from app.modules.cadastros.governanca import AliasParceiro
            p.ativo = False
            db.add(AliasParceiro(principal_id=prop.principal_id, alias_id=p.id, nome=p.nome, documento=p.cpf_cnpj, proposta_id=prop.id,
                                 criado_em=datetime.now()))  # alias histórico: o nome/documento antigo continua achável
        else:
            from app.modules.cadastros.governanca import marcar_homologado
            for campo, v in prop.alteracoes.items():
                setattr(p, campo, v["novo"])
            marcar_homologado(db, "PARCEIRO", p.id, ctx.usuario.id, "SANEAMENTO")
        db.flush()
        from app.modules.integracoes.dominio import publicar_evento
        publicar_evento(db, "master_data_change_approved", "master_data_proposal", prop.id, 1, coligada_id=prop.coligada_id,
                        ator=f"usuario:{ctx.usuario.id}", dados={"tipo": prop.tipo, "parceiro_id": p.id, "principal_id": prop.principal_id,
                                                                  "campos": list(prop.alteracoes)})
    db.flush()
    return prop


router = APIRouter(prefix="/cadastros", tags=["Cadastros — saneamento multissistema (F17)"])


class PropostaIn(BaseModel):
    tipo: str
    parceiro_id: int
    justificativa: str
    principal_id: int | None = None
    sistema_id: int | None = None
    id_externo: str | None = None
    documento_externo: str | None = None
    alteracoes: dict = {}


class DecisaoIn(BaseModel):
    aprovar: bool
    parecer: str


def _nome(db, uid):
    u = db.get(Usuario, uid) if uid else None
    return u.nome if u else None


def _saida(db, x: PropostaSaneamento) -> dict:
    p = db.get(Parceiro, x.parceiro_id)
    pr = db.get(Parceiro, x.principal_id) if x.principal_id else None
    return {"id": x.id, "tipo": x.tipo, "parceiro_id": x.parceiro_id, "parceiro": p.nome if p else None,
            "principal": pr.nome if pr else None, "sistema_id": x.sistema_id, "id_externo": x.id_externo, "alteracoes": x.alteracoes,
            "justificativa": x.justificativa, "status": x.status, "solicitante": _nome(db, x.solicitante_id),
            "decidido_por": _nome(db, x.decidido_por_id), "decidido_em": x.decidido_em, "parecer": x.parecer, "criada_em": x.criada_em}


@router.get("/saneamento")
def listar(status: str | None = None, ctx: Contexto = Depends(perm("CAD_PARCEIROS", "consultar")), db: Session = Depends(get_db)):
    stmt = select(PropostaSaneamento).where(PropostaSaneamento.coligada_id == ctx.coligada.id)
    if status:
        stmt = stmt.where(PropostaSaneamento.status == status)
    return [_saida(db, x) for x in db.scalars(stmt.order_by(PropostaSaneamento.id.desc()).limit(500))]


@router.post("/saneamento", status_code=201)
def criar(dados: PropostaIn, ctx: Contexto = Depends(perm("CAD_PARCEIROS", "alterar")), db: Session = Depends(get_db)):
    x = propor(db, ctx, dados)
    db.commit()
    return _saida(db, x)


@router.post("/saneamento/{id}/decidir")
def decidir_rota(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm("CAD_PARCEIROS", "alterar")), db: Session = Depends(get_db)):
    x = db.get(PropostaSaneamento, id)
    if x is None or x.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Proposta não encontrada")
    decidir(db, ctx, x, dados.aprovar, dados.parecer)
    db.commit()
    return _saida(db, x)
