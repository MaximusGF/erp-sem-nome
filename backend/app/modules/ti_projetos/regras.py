"""Engenharia de Sistemas — regras de base: padrões por empresa, papéis, classificação inteligente, SLA dinâmico,
detecção de duplicidade e a fila equilibrada (proporção 1 · 2 · 1 · 3 do PDF com envelhecimento)."""
import json
import re
import unicodedata
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import relogio
from app.modules.core.models import Usuario
from app.modules.ti_projetos import models as m
from app.modules.ti_projetos.models import (ConfiguracaoTI, DemandaTI, HistoricoTI, ItemTI, ProjetoTI, RegraSLA,
                                            TipoDemanda)

SISTEMA = "TI"


def agora() -> datetime:
    return relogio.agora()


# ---- padrões por empresa ----------------------------------------------------------------------------------------

# (código, nome, ajuda, fluxo, restrito, exige gestor da área, aprovação automática, criticidade máx., gera incidente)
TIPOS_PADRAO = (
    ("NOVA_APLICACAO", "Nova aplicação", "Um sistema ou app que ainda não existe", "SCRUM", False, True, False, "BAIXA", False),
    ("NOVA_FUNCIONALIDADE", "Nova funcionalidade", "Algo novo num sistema que já existe", "SCRUM", False, False, False, "BAIXA", False),
    ("CORRECAO_BUG", "Correção de erro (bug)", "Algo que funcionava e parou, ou dá resultado errado", "KANBAN", False, False, True, "MEDIA", False),
    ("INCIDENTE", "Sistema fora do ar ou lento", "Interrupção ou degradação: ninguém consegue trabalhar", "EMERGENCIAL", False, False, True, "CRITICA", True),
    ("MELHORIA", "Melhoria", "Deixar mais rápido, mais simples ou mais completo o que já existe", "KANBAN", False, False, False, "BAIXA", False),
    ("AUTOMACAO", "Automação de processo", "Tirar um trabalho manual e repetitivo das pessoas", "SCRUM", False, False, False, "BAIXA", False),
    ("INTEGRACAO", "Integração entre sistemas", "Fazer dois sistemas conversarem", "SCRUM", False, True, False, "BAIXA", False),
    ("RELATORIO_BI", "Relatório ou indicador", "Consulta, relatório, painel ou extração de dados", "KANBAN", False, False, False, "BAIXA", False),
    ("INFRA_ACESSOS", "Infraestrutura e acessos", "Acesso a sistema, equipamento, rede, e-mail", "KANBAN", False, False, True, "MEDIA", False),
    ("PESQUISA_INOVACAO", "Pesquisa e inovação", "Estudar uma tecnologia ou ideia nova", "KANBAN", True, True, False, "BAIXA", False),
)
# SLA padrão: (criticidade, primeira resposta em horas, solução em horas; None = prazo assumido na triagem)
SLA_PADRAO = (("CRITICA", 1, 8), ("ALTA", 4, 72), ("MEDIA", 8, None), ("BAIXA", 24, None))
SLA_PADRAO_TIPO = (("INCIDENTE", "CRITICA", 1, 4), ("INCIDENTE", "ALTA", 2, 8), ("INCIDENTE", "MEDIA", 4, 24),
                   ("INCIDENTE", "BAIXA", 8, 72), ("CORRECAO_BUG", "MEDIA", 8, 120), ("CORRECAO_BUG", "BAIXA", 24, 240),
                   ("INFRA_ACESSOS", "MEDIA", 8, 24), ("INFRA_ACESSOS", "BAIXA", 24, 48))

