"""V10 — ponto no Meu espaço (MEU-T04, MEU-T05, V10-MEU-03): o colaborador vê as próprias marcações e o espelho
(somente leitura; a marcação original do REP nunca é alterada) e justifica ocorrência/marcação com anexo. A
justificativa vira fila e aviso para o DP; deferida, gera ajuste PENDENTE que outra pessoa aprova (Portaria 671)."""
import hashlib
from datetime import date, datetime, timedelta
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from app.download_seguro import resposta_arquivo  # claude-2 — pentest PT13
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, LargeBinary, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.desenvolvimento.service import EXTENSOES
from app.modules.folha import ponto
from app.modules.folha.models import Funcionario, IdentidadeFuncionario
from app.modules.folha.portal import meu_funcionario
from app.modules.folha.rh_comum import motivo_valido
from app.modules.folha.rh_models import ApuracaoPonto, MarcacaoAjuste, OcorrenciaPonto
from app.modules.importacao.extra_models import MarcacaoPonto
from app.modules.seguranca.service import Contexto, get_ctx, perm

TIPOS = ("ESQUECIMENTO", "AUSENCIA", "INCONSISTENCIA", "OUTROS")
ATIVAS = ("RASCUNHO", "COM_GESTOR", "ENVIADA", "EM_ANALISE", "COMPLEMENTACAO", "DEFERIDA")
TIPOS_BATIDA = ("ENTRADA", "SAIDA_ALMOCO", "VOLTA_ALMOCO", "SAIDA")  # claude-2 — ponto facial
SENTIDO_BATIDA = {"ENTRADA": "ENTRADA", "SAIDA_ALMOCO": "SAIDA", "VOLTA_ALMOCO": "ENTRADA", "SAIDA": "SAIDA"}
LIMITE_ANEXO = 5 * 1024 * 1024
MAX_DIAS = 62


class JustificativaPonto(Timestamped, Base):
    __tablename__ = "rh_justificativas_ponto"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    tipo: Mapped[str] = mapped_column(String(14))
    data: Mapped[date]
    hora_marcacao: Mapped[datetime | None]  # esquecimento: horário que faltou (vira ajuste PENDENTE se deferida)
    ocorrencia_id: Mapped[int | None] = mapped_column(ForeignKey("rh_ocorrencias_ponto.id"), index=True)
    marcacao_importada_id: Mapped[int | None] = mapped_column(ForeignKey("imp_marcacoes_ponto.id"))
    motivo: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(14), default="RASCUNHO", index=True)
    resposta: Mapped[str | None] = mapped_column(Text)
    decisor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None]
    ajuste_id: Mapped[int | None] = mapped_column(ForeignKey("rh_marcacoes.id"))
    # claude-2 — ponto facial: qual das 4 batidas faltou e o parecer do gestor da área (antes do DP)
    tipo_batida: Mapped[str | None] = mapped_column(String(14))  # ENTRADA | SAIDA_ALMOCO | VOLTA_ALMOCO | SAIDA
    gestor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    gestor_parecer: Mapped[str | None] = mapped_column(Text)
    gestor_decidido_em: Mapped[datetime | None]


class JustificativaAnexo(Base):
    __tablename__ = "rh_justificativa_anexos"

    id: Mapped[int] = mapped_column(primary_key=True)
    justificativa_id: Mapped[int] = mapped_column(ForeignKey("rh_justificativas_ponto.id", ondelete="CASCADE"),
                                                  index=True)
    nome: Mapped[str] = mapped_column(String(200))
    tipo_mime: Mapped[str] = mapped_column(String(100))
    tamanho: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    conteudo: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    enviado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    enviado_em: Mapped[datetime]


# ---- leitura do próprio ponto ------------------------------------------------------------------

def _periodo(inicio: date | None, fim: date | None) -> tuple[date, date]:
    fim = fim or date.today()
    inicio = inicio or fim - timedelta(days=29)
    if inicio > fim:
        raise RegraNegocio("Período inválido")
    if (fim - inicio).days > MAX_DIAS:
        raise RegraNegocio(f"Consulte no máximo {MAX_DIAS} dias por vez")
    return inicio, fim


