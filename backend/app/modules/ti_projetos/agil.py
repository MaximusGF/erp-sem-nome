"""Portfólio, quadro (Scrum/Kanban/emergencial), sprints, cerimônias, capacidade e releases (Engenharia de Sistemas)."""
import json
from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.service import proximo_numero_coligada
from app.modules.ti_projetos import demandas as dem
from app.modules.ti_projetos import models as m
from app.modules.ti_projetos import regras as r
from app.modules.ti_projetos.models import (AcaoMelhoria, ApontamentoTI, CasoTesteTI, CerimoniaTI, DemandaTI,
                                            DependenciaTI, EpicoTI, ExecucaoTeste, ItemRequisito, ItemTI, IteracaoTI,
                                            MembroProjeto, MudancaEscopo, ProdutoTI, ProjetoTI, RevisaoCodigo)

# ---- busca com isolamento ----------------------------------------------------------------------------------------


def projeto(db: Session, ctx, id: int) -> ProjetoTI:
    p = db.get(ProjetoTI, id)
    if p is None or p.coligada_id != ctx.coligada.id:
        raise r.nao_encontrado("Projeto")
    return p


def produto(db: Session, ctx, id: int) -> ProdutoTI:
    p = db.get(ProdutoTI, id)
    if p is None or p.coligada_id != ctx.coligada.id:
        raise r.nao_encontrado("Sistema")
    return p


def da_empresa(db: Session, ctx, projeto_id: int | None) -> bool:
    """O projeto existe e é da empresa do contexto (o filtro central já esconde os das outras empresas)."""
    p = db.get(ProjetoTI, projeto_id) if projeto_id else None
    return p is not None and p.coligada_id == ctx.coligada.id


def item(db: Session, ctx, id: int) -> ItemTI:
    i = db.get(ItemTI, id)
    if i is None or not da_empresa(db, ctx, i.projeto_id):
        raise r.nao_encontrado("Item")
    return i


def iteracao(db: Session, ctx, id: int) -> IteracaoTI:
    it = db.get(IteracaoTI, id)
    if it is None or not da_empresa(db, ctx, it.projeto_id):
        raise r.nao_encontrado("Sprint")
    return it


def _coligada(db: Session, i: ItemTI) -> int:
    return db.get(ProjetoTI, i.projeto_id).coligada_id


def _usuario_existe(db: Session, uid: int | None) -> None:
    from app.modules.core.models import Usuario
    if uid and db.get(Usuario, uid) is None:
        raise RegraNegocio("Usuário não encontrado")


# ---- produtos ------------------------------------------------------------------------------------------------------

def salvar_produto(db: Session, ctx, dados: dict, p: ProdutoTI | None = None) -> ProdutoTI:
    for k in ("dono_id", "tech_lead_id"):
        _usuario_existe(db, dados.get(k))
    if dados.get("item_configuracao_id"):
        from app.modules.administracao.models import ItemConfiguracao
        if db.get(ItemConfiguracao, dados["item_configuracao_id"]) is None:
            raise RegraNegocio("Item de configuração não encontrado")
    if p is None:
        n = proximo_numero_coligada(db, ctx.coligada.id, "TI_PRODUTO")
        p = ProdutoTI(coligada_id=ctx.coligada.id, codigo=f"SIS-{n:03d}", **dados)
        db.add(p)
    else:
        for k, v in dados.items():
            setattr(p, k, v)
    db.flush()
    return p


# ---- projetos ------------------------------------------------------------------------------------------------------

def criar_projeto(db: Session, ctx, dados: dict) -> ProjetoTI:
    if dados.get("inicio") and dados.get("previsao_fim") and dados["previsao_fim"] < dados["inicio"]:
        raise RegraNegocio("A previsão de fim é antes do início")
    for k in ("patrocinador_id", "responsavel_id", "po_id", "scrum_master_id", "tech_lead_id"):
        _usuario_existe(db, dados.get(k))
    if dados.get("produto_id"):
        produto(db, ctx, dados["produto_id"])
    ano = r.data_hoje().year
    n = proximo_numero_coligada(db, ctx.coligada.id, f"TI_PROJETO_{ano}")
    dados = {k: v for k, v in dados.items() if k in ProjetoTI.__table__.columns}
    prj = ProjetoTI(coligada_id=ctx.coligada.id, codigo=f"PTI-{ano}-{n:03d}", status=m.PROPOSTO,
                    responsavel_id=dados.pop("responsavel_id", None) or ctx.usuario.id, **dados)
    db.add(prj)
    db.flush()
    for papel, campo in (("PO", "po_id"), ("SCRUM_MASTER", "scrum_master_id"), ("TECH_LEAD", "tech_lead_id")):
        if getattr(prj, campo):
            db.add(MembroProjeto(projeto_id=prj.id, usuario_id=getattr(prj, campo), papel=papel))
    r.historico(db, prj.coligada_id, "PROJETO", prj.id, None, m.PROPOSTO, ctx.usuario.id)
    if r.pode_aprovar(ctx):  # o próprio gestor de TI propôs: já nasce aprovado
        marcar_aprovado(db, ctx, prj, None)
    else:
        for uid in set(r.aprovadores(db, prj.coligada_id)) - {ctx.usuario.id}:
            r.avisar(db, uid, f"{prj.codigo}: projeto para aprovar", prj.nome, f"/ti/projetos/{prj.id}", "TI_PROJETO",
                     prj.id)
    return prj


def marcar_aprovado(db: Session, ctx, prj: ProjetoTI, parecer: str | None) -> ProjetoTI:
    prj.aprovado_por_id, prj.aprovado_em, prj.parecer_aprovacao = ctx.usuario.id, r.agora(), parecer
    r.historico(db, prj.coligada_id, "PROJETO", prj.id, prj.status, prj.status, ctx.usuario.id,
                f"Aprovado pelo gestor de TI. {parecer or ''}".strip())
    return prj


def aguardando_aprovacao(prj: ProjetoTI) -> bool:
    return prj.categoria != "SUSTENTACAO" and prj.status == m.PROPOSTO and prj.aprovado_em is None


def exigir_aprovado(prj: ProjetoTI) -> None:
    if aguardando_aprovacao(prj):
        raise RegraNegocio("Projeto aguardando a aprovação do gestor de TI")


