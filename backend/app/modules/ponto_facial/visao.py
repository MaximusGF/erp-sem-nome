"""Ponto facial (claude-2) — visão computacional no SERVIDOR com OpenCV.

- YuNet (face_detection_yunet_2023mar, MIT): acha o rosto e 5 pontos (olhos, nariz, cantos da boca).
- SFace (face_recognition_sface_2021dec, int8, Apache-2.0): vetor de 128 números do rosto alinhado.
- MiniFASNet V2 + V1SE (Silent-Face-Anti-Spoofing, Apache-2.0): prova de vida PASSIVA nas fotos de frente — a chance
  de o rosto ser real (e não foto impressa ou tela). Média dos dois modelos, como no projeto original.

O aparelho (tablet ou celular) só envia fotos JPEG pequenas; o reconhecimento é todo aqui, então o vetor do rosto não
pode ser forjado no navegador. No aparelho roda só um detector leve (MediaPipe) para guiar a pessoa e fotografar na hora
certa — ele não decide nada.
O OpenCV é importado só quando usado (os testes de regra trocam `analisar` por um simulador).
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

PASTA = Path(__file__).parent / "modelos"
YUNET = PASTA / "face_detection_yunet_2023mar.onnx"
SFACE = PASTA / "face_recognition_sface_2021dec_int8.onnx"
ANTIFRAUDE = ((PASTA / "minifasnet_v2.onnx", 2.7), (PASTA / "minifasnet_v1se.onnx", 4.0))  # (modelo, escala do recorte)
FRONTAL = 0.22  # só as fotos de frente passam pela prova de vida passiva (o mesmo corte do service)
VERSAO = "opencv-yunet2023mar-sface2021dec-int8"
LADO_MAXIMO = 960  # imagens maiores são reduzidas antes da detecção

_trava = threading.Lock()
_modelos: tuple | None = None


@dataclass
class Analise:
    giro: float          # deslocamento do nariz em relação ao meio dos olhos (em distâncias entre os olhos);
    #                      positivo = a pessoa virou para a ESQUERDA dela (imagem crua, sem espelhar)
    vetor: list[float]   # 128 números, norma 1
    largura: float       # largura do rosto ÷ largura da imagem
    rostos: int          # quantos rostos havia na imagem (vale o maior)
    confianca: float
    real: float | None = None  # prova de vida passiva (0 a 1); só nas fotos de frente


def _carregar():
    global _modelos
    if _modelos is None:
        import cv2
        try:
            cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
        except Exception:  # noqa: BLE001 — só silencia avisos do OpenCV
            pass
        det = cv2.FaceDetectorYN.create(str(YUNET), "", (320, 320), 0.8, 0.3, 50)
        rec = cv2.FaceRecognizerSF.create(str(SFACE), "")
        fas = [(cv2.dnn.readNetFromONNX(str(m)), e) for m, e in ANTIFRAUDE if m.exists()]
        _modelos = (det, rec, fas)
    return _modelos


def _recorte(img, caixa, escala: float, lado: int = 80):
    """Recorte ampliado em volta do rosto (o MiniFASNet olha também o entorno: borda de papel, moldura de tela)."""
    import cv2
    H, W = img.shape[:2]
    x, y, w, h = (float(v) for v in caixa)
    escala = min((H - 1) / max(h, 1), (W - 1) / max(w, 1), escala)
    cx, cy, nw, nh = x + w / 2, y + h / 2, w * escala, h * escala
    x1, y1 = max(0, int(cx - nw / 2)), max(0, int(cy - nh / 2))
    x2, y2 = min(W - 1, int(cx + nw / 2)), min(H - 1, int(cy + nh / 2))
    return cv2.resize(img[y1:y2 + 1, x1:x2 + 1], (lado, lado))


def _real(img, caixa, fas) -> float | None:
    import numpy as np
    if not fas:
        return None
    soma = np.zeros(3, dtype=np.float64)
    for rede, escala in fas:
        rede.setInput(_recorte(img, caixa, escala).astype(np.float32).transpose(2, 0, 1)[None])
        z = rede.forward().flatten().astype(np.float64)
        e = np.exp(z - z.max())
        soma += e / e.sum()
    return float(soma[1] / len(fas))  # índice 1 = rosto real


def disponivel() -> bool:
    try:
        import cv2  # noqa: F401
    except ImportError:
        return False
    return YUNET.exists() and SFACE.exists()


def analisar(jpeg: bytes) -> Analise | None:
    """Rosto principal da foto (o maior). None se não houver rosto ou a imagem não abrir."""
    import cv2
    import numpy as np
    img = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return None
    h, w = img.shape[:2]
    if max(h, w) > LADO_MAXIMO:
        f = LADO_MAXIMO / max(h, w)
        img = cv2.resize(img, (int(w * f), int(h * f)))
        h, w = img.shape[:2]
    with _trava:  # os objetos do OpenCV não são seguros para uso simultâneo
        det, rec, fas = _carregar()
        det.setInputSize((w, h))
        _, faces = det.detect(img)
        if faces is None or len(faces) == 0:
            return None
        rosto = max(faces, key=lambda x: float(x[2] * x[3]))
        p = rosto[4:14].reshape(5, 2)
        olhos = float(np.linalg.norm(p[1] - p[0])) or 1.0
        giro = float((p[2][0] - (p[0][0] + p[1][0]) / 2) / olhos)
        vetor = rec.feature(rec.alignCrop(img, rosto)).flatten()
        real = _real(img, rosto[:4], fas) if abs(giro) < FRONTAL else None
    vetor = vetor / (np.linalg.norm(vetor) or 1.0)
    return Analise(giro=giro, vetor=[float(x) for x in vetor], largura=float(rosto[2]) / w, rostos=len(faces),
                   confianca=float(rosto[14]), real=real)
