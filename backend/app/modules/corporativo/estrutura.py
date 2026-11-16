"""Mudança organizacional e societária com versões do organograma (v5 IJPN-01-01 e IJPN-01-05; entidade
`org_change_requests`; evento OrganizationStructurePublished).

Processo: rascunho → em análise → aprovada → agendada → vigente (ou recusada/cancelada).
- A proposta lista mudanças (criar, mover, renomear, chefia, inativar área; razão social, nome fantasia,
  inscrição estadual, inativar filial). A **simulação** aplica tudo numa cópia: não admite ciclo, segunda área de
  topo, chefe igual ao substituto nem área inativada com subordinadas ativas; lista quem ganha ou perde chefia;
- mudança **societária** só é aprovada com parecer favorável do Jurídico e do Fiscal;
- quem propõe não aprova; a aprovação refaz a simulação sobre o organograma atual;
- antes de vigorar, a Segurança **revalida os acessos** de cada pessoa afetada (ninguém ganha nem perde acesso
  sem revalidação);
- ao vigorar, a estrutura anterior fica guardada como versão com `vigente_ate`, e a nova com `vigente_desde`:
  relatórios históricos consultam a hierarquia vigente à época (`/organograma/versoes/em?data=`).
"""
import copy
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import JSON, Date, DateTime, ForeignKey, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, get_db
from app.modules.core.models import Filial, Usuario
from app.modules.corporativo.models import TIPOS_NO, NoOrganograma
from app.modules.seguranca.service import Contexto, perm

RECURSO = "CORP_MUDANCA_ORG"
ACOES_ORG = ("CRIAR", "MOVER", "RENOMEAR", "CHEFIA", "INATIVAR")
ACOES_SOC = ("RAZAO_SOCIAL", "NOME_FANTASIA", "INSCRICAO_ESTADUAL", "INATIVAR_FILIAL")
PARECERES_SOCIETARIOS = ("JURIDICO", "FISCAL")


class VersaoOrganograma(Base):
    __tablename__ = "corp_organograma_versoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    numero: Mapped[int] = mapped_column(Integer)
    estrutura: Mapped[list] = mapped_column(JSON, default=list)
    vigente_desde: Mapped[date] = mapped_column(Date)
    vigente_ate: Mapped[date | None] = mapped_column(Date)
    proposta_id: Mapped[int | None] = mapped_column(ForeignKey("corp_propostas_org.id"))
    publicada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    publicada_em: Mapped[datetime] = mapped_column(DateTime)


class PropostaOrganizacional(Base):
    __tablename__ = "corp_propostas_org"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(14))  # ORGANIZACIONAL | SOCIETARIA
    titulo: Mapped[str] = mapped_column(String(150))
    justificativa: Mapped[str] = mapped_column(Text)
    vigencia: Mapped[date] = mapped_column(Date)
    mudancas: Mapped[list] = mapped_column(JSON, default=list)
    simulacao: Mapped[dict | None] = mapped_column(JSON)
    pareceres: Mapped[list] = mapped_column(JSON, default=list)
    acessos_revalidados: Mapped[list] = mapped_column(JSON, default=list)
    estado: Mapped[str] = mapped_column(String(10), default="RASCUNHO")
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    historico: Mapped[list] = mapped_column(JSON, default=list)
    criada_em: Mapped[datetime] = mapped_column(DateTime)
    versao: Mapped[int] = mapped_column(Integer, default=1)

    __mapper_args__ = {"version_id_col": versao}


# ---- estrutura em memória ---------------------------------------------------------------------------------

def _foto(db: Session, coligada_id: int) -> list[dict]:
    nos = db.scalars(select(NoOrganograma).where(NoOrganograma.coligada_id == coligada_id).order_by(NoOrganograma.id))
    return [{"id": n.id, "codigo": n.codigo, "nome": n.nome, "tipo": n.tipo, "pai_id": n.pai_id, "chefe_id": n.chefe_id,
             "substituto_id": n.substituto_id, "ativo": n.ativo} for n in nos]


