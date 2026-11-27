"""Serviços — ordem de serviço em campo e aceite técnico com assinatura (v6 IJPX-011/012, fluxo WF-10).

OS agendada → despachada (técnico com as habilidades das tarefas) → em execução (visitas com entrada/saída e
localização opcional; pausas com motivo) → concluída (service_work_completed: o pós-venda valida) → validada |
reaberta → aceite do cliente (checklist com foto, ressalvas com prazo e assinatura, documentos com hash).

- serviço concluído não é chamado encerrado: a conclusão só pede a validação do pós-venda;
- rejeição do cliente vira pendência e não apaga o serviço executado; pendências encerradas, novo aceite;
- peças consumidas por lote; tarefas com habilidade e tempo previsto.
"""
import hashlib
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, LargeBinary, Numeric, String, Text, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship
from sqlalchemy.orm.attributes import flag_modified

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.integracoes.dominio import publicar_evento
from app.modules.seguranca.service import Contexto, perm
from app.modules.servicos import service as svc
from app.modules.servicos.models import AtividadeOS, ExecucaoOS, MaterialOS, OrdemServico, Tecnico


# ---- modelos -----------------------------------------------------------------------------------

class CampoOS(Timestamped, Base):
    __tablename__ = "srv_os_campo"

    os_id: Mapped[int] = mapped_column(ForeignKey("srv_ordens.id"), unique=True)
    despachada_em: Mapped[datetime | None] = mapped_column(DateTime)
    despachada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    pausas: Mapped[list] = mapped_column(JSON, default=list)  # [{inicio, fim, motivo}]
    em_pausa: Mapped[bool] = mapped_column(Boolean, default=False)
    validacao: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | SOLICITADA | VALIDADA | REPROVADA
    validacao_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    validacao_em: Mapped[datetime | None] = mapped_column(DateTime)
    validacao_parecer: Mapped[str | None] = mapped_column(Text)
    reaberturas: Mapped[int] = mapped_column(default=0)
    historico: Mapped[list] = mapped_column(JSON, default=list)
    versao: Mapped[int] = mapped_column(default=1)

    __mapper_args__ = {"version_id_col": versao}


class VisitaCampo(Base):
    __tablename__ = "srv_os_visitas_campo"

    id: Mapped[int] = mapped_column(primary_key=True)
    os_id: Mapped[int] = mapped_column(ForeignKey("srv_ordens.id"), index=True)
    tecnico_id: Mapped[int | None] = mapped_column(ForeignKey("srv_tecnicos.id"))
    entrada: Mapped[datetime] = mapped_column(DateTime)
    saida: Mapped[datetime | None] = mapped_column(DateTime)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    ocorrencia: Mapped[str | None] = mapped_column(Text)


class TarefaCampo(Base):
    __tablename__ = "srv_os_tarefas_campo"

    id: Mapped[int] = mapped_column(primary_key=True)
    atividade_id: Mapped[int] = mapped_column(ForeignKey("srv_os_atividades.id"), unique=True)
    habilidade: Mapped[str | None] = mapped_column(String(60))
    tempo_previsto_min: Mapped[int] = mapped_column(default=60)
    estado: Mapped[str] = mapped_column(String(12), default="PENDENTE")  # PENDENTE | EM_ANDAMENTO | CONCLUIDA


class LoteMaterialOS(Base):
    __tablename__ = "srv_os_material_lotes"

    id: Mapped[int] = mapped_column(primary_key=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("srv_os_materiais.id"), index=True)
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))
    numero_serie: Mapped[str | None] = mapped_column(String(60))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))


