"""Portal de demandas, central de triagem e pós-implantação (Engenharia de Sistemas)."""
import json
from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.service import proximo_numero_coligada
from app.modules.ti_projetos import models as m
from app.modules.ti_projetos import regras as r
from app.modules.ti_projetos.models import (ComentarioTI, DemandaTI, ItemTI, ObservadorDemanda, ProjetoTI, TipoDemanda)

ORDEM_CRIT = {"BAIXA": 0, "MEDIA": 1, "ALTA": 2, "CRITICA": 3}
ANTES_DA_EXECUCAO = (m.D_ABERTA, m.D_AGUARDANDO_GESTOR, m.D_AGUARDANDO_TRIAGEM, m.D_EM_TRIAGEM, m.D_AGUARDANDO_INFO,
                     m.D_DEVOLVIDA, m.D_EM_ESTUDO, m.D_EM_BACKLOG, m.D_AGUARDANDO_APROVACAO)
TRIAVEIS = (m.D_AGUARDANDO_TRIAGEM, m.D_EM_TRIAGEM, m.D_EM_ESTUDO, m.D_AGUARDANDO_APROVACAO)
APROVACOES = ("APROVADA_PLANEJAMENTO", "APROVADA_ESTUDO", "VINCULADA")


# ---- acesso -----------------------------------------------------------------------------------------------------

def ve_tudo(ctx) -> bool:
    return ctx.usuario.admin or ctx.pode("TIP_DEMANDAS", "ver_todas") or ctx.pode("TIP_TRIAGEM", "triar")


def pode_ver(db: Session, ctx, d: DemandaTI) -> bool:
    if ve_tudo(ctx) or d.solicitante_id == ctx.usuario.id:
        return True
    if db.scalar(select(ObservadorDemanda.id).where(ObservadorDemanda.demanda_id == d.id,
                                                    ObservadorDemanda.usuario_id == ctx.usuario.id)):
        return True
    return bool(ctx.pode("TIP_DEMANDAS", "gerir_area") and d.departamento_id
                and d.departamento_id in r.departamentos_geridos(db, ctx.usuario.id))


def obter(db: Session, ctx, id: int, ver: bool = True) -> DemandaTI:
    d = db.get(DemandaTI, id)
    if d is None or d.coligada_id != ctx.coligada.id or (ver and not pode_ver(db, ctx, d)):
        raise r.nao_encontrado("Demanda")
    return d


def _mudar(db: Session, ctx, d: DemandaTI, para: str, comentario: str | None = None) -> None:
    r.historico(db, d.coligada_id, "DEMANDA", d.id, d.status, para, ctx.usuario.id, comentario)
    d.status = para


def _avisar_interessados(db: Session, d: DemandaTI, titulo: str, mensagem: str, exceto: int | None = None) -> None:
    ids = {d.solicitante_id} | set(db.scalars(select(ObservadorDemanda.usuario_id).where(
        ObservadorDemanda.demanda_id == d.id)))
    for uid in ids - {exceto}:
        r.avisar(db, uid, f"{d.numero}: {titulo}", mensagem, f"/ti/demandas/{d.id}", "TI_DEMANDA", d.id)


def _avisar_triadores(db: Session, d: DemandaTI, titulo: str, mensagem: str) -> None:
    for u in r.usuarios_com(db, d.coligada_id, "TIP_TRIAGEM", "triar"):
        r.avisar(db, u.id, f"{d.numero}: {titulo}", mensagem, "/ti/triagem", "TI_DEMANDA", d.id,
                 chave=f"ti-triagem-{d.id}-{d.status}")


def observar(db: Session, d: DemandaTI, usuario_id: int) -> None:
    if not db.scalar(select(ObservadorDemanda.id).where(ObservadorDemanda.demanda_id == d.id,
                                                        ObservadorDemanda.usuario_id == usuario_id)):
        db.add(ObservadorDemanda(demanda_id=d.id, usuario_id=usuario_id))


def comentar(db: Session, ctx, entidade: str, entidade_id: int, texto: str, interno: bool = False) -> ComentarioTI:
    texto = (texto or "").strip()
    if len(texto) < 2:
        raise RegraNegocio("Escreva o comentário")
    if interno and not ve_tudo(ctx):
        raise HTTPException(403, "Comentário interno é só do setor")
    c = ComentarioTI(coligada_id=ctx.coligada.id, entidade=entidade, entidade_id=entidade_id, usuario_id=ctx.usuario.id,
                     texto=texto, interno=interno, em=r.agora())
    db.add(c)
    return c


# ---- abertura ---------------------------------------------------------------------------------------------------