def minhas_marcacoes(db: Session, ctx, inicio, fim) -> dict:
    f = meu_funcionario(db, ctx)
    inicio, fim = _periodo(inicio, fim)
    lista = ponto.marcacoes(db, f.id, inicio, fim)
    for m in lista:
        m["comprovante"] = None  # comprovante é do REP (DEPENDE_EXTERNO)
    return {"funcionario_id": f.id, "inicio": inicio, "fim": fim, "editavel": False, "marcacoes": lista}


def meu_espelho(db: Session, ctx, inicio, fim) -> dict:
    f = meu_funcionario(db, ctx)
    inicio, fim = _periodo(inicio, fim)
    dias = ponto.espelho(db, f, inicio, fim)
    ocs = {}
    for o in db.scalars(select(OcorrenciaPonto).join(ApuracaoPonto, ApuracaoPonto.id == OcorrenciaPonto.apuracao_id)
                        .where(ApuracaoPonto.funcionario_id == f.id, OcorrenciaPonto.data.between(inicio, fim))):
        ocs.setdefault(o.data, []).append({"id": o.id, "tipo": o.tipo, "horas": float(o.horas), "abonada": o.abonada})
    for d in dias:
        d["ocorrencias"] = ocs.get(d["data"], [])
    return {"funcionario_id": f.id, "inicio": inicio, "fim": fim, "editavel": False, "dias": dias}


# ---- justificativa ------------------------------------------------------------------------------

def out(db: Session, j: JustificativaPonto) -> dict:
    d = {c.key: getattr(j, c.key) for c in JustificativaPonto.__table__.columns}
    d["anexos"] = [{"id": a.id, "nome": a.nome, "tamanho": a.tamanho, "sha256": a.sha256, "tipo_mime": a.tipo_mime}
                   for a in db.scalars(select(JustificativaAnexo).where(JustificativaAnexo.justificativa_id == j.id))]
    f = db.get(Funcionario, j.funcionario_id)
    d["funcionario"] = f.nome if f else None
    return d


def _duplicada(db: Session, f: Funcionario, tipo: str, dia: date, ocorrencia_id, marcacao_id, ignorar=0,
               tipo_batida: str | None = None) -> bool:
    st = select(JustificativaPonto.id).where(JustificativaPonto.funcionario_id == f.id,
                                             JustificativaPonto.estado.in_(ATIVAS), JustificativaPonto.id != ignorar)
    if ocorrencia_id:
        st = st.where(JustificativaPonto.ocorrencia_id == ocorrencia_id)
    elif marcacao_id:
        st = st.where(JustificativaPonto.marcacao_importada_id == marcacao_id)
    else:
        st = st.where(JustificativaPonto.data == dia, JustificativaPonto.tipo == tipo)
        if tipo_batida:  # claude-2 — esquecimentos de batidas diferentes no mesmo dia são pedidos distintos
            st = st.where(JustificativaPonto.tipo_batida == tipo_batida)
    return db.scalar(st) is not None


def criar(db: Session, ctx, dados) -> JustificativaPonto:
    f = meu_funcionario(db, ctx)
    if f.situacao != "ATIVO":
        raise RegraNegocio("Funcionário desligado")
    if dados.data > date.today():
        raise RegraNegocio("Não se justifica data futura")
    if dados.data < f.data_admissao:
        raise RegraNegocio("Data anterior à admissão")
    dia = dados.data
    if dados.ocorrencia_id:
        o = db.get(OcorrenciaPonto, dados.ocorrencia_id)
        ap = db.get(ApuracaoPonto, o.apuracao_id) if o else None
        if o is None or ap.funcionario_id != f.id:
            raise HTTPException(404, "Ocorrência não encontrada")
        dia = o.data
    if dados.marcacao_importada_id:
        m = db.get(MarcacaoPonto, dados.marcacao_importada_id)
        if m is None or m.funcionario_id != f.id:
            raise HTTPException(404, "Marcação não encontrada")
    if dados.hora_marcacao and dados.hora_marcacao.date() != dia:
        raise RegraNegocio("O horário informado deve ser do mesmo dia justificado")
    tipo_batida = getattr(dados, "tipo_batida", None)
    if tipo_batida and dados.tipo != "ESQUECIMENTO":
        raise RegraNegocio("O tipo da batida só se informa em esquecimento")
    if tipo_batida and dados.hora_marcacao and dados.hora_marcacao > datetime.now():
        raise RegraNegocio("Não se pede reajuste de horário futuro")
    if _duplicada(db, f, dados.tipo, dia, dados.ocorrencia_id, dados.marcacao_importada_id, tipo_batida=tipo_batida):
        raise RegraNegocio("Já existe justificativa em andamento para esta ocorrência/marcação")
    j = JustificativaPonto(filial_id=f.filial_id, funcionario_id=f.id, solicitante_id=ctx.usuario.id, tipo=dados.tipo,
                           data=dia, hora_marcacao=dados.hora_marcacao, ocorrencia_id=dados.ocorrencia_id,
                           marcacao_importada_id=dados.marcacao_importada_id, motivo=(dados.motivo or "").strip(),
                           estado="RASCUNHO", tipo_batida=tipo_batida)
    db.add(j)
    db.flush()
    if dados.enviar:
        enviar(db, ctx, j)
    return j