def aprovar_projeto(db: Session, ctx, prj: ProjetoTI, parecer: str | None) -> ProjetoTI:
    if not r.pode_aprovar(ctx):
        raise HTTPException(403, "Quem aprova projeto é o gestor de TI")
    if not aguardando_aprovacao(prj):
        raise RegraNegocio("O projeto não está esperando aprovação")
    marcar_aprovado(db, ctx, prj, (parecer or "").strip() or None)
    for uid in {prj.responsavel_id, prj.po_id} - {ctx.usuario.id, None}:
        r.avisar(db, uid, f"{prj.codigo}: projeto aprovado", parecer or prj.nome, f"/ti/projetos/{prj.id}", "TI_PROJETO",
                 prj.id)
    return prj


def alterar_projeto(db: Session, ctx, prj: ProjetoTI, dados: dict) -> ProjetoTI:
    if prj.status in (m.ENCERRADO, m.CANCELADO):
        raise RegraNegocio("Projeto encerrado não muda")
    # prazo e orçamento mudam por mudança formal depois de iniciado o projeto
    if prj.status != m.PROPOSTO:
        for campo, rotulo in (("previsao_fim", "prazo"), ("orcamento_horas", "orçamento")):
            if campo in dados and dados[campo] != getattr(prj, campo) and getattr(prj, campo) is not None:
                raise RegraNegocio(f"Com o projeto em andamento, o {rotulo} muda por solicitação de mudança")
    for k in ("patrocinador_id", "responsavel_id", "po_id", "scrum_master_id", "tech_lead_id"):
        _usuario_existe(db, dados.get(k))
    if dados.get("colunas") is not None:
        cols = dados["colunas"]
        if not isinstance(cols, dict) or any(c not in m.COLUNAS for c in cols):
            raise RegraNegocio("Colunas inválidas")
        dados["colunas"] = json.dumps(cols)
    for k, v in dados.items():
        setattr(prj, k, v)
    return prj


ACOES_PROJETO = {
    "iniciar": ((m.PROPOSTO, m.SUSPENSO), m.EM_ANDAMENTO),
    "suspender": ((m.PROPOSTO, m.EM_ANDAMENTO, m.EM_HOMOLOGACAO), m.SUSPENSO),
    "encerrar": ((m.EM_ANDAMENTO, m.EM_HOMOLOGACAO, m.PUBLICADO, m.SUSPENSO), m.ENCERRADO),
    "cancelar": ((m.PROPOSTO, m.EM_ANDAMENTO, m.SUSPENSO), m.CANCELADO),
}


def acao_projeto(db: Session, ctx, prj: ProjetoTI, acao: str, motivo: str | None) -> ProjetoTI:
    origens, destino = ACOES_PROJETO[acao]
    if prj.status not in origens:
        raise RegraNegocio(f"Projeto {prj.status.lower().replace('_', ' ')} não pode {acao}")
    if acao == "encerrar":
        abertos = db.scalar(select(func.count(ItemTI.id)).where(
            ItemTI.projeto_id == prj.id, ItemTI.status.not_in((m.ITEM_PUBLICADO, m.ITEM_CANCELADO))))
        if abertos:
            raise RegraNegocio(f"Ainda há {abertos} item(ns) sem publicar ou cancelar")
        prj.encerrado_em = r.agora()
    if acao in ("suspender", "cancelar") and len((motivo or "").strip()) < 5:
        raise RegraNegocio("Informe o motivo")
    if acao == "iniciar":
        exigir_aprovado(prj)
    if acao == "iniciar" and not prj.inicio:
        prj.inicio = r.data_hoje()
    r.historico(db, prj.coligada_id, "PROJETO", prj.id, prj.status, destino, ctx.usuario.id, motivo)
    prj.status = destino
    return prj


def _projeto_acompanha(db: Session, ctx, prj: ProjetoTI) -> None:
    if prj.status in (m.ENCERRADO, m.CANCELADO, m.SUSPENSO) or prj.categoria == "SUSTENTACAO":
        return
    db.flush()
    st = [s for (s,) in db.execute(select(ItemTI.status).where(ItemTI.projeto_id == prj.id,
                                                               ItemTI.status != m.ITEM_CANCELADO))]
    if not st:
        return
    novo = prj.status
    if all(s == m.ITEM_PUBLICADO for s in st):
        novo = m.PUBLICADO
    elif all(s in (m.ITEM_HOMOLOGACAO, m.PRONTO_PUBLICAR, m.ITEM_PUBLICADO) for s in st):
        novo = m.EM_HOMOLOGACAO
    elif any(s not in (m.BACKLOG, m.PRONTO_FAZER) for s in st):
        novo = m.EM_ANDAMENTO
    if novo != prj.status:
        r.historico(db, prj.coligada_id, "PROJETO", prj.id, prj.status, novo, ctx.usuario.id, "Acompanha o quadro")
        prj.status = novo


def definir_membro(db: Session, ctx, prj: ProjetoTI, usuario_id: int, papel: str, horas_semana: int) -> MembroProjeto:
    if papel not in m.PAPEIS_PROJETO:
        raise RegraNegocio("Papel inválido")
    _usuario_existe(db, usuario_id)
    mb = db.scalar(select(MembroProjeto).where(MembroProjeto.projeto_id == prj.id, MembroProjeto.usuario_id == usuario_id,
                                               MembroProjeto.papel == papel))
    if mb is None:
        mb = MembroProjeto(projeto_id=prj.id, usuario_id=usuario_id, papel=papel)
        db.add(mb)
    mb.horas_semana = horas_semana
    db.flush()
    return mb


# ---- mudanças de escopo, prazo e orçamento ------------------------------------------------------------------------

