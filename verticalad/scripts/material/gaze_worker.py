"""Runs INSIDE the MediaPipe venv (gaze.py starts it): Face Landmarker over raw RGB frames.

Imports only the standard library, numpy and mediapipe, never the Skill's modules. argv: MODEL FRAMES
W H N SEEDX SEEDY (seed in pixels of the frame, or -1 -1). Prints ONE JSON line; MediaPipe's own logs
go to stderr."""
import json
import sys

import mediapipe as mp
import numpy as np


def main() -> None:
    model, path, w, h, n, sx, sy = sys.argv[1], sys.argv[2], *map(int, sys.argv[3:6]), *map(float, sys.argv[6:8])
    frames = np.fromfile(path, np.uint8).reshape(n, h, w, 3)
    vision = mp.tasks.vision
    options = vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=model), running_mode=vision.RunningMode.IMAGE,
        num_faces=4, output_face_blendshapes=True, output_facial_transformation_matrixes=True)
    out = []
    with vision.FaceLandmarker.create_from_options(options) as marker:
        for f in frames:
            r = marker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(f)))
            best = None
            for i, marks in enumerate(r.face_landmarks):
                x = np.array([p.x for p in marks]) * w
                y = np.array([p.y for p in marks]) * h
                # the presenter: the face nearest the known position, else the largest one
                rank = np.hypot(x.mean() - sx, y.mean() - sy) if sx >= 0 else -float(np.ptp(y))
                if best is None or rank < best[0]:
                    best = (rank, i)
            if best is None:
                out.append(None)
                continue
            i = best[1]
            shapes = {c.category_name: round(float(c.score), 4) for c in r.face_blendshapes[i]
                      if c.category_name.startswith(("eyeLook", "eyeBlink"))}
            out.append({"matrix": np.asarray(r.facial_transformation_matrixes[i], float).round(5).tolist(), "eyes": shapes})
    print(json.dumps({"mediapipe": mp.__version__, "frames": out}))


if __name__ == "__main__":
    main()
