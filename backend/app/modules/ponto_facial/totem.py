"""Ponto facial (claude-2) — tablet da empresa (totem): o colaborador toca em "Bater ponto", o tablet confere a prova de
vida e o servidor IDENTIFICA quem é entre os rostos cadastrados da filial (1:N). Reconhecido, registra a próxima batida
do dia pelo canal do REP em nome do próprio colaborador e devolve nome, batida e os horários do dia.

O tablet não usa login de pessoa: o RH o autoriza e recebe um código (mostrado uma vez; aqui só o hash). Sem o código
válido, nenhuma rota do tablet responde.
"""
from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timedelta  # claude-2 — datetime: exclusão do tablet
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.fiscal.certificados import decifrar
from app.modules.folha import portal_ponto as pp
from app.modules.folha import v10_ponto as vp
from app.modules.folha.models import Funcionario
from app.modules.ponto_facial import jornada
from app.modules.ponto_facial import service as svc
from app.modules.ponto_facial.models import BiometriaFacial, PedidoTablet, TentativaFacial, Totem

MARGEM = 0.10            # o segundo rosto mais parecido precisa estar ao menos isso mais longe (sem dúvida de quem é)
JANELA_REPETIDA = timedelta(minutes=2)  # a mesma pessoa de novo logo em seguida não gera outra batida


def _hash(codigo: str) -> str:
    return hashlib.sha256((codigo or "").strip().encode()).hexdigest()


def contexto(t: Totem) -> SimpleNamespace:
    return SimpleNamespace(usuario=None, totem=t)


def do_codigo(db: Session, codigo: str | None) -> Totem | None:
    if not codigo or len(codigo) > 100:
        return None
    t = db.scalar(select(Totem).where(Totem.token_hash == _hash(codigo), Totem.ativo.is_(True)))
    return t


# ---- cadastro (RH) ------------------------------------------------------------------------------------------------

def _out(t: Totem) -> dict:
    return {"id": t.id, "nome": t.nome, "filial_id": t.filial_id, "ativo": t.ativo, "criado_em": t.criado_em,
            "ultimo_uso_em": t.ultimo_uso_em}


# claude-2 — sem relógio de ponto (REP) ativo na filial a batida não tem onde ser registrada: avisar antes da câmera
SEM_REP = ("Este tablet ainda não registra ponto: a filial não tem um relógio de ponto (REP) que o sistema consiga usar. "
           "Avise o RH (Pessoas › Relógios de ponto).")


def tem_registrador(db: Session, filial_id: int) -> bool:
    """Há relógio ativo na filial e o sistema consegue falar com ele (hoje só o SIMULADO tem conector)."""
    try:
        vp.adaptador(vp.registrador_da_filial(db, filial_id))
        return True
    except RegraNegocio:
        return False


def criar(db: Session, ctx, nome: str, filial_id: int) -> tuple[Totem, str]:
    if filial_id not in (ctx.filiais_ids or []):
        raise RegraNegocio("Filial fora do seu acesso")
    codigo = "tablet-" + secrets.token_urlsafe(24)
    t = Totem(nome=nome.strip()[:60], filial_id=filial_id, token_hash=_hash(codigo), criado_por_id=ctx.usuario.id)
    db.add(t)
    db.flush()
    return t, codigo


def listar(db: Session, ctx) -> list[dict]:
    reps: dict[int, bool] = {}  # claude-2 — a lista mostra quando a filial do tablet não tem relógio de ponto
    return [{**_out(t), "registrador": reps.setdefault(t.filial_id, tem_registrador(db, t.filial_id))} for t in db.scalars(select(Totem).where(Totem.filial_id.in_(ctx.filiais_ids or [0]),
                                                            Totem.excluido_em.is_(None))  # claude-2
                                        .order_by(Totem.id.desc()))]


def desativar(db: Session, ctx, id: int) -> None:
    t = db.get(Totem, id)
    if t is None or t.filial_id not in (ctx.filiais_ids or []):
        raise RegraNegocio("Tablet não encontrado")
    t.ativo = False
    db.flush()


def excluir(db: Session, ctx, id: int) -> str:
    """claude-2 — o RH exclui o tablet. Sem nenhuma tentativa de ponto, ele é apagado de vez; com tentativas, sai da
    lista e para de funcionar, mas o registro fica, porque as batidas e tentativas guardam de qual tablet vieram."""
    from app.modules.ponto_facial.models import DesafioFacial, PedidoTablet, TentativaFacial
    t = db.get(Totem, id)
    if t is None or t.excluido_em is not None or t.filial_id not in (ctx.filiais_ids or []):
        raise RegraNegocio("Tablet não encontrado")
    usado = db.scalar(select(TentativaFacial.id).where(TentativaFacial.totem_id == t.id).limit(1))
    if usado:
        t.ativo, t.excluido_em = False, datetime.now()
        db.flush()
        return "ARQUIVADO"
    for d in db.scalars(select(DesafioFacial).where(DesafioFacial.totem_id == t.id)):
        db.delete(d)
    for p in db.scalars(select(PedidoTablet).where(PedidoTablet.totem_id == t.id)):
        p.totem_id = None
    db.flush()
    db.delete(t)
    db.flush()
    return "APAGADO"