CRUD = ("consultar", "incluir", "alterar")
# papéis da especificação (uma pessoa pode acumular vários perfis; as permissões ficam por perfil)
# Referências (04/12/2026): perfis do GLPI (Self-Service, Observer, Hotliner, Technician, Supervisor), do iTop (Portal
# user, Service Desk Agent, Support Agent, Change Approver), papéis do OpenProject/Redmine/Taiga e níveis do Znuny.
# Todo colaborador já abre demanda sem perfil (seguranca.service.ACESSO_DE_TODOS); quem aprova projeto é o gestor de TI.
PAPEIS = {
    "TI_SOLICITANTE": ("Solicitante — abre e acompanha as suas demandas (todo colaborador já tem)", {
        "TIP_DEMANDAS": ("consultar", "incluir"), "TIP_HOMOLOGACAO": ("consultar",), "TIP_CONHECIMENTO": ("consultar",),
        "TIP_PAINEL": ("consultar",)}),
    "TI_ATENDENTE": ("Atendente de 1º nível — registra, assume e encaminha, sem aprovar", {
        "TIP_DEMANDAS": ("consultar", "incluir", "ver_todas"), "TIP_TRIAGEM": ("consultar", "triar"),
        "TIP_CONHECIMENTO": ("consultar", "incluir", "alterar"), "TIP_HOMOLOGACAO": ("consultar",),
        "TIP_PAINEL": ("consultar",)}),
    "TI_OBSERVADOR": ("Observador — diretoria ou auditoria, só consulta (inclusive indicadores)", {
        "TIP_DEMANDAS": ("consultar", "ver_todas"), "TIP_TRIAGEM": ("consultar",), "TIP_APROVACAO": ("consultar",),
        "TIP_PORTFOLIO": ("consultar",), "TIP_BACKLOG": ("consultar",), "TIP_SPRINTS": ("consultar",),
        "TIP_QUALIDADE": ("consultar",), "TIP_HOMOLOGACAO": ("consultar",), "TIP_RELEASES": ("consultar",),
        "TIP_CONHECIMENTO": ("consultar",), "TIP_PAINEL": ("consultar", "gerencial"), "TIP_CONFIG": ("consultar",)}),
    "TI_GESTOR_AREA": ("Gestor solicitante — acompanha e aprova as do departamento", {
        "TIP_DEMANDAS": ("consultar", "incluir", "abrir_restrito", "gerir_area"), "TIP_HOMOLOGACAO": ("consultar",),
        "TIP_CONHECIMENTO": ("consultar",), "TIP_PAINEL": ("consultar",)}),
    "TI_ANALISTA": ("Analista de sistemas — analisa, especifica e faz a triagem", {
        "TIP_DEMANDAS": ("consultar", "incluir", "abrir_restrito", "ver_todas"), "TIP_TRIAGEM": ("consultar", "triar"),
        "TIP_PORTFOLIO": ("consultar",), "TIP_BACKLOG": CRUD, "TIP_QUALIDADE": CRUD, "TIP_CONHECIMENTO": CRUD + ("publicar",),
        "TIP_PAINEL": ("consultar",), "TIP_SPRINTS": ("consultar",)}),
    "TI_PO": ("Product Owner — ordena o backlog pelo valor", {
        "TIP_DEMANDAS": ("consultar", "incluir", "ver_todas"), "TIP_TRIAGEM": ("consultar", "triar", "priorizar"),
        "TIP_PORTFOLIO": CRUD, "TIP_BACKLOG": CRUD, "TIP_SPRINTS": CRUD, "TIP_HOMOLOGACAO": ("consultar", "aceitar"),
        "TIP_QUALIDADE": ("consultar", "incluir", "alterar"), "TIP_CONHECIMENTO": ("consultar",),
        "TIP_PAINEL": ("consultar", "gerencial")}),
    "TI_SCRUM_MAST": ("Scrum Master — facilita o processo e remove impedimentos", {
        "TIP_DEMANDAS": ("consultar", "ver_todas"), "TIP_PORTFOLIO": ("consultar",), "TIP_BACKLOG": ("consultar", "alterar"),
        "TIP_SPRINTS": CRUD, "TIP_PAINEL": ("consultar", "gerencial"), "TIP_CONHECIMENTO": ("consultar",)}),
    "TI_DEV": ("Desenvolvedor — executa as tarefas técnicas", {
        "TIP_DEMANDAS": ("consultar", "incluir", "ver_todas"), "TIP_PORTFOLIO": ("consultar",), "TIP_BACKLOG": CRUD,
        "TIP_SPRINTS": ("consultar",), "TIP_QUALIDADE": ("consultar", "incluir", "revisar_codigo", "executar_testes"),
        "TIP_CONHECIMENTO": CRUD, "TIP_PAINEL": ("consultar",)}),
    "TI_QA": ("QA / testes — valida a qualidade e os critérios de aceite", {
        "TIP_DEMANDAS": ("consultar", "ver_todas"), "TIP_PORTFOLIO": ("consultar",), "TIP_BACKLOG": ("consultar", "alterar"),
        "TIP_SPRINTS": ("consultar",), "TIP_QUALIDADE": CRUD + ("revisar_codigo", "executar_testes"),
        "TIP_HOMOLOGACAO": ("consultar", "aceitar"), "TIP_CONHECIMENTO": CRUD, "TIP_PAINEL": ("consultar",)}),
    "TI_TECH_LEAD": ("Tech Lead / arquiteto — padrões e decisões técnicas", {
        "TIP_DEMANDAS": ("consultar", "incluir", "ver_todas"), "TIP_TRIAGEM": ("consultar", "triar"),
        "TIP_PORTFOLIO": ("consultar", "alterar"), "TIP_BACKLOG": CRUD + ("publicar",), "TIP_SPRINTS": CRUD,
        "TIP_QUALIDADE": CRUD + ("revisar_codigo", "executar_testes"), "TIP_RELEASES": ("consultar", "incluir", "publicar"),
        "TIP_CONHECIMENTO": CRUD + ("publicar",), "TIP_PAINEL": ("consultar", "gerencial")}),
    "TI_GESTOR": ("Gestor de TI — aprova os projetos; portfólio, capacidade e indicadores", {
        "TIP_DEMANDAS": ("consultar", "incluir", "abrir_restrito", "ver_todas"),
        "TIP_TRIAGEM": ("consultar", "triar", "priorizar"), "TIP_APROVACAO": ("consultar", "aprovar"),
        "TIP_PORTFOLIO": CRUD + ("encerrar", "aprovar_mudanca"), "TIP_BACKLOG": CRUD + ("publicar",), "TIP_SPRINTS": CRUD,
        "TIP_QUALIDADE": CRUD + ("revisar_codigo", "executar_testes"), "TIP_HOMOLOGACAO": ("consultar", "aceitar"),
        "TIP_RELEASES": ("consultar", "incluir", "publicar"), "TIP_CONHECIMENTO": CRUD + ("publicar",), "TIP_PAINEL": ("consultar", "gerencial"),
        "TIP_CONFIG": ("consultar",)}),
    "TI_APROVADOR": ("Aprovador de projetos — aprova junto com o gestor de TI, sem os demais poderes", {
        "TIP_DEMANDAS": ("consultar", "ver_todas"), "TIP_TRIAGEM": ("consultar",), "TIP_APROVACAO": ("consultar", "aprovar"),
        "TIP_PORTFOLIO": ("consultar",), "TIP_BACKLOG": ("consultar",), "TIP_PAINEL": ("consultar", "gerencial")}),
    "TI_ADMIN": ("Administrador — configurações, permissões e governança", {}),  # preenchido abaixo: tudo
}


