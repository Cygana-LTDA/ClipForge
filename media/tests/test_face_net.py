"""media/face_net.py with a made-up network: the model is never needed here."""
from types import SimpleNamespace

import numpy as np
import pytest

from media import face_net, weights


def test_a_face_comes_back_in_the_pixels_of_the_picture_and_no_model_says_how_to_install_it(monkeypatch, tmp_path):
    seen = {}

    def run(_, given):
        seen["picture"] = given["input"]
        out = {f"{kind}_{stride}": np.zeros((1, (640 // stride) ** 2, 4 if kind == "bbox" else 1), np.float32) for stride in face_net.STRIDES for kind in ("cls", "obj", "bbox")}
        # One face of 64 x 128 centred on (160, 320), seen by two neighbour cells, and a weak one that does not count.
        for row, column, sure in ((20, 10, .9), (20, 9, .8), (3, 3, .5)):
            at = row * 40 + column
            out["cls_16"][0, at], out["obj_16"][0, at] = sure, sure
            out["bbox_16"][0, at] = (160 / 16 - column, 320 / 16 - row, np.log(64 / 16), np.log(128 / 16))
        return [out[name] for name in names]
    names = [f"{kind}_{stride}" for kind in ("cls", "obj", "bbox") for stride in face_net.STRIDES]
    session = SimpleNamespace(run=run, get_inputs=lambda: [SimpleNamespace(name="input")], get_outputs=lambda: [SimpleNamespace(name=name) for name in names])
    picture = np.zeros((320, 180, 3), np.uint8)
    picture[..., 0] = 200                                       # red
    (sure, *box), = face_net.FaceNet(session).faces(picture)    # half the size the network takes
    assert sure == pytest.approx(.9) and box == pytest.approx([64, 128, 96, 192], abs=.01)
    assert seen["picture"].shape == (1, 3, 640, 640) and seen["picture"][0, :, 0, 0].tolist() == [0, 0, 200]     # BGR
    assert not seen["picture"][0, :, :, 360:].any()

    monkeypatch.setenv(face_net.MODEL_ENV, str(tmp_path / "rede.onnx"))
    with pytest.raises(weights.ModelMissing, match="--download"):
        face_net.FaceNet()
    (tmp_path / "rede.onnx").write_bytes(b"outra")
    with pytest.raises(weights.ModelUnknown):
        face_net.FaceNet()