def minha(db: Session, ctx, id: int) -> JustificativaPonto:
    f = meu_funcionario(db, ctx)
    j = db.get(JustificativaPonto, id)
    if j is None or j.funcionario_id != f.id:
        raise HTTPException(404, "Justificativa não encontrada")
    return j


def anexar(db: Session, ctx, j: JustificativaPonto, nome: str, tipo: str, conteudo: bytes) -> JustificativaAnexo:
    if j.estado not in ("RASCUNHO", "COMPLEMENTACAO"):
        raise RegraNegocio("Anexos só entram no rascunho ou quando o DP pede complementação")
    if not nome.lower().endswith(EXTENSOES):
        raise RegraNegocio(f"Formato não aceito. Use: {', '.join(EXTENSOES)}")
    if not conteudo:
        raise RegraNegocio("Arquivo vazio")
    if len(conteudo) > LIMITE_ANEXO:
        raise RegraNegocio("Arquivo acima de 5 MB")
    a = JustificativaAnexo(justificativa_id=j.id, nome=nome[:200], tipo_mime=tipo or "application/octet-stream",
                           tamanho=len(conteudo), sha256=hashlib.sha256(conteudo).hexdigest(), conteudo=conteudo,
                           enviado_por_id=ctx.usuario.id, enviado_em=datetime.now())
    db.add(a)
    db.flush()
    return a


def _avisar_dp(db: Session, ctx, j: JustificativaPonto, f: Funcionario) -> int:
    """Tarefa/aviso para quem trata o ponto (RH_PONTO aprovar), no sino do ERP."""
    from app.modules.core.models import Usuario
    from app.modules.seguranca.service import permissoes
    from app.modules.workflow.notificacoes import notificar
    n = 0
    for u in db.scalars(select(Usuario).where(Usuario.ativo.is_(True), Usuario.admin.is_(False))):
        if u.id == ctx.usuario.id:
            continue
        perms, _ = permissoes(db, u, ctx.coligada.id)
        if "aprovar" in perms.get("RH_PONTO", set()):
            if notificar(db, u.id, "PONTO", f"Justificativa de ponto: {f.nome}"[:150],
                         f"{j.tipo.title()} em {j.data:%d/%m/%Y}. Tratar em Pessoas > Jornada e ponto.",
                         "/folha/ponto", f"justificativa-ponto:{j.id}", "INFO", "JUSTIFICATIVA_PONTO", j.id):
                n += 1
    return n


def enviar(db: Session, ctx, j: JustificativaPonto) -> JustificativaPonto:
    if j.estado not in ("RASCUNHO", "COMPLEMENTACAO"):
        raise RegraNegocio("Justificativa já enviada")
    motivo_valido(j.motivo, "Motivo")
    if j.tipo == "ESQUECIMENTO" and j.hora_marcacao is None:
        raise RegraNegocio("Esquecimento: informe o horário da marcação que faltou")
    f = db.get(Funcionario, j.funcionario_id)
    gestor = gestor_da_area(db, f, excluir=j.solicitante_id)  # claude-2 — o gestor da área decide antes do DP
    if gestor:
        j.estado, j.gestor_id = "COM_GESTOR", gestor
        from app.modules.workflow.notificacoes import notificar
        quando = f" às {j.hora_marcacao:%H:%M}" if j.hora_marcacao else ""
        notificar(db, gestor, "PONTO", f"Reajuste de ponto para aprovar: {f.nome}"[:150],
                  f"{rotulo_batida(j)} em {j.data:%d/%m/%Y}{quando}. Motivo: {j.motivo}"[:300],
                  "/folha/ponto-facial/minha-area", f"justificativa-gestor:{j.id}", "INFO", "JUSTIFICATIVA_GESTOR", j.id)
    else:
        j.estado = "ENVIADA"
        _avisar_dp(db, ctx, j, f)
    db.flush()
    return j


