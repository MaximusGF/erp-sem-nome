"""Escopo por registro (segurança em nível de linha), caderno de segurança, lane B.

Uma regra diz quais registros de um recurso um usuário (ou um perfil) enxerga: o campo e os valores permitidos,
ou "próprio usuário" (o vendedor ligado ao usuário pelo e-mail; o próprio usuário como responsável). Sem regra
para o recurso, nada muda; com regras, vale a união delas (OR). O administrador nunca é filtrado.

Quem consome chama:

- `condicao(db, ctx, recurso, mapa)` nas listas: devolve a cláusula SQL (ou None = sem restrição). `mapa` liga cada
  campo do catálogo a uma coluna ou a uma função `valores -> cláusula` (ex.: clientes pela carteira).
- `exigir(db, ctx, recurso, modelo, registro_id, mapa)` no detalhe, na alteração e nas ações: fora do escopo
  responde 404, como registro de outra coligada.
"""
from fastapi import HTTPException
from sqlalchemy import ForeignKey, String, false, func, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped

# recurso → (descrição, {campo: (rótulo, como resolver "próprio usuário": VENDEDOR | USUARIO | None)})
CATALOGO: dict[str, tuple[str, dict[str, tuple[str, str | None]]]] = {
    "MOV_VENDA": ("Movimentos de venda (pedidos e notas)", {"vendedor_id": ("Vendedor", "VENDEDOR")}),
    "CLIENTES": ("Clientes (cadastro) e carteira do CRM", {"vendedor_id": ("Vendedor da carteira", "VENDEDOR")}),
    "TITULOS": ("Títulos a pagar e a receber", {"centro_custo_id": ("Centro de custo", None),
                                               "natureza_id": ("Natureza financeira", None)}),
    "CHAMADOS": ("Chamados de serviço", {"responsavel_id": ("Técnico/responsável", "USUARIO")}),
}


