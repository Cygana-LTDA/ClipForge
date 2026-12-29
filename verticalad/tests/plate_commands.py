"""The FFmpeg arguments of the plates of small ads, one for each way a plate can be made with a look of the ad. The answers of the program
as it was before it could read a clipforge.grade are in fixtures/edit-v2/plate-commands.json: an approved video keeps them for good."""
import json

import adlib
import take_plates
from media import media_tools

FACE = {"source": "cam", "matte": "auto", "scale": 0.52, "x": -30, "y": 922, "feather": {"right": 220}, "alpha": [120, 235]}
LOOKS = {
    "absent": {},
    "lotus-dark": {"grade": "lotus-dark"},
    "neutral": {"grade": "neutral"},
    "adjusted": {"grade": {"preset": "neutral", "exposure": 0.3, "temperature": 20, "tint": -10, "contrast": 1.1, "saturation": 0.9, "vignette": 0.5}},
    "own": {"grade": {"preset": {"exposure": 0.2, "brightness": 0.05, "gamma": 1.1, "shadows": [0.1, 0, -0.1], "curve": [[0, 0], [0.5, 0.45], [1, 1]],
                                 "vignette": 0.4}, "saturation": 1.2}},
    "neutral-defaults": {"defaults": "neutral", "grade": {"exposure": 0.3}},
}
SHAPES = {
    "plain": {},
    "zoom": {"zoom": 1.15},
    "picture": {"picture": {"source": "site", "start": 0.0}},
    "freeze": {"picture": {"source": "site", "start": 0.0, "freeze": True}},
    "slow": {"picture": {"source": "site", "start": 0.0, "end": 0.7, "speed": {"from": 0.5}}},
    "redact": {"redact": [{"mode": "blur", "keys": [{"at": 0, "box": [100, 100, 300, 200]}]}]},
    "layers": {"picture": {"source": "site", "start": 0.0}, "layers": [FACE, {"source": "cam", "start": 0.5, "x": 600, "scale": 0.3}]},
    "layers-freeze": {"picture": {"source": "site", "start": 0.0, "freeze": True}, "layers": [FACE], "zoom": 1.1},
}


def document(look: dict, shape: dict, tonemap: str = "off", version: int = 2) -> dict:
    take = {"id": "R1", "start": 0.5, "end": 1.5, "text": "olha isso", **shape}
    doc = {"schema": "clipforge.vertical-ad-edit", "version": version, "title": "t", "brand": "cygana", "fps": 30,
           "intro": {"seconds": 0.2, "videoLead": 0.1}, "variant": "organic", "endCard": "none", "takes": [take],
           "frame": {"scale": 1.0, "cropX": 0, "cropY": 0, "face": [540, 960]}, "overlay": {"timeline": "timeline.js"},
           "output": "out/001 - T.mp4", **look}
    if version == 1:
        return {**doc, "source": "cam.mp4", "tonemap": tonemap}
    take["source"] = "cam"
    return {**doc, "sources": {"site": {"file": "site.mp4", "tonemap": "off"}, "cam": {"file": "cam.mp4", "tonemap": tonemap}}}


def load(folder, doc: dict):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "edit.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    for name in ("cam", "site"):
        if not (folder / f"{name}.mp4").exists():
            (folder / f"{name}.mp4").write_bytes(name.encode())
    return adlib.load_edit(folder / "edit.json")


def fake_probes(monkeypatch, hdr: bool = False) -> None:
    """No file is opened: the sources of these ads are not videos."""
    from media import matte
    probe = {"width": 1080, "height": 1920, "rotation": 0, "fps": 30.0, "hdr": hdr, "videoStart": 0.0, "audioStart": 0.0}
    monkeypatch.setattr(media_tools, "probe_source", lambda path: probe)
    monkeypatch.setattr(media_tools, "is_hdr", lambda path: hdr)
    monkeypatch.setattr(matte, "matte_key", lambda *a, **k: ("fonte", "recorte", None))


def arguments(ed) -> list:
    """The arguments of the first plate, with the names of the sources instead of their paths."""
    _, _, _, key, _ = next(iter(take_plates.plate_jobs(ed, ed.path.parent / "work", {0})))
    names = {str(s.path): f"<{sid}>" for sid, s in ed.sources.items()}
    return [names.get(a, a) if isinstance(a, str) else a for a in key if not isinstance(a, list)]


def variants():
    for look in LOOKS:
        for tonemap in ("off", "on"):
            yield f"v2|{look}|plain|{tonemap}", document(LOOKS[look], {}, tonemap)
    for shape in list(SHAPES)[1:]:
        yield f"v2|lotus-dark|{shape}|on", document(LOOKS["lotus-dark"], SHAPES[shape], "on")
    for shape in ("plain", "zoom"):
        yield f"v1|adjusted|{shape}|on", document(LOOKS["adjusted"], SHAPES[shape], "on", version=1)
