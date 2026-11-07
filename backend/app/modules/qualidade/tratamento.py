"""Qualidade — tratamento da não conformidade e eficácia da CAPA (v6 IJPX-007/008, fluxo WF-06).

registrada → contida → em investigação → em correção → aguardando eficácia → eficaz → encerrada; recorrência → reaberta.

- itens afetados (produto, quantidade, lote, série), ações de contenção e hipóteses de causa (método e prova);
- o estoque bloqueia só os lotes afetados e só quando a gravidade pede (média, alta, crítica);
- implementado não é eficaz: a eficácia exige amostra e período suficientes depois da última ação, por verificador
  independente (nem o dono da CAPA nem o responsável pela NC quando a gravidade é alta ou crítica);
- a retirada do bloqueio é controlada: só com a CAPA comprovada eficaz (evento capa_effective);
- recorrência reabre a CAPA e a NC sem apagar o histórico.
"""
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Numeric, String, Text, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship
from sqlalchemy.orm.attributes import flag_modified

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.core.models import Usuario
from app.modules.integracoes.dominio import publicar_evento
from app.modules.qualidade import service as svc
from app.modules.qualidade.models import AcaoCapa, Capa, NaoConformidade
from app.modules.seguranca.service import Contexto, perm

FASES = ("REGISTRADA", "CONTIDA", "EM_INVESTIGACAO", "EM_CORRECAO", "AGUARDANDO_EFICACIA", "EFICAZ", "ENCERRADA", "REABERTA")
GRAVIDADES = ("BAIXA", "MEDIA", "ALTA", "CRITICA")
BLOQUEIA = ("MEDIA", "ALTA", "CRITICA")
METODOS = ("CINCO_PORQUES", "ISHIKAWA", "PDCA", "A3", "OITO_D", "FMEA", "ANALISE_DADOS")


# ---- modelos -----------------------------------------------------------------------------------

class TratamentoNC(Timestamped, Base):
    __tablename__ = "qua_nc_tratamentos"

    nao_conformidade_id: Mapped[int] = mapped_column(ForeignKey("qua_nao_conformidades.id"), unique=True)
    fase: Mapped[str] = mapped_column(String(20), default="REGISTRADA", index=True)
    detectado_em: Mapped[datetime] = mapped_column(DateTime)
    gravidade: Mapped[str] = mapped_column(String(8))
    reclassificacoes: Mapped[list] = mapped_column(JSON, default=list)
    capa_id: Mapped[int | None] = mapped_column(ForeignKey("qua_capas.id"))
    contida_em: Mapped[datetime | None] = mapped_column(DateTime)
    investigacao_em: Mapped[datetime | None] = mapped_column(DateTime)
    correcao_em: Mapped[datetime | None] = mapped_column(DateTime)
    eficacia_em: Mapped[datetime | None] = mapped_column(DateTime)
    encerrada_em: Mapped[datetime | None] = mapped_column(DateTime)
    reaberturas: Mapped[int] = mapped_column(default=0)
    liberacao_autorizada: Mapped[bool] = mapped_column(Boolean, default=False)
    versao: Mapped[int] = mapped_column(default=1)

    itens: Mapped[list["ItemNC"]] = relationship(cascade="all, delete-orphan", lazy="selectin", order_by="ItemNC.id")
    contencoes: Mapped[list["ContencaoNC"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                           order_by="ContencaoNC.id")
    causas: Mapped[list["CausaNC"]] = relationship(cascade="all, delete-orphan", lazy="selectin", order_by="CausaNC.id")

    __mapper_args__ = {"version_id_col": versao}


class ItemNC(Base):
    __tablename__ = "qua_nc_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    tratamento_id: Mapped[int] = mapped_column(ForeignKey("qua_nc_tratamentos.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[float] = mapped_column(Numeric(15, 4), default=0)
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"), index=True)
    serie: Mapped[str | None] = mapped_column(String(60))
    atividade: Mapped[str | None] = mapped_column(String(150))  # serviço/atividade afetada
    bloqueou: Mapped[bool] = mapped_column(Boolean, default=False)
    liberado_em: Mapped[datetime | None] = mapped_column(DateTime)


class ContencaoNC(Base):
    __tablename__ = "qua_nc_contencoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    tratamento_id: Mapped[int] = mapped_column(ForeignKey("qua_nc_tratamentos.id", ondelete="CASCADE"), index=True)
    acao: Mapped[str] = mapped_column(String(300))
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    prazo: Mapped[date]
    status: Mapped[str] = mapped_column(String(9), default="PENDENTE")  # PENDENTE | CONCLUIDA
    evidencia: Mapped[str | None] = mapped_column(Text)
    concluida_em: Mapped[datetime | None] = mapped_column(DateTime)


class CausaNC(Base):
    __tablename__ = "qua_nc_causas"

    id: Mapped[int] = mapped_column(primary_key=True)
    tratamento_id: Mapped[int] = mapped_column(ForeignKey("qua_nc_tratamentos.id", ondelete="CASCADE"), index=True)
    metodo: Mapped[str] = mapped_column(String(14))
    hipotese: Mapped[str] = mapped_column(Text)
    prova: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="HIPOTESE")  # HIPOTESE | CONFIRMADA | DESCARTADA
    avaliada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    avaliada_em: Mapped[datetime | None] = mapped_column(DateTime)


