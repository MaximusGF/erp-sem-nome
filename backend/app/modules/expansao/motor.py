"""Motor dos domínios de expansão (v5/v6 31 a 35, mais BPM e TI): registros com campos validados, grades filhas,
máquina de estados com guardas e efeitos por entidade, anexos com SHA-256, histórico e eventos de domínio.

Cada entidade é declarada em `definicoes.py` (campos, grades, estados, transições, regras). O motor garante:
- campos obrigatórios e tipos (data, número, opções, referências a usuário/parceiro/produto/filial/outro registro);
- versão (409 quando outra pessoa gravou antes);
- nada é excluído: transições de cancelamento/encerramento com motivo; o histórico guarda de/para, quem e quando;
- edição só nos estados que a entidade permite;
- eventos tipificados no outbox nas transições que fazem handoff para outro setor.
"""
import hashlib
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Callable

from fastapi import HTTPException
from sqlalchemy import JSON, DateTime, ForeignKey, LargeBinary, String, Text, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship
from sqlalchemy.orm.attributes import flag_modified

from app.common import RegraNegocio
from app.database import Base, Timestamped


# ---- tabelas -----------------------------------------------------------------------------------

class RegistroExpansao(Timestamped, Base):
    __tablename__ = "exp_registros"

    tipo: Mapped[str] = mapped_column(String(30), index=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[str] = mapped_column(String(24), index=True)
    titulo: Mapped[str] = mapped_column(String(200))
    estado: Mapped[str] = mapped_column(String(24), index=True)
    dados: Mapped[dict] = mapped_column(JSON, default=dict)
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    criado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    versao: Mapped[int] = mapped_column(default=1)

    itens: Mapped[list["ItemExpansao"]] = relationship(cascade="all, delete-orphan", lazy="selectin", order_by="ItemExpansao.id")

    __mapper_args__ = {"version_id_col": versao}


class ItemExpansao(Base):
    __tablename__ = "exp_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    registro_id: Mapped[int] = mapped_column(ForeignKey("exp_registros.id", ondelete="CASCADE"), index=True)
    grade: Mapped[str] = mapped_column(String(30), index=True)
    dados: Mapped[dict] = mapped_column(JSON, default=dict)
    criado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime)


class EventoExpansao(Base):
    __tablename__ = "exp_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    registro_id: Mapped[int] = mapped_column(ForeignKey("exp_registros.id", ondelete="CASCADE"), index=True)
    em: Mapped[datetime] = mapped_column(DateTime)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    acao: Mapped[str] = mapped_column(String(40))
    de: Mapped[str | None] = mapped_column(String(24))
    para: Mapped[str | None] = mapped_column(String(24))
    detalhe: Mapped[str | None] = mapped_column(Text)


class AnexoExpansao(Base):
    __tablename__ = "exp_anexos"

    id: Mapped[int] = mapped_column(primary_key=True)
    registro_id: Mapped[int] = mapped_column(ForeignKey("exp_registros.id", ondelete="CASCADE"), index=True)
    nome: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[str] = mapped_column(String(100))
    tamanho: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    conteudo: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    enviado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    enviado_em: Mapped[datetime] = mapped_column(DateTime)


# ---- declaração das entidades ------------------------------------------------------------------

@dataclass
class Campo:
    nome: str
    rotulo: str
    tipo: str = "texto"  # texto | textarea | data | datahora | inteiro | decimal | bool | opcao | usuario | parceiro | produto | filial | registro | lista
    obrigatorio: bool = False
    opcoes: tuple = ()
    ref_tipo: str | None = None  # para tipo "registro"
    minimo: float | None = None
    maximo: float | None = None
    ajuda: str | None = None


@dataclass
class Grade:
    nome: str
    rotulo: str
    campos: list[Campo]
    editavel_em: tuple | None = None  # estados em que aceita itens (None = enquanto não final)


@dataclass
class Transicao:
    acao: str
    rotulo: str
    de: tuple
    para: str
    permissao: str = "alterar"
    exige_motivo: bool = False
    minimo_motivo: int = 10
    campos: list[Campo] = field(default_factory=list)  # dados pedidos no momento da ação
    guarda: Callable | None = None
    efeito: Callable | None = None
    evento: str | None = None  # tipo do evento de domínio publicado
    perigo: bool = False


