"""claude-2 — Ambientes 3D: confere a captura (vídeo ou fotos) ANTES de subir para a reconstrução e separa as
melhores imagens.

Uso:  python verificar_captura.py <vídeo ou pasta de fotos> [<mais vídeos>...] [--saida PASTA] [--fps 3]

Para cada janela de tempo do vídeo fica só o quadro mais nítido; quadros tremidos, escuros, estourados ou quase
iguais ao anterior saem. Gera na pasta de saída:
  imagens/            as imagens escolhidas (lado maior 1600 px), prontas para a reconstrução
  captura.zip         as mesmas imagens num zip, para subir no Colab/Kaggle
  relatorio.txt/json  o que foi aceito e recusado, e o que melhorar numa nova captura

Nada sai deste computador. Requer opencv-python e numpy.
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

import cv2
import numpy as np

LADO_MAIOR = 1600
EXT_FOTO = {".jpg", ".jpeg", ".png", ".heic", ".webp"}
EXT_VIDEO = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".3gp", ".webm"}


def _medir(img: np.ndarray) -> dict:
    cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = cinza.shape
    k = 800 / max(h, w)
    pequeno = cv2.resize(cinza, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA) if k < 1 else cinza
    nitidez = float(cv2.Laplacian(pequeno, cv2.CV_64F).var())
    brilho = float(pequeno.mean())
    estouro = float((pequeno >= 250).mean())
    escuro = float((pequeno <= 8).mean())
    miniatura = cv2.resize(pequeno, (64, 36), interpolation=cv2.INTER_AREA).astype(np.float32)
    return {"nitidez": nitidez, "brilho": brilho, "estouro": estouro, "escuro": escuro, "mini": miniatura}


def _reduzir(img: np.ndarray) -> np.ndarray:
    h, w = img.shape[:2]
    k = LADO_MAIOR / max(h, w)
    return cv2.resize(img, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA) if k < 1 else img


def candidatos_video(caminho: Path, fps: float):
    cap = cv2.VideoCapture(str(caminho))
    if not cap.isOpened():
        raise SystemExit(f"Não consegui abrir {caminho.name}. Se for HEVC do iPhone, grave em 'Mais compatível' "
                         "(Ajustes › Câmera › Formatos) ou exporte em H.264.")
    fps_video = cap.get(cv2.CAP_PROP_FPS) or 30.0
    resolucao = f"{int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))}x{int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))}"
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    janela = max(1, int(round(fps_video / fps)))  # uma imagem por janela: a mais nítida
    melhor, i = None, 0
    while True:
        ok, quadro = cap.read()
        if not ok:
            break
        m = _medir(quadro)
        if melhor is None or m["nitidez"] > melhor[1]["nitidez"]:
            melhor = (quadro, m, i / fps_video)
        i += 1
        if i % janela == 0 and melhor is not None:
            yield melhor
            melhor = None
    if melhor is not None:
        yield melhor
    cap.release()
    yield ("fim", {"duracao": (total or i) / fps_video, "fps": fps_video,
                   "resolucao": resolucao}, None)


def candidatos_fotos(pasta: Path):
    for f in sorted(p for p in pasta.iterdir() if p.suffix.lower() in EXT_FOTO):
        img = cv2.imread(str(f))
        if img is None:
            print(f"  aviso: não consegui ler {f.name} (HEIC? exporte em JPG)")
            continue
        yield img, _medir(img), f.name


def verificar(entradas: list[Path], saida: Path, fps: float) -> dict:
    pasta_img = saida / "imagens"
    pasta_img.mkdir(parents=True, exist_ok=True)
    for antigo in pasta_img.glob("*.jpg"):
        antigo.unlink()
    aceitas, recusas, videos = [], {"tremida": 0, "escura": 0, "estourada": 0, "repetida": 0}, []
    todas_nitidez, anterior = [], None
    brutos = []
    for e in entradas:
        if e.is_dir():
            brutos += [(img, m, f"{e.name}/{nome}") for img, m, nome in candidatos_fotos(e)]
        elif e.suffix.lower() in EXT_VIDEO:
            for img, m, t in candidatos_video(e, fps):
                if isinstance(img, str):
                    videos.append({"arquivo": e.name, **m})
                    continue
                brutos.append((img, m, f"{e.stem}@{t:06.1f}s"))
        else:
            raise SystemExit(f"Formato não reconhecido: {e}")
    if not brutos:
        raise SystemExit("Nenhuma imagem encontrada.")
    todas_nitidez = sorted(m["nitidez"] for _, m, _ in brutos)
    # nitidez relativa à própria captura (cada câmera e cada ambiente têm um nível): recusa o que estiver abaixo de
    # 45% da mediana — uma imagem tremida perde a maior parte dos detalhes finos
    corte = 0.45 * todas_nitidez[len(todas_nitidez) // 2]
    for img, m, nome in brutos:
        if m["escuro"] > 0.35 or m["brilho"] < 40:
            recusas["escura"] += 1
            continue
        if m["estouro"] > 0.25:
            recusas["estourada"] += 1
            continue
        if m["nitidez"] < corte:
            recusas["tremida"] += 1
            continue
        if anterior is not None and float(np.abs(m["mini"] - anterior).mean()) < 2.0:
            recusas["repetida"] += 1  # câmera parada: não acrescenta ponto de vista
            continue
        anterior = m["mini"]
        arquivo = f"img_{len(aceitas) + 1:04d}.jpg"
        cv2.imwrite(str(pasta_img / arquivo), _reduzir(img), [cv2.IMWRITE_JPEG_QUALITY, 92])
        aceitas.append({"arquivo": arquivo, "origem": nome, "nitidez": round(m["nitidez"], 1),
                        "brilho": round(m["brilho"], 1)})
    with zipfile.ZipFile(saida / "captura.zip", "w", zipfile.ZIP_STORED) as z:
        for a in aceitas:
            z.write(pasta_img / a["arquivo"], f"images/{a['arquivo']}")
    n = len(aceitas)
    conselhos = []
    if n < 60:
        conselhos.append(f"Poucas imagens boas ({n}). Para uma sala, o ideal é 120 a 250: grave mais devagar e por mais tempo.")
    if recusas["tremida"] > 0.3 * len(brutos):
        conselhos.append("Muitas imagens tremidas: ande mais devagar, segure o celular com as duas mãos e evite girar rápido.")
    if recusas["escura"] > 0.15 * len(brutos):
        conselhos.append("Muitas imagens escuras: acenda todas as luzes e abra as cortinas.")
    if recusas["estourada"] > 0.15 * len(brutos):
        conselhos.append("Muitas imagens estouradas: evite apontar direto para janelas com sol; trave a exposição no celular.")
    if recusas["repetida"] > 0.3 * len(brutos):
        conselhos.append("Muitas imagens repetidas: não pare no lugar; mantenha um passo lento e contínuo.")
    for v in videos:
        if v["duracao"] < 45:
            conselhos.append(f"{v['arquivo']}: {v['duracao']:.0f} s é pouco para um ambiente inteiro; grave de 1,5 a 3 minutos.")
    rel = {"entradas": [str(e) for e in entradas], "videos": videos, "analisadas": len(brutos), "aceitas": n,
           "recusadas": recusas, "corte_nitidez": round(corte, 1),
           "situacao": "BOA" if n >= 120 and not conselhos else ("ACEITAVEL" if n >= 60 else "REFAZER"),
           "conselhos": conselhos, "imagens": aceitas}
    (saida / "relatorio.json").write_text(json.dumps(rel, ensure_ascii=False, indent=2), encoding="utf-8")
    linhas = [f"Situação: {rel['situacao']}", f"Imagens analisadas: {len(brutos)} · aceitas: {n}",
              "Recusadas: " + ", ".join(f"{k} {v}" for k, v in recusas.items())]
    linhas += [f"Vídeo {v['arquivo']}: {v['duracao']:.0f} s, {v['resolucao']}, {v['fps']:.0f} fps" for v in videos]
    linhas += ["", "O que melhorar:"] + ([f"- {c}" for c in conselhos] or ["- Nada: pode subir o captura.zip."])
    (saida / "relatorio.txt").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print("\n".join(linhas))
    print(f"\nImagens em {pasta_img}\nZip para subir: {saida / 'captura.zip'}")
    return rel


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("entradas", nargs="+", type=Path)
    ap.add_argument("--saida", type=Path, default=None)
    ap.add_argument("--fps", type=float, default=3.0, help="imagens candidatas por segundo de vídeo (padrão 3)")
    a = ap.parse_args()
    saida = a.saida or a.entradas[0].with_name(a.entradas[0].stem + "_verificado")
    rel = verificar(a.entradas, saida, a.fps)
    sys.exit(0 if rel["situacao"] != "REFAZER" else 2)
