"""Ponto facial (claude-2) — regras do piloto.

Como funciona:
1. O navegador pede um desafio: o servidor sorteia a ordem dos movimentos (virar à esquerda/direita), uso único, 2 min.
2. O navegador acompanha o rosto pela câmera (face-api, modelos servidos pelo próprio ERP), confere os movimentos e
   calcula o vetor do rosto (128 números) nos quadros de frente. A foto do rosto NÃO sai do aparelho no cadastro além de
   uma miniatura para auditoria; o modelo guardado é só o vetor, cifrado.
3. O servidor confere desafio, sequência dos movimentos, coerência entre os quadros (o mesmo rosto do começo ao fim),
   reenvio do mesmo vetor e a distância até o rosto cadastrado. Aprovado, registra pelo canal do REP que já existe
   (folha.v10_ponto.registrar_marcacao): a hora é do registrador, nunca do aparelho.

Limite conhecido do piloto: o vetor é calculado no navegador. Um atacante que domine o navegador e tenha o vetor do rosto
de outra pessoa poderia forjar o envio; por isso o desafio é de uso único, o reenvio do mesmo vetor é recusado e cada
tentativa guarda uma miniatura para o RH conferir. Para uso oficial, a conferência vai para o servidor ou para o
equipamento homologado (Fase 2).
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import secrets
from datetime import datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.fiscal.certificados import cifrar, decifrar
from app.modules.folha import v10_ponto as vp
from app.modules.folha.models import Funcionario
from app.modules.ponto_facial.models import BiometriaFacial, DesafioFacial, TentativaFacial

VERSAO_MODELO = "face-api 1.7.15 / recognition-128"
TERMO_VERSAO = "2026-11-piloto"
TERMO = (
    "Autorizo o Grupo IJP a tratar a minha biometria facial exclusivamente para registrar e conferir o meu ponto, "
    "na fase piloto. Sei que: (1) é um dado pessoal sensível (LGPD, art. 11); (2) só o vetor numérico do meu rosto é "
    "guardado, cifrado, sem a foto do cadastro; (3) cada tentativa de marcação guarda uma miniatura para auditoria do RH; "
    "(4) posso pedir ao RH, a qualquer momento, a exclusão da minha biometria (quem exclui é o RH); (5) o ponto continua "
    "podendo ser registrado pelo relógio físico ou com o RH se eu não quiser usar o rosto."
)
ACOES = ("ESQUERDA", "DIREITA")
VALIDADE_DESAFIO = timedelta(minutes=2)
GIRO_MINIMO = 0.18          # deslocamento do nariz em relação ao meio dos olhos, em distâncias entre os olhos
COERENCIA_MAXIMA = 0.45     # distância máxima entre os quadros da MESMA captura (troca de rosto no meio = recusa)
COERENCIA_GIRO = 0.65       # rosto virado x rosto de frente: mesma pessoa (foto de frente + cabeça de outro = recusa)
FALHAS_PARA_BLOQUEIO = 5
JANELA_BLOQUEIO = timedelta(minutes=15)
FOTO_MAXIMA = 250_000
FALHAS = ("ROSTO_DIFERENTE", "SEM_PROVA_DE_VIDA", "CAPTURA_INCONSISTENTE", "REPETIDA", "DESAFIO_INVALIDO")


def ativo() -> bool:
    return os.getenv("PONTO_FACIAL_ATIVO", "false").strip().lower() in ("1", "true", "sim", "yes")


def pessoal_ativo() -> bool:
    """Bater o ponto pelo próprio celular/computador. Padrão: desligado — o ponto é batido no tablet da empresa."""
    return os.getenv("PONTO_FACIAL_PESSOAL", "false").strip().lower() in ("1", "true", "sim", "yes")


def _dono(ctx) -> tuple[int | None, int | None]:
    """(usuario_id, totem_id) de quem pede o desafio: o colaborador logado ou o tablet da empresa."""
    totem = getattr(ctx, "totem", None)
    return (None, totem.id) if totem is not None else (ctx.usuario.id, None)


def limiar() -> float:
    try:
        return min(max(float(os.getenv("PONTO_FACIAL_LIMIAR", "0.5")), 0.3), 0.6)
    except ValueError:
        return 0.5


def exigir_ativo() -> None:
    if not ativo():
        raise RegraNegocio("O piloto do ponto facial está desligado neste ambiente (PONTO_FACIAL_ATIVO)")


def _agora() -> datetime:
    return datetime.now().replace(microsecond=0)


def _funcionario(db: Session, ctx) -> Funcionario:
    from app.modules.folha.portal import meu_funcionario
    f = meu_funcionario(db, ctx)
    if f.situacao != "ATIVO":
        raise RegraNegocio("Funcionário desligado")
    return f


def biometria_ativa(db: Session, funcionario_id: int) -> BiometriaFacial | None:
    return db.scalar(select(BiometriaFacial).where(BiometriaFacial.funcionario_id == funcionario_id,
                                                   BiometriaFacial.estado == "ATIVA"))


def pode_cadastrar(db: Session, funcionario_id: int) -> bool:
    """Primeiro cadastro é livre; depois de revogado, só com liberação do RH (quem pegar a sessão não troca o rosto)."""
    if biometria_ativa(db, funcionario_id):
        return False
    ultima = db.scalar(select(BiometriaFacial).where(BiometriaFacial.funcionario_id == funcionario_id)
                       .order_by(BiometriaFacial.id.desc()))
    return ultima is None or ultima.recadastro_liberado


def _bloqueado(db: Session, usuario_id: int) -> bool:
    desde = _agora() - JANELA_BLOQUEIO
    recentes = list(db.scalars(select(TentativaFacial.resultado).where(
        TentativaFacial.usuario_id == usuario_id, TentativaFacial.finalidade == "MARCACAO",
        TentativaFacial.criado_em >= desde).order_by(TentativaFacial.id.desc()).limit(FALHAS_PARA_BLOQUEIO)))
    return len(recentes) == FALHAS_PARA_BLOQUEIO and all(r in FALHAS + ("BLOQUEADA",) for r in recentes)


def meu_estado(db: Session, ctx) -> dict:
    base = {"ativo": ativo(), "termo": TERMO, "termo_versao": TERMO_VERSAO, "limiar": limiar(),
            "versao_modelo": VERSAO_MODELO}
    if not ativo():
        return {**base, "vinculado": False, "cadastrado": False, "pode_cadastrar": False, "tentativas": []}
    try:
        f = _funcionario(db, ctx)
    except RegraNegocio as e:
        return {**base, "vinculado": False, "aviso": str(e), "cadastrado": False, "pode_cadastrar": False,
                "tentativas": []}
    from app.modules.folha.portal_ponto import departamentos_geridos
    from app.modules.ponto_facial import jornada
    b = biometria_ativa(db, f.id)
    ts = db.scalars(select(TentativaFacial).where(TentativaFacial.usuario_id == ctx.usuario.id)
                    .order_by(TentativaFacial.id.desc()).limit(15))
    hoje = _agora().date()
    base["hoje"] = jornada.resumo_dia(db, f, hoje)
    base["dias"] = [jornada.resumo_dia(db, f, hoje - timedelta(days=n)) for n in range(1, 8)
                    if hoje - timedelta(days=n) >= f.data_admissao]
    base["gestor"] = bool(departamentos_geridos(db, ctx.usuario.id))
    base["pessoal"] = pessoal_ativo()
    base["pendentes_gestor"] = jornada.contar_pendentes_gestor(db, ctx.usuario.id)
    return {**base, "vinculado": True, "funcionario": {"id": f.id, "nome": f.nome, "matricula": f.matricula},
            "cadastrado": b is not None, "cadastrado_em": b.criado_em if b else None,
            "pode_cadastrar": pode_cadastrar(db, f.id), "bloqueado": _bloqueado(db, ctx.usuario.id),
            "tentativas": [tentativa_out(db, t, com_distancia=True) for t in ts]}


def emitir_desafio(db: Session, ctx, finalidade: str) -> dict:
    exigir_ativo()
    f = _funcionario(db, ctx)
    if finalidade == "CADASTRO" and not pode_cadastrar(db, f.id):
        raise RegraNegocio("Seu rosto já está cadastrado. Para refazer, peça ao RH para liberar um novo cadastro")
    if finalidade == "MARCACAO":
        if not pessoal_ativo():
            raise RegraNegocio("O ponto é batido no tablet da empresa, pelo rosto. Aqui você cadastra o rosto e "
                               "acompanha as suas batidas")
        if not biometria_ativa(db, f.id):
            raise RegraNegocio("Cadastre o seu rosto antes de bater o ponto por reconhecimento facial")
        if _bloqueado(db, ctx.usuario.id):
            raise RegraNegocio("Muitas tentativas recusadas seguidas: aguarde 15 minutos ou registre no relógio físico")
    return _novo_desafio(db, ctx, finalidade)


def _novo_desafio(db: Session, ctx, finalidade: str) -> dict:
    primeira = secrets.choice(ACOES)
    acoes = [primeira, next(a for a in ACOES if a != primeira)]
    u, tt = _dono(ctx)
    d = DesafioFacial(usuario_id=u, totem_id=tt, nonce=secrets.token_urlsafe(32), finalidade=finalidade,
                      acoes=",".join(acoes), expira_em=_agora() + VALIDADE_DESAFIO)
    db.add(d)
    db.flush()
    return {"nonce": d.nonce, "acoes": acoes, "expira_em": d.expira_em, "giro_minimo": GIRO_MINIMO,
            "amostras": 5 if finalidade == "CADASTRO" else 3}


# ---- conferência -----------------------------------------------------------------------------------------------

def _vetores(brutos: list, minimo: int = 3, maximo: int = 10) -> list[list[float]]:
    if not isinstance(brutos, list) or not minimo <= len(brutos) <= maximo:
        raise RegraNegocio(f"Envie de {minimo} a {maximo} quadros do rosto")
    out = []
    for v in brutos:
        if not isinstance(v, list) or len(v) != 128:
            raise RegraNegocio("Vetor do rosto inválido")
        try:
            fl = [float(x) for x in v]
        except (TypeError, ValueError):
            raise RegraNegocio("Vetor do rosto inválido")
        if not all(math.isfinite(x) and abs(x) < 1.5 for x in fl) or math.sqrt(sum(x * x for x in fl)) < 0.1:
            raise RegraNegocio("Vetor do rosto inválido")
        out.append(fl)
    return out


def _dist(a: list[float], b: list[float]) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def _media(vs: list[list[float]]) -> list[float]:
    return [sum(c) / len(vs) for c in zip(*vs)]


def _assinatura(v: list[float]) -> str:
    return hashlib.sha256(",".join(f"{x:.4f}" for x in v).encode()).hexdigest()


def _foto(dado: str | None) -> bytes | None:
    if not dado:
        return None
    if "," in dado[:40]:
        dado = dado.split(",", 1)[1]
    try:
        raw = base64.b64decode(dado, validate=True)
    except ValueError:
        raise RegraNegocio("Miniatura inválida")
    if len(raw) > FOTO_MAXIMA or not raw.startswith(b"\xff\xd8\xff"):
        raise RegraNegocio("Miniatura deve ser JPEG de até 250 KB")
    return cifrar(raw)


def _desafio_valido(db: Session, ctx, nonce: str, finalidade: str, passos: list) -> tuple[DesafioFacial | None, str | None]:
    d = db.scalar(select(DesafioFacial).where(DesafioFacial.nonce == (nonce or "")))
    if d is None or (d.usuario_id, d.totem_id) != _dono(ctx) or d.finalidade != finalidade:
        return None, "Desafio não reconhecido: comece de novo"
    if d.usado_em is not None:
        return d, "Desafio já usado: comece de novo"
    if d.expira_em < _agora():
        return d, "Desafio expirou (2 minutos): comece de novo"
    d.usado_em = _agora()
    esperado = d.acoes.split(",")
    feitos = [str(p.get("acao", "")) for p in (passos or []) if isinstance(p, dict)]
    if feitos != esperado:
        return d, "SEM_PROVA_DE_VIDA:Os movimentos não seguiram a ordem pedida"
    for p in passos:
        try:
            giro = float(p.get("giro"))
        except (TypeError, ValueError):
            return d, "SEM_PROVA_DE_VIDA:Movimento sem medida"
        if (p["acao"] == "ESQUERDA" and giro < GIRO_MINIMO) or (p["acao"] == "DIREITA" and giro > -GIRO_MINIMO):
            return d, "SEM_PROVA_DE_VIDA:O rosto não virou o suficiente (foto parada não passa)"
    return d, None


def _registrar(db: Session, ctx, f: Funcionario | None, d: DesafioFacial | None, finalidade: str, resultado: str,
               mensagem: str, extra: dict, foto: bytes | None = None) -> TentativaFacial:
    u, tt = _dono(ctx)
    t = TentativaFacial(usuario_id=extra.get("usuario_id", u), totem_id=tt, funcionario_id=f.id if f else None,
                        desafio_id=d.id if d else None,
                        finalidade=finalidade, resultado=resultado, mensagem=mensagem, foto=foto,
                        ip=extra.get("ip"), aparelho=(extra.get("aparelho") or "")[:200] or None,
                        distancia=extra.get("distancia"), limiar=extra.get("limiar"),
                        assinatura=extra.get("assinatura"), tipo_batida=extra.get("tipo_batida"))
    db.add(t)
    db.flush()
    return t


def _conferir_captura(db: Session, ctx, finalidade: str, dados, extra: dict):
    """Validações comuns ao cadastro e à marcação. Devolve (funcionario, desafio, vetores, foto, falha|None)."""
    exigir_ativo()
    f = None if getattr(ctx, "totem", None) is not None else _funcionario(db, ctx)  # no tablet: identificado depois
    foto = _foto(dados.foto)
    d, erro = _desafio_valido(db, ctx, dados.nonce, finalidade, dados.passos)
    if erro:
        res, _, msg = erro.partition(":") if erro.startswith("SEM_PROVA_DE_VIDA:") else ("DESAFIO_INVALIDO", "", erro)
        return f, d, None, foto, _registrar(db, ctx, f, d, finalidade, res, msg or erro, extra, foto)
    vs = _vetores(dados.descritores)
    pior = max(_dist(a, b) for i, a in enumerate(vs) for b in vs[i + 1:])
    if pior > COERENCIA_MAXIMA:
        return f, d, None, foto, _registrar(db, ctx, f, d, finalidade, "CAPTURA_INCONSISTENTE",
                                            "Os quadros não parecem ser do mesmo rosto: comece de novo", extra, foto)
    media = _media(vs)
    giros = _vetores(getattr(dados, "descritores_giro", None) or [], minimo=len(d.acoes.split(",")), maximo=4)
    if max(_dist(g, media) for g in giros) > COERENCIA_GIRO:
        return f, d, None, foto, _registrar(db, ctx, f, d, finalidade, "CAPTURA_INCONSISTENTE",
                                            "O rosto que virou não é o mesmo que olhou de frente: comece de novo",
                                            extra, foto)
    extra["assinatura"] = _assinatura(media)
    if db.scalar(select(func.count()).select_from(TentativaFacial).where(TentativaFacial.assinatura == extra["assinatura"])):
        return f, d, None, foto, _registrar(db, ctx, f, d, finalidade, "REPETIDA",
                                            "Captura idêntica a uma anterior: reenvio recusado", extra, foto)
    return f, d, vs, foto, None


def cadastrar(db: Session, ctx, dados, extra: dict) -> dict:
    if not dados.aceite_termo:
        raise RegraNegocio("Para cadastrar o rosto é preciso aceitar o termo de uso da biometria")
    f = _funcionario(db, ctx)
    if not pode_cadastrar(db, f.id):
        raise RegraNegocio("Seu rosto já está cadastrado. Para refazer, peça ao RH para liberar um novo cadastro")
    if len(dados.descritores or []) < 5:
        raise RegraNegocio("O cadastro precisa de 5 quadros do rosto")
    f, d, vs, foto, falha = _conferir_captura(db, ctx, "CADASTRO", dados, extra)
    if falha:
        return {"resultado": falha.resultado, "mensagem": falha.mensagem}
    for antiga in db.scalars(select(BiometriaFacial).where(BiometriaFacial.funcionario_id == f.id)):
        antiga.recadastro_liberado = False
    modelo = {"media": _media(vs), "amostras": vs}
    db.add(BiometriaFacial(funcionario_id=f.id, usuario_id=ctx.usuario.id, modelo=cifrar(json.dumps(modelo).encode()),
                           amostras=len(vs), versao_modelo=VERSAO_MODELO, termo_versao=TERMO_VERSAO,
                           consentimento_em=_agora()))
    t = _registrar(db, ctx, f, d, "CADASTRO", "CADASTRADA", "Rosto cadastrado", extra, foto)
    return {"resultado": t.resultado, "mensagem": "Rosto cadastrado. Já pode bater o ponto pelo reconhecimento facial."}


def marcar(db: Session, ctx, dados, extra: dict) -> dict:
    if not pessoal_ativo():
        raise RegraNegocio("O ponto é batido no tablet da empresa, pelo rosto")
    f = _funcionario(db, ctx)
    b = biometria_ativa(db, f.id)
    if b is None:
        raise RegraNegocio("Cadastre o seu rosto antes de bater o ponto por reconhecimento facial")
    if _bloqueado(db, ctx.usuario.id):
        t = _registrar(db, ctx, f, None, "MARCACAO", "BLOQUEADA", "Bloqueio por tentativas recusadas", extra,
                       _foto(dados.foto))
        return {"resultado": t.resultado, "mensagem": "Muitas tentativas recusadas seguidas: aguarde 15 minutos"}
    f, d, vs, foto, falha = _conferir_captura(db, ctx, "MARCACAO", dados, extra)
    if falha:
        return {"resultado": falha.resultado, "mensagem": falha.mensagem}
    modelo = json.loads(decifrar(b.modelo))
    dist = round(_dist(_media(vs), modelo["media"]), 4)
    lim = limiar()
    extra.update(distancia=dist, limiar=lim)
    if dist > lim:
        t = _registrar(db, ctx, f, d, "MARCACAO", "ROSTO_DIFERENTE",
                       "O rosto não confere com o cadastrado: ponto NÃO registrado", extra, foto)
        return {"resultado": t.resultado, "mensagem": t.mensagem, "distancia": dist, "limiar": lim}
    from app.modules.ponto_facial import jornada
    tipo = jornada.tipo_para_marcar(db, f, getattr(dados, "tipo_batida", None), _agora())
    tp = vp.registrar_marcacao(db, ctx, f"facial-{d.nonce[:40]}")
    real = prev = None
    if tipo == "VOLTA_ALMOCO":
        real, prev = jornada.conferir_intervalo(db, f, tp.hora_rep or _agora())
    extra["tipo_batida"] = tipo
    t = _registrar(db, ctx, f, d, "MARCACAO", "APROVADA", "Rosto conferido", extra, foto)
    t.tentativa_ponto_id, t.intervalo_real, t.intervalo_previsto = tp.id, real, prev
    db.flush()
    aviso = None
    if real is not None and prev and real < prev:
        aviso = (f"Seu almoço foi de {real} min e o previsto é {prev} min. A batida foi registrada e o RH verá o "
                 "intervalo menor.")
    return {"resultado": "APROVADA", "mensagem": "Rosto conferido.", "distancia": dist, "limiar": lim,
            "tipo_batida": tipo, "rotulo_batida": jornada.ROTULO.get(tipo, "Batida extra"), "aviso": aviso,
            "intervalo_real": real, "intervalo_previsto": prev, "ponto": vp.tentativa_out(tp)}


def pedir_exclusao(db: Session, ctx, motivo: str) -> None:
    """LGPD: o titular pede a exclusão; quem exclui é o RH (o colaborador não apaga a própria biometria)."""
    from app.modules.ponto_facial import jornada
    f = _funcionario(db, ctx)
    if biometria_ativa(db, f.id) is None:
        raise RegraNegocio("Você não tem rosto cadastrado")
    jornada.pedir_exclusao(db, ctx, f, motivo)


def _revogar(b: BiometriaFacial, por: int, motivo: str, liberar: bool) -> None:
    b.estado, b.revogada_em, b.revogada_por_id, b.motivo_revogacao = "REVOGADA", _agora(), por, motivo
    b.modelo = cifrar(b"{}")  # o vetor sai do banco na revogação; fica só o registro de que existiu
    b.recadastro_liberado = liberar


# ---- gestão (RH) ------------------------------------------------------------------------------------------------

def _filiais(ctx) -> list[int]:
    return list(ctx.filiais_ids or [])


def biometrias(db: Session, ctx) -> list[dict]:
    rows = db.execute(select(BiometriaFacial, Funcionario).join(Funcionario, Funcionario.id == BiometriaFacial.funcionario_id)
                      .where(Funcionario.filial_id.in_(_filiais(ctx))).order_by(BiometriaFacial.id.desc())).all()
    return [{"id": b.id, "funcionario_id": f.id, "funcionario": f.nome, "matricula": f.matricula, "estado": b.estado,
             "cadastrada_em": b.criado_em, "amostras": b.amostras, "termo_versao": b.termo_versao,
             "revogada_em": b.revogada_em, "motivo_revogacao": b.motivo_revogacao,
             "recadastro_liberado": b.recadastro_liberado} for b, f in rows]


def _biometria_gerida(db: Session, ctx, id: int) -> BiometriaFacial:
    b = db.get(BiometriaFacial, id)
    f = db.get(Funcionario, b.funcionario_id) if b else None
    if b is None or f is None or f.filial_id not in _filiais(ctx):
        raise RegraNegocio("Cadastro facial não encontrado")
    return b


def revogar(db: Session, ctx, id: int, motivo: str, liberar: bool) -> None:
    b = _biometria_gerida(db, ctx, id)
    if b.estado == "ATIVA":
        _revogar(b, ctx.usuario.id, motivo, liberar)
    else:
        b.recadastro_liberado = liberar
        b.motivo_revogacao = motivo
    db.flush()


def tentativa_out(db: Session, t: TentativaFacial, com_distancia: bool = True) -> dict:
    return {"id": t.id, "quando": t.criado_em, "finalidade": t.finalidade, "resultado": t.resultado,
            "mensagem": t.mensagem, "distancia": t.distancia if com_distancia else None, "limiar": t.limiar,
            "tem_foto": t.foto is not None, "tentativa_ponto_id": t.tentativa_ponto_id, "ip": t.ip,
            "aparelho": t.aparelho, "funcionario_id": t.funcionario_id, "tipo_batida": t.tipo_batida,
            "intervalo_real": t.intervalo_real, "intervalo_previsto": t.intervalo_previsto}


def tentativas(db: Session, ctx, funcionario_id: int | None = None) -> list[dict]:
    from app.modules.ponto_facial.totem import totens_das_filiais
    # inclui as tentativas do tablet sem rosto reconhecido (sem funcionário), para o RH ver quem tentou
    q = (select(TentativaFacial, Funcionario).outerjoin(Funcionario, Funcionario.id == TentativaFacial.funcionario_id)
         .where(or_(Funcionario.filial_id.in_(_filiais(ctx)),
                    TentativaFacial.totem_id.in_(totens_das_filiais(db, _filiais(ctx)) or [0]))))
    if funcionario_id:
        q = q.where(TentativaFacial.funcionario_id == funcionario_id)
    rows = db.execute(q.order_by(TentativaFacial.id.desc()).limit(200)).all()
    return [{**tentativa_out(db, t), "funcionario": f.nome if f else "Rosto não reconhecido",
             "matricula": f.matricula if f else None, "pelo_tablet": t.totem_id is not None} for t, f in rows]


def foto_da_tentativa(db: Session, ctx, id: int) -> bytes:
    t = db.get(TentativaFacial, id)
    from app.modules.ponto_facial.totem import totens_das_filiais
    f = db.get(Funcionario, t.funcionario_id) if t and t.funcionario_id else None
    visivel = (f is not None and f.filial_id in _filiais(ctx)) or (
        t is not None and t.totem_id is not None and t.totem_id in totens_das_filiais(db, _filiais(ctx)))
    if t is None or t.foto is None or not visivel:
        raise RegraNegocio("Miniatura não encontrada")
    return decifrar(t.foto)
