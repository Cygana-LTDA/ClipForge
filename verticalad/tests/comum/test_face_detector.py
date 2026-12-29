"""Optional real face detector (OpenCV's Haar cascade) and the per-person skin floor.

IRISAC «O desconto das duas» (09/12/2026): the skin heuristic centred every gaze strip of takes.py
on a tattooed forearm and capface «found» a face in the wood at y 0-81. Cygana parte1-v2 (08/12):
the cream blouse and the lit hair (Cr 129-136) passed as skin next to the face (Cr 142-174).

The .venv has no OpenCV: the selection is tested with a fake cv2 module, and one test runs the
real cascade only when cv2 is installed. All images are synthetic."""
import importlib.util
import os
import sys
import types
from pathlib import Path

import numpy as np
import pytest

import capface
import face as edit_face
from media import face
from test_caption_style import skin_frame

SKIN = (219, 153, 123)          # Cygana face (tone-mapped), Cr ~163
CREAM = (235, 225, 200)         # blouse / lit hair: inside the fixed skin box, Cr ~135
WALL = (90, 110, 140)
HAS_CV2 = importlib.util.find_spec("cv2") is not None


@pytest.fixture(autouse=True)
def _fresh_detector(monkeypatch):
    """The detector is cached per process: every test starts and ends without it."""
    monkeypatch.delenv(face.DETECTOR_ENV, raising=False)
    face.reset_detector()
    yield
    face.reset_detector()


class FakeCascade:
    """Stand-in for cv2.CascadeClassifier: returns `boxes` (x, y, w, h) on every frame."""
    boxes: list = []
    loaded: list = []
    calls: list = []

    def __init__(self, path):
        self.path = path
        FakeCascade.loaded.append(path)

    def empty(self):
        return not Path(self.path).name == face.HAAR_CASCADE

    def detectMultiScale(self, gray, scaleFactor, minNeighbors, minSize):
        FakeCascade.calls.append({"shape": gray.shape, "dtype": gray.dtype, "scale": scaleFactor,
                                  "neighbours": minNeighbors, "min": minSize})
        return np.array(self.boxes, np.int32).reshape(-1, 4) if self.boxes else ()


@pytest.fixture
def fake_cv2(monkeypatch, tmp_path):
    mod = types.ModuleType("cv2")
    mod.data = types.SimpleNamespace(haarcascades=str(tmp_path) + os.sep)
    mod.CascadeClassifier = FakeCascade
    monkeypatch.setitem(sys.modules, "cv2", mod)
    monkeypatch.setattr(FakeCascade, "boxes", [])
    monkeypatch.setattr(FakeCascade, "loaded", [])
    monkeypatch.setattr(FakeCascade, "calls", [])
    return mod


@pytest.fixture
def no_cv2(monkeypatch):
    monkeypatch.setitem(sys.modules, "cv2", None)          # `import cv2` raises ImportError


# ---------------------------------------------------------------- detector selection

def test_the_cascade_of_the_cv2_package_is_used_when_cv2_imports(fake_cv2, tmp_path, capsys):
    det = face.face_detector()
    assert det is not None and det[0] is fake_cv2
    assert [Path(p) for p in FakeCascade.loaded] == [tmp_path / face.HAAR_CASCADE]
    FakeCascade.boxes = [(10, 20, 30, 30), (100, 200, 90, 100)]
    img = np.full((640, 360, 3), 120, np.uint8)
    got = face.detect_faces(img)
    assert got == [(100.0, 200.0, 190.0, 300.0), (10.0, 20.0, 40.0, 50.0)]      # largest first
    call = FakeCascade.calls[-1]
    assert call["shape"] == (640, 360) and call["dtype"] == np.uint8
    assert call["min"] == (22, 22) and call["neighbours"] == face.HAAR_NEIGHBOURS
    assert face.face_detector() is det and len(FakeCascade.loaded) == 1          # loaded once
    assert "detector de rosto" not in capsys.readouterr().out


def test_without_cv2_the_skin_heuristic_runs_with_a_single_warning(no_cv2, capsys):
    assert face.face_detector() is None
    assert face.face_detector() is None
    assert face.detect_faces(np.zeros((64, 36, 3), np.uint8)) == []
    out = capsys.readouterr().out
    assert out.count("detector de rosto") == 1
    assert "heurística de pele" in out and "opencv-python-headless" in out