def projeto_sustentacao(db: Session, coligada_id: int, usuario_id: int) -> ProjetoTI:
    """Quadro Kanban de fluxo contínuo da empresa (correções, incidentes, melhorias pequenas)."""
    p = db.scalar(select(ProjetoTI).where(ProjetoTI.coligada_id == coligada_id, ProjetoTI.categoria == "SUSTENTACAO",
                                          ProjetoTI.status.not_in((m.ENCERRADO, m.CANCELADO))))
    if p:
        return p
    ano = r.data_hoje().year
    n = proximo_numero_coligada(db, coligada_id, f"TI_PROJETO_{ano}")
    p = ProjetoTI(coligada_id=coligada_id, codigo=f"PTI-{ano}-{n:03d}", nome="Sustentação e fluxo contínuo",
                  objetivo="Correções, incidentes, acessos, relatórios e melhorias pequenas em fluxo contínuo (Kanban).",
                  categoria="SUSTENTACAO", metodo="KANBAN", status=m.EM_ANDAMENTO, responsavel_id=usuario_id,
                  inicio=r.data_hoje())
    db.add(p)
    db.flush()
    r.historico(db, coligada_id, "PROJETO", p.id, None, m.EM_ANDAMENTO, usuario_id, "Criado para o fluxo contínuo")
    return p


TIPO_ITEM_POR_DEMANDA = {"CORRECAO_BUG": "BUG", "INCIDENTE": "INCIDENTE", "PESQUISA_INOVACAO": "ESTUDO",
                         "INFRA_ACESSOS": "TAREFA", "RELATORIO_BI": "TAREFA"}


def _item_da_demanda(db: Session, ctx, d: DemandaTI, prj: ProjetoTI, tipo_item: str | None = None) -> ItemTI:
    if prj.status in (m.ENCERRADO, m.CANCELADO):
        raise RegraNegocio("Projeto encerrado não recebe itens")
    t = r.tipo(db, d.coligada_id, d.tipo_codigo)
    i = ItemTI(projeto_id=prj.id, demanda_id=d.id, tipo=tipo_item or TIPO_ITEM_POR_DEMANDA.get(d.tipo_codigo, "HISTORIA"),
               titulo=d.titulo, descricao=d.descricao, criterios_aceite=d.resultado_esperado,
               prioridade=d.prioridade or "MEDIO", prioridade_score=d.prioridade_score or 0,
               emergencial=t.fluxo == "EMERGENCIAL", status=m.BACKLOG)
    db.add(i)
    db.flush()
    r.historico(db, d.coligada_id, "ITEM", i.id, None, m.BACKLOG, ctx.usuario.id, f"Veio da demanda {d.numero}")
    d.projeto_id = prj.id
    return i


def criar(db: Session, ctx, dados: dict) -> DemandaTI:
    t = r.tipo(db, ctx.coligada.id, dados["tipo_codigo"])
    if t.restrito and not (ctx.pode("TIP_DEMANDAS", "abrir_restrito") or ctx.usuario.admin):
        raise HTTPException(403, f"“{t.nome}” é restrito: peça ao seu gestor")
    if dados.get("produto_id"):
        from app.modules.ti_projetos.models import ProdutoTI
        p = db.get(ProdutoTI, dados["produto_id"])
        if p is None or p.coligada_id != ctx.coligada.id:
            raise RegraNegocio("Sistema não encontrado")
    ano = r.data_hoje().year
    n = proximo_numero_coligada(db, ctx.coligada.id, f"TI_DEMANDA_{ano}")
    depto = dados.pop("departamento_id", None) or r.departamento_do_usuario(db, ctx.usuario.id)
    d = DemandaTI(coligada_id=ctx.coligada.id, numero=f"DEM-{ano}-{n:04d}", solicitante_id=ctx.usuario.id,
                  departamento_id=depto, status=m.D_ABERTA, criado_em=r.agora(), **dados)
    db.add(d)
    db.flush()
    observar(db, d, ctx.usuario.id)
    r.historico(db, d.coligada_id, "DEMANDA", d.id, None, m.D_ABERTA, ctx.usuario.id)
    nivel, score, motivos = r.sugerir_prioridade(d)
    d.prioridade_sugerida, d.prioridade_score = nivel, score
    r.aplicar_sla(db, d)

    if t.exige_gestor_area and _gestores(db, d):
        _mudar(db, ctx, d, m.D_AGUARDANDO_GESTOR, "O tipo pede aprovação do gestor da área")
        for uid in _gestores(db, d):
            r.avisar(db, uid, f"{d.numero}: aprovar demanda da área", f"{d.titulo} — aguarda a sua aprovação antes "
                     "de ir ao setor de sistemas.", f"/ti/demandas/{d.id}", "TI_DEMANDA", d.id)
    elif t.aprovacao_automatica and ORDEM_CRIT[d.criticidade] <= ORDEM_CRIT[t.criticidade_max_automatica]:
        _aprovar_automatico(db, ctx, d, t, nivel, motivos)
    else:
        _mudar(db, ctx, d, m.D_AGUARDANDO_TRIAGEM)
        _avisar_triadores(db, d, "nova demanda para triagem", f"{t.nome}: {d.titulo}")
    return d


def _gestores(db: Session, d: DemandaTI) -> list[int]:
    if not d.departamento_id:
        return []
    return [u.id for u in r.usuarios_com(db, d.coligada_id, "TIP_DEMANDAS", "gerir_area")
            if d.departamento_id in r.departamentos_geridos(db, u.id) and u.id != d.solicitante_id]