class TipoAcaoCapa(Base):
    """Classificação corretiva/preventiva de cada ação da CAPA (sem alterar a tabela original)."""
    __tablename__ = "qua_capa_acao_tipos"

    id: Mapped[int] = mapped_column(primary_key=True)
    acao_id: Mapped[int] = mapped_column(ForeignKey("qua_capa_acoes.id"), unique=True)
    tipo: Mapped[str] = mapped_column(String(10))  # CORRETIVA | PREVENTIVA


class VerificacaoCapa(Base):
    __tablename__ = "qua_capa_verificacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    capa_id: Mapped[int] = mapped_column(ForeignKey("qua_capas.id"), index=True)
    data: Mapped[date]
    periodo_inicio: Mapped[date]
    periodo_fim: Mapped[date]
    amostra: Mapped[int]
    ocorrencias: Mapped[int] = mapped_column(default=0)
    resultado: Mapped[str] = mapped_column(String(9))  # EFICAZ | INEFICAZ
    evidencia: Mapped[str] = mapped_column(Text)
    avaliador_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))


class ReaberturaCapa(Base):
    __tablename__ = "qua_capa_reaberturas"

    id: Mapped[int] = mapped_column(primary_key=True)
    capa_id: Mapped[int] = mapped_column(ForeignKey("qua_capas.id"), index=True)
    motivo: Mapped[str] = mapped_column(Text)
    data: Mapped[datetime] = mapped_column(DateTime)
    por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))


# ---- regras ------------------------------------------------------------------------------------

def agora() -> datetime:
    return datetime.now()


def texto(v: str | None, campo: str, minimo: int = 10) -> str:
    v = (v or "").strip()
    if len(v) < minimo:
        raise RegraNegocio(f"{campo}: informe ao menos {minimo} caracteres")
    return v


def conferir_versao(t: TratamentoNC, versao: int | None) -> None:
    if versao is not None and versao != t.versao:
        raise HTTPException(409, f"Tratamento alterado por outra pessoa (versão {t.versao}; a tela tinha a {versao})")


def tratamento(db: Session, nc: NaoConformidade) -> TratamentoNC | None:
    return db.scalar(select(TratamentoNC).where(TratamentoNC.nao_conformidade_id == nc.id))


def _fase(t: TratamentoNC, de: tuple[str, ...], para: str, acao: str) -> None:
    if t.fase not in de:
        raise RegraNegocio(f"'{acao}' não vale na fase {t.fase.lower().replace('_', ' ')}")
    t.fase = para


def _coligada(db: Session, nc: NaoConformidade) -> int:
    from app.modules.core.models import Filial
    return db.get(Filial, nc.filial_id).coligada_id


