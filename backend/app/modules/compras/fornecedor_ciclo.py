"""Compras — desenvolvimento e homologação de fornecedor (v6 IJPX-009/010, fluxo WF-05).

candidato → cadastro solicitado (convite limitado) → em análise (documentos) → habilitado (por categoria e vigência)
→ em monitoramento (scorecard publicado) → sob acompanhamento (plano de melhoria) → bloqueado (falha grave recorrente).

- convite com token de uso limitado (só envia documentos deste ciclo, com prazo); nada é enviado por e-mail daqui;
- documentos com emissão, validade e SHA-256; revisão por Compras;
- qualificação por categoria com critérios (peso e nota), visitas e, com risco alto, aprovação também da Qualidade
  (outra pessoa); aprovada, gera a homologação de categoria que libera RFQ, contrato e OC;
- scorecard com regra versionada: métrica sem base (denominador zero) não é avaliada — nunca presume nota 100;
- bloqueio exige falha grave recorrente documentada e gestor habilitado; bloqueado, o fornecedor não recebe pedido.
"""
import hashlib
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import JSON, DateTime, ForeignKey, LargeBinary, Numeric, String, Text, UniqueConstraint, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship
from sqlalchemy.orm.attributes import flag_modified

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.cadastros.models import Parceiro
from app.modules.core.models import Usuario
from app.modules.integracoes.dominio import publicar_evento
from app.modules.seguranca.service import Contexto, get_ctx, perm

RECURSO = "CMP_DESENV_FORNECEDOR"
ESTADOS = ("CANDIDATO", "CADASTRO_SOLICITADO", "EM_ANALISE", "HABILITADO", "EM_MONITORAMENTO", "SOB_ACOMPANHAMENTO",
           "BLOQUEADO")
INDICADORES = {"PRAZO": "entregas no prazo ÷ recebimentos aceitos × 100",
               "QUALIDADE": "quantidade aceita ÷ quantidade entregue × 100",
               "PRECO": "menor proposta ÷ proposta do fornecedor × 100 (RFQs com 2+ propostas)",
               "REINCIDENCIA": "100 − 20 × divergências (só com recebimentos no período)",
               # V10 AUT-020: informativo (peso 0) até a regra do scorecard incluí-lo com peso
               "RESPOSTA": "OCs respondidas em até 2 dias da emissão ÷ OCs respondidas no período × 100"}


# ---- modelos -----------------------------------------------------------------------------------

