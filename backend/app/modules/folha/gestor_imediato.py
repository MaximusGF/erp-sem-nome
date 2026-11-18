"""Gestor imediato do colaborador (claude-2).

O colaborador pertence a uma ÁREA (departamento, obrigatório no cadastro do funcionário); o gestor da área é o
responsável do departamento no organograma. Quando a área tem mais de um líder (ex.: supervisores de turno), o RH
indica o GESTOR IMEDIATO de cada colaborador — opcional, com histórico.

Quem aprova o que o colaborador pede (ex.: reajuste de ponto), nesta ordem:
  1. o gestor imediato (se tiver usuário no ERP);
  2. o responsável da área; se for o próprio colaborador, o da área superior (e assim por diante);
  3. ninguém → o pedido vai direto ao RH.
"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.folha.models import Departamento, Funcionario, IdentidadeFuncionario
from app.modules.seguranca.service import Contexto, perm


class GestorImediato(Timestamped, Base):
    """Um período de gestão: vale enquanto `fim` está vazio. Trocar ou retirar fecha o período (histórico)."""
    __tablename__ = "rh_gestores_imediatos"

    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    gestor_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    inicio: Mapped[date]
    fim: Mapped[date | None]
    motivo: Mapped[str] = mapped_column(String(300))
    definido_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    encerrado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


# ---- regras ----------------------------------------------------------------------------------------------------------

def atual(db: Session, funcionario_id: int) -> GestorImediato | None:
    return db.scalar(select(GestorImediato).where(GestorImediato.funcionario_id == funcionario_id,
                                                  GestorImediato.fim.is_(None)).order_by(GestorImediato.id.desc()))


def usuario_do_funcionario(db: Session, funcionario_id: int | None) -> int | None:
    if not funcionario_id:
        return None
    return db.scalar(select(IdentidadeFuncionario.usuario_id).where(
        IdentidadeFuncionario.funcionario_id == funcionario_id, IdentidadeFuncionario.status == "VINCULADA"))


def responsavel_da_area(db: Session, f: Funcionario) -> tuple[Funcionario | None, str]:
    """Responsável da área do colaborador; se for ele mesmo, o da área superior (e assim por diante)."""
    dep, nivel, vistos = db.get(Departamento, f.departamento_id), 0, set()
    while dep is not None and dep.id not in vistos:
        vistos.add(dep.id)
        if dep.responsavel_id and dep.responsavel_id != f.id:
            r = db.get(Funcionario, dep.responsavel_id)
            if r is not None and r.situacao == "ATIVO":
                return r, ("área" if nivel == 0 else "área superior")
        dep, nivel = (db.get(Departamento, dep.pai_id) if dep.pai_id else None), nivel + 1
    return None, ""


def aprovador(db: Session, f: Funcionario, excluir_usuario: int | None = None) -> dict:
    """Quem aprova os pedidos do colaborador: {usuario_id, funcionario, origem}. usuario_id None → vai ao RH."""
    tentativas = []
    g = atual(db, f.id)
    if g is not None:
        gf = db.get(Funcionario, g.gestor_id)
        if gf is not None and gf.situacao == "ATIVO":
            tentativas.append((gf, "gestor imediato"))
    r, origem = responsavel_da_area(db, f)
    if r is not None:
        tentativas.append((r, f"responsável da {origem}"))
    for quem, origem in tentativas:
        u = usuario_do_funcionario(db, quem.id)
        if u and u != excluir_usuario:
            return {"usuario_id": u, "funcionario": quem, "origem": origem}
    return {"usuario_id": None, "funcionario": None, "origem": "RH"}


def _forma_ciclo(db: Session, funcionario_id: int, gestor_id: int) -> bool:
    atual_id, vistos = gestor_id, set()
    while atual_id and atual_id not in vistos:
        if atual_id == funcionario_id:
            return True
        vistos.add(atual_id)
        g = atual(db, atual_id)
        atual_id = g.gestor_id if g else None
    return False


def _colaborador(db: Session, ctx, funcionario_id: int) -> Funcionario:
    f = db.get(Funcionario, funcionario_id)
    if f is None or f.filial_id not in (ctx.filiais_ids or []):
        raise HTTPException(404, "Colaborador não encontrado nas suas filiais")
    return f


def definir(db: Session, ctx, funcionario_id: int, gestor_id: int, motivo: str) -> GestorImediato:
    f = _colaborador(db, ctx, funcionario_id)
    if f.situacao != "ATIVO":
        raise RegraNegocio("Colaborador desligado")
    if gestor_id == f.id:
        raise RegraNegocio("O colaborador não pode ser gestor de si mesmo")
    g = db.get(Funcionario, gestor_id)
    if g is None or g.filial_id not in (ctx.filiais_ids or []) or g.situacao != "ATIVO":
        raise RegraNegocio("O gestor deve ser um funcionário ativo das suas filiais")
    if _forma_ciclo(db, f.id, gestor_id):
        raise RegraNegocio(f"{g.nome} já está abaixo de {f.nome} na cadeia de gestão: isso formaria um ciclo")
    motivo = (motivo or "").strip()
    if len(motivo) < 3:
        raise RegraNegocio("Informe o motivo")
    vigente = atual(db, f.id)
    if vigente is not None:
        if vigente.gestor_id == gestor_id:
            return vigente
        vigente.fim, vigente.encerrado_por_id = date.today(), ctx.usuario.id
    novo = GestorImediato(funcionario_id=f.id, gestor_id=gestor_id, inicio=date.today(), motivo=motivo[:300],
                          definido_por_id=ctx.usuario.id)
    db.add(novo)
    db.flush()
    return novo


def retirar(db: Session, ctx, funcionario_id: int) -> None:
    f = _colaborador(db, ctx, funcionario_id)
    vigente = atual(db, f.id)
    if vigente is None:
        raise RegraNegocio("Este colaborador não tem gestor imediato: já vale o responsável da área")
    vigente.fim, vigente.encerrado_por_id = date.today(), ctx.usuario.id
    db.flush()


def equipe_direta(db: Session, usuario_id: int) -> list[int]:
    """Funcionários cujo gestor imediato é o funcionário vinculado a este usuário."""
    meus = list(db.scalars(select(IdentidadeFuncionario.funcionario_id).where(
        IdentidadeFuncionario.usuario_id == usuario_id, IdentidadeFuncionario.status == "VINCULADA")))
    if not meus:
        return []
    return list(db.scalars(select(GestorImediato.funcionario_id).where(
        GestorImediato.gestor_id.in_(meus), GestorImediato.fim.is_(None))))


def _cargo(db: Session, f: Funcionario | None) -> str | None:
    from app.modules.folha.models import Cargo
    c = db.get(Cargo, f.cargo_id) if f is not None and f.cargo_id else None
    return c.descricao if c else None


def lista(db: Session, ctx, busca: str | None, departamento_id: int | None) -> list[dict]:
    st = select(Funcionario).where(Funcionario.filial_id.in_(ctx.filiais_ids or [0]), Funcionario.situacao == "ATIVO")
    if departamento_id:
        st = st.where(Funcionario.departamento_id == departamento_id)
    if busca and busca.strip():
        st = st.where(func.lower(Funcionario.nome).contains(busca.strip().lower()) | (Funcionario.matricula == busca.strip()))
    out = []
    for f in db.scalars(st.order_by(Funcionario.nome).limit(500)):
        dep = db.get(Departamento, f.departamento_id)
        resp, _ = responsavel_da_area(db, f)
        g = atual(db, f.id)
        gf = db.get(Funcionario, g.gestor_id) if g else None
        ap = aprovador(db, f)
        out.append({"funcionario_id": f.id, "nome": f.nome, "matricula": f.matricula, "cargo": _cargo(db, f),
                    "departamento_id": f.departamento_id, "departamento": dep.descricao if dep else None,
                    "responsavel_area": resp.nome if resp else None,
                    "gestor_imediato": {"id": gf.id, "nome": gf.nome, "cargo": _cargo(db, gf), "desde": g.inicio, "motivo": g.motivo,
                                        "tem_usuario": bool(usuario_do_funcionario(db, gf.id))} if gf else None,
                    "aprovador": ap["funcionario"].nome if ap["funcionario"] else None, "aprovador_origem": ap["origem"]})
    return out


def historico(db: Session, ctx, funcionario_id: int) -> list[dict]:
    f = _colaborador(db, ctx, funcionario_id)
    return [{"gestor": (db.get(Funcionario, g.gestor_id).nome if db.get(Funcionario, g.gestor_id) else None),
             "inicio": g.inicio, "fim": g.fim, "motivo": g.motivo}
            for g in db.scalars(select(GestorImediato).where(GestorImediato.funcionario_id == f.id)
                                .order_by(GestorImediato.id.desc()))]


# ---- API -------------------------------------------------------------------------------------------------------------

router = APIRouter(prefix="/folha/gestores", tags=["RH / Gestor imediato"])


class GestorIn(BaseModel):
    gestor_id: int
    motivo: str = Field(min_length=3, max_length=300)


@router.get("")
def listar(busca: str | None = None, departamento_id: int | None = None,
           ctx: Contexto = Depends(perm("RH_FUNCIONARIOS", "consultar")), db: Session = Depends(get_db)):
    return lista(db, ctx, busca, departamento_id)


@router.put("/{funcionario_id}")
def salvar(funcionario_id: int, dados: GestorIn, ctx: Contexto = Depends(perm("RH_FUNCIONARIOS", "alterar")),
           db: Session = Depends(get_db)):
    definir(db, ctx, funcionario_id, dados.gestor_id, dados.motivo)
    db.commit()
    return {"ok": True}


@router.delete("/{funcionario_id}", status_code=204)
def remover(funcionario_id: int, ctx: Contexto = Depends(perm("RH_FUNCIONARIOS", "alterar")),
            db: Session = Depends(get_db)):
    retirar(db, ctx, funcionario_id)
    db.commit()


@router.get("/{funcionario_id}/historico")
def ver_historico(funcionario_id: int, ctx: Contexto = Depends(perm("RH_FUNCIONARIOS", "consultar")),
                  db: Session = Depends(get_db)):
    return historico(db, ctx, funcionario_id)
