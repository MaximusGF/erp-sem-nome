"""claude-2 — Ambientes 3D (gêmeo digital, fase de testes).

O ERP guarda o ambiente (planta com paredes, portas e janelas, pé-direito, materiais), as versões, o nível de medida
(VISUAL → CALIBRADO → TECNICO), os produtos colocados (com a ficha 3D: forma e medidas) e gera o resumo de
orçamento. A visualização e a edição em 3D ficam na tela do navegador; a reconstrução fotográfica, quando houver,
roda fora do ERP. A matemática está em `geometria.py`.
"""
from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.config import settings
from app.database import Base, Timestamped, get_db
from app.modules.ambientes3d import geometria as geo
from app.modules.seguranca.service import Contexto, perm

FORMAS = ("SOFA", "POLTRONA", "MESA", "CADEIRA", "ARMARIO", "APARADOR", "CAMA", "TAPETE", "LUMINARIA", "CAIXA")
NIVEIS = ("VISUAL", "CALIBRADO", "TECNICO")
TIPOS = ("SALA", "COZINHA", "QUARTO", "BANHEIRO", "ESCRITORIO", "SHOWROOM", "OUTRO")
MATERIAIS_PADRAO = {"piso": "MADEIRA_CLARA", "paredes": "#EEE9E0", "teto": "#FFFFFF", "paredes_cor": {}}


class Ambiente3D(Timestamped, Base):
    __tablename__ = "amb_ambientes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    tipo: Mapped[str] = mapped_column(String(12), default="SALA")
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    nivel_medida: Mapped[str] = mapped_column(String(10), default="VISUAL")
    versao: Mapped[int] = mapped_column(default=1)
    planta: Mapped[str] = mapped_column(Text)        # JSON: vertices, pe_direito, aberturas
    materiais: Mapped[str] = mapped_column(Text)     # JSON: piso, paredes, teto, paredes_cor
    medidas_informadas: Mapped[str | None] = mapped_column(Text)  # JSON da última calibração
    ficticio: Mapped[bool] = mapped_column(default=False)
    criado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    # Studio: o ambiente pertence a uma revisão do projeto; revisão em análise ou aprovada não se altera
    studio_revisao_id: Mapped[int | None] = mapped_column(ForeignKey("stu_revisoes.id"), index=True)


class AmbienteVersao(Timestamped, Base):
    __tablename__ = "amb_versoes"

    ambiente_id: Mapped[int] = mapped_column(ForeignKey("amb_ambientes.id"), index=True)
    versao: Mapped[int]
    planta: Mapped[str] = mapped_column(Text)
    materiais: Mapped[str] = mapped_column(Text)
    nivel_medida: Mapped[str] = mapped_column(String(10))
    motivo: Mapped[str] = mapped_column(String(200))
    criado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class Captura(Timestamped, Base):
    """Reconstrução fotográfica (Gaussian Splatting, .ply) de um ambiente. O arquivo fica no disco (AMBIENTES3D_DIR),
    nunca no banco; aqui ficam a origem, a qualidade medida e o alinhamento com a planta (escala, giro, posição)."""
    __tablename__ = "amb_capturas"

    ambiente_id: Mapped[int] = mapped_column(ForeignKey("amb_ambientes.id"), index=True)
    arquivo: Mapped[str] = mapped_column(String(200))
    tamanho: Mapped[int] = mapped_column(default=0)
    origem: Mapped[str] = mapped_column(String(200))           # ex.: "Colab T4 · COLMAP + gsplat"
    relatorio: Mapped[str | None] = mapped_column(Text)        # JSON: imagens, registradas, PSNR/SSIM/LPIPS, tempos
    alinhamento: Mapped[str | None] = mapped_column(Text)      # JSON: escala, rotacao [x,y,z] graus, posicao [x,y,z]
    ativa: Mapped[bool] = mapped_column(default=True)
    enviado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


ALINHAMENTO_PADRAO = {"escala": 1.0, "rotacao": [180.0, 0.0, 0.0], "posicao": [0.0, 0.0, 0.0]}  # COLMAP: y para baixo


def pasta_capturas():
    import os
    from pathlib import Path
    p = Path(os.getenv("AMBIENTES3D_DIR", str(Path(settings.backup_dir).parent / "ambientes3d")))
    p.mkdir(parents=True, exist_ok=True)
    return p


def captura_ativa(db: Session, a) -> "Captura | None":
    return db.scalar(select(Captura).where(Captura.ambiente_id == a.id, Captura.ativa).order_by(Captura.id.desc()))


def formato_captura(cab: bytes) -> str | None:
    """'ply' (padrão do 3DGS) ou 'spz' (Niantic, versões 2 e 3: gzip com cabeçalho NGSP); None se não for nenhum."""
    import struct
    import zlib
    if cab.startswith(b"ply") and b"end_header" in cab and b"f_dc_0" in cab and b"rot_0" in cab:
        return "ply"
    if cab[:2] == b"\x1f\x8b":
        try:
            ini = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(cab, 16)
        except zlib.error:
            return None
        if len(ini) >= 16:
            magic, versao, n = struct.unpack_from("<III", ini)
            if magic == 0x5053474E and versao in (2, 3) and n > 0:
                return "spz"
    return None


