"""Entregas por módulo — regras do núcleo comum (claude-2 — 07/12/2026). Ver modulos.py para as particularidades."""
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.models import Usuario
from app.modules.core.service import proximo_numero_coligada
from app.modules.entregas import models as m
from app.modules.entregas.models import (ComentarioEntrega, ConfiguracaoEntregas, HistoricoEntrega, PedidoEntrega,
                                         TipoEntrega)
from app.modules.entregas.modulos import SETORES, TIPOS, recursos

MATRIZ = {  # criticidade × urgência → prioridade
    ("CRITICA", "IMEDIATA"): "URGENTE", ("CRITICA", "ALTA"): "URGENTE", ("ALTA", "IMEDIATA"): "URGENTE",
    ("CRITICA", "PLANEJADA"): "ALTA", ("ALTA", "ALTA"): "ALTA", ("MEDIA", "IMEDIATA"): "ALTA", ("CRITICA", "BAIXA"): "ALTA",
    ("ALTA", "PLANEJADA"): "MEDIA", ("MEDIA", "ALTA"): "MEDIA", ("BAIXA", "IMEDIATA"): "MEDIA", ("ALTA", "BAIXA"): "MEDIA",
    ("MEDIA", "PLANEJADA"): "MEDIA",
}
ORDEM_PRIORIDADE = {"URGENTE": 0, "ALTA": 1, "MEDIA": 2, "BAIXA": 3}


def agora() -> datetime:
    from app import relogio
    return relogio.agora()


def setor(modulo: str) -> str:
    modulo = (modulo or "").upper()
    if modulo not in SETORES:
        raise HTTPException(404, "Setor não encontrado")
    return modulo


def em_uso(db: Session, coligada_id: int, filial_id: int | None, modulo: str) -> bool:
    """O setor recebe pedidos? Na filial de trabalho; sem filial ("todas"), se alguma filial da empresa usa o módulo."""
    from app.modules.modulos_empresa.service import ativo, ativo_na_coligada
    return ativo(db, filial_id, modulo) if filial_id is not None else ativo_na_coligada(db, coligada_id, modulo)


def exigir_em_uso(db: Session, coligada_id: int, filial_id: int | None, modulo: str) -> None:
    if not em_uso(db, coligada_id, filial_id, modulo):
        raise RegraNegocio(f"O setor {SETORES[modulo][1]} não está em uso nesta empresa: não recebe pedidos. "
                           "Quem administra as filiais pode ligá-lo em Sistema › Módulos em uso.")


def prioridade(criticidade: str, urgencia: str) -> str:
    return MATRIZ.get((criticidade, urgencia), "BAIXA")


# ---- padrões (idempotente: a cada subida e ao criar empresa) ------------------------------------------------------

def garantir_padroes(db: Session) -> None:
    from app.modules.core.models import Coligada
    from app.modules.seguranca.models import Perfil, PerfilPermissao
    for modulo, (prefixo, nome, sistema) in SETORES.items():
        rec = recursos(modulo)
        perfis = {
            f"ENT_{prefixo}_ATEND": (f"Entregas de {nome}: atendente (triagem e quadro)"[:80], {
                rec["pedidos"]: ("consultar", "incluir"), rec["atender"]: ("consultar", "triar", "atender")}),
            f"ENT_{prefixo}_GESTOR": (f"Entregas de {nome}: gestor do setor (aprova e configura)"[:80], {
                rec["pedidos"]: ("consultar", "incluir"), rec["atender"]: ("consultar", "triar", "atender"),
                rec["aprovar"]: ("consultar", "aprovar"), rec["config"]: ("consultar", "alterar")}),
        }
        for codigo, (titulo, perms) in perfis.items():
            perfil = db.scalar(select(Perfil).where(Perfil.sistema == sistema, Perfil.codigo == codigo))
            if perfil is None:
                db.add(Perfil(sistema=sistema, codigo=codigo, nome=titulo, permissoes=[
                    PerfilPermissao(recurso=r, acoes=",".join(a)) for r, a in perms.items()]))
            else:
                atuais = {pp.recurso for pp in perfil.permissoes}
                for r, a in perms.items():
                    if r not in atuais:
                        perfil.permissoes.append(PerfilPermissao(recurso=r, acoes=",".join(a)))
    for col in db.scalars(select(Coligada.id)):
        garantir_empresa(db, col)
    db.flush()


