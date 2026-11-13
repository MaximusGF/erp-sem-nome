"""Portal do solicitante — catálogo de serviços internos (v5 domínio 03, IJPN-03-01 a 03-05; entidade
`service_requests`).

- **Catálogo pessoal** (03-01): só os serviços permitidos aos perfis do usuário na coligada e à filial em uso;
- **Nova solicitação** (03-02): cada serviço define seus campos (tipo, obrigatório, opções, confidencial) — não há
  formulário universal; a resposta é validada contra a **versão** do formulário com que foi enviada;
- **Minhas solicitações** (03-03): o solicitante vê situação, prazo e resolução, nunca as anotações internas nem os
  campos marcados como confidenciais da área executora;
- **Pendências** (03-04): o executor pergunta, o chamado fica aguardando o solicitante; a resposta fica presa à
  pendência e à versão do chamado (resposta a uma versão antiga é recusada);
- **Confirmação** (03-05): resolver (executor) e aceitar (solicitante) são estados distintos; o solicitante aceita
  com avaliação ou reabre com motivo; o executor não aceita no lugar do solicitante.
Estados: rascunho → enviada → triagem → atendimento ⇄ aguardando solicitante → resolvida → aceita (ou reaberta,
cancelada). Cada área recebe o evento `service_request_submitted` com o tipo do serviço; a lógica de execução fica
no setor dono.
"""
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, get_db
from app.modules.core.models import Usuario
from app.modules.seguranca.service import Contexto, get_ctx, perm

RECURSO = "POR_SERVICOS"
AREAS = ("TI", "RH", "FACILITIES", "COMPRAS", "FINANCEIRO", "JURIDICO", "QUALIDADE", "OUTRA")
TIPOS_CAMPO = ("texto", "texto_longo", "numero", "data", "opcao", "booleano")


class ServicoInterno(Base):
    __tablename__ = "por_servicos"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_por_servico"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(120))
    area: Mapped[str] = mapped_column(String(10))
    descricao: Mapped[str] = mapped_column(Text)
    campos: Mapped[list] = mapped_column(JSON, default=list)
    perfis_permitidos: Mapped[list] = mapped_column(JSON, default=list)  # vazio = todos
    filiais_permitidas: Mapped[list] = mapped_column(JSON, default=list)  # vazio = todas
    sla_horas: Mapped[int] = mapped_column(Integer, default=48)
    executores: Mapped[list] = mapped_column(JSON, default=list)  # usuários que atendem a fila
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    versao_formulario: Mapped[int] = mapped_column(Integer, default=1)
    historico_formulario: Mapped[list] = mapped_column(JSON, default=list)  # versões anteriores dos campos
    palavras_chave: Mapped[list] = mapped_column(JSON, default=list)  # V10 AUT-002: sinônimos para sugerir o serviço