def solicitar_mudanca(db: Session, ctx, prj: ProjetoTI, dados: dict) -> MudancaEscopo:
    if prj.status in (m.ENCERRADO, m.CANCELADO):
        raise RegraNegocio("Projeto encerrado")
    tipo = dados["tipo"]
    if tipo == "PRAZO":
        if not dados.get("nova_data"):
            raise RegraNegocio("Informe a nova data")
        dados["valor_anterior"], dados["valor_novo"] = str(prj.previsao_fim or ""), str(dados["nova_data"])
    elif tipo == "ORCAMENTO":
        if not dados.get("novas_horas"):
            raise RegraNegocio("Informe o novo orçamento em horas")
        dados["valor_anterior"], dados["valor_novo"] = str(prj.orcamento_horas or ""), str(dados["novas_horas"])
    n = proximo_numero_coligada(db, prj.coligada_id, f"TI_MUDANCA_{prj.id}")
    mu = MudancaEscopo(projeto_id=prj.id, numero=f"{prj.codigo}-M{n:02d}", tipo=tipo, descricao=dados["descricao"],
                       valor_anterior=dados.get("valor_anterior"), valor_novo=dados.get("valor_novo"),
                       impacto=dados.get("impacto"), justificativa=dados["justificativa"], solicitante_id=ctx.usuario.id)
    db.add(mu)
    db.flush()
    r.historico(db, prj.coligada_id, "MUDANCA", mu.id, None, "SOLICITADA", ctx.usuario.id, mu.descricao)
    for uid in {prj.patrocinador_id, prj.responsavel_id} - {ctx.usuario.id, None}:
        r.avisar(db, uid, f"{mu.numero}: mudança de {tipo.lower()} para decidir", mu.descricao,
                 f"/ti/projetos/{prj.id}", "TI_MUDANCA", mu.id)
    return mu


def decidir_mudanca(db: Session, ctx, mu: MudancaEscopo, aprovado: bool, parecer: str | None) -> MudancaEscopo:
    if mu.status != "SOLICITADA":
        raise RegraNegocio("Mudança já decidida")
    prj = db.get(ProjetoTI, mu.projeto_id)
    if not (ctx.usuario.admin or ctx.pode("TIP_PORTFOLIO", "aprovar_mudanca") or ctx.usuario.id == prj.patrocinador_id):
        raise HTTPException(403, "Quem decide é o gestor de TI ou o patrocinador")
    if mu.solicitante_id == ctx.usuario.id and not ctx.usuario.admin:
        raise HTTPException(403, "Quem pediu a mudança não a aprova")
    if not aprovado and len((parecer or "").strip()) < 10:
        raise RegraNegocio("Explique a recusa (pelo menos 10 caracteres)")
    mu.status = "APROVADA" if aprovado else "REJEITADA"
    mu.decidido_por_id, mu.decidido_em, mu.parecer = ctx.usuario.id, r.agora(), parecer
    if aprovado and mu.tipo == "PRAZO":
        prj.previsao_fim = date.fromisoformat(mu.valor_novo)
    elif aprovado and mu.tipo == "ORCAMENTO":
        prj.orcamento_horas = int(mu.valor_novo)
    r.historico(db, prj.coligada_id, "MUDANCA", mu.id, "SOLICITADA", mu.status, ctx.usuario.id, parecer)
    r.avisar(db, mu.solicitante_id, f"{mu.numero}: {mu.status.lower()}", parecer or mu.descricao,
             f"/ti/projetos/{prj.id}", "TI_MUDANCA", mu.id)
    return mu


# ---- itens --------------------------------------------------------------------------------------------------------

def _validar_item(db: Session, ctx, prj: ProjetoTI, dados: dict) -> None:
    if dados.get("esforco") is not None and dados["esforco"] not in m.PONTOS:
        raise RegraNegocio(f"Esforço em pontos: {', '.join(map(str, m.PONTOS))}")
    if dados.get("tipo") and dados["tipo"] not in m.TIPOS_ITEM:
        raise RegraNegocio("Tipo de item inválido")
    if dados.get("prioridade") and dados["prioridade"] not in m.PRIORIDADES:
        raise RegraNegocio("Prioridade inválida")
    if dados.get("etapa_dev") and dados["etapa_dev"] not in m.ETAPAS_DEV:
        raise RegraNegocio("Etapa inválida")
    _usuario_existe(db, dados.get("responsavel_id"))
    if dados.get("epico_id"):
        e = db.get(EpicoTI, dados["epico_id"])
        if e is None or e.projeto_id != prj.id:
            raise RegraNegocio("Épico de outro projeto")
    if dados.get("pai_id"):
        pai = db.get(ItemTI, dados["pai_id"])
        if pai is None or pai.projeto_id != prj.id:
            raise RegraNegocio("Item pai de outro projeto")
    if dados.get("iteracao_id"):
        it = db.get(IteracaoTI, dados["iteracao_id"])
        if it is None or it.projeto_id != prj.id:
            raise RegraNegocio("Sprint de outro projeto")
        if it.status == m.ITERACAO_ENCERRADA:
            raise RegraNegocio("Sprint encerrada não recebe itens")
    from app.modules.administracao.models import Mudanca, Release, SuiteTeste
    for campo, modelo, nome in (("suite_teste_id", SuiteTeste, "Suíte de teste"), ("mudanca_id", Mudanca, "Mudança"),
                                ("release_id", Release, "Release")):
        if dados.get(campo) and db.get(modelo, dados[campo]) is None:
            raise RegraNegocio(f"{nome} não encontrada")


def criar_item(db: Session, ctx, prj: ProjetoTI, dados: dict) -> ItemTI:
    if prj.status in (m.ENCERRADO, m.CANCELADO):
        raise RegraNegocio("Projeto encerrado não recebe itens")
    _validar_item(db, ctx, prj, dados)
    if dados.get("tipo") == "SUBTAREFA" and not dados.get("pai_id"):
        raise RegraNegocio("Subtarefa precisa do item pai")
    i = ItemTI(projeto_id=prj.id, status=m.BACKLOG, **{k: v for k, v in dados.items() if v is not None})
    db.add(i)
    db.flush()
    r.historico(db, prj.coligada_id, "ITEM", i.id, None, m.BACKLOG, ctx.usuario.id)
    return i


def alterar_item(db: Session, ctx, i: ItemTI, dados: dict) -> ItemTI:
    if i.status in (m.ITEM_PUBLICADO, m.ITEM_CANCELADO):
        raise RegraNegocio("Item fechado não muda")
    prj = db.get(ProjetoTI, i.projeto_id)
    _validar_item(db, ctx, prj, dados)
    if "pronto_confirmado" in dados and dados["pronto_confirmado"] is not None:
        dados["pronto_confirmado"] = json.dumps(sorted(set(int(x) for x in dados["pronto_confirmado"])))
    for k, v in dados.items():
        setattr(i, k, v)
    return i