class AceiteServico(Timestamped, Base):
    """Aceite do cliente (IJPX-012). Rejeição abre pendências; o serviço executado continua registrado."""
    __tablename__ = "srv_aceites"

    os_id: Mapped[int] = mapped_column(ForeignKey("srv_ordens.id"), index=True)
    tentativa: Mapped[int] = mapped_column(default=1)
    status: Mapped[str] = mapped_column(String(10), default="SOLICITADO")  # SOLICITADO | DECIDIDO | PENDENCIAS | ENCERRADO
    responsavel_aceite: Mapped[str | None] = mapped_column(String(120))
    documento_responsavel: Mapped[str | None] = mapped_column(String(30))
    data: Mapped[datetime | None] = mapped_column(DateTime)
    resultado: Mapped[str | None] = mapped_column(String(20))  # ACEITO | ACEITO_COM_RESSALVA | REJEITADO
    checklist: Mapped[list] = mapped_column(JSON, default=list)  # [{item, resultado, foto_sha256}]
    assinatura_sha256: Mapped[str | None] = mapped_column(String(64))
    assinatura: Mapped[str | None] = mapped_column(Text)  # imagem (data URL) ou nome digitado
    motivo: Mapped[str | None] = mapped_column(Text)
    solicitado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))

    ressalvas: Mapped[list["RessalvaAceite"]] = relationship(cascade="all, delete-orphan", lazy="selectin", order_by="RessalvaAceite.id")
    documentos: Mapped[list["DocumentoAceite"]] = relationship(cascade="all, delete-orphan", lazy="selectin", order_by="DocumentoAceite.id")


class RessalvaAceite(Base):
    __tablename__ = "srv_aceite_ressalvas"

    id: Mapped[int] = mapped_column(primary_key=True)
    aceite_id: Mapped[int] = mapped_column(ForeignKey("srv_aceites.id", ondelete="CASCADE"), index=True)
    descricao: Mapped[str] = mapped_column(Text)
    acao: Mapped[str] = mapped_column(Text)
    prazo: Mapped[date]
    assinatura: Mapped[str | None] = mapped_column(String(120))  # quem assumiu a ressalva
    estado: Mapped[str] = mapped_column(String(9), default="ABERTA")  # ABERTA | RESOLVIDA
    evidencia: Mapped[str | None] = mapped_column(Text)
    resolvida_em: Mapped[datetime | None] = mapped_column(DateTime)


class DocumentoAceite(Base):
    __tablename__ = "srv_aceite_documentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    aceite_id: Mapped[int] = mapped_column(ForeignKey("srv_aceites.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(30))  # TERMO | FOTO | LAUDO | RELATORIO | OUTRO
    nome: Mapped[str] = mapped_column(String(200))
    versao_doc: Mapped[int] = mapped_column(default=1)
    sha256: Mapped[str] = mapped_column(String(64))
    conteudo: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    enviado_em: Mapped[datetime] = mapped_column(DateTime)


# ---- regras ------------------------------------------------------------------------------------

def agora() -> datetime:
    return datetime.now()


def texto(v: str | None, campo: str, minimo: int = 10) -> str:
    v = (v or "").strip()
    if len(v) < minimo:
        raise RegraNegocio(f"{campo}: informe ao menos {minimo} caracteres")
    return v


def campo_de(db: Session, o: OrdemServico, criar: bool = True) -> CampoOS | None:
    c = db.scalar(select(CampoOS).where(CampoOS.os_id == o.id))
    if c is None and criar:
        c = CampoOS(os_id=o.id, pausas=[], historico=[])
        db.add(c)
        db.flush()
    return c


def _hist(c: CampoOS, usuario_id: int | None, acao: str, detalhe: str = "") -> None:
    c.historico = [*c.historico, {"em": agora().isoformat(timespec="seconds"), "por": usuario_id, "acao": acao, "detalhe": detalhe}]


def definir_tarefas(db: Session, o: OrdemServico, tarefas: list) -> None:
    if o.estado not in ("ABERTA", "AGENDADA"):
        raise RegraNegocio("Tarefas são definidas antes do despacho")
    ids = {a.id for a in o.atividades}
    for t in tarefas:
        if t.atividade_id not in ids:
            raise RegraNegocio("Atividade não pertence à OS")
        if t.tempo_previsto_min < 1:
            raise RegraNegocio("Tempo previsto em minutos (1 ou mais)")
        x = db.scalar(select(TarefaCampo).where(TarefaCampo.atividade_id == t.atividade_id))
        if x is None:
            x = TarefaCampo(atividade_id=t.atividade_id)
            db.add(x)
        x.habilidade, x.tempo_previsto_min = (t.habilidade or "").strip().upper() or None, t.tempo_previsto_min
    db.flush()


