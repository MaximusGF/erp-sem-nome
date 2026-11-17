"""Ponto facial (claude-2) — visão computacional no SERVIDOR com OpenCV.

- YuNet (face_detection_yunet_2023mar, MIT): acha o rosto e 5 pontos (olhos, nariz, cantos da boca).
- SFace (face_recognition_sface_2021dec, int8, Apache-2.0): vetor de 128 números do rosto alinhado.

O aparelho (tablet ou celular) só envia fotos JPEG pequenas; tudo é calculado aqui. Com isso o vetor do rosto não pode
ser forjado no navegador e o tablet não precisa baixar modelo nenhum (era o que deixava a batida lenta).
O OpenCV é importado só quando usado (os testes de regra trocam `analisar` por um simulador).
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

PASTA = Path(__file__).parent / "modelos"
YUNET = PASTA / "face_detection_yunet_2023mar.onnx"
SFACE = PASTA / "face_recognition_sface_2021dec_int8.onnx"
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
        _modelos = (det, rec)
    return _modelos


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
        det, rec = _carregar()
        det.setInputSize((w, h))
        _, faces = det.detect(img)
        if faces is None or len(faces) == 0:
            return None
        rosto = max(faces, key=lambda x: float(x[2] * x[3]))
        vetor = rec.feature(rec.alignCrop(img, rosto)).flatten()
    vetor = vetor / (np.linalg.norm(vetor) or 1.0)
    p = rosto[4:14].reshape(5, 2)
    olhos = float(np.linalg.norm(p[1] - p[0])) or 1.0
    giro = float((p[2][0] - (p[0][0] + p[1][0]) / 2) / olhos)
    return Analise(giro=giro, vetor=[float(x) for x in vetor], largura=float(rosto[2]) / w, rostos=len(faces),
                   confianca=float(rosto[14]))
