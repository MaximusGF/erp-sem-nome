"""claude-2 — Studio: a cena da revisão como árvore de nós e os comandos que a alteram.

Regras (aditivo §2, §6.1–6.4 e capítulo 2.3 da especificação mestra):
  - unidades: milímetros e quatérnio (x, y, z, w), Z para cima; a tela converte para o three.js (Y para cima);
  - toda alteração é um comando com inverso registrado (desfazer e refazer exatos); posição e giro são gravados como
    valores absolutos, nunca somados quadro a quadro; um arraste inteiro vira um só comando;
  - nó travado não se mexe; o pai nunca vira descendente do filho; remover leva a subárvore para a lixeira (desfazer
    restaura); duplicar cria chaves novas para toda a subárvore;
  - componente e subcomponente (chave semântica do modelo, ex.: "porta-esquerda/puxador") guardam só o que a
    instância mudou: posição, giro, visibilidade, material por slot e, depois, o valor da junta.
"""
from __future__ import annotations

import json
import math
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.studio import modelos as M
from app.modules.studio.models import NoCena, RevisaoStudio

TIPOS = ("IMOVEL", "PAVIMENTO", "AMBIENTE", "GRUPO", "OBJETO", "ABERTURA")
PAIS = {"PAVIMENTO": {"IMOVEL"}, "AMBIENTE": {"PAVIMENTO"}, "GRUPO": {"PAVIMENTO", "AMBIENTE", "GRUPO"},
        "OBJETO": {"PAVIMENTO", "AMBIENTE", "GRUPO", "OBJETO"}, "ABERTURA": {"AMBIENTE"}}
# arquitetura (etapa 2 do aditivo): as paredes são as arestas do contorno do ambiente (a planta 2D e o 3D são o mesmo
# dado); cada parede pode ter altura, espessura e cor próprias. Porta, janela e passagem são nós ABERTURA filhos do
# ambiente, presos a uma parede pela distância desde o início dela: mexer a parede leva a abertura junto.
TIPOS_ABERTURA = ("PORTA", "JANELA", "PASSAGEM")
ABERTURA_PADRAO = {"PORTA": ([800, 40, 2100], 0), "JANELA": ([1200, 40, 1200], 1000), "PASSAGEM": ([900, 40, 2100], 0)}
ESPESSURA_PADRAO_MM = 120
LIMITE_MM = 1_000_000          # 1 km a partir da origem do imóvel
DIMENSAO_MAX_MM = 100_000
PROPS_MAX = 20_000             # bytes de JSON por nó


# ---- validação de valores -----------------------------------------------------------------------------------------

def _vetor(v, n: int, nome: str, limite: float = LIMITE_MM) -> list[float]:
    if not isinstance(v, (list, tuple)) or len(v) != n:
        raise RegraNegocio(f"{nome}: informe {n} números")
    try:
        out = [float(x) for x in v]
    except (TypeError, ValueError):
        raise RegraNegocio(f"{nome}: valores inválidos")
    if any(not math.isfinite(x) or abs(x) > limite for x in out):
        raise RegraNegocio(f"{nome}: valor fora do limite (±{limite:,.0f})".replace(",", "."))
    return out


def _quaternio(q) -> list[float]:
    x, y, z, w = _vetor(q, 4, "Rotação", 10)
    n = math.sqrt(x * x + y * y + z * z + w * w)
    if n < 1e-9:
        raise RegraNegocio("Rotação inválida (quatérnio nulo)")
    return [x / n, y / n, z / n, w / n]


def _dimensoes(d) -> list[float]:
    out = _vetor(d, 3, "Dimensões", DIMENSAO_MAX_MM)
    if any(x <= 0 for x in out):
        raise RegraNegocio("Dimensões devem ser positivas")
    return out


def _nome(s) -> str:
    s = str(s or "").strip()
    if not 1 <= len(s) <= 120:
        raise RegraNegocio("Nome: de 1 a 120 caracteres")
    return s


def _segmentos_cruzam(a, b, c, d) -> bool:
    def lado(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2, d3, d4 = lado(c, d, a), lado(c, d, b), lado(a, b, c), lado(a, b, d)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0))


def validar_contorno(contorno) -> list[list[float]]:
    if not isinstance(contorno, list) or not 3 <= len(contorno) <= 200:
        raise RegraNegocio("Contorno do ambiente: de 3 a 200 vértices")
    pts = [_vetor(p, 2, "Vértice do contorno") for p in contorno]
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)) / 2
    if abs(area) < 250_000:  # 0,25 m²
        raise RegraNegocio("Ambiente pequeno demais (área menor que 0,25 m²)")
    for i in range(n):
        for j in range(i + 1, n):
            if abs(i - j) in (1, n - 1):
                continue
            if _segmentos_cruzam(pts[i], pts[(i + 1) % n], pts[j], pts[(j + 1) % n]):
                raise RegraNegocio("O contorno do ambiente se cruza: corrija os vértices")
    return pts


def _validar_props(tipo: str, props: dict) -> dict:
    if not isinstance(props, dict):
        raise RegraNegocio("Propriedades inválidas")
    if len(json.dumps(props)) > PROPS_MAX:
        raise RegraNegocio("Propriedades grandes demais")
    if tipo == "AMBIENTE":
        if "contorno_mm" in props:
            props["contorno_mm"] = validar_contorno(props["contorno_mm"])
        if "pe_direito_mm" in props:
            pd = float(props["pe_direito_mm"])
            if not 2000 <= pd <= 8000:
                raise RegraNegocio("Pé-direito de 2.000 a 8.000 mm")
            props["pe_direito_mm"] = pd
        if props.get("paredes") is not None:
            n = len(props.get("contorno_mm") or [])
            props["paredes"] = [_parede_valor(x) for x in _paredes(props, n)]
    if tipo == "ABERTURA":
        t = props.get("tipo_abertura", "PORTA")
        if t not in TIPOS_ABERTURA:
            raise RegraNegocio("Abertura: porta, janela ou passagem")
        try:
            props["parede"] = int(props.get("parede", 0))
            props["distancia_mm"] = float(props.get("distancia_mm", 0))
            props["peitoril_mm"] = float(props.get("peitoril_mm", ABERTURA_PADRAO[t][1]))
        except (TypeError, ValueError):
            raise RegraNegocio("Abertura: parede, distância e peitoril numéricos")
        if not all(math.isfinite(props[k]) for k in ("distancia_mm", "peitoril_mm")):
            raise RegraNegocio("Abertura: valores inválidos")
        props["tipo_abertura"] = t
        if props.setdefault("lado", "ESQUERDA") not in ("ESQUERDA", "DIREITA"):
            raise RegraNegocio("Lado da dobradiça: esquerda ou direita")
        if int(props.setdefault("folhas", 1)) not in (1, 2):
            raise RegraNegocio("Folhas: 1 ou 2")
    return props


def _paredes(props: dict, n: int) -> list[dict]:
    """Uma entrada por aresta do contorno (só com o que difere do padrão do ambiente)."""
    lst = props.get("paredes") or []
    return [dict(lst[i]) if i < len(lst) and isinstance(lst[i], dict) else {} for i in range(n)]


def _parede_valor(p: dict) -> dict:
    out = {}
    if p.get("altura_mm") is not None:
        out["altura_mm"] = float(p["altura_mm"])
        if not 100 <= out["altura_mm"] <= 8000:
            raise RegraNegocio("Altura da parede de 100 a 8.000 mm")
    if p.get("espessura_mm") is not None:
        out["espessura_mm"] = float(p["espessura_mm"])
        if not 30 <= out["espessura_mm"] <= 1000:
            raise RegraNegocio("Espessura da parede de 30 a 1.000 mm")
    if p.get("cor") is not None:
        out["cor"] = _material_valor({"cor": p["cor"]})["cor"]
    return out


def _comprimentos(c: list) -> list[float]:
    return [math.dist(c[i], c[(i + 1) % len(c)]) for i in range(len(c))]


# ---- acesso aos nós -----------------------------------------------------------------------------------------------

def _no(db: Session, r: RevisaoStudio, chave, vivo: bool = True) -> NoCena:
    n = db.scalar(select(NoCena).where(NoCena.revisao_id == r.id, NoCena.chave == str(chave or "")))
    if n is None or (vivo and n.removido):
        raise RegraNegocio("Elemento não encontrado nesta revisão")
    return n


def _vivos(db: Session, r: RevisaoStudio) -> list[NoCena]:
    return list(db.scalars(select(NoCena).where(NoCena.revisao_id == r.id, NoCena.removido.is_(False))
                           .order_by(NoCena.ordem, NoCena.id)))


def _subarvore(db: Session, r: RevisaoStudio, raiz: NoCena) -> list[NoCena]:
    todos = _vivos(db, r)
    filhos: dict[str | None, list[NoCena]] = {}
    for n in todos:
        filhos.setdefault(n.pai_chave, []).append(n)
    out, pilha = [], [raiz]
    while pilha:
        n = pilha.pop()
        out.append(n)
        pilha.extend(filhos.get(n.chave, []))
    return out


def _livre(n: NoCena) -> None:
    if n.bloqueado:
        raise RegraNegocio(f"{n.nome} está travado: destrave para alterar")