# ---- claude-2 — gestor da área (ponto facial): aprova o reajuste com parecer antes de ir ao DP --------------------

ROTULO_BATIDA = {"ENTRADA": "Entrada", "SAIDA_ALMOCO": "Saída para o almoço", "VOLTA_ALMOCO": "Volta do almoço",
                 "SAIDA": "Saída"}


def rotulo_batida(j: JustificativaPonto) -> str:
    return ROTULO_BATIDA.get(j.tipo_batida or "", j.tipo.title())


def _usuario_do_funcionario(db: Session, funcionario_id: int | None) -> int | None:
    if not funcionario_id:
        return None
    return db.scalar(select(IdentidadeFuncionario.usuario_id).where(
        IdentidadeFuncionario.funcionario_id == funcionario_id, IdentidadeFuncionario.status == "VINCULADA"))


def gestor_da_area(db: Session, f: Funcionario, excluir: int | None = None) -> int | None:
    """Usuário do responsável pelo departamento do funcionário. Se o próprio funcionário é o responsável, sobe para o
    departamento-pai. Sem responsável com usuário vinculado, o pedido segue direto para o DP (como antes)."""
    from app.modules.folha.models import Departamento
    dep = db.get(Departamento, f.departamento_id)
    vistos = set()
    while dep is not None and dep.id not in vistos:
        vistos.add(dep.id)
        if dep.responsavel_id and dep.responsavel_id != f.id:
            u = _usuario_do_funcionario(db, dep.responsavel_id)
            return u if u and u != excluir else None
        dep = db.get(Departamento, dep.pai_id) if dep.pai_id else None
    return None


def departamentos_geridos(db: Session, usuario_id: int) -> list[int]:
    from app.modules.folha.models import Departamento
    fids = list(db.scalars(select(IdentidadeFuncionario.funcionario_id).where(
        IdentidadeFuncionario.usuario_id == usuario_id, IdentidadeFuncionario.status == "VINCULADA")))
    if not fids:
        return []
    return list(db.scalars(select(Departamento.id).where(Departamento.responsavel_id.in_(fids))))


def decidir_gestor(db: Session, ctx, j: JustificativaPonto, aprovar: bool, parecer: str | None) -> JustificativaPonto:
    if j.estado != "COM_GESTOR" or j.gestor_id != ctx.usuario.id:
        raise RegraNegocio("Este pedido não está aguardando a sua aprovação")
    j.gestor_parecer = motivo_valido(parecer, "Parecer do gestor", 5)
    j.gestor_decidido_em = datetime.now()
    from app.modules.workflow.notificacoes import notificar, resolver_origem
    resolver_origem(db, "JUSTIFICATIVA_GESTOR", j.id)
    if aprovar:
        j.estado = "ENVIADA"
        _avisar_dp(db, ctx, j, db.get(Funcionario, j.funcionario_id))
        notificar(db, j.solicitante_id, "PONTO", "Reajuste de ponto aprovado pelo gestor",
                  f"{rotulo_batida(j)} em {j.data:%d/%m/%Y}: seguiu para o RH. {j.gestor_parecer}"[:300],
                  "/meu-espaco/ponto-facial")
    else:
        j.estado, j.resposta, j.decisor_id, j.decidido_em = "INDEFERIDA", j.gestor_parecer, ctx.usuario.id, datetime.now()
        notificar(db, j.solicitante_id, "PONTO", "Reajuste de ponto recusado pelo gestor",
                  f"{rotulo_batida(j)} em {j.data:%d/%m/%Y}. {j.gestor_parecer}"[:300], "/meu-espaco/ponto-facial")
    db.flush()
    return j


def cancelar(db: Session, j: JustificativaPonto) -> JustificativaPonto:
    if j.estado not in ("RASCUNHO", "COM_GESTOR", "ENVIADA", "COMPLEMENTACAO"):
        raise RegraNegocio("Justificativa em análise ou já decidida não pode ser cancelada")
    j.estado = "CANCELADA"
    db.flush()
    return j