def registrar_captura(db: Session, ctx, a, origem_arquivo, nome: str, origem: str, relatorio: dict | None) -> "Captura":
    """Grava a captura no disco (.ply ou o .spz compactado, conferindo o conteúdo) e desativa a anterior."""
    import shutil
    import uuid
    cab = origem_arquivo.read(4096)
    formato = formato_captura(cab)
    if formato is None:
        raise RegraNegocio("Arquivo não é uma reconstrução Gaussian Splatting (.ply com f_dc, scale e rot, ou .spz)")
    destino = pasta_capturas() / f"amb{a.id}-{uuid.uuid4().hex[:12]}.{formato}"
    with open(destino, "wb") as f:
        f.write(cab)
        shutil.copyfileobj(origem_arquivo, f, 8 * 1024 * 1024)
    for c in db.scalars(select(Captura).where(Captura.ambiente_id == a.id, Captura.ativa)):
        c.ativa = False
    c = Captura(ambiente_id=a.id, arquivo=destino.name, tamanho=destino.stat().st_size, origem=origem[:200],
                relatorio=json.dumps(relatorio, ensure_ascii=False) if relatorio else None,
                alinhamento=json.dumps(ALINHAMENTO_PADRAO), enviado_por_id=ctx.usuario.id)
    db.add(c)
    db.flush()
    return c


MODELO_MAX_MB = 40


def conferir_glb(dados: bytes) -> str | None:
    """None se for um glTF 2.0 binário íntegro; senão, o motivo. Cabeçalho: 'glTF', versão 2, tamanho total;
    o primeiro bloco tem de ser o JSON da cena."""
    import struct
    if len(dados) < 20 or dados[:4] != b"glTF":
        return "Arquivo não é um modelo .glb (glTF binário)"
    versao, total = struct.unpack_from("<II", dados, 4)
    if versao != 2:
        return f"Modelo glTF versão {versao}: só a versão 2 é aceita"
    if total != len(dados):
        return "Modelo .glb incompleto ou corrompido (tamanho não confere)"
    tam_json, tipo = struct.unpack_from("<II", dados, 12)
    if tipo != 0x4E4F534A or 20 + tam_json > len(dados):
        return "Modelo .glb sem a descrição da cena"
    try:
        cena = json.loads(dados[20:20 + tam_json])
    except ValueError:
        return "Modelo .glb com a descrição da cena ilegível"
    if not cena.get("meshes"):
        return "Modelo .glb sem nenhuma malha 3D"
    return None


def pasta_modelos():
    p = pasta_capturas() / "modelos"
    p.mkdir(parents=True, exist_ok=True)
    return p


def registrar_modelo(db: Session, produto_id: int, dados: bytes, origem: str) -> "Produto3D":
    import uuid
    if len(dados) > MODELO_MAX_MB * 1024 * 1024:
        raise RegraNegocio(f"Modelo maior que {MODELO_MAX_MB} MB: reduza as texturas antes de enviar")
    motivo = conferir_glb(dados)
    if motivo:
        raise RegraNegocio(motivo)
    f = db.scalar(select(Produto3D).where(Produto3D.produto_id == produto_id))
    if f is None:
        raise RegraNegocio("Cadastre primeiro a ficha 3D do produto (forma e medidas)")
    antigo = f.modelo
    nome = f"prod{produto_id}-{uuid.uuid4().hex[:12]}.glb"
    (pasta_modelos() / nome).write_bytes(dados)
    f.modelo, f.modelo_tamanho, f.modelo_origem = nome, len(dados), (origem or "Envio manual")[:200]
    db.flush()
    if antigo:
        (pasta_modelos() / antigo).unlink(missing_ok=True)
    return f


def _captura_out(c) -> dict | None:
    if c is None:
        return None
    return {"id": c.id, "formato": "spz" if c.arquivo.endswith(".spz") else "ply",
            "tamanho_mb": round(c.tamanho / 1e6, 1), "origem": c.origem, "criado_em": c.criado_em,
            "relatorio": json.loads(c.relatorio) if c.relatorio else None,
            "alinhamento": json.loads(c.alinhamento) if c.alinhamento else ALINHAMENTO_PADRAO}