def registrar(db: Session, ctx, nc: NaoConformidade, dados) -> TratamentoNC:
    if tratamento(db, nc) is not None:
        raise RegraNegocio("Tratamento já registrado para esta não conformidade")
    if nc.status in ("ENCERRADA", "CANCELADA"):
        raise RegraNegocio("Não conformidade encerrada ou cancelada")
    if not nc.evidencias:
        raise RegraNegocio("Registre ao menos uma evidência na não conformidade antes")
    if not dados.itens:
        raise RegraNegocio("Identifique os itens afetados (produto/lote/série ou atividade)")
    if dados.detectado_em > agora() + timedelta(minutes=5):
        raise RegraNegocio("Detecção no futuro")
    t = TratamentoNC(nao_conformidade_id=nc.id, fase="REGISTRADA", detectado_em=dados.detectado_em, gravidade=nc.severidade,
                     reclassificacoes=[])
    for i in dados.itens:
        if not (i.produto_id or i.lote_id or i.serie or i.atividade):
            raise RegraNegocio("Cada item afetado precisa de produto, lote, série ou atividade")
        if i.lote_id:
            svc._lote(db, i.lote_id, _coligada(db, nc), i.produto_id)
        t.itens.append(ItemNC(**i.model_dump()))
    db.add(t)
    db.flush()
    destinos = [x for x, cond in (("COMPRAS", nc.fornecedor_id), ("ESTOQUE", any(i.lote_id for i in t.itens)),
                                  ("SERVICOS", nc.cliente_id or nc.servico_afetado)) if cond]
    publicar_evento(db, "nonconformity_detected", "quality_nonconformity", nc.id, 1, coligada_id=_coligada(db, nc),
                    filial_id=nc.filial_id, ator=f"usuario:{ctx.usuario.id}",
                    dados={"numero": nc.numero, "gravidade": t.gravidade, "itens": len(t.itens), "destinos": destinos})
    svc.evento(db, "NC", nc.id, "Registrada (WF-06)", f"{len(t.itens)} item(ns) afetado(s)", ctx.usuario.id)
    return t


def _bloquear_itens(db: Session, ctx, nc: NaoConformidade, t: TratamentoNC) -> int:
    n = 0
    if t.gravidade not in BLOQUEIA:
        return 0
    from app.modules.estoque.models_wms import Lote
    for i in t.itens:
        if i.lote_id and not i.bloqueou and not i.liberado_em:
            lote = db.get(Lote, i.lote_id)
            i.bloqueou = svc.segurar_lote(db, lote, f"NC {nc.numero} (contenção)", ctx.usuario.id)
            n += i.bloqueou
    return n


def conter(db: Session, ctx, nc: NaoConformidade, t: TratamentoNC, dados) -> TratamentoNC:
    conferir_versao(t, dados.versao)
    if not dados.contencoes:
        raise RegraNegocio("Informe ao menos uma ação de contenção (ação, responsável e prazo)")
    for c in dados.contencoes:
        u = db.get(Usuario, c.responsavel_id)
        if u is None or not u.ativo:
            raise RegraNegocio("Responsável pela contenção deve ser usuário ativo")
        t.contencoes.append(ContencaoNC(acao=texto(c.acao, "Ação de contenção", 5), responsavel_id=c.responsavel_id,
                                        prazo=c.prazo, status="PENDENTE"))
    _fase(t, ("REGISTRADA",), "CONTIDA", "conter")
    t.contida_em = agora()
    bloqueados = _bloquear_itens(db, ctx, nc, t)
    db.flush()
    svc.evento(db, "NC", nc.id, "Contida", f"{len(dados.contencoes)} ação(ões); {bloqueados} lote(s) bloqueado(s)", ctx.usuario.id)
    return t


def concluir_contencao(db: Session, ctx, t: TratamentoNC, contencao_id: int, evidencia: str) -> ContencaoNC:
    c = next((x for x in t.contencoes if x.id == contencao_id), None)
    if c is None:
        raise HTTPException(404, "Contenção não pertence a este tratamento")
    if c.status != "PENDENTE":
        raise RegraNegocio("Contenção já concluída")
    c.status, c.evidencia, c.concluida_em = "CONCLUIDA", texto(evidencia, "Evidência da contenção", 10), agora()
    flag_modified(t, "fase")
    db.flush()
    return c


def registrar_causa(db: Session, t: TratamentoNC, dados) -> CausaNC:
    if t.fase not in ("CONTIDA", "EM_INVESTIGACAO", "REABERTA"):
        raise RegraNegocio("Hipóteses de causa depois da contenção, durante a investigação")
    if dados.metodo not in METODOS:
        raise RegraNegocio("Método de análise inválido")
    c = CausaNC(metodo=dados.metodo, hipotese=texto(dados.hipotese, "Hipótese", 10), prova=texto(dados.prova, "Prova/evidência", 10),
                status="HIPOTESE")
    t.causas.append(c)
    flag_modified(t, "fase")
    db.flush()
    return c