def _tarefas(db: Session, o: OrdemServico) -> list[TarefaCampo]:
    return list(db.scalars(select(TarefaCampo).where(TarefaCampo.atividade_id.in_([a.id for a in o.atividades] or [0]))))


def despachar(db: Session, ctx, o: OrdemServico) -> CampoOS:
    if o.estado != "AGENDADA" or not o.tecnico_id:
        raise RegraNegocio("Despacha-se OS agendada, com técnico e janela")
    t = db.get(Tecnico, o.tecnico_id)
    if not t.ativo:
        raise RegraNegocio("Técnico inativo")
    hab = {h.strip().upper() for h in (t.habilidades or "").split(",") if h.strip()}
    faltam = sorted({x.habilidade for x in _tarefas(db, o) if x.habilidade and hab and x.habilidade not in hab})
    if faltam:
        raise RegraNegocio(f"O técnico {t.nome} não tem as habilidades: {', '.join(faltam)}")
    c = campo_de(db, o)
    if c.despachada_em:
        raise RegraNegocio("OS já despachada")
    from app.modules.folha import v10_sst  # claude-2 — V10 D2 (V10-PES-05): elegibilidade SST antes de despachar
    chaves = [v10_sst.chave_de("SERVICO", o.servico_id)] if o.servico_id else []
    if o.servico_id:
        from app.modules.servicos.models import ServicoCatalogo
        cat = db.get(ServicoCatalogo, o.servico_id).categoria
        chaves.append(v10_sst.chave_de("CATEGORIA", cat))
    v10_sst.exigir_apto(db, t.funcionario_id, chaves, agora().date(), t.nome)
    c.despachada_em, c.despachada_por_id = agora(), ctx.usuario.id
    _hist(c, ctx.usuario.id, "DESPACHAR", t.nome)
    db.flush()
    return c


def registrar_entrada(db: Session, ctx, o: OrdemServico, dados) -> VisitaCampo:
    c = campo_de(db, o)
    if o.estado not in ("AGENDADA", "EM_EXECUCAO"):
        raise RegraNegocio("Entrada em campo só com a OS agendada ou em execução")
    if o.estado == "AGENDADA" and not c.despachada_em:
        raise RegraNegocio("Despache a OS antes de ir a campo")
    if db.scalar(select(VisitaCampo.id).where(VisitaCampo.os_id == o.id, VisitaCampo.saida.is_(None))):
        raise RegraNegocio("Há uma visita sem saída registrada")
    if (dados.latitude is None) != (dados.longitude is None):
        raise RegraNegocio("Localização: informe latitude e longitude juntas (ou nenhuma)")
    if dados.latitude is not None and not (-90 <= dados.latitude <= 90 and -180 <= dados.longitude <= 180):
        raise RegraNegocio("Coordenadas inválidas")
    if o.estado == "AGENDADA":
        svc.iniciar_os(db, o, None)  # cria a execução e o checklist do catálogo
    v = VisitaCampo(os_id=o.id, tecnico_id=o.tecnico_id, entrada=dados.momento or agora(), latitude=dados.latitude,
                    longitude=dados.longitude, ocorrencia=dados.ocorrencia)
    db.add(v)
    for x in _tarefas(db, o):
        if x.estado == "PENDENTE":
            x.estado = "EM_ANDAMENTO"
    _hist(c, ctx.usuario.id, "ENTRADA", f"visita {'com' if v.latitude is not None else 'sem'} localização")
    flag_modified(c, "historico")
    db.flush()
    return v


def registrar_saida(db: Session, ctx, o: OrdemServico, ocorrencia: str | None) -> VisitaCampo:
    v = db.scalar(select(VisitaCampo).where(VisitaCampo.os_id == o.id, VisitaCampo.saida.is_(None)))
    if v is None:
        raise RegraNegocio("Não há visita aberta")
    v.saida = agora()
    if ocorrencia:
        v.ocorrencia = ((v.ocorrencia or "") + "\n" + ocorrencia).strip()
    e = db.scalar(select(ExecucaoOS).where(ExecucaoOS.os_id == o.id, ExecucaoOS.estado == "EM_ANDAMENTO"))
    if e is not None:
        primeira = db.scalar(select(func.min(VisitaCampo.entrada)).where(VisitaCampo.os_id == o.id))
        e.chegada, e.saida = primeira, v.saida
    db.flush()
    return v