def _pose(n: NoCena) -> dict:
    return {"posicao_mm": [n.px, n.py, n.pz], "rotacao_q": [n.qx, n.qy, n.qz, n.qw]}


def _aplicar_pose(n: NoCena, d: dict) -> None:
    if "posicao_mm" in d:
        n.px, n.py, n.pz = _vetor(d["posicao_mm"], 3, "Posição")
    if "rotacao_q" in d:
        n.qx, n.qy, n.qz, n.qw = _quaternio(d["rotacao_q"])


def _proxima_ordem(db: Session, r: RevisaoStudio, pai: str | None) -> int:
    return 1 + max((n.ordem for n in _vivos(db, r) if n.pai_chave == pai), default=-1)


# ---- comandos -----------------------------------------------------------------------------------------------------
# cada um recebe (db, r, dados) e devolve (resultado, inverso)

def _criar(db: Session, r: RevisaoStudio, d: dict):
    tipo = str(d.get("tipo") or "")
    if tipo not in TIPOS or tipo == "IMOVEL":
        raise RegraNegocio("Tipo de elemento inválido")
    pai = _no(db, r, d.get("pai"))
    if pai.tipo not in PAIS[tipo]:
        raise RegraNegocio(f"{tipo.lower().capitalize()} não pode ficar dentro de {pai.tipo.lower()}")
    chave = str(d.get("chave") or uuid.uuid4().hex)[:32]
    if db.scalar(select(NoCena.id).where(NoCena.revisao_id == r.id, NoCena.chave == chave)):
        raise RegraNegocio("Chave de elemento repetida")
    n = NoCena(revisao_id=r.id, chave=chave, pai_chave=pai.chave, tipo=tipo, nome=_nome(d.get("nome")),
               ordem=_proxima_ordem(db, r, pai.chave), modelo=(str(d["modelo"])[:60] if d.get("modelo") else None),
               produto_id=int(d["produto_id"]) if d.get("produto_id") else None,
               propriedades=json.dumps(_validar_props(tipo, dict(d.get("propriedades") or {})), ensure_ascii=False))
    _aplicar_pose(n, {k: d[k] for k in ("posicao_mm", "rotacao_q") if k in d})
    if d.get("dimensoes_mm") is not None:
        n.lx, n.ly, n.lz = _dimensoes(d["dimensoes_mm"])
    if tipo == "AMBIENTE" and "contorno_mm" not in json.loads(n.propriedades):
        raise RegraNegocio("Ambiente precisa do contorno (vértices em mm)")
    if tipo == "ABERTURA" and n.lx is None:
        n.lx, n.ly, n.lz = ABERTURA_PADRAO[json.loads(n.propriedades)["tipo_abertura"]][0]
    k = M.chave_modelo(n.modelo)
    if tipo == "OBJETO" and (n.modelo or "").startswith("catalogo:"):
        v = _versao_catalogo_publicada(db, n.modelo)
        if n.lx is None:
            n.lx, n.ly, n.lz = v.lx, v.ly, v.lz
        k = M.chave_modelo(v.modelo_base)
    if tipo == "OBJETO" and k:
        if n.lx is None:
            n.lx, n.ly, n.lz = M.MODELOS[k][1]
        if k == "PLANTA":  # variação de silhueta determinística, guardada na instância
            props = json.loads(n.propriedades)
            props.setdefault("semente", uuid.uuid4().int % 2_147_483_647)
            n.propriedades = json.dumps(props, ensure_ascii=False)
    db.add(n)
    db.flush()
    if tipo == "ABERTURA":
        validar_aberturas(db, r, pai)
    avisos = []
    if tipo == "OBJETO" and d.get("socket"):
        _encaixar_em(db, r, n, pai, str(d["socket"]), _pose(n))
    elif tipo == "OBJETO":
        avisos = verificar_colisao(db, r, n)
    return {"chave": chave, **({"avisos": avisos} if avisos else {})}, {"tipo": "no.remover", "dados": {"chave": chave}}


def _revalidar(db: Session, r, n: NoCena) -> None:
    """Depois de mudar uma abertura ou um ambiente, as aberturas do ambiente continuam cabendo nas paredes."""
    db.flush()
    if n.tipo == "ABERTURA":
        validar_aberturas(db, r, _no(db, r, n.pai_chave))
    elif n.tipo == "AMBIENTE":
        validar_aberturas(db, r, n)


def _transformar(db: Session, r, d: dict):
    n = _no(db, r, d.get("chave"))
    _livre(n)
    antes = _pose(n)
    _aplicar_pose(n, d)
    avisos = []
    if n.tipo == "OBJETO":
        db.flush()
        enc = _props(n).get("encaixe")
        if enc:  # encaixado: continua dentro do encaixe (a altura é a da superfície)
            _encaixar_em(db, r, n, _no(db, r, n.pai_chave), enc["socket"], _pose(n))
        else:
            avisos = verificar_colisao(db, r, n)
    return {"chave": n.chave, **_pose(n), **({"avisos": avisos} if avisos else {})}, \
        {"tipo": "no.transformar", "dados": {"chave": n.chave, **antes}}


def _dimensionar(db: Session, r, d: dict):
    n = _no(db, r, d.get("chave"))
    _livre(n)
    antes = [n.lx, n.ly, n.lz]
    n.lx, n.ly, n.lz = _dimensoes(d.get("dimensoes_mm"))
    _revalidar(db, r, n)
    avisos = []
    if n.tipo == "OBJETO":
        db.flush()
        politica = _def(n).get("politica")
        if politica == "FIXO" and None not in antes and [round(x, 2) for x in antes] != [round(x, 2) for x in (n.lx, n.ly, n.lz)]:
            raise RegraNegocio(f"{n.nome} é um produto de medida fixa: troque o modelo em vez de esticar")
        if politica == "UNIFORME" and None not in antes and antes[0]:
            f = n.lx / antes[0]
            if abs(n.ly - antes[1] * f) > 0.5 or abs(n.lz - antes[2] * f) > 0.5:
                raise RegraNegocio(f"{n.nome} muda de tamanho por igual: use a mesma proporção nas três medidas")
        avisos = _conferir_conteudo(db, r, n) + (verificar_colisao(db, r, n) if not _props(n).get("encaixe") else [])
    inv = {"chave": n.chave, "dimensoes_mm": antes} if None not in antes else None
    return {"chave": n.chave, **({"avisos": avisos} if avisos else {})}, ({"tipo": "no.dimensionar", "dados": inv} if inv else None)


def _propriedades(db: Session, r, d: dict):
    n = _no(db, r, d.get("chave"))
    _livre(n)
    novas = d.get("propriedades")
    if not isinstance(novas, dict) or not novas:
        raise RegraNegocio("Informe as propriedades a alterar")
    atuais = json.loads(n.propriedades or "{}")
    antes = {k: atuais.get(k) for k in novas}
    for k, v in novas.items():
        if v is None:
            atuais.pop(k, None)
        else:
            atuais[k] = v
    n.propriedades = json.dumps(_validar_props(n.tipo, atuais), ensure_ascii=False)
    if n.tipo == "AMBIENTE" and "contorno_mm" not in atuais:
        raise RegraNegocio("Ambiente precisa do contorno")
    _revalidar(db, r, n)
    return {"chave": n.chave}, {"tipo": "no.propriedades", "dados": {"chave": n.chave, "propriedades": antes}}


def _simples(campo: str, conv, rotulo: str):
    def cmd(db: Session, r, d: dict):
        n = _no(db, r, d.get("chave"))
        if campo != "bloqueado":
            _livre(n)
        antes = getattr(n, campo)
        setattr(n, campo, conv(d.get(campo)))
        return {"chave": n.chave}, {"tipo": rotulo, "dados": {"chave": n.chave, campo: antes}}
    return cmd


def _reparentar(db: Session, r, d: dict):
    n = _no(db, r, d.get("chave"))
    _livre(n)
    if n.tipo in ("IMOVEL", "ABERTURA"):
        raise RegraNegocio("O imóvel não tem pai" if n.tipo == "IMOVEL" else "A abertura fica na parede do seu ambiente")
    novo = _no(db, r, d.get("pai"))
    if novo.tipo not in PAIS[n.tipo]:
        raise RegraNegocio(f"{n.tipo.lower().capitalize()} não pode ficar dentro de {novo.tipo.lower()}")
    if novo.chave in {x.chave for x in _subarvore(db, r, n)}:
        raise RegraNegocio("Um elemento não pode ficar dentro de si mesmo")
    antes = {"chave": n.chave, "pai": n.pai_chave, **_pose(n)}
    n.pai_chave = novo.chave
    n.ordem = _proxima_ordem(db, r, novo.chave)
    _aplicar_pose(n, d)  # a tela manda a pose local que preserva a posição no mundo
    return {"chave": n.chave}, {"tipo": "no.reparentar", "dados": antes}


def _estado_lugar(n: NoCena) -> dict:
    return {"pai": n.pai_chave, **_pose(n), "encaixe": _props(n).get("encaixe")}


def _por_no_lugar(db: Session, r, n: NoCena, e: dict) -> None:
    pai = _no(db, r, e.get("pai"))
    if pai.chave == n.chave:
        raise RegraNegocio("Lugar inválido")
    n.pai_chave = pai.chave
    _aplicar_pose(n, e)
    props = _props(n)
    if e.get("encaixe"):
        props["encaixe"] = e["encaixe"]
    else:
        props.pop("encaixe", None)
    n.propriedades = json.dumps(props, ensure_ascii=False)