def definicao_pronto(db: Session, prj: ProjetoTI) -> list[str]:
    texto = prj.definicao_pronto or r.configuracao(db, prj.coligada_id).definicao_pronto or ""
    return [linha.strip() for linha in texto.splitlines() if linha.strip()]


TRANSICOES = {
    m.BACKLOG: {m.PRONTO_FAZER},
    m.PRONTO_FAZER: {m.BACKLOG, m.EM_DESENVOLVIMENTO},
    m.EM_DESENVOLVIMENTO: {m.PRONTO_FAZER, m.EM_REVISAO, m.EM_TESTES, m.ITEM_HOMOLOGACAO},
    m.EM_REVISAO: {m.EM_DESENVOLVIMENTO, m.EM_TESTES, m.ITEM_HOMOLOGACAO},
    m.EM_TESTES: {m.EM_DESENVOLVIMENTO, m.ITEM_HOMOLOGACAO, m.PRONTO_PUBLICAR},
    m.ITEM_HOMOLOGACAO: {m.EM_DESENVOLVIMENTO},
    m.PRONTO_PUBLICAR: {m.EM_DESENVOLVIMENTO},
}
SEM_GATES = ("ESTUDO", "SUBTAREFA")  # concluem direto (o item pai e a demanda carregam a qualidade)


def _proxima_obrigatoria(prj: ProjetoTI, de: str) -> str:
    """Etapa seguinte que o projeto exige (revisão de código e testes podem ser desligados no projeto)."""
    seq = [m.EM_DESENVOLVIMENTO] + ([m.EM_REVISAO] if prj.exige_revisao_codigo else []) + \
          ([m.EM_TESTES] if prj.exige_testes else []) + [m.ITEM_HOMOLOGACAO]
    return seq[seq.index(de) + 1] if de in seq and seq.index(de) + 1 < len(seq) else m.ITEM_HOMOLOGACAO


def _dependencias_pendentes(db: Session, i: ItemTI) -> list[ItemTI]:
    ids = list(db.scalars(select(DependenciaTI.depende_de_id).where(DependenciaTI.item_id == i.id)))
    return [x for x in (db.get(ItemTI, k) for k in ids) if x and x.status not in m.FEITO + (m.ITEM_CANCELADO,)]


def _casos_do_item(db: Session, i: ItemTI) -> list[CasoTesteTI]:
    reqs = list(db.scalars(select(ItemRequisito.requisito_id).where(ItemRequisito.item_id == i.id)))
    st = select(CasoTesteTI).where(CasoTesteTI.ativo.is_(True), CasoTesteTI.projeto_id == i.projeto_id)
    casos = [c for c in db.scalars(st) if c.item_id == i.id or (c.requisito_id and c.requisito_id in reqs)]
    return casos


def ultimo_resultado(db: Session, caso_id: int, item_id: int | None = None) -> str | None:
    st = select(ExecucaoTeste.resultado).where(ExecucaoTeste.caso_id == caso_id)
    if item_id:
        st = st.where((ExecucaoTeste.item_id == item_id) | ExecucaoTeste.item_id.is_(None))
    return db.scalar(st.order_by(ExecucaoTeste.id.desc()).limit(1))


def _checar_wip(db: Session, prj: ProjetoTI, i: ItemTI, para: str) -> str | None:
    col = r.wip_e_rotulos(db, prj).get(para, {})
    limite = col.get("wip")
    if not limite or col.get("oculta"):
        return None
    ocupados = db.scalar(select(func.count(ItemTI.id)).where(ItemTI.projeto_id == prj.id, ItemTI.status == para,
                                                             ItemTI.tipo != "SUBTAREFA", ItemTI.id != i.id))
    if ocupados >= limite:
        if i.emergencial:
            return f"WIP de “{col['rotulo']}” excedido ({ocupados + 1}/{limite}) por item emergencial"
        raise RegraNegocio(f"Limite de trabalho em andamento de “{col['rotulo']}”: {limite}. Termine algo antes "
                           "de puxar outro item")
    return None