@dataclass
class Entidade:
    tipo: str
    dominio: str  # recurso de permissão
    nome: str
    descricao: str
    prefixo: str
    campos: list[Campo]
    estados: tuple
    inicial: str
    finais: tuple
    transicoes: list[Transicao]
    grades: list[Grade] = field(default_factory=list)
    editavel_em: tuple | None = None
    campo_titulo: str = "titulo"
    validar: Callable | None = None  # regra ao salvar
    regra_texto: str = ""
    por_filial: bool = False
    validar_item: Callable | None = None  # regra ao incluir/alterar item de grade


ENTIDADES: dict[str, Entidade] = {}


def registrar(e: Entidade) -> Entidade:
    ENTIDADES[e.tipo] = e
    return e


def entidade(tipo: str) -> Entidade:
    if tipo not in ENTIDADES:
        raise HTTPException(404, "Tipo de registro desconhecido")
    return ENTIDADES[tipo]


# ---- validação de campos -----------------------------------------------------------------------

def _valor(db: Session, ctx, c: Campo, v):
    if v in (None, "", []):
        if c.obrigatorio:
            raise RegraNegocio(f"{c.rotulo}: obrigatório")
        return None
    try:
        if c.tipo in ("texto", "textarea"):
            v = str(v).strip()
            if c.minimo and len(v) < c.minimo:
                raise RegraNegocio(f"{c.rotulo}: mínimo de {int(c.minimo)} caracteres")
            return v[:4000]
        if c.tipo == "data":
            return date.fromisoformat(str(v)[:10]).isoformat()
        if c.tipo == "datahora":
            return datetime.fromisoformat(str(v)).isoformat(timespec="minutes")
        if c.tipo == "inteiro":
            n = int(v)
        elif c.tipo == "decimal":
            n = Decimal(str(v))
        elif c.tipo == "bool":
            return bool(v)
        elif c.tipo == "opcao":
            if v not in c.opcoes:
                raise RegraNegocio(f"{c.rotulo}: opção inválida")
            return v
        elif c.tipo == "lista":
            return [str(x).strip() for x in v if str(x).strip()]
        elif c.tipo in ("usuario", "parceiro", "produto", "filial", "registro"):
            n = int(v)
            _referencia(db, ctx, c, n)
            return n
        else:
            return v
    except (ValueError, InvalidOperation, TypeError):
        raise RegraNegocio(f"{c.rotulo}: valor inválido")
    if c.minimo is not None and n < Decimal(str(c.minimo)):
        raise RegraNegocio(f"{c.rotulo}: mínimo {c.minimo}")
    if c.maximo is not None and n > Decimal(str(c.maximo)):
        raise RegraNegocio(f"{c.rotulo}: máximo {c.maximo}")
    return int(n) if c.tipo == "inteiro" else float(n)


def _referencia(db: Session, ctx, c: Campo, n: int) -> None:
    from app.modules.cadastros.models import Parceiro, Produto
    from app.modules.core.models import Filial, Usuario
    if c.tipo == "usuario":
        u = db.get(Usuario, n)
        ok = u is not None and u.ativo
    elif c.tipo == "parceiro":
        p = db.get(Parceiro, n)
        ok = p is not None and p.coligada_id in (None, ctx.coligada.id)
    elif c.tipo == "produto":
        ok = db.get(Produto, n) is not None
    elif c.tipo == "filial":
        f = db.get(Filial, n)
        ok = f is not None and f.coligada_id == ctx.coligada.id
    else:
        r = db.get(RegistroExpansao, n)
        ok = r is not None and r.coligada_id == ctx.coligada.id and (c.ref_tipo is None or r.tipo == c.ref_tipo)
    if not ok:
        raise RegraNegocio(f"{c.rotulo}: referência inválida")


def validar_campos(db: Session, ctx, campos: list[Campo], dados: dict) -> dict:
    return {c.nome: _valor(db, ctx, c, dados.get(c.nome)) for c in campos}


# ---- operações ---------------------------------------------------------------------------------

def agora() -> datetime:
    return datetime.now()


def conferir_versao(r: RegistroExpansao, versao: int | None) -> None:
    if versao is not None and versao != r.versao:
        raise HTTPException(409, f"Registro alterado por outra pessoa (versão {r.versao}; a tela tinha a {versao}). Recarregue.")


def historico(db: Session, r: RegistroExpansao, ctx, acao: str, de: str | None = None, detalhe: str | None = None) -> None:
    db.add(EventoExpansao(registro_id=r.id, em=agora(), usuario_id=ctx.usuario.id if ctx else None, acao=acao[:40], de=de,
                          para=r.estado, detalhe=detalhe))