def pausar(db: Session, ctx, o: OrdemServico, motivo: str) -> CampoOS:
    if o.estado != "EM_EXECUCAO":
        raise RegraNegocio("Pausa só com a OS em execução")
    c = campo_de(db, o)
    if c.em_pausa:
        raise RegraNegocio("OS já pausada")
    c.pausas = [*c.pausas, {"inicio": agora().isoformat(timespec="seconds"), "fim": None, "motivo": texto(motivo, "Motivo da pausa", 10)}]
    c.em_pausa = True
    _hist(c, ctx.usuario.id, "PAUSAR", motivo)
    db.flush()
    return c


def retomar(db: Session, ctx, o: OrdemServico) -> CampoOS:
    c = campo_de(db, o)
    if not c.em_pausa:
        raise RegraNegocio("OS não está pausada")
    p = [*c.pausas]
    p[-1] = {**p[-1], "fim": agora().isoformat(timespec="seconds")}
    c.pausas, c.em_pausa = p, False
    _hist(c, ctx.usuario.id, "RETOMAR")
    db.flush()
    return c


def registrar_lote(db: Session, o: OrdemServico, material_id: int, lote_id: int | None, serie: str | None, quantidade: Decimal) -> LoteMaterialOS:
    m = next((x for x in o.materiais if x.id == material_id), None)
    if m is None:
        raise HTTPException(404, "Material não pertence à OS")
    if not (lote_id or serie):
        raise RegraNegocio("Informe o lote ou o número de série da peça")
    ja = db.scalar(select(func.coalesce(func.sum(LoteMaterialOS.quantidade), 0)).where(LoteMaterialOS.material_id == m.id)) or 0
    if Decimal(str(ja)) + quantidade > (m.quantidade_consumida or 0):
        raise RegraNegocio("A quantidade por lote passa do consumido na OS")
    x = LoteMaterialOS(material_id=m.id, lote_id=lote_id, numero_serie=serie, quantidade=quantidade)
    db.add(x)
    db.flush()
    return x


def concluir(db: Session, ctx, o: OrdemServico) -> CampoOS:
    c = campo_de(db, o)
    if c.em_pausa:
        raise RegraNegocio("Retome a OS antes de concluir")
    if db.scalar(select(VisitaCampo.id).where(VisitaCampo.os_id == o.id, VisitaCampo.saida.is_(None))):
        raise RegraNegocio("Registre a saída da visita antes de concluir")
    if not db.scalar(select(VisitaCampo.id).where(VisitaCampo.os_id == o.id)):
        raise RegraNegocio("Nenhuma visita registrada em campo")
    e = db.scalar(select(ExecucaoOS).where(ExecucaoOS.os_id == o.id, ExecucaoOS.estado == "EM_ANDAMENTO"))
    if e is None:
        raise RegraNegocio("Execução não encontrada")
    from app.modules.integracoes.fluxos import nc_critica_aberta
    nc = nc_critica_aberta(db, o.cliente_id)
    if nc:
        raise RegraNegocio(f"Não se encerra a instalação com não conformidade crítica aberta do cliente ({nc})")
    svc.concluir_execucao(db, o, e)
    for x in _tarefas(db, o):
        x.estado = "CONCLUIDA"
    c.validacao = "SOLICITADA"  # serviço concluído ≠ chamado encerrado: o pós-venda valida
    _hist(c, ctx.usuario.id, "CONCLUIR", "validação do pós-venda solicitada")
    db.flush()
    publicar_evento(db, "service_work_completed", "service_order", o.id, c.reaberturas + 1, coligada_id=o.coligada_id,
                    filial_id=o.filial_id, ator=f"usuario:{ctx.usuario.id}", dados={"os": o.numero, "chamado_id": o.chamado_id})
    return c