def _remover(db: Session, r, d: dict):
    """Remove a subárvore (lixeira). Objeto com conteúdo encaixado exige decidir (aditivo T31): REMOVER junto ou
    SOLTAR no ambiente, mantendo a posição no mundo (a tela manda o lugar de cada item: pai e pose local)."""
    n = _no(db, r, d.get("chave"))
    if n.tipo == "IMOVEL":
        raise RegraNegocio("O imóvel não pode ser removido")
    _livre(n)
    repor = {}
    encaixados = [x for x in _vivos(db, r) if x.pai_chave == n.chave and _props(x).get("encaixe")]
    if encaixados and n.tipo == "OBJETO":
        modo = d.get("conteudo")
        if modo not in ("REMOVER", "SOLTAR"):
            raise RegraNegocio(f"{n.nome} tem {len(encaixados)} item(ns) encaixado(s): escolha remover junto ou soltar no ambiente")
        if modo == "SOLTAR":
            lugares = d.get("soltar") or {}
            for x in encaixados:
                if x.chave not in lugares:
                    raise RegraNegocio(f"Informe onde fica {x.nome} ao soltar")
                repor[x.chave] = _estado_lugar(x)
                _por_no_lugar(db, r, x, {**lugares[x.chave], "encaixe": None})
            db.flush()
    chaves = [x.chave for x in _subarvore(db, r, n)]
    for x in _subarvore(db, r, n):
        x.removido = True
    return {"chaves": chaves}, {"tipo": "no.restaurar", "dados": {"chaves": chaves, **({"repor": repor} if repor else {})}}


def _remover_lista(db: Session, r, d: dict):
    chaves = [str(c) for c in (d.get("chaves") or [])]
    repor = {}
    for c, e in (d.get("soltar") or {}).items():
        x = _no(db, r, c)
        repor[c] = _estado_lugar(x)
        _por_no_lugar(db, r, x, e)
    for c in chaves:
        _no(db, r, c).removido = True
    return {"chaves": chaves}, {"tipo": "no.restaurar", "dados": {"chaves": chaves, **({"repor": repor} if repor else {})}}


def _restaurar(db: Session, r, d: dict):
    chaves = [str(c) for c in (d.get("chaves") or [])]
    if not chaves:
        raise RegraNegocio("Nada para restaurar")
    for c in chaves:
        x = _no(db, r, c, vivo=False)
        if not x.removido:
            raise RegraNegocio("Elemento não está na lixeira")
        x.removido = False
    soltar = {}
    for c, e in (d.get("repor") or {}).items():
        x = _no(db, r, c)
        soltar[c] = _estado_lugar(x)
        _por_no_lugar(db, r, x, e)
    return {"chaves": chaves}, {"tipo": "no.remover_lista", "dados": {"chaves": chaves, **({"soltar": soltar} if soltar else {})}}


def _duplicar(db: Session, r, d: dict):
    raiz = _no(db, r, d.get("chave"))
    if raiz.tipo in ("IMOVEL", "PAVIMENTO"):
        raise RegraNegocio("Duplique ambientes, grupos ou objetos")
    desloc = _vetor(d.get("deslocamento_mm") or [0, 0, 0], 3, "Deslocamento")
    sub = _subarvore(db, r, raiz)
    if d.get("com_conteudo") is False:  # T22: sem o conteúdo encaixado (e o que estiver dentro dele)
        fora: set[str] = set()
        for x in sub:
            if x is not raiz and _props(x).get("encaixe"):
                fora |= {y.chave for y in _subarvore(db, r, x)}
        sub = [x for x in sub if x.chave not in fora]
    novas = {x.chave: uuid.uuid4().hex for x in sub}
    for x in sub:
        c = NoCena(revisao_id=r.id, chave=novas[x.chave], pai_chave=novas.get(x.pai_chave, x.pai_chave), tipo=x.tipo,
                   nome=x.nome if x is not raiz else f"{x.nome} (cópia)"[:120], ordem=x.ordem, px=x.px, py=x.py, pz=x.pz,
                   qx=x.qx, qy=x.qy, qz=x.qz, qw=x.qw, lx=x.lx, ly=x.ly, lz=x.lz, modelo=x.modelo, produto_id=x.produto_id,
                   propriedades=x.propriedades, materiais=x.materiais, componentes=x.componentes, visivel=x.visivel)
        if x is raiz:
            c.px, c.py, c.pz = x.px + desloc[0], x.py + desloc[1], x.pz + desloc[2]
            c.ordem = _proxima_ordem(db, r, x.pai_chave)
            if x.tipo == "ABERTURA":  # a cópia vai para o lado, na mesma parede
                p = json.loads(x.propriedades)
                p["distancia_mm"] = float(p["distancia_mm"]) + (x.lx or 0) + 100
                c.propriedades = json.dumps(p, ensure_ascii=False)
        db.add(c)
    db.flush()
    if raiz.tipo == "ABERTURA":
        validar_aberturas(db, r, _no(db, r, raiz.pai_chave))
    return {"chave": novas[raiz.chave], "chaves": list(novas.values())}, \
        {"tipo": "no.remover", "dados": {"chave": novas[raiz.chave]}}


def _material_valor(v):
    if v is None:
        return None
    if not isinstance(v, dict) or not (v.get("cor") or v.get("material")):
        raise RegraNegocio("Material: informe a cor ou o material")
    cor = v.get("cor")
    if cor is not None and not (isinstance(cor, str) and len(cor) == 7 and cor.startswith("#")):
        raise RegraNegocio("Cor no formato #RRGGBB")
    out = {k: v[k] for k in ("cor", "material", "rugosidade", "metalico", "transmissao") if v.get(k) is not None}
    for k in ("rugosidade", "metalico", "transmissao"):
        if k in out and not 0 <= float(out[k]) <= 1:
            raise RegraNegocio(f"{k}: de 0 a 1")
    return out


def _material(db: Session, r, d: dict):
    n = _no(db, r, d.get("chave"))
    _livre(n)
    slot = str(d.get("slot") or "").strip()[:60]
    if not slot:
        raise RegraNegocio("Informe a parte (slot) do material")
    mats = json.loads(n.materiais or "{}")
    antes = mats.get(slot)
    novo = _material_valor(d.get("material"))
    if novo is None:
        mats.pop(slot, None)
    else:
        mats[slot] = novo
    n.materiais = json.dumps(mats, ensure_ascii=False)
    return {"chave": n.chave}, {"tipo": "no.material", "dados": {"chave": n.chave, "slot": slot, "material": antes}}


def _componente(db: Session, r, d: dict):
    """Alterações de um componente/subcomponente da instância. `alteracoes` com valor nulo volta ao padrão do modelo."""
    n = _no(db, r, d.get("chave"))
    _livre(n)
    comp = str(d.get("componente") or "").strip()
    if not 1 <= len(comp) <= 120 or comp.startswith("/") or "//" in comp:
        raise RegraNegocio("Componente inválido")
    alt = d.get("alteracoes")
    comps = json.loads(n.componentes or "{}")
    antes = comps.get(comp)
    if alt is None:
        comps.pop(comp, None)
    else:
        if not isinstance(alt, dict):
            raise RegraNegocio("Alterações inválidas")
        atual = dict(antes or {})
        for k, v in alt.items():
            if k not in ("posicao_mm", "rotacao_q", "visivel", "materiais"):
                raise RegraNegocio(f"Alteração desconhecida: {k}")
            if v is None:
                atual.pop(k, None)
            elif k == "posicao_mm":
                atual[k] = _vetor(v, 3, "Posição do componente")
            elif k == "rotacao_q":
                atual[k] = _quaternio(v)
            elif k == "visivel":
                atual[k] = bool(v)
            elif k == "junta":
                atual[k] = float(v)
            else:
                if not isinstance(v, dict):
                    raise RegraNegocio("Materiais do componente: slot -> material")
                atual[k] = {str(s)[:60]: _material_valor(m) for s, m in v.items() if m is not None}
        if atual:
            comps[comp] = atual
        else:
            comps.pop(comp, None)
    n.componentes = json.dumps(comps, ensure_ascii=False)
    return {"chave": n.chave, "componente": comp}, \
        {"tipo": "componente.ajustar", "dados": {"chave": n.chave, "componente": comp, "substituir": True, "alteracoes": antes}}


def _componente_cmd(db: Session, r, d: dict):
    if d.get("substituir"):  # usado pelo desfazer: volta exatamente ao estado anterior
        n = _no(db, r, d.get("chave"))
        comps = json.loads(n.componentes or "{}")
        comp = str(d.get("componente"))
        antes = comps.get(comp)
        if d.get("alteracoes") is None:
            comps.pop(comp, None)
        else:
            comps[comp] = d["alteracoes"]
        n.componentes = json.dumps(comps, ensure_ascii=False)
        return {"chave": n.chave, "componente": comp}, \
            {"tipo": "componente.ajustar", "dados": {"chave": n.chave, "componente": comp, "substituir": True, "alteracoes": antes}}
    return _componente(db, r, d)


# ---- arquitetura: paredes e aberturas -----------------------------------------------------------------------------