def avaliar_causa(db: Session, ctx, t: TratamentoNC, causa_id: int, confirmada: bool) -> CausaNC:
    c = next((x for x in t.causas if x.id == causa_id), None)
    if c is None:
        raise HTTPException(404, "Causa não pertence a este tratamento")
    if t.fase not in ("EM_INVESTIGACAO", "REABERTA"):
        raise RegraNegocio("Causas são confirmadas ou descartadas na investigação")
    c.status, c.avaliada_por_id, c.avaliada_em = ("CONFIRMADA" if confirmada else "DESCARTADA"), ctx.usuario.id, agora()
    flag_modified(t, "fase")
    db.flush()
    return c


def investigar(db: Session, ctx, nc: NaoConformidade, t: TratamentoNC, versao: int | None) -> TratamentoNC:
    conferir_versao(t, versao)
    if not t.causas:
        raise RegraNegocio("Registre ao menos uma hipótese com método e prova antes de investigar")
    _fase(t, ("CONTIDA",), "EM_INVESTIGACAO", "analisar causa")
    t.investigacao_em = agora()
    if nc.status == "ABERTA":
        svc.analisar_nc(db, nc, t.causas[0].hipotese[:500], ctx.usuario.id)
    db.flush()
    return t


def aprovar_plano(db: Session, ctx, nc: NaoConformidade, t: TratamentoNC, capa_id: int, versao: int | None) -> TratamentoNC:
    conferir_versao(t, versao)
    if t.fase not in ("EM_INVESTIGACAO", "REABERTA"):
        raise RegraNegocio("O plano CAPA é aprovado depois da investigação")
    if not any(c.status == "CONFIRMADA" for c in t.causas):
        raise RegraNegocio("Confirme a causa raiz (hipótese validada) antes de aprovar o plano")
    capa = db.get(Capa, capa_id)
    if capa is None or capa.nao_conformidade_id != nc.id:
        raise RegraNegocio("A CAPA deve estar vinculada a esta não conformidade")
    if capa.status in ("CANCELADA",):
        raise RegraNegocio("CAPA cancelada")
    if not capa.acoes or any(not a.responsavel_id or not a.prazo for a in capa.acoes):
        raise RegraNegocio("O plano precisa de ações com responsável e prazo")
    if capa.status == "ABERTA":
        svc.executar_capa(db, capa, ctx.usuario.id)
    t.fase, t.capa_id, t.correcao_em = "EM_CORRECAO", capa.id, agora()
    if nc.status == "EM_ANALISE":
        nc.status = "EM_TRATAMENTO"
    db.flush()
    svc.evento(db, "NC", nc.id, "Em correção", f"CAPA {capa.numero}", ctx.usuario.id)
    return t


def submeter_eficacia(db: Session, ctx, nc: NaoConformidade, t: TratamentoNC, versao: int | None) -> TratamentoNC:
    conferir_versao(t, versao)
    capa = db.get(Capa, t.capa_id) if t.capa_id else None
    if capa is None:
        raise RegraNegocio("Sem CAPA vinculada")
    if capa.status != "EM_VERIFICACAO":
        raise RegraNegocio("Conclua todas as ações da CAPA (tarefas e evidências) antes")
    _fase(t, ("EM_CORRECAO",), "AGUARDANDO_EFICACIA", "concluir ações")
    db.flush()
    return t