def _validar_arvore(nos: list[dict]) -> list[str]:
    erros, por_id = [], {n["id"]: n for n in nos}
    ativos = [n for n in nos if n["ativo"]]
    topos = [n for n in ativos if not n["pai_id"]]
    if len(topos) > 1:
        erros.append("Mais de uma área de topo: " + ", ".join(n["codigo"] for n in topos))
    for n in ativos:
        if n["chefe_id"] and n["chefe_id"] == n["substituto_id"]:
            erros.append(f"{n['codigo']}: chefe e substituto devem ser pessoas diferentes")
        pai, vistos = n["pai_id"], {n["id"]}
        while pai:
            if pai in vistos:
                erros.append(f"{n['codigo']}: ciclo na hierarquia")
                break
            vistos.add(pai)
            p = por_id.get(pai)
            if p is None:
                erros.append(f"{n['codigo']}: área superior inexistente")
                break
            if not p["ativo"]:
                erros.append(f"{n['codigo']}: área superior {p['codigo']} está inativa")
                break
            pai = p["pai_id"]
    return erros


def _aplicar(nos: list[dict], mudancas: list[dict]) -> tuple[list[dict], list[str]]:
    nos, erros = copy.deepcopy(nos), []
    por_id = {n["id"]: n for n in nos}
    por_codigo = {n["codigo"]: n for n in nos}
    novo_id = -1
    for i, m in enumerate(mudancas, 1):
        acao = m.get("acao")
        if acao in ACOES_SOC:
            continue
        if acao == "CRIAR":
            codigo = (m.get("codigo") or "").strip().upper()
            if not codigo or codigo in por_codigo:
                erros.append(f"Mudança {i}: código de área vazio ou já existente")
                continue
            if (m.get("tipo") or "SETOR").upper() not in TIPOS_NO:
                erros.append(f"Mudança {i}: tipo deve ser {', '.join(TIPOS_NO)}")
                continue
            pai = por_codigo.get((m.get("pai_codigo") or "").upper()) if m.get("pai_codigo") else por_id.get(m.get("pai_id"))
            n = {"id": novo_id, "codigo": codigo, "nome": m.get("nome") or codigo, "tipo": (m.get("tipo") or "SETOR").upper(),
                 "pai_id": pai["id"] if pai else None, "chefe_id": m.get("chefe_id"), "substituto_id": m.get("substituto_id"), "ativo": True}
            novo_id -= 1
            nos.append(n)
            por_id[n["id"]], por_codigo[codigo] = n, n
            continue
        n = por_id.get(m.get("no_id"))
        if n is None:
            erros.append(f"Mudança {i}: área não encontrada")
            continue
        if acao == "MOVER":
            pai = por_codigo.get((m.get("pai_codigo") or "").upper()) if m.get("pai_codigo") else por_id.get(m.get("pai_id"))
            if pai is None:
                erros.append(f"Mudança {i}: nova área superior não encontrada")
                continue
            n["pai_id"] = pai["id"]
        elif acao == "RENOMEAR":
            if len((m.get("nome") or "").strip()) < 2:
                erros.append(f"Mudança {i}: nome novo obrigatório")
                continue
            n["nome"] = m["nome"].strip()
        elif acao == "CHEFIA":
            n["chefe_id"], n["substituto_id"] = m.get("chefe_id"), m.get("substituto_id")
        elif acao == "INATIVAR":
            if any(x["pai_id"] == n["id"] and x["ativo"] and not any(
                    y.get("acao") == "INATIVAR" and y.get("no_id") == x["id"] for y in mudancas) for x in nos):
                erros.append(f"Mudança {i}: {n['codigo']} tem áreas subordinadas ativas — mova ou inative antes")
                continue
            n["ativo"] = False
        else:
            erros.append(f"Mudança {i}: ação '{acao}' inválida")
    return nos, erros


def _afetados(antes: list[dict], depois: list[dict]) -> dict[int, list[str]]:
    """Quem ganha ou perde chefia (e, por ela, aprovações e visibilidade da equipe)."""
    def papeis(nos):
        r: dict[int, set] = {}
        for n in nos:
            if not n["ativo"]:
                continue
            for papel in ("chefe_id", "substituto_id"):
                if n[papel]:
                    r.setdefault(n[papel], set()).add(f"{'chefe' if papel == 'chefe_id' else 'substituto'} de {n['codigo']}")
        return r
    a, d = papeis(antes), papeis(depois)
    saida: dict[int, list[str]] = {}
    for uid in set(a) | set(d):
        ganhou, perdeu = d.get(uid, set()) - a.get(uid, set()), a.get(uid, set()) - d.get(uid, set())
        motivos = [f"passa a ser {x}" for x in sorted(ganhou)] + [f"deixa de ser {x}" for x in sorted(perdeu)]
        if motivos:
            saida[uid] = motivos
    return saida