def totens_das_filiais(db: Session, filiais: list[int]) -> list[int]:
    return list(db.scalars(select(Totem.id).where(Totem.filial_id.in_(filiais or [0]))))


# ---- no tablet ------------------------------------------------------------------------------------------------------

def estado(db: Session, t: Totem) -> dict:
    from app.modules.core.models import Filial
    f = db.get(Filial, t.filial_id)
    return {"nome": t.nome, "filial": (f.nome_fantasia or f.razao_social) if f else str(t.filial_id),
            "ativo_piloto": svc.ativo(), "hora_referencia": svc._agora(),
            "registrador": tem_registrador(db, t.filial_id), "aviso_registrador": SEM_REP,  # claude-2
            "aviso": "A hora válida é a do relógio de ponto (REP)."}


def desafio(db: Session, t: Totem) -> dict:
    svc.exigir_ativo()
    if not tem_registrador(db, t.filial_id):  # claude-2 — recusa antes de a pessoa olhar para a câmera
        raise RegraNegocio(SEM_REP)
    return svc._novo_desafio(db, contexto(t), "MARCACAO")


def identificar(db: Session, filial_id: int, media: list[float]) -> tuple[BiometriaFacial | None, float, float]:
    """Rosto mais parecido entre os cadastrados ativos da filial, a distância dele e a do segundo mais parecido."""
    melhor, d1, d2 = None, 9.0, 9.0
    for b in db.scalars(select(BiometriaFacial).join(Funcionario, Funcionario.id == BiometriaFacial.funcionario_id).where(
            BiometriaFacial.estado == "ATIVA", BiometriaFacial.versao_modelo == svc.VERSAO_MODELO,
            Funcionario.filial_id == filial_id, Funcionario.situacao == "ATIVO")):
        modelo = json.loads(decifrar(b.modelo))
        if not modelo.get("media"):
            continue
        d = min([svc._dist(media, modelo["media"])] + [svc._dist(media, a) for a in modelo.get("amostras", [])])
        if d < d1:
            melhor, d1, d2 = b, d, d1
        elif d < d2:
            d2 = d
    return melhor, round(d1, 4), round(d2, 4)