def _aprovar_automatico(db: Session, ctx, d: DemandaTI, t: TipoDemanda, nivel: str, motivos: list[str]) -> None:
    """Regra do tipo: entra direto no fluxo contínuo com a prioridade sugerida (a triagem pode reclassificar)."""
    d.prioridade = nivel
    d.justificativa_prioridade = "Classificação automática: " + "; ".join(motivos)
    d.decisao, d.aprovada_automaticamente = "APROVADA_PLANEJAMENTO", True
    d.parecer = f"Aprovada automaticamente pela regra do tipo “{t.nome}”"
    r.responder(d)
    if t.gera_incidente:
        d.incidente_id = _registrar_incidente(db, ctx, d)
    _item_da_demanda(db, ctx, d, projeto_sustentacao(db, d.coligada_id, ctx.usuario.id))
    _mudar(db, ctx, d, m.D_EM_BACKLOG, d.parecer)
    _avisar_triadores(db, d, "entrou direto no fluxo contínuo" if not t.gera_incidente else "INCIDENTE aberto",
                      f"{t.nome}: {d.titulo} (prioridade {nivel.replace('_', ' ').lower()})")


IMPACTO_ADM = {"CRITICA": 1, "ALTA": 1, "MEDIA": 2, "BAIXA": 3}
URGENCIA_ADM = {"IMEDIATA": 1, "ALTA": 1, "PLANEJADA": 2, "BAIXA": 3}


def _registrar_incidente(db: Session, ctx, d: DemandaTI) -> int:
    """O incidente fica também no ITSM da administração (matriz impacto × urgência e SLA de lá)."""
    from app.modules.administracao import service as adm
    from app.modules.administracao.models import IncidenteTI
    imp, urg = IMPACTO_ADM[d.criticidade], URGENCIA_ADM[d.urgencia]
    prio = adm.prioridade(imp, urg)
    inc = IncidenteTI(numero=adm.novo_numero(db, "INC"), titulo=d.titulo[:150], descricao=f"{d.numero} — {d.descricao}",
                      impacto=imp, urgencia=urg, prioridade=prio, prazo=r.agora() + timedelta(hours=adm.SLA_HORAS[prio]),
                      status="ABERTO")
    db.add(inc)
    db.flush()
    return inc.id


# ---- gestor da área ----------------------------------------------------------------------------------------------

def decidir_gestor(db: Session, ctx, d: DemandaTI, aprovado: bool, parecer: str | None) -> DemandaTI:
    if d.status != m.D_AGUARDANDO_GESTOR:
        raise RegraNegocio("A demanda não está esperando o gestor da área")
    if not (ctx.usuario.admin or (ctx.pode("TIP_DEMANDAS", "gerir_area") and d.departamento_id
                                  in r.departamentos_geridos(db, ctx.usuario.id))):
        raise HTTPException(403, "Só o gestor do departamento aprova")
    if d.solicitante_id == ctx.usuario.id and not ctx.usuario.admin:
        raise HTTPException(403, "Quem pediu não aprova o próprio pedido")
    d.gestor_aprovador_id, d.gestor_aprovado_em, d.gestor_parecer = ctx.usuario.id, r.agora(), parecer
    if aprovado:
        _mudar(db, ctx, d, m.D_AGUARDANDO_TRIAGEM, f"Aprovada pelo gestor da área. {parecer or ''}".strip())
        _avisar_triadores(db, d, "nova demanda para triagem (aprovada pela área)", d.titulo)
        _avisar_interessados(db, d, "aprovada pelo gestor", "Seguiu para a triagem do setor de sistemas.", ctx.usuario.id)
    else:
        if len((parecer or "").strip()) < 10:
            raise RegraNegocio("Explique ao solicitante o motivo (pelo menos 10 caracteres)")
        d.decisao, d.parecer = "REJEITADA", parecer
        _mudar(db, ctx, d, m.D_REJEITADA, f"Recusada pelo gestor da área: {parecer}")
        _avisar_interessados(db, d, "recusada pelo gestor da área", parecer, ctx.usuario.id)
    return d


# ---- triagem -----------------------------------------------------------------------------------------------------

def assumir(db: Session, ctx, d: DemandaTI) -> DemandaTI:
    if d.status != m.D_AGUARDANDO_TRIAGEM:
        raise RegraNegocio("Só demanda aguardando triagem é assumida")
    d.triador_id = ctx.usuario.id
    r.responder(d)
    _mudar(db, ctx, d, m.D_EM_TRIAGEM)
    _avisar_interessados(db, d, "em análise", "O setor de sistemas começou a analisar o seu pedido.", ctx.usuario.id)
    return d


