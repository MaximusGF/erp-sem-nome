#!/bin/bash
# claude-2 — instala o que o simple_trainer.py do gsplat usa, SEM trocar o torch da máquina.
# O examples/requirements.txt fixa torch==2.9.1: instalado como está, rebaixaria o torch e
# inutilizaria o gsplat recém-compilado. Aqui o torch e o torchvision atuais ficam travados e os
# pacotes que compilam CUDA à parte (fused-bilagrid, ppisp) ficam de fora: são opcionais.
set -x
rm -f /content/requisitos.ok /content/requisitos.erro
falhou() { echo "FALHOU: $1"; touch /content/requisitos.erro; exit 1; }
cd /content/gsplat/examples || falhou pasta
pip freeze | grep -iE '^(torch|torchvision|torchaudio)==' > /content/trava_torch.txt
cat /content/trava_torch.txt
grep -vE '^(torch|torchvision|nvidia-ncore)([=<>]|$)|fused-bilagrid|ppisp|^#|^$' requirements.txt > /content/req_sem_torch.txt
cat /content/req_sem_torch.txt
pip install -q -c /content/trava_torch.txt -r /content/req_sem_torch.txt || falhou requisitos
pip freeze | grep -iE '^(torch|torchvision|torchaudio)==' | diff - /content/trava_torch.txt || falhou "torch foi trocado"
python -c "import gsplat, torch, tyro, viser, nerfview, torchmetrics, pycolmap; print('ok', gsplat.__version__, torch.__version__)" || falhou importacao
touch /content/requisitos.ok
echo FIM