def simular(db: Session, p: PropostaOrganizacional) -> dict:
    erros = []
    pendencias_filiais: list[dict] = []  # claude-2 — V10 D2 (V10-CAD-04)
    if p.tipo == "ORGANIZACIONAL" and any(m.get("acao") not in ACOES_ORG for m in p.mudancas):
        erros.append("Proposta organizacional só muda áreas e chefias")
    if p.tipo == "SOCIETARIA":
        for i, m in enumerate(p.mudancas, 1):
            if m.get("acao") not in ACOES_SOC + ACOES_ORG:
                erros.append(f"Mudança {i}: ação inválida")
            elif m.get("acao") in ACOES_SOC:
                f = db.get(Filial, m.get("filial_id"))
                if f is None or f.coligada_id != p.coligada_id:
                    erros.append(f"Mudança {i}: filial não encontrada na coligada")
                elif m["acao"] != "INATIVAR_FILIAL" and not (m.get("valor") or "").strip():
                    erros.append(f"Mudança {i}: informe o novo valor")
                elif m["acao"] == "INATIVAR_FILIAL":  # claude-2 — V10 D2 (V10-CAD-04): pendências da filial
                    from app.modules.corporativo.v10_filial import pendencias_filial
                    pend = pendencias_filial(db, f.id)
                    pendencias_filiais.append({"mudanca": i, **pend})
                    if not pend["pode_inativar"] and len((m.get("excecao") or "").strip()) < 15:
                        erros.append(f"Mudança {i}: a filial {f.codigo} tem {pend['total']} pendência(s) em aberto "
                                     "(contratos, títulos, ordens de compra, estoque); registre a exceção "
                                     "(campo 'excecao', mínimo 15 caracteres) ou resolva antes de inativar")
    if not p.mudancas:
        erros.append("Informe ao menos uma mudança")
    antes = _foto(db, p.coligada_id)
    depois, e2 = _aplicar(antes, p.mudancas)
    erros += e2 + _validar_arvore(depois)
    nomes = {u.id: u.nome for u in db.scalars(select(Usuario).where(Usuario.id.in_(list(_afetados(antes, depois)) or [0])))}
    afetados = [{"usuario_id": uid, "nome": nomes.get(uid), "motivos": m} for uid, m in sorted(_afetados(antes, depois).items())]
    return {"erros": erros, "afetados": afetados, "em": datetime.now().isoformat(timespec="seconds"),
            "areas_antes": sum(1 for n in antes if n["ativo"]), "areas_depois": sum(1 for n in depois if n["ativo"]),
            "pendencias_filiais": pendencias_filiais}


# ---- comandos -----------------------------------------------------------------------------------------------

def _hist(p, ctx, acao, detalhe=""):
    p.historico = [*p.historico, {"acao": acao, "usuario_id": ctx.usuario.id, "usuario": ctx.usuario.nome,
                                  "em": datetime.now().isoformat(timespec="seconds"), "detalhe": detalhe}]


def _exigir(p, *estados):
    if p.estado not in estados:
        raise RegraNegocio(f"Proposta {p.estado.lower()}: ação não permitida")


def versao_vigente(db: Session, coligada_id: int, em: date | None = None) -> VersaoOrganograma | None:
    em = em or date.today()
    return db.scalar(select(VersaoOrganograma).where(
        VersaoOrganograma.coligada_id == coligada_id, VersaoOrganograma.vigente_desde <= em,
        (VersaoOrganograma.vigente_ate.is_(None)) | (VersaoOrganograma.vigente_ate >= em)).order_by(VersaoOrganograma.numero.desc()))


def _garantir_versao_inicial(db: Session, coligada_id: int, usuario_id: int):
    if db.scalar(select(VersaoOrganograma.id).where(VersaoOrganograma.coligada_id == coligada_id)):
        return
    primeira = db.scalar(select(NoOrganograma.criado_em).where(NoOrganograma.coligada_id == coligada_id).order_by(NoOrganograma.id))
    db.add(VersaoOrganograma(coligada_id=coligada_id, numero=1, estrutura=_foto(db, coligada_id),
                             vigente_desde=(primeira.date() if primeira else date.today()), publicada_por_id=usuario_id,
                             publicada_em=datetime.now()))
    db.flush()