def decidir(db: Session, ctx, j: JustificativaPonto, acao: str, resposta: str | None) -> JustificativaPonto:
    if j.estado not in ("ENVIADA", "EM_ANALISE"):
        raise RegraNegocio("Justificativa não está aguardando o DP")
    proprio = db.scalar(select(IdentidadeFuncionario.id).where(
        IdentidadeFuncionario.funcionario_id == j.funcionario_id, IdentidadeFuncionario.usuario_id == ctx.usuario.id,
        IdentidadeFuncionario.status == "VINCULADA"))
    if proprio:
        raise RegraNegocio("O colaborador não decide a própria justificativa")
    if acao != "ANALISAR":
        resposta = motivo_valido(resposta, "Resposta", 5)
    if acao == "ANALISAR":
        j.estado = "EM_ANALISE"
    elif acao == "COMPLEMENTAR":
        j.estado = "COMPLEMENTACAO"
    elif acao == "INDEFERIR":
        j.estado = "INDEFERIDA"
    else:  # DEFERIR
        f = db.get(Funcionario, j.funcionario_id)
        if j.hora_marcacao:  # nunca altera a marcação original: gera inclusão PENDENTE, aprovada por outra pessoa
            ponto._competencia_aberta(db, f, j.hora_marcacao.date())
            aj = MarcacaoAjuste(filial_id=f.filial_id, funcionario_id=f.id, solicitante_id=j.solicitante_id,
                                status="PENDENTE", operacao="INCLUSAO", data_hora=j.hora_marcacao.replace(second=0),
                                tipo=SENTIDO_BATIDA.get(j.tipo_batida or "", "ENTRADA"), origem="MANUAL",
                                justificativa=f"Justificativa do colaborador #{j.id}: {j.motivo}"[:2000])
            db.add(aj)
            db.flush()
            j.ajuste_id = aj.id
        elif j.ocorrencia_id:
            o = db.get(OcorrenciaPonto, j.ocorrencia_id)
            ap = db.get(ApuracaoPonto, o.apuracao_id)
            if ap.status == "CALCULADA" and o.tipo in ("FALTA", "ATRASO", "MARCACAO_IMPAR", "BANCO_DEBITO"):
                ponto.justificar(db, ap, o.id, f"{j.motivo} (justificativa #{j.id} deferida)", True)
        j.estado = "DEFERIDA"
    j.resposta, j.decisor_id, j.decidido_em = resposta, ctx.usuario.id, datetime.now()
    from app.modules.workflow.notificacoes import notificar, resolver_origem
    resolver_origem(db, "JUSTIFICATIVA_PONTO", j.id)  # os avisos do DP se encerram quando alguém decide
    notificar(db, j.solicitante_id, "PONTO", f"Justificativa de ponto: {j.estado.lower()}"[:150],
              (resposta or "O DP começou a analisar sua justificativa.")[:300], "/folha/portal")
    db.flush()
    return j


# ---- rotas ---------------------------------------------------------------------------------------

router = APIRouter(prefix="/folha", tags=["Meu espaço / Ponto"])


class JustificativaIn(BaseModel):
    tipo: Literal["ESQUECIMENTO", "AUSENCIA", "INCONSISTENCIA", "OUTROS"]
    data: date
    motivo: str = Field(default="", max_length=2000)
    hora_marcacao: datetime | None = None
    ocorrencia_id: int | None = None
    marcacao_importada_id: int | None = None
    enviar: bool = False
    tipo_batida: Literal["ENTRADA", "SAIDA_ALMOCO", "VOLTA_ALMOCO", "SAIDA"] | None = None  # claude-2 — ponto facial


class DecisaoIn(BaseModel):
    acao: Literal["ANALISAR", "COMPLEMENTAR", "DEFERIR", "INDEFERIR"]
    resposta: str | None = Field(default=None, max_length=2000)