def garantir_empresa(db: Session, coligada_id: int) -> None:
    for modulo, tipos in TIPOS.items():
        if not db.scalar(select(ConfiguracaoEntregas.id).where(ConfiguracaoEntregas.coligada_id == coligada_id,
                                                               ConfiguracaoEntregas.modulo == modulo)):
            db.add(ConfiguracaoEntregas(coligada_id=coligada_id, modulo=modulo))
        existentes = set(db.scalars(select(TipoEntrega.codigo).where(TipoEntrega.coligada_id == coligada_id,
                                                                     TipoEntrega.modulo == modulo)))
        for ordem, (cod, nome, ajuda, gestor, aprov, sla_r, sla_s, campos, checklist) in enumerate(tipos, start=1):
            if cod not in existentes:
                db.add(TipoEntrega(coligada_id=coligada_id, modulo=modulo, codigo=cod, nome=nome, ajuda=ajuda,
                                   exige_gestor=gestor, exige_aprovacao=aprov, sla_resposta_horas=sla_r,
                                   sla_solucao_horas=sla_s, campos=campos, checklist=checklist, ordem=ordem))
    db.flush()


def configuracao(db: Session, coligada_id: int, modulo: str) -> ConfiguracaoEntregas:
    c = db.scalar(select(ConfiguracaoEntregas).where(ConfiguracaoEntregas.coligada_id == coligada_id,
                                                     ConfiguracaoEntregas.modulo == modulo))
    if c is None:
        garantir_empresa(db, coligada_id)
        c = db.scalar(select(ConfiguracaoEntregas).where(ConfiguracaoEntregas.coligada_id == coligada_id,
                                                         ConfiguracaoEntregas.modulo == modulo))
    return c


def tipo(db: Session, coligada_id: int, modulo: str, codigo: str) -> TipoEntrega:
    t = db.scalar(select(TipoEntrega).where(TipoEntrega.coligada_id == coligada_id, TipoEntrega.modulo == modulo,
                                            TipoEntrega.codigo == codigo))
    if t is None:
        raise RegraNegocio("Tipo de pedido não encontrado neste setor")
    return t


# ---- pessoas e avisos --------------------------------------------------------------------------------------------

def usuarios_com(db: Session, coligada_id: int, recurso: str, acao: str) -> list[int]:
    from app.modules.seguranca.service import permissoes
    saida = []
    for u in db.scalars(select(Usuario).where(Usuario.ativo.is_(True), Usuario.admin.is_(False))):
        if acao in permissoes(db, u, coligada_id)[0].get(recurso, set()):
            saida.append(u.id)
    return saida


def _ou_admins(db: Session, ids: list[int]) -> list[int]:
    return ids or list(db.scalars(select(Usuario.id).where(Usuario.ativo.is_(True), Usuario.admin.is_(True))))


def atendentes(db: Session, p: PedidoEntrega) -> list[int]:
    return _ou_admins(db, usuarios_com(db, p.coligada_id, recursos(p.modulo)["atender"], "triar"))


def aprovadores(db: Session, p: PedidoEntrega) -> list[int]:
    return _ou_admins(db, usuarios_com(db, p.coligada_id, recursos(p.modulo)["aprovar"], "aprovar"))


def avisar(db: Session, usuario_ids, p: PedidoEntrega, titulo: str, mensagem: str, exceto: int | None = None,
           severidade: str = "INFO") -> None:
    from app.modules.workflow.notificacoes import notificar
    for uid in set(i for i in usuario_ids if i) - {exceto}:
        notificar(db, uid, "ENTREGAS", f"{p.numero}: {titulo}", mensagem, link=f"/entregas/{p.modulo.lower()}/pedidos/{p.id}",
                  severidade=severidade, origem_tipo="ENTREGA", origem_id=p.id)