def validar(db: Session, ctx, o: OrdemServico, aprovado: bool, parecer: str) -> CampoOS:
    c = campo_de(db, o)
    if c.validacao != "SOLICITADA" or o.estado != "CONCLUIDA":
        raise RegraNegocio("Não há validação pendente")
    t = db.get(Tecnico, o.tecnico_id) if o.tecnico_id else None
    if t and t.funcionario_id:
        from app.modules.folha.models import IdentidadeFuncionario
        uid = db.scalar(select(IdentidadeFuncionario.usuario_id).where(IdentidadeFuncionario.funcionario_id == t.funcionario_id))
        if uid == ctx.usuario.id:
            raise HTTPException(403, "O técnico não valida o próprio serviço")
    parecer = texto(parecer, "Parecer da validação", 10)
    c.validacao_por_id, c.validacao_em, c.validacao_parecer = ctx.usuario.id, agora(), parecer
    if aprovado:
        c.validacao = "VALIDADA"
        _hist(c, ctx.usuario.id, "VALIDAR", parecer)
    else:
        c.validacao, c.reaberturas = "REPROVADA", c.reaberturas + 1
        o.estado, o.concluida_em = "AGENDADA", None  # reabre: nova ida a campo; a execução anterior fica registrada
        c.despachada_em = None
        _hist(c, ctx.usuario.id, "REABRIR", parecer)
    db.flush()
    return c


def solicitar_aceite(db: Session, ctx, o: OrdemServico) -> AceiteServico:
    c = campo_de(db, o)
    if o.estado != "CONCLUIDA":
        raise RegraNegocio("Aceite só de OS concluída")
    if c.validacao != "VALIDADA":
        raise RegraNegocio("O pós-venda valida o serviço antes do aceite do cliente")
    aberto = db.scalar(select(AceiteServico).where(AceiteServico.os_id == o.id, AceiteServico.status.in_(("SOLICITADO", "PENDENCIAS"))))
    if aberto is not None:
        if aberto.status == "PENDENCIAS":
            raise RegraNegocio("Encerre as pendências do aceite anterior antes de pedir novo aceite")
        raise RegraNegocio("Já há aceite solicitado")
    n = (db.scalar(select(func.max(AceiteServico.tentativa)).where(AceiteServico.os_id == o.id)) or 0) + 1
    a = AceiteServico(os_id=o.id, tentativa=n, status="SOLICITADO", solicitado_por_id=ctx.usuario.id, checklist=[])
    db.add(a)
    db.flush()
    return a


def anexar_documento(db: Session, a: AceiteServico, tipo: str, nome: str, conteudo: bytes) -> DocumentoAceite:
    if a.status != "SOLICITADO":
        raise RegraNegocio("Documentos entram enquanto o aceite está solicitado")
    if not conteudo or len(conteudo) > 15 * 1024 * 1024:
        raise RegraNegocio("Arquivo vazio ou acima de 15 MB")
    v = sum(1 for d in a.documentos if d.tipo == tipo) + 1
    d = DocumentoAceite(tipo=tipo[:30].upper(), nome=nome[:200], versao_doc=v, sha256=hashlib.sha256(conteudo).hexdigest(),
                        conteudo=conteudo, enviado_em=agora())
    a.documentos.append(d)
    db.flush()
    return d


