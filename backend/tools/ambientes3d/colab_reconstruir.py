"""claude-2 — Reconstrução no Colab sem interação (mesmas etapas do reconstruir_colab.ipynb).
Entrada: /content/cena/bruto/images/*.jpg
Saída: /content/ambiente.ply, /content/ambiente.spz (compactado, é o que se envia ao ERP) e /content/relatorio_reconstrucao.json
Uso na máquina (com o spz.py também em /content): nohup python /content/colab_reconstruir.py [passos] > /content/log_reconstruir.txt 2>&1 &
"""
import glob
import json
import os
import shutil
import struct
import subprocess
import sys
import time

import numpy as np

CENA = "/content/cena"
B = CENA + "/bruto"
PASSOS = int(sys.argv[1]) if len(sys.argv) > 1 else 15000
rel = {"inicio": time.strftime("%Y-%m-%d %H:%M:%S"), "etapas": []}


def salvar():
    json.dump(rel, open("/content/relatorio_reconstrucao.json", "w"), ensure_ascii=False, indent=1)


def rodar(nome, *a):
    t = time.time()
    print(">>", nome, flush=True)
    r = subprocess.run(a, capture_output=True, text=True)
    rel["etapas"].append({"etapa": nome, "segundos": round(time.time() - t), "ok": r.returncode == 0})
    salvar()
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-4000:], flush=True)
        rel["erro"] = f"{nome}: {r.stderr[-1500:]}"
        salvar()
        open("/content/reconstruir.erro", "w").close()
        sys.exit(1)
    return r


for f in ("/content/reconstruir.ok", "/content/reconstruir.erro"):
    if os.path.exists(f):
        os.remove(f)
imgs = sorted(os.listdir(B + "/images"))
rel["imagens"] = len(imgs)
print(len(imgs), "imagens", flush=True)
for p in (B + "/db.db", B + "/sparse", CENA + "/pronto", "/content/resultado"):
    shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else (os.path.exists(p) and os.remove(p))
rodar("colmap_caracteristicas", "colmap", "feature_extractor", "--database_path", B + "/db.db", "--image_path", B + "/images",
      "--ImageReader.single_camera", "1", "--ImageReader.camera_model", "OPENCV", "--SiftExtraction.use_gpu", "0")
rodar("colmap_correspondencias", "colmap", "sequential_matcher", "--database_path", B + "/db.db", "--SiftMatching.use_gpu", "0",
      "--SequentialMatching.overlap", "20", "--SequentialMatching.quadratic_overlap", "1")
os.makedirs(B + "/sparse", exist_ok=True)
rodar("colmap_reconstrucao", "colmap", "mapper", "--database_path", B + "/db.db", "--image_path", B + "/images",
      "--output_path", B + "/sparse")
modelos = sorted(os.listdir(B + "/sparse"))
# fica o maior modelo (às vezes o COLMAP divide a cena em pedaços)
def registradas(pasta):
    with open(pasta + "/images.bin", "rb") as f:
        return struct.unpack("<Q", f.read(8))[0]
maior = max(modelos, key=lambda m: registradas(f"{B}/sparse/{m}"))
rel["modelos"] = {m: registradas(f"{B}/sparse/{m}") for m in modelos}
rodar("colmap_sem_distorcao", "colmap", "image_undistorter", "--image_path", B + "/images", "--input_path", f"{B}/sparse/{maior}",
      "--output_path", CENA + "/pronto", "--output_type", "COLMAP")
os.makedirs(CENA + "/pronto/sparse/0", exist_ok=True)
for f in ("cameras.bin", "images.bin", "points3D.bin"):
    shutil.move(f"{CENA}/pronto/sparse/{f}", f"{CENA}/pronto/sparse/0/{f}")
rel["registradas"] = registradas(CENA + "/pronto/sparse/0")
print(f"{rel['registradas']} de {len(imgs)} fotos com posição", flush=True)
salvar()
rodar("treino_gsplat", "python", "/content/gsplat/examples/simple_trainer.py", "default", "--data_dir", CENA + "/pronto",
      "--data_factor", "1", "--result_dir", "/content/resultado", "--max_steps", str(PASSOS), "--disable_viewer",
      # mede a qualidade também no último passo (o padrão só mede em 7.000 e 30.000)
      "--eval_steps", *sorted({str(min(7000, PASSOS)), str(PASSOS)}, key=int),
      "--save_steps", str(PASSOS))
rel["qualidade"] = {os.path.basename(f): json.load(open(f)) for f in sorted(glob.glob("/content/resultado/stats/val_step*.json"))}
import torch  # noqa: E402
ck = sorted(glob.glob("/content/resultado/ckpts/*.pt"), key=os.path.getmtime)[-1]
sp = {k: v.detach().cpu().float().numpy() for k, v in torch.load(ck, map_location="cpu", weights_only=False)["splats"].items()}
n = sp["means"].shape[0]
q = sp["quats"] / np.linalg.norm(sp["quats"], axis=1, keepdims=True)
f_dc = sp["sh0"].reshape(n, 3)
f_rest = sp["shN"].transpose(0, 2, 1).reshape(n, -1) if "shN" in sp else np.zeros((n, 0), np.float32)
campos = ["x", "y", "z", "nx", "ny", "nz"] + [f"f_dc_{i}" for i in range(3)] + [f"f_rest_{i}" for i in range(f_rest.shape[1])] \
    + ["opacity"] + [f"scale_{i}" for i in range(3)] + [f"rot_{i}" for i in range(4)]
dados = np.concatenate([sp["means"], np.zeros((n, 3), np.float32), f_dc, f_rest, sp["opacities"].reshape(n, 1), sp["scales"], q],
                       axis=1).astype("<f4")
cab = "ply\nformat binary_little_endian 1.0\nelement vertex %d\n" % n + "".join(f"property float {c}\n" for c in campos) + "end_header\n"
with open("/content/ambiente.ply", "wb") as f:
    f.write(cab.encode())
    f.write(dados.tobytes())
rel["gaussianas"] = n
rel["mb"] = round(os.path.getsize("/content/ambiente.ply") / 1e6, 1)
# versão compactada (.spz, ~12x menor) para o ERP; o spz.py vai junto para /content
try:
    sys.path.insert(0, "/content")
    import spz  # noqa: E402
    rel["spz"] = spz.compactar("/content/ambiente.ply", "/content/ambiente.spz", verificar=True)
except Exception as e:  # sem o .spz o .ply continua valendo
    rel["spz_erro"] = str(e)[:500]
rel["fim"] = time.strftime("%Y-%m-%d %H:%M:%S")
salvar()
open("/content/reconstruir.ok", "w").close()
print("FIM", json.dumps(rel, ensure_ascii=False)[:3000], flush=True)