def classificar(db: Session, ctx, d: DemandaTI, dados: dict) -> DemandaTI:
    if d.status in m.D_FECHADAS:
        raise RegraNegocio("Demanda encerrada não é reclassificada")
    for k in ("criticidade", "urgencia", "impacto_negocio", "risco", "pessoas_afetadas"):
        if dados.get(k) is not None:
            setattr(d, k, dados[k])
    from app.modules.ti_projetos.models import DependenciaTI
    ids = [i.id for i in _itens(db, d)]
    dependentes = len(list(db.scalars(select(DependenciaTI.id).where(DependenciaTI.depende_de_id.in_(ids))))) if ids else 0
    nivel, score, motivos = r.sugerir_prioridade(d, dependentes=dependentes)
    escolhida = dados.get("prioridade") or nivel
    justificativa = (dados.get("justificativa") or "").strip()
    if escolhida != nivel:
        if not (ctx.pode("TIP_TRIAGEM", "priorizar") or ctx.usuario.admin):
            raise HTTPException(403, "Mudar a prioridade recomendada exige a permissão de priorizar")
        if len(justificativa) < 10:
            raise RegraNegocio("Explique por que a prioridade é diferente da recomendada (pelo menos 10 caracteres)")
    memoria = f"Recomendada: {nivel} ({score} pts) — " + "; ".join(motivos)
    if escolhida != nivel:
        memoria += f". Definida {escolhida} por decisão: {justificativa}"
    elif justificativa:
        memoria += f". Observação: {justificativa}"
    d.prioridade, d.prioridade_sugerida, d.prioridade_score = escolhida, nivel, score
    d.justificativa_prioridade, d.classificado_por_id, d.classificado_em = memoria, ctx.usuario.id, r.agora()
    r.responder(d)
    r.aplicar_sla(db, d, base=r.agora() if d.status in TRIAVEIS else None)
    for i in _itens(db, d):  # os itens já criados acompanham a nova prioridade
        i.prioridade, i.prioridade_score = escolhida, score
    r.historico(db, d.coligada_id, "DEMANDA", d.id, d.status, d.status, ctx.usuario.id, f"Classificada: {memoria}")
    return d


def avaliar(db: Session, ctx, d: DemandaTI, dados: dict) -> DemandaTI:
    if d.status in m.D_FECHADAS:
        raise RegraNegocio("Demanda encerrada")
    for k, v in dados.items():
        if k.startswith("av_"):
            setattr(d, k, v)
    r.responder(d)
    return d


def decidir(db: Session, ctx, d: DemandaTI, decisao: str, dados: dict) -> DemandaTI:
    """A decisão formal da triagem (uma das 8 da especificação)."""
    if d.status not in TRIAVEIS:
        raise RegraNegocio("A demanda não está em triagem")
    parecer = (dados.get("parecer") or "").strip()
    if decisao in APROVACOES and not d.prioridade:
        raise RegraNegocio("Classifique a prioridade antes de aprovar")
    if decisao in APROVACOES and _vai_para_projeto(db, ctx, dados) and not r.pode_aprovar(ctx):
        return _pedir_aprovacao(db, ctx, d, decisao, dados)
    d.triador_id = d.triador_id or ctx.usuario.id
    d.triado_em, d.decisao, d.parecer = r.agora(), decisao, parecer or None
    r.responder(d)
    if decisao in ("APROVADA_PLANEJAMENTO", "VINCULADA"):
        prj = _destino(db, ctx, d, dados, vinculada=decisao == "VINCULADA")
        if dados.get("prazo_compromisso"):
            d.prazo_compromisso = dados["prazo_compromisso"]
        r.retomar(db, d)
        r.aplicar_sla(db, d, base=r.agora())
        _item_da_demanda(db, ctx, d, prj)
        _mudar(db, ctx, d, m.D_EM_BACKLOG, f"{'Vinculada ao' if decisao == 'VINCULADA' else 'Aprovada para o'} "
                                           f"projeto {prj.codigo}. {parecer}".strip())
        _avisar_interessados(db, d, "aprovada", f"Entrou no backlog do projeto {prj.codigo} — {prj.nome}. "
                             f"Prioridade {d.prioridade.replace('_', ' ').lower()}.", ctx.usuario.id)
    elif decisao == "APROVADA_ESTUDO":
        prj = _destino(db, ctx, d, dados) if (dados.get("projeto_id") or dados.get("novo_projeto")) \
            else projeto_sustentacao(db, d.coligada_id, ctx.usuario.id)
        i = _item_da_demanda(db, ctx, d, prj, tipo_item="ESTUDO")
        i.titulo = f"Estudo técnico: {d.titulo}"[:150]
        _mudar(db, ctx, d, m.D_EM_ESTUDO, parecer or "Aprovada para estudo técnico")
        _avisar_interessados(db, d, "em estudo técnico", "Antes de decidir, o setor vai estudar a viabilidade.",
                             ctx.usuario.id)
    elif decisao in ("AGUARDANDO_INFORMACOES", "DEVOLVIDA"):
        if len(parecer) < 10:
            raise RegraNegocio("Diga ao solicitante o que falta (pelo menos 10 caracteres)")
        r.pausar(d)
        para = m.D_AGUARDANDO_INFO if decisao == "AGUARDANDO_INFORMACOES" else m.D_DEVOLVIDA
        _mudar(db, ctx, d, para, parecer)
        _avisar_interessados(db, d, "precisa da sua resposta" if para == m.D_AGUARDANDO_INFO else "devolvida para complementar",
                             parecer, ctx.usuario.id)
    elif decisao == "DUPLICADA":
        orig = obter(db, ctx, int(dados.get("duplicada_de_id") or 0), ver=False)
        if orig.id == d.id or orig.status in (m.D_DUPLICADA, m.D_CANCELADA):
            raise RegraNegocio("Escolha a demanda original (aberta) da qual esta é cópia")
        d.duplicada_de_id = orig.id
        observar(db, orig, d.solicitante_id)
        _mudar(db, ctx, d, m.D_DUPLICADA, f"Duplicada de {orig.numero}. {parecer}".strip())
        _avisar_interessados(db, d, "é igual a outra demanda", f"Você passou a acompanhar {orig.numero} — {orig.titulo}.",
                             ctx.usuario.id)
    elif decisao == "REJEITADA":
        if len(parecer) < 10:
            raise RegraNegocio("Explique o motivo da rejeição (pelo menos 10 caracteres)")
        _mudar(db, ctx, d, m.D_REJEITADA, parecer)
        _avisar_interessados(db, d, "rejeitada", parecer, ctx.usuario.id)
    elif decisao == "TRANSFORMADA":
        novo_tipo = dados.get("novo_tipo")
        t = r.tipo(db, d.coligada_id, novo_tipo or "")
        if t.codigo == d.tipo_codigo:
            raise RegraNegocio("Escolha outro tipo de demanda")
        ano = r.data_hoje().year
        n = proximo_numero_coligada(db, d.coligada_id, f"TI_DEMANDA_{ano}")
        nova = DemandaTI(coligada_id=d.coligada_id, numero=f"DEM-{ano}-{n:04d}", solicitante_id=d.solicitante_id,
                         departamento_id=d.departamento_id, area=d.area, tipo_codigo=t.codigo, titulo=d.titulo,
                         descricao=d.descricao, resultado_esperado=d.resultado_esperado, beneficio=d.beneficio,
                         modulo_erp=d.modulo_erp, sistema_origem=d.sistema_origem, produto_id=d.produto_id,
                         pessoas_afetadas=d.pessoas_afetadas, prazo_desejado=d.prazo_desejado, criticidade=d.criticidade,
                         urgencia=d.urgencia, impacto_negocio=d.impacto_negocio, risco=d.risco, origem_id=d.id,
                         status=m.D_AGUARDANDO_TRIAGEM, criado_em=r.agora())
        db.add(nova)
        db.flush()
        observar(db, nova, d.solicitante_id)
        r.aplicar_sla(db, nova)
        r.historico(db, d.coligada_id, "DEMANDA", nova.id, None, m.D_AGUARDANDO_TRIAGEM, ctx.usuario.id,
                    f"Transformada a partir de {d.numero}")
        d.transformada_em_id = nova.id
        _mudar(db, ctx, d, m.D_TRANSFORMADA, f"Virou {nova.numero} ({t.nome}). {parecer}".strip())
        _avisar_interessados(db, d, f"virou a demanda {nova.numero}", f"Tipo novo: {t.nome}.", ctx.usuario.id)
    else:
        raise RegraNegocio("Decisão inválida")
    return d