def _permissoes_admin() -> dict:
    from app.modules.seguranca.recursos import RECURSOS
    return {r: v[2] for r, v in RECURSOS.items() if r.startswith("TIP_")}


def garantir_padroes(db: Session) -> None:
    """Idempotente (a cada subida e ao criar empresa): perfis dos papéis, tipos de demanda, SLA e configuração."""
    from app.modules.core.models import Coligada
    from app.modules.seguranca.models import Perfil, PerfilPermissao
    for codigo, (nome, perms) in PAPEIS.items():
        perms = _permissoes_admin() if codigo == "TI_ADMIN" else perms
        perfil = db.scalar(select(Perfil).where(Perfil.sistema == SISTEMA, Perfil.codigo == codigo))
        if perfil is None:
            db.add(Perfil(sistema=SISTEMA, codigo=codigo, nome=nome[:80], permissoes=[
                PerfilPermissao(recurso=r, acoes=",".join(a)) for r, a in perms.items()]))
            continue
        atuais = {pp.recurso for pp in perfil.permissoes}  # recursos novos entram; nada é removido
        for r, a in perms.items():
            if r not in atuais:
                perfil.permissoes.append(PerfilPermissao(recurso=r, acoes=",".join(a)))
    for col in db.scalars(select(Coligada.id)):
        garantir_empresa(db, col)
    db.flush()


