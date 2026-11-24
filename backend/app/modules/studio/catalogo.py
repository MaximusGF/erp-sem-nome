"""claude-2 — Studio: catálogo 3D versionado da empresa (etapa 4 do aditivo, §7.1 e §7.2).

Regras:
  - o catálogo é da coligada (compartilhado entre os projetistas); ver o catálogo não dá acesso a nenhum projeto;
  - versão PUBLICADA é imutável; mudança gera nova versão (RASCUNHO → PUBLICADA); projetos guardam a versão exata
    ("catalogo:{item}@{versao}") e só migram por decisão explícita (troca de modelo na cena) — T32;
  - sem licença registrada que permita uso comercial, nada se publica — T34;
  - importar .glb: confere o arquivo (glTF 2.0 binário íntegro, sem links externos, tamanho), lê as medidas e
    sugere a unidade (m, cm ou mm) para o usuário confirmar — T27; modelo de uma peça só entra como ESTATICO e
    nunca promete abrir porta — T26 (§7.1: "monobloco entra como estático até ser preparado");
  - os modelos genéricos do Studio entram sozinhos no catálogo (licença própria do Grupo IJP).
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import struct
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, RedirectResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.seguranca.service import Contexto, perm
from app.modules.studio import armazenamento as arm
from app.modules.studio import modelos as M
from app.modules.studio.models import ItemCatalogo, LicencaStudio, VersaoCatalogo

ARQUIVO_MAX_MB = 40
MINIATURA_MAX_KB = 2048
FATOR_MM = {"m": 1000.0, "cm": 10.0, "mm": 1.0}
CATEGORIAS = {
    "GELADEIRA": "Cozinha/Eletro", "BALCAO": "Cozinha/Marcenaria", "ARMARIO": "Marcenaria", "APARADOR": "Marcenaria",
    "DIVISOR_TALHERES": "Cozinha/Utensílios", "TALHER": "Cozinha/Utensílios", "GARRAFA": "Cozinha/Alimentos",
    "CAIXA_LEITE": "Cozinha/Alimentos", "SOFA": "Sala/Estofados", "POLTRONA": "Sala/Estofados", "MESA": "Sala/Mesas",
    "CADEIRA": "Sala/Cadeiras", "CAMA": "Quarto", "TAPETE": "Decoração/Tapetes", "CORTINA": "Decoração/Cortinas",
    "BANHEIRA": "Banheiro", "TORNEIRA": "Banheiro/Metais", "VASO": "Plantas", "PLANTA": "Plantas",
    "LUMINARIA": "Iluminação", "PENDENTE": "Iluminação", "SPOT": "Iluminação", "PESSOA": "Escala", "CAIXA": "Outros",
}
LICENCA_PROPRIA = "Própria — Grupo IJP"


def _agora() -> datetime:
    return datetime.utcnow()


# ---- leitura do .glb ------------------------------------------------------------------------------------------------

def _mat_no(no: dict) -> list[float]:
    """Matriz 4x4 (coluna-maior, como no glTF) do nó: 'matrix' ou T·R·S."""
    if "matrix" in no:
        return [float(x) for x in no["matrix"]]
    tx, ty, tz = no.get("translation", [0, 0, 0])
    qx, qy, qz, qw = no.get("rotation", [0, 0, 0, 1])
    sx, sy, sz = no.get("scale", [1, 1, 1])
    r = [1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy + qz * qw), 2 * (qx * qz - qy * qw),
         2 * (qx * qy - qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz + qx * qw),
         2 * (qx * qz + qy * qw), 2 * (qy * qz - qx * qw), 1 - 2 * (qx * qx + qy * qy)]
    return [r[0] * sx, r[1] * sx, r[2] * sx, 0, r[3] * sy, r[4] * sy, r[5] * sy, 0, r[6] * sz, r[7] * sz, r[8] * sz, 0, tx, ty, tz, 1]


def _mul(a: list[float], b: list[float]) -> list[float]:
    return [sum(a[k * 4 + i] * b[j * 4 + k] for k in range(4)) for j in range(4) for i in range(4)]


def _aplicar(m: list[float], p) -> list[float]:
    return [m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12], m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13],
            m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14]]


def analisar_glb(dados: bytes) -> dict:
    """Confere o .glb e lê o que interessa ao catálogo. Erros viram RegraNegocio (422)."""
    from app.modules.ambientes3d.service import conferir_glb
    if len(dados) > ARQUIVO_MAX_MB * 1024 * 1024:
        raise RegraNegocio(f"Modelo maior que {ARQUIVO_MAX_MB} MB")
    motivo = conferir_glb(dados)
    if motivo:
        raise RegraNegocio(motivo)
    tam_json = struct.unpack_from("<I", dados, 12)[0]
    g = json.loads(dados[20:20 + tam_json])
    # segurança: nada de buscar arquivos fora do .glb (links remotos ou caminhos do servidor)
    for grupo in ("buffers", "images"):
        for x in g.get(grupo) or []:
            if "uri" in x:
                raise RegraNegocio("O modelo aponta para arquivos externos; envie um .glb com tudo embutido")
    if len(g.get("meshes") or []) > 5000 or len(g.get("nodes") or []) > 20000:
        raise RegraNegocio("Modelo com peças demais para o editor (simplifique antes de importar)")
    acessores, malhas, nos = g.get("accessors") or [], g.get("meshes") or [], g.get("nodes") or []
    vertices = 0
    caixas = []

    def visitar(i: int, pai: list[float], prof: int = 0):
        nonlocal vertices
        if prof > 64 or i >= len(nos):
            return
        n = nos[i]
        m = _mul(pai, _mat_no(n))
        if "mesh" in n and n["mesh"] < len(malhas):
            for prim in malhas[n["mesh"]].get("primitives", []):
                a = prim.get("attributes", {}).get("POSITION")
                if a is None or a >= len(acessores):
                    continue
                ac = acessores[a]
                vertices += int(ac.get("count", 0))
                if "min" in ac and "max" in ac:
                    lo, hi = ac["min"], ac["max"]
                    for cx in (lo[0], hi[0]):
                        for cy in (lo[1], hi[1]):
                            for cz in (lo[2], hi[2]):
                                caixas.append(_aplicar(m, (cx, cy, cz)))
        for f in n.get("children", []):
            visitar(f, m, prof + 1)
    ident = [1.0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    cenas = g.get("scenes") or [{"nodes": list(range(len(nos)))}]
    for r in cenas[g.get("scene", 0) if g.get("scene", 0) < len(cenas) else 0].get("nodes", []):
        visitar(r, ident)
    if vertices > 3_000_000:
        raise RegraNegocio("Modelo pesado demais para o editor (mais de 3 milhões de vértices)")
    if not caixas:
        raise RegraNegocio("Não deu para ler as medidas do modelo")
    lo = [min(p[k] for p in caixas) for k in range(3)]
    hi = [max(p[k] for p in caixas) for k in range(3)]
    brutas = [hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1]]  # largura (x), profundidade (z), altura (y, para cima no glTF)
    maior = max(brutas)
    if maior <= 0 or not all(math.isfinite(x) for x in brutas):
        raise RegraNegocio("Medidas do modelo inválidas")
    sugerida = "m" if maior <= 10 else "cm" if maior <= 500 else "mm"
    pecas = [n.get("name") for n in nos if "mesh" in n]
    return {"malhas": len(malhas), "nos": len(nos), "vertices": vertices, "pecas_com_nome": len([x for x in pecas if x]),
            "monobloco": len([n for n in nos if "mesh" in n]) <= 1, "medidas_brutas": [round(x, 6) for x in brutas],
            "unidade_sugerida": sugerida,
            "previa_mm": {u: [round(x * f, 1) for x in brutas] for u, f in FATOR_MM.items()}}


# ---- regras -----------------------------------------------------------------------------------------------------------

def _licenca_propria(db: Session, coligada_id: int) -> LicencaStudio:
    lic = db.scalar(select(LicencaStudio).where(LicencaStudio.coligada_id == coligada_id, LicencaStudio.nome == LICENCA_PROPRIA))
    if lic is None:
        lic = LicencaStudio(coligada_id=coligada_id, nome=LICENCA_PROPRIA, uso_comercial=True, redistribuicao=False,
                            atribuicao_obrigatoria=False, texto_atribuicao="Modelo próprio do Grupo IJP")
        db.add(lic)
        db.flush()
    return lic


def _nivel_generico(k: str) -> tuple[str, str]:
    w, d, h = M.MODELOS[k][1]
    defn = M.definicao("OBJETO", f"generico:{k}", [w, d, h], {})
    if defn.get("fabricavel"):
        nivel = "FABRICACAO_VALIDADA"
    elif defn["juntas"]:
        nivel = "ARTICULADO"
    elif defn.get("politica") == "PARAMETRICO" and defn["categoria"] in ("movel", "banheira", "cortina"):
        nivel = "PARAMETRICO"
    elif defn["variantes"] or defn["sockets"]:
        nivel = "CONFIGURAVEL"
    else:
        nivel = "ESTATICO"
    return nivel, defn.get("politica", "PARAMETRICO")


def semear_genericos(db: Session, coligada_id: int) -> None:
    """Os modelos genéricos do Studio entram no catálogo publicados (versão 1), uma vez por coligada."""
    existentes = set(db.scalars(select(ItemCatalogo.chave).where(ItemCatalogo.coligada_id == coligada_id)))
    faltam = [k for k in M.MODELOS if f"generico-{k.lower()}" not in existentes]
    if not faltam:
        return
    lic = _licenca_propria(db, coligada_id)
    for k in faltam:
        nome, dims, _ = M.MODELOS[k]
        it = ItemCatalogo(coligada_id=coligada_id, chave=f"generico-{k.lower()}", nome=nome, categoria=CATEGORIAS.get(k, "Outros"),
                          tags="genérico studio")
        db.add(it)
        db.flush()
        nivel, politica = _nivel_generico(k)
        db.add(VersaoCatalogo(item_id=it.id, versao=1, status="PUBLICADA", modelo_base=f"generico:{k}", lx=dims[0], ly=dims[1], lz=dims[2],
                              politica=politica, nivel=nivel, licenca_id=lic.id, origem="PROPRIA", autor="Grupo IJP",
                              publicada_em=_agora()))
    db.flush()


def _item(db: Session, ctx, item_id: int) -> ItemCatalogo:
    it = db.get(ItemCatalogo, item_id)
    if it is None or it.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Item do catálogo não encontrado")
    return it


def _versao(db: Session, ctx, vid: int) -> tuple[VersaoCatalogo, ItemCatalogo]:
    v = db.get(VersaoCatalogo, vid)
    if v is None:
        raise HTTPException(404, "Versão não encontrada")
    return v, _item(db, ctx, v.item_id)


def _rascunho(v: VersaoCatalogo) -> None:
    if v.status != "RASCUNHO":
        raise RegraNegocio("Versão publicada não se altera: crie uma nova versão")


def versao_out(db: Session, v: VersaoCatalogo) -> dict:
    lic = db.get(LicencaStudio, v.licenca_id) if v.licenca_id else None
    return {"id": v.id, "versao": v.versao, "status": v.status, "modelo_base": v.modelo_base, "dimensoes_mm": [v.lx, v.ly, v.lz],
            "politica": v.politica, "nivel": v.nivel, "unidade_origem": v.unidade_origem,
            "medidas_origem": json.loads(v.medidas_origem) if v.medidas_origem else None, "origem": v.origem,
            "licenca": {"id": lic.id, "nome": lic.nome, "uso_comercial": lic.uso_comercial, "atribuicao": lic.texto_atribuicao} if lic else None,
            "fonte_url": v.fonte_url, "autor": v.autor, "relatorio": json.loads(v.relatorio) if v.relatorio else None,
            "tem_arquivo": bool(v.arquivo_chave), "tem_miniatura": bool(v.miniatura_chave), "arquivo_mb": round((v.arquivo_tamanho or 0) / 1e6, 2),
            "publicada_em": v.publicada_em, "modelo_ref": f"catalogo:{v.item_id}@{v.versao}"}


def item_out(db: Session, it: ItemCatalogo, todas: bool = False) -> dict:
    vs = list(db.scalars(select(VersaoCatalogo).where(VersaoCatalogo.item_id == it.id).order_by(VersaoCatalogo.versao.desc())))
    pub = next((v for v in vs if v.status == "PUBLICADA"), None)
    rasc = next((v for v in vs if v.status == "RASCUNHO"), None)
    out = {"id": it.id, "chave": it.chave, "nome": it.nome, "categoria": it.categoria, "tags": it.tags, "sku": it.sku,
           "fabricante": it.fabricante, "publicada": versao_out(db, pub) if pub else None, "rascunho": versao_out(db, rasc) if rasc else None,
           "n_versoes": len(vs)}
    if todas:
        out["versoes"] = [versao_out(db, v) for v in vs]
    return out


def resolver(db: Session, modelo: str) -> VersaoCatalogo | None:
    """'catalogo:{item}@{versao}' → a versão exata (para a cena)."""
    m = re.fullmatch(r"catalogo:(\d+)@(\d+)", modelo or "")
    if not m:
        return None
    return db.scalar(select(VersaoCatalogo).where(VersaoCatalogo.item_id == int(m.group(1)), VersaoCatalogo.versao == int(m.group(2))))


# ---- API -------------------------------------------------------------------------------------------------------------

router = APIRouter(prefix="/studio", tags=["Studio: catálogo 3D"])
LER = perm("STU_CATALOGO", "consultar")
INCLUIR = perm("STU_CATALOGO", "incluir")
ALTERAR = perm("STU_CATALOGO", "alterar")
PUBLICAR = perm("STU_CATALOGO", "publicar")


def _erro(fn):
    try:
        return fn()
    except RegraNegocio as e:
        raise HTTPException(422, str(e))


@router.get("/catalogo")
def buscar(busca: str = "", categoria: str = "", nivel: str = "", ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    semear_genericos(db, ctx.coligada.id)
    db.commit()
    q = select(ItemCatalogo).where(ItemCatalogo.coligada_id == ctx.coligada.id)
    if busca.strip():
        t = f"%{busca.strip()}%"
        q = q.where(ItemCatalogo.nome.ilike(t) | ItemCatalogo.tags.ilike(t) | ItemCatalogo.sku.ilike(t) | ItemCatalogo.categoria.ilike(t))
    if categoria:
        q = q.where(ItemCatalogo.categoria.ilike(f"{categoria}%"))
    gerir = ctx.pode("STU_CATALOGO", "alterar")
    out = []
    for it in db.scalars(q.order_by(ItemCatalogo.categoria, ItemCatalogo.nome).limit(500)):
        o = item_out(db, it)
        if not o["publicada"] and not gerir:
            continue  # rascunho só para quem cuida do catálogo
        if nivel and (o["publicada"] or o["rascunho"] or {}).get("nivel") != nivel:
            continue
        out.append(o)
    return out


@router.get("/catalogo/{item_id}")
def ver(item_id: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    return item_out(db, _item(db, ctx, item_id), todas=True)


class ItemIn(BaseModel):
    nome: str = Field(min_length=2, max_length=150)
    categoria: str = Field(default="Outros", max_length=120)
    tags: str | None = Field(default=None, max_length=300)
    sku: str | None = Field(default=None, max_length=60)
    fabricante: str | None = Field(default=None, max_length=120)
    modelo_base: str = Field(max_length=60)
    dimensoes_mm: list[float] | None = None


@router.post("/catalogo", status_code=201)
def criar(dados: ItemIn, ctx: Contexto = Depends(INCLUIR), db: Session = Depends(get_db)):
    """Item novo a partir de um modelo genérico (ex.: uma geladeira genérica com outras medidas e outro nome)."""
    k = M.chave_modelo(dados.modelo_base)
    if not k:
        raise HTTPException(422, "Escolha um modelo genérico do Studio como base")
    dims = dados.dimensoes_mm or M.MODELOS[k][1]
    if len(dims) != 3 or any(not (0 < x <= 100_000) for x in dims):
        raise HTTPException(422, "Medidas inválidas")
    chave = re.sub(r"[^a-z0-9]+", "-", dados.nome.lower()).strip("-")[:60] or "item"
    n = db.scalar(select(func.count()).select_from(ItemCatalogo).where(ItemCatalogo.coligada_id == ctx.coligada.id, ItemCatalogo.chave.like(f"{chave}%")))
    it = ItemCatalogo(coligada_id=ctx.coligada.id, chave=f"{chave}-{n + 1}" if n else chave, nome=dados.nome.strip(), categoria=dados.categoria,
                      tags=dados.tags, sku=dados.sku, fabricante=dados.fabricante, criado_por_id=ctx.usuario.id)
    db.add(it)
    db.flush()
    nivel, politica = _nivel_generico(k)
    db.add(VersaoCatalogo(item_id=it.id, versao=1, status="RASCUNHO", modelo_base=f"generico:{k}", lx=dims[0], ly=dims[1], lz=dims[2],
                          politica=politica, nivel=nivel, origem="PROPRIA"))
    db.commit()
    return item_out(db, it, todas=True)


@router.post("/catalogo/importar", status_code=201)
def importar(arquivo: UploadFile = File(...), nome: str = Form(...), categoria: str = Form("Outros"), origem: str = Form("IMPORTADA"),
             fonte_url: str = Form(""), autor: str = Form(""), fabricante: str = Form(""),
             ctx: Contexto = Depends(INCLUIR), db: Session = Depends(get_db)):
    """Importa um .glb como rascunho: confere, lê as medidas e sugere a unidade (confirme antes de publicar)."""
    dados = arquivo.file.read(ARQUIVO_MAX_MB * 1024 * 1024 + 1)
    rel = _erro(lambda: analisar_glb(dados))
    if origem not in ("IMPORTADA", "FABRICANTE", "PROPRIA"):
        raise HTTPException(422, "Origem: IMPORTADA, FABRICANTE ou PROPRIA")
    nome = nome.strip()[:150]
    if len(nome) < 2:
        raise HTTPException(422, "Dê um nome ao modelo")
    sha = hashlib.sha256(dados).hexdigest()
    chave_arq = f"catalogo/{arm.chave_para(ctx.coligada.id, sha)}"
    arm.destino().gravar(chave_arq, dados, "model/gltf-binary")
    base = re.sub(r"[^a-z0-9]+", "-", nome.lower()).strip("-")[:60] or "modelo"
    n = db.scalar(select(func.count()).select_from(ItemCatalogo).where(ItemCatalogo.coligada_id == ctx.coligada.id, ItemCatalogo.chave.like(f"{base}%")))
    it = ItemCatalogo(coligada_id=ctx.coligada.id, chave=f"{base}-{n + 1}" if n else base, nome=nome, categoria=categoria[:120] or "Outros",
                      fabricante=fabricante[:120] or None, criado_por_id=ctx.usuario.id, tags="importado")
    db.add(it)
    db.flush()
    u = rel["unidade_sugerida"]
    dims = rel["previa_mm"][u]
    db.add(VersaoCatalogo(item_id=it.id, versao=1, status="RASCUNHO", modelo_base="arquivo", arquivo_chave=chave_arq, arquivo_sha256=sha,
                          arquivo_tamanho=len(dados), lx=dims[0], ly=dims[1], lz=dims[2], politica="FIXO" if origem == "FABRICANTE" else "UNIFORME",
                          nivel="ESTATICO" if rel["monobloco"] else "CONFIGURAVEL", unidade_origem=u,
                          medidas_origem=json.dumps(rel["medidas_brutas"]), origem=origem, fonte_url=fonte_url[:300] or None,
                          autor=autor[:120] or None, relatorio=json.dumps(rel, ensure_ascii=False)))
    db.commit()
    return item_out(db, it, todas=True)


class VersaoIn(BaseModel):
    unidade_origem: str | None = Field(default=None, pattern="^(m|cm|mm)$")
    dimensoes_mm: list[float] | None = None
    licenca_id: int | None = None
    fonte_url: str | None = Field(default=None, max_length=300)
    autor: str | None = Field(default=None, max_length=120)
    politica: str | None = Field(default=None, pattern="^(FIXO|UNIFORME|PARAMETRICO)$")
    nome: str | None = Field(default=None, min_length=2, max_length=150)
    categoria: str | None = Field(default=None, max_length=120)


@router.put("/catalogo/versoes/{vid}")
def editar_versao(vid: int, dados: VersaoIn, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    v, it = _versao(db, ctx, vid)
    _erro(lambda: _rascunho(v))
    if dados.unidade_origem:
        if not v.medidas_origem:
            raise HTTPException(422, "Só modelos importados têm unidade de origem")
        brutas = json.loads(v.medidas_origem)
        v.unidade_origem = dados.unidade_origem
        v.lx, v.ly, v.lz = [round(x * FATOR_MM[dados.unidade_origem], 1) for x in brutas]
    if dados.dimensoes_mm is not None:
        if len(dados.dimensoes_mm) != 3 or any(not (0 < x <= 100_000) for x in dados.dimensoes_mm):
            raise HTTPException(422, "Medidas inválidas")
        v.lx, v.ly, v.lz = dados.dimensoes_mm
    if dados.licenca_id is not None:
        lic = db.get(LicencaStudio, dados.licenca_id)
        if lic is None or lic.coligada_id != ctx.coligada.id:
            raise HTTPException(422, "Licença não encontrada")
        v.licenca_id = lic.id
    for campo in ("fonte_url", "autor", "politica"):
        if getattr(dados, campo) is not None:
            setattr(v, campo, getattr(dados, campo) or None)
    if dados.nome:
        it.nome = dados.nome.strip()
    if dados.categoria:
        it.categoria = dados.categoria.strip()
    db.commit()
    return item_out(db, it, todas=True)


@router.post("/catalogo/versoes/{vid}/publicar")
def publicar(vid: int, ctx: Contexto = Depends(PUBLICAR), db: Session = Depends(get_db)):
    v, it = _versao(db, ctx, vid)
    _erro(lambda: _rascunho(v))
    lic = db.get(LicencaStudio, v.licenca_id) if v.licenca_id else None
    if lic is None:
        raise HTTPException(422, "Registre a licença do modelo antes de publicar (fonte e direitos de uso)")
    if not lic.uso_comercial:
        raise HTTPException(422, f"A licença '{lic.nome}' não permite uso comercial: o modelo não pode ir para o catálogo")
    if v.modelo_base == "arquivo" and not v.arquivo_chave:
        raise HTTPException(422, "Versão sem arquivo do modelo")
    if v.origem != "PROPRIA" and not (v.fonte_url or v.autor):
        raise HTTPException(422, "Informe a fonte (endereço) ou o autor do modelo importado")
    v.status, v.publicada_em, v.publicada_por_id = "PUBLICADA", _agora(), ctx.usuario.id
    # a versão publicada anterior continua valendo para os projetos que a usam; a busca mostra a mais nova
    db.commit()
    return item_out(db, it, todas=True)


@router.post("/catalogo/versoes/{vid}/retirar")
def retirar(vid: int, ctx: Contexto = Depends(PUBLICAR), db: Session = Depends(get_db)):
    v, it = _versao(db, ctx, vid)
    if v.status != "PUBLICADA":
        raise HTTPException(422, "Só versão publicada sai do catálogo")
    v.status = "RETIRADA"
    db.commit()
    return item_out(db, it, todas=True)


@router.post("/catalogo/{item_id}/nova-versao", status_code=201)
def nova_versao(item_id: int, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    it = _item(db, ctx, item_id)
    vs = list(db.scalars(select(VersaoCatalogo).where(VersaoCatalogo.item_id == it.id).order_by(VersaoCatalogo.versao.desc())))
    if any(v.status == "RASCUNHO" for v in vs):
        raise HTTPException(422, "Já existe uma versão em rascunho")
    b = vs[0]
    db.add(VersaoCatalogo(item_id=it.id, versao=b.versao + 1, status="RASCUNHO", modelo_base=b.modelo_base, arquivo_chave=b.arquivo_chave,
                          arquivo_sha256=b.arquivo_sha256, arquivo_tamanho=b.arquivo_tamanho, miniatura_chave=b.miniatura_chave,
                          lx=b.lx, ly=b.ly, lz=b.lz, politica=b.politica, nivel=b.nivel, unidade_origem=b.unidade_origem,
                          medidas_origem=b.medidas_origem, licenca_id=b.licenca_id, fonte_url=b.fonte_url, autor=b.autor,
                          origem=b.origem, relatorio=b.relatorio))
    db.commit()
    return item_out(db, it, todas=True)


def _entregar(chave: str, mime: str, nome: str):
    dest = arm.destino()
    if isinstance(dest, arm.S3):
        return RedirectResponse(dest.url(chave, 300), status_code=302)
    if not dest.existe(chave):
        raise HTTPException(404, "Arquivo não encontrado no armazenamento")
    return FileResponse(dest.caminho(chave), media_type=mime, filename=nome)


@router.get("/catalogo/versoes/{vid}/arquivo")
def arquivo(vid: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    v, it = _versao(db, ctx, vid)
    if not v.arquivo_chave:
        raise HTTPException(404, "Esta versão não tem arquivo (modelo genérico)")
    return _entregar(v.arquivo_chave, "model/gltf-binary", f"{it.chave}-v{v.versao}.glb")


@router.post("/catalogo/versoes/{vid}/miniatura")
def enviar_miniatura(vid: int, imagem: UploadFile = File(...), ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    """Miniatura gerada pela tela (prévia). Não muda o modelo, então vale também para versão publicada."""
    v, it = _versao(db, ctx, vid)
    dados = imagem.file.read(MINIATURA_MAX_KB * 1024 + 1)
    if len(dados) > MINIATURA_MAX_KB * 1024:
        raise HTTPException(422, "Miniatura grande demais")
    if not (dados[:8] == b"\x89PNG\r\n\x1a\n" or dados[:3] == b"\xff\xd8\xff"):
        raise HTTPException(422, "Miniatura deve ser PNG ou JPEG")
    sha = hashlib.sha256(dados).hexdigest()
    chave = f"catalogo/miniaturas/{arm.chave_para(ctx.coligada.id, sha)}"
    arm.destino().gravar(chave, dados, "image/png" if dados[:4] == b"\x89PNG" else "image/jpeg")
    v.miniatura_chave = chave
    db.commit()
    return item_out(db, it, todas=True)


@router.get("/catalogo/versoes/{vid}/miniatura")
def miniatura(vid: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    v, it = _versao(db, ctx, vid)
    if not v.miniatura_chave:
        raise HTTPException(404, "Sem miniatura")
    dest = arm.destino()
    if isinstance(dest, arm.S3):
        return RedirectResponse(dest.url(v.miniatura_chave, 900), status_code=302)
    dados = dest.ler(v.miniatura_chave)
    return Response(dados, media_type="image/png" if dados[:4] == b"\x89PNG" else "image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


class LicencaIn(BaseModel):
    nome: str = Field(min_length=2, max_length=120)
    url: str | None = Field(default=None, max_length=300)
    uso_comercial: bool = False
    redistribuicao: bool = False
    atribuicao_obrigatoria: bool = False
    texto_atribuicao: str | None = Field(default=None, max_length=300)


@router.get("/licencas")
def licencas(ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    _licenca_propria(db, ctx.coligada.id)
    db.commit()
    return [{"id": x.id, "nome": x.nome, "url": x.url, "uso_comercial": x.uso_comercial, "redistribuicao": x.redistribuicao,
             "atribuicao_obrigatoria": x.atribuicao_obrigatoria, "texto_atribuicao": x.texto_atribuicao}
            for x in db.scalars(select(LicencaStudio).where(LicencaStudio.coligada_id == ctx.coligada.id).order_by(LicencaStudio.nome))]


@router.post("/licencas", status_code=201)
def nova_licenca(dados: LicencaIn, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    if db.scalar(select(LicencaStudio).where(LicencaStudio.coligada_id == ctx.coligada.id, LicencaStudio.nome == dados.nome.strip())):
        raise HTTPException(422, "Já existe uma licença com esse nome")
    lic = LicencaStudio(coligada_id=ctx.coligada.id, **{**dados.model_dump(), "nome": dados.nome.strip()})
    db.add(lic)
    db.commit()
    return {"id": lic.id, "nome": lic.nome}