def efetivar(db: Session, p: PropostaOrganizacional, usuario_id: int, nome: str = "rotina") -> None:
    _exigir(p, "APROVADA", "AGENDADA")
    if p.vigencia > date.today():
        raise RegraNegocio("A vigência ainda não chegou: agende a proposta")
    sim = simular(db, p)
    if sim["erros"]:
        raise RegraNegocio("O organograma mudou e a proposta não se aplica mais: " + "; ".join(sim["erros"]))
    faltam = [a["nome"] or a["usuario_id"] for a in sim["afetados"] if a["usuario_id"] not in p.acessos_revalidados]
    if faltam:
        raise RegraNegocio("Revalide os acessos antes de vigorar: " + ", ".join(map(str, faltam)))
    _garantir_versao_inicial(db, p.coligada_id, usuario_id)
    criados: dict[str, int] = {}
    for m in p.mudancas:
        acao = m["acao"]
        if acao == "CRIAR":
            pai_id = criados.get((m.get("pai_codigo") or "").upper()) or (
                db.scalar(select(NoOrganograma.id).where(NoOrganograma.coligada_id == p.coligada_id,
                                                         NoOrganograma.codigo == (m.get("pai_codigo") or "").upper()))
                if m.get("pai_codigo") else m.get("pai_id"))
            n = NoOrganograma(coligada_id=p.coligada_id, codigo=m["codigo"].strip().upper(), nome=m.get("nome") or m["codigo"],
                              tipo=(m.get("tipo") or "SETOR").upper(), pai_id=pai_id, chefe_id=m.get("chefe_id"),
                              substituto_id=m.get("substituto_id"), ativo=True)
            db.add(n)
            db.flush()
            criados[n.codigo] = n.id
        elif acao in ACOES_ORG:
            n = db.get(NoOrganograma, m["no_id"])
            if acao == "MOVER":
                n.pai_id = criados.get((m.get("pai_codigo") or "").upper()) or (
                    db.scalar(select(NoOrganograma.id).where(NoOrganograma.coligada_id == p.coligada_id,
                                                             NoOrganograma.codigo == (m.get("pai_codigo") or "").upper()))
                    if m.get("pai_codigo") else m.get("pai_id"))
            elif acao == "RENOMEAR":
                n.nome = m["nome"].strip()
            elif acao == "CHEFIA":
                n.chefe_id, n.substituto_id = m.get("chefe_id"), m.get("substituto_id")
            elif acao == "INATIVAR":
                n.ativo = False
        else:
            f = db.get(Filial, m["filial_id"])
            if acao == "RAZAO_SOCIAL":
                f.razao_social = m["valor"].strip()[:150]
            elif acao == "NOME_FANTASIA":
                f.nome_fantasia = m["valor"].strip()[:150]
            elif acao == "INSCRICAO_ESTADUAL":
                f.inscricao_estadual = m["valor"].strip()[:20]
            elif acao == "INATIVAR_FILIAL":
                f.ativa = False
    db.flush()
    anterior = versao_vigente(db, p.coligada_id, p.vigencia)
    if anterior is not None:
        anterior.vigente_ate = p.vigencia - timedelta(days=1) if anterior.vigente_desde < p.vigencia else anterior.vigente_desde
    numero = (db.scalar(select(VersaoOrganograma.numero).where(VersaoOrganograma.coligada_id == p.coligada_id)
                        .order_by(VersaoOrganograma.numero.desc())) or 0) + 1
    v = VersaoOrganograma(coligada_id=p.coligada_id, numero=numero, estrutura=_foto(db, p.coligada_id), vigente_desde=p.vigencia,
                          proposta_id=p.id, publicada_por_id=usuario_id, publicada_em=datetime.now())
    db.add(v)
    p.estado = "VIGENTE"
    p.historico = [*p.historico, {"acao": "efetivar", "usuario_id": usuario_id, "usuario": nome,
                                  "em": datetime.now().isoformat(timespec="seconds"), "detalhe": f"versão {numero}"}]
    db.flush()
    from app.modules.integracoes.dominio import publicar_evento
    publicar_evento(db, "organization_structure_published", "org_change_request", p.id, p.versao or 1, coligada_id=p.coligada_id,
                    ator=f"usuario:{usuario_id}", dados={"tipo": p.tipo, "versao_organograma": numero, "vigencia": p.vigencia.isoformat(),
                                                          "afetados": [a["usuario_id"] for a in sim["afetados"]]})