def test_an_empty_cascade_also_falls_back(fake_cv2, monkeypatch, capsys):
    monkeypatch.setattr(face, "HAAR_CASCADE", "missing.xml")
    monkeypatch.setattr(FakeCascade, "empty", lambda self: True)
    assert face.face_detector() is None
    assert "não carregou" in capsys.readouterr().out


def test_environment_forces_or_requires_the_detector(fake_cv2, monkeypatch, capsys):
    monkeypatch.setenv(face.DETECTOR_ENV, "skin")
    assert face.face_detector() is None and FakeCascade.loaded == []
    assert capsys.readouterr().out == ""                    # chosen, not missing: no warning
    face.reset_detector()
    monkeypatch.setenv(face.DETECTOR_ENV, "haar")
    assert face.face_detector() is not None
    face.reset_detector()
    monkeypatch.setitem(sys.modules, "cv2", None)
    with pytest.raises(RuntimeError, match="haar"):
        face.face_detector()
    face.reset_detector()
    monkeypatch.setenv(face.DETECTOR_ENV, "mediapipe")
    with pytest.raises(ValueError, match="auto, skin or haar"):
        face.face_detector()


# ---------------------------------------------------------------- face.py: bursts and auto_face

def arm_frames(n=7, w=360, h=640, seed=0):
    """Static camera, no skin-coloured face (amber-lit, dark) and a moving skin-coloured forearm
    in the lower centre: what the heuristic takes for the face (IRISAC 09/12)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[:h, :w]
    out = []
    for i in range(n):
        img = np.empty((h, w, 3), np.float32)
        img[:] = WALL
        ax, ay = 180 + 4 * ((i % 3) - 1), 420 + 4 * (((i // 3) % 3) - 1)
        img[((xx - ax) / 34) ** 2 + ((yy - ay) / 46) ** 2 <= 1] = SKIN
        img[((xx - 180) / 40) ** 2 + ((yy - 180) / 52) ** 2 <= 1] = (70, 60, 90)     # the face, not skin-coloured
        img += rng.normal(0, 1.0, img.shape)
        out.append(np.clip(img, 0, 255).astype(np.uint8))
    return np.stack(out)


def test_locate_face_prefers_the_cascade_and_falls_back_to_skin(fake_cv2, monkeypatch):
    frames = arm_frames()
    FakeCascade.boxes = [(140, 128, 80, 104)]                # the real face
    d = face.locate_face(frames)
    assert d["detector"] == "haar" and (d["x"], d["y"], d["size"]) == (180.0, 180.0, 104.0)
    assert d["confidence"] == 1.0 and d["frames"] == len(frames)
    # the cascade finds nothing (profile, hand over the face): the heuristic answers, on the arm
    FakeCascade.boxes = []
    s = face.locate_face(frames)
    assert s["detector"] == "skin" and abs(s["y"] - 420) < 30
    # with the heuristic forced the arm is what is found as well
    monkeypatch.setenv(face.DETECTOR_ENV, "skin")
    face.reset_detector()
    assert face.locate_face(frames)["detector"] == "skin"


def test_haar_face_needs_agreeing_frames(fake_cv2, monkeypatch):
    frames = arm_frames(n=6)
    seq = iter([[(140, 128, 80, 104)]] * 2 + [[]] * 4)       # 2 of 6 frames: enough (n / 3)
    monkeypatch.setattr(face, "detect_faces", lambda img: [(x, y, x + w, y + h) for x, y, w, h in next(seq)])
    d = face.haar_face(frames)
    assert d and d["frames"] == 2 and d["confidence"] == 0.33
    seq = iter([[(140, 128, 80, 104)]] + [[]] * 5)           # 1 of 6: not a face
    assert face.haar_face(frames) is None


def test_auto_face_grabs_wider_frames_for_the_cascade(fake_cv2, monkeypatch):
    frames = arm_frames(n=9)
    widths = []

    def grab(source, times, width=face.DETECT_WIDTH, last=None):
        widths.append(width)
        return [frames[i % len(frames)] for i in range(len(times))]

    monkeypatch.setattr(face, "probe_frame", lambda s: (1080, 1920, False))
    monkeypatch.setattr(face, "last_frame_time", lambda s: 60.0)
    monkeypatch.setattr(face, "grab_frame_samples", grab)
    FakeCascade.boxes = [(140, 128, 80, 104)]
    d = face.auto_face("raw.mov", 0.0, 30.0)
    assert widths == [face.HAAR_WIDTH]
    assert d["method"] == "auto" and d["detector"] == "haar"
    assert (d["x"], d["y"], d["size"]) == (540.0, 540.0, 312.0)                  # x3 back to raw pixels


def test_auto_face_without_cv2_keeps_the_heuristic_width(no_cv2, monkeypatch):
    widths = []
    small = face._halve(arm_frames(n=9), 2)

    def grab(source, times, width=face.DETECT_WIDTH, last=None):
        widths.append(width)
        return [small[i % len(small)] for i in range(len(times))]

    monkeypatch.setattr(face, "probe_frame", lambda s: (1080, 1920, False))
    monkeypatch.setattr(face, "last_frame_time", lambda s: 60.0)
    monkeypatch.setattr(face, "grab_frame_samples", grab)
    d = face.auto_face("raw.mov", 0.0, 30.0)
    assert widths == [face.DETECT_WIDTH] and d["detector"] == "skin"


# ---------------------------------------------------------------- capface: the detected face

def test_capface_uses_the_detected_face_instead_of_the_wood(fake_cv2):
    """A skin-coloured blob (wood, amber light) wins the heuristic; the detected face does not
    have to be skin-coloured. Without skin under it the neck is the fixed estimate."""
    s = capface.STEP
    img = np.zeros((capface.H // s, capface.W // s, 3), np.uint8)
    img[:] = (40, 50, 70)
    yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]]
    img[((xx - 270 / s) / (300 / s)) ** 2 + ((yy - 1300 / s) / (380 / s)) ** 2 <= 1] = (200, 140, 100)   # wood
    assert capface.person_boxes(img)["face"][1] > 900                 # the heuristic: the wood
    box = (420, 330, 660, 570)                                        # output px
    p = capface.person_boxes(img, faces=[box])
    assert p["method"] == "detector" and p["detector"] == "haar" and p["neckEstimated"]
    assert p["face"][:3] == [420, 330, 660] and 570 < p["face"][3] < 600
    assert p["head"][1] < 330 and p["neck"][1] == p["face"][3] and p["neck"][3] > p["face"][3]
    # with frame.face, a detection far from it (a poster on the wall) is ignored
    far = capface.person_boxes(img, seed=(540, 1500), faces=[box])
    assert far is None or far["method"] != "detector"


def test_capface_takes_the_neck_from_the_skin_under_the_detected_face(fake_cv2):
    img = skin_frame()                                    # face (540, 800), neck down to y 1150, blouse
    p = capface.person_boxes(img, faces=[(420, 650, 660, 930)])
    assert p["method"] == "detector" and "neckEstimated" not in p
    assert 1100 < p["neck"][3] <= 1160                    # stops where the blouse starts
    assert p["skinRef"][1] > 150


def test_take_people_feeds_the_cascade_boxes_in_output_pixels(fake_cv2, tmp_path):
    from test_caption_style import fake_edit
    ed = fake_edit(tmp_path)
    FakeCascade.boxes = [(140, 216, 80, 94)]              # analysis px (STEP 3) of the face of skin_frame
    people = capface.take_people(ed, ed.takes[0], tmp_path, {5: skin_frame()}, [5, 9])
    assert people[9] is None and people[5]["method"] == "detector"
    assert people[5]["face"][:3] == [420, 648, 660]


@pytest.mark.skipif(not HAS_CV2, reason="needs opencv-python-headless (optional)")
def test_real_cascade_loads_and_finds_no_face_in_a_plain_frame():
    det = face.face_detector()
    assert det is not None
    assert face.detect_faces(np.full((640, 360, 3), 128, np.uint8)) == []
    # synthetic scene with no real face: the cascade finds nothing and the heuristic answers
    d = face.locate_face(arm_frames())
    assert d is not None and d["detector"] == "skin"


# ---------------------------------------------------------------- per-person skin floor

def test_relative_floor_rules_are_shared():
    assert face.relative_cr_floor(155) == 143
    assert face.relative_cr_floor(175) == 150 and face.relative_cr_floor(140) == 138
    assert (capface.STRICT_CR_OFFSET, capface.STRICT_CR, capface.STRICT_CB_MAX) == \
        (face.REL_CR_OFFSET, face.REL_CR_FLOOR, face.REL_CB_MAX)
    img = np.array([[SKIN, CREAM, (130, 93, 66)]], np.uint8)
    assert face.skin_mask(img).tolist() == [[True, True, True]]
    assert face.relative_skin_mask(img, face_cr=163).tolist() == [[True, False, False]]
    assert face.face_cr_at(np.full((20, 20, 3), SKIN, np.uint8), 10, 10, 3) == pytest.approx(163.4, abs=0.2)


def blouse_scene(n=9, w=180, h=320, seed=0):
    """Static camera: the face and, right under the chin, a cream blouse that moves with it."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[:h, :w]
    out = []
    for i in range(n):
        img = np.empty((h, w, 3), np.float32)
        img[:] = WALL
        dx, dy = 2 * ((i % 3) - 1), 2 * (((i // 3) % 3) - 1)
        fx, fy = 90 + dx, 130 + dy
        img[(np.abs(xx - fx) <= 22) & (yy >= fy + 12) & (yy <= fy + 60)] = CREAM
        img[((xx - fx) / 16) ** 2 + ((yy - fy) / 22) ** 2 <= 1] = SKIN
        img += rng.normal(0, 1.0, img.shape)
        out.append(np.clip(img, 0, 255).astype(np.uint8))
    return np.stack(out)


def test_detect_face_ignores_a_cream_blouse_with_the_relative_floor():
    frames = blouse_scene()
    loose = face.detect_face(frames, relative=False)
    assert loose is not None and loose["y"] > 140 and loose["size"] > 60      # face + blouse
    d = face.detect_face(frames)
    assert abs(d["x"] - 90) <= 4 and abs(d["y"] - 130) <= 4 and 35 <= d["size"] <= 55
    assert d["skinCr"] > 150


def test_capface_auto_face_drops_lit_hair():
    """Auto mode (no frame.face): lit hair (cream, Cr ~135) over the forehead made the face box
    start at the top of the hair."""
    s = capface.STEP
    img = skin_frame()
    yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]]
    cx, cy, rx, ry = 540 / s, 800 / s, 135 / s, 170 / s
    hair = (((xx - cx) / (rx * 1.1)) ** 2 + ((yy - (cy - 0.6 * ry)) / (ry * 0.75)) ** 2 <= 1) & (yy < cy - 0.45 * ry)
    img[hair] = CREAM
    p = capface.person_boxes(img)
    assert p["method"] == "auto"
    assert abs(p["face"][1] - (800 - 170 + 0.45 * 170)) < 40          # where the skin starts, not the hair


# ---------------------------------------------------------------- who found the face, in the review summary

def test_the_review_summary_says_which_detector_answered(no_cv2):
    import qc
    takes = [{"take": "R1", "method": "edit"}, {"take": "R2", "method": "auto"}, {"take": "R3", "method": None}]
    det = edit_face.detector_summary(takes)
    assert det == {"available": "skin", "haar": [], "edit": ["R1"], "skin": ["R2"], "none": ["R3"]}
    line = next(x for x in qc.format_summary({"video": "x.mp4", "captionFace": {"detector": det}}).splitlines()
                if x.startswith("rosto"))
    assert "heurística de pele em 1" in line and "sem rosto em R3" in line and "sem OpenCV" in line


def test_the_review_summary_with_the_cascade(fake_cv2):
    import qc
    det = edit_face.detector_summary([{"take": "R1", "method": "detector"}])
    assert det["available"] == "haar" and det["haar"] == ["R1"]
    s = qc.format_summary({"video": "x.mp4", "captionFace": {"detector": det}})
    assert "Haar em 1" in s and "sem OpenCV" not in s
    assert "rosto (" not in qc.format_summary({"video": "x.mp4", "captionFace": {"checked": False}})      # older reports


def test_a_size_lent_by_the_detector_names_it(monkeypatch):
    monkeypatch.setattr(face, "probe_frame", lambda s: (1080, 1920, False))
    monkeypatch.setattr(face, "auto_face", lambda *a, **k: {"x": 505.0, "y": 610.0, "size": 200.0, "detector": "skin"})
    out = edit_face.resolve_face("raw.MOV", "500,600", window=(0.0, 5.0), measure_size=True)
    assert out == {"x": 500.0, "y": 600.0, "method": "manual", "size": 200.0, "sizeDetector": "skin"}