def gestor_imediato(db: Session, usuario_id: int) -> int | None:
    """Gestor imediato (ou responsável da área) de quem pede, pelo cadastro do RH; None se não houver."""
    from app.modules.folha.gestor_imediato import aprovador
    from app.modules.folha.models import Funcionario, IdentidadeFuncionario
    fid = db.scalar(select(IdentidadeFuncionario.funcionario_id).where(
        IdentidadeFuncionario.usuario_id == usuario_id, IdentidadeFuncionario.status == "VINCULADA"))
    f = db.get(Funcionario, fid) if fid else None
    return aprovador(db, f, excluir_usuario=usuario_id)["usuario_id"] if f else None


# ---- acesso --------------------------------------------------------------------------------------------------------

def do_setor(ctx, modulo: str) -> bool:
    return ctx.usuario.admin or ctx.pode(recursos(modulo)["atender"], "consultar") or \
        ctx.pode(recursos(modulo)["aprovar"], "consultar")


def obter(db: Session, ctx, modulo: str, id: int) -> PedidoEntrega:
    p = db.get(PedidoEntrega, id)
    if p is None or p.coligada_id != ctx.coligada.id or p.modulo != modulo:
        raise HTTPException(404, "Pedido não encontrado")
    if not (do_setor(ctx, modulo) or ctx.usuario.id in (p.solicitante_id, p.gestor_id)):
        raise HTTPException(404, "Pedido não encontrado")
    return p


def historico(db: Session, p: PedidoEntrega, de: str | None, para: str, usuario_id: int, comentario: str | None = None):
    db.add(HistoricoEntrega(pedido_id=p.id, de=de, para=para, usuario_id=usuario_id, em=agora(), comentario=comentario))


def mudar(db: Session, ctx, p: PedidoEntrega, para: str, comentario: str | None = None) -> None:
    historico(db, p, p.status, para, ctx.usuario.id, comentario)
    p.status = para


def responder(p: PedidoEntrega) -> None:
    if p.primeira_resposta_em is None:
        p.primeira_resposta_em = agora()


def situacao_sla(p: PedidoEntrega) -> dict:
    ref = agora()

    def sit(prazo, feito):
        if prazo is None:
            return None
        if feito is not None:
            return "CUMPRIDO" if feito <= prazo else "ESTOURADO"
        if p.status in m.FECHADOS:
            return None
        if p.pausado_em is not None:
            return "PAUSADO"
        if ref > prazo:
            return "VENCIDO"
        return "EM_RISCO" if (prazo - ref) <= (prazo - p.criado_em) * 0.2 else "NO_PRAZO"
    return {"resposta": sit(p.prazo_resposta, p.primeira_resposta_em),
            "solucao": sit(p.prazo_solucao, p.entregue_em)}


# ---- fluxo ---------------------------------------------------------------------------------------------------------

def abrir(db: Session, ctx, modulo: str, dados: dict) -> PedidoEntrega:
    exigir_em_uso(db, ctx.coligada.id, ctx.filial.id if ctx.filial else None, modulo)
    t = tipo(db, ctx.coligada.id, modulo, dados["tipo_codigo"])
    if not t.ativo:
        raise RegraNegocio("Este tipo de pedido está desativado")
    valores = dados.get("campos_valores") or {}
    faltando = [c["rotulo"] for c in (t.campos or []) if c.get("obrigatorio") and not str(valores.get(c["chave"], "")).strip()]
    if faltando:
        raise RegraNegocio("Preencha: " + ", ".join(faltando))
    valores = {c["chave"]: valores.get(c["chave"]) for c in (t.campos or []) if c["chave"] in valores}
    ano = agora().year
    prefixo = SETORES[modulo][0]
    n = proximo_numero_coligada(db, ctx.coligada.id, f"ENT_{modulo}_{ano}")
    criado = agora()
    p = PedidoEntrega(coligada_id=ctx.coligada.id, modulo=modulo, numero=f"ENT-{prefixo}-{ano}-{n:04d}",
                      tipo_codigo=t.codigo, solicitante_id=ctx.usuario.id, filial_id=ctx.filial.id if ctx.filial else None,
                      area=dados.get("area"), titulo=dados["titulo"].strip(), descricao=dados["descricao"].strip(),
                      campos_valores=valores, criticidade=dados.get("criticidade") or "MEDIA",
                      urgencia=dados.get("urgencia") or "PLANEJADA", prazo_desejado=dados.get("prazo_desejado"),
                      status=m.AGUARDANDO_TRIAGEM, criado_em=criado, servico_portal_id=dados.get("servico_portal_id"),
                      prazo_resposta=criado + timedelta(hours=t.sla_resposta_horas),
                      prazo_solucao=criado + timedelta(hours=t.sla_solucao_horas), checklist_feito=[])
    p.prioridade = prioridade(p.criticidade, p.urgencia)
    db.add(p)
    db.flush()
    historico(db, p, None, m.AGUARDANDO_TRIAGEM, ctx.usuario.id, "Pedido aberto")
    gestor = gestor_imediato(db, ctx.usuario.id) if t.exige_gestor else None
    if gestor:
        p.gestor_id = gestor
        mudar(db, ctx, p, m.AGUARDANDO_GESTOR, "O tipo de pedido passa pelo gestor imediato")
        avisar(db, [gestor], p, "pedido para você aprovar", f"{p.titulo} — pedido de {ctx.usuario.nome}")
    else:
        avisar(db, atendentes(db, p), p, "pedido novo para o setor", p.titulo, exceto=ctx.usuario.id)
    return p