def garantir_empresa(db: Session, coligada_id: int) -> ConfiguracaoTI:
    c = db.scalar(select(ConfiguracaoTI).where(ConfiguracaoTI.coligada_id == coligada_id))
    if c is None:
        c = ConfiguracaoTI(coligada_id=coligada_id)
        db.add(c)
        existentes = set()
    else:
        existentes = set(db.scalars(select(TipoDemanda.codigo).where(TipoDemanda.coligada_id == coligada_id)))
    for ordem, (cod, nome, ajuda, fluxo, restrito, gestor, auto, crit, inc) in enumerate(TIPOS_PADRAO, start=1):
        if cod not in existentes:
            db.add(TipoDemanda(coligada_id=coligada_id, codigo=cod, nome=nome, ajuda=ajuda, fluxo=fluxo, restrito=restrito,
                               exige_gestor_area=gestor, aprovacao_automatica=auto, criticidade_max_automatica=crit,
                               gera_incidente=inc, ordem=ordem))
    if not db.scalar(select(func.count(RegraSLA.id)).where(RegraSLA.coligada_id == coligada_id)):
        for crit, pr, sol in SLA_PADRAO:
            db.add(RegraSLA(coligada_id=coligada_id, criticidade=crit, primeira_resposta_horas=pr, solucao_horas=sol))
        for tipo, crit, pr, sol in SLA_PADRAO_TIPO:
            db.add(RegraSLA(coligada_id=coligada_id, tipo_codigo=tipo, criticidade=crit, primeira_resposta_horas=pr,
                            solucao_horas=sol))
    db.flush()
    return c


def configuracao(db: Session, coligada_id: int) -> ConfiguracaoTI:
    return garantir_empresa(db, coligada_id)


def tipo(db: Session, coligada_id: int, codigo: str) -> TipoDemanda:
    garantir_empresa(db, coligada_id)
    t = db.scalar(select(TipoDemanda).where(TipoDemanda.coligada_id == coligada_id, TipoDemanda.codigo == codigo))
    if t is None or not t.ativo:
        from app.common import RegraNegocio
        raise RegraNegocio("Tipo de demanda inválido")
    return t


def wip_e_rotulos(db: Session, prj: ProjetoTI) -> dict:
    """Colunas do quadro do projeto: rótulo e limite de WIP (o do projeto vence o padrão da empresa)."""
    cfg = configuracao(db, prj.coligada_id)
    wip = json.loads(cfg.wip_padrao or "{}")
    kanban = prj.metodo == "KANBAN" or prj.categoria == "SUSTENTACAO"
    rot = ROTULOS_KANBAN if kanban else ROTULOS_SCRUM
    saida = {c: {"rotulo": rot[c], "wip": wip.get(c)} for c in m.COLUNAS}
    for c, v in (json.loads(prj.colunas) if prj.colunas else {}).items():
        if c in saida:
            saida[c].update({k: v[k] for k in ("rotulo", "wip") if k in v})
    if not prj.exige_revisao_codigo:
        saida[m.EM_REVISAO]["oculta"] = True
    if not prj.exige_testes:
        saida[m.EM_TESTES]["oculta"] = True
    return saida


ROTULOS_SCRUM = {m.BACKLOG: "Product Backlog", m.PRONTO_FAZER: "Sprint Backlog", m.EM_DESENVOLVIMENTO: "Em desenvolvimento",
                 m.EM_REVISAO: "Revisão de código", m.EM_TESTES: "Testes", m.ITEM_HOMOLOGACAO: "Homologação",
                 m.PRONTO_PUBLICAR: "Incremento pronto", m.ITEM_PUBLICADO: "Publicado"}
