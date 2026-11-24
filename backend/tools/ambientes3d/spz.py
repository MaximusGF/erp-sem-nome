"""claude-2 — Compacta uma captura Gaussian Splatting (.ply padrão do 3DGS) no formato SPZ (Niantic, licença MIT).

O SPZ guarda cada gaussiana em ~64 bytes em vez de ~248 e ainda passa por gzip: uma sala de 218 MB vira
algo perto de 15 a 40 MB, o que torna a captura viável no celular do cliente. O visualizador do ERP (Spark)
lê .ply e .spz.

Formato (versão 3, a mais lida pelos visualizadores): tudo dentro de um gzip;
  cabeçalho de 16 bytes: magic "NGSP", versão, número de pontos, grau SH, bits fracionários, flags, reservado
  blocos na ordem: posições (3 x 24 bits, ponto fixo 1/4096), alfas (1 byte), cores DC (3 bytes),
  escalas log (3 bytes), rotações (4 bytes, "smallest three"), SH de ordem superior (3 bytes por coeficiente).
As fórmulas de quantização seguem o código de referência (nianticlabs/spz, load-spz.cc).

Os eixos são gravados como estão no .ply (sem converter RDF -> RUB): assim o mesmo alinhamento salvo no ERP
serve para o .ply e para o .spz da mesma captura.

Uso:  python spz.py entrada.ply saida.spz [--opacidade-min 0.004] [--conferir] [--sem-limpeza]
(por padrão tira as manchas soltas: veja limpar_manchas)
Requer numpy (Colab ou o Python do sistema; o backend não precisa: ele só guarda o arquivo).
"""
from __future__ import annotations

import gzip
import struct
import sys
from pathlib import Path

import numpy as np

MAGIC = 0x5053474E  # "NGSP"
VERSAO = 3
BITS_FRAC = 12
ESCALA_COR = 0.15
RAIZ_1_2 = 0.7071067811865476
DIM_SH = {0: 0, 1: 3, 2: 8, 3: 15, 4: 24}


def _arred(x):
    """Arredonda metade para longe do zero, como std::round (o round do numpy é o 'do banqueiro')."""
    return np.sign(x) * np.floor(np.abs(x) + 0.5)


def _u8(x):
    return np.clip(_arred(x), 0, 255).astype(np.uint8)


def ler_ply(caminho: str | Path) -> dict:
    with open(caminho, "rb") as f:
        cab = b""
        while not cab.endswith(b"end_header\n"):
            linha = f.readline()
            if not linha:
                raise ValueError("Cabeçalho PLY incompleto")
            cab += linha
        linhas = cab.decode("ascii", "replace").splitlines()
        if "format binary_little_endian 1.0" not in linhas:
            raise ValueError("Só PLY binário little-endian é aceito")
        n = next(int(l.split()[-1]) for l in linhas if l.startswith("element vertex"))
        props = [l.split() for l in linhas if l.startswith("property")]
        if any(p[1] != "float" for p in props):
            raise ValueError("Todas as propriedades do PLY devem ser float")
        nomes = [p[-1] for p in props]
        dados = np.frombuffer(f.read(n * 4 * len(nomes)), dtype="<f4").reshape(n, len(nomes))
    col = {nome: i for i, nome in enumerate(nomes)}
    falta = [c for c in ("x", "y", "z", "f_dc_0", "opacity", "scale_0", "rot_0") if c not in col]
    if falta:
        raise ValueError(f"PLY sem os campos de Gaussian Splatting: {', '.join(falta)}")
    resto = sorted((c for c in nomes if c.startswith("f_rest_")), key=lambda c: int(c.split("_")[-1]))
    grau = next((g for g, d in DIM_SH.items() if d * 3 == len(resto)), None)
    if grau is None:
        raise ValueError(f"Quantidade de coeficientes SH inesperada: {len(resto)}")
    pega = lambda nomes_: dados[:, [col[c] for c in nomes_]].astype(np.float32)
    nac = DIM_SH[grau]
    sh = pega(resto).reshape(n, 3, nac).transpose(0, 2, 1) if nac else np.zeros((n, 0, 3), np.float32)  # canal-maior -> coeficiente-maior
    return {
        "posicoes": pega(["x", "y", "z"]),
        "opacidades": pega(["opacity"])[:, 0],          # logit
        "cores": pega(["f_dc_0", "f_dc_1", "f_dc_2"]),  # coeficiente DC
        "escalas": pega(["scale_0", "scale_1", "scale_2"]),  # log
        "rotacoes": pega(["rot_1", "rot_2", "rot_3", "rot_0"]),  # PLY guarda w primeiro; aqui fica xyzw
        "sh": sh,  # (n, nac, 3)
        "grau": grau,
    }