class ChamadoInterno(Base):
    __tablename__ = "por_chamados"
    __table_args__ = (UniqueConstraint("coligada_id", "numero", name="uq_por_chamado"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    numero: Mapped[int] = mapped_column(Integer)
    servico_id: Mapped[int] = mapped_column(ForeignKey("por_servicos.id"), index=True)
    servico_versao: Mapped[int] = mapped_column(Integer)
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    titulo: Mapped[str] = mapped_column(String(150))
    respostas: Mapped[dict] = mapped_column(JSON, default=dict)
    anotacoes_internas: Mapped[list] = mapped_column(JSON, default=list)
    estado: Mapped[str] = mapped_column(String(22), default="RASCUNHO")
    executor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    prazo: Mapped[datetime | None] = mapped_column(DateTime)
    resolucao: Mapped[str | None] = mapped_column(Text)
    resolvido_em: Mapped[datetime | None] = mapped_column(DateTime)
    nota: Mapped[int | None] = mapped_column(Integer)
    comentario_aceite: Mapped[str | None] = mapped_column(Text)
    aceito_em: Mapped[datetime | None] = mapped_column(DateTime)
    reaberturas: Mapped[int] = mapped_column(Integer, default=0)
    historico: Mapped[list] = mapped_column(JSON, default=list)
    criado_em: Mapped[datetime] = mapped_column(DateTime)
    versao: Mapped[int] = mapped_column(Integer, default=1)
    # V10 (V10-MEU-04, MEU-T08, MEU-T09)
    prioridade: Mapped[str] = mapped_column(String(8), default="NORMAL")  # NORMAL | URGENTE
    justificativa_urgencia: Mapped[str | None] = mapped_column(Text)
    chave_idempotencia: Mapped[str | None] = mapped_column(String(64), index=True)
    sla_restante_s: Mapped[int | None] = mapped_column(Integer)  # prazo pausado enquanto aguarda o solicitante

    __mapper_args__ = {"version_id_col": versao}


class PendenciaChamado(Base):
    __tablename__ = "por_pendencias_chamado"

    id: Mapped[int] = mapped_column(primary_key=True)
    chamado_id: Mapped[int] = mapped_column(ForeignKey("por_chamados.id"), index=True)
    pergunta: Mapped[str] = mapped_column(Text)
    perguntado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    versao_chamado: Mapped[int] = mapped_column(Integer)
    resposta: Mapped[str | None] = mapped_column(Text)
    respondido_em: Mapped[datetime | None] = mapped_column(DateTime)
    criada_em: Mapped[datetime] = mapped_column(DateTime)


# ---- regras -------------------------------------------------------------------------------------------------

def validar_campos_definicao(campos: list[dict]) -> list[dict]:
    nomes, saida = set(), []
    for c in campos:
        nome = (c.get("nome") or "").strip().lower()
        if not nome.replace("_", "").isalnum() or nome in nomes:
            raise RegraNegocio(f"Campo '{nome}': nome inválido ou repetido")
        if c.get("tipo") not in TIPOS_CAMPO:
            raise RegraNegocio(f"Campo '{nome}': tipo deve ser {', '.join(TIPOS_CAMPO)}")
        if c["tipo"] == "opcao" and not c.get("opcoes"):
            raise RegraNegocio(f"Campo '{nome}': informe as opções")
        nomes.add(nome)
        saida.append({"nome": nome, "rotulo": c.get("rotulo") or nome, "tipo": c["tipo"], "obrigatorio": bool(c.get("obrigatorio")),
                      "opcoes": list(c.get("opcoes") or []), "confidencial": bool(c.get("confidencial"))})
    return saida


def validar_respostas(campos: list[dict], respostas: dict) -> dict:
    saida, erros = {}, []
    for c in campos:
        v = respostas.get(c["nome"])
        vazio = v in (None, "", [])
        if vazio:
            if c["obrigatorio"]:
                erros.append(f"{c['rotulo']}: obrigatório")
            continue
        if c["tipo"] == "numero":
            try:
                v = float(str(v).replace(",", "."))
            except ValueError:
                erros.append(f"{c['rotulo']}: número inválido")
                continue
        elif c["tipo"] == "data":
            try:
                v = date.fromisoformat(str(v)).isoformat()
            except ValueError:
                erros.append(f"{c['rotulo']}: data inválida")
                continue
        elif c["tipo"] == "opcao" and v not in c["opcoes"]:
            erros.append(f"{c['rotulo']}: escolha uma das opções")
            continue
        elif c["tipo"] == "booleano":
            v = bool(v)
        else:
            v = str(v).strip()
        saida[c["nome"]] = v
    desconhecidos = set(respostas) - {c["nome"] for c in campos}
    if desconhecidos:
        erros.append("Campos que não pertencem ao serviço: " + ", ".join(sorted(desconhecidos)))
    if erros:
        raise RegraNegocio("; ".join(erros))
    return saida


def _perfis_do_usuario(db: Session, usuario_id: int, coligada_id: int) -> set[int]:
    from app.modules.seguranca.models import UsuarioAcesso
    return {p for p in db.scalars(select(UsuarioAcesso.perfil_id).where(UsuarioAcesso.usuario_id == usuario_id,
                                                                        UsuarioAcesso.coligada_id == coligada_id)) if p}


def servico_permitido(db: Session, ctx, s: ServicoInterno) -> bool:
    if not s.ativo or s.coligada_id != ctx.coligada.id:
        return False
    if s.filiais_permitidas and (ctx.filial is None or ctx.filial.id not in s.filiais_permitidas):
        return False
    if s.perfis_permitidos and not ctx.usuario.admin and not (_perfis_do_usuario(db, ctx.usuario.id, ctx.coligada.id) & set(s.perfis_permitidos)):
        return False
    return True


def _campos_versao(s: ServicoInterno, versao: int) -> list[dict]:
    if versao == s.versao_formulario:
        return s.campos
    return next((h["campos"] for h in s.historico_formulario if h["versao"] == versao), s.campos)


def _eh_executor(ctx, s: ServicoInterno) -> bool:
    return ctx.usuario.id in (s.executores or []) or ctx.pode(RECURSO, "administrar")


def _hist(c, ctx, acao, detalhe="", interno=False):
    c.historico = [*c.historico, {"acao": acao, "usuario": ctx.usuario.nome, "usuario_id": ctx.usuario.id, "interno": interno,
                                  "em": datetime.now().isoformat(timespec="seconds"), "detalhe": detalhe}]


def visao(db: Session, ctx, c: ChamadoInterno, s: ServicoInterno) -> dict:
    executor = _eh_executor(ctx, s)
    if not executor and c.solicitante_id != ctx.usuario.id:
        raise HTTPException(404, "Solicitação não encontrada")
    campos = _campos_versao(s, c.servico_versao)
    confidenciais = {x["nome"] for x in campos if x.get("confidencial")}
    respostas = c.respostas if executor else {k: v for k, v in c.respostas.items() if k not in confidenciais}
    pend = [{"id": p.id, "pergunta": p.pergunta, "versao_chamado": p.versao_chamado, "resposta": p.resposta, "respondido_em": p.respondido_em,
             "criada_em": p.criada_em} for p in db.scalars(select(PendenciaChamado).where(PendenciaChamado.chamado_id == c.id).order_by(PendenciaChamado.id))]
    u = db.get(Usuario, c.executor_id) if c.executor_id else None
    sol = db.get(Usuario, c.solicitante_id)
    saida = {"prioridade": c.prioridade, "prazo_pausado": c.sla_restante_s is not None, "id": c.id, "numero": c.numero, "servico_id": s.id, "servico": s.nome, "area": s.area, "servico_versao": c.servico_versao,
             "campos": [x for x in campos if executor or not x.get("confidencial")], "titulo": c.titulo, "respostas": respostas,
             "estado": c.estado, "executor": u.nome if u else None, "executor_id": c.executor_id, "solicitante": sol.nome if sol else None,
             "solicitante_id": c.solicitante_id, "prazo": c.prazo, "atrasado": bool(c.prazo and c.prazo < datetime.now() and c.estado not in ("RESOLVIDA", "ACEITA", "CANCELADA")),
             "resolucao": c.resolucao, "resolvido_em": c.resolvido_em, "nota": c.nota, "comentario_aceite": c.comentario_aceite, "aceito_em": c.aceito_em,
             "reaberturas": c.reaberturas, "pendencias": pend, "criado_em": c.criado_em, "versao": c.versao, "sou_executor": executor,
             "historico": [h for h in c.historico if executor or not h.get("interno")]}
    if executor:
        saida["anotacoes_internas"] = c.anotacoes_internas
    return saida


def _horas_sla(s: ServicoInterno, prioridade: str) -> float:
    """Urgente pede metade do prazo do serviço (mínimo de 1 hora)."""
    return max(1, s.sla_horas / 2) if prioridade == "URGENTE" else s.sla_horas


def agir(db: Session, ctx, c: ChamadoInterno, s: ServicoInterno, acao: str, d) -> None:
    executor = _eh_executor(ctx, s)
    solicitante = c.solicitante_id == ctx.usuario.id

    def exige(*estados):
        if c.estado not in estados:
            raise RegraNegocio(f"Solicitação {c.estado.lower().replace('_', ' ')}: ação não permitida")

    def so_executor():
        if not executor:
            raise HTTPException(403, "Só a área executora faz esta ação")

    def so_solicitante():
        if not solicitante:
            raise HTTPException(403, "Só o solicitante faz esta ação")

    if acao == "enviar":
        so_solicitante()
        exige("RASCUNHO")
        c.respostas = validar_respostas(_campos_versao(s, c.servico_versao), c.respostas)
        c.estado, c.prazo = "TRIAGEM", datetime.now() + timedelta(hours=_horas_sla(s, c.prioridade))
        from app.modules.integracoes.dominio import publicar_evento
        db.flush()
        publicar_evento(db, "service_request_submitted", "service_request", c.id, c.versao or 1, coligada_id=c.coligada_id,
                        filial_id=c.filial_id, ator=f"usuario:{ctx.usuario.id}", dados={"servico": s.codigo, "area": s.area})
    elif acao == "assumir":
        so_executor()
        exige("TRIAGEM", "ATENDIMENTO")
        responsavel = d.executor_id or ctx.usuario.id
        if responsavel not in (s.executores or []) and not db.get(Usuario, responsavel):
            raise RegraNegocio("Executor inválido")
        if s.executores and responsavel not in s.executores:
            raise RegraNegocio("O executor precisa estar na fila do serviço")
        c.executor_id, c.estado = responsavel, "ATENDIMENTO"
    elif acao == "anotar":
        so_executor()
        if len((d.texto or "").strip()) < 3:
            raise RegraNegocio("Anotação vazia")
        c.anotacoes_internas = [*c.anotacoes_internas, {"texto": d.texto.strip(), "usuario": ctx.usuario.nome,
                                                        "em": datetime.now().isoformat(timespec="seconds")}]
        _hist(c, ctx, "anotar", "", interno=True)
        return
    elif acao == "perguntar":
        so_executor()
        exige("TRIAGEM", "ATENDIMENTO")
        if len((d.texto or "").strip()) < 10:
            raise RegraNegocio("Pergunta ao solicitante: 10+ caracteres")
        c.estado = "AGUARDANDO_SOLICITANTE"
        if c.prazo:  # V10 MEU-T09: o relógio do atendimento para enquanto a bola está com o solicitante
            c.sla_restante_s = max(0, int((c.prazo - datetime.now()).total_seconds()))
        # versão do chamado é gravada depois do commit (ver agir_chamado): a resposta só vale para ela
        db.add(PendenciaChamado(chamado_id=c.id, pergunta=d.texto.strip(), perguntado_por_id=ctx.usuario.id, versao_chamado=0,
                                criada_em=datetime.now()))
    elif acao == "responder":
        so_solicitante()
        exige("AGUARDANDO_SOLICITANTE")
        p = db.get(PendenciaChamado, d.pendencia_id) if d.pendencia_id else None
        if p is None or p.chamado_id != c.id or p.resposta:
            raise RegraNegocio("Pendência não encontrada ou já respondida")
        if p.versao_chamado != c.versao:
            raise HTTPException(409, "A solicitação mudou desde a pergunta: recarregue antes de responder")
        if len((d.texto or "").strip()) < 2:
            raise RegraNegocio("Informe a resposta")
        p.resposta, p.respondido_em = d.texto.strip(), datetime.now()
        if not db.scalar(select(PendenciaChamado.id).where(PendenciaChamado.chamado_id == c.id, PendenciaChamado.resposta.is_(None),
                                                           PendenciaChamado.id != p.id)):
            c.estado = "ATENDIMENTO" if c.executor_id else "TRIAGEM"
            if c.sla_restante_s is not None:  # retoma de onde parou
                c.prazo, c.sla_restante_s = datetime.now() + timedelta(seconds=c.sla_restante_s), None
    elif acao == "resolver":
        so_executor()
        exige("ATENDIMENTO")
        if len((d.texto or "").strip()) < 15:
            raise RegraNegocio("Descreva a resolução para o solicitante (15+ caracteres)")
        c.resolucao, c.resolvido_em, c.estado = d.texto.strip(), datetime.now(), "RESOLVIDA"
    elif acao == "aceitar":
        so_solicitante()  # o executor nunca aceita no lugar do solicitante
        exige("RESOLVIDA")
        if d.nota is None or not 1 <= d.nota <= 5:
            raise RegraNegocio("Avalie o atendimento de 1 a 5")
        c.nota, c.comentario_aceite, c.aceito_em, c.estado = d.nota, (d.texto or "").strip() or None, datetime.now(), "ACEITA"
        from app.modules.integracoes.dominio import publicar_evento
        db.flush()
        publicar_evento(db, "service_request_accepted", "service_request", c.id, c.versao or 1, coligada_id=c.coligada_id,
                        filial_id=c.filial_id, ator=f"usuario:{ctx.usuario.id}", dados={"servico": s.codigo, "nota": d.nota})
    elif acao == "reabrir":
        so_solicitante()
        exige("RESOLVIDA")
        if len((d.texto or "").strip()) < 10:
            raise RegraNegocio("Diga o que ainda não foi resolvido (10+ caracteres)")
        c.estado, c.reaberturas, c.resolvido_em = "ATENDIMENTO", c.reaberturas + 1, None
    elif acao == "reclassificar":  # V10-MEU-04: o executor corrige a urgência; prazo recalculado e no histórico
        so_executor()
        exige("TRIAGEM", "ATENDIMENTO")
        if d.prioridade not in ("NORMAL", "URGENTE"):
            raise RegraNegocio("Prioridade deve ser NORMAL ou URGENTE")
        if len((d.texto or "").strip()) < 10:
            raise RegraNegocio("Justifique a reclassificação (10+ caracteres)")
        anterior = c.prioridade
        c.prioridade = d.prioridade
        c.prazo = datetime.now() + timedelta(hours=_horas_sla(s, c.prioridade))
        _hist(c, ctx, "reclassificar", f"{anterior} → {c.prioridade}: {d.texto.strip()}")
        return
    elif acao == "cancelar":
        if not (solicitante or executor):
            raise HTTPException(403, "Sem permissão")
        exige("RASCUNHO", "TRIAGEM", "ATENDIMENTO", "AGUARDANDO_SOLICITANTE")
        if len((d.texto or "").strip()) < 10:
            raise RegraNegocio("Motivo do cancelamento: 10+ caracteres")
        c.estado = "CANCELADA"
    else:
        raise HTTPException(404, "Ação desconhecida")
    _hist(c, ctx, acao, d.texto or "" if acao != "aceitar" else f"nota {d.nota}")


# ---- API ----------------------------------------------------------------------------------------------------

router = APIRouter(prefix="/portal", tags=["Portal do solicitante — catálogo de serviços (v5 domínio 03)"])


class ServicoIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=20)
    nome: str = Field(min_length=3, max_length=120)
    area: str
    descricao: str = Field(min_length=5)
    campos: list[dict] = []
    perfis_permitidos: list[int] = []
    filiais_permitidas: list[int] = []
    sla_horas: int = Field(default=48, ge=1, le=2000)
    executores: list[int] = []
    ativo: bool = True
    palavras_chave: list[str] = []


class ChamadoIn(BaseModel):
    servico_id: int
    titulo: str = Field(min_length=5, max_length=150)
    respostas: dict = {}
    enviar: bool = True
    prioridade: str = "NORMAL"  # V10-MEU-04: URGENTE exige justificativa
    justificativa_urgencia: str | None = None
    chave_idempotencia: str | None = Field(default=None, max_length=64)  # V10 MEU-T08: mesmo POST = mesmo chamado


class AcaoIn(BaseModel):
    versao: int
    texto: str | None = None
    executor_id: int | None = None
    pendencia_id: int | None = None
    nota: int | None = None
    prioridade: str | None = None


def _servico_out(s: ServicoInterno, completo: bool = False) -> dict:
    base = {"id": s.id, "codigo": s.codigo, "nome": s.nome, "area": s.area, "descricao": s.descricao, "sla_horas": s.sla_horas,
            "versao_formulario": s.versao_formulario, "campos": [c for c in s.campos if completo or not c.get("confidencial")]}
    if completo:
        base.update(perfis_permitidos=s.perfis_permitidos, filiais_permitidas=s.filiais_permitidas, executores=s.executores, ativo=s.ativo)
    return base


@router.get("/servicos/catalogo")
def catalogo_pessoal(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return [_servico_out(s) for s in db.scalars(select(ServicoInterno).where(ServicoInterno.coligada_id == ctx.coligada.id)
                                                  .order_by(ServicoInterno.area, ServicoInterno.nome)) if servico_permitido(db, ctx, s)]


@router.get("/servicos")
def listar_servicos(ctx: Contexto = Depends(perm(RECURSO, "administrar")), db: Session = Depends(get_db)):
    return [_servico_out(s, True) for s in db.scalars(select(ServicoInterno).where(ServicoInterno.coligada_id == ctx.coligada.id)
                                                        .order_by(ServicoInterno.area, ServicoInterno.nome))]


def _salvar_servico(db, s: ServicoInterno, dados: ServicoIn):
    if dados.area not in AREAS:
        raise RegraNegocio(f"Área deve ser {', '.join(AREAS)}")
    campos = validar_campos_definicao(dados.campos)
    if s.id and campos != s.campos:  # formulário mudou: nova versão; chamados antigos seguem a versão com que foram enviados
        s.historico_formulario = [*s.historico_formulario, {"versao": s.versao_formulario, "campos": s.campos}]
        s.versao_formulario += 1
    s.codigo, s.nome, s.area, s.descricao, s.campos = dados.codigo.strip().upper(), dados.nome.strip(), dados.area, dados.descricao.strip(), campos
    s.palavras_chave = [k.strip().lower() for k in dados.palavras_chave if k.strip()]
    s.perfis_permitidos, s.filiais_permitidas, s.sla_horas, s.executores, s.ativo = (dados.perfis_permitidos, dados.filiais_permitidas,
                                                                                    dados.sla_horas, dados.executores, dados.ativo)


@router.post("/servicos", status_code=201)
def criar_servico(dados: ServicoIn, ctx: Contexto = Depends(perm(RECURSO, "administrar")), db: Session = Depends(get_db)):
    if db.scalar(select(ServicoInterno.id).where(ServicoInterno.coligada_id == ctx.coligada.id, ServicoInterno.codigo == dados.codigo.strip().upper())):
        raise RegraNegocio("Já existe serviço com esse código")
    s = ServicoInterno(coligada_id=ctx.coligada.id, historico_formulario=[], versao_formulario=1)
    _salvar_servico(db, s, dados)
    db.add(s)
    db.commit()
    return _servico_out(s, True)


@router.put("/servicos/{id}")
def alterar_servico(id: int, dados: ServicoIn, ctx: Contexto = Depends(perm(RECURSO, "administrar")), db: Session = Depends(get_db)):
    s = db.get(ServicoInterno, id)
    if s is None or s.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Serviço não encontrado")
    _salvar_servico(db, s, dados)
    db.commit()
    return _servico_out(s, True)


@router.post("/chamados", status_code=201)
def abrir_chamado(dados: ChamadoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    from sqlalchemy import func
    s = db.get(ServicoInterno, dados.servico_id)
    if s is None or not servico_permitido(db, ctx, s):
        raise HTTPException(403, "Serviço não disponível para o seu perfil ou local")
    if dados.chave_idempotencia:
        igual = db.scalar(select(ChamadoInterno).where(ChamadoInterno.solicitante_id == ctx.usuario.id,
                                                       ChamadoInterno.chave_idempotencia == dados.chave_idempotencia))
        if igual is not None:
            return visao(db, ctx, igual, db.get(ServicoInterno, igual.servico_id))
    if dados.prioridade not in ("NORMAL", "URGENTE"):
        raise RegraNegocio("Prioridade deve ser NORMAL ou URGENTE")
    if dados.prioridade == "URGENTE" and len((dados.justificativa_urgencia or "").strip()) < 10:
        raise RegraNegocio("Urgência exige justificativa (10+ caracteres)")
    duplicado = db.scalar(select(ChamadoInterno.numero).where(
        ChamadoInterno.solicitante_id == ctx.usuario.id, ChamadoInterno.servico_id == s.id,
        ChamadoInterno.titulo == dados.titulo.strip(),
        ChamadoInterno.estado.in_(("TRIAGEM", "ATENDIMENTO", "AGUARDANDO_SOLICITANTE"))))
    respostas = validar_respostas(s.campos, dados.respostas) if dados.enviar else dados.respostas
    numero = (db.scalar(select(func.max(ChamadoInterno.numero)).where(ChamadoInterno.coligada_id == ctx.coligada.id)) or 0) + 1
    c = ChamadoInterno(coligada_id=ctx.coligada.id, filial_id=ctx.filial.id if ctx.filial else None, numero=numero, servico_id=s.id,
                       servico_versao=s.versao_formulario, solicitante_id=ctx.usuario.id, titulo=dados.titulo.strip(), respostas=respostas,
                       anotacoes_internas=[], estado="RASCUNHO", historico=[], criado_em=datetime.now(),
                       prioridade=dados.prioridade, chave_idempotencia=dados.chave_idempotencia,
                       justificativa_urgencia=(dados.justificativa_urgencia or "").strip() or None)
    _hist(c, ctx, "criar")
    db.add(c)
    db.flush()
    if dados.enviar:
        agir(db, ctx, c, s, "enviar", AcaoIn(versao=c.versao))
    db.commit()
    saida = visao(db, ctx, c, s)
    if duplicado:  # MEU-T08: avisa (não bloqueia) que já existe pedido igual em andamento
        saida["aviso_duplicado"] = f"Você já tem a solicitação {duplicado} igual em andamento"
    return saida


@router.get("/servicos/sugerir")
def sugerir(texto: str, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """V10 AUT-002: top-3 do catálogo por palavra-chave; sem acerto, orienta usar OUTROS (fila de triagem)."""
    import re
    palavras = set(re.findall(r"\w{3,}", texto.lower()))
    pontos = []
    for s in db.scalars(select(ServicoInterno).where(ServicoInterno.coligada_id == ctx.coligada.id)):
        if not servico_permitido(db, ctx, s):
            continue
        chaves = [k.lower() for k in (s.palavras_chave or [])]
        alvo = f"{s.nome} {s.descricao} {' '.join(chaves)}".lower()
        nota = sum(3 if p in chaves else 1 for p in palavras if p in alvo)
        if nota:
            pontos.append((nota, s))
    pontos.sort(key=lambda x: -x[0])
    return {"sugestoes": [{**_servico_out(s), "pontos": n} for n, s in pontos[:3]], "triagem": not pontos}


@router.get("/servicos/prefill")
def prefill(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """V10 AUT-002 / MEU-T08: dados do funcionário vinculado para já vir preenchido."""
    from app.modules.folha.models import Funcionario, IdentidadeFuncionario
    v = db.scalar(select(IdentidadeFuncionario).where(IdentidadeFuncionario.usuario_id == ctx.usuario.id,
                                                      IdentidadeFuncionario.status == "VINCULADA"))
    base = {"filial": (ctx.filial.nome_fantasia or ctx.filial.razao_social) if ctx.filial else None, "solicitante": ctx.usuario.nome}
    if v is None:
        return base
    f = db.get(Funcionario, v.funcionario_id)
    base.update(departamento=f.departamento.descricao, cargo=f.cargo.descricao, matricula=f.matricula)
    # V10 MEU-T08: gestor (organograma) e centro de custo do departamento do colaborador
    from app.modules.corporativo.service import gestor_da_area
    from app.modules.contabil.models import CentroCusto
    g = gestor_da_area(db, ctx.coligada.id, funcionario_id=f.id)
    base["gestor"] = g.get("nome") if g else None
    base["gestor_usuario_id"] = g.get("usuario_id") if g else None
    cc = db.get(CentroCusto, f.departamento.centro_custo_id) if f.departamento.centro_custo_id else None
    base["centro_custo"] = f"{cc.codigo} - {cc.descricao}" if cc else None
    base["centro_custo_id"] = cc.id if cc else None
    return base


@router.get("/solicitacoes-unificadas")
def unificadas(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """V10 MEU-T09: serviços internos, compras e pedidos de RH do usuário numa lista só (somente leitura)."""
    from app.modules.folha.models import IdentidadeFuncionario
    from app.modules.folha.rh_models import SolicitacaoColaborador
    from app.modules.portal.models import Solicitacao
    saida = [{"origem": "SERVICO", "id": c.id, "numero": c.numero, "titulo": c.titulo, "estado": c.estado,
              "prazo": c.prazo, "link": "/portal/servicos"} for c in db.scalars(select(ChamadoInterno).where(
                  ChamadoInterno.coligada_id == ctx.coligada.id, ChamadoInterno.solicitante_id == ctx.usuario.id))]
    saida += [{"origem": "COMPRA", "id": s.id, "numero": s.numero, "titulo": s.titulo, "estado": s.estado,
               "prazo": None, "link": "/portal"} for s in db.scalars(select(Solicitacao).where(
                   Solicitacao.coligada_id == ctx.coligada.id, Solicitacao.solicitante_id == ctx.usuario.id))]
    func_id = db.scalar(select(IdentidadeFuncionario.funcionario_id).where(
        IdentidadeFuncionario.usuario_id == ctx.usuario.id, IdentidadeFuncionario.status == "VINCULADA"))
    if func_id:
        saida += [{"origem": "RH", "id": r.id, "numero": r.id, "titulo": f"{r.tipo.title()}: {r.descricao[:60]}",
                   "estado": r.estado, "prazo": None, "link": "/folha/portal"} for r in db.scalars(
                       select(SolicitacaoColaborador).where(SolicitacaoColaborador.funcionario_id == func_id))]
    return sorted(saida, key=lambda x: (x["origem"], -x["id"]))


@router.get("/chamados/meus")
def minhas_solicitacoes(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    saida = []
    for c, s in db.execute(select(ChamadoInterno, ServicoInterno).join(ServicoInterno, ServicoInterno.id == ChamadoInterno.servico_id)
                           .where(ChamadoInterno.coligada_id == ctx.coligada.id, ChamadoInterno.solicitante_id == ctx.usuario.id)
                           .order_by(ChamadoInterno.id.desc()).limit(300)):
        v = visao(db, ctx, c, s)
        v.pop("anotacoes_internas", None)
        saida.append(v)
    return saida


@router.get("/chamados/fila")
def fila(ctx: Contexto = Depends(perm(RECURSO, "atender")), db: Session = Depends(get_db)):
    saida = []
    for c, s in db.execute(select(ChamadoInterno, ServicoInterno).join(ServicoInterno, ServicoInterno.id == ChamadoInterno.servico_id)
                           .where(ChamadoInterno.coligada_id == ctx.coligada.id, ChamadoInterno.estado.notin_(("RASCUNHO",)))
                           .order_by(ChamadoInterno.prazo.is_(None), ChamadoInterno.prazo).limit(500)):
        if _eh_executor(ctx, s):
            saida.append(visao(db, ctx, c, s))
    return saida


def _chamado(db, ctx, id):
    c = db.get(ChamadoInterno, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Solicitação não encontrada")
    return c, db.get(ServicoInterno, c.servico_id)


@router.get("/chamados/{id}")
def obter_chamado(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    c, s = _chamado(db, ctx, id)
    return visao(db, ctx, c, s)


@router.post("/chamados/{id}/{acao}")
def agir_chamado(id: int, acao: str, dados: AcaoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    c, s = _chamado(db, ctx, id)
    if dados.versao != c.versao:
        raise HTTPException(409, "A solicitação foi alterada por outra pessoa: recarregue")
    if not (_eh_executor(ctx, s) or c.solicitante_id == ctx.usuario.id):
        raise HTTPException(404, "Solicitação não encontrada")
    agir(db, ctx, c, s, acao, dados)
    db.commit()
    if acao == "perguntar":
        for p in db.scalars(select(PendenciaChamado).where(PendenciaChamado.chamado_id == c.id, PendenciaChamado.versao_chamado == 0)):
            p.versao_chamado = c.versao
        db.commit()
    return visao(db, ctx, c, s)