ROTULOS_KANBAN = {m.BACKLOG: "Aguardando", m.PRONTO_FAZER: "Priorizado / a fazer", m.EM_DESENVOLVIMENTO: "Em andamento",
                  m.EM_REVISAO: "Em revisão", m.EM_TESTES: "Em testes", m.ITEM_HOMOLOGACAO: "Em validação",
                  m.PRONTO_PUBLICAR: "Pronto para publicar", m.ITEM_PUBLICADO: "Concluído"}


# ---- classificação inteligente -------------------------------------------------------------------------------------

PESO_CRIT = {"CRITICA": 40, "ALTA": 28, "MEDIA": 16, "BAIXA": 6}
PESO_URG = {"IMEDIATA": 30, "ALTA": 20, "PLANEJADA": 10, "BAIXA": 3}
NIVEL_ORDEM = {"EXTRA_ALTO": 0, "ALTO": 1, "MEDIO": 2, "BAIXO": 3}


def sugerir_prioridade(d: DemandaTI, dependentes: int = 0) -> tuple[str, float, list[str]]:
    """Prioridade recomendada com a memória do cálculo (auditável): criticidade, urgência, impacto no negócio,
    pessoas afetadas, risco, prazo e quantos itens dependem disto."""
    motivos, pts = [], 0.0
    c = PESO_CRIT.get(d.criticidade, 16)
    pts += c
    motivos.append(f"criticidade {d.criticidade.lower()} (+{c})")
    u = PESO_URG.get(d.urgencia, 10)
    pts += u
    motivos.append(f"urgência {d.urgencia.lower()} (+{u})")
    imp = (d.impacto_negocio or 3) * 3
    pts += imp
    motivos.append(f"impacto no negócio {d.impacto_negocio}/5 (+{imp})")
    pessoas = d.pessoas_afetadas or 1
    pp = 10 if pessoas >= 50 else 7 if pessoas >= 20 else 4 if pessoas >= 5 else 0
    if pp:
        pts += pp
        motivos.append(f"{pessoas} pessoas afetadas (+{pp})")
    rk = max(0, (d.risco or 2) - 2) * 3
    if rk:
        pts += rk
        motivos.append(f"risco {d.risco}/5 (+{rk})")
    if d.prazo_desejado:
        dias = (d.prazo_desejado - agora().date()).days
        pz = 8 if dias <= 7 else 4 if dias <= 30 else 0
        if pz:
            pts += pz
            motivos.append(f"prazo desejado em {max(dias, 0)} dia(s) (+{pz})")
    if dependentes:
        dp = min(dependentes * 3, 9)
        pts += dp
        motivos.append(f"{dependentes} item(ns) dependem disto (+{dp})")
    if d.criticidade == "CRITICA" and d.urgencia == "IMEDIATA":
        nivel = "EXTRA_ALTO"
        motivos.append("crítica e imediata: extra alto direto")
    else:
        nivel = "EXTRA_ALTO" if pts >= 85 else "ALTO" if pts >= 60 else "MEDIO" if pts >= 38 else "BAIXO"
    return nivel, round(pts, 1), motivos


# ---- SLA dinâmico ----------------------------------------------------------------------------------------------------

def regra_sla(db: Session, coligada_id: int, tipo_codigo: str, criticidade: str) -> RegraSLA | None:
    garantir_empresa(db, coligada_id)
    especifica = db.scalar(select(RegraSLA).where(RegraSLA.coligada_id == coligada_id, RegraSLA.tipo_codigo == tipo_codigo,
                                                  RegraSLA.criticidade == criticidade))
    return especifica or db.scalar(select(RegraSLA).where(RegraSLA.coligada_id == coligada_id,
                                                          RegraSLA.tipo_codigo.is_(None), RegraSLA.criticidade == criticidade))