def mover(db: Session, ctx, i: ItemTI, para: str, comentario: str | None) -> ItemTI:
    prj = db.get(ProjetoTI, i.projeto_id)
    if prj.status in (m.ENCERRADO, m.CANCELADO, m.SUSPENSO):
        raise RegraNegocio("Projeto parado: o quadro não anda")
    if para != m.ITEM_CANCELADO:
        exigir_aprovado(prj)
    nota = []
    if para == m.ITEM_CANCELADO:
        if i.status == m.ITEM_PUBLICADO:
            raise RegraNegocio("Item publicado não é cancelado")
        if len((comentario or "").strip()) < 5:
            raise RegraNegocio("Informe o motivo do cancelamento")
    elif i.tipo in SEM_GATES and para == m.ITEM_PUBLICADO:
        if i.status != m.EM_DESENVOLVIMENTO:
            raise RegraNegocio("Conclua a partir do desenvolvimento")
        if len((comentario or "").strip()) < 10:
            raise RegraNegocio("Registre a conclusão (pelo menos 10 caracteres)")
        i.publicado_em = r.agora()
    elif para not in TRANSICOES.get(i.status, set()):
        raise RegraNegocio(f"De {i.status.lower().replace('_', ' ')} não vai para {para.lower().replace('_', ' ')}"
                           " (homologação e publicação têm ação própria)")
    else:
        avancando = m.COLUNAS.index(para) > m.COLUNAS.index(i.status)
        if i.bloqueado and avancando:
            raise RegraNegocio(f"Item bloqueado: {i.motivo_bloqueio or 'sem motivo informado'}")
        if avancando and i.status in (m.EM_DESENVOLVIMENTO, m.EM_REVISAO, m.EM_TESTES) and i.tipo not in SEM_GATES:
            esperada = _proxima_obrigatoria(prj, i.status)
            emergencia = i.emergencial and i.status == m.EM_TESTES and para == m.PRONTO_PUBLICAR
            if para != esperada and not emergencia:
                raise RegraNegocio(f"Próxima etapa obrigatória neste projeto: {r.wip_e_rotulos(db, prj)[esperada]['rotulo']}")
            if i.status == m.EM_REVISAO:
                rev = db.scalar(select(RevisaoCodigo).where(RevisaoCodigo.item_id == i.id)
                                .order_by(RevisaoCodigo.id.desc()).limit(1))
                if rev is None or rev.status != "APROVADA":
                    raise RegraNegocio("Precisa de revisão de código aprovada por outra pessoa")
            if i.status == m.EM_TESTES:
                casos = _casos_do_item(db, i)
                if not casos:
                    raise RegraNegocio("Ligue pelo menos um caso de teste ao item (ou aos requisitos dele)")
                falhas = [c.codigo for c in casos if ultimo_resultado(db, c.id, i.id) != "PASSOU"]
                if falhas:
                    raise RegraNegocio(f"Testes sem aprovação: {', '.join(falhas)}")
                if i.suite_teste_id:
                    from app.modules.administracao.models import SuiteTeste
                    if db.get(SuiteTeste, i.suite_teste_id).status != "APROVADA":
                        raise RegraNegocio("A suíte de teste ligada ainda não foi aprovada")
            if emergencia:
                if len((comentario or "").strip()) < 10:
                    raise RegraNegocio("Emergencial sem homologação: justifique (pelo menos 10 caracteres)")
                i.homologacao_dispensada = comentario.strip()[:300]
                nota.append("homologação dispensada (emergencial)")
        if para == m.EM_DESENVOLVIMENTO and avancando:
            if not i.responsavel_id or (i.tipo not in SEM_GATES and not i.esforco):
                raise RegraNegocio("Para começar, estime o esforço e indique o responsável")
            pend = _dependencias_pendentes(db, i)
            if pend:
                raise RegraNegocio("Depende de item ainda não pronto: " + ", ".join(f"#{x.id} {x.titulo}" for x in pend))
            i.iniciado_em = i.iniciado_em or r.agora()
            i.etapa_dev = i.etapa_dev or "DISCUSSAO"
        if para == m.ITEM_HOMOLOGACAO:
            if not (i.criterios_aceite or "").strip():
                raise RegraNegocio("Escreva os critérios de aceite antes da homologação")
            dod = definicao_pronto(db, prj)
            feitos = set(json.loads(i.pronto_confirmado or "[]"))
            faltam = [linha for k, linha in enumerate(dod) if k not in feitos]
            if faltam:
                raise RegraNegocio("Definição de Pronto incompleta: " + "; ".join(faltam))
            i.etapa_dev = "COMPARTILHAR"
        if para == m.EM_TESTES:
            i.etapa_dev = "TESTAR"
        if para == m.EM_DESENVOLVIMENTO and not avancando:
            i.etapa_dev = "CRIAR"  # ajustes: o teste ou a homologação devolveu
            if i.status in (m.ITEM_HOMOLOGACAO, m.PRONTO_PUBLICAR):
                i.aceito_por_id = i.aceito_em = None
        if avancando:
            aviso = _checar_wip(db, prj, i, para)
            if aviso:
                nota.append(aviso)
    texto = "; ".join(filter(None, [comentario] + nota)) or None
    r.historico(db, prj.coligada_id, "ITEM", i.id, i.status, para, ctx.usuario.id, texto)
    i.status = para
    if para == m.ITEM_HOMOLOGACAO:
        quem = quem_homologa(db, i)
        r.avisar(db, quem, f"Homologar: {i.titulo}", f"Item do projeto {prj.codigo} pronto para você testar e "
                 "aceitar (ou devolver com o motivo).", "/ti/homologacoes", "TI_ITEM", i.id)
    _projeto_acompanha(db, ctx, prj)
    dem.acompanhar(db, ctx, i.demanda_id)
    return i


def quem_homologa(db: Session, i: ItemTI) -> int | None:
    """Quem pediu homologa; sem demanda, o patrocinador; sem patrocinador, o PO."""
    if i.demanda_id:
        return db.get(DemandaTI, i.demanda_id).solicitante_id
    prj = db.get(ProjetoTI, i.projeto_id)
    return prj.patrocinador_id or prj.po_id


def bloquear(db: Session, ctx, i: ItemTI, bloqueado: bool, motivo: str | None) -> ItemTI:
    if bloqueado and len((motivo or "").strip()) < 5:
        raise RegraNegocio("Diga o que está impedindo o item")
    i.bloqueado, i.motivo_bloqueio = bloqueado, (motivo.strip()[:300] if bloqueado else None)
    i.bloqueado_em = r.agora() if bloqueado else None
    r.historico(db, _coligada(db, i), "ITEM", i.id, i.status, i.status, ctx.usuario.id,
                f"Bloqueado: {motivo}" if bloqueado else "Desbloqueado")
    if bloqueado:
        prj = db.get(ProjetoTI, i.projeto_id)
        for uid in {prj.scrum_master_id, prj.responsavel_id} - {ctx.usuario.id, None}:
            r.avisar(db, uid, f"Impedimento: {i.titulo}", motivo, f"/ti/projetos/{prj.id}", "TI_ITEM", i.id,
                     severidade="AVISO")
    return i


def homologar(db: Session, ctx, i: ItemTI, aprovado: bool, parecer: str | None) -> ItemTI:
    if i.status != m.ITEM_HOMOLOGACAO:
        raise RegraNegocio("O item não está em homologação")
    if i.responsavel_id == ctx.usuario.id:
        raise HTTPException(403, "Quem desenvolveu não homologa a própria entrega")
    if not (ctx.usuario.id == quem_homologa(db, i) or ctx.pode("TIP_HOMOLOGACAO", "aceitar") or ctx.usuario.admin):
        raise HTTPException(403, "A homologação é de quem pediu (ou da equipe de qualidade)")
    if i.suite_teste_id:
        from app.modules.administracao.models import SuiteTeste
        if db.get(SuiteTeste, i.suite_teste_id).status != "APROVADA":
            raise RegraNegocio("A suíte de teste ligada ainda não foi aprovada")
    if not aprovado and len((parecer or "").strip()) < 10:
        raise RegraNegocio("Diga o que falta (pelo menos 10 caracteres)")
    prj = db.get(ProjetoTI, i.projeto_id)
    para = m.PRONTO_PUBLICAR if aprovado else m.EM_DESENVOLVIMENTO
    r.historico(db, prj.coligada_id, "ITEM", i.id, i.status, para, ctx.usuario.id,
                ("Aceito: " if aprovado else "Devolvido: ") + (parecer or ""))
    i.status, i.parecer_aceite = para, parecer
    if aprovado:
        i.aceito_por_id, i.aceito_em = ctx.usuario.id, r.agora()
    else:
        i.etapa_dev = "CRIAR"
        r.avisar(db, i.responsavel_id, f"Devolvido: {i.titulo}", parecer.strip(), f"/ti/projetos/{prj.id}", "TI_ITEM", i.id)
    _projeto_acompanha(db, ctx, prj)
    dem.acompanhar(db, ctx, i.demanda_id)
    return i


