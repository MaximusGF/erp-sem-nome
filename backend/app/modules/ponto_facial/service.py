"""Ponto facial (claude-2) — regras do piloto.

Como funciona:
1. O aparelho (tablet da empresa ou o perfil, no cadastro) pede um desafio: o servidor sorteia para qual lado virar o
   rosto; uso único, 2 minutos.
2. O aparelho guia a pessoa por ~3 segundos (olhar de frente, virar para o lado pedido, voltar) e envia as fotos
   pequenas (JPEG). Nada de reconhecimento roda no aparelho.
3. O servidor analisa as fotos com OpenCV (visao.py: YuNet + SFace): exige rosto de frente, o giro para o lado certo
   (foto parada não gira), o mesmo rosto em todas as fotos, recusa reenvio da mesma foto e compara com o cadastro.
   Aprovado, registra pelo canal do REP que já existe (folha.v10_ponto.registrar_marcacao): a hora é do registrador.

Guardado: só o vetor do rosto (cifrado) e, por tentativa, uma miniatura para o RH conferir (cifrada).
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import secrets
from datetime import date, datetime, timedelta  # claude-2 — date: jornada do mês

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.fiscal.certificados import cifrar, decifrar
from app.modules.folha import v10_ponto as vp
from app.modules.folha.models import Funcionario
from app.modules.ponto_facial import visao
from app.modules.ponto_facial.models import BiometriaFacial, DesafioFacial, TentativaFacial

VERSAO_MODELO = visao.VERSAO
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
GIRO_MINIMO = 0.20          # quanto o rosto precisa MUDAR para o lado pedido, em relação à posição de frente da própria
#                             pessoa (nariz x meio dos olhos, em distâncias entre os olhos). Relativo: cada rosto e cada
#                             câmera têm um "zero" diferente; foto parada ou girada como papel não muda nada.
FRONTAL = 0.22              # até isso (absoluto) conta como "de frente"
COERENCIA_MAXIMA = 0.55     # distância (1 - cosseno) entre as fotos de frente da MESMA captura (troca de rosto = recusa).
#                             Igual ao limiar de reconhecimento: 0.40 recusava a mesma pessoa em webcam simples (foto
#                             tremida); rostos de pessoas diferentes ficam bem acima (SFace: > 0.65)
COERENCIA_GIRO = 0.60       # rosto virado x rosto de frente: mesma pessoa (foto de frente + cabeça de outro = recusa)
QUADROS_MAXIMO = 12


def antifraude_modo() -> str:
    """BLOQUEAR (padrão): foto/tela é recusada. OBSERVAR: só registra a nota, para calibrar sem barrar ninguém."""
    return "OBSERVAR" if os.getenv("PONTO_FACIAL_ANTIFRAUDE", "").strip().upper() == "OBSERVAR" else "BLOQUEAR"


def vivacidade_minima() -> float:
    try:
        return min(max(float(os.getenv("PONTO_FACIAL_VIVACIDADE_MIN", "0.5")), 0.1), 0.95)
    except ValueError:
        return 0.5
QUADRO_MAXIMO = 250_000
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
        return min(max(float(os.getenv("PONTO_FACIAL_LIMIAR", "0.55")), 0.3), 0.7)
    except ValueError:
        return 0.55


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
                                                   BiometriaFacial.estado == "ATIVA",
                                                   BiometriaFacial.versao_modelo == VERSAO_MODELO))


def pode_cadastrar(db: Session, funcionario_id: int) -> bool:
    """Primeiro cadastro é livre; depois de revogado, só com liberação do RH (quem pegar a sessão não troca o rosto)."""
    if biometria_ativa(db, funcionario_id):
        return False
    if db.scalar(select(BiometriaFacial.id).where(BiometriaFacial.funcionario_id == funcionario_id,
                                                  BiometriaFacial.estado == "ATIVA")):
        return True  # cadastro feito com o motor anterior: refazer com o atual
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
    from app.modules.folha.gestor_imediato import equipe_direta
    base["gestor"] = bool(departamentos_geridos(db, ctx.usuario.id)) or bool(equipe_direta(db, ctx.usuario.id))
    base["pessoal"] = pessoal_ativo()
    base["pendentes_gestor"] = jornada.contar_pendentes_gestor(db, ctx.usuario.id)
    from app.modules.ponto_facial import apuracao  # claude-2 — o colaborador vê o próprio mês (atrasos, a mais, banco)
    hoje = date.today()
    mes = apuracao.periodo(db, f, hoje.replace(day=1), hoje)
    base["jornada_mes"] = {k: v for k, v in mes.items() if k != "dias"} | {
        "dias": [{**x, "data": x["data"].isoformat()} for x in mes["dias"]]}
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
    acoes = [secrets.choice(ACOES)]  # um giro só: rápido, e foto parada não gira
    u, tt = _dono(ctx)
    d = DesafioFacial(usuario_id=u, totem_id=tt, nonce=secrets.token_urlsafe(32), finalidade=finalidade,
                      acoes=",".join(acoes), expira_em=_agora() + VALIDADE_DESAFIO)
    db.add(d)
    db.flush()
    return {"nonce": d.nonce, "acao": acoes[0], "acoes": acoes, "expira_em": d.expira_em,
            "quadros_frente": 5 if finalidade == "CADASTRO" else 3}


# ---- conferência (fotos → OpenCV) --------------------------------------------------------------------------------

def _dist(a: list[float], b: list[float]) -> float:
    """Distância de cosseno (0 = igual). Vetores com norma 1."""
    return 1.0 - sum(x * y for x, y in zip(a, b))


def _media(vs: list[list[float]]) -> list[float]:
    m = [sum(c) / len(vs) for c in zip(*vs)]
    n = math.sqrt(sum(x * x for x in m)) or 1.0
    return [x / n for x in m]


def _jpeg(dado: str) -> bytes:
    if "," in dado[:40]:
        dado = dado.split(",", 1)[1]
    try:
        raw = base64.b64decode(dado, validate=True)
    except ValueError:
        raise RegraNegocio("Foto inválida")
    if len(raw) > QUADRO_MAXIMO or not raw.startswith(b"\xff\xd8\xff"):
        raise RegraNegocio("Cada foto deve ser JPEG de até 250 KB")
    return raw


def _desafio_valido(db: Session, ctx, nonce: str, finalidade: str) -> tuple[DesafioFacial | None, str | None]:
    d = db.scalar(select(DesafioFacial).where(DesafioFacial.nonce == (nonce or "")))
    if d is None or (d.usuario_id, d.totem_id) != _dono(ctx) or d.finalidade != finalidade:
        return None, "Desafio não reconhecido: comece de novo"
    if d.usado_em is not None:
        return d, "Desafio já usado: comece de novo"
    if d.expira_em < _agora():
        return d, "Desafio expirou (2 minutos): comece de novo"
    d.usado_em = _agora()
    return d, None


def _registrar(db: Session, ctx, f: Funcionario | None, d: DesafioFacial | None, finalidade: str, resultado: str,
               mensagem: str, extra: dict, foto: bytes | None = None) -> TentativaFacial:
    u, tt = _dono(ctx)
    t = TentativaFacial(usuario_id=extra.get("usuario_id", u), totem_id=tt, funcionario_id=f.id if f else None,
                        desafio_id=d.id if d else None,
                        finalidade=finalidade, resultado=resultado, mensagem=mensagem, foto=foto,
                        ip=extra.get("ip"), aparelho=(extra.get("aparelho") or "")[:200] or None,
                        distancia=extra.get("distancia"), limiar=extra.get("limiar"),
                        assinatura=extra.get("assinatura"), tipo_batida=extra.get("tipo_batida"),
                        vivacidade=extra.get("vivacidade"))
    db.add(t)
    db.flush()
    return t


def _conferir_captura(db: Session, ctx, finalidade: str, dados, extra: dict, f: Funcionario | None = None):
    """Validações comuns ao cadastro e à marcação. Devolve (funcionario, desafio, vetores de frente, foto, falha|None).
    `f`: o colaborador já escolhido (cadastro feito pelo RH); no tablet ele é identificado depois."""
    exigir_ativo()
    if f is None and getattr(ctx, "totem", None) is None:
        f = _funcionario(db, ctx)
    brutos = list(dados.quadros or [])
    if not 3 <= len(brutos) <= QUADROS_MAXIMO:
        raise RegraNegocio(f"Envie de 3 a {QUADROS_MAXIMO} fotos")
    fotos = [_jpeg(q) for q in brutos]
    d, erro = _desafio_valido(db, ctx, dados.nonce, finalidade)
    if erro:
        return f, d, None, None, _registrar(db, ctx, f, d, finalidade, "DESAFIO_INVALIDO", erro, extra)
    extra["assinatura"] = hashlib.sha256(b"".join(fotos[:3])).hexdigest()
    if db.scalar(select(func.count()).select_from(TentativaFacial).where(TentativaFacial.assinatura == extra["assinatura"])):
        return f, d, None, None, _registrar(db, ctx, f, d, finalidade, "REPETIDA",
                                            "Fotos idênticas a um envio anterior: reenvio recusado", extra)
    analises = [visao.analisar(x) for x in fotos]
    frente = [i for i, a in enumerate(analises) if a and abs(a.giro) < FRONTAL]
    foto = cifrar(fotos[frente[0]]) if frente else cifrar(fotos[0])
    precisa = 3 if finalidade == "CADASTRO" else 2
    if len(frente) < precisa:
        return f, d, None, foto, _registrar(db, ctx, f, d, finalidade, "SEM_PROVA_DE_VIDA",
                                            "Não consegui ver o rosto de frente. Fique de frente, com luz no rosto, "
                                            "e tente de novo", extra, foto)
    lado = d.acoes.split(",")[0]
    sinal = 1 if lado == "ESQUERDA" else -1
    base = sum(analises[i].giro for i in frente) / len(frente)  # o "de frente" desta pessoa nesta câmera
    virou = [i for i, a in enumerate(analises) if a and i > frente[0] and sinal * (a.giro - base) >= GIRO_MINIMO]
    if not virou:
        return f, d, None, foto, _registrar(db, ctx, f, d, finalidade, "SEM_PROVA_DE_VIDA",
                                            "O rosto não virou para o lado pedido (foto parada não passa). "
                                            "Tente de novo, virando um pouco mais", extra, foto)
    vs = [analises[i].vetor for i in frente]
    pior = max((_dist(a, b) for i, a in enumerate(vs) for b in vs[i + 1:]), default=0.0)
    if pior > COERENCIA_MAXIMA:
        extra["distancia"] = round(pior, 4)  # para o RH calibrar: quanto as fotos de frente diferiram
        return f, d, None, foto, _registrar(db, ctx, f, d, finalidade, "CAPTURA_INCONSISTENTE",
                                            "As fotos não parecem ser do mesmo rosto: comece de novo", extra, foto)
    notas = [analises[i].real for i in frente if analises[i].real is not None]
    if notas:
        extra["vivacidade"] = round(sum(notas) / len(notas), 3)
        if antifraude_modo() == "BLOQUEAR" and extra["vivacidade"] < vivacidade_minima():
            return f, d, None, foto, _registrar(db, ctx, f, d, finalidade, "SEM_PROVA_DE_VIDA",
                                                "Parece foto ou tela, não um rosto ao vivo. Olhe direto para a câmera, "
                                                "com luz no rosto, e tente de novo", extra, foto)
    media = _media(vs)
    giro_dist = min(_dist(analises[i].vetor, media) for i in virou)
    if giro_dist > COERENCIA_GIRO:
        extra["distancia"] = round(giro_dist, 4)
        return f, d, None, foto, _registrar(db, ctx, f, d, finalidade, "CAPTURA_INCONSISTENTE",
                                            "O rosto que virou não é o mesmo que olhou de frente: comece de novo",
                                            extra, foto)
    return f, d, vs, foto, None


def cadastrar(db: Session, ctx, dados, extra: dict) -> dict:
    if not dados.aceite_termo:
        raise RegraNegocio("Para cadastrar o rosto é preciso aceitar o termo de uso da biometria")
    f = _funcionario(db, ctx)
    if not pode_cadastrar(db, f.id):
        raise RegraNegocio("Seu rosto já está cadastrado. Para refazer, peça ao RH para liberar um novo cadastro")
    f, d, vs, foto, falha = _conferir_captura(db, ctx, "CADASTRO", dados, extra)
    if falha:
        return {"resultado": falha.resultado, "mensagem": falha.mensagem}
    return _gravar_cadastro(db, ctx, f, d, vs, foto, extra, dono=ctx.usuario.id, por_rh=False)


def _rosto_de_outra_pessoa(db: Session, f: Funcionario, media: list[float]) -> Funcionario | None:
    """O mesmo rosto já cadastrado para outro colaborador (cadastro trocado ou duplicado)."""
    lim = limiar()
    for b, outro in db.execute(select(BiometriaFacial, Funcionario).join(
            Funcionario, Funcionario.id == BiometriaFacial.funcionario_id).where(
            BiometriaFacial.estado == "ATIVA", BiometriaFacial.versao_modelo == VERSAO_MODELO,
            BiometriaFacial.funcionario_id != f.id)):
        modelo = json.loads(decifrar(b.modelo))
        if modelo.get("media") and _dist(media, modelo["media"]) <= lim:
            return outro
    return None


def _gravar_cadastro(db: Session, ctx, f: Funcionario, d, vs, foto, extra: dict, dono: int, por_rh: bool) -> dict:
    media = _media(vs)
    outro = _rosto_de_outra_pessoa(db, f, media)
    if outro is not None:
        t = _registrar(db, ctx, f, d, "CADASTRO", "ROSTO_DUPLICADO", f"Rosto já cadastrado para {outro.nome}", extra, foto)
        return {"resultado": t.resultado,
                "mensagem": f"Este rosto já está cadastrado para {outro.nome} (matrícula {outro.matricula}). "
                            "Confira se o colaborador certo está na câmera; se for o caso, o RH exclui o outro cadastro."}
    for antiga in db.scalars(select(BiometriaFacial).where(BiometriaFacial.funcionario_id == f.id)):
        antiga.recadastro_liberado = False
        if antiga.estado == "ATIVA":  # cadastro do motor anterior: substituído pelo atual
            _revogar(antiga, ctx.usuario.id, "Substituído pelo cadastro no reconhecimento atual", liberar=False)
    modelo = {"media": media, "amostras": vs}
    db.add(BiometriaFacial(funcionario_id=f.id, usuario_id=dono, modelo=cifrar(json.dumps(modelo).encode()),
                           amostras=len(vs), versao_modelo=VERSAO_MODELO, termo_versao=TERMO_VERSAO,
                           consentimento_em=_agora(), cadastrado_por_id=ctx.usuario.id if por_rh else None))
    msg = "Rosto cadastrado pelo RH" if por_rh else "Rosto cadastrado"
    t = _registrar(db, ctx, f, d, "CADASTRO", "CADASTRADA", msg, extra, foto)
    return {"resultado": t.resultado, "nome": f.nome,
            "mensagem": (f"Rosto de {f.nome} cadastrado. Já pode bater o ponto no tablet." if por_rh else
                         "Rosto cadastrado. Já pode bater o ponto pelo reconhecimento facial.")}


# ---- cadastro presencial pelo RH (o colaborador na frente da câmera; não precisa ter usuário no ERP) -----------------

def _colaborador_do_rh(db: Session, ctx, funcionario_id: int) -> Funcionario:
    f = db.get(Funcionario, funcionario_id)
    if f is None or f.filial_id not in _filiais(ctx):
        raise RegraNegocio("Colaborador não encontrado nas suas filiais")
    if f.situacao != "ATIVO":
        raise RegraNegocio("Colaborador desligado")
    return f


def desafio_do_rh(db: Session, ctx, funcionario_id: int) -> dict:
    exigir_ativo()
    f = _colaborador_do_rh(db, ctx, funcionario_id)
    if biometria_ativa(db, f.id):
        raise RegraNegocio(f"{f.nome} já tem rosto cadastrado. Para refazer, exclua o cadastro atual em Cadastros")
    return _novo_desafio(db, ctx, "CADASTRO")


def cadastrar_pelo_rh(db: Session, ctx, funcionario_id: int, dados, extra: dict) -> dict:
    if not dados.aceite_termo:
        raise RegraNegocio("Confirme que o colaborador leu e autorizou o termo de uso da biometria")
    f = _colaborador_do_rh(db, ctx, funcionario_id)
    if biometria_ativa(db, f.id):
        raise RegraNegocio(f"{f.nome} já tem rosto cadastrado. Para refazer, exclua o cadastro atual em Cadastros")
    f, d, vs, foto, falha = _conferir_captura(db, ctx, "CADASTRO", dados, extra, f=f)
    if falha:
        return {"resultado": falha.resultado, "mensagem": falha.mensagem}
    from app.modules.folha.portal_ponto import _usuario_do_funcionario
    return _gravar_cadastro(db, ctx, f, d, vs, foto, extra, dono=_usuario_do_funcionario(db, f.id) or ctx.usuario.id,
                            por_rh=True)


def colaboradores(db: Session, ctx, busca: str | None = None) -> list[dict]:
    """Colaboradores ativos das filiais do RH, com a situação do rosto e se têm usuário no ERP."""
    from app.modules.folha.models import Departamento, IdentidadeFuncionario
    st = select(Funcionario).where(Funcionario.filial_id.in_(_filiais(ctx) or [0]), Funcionario.situacao == "ATIVO")
    if busca:
        st = st.where(func.lower(Funcionario.nome).contains(busca.strip().lower()) | (Funcionario.matricula == busca.strip()))
    ativos = {b.funcionario_id: b for b in db.scalars(select(BiometriaFacial).where(
        BiometriaFacial.estado == "ATIVA", BiometriaFacial.versao_modelo == VERSAO_MODELO))}
    com_usuario = set(db.scalars(select(IdentidadeFuncionario.funcionario_id).where(
        IdentidadeFuncionario.status == "VINCULADA")))
    out = []
    for f in db.scalars(st.order_by(Funcionario.nome).limit(500)):
        dep = db.get(Departamento, f.departamento_id)
        b = ativos.get(f.id)
        from app.modules.ponto_facial.jornada import cargo
        out.append({"id": f.id, "nome": f.nome, "matricula": f.matricula, "filial_id": f.filial_id, "cargo": cargo(db, f),
                    "departamento": dep.descricao if dep else None, "tem_rosto": b is not None,
                    "rosto_em": b.criado_em if b else None, "tem_usuario": f.id in com_usuario})
    return out


def marcar(db: Session, ctx, dados, extra: dict) -> dict:
    if not pessoal_ativo():
        raise RegraNegocio("O ponto é batido no tablet da empresa, pelo rosto")
    f = _funcionario(db, ctx)
    b = biometria_ativa(db, f.id)
    if b is None:
        raise RegraNegocio("Cadastre o seu rosto antes de bater o ponto por reconhecimento facial")
    if _bloqueado(db, ctx.usuario.id):
        t = _registrar(db, ctx, f, None, "MARCACAO", "BLOQUEADA", "Bloqueio por tentativas recusadas", extra)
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
            "intervalo_real": t.intervalo_real, "intervalo_previsto": t.intervalo_previsto,
            "vivacidade": t.vivacidade}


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
