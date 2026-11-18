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
from datetime import timedelta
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
from app.modules.ponto_facial.models import BiometriaFacial, TentativaFacial, Totem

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


def criar(db: Session, ctx, nome: str, filial_id: int) -> tuple[Totem, str]:
    if filial_id not in (ctx.filiais_ids or []):
        raise RegraNegocio("Filial fora do seu acesso")
    codigo = "tablet-" + secrets.token_urlsafe(24)
    t = Totem(nome=nome.strip()[:60], filial_id=filial_id, token_hash=_hash(codigo), criado_por_id=ctx.usuario.id)
    db.add(t)
    db.flush()
    return t, codigo


def listar(db: Session, ctx) -> list[dict]:
    return [_out(t) for t in db.scalars(select(Totem).where(Totem.filial_id.in_(ctx.filiais_ids or [0]))
                                        .order_by(Totem.id.desc()))]


def desativar(db: Session, ctx, id: int) -> None:
    t = db.get(Totem, id)
    if t is None or t.filial_id not in (ctx.filiais_ids or []):
        raise RegraNegocio("Tablet não encontrado")
    t.ativo = False
    db.flush()


def totens_das_filiais(db: Session, filiais: list[int]) -> list[int]:
    return list(db.scalars(select(Totem.id).where(Totem.filial_id.in_(filiais or [0]))))


# ---- no tablet ------------------------------------------------------------------------------------------------------

def estado(db: Session, t: Totem) -> dict:
    from app.modules.core.models import Filial
    f = db.get(Filial, t.filial_id)
    return {"nome": t.nome, "filial": (f.nome_fantasia or f.razao_social) if f else str(t.filial_id),
            "ativo_piloto": svc.ativo(), "hora_referencia": svc._agora(),
            "aviso": "A hora válida é a do relógio de ponto (REP)."}


def desafio(db: Session, t: Totem) -> dict:
    svc.exigir_ativo()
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
    tp = vp.registrar_marcacao(db, SimpleNamespace(usuario=db.get(Usuario, usuario_id or t.criado_por_id)),
                               f"tablet-{d.nonce[:40]}", funcionario=f)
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
    return {"resultado": "APROVADA" if tp.estado == "CONFIRMADA" else tp.estado, "nome": f.nome, "cargo": jornada.cargo(db, f),
            "tipo_batida": tipo, "rotulo_batida": jornada.ROTULO.get(tipo, "Batida extra"),
            "hora": tp.hora_rep, "nsr": tp.nsr, "aviso": aviso, "mensagem": tp.mensagem,
            "batidas": jornada.resumo_dia(db, f, agora.date())["batidas"]}