def _aberturas(db: Session, r, amb: NoCena) -> list[NoCena]:
    return [n for n in _vivos(db, r) if n.pai_chave == amb.chave and n.tipo == "ABERTURA"]


def validar_aberturas(db: Session, r, amb: NoCena) -> None:
    """Toda abertura cabe na sua parede (comprimento e altura) e não encosta em outra da mesma parede."""
    props = json.loads(amb.propriedades or "{}")
    c = props.get("contorno_mm") or []
    n, comp = len(c), _comprimentos(c)
    paredes, pd = _paredes(props, n), float(props.get("pe_direito_mm") or 2700)
    por_parede: dict[int, list] = {}
    for a in _aberturas(db, r, amb):
        p = json.loads(a.propriedades or "{}")
        i = p.get("parede")
        if not isinstance(i, int) or not 0 <= i < n:
            raise RegraNegocio(f"{a.nome}: parede inexistente")
        larg, alt, dist, peit = a.lx or 0, a.lz or 0, float(p.get("distancia_mm", 0)), float(p.get("peitoril_mm", 0))
        if dist < -0.01 or dist + larg > comp[i] + 0.01:
            raise RegraNegocio(f"{a.nome} não cabe na parede {i + 1} ({comp[i]:,.0f} mm)".replace(",", "."))
        h = paredes[i].get("altura_mm") or pd
        if peit < -0.01 or peit + alt > h + 0.01:
            raise RegraNegocio(f"{a.nome} passa da altura da parede {i + 1} ({h:,.0f} mm)".replace(",", "."))
        por_parede.setdefault(i, []).append((dist, dist + larg, a.nome))
    for i, faixas in por_parede.items():
        faixas.sort()
        for (_, fim, nome), (ini, _, outro) in zip(faixas, faixas[1:]):
            if ini < fim - 0.01:
                raise RegraNegocio(f"{nome} e {outro} se sobrepõem na parede {i + 1}")


def _ambiente_livre(db: Session, r, d: dict) -> NoCena:
    n = _no(db, r, d.get("chave"))
    if n.tipo != "AMBIENTE":
        raise RegraNegocio("Escolha um ambiente")
    _livre(n)
    return n


def _foto(db: Session, r, amb: NoCena) -> dict:
    props = json.loads(amb.propriedades or "{}")
    return {"chave": amb.chave, "contorno_mm": props["contorno_mm"], "paredes": props.get("paredes"),
            "aberturas": {a.chave: {k: json.loads(a.propriedades)[k] for k in ("parede", "distancia_mm")}
                          for a in _aberturas(db, r, amb)}}


def _nova_geometria(db: Session, r, amb: NoCena, contorno: list, paredes: list | None, posicoes: dict) -> dict:
    """Grava contorno, paredes e a posição das aberturas; valida tudo; devolve o inverso (a foto de antes)."""
    antes = _foto(db, r, amb)
    props = json.loads(amb.propriedades or "{}")
    props["contorno_mm"] = contorno
    if paredes is None:
        props.pop("paredes", None)
    else:
        props["paredes"] = paredes
    amb.propriedades = json.dumps(_validar_props("AMBIENTE", props), ensure_ascii=False)
    for a in _aberturas(db, r, amb):
        if a.chave in posicoes:
            p = json.loads(a.propriedades)
            p["parede"] = int(posicoes[a.chave]["parede"])
            p["distancia_mm"] = round(float(posicoes[a.chave]["distancia_mm"]), 3)
            a.propriedades = json.dumps(p, ensure_ascii=False)
    db.flush()
    validar_aberturas(db, r, amb)
    return {"tipo": "ambiente.geometria", "dados": antes}


def _reprojetar(db: Session, r, amb: NoCena, velho: list, novo: list, mapa) -> dict:
    """Mantém cada abertura no mesmo ponto do mundo: o início dela é projetado na parede nova (mapa: parede velha ->
    parede nova)."""
    out = {}
    for a in _aberturas(db, r, amb):
        p = json.loads(a.propriedades)
        i, dist = int(p["parede"]), float(p["distancia_mm"])
        va, vb = velho[i], velho[(i + 1) % len(velho)]
        lv = math.dist(va, vb) or 1
        pt = (va[0] + (vb[0] - va[0]) * dist / lv, va[1] + (vb[1] - va[1]) * dist / lv)
        j = mapa(i)
        na, nb = novo[j], novo[(j + 1) % len(novo)]
        ln = math.dist(na, nb) or 1
        out[a.chave] = {"parede": j, "distancia_mm": ((pt[0] - na[0]) * (nb[0] - na[0]) + (pt[1] - na[1]) * (nb[1] - na[1])) / ln}
    return out


def _parede_indice(c: list, d: dict) -> int:
    try:
        i = int(d.get("parede"))
    except (TypeError, ValueError):
        raise RegraNegocio("Informe a parede")
    if not 0 <= i < len(c):
        raise RegraNegocio("Parede inexistente")
    return i


def _canto_indice(c: list, d: dict) -> int:
    try:
        k = int(d.get("vertice"))
    except (TypeError, ValueError):
        raise RegraNegocio("Informe o canto")
    if not 0 <= k < len(c):
        raise RegraNegocio("Canto inexistente")
    return k


def normal_parede(c: list, i: int) -> tuple[float, float]:
    """Normal da parede i apontando para fora do ambiente."""
    n = len(c)
    a, b = c[i], c[(i + 1) % n]
    ln = math.dist(a, b) or 1
    area = sum(c[k][0] * c[(k + 1) % n][1] - c[(k + 1) % n][0] * c[k][1] for k in range(n))
    s = 1 if area > 0 else -1
    return s * (b[1] - a[1]) / ln, -s * (b[0] - a[0]) / ln


def _parede_mover(db: Session, r, d: dict):
    """Desloca a parede na perpendicular (positivo = para fora do ambiente); as paredes vizinhas esticam."""
    amb = _ambiente_livre(db, r, d)
    props = json.loads(amb.propriedades)
    c = [list(v) for v in props["contorno_mm"]]
    i = _parede_indice(c, d)
    desloc = _vetor([d.get("deslocamento_mm", 0)], 1, "Deslocamento", DIMENSAO_MAX_MM)[0]
    nx, ny = normal_parede(c, i)
    novo = [list(v) for v in c]
    for k in (i, (i + 1) % len(c)):
        novo[k] = [round(c[k][0] + nx * desloc, 3), round(c[k][1] + ny * desloc, 3)]
    inv = _nova_geometria(db, r, amb, novo, props.get("paredes"), _reprojetar(db, r, amb, c, novo, lambda j: j))
    return {"chave": amb.chave}, inv


def _parede_vertice(db: Session, r, d: dict):
    """Leva um canto do ambiente para outro ponto (as duas paredes que se encontram nele mudam)."""
    amb = _ambiente_livre(db, r, d)
    props = json.loads(amb.propriedades)
    c = [list(v) for v in props["contorno_mm"]]
    k = _canto_indice(c, d)
    novo = [list(v) for v in c]
    novo[k] = [round(x, 3) for x in _vetor(d.get("posicao_mm"), 2, "Posição do canto")]
    # cada abertura guarda a distância até a ponta da parede que ficou parada (exato e reversível, mesmo se a
    # parede mudar de direção): na parede que termina no canto nada muda; na que começa nele, conta-se do fim
    comp_v, comp_n = _comprimentos(c), _comprimentos(novo)
    pos = {}
    for a in _aberturas(db, r, amb):
        p = json.loads(a.propriedades)
        if int(p["parede"]) == k:
            pos[a.chave] = {"parede": k, "distancia_mm": comp_n[k] - (comp_v[k] - float(p["distancia_mm"]))}
    inv = _nova_geometria(db, r, amb, novo, props.get("paredes"), pos)
    return {"chave": amb.chave}, inv


def _parede_dividir(db: Session, r, d: dict):
    """Cria um canto no meio da parede (para fazer recortes, L, nichos)."""
    amb = _ambiente_livre(db, r, d)
    props = json.loads(amb.propriedades)
    c = [list(v) for v in props["contorno_mm"]]
    i = _parede_indice(c, d)
    n, ln = len(c), math.dist(c[i], c[(i + 1) % len(c)])
    dist = float(d.get("distancia_mm", ln / 2))
    if not 1 <= dist <= ln - 1:
        raise RegraNegocio(f"Divida a parede entre 1 e {ln - 1:,.0f} mm do início".replace(",", "."))
    a, b = c[i], c[(i + 1) % n]
    ponto = [round(a[0] + (b[0] - a[0]) * dist / ln, 3), round(a[1] + (b[1] - a[1]) * dist / ln, 3)]
    novo = c[:i + 1] + [ponto] + c[i + 1:]
    paredes = _paredes(props, n)
    paredes.insert(i + 1, dict(paredes[i]))
    pos = {}
    for x in _aberturas(db, r, amb):
        p = json.loads(x.propriedades)
        j, dj = int(p["parede"]), float(p["distancia_mm"])
        if j == i and dj < dist < dj + (x.lx or 0):
            raise RegraNegocio(f"A divisão cortaria {x.nome}: escolha outro ponto")
        if j == i and dj >= dist:
            pos[x.chave] = {"parede": i + 1, "distancia_mm": dj - dist}
        elif j > i:
            pos[x.chave] = {"parede": j + 1, "distancia_mm": dj}
    inv = _nova_geometria(db, r, amb, novo, paredes if any(paredes) else None, pos)
    return {"chave": amb.chave, "vertice": i + 1}, inv