def filtrar(g: dict, opacidade_min: float) -> dict:
    """Descarta gaussianas quase transparentes (não aparecem na imagem) e as inválidas (NaN)."""
    alfa = 1 / (1 + np.exp(-g["opacidades"].astype(np.float64)))
    ok = alfa >= opacidade_min
    for k in ("posicoes", "cores", "escalas", "rotacoes"):
        ok &= np.isfinite(g[k]).all(axis=1)
    ok &= np.linalg.norm(g["rotacoes"], axis=1) > 0
    return {k: (v[ok] if isinstance(v, np.ndarray) else v) for k, v in g.items()}


def limpar_manchas(g: dict) -> tuple[dict, int]:
    """Tira as 'manchas soltas' (floaters): gaussianas grossas nas três direções, que o treino cria onde poucas fotos
    chegaram e que aparecem como borrões. Superfícies de verdade (parede, piso, tecido) viram gaussianas achatadas,
    finas em pelo menos uma direção. R = raio que contém 90% da cena, medido a partir do centro (mediana).
      - menor eixo maior que 1% de R: volume, não superfície;
      - maior eixo acima de 8% de R e quase transparente (opacidade < 0,3): névoa espalhada.
    Na sala de teste isso tira cerca de 0,5% das gaussianas."""
    pos = g["posicoes"].astype(np.float64)
    r = float(np.percentile(np.linalg.norm(pos - np.median(pos, axis=0), axis=1), 90)) or 1.0
    s = np.exp(g["escalas"].astype(np.float64))
    alfa = 1 / (1 + np.exp(-g["opacidades"].astype(np.float64)))
    mancha = (s.min(axis=1) > 0.01 * r) | ((s.max(axis=1) > 0.08 * r) & (alfa < 0.3))
    fica = ~mancha
    return {k: (v[fica] if isinstance(v, np.ndarray) else v) for k, v in g.items()}, int(mancha.sum())


def _rotacoes_v3(q: np.ndarray) -> np.ndarray:
    q = q / np.linalg.norm(q, axis=1, keepdims=True)
    n = len(q)
    maior = np.argmax(np.abs(q), axis=1)
    neg = q[np.arange(n), maior] < 0
    palavra = maior.astype(np.uint32)
    # os três componentes que não são o maior entram em ordem crescente de índice
    outros =np.array([[j for j in range(4) if j != m] for m in range(4)])[maior]  # (n, 3)
    for k in range(3):
        v = q[np.arange(n), outros[:, k]]
        bit_neg = ((v < 0) ^ neg).astype(np.uint32)
        mag = np.floor(511.0 * (np.abs(v) / RAIZ_1_2) + 0.5).astype(np.uint32)
        mag = np.minimum(mag, 511)
        palavra = (palavra << np.uint32(10)) | (bit_neg << np.uint32(9)) | mag
    return palavra.astype("<u4").view(np.uint8).reshape(n, 4)


