"""Governança do projeto: mudança de escopo com análise de impacto (ERP-0240), riscos e impedimentos (ERP-0241),
entrega e aceite com termo (ERP-0242) e encerramento com resultado final e lições aprendidas (ERP-0243)."""
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.core.models import Usuario
from app.modules.projetos import service as prj
from app.modules.projetos.models import (
    Alocacao, Apontamento, Atividade, Checkpoint, ConsumoMaterial, Despesa, Encerramento, Entrega, EntregaRessalva, Licao,
    Medicao, Mudanca, MudancaItem, PlanoRisco, Projeto, Risco,
)


# ---- mudança de escopo (ERP-0240) -------------------------------------------------------------

def salvar_mudanca(db: Session, projeto: Projeto, dados, usuario_id: int, m: Mudanca | None = None) -> Mudanca:
    prj.exigir_editavel(projeto)
    if m is not None and m.status != "RASCUNHO":
        raise RegraNegocio("Só mudança em rascunho pode ser alterada")
    for i in dados.itens:
        prj.atividade_do_projeto(db, projeto, i.atividade_id)
    novo = m is None
    if novo:
        m = Mudanca(projeto_id=projeto.id, numero=prj.numero(db, projeto, "MUD"), status="RASCUNHO",
                    criado_por=usuario_id)
        db.add(m)
    for campo in ("solicitante", "descricao", "justificativa", "risco", "aprovacao_patrocinador"):
        setattr(m, campo, getattr(dados, campo))
    m.itens.clear()
    db.flush()
    m.itens.extend(MudancaItem(**i.model_dump()) for i in dados.itens)
    m.impacto_custo = q(sum((i.custo_delta for i in dados.itens), ZERO))
    m.impacto_prazo = sum(i.prazo_delta for i in dados.itens)
    db.flush()
    prj.evento(db, projeto.id, "MUDANCA", m.id, "Incluída" if novo else "Alterada",
               f"Mudança {m.numero}: custo {m.impacto_custo:+}, prazo {m.impacto_prazo:+} dia(s)")
    return m


def analise_impacto(db: Session, projeto: Projeto, m: Mudanca) -> dict:
    c = prj.custos(db, projeto)
    orc_atual = q(projeto.orcamento) if m.status != "APROVADA" else q(m.orcamento_anterior)
    fim_atual = projeto.fim_previsto if m.status != "APROVADA" else m.fim_anterior
    orc_novo = q(orc_atual + m.impacto_custo)
    fim_novo = fim_atual + timedelta(days=m.impacto_prazo)
    receita = q(projeto.valor_contratado)
    alertas = []
    if orc_novo < q(c["realizado"] + c["comprometido"]):
        alertas.append(f"Orçamento resultante ({orc_novo}) abaixo do custo realizado + comprometido "
                       f"({q(c['realizado'] + c['comprometido'])})")
    if receita and orc_novo > receita:
        alertas.append(f"Orçamento resultante ({orc_novo}) supera a receita contratada ({receita}): margem negativa")
    if fim_novo < projeto.data_inicio:
        alertas.append("Fim previsto resultante anterior ao início do projeto")
    itens = []
    for i in m.itens:
        atv = db.get(Atividade, i.atividade_id) if i.atividade_id else None
        itens.append({"entregavel": i.entregavel, "atividade": atv.codigo if atv else None,
                      "custo_atual": q(atv.custo_previsto) if atv else None, "custo_delta": i.custo_delta,
                      "prazo_delta": i.prazo_delta})
    return {"mudanca_id": m.id, "orcamento_atual": orc_atual, "orcamento_novo": orc_novo,
            "variacao_orcamento_percentual": q(m.impacto_custo * 100 / orc_atual) if orc_atual else None,
            "fim_atual": fim_atual, "fim_novo": fim_novo, "impacto_custo": m.impacto_custo,
            "impacto_prazo": m.impacto_prazo, "realizado": c["realizado"], "comprometido": c["comprometido"],
            "margem_atual": q(receita - orc_atual), "margem_nova": q(receita - orc_novo),
            "itens": itens, "alertas": alertas,
            "pode_aprovar": all("margem negativa" in a for a in alertas)}  # margem negativa só alerta


def submeter_mudanca(db: Session, projeto: Projeto, m: Mudanca) -> Mudanca:
    prj.exigir_editavel(projeto)
    if m.status != "RASCUNHO":
        raise RegraNegocio("Só mudança em rascunho pode ser submetida")
    m.status = "EM_ANALISE"
    prj.evento(db, projeto.id, "MUDANCA", m.id, "Submetida", f"Mudança {m.numero} em análise de impacto")
    db.flush()
    return m