def decidir_gestor(db: Session, ctx, p: PedidoEntrega, aprovado: bool, parecer: str | None) -> PedidoEntrega:
    if p.status != m.AGUARDANDO_GESTOR:
        raise RegraNegocio("O pedido não está esperando o gestor")
    if ctx.usuario.id != p.gestor_id and not ctx.usuario.admin:
        raise HTTPException(403, "Quem aprova é o gestor imediato de quem pediu")
    parecer = (parecer or "").strip()
    p.gestor_decidido_em, p.gestor_parecer = agora(), parecer or None
    if aprovado:
        mudar(db, ctx, p, m.AGUARDANDO_TRIAGEM, f"Aprovado pelo gestor. {parecer}".strip())
        avisar(db, atendentes(db, p), p, "pedido novo para o setor (aprovado pelo gestor)", p.titulo)
        avisar(db, [p.solicitante_id], p, "aprovado pelo seu gestor", "Seguiu para o setor.", exceto=ctx.usuario.id)
    else:
        if len(parecer) < 10:
            raise RegraNegocio("Explique o motivo a quem pediu (pelo menos 10 caracteres)")
        mudar(db, ctx, p, m.REJEITADO, f"Recusado pelo gestor: {parecer}")
        avisar(db, [p.solicitante_id], p, "recusado pelo seu gestor", parecer, exceto=ctx.usuario.id)
    return p


def assumir(db: Session, ctx, p: PedidoEntrega) -> PedidoEntrega:
    if p.status != m.AGUARDANDO_TRIAGEM:
        raise RegraNegocio("Só pedido aguardando triagem é assumido")
    p.triador_id = ctx.usuario.id
    responder(p)
    mudar(db, ctx, p, m.EM_TRIAGEM)
    avisar(db, [p.solicitante_id], p, "em análise", "O setor começou a analisar o seu pedido.", exceto=ctx.usuario.id)
    return p


def pode_aprovar(ctx, modulo: str) -> bool:
    return ctx.usuario.admin or ctx.pode(recursos(modulo)["aprovar"], "aprovar")


