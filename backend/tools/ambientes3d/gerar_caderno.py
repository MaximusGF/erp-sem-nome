# claude-2 — gera o reconstruir_colab.ipynb (caderno manual do Colab). Uso: python gerar_caderno.py reconstruir_colab.ipynb
import json
import pathlib
import sys

# o compactador vai dentro do caderno (célula %%writefile), lido do arquivo ao lado do caderno
SPZ = (pathlib.Path(sys.argv[1]).parent / "spz.py").read_text(encoding="utf-8")
md =lambda s: {"cell_type": "markdown", "metadata": {}, "source": s.strip("\n").splitlines(True)}
code = lambda s: {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n").splitlines(True)}
cells = [
md(r"""
# IJP — Reconstrução fotorrealista de um ambiente (Gaussian Splatting)

Caderno gratuito para o **Google Colab** (placa NVIDIA T4 emprestada). Recebe o `captura.zip` gerado pelo
`verificar_captura.py` e devolve o arquivo `ambiente.ply`, que o ERP abre na tela de Ambientes 3D.

**Antes de começar:** menu *Ambiente de execução › Alterar o tipo de ambiente de execução › T4 GPU*.
Depois, *Ambiente de execução › Executar tudo* e acompanhe. Tempo total: cerca de 40 a 80 minutos.

Ferramentas (licenças que permitem uso comercial): COLMAP (BSD, posições das câmeras) e gsplat
(Apache 2.0, treino do Gaussian Splatting). **Não** usa o código original do Inria, que proíbe uso comercial.

Use só ambientes sem dados pessoais (showroom, escritório). A casa de um cliente não sobe para o Colab.
"""),
md("## 1. Placa de vídeo"),
code(r"""
!nvidia-smi --query-gpu=name,memory.total --format=csv || echo "SEM GPU: troque o tipo de ambiente de execução para T4 GPU"
"""),
md("## 2. Enviar o captura.zip"),
code(r"""
import os, zipfile, shutil
from google.colab import files
CENA = '/content/cena'
shutil.rmtree(CENA, ignore_errors=True); os.makedirs(CENA)
enviado = files.upload()                       # escolha o captura.zip
nome = next(iter(enviado))
with zipfile.ZipFile(nome) as z: z.extractall(CENA + '/bruto')
imgs = sorted(os.listdir(CENA + '/bruto/images'))
print(len(imgs), 'imagens recebidas')
assert len(imgs) >= 40, 'Poucas imagens: refaça a captura'
"""),
md("## 3. Instalar COLMAP e gsplat (o gsplat compila na primeira vez: cerca de 2 horas na máquina gratuita)\n"
   "A máquina gratuita tem 12 GB de memória: a compilação roda um arquivo por vez (MAX_JOBS=1) para não ser interrompida por falta de memória. "
   "As dependências dos exemplos são instaladas com o torch travado, para o pip não trocar a versão e quebrar o que foi compilado."),
code(r"""
!apt-get -qq update > /dev/null && apt-get -qq install -y colmap > /dev/null && colmap -h | head -2
!git clone -q --recursive https://github.com/nerfstudio-project/gsplat.git /content/gsplat
%cd /content/gsplat
!pip -q install ninja && TORCH_CUDA_ARCH_LIST="7.5" MAX_JOBS=1 pip -q install --no-build-isolation .
!pip freeze | grep -iE '^(torch|torchvision|torchaudio)==' > /content/trava_torch.txt
!grep -vE '^(torch|torchvision|nvidia-ncore)([=<>]|$)|fused-bilagrid|ppisp|^#|^$' examples/requirements.txt > /content/req_sem_torch.txt
!pip -q install -c /content/trava_torch.txt -r /content/req_sem_torch.txt
%cd /content
"""),
md("## 4. Posição de cada foto (COLMAP)"),
code(r"""
import subprocess, time, struct
def rodar(*a):
    t = time.time(); r = subprocess.run(a, capture_output=True, text=True)
    print(a[1], f'{time.time()-t:.0f}s', 'OK' if r.returncode == 0 else 'FALHOU')
    if r.returncode: print(r.stderr[-3000:]); raise SystemExit(1)
B = CENA + '/bruto'
rodar('colmap', 'feature_extractor', '--database_path', B + '/db.db', '--image_path', B + '/images',
      '--ImageReader.single_camera', '1', '--ImageReader.camera_model', 'OPENCV', '--SiftExtraction.use_gpu', '0')
rodar('colmap', 'sequential_matcher', '--database_path', B + '/db.db', '--SiftMatching.use_gpu', '0',
      '--SequentialMatching.overlap', '20', '--SequentialMatching.quadratic_overlap', '1')
os.makedirs(B + '/sparse', exist_ok=True)
rodar('colmap', 'mapper', '--database_path', B + '/db.db', '--image_path', B + '/images', '--output_path', B + '/sparse')
print('modelos reconstruídos:', sorted(os.listdir(B + '/sparse')))
# fotos sem distorção (câmera PINHOLE), no formato que o gsplat lê
rodar('colmap', 'image_undistorter', '--image_path', B + '/images', '--input_path', B + '/sparse/0',
      '--output_path', CENA + '/pronto', '--output_type', 'COLMAP')
os.makedirs(CENA + '/pronto/sparse/0', exist_ok=True)
for f in ('cameras.bin', 'images.bin', 'points3D.bin'):
    shutil.move(f'{CENA}/pronto/sparse/{f}', f'{CENA}/pronto/sparse/0/{f}')
with open(CENA + '/pronto/sparse/0/images.bin', 'rb') as f: registradas = struct.unpack('<Q', f.read(8))[0]
print(f'{registradas} de {len(imgs)} fotos com posição encontrada')
if registradas < 0.7 * len(imgs):
    print('ATENÇÃO: muitas fotos sem posição. Se o resultado ficar ruim, refaça a captura com mais sobreposição.')
"""),
md("## 5. Treinar o Gaussian Splatting (cerca de 20 a 40 min)\nA cada 8 fotos, uma fica de fora do treino para medir a qualidade em pontos de vista novos (PSNR, SSIM, LPIPS)."),
code(r"""
!cd /content/gsplat && python examples/simple_trainer.py default --data_dir /content/cena/pronto --data_factor 1 \
    --result_dir /content/resultado --max_steps 15000 --disable_viewer --eval_steps 7000 15000 --save_steps 15000 2>&1 | tail -25
"""),
md("## 6. Qualidade medida nas fotos que ficaram fora do treino"),
code(r"""
import glob, json
for f in sorted(glob.glob('/content/resultado/stats/val_step*.json')):
    print(os.path.basename(f), json.load(open(f)))
print('Referência aproximada: PSNR acima de 25 e SSIM acima de 0,85 costumam parecer foto; LPIPS: quanto menor, melhor.')
"""),
md("## 7. Gerar o ambiente.ply e baixar"),
code(r"""
import numpy as np, torch
ck = sorted(glob.glob('/content/resultado/ckpts/*.pt'), key=os.path.getmtime)[-1]
sp = {k: v.detach().cpu().float().numpy() for k, v in torch.load(ck, map_location='cpu', weights_only=False)['splats'].items()}
n = sp['means'].shape[0]
q = sp['quats'] / np.linalg.norm(sp['quats'], axis=1, keepdims=True)
f_dc = sp['sh0'].reshape(n, 3)
f_rest = sp['shN'].transpose(0, 2, 1).reshape(n, -1) if 'shN' in sp else np.zeros((n, 0), np.float32)
campos = ['x', 'y', 'z', 'nx', 'ny', 'nz'] + [f'f_dc_{i}' for i in range(3)] + [f'f_rest_{i}' for i in range(f_rest.shape[1])] \
    + ['opacity'] + [f'scale_{i}' for i in range(3)] + [f'rot_{i}' for i in range(4)]
dados = np.concatenate([sp['means'], np.zeros((n, 3), np.float32), f_dc, f_rest, sp['opacities'].reshape(n, 1),
                        sp['scales'], q], axis=1).astype('<f4')
cab = 'ply\nformat binary_little_endian 1.0\nelement vertex %d\n' % n + ''.join(f'property float {c}\n' for c in campos) + 'end_header\n'
with open('/content/ambiente.ply', 'wb') as f:
    f.write(cab.encode()); f.write(dados.tobytes())
print(f'{n:,} gaussianas, {os.path.getsize("/content/ambiente.ply")/1e6:.0f} MB')
"""),
md("## 8. Compactar (.spz, cerca de 12 vezes menor) e baixar\nO `.spz` é o que se envia ao ERP: abre em segundos, inclusive no celular. O `.ply` fica como original."),
code("%%writefile /content/spz.py\n" + SPZ),
code(r"""
import sys; sys.path.insert(0, '/content')
import spz
print(spz.compactar('/content/ambiente.ply', '/content/ambiente.spz', verificar=True))
files.download('/content/ambiente.spz')
"""),
md(r"Envie o `ambiente.spz` na aba **Captura** do ambiente no ERP. Se alguma etapa falhar, copie a mensagem de erro e mande."),
]
nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
                                  "kernelspec": {"name": "python3", "display_name": "Python 3"}}, "nbformat": 4, "nbformat_minor": 0}
open(sys.argv[1], "w", encoding="utf-8").write(json.dumps(nb, ensure_ascii=False, indent=1))
print("ok", len(cells), "células")
