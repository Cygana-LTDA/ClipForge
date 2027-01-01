"""Every face in a picture, found by a small neural network (YuNet, MIT, 232 KB). For footage that nobody prepared: cuts, many people, profiles.

face.py asks another question: where is THE presenter of a take, from skin colour or the Haar cascade of OpenCV. On a TV episode its skin colour
took legs, rocks and elbows for faces, and this network, on the same 15 pictures, found every visible face and no false one (01/01/2027).
Who uses face.py (the ad, the reframing, «Seguir a pessoa») stays with it.

    python -m media.face_net --download      # puts the model in its folder; the only thing that ever downloads it

The model is read from $CLIPFORGE_YUNET_MODEL or %USERPROFILE%\\.cache\\clipforge\\yunet, and only the pinned file runs.
"""
from __future__ import annotations

import hashlib
import os
import sys

import numpy as np

from media import weights

MODEL_NAME = "face_detection_yunet_2023mar.onnx"
MODEL_ENV = "CLIPFORGE_YUNET_MODEL"
MODEL_SHA256 = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
MODEL_URL = "https://huggingface.co/opencv/face_detection_yunet/resolve/main/" + MODEL_NAME
HOW_TO_INSTALL = r"Para instalar o modelo (232 KB, licença MIT): .venv\Scripts\python.exe -m media.face_net --download"
SIDE = 640          # the network takes only this size
SCORE = .6          # measured on the episode: no false face above it, no visible face below
SAME = .3           # two boxes that overlap more than this are one face
STRIDES = (8, 16, 32)


class FaceNet:
    """faces() takes an HxWx3 uint8 RGB picture and answers (score, left, top, right, bottom) in its pixels, the surest first."""

    def __init__(self, session=None):
        self.session = session or weights.session(checked_model())
        self.input = self.session.get_inputs()[0].name
        self.outputs = [o.name for o in self.session.get_outputs()]

    def faces(self, rgb: np.ndarray, score: float = SCORE) -> list[tuple[float, float, float, float, float]]:
        small, scale = fitted(rgb)
        h, w = small.shape[:2]
        pad = np.zeros((SIDE, SIDE, 3), np.float32)
        pad[:h, :w] = small[:, :, ::-1]                # the network was trained on BGR, 0 to 255
        out = dict(zip(self.outputs, self.session.run(None, {self.input: pad.transpose(2, 0, 1)[None]})))
        found = []
        for stride in STRIDES:
            sure = np.sqrt(np.clip(out[f"cls_{stride}"][0, :, 0], 0, 1) * np.clip(out[f"obj_{stride}"][0, :, 0], 0, 1))
            for i in np.flatnonzero(sure > score):
                row, column = divmod(int(i), SIDE // stride)
                dx, dy, dw, dh = (float(v) for v in out[f"bbox_{stride}"][0][i])
                cx, cy, bw, bh = (column + dx) * stride, (row + dy) * stride, np.exp(dw) * stride, np.exp(dh) * stride
                box = (max(0., cx - bw / 2), max(0., cy - bh / 2), min(float(w), cx + bw / 2), min(float(h), cy + bh / 2))
                if box[0] < box[2] and box[1] < box[3]:
                    found.append((float(sure[i]), *(float(v) / scale for v in box)))
        kept: list[tuple[float, float, float, float, float]] = []
        for one in sorted(found, reverse=True):
            if all(overlap(one, other) < SAME for other in kept):
                kept.append(one)
        return kept


def fitted(rgb: np.ndarray) -> tuple[np.ndarray, float]:
    """The picture as large as the network takes, by the nearest pixel: whoever calls already scaled the video."""
    h, w = rgb.shape[:2]
    scale = SIDE / max(h, w)
    if scale == 1:
        return rgb, 1.
    rows = np.minimum((np.arange(round(h * scale)) + .5) / scale, h - 1).astype(int)
    columns = np.minimum((np.arange(round(w * scale)) + .5) / scale, w - 1).astype(int)
    return rgb[rows[:, None], columns], scale


def overlap(a, b) -> float:
    both = max(0., min(a[3], b[3]) - max(a[1], b[1])) * max(0., min(a[4], b[4]) - max(a[2], b[2]))
    return both / ((a[3] - a[1]) * (a[4] - a[2]) + (b[3] - b[1]) * (b[4] - b[2]) - both)


def checked_model() -> bytes:
    """The bytes of the model, which are the tested ones or nothing: what is checked is what runs."""
    path, how = weights.locate([weights.folder("yunet")], MODEL_NAME, MODEL_ENV)
    if not path.is_file():
        raise weights.ModelMissing(f"modelo de rosto não encontrado em {path} ({how}). {HOW_TO_INSTALL}")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != MODEL_SHA256:
        raise weights.ModelUnknown(f"{path} não é o modelo de rosto testado (SHA-256 diferente). Apague o arquivo. {HOW_TO_INSTALL}")
    return data


if __name__ == "__main__":
    if sys.argv[1:] != ["--download"]:
        raise SystemExit(f"uso: python -m media.face_net --download   ({MODEL_URL}, {MODEL_NAME}, MIT)")
    print(weights.download(MODEL_URL, MODEL_SHA256, weights.folder("yunet") / MODEL_NAME, "de rosto (YuNet, MIT)"))
