"""gaze.py without MediaPipe: the geometry, the calibration, the worker protocol and what happens when
nothing is installed. The real package is never imported nor downloaded here."""
import json
import math
import sys

import numpy as np
import pytest

import gaze


@pytest.fixture(autouse=True)
def _own_home(tmp_path, monkeypatch):
    monkeypatch.setenv(gaze.ENV, str(tmp_path / "mediapipe"))


def pose(yaw=0.0, pitch=0.0, at=(0.0, 0.0, -50.0)):
    """Face turned `yaw` degrees to the picture's right and `pitch` up, at `at` cm from the lens."""
    y, p = math.radians(yaw), math.radians(-pitch)
    ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    rx = np.array([[1, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]])
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = ry @ rx, at
    return m


RIGHT = {"eyeLookOutLeft": 0.6, "eyeLookInRight": 0.6}       # both eyes to the picture's right (subject's left)
LEFT = {"eyeLookInLeft": 0.6, "eyeLookOutRight": 0.6}


def test_the_angle_needs_the_head_and_the_eyes():
    assert gaze.camera_angle(pose(), {}) == pytest.approx(0, abs=1e-4)
    assert gaze.camera_angle(pose(yaw=25), {}) == pytest.approx(25)
    assert gaze.camera_angle(pose(pitch=20), {}) == pytest.approx(20)
    assert gaze.camera_angle(pose(), RIGHT) == pytest.approx(18)          # centred head, eyes away
    assert gaze.camera_angle(pose(yaw=18), LEFT) == pytest.approx(0, abs=1e-4)      # head away, eyes on the lens
    assert gaze.camera_angle(pose(yaw=18), RIGHT) == pytest.approx(36)
    up = {"eyeLookUpLeft": 0.8, "eyeLookUpRight": 0.8}
    assert gaze.camera_angle(pose(pitch=-20), up) == pytest.approx(0, abs=1e-4)


def test_the_lens_is_seen_from_where_the_face_is():
    side = (20.0, 0.0, -50.0)                                # face in the right of the picture
    off = math.degrees(math.atan2(20, 50))
    assert gaze.camera_angle(pose(at=side), {}) == pytest.approx(off)      # parallel to the axis: not at the lens
    assert gaze.camera_angle(pose(yaw=-off, at=side), {}) == pytest.approx(0, abs=1e-4)


def test_closed_eyes_other_storage_order_and_garbage():
    assert gaze.camera_angle(pose(), {"eyeBlinkLeft": 0.9, "eyeBlinkRight": 0.8}) is None
    assert gaze.camera_angle(pose(yaw=25).T, {}) == pytest.approx(25)
    for bad in (np.zeros((4, 4)), np.eye(3), np.full((4, 4), np.nan)):
        with pytest.raises(ValueError):
            gaze.camera_angle(bad, {})


def test_labels_only_exist_after_a_calibration():
    assert gaze.classify(2.0, None) == "unknown"
    cal = {"cameraMaxDeg": 9.0, "awayMinDeg": 15.0}
    assert [gaze.classify(a, cal) for a in (None, 9.0, 12.0, 15.0)] == ["unknown", "camera", "unknown", "away"]


def test_calibration_wants_marks_that_agree():
    good = [(a, "camera") for a in (2, 4, 5, 6, 8)] + [(a, "away") for a in (18, 22, 25, 30, 41)]
    cal = gaze.calibrate(good)
    assert (cal["cameraMaxDeg"], cal["awayMinDeg"], cal["agreement"]) == (10.0, 16.0, 1.0)
    with pytest.raises(ValueError, match="insuficientes"):
        gaze.calibrate(good[:7])
    with pytest.raises(ValueError, match="concorda"):       # 30 looking at the lens do not hide the bad "away"
        gaze.calibrate([(5 + i % 3, "camera") for i in range(30)] + [(a, "away") for a in (5, 6, 7, 6, 30)])


