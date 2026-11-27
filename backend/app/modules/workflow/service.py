"""Regras do motor de workflow: abertura por alçada, decisão, delegação, escalonamento e exceções.

Invariantes (Atlas → regras.json):
- uma instância só avança pela sequência das alçadas; não se aprova etapa fora de ordem;
- quem solicita não aprova o próprio documento quando o processo exige segregação, salvo exceção autorizada;
- decisão é evento vinculado, nunca alteração silenciosa: a trilha guarda estado anterior, ação e autor;
- reabrir/devolver não apaga a tramitação anterior.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session

from app.common import RegraNegocio, ZERO
from app.modules.core.models import Usuario
from app.modules.seguranca.models import Perfil, UsuarioAcesso
from app.modules.workflow import notificacoes
from app.modules.workflow.models import (
    AGUARDANDO, APROVADA, CANCELADA, DEVOLVIDA, EM_APROVACAO, ESCALONADA, PENDENTE, REJEITADA, SEM_ALCADA,
    T_APROVADA, T_CANCELADA, T_DEVOLVIDA, T_REJEITADA, DelegacaoAprovacao, EventoWorkflow, ExcecaoWorkflow,
    InstanciaWorkflow, NivelAlcada, ProcessoWorkflow, TarefaWorkflow,
)


def processo(db: Session, codigo: str) -> ProcessoWorkflow:
    """A versão ativa mais recente do processo."""
    p = db.scalars(select(ProcessoWorkflow).where(ProcessoWorkflow.codigo == codigo, ProcessoWorkflow.ativo)
                   .order_by(ProcessoWorkflow.versao.desc())).first()
    if p is None:
        raise RegraNegocio(f"Processo de workflow '{codigo}' não cadastrado ou inativo")
    return p


def _niveis(db: Session, p: ProcessoWorkflow, coligada_id: int, valor: Decimal,
            centro_custo_id: int | None, natureza_id: int | None) -> list[NivelAlcada]:
    """Níveis acionados: faixa de valor atendida e escopo compatível (campo vazio no nível = qualquer)."""
    achados = []
    for n in db.scalars(select(NivelAlcada).where(
            NivelAlcada.processo_id == p.id, NivelAlcada.coligada_id == coligada_id, NivelAlcada.ativo)
            .order_by(NivelAlcada.sequencia)):
        if valor < n.valor_minimo:
            continue
        if n.centro_custo_id and n.centro_custo_id != centro_custo_id:
            continue
        if n.natureza_id and n.natureza_id != natureza_id:
            continue
        achados.append(n)
    return achados


def _evento(db: Session, inst: InstanciaWorkflow, acao: str, anterior: str | None, posterior: str,
            usuario_id: int | None, motivo: str | None = None, tarefa_id: int | None = None) -> None:
    db.add(EventoWorkflow(instancia_id=inst.id, tarefa_id=tarefa_id, data=datetime.now(), estado_anterior=anterior,
                          acao=acao, estado_posterior=posterior, usuario_id=usuario_id, motivo=motivo))


def _prazo(p: ProcessoWorkflow, nivel: NivelAlcada | None, db: Session | None = None, inicio: datetime | None = None) -> datetime:
    """v5 25-07: o relógio do SLA corre só em dias úteis do calendário corporativo (fim de semana e feriado pausam)."""
    horas = (nivel.sla_horas if nivel and nivel.sla_horas else p.sla_horas_padrao) or 48
    momento, restante = inicio or datetime.now(), timedelta(hours=horas)
    if db is None:
        return momento + restante
    try:
        from app.modules.corporativo.service import eh_dia_util
        with db.no_autoflush:
            cache: dict = {}

            def util(d):
                if d not in cache:
                    cache[d] = eh_dia_util(db, None, d)
                return cache[d]
            guarda = 0
            while restante > timedelta(0) and guarda < 3700:
                guarda += 1
                fim_dia = datetime.combine(momento.date() + timedelta(days=1), datetime.min.time())
                if not util(momento.date()):
                    momento = fim_dia
                    continue
                passo = min(restante, fim_dia - momento)
                momento, restante = momento + passo, restante - passo
            return momento
    except Exception:  # noqa: BLE001 — sem calendário disponível: horas corridas
        return (inicio or datetime.now()) + timedelta(hours=horas)


def abrir(db: Session, *, codigo_processo: str, coligada_id: int, filial_id: int | None, documento_tipo: str,
          documento_id: int, descricao: str, solicitante_id: int, valor: Decimal = ZERO,
          documento_numero: str | None = None, centro_custo_id: int | None = None,
          natureza_id: int | None = None, doc_versao: str | None = None) -> InstanciaWorkflow:
    """Submete um documento ao fluxo. Sem alçada aplicável, a instância nasce aprovada (e registra o motivo)."""
    p = processo(db, codigo_processo)
    aberta = db.scalar(select(InstanciaWorkflow).where(
        InstanciaWorkflow.documento_tipo == documento_tipo, InstanciaWorkflow.documento_id == documento_id,
        InstanciaWorkflow.estado == EM_APROVACAO))
    if aberta:
        raise RegraNegocio(f"Documento já está em aprovação (instância {aberta.id})")

    inst = InstanciaWorkflow(
        processo_id=p.id, coligada_id=coligada_id, filial_id=filial_id, documento_tipo=documento_tipo,
        documento_id=documento_id, documento_numero=documento_numero, descricao=descricao[:200], valor=valor,
        centro_custo_id=centro_custo_id, natureza_id=natureza_id, solicitante_id=solicitante_id,
        aberta_em=datetime.now(), estado=EM_APROVACAO, doc_versao=doc_versao)
    db.add(inst)
    db.flush()

    niveis = _niveis(db, p, coligada_id, valor, centro_custo_id, natureza_id)
    if not niveis:
        inst.estado = SEM_ALCADA
        inst.encerrada_em = datetime.now()
        inst.motivo = "Nenhuma alçada configurada para este valor/escopo"
        _evento(db, inst, "ABRIR", None, SEM_ALCADA, solicitante_id, inst.motivo)
        return inst

    for i, n in enumerate(niveis):
        aprovador = n.aprovador_id
        if getattr(n, "chefe_area", False):  # chefe da área de quem pede, pelo organograma (substituto na falta)
            from app.modules.corporativo.service import gestor_da_area
            g = gestor_da_area(db, coligada_id, usuario_id=solicitante_id)
            if g is None and not n.perfil_id:
                raise RegraNegocio(f"Nível '{n.descricao}' é do chefe da área, mas quem pede não tem chefe no organograma: "
                                   "ajuste o organograma ou a alçada")
            aprovador = g["usuario_id"] if g else None
        db.add(TarefaWorkflow(
            instancia_id=inst.id, nivel_id=n.id, sequencia=n.sequencia, descricao=n.descricao, perfil_id=n.perfil_id,
            aprovador_id=aprovador, estado=PENDENTE if i == 0 else AGUARDANDO,
            prazo=_prazo(p, n, db) if i == 0 else None))
    inst.sequencia_atual = niveis[0].sequencia
    _evento(db, inst, "ABRIR", None, EM_APROVACAO, solicitante_id,
            f"{len(niveis)} nível(is) de alçada; valor {valor}")
    db.flush()
    primeira = next(t for t in inst.tarefas if t.estado == PENDENTE)
    notificacoes.avisar_tarefa(db, primeira, coligada_id, inst.descricao)
    return inst


def teto_alcada(db: Session, coligada_id: int, usuario_id: int) -> tuple[bool, Decimal | None]:
    """(tem alçada de compras, teto). Teto None = sem limite (nível mais alto). O teto de um nível é o mínimo do seguinte."""
    from app.modules.compras.models import AlcadaAprovacao
    niveis = list(db.scalars(select(AlcadaAprovacao).where(AlcadaAprovacao.coligada_id == coligada_id, AlcadaAprovacao.ativo)
                             .order_by(AlcadaAprovacao.ordem)))
    perfis = set(db.scalars(select(UsuarioAcesso.perfil_id).where(UsuarioAcesso.usuario_id == usuario_id,
                                                                 UsuarioAcesso.coligada_id == coligada_id)))
    tem, teto = False, Decimal(0)
    for i, n in enumerate(niveis):
        if n.aprovador_id == usuario_id or (n.perfil_id and n.perfil_id in perfis):
            tem = True
            limite = niveis[i + 1].valor_minimo if i + 1 < len(niveis) else None
            if limite is None:
                return True, None
            teto = max(teto, limite)
    return tem, (teto if tem else None)


def validar_delegacao(db: Session, ctx, dados) -> None:
    """v5 IJPN-01-04: delegação não ultrapassa a alçada original nem é autodelegação."""
    from fastapi import HTTPException
    if ctx.usuario.id == dados.substituto_id and ctx.usuario.id != dados.usuario_origem_id:
        raise HTTPException(403, "Autodelegação proibida: o substituto não cria a própria delegação")
    origem = db.get(Usuario, dados.usuario_origem_id)
    substituto = db.get(Usuario, dados.substituto_id)
    if origem is None or substituto is None:
        raise RegraNegocio("Titular ou substituto não encontrado")
    if not substituto.ativo:
        raise RegraNegocio("Substituto inativo")
    tem, teto = teto_alcada(db, ctx.coligada.id, dados.usuario_origem_id)
    if tem and teto is not None:
        if dados.limite_valor is None or Decimal(str(dados.limite_valor)) > teto:
            raise RegraNegocio(f"A delegação não ultrapassa a alçada do titular: informe limite até {teto:.2f}")


def delegacao_vigente(db: Session, aprovador_id: int, substituto_id: int, processo_id: int, valor: Decimal,
                      hoje: date | None = None) -> DelegacaoAprovacao | None:
    hoje = hoje or date.today()
    return db.scalars(select(DelegacaoAprovacao).where(
        DelegacaoAprovacao.usuario_origem_id == aprovador_id, DelegacaoAprovacao.substituto_id == substituto_id,
        DelegacaoAprovacao.ativa, DelegacaoAprovacao.inicio <= hoje, DelegacaoAprovacao.fim >= hoje,
        or_(DelegacaoAprovacao.processo_id.is_(None), DelegacaoAprovacao.processo_id == processo_id),
        or_(DelegacaoAprovacao.limite_valor.is_(None), DelegacaoAprovacao.limite_valor >= valor),
    )).first()


def _tem_perfil(db: Session, usuario: Usuario, perfil_id: int, coligada_id: int) -> bool:
    perfil = db.get(Perfil, perfil_id)
    if perfil is None or not perfil.ativo:
        return False
    return db.scalar(select(UsuarioAcesso).where(
        UsuarioAcesso.usuario_id == usuario.id, UsuarioAcesso.coligada_id == coligada_id,
        or_(UsuarioAcesso.perfil_id == perfil_id,
            and_(UsuarioAcesso.supervisor, UsuarioAcesso.sistema == perfil.sistema)))) is not None


def excecao_vigente(db: Session, coligada_id: int, regra: str, documento_tipo: str | None = None,
                    documento_id: int | None = None, valor: Decimal = ZERO) -> ExcecaoWorkflow | None:
    hoje = date.today()
    consulta = select(ExcecaoWorkflow).where(
        ExcecaoWorkflow.coligada_id == coligada_id, ExcecaoWorkflow.regra == regra,
        ExcecaoWorkflow.revogada.is_(False), ExcecaoWorkflow.validade >= hoje,
        or_(ExcecaoWorkflow.limite_valor.is_(None), ExcecaoWorkflow.limite_valor >= valor))
    if documento_tipo:
        consulta = consulta.where(or_(ExcecaoWorkflow.documento_tipo.is_(None),
                                      and_(ExcecaoWorkflow.documento_tipo == documento_tipo,
                                           or_(ExcecaoWorkflow.documento_id.is_(None),
                                               ExcecaoWorkflow.documento_id == documento_id))))
    return db.scalars(consulta).first()


def pode_decidir(db: Session, tarefa: TarefaWorkflow, inst: InstanciaWorkflow, usuario: Usuario) -> tuple[bool, str,
                                                                                                          int | None]:
    """(pode, motivo da recusa, id de quem delegou). Admin decide qualquer etapa; a trilha guarda quem foi."""
    if tarefa.aprovador_id and tarefa.aprovador_id == usuario.id:
        return True, "", None
    if tarefa.aprovador_id:
        d = delegacao_vigente(db, tarefa.aprovador_id, usuario.id, inst.processo_id, inst.valor)
        if d:
            return True, "", tarefa.aprovador_id
    if tarefa.perfil_id and _tem_perfil(db, usuario, tarefa.perfil_id, inst.coligada_id):
        return True, "", None
    if usuario.admin:
        return True, "", None
    return False, "Usuário não é o aprovador desta etapa, não tem o perfil exigido e não recebeu delegação", None


def decidir(db: Session, tarefa: TarefaWorkflow, decisao: str, usuario: Usuario, comentario: str | None = None,
            ) -> InstanciaWorkflow:
    """Aprova, rejeita ou devolve a etapa pendente e move a instância."""
    inst = db.get(InstanciaWorkflow, tarefa.instancia_id)
    if inst is None:
        raise RegraNegocio("Instância não encontrada")
    if inst.estado != EM_APROVACAO:
        raise RegraNegocio(f"Instância com estado {inst.estado} não aceita decisão")
    if tarefa.estado != PENDENTE:
        raise RegraNegocio(f"Etapa {tarefa.sequencia} não está pendente (estado {tarefa.estado})")
    p = db.get(ProcessoWorkflow, inst.processo_id)
    if p and p.segregacao_solicitante and inst.solicitante_id == usuario.id:
        excecao = excecao_vigente(db, inst.coligada_id, "SEGREGACAO_SOLICITANTE", inst.documento_tipo,
                                  inst.documento_id, inst.valor)
        if not excecao:
            raise RegraNegocio("Segregação de funções: o solicitante não pode aprovar o próprio documento")
        excecao.usada_em = datetime.now()
    ok, motivo, delegante = pode_decidir(db, tarefa, inst, usuario)
    if not ok:
        raise RegraNegocio(motivo)
    if decisao not in ("APROVAR", "REJEITAR", "DEVOLVER"):
        raise RegraNegocio("Decisão inválida: use APROVAR, REJEITAR ou DEVOLVER")
    if decisao != "APROVAR" and p and p.exige_motivo_rejeicao and not (comentario or "").strip():
        raise RegraNegocio("Informe o motivo da rejeição/devolução")

    anterior = inst.estado
    tarefa.estado = {"APROVAR": T_APROVADA, "REJEITAR": T_REJEITADA, "DEVOLVER": T_DEVOLVIDA}[decisao]
    tarefa.decidido_em = datetime.now()
    tarefa.decidido_por_id = usuario.id
    tarefa.por_delegacao_de_id = delegante
    tarefa.comentario = (comentario or "")[:255] or None

    if decisao == "APROVAR":
        proxima = next((t for t in sorted(inst.tarefas, key=lambda t: t.sequencia)
                        if t.estado == AGUARDANDO and t.sequencia > tarefa.sequencia), None)
        if proxima:
            proxima.estado = PENDENTE
            proxima.prazo = _prazo(p, db.get(NivelAlcada, proxima.nivel_id) if proxima.nivel_id else None, db)
            inst.sequencia_atual = proxima.sequencia
        else:
            inst.estado = APROVADA
            inst.encerrada_em = datetime.now()
    else:
        inst.estado = REJEITADA if decisao == "REJEITAR" else DEVOLVIDA
        inst.encerrada_em = datetime.now()
        inst.motivo = tarefa.comentario
        for t in inst.tarefas:
            if t.estado in (AGUARDANDO, PENDENTE):
                t.estado = T_CANCELADA

    _evento(db, inst, decisao, anterior, inst.estado, usuario.id, tarefa.comentario, tarefa.id)
    db.flush()
    notificacoes.resolver_origem(db, "TAREFA", tarefa.id)  # V10 MEU-T11: o aviso da etapa se encerra
    if inst.estado == EM_APROVACAO:
        notificacoes.avisar_tarefa(db, proxima, inst.coligada_id, inst.descricao)
    elif inst.solicitante_id != usuario.id:
        palavra = {APROVADA: "aprovado", REJEITADA: "rejeitado", DEVOLVIDA: "devolvido"}.get(inst.estado, inst.estado)
        notificacoes.notificar(db, inst.solicitante_id, "DECISAO", f"Documento {palavra}: {inst.descricao}"[:150],
                               f"{usuario.nome} decidiu a etapa {tarefa.sequencia}."
                               + (f" Motivo: {tarefa.comentario}" if tarefa.comentario else ""),
                               "/workflow/tarefas")
    return inst


def cancelar(db: Session, inst: InstanciaWorkflow, usuario_id: int, motivo: str) -> InstanciaWorkflow:
    """Cancela a tramitação (o documento de origem foi cancelado)."""
    if inst.estado not in (EM_APROVACAO, DEVOLVIDA):
        raise RegraNegocio(f"Instância com estado {inst.estado} não pode ser cancelada")
    anterior = inst.estado
    inst.estado = CANCELADA
    inst.encerrada_em = datetime.now()
    inst.motivo = motivo[:255]
    for t in inst.tarefas:
        if t.estado in (AGUARDANDO, PENDENTE):
            t.estado = T_CANCELADA
    _evento(db, inst, "CANCELAR", anterior, CANCELADA, usuario_id, motivo)
    db.flush()
    return inst


def cancelar_do_documento(db: Session, documento_tipo: str, documento_id: int, usuario_id: int,
                          motivo: str) -> None:
    """Fecha a instância aberta de um documento que foi cancelado na origem."""
    inst = db.scalar(select(InstanciaWorkflow).where(
        InstanciaWorkflow.documento_tipo == documento_tipo, InstanciaWorkflow.documento_id == documento_id,
        InstanciaWorkflow.estado.in_((EM_APROVACAO, DEVOLVIDA))))
    if inst:
        cancelar(db, inst, usuario_id, motivo)


def escalonar_vencidas(db: Session, coligada_id: int, usuario_id: int | None = None) -> list[dict]:
    """Etapas com prazo vencido passam ao nível seguinte (ERP-0352). Sem nível seguinte, só registra o atraso."""
    agora = datetime.now()
    resultado: list[dict] = []
    pendentes = db.scalars(select(TarefaWorkflow).join(InstanciaWorkflow).where(
        InstanciaWorkflow.coligada_id == coligada_id, InstanciaWorkflow.estado == EM_APROVACAO,
        TarefaWorkflow.estado == PENDENTE, TarefaWorkflow.prazo.is_not(None), TarefaWorkflow.prazo < agora))
    for tarefa in pendentes:
        inst = db.get(InstanciaWorkflow, tarefa.instancia_id)
        p = db.get(ProcessoWorkflow, inst.processo_id)
        if not (p and p.escalonar_no_vencimento):
            resultado.append({"instancia_id": inst.id, "tarefa_id": tarefa.id, "resultado": "ATRASADA"})
            continue
        proxima = next((t for t in sorted(inst.tarefas, key=lambda t: t.sequencia)
                        if t.estado == AGUARDANDO and t.sequencia > tarefa.sequencia), None)
        if not proxima:
            resultado.append({"instancia_id": inst.id, "tarefa_id": tarefa.id,
                              "resultado": "ATRASADA_SEM_NIVEL_SUPERIOR"})
            continue
        tarefa.estado = ESCALONADA
        tarefa.decidido_em = agora
        tarefa.comentario = "Prazo vencido: escalonada automaticamente"
        proxima.estado = PENDENTE
        proxima.prazo = _prazo(p, db.get(NivelAlcada, proxima.nivel_id) if proxima.nivel_id else None, db)
        proxima.escalonada_de_id = tarefa.id
        inst.sequencia_atual = proxima.sequencia
        _evento(db, inst, "ESCALONAR", EM_APROVACAO, EM_APROVACAO, usuario_id,
                f"Etapa {tarefa.sequencia} vencida em {tarefa.prazo:%d/%m/%Y %H:%M}", tarefa.id)
        resultado.append({"instancia_id": inst.id, "tarefa_id": tarefa.id, "resultado": "ESCALONADA",
                          "nova_tarefa_id": proxima.id})
        db.flush()
        notificacoes.avisar_tarefa(db, proxima, coligada_id, inst.descricao, "Escalonada por prazo vencido.")
    db.flush()
    return resultado


def simular(db: Session, codigo_processo: str, coligada_id: int, valor: Decimal,
            centro_custo_id: int | None = None, natureza_id: int | None = None) -> dict:
    """Quais níveis seriam acionados para este valor/escopo (ERP-0354: simulador de regras)."""
    p = processo(db, codigo_processo)
    niveis = _niveis(db, p, coligada_id, valor, centro_custo_id, natureza_id)
    return {
        "processo": p.codigo, "versao": p.versao, "valor": valor, "niveis": [
            {"sequencia": n.sequencia, "descricao": n.descricao, "perfil_id": n.perfil_id,
             "aprovador_id": n.aprovador_id, "chefe_area": n.chefe_area, "valor_minimo": n.valor_minimo, "valor_limite": n.valor_limite,
             "sla_horas": n.sla_horas or p.sla_horas_padrao} for n in niveis],
        "resultado": "APROVACAO_NECESSARIA" if niveis else "SEM_ALCADA",
        "segregacao_solicitante": p.segregacao_solicitante,
    }


def minhas_tarefas(db: Session, usuario: Usuario, coligada_id: int, somente_pendentes: bool = True) -> list[dict]:
    """Fila de aprovações do usuário: nominais, por perfil e recebidas por delegação (ERP-0346)."""
    estados = (PENDENTE,) if somente_pendentes else (PENDENTE, AGUARDANDO, T_APROVADA, T_REJEITADA, T_DEVOLVIDA,
                                                     ESCALONADA, T_CANCELADA)
    delegantes = [d.usuario_origem_id for d in db.scalars(select(DelegacaoAprovacao).where(
        DelegacaoAprovacao.substituto_id == usuario.id, DelegacaoAprovacao.ativa,
        DelegacaoAprovacao.inicio <= date.today(), DelegacaoAprovacao.fim >= date.today()))]
    agora = datetime.now()
    saida = []
    for tarefa, inst in db.execute(select(TarefaWorkflow, InstanciaWorkflow).join(
            InstanciaWorkflow, InstanciaWorkflow.id == TarefaWorkflow.instancia_id).where(
            InstanciaWorkflow.coligada_id == coligada_id, TarefaWorkflow.estado.in_(estados))
            .order_by(TarefaWorkflow.prazo.is_(None), TarefaWorkflow.prazo)):
        meu = tarefa.aprovador_id == usuario.id or tarefa.aprovador_id in delegantes
        por_perfil = tarefa.perfil_id and _tem_perfil(db, usuario, tarefa.perfil_id, coligada_id)
        if not (meu or por_perfil or usuario.admin):
            continue
        saida.append({
            "tarefa_id": tarefa.id, "instancia_id": inst.id, "sequencia": tarefa.sequencia,
            "etapa": tarefa.descricao, "documento_tipo": inst.documento_tipo, "documento_id": inst.documento_id,
            "documento_numero": inst.documento_numero, "descricao": inst.descricao, "valor": inst.valor,
            "solicitante_id": inst.solicitante_id, "estado_tarefa": tarefa.estado, "estado_instancia": inst.estado,
            "versao_documento": inst.doc_versao, "prazo": tarefa.prazo, "vencida": bool(tarefa.prazo and tarefa.prazo < agora
                                                   and tarefa.estado == PENDENTE),
            "delegada": bool(tarefa.aprovador_id in delegantes and tarefa.aprovador_id != usuario.id),
            # claude-2 — V10 pacote D (MEU-T02)
            "reivindicavel": bool(tarefa.perfil_id and not tarefa.aprovador_id and tarefa.estado == PENDENTE),
            "reivindicada_por_mim": tarefa.reivindicada_por_id == usuario.id,
        })
    return saida


def instancia_do_documento(db: Session, documento_tipo: str, documento_id: int) -> InstanciaWorkflow | None:
    return db.scalars(select(InstanciaWorkflow).where(
        InstanciaWorkflow.documento_tipo == documento_tipo, InstanciaWorkflow.documento_id == documento_id)
        .order_by(InstanciaWorkflow.id.desc())).first()


def estado_do_documento(db: Session, documento_tipo: str, documento_id: int) -> str | None:
    inst = instancia_do_documento(db, documento_tipo, documento_id)
    return inst.estado if inst else None


def aprovado(db: Session, documento_tipo: str, documento_id: int) -> bool:
    """Documento liberado: aprovado pelas alçadas ou sem alçada aplicável."""
    return estado_do_documento(db, documento_tipo, documento_id) in (APROVADA, SEM_ALCADA)


# claude-2 — V10 pacote D (MEU-T02): reivindicar a tarefa atribuída a um perfil
def reivindicar(db: Session, tarefa: TarefaWorkflow, usuario: Usuario) -> TarefaWorkflow:
    """Quem tem o perfil da etapa assume a tarefa: ela deixa de aparecer para os demais do perfil. Atômico: se outra
    pessoa reivindicou antes, a segunda tentativa é recusada (409 na rota)."""
    inst = db.get(InstanciaWorkflow, tarefa.instancia_id)
    if inst is None or inst.estado != EM_APROVACAO or tarefa.estado != PENDENTE:
        raise RegraNegocio("A etapa não está pendente")
    if tarefa.reivindicada_por_id:
        raise ConflitoReivindicacao("Outra pessoa já reivindicou esta tarefa")
    if tarefa.perfil_id is None:
        raise RegraNegocio("Esta etapa não é atribuída a um perfil")
    if not (_tem_perfil(db, usuario, tarefa.perfil_id, inst.coligada_id) or usuario.admin):
        raise RegraNegocio("Você não tem o perfil exigido por esta etapa")
    p = db.get(ProcessoWorkflow, inst.processo_id)
    if p and p.segregacao_solicitante and inst.solicitante_id == usuario.id:
        raise RegraNegocio("Segregação de funções: o solicitante não pode assumir a aprovação do próprio documento")
    perfil = tarefa.perfil_id
    agora = datetime.now()
    r = db.execute(update(TarefaWorkflow).where(
        TarefaWorkflow.id == tarefa.id, TarefaWorkflow.estado == PENDENTE, TarefaWorkflow.aprovador_id.is_(None),
        TarefaWorkflow.perfil_id.is_not(None)).values(
        aprovador_id=usuario.id, perfil_origem_id=perfil, perfil_id=None, reivindicada_por_id=usuario.id,
        reivindicada_em=agora))
    if r.rowcount != 1:
        raise ConflitoReivindicacao("Outra pessoa já reivindicou esta tarefa")
    db.refresh(tarefa)
    _evento(db, inst, "REIVINDICAR", inst.estado, inst.estado, usuario.id, f"{usuario.nome} assumiu a etapa", tarefa.id)
    notificacoes.resolver_origem(db, "TAREFA", tarefa.id)
    db.flush()
    return tarefa


def liberar(db: Session, tarefa: TarefaWorkflow, usuario: Usuario) -> TarefaWorkflow:
    """Quem reivindicou devolve a tarefa à fila do perfil."""
    inst = db.get(InstanciaWorkflow, tarefa.instancia_id)
    if tarefa.estado != PENDENTE or not tarefa.reivindicada_por_id or tarefa.perfil_origem_id is None:
        raise RegraNegocio("A tarefa não está reivindicada")
    if tarefa.reivindicada_por_id != usuario.id and not usuario.admin:
        raise RegraNegocio("Só quem reivindicou (ou um administrador) devolve a tarefa à fila")
    tarefa.perfil_id, tarefa.aprovador_id = tarefa.perfil_origem_id, None
    tarefa.reivindicada_por_id = tarefa.reivindicada_em = tarefa.perfil_origem_id = None
    _evento(db, inst, "LIBERAR", inst.estado, inst.estado, usuario.id, "Tarefa devolvida à fila do perfil", tarefa.id)
    notificacoes.avisar_tarefa(db, tarefa, inst.coligada_id, inst.descricao)
    db.flush()
    return tarefa


class ConflitoReivindicacao(RegraNegocio):
    pass