def decidir(db: Session, ctx, p: PedidoEntrega, decisao: str, dados: dict) -> PedidoEntrega:
    """APROVAR | PEDIR_INFORMACOES | REJEITAR | DUPLICADO | ENCAMINHAR (para outro setor)."""
    if p.status not in (m.AGUARDANDO_TRIAGEM, m.EM_TRIAGEM, m.AGUARDANDO_APROVACAO):
        raise RegraNegocio("O pedido não está em triagem")
    parecer = (dados.get("parecer") or "").strip()
    p.triador_id = p.triador_id or ctx.usuario.id
    p.triado_em, p.parecer = agora(), parecer or p.parecer
    if dados.get("criticidade") or dados.get("urgencia"):
        p.criticidade = dados.get("criticidade") or p.criticidade
        p.urgencia = dados.get("urgencia") or p.urgencia
        p.prioridade = prioridade(p.criticidade, p.urgencia)
    responder(p)
    t = tipo(db, p.coligada_id, p.modulo, p.tipo_codigo)
    if decisao == "APROVAR":
        if t.exige_aprovacao and not pode_aprovar(ctx, p.modulo):
            mudar(db, ctx, p, m.AGUARDANDO_APROVACAO, f"Triagem recomenda aprovar. {parecer}".strip())
            avisar(db, aprovadores(db, p), p, "pedido para o gestor do setor aprovar", p.titulo, exceto=ctx.usuario.id)
            avisar(db, [p.solicitante_id], p, "aguardando o gestor do setor", "A triagem aprovou; falta o gestor do setor.",
                   exceto=ctx.usuario.id)
            return p
        if t.exige_aprovacao:
            p.aprovador_id, p.aprovado_em = ctx.usuario.id, agora()
        mudar(db, ctx, p, m.NA_FILA, f"Aprovado. {parecer}".strip())
        avisar(db, [p.solicitante_id], p, "aprovado", "Entrou na fila do setor.", exceto=ctx.usuario.id)
    elif decisao == "PEDIR_INFORMACOES":
        perguntar(db, ctx, p, parecer)
    elif decisao == "REJEITAR":
        if len(parecer) < 10:
            raise RegraNegocio("Explique o motivo a quem pediu (pelo menos 10 caracteres)")
        mudar(db, ctx, p, m.REJEITADO, parecer)
        avisar(db, [p.solicitante_id], p, "não aprovado pelo setor", parecer, exceto=ctx.usuario.id)
    elif decisao == "DUPLICADO":
        orig = db.get(PedidoEntrega, int(dados.get("duplicado_de_id") or 0))
        if orig is None or orig.coligada_id != p.coligada_id or orig.id == p.id or orig.status in m.FECHADOS:
            raise RegraNegocio("Escolha o pedido original, ainda aberto")
        p.duplicado_de_id = orig.id
        mudar(db, ctx, p, m.DUPLICADO, f"Igual a {orig.numero}. {parecer}".strip())
        avisar(db, [p.solicitante_id], p, f"igual ao pedido {orig.numero}", parecer or orig.titulo, exceto=ctx.usuario.id)
    elif decisao == "ENCAMINHAR":
        destino = setor(dados.get("modulo_destino") or "")
        if destino == p.modulo:
            raise RegraNegocio("Escolha outro setor")
        exigir_em_uso(db, p.coligada_id, p.filial_id, destino)
        td = tipo(db, p.coligada_id, destino, dados.get("tipo_destino") or "")
        novo = abrir_em_nome(db, ctx, p, destino, td)
        p.encaminhado_para_id = novo.id
        mudar(db, ctx, p, m.ENCAMINHADO, f"Encaminhado para {SETORES[destino][1]} ({novo.numero}). {parecer}".strip())
        avisar(db, [p.solicitante_id], p, f"encaminhado para {SETORES[destino][1]}", f"Novo número: {novo.numero}.",
               exceto=ctx.usuario.id)
    else:
        raise RegraNegocio("Decisão inválida")
    return p


def abrir_em_nome(db: Session, ctx, p: PedidoEntrega, destino: str, td: TipoEntrega) -> PedidoEntrega:
    ano = agora().year
    n = proximo_numero_coligada(db, p.coligada_id, f"ENT_{destino}_{ano}")
    criado = agora()
    novo = PedidoEntrega(coligada_id=p.coligada_id, modulo=destino, numero=f"ENT-{SETORES[destino][0]}-{ano}-{n:04d}",
                         tipo_codigo=td.codigo, solicitante_id=p.solicitante_id, filial_id=p.filial_id, area=p.area,
                         titulo=p.titulo, descricao=p.descricao, campos_valores=p.campos_valores,
                         criticidade=p.criticidade, urgencia=p.urgencia, prioridade=p.prioridade,
                         prazo_desejado=p.prazo_desejado, status=m.AGUARDANDO_TRIAGEM, criado_em=criado, origem_id=p.id,
                         prazo_resposta=criado + timedelta(hours=td.sla_resposta_horas),
                         prazo_solucao=criado + timedelta(hours=td.sla_solucao_horas), checklist_feito=[])
    db.add(novo)
    db.flush()
    historico(db, novo, None, m.AGUARDANDO_TRIAGEM, ctx.usuario.id, f"Encaminhado por {SETORES[p.modulo][1]} ({p.numero})")
    avisar(db, atendentes(db, novo), novo, "pedido encaminhado por outro setor", novo.titulo, exceto=ctx.usuario.id)
    return novo