def publicar(db: Session, ctx, i: ItemTI, release_id: int | None, mudanca_id: int | None) -> ItemTI:
    """Publicado só com prova: release implantada ou mudança implantada, da administração técnica."""
    if i.status != m.PRONTO_PUBLICAR:
        raise RegraNegocio("Só item aceito (pronto para publicar) é publicado")
    from app.modules.administracao.models import Mudanca, Release
    release_id, mudanca_id = release_id or i.release_id, mudanca_id or i.mudanca_id
    if not (release_id or mudanca_id):
        raise RegraNegocio("Informe a release ou a mudança que levou o item para produção")
    if release_id:
        rel = db.get(Release, release_id)
        if rel is None or rel.status != "IMPLANTADA":
            raise RegraNegocio("A release precisa estar implantada")
        i.release_id = release_id
    if mudanca_id:
        mu = db.get(Mudanca, mudanca_id)
        if mu is None or mu.status not in ("IMPLANTADA", "ENCERRADA"):
            raise RegraNegocio("A mudança precisa estar implantada")
        i.mudanca_id = mudanca_id
    prj = db.get(ProjetoTI, i.projeto_id)
    r.historico(db, prj.coligada_id, "ITEM", i.id, i.status, m.ITEM_PUBLICADO, ctx.usuario.id)
    i.status, i.publicado_em = m.ITEM_PUBLICADO, r.agora()
    _projeto_acompanha(db, ctx, prj)
    dem.acompanhar(db, ctx, i.demanda_id)
    return i


def ligar_dependencia(db: Session, ctx, i: ItemTI, depende_de_id: int) -> None:
    outro = item(db, ctx, depende_de_id)
    if outro.id == i.id:
        raise RegraNegocio("O item não depende de si mesmo")
    # ciclo: o outro (direta ou indiretamente) já depende deste?
    visitar, vistos = [outro.id], set()
    while visitar:
        k = visitar.pop()
        if k == i.id:
            raise RegraNegocio("Essa dependência criaria um ciclo")
        if k in vistos:
            continue
        vistos.add(k)
        visitar += list(db.scalars(select(DependenciaTI.depende_de_id).where(DependenciaTI.item_id == k)))
    if not db.scalar(select(DependenciaTI.id).where(DependenciaTI.item_id == i.id, DependenciaTI.depende_de_id == outro.id)):
        db.add(DependenciaTI(item_id=i.id, depende_de_id=outro.id))


def apontar(db: Session, ctx, dados: dict) -> ApontamentoTI:
    if dados.get("item_id"):
        item(db, ctx, dados["item_id"])
    if not (0 < dados["horas"] <= 16):
        raise RegraNegocio("Horas por apontamento: de 0,25 a 16")
    if dados["data"] > r.data_hoje():
        raise RegraNegocio("Não se aponta hora no futuro")
    a = ApontamentoTI(coligada_id=ctx.coligada.id, usuario_id=ctx.usuario.id, **dados)
    db.add(a)
    db.flush()
    return a


# ---- sprints ------------------------------------------------------------------------------------------------------

def criar_iteracao(db: Session, ctx, prj: ProjetoTI, dados: dict) -> IteracaoTI:
    if prj.status in (m.ENCERRADO, m.CANCELADO):
        raise RegraNegocio("Projeto encerrado")
    if dados["fim"] < dados["inicio"]:
        raise RegraNegocio("O fim da sprint é antes do início")
    cfg = r.configuracao(db, prj.coligada_id)
    if (dados["fim"] - dados["inicio"]).days + 1 > cfg.sprint_max_dias:
        raise RegraNegocio(f"Sprint de até {cfg.sprint_max_dias} dias (Scrum: ciclo de até 1 mês)")
    it = IteracaoTI(projeto_id=prj.id, status=m.PLANEJADA, **dados)
    if it.capacidade_horas is None:
        it.capacidade_horas = capacidade_horas(db, prj, dados["inicio"], dados["fim"])
    db.add(it)
    db.flush()
    r.historico(db, prj.coligada_id, "ITERACAO", it.id, None, m.PLANEJADA, ctx.usuario.id)
    return it


def capacidade_horas(db: Session, prj: ProjetoTI, inicio: date, fim: date) -> float:
    """Horas do time no período (dias úteis × horas da semana ÷ 5), contando cada pessoa uma vez."""
    dias = sum(1 for k in range((fim - inicio).days + 1) if (inicio + timedelta(days=k)).weekday() < 5)
    por_pessoa: dict[int, int] = {}
    for mb in db.scalars(select(MembroProjeto).where(MembroProjeto.projeto_id == prj.id)):
        if mb.papel in ("DEV", "QA", "TECH_LEAD", "ANALISTA"):
            por_pessoa[mb.usuario_id] = max(por_pessoa.get(mb.usuario_id, 0), mb.horas_semana)
    return round(sum(h / 5 * dias for h in por_pessoa.values()), 1)


def velocidade(db: Session, prj: ProjetoTI, ultimas: int = 3) -> float | None:
    feitas = list(db.scalars(select(IteracaoTI.pontos_entregues).where(
        IteracaoTI.projeto_id == prj.id, IteracaoTI.status == m.ITERACAO_ENCERRADA)
        .order_by(IteracaoTI.fim.desc()).limit(ultimas)))
    feitas = [x for x in feitas if x is not None]
    return round(sum(feitas) / len(feitas), 1) if feitas else None