def _numero(db: Session, e: Entidade, coligada_id: int) -> str:
    base = f"{e.prefixo}-{date.today().year}-"
    ultimo = db.scalar(select(func.max(RegistroExpansao.numero)).where(RegistroExpansao.tipo == e.tipo,
                                                                       RegistroExpansao.coligada_id == coligada_id,
                                                                       RegistroExpansao.numero.like(f"{base}%")))
    return f"{base}{(int(ultimo.rsplit('-', 1)[1]) + 1) if ultimo else 1:04d}"


def criar(db: Session, ctx, e: Entidade, dados: dict, responsavel_id: int | None, filial_id: int | None) -> RegistroExpansao:
    valores = validar_campos(db, ctx, e.campos, dados)
    if e.por_filial:
        filial_id = filial_id or (ctx.filial.id if ctx.filial else None)
        if filial_id is None or filial_id not in ctx.filiais_ids:
            raise RegraNegocio("Informe uma filial do seu escopo")
    r = RegistroExpansao(tipo=e.tipo, coligada_id=ctx.coligada.id, filial_id=filial_id, numero=_numero(db, e, ctx.coligada.id),
                         titulo=str(valores.get(e.campo_titulo) or e.nome)[:200], estado=e.inicial, dados=valores,
                         responsavel_id=responsavel_id or ctx.usuario.id, criado_por_id=ctx.usuario.id)
    db.add(r)
    db.flush()
    if e.validar:
        e.validar(db, ctx, r, valores, True)
    historico(db, r, ctx, "CRIAR")
    db.flush()
    return r


def alterar(db: Session, ctx, e: Entidade, r: RegistroExpansao, dados: dict, versao: int | None,
            responsavel_id: int | None) -> RegistroExpansao:
    conferir_versao(r, versao)
    if r.estado in e.finais or (e.editavel_em is not None and r.estado not in e.editavel_em):
        raise RegraNegocio(f"Registro {r.estado.lower().replace('_', ' ')} não é editado (use as ações do fluxo)")
    valores = validar_campos(db, ctx, e.campos, dados)
    antes = dict(r.dados)
    r.dados, r.titulo = valores, str(valores.get(e.campo_titulo) or r.titulo)[:200]
    if responsavel_id:
        r.responsavel_id = responsavel_id
    if e.validar:
        e.validar(db, ctx, r, valores, False)
    mudou = [c.rotulo for c in e.campos if antes.get(c.nome) != valores.get(c.nome)]
    historico(db, r, ctx, "ALTERAR", detalhe=", ".join(mudou)[:500] or None)
    db.flush()
    return r


def incluir_item(db: Session, ctx, e: Entidade, r: RegistroExpansao, grade: str, dados: dict, versao: int | None) -> ItemExpansao:
    conferir_versao(r, versao)
    g = next((x for x in e.grades if x.nome == grade), None)
    if g is None:
        raise HTTPException(404, "Grade desconhecida")
    if r.estado in e.finais or (g.editavel_em is not None and r.estado not in g.editavel_em):
        raise RegraNegocio(f"'{g.rotulo}' não recebe itens no estado {r.estado.lower().replace('_', ' ')}")
    valores = validar_campos(db, ctx, g.campos, dados)
    it = ItemExpansao(grade=grade, dados=valores, criado_por_id=ctx.usuario.id, criado_em=agora())
    r.itens.append(it)
    flag_modified(r, "dados")
    db.flush()
    validar_item = getattr(e, "validar_item", None)
    if validar_item:
        validar_item(db, ctx, r, grade, it)
    historico(db, r, ctx, f"ITEM_{grade.upper()}"[:40], detalhe=str({k: v for k, v in valores.items() if v is not None})[:500])
    db.flush()
    return it