def decidir_aprovacao(db: Session, ctx, p: PedidoEntrega, aprovado: bool, parecer: str | None) -> PedidoEntrega:
    if p.status != m.AGUARDANDO_APROVACAO:
        raise RegraNegocio("O pedido não está esperando o gestor do setor")
    if not pode_aprovar(ctx, p.modulo):
        raise HTTPException(403, "Quem aprova é o gestor do setor")
    if p.solicitante_id == ctx.usuario.id and not ctx.usuario.admin:
        raise HTTPException(403, "Quem pediu não aprova o próprio pedido")
    parecer = (parecer or "").strip()
    p.aprovador_id, p.aprovado_em, p.parecer_aprovacao = ctx.usuario.id, agora(), parecer or None
    if aprovado:
        mudar(db, ctx, p, m.NA_FILA, f"Aprovado pelo gestor do setor. {parecer}".strip())
        avisar(db, [p.solicitante_id, p.triador_id], p, "aprovado pelo gestor do setor", parecer or "Entrou na fila.",
               exceto=ctx.usuario.id)
    else:
        if len(parecer) < 10:
            raise RegraNegocio("Explique o motivo (pelo menos 10 caracteres)")
        mudar(db, ctx, p, m.REJEITADO, f"Não aprovado pelo gestor do setor: {parecer}")
        avisar(db, [p.solicitante_id, p.triador_id], p, "não aprovado pelo gestor do setor", parecer, exceto=ctx.usuario.id)
    return p


def iniciar(db: Session, ctx, p: PedidoEntrega, responsavel_id: int | None = None) -> PedidoEntrega:
    if p.status != m.NA_FILA:
        raise RegraNegocio("Só pedido na fila é iniciado")
    cfg = configuracao(db, p.coligada_id, p.modulo)
    em_andamento = db.scalar(select(func.count(PedidoEntrega.id)).where(
        PedidoEntrega.coligada_id == p.coligada_id, PedidoEntrega.modulo == p.modulo,
        PedidoEntrega.status == m.EM_ANDAMENTO)) or 0
    if cfg.wip_andamento and em_andamento >= cfg.wip_andamento and p.prioridade != "URGENTE":
        raise RegraNegocio(f"O setor já tem {em_andamento} pedido(s) em andamento (limite {cfg.wip_andamento}); "
                           "termine um antes, ou só urgente passa à frente")
    p.responsavel_id = responsavel_id or p.responsavel_id or ctx.usuario.id
    p.iniciado_em = p.iniciado_em or agora()
    responder(p)
    mudar(db, ctx, p, m.EM_ANDAMENTO)
    avisar(db, [p.solicitante_id], p, "em andamento", "O setor começou a trabalhar no seu pedido.", exceto=ctx.usuario.id)
    return p


def perguntar(db: Session, ctx, p: PedidoEntrega, pergunta: str) -> PedidoEntrega:
    if p.status not in (m.AGUARDANDO_TRIAGEM, m.EM_TRIAGEM, m.EM_ANDAMENTO, m.NA_FILA):
        raise RegraNegocio("Neste momento não dá para perguntar a quem pediu")
    if len((pergunta or "").strip()) < 10:
        raise RegraNegocio("Diga o que falta (pelo menos 10 caracteres)")
    p.pergunta, p.status_antes_pausa, p.pausado_em = pergunta.strip(), p.status, agora()
    responder(p)
    mudar(db, ctx, p, m.AGUARDANDO_SOLICITANTE, pergunta.strip())
    avisar(db, [p.solicitante_id], p, "o setor precisa da sua resposta", pergunta.strip(), exceto=ctx.usuario.id,
           severidade="AVISO")
    return p