def decidir(db: Session, ctx, o: OrdemServico, a: AceiteServico, dados) -> AceiteServico:
    if a.status != "SOLICITADO":
        raise RegraNegocio("Aceite já decidido")
    if dados.resultado not in ("ACEITO", "ACEITO_COM_RESSALVA", "REJEITADO"):
        raise RegraNegocio("Resultado inválido")
    a.responsavel_aceite = texto(dados.responsavel_aceite, "Responsável pelo aceite", 3)
    a.documento_responsavel, a.data = dados.documento_responsavel, dados.data or agora()
    if not (dados.assinatura or "").strip():
        raise RegraNegocio("Assinatura do responsável é obrigatória")
    a.assinatura, a.assinatura_sha256 = dados.assinatura, hashlib.sha256(dados.assinatura.encode()).hexdigest()
    if not dados.checklist:
        raise RegraNegocio("Preencha o checklist do aceite")
    for i in dados.checklist:
        if i.resultado not in ("OK", "NOK", "NA"):
            raise RegraNegocio("Resultado do checklist: OK, NOK ou NA")
        if i.resultado == "NOK" and not i.foto_sha256:
            raise RegraNegocio(f"Item '{i.item}' reprovado exige foto")
    a.checklist = [i.model_dump() for i in dados.checklist]
    nok = [i.item for i in dados.checklist if i.resultado == "NOK"]
    if dados.resultado == "ACEITO" and nok:
        raise RegraNegocio(f"Há itens reprovados ({', '.join(nok)}): aceite com ressalva ou rejeite")
    if dados.resultado in ("ACEITO_COM_RESSALVA", "REJEITADO"):
        if not dados.ressalvas:
            raise RegraNegocio("Registre as ressalvas/pendências (descrição, ação e prazo)")
        for r in dados.ressalvas:
            if r.prazo < date.today():
                raise RegraNegocio("Prazo da ressalva no passado")
            a.ressalvas.append(RessalvaAceite(descricao=texto(r.descricao, "Descrição da ressalva", 5),
                                              acao=texto(r.acao, "Ação da ressalva", 5), prazo=r.prazo,
                                              assinatura=r.assinatura, estado="ABERTA"))
    a.resultado = dados.resultado
    if dados.resultado == "REJEITADO":
        a.status, a.motivo = "PENDENCIAS", texto(dados.motivo, "Motivo da rejeição", 10)
        # a OS segue concluída: o serviço executado não é apagado
    else:
        pend = "; ".join(f"{r.descricao} (até {r.prazo:%d/%m/%Y})" for r in a.ressalvas) or None
        svc.aceitar_os(db, o, a.responsavel_aceite, a.assinatura_sha256, pend[:500] if pend else None, dados.observacao)
        a.status = "PENDENCIAS" if a.ressalvas else "ENCERRADO"
        publicar_evento(db, "service_accepted", "service_acceptance", a.id, 1, coligada_id=o.coligada_id, filial_id=o.filial_id,
                        ator=f"usuario:{ctx.usuario.id}", dados={"os": o.numero, "resultado": a.resultado, "ressalvas": len(a.ressalvas)})
    db.flush()
    return a


def resolver_ressalva(db: Session, a: AceiteServico, ressalva_id: int, evidencia: str) -> AceiteServico:
    r = next((x for x in a.ressalvas if x.id == ressalva_id), None)
    if r is None:
        raise HTTPException(404, "Ressalva não pertence ao aceite")
    if r.estado != "ABERTA":
        raise RegraNegocio("Ressalva já resolvida")
    r.estado, r.evidencia, r.resolvida_em = "RESOLVIDA", texto(evidencia, "Evidência", 10), agora()
    db.flush()
    return a


def encerrar_pendencias(db: Session, a: AceiteServico) -> AceiteServico:
    if a.status != "PENDENCIAS":
        raise RegraNegocio("Não há pendências a encerrar")
    abertas = [r.descricao for r in a.ressalvas if r.estado == "ABERTA"]
    if abertas:
        raise RegraNegocio(f"Ressalvas abertas: {'; '.join(abertas)}")
    a.status = "ENCERRADO"
    db.flush()
    return a


# ---- rotas -------------------------------------------------------------------------------------

router = APIRouter(prefix="/servicos", tags=["Serviços — OS em campo e aceite técnico (WF-10)"])


class TarefaIn(BaseModel):
    atividade_id: int
    habilidade: str | None = None
    tempo_previsto_min: int = 60


class TarefasIn(BaseModel):
    tarefas: list[TarefaIn]


class EntradaIn(BaseModel):
    momento: datetime | None = None
    latitude: float | None = None
    longitude: float | None = None
    ocorrencia: str | None = None


class SaidaIn(BaseModel):
    ocorrencia: str | None = None


class MotivoIn(BaseModel):
    motivo: str


class LoteIn(BaseModel):
    material_id: int
    lote_id: int | None = None
    numero_serie: str | None = Field(default=None, max_length=60)
    quantidade: Decimal


class ValidarIn(BaseModel):
    aprovado: bool
    parecer: str