def verificar_eficacia(db: Session, ctx, capa: Capa, dados) -> VerificacaoCapa:
    nc = db.get(NaoConformidade, capa.nao_conformidade_id) if capa.nao_conformidade_id else None
    t = tratamento(db, nc) if nc else None
    if capa.status != "EM_VERIFICACAO":
        raise RegraNegocio("Conclua todas as ações antes de verificar a eficácia (implementado não é eficaz)")
    grave = (t.gravidade if t else (nc.severidade if nc else "BAIXA")) in ("ALTA", "CRITICA")
    if ctx.usuario.id == capa.dono_id or (grave and nc and ctx.usuario.id == nc.responsavel_id):
        raise HTTPException(403, "Verificador independente: nem o dono da CAPA nem o responsável pela NC")
    ultima = max((a.concluida_em for a in capa.acoes if a.concluida_em), default=None)
    if ultima and dados.periodo_inicio < ultima:
        raise RegraNegocio("O período de observação começa depois da última ação concluída")
    if dados.periodo_fim < dados.periodo_inicio or dados.periodo_fim > date.today():
        raise RegraNegocio("Período de observação inválido")
    dias = (dados.periodo_fim - dados.periodo_inicio).days + 1
    amostra_min, dias_min = (5, 14) if grave else (1, 1)
    if dados.amostra < amostra_min or dias < dias_min:
        raise RegraNegocio(f"Amostra e período insuficientes: mínimo {amostra_min} amostra(s) em {dias_min} dia(s)")
    eficaz = dados.resultado == "EFICAZ"
    if eficaz and dados.ocorrencias > 0:
        raise RegraNegocio("Houve recorrência na amostra: não pode ser eficaz")
    v = VerificacaoCapa(capa_id=capa.id, data=date.today(), periodo_inicio=dados.periodo_inicio, periodo_fim=dados.periodo_fim,
                        amostra=dados.amostra, ocorrencias=dados.ocorrencias, resultado=dados.resultado,
                        evidencia=texto(dados.evidencia, "Evidência da verificação", 10), avaliador_id=ctx.usuario.id)
    db.add(v)

    class _V:  # reaproveita a regra original de verificação (status, nova ação quando ineficaz)
        verificacao = f"{dados.evidencia} (amostra {dados.amostra}, {dias} dias, {dados.ocorrencias} ocorrência(s))"
        nova_acao = dados.nova_acao
    _V.eficaz = eficaz
    svc.verificar_capa(db, capa, _V, ctx.usuario.id)
    if t is not None:
        if eficaz:
            t.fase, t.eficacia_em, t.liberacao_autorizada = "EFICAZ", agora(), True
            publicar_evento(db, "capa_effective", "quality_capa", capa.id, len(list(db.scalars(
                select(VerificacaoCapa.id).where(VerificacaoCapa.capa_id == capa.id)))) + 1,
                coligada_id=_coligada(db, nc), filial_id=nc.filial_id, ator=f"usuario:{ctx.usuario.id}",
                dados={"nc": nc.numero, "capa": capa.numero, "lotes_contidos": sum(1 for i in t.itens if i.bloqueou and not i.liberado_em)})
        else:
            t.fase = "EM_CORRECAO"
        flag_modified(t, "fase")
    db.flush()
    return v


def liberar_bloqueio(db: Session, ctx, nc: NaoConformidade, t: TratamentoNC, justificativa: str, versao: int | None) -> int:
    conferir_versao(t, versao)
    if not t.liberacao_autorizada:
        raise RegraNegocio("Retirada do bloqueio só com a CAPA comprovada eficaz")
    justificativa = texto(justificativa, "Justificativa da liberação", 15)
    from app.modules.estoque.models_wms import Lote
    n = 0
    for i in t.itens:
        if i.bloqueou and not i.liberado_em:
            i.liberado_em = agora()
            db.flush()
            n += svc.soltar_lote(db, db.get(Lote, i.lote_id), ctx.usuario.id)
    flag_modified(t, "fase")
    db.flush()
    svc.evento(db, "NC", nc.id, "Bloqueio retirado", f"{n} lote(s) liberado(s): {justificativa}", ctx.usuario.id)
    return n


def reabrir(db: Session, ctx, nc: NaoConformidade, t: TratamentoNC, motivo: str, versao: int | None) -> TratamentoNC:
    conferir_versao(t, versao)
    if t.fase not in ("EFICAZ", "ENCERRADA", "AGUARDANDO_EFICACIA"):
        raise RegraNegocio("Reabre-se depois da verificação de eficácia (recorrência)")
    motivo = texto(motivo, "Recorrência / motivo", 15)
    capa = db.get(Capa, t.capa_id) if t.capa_id else None
    if capa is not None:
        db.add(ReaberturaCapa(capa_id=capa.id, motivo=motivo, data=agora(), por_id=ctx.usuario.id))
        capa.status, capa.eficaz = "EM_EXECUCAO", None
        svc.evento(db, "CAPA", capa.id, "Reaberta", motivo, ctx.usuario.id)
    t.fase, t.reaberturas, t.liberacao_autorizada = "REABERTA", t.reaberturas + 1, False
    if nc.status == "ENCERRADA":
        nc.status, nc.encerrada_em = "EM_TRATAMENTO", None
    for i in t.itens:  # recorrência: o que foi liberado volta a ser contido se a gravidade pede
        if i.liberado_em:
            i.bloqueou, i.liberado_em = False, None
    _bloquear_itens(db, ctx, nc, t)
    db.flush()
    svc.evento(db, "NC", nc.id, "Reaberta (recorrência)", motivo, ctx.usuario.id)
    return t