def aprovar_mudanca(db: Session, projeto: Projeto, m: Mudanca, usuario_id: int) -> Mudanca:
    prj.exigir_editavel(projeto)
    if m.status != "EM_ANALISE":
        raise RegraNegocio("Só mudança em análise pode ser aprovada")
    if not (m.aprovacao_patrocinador or "").strip():
        raise RegraNegocio("Registre a aprovação do patrocinador antes de aprovar a mudança")
    prj.exigir_segregacao(m.criado_por, usuario_id, "a mudança de escopo")
    analise = analise_impacto(db, projeto, m)
    if analise["orcamento_novo"] <= 0:
        raise RegraNegocio("Orçamento resultante deve ser positivo")
    bloqueios = [a for a in analise["alertas"] if "margem negativa" not in a]
    if bloqueios:
        raise RegraNegocio(f"Mudança não pode ser aprovada: {bloqueios[0]}")
    m.orcamento_anterior, m.fim_anterior = projeto.orcamento, projeto.fim_previsto
    projeto.orcamento = analise["orcamento_novo"]
    projeto.fim_previsto = analise["fim_novo"]
    for i in m.itens:
        if i.atividade_id:
            atv = db.get(Atividade, i.atividade_id)
            atv.custo_previsto = max(ZERO, q(atv.custo_previsto + i.custo_delta))
            if atv.fim_previsto is not None and i.prazo_delta:
                atv.fim_previsto = max(atv.inicio_previsto, atv.fim_previsto + timedelta(days=i.prazo_delta))
    m.status, m.aprovador_id = "APROVADA", usuario_id
    prj.evento(db, projeto.id, "MUDANCA", m.id, "Aprovada",
               f"Mudança {m.numero}: orçamento {q(m.orcamento_anterior)} → {q(projeto.orcamento)}, "
               f"fim {m.fim_anterior:%d/%m/%Y} → {projeto.fim_previsto:%d/%m/%Y}")
    prj.evento(db, projeto.id, "PROJETO", projeto.id, "Escopo alterado", f"Pela mudança {m.numero}")
    db.flush()
    return m


def encerrar_mudanca(db: Session, projeto: Projeto, m: Mudanca, status: str, motivo: str) -> Mudanca:
    origem = ("EM_ANALISE",) if status == "REPROVADA" else ("RASCUNHO", "EM_ANALISE")
    if m.status not in origem:
        raise RegraNegocio(f"Mudança {m.status.lower().replace('_', ' ')} não pode ser "
                           f"{'reprovada' if status == 'REPROVADA' else 'cancelada'}")
    m.status, m.motivo = status, motivo
    prj.evento(db, projeto.id, "MUDANCA", m.id, status.capitalize(), motivo)
    db.flush()
    return m


# ---- riscos e impedimentos (ERP-0241) -----------------------------------------------------------

def salvar_risco(db: Session, projeto: Projeto, dados, r: Risco | None = None) -> Risco:
    prj.exigir_editavel(projeto)
    if r is not None and r.status not in ("ABERTO", "EM_TRATAMENTO"):
        raise RegraNegocio("Risco mitigado ou encerrado não pode ser alterado")
    prj.usuario(db, dados.responsavel_id, "Responsável pela ação")
    for p in dados.planos:
        prj.usuario(db, p.responsavel_id, "Responsável da ação do plano")
        if p.concluido and not (p.evidencia or "").strip():
            raise RegraNegocio(f"Ação '{p.acao}' concluída exige evidência")
    novo = r is None
    if novo:
        r = Risco(projeto_id=projeto.id, numero=prj.numero(db, projeto, "RSC"), status="ABERTO")
        db.add(r)
    for campo, valor in dados.model_dump(exclude={"projeto_id", "planos"}).items():
        setattr(r, campo, valor)
    r.exposicao = dados.probabilidade * dados.impacto
    r.planos.clear()
    db.flush()
    r.planos.extend(PlanoRisco(**p.model_dump()) for p in dados.planos)
    db.flush()
    alto = r.exposicao >= prj.parametros(db, projeto.coligada_id).limite_risco_alto
    prj.evento(db, projeto.id, "RISCO", r.id, "Incluído" if novo else "Alterado",
               f"{r.tipo.capitalize()} {r.numero}: exposição {r.exposicao}{' (alto)' if alto else ''}")
    return r


