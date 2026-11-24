"""claude-2 — Studio: render de versão congelada (etapa 5) e engenharia/fabricação (etapa 8) do aditivo.

Render: o pedido congela os nós da cena, a câmera e a luz naquele instante (T25: editar depois não muda o render);
o navegador de quem pediu desenha a imagem (o Railway não tem placa de vídeo) e devolve o arquivo, que vira
arquivo do projeto (finalidade RENDER). Só quem enxerga o projeto enxerga os renders (T28).

Engenharia: só para modelos tecnicamente homologados (fabricavel: balcão com gavetas e armário). Gera a lista de
peças (material, espessura, comprimento × largura, quantidade, fita de borda), ferragens, pedra e o plano de corte
em chapas; objetos de decoração e utensílios vão para uma lista de compra separada e nunca entram na lista de
corte (T33). Exemplo do aditivo: armário W = 1200, t = 18 → base e tampo com 1164 mm (entre as laterais).
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.seguranca.service import Contexto, perm
from app.modules.studio import cena as C
from app.modules.studio import modelos as M
from app.modules.studio.models import NoCena, RenderStudio
from app.modules.studio.service import _projeto, _revisao, guardar_arquivo, papel

router = APIRouter(prefix="/studio", tags=["Studio: render e engenharia"])
LER = perm("STU_PROJETOS", "consultar")
RENDER = perm("STU_ARQUIVOS", "incluir")
CHAPA = (2750.0, 1850.0)   # chapa padrão de MDF/HDF (mm)
SERRA = 4.0                # espessura do corte
REFILO = 10.0              # margem da borda da chapa


def _agora() -> datetime:
    return datetime.utcnow()


# ---- render -----------------------------------------------------------------------------------------------------

class RenderIn(BaseModel):
    nome: str = Field(default="Render", min_length=1, max_length=120)
    largura: int = Field(default=1920, ge=320, le=3840)
    altura: int = Field(default=1080, ge=240, le=2160)
    camera: dict


def _render_out(r: RenderStudio, com_cena: bool = False) -> dict:
    out = {"id": r.id, "nome": r.nome, "status": r.status, "largura": r.largura, "altura": r.altura, "versao_cena": r.versao_cena,
           "revisao_id": r.revisao_id, "arquivo_id": r.arquivo_id, "criado_em": r.criado_em, "concluido_em": r.concluido_em,
           "erro": r.erro, "hash_cena": r.hash_cena}
    if com_cena:
        out["cena"] = json.loads(r.cena)
        out["camera"] = json.loads(r.camera)
    return out


def _render(db: Session, ctx, rid: int) -> tuple[RenderStudio, object]:
    r = db.get(RenderStudio, rid)
    if r is None:
        raise HTTPException(404, "Render não encontrado")
    p = _projeto(db, ctx, r.projeto_id)  # 404 para quem não enxerga o projeto
    return r, p


@router.post("/revisoes/{rev_id}/renders", status_code=201)
def pedir_render(rev_id: int, dados: RenderIn, ctx: Contexto = Depends(RENDER), db: Session = Depends(get_db)):
    rev, p = _revisao(db, ctx, rev_id)
    if papel(db, ctx, p) == "VER":
        raise HTTPException(403, "Quem só vê o projeto não gera render")
    cam = dados.camera
    if not isinstance(cam.get("posicao"), list) or not isinstance(cam.get("alvo"), list):
        raise HTTPException(422, "Câmera inválida")
    nos = C.cena(db, rev)
    txt = json.dumps(nos, ensure_ascii=False, sort_keys=True, default=str)
    r = RenderStudio(projeto_id=p.id, revisao_id=rev.id, versao_cena=rev.versao_cena, nome=dados.nome.strip(), cena=txt,
                     camera=json.dumps({k: cam[k] for k in ("posicao", "alvo", "planta", "fov") if k in cam}),
                     largura=dados.largura, altura=dados.altura, hash_cena=hashlib.sha256(txt.encode()).hexdigest(),
                     solicitado_por_id=ctx.usuario.id)
    db.add(r)
    db.commit()
    return _render_out(r, com_cena=True)


@router.get("/projetos/{pid}/renders")
def listar_renders(pid: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    p = _projeto(db, ctx, pid)
    return [_render_out(r) for r in db.scalars(select(RenderStudio).where(RenderStudio.projeto_id == p.id).order_by(RenderStudio.id.desc()).limit(100))]


@router.get("/renders/{rid}")
def ver_render(rid: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    r, _ = _render(db, ctx, rid)
    return _render_out(r, com_cena=True)


@router.post("/renders/{rid}/resultado")
def resultado_render(rid: int, imagem: UploadFile = File(...), ctx: Contexto = Depends(RENDER), db: Session = Depends(get_db)):
    r, p = _render(db, ctx, rid)
    if r.status not in ("PENDENTE", "PROCESSANDO"):
        raise HTTPException(422, "Este render não está aguardando resultado")
    dados = imagem.file.read(15 * 1024 * 1024 + 1)
    if len(dados) > 15 * 1024 * 1024:
        raise HTTPException(422, "Imagem maior que 15 MB")
    if not (dados[:3] == b"\xff\xd8\xff" or dados[:8] == b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(422, "O resultado deve ser JPEG ou PNG")
    ext = "png" if dados[:4] == b"\x89PNG" else "jpg"
    try:
        f = guardar_arquivo(db, ctx, p, f"{r.nome} ({r.largura}x{r.altura}).{ext}", dados, f"image/{'png' if ext == 'png' else 'jpeg'}", "RENDER")
    except RegraNegocio as e:
        raise HTTPException(422, str(e))
    r.status, r.arquivo_id, r.concluido_em = "CONCLUIDO", f.id, _agora()
    db.commit()
    return _render_out(r)


@router.post("/renders/{rid}/cancelar")
def cancelar_render(rid: int, ctx: Contexto = Depends(RENDER), db: Session = Depends(get_db)):
    r, _ = _render(db, ctx, rid)
    if r.status in ("CONCLUIDO", "CANCELADO"):
        raise HTTPException(422, "Render já encerrado")
    r.status = "CANCELADO"
    db.commit()
    return _render_out(r)


# ---- engenharia ---------------------------------------------------------------------------------------------------

def _peca(nome, material, esp, a, b, qtd=1, fita=0.0, veio=False) -> dict:
    c, l = (a, b) if a >= b else (b, a)
    return {"peca": nome, "material": material, "espessura": esp, "comprimento": round(c, 1), "largura": round(l, 1), "qtd": qtd,
            "fita_mm": round(fita * qtd, 1), "area_m2": round(c * l * qtd / 1e6, 4), "veio": veio}


def _dobradicas(altura: float) -> int:
    return 2 if altura <= 900 else 3 if altura <= 1600 else 4 if altura <= 2200 else 5


def _corredica(prof: float) -> int:
    return int(max(250, min(550, math.floor(prof / 50) * 50)))


def _cor(n: NoCena, slot: str) -> str:
    m = json.loads(n.materiais or "{}").get(slot) or {}
    return m.get("cor") or ""


def engenharia_balcao(w, d, h, acabamento="", pedra=""):
    m = M.balcao_medidas(w, d, h)
    t, hc, rod, W, D = m["t"], m["hc"], m["rodape"], m["W"], m["D"]
    mdf, cx = f"MDF {t} mm laca{(' ' + acabamento) if acabamento else ''}", "MDF 12 mm madeira"
    pecas = [_peca("Lateral", mdf, t, hc, d, 2, fita=hc), _peca("Base", mdf, t, w - 2 * t, d, 1, fita=w - 2 * t),
             _peca("Fundo", "HDF 6 mm", 6, w - 2 * t, hc - rod), _peca("Rodapé", mdf, t, w - 2 * t, rod - t, 1, fita=w - 2 * t),
             _peca("Prateleira interna", mdf, t, w - 2 * t, d - 30, 1, fita=w - 2 * t)]
    ferr = []
    for i, zf, hg in m["gavetas"]:
        pecas += [_peca(f"Frente da gaveta {i}", mdf, t, w - 4, hg - 4, 1, fita=2 * (w - 4 + hg - 4)),
                  _peca(f"Lateral da caixa {i}", cx, 12, D, hg - 50, 2, fita=D), _peca(f"Frente/traseira da caixa {i}", cx, 12, W - 24, hg - 50, 2, fita=W - 24),
                  _peca(f"Fundo da gaveta {i}", "HDF 6 mm", 6, W, D)]
        ferr.append({"item": f"Corrediça telescópica {_corredica(D)} mm (par)", "qtd": 1})
    z0, z1 = m["porta"]
    alt_porta = z1 - z0 - 2
    pecas.append(_peca("Porta", mdf, t, w - 4, alt_porta, 1, fita=2 * (w - 4 + alt_porta)))
    ferr += [{"item": "Dobradiça de caneco 35 mm", "qtd": _dobradicas(alt_porta)}, {"item": "Puxador", "qtd": len(m["gavetas"]) + 1},
             {"item": "Pé regulável 100 mm", "qtd": 4}, {"item": "Suporte de prateleira", "qtd": 4}]
    pedras = [{"peca": "Tampo", "material": f"Pedra 30 mm{(' ' + pedra) if pedra else ''}", "comprimento": w + 20, "largura": d + 30, "qtd": 1}]
    return pecas, ferr, pedras


def engenharia_armario(w, d, h, acabamento=""):
    t, n = 18, (2 if w > 900 else 1)
    pw = (w - 4) / n
    mdf = f"MDF {t} mm laca{(' ' + acabamento) if acabamento else ''}"
    pecas = [_peca("Lateral", mdf, t, h, d, 2, fita=h), _peca("Base e tampo", mdf, t, w - 2 * t, d, 2, fita=w - 2 * t),
             _peca("Fundo", "HDF 6 mm", 6, w - 2 * t, h - 80), _peca("Rodapé", mdf, t, w - 2 * t, 80, 1, fita=w - 2 * t),
             _peca("Prateleira", mdf, t, w - 2 * t, d - 30, 3, fita=w - 2 * t), _peca("Porta", mdf, t, pw - 3, h - 84, n, fita=2 * (pw - 3 + h - 84))]
    ferr = [{"item": "Dobradiça de caneco 35 mm", "qtd": _dobradicas(h - 84) * n}, {"item": "Puxador", "qtd": n},
            {"item": "Suporte de prateleira", "qtd": 12}]
    return pecas, ferr, []


def plano_de_corte(pecas: list[dict]) -> list[dict]:
    """Prateleiras (guilhotina) em chapas de 2750 × 1850 com serra de 4 mm e refilo de 10 mm; peça pode girar
    (exceto as marcadas com veio). Agrupa por material."""
    W, H = CHAPA[0] - 2 * REFILO, CHAPA[1] - 2 * REFILO
    chapas: list[dict] = []
    por_mat: dict[str, list] = {}
    for p in pecas:
        for k in range(int(p["qtd"])):
            por_mat.setdefault(p["material"], []).append((p["peca"] + (f" ({k + 1})" if p["qtd"] > 1 else ""), p["comprimento"], p["largura"], p.get("veio")))
    for mat, lista in sorted(por_mat.items()):
        lista.sort(key=lambda x: (-max(x[1], x[2]), -min(x[1], x[2])))
        abertas: list[dict] = []
        for nome, c, l, veio in lista:
            if not ((c <= W and l <= H) or (not veio and l <= W and c <= H)):
                chapas.append({"material": mat, "erro": f"{nome} ({c:g} × {l:g}) não cabe na chapa"})
                continue
            colocada = False
            for ch in abertas:
                for f in ch["faixas"]:  # faixa: y, altura, x livre
                    for ww, hh, gir in ((c, l, False), (l, c, True)):
                        if gir and veio:
                            continue
                        if hh <= f["h"] and f["x"] + ww <= W:
                            ch["pecas"].append({"peca": nome, "x": round(f["x"] + REFILO, 1), "y": round(f["y"] + REFILO, 1), "w": ww, "h": hh, "girada": gir})
                            f["x"] += ww + SERRA
                            colocada = True
                            break
                    if colocada:
                        break
                if not colocada:  # faixa nova na mesma chapa (a peça deitada, maior lado no comprimento da chapa)
                    ww, hh, gir = (c, l, False) if c <= W else (l, c, True)
                    if ch["y"] + hh <= H:
                        ch["faixas"].append({"y": ch["y"], "h": hh, "x": ww + SERRA})
                        ch["pecas"].append({"peca": nome, "x": REFILO, "y": round(ch["y"] + REFILO, 1), "w": ww, "h": hh, "girada": gir})
                        ch["y"] += hh + SERRA
                        colocada = True
                if colocada:
                    break
            if not colocada:
                ww, hh, gir = (c, l, False) if c <= W else (l, c, True)
                ch = {"material": mat, "largura": CHAPA[0], "altura": CHAPA[1], "pecas": [{"peca": nome, "x": REFILO, "y": REFILO, "w": ww, "h": hh, "girada": gir}],
                      "faixas": [{"y": 0, "h": hh, "x": ww + SERRA}], "y": hh + SERRA}
                abertas.append(ch)
        for ch in abertas:
            area = sum(p["w"] * p["h"] for p in ch["pecas"])
            chapas.append({"material": mat, "largura": ch["largura"], "altura": ch["altura"], "pecas": ch["pecas"],
                           "aproveitamento": round(100 * area / (CHAPA[0] * CHAPA[1]), 1)})
    return chapas


def engenharia(db: Session, rev) -> dict:
    vivos = C._vivos(db, rev)
    mapa = {n.chave: n for n in vivos}
    moveis, decoracao, fabrica = [], {}, []
    for n in vivos:
        if n.tipo != "OBJETO":
            continue
        origem = C._props(n).get("origem_promob")
        if origem:  # módulo do pedido do Promob: quem fabrica é a fábrica; não entra na nossa lista de corte
            fabrica.append({"chave": n.chave, "nome": n.nome, "referencia": origem.get("referencia"), "medidas_mm": [n.lx, n.ly, n.lz]})
            continue
        defn = C._def(n)
        k = M.chave_modelo(n.modelo) or M.chave_modelo(defn.get("modelo_base") or "")
        if defn.get("fabricavel") and k in ("BALCAO", "ARMARIO", "APARADOR") and n.lx:
            if k == "BALCAO":
                pecas, ferr, pedras = engenharia_balcao(n.lx, n.ly, n.lz, _cor(n, "laca"), _cor(n, "pedra"))
            else:
                pecas, ferr, pedras = engenharia_armario(n.lx, n.ly, n.lz, _cor(n, "laca"))
            moveis.append({"chave": n.chave, "nome": n.nome, "modelo": k, "medidas_mm": [n.lx, n.ly, n.lz], "pecas": pecas, "ferragens": ferr, "pedra": pedras})
        else:
            dentro = mapa.get(n.pai_chave)
            chave = (n.nome, n.modelo or "")
            item = decoracao.setdefault(chave, {"item": n.nome, "modelo": n.modelo, "categoria": defn.get("categoria"), "qtd": 0, "onde": set()})
            item["qtd"] += 1
            if dentro is not None and dentro.tipo == "OBJETO":
                item["onde"].add(dentro.nome)
    todas = [p for m in moveis for p in m["pecas"]]
    ferr: dict[str, int] = {}
    for m in moveis:
        for f in m["ferragens"]:
            ferr[f["item"]] = ferr.get(f["item"], 0) + f["qtd"]
    area: dict[str, float] = {}
    for p in todas:
        area[p["material"]] = round(area.get(p["material"], 0) + p["area_m2"], 3)
    return {"moveis": moveis, "chapas": plano_de_corte(todas),
            "resumo": {"pecas": sum(p["qtd"] for p in todas), "fita_m": round(sum(p["fita_mm"] for p in todas) / 1000, 2),
                       "area_m2": area, "ferragens": [{"item": k, "qtd": v} for k, v in sorted(ferr.items())]},
            "decoracao": [{**v, "onde": sorted(v["onde"])} for v in sorted(decoracao.values(), key=lambda x: x["item"])],
            "fabrica": fabrica}


@router.get("/revisoes/{rev_id}/engenharia")
def ver_engenharia(rev_id: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    rev, _ = _revisao(db, ctx, rev_id)
    return engenharia(db, rev)


@router.get("/revisoes/{rev_id}/engenharia.csv")
def engenharia_csv(rev_id: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    rev, p = _revisao(db, ctx, rev_id)
    e = engenharia(db, rev)
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["Móvel", "Peça", "Material", "Espessura (mm)", "Comprimento (mm)", "Largura (mm)", "Quantidade", "Fita de borda (mm)"])
    for m in e["moveis"]:
        for x in m["pecas"]:
            w.writerow([m["nome"], x["peca"], x["material"], x["espessura"], f"{x['comprimento']:g}".replace(".", ","),
                        f"{x['largura']:g}".replace(".", ","), x["qtd"], f"{x['fita_mm']:g}".replace(".", ",")])
    return Response(("﻿" + out.getvalue()).encode("utf-8"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="lista-de-corte-{p.codigo}.csv"'})