def marcar(db: Session, t: Totem, dados, extra: dict) -> dict:
    ctx = contexto(t)
    _f, d, vs, foto, falha = svc._conferir_captura(db, ctx, "MARCACAO", dados, extra)
    if falha:
        return {"resultado": falha.resultado, "mensagem": falha.mensagem}
    bio, dist, segundo = identificar(db, t.filial_id, svc._media(vs))
    lim = svc.limiar()
    extra.update(distancia=dist if bio else None, limiar=lim)
    if bio is None or dist > lim:
        svc._registrar(db, ctx, None, d, "MARCACAO", "NAO_RECONHECIDO", "Rosto não reconhecido entre os cadastrados",
                       extra, foto)
        return {"resultado": "NAO_RECONHECIDO",
                "mensagem": "Rosto não reconhecido. Cadastre o seu rosto no seu perfil do ERP ou procure o RH."}
    f = db.get(Funcionario, bio.funcionario_id)
    if segundo - dist < MARGEM:
        svc._registrar(db, ctx, f, d, "MARCACAO", "AMBIGUO", f"Dois rostos parecidos ({dist} x {segundo})", extra, foto)
        return {"resultado": "AMBIGUO", "mensagem": "Não deu para ter certeza de quem é. Tente de novo, de frente e com luz."}
    # colaborador sem usuário no ERP (cadastrado pelo RH) também bate ponto: o registro fica em nome de quem autorizou o
    # tablet, com o funcionário certo; quem tem usuário continua com os comprovantes no próprio portal
    usuario_id = pp._usuario_do_funcionario(db, f.id)
    extra["usuario_id"] = usuario_id
    agora = svc._agora()
    ultima = db.scalar(select(TentativaFacial).where(
        TentativaFacial.funcionario_id == f.id, TentativaFacial.resultado == "APROVADA",
        TentativaFacial.criado_em >= agora - JANELA_REPETIDA).order_by(TentativaFacial.id.desc()))
    if ultima is not None:
        svc._registrar(db, ctx, f, d, "MARCACAO", "JA_REGISTRADA", "Batida repetida em menos de 2 minutos", extra, foto)
        return {"resultado": "JA_REGISTRADA", "nome": f.nome, "cargo": jornada.cargo(db, f), "tipo_batida": ultima.tipo_batida,
                "rotulo_batida": jornada.ROTULO.get(ultima.tipo_batida or "", "Batida"),
                "mensagem": "Você acabou de bater o ponto. Nada foi registrado de novo.",
                "batidas": jornada.resumo_dia(db, f, agora.date())["batidas"]}
    from app.modules.core.models import Usuario
    tipo = jornada.tipo_para_marcar(db, f, None, agora)
    try:  # claude-2 — sem REP (ou canal fora do ar): a tentativa fica gravada para o RH ver, com o motivo
        with db.begin_nested():
            tp = vp.registrar_marcacao(db, SimpleNamespace(usuario=db.get(Usuario, usuario_id or t.criado_por_id)),
                                       f"tablet-{d.nonce[:40]}", funcionario=f)
    except RegraNegocio as e:
        svc._registrar(db, ctx, f, d, "MARCACAO", "SEM_REGISTRO", f"Reconhecido, mas a batida não foi registrada: {e}",
                       extra, foto)
        return {"resultado": "SEM_REGISTRO", "nome": f.nome, "cargo": jornada.cargo(db, f),
                "mensagem": f"Reconhecemos você, mas a batida NÃO foi registrada: {e}. Avise o RH."}
    real = prev = None
    if tipo == "VOLTA_ALMOCO":
        real, prev = jornada.conferir_intervalo(db, f, tp.hora_rep or agora)
    extra["tipo_batida"] = tipo
    tf = svc._registrar(db, ctx, f, d, "MARCACAO", "APROVADA", f"Reconhecido no tablet {t.nome}", extra, foto)
    tf.tentativa_ponto_id, tf.intervalo_real, tf.intervalo_previsto = tp.id, real, prev
    t.ultimo_uso_em = agora
    db.flush()
    aviso = (f"Almoço de {real} min; o previsto é {prev} min. A batida foi registrada."
             if real is not None and prev and real < prev else None)
    # claude-2 — jornada: atraso na entrada ou jornada passada (banco de horas / hora extra) aparece em vermelho
    from app.modules.ponto_facial import apuracao
    aviso_jornada, alerta, tipo_aviso = apuracao.aviso_na_batida(db, f, tipo, tp.hora_rep or agora)
    if tipo_aviso:  # mesmo aviso de divergência do ponto oficial: colaborador e gestor
        apuracao.avisar(db, f, (tp.hora_rep or agora).date(), tipo_aviso, f"{f.nome}: {aviso_jornada}")
    aviso = " ".join(x for x in (aviso, aviso_jornada) if x) or None
    return {"resultado": "APROVADA" if tp.estado == "CONFIRMADA" else tp.estado, "nome": f.nome, "cargo": jornada.cargo(db, f),
            "tipo_batida": tipo, "rotulo_batida": jornada.ROTULO.get(tipo, "Batida extra"),
            "hora": tp.hora_rep, "nsr": tp.nsr, "aviso": aviso, "alerta": alerta or bool(aviso), "mensagem": tp.mensagem,
            "batidas": jornada.resumo_dia(db, f, agora.date())["batidas"]}


# ---- claude-2 — pedido de autorização feito pelo tablet (o RH recebe o aviso e aprova) --------------------------------
PEDIDO_MINUTOS = 15
PEDIDOS_PENDENTES_MAX = 20     # no sistema inteiro (o pedido é público: limita abuso)
PEDIDOS_POR_IP = 3             # por endereço, na janela de 15 minutos


def _agora_utc():
    from datetime import datetime
    return datetime.utcnow()