class Produto3D(Timestamped, Base):
    """Ficha 3D do produto: forma (o editor desenha o móvel a partir dela) e medidas em metros."""
    __tablename__ = "amb_produtos_3d"

    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), unique=True)
    forma: Mapped[str] = mapped_column(String(12), default="CAIXA")
    largura: Mapped[float]
    profundidade: Mapped[float]
    altura: Mapped[float]
    cor: Mapped[str] = mapped_column(String(9), default="#8C7B6B")
    acabamentos: Mapped[str | None] = mapped_column(Text)  # JSON: [{"nome": "Linho cru", "cor": "#D9CDB8"}]
    # modelo 3D real do produto (.glb, glTF 2.0 binário): do fabricante ou gerado a partir de fotos. Fica no disco
    # (AMBIENTES3D_DIR/modelos); sem ele o editor desenha o móvel pela forma. As medidas da ficha continuam valendo
    modelo: Mapped[str | None] = mapped_column(String(200))
    modelo_tamanho: Mapped[int] = mapped_column(default=0)
    modelo_origem: Mapped[str | None] = mapped_column(String(200))


class ItemAmbiente(Timestamped, Base):
    __tablename__ = "amb_itens"

    ambiente_id: Mapped[int] = mapped_column(ForeignKey("amb_ambientes.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    x: Mapped[float]
    y: Mapped[float]
    rotacao: Mapped[float] = mapped_column(default=0)
    acabamento: Mapped[str | None] = mapped_column(String(60))
    cor: Mapped[str | None] = mapped_column(String(9))
    quantidade: Mapped[int] = mapped_column(default=1)


# ---- validação da planta ------------------------------------------------------------------------------------------

def validar_planta(p: dict) -> dict:
    v = p.get("vertices") or []
    if len(v) < 3:
        raise RegraNegocio("A planta precisa de ao menos 3 cantos")
    for pt in v:
        if len(pt) != 2 or any(abs(float(c)) > 100 for c in pt):
            raise RegraNegocio("Coordenadas inválidas na planta")
    comp = geo.comprimentos(v)
    if min(comp) < 0.10:
        raise RegraNegocio("Há uma parede com menos de 10 cm")
    n = len(v)
    for i in range(n):
        for j in range(i + 1, n):
            if abs(i - j) in (1, n - 1):
                continue
            if geo._intersecta(v[i], v[(i + 1) % n], v[j], v[(j + 1) % n]):
                raise RegraNegocio(f"As paredes {i + 1} e {j + 1} se cruzam")
    if geo.area(v) < 0.5:
        raise RegraNegocio("Ambiente pequeno demais")
    pd = float(p.get("pe_direito") or 2.7)
    if not 2.0 <= pd <= 8.0:
        raise RegraNegocio("Pé-direito fora do comum (entre 2 e 8 m)")
    ids = set()
    for ab in p.get("aberturas", []):
        if ab.get("tipo") not in ("PORTA", "JANELA"):
            raise RegraNegocio("Abertura deve ser PORTA ou JANELA")
        if not (0 <= int(ab["parede"]) < n):
            raise RegraNegocio(f"{ab.get('id')}: parede inexistente")
        if ab["id"] in ids:
            raise RegraNegocio(f"Abertura repetida: {ab['id']}")
        ids.add(ab["id"])
        if ab["inicio"] < 0 or ab["inicio"] + ab["largura"] > comp[int(ab["parede"])] + 1e-6:
            raise RegraNegocio(f"{ab['id']}: não cabe na parede {int(ab['parede']) + 1}")
        if ab.get("peitoril", 0) + ab["altura"] > pd + 1e-6:
            raise RegraNegocio(f"{ab['id']}: passa do teto")
    return dict(p, vertices=[[float(a), float(b)] for a, b in v], pe_direito=pd)


# ---- leitura ------------------------------------------------------------------------------------------------------

def _ambiente(db: Session, ctx, id: int, editar: bool = False) -> Ambiente3D:
    a = db.get(Ambiente3D, id)
    if a is None or a.filial_id not in (ctx.filiais_ids or []):
        raise RegraNegocio("Ambiente não encontrado")
    if editar and a.studio_revisao_id:
        # ambiente de um projeto do Studio: só se altera em revisão aberta, e a edição conta na versão da revisão
        from app.modules.studio.service import registrar_edicao_direta
        registrar_edicao_direta(db, ctx, a.studio_revisao_id, f"Edição do ambiente {a.nome}")
    return a


def copiar(db: Session, ctx, a: Ambiente3D, revisao_id: int | None) -> Ambiente3D:
    """Cópia completa do ambiente (planta, materiais, móveis e a captura ativa) para outra revisão ou projeto."""
    novo = Ambiente3D(filial_id=a.filial_id, nome=a.nome, tipo=a.tipo, parceiro_id=a.parceiro_id, nivel_medida=a.nivel_medida,
                    planta=a.planta, materiais=a.materiais, medidas_informadas=a.medidas_informadas, ficticio=a.ficticio,
                    criado_por_id=ctx.usuario.id, studio_revisao_id=revisao_id)
    db.add(novo)
    db.flush()
    db.add(AmbienteVersao(ambiente_id=novo.id, versao=1, planta=novo.planta, materiais=novo.materiais,
                          nivel_medida=novo.nivel_medida, motivo=f"Cópia do ambiente {a.id}", criado_por_id=ctx.usuario.id))
    for it in db.scalars(select(ItemAmbiente).where(ItemAmbiente.ambiente_id == a.id)):
        db.add(ItemAmbiente(ambiente_id=novo.id, produto_id=it.produto_id, x=it.x, y=it.y, rotacao=it.rotacao,
                            acabamento=it.acabamento, cor=it.cor, quantidade=it.quantidade))
    c = captura_ativa(db, a)
    if c is not None:  # o arquivo é o mesmo (imutável); só o registro e o alinhamento são da cópia
        db.add(Captura(ambiente_id=novo.id, arquivo=c.arquivo, tamanho=c.tamanho, origem=c.origem, relatorio=c.relatorio,
                       alinhamento=c.alinhamento, ativa=True, enviado_por_id=c.enviado_por_id))
    db.flush()
    return novo


def conteudo_canonico(db: Session, a: Ambiente3D) -> dict:
    """O que define o ambiente para comparação e hash de revisão (sem ids, datas e autores)."""
    itens = sorted(({"produto_id": it.produto_id, "x": round(it.x, 4), "y": round(it.y, 4), "rotacao": round(it.rotacao, 2),
                     "acabamento": it.acabamento, "cor": it.cor, "quantidade": it.quantidade}
                    for it in db.scalars(select(ItemAmbiente).where(ItemAmbiente.ambiente_id == a.id))),
                   key=lambda d: json.dumps(d, sort_keys=True))
    c = captura_ativa(db, a)
    return {"nome": a.nome, "tipo": a.tipo, "nivel_medida": a.nivel_medida, "planta": json.loads(a.planta),
            "materiais": json.loads(a.materiais), "itens": itens,
            "captura": {"arquivo": c.arquivo, "alinhamento": json.loads(c.alinhamento) if c.alinhamento else None} if c else None}


def _itens(db: Session, a: Ambiente3D) -> list[dict]:
    from app.modules.cadastros.models import Produto
    out = []
    for it in db.scalars(select(ItemAmbiente).where(ItemAmbiente.ambiente_id == a.id).order_by(ItemAmbiente.id)):
        p = db.get(Produto, it.produto_id)
        f = db.scalar(select(Produto3D).where(Produto3D.produto_id == it.produto_id))
        out.append({"id": it.id, "produto_id": it.produto_id, "codigo": p.codigo if p else "", "nome": p.descricao if p else "?",
                    "x": it.x, "y": it.y, "rotacao": it.rotacao, "acabamento": it.acabamento,
                    "cor": it.cor or (f.cor if f else "#8C7B6B"), "quantidade": it.quantidade,
                    "forma": f.forma if f else "CAIXA", "largura": f.largura if f else 0.5,
                    "profundidade": f.profundidade if f else 0.5, "altura": f.altura if f else 0.5,
                    "modelo": f.modelo if f else None,
                    "preco": float(p.preco_venda) if p else 0.0})
    return out


def detalhe(db: Session, a: Ambiente3D) -> dict:
    planta, itens = json.loads(a.planta), _itens(db, a)
    comp = geo.comprimentos(planta["vertices"])
    return {"id": a.id, "nome": a.nome, "tipo": a.tipo, "filial_id": a.filial_id, "nivel_medida": a.nivel_medida,
            "versao": a.versao, "ficticio": a.ficticio, "planta": planta, "materiais": json.loads(a.materiais),
            "medidas_informadas": json.loads(a.medidas_informadas) if a.medidas_informadas else None,
            "paredes": [{"parede": i, "comprimento": round(c, 3)} for i, c in enumerate(comp)],
            "area": round(geo.area(planta["vertices"]), 2), "perimetro": round(sum(comp), 2),
            "itens": itens, "alertas": geo.conferir(planta, itens), "captura": _captura_out(captura_ativa(db, a)),
            "studio": _studio(db, a)}


def _studio(db: Session, a: Ambiente3D) -> dict | None:
    from app.modules.studio.service import revisao_do_ambiente
    return revisao_do_ambiente(db, a.studio_revisao_id)


def _versionar(db: Session, ctx, a: Ambiente3D, motivo: str) -> None:
    a.versao += 1
    db.add(AmbienteVersao(ambiente_id=a.id, versao=a.versao, planta=a.planta, materiais=a.materiais,
                          nivel_medida=a.nivel_medida, motivo=motivo[:200], criado_por_id=ctx.usuario.id))


def criar(db: Session, ctx, nome: str, tipo: str, filial_id: int, planta: dict | None = None, ficticio: bool = False) -> Ambiente3D:
    if filial_id not in (ctx.filiais_ids or []):
        raise RegraNegocio("Filial fora do seu acesso")
    if tipo not in TIPOS:
        raise RegraNegocio("Tipo de ambiente inválido")
    planta = validar_planta(planta or {"vertices": [[0, 0], [4, 0], [4, 3], [0, 3]], "pe_direito": 2.7, "aberturas": [
        {"id": "porta-1", "tipo": "PORTA", "parede": 0, "inicio": 0.3, "largura": 0.8, "altura": 2.1, "peitoril": 0}]})
    a = Ambiente3D(filial_id=filial_id, nome=nome.strip()[:120], tipo=tipo, planta=json.dumps(planta),
                 materiais=json.dumps(MATERIAIS_PADRAO), ficticio=ficticio, criado_por_id=ctx.usuario.id)
    db.add(a)
    db.flush()
    db.add(AmbienteVersao(ambiente_id=a.id, versao=1, planta=a.planta, materiais=a.materiais, nivel_medida=a.nivel_medida,
                          motivo="Criação", criado_por_id=ctx.usuario.id))
    return a


# ---- calibração ---------------------------------------------------------------------------------------------------

def calibrar(db: Session, ctx, a: Ambiente3D, paredes: dict[int, float], pe_direito: float | None,
             aberturas: dict[str, dict], esquadro: bool, aplicar: bool) -> dict:
    planta = json.loads(a.planta)
    n = len(planta["vertices"])
    for i, L in paredes.items():
        if not (0 <= i < n):
            raise RegraNegocio(f"Parede {i + 1} não existe")
        if not 0.10 <= L <= 100:
            raise RegraNegocio(f"Parede {i + 1}: medida fora do comum")
    nova, relatorio = geo.calibrar(planta, paredes, esquadro=esquadro)
    if pe_direito:
        nova["pe_direito"] = float(pe_direito)
    try:
        nova = geo.aplicar_aberturas(nova, aberturas)
    except ValueError as e:
        raise RegraNegocio(str(e))
    nova = validar_planta(nova)
    alertas = geo.alertas_calibracao(relatorio)
    completo = len(paredes) == n and bool(pe_direito)
    resultado = {"planta": nova, "relatorio": relatorio, "alertas": alertas,
                 "nivel_resultante": "CALIBRADO" if completo else a.nivel_medida,
                 "pe_direito": {"detectado": planta.get("pe_direito"), "informado": pe_direito}}
    if aplicar:
        if any("não fecham" in x for x in alertas) and esquadro:
            raise RegraNegocio("As medidas não fecham com os cantos em esquadro: confira as medidas ou marque que há "
                               "paredes fora de esquadro")
        a.planta = json.dumps(nova)
        if completo and a.nivel_medida == "VISUAL":
            a.nivel_medida = "CALIBRADO"
        a.medidas_informadas = json.dumps({"paredes": {str(k): v for k, v in paredes.items()}, "pe_direito": pe_direito,
                                           "aberturas": aberturas, "esquadro": esquadro,
                                           "em": datetime.now().isoformat(timespec="seconds"), "por": ctx.usuario.id})
        _versionar(db, ctx, a, "Calibração com medidas de trena")
        db.flush()
    return resultado


# ---- itens e orçamento --------------------------------------------------------------------------------------------

def orcamento(db: Session, a: Ambiente3D) -> dict:
    linhas = {}
    for it in _itens(db, a):
        k = (it["produto_id"], it["acabamento"] or "")
        l = linhas.setdefault(k, {"produto_id": it["produto_id"], "codigo": it["codigo"], "nome": it["nome"],
                                  "acabamento": it["acabamento"], "quantidade": 0, "preco": it["preco"]})
        l["quantidade"] += it["quantidade"]
    itens = [dict(l, total=round(l["quantidade"] * l["preco"], 2)) for l in linhas.values()]
    return {"ambiente": a.nome, "nivel_medida": a.nivel_medida, "itens": itens,
            "total": round(sum(i["total"] for i in itens), 2),
            "preliminar": a.nivel_medida != "TECNICO",
            "aviso": None if a.nivel_medida == "TECNICO" else
            "Orçamento preliminar: sujeito à medição técnica antes da produção."}


# ---- exemplo fictício (só no ambiente de testes) -----------------------------------------------------------------

EXEMPLO_PRODUTOS = [
    # código, descrição, preço, forma, largura, profundidade, altura, cor, acabamentos
    ("AMB-SOFA-3L", "Sofá 3 lugares linho (exemplo)", 12900, "SOFA", 2.20, 0.95, 0.82, "#CFC3AE",
     [{"nome": "Linho cru", "cor": "#CFC3AE"}, {"nome": "Veludo oliva", "cor": "#6F6A4E"}, {"nome": "Bouclé off-white", "cor": "#EEE9DF"}]),
    ("AMB-POLTRONA", "Poltrona de leitura (exemplo)", 4800, "POLTRONA", 0.80, 0.82, 0.90, "#8A6F55",
     [{"nome": "Couro caramelo", "cor": "#8A6F55"}, {"nome": "Linho cinza", "cor": "#9A968D"}]),
    ("AMB-MESA-CENTRO", "Mesa de centro freijó (exemplo)", 3600, "MESA", 1.10, 0.65, 0.38, "#7A5A3C",
     [{"nome": "Freijó", "cor": "#7A5A3C"}, {"nome": "Laca off-white", "cor": "#ECE7DE"}]),
    ("AMB-ESTANTE", "Estante modulada (exemplo)", 9800, "ARMARIO", 1.80, 0.40, 2.10, "#5B4636",
     [{"nome": "Nogueira", "cor": "#5B4636"}, {"nome": "Carvalho claro", "cor": "#B89A74"}]),
    ("AMB-APARADOR", "Aparador laca (exemplo)", 5200, "APARADOR", 1.60, 0.42, 0.78, "#E8E2D6",
     [{"nome": "Laca off-white", "cor": "#E8E2D6"}, {"nome": "Laca grafite", "cor": "#3E3D3A"}]),
    ("AMB-TAPETE", "Tapete de lã 2,5 x 2,0 (exemplo)", 6900, "TAPETE", 2.50, 2.00, 0.012, "#D8CFC0",
     [{"nome": "Areia", "cor": "#D8CFC0"}, {"nome": "Grafite", "cor": "#55534E"}]),
    ("AMB-LUMINARIA", "Luminária de piso (exemplo)", 2400, "LUMINARIA", 0.40, 0.40, 1.65, "#2F2E2B",
     [{"nome": "Preto fosco", "cor": "#2F2E2B"}, {"nome": "Latão", "cor": "#B08D57"}]),
    ("AMB-CADEIRA", "Cadeira estofada (exemplo)", 1900, "CADEIRA", 0.50, 0.55, 0.85, "#A39380",
     [{"nome": "Linho", "cor": "#A39380"}]),
]


def criar_exemplo(db: Session, ctx, filial_id: int) -> Ambiente3D:
    if settings.producao:
        raise RegraNegocio("O exemplo fictício só pode ser criado no ambiente de testes")
    from app.modules.cadastros.models import Produto
    from app.modules.core.models import Filial
    filial = db.get(Filial, filial_id)
    produtos = {}
    for cod, desc, preco, forma, la, pr, al, cor, acab in EXEMPLO_PRODUTOS:
        p = db.scalar(select(Produto).where(Produto.codigo == cod))
        if p is None:
            p = Produto(coligada_id=filial.coligada_id if filial else None, codigo=cod, descricao=desc, ncm="94036000",
                        preco_venda=Decimal(preco), custo=Decimal(preco) * Decimal("0.45"), controla_estoque=False)
            db.add(p)
            db.flush()
        if db.scalar(select(Produto3D).where(Produto3D.produto_id == p.id)) is None:
            db.add(Produto3D(produto_id=p.id, forma=forma, largura=la, profundidade=pr, altura=al, cor=cor,
                             acabamentos=json.dumps(acab)))
        produtos[cod] = p
    db.flush()
    # medidas "detectadas" de propósito diferentes das reais (4,80 x 4,00, pé-direito 2,80): exercitam a calibração
    planta = {"vertices": [[0, 0], [4.82, 0], [4.82, 3.92], [0, 3.92]], "pe_direito": 2.77, "aberturas": [
        {"id": "porta-1", "tipo": "PORTA", "parede": 0, "inicio": 0.25, "largura": 0.88, "altura": 2.10, "peitoril": 0},
        {"id": "janela-1", "tipo": "JANELA", "parede": 2, "inicio": 1.70, "largura": 1.47, "altura": 1.25, "peitoril": 1.00}]}
    a = criar(db, ctx, "Sala de estar — exemplo fictício", "SALA", filial_id, planta, ficticio=True)
    for cod, x, y, rot, acab in (("AMB-TAPETE", 2.55, 2.05, 0, "Areia"), ("AMB-SOFA-3L", 2.55, 3.40, 180, "Linho cru"),
                                 ("AMB-MESA-CENTRO", 2.55, 2.05, 0, "Freijó"), ("AMB-POLTRONA", 1.00, 1.75, 90, "Couro caramelo"),
                                 ("AMB-ESTANTE", 4.60, 1.95, 90, "Nogueira"), ("AMB-LUMINARIA", 0.45, 3.45, 0, "Preto fosco")):
        acabs = {x2["nome"]: x2["cor"] for x2 in next(e[8] for e in EXEMPLO_PRODUTOS if e[0] == cod)}
        db.add(ItemAmbiente(ambiente_id=a.id, produto_id=produtos[cod].id, x=x, y=y, rotacao=rot, acabamento=acab,
                            cor=acabs.get(acab)))
    db.flush()
    return a


# ---- API ----------------------------------------------------------------------------------------------------------

router = APIRouter(prefix="/ambientes3d", tags=["Ambientes 3D (testes)"])
LER = perm("CRM_ORCAMENTOS", "consultar")
INCLUIR = perm("CRM_ORCAMENTOS", "incluir")
ALTERAR = perm("CRM_ORCAMENTOS", "alterar")


def _erro(fn):
    try:
        return fn()
    except RegraNegocio as e:
        raise HTTPException(422, str(e))


class AmbienteIn(BaseModel):
    nome: str = Field(min_length=3, max_length=120)
    tipo: str = "SALA"
    filial_id: int | None = None


class PlantaIn(BaseModel):
    planta: dict
    motivo: str = Field(min_length=3, max_length=200)


class MateriaisIn(BaseModel):
    materiais: dict


class CalibrarIn(BaseModel):
    paredes: dict[int, float] = {}
    pe_direito: float | None = None
    aberturas: dict[str, dict] = {}
    esquadro: bool = True
    aplicar: bool = False


class ItemIn(BaseModel):
    produto_id: int
    x: float
    y: float
    rotacao: float = 0
    acabamento: str | None = None
    cor: str | None = None
    quantidade: int = Field(default=1, ge=1, le=99)


class Produto3DIn(BaseModel):
    forma: str = "CAIXA"
    largura: float = Field(gt=0.01, le=10)
    profundidade: float = Field(gt=0.005, le=10)
    altura: float = Field(gt=0.005, le=6)
    cor: str = "#8C7B6B"
    acabamentos: list[dict] = []


@router.get("")
def listar(ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    return [{"id": a.id, "nome": a.nome, "tipo": a.tipo, "nivel_medida": a.nivel_medida, "versao": a.versao,
             "ficticio": a.ficticio, "atualizado_em": a.atualizado_em}
            for a in db.scalars(select(Ambiente3D).where(Ambiente3D.filial_id.in_(ctx.filiais_ids or [0])).order_by(Ambiente3D.id.desc()))]


@router.post("", status_code=201)
def novo(dados: AmbienteIn, ctx: Contexto = Depends(INCLUIR), db: Session = Depends(get_db)):
    a = _erro(lambda: criar(db, ctx, dados.nome, dados.tipo, dados.filial_id or ctx.filial.id))
    db.commit()
    return detalhe(db, a)


@router.post("/exemplo", status_code=201)
def exemplo(ctx: Contexto = Depends(INCLUIR), db: Session = Depends(get_db)):
    a = _erro(lambda: criar_exemplo(db, ctx, ctx.filial.id))
    db.commit()
    return detalhe(db, a)


@router.get("/produtos")
def catalogo(ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    from app.modules.cadastros.models import Produto
    out = []
    for f, p in db.execute(select(Produto3D, Produto).join(Produto, Produto.id == Produto3D.produto_id).where(Produto.ativo)):
        out.append({"produto_id": p.id, "codigo": p.codigo, "nome": p.descricao, "preco": float(p.preco_venda),
                    "forma": f.forma, "largura": f.largura, "profundidade": f.profundidade, "altura": f.altura,
                    "cor": f.cor, "acabamentos": json.loads(f.acabamentos or "[]"),
                    "modelo": f.modelo, "modelo_mb": round(f.modelo_tamanho / 1e6, 1) if f.modelo else None,
                    "modelo_origem": f.modelo_origem if f.modelo else None})
    return out


@router.post("/produtos/{produto_id}/modelo")
def enviar_modelo(produto_id: int, arquivo: UploadFile = File(...), origem: str = Form("Envio manual"),
                  ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    dados = arquivo.file.read(MODELO_MAX_MB * 1024 * 1024 + 1)
    f = _erro(lambda: registrar_modelo(db, produto_id, dados, origem))
    db.commit()
    return {"produto_id": produto_id, "modelo": f.modelo, "modelo_mb": round(f.modelo_tamanho / 1e6, 1)}


@router.get("/produtos/{produto_id}/modelo.glb")
def baixar_modelo(produto_id: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    f = db.scalar(select(Produto3D).where(Produto3D.produto_id == produto_id))
    if f is None or not f.modelo:
        raise HTTPException(404, "Produto sem modelo 3D")
    return FileResponse(pasta_modelos() / f.modelo, media_type="model/gltf-binary", filename=f"produto-{produto_id}.glb")


@router.delete("/produtos/{produto_id}/modelo")
def remover_modelo(produto_id: int, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    f = db.scalar(select(Produto3D).where(Produto3D.produto_id == produto_id))
    if f is not None and f.modelo:
        (pasta_modelos() / f.modelo).unlink(missing_ok=True)
        f.modelo, f.modelo_tamanho, f.modelo_origem = None, 0, None
        db.commit()
    return {"ok": True}


@router.put("/produtos/{produto_id}")
def ficha_3d(produto_id: int, dados: Produto3DIn, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    from app.modules.cadastros.models import Produto
    if db.get(Produto, produto_id) is None:
        raise HTTPException(404, "Produto não encontrado")
    if dados.forma not in FORMAS:
        raise HTTPException(422, f"Forma deve ser uma de: {', '.join(FORMAS)}")
    f = db.scalar(select(Produto3D).where(Produto3D.produto_id == produto_id)) or Produto3D(produto_id=produto_id)
    f.forma, f.largura, f.profundidade, f.altura, f.cor = dados.forma, dados.largura, dados.profundidade, dados.altura, dados.cor
    f.acabamentos = json.dumps(dados.acabamentos)
    db.add(f)
    db.commit()
    return {"ok": True}


@router.get("/{id}")
def ver(id: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    return detalhe(db, _erro(lambda: _ambiente(db, ctx, id)))


@router.get("/{id}/versoes")
def versoes(id: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    a = _erro(lambda: _ambiente(db, ctx, id))
    return [{"versao": v.versao, "nivel_medida": v.nivel_medida, "motivo": v.motivo, "em": v.criado_em}
            for v in db.scalars(select(AmbienteVersao).where(AmbienteVersao.ambiente_id == a.id).order_by(AmbienteVersao.versao.desc()))]


@router.put("/{id}/planta")
def salvar_planta(id: int, dados: PlantaIn, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    a = _erro(lambda: _ambiente(db, ctx, id, editar=True))
    planta = _erro(lambda: validar_planta(dados.planta))
    a.planta = json.dumps(planta)
    if a.nivel_medida != "VISUAL":  # mexer na geometria à mão tira a calibração
        a.nivel_medida = "VISUAL"
    _versionar(db, ctx, a, dados.motivo)
    db.commit()
    return detalhe(db, a)


@router.put("/{id}/materiais")
def salvar_materiais(id: int, dados: MateriaisIn, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    a = _erro(lambda: _ambiente(db, ctx, id, editar=True))
    a.materiais = json.dumps({**MATERIAIS_PADRAO, **dados.materiais})
    db.commit()
    return detalhe(db, a)


@router.post("/{id}/calibrar")
def calibrar_api(id: int, dados: CalibrarIn, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    a = _erro(lambda: _ambiente(db, ctx, id, editar=True))
    r = _erro(lambda: calibrar(db, ctx, a, dados.paredes, dados.pe_direito, dados.aberturas, dados.esquadro, dados.aplicar))
    if dados.aplicar:
        db.commit()
        r["ambiente"] = detalhe(db, a)
    return r


@router.post("/{id}/itens", status_code=201)
def incluir_item(id: int, dados: ItemIn, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    from app.modules.cadastros.models import Produto
    a = _erro(lambda: _ambiente(db, ctx, id, editar=True))
    if db.get(Produto, dados.produto_id) is None:
        raise HTTPException(404, "Produto não encontrado")
    db.add(ItemAmbiente(ambiente_id=a.id, **dados.model_dump()))
    db.commit()
    return detalhe(db, a)


@router.put("/{id}/itens/{item_id}")
def mover_item(id: int, item_id: int, dados: ItemIn, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    a = _erro(lambda: _ambiente(db, ctx, id, editar=True))
    it = db.get(ItemAmbiente, item_id)
    if it is None or it.ambiente_id != a.id:
        raise HTTPException(404, "Item não encontrado")
    for k, v in dados.model_dump().items():
        setattr(it, k, v)
    db.commit()
    return detalhe(db, a)


@router.delete("/{id}/itens/{item_id}")
def remover_item(id: int, item_id: int, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    a = _erro(lambda: _ambiente(db, ctx, id, editar=True))
    it = db.get(ItemAmbiente, item_id)
    if it is None or it.ambiente_id != a.id:
        raise HTTPException(404, "Item não encontrado")
    db.delete(it)
    db.commit()
    return detalhe(db, a)


@router.post("/{id}/captura", status_code=201)
def enviar_captura(id: int, arquivo: UploadFile = File(...), origem: str = Form("Envio manual"), relatorio: str | None = Form(None),
                   ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    a = _erro(lambda: _ambiente(db, ctx, id, editar=True))
    rel = json.loads(relatorio) if relatorio else None
    _erro(lambda: registrar_captura(db, ctx, a, arquivo.file, arquivo.filename or "captura.ply", origem, rel))
    db.commit()
    return detalhe(db, a)


@router.get("/{id}/captura/arquivo")
@router.get("/{id}/captura.ply")  # nome antigo, mantido para quem já usa
def baixar_captura(id: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    a = _erro(lambda: _ambiente(db, ctx, id))
    c = captura_ativa(db, a)
    if c is None:
        raise HTTPException(404, "Ambiente sem captura")
    ext = c.arquivo.rsplit(".", 1)[-1]
    return FileResponse(pasta_capturas() / c.arquivo, media_type="application/octet-stream", filename=f"ambiente-{a.id}.{ext}")


class AlinhamentoIn(BaseModel):
    escala: float = Field(gt=0.001, lt=1000)
    rotacao: list[float] = Field(min_length=3, max_length=3)
    posicao: list[float] = Field(min_length=3, max_length=3)


@router.put("/{id}/captura/alinhamento")
def alinhar_captura(id: int, dados: AlinhamentoIn, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    a = _erro(lambda: _ambiente(db, ctx, id, editar=True))
    c = captura_ativa(db, a)
    if c is None:
        raise HTTPException(404, "Ambiente sem captura")
    c.alinhamento = json.dumps(dados.model_dump())
    db.commit()
    return detalhe(db, a)


@router.get("/{id}/orcamento")
def ver_orcamento(id: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    return orcamento(db, _erro(lambda: _ambiente(db, ctx, id)))