def _parede_unir(db: Session, r, d: dict):
    """Tira um canto: as duas paredes que se encontravam nele viram uma só."""
    amb = _ambiente_livre(db, r, d)
    props = json.loads(amb.propriedades)
    c = [list(v) for v in props["contorno_mm"]]
    n = len(c)
    k = _canto_indice(c, d)
    if n <= 3:
        raise RegraNegocio("O ambiente precisa de pelo menos 3 paredes")
    novo = c[:k] + c[k + 1:]

    def idx(j):  # índice novo do canto j (j != k)
        return (j if j < k else j - 1) % (n - 1)

    def mapa(j):  # parede velha -> parede nova (a parede que começava no canto tirado passa a ser a anterior)
        return idx((k - 1) % n) if j == k else idx(j)
    paredes = _paredes(props, n)
    del paredes[k]
    inv = _nova_geometria(db, r, amb, novo, paredes if any(paredes) else None, _reprojetar(db, r, amb, c, novo, mapa))
    return {"chave": amb.chave}, inv


def _parede_ajustar(db: Session, r, d: dict):
    """Altura, espessura ou cor de uma parede (valor nulo volta ao padrão do ambiente)."""
    amb = _ambiente_livre(db, r, d)
    props = json.loads(amb.propriedades)
    c = props["contorno_mm"]
    i = _parede_indice(c, d)
    paredes = _paredes(props, len(c))
    for k in ("altura_mm", "espessura_mm", "cor"):
        if k in d:
            if d[k] is None:
                paredes[i].pop(k, None)
            else:
                paredes[i][k] = d[k]
    inv = _nova_geometria(db, r, amb, c, paredes if any(paredes) else None, {})
    return {"chave": amb.chave}, inv


def _geometria(db: Session, r, d: dict):
    """Volta contorno, paredes e aberturas exatamente a uma foto (usado pelo desfazer)."""
    amb = _ambiente_livre(db, r, d)
    inv = _nova_geometria(db, r, amb, d.get("contorno_mm"), d.get("paredes"), d.get("aberturas") or {})
    return {"chave": amb.chave}, inv


# ---- juntas, encaixes, variantes, luzes e colisão (etapa 3 do aditivo) ----------------------------------------------

def _props(n: NoCena) -> dict:
    return json.loads(n.propriedades or "{}")


def _def(n: NoCena) -> dict:
    dims = [n.lx, n.ly, n.lz] if n.lx is not None else None
    if (n.modelo or "").startswith("catalogo:"):
        return definicao_catalogo(n, dims)
    return M.definicao(n.tipo, n.modelo, dims, _props(n))


def definicao_catalogo(n: NoCena, dims) -> dict:
    """Modelo do catálogo (versão exata): o genérico de base dá o comportamento; arquivo importado é estático
    (ou configurável, com peças separadas) até ser preparado — nunca promete abrir porta (T26)."""
    from sqlalchemy.orm import object_session
    from app.modules.studio import catalogo
    v = catalogo.resolver(object_session(n), n.modelo)
    if v is None:
        d = M.definicao(n.tipo, None, dims, _props(n))
        return {**d, "modelo_base": None}
    if v.modelo_base.startswith("generico:"):
        d = M.definicao(n.tipo, v.modelo_base, dims or [v.lx, v.ly, v.lz], _props(n))
    else:
        d = {"categoria": "produto", "juntas": {}, "sockets": {}, "luzes": {}, "variantes": {},
             "comportamentos": ["CONFIGURAVEL"] if v.nivel == "CONFIGURAVEL" else ["ESTATICO"]}
    d["politica"] = v.politica
    return {**d, "modelo_base": v.modelo_base, "versao_id": v.id, "versao": v.versao, "nivel": v.nivel, "status_catalogo": v.status}


def _versao_catalogo_publicada(db: Session, modelo: str):
    from app.modules.studio import catalogo
    v = catalogo.resolver(db, modelo)
    if v is None or v.status != "PUBLICADA":
        raise RegraNegocio("Use uma versão publicada do catálogo")
    return v


def _comps(n: NoCena) -> dict:
    return json.loads(n.componentes or "{}")


def valor_junta(n: NoCena, junta: str) -> float:
    return float((_comps(n).get(junta) or {}).get("junta") or 0)


def _junta(db: Session, r, d: dict):
    """Valor de uma articulação (graus na dobradiça, mm ou % na corrediça), dentro dos limites do modelo e das
    regras de intertravamento. A pose é recalculada a partir do repouso; nada se acumula."""
    n = _no(db, r, d.get("chave"))
    if n.tipo not in ("OBJETO", "ABERTURA"):
        raise RegraNegocio("Escolha um objeto ou uma abertura")
    _livre(n)
    defn = _def(n)
    nome = str(d.get("junta") or "")
    j = defn["juntas"].get(nome)
    if j is None:
        raise RegraNegocio(f"{n.nome} não tem a articulação '{nome}'")
    try:
        valor = float(d.get("valor"))
    except (TypeError, ValueError):
        raise RegraNegocio("Valor da articulação inválido")
    rot = j.get("rotulo") or nome
    if not math.isfinite(valor) or not j["min"] - 1e-6 <= valor <= j["max"] + 1e-6:
        raise RegraNegocio(f"{rot}: de {j['min']:g} a {j['max']:g} {j['unidade']}")
    if j.get("passo") and abs(valor / j["passo"] - round(valor / j["passo"])) > 1e-6:
        raise RegraNegocio(f"{rot}: só nas posições de {j['passo']:g} em {j['passo']:g} {j['unidade']}")
    if valor > 0:
        for outra, minimo in (j.get("requer") or {}).items():
            if valor_junta(n, outra) < minimo:
                raise RegraNegocio(f"Abra {outra} a pelo menos {minimo:g}° antes de mexer em {rot}")
    for outra, jo in defn["juntas"].items():
        minimo = (jo.get("requer") or {}).get(nome)
        if minimo is not None and valor < minimo and valor_junta(n, outra) > 0:
            raise RegraNegocio(f"Feche {jo.get('rotulo') or outra} antes: ela bate em {rot}")
    antes = valor_junta(n, nome)
    comps = _comps(n)
    atual = dict(comps.get(nome) or {})
    if abs(valor - j.get("padrao", 0)) < 1e-9:
        atual.pop("junta", None)
    else:
        atual["junta"] = valor
    if atual:
        comps[nome] = atual
    else:
        comps.pop(nome, None)
    n.componentes = json.dumps(comps, ensure_ascii=False)
    return {"chave": n.chave, "junta": nome, "valor": valor}, {"tipo": "junta.definir", "dados": {"chave": n.chave, "junta": nome, "valor": antes}}


def _checar_socket(pai: NoCena, socket: str, filho: NoCena, pos: list[float], q: list[float]) -> list[float]:
    """Confere se o filho cabe no encaixe do pai; devolve a posição com a altura da superfície."""
    sk = _def(pai)["sockets"].get(socket)
    if sk is None:
        disp = ", ".join(_def(pai)["sockets"]) or "nenhum"
        raise RegraNegocio(f"{pai.nome} não tem o encaixe '{socket}' (disponíveis: {disp})")
    fd = _def(filho)
    if not M.categorias_do_filho(fd) & set(sk["aceita"]):
        raise RegraNegocio(f"{filho.nome} não vai em '{socket}' de {pai.nome}: aceita {', '.join(sk['aceita'])}")
    if sk.get("alcance_necessario_mm") and fd.get("alcance_mm", 0) < sk["alcance_necessario_mm"]:
        raise RegraNegocio(f"{filho.nome} não alcança: precisa de {sk['alcance_necessario_mm']:g} mm, tem {fd.get('alcance_mm', 0):g} mm")
    w, dd, h = filho.lx or 0, filho.ly or 0, filho.lz or 0
    if sk["tipo"] == "SOLO":
        base = fd.get("base_mm", min(w, dd))
        if base > sk.get("diametro_util", 0) + 0.5:
            raise RegraNegocio(f"{filho.nome} (base {base:g} mm) não cabe em {pai.nome} (boca útil {sk.get('diametro_util', 0):g} mm)")
        pos = [max(sk["x"][0], min(sk["x"][1], pos[0])), max(sk["y"][0], min(sk["y"][1], pos[1])), sk["z"]]
    else:
        ang = 2 * math.atan2(q[2], q[3])  # giro em torno de Z (o que vale para a pegada)
        ex = abs(math.cos(ang)) * w / 2 + abs(math.sin(ang)) * dd / 2
        ey = abs(math.sin(ang)) * w / 2 + abs(math.cos(ang)) * dd / 2
        if sk["tipo"] != "MONTAGEM" and (pos[0] - ex < sk["x"][0] - 0.5 or pos[0] + ex > sk["x"][1] + 0.5
                                         or pos[1] - ey < sk["y"][0] - 0.5 or pos[1] + ey > sk["y"][1] + 0.5):
            raise RegraNegocio(f"{filho.nome} sai da superfície de '{socket}' de {pai.nome}")
        if sk["tipo"] == "MONTAGEM":
            pos = [(sk["x"][0] + sk["x"][1]) / 2, (sk["y"][0] + sk["y"][1]) / 2, sk["z"]]
        pos = [pos[0], pos[1], sk["z"]]
    if h > sk["altura_livre"] + 0.5:
        raise RegraNegocio(f"{filho.nome} ({h:g} mm) é mais alto que o espaço livre de '{socket}' ({sk['altura_livre']:g} mm)")
    return pos