def _sh(sh: np.ndarray) -> np.ndarray:
    n, nac, _ = sh.shape
    if nac == 0:
        return np.zeros((n, 0), np.uint8)
    q = _arred(sh * 128.0) + 128.0
    balde = np.where(np.arange(nac) < 3, 8, 16)[None, :, None]  # 5 bits no grau 1, 4 bits nos demais
    q = np.floor((q + balde // 2) / balde) * balde
    return np.clip(q, 0, 255).astype(np.uint8).reshape(n, nac * 3)


def gravar_spz(g: dict, caminho: str | Path, antialias: bool = False) -> int:
    n = len(g["posicoes"])
    fixo = _arred(g["posicoes"].astype(np.float64) * (1 << BITS_FRAC))
    if np.abs(fixo).max(initial=0) >= (1 << 23):
        raise ValueError("Cena maior que ±2048 unidades: o SPZ não comporta")
    fixo = fixo.astype(np.int64) & 0xFFFFFF
    pos = np.stack([fixo & 0xFF, (fixo >> 8) & 0xFF, (fixo >> 16) & 0xFF], axis=-1).astype(np.uint8).reshape(n, 9)
    alfa = _u8(1 / (1 + np.exp(-g["opacidades"].astype(np.float64))) * 255.0)
    cor = _u8(g["cores"] * (ESCALA_COR * 255.0) + 0.5 * 255.0)
    esc = _u8((g["escalas"] + 10.0) * 16.0)
    rot = _rotacoes_v3(g["rotacoes"].astype(np.float64))
    sh = _sh(g["sh"])
    cab = struct.pack("<IIIBBBB", MAGIC, VERSAO, n, g["grau"], BITS_FRAC, 1 if antialias else 0, 0)
    corpo = b"".join([cab, pos.tobytes(), alfa.tobytes(), cor.tobytes(), esc.tobytes(), rot.tobytes(), sh.tobytes()])
    dados = gzip.compress(corpo, compresslevel=9)
    Path(caminho).write_bytes(dados)
    return len(dados)


def ler_spz(caminho: str | Path) -> dict:
    """Decodifica (para conferir o que foi gravado)."""
    b = gzip.decompress(Path(caminho).read_bytes())
    magic, versao, n, grau, bits, flags, _ = struct.unpack_from("<IIIBBBB", b, 0)
    if magic != MAGIC or versao not in (2, 3):
        raise ValueError("Não é um SPZ versão 2 ou 3")
    o = 16
    def bloco(tam):
        nonlocal o
        v = np.frombuffer(b, np.uint8, n * tam, o).reshape(n, tam); o += n * tam
        return v
    p = bloco(9).reshape(n, 3, 3).astype(np.int64)
    fixo = p[..., 0] | (p[..., 1] << 8) | (p[..., 2] << 16)
    fixo = np.where(fixo & 0x800000, fixo - (1 << 24), fixo)
    alfa = bloco(1)[:, 0] / 255.0
    cor = (bloco(3) / 255.0 - 0.5) / ESCALA_COR
    esc = bloco(3) / 16.0 - 10.0
    if versao == 3:
        w = bloco(4).copy().view("<u4")[:, 0].astype(np.int64)
        maior = w >> 30
        q = np.zeros((n, 4))
        soma = np.zeros(n)
        outros = np.array([[j for j in range(4) if j != m] for m in range(4)])[maior]
        for k in (2, 1, 0):
            campo = w & 0x3FF; w >>= 10
            v = RAIZ_1_2 * (campo & 0x1FF) / 511.0 * np.where(campo & 0x200, -1, 1)
            q[np.arange(n), outros[:, k]] = v; soma += v * v
        q[np.arange(n), maior] = np.sqrt(np.maximum(0, 1 - soma))
    else:
        xyz = bloco(3) / 127.5 - 1
        q = np.concatenate([xyz, np.sqrt(np.maximum(0, 1 - (xyz ** 2).sum(1)))[:, None]], axis=1)
    nac = DIM_SH[grau]
    sh = ((bloco(nac * 3).astype(np.float64) - 128) / 128).reshape(n, nac, 3)
    return {"posicoes": fixo / (1 << bits), "alfa": alfa, "cores": cor, "escalas": esc, "rotacoes": q, "sh": sh, "grau": grau}


def conferir(g: dict, caminho: str | Path) -> dict:
    """Erro máximo de ida e volta, por atributo (rotação pelo ângulo entre quaternions, em graus)."""
    r = ler_spz(caminho)
    q0 = g["rotacoes"] / np.linalg.norm(g["rotacoes"], axis=1, keepdims=True)
    ang = np.degrees(2 * np.arccos(np.clip(np.abs((q0 * r["rotacoes"]).sum(1)), 0, 1)))
    alfa0 = 1 / (1 + np.exp(-g["opacidades"]))
    cor_ok = np.abs(g["cores"] * ESCALA_COR) < 0.5  # fora disso a cor satura de propósito
    return {
        "posicao_mm": float(np.abs(r["posicoes"] - g["posicoes"]).max() * 1000),
        "alfa": float(np.abs(r["alfa"] - alfa0).max()),
        "cor": float(np.abs(r["cores"] - g["cores"])[cor_ok].max(initial=0)),
        "escala_log": float(np.abs(r["escalas"] - np.clip(g["escalas"], -10, 5.9375)).max()),
        "rotacao_graus_p99": float(np.percentile(ang, 99)),
        "sh": float(np.abs(r["sh"] - np.clip(g["sh"], -1, 127 / 128)).max(initial=0)),
    }


def compactar(entrada: str | Path, saida: str | Path, opacidade_min: float = 0.004, verificar: bool = False,
              limpar: bool = True) -> dict:
    g = ler_ply(entrada)
    total = len(g["posicoes"])
    g = filtrar(g, opacidade_min)
    manchas = 0
    if limpar:
        g, manchas = limpar_manchas(g)
    tam = gravar_spz(g, saida)
    r = {"gaussianas": total, "mantidas": len(g["posicoes"]), "manchas_removidas": manchas,
         "mb_ply": round(Path(entrada).stat().st_size / 1e6, 1), "mb_spz": round(tam / 1e6, 1)}
    if verificar:
        r["erro_max"] = conferir(g, saida)
    return r


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        print(__doc__); sys.exit(1)
    minimo = float(a[a.index("--opacidade-min") + 1]) if "--opacidade-min" in a else 0.004
    print(compactar(a[0], a[1], minimo, "--conferir" in a, limpar="--sem-limpeza" not in a))