def tratar_risco(db: Session, projeto: Projeto, r: Risco) -> Risco:
    if r.status != "ABERTO":
        raise RegraNegocio("Só risco aberto entra em tratamento")
    if not r.planos:
        raise RegraNegocio("Inclua ao menos uma ação no plano de resposta")
    r.status = "EM_TRATAMENTO"
    prj.evento(db, projeto.id, "RISCO", r.id, "Em tratamento", f"{len(r.planos)} ação(ões) no plano")
    db.flush()
    return r


def encerrar_risco(db: Session, projeto: Projeto, r: Risco, status: str, motivo: str) -> Risco:
    if r.status not in ("ABERTO", "EM_TRATAMENTO"):
        raise RegraNegocio("Risco já mitigado ou encerrado")
    if status == "MITIGADO":
        if r.status != "EM_TRATAMENTO":
            raise RegraNegocio("Só risco em tratamento pode ser dado como mitigado")
        pendentes = [p.acao for p in r.planos if not p.concluido]
        if pendentes:
            raise RegraNegocio(f"Há ações do plano em aberto: {', '.join(pendentes)}")
    r.status, r.motivo = status, motivo
    prj.evento(db, projeto.id, "RISCO", r.id, status.capitalize(), motivo)
    db.flush()
    return r


# ---- entrega e aceite (ERP-0242) ------------------------------------------------------------

def salvar_entrega(db: Session, projeto: Projeto, dados, e: Entrega | None = None) -> Entrega:
    prj.exigir_editavel(projeto)
    if e is not None and e.status not in ("RASCUNHO", "RECUSADA"):
        raise RegraNegocio("Só entrega em rascunho ou recusada pode ser alterada")
    if e is not None and e.status == "RECUSADA" and dados.versao.strip() == e.versao:
        raise RegraNegocio("Informe uma nova versão para reapresentar a entrega recusada")
    prj.atividade_do_projeto(db, projeto, dados.atividade_id, "Entregável da EAP")
    prj.usuario(db, dados.responsavel_entrega_id, "Responsável pela entrega")
    if dados.data_entrega < projeto.data_inicio:
        raise RegraNegocio("Data de entrega anterior ao início do projeto")
    novo = e is None
    if novo:
        e = Entrega(projeto_id=projeto.id, numero=prj.numero(db, projeto, "ENT"))
        db.add(e)
    for campo, valor in dados.model_dump(exclude={"projeto_id", "checkpoints"}).items():
        setattr(e, campo, valor)
    e.versao = dados.versao.strip()
    e.status, e.motivo = "RASCUNHO", None
    e.checkpoints.clear()
    db.flush()
    e.checkpoints.extend(Checkpoint(**c.model_dump()) for c in dados.checkpoints)
    db.flush()
    prj.evento(db, projeto.id, "ENTREGA", e.id, "Incluída" if novo else "Alterada", f"{e.entregavel} v{e.versao}")
    return e


def registrar_entrega(db: Session, projeto: Projeto, e: Entrega) -> Entrega:
    prj.exigir_em_andamento(projeto, "Registrar entrega")
    if e.status != "RASCUNHO":
        raise RegraNegocio("Só entrega em rascunho pode ser registrada")
    if any(not c.evidencia.strip() for c in e.checkpoints):
        raise RegraNegocio("Todo checkpoint precisa de evidência")
    e.status = "ENTREGUE"
    prj.evento(db, projeto.id, "ENTREGA", e.id, "Entregue", f"{e.entregavel} v{e.versao} para aceite de {e.aceitador}")
    db.flush()
    return e