def _encaixar_em(db: Session, r, n: NoCena, pai: NoCena, socket: str, pose: dict) -> None:
    if pai.tipo != "OBJETO":
        raise RegraNegocio("Só se encaixa dentro de um objeto")
    if pai.chave in {x.chave for x in _subarvore(db, r, n)}:
        raise RegraNegocio("Um objeto não pode ficar dentro de si mesmo")
    q = _quaternio(pose.get("rotacao_q") or [0, 0, 0, 1])
    pos = _checar_socket(pai, socket, n, _vetor(pose.get("posicao_mm") or [0, 0, 0], 3, "Posição"), q)
    sk = _def(pai)["sockets"][socket]
    n.pai_chave = pai.chave
    n.px, n.py, n.pz = pos
    n.qx, n.qy, n.qz, n.qw = q
    props = _props(n)
    props["encaixe"] = {"socket": socket, "componente": sk["componente"]}
    n.propriedades = json.dumps(props, ensure_ascii=False)


def _encaixar(db: Session, r, d: dict):
    """Põe o objeto num encaixe de outro (prateleira, porta, gaveta, vaso, borda) ou solta no ambiente/grupo."""
    n = _no(db, r, d.get("chave"))
    if n.tipo != "OBJETO":
        raise RegraNegocio("Só objetos se encaixam")
    _livre(n)
    antes = {"chave": n.chave, **_estado_lugar(n)}
    pai = _no(db, r, d.get("pai"))
    avisos = []
    if d.get("socket"):
        _encaixar_em(db, r, n, pai, str(d["socket"]), d)
    else:
        if d.get("encaixe"):  # desfazer: volta exatamente ao encaixe anterior
            _encaixar_em(db, r, n, pai, d["encaixe"]["socket"], d)
        else:
            if pai.tipo not in ("AMBIENTE", "GRUPO", "PAVIMENTO"):
                raise RegraNegocio("Solte o objeto num ambiente ou grupo")
            if pai.chave in {x.chave for x in _subarvore(db, r, n)}:
                raise RegraNegocio("Um objeto não pode ficar dentro de si mesmo")
            _por_no_lugar(db, r, n, {"pai": pai.chave, "posicao_mm": d.get("posicao_mm") or [0, 0, 0],
                                     "rotacao_q": d.get("rotacao_q") or [0, 0, 0, 1], "encaixe": None})
            db.flush()
            avisos = verificar_colisao(db, r, n)
    n.ordem = _proxima_ordem(db, r, n.pai_chave)
    inv = {"chave": n.chave, "pai": antes["pai"], "posicao_mm": antes["posicao_mm"], "rotacao_q": antes["rotacao_q"]}
    if antes["encaixe"]:
        inv["encaixe"] = antes["encaixe"]
    return {"chave": n.chave, **({"avisos": avisos} if avisos else {})}, {"tipo": "no.encaixar", "dados": inv}


def _conferir_conteudo(db: Session, r, n: NoCena) -> list[str]:
    """Depois de mudar medidas/modelo: o que está encaixado continua cabendo? (lista de problemas)"""
    out = []
    for x in _vivos(db, r):
        enc = _props(x).get("encaixe")
        if x.pai_chave == n.chave and enc:
            try:
                _checar_socket(n, enc["socket"], x, [x.px, x.py, x.pz], [x.qx, x.qy, x.qz, x.qw])
            except RegraNegocio as e:
                out.append(str(e))
    enc = _props(n).get("encaixe")
    if enc and n.pai_chave:
        try:
            _checar_socket(_no(db, r, n.pai_chave), enc["socket"], n, [n.px, n.py, n.pz], [n.qx, n.qy, n.qz, n.qw])
        except RegraNegocio as e:
            out.append(str(e))
    return out


def _variante(db: Session, r, d: dict):
    n = _no(db, r, d.get("chave"))
    _livre(n)
    defn = _def(n)
    opcao, valor = str(d.get("opcao") or ""), d.get("valor")
    if opcao not in defn["variantes"]:
        raise RegraNegocio(f"{n.nome} não tem a opção '{opcao}'")
    if valor not in defn["variantes"][opcao]:
        raise RegraNegocio(f"{opcao}: escolha entre {', '.join(map(str, defn['variantes'][opcao]))}")
    props = _props(n)
    var = dict(props.get("variantes") or {})
    antes = var.get(opcao)
    var[opcao] = valor
    novo = {**defn.get("variantes_atuais", {}), **var}
    for campo, regra in (defn.get("compatibilidade") or {}).items():
        permitidos = regra["permitidos"].get(novo.get(regra["por"]), [])
        if novo.get(campo) not in permitidos:
            raise RegraNegocio(f"{campo} '{novo.get(campo)}' não existe para {regra['por']} '{novo.get(regra['por'])}': "
                               f"escolha {', '.join(permitidos)}")
    props["variantes"] = var
    n.propriedades = json.dumps(props, ensure_ascii=False)
    dims = M.DIMENSOES_POR_VARIANTE.get(M.chave_modelo(n.modelo) or "", {}).get(opcao, {}).get(valor)
    if dims:
        n.lx, n.ly, n.lz = dims
    db.flush()
    conflitos = _conferir_conteudo(db, r, n)
    if conflitos:
        raise RegraNegocio("Não dá para trocar: " + "; ".join(conflitos))
    return {"chave": n.chave}, {"tipo": "no.variante", "dados": {"chave": n.chave, "opcao": opcao, "valor": antes, "_tirar": antes is None}}


def _variante_cmd(db: Session, r, d: dict):
    if d.get("_tirar"):  # desfazer de uma variante que antes era a padrão
        n = _no(db, r, d.get("chave"))
        props = _props(n)
        var = dict(props.get("variantes") or {})
        antes = var.pop(str(d.get("opcao")), None)
        props["variantes"] = var
        n.propriedades = json.dumps(props, ensure_ascii=False)
        k = M.chave_modelo(n.modelo) or ""
        padrao = M.VARIANTE_PADRAO.get(k, {}).get(str(d.get("opcao")))
        dims = M.DIMENSOES_POR_VARIANTE.get(k, {}).get(str(d.get("opcao")), {}).get(padrao)
        if dims:
            n.lx, n.ly, n.lz = dims
        return {"chave": n.chave}, {"tipo": "no.variante", "dados": {"chave": n.chave, "opcao": d.get("opcao"), "valor": antes}}
    return _variante(db, r, d)


def _substituir_modelo(db: Session, r, d: dict):
    """Troca o modelo da instância (outro vaso, outra espécie) mantendo materiais e conteúdo, se couber."""
    n = _no(db, r, d.get("chave"))
    if n.tipo != "OBJETO":
        raise RegraNegocio("Só objetos trocam de modelo")
    _livre(n)
    modelo = str(d.get("modelo") or "")[:60]
    if modelo.startswith("catalogo:") and modelo != n.modelo:
        _versao_catalogo_publicada(db, modelo)  # migração explícita para outra versão (T32)
    elif not (M.chave_modelo(modelo) or modelo.startswith("produto:") or modelo.startswith("catalogo:")):
        raise RegraNegocio("Modelo desconhecido")
    antes = {"chave": n.chave, "modelo": n.modelo, "dimensoes_mm": [n.lx, n.ly, n.lz] if n.lx is not None else None,
             "variantes": _props(n).get("variantes")}
    n.modelo = modelo
    if d.get("dimensoes_mm") is not None:
        n.lx, n.ly, n.lz = _dimensoes(d["dimensoes_mm"])
    elif M.chave_modelo(modelo):
        n.lx, n.ly, n.lz = M.MODELOS[M.chave_modelo(modelo)][1]
    elif modelo.startswith("catalogo:"):
        v = _versao_catalogo_publicada(db, modelo) if modelo != antes["modelo"] else None
        if v is not None:
            n.lx, n.ly, n.lz = v.lx, v.ly, v.lz
    props = _props(n)
    if "variantes" in d:
        if d["variantes"]:
            props["variantes"] = d["variantes"]
        else:
            props.pop("variantes", None)
    n.propriedades = json.dumps(props, ensure_ascii=False)
    db.flush()
    conflitos = _conferir_conteudo(db, r, n)
    if conflitos:
        raise RegraNegocio("Conflito ao trocar o modelo: " + "; ".join(conflitos))
    return {"chave": n.chave}, {"tipo": "no.substituir_modelo", "dados": antes}