class EscopoRegistro(Timestamped, Base):
    __tablename__ = "seg_escopos_registro"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    recurso: Mapped[str] = mapped_column(String(20), index=True)
    perfil_id: Mapped[int | None] = mapped_column(ForeignKey("perfis.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    campo: Mapped[str] = mapped_column(String(30))
    valores: Mapped[str | None] = mapped_column(String(500))  # ids separados por vírgula
    proprio_usuario: Mapped[bool] = mapped_column(default=False)
    descricao: Mapped[str | None] = mapped_column(String(200))
    ativo: Mapped[bool] = mapped_column(default=True)


def _ids(texto: str | None) -> list[int]:
    return [int(x) for x in (texto or "").replace(";", ",").split(",") if x.strip().isdigit()]


def validar(db: Session, e: EscopoRegistro) -> None:
    from app.modules.core.models import Usuario
    from app.modules.seguranca.models import Perfil
    if e.recurso not in CATALOGO:
        raise RegraNegocio(f"Recurso de escopo inválido: use {', '.join(CATALOGO)}")
    campos = CATALOGO[e.recurso][1]
    if e.campo not in campos:
        raise RegraNegocio(f"Campo inválido para {e.recurso}: use {', '.join(campos)}")
    if bool(e.perfil_id) == bool(e.usuario_id):
        raise RegraNegocio("Informe o perfil ou o usuário da regra (um dos dois)")
    if e.perfil_id and db.get(Perfil, e.perfil_id) is None:
        raise RegraNegocio("Perfil não encontrado")
    if e.usuario_id:
        u = db.get(Usuario, e.usuario_id)
        if u is None:
            raise RegraNegocio("Usuário não encontrado")
        if u.admin:
            raise RegraNegocio("Administrador não é filtrado por escopo de registro")
    if e.proprio_usuario and campos[e.campo][1] is None:
        raise RegraNegocio(f"O campo {campos[e.campo][0].lower()} não tem vínculo com o usuário: informe os valores")
    if not e.proprio_usuario and not _ids(e.valores):
        raise RegraNegocio("Informe os valores permitidos ou marque 'próprio usuário'")
    e.valores = ",".join(str(i) for i in _ids(e.valores)) or None


def _perfis_do_usuario(db: Session, usuario_id: int, coligada_id: int) -> set[int]:
    from app.modules.seguranca.models import UsuarioAcesso
    return {p for p in db.scalars(select(UsuarioAcesso.perfil_id).where(
        UsuarioAcesso.usuario_id == usuario_id, UsuarioAcesso.coligada_id == coligada_id)) if p}


def regras(db: Session, ctx, recurso: str) -> list[EscopoRegistro]:
    if ctx.usuario.admin:
        return []
    perfis = _perfis_do_usuario(db, ctx.usuario.id, ctx.coligada.id)
    cond = EscopoRegistro.usuario_id == ctx.usuario.id
    if perfis:
        cond = or_(cond, EscopoRegistro.perfil_id.in_(perfis))
    return list(db.scalars(select(EscopoRegistro).where(EscopoRegistro.coligada_id == ctx.coligada.id,
                                                        EscopoRegistro.recurso == recurso,
                                                        EscopoRegistro.ativo.is_(True), cond)))


def _proprios(db: Session, ctx, tipo: str) -> list[int]:
    if tipo == "USUARIO":
        return [ctx.usuario.id]
    if tipo == "VENDEDOR":  # o vendedor é o usuário pelo e-mail
        from app.modules.cadastros.models import Vendedor
        return list(db.scalars(select(Vendedor.id).where(
            func.lower(Vendedor.email) == (ctx.usuario.email or "").lower(),
            or_(Vendedor.coligada_id.is_(None), Vendedor.coligada_id == ctx.coligada.id))))
    return []


def valores_da_regra(db: Session, ctx, r: EscopoRegistro) -> list[int]:
    vals = _ids(r.valores)
    if r.proprio_usuario:
        vals += _proprios(db, ctx, CATALOGO[r.recurso][1][r.campo][1])
    return sorted(set(vals))


def condicao(db: Session, ctx, recurso: str, mapa: dict[str, object]):
    """Cláusula para a lista (None = sem restrição). Regra sem valor resolvido não libera nada."""
    lista = regras(db, ctx, recurso)
    if not lista:
        return None
    partes = []
    for r in lista:
        alvo = mapa.get(r.campo)
        vals = valores_da_regra(db, ctx, r)
        if alvo is None or not vals:
            continue
        partes.append(alvo.in_(vals) if hasattr(alvo, "in_") else alvo(vals))
    return or_(*partes) if partes else false()


def exigir(db: Session, ctx, recurso: str, modelo, registro_id: int, mapa: dict[str, object],
           mensagem: str = "Registro não encontrado") -> None:
    """Detalhe, alteração e ações: registro fora do escopo responde 404."""
    clausula = condicao(db, ctx, recurso, mapa)
    if clausula is None:
        return
    if db.scalar(select(modelo.id).where(modelo.id == registro_id, clausula)) is None:
        raise HTTPException(404, mensagem)


def visao(db: Session, e: EscopoRegistro) -> dict:
    from app.modules.core.models import Usuario
    from app.modules.seguranca.models import Perfil
    rotulo, proprio = CATALOGO[e.recurso][1][e.campo]
    return {"id": e.id, "recurso": e.recurso, "recurso_descricao": CATALOGO[e.recurso][0], "campo": e.campo,
            "campo_descricao": rotulo, "perfil_id": e.perfil_id, "usuario_id": e.usuario_id,
            "perfil": db.get(Perfil, e.perfil_id).nome if e.perfil_id else None,
            "usuario": db.get(Usuario, e.usuario_id).nome if e.usuario_id else None,
            "valores": _ids(e.valores), "proprio_usuario": e.proprio_usuario, "descricao": e.descricao,
            "ativo": e.ativo}