def sugerir_sprint(db: Session, ctx, it: IteracaoTI) -> dict:
    """Planejamento: a fila equilibrada do backlog até a capacidade (pontos), pulando bloqueados e dependentes."""
    prj = db.get(ProjetoTI, it.projeto_id)
    ja = list(db.scalars(select(ItemTI).where(ItemTI.iteracao_id == it.id, ItemTI.status != m.ITEM_CANCELADO)))
    usado = sum(i.esforco or 0 for i in ja)
    capacidade = it.capacidade_pontos or velocidade(db, prj) or 20
    backlog = list(db.scalars(select(ItemTI).where(ItemTI.projeto_id == prj.id, ItemTI.iteracao_id.is_(None),
                                                   ItemTI.status.in_((m.BACKLOG, m.PRONTO_FAZER)),
                                                   ItemTI.tipo != "SUBTAREFA")))
    por_id = {i.id: i for i in backlog}
    sugestao, fora = [], []
    for linha in r.fila_equilibrada(db, prj.coligada_id, backlog):
        i = por_id[linha["item_id"]]
        motivo = None
        if i.bloqueado:
            motivo = "bloqueado"
        elif _dependencias_pendentes(db, i):
            motivo = "depende de item não pronto"
        elif not i.esforco:
            motivo = "sem estimativa"
        elif usado + i.esforco > capacidade:
            motivo = "não cabe na capacidade"
        if motivo:
            fora.append({**linha, "titulo": i.titulo, "esforco": i.esforco, "fora_por": motivo})
            continue
        usado += i.esforco
        sugestao.append({**linha, "titulo": i.titulo, "esforco": i.esforco})
    return {"capacidade_pontos": capacidade, "ja_na_sprint": sum(i.esforco or 0 for i in ja), "total_sugerido": usado,
            "velocidade_media": velocidade(db, prj), "sugeridos": sugestao, "fora": fora}


def iniciar_iteracao(db: Session, ctx, it: IteracaoTI) -> IteracaoTI:
    if it.status != m.PLANEJADA:
        raise RegraNegocio("Só sprint planejada é iniciada")
    if not (it.objetivo or "").strip():
        raise RegraNegocio("Defina a Meta da Sprint antes de iniciar")
    if db.scalar(select(IteracaoTI.id).where(IteracaoTI.projeto_id == it.projeto_id,
                                              IteracaoTI.status == m.ITERACAO_ANDAMENTO)):
        raise RegraNegocio("Já há uma sprint em andamento neste projeto")
    itens = list(db.scalars(select(ItemTI).where(ItemTI.iteracao_id == it.id, ItemTI.status != m.ITEM_CANCELADO)))
    if not itens:
        raise RegraNegocio("Escolha os itens do Sprint Backlog antes de iniciar")
    prj = db.get(ProjetoTI, it.projeto_id)
    exigir_aprovado(prj)
    it.pontos_comprometidos = sum(i.esforco or 0 for i in itens)
    for i in itens:  # entram no Sprint Backlog
        if i.status == m.BACKLOG:
            r.historico(db, prj.coligada_id, "ITEM", i.id, i.status, m.PRONTO_FAZER, ctx.usuario.id, f"Entrou em {it.nome}")
            i.status = m.PRONTO_FAZER
    r.historico(db, prj.coligada_id, "ITERACAO", it.id, it.status, m.ITERACAO_ANDAMENTO, ctx.usuario.id, it.objetivo)
    it.status = m.ITERACAO_ANDAMENTO
    return it


def encerrar_iteracao(db: Session, ctx, it: IteracaoTI, meta_atingida: bool | None) -> dict:
    """Encerra: o que não ficou pronto volta ao backlog (a próxima sprint replaneja)."""
    if it.status != m.ITERACAO_ANDAMENTO:
        raise RegraNegocio("Só sprint em andamento é encerrada")
    itens = list(db.scalars(select(ItemTI).where(ItemTI.iteracao_id == it.id)))
    feitos = [i for i in itens if i.status in m.FEITO]
    sobra = [i for i in itens if i not in feitos and i.status != m.ITEM_CANCELADO]
    prj = db.get(ProjetoTI, it.projeto_id)
    for i in sobra:
        i.iteracao_id = None
        r.historico(db, prj.coligada_id, "ITEM", i.id, i.status, i.status, ctx.usuario.id, f"Não coube em {it.nome}")
    it.pontos_entregues = sum(i.esforco or 0 for i in feitos)
    it.meta_atingida = meta_atingida
    r.historico(db, prj.coligada_id, "ITERACAO", it.id, it.status, m.ITERACAO_ENCERRADA, ctx.usuario.id)
    it.status, it.encerrada_em = m.ITERACAO_ENCERRADA, r.agora()
    return {"entregues": len(feitos), "pontos_entregues": it.pontos_entregues, "voltaram_ao_backlog": len(sobra),
            "pontos_comprometidos": it.pontos_comprometidos}


def burndown(db: Session, it: IteracaoTI) -> list[dict]:
    """Pontos que faltam por dia: comprometido − pronto até aquele dia (pelo histórico)."""
    from app.modules.ti_projetos.models import HistoricoTI
    itens = list(db.scalars(select(ItemTI).where(ItemTI.iteracao_id == it.id, ItemTI.status != m.ITEM_CANCELADO)))
    total = it.pontos_comprometidos or sum(i.esforco or 0 for i in itens)
    pronto_em: dict[int, date] = {}
    for i in itens:
        if i.status in m.FEITO:
            h = db.scalar(select(HistoricoTI.em).where(HistoricoTI.entidade == "ITEM", HistoricoTI.entidade_id == i.id,
                                                       HistoricoTI.para.in_(m.FEITO)).order_by(HistoricoTI.id).limit(1))
            pronto_em[i.id] = (h or r.agora()).date()
    dias = (it.fim - it.inicio).days
    fim_real = min(it.fim, r.data_hoje())
    saida = []
    for k in range(dias + 1):
        dia = it.inicio + timedelta(days=k)
        ideal = round(total - total * k / dias, 1) if dias else 0
        real = None if dia > fim_real else total - sum(i.esforco or 0 for i in itens if pronto_em.get(i.id) and
                                                       pronto_em[i.id] <= dia)
        saida.append({"dia": dia, "ideal": ideal, "restante": real})
    return saida