def _vai_para_projeto(db: Session, ctx, dados: dict) -> bool:
    """Projeto novo ou projeto que não seja o quadro de sustentação. Correção e melhoria no fluxo contínuo seguem com a
    equipe, como a mudança padrão do ITIL, que não passa pelo comitê."""
    if sum(bool(dados.get(k)) for k in ("projeto_id", "novo_projeto", "sustentacao")) != 1:
        return False  # destino inválido: a própria decisão explica o que falta
    if dados.get("novo_projeto"):
        return True
    if dados.get("projeto_id"):
        from app.modules.ti_projetos import agil
        return agil.projeto(db, ctx, int(dados["projeto_id"])).categoria != "SUSTENTACAO"
    return False


def _pedir_aprovacao(db: Session, ctx, d: DemandaTI, decisao: str, dados: dict) -> DemandaTI:
    """A triagem recomenda; o gestor de TI aprova (e a decisão é aplicada como foi montada) ou devolve."""
    if dados.get("projeto_id"):
        from app.modules.ti_projetos import agil
        if agil.projeto(db, ctx, int(dados["projeto_id"])).status in (m.ENCERRADO, m.CANCELADO):
            raise RegraNegocio("Projeto encerrado não recebe demandas")
    pedido = {k: v for k, v in dados.items() if v not in (None, False, "")}
    pedido["decisao"] = decisao
    d.pedido_aprovacao = json.dumps(pedido, default=str, ensure_ascii=False)
    d.pedido_aprovacao_por_id, d.pedido_aprovacao_em = ctx.usuario.id, r.agora()
    d.aprovador_ti_id = d.aprovado_ti_em = d.parecer_aprovacao_ti = None
    d.triador_id = d.triador_id or ctx.usuario.id
    r.responder(d)
    _mudar(db, ctx, d, m.D_AGUARDANDO_APROVACAO, f"Recomendada ao gestor de TI: {resumo_pedido(db, pedido)}")
    for uid in set(r.aprovadores(db, d.coligada_id)) - {ctx.usuario.id}:
        r.avisar(db, uid, f"{d.numero}: projeto para aprovar", f"{d.titulo} — {resumo_pedido(db, pedido)}",
                 f"/ti/demandas/{d.id}", "TI_DEMANDA", d.id)
    _avisar_interessados(db, d, "aguardando o gestor de TI", "A triagem recomendou um projeto; falta a aprovação do "
                         "gestor de TI.", ctx.usuario.id)
    return d