def responder_pergunta(db: Session, ctx, p: PedidoEntrega, texto: str) -> PedidoEntrega:
    if p.status != m.AGUARDANDO_SOLICITANTE:
        raise RegraNegocio("O pedido não está esperando a sua resposta")
    if ctx.usuario.id != p.solicitante_id and not ctx.usuario.admin:
        raise HTTPException(403, "Quem responde é quem pediu")
    if len((texto or "").strip()) < 2:
        raise RegraNegocio("Escreva a resposta")
    if p.pausado_em:  # o prazo de solução anda o tempo que ficou parado
        pausa = agora() - p.pausado_em
        if p.prazo_solucao:
            p.prazo_solucao += pausa
        p.pausado_em = None
    db.add(ComentarioEntrega(pedido_id=p.id, usuario_id=ctx.usuario.id, texto=f"Resposta: {texto.strip()}", em=agora()))
    volta = p.status_antes_pausa if p.status_antes_pausa in (m.AGUARDANDO_TRIAGEM, m.EM_TRIAGEM, m.NA_FILA,
                                                               m.EM_ANDAMENTO) else m.EM_TRIAGEM
    mudar(db, ctx, p, volta, "Quem pediu respondeu")
    avisar(db, [p.responsavel_id or p.triador_id] if (p.responsavel_id or p.triador_id) else atendentes(db, p), p,
           "quem pediu respondeu", texto.strip()[:300], exceto=ctx.usuario.id)
    return p


def marcar_checklist(db: Session, ctx, p: PedidoEntrega, feitos: list[int]) -> PedidoEntrega:
    if p.status not in (m.NA_FILA, m.EM_ANDAMENTO):
        raise RegraNegocio("O checklist é marcado enquanto o pedido está na fila ou em andamento")
    total = len(tipo(db, p.coligada_id, p.modulo, p.tipo_codigo).checklist or [])
    p.checklist_feito = sorted({i for i in feitos if 0 <= i < total})
    return p


def entregar(db: Session, ctx, p: PedidoEntrega, descricao: str) -> PedidoEntrega:
    if p.status != m.EM_ANDAMENTO:
        raise RegraNegocio("Só pedido em andamento é entregue")
    t = tipo(db, p.coligada_id, p.modulo, p.tipo_codigo)
    faltam = [item for i, item in enumerate(t.checklist or []) if i not in (p.checklist_feito or [])]
    if faltam:
        raise RegraNegocio("Antes de entregar, cumpra o checklist: " + "; ".join(faltam))
    if len((descricao or "").strip()) < 10:
        raise RegraNegocio("Descreva o que foi entregue (pelo menos 10 caracteres)")
    p.entrega_descricao, p.entregue_em = descricao.strip(), agora()
    mudar(db, ctx, p, m.EM_VALIDACAO, descricao.strip())
    cfg = configuracao(db, p.coligada_id, p.modulo)
    avisar(db, [p.solicitante_id], p, "entregue: confirme se resolveu",
           f"{descricao.strip()[:300]} — sem resposta em {cfg.dias_aceite_automatico} dia(s), o pedido é concluído.",
           exceto=ctx.usuario.id, severidade="AVISO")
    return p


def aceitar(db: Session, ctx, p: PedidoEntrega, aceito: bool, satisfacao: int | None, comentario: str | None) -> PedidoEntrega:
    if p.status != m.EM_VALIDACAO:
        raise RegraNegocio("O pedido não está esperando o seu aceite")
    if ctx.usuario.id != p.solicitante_id and not ctx.usuario.admin:
        raise HTTPException(403, "Quem aceita a entrega é quem pediu")
    comentario = (comentario or "").strip()
    if aceito:
        if not satisfacao or not 1 <= satisfacao <= 5:
            raise RegraNegocio("Dê uma nota de 1 a 5 para a entrega")
        p.satisfacao, p.comentario_aceite, p.concluido_em = satisfacao, comentario or None, agora()
        mudar(db, ctx, p, m.CONCLUIDO, f"Aceito (nota {satisfacao}). {comentario}".strip())
        avisar(db, [p.responsavel_id], p, f"aceito com nota {satisfacao}", comentario or p.titulo, exceto=ctx.usuario.id)
    else:
        if len(comentario) < 10:
            raise RegraNegocio("Conte o que ainda não ficou resolvido (pelo menos 10 caracteres)")
        p.reaberto_vezes = (p.reaberto_vezes or 0) + 1
        p.entregue_em = None
        mudar(db, ctx, p, m.EM_ANDAMENTO, f"Reaberto por quem pediu: {comentario}")
        avisar(db, [p.responsavel_id] if p.responsavel_id else atendentes(db, p), p, "reaberto por quem pediu", comentario,
               exceto=ctx.usuario.id, severidade="AVISO")
    return p