# ---- cerimônias ----------------------------------------------------------------------------------------------------

TIMEBOX_MIN = {"PLANEJAMENTO": 480, "DAILY": 15, "REVISAO": 240, "RETROSPECTIVA": 180}


def registrar_cerimonia(db: Session, ctx, dados: dict) -> CerimoniaTI:
    tipo = dados["tipo"]
    if tipo not in m.CERIMONIAS:
        raise RegraNegocio("Cerimônia inválida")
    it = iteracao(db, ctx, dados["iteracao_id"]) if dados.get("iteracao_id") else None
    if it is None:
        raise RegraNegocio("Esta cerimônia é de uma sprint")
    limite = TIMEBOX_MIN[tipo]
    if it is not None and tipo != "DAILY":  # sprints menores que 1 mês: timebox proporcional
        limite = max(30, round(limite * min(1, ((it.fim - it.inicio).days + 1) / 30)))
    if dados["duracao_min"] > limite:
        raise RegraNegocio(f"Timebox de {tipo.lower()}: até {limite} minutos")
    c = CerimoniaTI(coligada_id=ctx.coligada.id, projeto_id=it.projeto_id if it else dados.get("projeto_id"),
                    iteracao_id=it.id if it else None, tipo=tipo, data=dados["data"], duracao_min=dados["duracao_min"],
                    participantes=dados.get("participantes"), notas=dados.get("notas"),
                    impedimentos=dados.get("impedimentos"), registrado_por_id=ctx.usuario.id)
    db.add(c)
    db.flush()
    prj = db.get(ProjetoTI, c.projeto_id) if c.projeto_id else None
    # revisão: o feedback vira item no Product Backlog
    for texto in dados.get("feedbacks") or []:
        if prj and (texto or "").strip():
            criar_item(db, ctx, prj, {"tipo": "HISTORIA", "titulo": texto.strip()[:150],
                                      "descricao": f"Feedback da revisão de {it.nome if it else ''} ({c.data:%d/%m/%Y})"})
    # retrospectiva: as melhorias viram ações acompanhadas
    for acao in dados.get("acoes") or []:
        if (acao.get("descricao") or "").strip():
            _usuario_existe(db, acao.get("responsavel_id"))
            db.add(AcaoMelhoria(cerimonia_id=c.id, descricao=acao["descricao"].strip()[:300],
                                responsavel_id=acao.get("responsavel_id"), prazo=acao.get("prazo")))
    if tipo == "PLANEJAMENTO" and it is not None and dados.get("meta"):
        it.objetivo = dados["meta"][:300]
    return c


# ---- releases -----------------------------------------------------------------------------------------------------

def criar_pacote_release(db: Session, ctx, dados: dict) -> dict:
    """Monta a release na administração técnica com os itens prontos (a aprovação e a implantação seguem lá)."""
    from app.modules.administracao.models import ItemRelease, Release
    itens = [item(db, ctx, k) for k in dados["item_ids"]]
    if not itens:
        raise RegraNegocio("Escolha os itens da release")
    nao_prontos = [f"#{i.id}" for i in itens if i.status != m.PRONTO_PUBLICAR]
    if nao_prontos:
        raise RegraNegocio("Só entram itens aceitos (prontos para publicar): " + ", ".join(nao_prontos))
    if not (dados.get("plano_rollback") or "").strip():
        raise RegraNegocio("Toda release precisa de plano de rollback")
    if db.scalar(select(Release.id).where(Release.release == dados["release"],
                                          Release.ambiente_destino == dados["ambiente_destino"])):
        raise RegraNegocio("Já existe essa release nesse ambiente")
    rel = Release(release=dados["release"], commit_hash=dados["commit_hash"], ambiente_destino=dados["ambiente_destino"],
                  plano_rollback=dados["plano_rollback"], checklist_migracao=dados.get("checklist_migracao"),
                  data_implantacao=dados.get("data_implantacao"), solicitante_id=ctx.usuario.id, status="PLANEJADA",
                  observacao="Montada pela Engenharia de Sistemas")
    db.add(rel)
    db.flush()
    for i in itens:
        dmd = db.get(DemandaTI, i.demanda_id) if i.demanda_id else None
        db.add(ItemRelease(release_id=rel.id, item=f"#{i.id} {i.titulo}"[:200], ticket=(dmd.numero if dmd else f"ITEM-{i.id}"),
                           tipo="CORRECAO" if i.tipo in ("BUG", "DEFEITO", "INCIDENTE") else "FUNCAO"))
        i.release_id = rel.id
        r.historico(db, _coligada(db, i), "ITEM", i.id, i.status, i.status, ctx.usuario.id, f"Na release {rel.release}")
    return {"release_id": rel.id, "release": rel.release, "itens": len(itens), "status": rel.status}


def sincronizar_release(db: Session, ctx, release_id: int) -> dict:
    """Release implantada: publica os itens dela. Revertida: os publicados voltam a prontos para publicar."""
    from app.modules.administracao.models import Release
    rel = db.get(Release, release_id)
    if rel is None:
        raise r.nao_encontrado("Release")
    itens = [i for i in db.scalars(select(ItemTI).where(ItemTI.release_id == rel.id))
             if da_empresa(db, ctx, i.projeto_id)]
    publicados = revertidos = 0
    if rel.status == "IMPLANTADA":
        for i in itens:
            if i.status == m.PRONTO_PUBLICAR:
                publicar(db, ctx, i, rel.id, None)
                publicados += 1
    elif rel.status == "REVERTIDA":
        for i in itens:
            if i.status == m.ITEM_PUBLICADO:
                r.historico(db, ctx.coligada.id, "ITEM", i.id, i.status, m.PRONTO_PUBLICAR, ctx.usuario.id,
                            f"Release {rel.release} revertida (rollback)")
                i.status, i.publicado_em = m.PRONTO_PUBLICAR, None
                revertidos += 1
                _projeto_acompanha(db, ctx, db.get(ProjetoTI, i.projeto_id))
                dem.acompanhar(db, ctx, i.demanda_id)
    else:
        raise RegraNegocio(f"Release {rel.status.lower()}: aprove e implante na administração técnica primeiro")
    return {"release": rel.release, "status": rel.status, "publicados": publicados, "revertidos": revertidos}