def reclassificar(db: Session, ctx, nc: NaoConformidade, t: TratamentoNC, gravidade: str, justificativa: str,
                  versao: int | None) -> TratamentoNC:
    conferir_versao(t, versao)
    if gravidade not in GRAVIDADES:
        raise RegraNegocio("Gravidade inválida")
    if t.fase in ("ENCERRADA",):
        raise RegraNegocio("Não conformidade encerrada")
    if gravidade == t.gravidade:
        raise RegraNegocio("A gravidade já é esta")
    justificativa = texto(justificativa, "Justificativa da reclassificação", 15)
    t.reclassificacoes = [*t.reclassificacoes, {"de": t.gravidade, "para": gravidade, "por": ctx.usuario.id,
                                                "em": agora().isoformat(timespec="seconds"), "justificativa": justificativa}]
    t.gravidade, nc.severidade = gravidade, gravidade
    if t.fase not in ("REGISTRADA",):
        _bloquear_itens(db, ctx, nc, t)  # subir a gravidade passa a bloquear os lotes afetados
    db.flush()
    svc.evento(db, "NC", nc.id, "Reclassificada", f"{t.reclassificacoes[-1]['de']} → {gravidade}: {justificativa}", ctx.usuario.id)
    return t


def marcar_encerrada(db: Session, nc: NaoConformidade) -> None:
    """Chamado pelo encerramento formal da NC (disposição e custo)."""
    t = tratamento(db, nc)
    if t is None:
        return
    if t.gravidade != "BAIXA" and t.fase != "EFICAZ":
        raise RegraNegocio("Pelo fluxo de tratamento, a NC só encerra depois da eficácia comprovada")
    if any(i.bloqueou and not i.liberado_em for i in t.itens):
        raise RegraNegocio("Há lotes contidos: retire o bloqueio (controlado) antes de encerrar")
    t.fase, t.encerrada_em = "ENCERRADA", agora()


def retencoes_contencao(db: Session, lote_id: int) -> int:
    """Lotes bloqueados por contenção ainda não liberada contam como retenção da qualidade."""
    return db.scalar(select(func.count()).select_from(ItemNC).where(ItemNC.lote_id == lote_id, ItemNC.bloqueou.is_(True),
                                                                   ItemNC.liberado_em.is_(None))) or 0


# ---- rotas -------------------------------------------------------------------------------------

router = APIRouter(prefix="/qualidade", tags=["Qualidade — tratamento da NC e eficácia da CAPA (WF-06)"])


class ItemIn(BaseModel):
    produto_id: int | None = None
    quantidade: float = 0
    lote_id: int | None = None
    serie: str | None = Field(default=None, max_length=60)
    atividade: str | None = Field(default=None, max_length=150)


class RegistrarIn(BaseModel):
    detectado_em: datetime
    itens: list[ItemIn]


class ContencaoIn(BaseModel):
    acao: str
    responsavel_id: int
    prazo: date


class ConterIn(BaseModel):
    contencoes: list[ContencaoIn]
    versao: int | None = None


class EvidenciaIn(BaseModel):
    evidencia: str


class CausaIn(BaseModel):
    metodo: str
    hipotese: str
    prova: str


class AvaliarCausaIn(BaseModel):
    confirmada: bool


class VersaoIn(BaseModel):
    versao: int | None = None


class PlanoIn(BaseModel):
    capa_id: int
    versao: int | None = None


class NovaAcaoIn(BaseModel):
    descricao: str
    responsavel_id: int
    prazo: date
    evidencia: str | None = None


class VerificacaoIn(BaseModel):
    periodo_inicio: date
    periodo_fim: date
    amostra: int = Field(ge=0)
    ocorrencias: int = Field(default=0, ge=0)
    resultado: str = Field(pattern="^(EFICAZ|INEFICAZ)$")
    evidencia: str
    nova_acao: NovaAcaoIn | None = None


class MotivoIn(BaseModel):
    motivo: str
    versao: int | None = None


class ReclassificarIn(BaseModel):
    gravidade: str
    justificativa: str
    versao: int | None = None


class TipoAcaoIn(BaseModel):
    tipo: str = Field(pattern="^(CORRETIVA|PREVENTIVA)$")


def _nc(db, ctx, id) -> NaoConformidade:
    nc = db.get(NaoConformidade, id)
    if nc is None or nc.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Não conformidade não encontrada")
    return nc


def _t(db, nc) -> TratamentoNC:
    t = tratamento(db, nc)
    if t is None:
        raise HTTPException(404, "Tratamento ainda não registrado")
    return t


def _nome(db, uid):
    u = db.get(Usuario, uid) if uid else None
    return u.nome if u else None


