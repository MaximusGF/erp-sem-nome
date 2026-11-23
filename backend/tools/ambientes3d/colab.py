"""claude-2 — Cliente mínimo da Colab API (v1beta) + Jupyter: liga uma máquina com GPU na conta do usuário, envia
arquivos, executa código e baixa resultados. Sem segredo gravado: o token vem do gcloud (Application Default
Credentials com o escopo do Colab) a cada chamada.

Uso:
  python colab.py specs                          máquinas que a conta pode usar
  python colab.py ligar [T4]                     cria (ou reaproveita) a máquina e grava o estado em .colab_estado.json
  python colab.py executar "codigo" [--tempo 600]
  python colab.py executar-arquivo script.py [--tempo 600]
  python colab.py enviar local.zip /content/captura.zip
  python colab.py baixar /content/ambiente.ply local.ply
  python colab.py desligar
Projeto de cota: variável COLAB_PROJETO (padrão turing-valve-512919-j5, "erp-ijp").
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

import httpx
import websockets

API = "https://colaboratory.googleapis.com"
PROJETO = os.getenv("COLAB_PROJETO", "turing-valve-512919-j5")
ESTADO = Path(__file__).with_name(".colab_estado.json")
PEDACO = 8 * 1024 * 1024


def _remoto(caminho: str) -> str:
    """O Git Bash do Windows troca /content/x por C:/Program Files/Git/content/x: desfaz a troca."""
    import re
    m = re.match(r"^[A-Za-z]:/.*?/Git(/.*)$", caminho.replace("\\", "/"))
    return m.group(1) if m else caminho


def _token() -> str:
    gcloud = shutil.which("gcloud") or shutil.which("gcloud.cmd")
    r = subprocess.run([gcloud, "auth", "application-default", "print-access-token"], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("Sem credencial do Google: rode `gcloud auth application-default login` com o escopo do Colab")
    return r.stdout.strip()


def _api(metodo: str, caminho: str, **kw):
    h = {"Authorization": f"Bearer {_token()}", "x-goog-user-project": PROJETO}
    r = httpx.request(metodo, f"{API}/{caminho}", headers=h, timeout=60, **kw)
    if r.status_code >= 400:
        raise SystemExit(f"Colab API {r.status_code}: {r.text[:800]}")
    return r.json() if r.text else {}


def specs():
    return _api("GET", "v1beta/runtimespecs")["runtimeSpecs"]


def ligar(acelerador: str = "T4") -> dict:
    existentes = _api("GET", "v1beta/runtimes").get("runtimes", [])
    rt = next((r for r in existentes if r.get("runtimeSpec", {}).get("accelerator") == acelerador), None)
    if rt is None:
        spec = next(s["key"] for s in specs() if s.get("eligible") and s["key"]["accelerator"] == acelerador)
        op = _api("POST", "v1beta/runtimes", params={"requestId": str(uuid.uuid4())}, json={"runtimeSpec": spec})
        while not op.get("done"):
            time.sleep(5)
            op = _api("GET", f"v1/{op['name']}")
        if "error" in op:
            raise SystemExit(f"Não ligou: {json.dumps(op['error'], ensure_ascii=False)[:800]}")
        rt = op["response"]
    rt = _api("GET", f"v1beta/{rt['name']}")  # conexão com token novo
    ESTADO.write_text(json.dumps({"name": rt["name"]}), encoding="utf-8")
    return rt


def _conexao() -> tuple[str, dict]:
    if not ESTADO.exists():
        raise SystemExit("Nenhuma máquina ligada: rode `python colab.py ligar`")
    rt = _api("GET", f"v1beta/{json.loads(ESTADO.read_text())['name']}")
    ci = rt["connectionInfo"]
    return ci["url"].rstrip("/"), {"X-Colab-Runtime-Proxy-Token": ci["token"]}


def _kernel(url: str, h: dict) -> str:
    ks = httpx.get(f"{url}/api/kernels", headers=h, timeout=60).json()
    if ks:
        return ks[0]["id"]
    return httpx.post(f"{url}/api/kernels", headers=h, json={"name": "python3"}, timeout=120).json()["id"]


async def _executar(codigo: str, tempo: float) -> int:
    url, h = _conexao()
    kid = _kernel(url, h)
    ws_url = url.replace("https://", "wss://") + f"/api/kernels/{kid}/channels?session_id={uuid.uuid4().hex}"
    msg_id = uuid.uuid4().hex
    pedido = {"header": {"msg_id": msg_id, "username": "erp", "session": uuid.uuid4().hex, "msg_type": "execute_request",
                         "version": "5.3"}, "parent_header": {}, "metadata": {}, "channel": "shell",
              "content": {"code": codigo, "silent": False, "store_history": False, "user_expressions": {},
                          "allow_stdin": False, "stop_on_error": True}, "buffers": []}
    erro = 0
    async with websockets.connect(ws_url, additional_headers=h, max_size=None, ping_interval=20) as ws:
        await ws.send(json.dumps(pedido))
        fim = time.time() + tempo
        while time.time() < fim:
            try:
                m = json.loads(await asyncio.wait_for(ws.recv(), timeout=max(1, fim - time.time())))
            except asyncio.TimeoutError:
                break
            except websockets.exceptions.ConnectionClosed:
                print("(conexão encerrada pelo Colab; a execução segue na máquina)")
                return erro
            if m.get("parent_header", {}).get("msg_id") != msg_id:
                continue
            t, c = m["msg_type"], m.get("content", {})
            if t == "stream":
                sys.stdout.write(c.get("text", "")); sys.stdout.flush()
            elif t in ("execute_result", "display_data"):
                print(c.get("data", {}).get("text/plain", ""))
            elif t == "error":
                erro = 1
                print(f"ERRO {c.get('ename')}: {c.get('evalue')}")
                print("\n".join(c.get("traceback", []))[-3000:])
            elif t == "status" and c.get("execution_state") == "idle":
                return erro
        print(f"\n(tempo de espera de {tempo:.0f}s esgotado; a execução pode continuar na máquina)")
        return 2


def executar(codigo: str, tempo: float = 600) -> int:
    return asyncio.run(_executar(codigo, tempo))


def enviar(local: str, remoto: str) -> None:
    """Envia pela API de arquivos do Jupyter, em pedaços (chunk), e confere o tamanho na máquina no fim."""
    url, h = _conexao()
    remoto = _remoto(remoto)
    caminho = remoto.lstrip("/")  # a raiz do servidor Jupyter do Colab é "/"
    dados = Path(local).read_bytes()
    total = max(1, (len(dados) + PEDACO - 1) // PEDACO)
    for k in range(total):
        parte = dados[k * PEDACO:(k + 1) * PEDACO]
        corpo = {"type": "file", "format": "base64", "name": Path(remoto).name, "path": caminho,
                 "content": base64.b64encode(parte).decode()}
        if total > 1:  # 1 cria, 2..n acrescentam, -1 acrescenta o último e fecha
            corpo["chunk"] = -1 if k == total - 1 else k + 1
        r = httpx.put(f"{url}/api/contents/{caminho}", headers=h, json=corpo, timeout=300)
        if r.status_code >= 400:
            raise SystemExit(f"Falha no envio ({r.status_code}): {r.text[:500]}")
        print(f"enviado {min((k + 1) * PEDACO, len(dados)) / 1e6:.1f} de {len(dados) / 1e6:.1f} MB")
    info = httpx.get(f"{url}/api/contents/{caminho}", headers=h, params={"content": 0}, timeout=60).json()
    if info.get("size") != len(dados):
        raise SystemExit(f"Envio incompleto: {info.get('size')} de {len(dados)} bytes")


def baixar(remoto: str, local: str) -> None:
    url, h = _conexao()
    caminho = _remoto(remoto).lstrip("/")
    with httpx.stream("GET", f"{url}/files/{caminho}", headers=h, timeout=None) as r:
        if r.status_code != 200:
            raise SystemExit(f"Download falhou ({r.status_code})")
        with open(local, "wb") as f:
            for parte in r.iter_bytes():
                f.write(parte)
    print(f"baixado {os.path.getsize(local) / 1e6:.1f} MB em {local}")


def interromper() -> None:
    """Interrompe o que o kernel estiver executando (os comandos seguintes ficam na fila atrás dele)."""
    url, h = _conexao()
    r = httpx.post(f"{url}/api/kernels/{_kernel(url, h)}/interrupt", headers=h, timeout=60)
    print("kernel interrompido" if r.status_code < 400 else f"falha ao interromper ({r.status_code})")


def desligar() -> None:
    if ESTADO.exists():
        _api("DELETE", f"v1beta/{json.loads(ESTADO.read_text())['name']}")
        ESTADO.unlink()
    print("máquina desligada")


if __name__ == "__main__":
    a = sys.argv[1:]
    tempo = float(a[a.index("--tempo") + 1]) if "--tempo" in a else 600
    if a and a[0] == "specs":
        print(json.dumps([s for s in specs() if s.get("eligible")], indent=1))
    elif a and a[0] == "ligar":
        rt = ligar(a[1] if len(a) > 1 else "T4")
        print("ligada:", rt["name"], rt.get("runtimeSpec"))
    elif a and a[0] == "executar":
        sys.exit(executar(a[1], tempo))
    elif a and a[0] == "executar-arquivo":
        sys.exit(executar(Path(a[1]).read_text(encoding="utf-8"), tempo))
    elif a and a[0] == "enviar":
        enviar(a[1], a[2])
    elif a and a[0] == "baixar":
        baixar(a[1], a[2])
    elif a and a[0] == "interromper":
        interromper()
    elif a and a[0] == "desligar":
        desligar()
    else:
        print(__doc__)