def aplicar_sla(db: Session, d: DemandaTI, base: datetime | None = None) -> None:
    """Prazos a partir da abertura (primeira resposta) e da classificação (solução), somando as horas pausadas."""
    r = regra_sla(db, d.coligada_id, d.tipo_codigo, d.criticidade)
    if r is None:
        return
    inicio = d.criado_em or agora()
    extra = timedelta(hours=d.horas_pausadas or 0)
    if d.primeira_resposta_em is None:
        d.prazo_primeira_resposta = inicio + timedelta(hours=r.primeira_resposta_horas) + extra
    if r.solucao_horas:
        d.prazo_solucao = (base or inicio) + timedelta(hours=r.solucao_horas) + extra
    elif d.prazo_compromisso:
        d.prazo_solucao = datetime.combine(d.prazo_compromisso, datetime.max.time().replace(microsecond=0))
    else:
        d.prazo_solucao = None


def pausar(d: DemandaTI) -> None:
    if d.pausado_em is None:
        d.pausado_em = agora()


def retomar(db: Session, d: DemandaTI) -> None:
    if d.pausado_em is not None:
        horas = (agora() - d.pausado_em).total_seconds() / 3600
        d.horas_pausadas = (d.horas_pausadas or 0) + horas
        d.pausado_em = None
        if d.prazo_solucao and d.status not in m.D_FECHADAS:
            d.prazo_solucao += timedelta(hours=horas)
        if d.prazo_primeira_resposta and d.primeira_resposta_em is None:
            d.prazo_primeira_resposta += timedelta(hours=horas)


def responder(d: DemandaTI) -> None:
    """Primeira resposta do setor (assumir a triagem, pedir informação ou decidir)."""
    if d.primeira_resposta_em is None:
        d.primeira_resposta_em = agora()


def situacao_sla(d: DemandaTI) -> dict:
    agora_ = agora()

    def estado(prazo, cumprido_em):
        if prazo is None:
            return None
        if cumprido_em is not None:
            return "CUMPRIDO" if cumprido_em <= prazo else "VIOLADO"
        if d.pausado_em is not None:
            return "PAUSADO"
        if agora_ > prazo:
            return "VENCIDO"
        return "EM_RISCO" if (prazo - agora_) <= timedelta(hours=max(1, _janela(d))) else "NO_PRAZO"

    fim = d.implantada_em or d.concluida_em
    return {"primeira_resposta": estado(d.prazo_primeira_resposta, d.primeira_resposta_em),
            "solucao": estado(d.prazo_solucao, fim) if d.status not in (m.D_REJEITADA, m.D_DUPLICADA, m.D_CANCELADA,
                                                                         m.D_TRANSFORMADA) else None}


def _janela(d: DemandaTI) -> float:
    """Em risco quando falta 25% do prazo de solução (mínimo 1 hora)."""
    if d.prazo_solucao and d.criado_em:
        return (d.prazo_solucao - d.criado_em).total_seconds() / 3600 * 0.25
    return 1


# ---- detecção de duplicidade ----------------------------------------------------------------------------------------

PARADAS = set("a o e de da do das dos em no na nos nas um uma para por com sem que se ao aos as os ou mais muito "
              "nao sim ser ter esta este isso essa esse como quando onde qual quais pelo pela sistema tela".split())


def _normalizar(texto: str) -> str:
    t = unicodedata.normalize("NFD", (texto or "").lower())
    return "".join(ch for ch in t if unicodedata.category(ch) != "Mn")


def _tokens(texto: str) -> set[str]:
    return {p for p in re.findall(r"[a-z0-9]{3,}", _normalizar(texto)) if p not in PARADAS}


def similaridade(a_titulo: str, a_texto: str, b_titulo: str, b_texto: str) -> float:
    ta, tb = _tokens(f"{a_titulo} {a_texto}"), _tokens(f"{b_titulo} {b_texto}")
    jacc = len(ta & tb) / len(ta | tb) if ta and tb else 0
    tit = SequenceMatcher(None, _normalizar(a_titulo), _normalizar(b_titulo)).ratio()
    return round(0.55 * jacc + 0.45 * tit, 3)


