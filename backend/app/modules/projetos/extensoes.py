"""Projetos — complementos v5/v6 do domínio 16 (modelos, regras e rotas em um só arquivo, prefixo /projetos):

- 16-07 linha de base do cronograma (fotografia imutável + comparação com o atual);
- 16-08 arquivos do entregável com versão e SHA-256 (congelam no aceite);
- 16-11 aceite técnico por versão do arquivo, separado e anterior ao aceite do cliente;
- 16-10 mudança aprovada sobre entregável aceito gera nova revisão da entrega (a aceita fica no histórico);
- 16-01 vários contratos e empresas por projeto.
"""
import hashlib
from datetime import date, datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import JSON, ForeignKey, LargeBinary, String, Text, UniqueConstraint, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, get_db
from app.modules.core.models import Usuario
from app.modules.projetos import service as prj
from app.modules.projetos.models import Atividade, Entrega, Mudanca, Projeto
from app.modules.seguranca.service import Contexto, perm

# ---- modelos -----------------------------------------------------------------------------------


class LinhaBase(Base):
    __tablename__ = "prj_linhas_base"
    __table_args__ = (UniqueConstraint("projeto_id", "numero"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    numero: Mapped[int]
    nome: Mapped[str] = mapped_column(String(120))
    motivo: Mapped[str] = mapped_column(Text)
    atividades: Mapped[list] = mapped_column(JSON, default=list)  # [{id, codigo, inicio, fim, custo, esforco}]
    orcamento: Mapped[str | None] = mapped_column(String(30))
    fim_previsto: Mapped[date | None]
    criada_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criada_em: Mapped[datetime]


class ArquivoEntrega(Base):
    __tablename__ = "prj_entrega_arquivos"
    __table_args__ = (UniqueConstraint("entrega_id", "versao_arquivo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    entrega_id: Mapped[int] = mapped_column(ForeignKey("prj_entregas.id"), index=True)
    versao_arquivo: Mapped[int]
    nome: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[str] = mapped_column(String(100))
    tamanho: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    conteudo: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    enviado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    enviado_em: Mapped[datetime]


class AceiteTecnico(Base):
    __tablename__ = "prj_aceites_tecnicos"

    id: Mapped[int] = mapped_column(primary_key=True)
    entrega_id: Mapped[int] = mapped_column(ForeignKey("prj_entregas.id"), index=True)
    arquivo_id: Mapped[int | None] = mapped_column(ForeignKey("prj_entrega_arquivos.id"))
    sha256: Mapped[str | None] = mapped_column(String(64))
    resultado: Mapped[str] = mapped_column(String(10))  # APROVADO | REPROVADO
    parecer: Mapped[str] = mapped_column(Text)
    avaliador_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    data: Mapped[datetime]


class RevisaoEntrega(Base):
    """Elo entre a entrega aceita e a nova revisão aberta por mudança aprovada."""
    __tablename__ = "prj_entrega_revisoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    entrega_origem_id: Mapped[int] = mapped_column(ForeignKey("prj_entregas.id"), index=True)
    entrega_nova_id: Mapped[int] = mapped_column(ForeignKey("prj_entregas.id"), unique=True)
    mudanca_id: Mapped[int] = mapped_column(ForeignKey("prj_mudancas.id"))
    criada_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criada_em: Mapped[datetime]


class ContratoProjeto(Base):
    __tablename__ = "prj_projeto_contratos"
    __table_args__ = (UniqueConstraint("projeto_id", "contrato_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctr_contratos.id"))
    papel: Mapped[str] = mapped_column(String(14))  # PRINCIPAL | ADITIVO | FORNECIMENTO | SUBCONTRATO
    observacao: Mapped[str | None] = mapped_column(String(255))


class EmpresaProjeto(Base):
    __tablename__ = "prj_projeto_empresas"
    __table_args__ = (UniqueConstraint("projeto_id", "parceiro_id", "papel"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    papel: Mapped[str] = mapped_column(String(14))  # CONTRATANTE | EXECUTORA | PARCEIRA | FISCALIZADORA
    inicio: Mapped[date]
    fim: Mapped[date | None]


# ---- regras ------------------------------------------------------------------------------------

def agora() -> datetime:
    return datetime.now()


def criar_linha_base(db: Session, p: Projeto, usuario_id: int, nome: str, motivo: str) -> LinhaBase:
    if p.status in ("ENCERRADO", "CANCELADO"):
        raise RegraNegocio("Projeto encerrado ou cancelado")
    ativs = [a for a in db.scalars(select(Atividade).where(Atividade.projeto_id == p.id, Atividade.status != "CANCELADA"))
             if a.inicio_previsto and a.fim_previsto]
    if not ativs:
        raise RegraNegocio("Cronograma sem atividades datadas: nada para fotografar")
    if len((motivo or "").strip()) < 10:
        raise RegraNegocio("Motivo da linha de base: 10+ caracteres")
    n = (db.scalar(select(func.max(LinhaBase.numero)).where(LinhaBase.projeto_id == p.id)) or 0) + 1
    lb = LinhaBase(projeto_id=p.id, numero=n, nome=nome.strip(), motivo=motivo.strip(), criada_por_id=usuario_id,
                   criada_em=agora(), orcamento=str(getattr(p, "orcamento", None)), fim_previsto=getattr(p, "fim_previsto", None),
                   atividades=[{"id": a.id, "codigo": a.codigo, "descricao": a.descricao[:80], "inicio": a.inicio_previsto.isoformat(),
                                "fim": a.fim_previsto.isoformat(), "custo": str(a.custo_previsto), "esforco": str(a.esforco_previsto)}
                               for a in ativs])
    db.add(lb)
    db.flush()
    prj.evento(db, p.id, "LINHA_BASE", lb.id, "Linha de base", f"LB{n} {lb.nome}: {len(ativs)} atividades")
    return lb


def comparar(db: Session, lb: LinhaBase) -> dict:
    atuais = {a.id: a for a in db.scalars(select(Atividade).where(Atividade.projeto_id == lb.projeto_id))}
    linhas = []
    for x in lb.atividades:
        a = atuais.get(x["id"])
        if a is None:
            linhas.append({**x, "situacao": "REMOVIDA"})
            continue
        ini_b, fim_b = date.fromisoformat(x["inicio"]), date.fromisoformat(x["fim"])
        ini_a = a.inicio_real or a.inicio_previsto
        fim_a = a.fim_real or a.fim_previsto
        linhas.append({**x, "inicio_atual": ini_a, "fim_atual": fim_a, "status": a.status,
                       "desvio_inicio_dias": (ini_a - ini_b).days if ini_a else None,
                       "desvio_fim_dias": (fim_a - fim_b).days if fim_a else None,
                       "custo_atual": str(a.custo_previsto), "situacao": "CANCELADA" if a.status == "CANCELADA" else "OK"})
    novas = [{"id": a.id, "codigo": a.codigo, "descricao": a.descricao[:80], "situacao": "NOVA"}
             for i, a in atuais.items() if i not in {x["id"] for x in lb.atividades}]
    atrasos = [l["desvio_fim_dias"] for l in linhas if l.get("desvio_fim_dias")]
    return {"linha_base": lb.numero, "nome": lb.nome, "criada_em": lb.criada_em, "atividades": linhas + novas,
            "maior_atraso_dias": max(atrasos) if atrasos else 0,
            "atrasadas": sum(1 for d in atrasos if d > 0)}


def anexar_arquivo(db: Session, e: Entrega, usuario_id: int, nome: str, tipo: str, conteudo: bytes) -> ArquivoEntrega:
    if e.status in ("ACEITA", "ACEITA_COM_RESSALVA", "CANCELADA"):
        raise RegraNegocio("Entrega aceita ou cancelada: os arquivos estão congelados (mudança gera nova revisão)")
    if not conteudo:
        raise RegraNegocio("Arquivo vazio")
    if len(conteudo) > 30 * 1024 * 1024:
        raise RegraNegocio("Arquivo acima de 30 MB")
    n = (db.scalar(select(func.max(ArquivoEntrega.versao_arquivo)).where(ArquivoEntrega.entrega_id == e.id)) or 0) + 1
    a = ArquivoEntrega(entrega_id=e.id, versao_arquivo=n, nome=nome[:200], tipo=(tipo or "application/octet-stream")[:100],
                       tamanho=len(conteudo), sha256=hashlib.sha256(conteudo).hexdigest(), conteudo=conteudo,
                       enviado_por_id=usuario_id, enviado_em=agora())
    db.add(a)
    db.flush()
    prj.evento(db, e.projeto_id, "ENTREGA", e.id, "Arquivo", f"{a.nome} v{n} sha256 {a.sha256[:12]}…")
    return a


def ultimo_arquivo(db: Session, e: Entrega) -> ArquivoEntrega | None:
    return db.scalar(select(ArquivoEntrega).where(ArquivoEntrega.entrega_id == e.id).order_by(ArquivoEntrega.versao_arquivo.desc()))


def aceite_tecnico(db: Session, e: Entrega, usuario_id: int, resultado: str, parecer: str, sha256: str | None) -> AceiteTecnico:
    if e.status not in ("RASCUNHO", "ENTREGUE"):
        raise RegraNegocio("Aceite técnico antes do aceite do cliente (entrega em rascunho ou entregue)")
    if resultado not in ("APROVADO", "REPROVADO"):
        raise RegraNegocio("Resultado inválido")
    if usuario_id == e.responsavel_entrega_id:
        raise HTTPException(403, "O responsável pela entrega não faz o próprio aceite técnico")
    if len((parecer or "").strip()) < 10:
        raise RegraNegocio("Parecer técnico: 10+ caracteres")
    arq = ultimo_arquivo(db, e)
    if arq is not None and (sha256 or "").strip().lower() != arq.sha256:
        raise HTTPException(409, f"O aceite técnico vale para a versão {arq.versao_arquivo} (hash diferente do informado)")
    t = AceiteTecnico(entrega_id=e.id, arquivo_id=arq.id if arq else None, sha256=arq.sha256 if arq else None,
                      resultado=resultado, parecer=parecer.strip(), avaliador_id=usuario_id, data=agora())
    db.add(t)
    db.flush()
    prj.evento(db, e.projeto_id, "ENTREGA", e.id, f"Aceite técnico {resultado.lower()}",
               f"{e.entregavel}" + (f" arquivo v{arq.versao_arquivo}" if arq else ""))
    return t


def exigir_aceite_tecnico(db: Session, e: Entrega) -> None:
    """Chamado antes do aceite do cliente: com arquivo, precisa de aceite técnico aprovado na última versão."""
    arq = ultimo_arquivo(db, e)
    if arq is None:
        return
    ultimo = db.scalar(select(AceiteTecnico).where(AceiteTecnico.entrega_id == e.id).order_by(AceiteTecnico.id.desc()))
    if ultimo is None or ultimo.resultado != "APROVADO" or ultimo.arquivo_id != arq.id:
        raise RegraNegocio(f"Falta o aceite técnico aprovado da versão {arq.versao_arquivo} do arquivo antes do aceite do cliente")


def revisar_entrega(db: Session, e: Entrega, m: Mudanca, usuario_id: int) -> Entrega:
    if e.status not in ("ACEITA", "ACEITA_COM_RESSALVA"):
        raise RegraNegocio("Revisão por mudança só para entrega já aceita")
    if m.projeto_id != e.projeto_id or m.status != "APROVADA":
        raise RegraNegocio("A mudança deve ser deste projeto e estar aprovada")
    if db.scalar(select(RevisaoEntrega.id).where(RevisaoEntrega.entrega_origem_id == e.id, RevisaoEntrega.mudanca_id == m.id)):
        raise RegraNegocio("Esta mudança já gerou revisão desta entrega")
    p = db.get(Projeto, e.projeto_id)
    base = e.versao.lstrip("vV")
    nova_versao = f"{int(base) + 1}" if base.isdigit() else f"{e.versao}.1"
    n = Entrega(projeto_id=e.projeto_id, numero=prj.numero(db, p, "ENT"), atividade_id=e.atividade_id, entregavel=e.entregavel,
                versao=nova_versao[:20], data_entrega=date.today(), responsavel_entrega_id=e.responsavel_entrega_id,
                aceitador=e.aceitador, criterio_aceite=e.criterio_aceite, status="RASCUNHO",
                pendencias=f"Revisão pela mudança nº {m.numero}: {m.descricao[:200]}")
    db.add(n)
    db.flush()
    db.add(RevisaoEntrega(entrega_origem_id=e.id, entrega_nova_id=n.id, mudanca_id=m.id, criada_por_id=usuario_id, criada_em=agora()))
    db.flush()
    prj.evento(db, e.projeto_id, "ENTREGA", n.id, "Revisão por mudança", f"{e.entregavel} v{e.versao} → v{n.versao} (mudança {m.numero})")
    return n


# ---- rotas -------------------------------------------------------------------------------------

router = APIRouter(prefix="/projetos", tags=["Projetos — linha de base, entregáveis versionados, aceite técnico, contratos"])


class LinhaBaseIn(BaseModel):
    nome: str = Field(min_length=3, max_length=120)
    motivo: str


class AceiteTecnicoIn(BaseModel):
    resultado: str
    parecer: str
    sha256: str | None = None


class RevisarIn(BaseModel):
    mudanca_id: int


class ContratoIn(BaseModel):
    contrato_id: int
    papel: str = "PRINCIPAL"
    observacao: str | None = None


class EmpresaIn(BaseModel):
    parceiro_id: int
    papel: str
    inicio: date
    fim: date | None = None


def _projeto(db, id, ctx) -> Projeto:
    p = db.get(Projeto, id)
    if p is None or p.coligada_id != ctx.coligada.id or p.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Projeto não encontrado")
    return p


def _entrega(db, id, ctx) -> Entrega:
    e = db.get(Entrega, id)
    if e is None:
        raise HTTPException(404, "Entrega não encontrada")
    _projeto(db, e.projeto_id, ctx)
    return e


def _nome(db, uid):
    u = db.get(Usuario, uid) if uid else None
    return u.nome if u else None


@router.get("/projetos/{id}/linhas-base")
def listar_linhas_base(id: int, ctx: Contexto = Depends(perm("PRJ_CRONOGRAMA", "consultar")), db: Session = Depends(get_db)):
    _projeto(db, id, ctx)
    return [{"id": lb.id, "numero": lb.numero, "nome": lb.nome, "motivo": lb.motivo, "atividades": len(lb.atividades),
             "criada_por": _nome(db, lb.criada_por_id), "criada_em": lb.criada_em}
            for lb in db.scalars(select(LinhaBase).where(LinhaBase.projeto_id == id).order_by(LinhaBase.numero))]


@router.post("/projetos/{id}/linhas-base", status_code=201)
def criar_lb(id: int, dados: LinhaBaseIn, ctx: Contexto = Depends(perm("PRJ_CRONOGRAMA", "alterar")), db: Session = Depends(get_db)):
    lb = criar_linha_base(db, _projeto(db, id, ctx), ctx.usuario.id, dados.nome, dados.motivo)
    db.commit()
    return comparar(db, lb)


@router.get("/linhas-base/{id}/comparacao")
def comparacao(id: int, ctx: Contexto = Depends(perm("PRJ_CRONOGRAMA", "consultar")), db: Session = Depends(get_db)):
    lb = db.get(LinhaBase, id)
    if lb is None:
        raise HTTPException(404, "Linha de base não encontrada")
    _projeto(db, lb.projeto_id, ctx)
    return comparar(db, lb)


def _arquivos(db, e: Entrega) -> dict:
    arqs = list(db.scalars(select(ArquivoEntrega).where(ArquivoEntrega.entrega_id == e.id).order_by(ArquivoEntrega.versao_arquivo)))
    aceites = list(db.scalars(select(AceiteTecnico).where(AceiteTecnico.entrega_id == e.id).order_by(AceiteTecnico.id)))
    rev = db.scalar(select(RevisaoEntrega).where(RevisaoEntrega.entrega_nova_id == e.id))
    revisoes = list(db.scalars(select(RevisaoEntrega).where(RevisaoEntrega.entrega_origem_id == e.id)))
    return {"entrega_id": e.id, "status": e.status, "versao": e.versao,
            "arquivos": [{"id": a.id, "versao_arquivo": a.versao_arquivo, "nome": a.nome, "tamanho": a.tamanho, "sha256": a.sha256,
                          "enviado_por": _nome(db, a.enviado_por_id), "enviado_em": a.enviado_em} for a in arqs],
            "aceites_tecnicos": [{"id": t.id, "arquivo_id": t.arquivo_id, "sha256": t.sha256, "resultado": t.resultado,
                                  "parecer": t.parecer, "avaliador": _nome(db, t.avaliador_id), "data": t.data} for t in aceites],
            "revisao_de": rev.entrega_origem_id if rev else None,
            "revisoes": [{"entrega_id": r.entrega_nova_id, "mudanca_id": r.mudanca_id} for r in revisoes]}


@router.get("/entregas/{id}/arquivos")
def listar_arquivos(id: int, ctx: Contexto = Depends(perm("PRJ_ENTREGAS", "consultar")), db: Session = Depends(get_db)):
    return _arquivos(db, _entrega(db, id, ctx))


@router.post("/entregas/{id}/arquivos", status_code=201)
async def anexar(id: int, arquivo: UploadFile = File(...), ctx: Contexto = Depends(perm("PRJ_ENTREGAS", "alterar")),
                 db: Session = Depends(get_db)):
    e = _entrega(db, id, ctx)
    try:
        conteudo = await arquivo.read(30 * 1024 * 1024 + 1)
        anexar_arquivo(db, e, ctx.usuario.id, arquivo.filename or "arquivo", arquivo.content_type or "", conteudo)
    finally:
        await arquivo.close()
    db.commit()
    return _arquivos(db, e)


@router.get("/entregas/arquivos/{id}")
def baixar(id: int, ctx: Contexto = Depends(perm("PRJ_ENTREGAS", "consultar")), db: Session = Depends(get_db)):
    a = db.get(ArquivoEntrega, id)
    if a is None:
        raise HTTPException(404, "Arquivo não encontrado")
    _entrega(db, a.entrega_id, ctx)
    return Response(a.conteudo, media_type=a.tipo, headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(a.nome)}",
                                                            "X-Content-Type-Options": "nosniff", "X-Documento-SHA256": a.sha256})


@router.post("/entregas/{id}/aceite-tecnico", status_code=201)
def registrar_aceite_tecnico(id: int, dados: AceiteTecnicoIn, ctx: Contexto = Depends(perm("PRJ_ACEITE_TECNICO", "aprovar")),
                             db: Session = Depends(get_db)):
    e = _entrega(db, id, ctx)
    aceite_tecnico(db, e, ctx.usuario.id, dados.resultado, dados.parecer, dados.sha256)
    db.commit()
    return _arquivos(db, e)


@router.post("/entregas/{id}/revisar", status_code=201)
def revisar(id: int, dados: RevisarIn, ctx: Contexto = Depends(perm("PRJ_ENTREGAS", "incluir")), db: Session = Depends(get_db)):
    e = _entrega(db, id, ctx)
    m = db.get(Mudanca, dados.mudanca_id)
    if m is None:
        raise HTTPException(404, "Mudança não encontrada")
    n = revisar_entrega(db, e, m, ctx.usuario.id)
    db.commit()
    return {"entrega_id": n.id, "versao": n.versao, "status": n.status}


@router.get("/projetos/{id}/vinculos")
def vinculos(id: int, ctx: Contexto = Depends(perm("PRJ_PROJETOS", "consultar")), db: Session = Depends(get_db)):
    from app.modules.cadastros.models import Parceiro
    from app.modules.contratos.models import Contrato as ContratoCtr
    _projeto(db, id, ctx)
    cs = []
    for v in db.scalars(select(ContratoProjeto).where(ContratoProjeto.projeto_id == id)):
        c = db.get(ContratoCtr, v.contrato_id)
        cs.append({"id": v.id, "contrato_id": v.contrato_id, "papel": v.papel, "observacao": v.observacao,
                   "contrato": getattr(c, "numero_interno", None) or getattr(c, "objeto", None) or str(v.contrato_id),
                   "status": getattr(c, "status", None)})
    es = [{"id": v.id, "parceiro_id": v.parceiro_id, "parceiro": db.get(Parceiro, v.parceiro_id).nome, "papel": v.papel,
           "inicio": v.inicio, "fim": v.fim}
          for v in db.scalars(select(EmpresaProjeto).where(EmpresaProjeto.projeto_id == id))]
    return {"contratos": cs, "empresas": es}


@router.post("/projetos/{id}/contratos", status_code=201)
def vincular_contrato(id: int, dados: ContratoIn, ctx: Contexto = Depends(perm("PRJ_PROJETOS", "alterar")), db: Session = Depends(get_db)):
    from app.modules.contratos.models import Contrato as ContratoCtr
    p = _projeto(db, id, ctx)
    c = db.get(ContratoCtr, dados.contrato_id)
    if c is None or getattr(c, "coligada_id", p.coligada_id) != p.coligada_id:
        raise RegraNegocio("Contrato inválido para esta empresa")
    if dados.papel not in ("PRINCIPAL", "ADITIVO", "FORNECIMENTO", "SUBCONTRATO"):
        raise RegraNegocio("Papel do contrato inválido")
    if db.scalar(select(ContratoProjeto.id).where(ContratoProjeto.projeto_id == id, ContratoProjeto.contrato_id == c.id)):
        raise RegraNegocio("Contrato já vinculado ao projeto")
    if dados.papel == "PRINCIPAL" and db.scalar(select(ContratoProjeto.id).where(ContratoProjeto.projeto_id == id,
                                                                                ContratoProjeto.papel == "PRINCIPAL")):
        raise RegraNegocio("O projeto já tem contrato principal")
    db.add(ContratoProjeto(projeto_id=id, contrato_id=c.id, papel=dados.papel, observacao=dados.observacao))
    prj.evento(db, id, "CONTRATO", c.id, "Vínculo de contrato", dados.papel)
    db.commit()
    return vinculos(id, ctx, db)


@router.post("/projetos/{id}/empresas", status_code=201)
def vincular_empresa(id: int, dados: EmpresaIn, ctx: Contexto = Depends(perm("PRJ_PROJETOS", "alterar")), db: Session = Depends(get_db)):
    from app.modules.cadastros.models import Parceiro
    _projeto(db, id, ctx)
    if db.get(Parceiro, dados.parceiro_id) is None:
        raise RegraNegocio("Empresa (parceiro) inválida")
    if dados.papel not in ("CONTRATANTE", "EXECUTORA", "PARCEIRA", "FISCALIZADORA"):
        raise RegraNegocio("Papel da empresa inválido")
    if dados.fim and dados.fim < dados.inicio:
        raise RegraNegocio("Fim anterior ao início")
    if db.scalar(select(EmpresaProjeto.id).where(EmpresaProjeto.projeto_id == id, EmpresaProjeto.parceiro_id == dados.parceiro_id,
                                                 EmpresaProjeto.papel == dados.papel)):
        raise RegraNegocio("Empresa já vinculada com este papel")
    db.add(EmpresaProjeto(projeto_id=id, **dados.model_dump()))
    db.commit()
    return vinculos(id, ctx, db)