def rotina_efetivar(db: Session) -> str:
    feitas, pendentes = 0, 0
    for p in db.scalars(select(PropostaOrganizacional).where(PropostaOrganizacional.estado == "AGENDADA",
                                                             PropostaOrganizacional.vigencia <= date.today())):
        try:
            with db.begin_nested():
                efetivar(db, p, p.aprovador_id, "rotina agendada")
            feitas += 1
        except RegraNegocio:
            pendentes += 1
    db.commit()
    return f"mudanças organizacionais: {feitas} efetivada(s), {pendentes} aguardando revalidação ou ajuste"


# ---- API ----------------------------------------------------------------------------------------------------

router = APIRouter(prefix="/corporativo", tags=["Corporativo — mudança organizacional e societária"])


class MudancaIn(BaseModel):
    tipo: str = "ORGANIZACIONAL"
    titulo: str = Field(min_length=5, max_length=150)
    justificativa: str = Field(min_length=15)
    vigencia: date
    mudancas: list[dict] = []
    versao: int | None = None


class AcaoIn(BaseModel):
    versao: int
    area: str | None = None
    parecerista_id: int | None = None
    favoravel: bool | None = None
    texto: str | None = None
    usuarios: list[int] = []
    aprovar: bool | None = None


def _nome(db, uid):
    u = db.get(Usuario, uid) if uid else None
    return u.nome if u else None


def _saida(db, p: PropostaOrganizacional) -> dict:
    return {"id": p.id, "tipo": p.tipo, "titulo": p.titulo, "justificativa": p.justificativa, "vigencia": p.vigencia, "mudancas": p.mudancas,
            "simulacao": p.simulacao, "pareceres": p.pareceres, "acessos_revalidados": p.acessos_revalidados, "estado": p.estado,
            "solicitante_id": p.solicitante_id, "solicitante": _nome(db, p.solicitante_id), "aprovador": _nome(db, p.aprovador_id),
            "historico": p.historico, "criada_em": p.criada_em, "versao": p.versao}


def _obter(db, ctx, id) -> PropostaOrganizacional:
    p = db.get(PropostaOrganizacional, id)
    if p is None or p.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Proposta não encontrada")
    return p


def _versao_ok(p, versao):
    if versao is not None and versao != p.versao:
        raise HTTPException(409, "A proposta foi alterada por outra pessoa: recarregue")