def similares(db: Session, coligada_id: int, titulo: str, descricao: str = "", excluir_id: int | None = None,
              limite: int = 5, minimo: float = 0.32) -> list[dict]:
    """Demandas parecidas (abertas ou fechadas há até 120 dias) para sugerir vínculo em vez de duplicar."""
    corte = agora() - timedelta(days=120)
    st = select(DemandaTI).where(DemandaTI.coligada_id == coligada_id)
    candidatos = [d for d in db.scalars(st.order_by(DemandaTI.id.desc()).limit(800))
                  if d.id != excluir_id and (d.status not in m.D_FECHADAS or (d.atualizado_em or d.criado_em) >= corte)
                  and d.status not in (m.D_DUPLICADA, m.D_CANCELADA)]
    pont = sorted(((similaridade(titulo, descricao, d.titulo, d.descricao), d) for d in candidatos),
                  key=lambda x: -x[0])
    return [{"id": d.id, "numero": d.numero, "titulo": d.titulo, "status": d.status, "similaridade": s}
            for s, d in pont[:limite] if s >= minimo]


def artigos_relacionados(db: Session, coligada_id: int, texto: str, so_publicos: bool, limite: int = 5) -> list[dict]:
    from app.modules.ti_projetos.models import ArtigoConhecimento
    st = select(ArtigoConhecimento).where(ArtigoConhecimento.coligada_id == coligada_id,
                                          ArtigoConhecimento.status == "PUBLICADO")
    if so_publicos:
        st = st.where(ArtigoConhecimento.publico.is_(True))
    tk = _tokens(texto)
    if not tk:
        return []
    saida = []
    for a in db.scalars(st):
        ta = _tokens(f"{a.titulo} {a.sintomas or ''} {a.tags or ''}")
        s = len(tk & ta) / len(tk) if ta else 0
        if s >= 0.25:
            saida.append((s, a))
    return [{"id": a.id, "codigo": a.codigo, "titulo": a.titulo, "relevancia": round(s, 2)}
            for s, a in sorted(saida, key=lambda x: -x[0])[:limite]]


# ---- fila equilibrada -----------------------------------------------------------------------------------------------