def resumo_pedido(db: Session, pedido: dict) -> str:
    if pedido.get("novo_projeto"):
        destino = f"projeto novo “{pedido['novo_projeto'].get('nome', '')}”"
    else:
        prj = db.get(ProjetoTI, int(pedido.get("projeto_id") or 0))
        destino = f"projeto {prj.codigo} — {prj.nome}" if prj else "projeto"
    acao = {"APROVADA_PLANEJAMENTO": "aprovar para o", "APROVADA_ESTUDO": "estudo técnico no",
            "VINCULADA": "vincular ao"}.get(pedido.get("decisao"), "")
    return f"{acao} {destino}".strip()


def decidir_aprovacao(db: Session, ctx, d: DemandaTI, aprovado: bool, parecer: str | None) -> DemandaTI:
    if d.status != m.D_AGUARDANDO_APROVACAO or not d.pedido_aprovacao:
        raise RegraNegocio("A demanda não está esperando a aprovação do gestor de TI")
    if not r.pode_aprovar(ctx):
        raise HTTPException(403, "Quem aprova projeto é o gestor de TI")
    parecer = (parecer or "").strip()
    pedido = json.loads(d.pedido_aprovacao)
    if not aprovado:
        if len(parecer) < 10:
            raise RegraNegocio("Explique à triagem por que não aprovou (pelo menos 10 caracteres)")
        d.aprovador_ti_id, d.aprovado_ti_em, d.parecer_aprovacao_ti = ctx.usuario.id, r.agora(), parecer
        _mudar(db, ctx, d, m.D_EM_TRIAGEM, f"Gestor de TI não aprovou: {parecer}")
        r.avisar(db, d.pedido_aprovacao_por_id, f"{d.numero}: o gestor de TI não aprovou", parecer,
                 f"/ti/demandas/{d.id}", "TI_DEMANDA", d.id)
        return d
    for k in ("prazo_compromisso",):
        if isinstance(pedido.get(k), str):
            pedido[k] = date.fromisoformat(pedido[k])
    if isinstance((pedido.get("novo_projeto") or {}).get("previsao_fim"), str):
        pedido["novo_projeto"]["previsao_fim"] = date.fromisoformat(pedido["novo_projeto"]["previsao_fim"])
    d.aprovador_ti_id, d.aprovado_ti_em, d.parecer_aprovacao_ti = ctx.usuario.id, r.agora(), parecer or None
    r.historico(db, d.coligada_id, "DEMANDA", d.id, d.status, d.status, ctx.usuario.id,
                f"Aprovada pelo gestor de TI. {parecer}".strip())
    decidir(db, ctx, d, pedido.pop("decisao"), pedido)
    if d.pedido_aprovacao_por_id != ctx.usuario.id:
        r.avisar(db, d.pedido_aprovacao_por_id, f"{d.numero}: aprovada pelo gestor de TI", parecer or d.titulo,
                 f"/ti/demandas/{d.id}", "TI_DEMANDA", d.id)
    return d


def _destino(db: Session, ctx, d: DemandaTI, dados: dict, vinculada: bool = False) -> ProjetoTI:
    from app.modules.ti_projetos import agil
    escolhas = [bool(dados.get("projeto_id")), bool(dados.get("novo_projeto")), bool(dados.get("sustentacao"))]
    if sum(escolhas) != 1 or (vinculada and not dados.get("projeto_id")):
        raise RegraNegocio("Escolha um destino: projeto existente, projeto novo ou o fluxo contínuo (Kanban)"
                           if not vinculada else "Vincular pede um projeto existente")
    if dados.get("projeto_id"):
        prj = agil.projeto(db, ctx, int(dados["projeto_id"]))
        if prj.status in (m.ENCERRADO, m.CANCELADO):
            raise RegraNegocio("Projeto encerrado não recebe demandas")
        if prj.categoria != "SUSTENTACAO" and prj.aprovado_em is None and r.pode_aprovar(ctx):
            agil.marcar_aprovado(db, ctx, prj, f"Aprovado junto com a demanda {d.numero}")  # quem aprova é o gestor
        return prj
    if dados.get("sustentacao"):
        return projeto_sustentacao(db, d.coligada_id, ctx.usuario.id)
    if not r.pode_aprovar(ctx):  # a aprovação do gestor de TI (ou do aprovador promovido) já autoriza criar o projeto
        ctx.exigir("TIP_PORTFOLIO", "incluir")
    novo = dict(dados["novo_projeto"])
    novo.setdefault("patrocinador_id", d.solicitante_id)
    novo.setdefault("modulo_erp", d.modulo_erp)
    return agil.criar_projeto(db, ctx, novo)


def concluir_estudo(db: Session, ctx, d: DemandaTI, conclusao: str) -> DemandaTI:
    if d.status != m.D_EM_ESTUDO:
        raise RegraNegocio("A demanda não está em estudo")
    if len((conclusao or "").strip()) < 10:
        raise RegraNegocio("Registre a conclusão do estudo (pelo menos 10 caracteres)")
    for i in _itens(db, d):
        if i.tipo == "ESTUDO" and i.status not in (m.ITEM_PUBLICADO, m.ITEM_CANCELADO):
            r.historico(db, d.coligada_id, "ITEM", i.id, i.status, m.ITEM_PUBLICADO, ctx.usuario.id, conclusao)
            i.status, i.publicado_em = m.ITEM_PUBLICADO, r.agora()
    comentar(db, ctx, "DEMANDA", d.id, f"Conclusão do estudo técnico: {conclusao}", interno=False)
    _mudar(db, ctx, d, m.D_EM_TRIAGEM, "Estudo concluído: volta à triagem para a decisão")
    return d