def _luz(db: Session, r, d: dict):
    n = _no(db, r, d.get("chave"))
    _livre(n)
    if not _def(n)["luzes"]:
        raise RegraNegocio(f"{n.nome} não tem luz")
    novo = d.get("luz")
    if not isinstance(novo, dict) or not novo:
        raise RegraNegocio("Informe o que muda na luz")
    regras = {"temperatura_k": (1000, 12000), "fluxo_lm": (0, 100_000), "dimmer": (0, 100), "angulo_feixe": (1, 179)}
    props = _props(n)
    luz = dict(props.get("luz") or {})
    antes = dict(luz)
    for k, v in novo.items():
        if k in regras:
            try:
                v = float(v)
            except (TypeError, ValueError):
                raise RegraNegocio(f"{k}: número")
            if not regras[k][0] <= v <= regras[k][1]:
                raise RegraNegocio(f"{k}: de {regras[k][0]:g} a {regras[k][1]:g}")
            luz[k] = v
        elif k in ("ligada", "sombra"):
            luz[k] = bool(v)
        elif k == "circuito":
            luz[k] = str(v or "").strip()[:40] or None
        elif k == "modo":  # luz interna: PORTAS (segue as portas), LIGADA, DESLIGADA
            if v not in ("PORTAS", "LIGADA", "DESLIGADA"):
                raise RegraNegocio("Modo da luz: PORTAS, LIGADA ou DESLIGADA")
            luz[k] = v
        else:
            raise RegraNegocio(f"Campo de luz desconhecido: {k}")
    props["luz"] = luz
    n.propriedades = json.dumps(props, ensure_ascii=False)
    return {"chave": n.chave}, {"tipo": "luz.repor", "dados": {"chave": n.chave, "luz": antes}}


def _luz_repor(db: Session, r, d: dict):
    n = _no(db, r, d.get("chave"))
    props = _props(n)
    antes = props.get("luz") or {}
    props["luz"] = d.get("luz") or {}
    n.propriedades = json.dumps(props, ensure_ascii=False)
    return {"chave": n.chave}, {"tipo": "luz.repor", "dados": {"chave": n.chave, "luz": antes}}


def _imovel(db: Session, r) -> NoCena:
    return next(n for n in _vivos(db, r) if n.tipo == "IMOVEL")


def _circuito(db: Session, r, d: dict):
    """Interruptor virtual: liga/desliga todas as luzes do circuito (as outras continuam como estão)."""
    im = _imovel(db, r)
    nome = str(d.get("circuito") or "").strip()[:40]
    if not nome:
        raise RegraNegocio("Informe o circuito")
    props = _props(im)
    circ = dict(props.get("circuitos") or {})
    antes = circ.get(nome, True)
    circ[nome] = bool(d.get("ligado"))
    props["circuitos"] = circ
    im.propriedades = json.dumps(props, ensure_ascii=False)
    return {"circuito": nome}, {"tipo": "circuito.definir", "dados": {"circuito": nome, "ligado": antes}}


PRESETS_ILUMINACAO = {"DIA": {"sol": 1.5, "ceu": 0.95, "exposicao": 1.0}, "NOITE": {"sol": 0.0, "ceu": 0.06, "exposicao": 1.0},
                      "ACONCHEGO": {"sol": 0.0, "ceu": 0.22, "exposicao": 1.35}, "PERSONALIZADO": {}}


def _iluminacao(db: Session, r, d: dict):
    """Cena de luz (Dia, Noite, Aconchego, Personalizada) e orientação do norte; vale para a versão inteira."""
    im = _imovel(db, r)
    props = _props(im)
    antes = props.get("iluminacao")
    preset = d.get("preset", "PERSONALIZADO")
    if preset not in PRESETS_ILUMINACAO:
        raise RegraNegocio("Cena de luz: DIA, NOITE, ACONCHEGO ou PERSONALIZADO")
    il = {"preset": preset, **PRESETS_ILUMINACAO[preset]}
    for k, (a, b) in {"sol": (0, 5), "ceu": (0, 3), "exposicao": (0.1, 4), "norte_graus": (0, 360)}.items():
        if d.get(k) is not None:
            v = float(d[k])
            if not a <= v <= b:
                raise RegraNegocio(f"{k}: de {a} a {b}")
            il[k] = v
    props["iluminacao"] = il
    im.propriedades = json.dumps(props, ensure_ascii=False)
    inv = {"tipo": "cena.iluminacao", "dados": antes} if antes else {"tipo": "cena.iluminacao", "dados": {"preset": "DIA"}}
    return {"iluminacao": il}, inv


# colisão (servidor): caixas orientadas (OBB) dos objetos no sistema do ambiente; contato não é colisão (1 mm)

def _qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return [aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz]


def _qrot(q, v):
    x, y, z, w = q
    vx, vy, vz = v
    tx, ty, tz = 2 * (y * vz - z * vy), 2 * (z * vx - x * vz), 2 * (x * vy - y * vx)
    return [vx + w * tx + y * tz - z * ty, vy + w * ty + z * tx - x * tz, vz + w * tz + x * ty - y * tx]


def _no_ambiente(n: NoCena, mapa: dict) -> tuple[NoCena | None, list, list]:
    """Pose do nó no sistema do seu ambiente (ou None se não estiver num ambiente)."""
    pos, q, x = [n.px, n.py, n.pz], [n.qx, n.qy, n.qz, n.qw], mapa.get(n.pai_chave)
    while x is not None and x.tipo != "AMBIENTE":
        pos = [a + b for a, b in zip(_qrot([x.qx, x.qy, x.qz, x.qw], pos), [x.px, x.py, x.pz])]
        q = _qmul([x.qx, x.qy, x.qz, x.qw], q)
        x = mapa.get(x.pai_chave)
    return x, pos, q


def _obb(pos, q, dims, folga=1.0):
    w, d, h = dims
    c = [a + b for a, b in zip(pos, _qrot(q, [0, 0, h / 2]))]
    return c, [_qrot(q, e) for e in ([1, 0, 0], [0, 1, 0], [0, 0, 1])], [max(0.0, w / 2 - folga), max(0.0, d / 2 - folga), max(0.0, h / 2 - folga)]


def _sat(a, b) -> bool:
    """Teste dos eixos separadores (15 eixos) entre duas caixas orientadas."""
    (ca, ea, ha), (cb, eb, hb) = a, b
    t = [cb[i] - ca[i] for i in range(3)]
    dot = lambda u, v: u[0] * v[0] + u[1] * v[1] + u[2] * v[2]  # noqa: E731
    cross = lambda u, v: [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]  # noqa: E731
    eixos = ea + eb + [cross(u, v) for u in ea for v in eb]
    for L in eixos:
        if dot(L, L) < 1e-12:
            continue
        ra = sum(ha[i] * abs(dot(ea[i], L)) for i in range(3))
        rb = sum(hb[i] * abs(dot(eb[i], L)) for i in range(3))
        if abs(dot(t, L)) > ra + rb:
            return False
    return True


def _dentro(pt, poly) -> bool:
    x, y, dentro, n = pt[0], pt[1], False, len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            dentro = not dentro
    return dentro


def verificar_colisao(db: Session, r, n: NoCena) -> list[str]:
    """Modo do objeto: ESTRITO (impede), AVISO (padrão: avisa) ou LIVRE. Encaixados ficam de fora (o encaixe valida)."""
    if n.tipo != "OBJETO" or n.lx is None or _props(n).get("encaixe"):
        return []
    modo = _props(n).get("colisao", "AVISO")
    if modo == "LIVRE":
        return []
    vivos = _vivos(db, r)
    mapa = {x.chave: x for x in vivos}
    amb, pos, q = _no_ambiente(n, mapa)
    if amb is None:
        return []
    meu = _obb(pos, q, [n.lx, n.ly, n.lz])
    sub = {x.chave for x in _subarvore(db, r, n)}
    acima, x = set(), mapa.get(n.pai_chave)
    while x is not None:
        acima.add(x.chave)
        x = mapa.get(x.pai_chave)
    avisos = []
    for o in vivos:
        if o.tipo != "OBJETO" or o.chave in sub or o.chave in acima or o.lx is None or not o.visivel or _props(o).get("encaixe"):
            continue
        a2, p2, q2 = _no_ambiente(o, mapa)
        if a2 is None or a2.chave != amb.chave:
            continue
        mo = _props(o).get("colisao", "AVISO")
        if mo == "LIVRE" or not _sat(meu, _obb(p2, q2, [o.lx, o.ly, o.lz])):
            continue
        if "ESTRITO" in (modo, mo):
            raise RegraNegocio(f"{n.nome} bate em {o.nome} (colisão em modo estrito)")
        avisos.append(f"{n.nome} encosta em {o.nome}")
    contorno = _props(amb).get("contorno_mm") or []
    if contorno:
        c, e, h = meu
        cantos = [[c[i] + sx * h[0] * e[0][i] + sy * h[1] * e[1][i] - h[2] * e[2][i] for i in range(3)]
                  for sx in (-1, 1) for sy in (-1, 1)]
        if not all(_dentro(k, contorno) for k in cantos):
            if modo == "ESTRITO":
                raise RegraNegocio(f"{n.nome} invade a parede de {amb.nome} (modo estrito)")
            avisos.append(f"{n.nome} invade a parede de {amb.nome}")
    return avisos