def aceitar_entrega(db: Session, projeto: Projeto, e: Entrega, dados) -> Entrega:
    if e.status != "ENTREGUE":
        raise RegraNegocio("Só entrega registrada pode ser aceita")
    por_id = {c.id: c for c in e.checkpoints}
    for r in dados.resultados:
        if r.id not in por_id:
            raise RegraNegocio("Checkpoint não pertence à entrega")
        por_id[r.id].resultado = r.resultado
    e.termo_assinado = dados.termo_assinado or e.termo_assinado
    if dados.pendencias is not None:
        e.pendencias = dados.pendencias
    if not (e.termo_assinado or "").strip():
        raise RegraNegocio("Termo de entrega assinado é obrigatório para o aceite")
    from app.modules.projetos.extensoes import exigir_aceite_tecnico
    exigir_aceite_tecnico(db, e)  # com arquivo versionado, o aceite técnico da última versão vem antes do cliente
    falhas = [c.criterio for c in e.checkpoints if c.resultado != "CONFORME"]
    if falhas and not dados.com_ressalva:
        raise RegraNegocio(f"Checkpoint não conforme ou pendente ({', '.join(falhas)}): aceite só com ressalva")
    ressalvas = list(getattr(dados, "ressalvas", None) or [])  # claude-2 — V10 B2 (V10-PROJ-05)
    if dados.com_ressalva and not ressalvas and not (e.pendencias or "").strip():
        raise RegraNegocio("Aceite com ressalva exige a descrição das pendências")
    if ressalvas and not dados.com_ressalva:
        raise RegraNegocio("Ressalvas só valem no aceite com ressalva")
    e.status = "ACEITA_COM_RESSALVA" if dados.com_ressalva else "ACEITA"
    e.data_aceite = dados.data or date.today()
    if e.data_aceite < e.data_entrega:
        raise RegraNegocio("Data do aceite anterior à data da entrega")
    if dados.com_ressalva:
        _registrar_ressalvas(db, projeto, e, ressalvas)
    prj.evento(db, projeto.id, "ENTREGA", e.id, "Aceita", f"{e.entregavel} v{e.versao} por {e.aceitador}"
               + (f" com ressalvas: {e.pendencias}" if dados.com_ressalva else ""))
    db.flush()
    return e


def _registrar_ressalvas(db: Session, projeto: Projeto, e: Entrega, itens: list) -> None:
    """Punch list: cada ressalva tem prazo e responsável e, ao aceitar, vira chamado no pós-venda do cliente."""
    if not itens:  # aceite antigo só com texto livre: uma ressalva única, prazo padrão de 30 dias
        itens = [type("R", (), {"descricao": e.pendencias.strip()[:255], "responsavel_id": None,
                                "prazo": e.data_aceite + timedelta(days=30)})()]
    for i in itens:
        if i.prazo < e.data_aceite:
            raise RegraNegocio("Prazo da ressalva anterior à data do aceite")
        if i.responsavel_id is not None and db.get(Usuario, i.responsavel_id) is None:
            raise RegraNegocio("Responsável da ressalva não encontrado")
    if not (e.pendencias or "").strip():
        e.pendencias = "; ".join(i.descricao for i in itens)
    for i in itens:
        r = EntregaRessalva(entrega_id=e.id, descricao=i.descricao, responsavel_id=i.responsavel_id, prazo=i.prazo)
        db.add(r)
        db.flush()
        transferir_ressalva(db, projeto, e, r)


def transferir_ressalva(db: Session, projeto: Projeto, e: Entrega, r: EntregaRessalva) -> EntregaRessalva:
    """Abre o chamado de pós-venda da ressalva (cliente e filial do projeto). Sem cliente no projeto não há destino."""
    if r.chamado_id:
        return r
    if r.estado != "ABERTA":
        raise RegraNegocio("Só ressalva aberta pode ser transferida")
    if not projeto.cliente_id:
        raise RegraNegocio("O projeto não tem cliente: sem destino no pós-venda")
    from app.modules.servicos import service as srv
    from app.modules.servicos.models import Chamado
    c = Chamado(coligada_id=projeto.coligada_id, filial_id=projeto.filial_id, cliente_id=projeto.cliente_id,
                canal="PRESENCIAL", assunto=f"Ressalva do aceite — {projeto.codigo}"[:120],
                descricao=f"Projeto {projeto.codigo} ({projeto.nome}), entrega {e.entregavel} v{e.versao}: {r.descricao}. "
                          f"Prazo combinado: {r.prazo:%d/%m/%Y}.", prioridade="MEDIA", responsavel_id=r.responsavel_id)
    try:
        with db.begin_nested():
            srv.abrir_chamado(db, c)
    except RegraNegocio as erro:
        prj.evento(db, projeto.id, "ENTREGA", e.id, "Ressalva sem chamado", f"{r.descricao}: {erro}")
        return r
    r.chamado_id = c.id
    prj.evento(db, projeto.id, "ENTREGA", e.id, "Ressalva transferida", f"{r.descricao} → chamado {c.numero}")
    db.flush()
    return r


def resolver_ressalva(db: Session, projeto: Projeto, e: Entrega, r: EntregaRessalva) -> EntregaRessalva:
    if r.estado != "ABERTA":
        raise RegraNegocio("Só ressalva aberta pode ser resolvida")
    r.estado, r.resolvida_em = "RESOLVIDA", date.today()
    prj.evento(db, projeto.id, "ENTREGA", e.id, "Ressalva resolvida", r.descricao)
    db.flush()
    return r