def pedir(db: Session, token_hash: str, ip: str | None, aparelho: str | None) -> PedidoTablet:
    """O tablet gera o próprio código secreto e manda só o hash; recebe um número de 6 dígitos para mostrar ao RH."""
    import re
    if not re.fullmatch(r"[0-9a-f]{64}", token_hash or ""):
        raise RegraNegocio("Pedido inválido")
    agora = _agora_utc()
    if db.scalar(select(Totem.id).where(Totem.token_hash == token_hash)):
        raise RegraNegocio("Este tablet já está autorizado")
    pendentes = list(db.scalars(select(PedidoTablet).where(PedidoTablet.status == "PENDENTE", PedidoTablet.expira_em > agora)))
    existente = next((p for p in pendentes if p.token_hash == token_hash), None)
    if existente:
        return existente
    if len(pendentes) >= PEDIDOS_PENDENTES_MAX:
        raise RegraNegocio("Muitos pedidos aguardando o RH; tente de novo em alguns minutos")
    if ip and sum(1 for p in pendentes if p.ip == ip) >= PEDIDOS_POR_IP:
        raise RegraNegocio("Já há pedidos deste aparelho aguardando o RH; aguarde a resposta")
    em_uso = {p.numero for p in pendentes}
    numero = f"{secrets.randbelow(900000) + 100000}"
    while numero in em_uso:
        numero = f"{secrets.randbelow(900000) + 100000}"
    p = PedidoTablet(numero=numero, token_hash=token_hash, ip=(ip or "")[:64] or None, aparelho=(aparelho or "")[:200] or None,
                     expira_em=agora + timedelta(minutes=PEDIDO_MINUTOS))
    db.add(p)
    db.flush()
    _avisar_rh(db, p)
    return p


def _avisar_rh(db: Session, p: PedidoTablet) -> None:
    """Sino de quem autoriza tablets (RH_PONTO aprovar) em qualquer empresa e dos administradores."""
    from app.modules.core.models import Coligada, Usuario
    from app.modules.seguranca.service import permissoes
    from app.modules.workflow.notificacoes import notificar
    coligadas = list(db.scalars(select(Coligada.id)))
    for u in db.scalars(select(Usuario).where(Usuario.ativo.is_(True))):
        if not u.admin and not any("aprovar" in permissoes(db, u, c)[0].get("RH_PONTO", set()) for c in coligadas):
            continue
        notificar(db, u.id, "PONTO_TABLET", f"Tablet pedindo autorização · número {p.numero}",
                  "Um tablet pediu para registrar ponto. Confira se o número na tela dele é o mesmo e aprove em RH › Ponto facial › Tablets.",
                  link="/folha/ponto-facial?aba=tablets", chave=f"pedido-tablet-{p.id}", severidade="AVISO",
                  origem_tipo="PEDIDO_TABLET", origem_id=p.id)


def situacao_pedido(db: Session, numero: str, token_hash: str) -> dict:
    p = db.scalar(select(PedidoTablet).where(PedidoTablet.numero == numero, PedidoTablet.token_hash == token_hash))
    if p is None:
        raise RegraNegocio("Pedido não encontrado")
    if p.status == "PENDENTE" and p.expira_em <= _agora_utc():
        return {"status": "EXPIRADO"}
    out = {"status": p.status, "expira_em": p.expira_em}
    if p.status == "APROVADO" and p.totem_id:
        t = db.get(Totem, p.totem_id)
        out.update({"nome": t.nome, "filial_id": t.filial_id})
    return out


def pedidos_pendentes(db: Session) -> list[dict]:
    agora = _agora_utc()
    return [{"id": p.id, "numero": p.numero, "aparelho": p.aparelho, "ip": p.ip, "criado_em": p.criado_em, "expira_em": p.expira_em}
            for p in db.scalars(select(PedidoTablet).where(PedidoTablet.status == "PENDENTE", PedidoTablet.expira_em > agora)
                                .order_by(PedidoTablet.id.desc()))]


def decidir_pedido(db: Session, ctx, pedido_id: int, aprovar: bool, numero: str, nome: str | None, filial_id: int | None) -> PedidoTablet:
    p = db.get(PedidoTablet, pedido_id)
    if p is None or p.status != "PENDENTE" or p.expira_em <= _agora_utc():
        raise RegraNegocio("Pedido não está mais aguardando (expirou ou já foi decidido)")
    if (numero or "").strip() != p.numero:
        raise RegraNegocio("O número não confere com o do pedido: confira a tela do tablet")
    if aprovar:
        if not nome or not nome.strip():
            raise RegraNegocio("Dê um nome ao tablet (ex.: Recepção)")
        if filial_id not in (ctx.filiais_ids or []):
            raise RegraNegocio("Filial fora do seu acesso")
        t = Totem(nome=nome.strip()[:60], filial_id=filial_id, token_hash=p.token_hash, criado_por_id=ctx.usuario.id)
        db.add(t)
        db.flush()
        p.totem_id = t.id
    p.status = "APROVADO" if aprovar else "RECUSADO"
    p.decidido_por_id, p.decidido_em = ctx.usuario.id, _agora_utc()
    from app.modules.workflow.models import Notificacao
    for n in db.scalars(select(Notificacao).where(Notificacao.origem_tipo == "PEDIDO_TABLET", Notificacao.origem_id == p.id,
                                                  Notificacao.resolvida_em.is_(None))):
        n.resolvida_em = _agora_utc()  # o aviso some do sino de todo o RH
    return p