def cancelar(db: Session, ctx, p: PedidoEntrega, motivo: str | None) -> PedidoEntrega:
    if ctx.usuario.id != p.solicitante_id and not ctx.usuario.admin:
        raise HTTPException(403, "Só quem pediu cancela")
    if p.status not in (m.AGUARDANDO_GESTOR, m.AGUARDANDO_TRIAGEM, m.EM_TRIAGEM, m.AGUARDANDO_APROVACAO, m.NA_FILA,
                        m.AGUARDANDO_SOLICITANTE):
        raise RegraNegocio("Com o trabalho em andamento, peça o cancelamento ao setor pela conversa")
    mudar(db, ctx, p, m.CANCELADO, (motivo or "").strip() or "Cancelado por quem pediu")
    avisar(db, [p.responsavel_id, p.triador_id], p, "cancelado por quem pediu", motivo or p.titulo, exceto=ctx.usuario.id)
    return p


def comentar(db: Session, ctx, p: PedidoEntrega, texto: str, interno: bool) -> ComentarioEntrega:
    texto = (texto or "").strip()
    if len(texto) < 2:
        raise RegraNegocio("Escreva o comentário")
    if interno and not do_setor(ctx, p.modulo):
        raise HTTPException(403, "Comentário interno é só do setor")
    c = ComentarioEntrega(pedido_id=p.id, usuario_id=ctx.usuario.id, texto=texto, interno=interno, em=agora())
    db.add(c)
    if not interno:
        alvo = [p.solicitante_id] if ctx.usuario.id != p.solicitante_id else \
            ([p.responsavel_id] if p.responsavel_id else atendentes(db, p))
        avisar(db, alvo, p, "comentário novo", texto[:300], exceto=ctx.usuario.id)
    return c


# ---- rotina do agendador -------------------------------------------------------------------------------------------

def verificar_prazos(db: Session) -> str:
    """Prazos em risco ou vencidos (avisa o setor) e aceite automático depois de N dias sem resposta."""
    from app.modules.workflow.notificacoes import notificar
    ref, avisos, auto = agora(), 0, 0
    abertos = list(db.scalars(select(PedidoEntrega).where(PedidoEntrega.status.not_in(m.FECHADOS))))
    for p in abertos:
        if p.status == m.EM_VALIDACAO and p.entregue_em:
            cfg = configuracao(db, p.coligada_id, p.modulo)
            if ref - p.entregue_em >= timedelta(days=cfg.dias_aceite_automatico):
                p.aceite_automatico, p.concluido_em = True, ref
                historico(db, p, p.status, m.CONCLUIDO, p.solicitante_id,
                          f"Concluído automaticamente: {cfg.dias_aceite_automatico} dia(s) sem resposta de quem pediu")
                p.status = m.CONCLUIDO
                auto += 1
            continue
        sla = situacao_sla(p)
        for qual, sit in (("resposta", sla["resposta"]), ("solução", sla["solucao"])):
            if sit in ("EM_RISCO", "VENCIDO"):
                alvo = [p.responsavel_id] if p.responsavel_id else atendentes(db, p)
                for uid in alvo:
                    notificar(db, uid, "ENTREGAS", f"{p.numero}: prazo de {qual} {'vencido' if sit == 'VENCIDO' else 'em risco'}",
                              p.titulo, link=f"/entregas/{p.modulo.lower()}/pedidos/{p.id}",
                              chave=f"ent-sla-{p.id}-{qual}-{sit}", severidade="AVISO" if sit == "EM_RISCO" else "CRITICA",
                              origem_tipo="ENTREGA", origem_id=p.id)
                    avisos += 1
    db.commit()
    return f"{avisos} aviso(s) de prazo; {auto} pedido(s) concluído(s) por aceite automático"