def recusar_entrega(db: Session, projeto: Projeto, e: Entrega, motivo: str) -> Entrega:
    if e.status != "ENTREGUE":
        raise RegraNegocio("Só entrega registrada pode ser recusada")
    e.status, e.motivo = "RECUSADA", motivo
    prj.evento(db, projeto.id, "ENTREGA", e.id, "Recusada", motivo)
    db.flush()
    return e


def cancelar_entrega(db: Session, projeto: Projeto, e: Entrega, motivo: str) -> Entrega:
    if e.status not in ("RASCUNHO", "RECUSADA"):
        raise RegraNegocio("Só entrega em rascunho ou recusada pode ser cancelada")
    e.status, e.motivo = "CANCELADA", motivo
    prj.evento(db, projeto.id, "ENTREGA", e.id, "Cancelada", motivo)
    db.flush()
    return e


def termo_entrega(db: Session, projeto: Projeto, e: Entrega) -> dict:
    responsavel = db.get(Usuario, e.responsavel_entrega_id)
    linhas = [f"TERMO DE ENTREGA E ACEITE Nº {e.numero}",
              f"Projeto: {projeto.codigo} — {projeto.nome}",
              f"Entregável: {e.entregavel} (versão {e.versao})",
              f"Data da entrega: {e.data_entrega:%d/%m/%Y}",
              f"Responsável pela entrega: {responsavel.nome if responsavel else '—'}",
              f"Aceitador: {e.aceitador}",
              f"Critério de aceite: {e.criterio_aceite}", "", "Checkpoints:"]
    linhas += [f"  [{c.resultado}] {c.criterio} — evidência: {c.evidencia}" for c in e.checkpoints]
    if e.pendencias:
        linhas += ["", f"Pendências/ressalvas: {e.pendencias}"]
    situacao = {"ACEITA": "ACEITO", "ACEITA_COM_RESSALVA": "ACEITO COM RESSALVAS"}.get(e.status, e.status)
    linhas += ["", f"Situação: {situacao}" + (f" em {e.data_aceite:%d/%m/%Y}" if e.data_aceite else ""),
               f"Termo assinado: {e.termo_assinado or '(pendente)'}"]
    return {"entrega_id": e.id, "status": e.status, "texto": "\n".join(linhas)}


# ---- encerramento (ERP-0243) -------------------------------------------------------------------

def pendencias_bloqueantes(db: Session, projeto: Projeto) -> list[str]:
    def conta(modelo, *cond):
        return db.scalar(select(func.count()).select_from(modelo).where(modelo.projeto_id == projeto.id, *cond))

    regras = [
        (conta(Atividade, Atividade.status.in_(("PLANEJADA", "EM_EXECUCAO"))), "atividade(s) da EAP em aberto"),
        (conta(Apontamento, Apontamento.status.in_(("RASCUNHO", "ENVIADO"))), "apontamento(s) de horas sem aprovação"),
        (conta(Despesa, Despesa.status.in_(("RASCUNHO", "APROVADA"))), "despesa(s) não lançada(s)"),
        (conta(ConsumoMaterial, ConsumoMaterial.status == "RASCUNHO"), "consumo(s) de material sem baixa"),
        (conta(Medicao, Medicao.status.in_(("RASCUNHO", "EM_APROVACAO", "APROVADA"))), "medição(ões) não faturada(s)"),
        (conta(Entrega, Entrega.status.in_(("RASCUNHO", "ENTREGUE", "RECUSADA"))), "entrega(s) sem aceite"),
        (conta(Risco, Risco.status.in_(("ABERTO", "EM_TRATAMENTO"))), "risco(s) ou impedimento(s) em aberto"),
        (conta(Mudanca, Mudanca.status.in_(("RASCUNHO", "EM_ANALISE"))), "mudança(s) de escopo pendente(s)"),
    ]
    # claude-2 — V10 B2 (V10-PROJ-05): ressalva do aceite aberta e sem chamado no pós-venda bloqueia o encerramento
    sem_destino = db.scalar(select(func.count()).select_from(EntregaRessalva).join(
        Entrega, Entrega.id == EntregaRessalva.entrega_id).where(
        Entrega.projeto_id == projeto.id, EntregaRessalva.estado == "ABERTA", EntregaRessalva.chamado_id.is_(None)))
    regras.append((sem_destino, "ressalva(s) do aceite sem destino no pós-venda"))
    saida = [f"{n} {texto}" for n, texto in regras if n]
    comprometido = prj.custos(db, projeto)["comprometido"]
    if comprometido > 0:
        saida.append(f"custo comprometido em aberto ({comprometido}) — compras ou despesas")
    return saida