def nivel_efetivo(nivel: str, desde: datetime | None, envelhecimento_dias: int) -> tuple[str, int]:
    """Envelhecimento: a cada N dias esperando, a demanda sobe um nível (até extra alto)."""
    if not desde or envelhecimento_dias <= 0:
        return nivel, 0
    subir = max(0, (agora() - desde).days // envelhecimento_dias)
    novo = max(0, NIVEL_ORDEM.get(nivel, 2) - subir)
    return PRIORIDADES_ORD[novo], NIVEL_ORDEM.get(nivel, 2) - novo


PRIORIDADES_ORD = ("EXTRA_ALTO", "ALTO", "MEDIO", "BAIXO")


def ciclo(cfg: ConfiguracaoTI) -> list[str]:
    """A sequência da proporção (padrão 1 · 2 · 1 · 3), intercalada para nenhum nível esperar o ciclo inteiro."""
    cotas = {"EXTRA_ALTO": cfg.proporcao_extra_alto, "ALTO": cfg.proporcao_alto, "MEDIO": cfg.proporcao_medio,
             "BAIXO": cfg.proporcao_baixo}
    seq = []
    restantes = dict(cotas)
    while any(restantes.values()):
        for n in PRIORIDADES_ORD:
            if restantes[n] > 0:
                seq.append(n)
                restantes[n] -= 1
    return seq or list(PRIORIDADES_ORD)


def fila_equilibrada(db: Session, coligada_id: int, itens: list[ItemTI]) -> list[dict]:
    """Ordena os itens esperando (backlog) pela política de capacidade: emergenciais primeiro, depois o ciclo da
    proporção sobre o nível efetivo (com envelhecimento); dentro do nível, maior pontuação e mais antigo."""
    cfg = configuracao(db, coligada_id)
    filas: dict[str, list] = {n: [] for n in PRIORIDADES_ORD}
    emergenciais = []
    for i in itens:
        if i.emergencial:
            emergenciais.append((i, i.prioridade, 0))
            continue
        nivel, subiu = nivel_efetivo(i.prioridade or "MEDIO", i.criado_em, cfg.envelhecimento_dias)
        filas[nivel].append((i, nivel, subiu))
    for n in filas:
        filas[n].sort(key=lambda x: (-(x[0].prioridade_score or 0), x[0].criado_em or agora(), x[0].id))
    ordem = [(x, "emergencial") for x in sorted(emergenciais, key=lambda x: x[0].id)]
    seq = ciclo(cfg)
    k = 0
    while any(filas.values()):
        n = seq[k % len(seq)]
        k += 1
        if filas[n]:
            ordem.append((filas[n].pop(0), "proporcao"))
    saida = []
    for pos, ((i, nivel, subiu), motivo) in enumerate(ordem, start=1):
        txt = "Emergencial: fura a fila" if motivo == "emergencial" else f"Nível {nivel.replace('_', ' ').lower()}"
        if subiu:
            txt += f" (subiu {subiu} nível(is) por esperar {(agora() - i.criado_em).days} dias)"
        saida.append({"posicao": pos, "item_id": i.id, "nivel_original": i.prioridade, "nivel_efetivo": nivel,
                      "motivo": txt})
    return saida


# ---- pessoas ------------------------------------------------------------------------------------------------------

def departamento_do_usuario(db: Session, usuario_id: int) -> int | None:
    from app.modules.folha.models import Funcionario, IdentidadeFuncionario
    return db.scalar(select(Funcionario.departamento_id).join(
        IdentidadeFuncionario, IdentidadeFuncionario.funcionario_id == Funcionario.id).where(
        IdentidadeFuncionario.usuario_id == usuario_id, IdentidadeFuncionario.status == "VINCULADA"))


def departamentos_geridos(db: Session, usuario_id: int) -> set[int]:
    """O departamento do gestor e os que estão abaixo dele no organograma."""
    from app.modules.folha.models import Departamento
    raiz = departamento_do_usuario(db, usuario_id)
    if not raiz:
        return set()
    todos = {d.id: d.pai_id for d in db.scalars(select(Departamento))}
    saida, mudou = {raiz}, True
    while mudou:
        mudou = False
        for d, pai in todos.items():
            if pai in saida and d not in saida:
                saida.add(d)
                mudou = True
    return saida


def usuarios_com(db: Session, coligada_id: int, recurso: str, acao: str) -> list[Usuario]:
    from app.modules.seguranca.service import permissoes
    saida = []
    for u in db.scalars(select(Usuario).where(Usuario.ativo.is_(True), Usuario.admin.is_(False))):
        perms, _ = permissoes(db, u, coligada_id)
        if acao in perms.get(recurso, set()):
            saida.append(u)
    return saida


def pode_aprovar(ctx) -> bool:
    """Quem aprova projeto: o gestor de TI (TIP_APROVACAO aprovar) ou o administrador."""
    return ctx.usuario.admin or ctx.pode("TIP_APROVACAO", "aprovar")


def aprovadores(db: Session, coligada_id: int) -> list[int]:
    """A quem avisar quando há projeto para aprovar; sem gestor de TI cadastrado, os administradores."""
    ids = [u.id for u in usuarios_com(db, coligada_id, "TIP_APROVACAO", "aprovar")]
    return ids or list(db.scalars(select(Usuario.id).where(Usuario.ativo.is_(True), Usuario.admin.is_(True))))


def historico(db: Session, coligada_id: int, entidade: str, entidade_id: int, de: str | None, para: str,
              usuario_id: int, comentario: str | None = None) -> None:
    db.add(HistoricoTI(coligada_id=coligada_id, entidade=entidade, entidade_id=entidade_id, de=de, para=para,
                       usuario_id=usuario_id, em=agora(), comentario=comentario))


def avisar(db: Session, usuario_id: int | None, titulo: str, mensagem: str, link: str, origem_tipo: str,
           origem_id: int, chave: str | None = None, severidade: str = "INFO") -> None:
    if not usuario_id:
        return
    from app.modules.workflow.notificacoes import notificar
    notificar(db, usuario_id, "TI_PROJETOS", titulo[:150], mensagem[:500], link=link, chave=chave,
              severidade=severidade, origem_tipo=origem_tipo, origem_id=origem_id)


def nao_encontrado(oque: str = "Registro") -> HTTPException:
    return HTTPException(404, f"{oque} não encontrado")


def data_hoje() -> date:
    return agora().date()