def _saida(db, nc: NaoConformidade) -> dict:
    t = tratamento(db, nc)
    if t is None:
        return {"nao_conformidade_id": nc.id, "registrado": False}
    capa = db.get(Capa, t.capa_id) if t.capa_id else None
    verifs = list(db.scalars(select(VerificacaoCapa).where(VerificacaoCapa.capa_id == t.capa_id))) if t.capa_id else []
    reab = list(db.scalars(select(ReaberturaCapa).where(ReaberturaCapa.capa_id == t.capa_id))) if t.capa_id else []
    return {
        "nao_conformidade_id": nc.id, "registrado": True, "fase": t.fase, "gravidade": t.gravidade, "detectado_em": t.detectado_em,
        "reclassificacoes": t.reclassificacoes, "capa_id": t.capa_id, "capa_status": capa.status if capa else None,
        "capa_numero": capa.numero if capa else None, "liberacao_autorizada": t.liberacao_autorizada, "reaberturas": t.reaberturas,
        "contida_em": t.contida_em, "investigacao_em": t.investigacao_em, "correcao_em": t.correcao_em,
        "eficacia_em": t.eficacia_em, "encerrada_em": t.encerrada_em, "versao": t.versao,
        "itens": [{"id": i.id, "produto_id": i.produto_id, "quantidade": float(i.quantidade or 0), "lote_id": i.lote_id, "serie": i.serie,
                   "atividade": i.atividade, "bloqueou": i.bloqueou, "liberado_em": i.liberado_em} for i in t.itens],
        "contencoes": [{"id": c.id, "acao": c.acao, "responsavel": _nome(db, c.responsavel_id), "prazo": c.prazo, "status": c.status,
                        "evidencia": c.evidencia, "concluida_em": c.concluida_em} for c in t.contencoes],
        "causas": [{"id": c.id, "metodo": c.metodo, "hipotese": c.hipotese, "prova": c.prova, "status": c.status,
                    "avaliada_por": _nome(db, c.avaliada_por_id)} for c in t.causas],
        "verificacoes": [{"id": v.id, "data": v.data, "periodo_inicio": v.periodo_inicio, "periodo_fim": v.periodo_fim,
                          "amostra": v.amostra, "ocorrencias": v.ocorrencias, "resultado": v.resultado, "evidencia": v.evidencia,
                          "avaliador": _nome(db, v.avaliador_id)} for v in verifs],
        "reaberturas_lista": [{"motivo": r.motivo, "data": r.data, "por": _nome(db, r.por_id)} for r in reab],
    }


def _cmd(db, ctx, id, fn):
    nc = _nc(db, ctx, id)
    fn(nc)
    db.commit()
    return _saida(db, nc)


@router.get("/nao-conformidades/{id}/tratamento")
def obter(id: int, ctx: Contexto = Depends(perm("QUA_NC", "consultar")), db: Session = Depends(get_db)):
    return _saida(db, _nc(db, ctx, id))


