#!/bin/bash
# claude-2 — instala no Colab o que a reconstrução usa (COLMAP, gsplat) e, se pedido, baixa a cena pública de teste.
# Roda em segundo plano: o andamento fica em /content/log_instalar.txt e o fim em /content/instalar.ok|.erro
set -x
cd /content
rm -f /content/instalar.ok /content/instalar.erro
falhou() { echo "FALHOU: $1"; touch /content/instalar.erro; exit 1; }
command -v colmap > /dev/null || { apt-get -qq update && apt-get -qq install -y colmap > /dev/null; } || falhou colmap
colmap -h | head -2
[ -d /content/gsplat ] || git clone -q https://github.com/nerfstudio-project/gsplat.git /content/gsplat || falhou clone
cd /content/gsplat && git submodule update --init --recursive -q && git log -1 --format="%h %ad %s" --date=short
pip install -q ninja
TORCH_CUDA_ARCH_LIST="7.5" MAX_JOBS=1 pip install -v --no-build-isolation . > /content/log_gsplat_build.txt 2>&1 || { tail -60 /content/log_gsplat_build.txt; falhou gsplat; }
# examples/requirements.txt fixa torch==2.9.1: instalado como está, trocaria o torch e quebraria o gsplat
# recém-compilado. Trava o torch atual e deixa de fora os opcionais que compilam CUDA (fused-bilagrid, ppisp).
pip freeze | grep -iE '^(torch|torchvision|torchaudio)==' > /content/trava_torch.txt
grep -vE '^(torch|torchvision|nvidia-ncore)([=<>]|$)|fused-bilagrid|ppisp|^#|^$' examples/requirements.txt > /content/req_sem_torch.txt
pip install -q -c /content/trava_torch.txt -r /content/req_sem_torch.txt || falhou requisitos
python -c "import gsplat, torch; print('gsplat', gsplat.__version__, 'torch', torch.__version__)"
if [ "$1" = "teste" ]; then
  cd /content
  [ -f 360_v2.zip ] || wget -q https://storage.googleapis.com/gresearch/refraw360/360_v2.zip || falhou download
  rm -rf /content/teste && mkdir -p /content/teste && unzip -q 360_v2.zip 'room/images_4/*' -d /content/teste || falhou unzip
  mkdir -p /content/cena/bruto/images
  i=0; for f in $(ls /content/teste/room/images_4 | sort); do
    if [ $((i % 2)) -eq 0 ]; then cp "/content/teste/room/images_4/$f" "/content/cena/bruto/images/img_$(printf %04d $((i/2+1))).jpg"; fi
    i=$((i+1)); done
  ls /content/cena/bruto/images | wc -l
fi
touch /content/instalar.ok
echo FIM