def _resultado(db: Session, projeto: Projeto, enc: Encerramento) -> None:
    c = prj.custos(db, projeto)
    enc.receitas_finais, enc.custos_finais = c["faturado"], c["realizado"]
    enc.margem = q(c["faturado"] - c["realizado"])


def salvar_encerramento(db: Session, projeto: Projeto, dados, usuario_id: int, enc: Encerramento | None = None
                        ) -> Encerramento:
    if projeto.status not in ("EM_ANDAMENTO", "SUSPENSO"):
        raise RegraNegocio("Só projeto em andamento ou suspenso pode ser encerrado")
    if enc is None:
        existente = db.scalar(select(Encerramento).where(Encerramento.projeto_id == projeto.id))
        if existente is not None:
            raise RegraNegocio("O projeto já tem um termo de encerramento: altere o existente")
    elif enc.status not in ("RASCUNHO", "REPROVADO"):
        raise RegraNegocio("Só encerramento em rascunho ou reprovado pode ser alterado")
    prj.usuario(db, dados.aprovador_id, "Aprovador")
    if dados.aprovador_id == usuario_id:
        raise RegraNegocio("O aprovador do encerramento deve ser outro usuário")
    if dados.data_encerramento < projeto.data_inicio:
        raise RegraNegocio("Data de encerramento anterior ao início do projeto")
    novo = enc is None
    if novo:
        enc = Encerramento(projeto_id=projeto.id, criado_por=usuario_id)
        db.add(enc)
    for campo, valor in dados.model_dump(exclude={"projeto_id", "licoes"}).items():
        setattr(enc, campo, valor)
    enc.status, enc.motivo = "RASCUNHO", None
    enc.licoes.clear()
    db.flush()
    enc.licoes.extend(Licao(**x.model_dump()) for x in dados.licoes)
    _resultado(db, projeto, enc)
    db.flush()
    prj.evento(db, projeto.id, "ENCERRAMENTO", enc.id, "Incluído" if novo else "Alterado",
               f"Margem apurada {enc.margem}")
    return enc


def submeter_encerramento(db: Session, projeto: Projeto, enc: Encerramento) -> Encerramento:
    if enc.status != "RASCUNHO":
        raise RegraNegocio("Só encerramento em rascunho pode ser submetido")
    _resultado(db, projeto, enc)
    enc.status = "EM_APROVACAO"
    prj.evento(db, projeto.id, "ENCERRAMENTO", enc.id, "Submetido", "Encerramento para aprovação")
    db.flush()
    return enc


def aprovar_encerramento(db: Session, projeto: Projeto, enc: Encerramento, usuario_id: int) -> Encerramento:
    if enc.status != "EM_APROVACAO":
        raise RegraNegocio("Só encerramento em aprovação pode ser aprovado")
    if usuario_id != enc.aprovador_id:
        raise RegraNegocio("Só o aprovador designado aprova o encerramento")
    pend = pendencias_bloqueantes(db, projeto)
    if pend:
        raise RegraNegocio(f"Pendências impedem o encerramento: {'; '.join(pend)}")
    _resultado(db, projeto, enc)
    enc.status, enc.aprovado_em = "APROVADO", prj.agora()
    projeto.status, projeto.data_encerramento = "ENCERRADO", enc.data_encerramento
    for a in db.scalars(select(Alocacao).where(Alocacao.projeto_id == projeto.id, Alocacao.status == "CONFIRMADA")):
        a.status = "ENCERRADA"
    prj.evento(db, projeto.id, "ENCERRAMENTO", enc.id, "Aprovado",
               f"Receita {enc.receitas_finais}, custo {enc.custos_finais}, margem {enc.margem}")
    prj.evento(db, projeto.id, "PROJETO", projeto.id, "Encerrado", enc.termo_encerramento)
    db.flush()
    return enc


def reprovar_encerramento(db: Session, projeto: Projeto, enc: Encerramento, motivo: str) -> Encerramento:
    if enc.status != "EM_APROVACAO":
        raise RegraNegocio("Só encerramento em aprovação pode ser reprovado")
    enc.status, enc.motivo = "REPROVADO", motivo
    prj.evento(db, projeto.id, "ENCERRAMENTO", enc.id, "Reprovado", motivo)
    db.flush()
    return enc