class ItemChecklistIn(BaseModel):
    item: str = Field(min_length=2, max_length=160)
    resultado: str
    foto_sha256: str | None = None


class RessalvaIn(BaseModel):
    descricao: str
    acao: str
    prazo: date
    assinatura: str | None = None


class DecisaoIn(BaseModel):
    resultado: str
    responsavel_aceite: str
    documento_responsavel: str | None = None
    data: datetime | None = None
    assinatura: str
    checklist: list[ItemChecklistIn]
    ressalvas: list[RessalvaIn] = []
    motivo: str | None = None
    observacao: str | None = None


class EvidenciaIn(BaseModel):
    evidencia: str


def _os(db, ctx, id) -> OrdemServico:
    o = db.get(OrdemServico, id)
    if o is None or o.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "OS não encontrada")
    return o


def _saida(db, o: OrdemServico) -> dict:
    c = campo_de(db, o, criar=False)
    tarefas = {x.atividade_id: x for x in _tarefas(db, o)}
    visitas = list(db.scalars(select(VisitaCampo).where(VisitaCampo.os_id == o.id).order_by(VisitaCampo.id)))
    lotes = list(db.scalars(select(LoteMaterialOS).where(LoteMaterialOS.material_id.in_([m.id for m in o.materiais] or [0]))))
    aceites = list(db.scalars(select(AceiteServico).where(AceiteServico.os_id == o.id).order_by(AceiteServico.id)))
    return {
        "os_id": o.id, "numero": o.numero, "estado": o.estado, "tecnico_id": o.tecnico_id,
        "despachada_em": c.despachada_em if c else None, "em_pausa": c.em_pausa if c else False,
        "pausas": c.pausas if c else [], "validacao": c.validacao if c else "PENDENTE",
        "validacao_parecer": c.validacao_parecer if c else None, "reaberturas": c.reaberturas if c else 0,
        "historico": c.historico if c else [], "versao": c.versao if c else None,
        "tarefas": [{"atividade_id": a.id, "atividade": a.tarefa, "habilidade": tarefas[a.id].habilidade if a.id in tarefas else None,
                     "tempo_previsto_min": tarefas[a.id].tempo_previsto_min if a.id in tarefas else None,
                     "estado": tarefas[a.id].estado if a.id in tarefas else ("CONCLUIDA" if a.concluida else "PENDENTE")} for a in o.atividades],
        "visitas": [{"id": v.id, "entrada": v.entrada, "saida": v.saida, "latitude": float(v.latitude) if v.latitude is not None else None,
                     "longitude": float(v.longitude) if v.longitude is not None else None, "ocorrencia": v.ocorrencia} for v in visitas],
        "materiais": [{"id": m.id, "produto_id": m.produto_id, "consumida": float(m.quantidade_consumida or 0),
                       "lotes": [{"lote_id": x.lote_id, "numero_serie": x.numero_serie, "quantidade": float(x.quantidade)}
                                 for x in lotes if x.material_id == m.id]} for m in o.materiais],
        "aceites": [{"id": a.id, "tentativa": a.tentativa, "status": a.status, "resultado": a.resultado,
                     "responsavel_aceite": a.responsavel_aceite, "data": a.data, "assinatura_sha256": a.assinatura_sha256,
                     "checklist": a.checklist, "motivo": a.motivo,
                     "ressalvas": [{"id": r.id, "descricao": r.descricao, "acao": r.acao, "prazo": r.prazo, "assinatura": r.assinatura,
                                    "estado": r.estado, "evidencia": r.evidencia} for r in a.ressalvas],
                     "documentos": [{"id": d.id, "tipo": d.tipo, "nome": d.nome, "versao": d.versao_doc, "sha256": d.sha256} for d in a.documentos]}
                    for a in aceites],
    }


def _cmd(db, ctx, id, fn):
    o = _os(db, ctx, id)
    fn(o)
    db.commit()
    db.refresh(o)
    return _saida(db, o)


@router.get("/ordens/{id}/campo")
def obter(id: int, ctx: Contexto = Depends(perm("SRV_ORDENS", "consultar")), db: Session = Depends(get_db)):
    return _saida(db, _os(db, ctx, id))