# ---- solicitante -----------------------------------------------------------------------------------------------

def responder_informacao(db: Session, ctx, d: DemandaTI, texto: str) -> DemandaTI:
    if d.status != m.D_AGUARDANDO_INFO:
        raise RegraNegocio("A demanda não está esperando informação")
    if d.solicitante_id != ctx.usuario.id and not ve_tudo(ctx):
        raise HTTPException(403, "Só quem pediu responde")
    comentar(db, ctx, "DEMANDA", d.id, texto)
    r.retomar(db, d)
    _mudar(db, ctx, d, m.D_EM_TRIAGEM, "Informação enviada pelo solicitante")
    if d.triador_id:
        r.avisar(db, d.triador_id, f"{d.numero}: o solicitante respondeu", texto[:300], f"/ti/demandas/{d.id}",
                 "TI_DEMANDA", d.id)
    return d


def complementar(db: Session, ctx, d: DemandaTI, dados: dict) -> DemandaTI:
    if d.status != m.D_DEVOLVIDA:
        raise RegraNegocio("Só demanda devolvida é complementada")
    if d.solicitante_id != ctx.usuario.id:
        raise HTTPException(403, "Só quem pediu complementa")
    for k, v in dados.items():
        if v is not None:
            setattr(d, k, v)
    r.retomar(db, d)
    _mudar(db, ctx, d, m.D_AGUARDANDO_TRIAGEM, "Complementada pelo solicitante")
    _avisar_triadores(db, d, "complementada, volta à triagem", d.titulo)
    return d


def cancelar(db: Session, ctx, d: DemandaTI, motivo: str | None) -> DemandaTI:
    if d.solicitante_id != ctx.usuario.id and not ctx.usuario.admin:
        raise HTTPException(403, "Só quem pediu cancela")
    if d.status not in ANTES_DA_EXECUCAO:
        raise RegraNegocio("Com o trabalho em andamento, peça o cancelamento ao setor")
    for i in _itens(db, d):
        if i.status in (m.BACKLOG, m.PRONTO_FAZER):
            r.historico(db, d.coligada_id, "ITEM", i.id, i.status, m.ITEM_CANCELADO, ctx.usuario.id, "Demanda cancelada")
            i.status = m.ITEM_CANCELADO
    _mudar(db, ctx, d, m.D_CANCELADA, motivo)
    return d


def confirmar(db: Session, ctx, d: DemandaTI, resolveu: bool, satisfacao: int | None, comentario: str | None) -> DemandaTI:
    """Pós-implantação: o solicitante diz se resolveu (e a satisfação). Se não resolveu, a demanda reabre."""
    if d.status != m.D_IMPLANTADA:
        raise RegraNegocio("Só demanda implantada é confirmada")
    if d.solicitante_id != ctx.usuario.id and not ctx.usuario.admin:
        raise HTTPException(403, "Quem confirma é quem pediu")
    d.resolveu, d.verificacao_comentario = resolveu, comentario
    if satisfacao:
        d.satisfacao, d.satisfacao_comentario = satisfacao, comentario
    if resolveu:
        d.concluida_em = r.agora()
        _mudar(db, ctx, d, m.D_CONCLUIDA, comentario)
    else:
        if len((comentario or "").strip()) < 10:
            raise RegraNegocio("Conte o que ainda não ficou resolvido (pelo menos 10 caracteres)")
        d.reaberta_vezes += 1
        d.implantada_em = d.verificacao_prevista = None
        _mudar(db, ctx, d, m.D_AGUARDANDO_TRIAGEM, f"Reaberta pelo solicitante: {comentario}")
        _avisar_triadores(db, d, "REABERTA: a entrega não resolveu", comentario)
    return d


def reportar_defeito(db: Session, ctx, d: DemandaTI, titulo: str, descricao: str) -> ItemTI:
    """Defeito achado depois da implantação (conta no indicador de bugs pós-implantação)."""
    if d.status not in (m.D_IMPLANTADA, m.D_CONCLUIDA) or not d.projeto_id:
        raise RegraNegocio("Defeito pós-implantação vale para demanda já implantada")
    prj = db.get(ProjetoTI, d.projeto_id)
    if prj.status in (m.ENCERRADO, m.CANCELADO):
        prj = projeto_sustentacao(db, d.coligada_id, ctx.usuario.id)
    i = ItemTI(projeto_id=prj.id, demanda_id=d.id, tipo="DEFEITO", origem_defeito="POS_IMPLANTACAO", titulo=titulo[:150],
               descricao=descricao, prioridade="ALTO" if d.prioridade in ("EXTRA_ALTO", "ALTO") else "MEDIO",
               prioridade_score=d.prioridade_score or 0, status=m.BACKLOG)
    db.add(i)
    db.flush()
    r.historico(db, d.coligada_id, "ITEM", i.id, None, m.BACKLOG, ctx.usuario.id, f"Defeito pós-implantação de {d.numero}")
    _avisar_triadores(db, d, "defeito pós-implantação", titulo)
    return i


# ---- a demanda acompanha os itens ----------------------------------------------------------------------------------