def _colisao_modo(db: Session, r, d: dict):
    n = _no(db, r, d.get("chave"))
    _livre(n)
    modo = d.get("modo")
    if modo not in ("ESTRITO", "AVISO", "LIVRE"):
        raise RegraNegocio("Colisão: ESTRITO, AVISO ou LIVRE")
    props = _props(n)
    antes = props.get("colisao", "AVISO")
    props["colisao"] = modo
    n.propriedades = json.dumps(props, ensure_ascii=False)
    db.flush()
    try:  # mudar o modo nunca é bloqueado: se já está batendo, só avisa (resolver é decisão do projetista)
        avisos = verificar_colisao(db, r, n)
    except RegraNegocio as e:
        avisos = [str(e)]
    return {"chave": n.chave, **({"avisos": avisos} if avisos else {})}, {"tipo": "no.colisao", "dados": {"chave": n.chave, "modo": antes}}


COMANDOS = {
    "no.criar": _criar,
    "no.transformar": _transformar,
    "no.dimensionar": _dimensionar,
    "no.propriedades": _propriedades,
    "no.renomear": _simples("nome", _nome, "no.renomear"),
    "no.visibilidade": _simples("visivel", bool, "no.visibilidade"),
    "no.bloquear": _simples("bloqueado", bool, "no.bloquear"),
    "no.reparentar": _reparentar,
    "no.remover": _remover,
    "no.remover_lista": _remover_lista,
    "no.restaurar": _restaurar,
    "no.duplicar": _duplicar,
    "no.material": _material,
    "componente.ajustar": _componente_cmd,
    "parede.mover": _parede_mover,
    "parede.vertice": _parede_vertice,
    "parede.dividir": _parede_dividir,
    "parede.unir": _parede_unir,
    "parede.ajustar": _parede_ajustar,
    "ambiente.geometria": _geometria,
    "junta.definir": _junta,
    "no.encaixar": _encaixar,
    "no.variante": _variante_cmd,
    "no.substituir_modelo": _substituir_modelo,
    "no.colisao": _colisao_modo,
    "luz.ajustar": _luz,
    "luz.repor": _luz_repor,
    "circuito.definir": _circuito,
    "cena.iluminacao": _iluminacao,
}


# ---- revisão inteira ----------------------------------------------------------------------------------------------

def no_out(n: NoCena) -> dict:
    return {"chave": n.chave, "pai": n.pai_chave, "tipo": n.tipo, "nome": n.nome, "ordem": n.ordem,
            "posicao_mm": [n.px, n.py, n.pz], "rotacao_q": [n.qx, n.qy, n.qz, n.qw],
            "dimensoes_mm": [n.lx, n.ly, n.lz] if n.lx is not None else None, "modelo": n.modelo, "produto_id": n.produto_id,
            "propriedades": json.loads(n.propriedades or "{}"), "materiais": json.loads(n.materiais or "{}"),
            "componentes": json.loads(n.componentes or "{}"), "visivel": n.visivel, "bloqueado": n.bloqueado,
            "definicao": _def(n) if n.tipo in ("OBJETO", "ABERTURA") else None}


def cena(db: Session, r: RevisaoStudio) -> list[dict]:
    return [no_out(n) for n in _vivos(db, r)]


def canonico(db: Session, r: RevisaoStudio) -> list[dict]:
    """Conteúdo da revisão sem ids nem datas, com números arredondados (0,01 mm; 1e-6 no giro)."""
    out = []
    for n in sorted(_vivos(db, r), key=lambda x: x.chave):
        d = no_out(n)
        d.pop("definicao", None)  # derivada do modelo: não faz parte do conteúdo
        d["posicao_mm"] = [round(v, 2) for v in d["posicao_mm"]]
        d["rotacao_q"] = [round(v, 6) for v in d["rotacao_q"]]
        out.append(d)
    return out


def iniciar(db: Session, r: RevisaoStudio) -> None:
    """Revisão nova: imóvel e pavimento térreo."""
    imovel = NoCena(revisao_id=r.id, chave=uuid.uuid4().hex, tipo="IMOVEL", nome="Imóvel")
    db.add(imovel)
    db.add(NoCena(revisao_id=r.id, chave=uuid.uuid4().hex, pai_chave=imovel.chave, tipo="PAVIMENTO", nome="Térreo",
                  propriedades=json.dumps({"cota_mm": 0})))
    db.flush()


def copiar(db: Session, de: RevisaoStudio, para: RevisaoStudio) -> None:
    for n in _vivos(db, de):
        db.add(NoCena(revisao_id=para.id, chave=n.chave, pai_chave=n.pai_chave, tipo=n.tipo, nome=n.nome, ordem=n.ordem,
                      px=n.px, py=n.py, pz=n.pz, qx=n.qx, qy=n.qy, qz=n.qz, qw=n.qw, lx=n.lx, ly=n.ly, lz=n.lz,
                      modelo=n.modelo, produto_id=n.produto_id, propriedades=n.propriedades, materiais=n.materiais,
                      componentes=n.componentes, visivel=n.visivel, bloqueado=n.bloqueado))
    db.flush()


def comparar(db: Session, de: RevisaoStudio, para: RevisaoStudio) -> list[dict]:
    a = {n["chave"]: n for n in canonico(db, de)}
    b = {n["chave"]: n for n in canonico(db, para)}
    out = []
    for k in sorted(set(a) | set(b), key=lambda k: (b.get(k) or a.get(k))["nome"]):
        x, y = a.get(k), b.get(k)
        nome, tipo = (y or x)["nome"], (y or x)["tipo"]
        if x is None or y is None:
            out.append({"chave": k, "nome": nome, "tipo": tipo, "situacao": "INCLUIDO" if x is None else "REMOVIDO", "mudancas": []})
            continue
        m = []
        dist = math.dist(x["posicao_mm"], y["posicao_mm"])
        if dist >= 0.5:
            m.append({"campo": "Posição", "detalhe": f"movido {dist:.1f} mm".replace(".", ",")})
        if any(abs(p - q) > 1e-5 for p, q in zip(x["rotacao_q"], y["rotacao_q"])):
            m.append({"campo": "Giro", "detalhe": "girado"})
        for campo, rot in (("nome", "Nome"), ("pai", "Lugar na árvore"), ("dimensoes_mm", "Dimensões"),
                           ("materiais", "Materiais"), ("componentes", "Componentes"), ("propriedades", "Propriedades"),
                           ("visivel", "Visibilidade"), ("bloqueado", "Trava")):
            if x[campo] != y[campo]:
                m.append({"campo": rot, "antes": x[campo] if campo in ("nome", "dimensoes_mm", "visivel") else None,
                          "depois": y[campo] if campo in ("nome", "dimensoes_mm", "visivel") else None})
        if m:
            out.append({"chave": k, "nome": nome, "tipo": tipo, "situacao": "ALTERADO", "mudancas": m})
    return out


def importar_ambiente(db: Session, r: RevisaoStudio, ambiente, pai_chave: str) -> str:
    """Converte um ambiente do editor de Ambientes 3D (metros) em nós da cena (mm): contorno, pé-direito, aberturas,
    materiais e móveis. É uma cópia: o ambiente original continua como está."""
    from app.modules.ambientes3d.service import ItemAmbiente, Produto3D
    planta = json.loads(ambiente.planta)
    mm = lambda v: round(float(v) * 1000, 2)  # noqa: E731
    props = {"contorno_mm": [[mm(x), mm(y)] for x, y in planta["vertices"]], "pe_direito_mm": mm(planta.get("pe_direito", 2.7)),
             "materiais_arquitetura": json.loads(ambiente.materiais), "origem_ambiente_3d": ambiente.id}
    chave, _ = _criar(db, r, {"tipo": "AMBIENTE", "pai": pai_chave, "nome": ambiente.nome, "propriedades": props})
    for o in planta.get("aberturas", []):
        t = o.get("tipo") if o.get("tipo") in TIPOS_ABERTURA else "PASSAGEM"
        _criar(db, r, {"tipo": "ABERTURA", "pai": chave["chave"], "nome": f"{t.capitalize()} {o.get('id', '')}".strip()[:120],
                       "dimensoes_mm": [mm(o["largura"]), ESPESSURA_PADRAO_MM, mm(o["altura"])],
                       "propriedades": {"tipo_abertura": t, "parede": int(o["parede"]), "distancia_mm": mm(o["inicio"]),
                                        "peitoril_mm": mm(o.get("peitoril", 0))}})
    for it in db.scalars(select(ItemAmbiente).where(ItemAmbiente.ambiente_id == ambiente.id)):
        f = db.scalar(select(Produto3D).where(Produto3D.produto_id == it.produto_id))
        if f is None:
            continue
        ang = math.radians(it.rotacao or 0) / 2
        modelo = f"produto:{it.produto_id}" if f.modelo else f"movel:{f.forma}"
        from app.modules.cadastros.models import Produto
        p = db.get(Produto, it.produto_id)
        n, _ = _criar(db, r, {"tipo": "OBJETO", "pai": chave["chave"], "nome": p.descricao[:120] if p else "Móvel",
                              "modelo": modelo, "produto_id": it.produto_id, "posicao_mm": [mm(it.x), mm(it.y), 0],
                              "rotacao_q": [0, 0, math.sin(ang), math.cos(ang)],
                              "dimensoes_mm": [mm(f.largura), mm(f.profundidade), mm(f.altura)]})
        if it.cor:
            _material(db, r, {"chave": n["chave"], "slot": "principal", "material": {"cor": it.cor}})
    return chave["chave"]