@router.put("/ordens/{id}/campo/tarefas")
def tarefas(id: int, dados: TarefasIn, ctx: Contexto = Depends(perm("SRV_ORDENS", "alterar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda o: definir_tarefas(db, o, dados.tarefas))


@router.post("/ordens/{id}/campo/despachar")
def despachar_rota(id: int, ctx: Contexto = Depends(perm("SRV_ORDENS", "executar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda o: despachar(db, ctx, o))


@router.post("/ordens/{id}/campo/entrada")
def entrada(id: int, dados: EntradaIn, ctx: Contexto = Depends(perm("SRV_ORDENS", "executar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda o: registrar_entrada(db, ctx, o, dados))


@router.post("/ordens/{id}/campo/saida")
def saida(id: int, dados: SaidaIn, ctx: Contexto = Depends(perm("SRV_ORDENS", "executar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda o: registrar_saida(db, ctx, o, dados.ocorrencia))


@router.post("/ordens/{id}/campo/pausar")
def pausar_rota(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("SRV_ORDENS", "executar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda o: pausar(db, ctx, o, dados.motivo))


@router.post("/ordens/{id}/campo/retomar")
def retomar_rota(id: int, ctx: Contexto = Depends(perm("SRV_ORDENS", "executar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda o: retomar(db, ctx, o))


@router.post("/ordens/{id}/campo/lotes", status_code=201)
def lotes(id: int, dados: LoteIn, ctx: Contexto = Depends(perm("SRV_ORDENS", "executar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda o: registrar_lote(db, o, dados.material_id, dados.lote_id, dados.numero_serie, dados.quantidade))


@router.post("/ordens/{id}/campo/concluir")
def concluir_rota(id: int, ctx: Contexto = Depends(perm("SRV_ORDENS", "executar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda o: concluir(db, ctx, o))


@router.post("/ordens/{id}/campo/validar")
def validar_rota(id: int, dados: ValidarIn, ctx: Contexto = Depends(perm("SRV_ORDENS", "aprovar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda o: validar(db, ctx, o, dados.aprovado, dados.parecer))


@router.post("/ordens/{id}/aceites", status_code=201)
def solicitar_rota(id: int, ctx: Contexto = Depends(perm("SRV_ORDENS", "aprovar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda o: solicitar_aceite(db, ctx, o))


def _aceite(db, o, aid) -> AceiteServico:
    a = db.get(AceiteServico, aid)
    if a is None or a.os_id != o.id:
        raise HTTPException(404, "Aceite não pertence à OS")
    return a


@router.post("/ordens/{id}/aceites/{aid}/documentos", status_code=201)
async def documento_rota(id: int, aid: int, tipo: str = Form(...), arquivo: UploadFile = File(...),
                         ctx: Contexto = Depends(perm("SRV_ORDENS", "aprovar")), db: Session = Depends(get_db)):
    o = _os(db, ctx, id)
    try:
        anexar_documento(db, _aceite(db, o, aid), tipo, arquivo.filename or "documento", await arquivo.read(15 * 1024 * 1024 + 1))
    finally:
        await arquivo.close()
    db.commit()
    return _saida(db, o)


@router.post("/ordens/{id}/aceites/{aid}/decidir")
def decidir_rota(id: int, aid: int, dados: DecisaoIn, ctx: Contexto = Depends(perm("SRV_ORDENS", "aprovar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda o: decidir(db, ctx, o, _aceite(db, o, aid), dados))


@router.post("/ordens/{id}/aceites/{aid}/ressalvas/{rid}/resolver")
def resolver_rota(id: int, aid: int, rid: int, dados: EvidenciaIn, ctx: Contexto = Depends(perm("SRV_ORDENS", "alterar")),
                  db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda o: resolver_ressalva(db, _aceite(db, o, aid), rid, dados.evidencia))


@router.post("/ordens/{id}/aceites/{aid}/encerrar-pendencias")
def encerrar_rota(id: int, aid: int, ctx: Contexto = Depends(perm("SRV_ORDENS", "aprovar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda o: encerrar_pendencias(db, _aceite(db, o, aid)))