@router.get("/portal/marcacoes")
def portal_marcacoes(inicio: date | None = None, fim: date | None = None,
                     ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")), db: Session = Depends(get_db)):
    return minhas_marcacoes(db, ctx, inicio, fim)


@router.get("/portal/espelho")
def portal_espelho(inicio: date | None = None, fim: date | None = None,
                   ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")), db: Session = Depends(get_db)):
    return meu_espelho(db, ctx, inicio, fim)


@router.get("/portal/justificativas")
def portal_justificativas(ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")), db: Session = Depends(get_db)):
    f = meu_funcionario(db, ctx)
    return [out(db, j) for j in db.scalars(select(JustificativaPonto).where(
        JustificativaPonto.funcionario_id == f.id).order_by(JustificativaPonto.id.desc()))]


@router.post("/portal/justificativas", status_code=201)
def portal_justificar(dados: JustificativaIn, ctx: Contexto = Depends(perm("RH_PORTAL", "incluir")),
                      db: Session = Depends(get_db)):
    j = criar(db, ctx, dados)
    db.commit()
    return out(db, j)


@router.post("/portal/justificativas/{id}/anexos", status_code=201)
async def portal_anexar(id: int, arquivo: UploadFile = File(...),
                        ctx: Contexto = Depends(perm("RH_PORTAL", "incluir")), db: Session = Depends(get_db)):
    j = minha(db, ctx, id)
    try:
        conteudo = await arquivo.read(LIMITE_ANEXO + 1)
        anexar(db, ctx, j, arquivo.filename or "arquivo", arquivo.content_type or "", conteudo)
    finally:
        await arquivo.close()
    db.commit()
    return out(db, j)


@router.post("/portal/justificativas/{id}/enviar")
def portal_enviar(id: int, ctx: Contexto = Depends(perm("RH_PORTAL", "incluir")), db: Session = Depends(get_db)):
    j = enviar(db, ctx, minha(db, ctx, id))
    db.commit()
    return out(db, j)


@router.post("/portal/justificativas/{id}/cancelar")
def portal_cancelar_just(id: int, ctx: Contexto = Depends(perm("RH_PORTAL", "incluir")),
                         db: Session = Depends(get_db)):
    j = cancelar(db, minha(db, ctx, id))
    db.commit()
    return out(db, j)


@router.get("/ponto/justificativas")
def dp_justificativas(estado: str | None = None, ctx: Contexto = Depends(perm("RH_PONTO", "consultar")),
                      db: Session = Depends(get_db)):
    st = select(JustificativaPonto).where(JustificativaPonto.filial_id.in_(ctx.filiais_ids),
                                          JustificativaPonto.estado != "RASCUNHO")
    if estado:
        st = st.where(JustificativaPonto.estado == estado)
    return [out(db, j) for j in db.scalars(st.order_by(JustificativaPonto.id.desc()))]


@router.post("/ponto/justificativas/{id}/decidir")
def dp_decidir(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm("RH_PONTO", "aprovar")),
               db: Session = Depends(get_db)):
    j = db.get(JustificativaPonto, id)
    if j is None or j.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Justificativa não encontrada")
    decidir(db, ctx, j, dados.acao, dados.resposta)
    db.commit()
    return out(db, j)


# claude-2 — gestor da área: pedidos de reajuste aguardando o parecer dele
class ParecerGestorIn(BaseModel):
    aprovar: bool
    parecer: str = Field(min_length=5, max_length=2000)


@router.get("/ponto/minha-area/justificativas")
def gestor_justificativas(ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")), db: Session = Depends(get_db)):
    return [out(db, j) for j in db.scalars(select(JustificativaPonto).where(
        JustificativaPonto.gestor_id == ctx.usuario.id).order_by(JustificativaPonto.id.desc()).limit(200))]


@router.post("/ponto/minha-area/justificativas/{id}/decidir")
def gestor_decidir(id: int, dados: ParecerGestorIn, ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")),
                   db: Session = Depends(get_db)):
    j = db.get(JustificativaPonto, id)
    if j is None or j.gestor_id != ctx.usuario.id:
        raise HTTPException(404, "Pedido não encontrado")
    decidir_gestor(db, ctx, j, dados.aprovar, dados.parecer)
    db.commit()
    return out(db, j)


@router.get("/justificativas-anexos/{id}/arquivo")
def baixar_anexo(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    a = db.get(JustificativaAnexo, id)
    j = db.get(JustificativaPonto, a.justificativa_id) if a else None
    if j is None:
        raise HTTPException(404, "Anexo não encontrado")
    if not (ctx.pode("RH_PONTO", "consultar") and j.filial_id in ctx.filiais_ids):
        if j.funcionario_id != meu_funcionario(db, ctx).id:  # sigilo: só o dono e o DP
            raise HTTPException(404, "Anexo não encontrado")
    return resposta_arquivo(a.conteudo, a.nome, a.tipo_mime, inline=False) # claude-2 — pentest PT13