class CicloFornecedor(Timestamped, Base):
    __tablename__ = "cmp_ciclos_fornecedor"
    __table_args__ = (UniqueConstraint("coligada_id", "fornecedor_id", name="uq_cmp_ciclo_fornecedor"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    estado: Mapped[str] = mapped_column(String(20), default="CANDIDATO", index=True)
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    risco: Mapped[str] = mapped_column(String(6), default="MEDIO")  # BAIXO | MEDIO | ALTO
    categorias: Mapped[list] = mapped_column(JSON, default=list)  # escopo do convite (ids de cmp_categorias)
    convite_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    convite_expira: Mapped[datetime | None] = mapped_column(DateTime)
    motivo: Mapped[str | None] = mapped_column(Text)
    historico: Mapped[list] = mapped_column(JSON, default=list)
    versao: Mapped[int] = mapped_column(default=1)

    documentos: Mapped[list["DocumentoCicloFornecedor"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                   order_by="DocumentoCicloFornecedor.id")
    qualificacoes: Mapped[list["QualificacaoCategoria"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                        order_by="QualificacaoCategoria.id")

    __mapper_args__ = {"version_id_col": versao}


class DocumentoCicloFornecedor(Base):
    __tablename__ = "cmp_fornecedor_documentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    ciclo_id: Mapped[int] = mapped_column(ForeignKey("cmp_ciclos_fornecedor.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(40))
    emissao: Mapped[date]
    validade: Mapped[date | None]
    nome: Mapped[str] = mapped_column(String(200))
    tamanho: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    conteudo: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    origem: Mapped[str] = mapped_column(String(8))  # CONVITE | INTERNO
    enviado_em: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(9), default="PENDENTE")  # PENDENTE | VALIDO | REJEITADO
    revisado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo: Mapped[str | None] = mapped_column(String(300))


class QualificacaoCategoria(Base):
    __tablename__ = "cmp_qualificacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    ciclo_id: Mapped[int] = mapped_column(ForeignKey("cmp_ciclos_fornecedor.id", ondelete="CASCADE"), index=True)
    categoria_id: Mapped[int] = mapped_column(ForeignKey("cmp_categorias.id"))
    status: Mapped[str] = mapped_column(String(20), default="EM_AVALIACAO")
    # EM_AVALIACAO | AGUARDANDO_QUALIDADE | APROVADA | REPROVADA | SUSPENSA
    criterios: Mapped[list] = mapped_column(JSON, default=list)  # [{criterio, peso, nota, evidencia}]
    visitas: Mapped[list] = mapped_column(JSON, default=list)  # [{data, resultado, acoes}]
    pontuacao: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    validade: Mapped[date | None]
    aprovado_compras_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_qualidade_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    homologacao_id: Mapped[int | None] = mapped_column(ForeignKey("cmp_homologacoes.id"))
    parecer: Mapped[str | None] = mapped_column(Text)
    criada_em: Mapped[datetime] = mapped_column(DateTime)


class RegraScorecard(Timestamped, Base):
    __tablename__ = "cmp_regras_scorecard"
    __table_args__ = (UniqueConstraint("coligada_id", "numero"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    numero: Mapped[int]  # versão da regra
    indicadores: Mapped[list] = mapped_column(JSON, default=list)  # [{codigo, peso}]
    limite_acompanhamento: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=70)
    limite_critico: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=50)
    vigente: Mapped[bool] = mapped_column(default=True)


class Scorecard(Timestamped, Base):
    __tablename__ = "cmp_scorecards"

    ciclo_id: Mapped[int] = mapped_column(ForeignKey("cmp_ciclos_fornecedor.id"), index=True)
    periodo_inicio: Mapped[date]
    periodo_fim: Mapped[date]
    regra_id: Mapped[int] = mapped_column(ForeignKey("cmp_regras_scorecard.id"))
    regra_numero: Mapped[int]
    estado: Mapped[str] = mapped_column(String(10), default="CALCULADO")  # CALCULADO | CONTESTADO | PUBLICADO | SEM_BASE
    metricas: Mapped[list] = mapped_column(JSON, default=list)
    ocorrencias: Mapped[list] = mapped_column(JSON, default=list)
    nota: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    contestacao: Mapped[str | None] = mapped_column(Text)
    resposta_contestacao: Mapped[str | None] = mapped_column(Text)
    publicado_em: Mapped[datetime | None] = mapped_column(DateTime)
    publicado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    versao: Mapped[int] = mapped_column(default=1)

    __mapper_args__ = {"version_id_col": versao}


class PlanoMelhoria(Timestamped, Base):
    __tablename__ = "cmp_planos_melhoria"

    ciclo_id: Mapped[int] = mapped_column(ForeignKey("cmp_ciclos_fornecedor.id"), index=True)
    scorecard_id: Mapped[int | None] = mapped_column(ForeignKey("cmp_scorecards.id"))
    estado: Mapped[str] = mapped_column(String(10), default="ABERTO")  # ABERTO | CONCLUIDO | VALIDADO | INEFICAZ
    acoes: Mapped[list] = mapped_column(JSON, default=list)  # [{acao, responsavel, prazo, concluida, validacao}]
    prazo: Mapped[date]
    validado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    parecer: Mapped[str | None] = mapped_column(Text)


class ExcecaoFornecedor(Base):
    """Exceção registrada para comprar de fornecedor bloqueado (F05): motivo, aprovador, validade e limite de usos."""
    __tablename__ = "cmp_excecoes_fornecedor"

    id: Mapped[int] = mapped_column(primary_key=True)
    ciclo_id: Mapped[int] = mapped_column(ForeignKey("cmp_ciclos_fornecedor.id"), index=True)
    motivo: Mapped[str] = mapped_column(Text)
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    validade: Mapped[date]
    usos_maximos: Mapped[int] = mapped_column(default=1)
    usos: Mapped[int] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(String(10), default="SOLICITADA")  # SOLICITADA | APROVADA | RECUSADA | ESGOTADA
    criada_em: Mapped[datetime] = mapped_column(DateTime)


# ---- regras ------------------------------------------------------------------------------------

def agora() -> datetime:
    return datetime.now()


def texto(v: str | None, campo: str, minimo: int = 10) -> str:
    v = (v or "").strip()
    if len(v) < minimo:
        raise RegraNegocio(f"{campo}: informe ao menos {minimo} caracteres")
    return v


def conferir(obj, versao: int | None) -> None:
    if versao is not None and versao != obj.versao:
        raise HTTPException(409, f"Registro alterado por outra pessoa (versão {obj.versao}; a tela tinha a {versao})")


def _hist(c: CicloFornecedor, usuario_id: int | None, acao: str, detalhe: str = "") -> None:
    c.historico = [*c.historico, {"em": agora().isoformat(timespec="seconds"), "por": usuario_id, "acao": acao,
                                  "estado": c.estado, "detalhe": detalhe}]


def _categorias(db: Session, coligada_id: int, ids: list[int]):
    from app.modules.compras.models_p2p import CategoriaCompra
    cats = []
    for i in ids:
        c = db.get(CategoriaCompra, i)
        if c is None or c.coligada_id != coligada_id:
            raise RegraNegocio("Categoria de compra inválida")
        cats.append(c)
    return cats


def bloqueado(db: Session, fornecedor_id: int, coligada_id: int, consumir: bool = True) -> bool:
    c = db.scalar(select(CicloFornecedor).where(CicloFornecedor.fornecedor_id == fornecedor_id,
                                                CicloFornecedor.coligada_id == coligada_id, CicloFornecedor.estado == "BLOQUEADO"))
    if c is None:
        return False
    ex = db.scalar(select(ExcecaoFornecedor).where(ExcecaoFornecedor.ciclo_id == c.id, ExcecaoFornecedor.status == "APROVADA",
                                                   ExcecaoFornecedor.validade >= date.today()).order_by(ExcecaoFornecedor.id))
    if ex is None or ex.usos >= ex.usos_maximos:
        return True
    if consumir:
        ex.usos += 1
        if ex.usos >= ex.usos_maximos:
            ex.status = "ESGOTADA"
        _hist(c, None, "EXCECAO_USADA", f"exceção {ex.id}: uso {ex.usos}/{ex.usos_maximos}")
    return False


def solicitar_excecao(db: Session, ctx, c: CicloFornecedor, motivo: str, validade: date, usos: int) -> ExcecaoFornecedor:
    if c.estado != "BLOQUEADO":
        raise RegraNegocio("Exceção só para fornecedor bloqueado")
    if validade < date.today() or validade > date.today() + timedelta(days=90):
        raise RegraNegocio("Validade da exceção entre hoje e 90 dias")
    if not 1 <= usos <= 10:
        raise RegraNegocio("Usos da exceção de 1 a 10")
    ex = ExcecaoFornecedor(ciclo_id=c.id, motivo=texto(motivo, "Motivo da exceção", 20), solicitante_id=ctx.usuario.id,
                           validade=validade, usos_maximos=usos, status="SOLICITADA", criada_em=agora())
    db.add(ex)
    _hist(c, ctx.usuario.id, "EXCECAO_SOLICITADA", ex.motivo[:200])
    db.flush()
    return ex


def decidir_excecao(db: Session, ctx, c: CicloFornecedor, ex_id: int, aprovar: bool) -> ExcecaoFornecedor:
    ex = db.get(ExcecaoFornecedor, ex_id)
    if ex is None or ex.ciclo_id != c.id:
        raise HTTPException(404, "Exceção não pertence ao fornecedor")
    if ex.status != "SOLICITADA":
        raise RegraNegocio("Exceção já decidida")
    if ctx.usuario.id == ex.solicitante_id:
        raise HTTPException(403, "Quem pediu a exceção não a aprova")
    ex.status, ex.aprovado_por_id = ("APROVADA" if aprovar else "RECUSADA"), ctx.usuario.id
    _hist(c, ctx.usuario.id, "EXCECAO_" + ex.status, f"exceção {ex.id}")
    db.flush()
    if aprovar:
        publicar_evento(db, "supplier_exception_granted", "supplier_exception", ex.id, 1, coligada_id=c.coligada_id,
                        ator=f"usuario:{ctx.usuario.id}", dados={"fornecedor_id": c.fornecedor_id, "usos": ex.usos_maximos,
                                                                  "validade": ex.validade.isoformat()})
    return ex


def convidar(db: Session, ctx, dados) -> tuple[CicloFornecedor, str]:
    f = db.get(Parceiro, dados.fornecedor_id)
    if f is None or not f.eh_fornecedor or f.coligada_id not in (None, ctx.coligada.id):
        raise RegraNegocio("Fornecedor inválido")
    if not dados.categorias:
        raise RegraNegocio("Defina a categoria e o escopo do convite")
    _categorias(db, ctx.coligada.id, dados.categorias)
    if dados.risco not in ("BAIXO", "MEDIO", "ALTO"):
        raise RegraNegocio("Risco inválido")
    c = db.scalar(select(CicloFornecedor).where(CicloFornecedor.coligada_id == ctx.coligada.id,
                                                CicloFornecedor.fornecedor_id == f.id))
    if c is not None and c.estado not in ("CANDIDATO",):
        raise RegraNegocio(f"Fornecedor já está no ciclo ({c.estado.lower().replace('_', ' ')})")
    if c is None:
        c = CicloFornecedor(coligada_id=ctx.coligada.id, fornecedor_id=f.id, historico=[])
        db.add(c)
    token = secrets.token_urlsafe(32)
    c.responsavel_id, c.risco, c.categorias = dados.responsavel_id or ctx.usuario.id, dados.risco, list(dict.fromkeys(dados.categorias))
    c.convite_hash, c.convite_expira = hashlib.sha256(token.encode()).hexdigest(), agora() + timedelta(days=dados.validade_dias)
    c.estado = "CADASTRO_SOLICITADO"
    _hist(c, ctx.usuario.id, "CONVIDAR", f"{len(c.categorias)} categoria(s); expira em {c.convite_expira:%d/%m/%Y}")
    db.flush()
    publicar_evento(db, "supplier_qualification_requested", "supplier_lifecycle", c.id, c.versao, coligada_id=c.coligada_id,
                    ator=f"usuario:{ctx.usuario.id}", dados={"fornecedor_id": c.fornecedor_id, "categorias": c.categorias, "risco": c.risco})
    return c, token


def ciclo_do_convite(db: Session, token: str) -> CicloFornecedor:
    c = db.scalar(select(CicloFornecedor).where(CicloFornecedor.convite_hash == hashlib.sha256(token.encode()).hexdigest()))
    if c is None or c.convite_expira is None or c.convite_expira < agora():
        raise HTTPException(404, "Convite inválido ou expirado")
    if c.estado not in ("CADASTRO_SOLICITADO", "EM_ANALISE"):
        raise HTTPException(403, "Convite já encerrado")
    return c


def anexar_documento(db: Session, c: CicloFornecedor, tipo: str, emissao: date, validade: date | None, nome: str,
                     conteudo: bytes, origem: str) -> DocumentoCicloFornecedor:
    if not conteudo:
        raise RegraNegocio("Arquivo vazio")
    if len(conteudo) > 15 * 1024 * 1024:
        raise RegraNegocio("Arquivo acima de 15 MB")
    if emissao > date.today():
        raise RegraNegocio("Emissão no futuro")
    if validade and validade < date.today():
        raise RegraNegocio("Documento já vencido")
    d = DocumentoCicloFornecedor(tipo=texto(tipo, "Tipo do documento", 2)[:40].upper(), emissao=emissao, validade=validade,
                            nome=nome[:200], tamanho=len(conteudo), sha256=hashlib.sha256(conteudo).hexdigest(),
                            conteudo=conteudo, origem=origem, enviado_em=agora(), status="PENDENTE")
    c.documentos.append(d)
    _hist(c, None, "DOCUMENTO", f"{d.tipo} ({origem.lower()}) sha256 {d.sha256[:12]}…")
    db.flush()
    return d


def exigidos(db: Session, c: CicloFornecedor) -> set[str]:
    tipos = set()
    for cat in _categorias(db, c.coligada_id, c.categorias):
        tipos |= {t.strip().upper() for t in (cat.documentos_exigidos or "").split(",") if t.strip()}
    return tipos


def concluir_envio(db: Session, c: CicloFornecedor, usuario_id: int | None) -> CicloFornecedor:
    if c.estado != "CADASTRO_SOLICITADO":
        raise RegraNegocio("O envio já foi concluído")
    faltam = exigidos(db, c) - {d.tipo for d in c.documentos if d.status != "REJEITADO"}
    if faltam:
        raise RegraNegocio(f"Documentos exigidos ainda não enviados: {', '.join(sorted(faltam))}")
    if not c.documentos:
        raise RegraNegocio("Envie ao menos um documento (cadastro e declarações)")
    c.estado = "EM_ANALISE"
    for cat_id in c.categorias:  # checklist de homologação por categoria
        if not any(q.categoria_id == cat_id and q.status in ("EM_AVALIACAO", "AGUARDANDO_QUALIDADE") for q in c.qualificacoes):
            c.qualificacoes.append(QualificacaoCategoria(categoria_id=cat_id, status="EM_AVALIACAO", criterios=[], visitas=[],
                                                         criada_em=agora()))
    _hist(c, usuario_id, "ENVIO_CONCLUIDO", f"{len(c.documentos)} documento(s)")
    db.flush()
    return c


def revisar_documento(db: Session, ctx, c: CicloFornecedor, doc_id: int, valido: bool, motivo: str | None) -> DocumentoCicloFornecedor:
    d = next((x for x in c.documentos if x.id == doc_id), None)
    if d is None:
        raise HTTPException(404, "Documento não pertence ao ciclo")
    if not valido:
        motivo = texto(motivo, "Motivo da rejeição", 10)
    d.status, d.revisado_por_id, d.motivo = ("VALIDO" if valido else "REJEITADO"), ctx.usuario.id, motivo
    _hist(c, ctx.usuario.id, "REVISAR_DOCUMENTO", f"{d.tipo}: {d.status}")
    flag_modified(c, "historico")
    db.flush()
    return d


def _qual(c: CicloFornecedor, qid: int) -> QualificacaoCategoria:
    q = next((x for x in c.qualificacoes if x.id == qid), None)
    if q is None:
        raise HTTPException(404, "Qualificação não pertence ao ciclo")
    return q


def avaliar(db: Session, ctx, c: CicloFornecedor, qid: int, dados) -> QualificacaoCategoria:
    conferir(c, dados.versao)
    q = _qual(c, qid)
    if q.status != "EM_AVALIACAO":
        raise RegraNegocio("Qualificação não está em avaliação")
    if not dados.criterios:
        raise RegraNegocio("Informe os critérios técnicos")
    if sum(x.peso for x in dados.criterios) != 100:
        raise RegraNegocio("A soma dos pesos dos critérios deve ser 100")
    for x in dados.criterios:
        if not 0 <= x.nota <= 100:
            raise RegraNegocio("Notas de 0 a 100")
        texto(x.evidencia, f"Evidência do critério {x.criterio}", 5)
    if c.risco == "ALTO" and not dados.visitas:
        raise RegraNegocio("Risco alto exige visita técnica registrada")
    q.criterios = [x.model_dump() for x in dados.criterios]
    q.visitas = [{**v.model_dump(), "data": v.data.isoformat()} for v in dados.visitas]
    q.pontuacao = Decimal(sum(x.peso * x.nota for x in dados.criterios)) / 100
    flag_modified(c, "historico")
    _hist(c, ctx.usuario.id, "AVALIAR", f"categoria {q.categoria_id}: {q.pontuacao}")
    db.flush()
    return q


def _validade_homologacao(c: CicloFornecedor, exig: set[str]) -> date:
    limite = date.today() + timedelta(days=365)
    for d in c.documentos:
        if d.status == "VALIDO" and d.tipo in exig and d.validade:
            limite = min(limite, d.validade)
    return limite


def _efetivar(db: Session, ctx, c: CicloFornecedor, q: QualificacaoCategoria) -> None:
    if c.estado == "PILOTO":  # V10 CPR-04
        raise RegraNegocio("Fornecedor em piloto: conclua o piloto (com o scorecard) antes da homologação plena")
    from app.modules.compras.models_p2p import HomologacaoCategoria
    h = db.scalar(select(HomologacaoCategoria).where(HomologacaoCategoria.fornecedor_id == c.fornecedor_id,
                                                     HomologacaoCategoria.categoria_id == q.categoria_id,
                                                     HomologacaoCategoria.coligada_id == c.coligada_id))
    if h is None:
        h = HomologacaoCategoria(coligada_id=c.coligada_id, fornecedor_id=c.fornecedor_id, categoria_id=q.categoria_id,
                                 solicitante_id=c.responsavel_id)
        db.add(h)
    h.status, h.validade, h.aprovado_por, h.aprovado_em = "APROVADA", q.validade, ctx.usuario.id, agora()
    h.risco_compliance, h.avaliacao_qualidade = c.risco, int(q.pontuacao or 0)
    h.parecer = f"Desenvolvimento de fornecedor: {q.parecer or ''}"[:500]
    db.flush()
    q.homologacao_id, q.status = h.id, "APROVADA"
    if c.estado in ("EM_ANALISE",):
        c.estado = "HABILITADO"
    publicar_evento(db, "supplier_approved", "supplier_qualification", q.id, 1, coligada_id=c.coligada_id,
                    ator=f"usuario:{ctx.usuario.id}", dados={"fornecedor_id": c.fornecedor_id, "categoria_id": q.categoria_id,
                                                              "validade": q.validade.isoformat()})


def aprovar(db: Session, ctx, c: CicloFornecedor, qid: int, papel: str, parecer: str, versao: int | None) -> QualificacaoCategoria:
    """papel COMPRAS (sempre) e QUALIDADE (risco alto) — pessoas diferentes."""
    conferir(c, versao)
    q = _qual(c, qid)
    exig = exigidos(db, c)
    if papel == "COMPRAS":
        if q.status != "EM_AVALIACAO":
            raise RegraNegocio("Qualificação não está em avaliação")
        if q.pontuacao is None:
            raise RegraNegocio("Avalie os critérios técnicos antes")
        if q.pontuacao < 70:
            raise RegraNegocio(f"Pontuação {q.pontuacao} abaixo do mínimo de 70")
        pendentes = [t for t in exig if not any(d.tipo == t and d.status == "VALIDO" and (d.validade is None or d.validade >= date.today())
                                                 for d in c.documentos)]
        if pendentes:
            raise RegraNegocio(f"Documentos exigidos sem validação ou vencidos: {', '.join(sorted(pendentes))}")
        q.aprovado_compras_por_id, q.parecer = ctx.usuario.id, texto(parecer, "Parecer", 10)
        q.validade = _validade_homologacao(c, exig)
        if c.risco == "ALTO":
            q.status = "AGUARDANDO_QUALIDADE"
        else:
            _efetivar(db, ctx, c, q)
    elif papel == "QUALIDADE":
        if q.status != "AGUARDANDO_QUALIDADE":
            raise RegraNegocio("Não há aprovação da Qualidade pendente")
        if not (ctx.usuario.admin or ctx.pode("QUA_HOMOLOGACAO", "avaliar")):
            raise HTTPException(403, "Aprovação da Qualidade exige permissão de homologação da Qualidade")
        if ctx.usuario.id == q.aprovado_compras_por_id:
            raise HTTPException(403, "A aprovação da Qualidade é de outra pessoa (segregação)")
        q.aprovado_qualidade_por_id = ctx.usuario.id
        q.parecer = f"{q.parecer} | Qualidade: {texto(parecer, 'Parecer da Qualidade', 10)}"
        _efetivar(db, ctx, c, q)
    else:
        raise RegraNegocio("Papel inválido")
    _hist(c, ctx.usuario.id, f"APROVAR_{papel}", f"categoria {q.categoria_id}")
    db.flush()
    return q


def reprovar(db: Session, ctx, c: CicloFornecedor, qid: int, parecer: str, versao: int | None) -> QualificacaoCategoria:
    conferir(c, versao)
    q = _qual(c, qid)
    if q.status not in ("EM_AVALIACAO", "AGUARDANDO_QUALIDADE"):
        raise RegraNegocio("Qualificação já decidida")
    q.status, q.parecer = "REPROVADA", texto(parecer, "Parecer", 10)
    _hist(c, ctx.usuario.id, "REPROVAR", f"categoria {q.categoria_id}")
    db.flush()
    return q


def requalificar(db: Session, ctx, c: CicloFornecedor, categoria_id: int, motivo: str, versao: int | None) -> QualificacaoCategoria:
    conferir(c, versao)
    _categorias(db, c.coligada_id, [categoria_id])
    if any(q.categoria_id == categoria_id and q.status in ("EM_AVALIACAO", "AGUARDANDO_QUALIDADE") for q in c.qualificacoes):
        raise RegraNegocio("Já há qualificação em andamento nesta categoria")
    if categoria_id not in c.categorias:
        c.categorias = [*c.categorias, categoria_id]
    q = QualificacaoCategoria(categoria_id=categoria_id, status="EM_AVALIACAO", criterios=[], visitas=[], criada_em=agora(),
                              parecer=f"Requalificação: {texto(motivo, 'Motivo', 10)}")
    c.qualificacoes.append(q)
    if c.estado == "BLOQUEADO":
        c.estado = "EM_ANALISE"
    _hist(c, ctx.usuario.id, "REQUALIFICAR", f"categoria {categoria_id}")
    db.flush()
    return q


# ---- scorecard ---------------------------------------------------------------------------------

def regra_vigente(db: Session, coligada_id: int) -> RegraScorecard:
    r = db.scalar(select(RegraScorecard).where(RegraScorecard.coligada_id == coligada_id, RegraScorecard.vigente.is_(True)))
    if r is None:
        r = RegraScorecard(coligada_id=coligada_id, numero=1, vigente=True, limite_acompanhamento=70, limite_critico=50,
                           indicadores=[{"codigo": "PRAZO", "peso": 40}, {"codigo": "QUALIDADE", "peso": 40},
                                        {"codigo": "PRECO", "peso": 10}, {"codigo": "REINCIDENCIA", "peso": 10}])
        db.add(r)
        db.flush()
    return r


def nova_regra(db: Session, coligada_id: int, dados) -> RegraScorecard:
    if sum(i.peso for i in dados.indicadores) != 100:
        raise RegraNegocio("A soma dos pesos deve ser 100")
    if any(i.codigo not in INDICADORES for i in dados.indicadores):
        raise RegraNegocio("Indicador desconhecido")
    if not dados.limite_critico < dados.limite_acompanhamento:
        raise RegraNegocio("O limite crítico deve ser menor que o de acompanhamento")
    atual = regra_vigente(db, coligada_id)
    atual.vigente = False
    r = RegraScorecard(coligada_id=coligada_id, numero=atual.numero + 1, vigente=True,
                       indicadores=[i.model_dump() for i in dados.indicadores],
                       limite_acompanhamento=dados.limite_acompanhamento, limite_critico=dados.limite_critico)
    db.add(r)
    db.flush()
    return r


def calcular(db: Session, ctx, c: CicloFornecedor, inicio: date, fim: date) -> Scorecard:
    from app.modules.compras.gestao import apurar_metricas
    if c.estado not in ("HABILITADO", "EM_MONITORAMENTO", "SOB_ACOMPANHAMENTO", "PILOTO"):  # PILOTO: V10 CPR-04
        raise RegraNegocio("Scorecard só para fornecedor habilitado")
    if fim < inicio or fim > date.today():
        raise RegraNegocio("Período inválido")
    r = regra_vigente(db, c.coligada_id)
    m = apurar_metricas(db, c.coligada_id, c.fornecedor_id, inicio, fim)
    valores = {"PRAZO": m["entrega_no_prazo"], "QUALIDADE": m["qualidade"], "PRECO": m["preco_competitivo"],
               "REINCIDENCIA": (max(Decimal(0), Decimal(100) - 20 * m["reincidencias"]) if m["recebimentos"] else None),
               "RESPOSTA": m["resposta"]}
    bases = {"PRAZO": m["recebimentos"], "QUALIDADE": m["recebimentos"], "PRECO": m["rfqs_disputadas"],
             "REINCIDENCIA": m["recebimentos"], "RESPOSTA": m["ocs_respondidas"]}
    metricas = []
    indicadores = list(r.indicadores)
    if all(i["codigo"] != "RESPOSTA" for i in indicadores):  # V10 AUT-020: aparece sem pesar na nota
        indicadores.append({"codigo": "RESPOSTA", "peso": 0})
    for i in indicadores:
        v = valores[i["codigo"]]
        metricas.append({"indicador": i["codigo"], "peso": i["peso"], "formula": INDICADORES[i["codigo"]],
                         "resultado": float(v) if v is not None else None, "base": bases[i["codigo"]],
                         "origem": "recebimentos, divergências e RFQs do período",
                         "situacao": "AVALIADO" if v is not None else "NAO_AVALIADO"})
    validas = [x for x in metricas if x["resultado"] is not None]
    peso = sum(x["peso"] for x in validas)
    nota = (Decimal(str(sum(x["peso"] * x["resultado"] for x in validas))) / peso).quantize(Decimal("0.01")) if peso else None
    s = Scorecard(ciclo_id=c.id, periodo_inicio=inicio, periodo_fim=fim, regra_id=r.id, regra_numero=r.numero,
                  estado="CALCULADO" if nota is not None else "SEM_BASE", metricas=metricas, nota=nota,
                  ocorrencias=_ocorrencias(db, c, inicio, fim))
    db.add(s)
    db.flush()
    return s


def _ocorrencias(db: Session, c: CicloFornecedor, inicio: date, fim: date) -> list[dict]:
    from app.modules.compras.models import OrdemCompra
    from app.modules.compras.models_p2p import Divergencia, Recebimento
    from app.modules.core.models import Filial
    filiais = [f.id for f in db.scalars(select(Filial).where(Filial.coligada_id == c.coligada_id))]
    saida = []
    for r in db.scalars(select(Recebimento).join(OrdemCompra, OrdemCompra.id == Recebimento.ordem_id).where(
            OrdemCompra.fornecedor_id == c.fornecedor_id, OrdemCompra.filial_id.in_(filiais or [0]),
            Recebimento.data_conferencia >= inicio, Recebimento.data_conferencia <= fim)):
        oc = db.get(OrdemCompra, r.ordem_id)
        atraso = (r.data_conferencia - oc.data_prometida).days if oc.data_prometida else 0
        defeito = sum((i.quantidade_entregue - i.quantidade_aceita for i in r.itens), Decimal(0))
        if atraso > 0 or defeito > 0:
            saida.append({"pedido": oc.numero, "atraso": max(atraso, 0), "defeito": float(defeito), "tratamento": None})
    for dv in db.scalars(select(Divergencia).where(Divergencia.ordem_id.in_(
            select(OrdemCompra.id).where(OrdemCompra.fornecedor_id == c.fornecedor_id)))):
        criado = getattr(dv, "criado_em", None)
        if criado is None or inicio <= criado.date() <= fim:
            saida.append({"pedido": db.get(OrdemCompra, dv.ordem_id).numero, "atraso": 0, "defeito": None,
                          "tratamento": getattr(dv, "status", None)})
    return saida[:200]


def _scorecard(db: Session, c: CicloFornecedor, sid: int) -> Scorecard:
    s = db.get(Scorecard, sid)
    if s is None or s.ciclo_id != c.id:
        raise HTTPException(404, "Scorecard não pertence ao fornecedor")
    return s


def contestar(db: Session, ctx, c: CicloFornecedor, sid: int, motivo: str, versao: int | None) -> Scorecard:
    s = _scorecard(db, c, sid)
    conferir(s, versao)
    if s.estado != "CALCULADO":
        raise RegraNegocio("Só se contesta scorecard calculado e ainda não publicado")
    s.estado, s.contestacao = "CONTESTADO", texto(motivo, "Motivo da contestação", 15)
    db.flush()
    return s


def responder(db: Session, ctx, c: CicloFornecedor, sid: int, resposta: str, recalcular: bool, versao: int | None) -> Scorecard:
    s = _scorecard(db, c, sid)
    conferir(s, versao)
    if s.estado != "CONTESTADO":
        raise RegraNegocio("Não há contestação pendente")
    s.resposta_contestacao = texto(resposta, "Resposta à contestação", 15)
    if recalcular:
        novo = calcular(db, ctx, c, s.periodo_inicio, s.periodo_fim)
        s.metricas, s.nota, s.ocorrencias = novo.metricas, novo.nota, novo.ocorrencias
        db.delete(novo)
    s.estado = "CALCULADO" if s.nota is not None else "SEM_BASE"
    db.flush()
    return s


def publicar(db: Session, ctx, c: CicloFornecedor, sid: int, versao: int | None) -> Scorecard:
    s = _scorecard(db, c, sid)
    conferir(s, versao)
    if s.estado == "SEM_BASE":
        raise RegraNegocio("Sem base no período (denominador zero): não há o que avaliar — não se presume nota")
    if s.estado != "CALCULADO":
        raise RegraNegocio("Resolva a contestação antes de publicar")
    s.estado, s.publicado_em, s.publicado_por_id = "PUBLICADO", agora(), ctx.usuario.id
    r = db.get(RegraScorecard, s.regra_id)
    if c.estado == "PILOTO":  # V10 CPR-04: o scorecard do piloto não muda o estado; quem conclui é o piloto
        pass
    elif s.nota < r.limite_acompanhamento:
        c.estado = "SOB_ACOMPANHAMENTO"
    elif c.estado in ("HABILITADO",):
        c.estado = "EM_MONITORAMENTO"
    _hist(c, ctx.usuario.id, "PUBLICAR_SCORECARD", f"nota {s.nota} (regra v{s.regra_numero})")
    db.flush()
    publicar_evento(db, "scorecard_published", "supplier_scorecard", s.id, 1, coligada_id=c.coligada_id, ator=f"usuario:{ctx.usuario.id}",
                    dados={"fornecedor_id": c.fornecedor_id, "nota": float(s.nota), "regra": s.regra_numero,
                           "acompanhamento": c.estado == "SOB_ACOMPANHAMENTO"})
    return s


def abrir_plano(db: Session, ctx, c: CicloFornecedor, dados) -> PlanoMelhoria:
    if c.estado != "SOB_ACOMPANHAMENTO":
        raise RegraNegocio("Plano de melhoria para fornecedor sob acompanhamento")
    if not dados.acoes:
        raise RegraNegocio("Informe as ações do plano")
    if db.scalar(select(PlanoMelhoria.id).where(PlanoMelhoria.ciclo_id == c.id, PlanoMelhoria.estado.in_(("ABERTO", "CONCLUIDO")))):
        raise RegraNegocio("Já há plano de melhoria em andamento")
    p = PlanoMelhoria(ciclo_id=c.id, scorecard_id=dados.scorecard_id, estado="ABERTO", prazo=dados.prazo,
                      acoes=[{**a.model_dump(), "prazo": a.prazo.isoformat(), "concluida": False} for a in dados.acoes])
    db.add(p)
    _hist(c, ctx.usuario.id, "PLANO_MELHORIA", f"{len(dados.acoes)} ação(ões) até {dados.prazo:%d/%m/%Y}")
    db.flush()
    return p


def concluir_plano(db: Session, ctx, p: PlanoMelhoria, evidencia: str) -> PlanoMelhoria:
    if p.estado != "ABERTO":
        raise RegraNegocio("Plano não está aberto")
    p.acoes = [{**a, "concluida": True} for a in p.acoes]
    p.estado, p.parecer = "CONCLUIDO", texto(evidencia, "Evidências do plano", 15)
    db.flush()
    return p


def validar_plano(db: Session, ctx, c: CicloFornecedor, p: PlanoMelhoria, eficaz: bool, parecer: str) -> PlanoMelhoria:
    if p.estado != "CONCLUIDO":
        raise RegraNegocio("Valide depois de concluído")
    if ctx.usuario.id == c.responsavel_id:
        raise HTTPException(403, "A validação do plano é de outra pessoa que não o responsável pelo fornecedor")
    p.estado, p.validado_por_id = ("VALIDADO" if eficaz else "INEFICAZ"), ctx.usuario.id
    p.parecer = f"{p.parecer} | Validação: {texto(parecer, 'Parecer', 10)}"
    if eficaz and c.estado == "SOB_ACOMPANHAMENTO":
        c.estado = "EM_MONITORAMENTO"
    _hist(c, ctx.usuario.id, "VALIDAR_PLANO", p.estado)
    flag_modified(c, "historico")
    db.flush()
    return p


def evidencias_de_falha(db: Session, c: CicloFornecedor) -> dict:
    from app.modules.qualidade.models import NaoConformidade
    regra = regra_vigente(db, c.coligada_id)
    criticos = list(db.scalars(select(Scorecard).where(Scorecard.ciclo_id == c.id, Scorecard.estado == "PUBLICADO",
                                                       Scorecard.nota < regra.limite_critico)))
    ncs = db.scalar(select(func.count()).select_from(NaoConformidade).where(
        NaoConformidade.fornecedor_id == c.fornecedor_id, NaoConformidade.severidade.in_(("ALTA", "CRITICA")),
        NaoConformidade.status != "CANCELADA")) or 0
    planos_ineficazes = db.scalar(select(func.count()).select_from(PlanoMelhoria).where(
        PlanoMelhoria.ciclo_id == c.id, PlanoMelhoria.estado == "INEFICAZ")) or 0
    return {"scorecards_criticos": len(criticos), "ncs_graves": ncs, "planos_ineficazes": planos_ineficazes,
            "recorrente": len(criticos) >= 2 or (ncs >= 1 and (len(criticos) >= 1 or planos_ineficazes >= 1)) or ncs >= 2}


def bloquear(db: Session, ctx, c: CicloFornecedor, justificativa: str, versao: int | None) -> CicloFornecedor:
    conferir(c, versao)
    if c.estado == "BLOQUEADO":
        raise RegraNegocio("Fornecedor já bloqueado")
    ev = evidencias_de_falha(db, c)
    if not ev["recorrente"]:
        raise RegraNegocio("Bloqueio exige falha grave recorrente documentada (2 scorecards críticos, 2 NCs graves, "
                           "ou NC grave com scorecard crítico ou plano ineficaz)")
    from app.modules.compras.models_p2p import HomologacaoCategoria
    c.estado, c.motivo = "BLOQUEADO", texto(justificativa, "Justificativa do bloqueio", 20)
    for h in db.scalars(select(HomologacaoCategoria).where(HomologacaoCategoria.fornecedor_id == c.fornecedor_id,
                                                           HomologacaoCategoria.coligada_id == c.coligada_id,
                                                           HomologacaoCategoria.status == "APROVADA")):
        h.status, h.parecer = "SUSPENSA", f"Bloqueio do desenvolvimento de fornecedor: {c.motivo}"[:500]
    for q in c.qualificacoes:
        if q.status == "APROVADA":
            q.status = "SUSPENSA"
    _hist(c, ctx.usuario.id, "BLOQUEAR", f"{ev}")
    db.flush()
    publicar_evento(db, "supplier_blocked", "supplier_lifecycle", c.id, c.versao, coligada_id=c.coligada_id,
                    ator=f"usuario:{ctx.usuario.id}", dados={"fornecedor_id": c.fornecedor_id})
    return c


# ---- rotas -------------------------------------------------------------------------------------

router = APIRouter(prefix="/compras", tags=["Compras — desenvolvimento e homologação de fornecedor (WF-05)"])


class ConvidarIn(BaseModel):
    fornecedor_id: int
    categorias: list[int]
    risco: str = "MEDIO"
    responsavel_id: int | None = None
    validade_dias: int = Field(default=15, ge=1, le=60)


class VersaoIn(BaseModel):
    versao: int | None = None


class RevisarIn(BaseModel):
    valido: bool
    motivo: str | None = None


class CriterioIn(BaseModel):
    criterio: str = Field(min_length=2, max_length=120)
    peso: int
    nota: float
    evidencia: str


class VisitaIn(BaseModel):
    data: date
    resultado: str = Field(min_length=3, max_length=300)
    acoes: str | None = None


class AvaliarIn(BaseModel):
    criterios: list[CriterioIn]
    visitas: list[VisitaIn] = []
    versao: int | None = None


class AprovarIn(BaseModel):
    papel: str = Field(pattern="^(COMPRAS|QUALIDADE)$")
    parecer: str
    versao: int | None = None


class ParecerIn(BaseModel):
    parecer: str
    versao: int | None = None


class RequalificarIn(BaseModel):
    categoria_id: int
    motivo: str
    versao: int | None = None


class IndicadorIn(BaseModel):
    codigo: str
    peso: int


class RegraIn(BaseModel):
    indicadores: list[IndicadorIn]
    limite_acompanhamento: float = 70
    limite_critico: float = 50


class PeriodoIn(BaseModel):
    inicio: date
    fim: date


class MotivoIn(BaseModel):
    motivo: str
    versao: int | None = None


class RespostaIn(BaseModel):
    resposta: str
    recalcular: bool = False
    versao: int | None = None


class AcaoIn(BaseModel):
    acao: str = Field(min_length=5, max_length=300)
    responsavel: str = Field(min_length=2, max_length=120)
    prazo: date


class PlanoIn(BaseModel):
    scorecard_id: int | None = None
    prazo: date
    acoes: list[AcaoIn]


class EvidenciaIn(BaseModel):
    evidencia: str


class ValidarPlanoIn(BaseModel):
    eficaz: bool
    parecer: str


def _c(db, ctx, id) -> CicloFornecedor:
    c = db.get(CicloFornecedor, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Ciclo de fornecedor não encontrado")
    return c


def _nome(db, uid):
    u = db.get(Usuario, uid) if uid else None
    return u.nome if u else None


def _saida(db, c: CicloFornecedor) -> dict:
    from app.modules.compras.models_p2p import CategoriaCompra
    f = db.get(Parceiro, c.fornecedor_id)
    cats = {x: db.get(CategoriaCompra, x) for x in c.categorias}
    scs = list(db.scalars(select(Scorecard).where(Scorecard.ciclo_id == c.id).order_by(Scorecard.id.desc())))
    planos = list(db.scalars(select(PlanoMelhoria).where(PlanoMelhoria.ciclo_id == c.id).order_by(PlanoMelhoria.id.desc())))
    return {
        "id": c.id, "fornecedor_id": f.id, "fornecedor": f.nome, "estado": c.estado, "risco": c.risco,
        "responsavel": _nome(db, c.responsavel_id), "responsavel_id": c.responsavel_id, "motivo": c.motivo,
        "categorias": [{"id": i, "nome": cats[i].nome if cats[i] else i} for i in c.categorias],
        "documentos_exigidos": sorted(exigidos(db, c)), "convite_expira": c.convite_expira, "versao": c.versao,
        "documentos": [{"id": d.id, "tipo": d.tipo, "emissao": d.emissao, "validade": d.validade, "nome": d.nome, "sha256": d.sha256,
                        "origem": d.origem, "status": d.status, "motivo": d.motivo, "revisado_por": _nome(db, d.revisado_por_id)}
                       for d in c.documentos],
        "qualificacoes": [{"id": q.id, "categoria_id": q.categoria_id, "categoria": getattr(db.get(CategoriaCompra, q.categoria_id), "nome", None),
                           "status": q.status, "criterios": q.criterios, "visitas": q.visitas,
                           "pontuacao": float(q.pontuacao) if q.pontuacao is not None else None, "validade": q.validade,
                           "aprovado_compras": _nome(db, q.aprovado_compras_por_id),
                           "aprovado_qualidade": _nome(db, q.aprovado_qualidade_por_id), "parecer": q.parecer} for q in c.qualificacoes],
        "scorecards": [{"id": s.id, "periodo_inicio": s.periodo_inicio, "periodo_fim": s.periodo_fim, "regra": s.regra_numero,
                        "estado": s.estado, "nota": float(s.nota) if s.nota is not None else None, "metricas": s.metricas,
                        "ocorrencias": s.ocorrencias, "contestacao": s.contestacao, "resposta": s.resposta_contestacao,
                        "versao": s.versao} for s in scs],
        "planos": [{"id": p.id, "estado": p.estado, "prazo": p.prazo, "acoes": p.acoes, "parecer": p.parecer,
                    "validado_por": _nome(db, p.validado_por_id)} for p in planos],
        "falhas": evidencias_de_falha(db, c), "historico": c.historico,
    }


@router.get("/fornecedores-ciclo")
def listar(estado: str | None = None, ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    stmt = select(CicloFornecedor).where(CicloFornecedor.coligada_id == ctx.coligada.id)
    if estado:
        stmt = stmt.where(CicloFornecedor.estado == estado)
    saida = []
    for c in db.scalars(stmt.order_by(CicloFornecedor.id.desc())):
        f = db.get(Parceiro, c.fornecedor_id)
        saida.append({"id": c.id, "fornecedor": f.nome, "estado": c.estado, "risco": c.risco,
                      "categorias": len(c.categorias), "responsavel": _nome(db, c.responsavel_id)})
    return saida


@router.get("/fornecedores-ciclo/{id}")
def obter(id: int, ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    return _saida(db, _c(db, ctx, id))


@router.post("/fornecedores-ciclo/convites", status_code=201)
def convidar_rota(dados: ConvidarIn, ctx: Contexto = Depends(perm(RECURSO, "convidar")), db: Session = Depends(get_db)):
    c, token = convidar(db, ctx, dados)
    db.commit()
    return {**_saida(db, c), "token_convite": token,
            "aviso": "Envie este código ao fornecedor pelo canal oficial; ele só serve para enviar documentos deste cadastro "
                     "até a data de expiração e não será exibido de novo."}


@router.post("/fornecedores-ciclo/{id}/documentos", status_code=201)
async def anexar_interno(id: int, tipo: str = Form(...), emissao: date = Form(...), validade: date | None = Form(None),
                         arquivo: UploadFile = File(...), ctx: Contexto = Depends(perm(RECURSO, "revisar")), db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    try:
        anexar_documento(db, c, tipo, emissao, validade, arquivo.filename or "documento", await arquivo.read(15 * 1024 * 1024 + 1), "INTERNO")
    finally:
        await arquivo.close()
    db.commit()
    return _saida(db, c)


@router.post("/convites-fornecedor/{token}/documentos", status_code=201)
async def anexar_convite(token: str, tipo: str = Form(...), emissao: date = Form(...), validade: date | None = Form(None),
                         arquivo: UploadFile = File(...), db: Session = Depends(get_db)):
    """Uso limitado do convite: o fornecedor só envia documentos deste cadastro, até a expiração."""
    c = ciclo_do_convite(db, token)
    try:
        d = anexar_documento(db, c, tipo, emissao, validade, arquivo.filename or "documento", await arquivo.read(15 * 1024 * 1024 + 1), "CONVITE")
    finally:
        await arquivo.close()
    db.commit()
    return {"recebido": d.tipo, "sha256": d.sha256, "exigidos": sorted(exigidos(db, c)),
            "enviados": sorted({x.tipo for x in c.documentos})}


@router.post("/convites-fornecedor/{token}/concluir")
def concluir_convite(token: str, db: Session = Depends(get_db)):
    c = ciclo_do_convite(db, token)
    concluir_envio(db, c, None)
    db.commit()
    return {"estado": c.estado}


@router.post("/fornecedores-ciclo/{id}/concluir-envio")
def concluir_interno(id: int, ctx: Contexto = Depends(perm(RECURSO, "revisar")), db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    concluir_envio(db, c, ctx.usuario.id)
    db.commit()
    return _saida(db, c)


@router.post("/fornecedores-ciclo/{id}/documentos/{doc_id}/revisar")
def revisar_rota(id: int, doc_id: int, dados: RevisarIn, ctx: Contexto = Depends(perm(RECURSO, "revisar")), db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    revisar_documento(db, ctx, c, doc_id, dados.valido, dados.motivo)
    db.commit()
    return _saida(db, c)


@router.post("/fornecedores-ciclo/{id}/qualificacoes/{qid}/avaliar")
def avaliar_rota(id: int, qid: int, dados: AvaliarIn, ctx: Contexto = Depends(perm(RECURSO, "avaliar")), db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    avaliar(db, ctx, c, qid, dados)
    db.commit()
    return _saida(db, c)


@router.post("/fornecedores-ciclo/{id}/qualificacoes/{qid}/aprovar")
def aprovar_rota(id: int, qid: int, dados: AprovarIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    if dados.papel == "COMPRAS":
        ctx.exigir(RECURSO, "aprovar")
    c = _c(db, ctx, id)
    aprovar(db, ctx, c, qid, dados.papel, dados.parecer, dados.versao)
    db.commit()
    return _saida(db, c)


@router.post("/fornecedores-ciclo/{id}/qualificacoes/{qid}/reprovar")
def reprovar_rota(id: int, qid: int, dados: ParecerIn, ctx: Contexto = Depends(perm(RECURSO, "aprovar")), db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    reprovar(db, ctx, c, qid, dados.parecer, dados.versao)
    db.commit()
    return _saida(db, c)


@router.post("/fornecedores-ciclo/{id}/requalificar", status_code=201)
def requalificar_rota(id: int, dados: RequalificarIn, ctx: Contexto = Depends(perm(RECURSO, "avaliar")), db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    requalificar(db, ctx, c, dados.categoria_id, dados.motivo, dados.versao)
    db.commit()
    return _saida(db, c)


@router.get("/scorecard/regra")
def obter_regra(ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    r = regra_vigente(db, ctx.coligada.id)
    db.commit()
    return {"numero": r.numero, "indicadores": [{**i, "formula": INDICADORES[i["codigo"]]} for i in r.indicadores],
            "limite_acompanhamento": float(r.limite_acompanhamento), "limite_critico": float(r.limite_critico)}


@router.post("/scorecard/regra", status_code=201)
def criar_regra(dados: RegraIn, ctx: Contexto = Depends(perm(RECURSO, "scorecard")), db: Session = Depends(get_db)):
    nova_regra(db, ctx.coligada.id, dados)
    db.commit()
    return obter_regra(ctx, db)


@router.post("/fornecedores-ciclo/{id}/scorecards", status_code=201)
def calcular_rota(id: int, dados: PeriodoIn, ctx: Contexto = Depends(perm(RECURSO, "scorecard")), db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    calcular(db, ctx, c, dados.inicio, dados.fim)
    db.commit()
    return _saida(db, c)


@router.post("/fornecedores-ciclo/{id}/scorecards/{sid}/contestar")
def contestar_rota(id: int, sid: int, dados: MotivoIn, ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    contestar(db, ctx, c, sid, dados.motivo, dados.versao)
    db.commit()
    return _saida(db, c)


@router.post("/fornecedores-ciclo/{id}/scorecards/{sid}/responder")
def responder_rota(id: int, sid: int, dados: RespostaIn, ctx: Contexto = Depends(perm(RECURSO, "scorecard")), db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    responder(db, ctx, c, sid, dados.resposta, dados.recalcular, dados.versao)
    db.commit()
    return _saida(db, c)


@router.post("/fornecedores-ciclo/{id}/scorecards/{sid}/publicar")
def publicar_rota(id: int, sid: int, dados: VersaoIn, ctx: Contexto = Depends(perm(RECURSO, "scorecard")), db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    publicar(db, ctx, c, sid, dados.versao)
    db.commit()
    return _saida(db, c)


@router.post("/fornecedores-ciclo/{id}/planos", status_code=201)
def abrir_plano_rota(id: int, dados: PlanoIn, ctx: Contexto = Depends(perm(RECURSO, "avaliar")), db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    abrir_plano(db, ctx, c, dados)
    db.commit()
    return _saida(db, c)


def _plano(db, c, pid) -> PlanoMelhoria:
    p = db.get(PlanoMelhoria, pid)
    if p is None or p.ciclo_id != c.id:
        raise HTTPException(404, "Plano não pertence ao fornecedor")
    return p


@router.post("/fornecedores-ciclo/{id}/planos/{pid}/concluir")
def concluir_plano_rota(id: int, pid: int, dados: EvidenciaIn, ctx: Contexto = Depends(perm(RECURSO, "avaliar")), db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    concluir_plano(db, ctx, _plano(db, c, pid), dados.evidencia)
    db.commit()
    return _saida(db, c)


@router.post("/fornecedores-ciclo/{id}/planos/{pid}/validar")
def validar_plano_rota(id: int, pid: int, dados: ValidarPlanoIn, ctx: Contexto = Depends(perm(RECURSO, "aprovar")), db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    validar_plano(db, ctx, c, _plano(db, c, pid), dados.eficaz, dados.parecer)
    db.commit()
    return _saida(db, c)


@router.post("/fornecedores-ciclo/{id}/bloquear")
def bloquear_rota(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(RECURSO, "bloquear")), db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    bloquear(db, ctx, c, dados.motivo, dados.versao)
    db.commit()
    return _saida(db, c)


class ExcecaoIn(BaseModel):
    motivo: str
    validade: date
    usos: int = 1


class DecidirExcecaoIn(BaseModel):
    aprovar: bool


@router.get("/fornecedores-ciclo/{id}/excecoes")
def listar_excecoes(id: int, ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    return [{"id": x.id, "motivo": x.motivo, "solicitante": _nome(db, x.solicitante_id), "aprovado_por": _nome(db, x.aprovado_por_id),
             "validade": x.validade, "usos": x.usos, "usos_maximos": x.usos_maximos, "status": x.status}
            for x in db.scalars(select(ExcecaoFornecedor).where(ExcecaoFornecedor.ciclo_id == c.id).order_by(ExcecaoFornecedor.id.desc()))]


@router.post("/fornecedores-ciclo/{id}/excecoes", status_code=201)
def solicitar_excecao_rota(id: int, dados: ExcecaoIn, ctx: Contexto = Depends(perm(RECURSO, "avaliar")), db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    solicitar_excecao(db, ctx, c, dados.motivo, dados.validade, dados.usos)
    db.commit()
    return listar_excecoes(id, ctx, db)


@router.post("/fornecedores-ciclo/{id}/excecoes/{ex_id}/decidir")
def decidir_excecao_rota(id: int, ex_id: int, dados: DecidirExcecaoIn, ctx: Contexto = Depends(perm(RECURSO, "bloquear")),
                         db: Session = Depends(get_db)):
    c = _c(db, ctx, id)
    decidir_excecao(db, ctx, c, ex_id, dados.aprovar)
    db.commit()
    return listar_excecoes(id, ctx, db)