@router.post("/nao-conformidades/{id}/tratamento", status_code=201)
def registrar_rota(id: int, dados: RegistrarIn, ctx: Contexto = Depends(perm("QUA_NC", "alterar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda nc: registrar(db, ctx, nc, dados))


@router.post("/nao-conformidades/{id}/tratamento/conter")
def conter_rota(id: int, dados: ConterIn, ctx: Contexto = Depends(perm("QUA_NC", "alterar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda nc: conter(db, ctx, nc, _t(db, nc), dados))


@router.post("/nao-conformidades/{id}/tratamento/contencoes/{cid}/concluir")
def concluir_contencao_rota(id: int, cid: int, dados: EvidenciaIn, ctx: Contexto = Depends(perm("QUA_NC", "alterar")),
                            db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda nc: concluir_contencao(db, ctx, _t(db, nc), cid, dados.evidencia))


@router.post("/nao-conformidades/{id}/tratamento/causas", status_code=201)
def causa_rota(id: int, dados: CausaIn, ctx: Contexto = Depends(perm("QUA_NC", "analisar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda nc: registrar_causa(db, _t(db, nc), dados))


@router.post("/nao-conformidades/{id}/tratamento/causas/{cid}/avaliar")
def avaliar_causa_rota(id: int, cid: int, dados: AvaliarCausaIn, ctx: Contexto = Depends(perm("QUA_NC", "analisar")),
                       db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda nc: avaliar_causa(db, ctx, _t(db, nc), cid, dados.confirmada))


@router.post("/nao-conformidades/{id}/tratamento/investigar")
def investigar_rota(id: int, dados: VersaoIn, ctx: Contexto = Depends(perm("QUA_NC", "analisar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda nc: investigar(db, ctx, nc, _t(db, nc), dados.versao))


@router.post("/nao-conformidades/{id}/tratamento/plano")
def plano_rota(id: int, dados: PlanoIn, ctx: Contexto = Depends(perm("QUA_CAPA", "executar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda nc: aprovar_plano(db, ctx, nc, _t(db, nc), dados.capa_id, dados.versao))


@router.post("/nao-conformidades/{id}/tratamento/submeter-eficacia")
def submeter_rota(id: int, dados: VersaoIn, ctx: Contexto = Depends(perm("QUA_CAPA", "executar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda nc: submeter_eficacia(db, ctx, nc, _t(db, nc), dados.versao))


@router.post("/nao-conformidades/{id}/tratamento/liberar")
def liberar_rota(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("QUA_NC", "encerrar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda nc: liberar_bloqueio(db, ctx, nc, _t(db, nc), dados.motivo, dados.versao))


@router.post("/nao-conformidades/{id}/tratamento/reabrir")
def reabrir_rota(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("QUA_NC", "alterar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda nc: reabrir(db, ctx, nc, _t(db, nc), dados.motivo, dados.versao))


@router.post("/nao-conformidades/{id}/tratamento/reclassificar")
def reclassificar_rota(id: int, dados: ReclassificarIn, ctx: Contexto = Depends(perm("QUA_NC", "analisar")),
                       db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda nc: reclassificar(db, ctx, nc, _t(db, nc), dados.gravidade, dados.justificativa, dados.versao))


def _capa(db, ctx, id) -> Capa:
    c = db.get(Capa, id)
    if c is None or c.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "CAPA não encontrada")
    return c


@router.get("/capas/{id}/eficacia")
def eficacia(id: int, ctx: Contexto = Depends(perm("QUA_CAPA", "consultar")), db: Session = Depends(get_db)):
    c = _capa(db, ctx, id)
    tipos = {x.acao_id: x.tipo for x in db.scalars(select(TipoAcaoCapa).where(TipoAcaoCapa.acao_id.in_([a.id for a in c.acoes])))}
    return {"capa_id": c.id, "status": c.status, "eficaz": c.eficaz,
            "acoes": [{"id": a.id, "descricao": a.descricao, "tipo": tipos.get(a.id), "status": a.status, "concluida_em": a.concluida_em}
                      for a in c.acoes],
            "verificacoes": [{"data": v.data, "periodo_inicio": v.periodo_inicio, "periodo_fim": v.periodo_fim, "amostra": v.amostra,
                              "ocorrencias": v.ocorrencias, "resultado": v.resultado, "evidencia": v.evidencia,
                              "avaliador": _nome(db, v.avaliador_id)}
                             for v in db.scalars(select(VerificacaoCapa).where(VerificacaoCapa.capa_id == c.id).order_by(VerificacaoCapa.id))],
            "reaberturas": [{"motivo": r.motivo, "data": r.data, "por": _nome(db, r.por_id)}
                            for r in db.scalars(select(ReaberturaCapa).where(ReaberturaCapa.capa_id == c.id))]}


@router.post("/capas/{id}/verificacoes", status_code=201)
def verificar_rota(id: int, dados: VerificacaoIn, ctx: Contexto = Depends(perm("QUA_CAPA", "verificar")), db: Session = Depends(get_db)):
    c = _capa(db, ctx, id)
    verificar_eficacia(db, ctx, c, dados)
    db.commit()
    return eficacia(id, ctx, db)


@router.put("/capas/{id}/acoes/{acao_id}/tipo")
def tipo_acao(id: int, acao_id: int, dados: TipoAcaoIn, ctx: Contexto = Depends(perm("QUA_CAPA", "alterar")), db: Session = Depends(get_db)):
    c = _capa(db, ctx, id)
    if not any(a.id == acao_id for a in c.acoes):
        raise HTTPException(404, "Ação não pertence à CAPA")
    t = db.scalar(select(TipoAcaoCapa).where(TipoAcaoCapa.acao_id == acao_id))
    if t is None:
        db.add(TipoAcaoCapa(acao_id=acao_id, tipo=dados.tipo))
    else:
        t.tipo = dados.tipo
    db.commit()
    return eficacia(id, ctx, db)