def alterar_item(db: Session, ctx, e: Entidade, r: RegistroExpansao, item_id: int, dados: dict, versao: int | None) -> ItemExpansao:
    conferir_versao(r, versao)
    it = next((x for x in r.itens if x.id == item_id), None)
    if it is None:
        raise HTTPException(404, "Item não pertence ao registro")
    g = next(x for x in e.grades if x.nome == it.grade)
    if r.estado in e.finais or (g.editavel_em is not None and r.estado not in g.editavel_em):
        raise RegraNegocio(f"'{g.rotulo}' não é alterada no estado {r.estado.lower().replace('_', ' ')}")
    antes = dict(it.dados)
    it.dados = validar_campos(db, ctx, g.campos, {**antes, **dados})
    flag_modified(r, "dados")
    validar_item = getattr(e, "validar_item", None)
    if validar_item:
        validar_item(db, ctx, r, it.grade, it)
    historico(db, r, ctx, f"ALTERAR_{it.grade.upper()}"[:40], detalhe=f"de {antes} para {it.dados}"[:500])
    db.flush()
    return it


def itens(r: RegistroExpansao, grade: str) -> list[dict]:
    return [{"id": i.id, **i.dados} for i in r.itens if i.grade == grade]


def executar(db: Session, ctx, e: Entidade, r: RegistroExpansao, acao: str, versao: int | None, motivo: str | None,
             dados: dict) -> RegistroExpansao:
    conferir_versao(r, versao)
    t = next((x for x in e.transicoes if x.acao == acao), None)
    if t is None:
        raise HTTPException(404, "Ação desconhecida")
    ctx.exigir(e.dominio, t.permissao)
    if r.estado not in t.de:
        nomes = ", ".join(s.lower().replace("_", " ") for s in t.de)
        raise RegraNegocio(f"'{t.rotulo}' vale para {nomes} (está {r.estado.lower().replace('_', ' ')})")
    if t.exige_motivo:
        motivo = (motivo or "").strip()
        if len(motivo) < t.minimo_motivo:
            raise RegraNegocio(f"Motivo: informe ao menos {t.minimo_motivo} caracteres")
    entrada = validar_campos(db, ctx, t.campos, dados or {})
    if t.guarda:
        t.guarda(db, ctx, r, entrada)
    de = r.estado
    r.estado = t.para
    r.dados = {**r.dados, **{k: v for k, v in entrada.items() if v is not None}, f"_{acao}_em": agora().isoformat(timespec="seconds")}
    if motivo:
        r.dados = {**r.dados, f"_{acao}_motivo": motivo}
    db.flush()
    if t.efeito:
        t.efeito(db, ctx, r, entrada)
    historico(db, r, ctx, acao.upper(), de, motivo or (str({k: v for k, v in entrada.items() if v is not None})[:500] if entrada else None))
    if t.evento:
        from app.modules.integracoes.dominio import publicar_evento
        n_ev = db.scalar(select(func.count()).select_from(EventoExpansao).where(EventoExpansao.registro_id == r.id)) or 0
        publicar_evento(db, t.evento, f"exp_{e.tipo}", r.id, n_ev + 1, coligada_id=r.coligada_id, filial_id=r.filial_id,
                        ator=f"usuario:{ctx.usuario.id}", dados={"numero": r.numero, "tipo": e.tipo, "estado": r.estado})
        if t.evento in ("qualified_lead_created", "showroom_visit_registered"):  # claude-2 — V10 pacote C: o lead aparece no CRM na hora
            from app.modules.integracoes.reacoes import processar_agora
            processar_agora(db, t.evento)
    db.flush()
    return r


def anexar(db: Session, ctx, r: RegistroExpansao, nome: str, tipo: str, conteudo: bytes) -> AnexoExpansao:
    if not conteudo:
        raise RegraNegocio("Arquivo vazio")
    if len(conteudo) > 20 * 1024 * 1024:
        raise RegraNegocio("Arquivo acima de 20 MB")
    a = AnexoExpansao(registro_id=r.id, nome=nome[:200], tipo=(tipo or "application/octet-stream")[:100], tamanho=len(conteudo),
                      sha256=hashlib.sha256(conteudo).hexdigest(), conteudo=conteudo, enviado_por_id=ctx.usuario.id, enviado_em=agora())
    db.add(a)
    flag_modified(r, "dados")
    db.flush()
    historico(db, r, ctx, "ANEXAR", detalhe=f"{a.nome} sha256 {a.sha256[:12]}…")
    return a


def registros(db: Session, coligada_id: int, tipo: str, **filtros) -> list[RegistroExpansao]:
    stmt = select(RegistroExpansao).where(RegistroExpansao.coligada_id == coligada_id, RegistroExpansao.tipo == tipo)
    for k, v in filtros.items():
        stmt = stmt.where(getattr(RegistroExpansao, k) == v)
    return list(db.scalars(stmt))