def test_without_mediapipe_the_words_stay_unknown(capsys, monkeypatch):
    monkeypatch.setattr(gaze, "measure", lambda *a: pytest.fail("nothing to run"))
    words = [{"start": 0.0, "end": 0.5, "gaze": "unknown"}]
    assert gaze.label_words("raw.MOV", words, [(0, 1)]) is None
    assert words == [{"start": 0.0, "end": 0.5, "gaze": "unknown"}]
    assert "MediaPipe não instalado" in "".join(capsys.readouterr())


def test_a_model_with_another_hash_is_not_run():
    gaze.venv_python().parent.mkdir(parents=True)
    gaze.venv_python().write_bytes(b"")
    assert "falta o modelo" in gaze.unavailable()
    gaze.model_path().write_bytes(b"other")
    assert "SHA-256" in gaze.unavailable()


def _fake_worker(monkeypatch, tmp_path, body):
    worker = tmp_path / "worker.py"
    worker.write_text("import json, sys\nn = int(sys.argv[5])\n" + body, encoding="utf-8")
    monkeypatch.setattr(gaze, "WORKER", worker)
    monkeypatch.setattr(gaze, "venv_python", lambda: sys.executable)
    monkeypatch.setattr(gaze, "unavailable", lambda: None)
    monkeypatch.setattr(gaze.facelib, "probe_frame", lambda s: (1080, 1920, False))
    monkeypatch.setattr(gaze.facelib, "last_frame_time", lambda s: 10.0)
    monkeypatch.setattr(gaze.facelib, "grab_frame_samples",
                        lambda s, times, width, last=None: [np.zeros((16, 8, 3), np.uint8) for _ in times])


def test_words_get_the_angle_and_the_calibrated_label(tmp_path, monkeypatch):
    frame = {"matrix": pose(yaw=25).tolist(), "eyes": {}}
    _fake_worker(monkeypatch, tmp_path, f"print('noise')\nprint(json.dumps({{'mediapipe': '{gaze.VERSION}', "
                                        f"'frames': [{json.dumps(frame)}] * n}}))\n")
    words = [{"start": 0.1, "end": 0.6, "gaze": "unknown"}]
    model = gaze.label_words("raw.MOV", words, [(0.0, 1.0)], seed=lambda t: (540, 700))
    assert words[0]["gazeAngle"] == 25.0 and words[0]["gaze"] == "unknown" and model["calibrated"] is False
    gaze.home().mkdir(parents=True, exist_ok=True)
    cal = {"cameraMaxDeg": 9.0, "awayMinDeg": 15.0, "agreement": 1.0, "model": gaze.MODEL_SHA256}
    (gaze.home() / "gaze-calibration.json").write_text(json.dumps(cal), encoding="utf-8")
    assert gaze.label_words("raw.MOV", words, [(0.0, 1.0)])["calibrated"] is True
    assert words[0]["gaze"] == "away"


@pytest.mark.parametrize("body", ["sys.exit(3)\n", "print('not json')\n",
                                  "print(json.dumps({'mediapipe': '0.0.1', 'frames': [None] * n}))\n"])
def test_a_broken_worker_never_stops_the_map(tmp_path, monkeypatch, capsys, body):
    _fake_worker(monkeypatch, tmp_path, body)
    words = [{"start": 0.1, "end": 0.6, "gaze": "unknown"}]
    assert gaze.label_words("raw.MOV", words, [(0.0, 1.0)]) is None
    assert words[0]["gaze"] == "unknown" and "MediaPipe falhou" in "".join(capsys.readouterr())


def test_install_downloads_nothing_without_the_metrics_consent(monkeypatch, capsys):
    monkeypatch.setattr(gaze, "install", lambda: pytest.fail("downloaded"))
    monkeypatch.setattr(sys, "argv", ["gaze.py", "--install"])
    with pytest.raises(SystemExit, match="nada foi baixado"):
        gaze.main()
    assert "métricas" in capsys.readouterr().out


def test_every_requirement_is_pinned_with_a_hash():
    lines = [x for x in gaze.REQUIREMENTS.read_text(encoding="utf-8").splitlines() if x and not x.startswith("#")]
    assert lines[0].startswith(f"mediapipe=={gaze.VERSION} ")
    assert all("==" in x and len(x.split("--hash=sha256:")[1]) == 64 for x in lines)