@router.get("/mudancas-org")
def listar(ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    return [_saida(db, p) for p in db.scalars(select(PropostaOrganizacional).where(
        PropostaOrganizacional.coligada_id == ctx.coligada.id).order_by(PropostaOrganizacional.id.desc()).limit(300))]


@router.post("/mudancas-org", status_code=201)
def criar(dados: MudancaIn, ctx: Contexto = Depends(perm(RECURSO, "incluir")), db: Session = Depends(get_db)):
    if dados.tipo not in ("ORGANIZACIONAL", "SOCIETARIA"):
        raise RegraNegocio("Tipo deve ser ORGANIZACIONAL ou SOCIETARIA")
    p = PropostaOrganizacional(coligada_id=ctx.coligada.id, tipo=dados.tipo, titulo=dados.titulo.strip(), justificativa=dados.justificativa.strip(),
                               vigencia=dados.vigencia, mudancas=dados.mudancas, pareceres=[], acessos_revalidados=[], estado="RASCUNHO",
                               solicitante_id=ctx.usuario.id, historico=[], criada_em=datetime.now())
    _hist(p, ctx, "criar")
    db.add(p)
    db.commit()
    return _saida(db, p)


@router.get("/mudancas-org/{id}")
def obter(id: int, ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    return _saida(db, _obter(db, ctx, id))


@router.put("/mudancas-org/{id}")
def alterar(id: int, dados: MudancaIn, ctx: Contexto = Depends(perm(RECURSO, "incluir")), db: Session = Depends(get_db)):
    p = _obter(db, ctx, id)
    _versao_ok(p, dados.versao)
    _exigir(p, "RASCUNHO")
    p.titulo, p.justificativa, p.vigencia, p.mudancas, p.simulacao = dados.titulo.strip(), dados.justificativa.strip(), dados.vigencia, dados.mudancas, None
    _hist(p, ctx, "alterar")
    db.commit()
    return _saida(db, p)


@router.post("/mudancas-org/{id}/{acao}")
def agir(id: int, acao: str, dados: AcaoIn, ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    p = _obter(db, ctx, id)
    _versao_ok(p, dados.versao)

    def exige(a):
        ctx.exigir(RECURSO, a)

    if acao == "simular":
        exige("incluir")
        _exigir(p, "RASCUNHO", "EM_ANALISE")
        p.simulacao = simular(db, p)
    elif acao == "enviar":
        exige("incluir")
        _exigir(p, "RASCUNHO")
        p.simulacao = simular(db, p)
        if p.simulacao["erros"]:
            raise RegraNegocio("Corrija a simulação antes de enviar: " + "; ".join(p.simulacao["erros"]))
        p.estado = "EM_ANALISE"
    elif acao == "solicitar-parecer":
        exige("incluir")
        _exigir(p, "EM_ANALISE")
        area = (dados.area or "").upper()
        if area not in ("JURIDICO", "FISCAL", "RH", "SEGURANCA", "CONTROLADORIA") or not dados.parecerista_id:
            raise RegraNegocio("Informe a área do parecer e quem vai emiti-lo")
        if dados.parecerista_id == p.solicitante_id:
            raise RegraNegocio("Quem propôs não emite parecer sobre a própria proposta")
        p.pareceres = [*p.pareceres, {"area": area, "parecerista_id": dados.parecerista_id, "parecerista": _nome(db, dados.parecerista_id),
                                      "favoravel": None, "texto": None, "solicitado_em": datetime.now().isoformat(timespec="seconds")}]
    elif acao == "parecer":
        _exigir(p, "EM_ANALISE")
        idx = next((i for i, x in enumerate(p.pareceres) if x["parecerista_id"] == ctx.usuario.id and x["favoravel"] is None
                    and (not dados.area or x["area"] == dados.area.upper())), None)
        if idx is None:
            raise HTTPException(403, "Não há parecer pendente com você nesta proposta")
        if dados.favoravel is None or len((dados.texto or "").strip()) < 10:
            raise RegraNegocio("Informe se é favorável e o parecer (10+ caracteres)")
        par = [dict(x) for x in p.pareceres]
        par[idx].update(favoravel=dados.favoravel, texto=dados.texto.strip(), em=datetime.now().isoformat(timespec="seconds"))
        p.pareceres = par
    elif acao == "aprovar":
        exige("aprovar")
        _exigir(p, "EM_ANALISE")
        if ctx.usuario.id == p.solicitante_id:
            raise HTTPException(403, "Quem propôs não aprova a mudança")
        if any(x["favoravel"] is None for x in p.pareceres):
            raise RegraNegocio("Há parecer pendente")
        if any(x["favoravel"] is False for x in p.pareceres):
            raise RegraNegocio("Há parecer desfavorável: ajuste a proposta (recuse e refaça)")
        if p.tipo == "SOCIETARIA":
            faltam = [a for a in PARECERES_SOCIETARIOS if not any(x["area"] == a and x["favoravel"] for x in p.pareceres)]
            if faltam:
                raise RegraNegocio("Mudança societária exige parecer favorável de: " + ", ".join(faltam))
        p.simulacao = simular(db, p)
        if p.simulacao["erros"]:
            raise RegraNegocio("O organograma mudou: " + "; ".join(p.simulacao["erros"]))
        p.estado, p.aprovador_id = "APROVADA", ctx.usuario.id
    elif acao == "recusar":
        exige("aprovar")
        _exigir(p, "EM_ANALISE")
        if len((dados.texto or "").strip()) < 10:
            raise RegraNegocio("Motivo da recusa: 10+ caracteres")
        p.estado = "RECUSADA"
    elif acao == "revalidar-acessos":
        exige("revalidar")
        _exigir(p, "APROVADA", "AGENDADA")
        if ctx.usuario.id == p.solicitante_id:
            raise HTTPException(403, "Quem propôs não revalida os acessos da própria mudança")
        afetados = {a["usuario_id"] for a in (p.simulacao or {}).get("afetados", [])}
        fora = set(dados.usuarios) - afetados
        if fora or not dados.usuarios:
            raise RegraNegocio("Informe pessoas afetadas pela mudança")
        p.acessos_revalidados = sorted(set(p.acessos_revalidados) | set(dados.usuarios))
    elif acao == "agendar":
        exige("aprovar")
        _exigir(p, "APROVADA")
        if p.vigencia <= date.today():
            raise RegraNegocio("Vigência já chegou: efetive")
        p.estado = "AGENDADA"
    elif acao == "efetivar":
        exige("aprovar")
        efetivar(db, p, ctx.usuario.id, ctx.usuario.nome)
        db.commit()
        return _saida(db, p)
    elif acao == "cancelar":
        exige("incluir")
        _exigir(p, "RASCUNHO", "EM_ANALISE", "APROVADA", "AGENDADA")
        if len((dados.texto or "").strip()) < 10:
            raise RegraNegocio("Motivo do cancelamento: 10+ caracteres")
        p.estado = "CANCELADA"
    else:
        raise HTTPException(404, "Ação desconhecida")
    _hist(p, ctx, acao.replace("-", "_"), dados.texto or "")
    db.commit()
    return _saida(db, p)


@router.get("/organograma-versoes")
def versoes(ctx: Contexto = Depends(perm("CORP_ORGANOGRAMA", "consultar")), db: Session = Depends(get_db)):
    return [{"id": v.id, "numero": v.numero, "vigente_desde": v.vigente_desde, "vigente_ate": v.vigente_ate, "proposta_id": v.proposta_id,
             "areas": sum(1 for n in v.estrutura if n["ativo"]), "publicada_por": _nome(db, v.publicada_por_id), "publicada_em": v.publicada_em}
            for v in db.scalars(select(VersaoOrganograma).where(VersaoOrganograma.coligada_id == ctx.coligada.id)
                                .order_by(VersaoOrganograma.numero.desc()))]


@router.get("/organograma-versoes/em")
def versao_em(data: date, ctx: Contexto = Depends(perm("CORP_ORGANOGRAMA", "consultar")), db: Session = Depends(get_db)):
    v = versao_vigente(db, ctx.coligada.id, data)
    if v is None:
        if db.scalar(select(VersaoOrganograma.id).where(VersaoOrganograma.coligada_id == ctx.coligada.id)):
            return {"numero": None, "estrutura": [], "observacao": "Nenhuma estrutura publicada vigente nessa data"}
        return {"numero": None, "estrutura": _foto(db, ctx.coligada.id), "observacao": "Sem versão publicada: estrutura atual"}
    return {"numero": v.numero, "vigente_desde": v.vigente_desde, "vigente_ate": v.vigente_ate, "estrutura": v.estrutura}


@router.get("/organograma-versoes/comparar")
def comparar(a: int, b: int, ctx: Contexto = Depends(perm("CORP_ORGANOGRAMA", "consultar")), db: Session = Depends(get_db)):
    def carregar(n):
        v = db.scalar(select(VersaoOrganograma).where(VersaoOrganograma.coligada_id == ctx.coligada.id, VersaoOrganograma.numero == n))
        if v is None:
            raise HTTPException(404, f"Versão {n} não encontrada")
        return {x["codigo"]: x for x in v.estrutura}
    va, vb = carregar(a), carregar(b)
    nomes = {x["id"]: x["codigo"] for x in [*va.values(), *vb.values()]}
    diferencas = []
    for codigo in sorted(set(va) | set(vb)):
        x, y = va.get(codigo), vb.get(codigo)
        if x is None:
            diferencas.append({"area": codigo, "mudanca": "criada", "detalhe": y["nome"]})
        elif y is None:
            diferencas.append({"area": codigo, "mudanca": "removida", "detalhe": x["nome"]})
        else:
            for campo, rotulo in (("nome", "nome"), ("pai_id", "área superior"), ("chefe_id", "chefe"), ("substituto_id", "substituto"), ("ativo", "ativa")):
                if x[campo] != y[campo]:
                    de, para = x[campo], y[campo]
                    if campo == "pai_id":
                        de, para = nomes.get(de), nomes.get(para)
                    elif campo in ("chefe_id", "substituto_id"):
                        de, para = _nome(db, de), _nome(db, para)
                    diferencas.append({"area": codigo, "mudanca": rotulo, "detalhe": f"{de} → {para}"})
    return diferencas