def _itens(db: Session, d: DemandaTI) -> list[ItemTI]:
    return list(db.scalars(select(ItemTI).where(ItemTI.demanda_id == d.id)))


def acompanhar(db: Session, ctx, demanda_id: int | None) -> None:
    if not demanda_id:
        return
    d = db.get(DemandaTI, demanda_id)
    if d is None or d.status not in (m.D_EM_BACKLOG, m.D_EM_EXECUCAO, m.D_EM_HOMOLOGACAO, m.D_IMPLANTADA, m.D_EM_ESTUDO):
        return
    db.flush()
    itens = [i for i in _itens(db, d) if i.status != m.ITEM_CANCELADO and i.origem_defeito != "POS_IMPLANTACAO"]
    if d.status == m.D_EM_ESTUDO:
        if itens and all(i.status == m.ITEM_PUBLICADO for i in itens if i.tipo == "ESTUDO"):
            _avisar_triadores(db, d, "estudo técnico concluído", "Registre a conclusão e decida a demanda.")
        return
    if not itens:
        return
    st = [i.status for i in itens]
    novo = d.status
    if all(s == m.ITEM_PUBLICADO for s in st):
        novo = m.D_IMPLANTADA
    elif all(s in (m.ITEM_HOMOLOGACAO, m.PRONTO_PUBLICAR, m.ITEM_PUBLICADO) for s in st) and m.ITEM_HOMOLOGACAO in st:
        novo = m.D_EM_HOMOLOGACAO
    elif any(s not in (m.BACKLOG, m.PRONTO_FAZER) for s in st):
        novo = m.D_EM_EXECUCAO
    elif d.status == m.D_IMPLANTADA:  # release revertida: volta ao trabalho
        novo = m.D_EM_EXECUCAO
    if novo == d.status:
        return
    if novo == m.D_IMPLANTADA:
        cfg = r.configuracao(db, d.coligada_id)
        d.implantada_em = r.agora()
        d.verificacao_prevista = r.data_hoje() + timedelta(days=cfg.dias_verificacao_pos)
        _avisar_interessados(db, d, "foi implantada", "A entrega está em produção. Use e nos diga se resolveu "
                             f"(até {d.verificacao_prevista:%d/%m/%Y}) e como foi o atendimento.")
    elif d.status == m.D_IMPLANTADA:
        d.implantada_em = d.verificacao_prevista = None
    _mudar(db, ctx, d, novo)
    if novo == m.D_EM_HOMOLOGACAO:
        _avisar_interessados(db, d, "pronta para você homologar", "Teste a entrega e aceite ou devolva com o motivo.")


# ---- fila pública do setor ----------------------------------------------------------------------------------------

def fila_publica(db: Session, ctx) -> list[dict]:
    """O que o setor está tratando (PDF: o usuário acompanha as solicitações do setor, algumas informações restritas)."""
    tipos = {t.codigo: t for t in db.scalars(select(TipoDemanda).where(TipoDemanda.coligada_id == ctx.coligada.id))}
    abertas = list(db.scalars(select(DemandaTI).where(DemandaTI.coligada_id == ctx.coligada.id,
                                                      DemandaTI.status.not_in(m.D_FECHADAS)).order_by(DemandaTI.id)))
    from app.modules.folha.models import Departamento
    deptos = dict(db.execute(select(Departamento.id, Departamento.descricao)).all()) if abertas else {}
    tudo = ve_tudo(ctx)
    saida = []
    for d in abertas:
        restrita = tipos.get(d.tipo_codigo) is not None and tipos[d.tipo_codigo].restrito and not tudo \
            and d.solicitante_id != ctx.usuario.id
        saida.append({"id": d.id, "numero": d.numero, "titulo": "Demanda restrita" if restrita else d.titulo,
                      "tipo": tipos[d.tipo_codigo].nome if d.tipo_codigo in tipos else d.tipo_codigo,
                      "departamento": deptos.get(d.departamento_id) or d.area, "prioridade": d.prioridade,
                      "status": d.status, "aberta_em": d.criado_em, "minha": d.solicitante_id == ctx.usuario.id,
                      "restrita": restrita, "previsao": d.prazo_compromisso or (d.prazo_solucao.date() if d.prazo_solucao else None)})
    return saida


def demandas_do_mes(db: Session, coligada_id: int, meses: int = 12) -> list[dict]:
    """PDF: registrar para medir a quantidade de pedidos durante o mês."""
    hoje = r.data_hoje()
    inicio = date(hoje.year, hoje.month, 1)
    for _ in range(meses - 1):
        inicio = (inicio - timedelta(days=1)).replace(day=1)
    cont: dict[str, int] = {}
    for d in db.scalars(select(DemandaTI.criado_em).where(DemandaTI.coligada_id == coligada_id,
                                                          DemandaTI.criado_em >= inicio)):
        cont[d.strftime("%Y-%m")] = cont.get(d.strftime("%Y-%m"), 0) + 1
    saida, mes = [], inicio
    while mes <= hoje:
        chave = mes.strftime("%Y-%m")
        saida.append({"mes": chave, "quantidade": cont.get(chave, 0)})
        mes = (mes.replace(day=28) + timedelta(days=4)).replace(day=1)
    return saida
