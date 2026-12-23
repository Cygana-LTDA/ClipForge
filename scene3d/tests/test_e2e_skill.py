"""E2E of the Skill clipforge-scene3d (F5, CLIPFORGE_SCENE3D_E2E=1, with the real Blender, the real catalog,
FFmpeg and the vertical ad's build): a piece made only by the Skill's commands, without editing the scene
document by hand.

    workspace (pilot helper, synthetic person and voice) -> author new -> author event x3 -> validate ->
    recording sheet -> N1 boards -> author set (one adjustment, a revision) -> author attach (N6) ->
    build.py of the ad, which renders the room through the `scene3d` source -> a second build reuses the
    Cenário 3D cache (no take re-rendered).

Output in %USERPROFILE%\\.cache\\clipforge\\scene3d-f5\\e2e (outside Git; CLIPFORGE_SCENE3D_F5_OUT replaces
it), kept for the visual gate. The queue and the cache are the machine's real ones (conftest gives private
ones to the other tests)."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from .conftest import same_builder, use_real_queue

pytestmark = pytest.mark.skipif(os.environ.get("CLIPFORGE_SCENE3D_E2E") != "1",
                                reason="E2E da Skill: defina CLIPFORGE_SCENE3D_E2E=1")

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "verticalad" / "scripts" / "montagem" / "build.py"


@pytest.fixture()
def real_machine(monkeypatch):
    monkeypatch.delenv("CLIPFORGE_SCENE3D_CACHE", raising=False)
    use_real_queue(monkeypatch)


def _py(*args, env=None) -> subprocess.CompletedProcess:
    r = subprocess.run([sys.executable, *args], cwd=str(ROOT), env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=3600)
    assert r.returncode == 0, f"{args[:3]}: {r.stdout[-1500:]}\n{r.stderr[-1500:]}"
    return r


def test_a_piece_made_by_the_skill_reaches_the_ad(real_machine, monkeypatch):
    with same_builder():
        _piece_to_the_ad(monkeypatch)


def _piece_to_the_ad(monkeypatch):
    from scene3d.person import pilot
    from scene3d.validate.edit import synthetic_words
    # CLIPFORGE_SCENE3D_F5_OUT: another folder, so two agents never run this test over the same outputs
    out = Path(os.environ.get("CLIPFORGE_SCENE3D_F5_OUT")
               or Path(os.environ["USERPROFILE"]) / ".cache" / "clipforge" / "scene3d-f5" / "e2e")
    for stale in ("cena", "anuncio"):
        shutil.rmtree(out / stale, ignore_errors=True)        # this test's own outputs only
    (out / "scene.json").unlink(missing_ok=True)              # the copy older runs of prepare() wrote here
    info = pilot.prepare(out, with_scene=False)
    # the Skill writes its own document (cena/scene.json): no unused copy of the pilot's scene next to the edit
    assert info["scene"] is None and not (out / "scene.json").exists()
    # nobody spoke: the marked times stay out of an approval and of the ad's delivery
    assert synthetic_words(Path(info["words"]))
    env = {**os.environ, "CLIPFORGE_VA_CACHE_DIR": info["vaCache"]}
    monkeypatch.setenv("CLIPFORGE_VA_CACHE_DIR", info["vaCache"])
    edit, words, scene = out / "edit.json", out / "words.json", out / "cena" / "scene.json"

    # documento: only the Skill's commands write it
    _py("-m", "scene3d.author", "new", "--edit", str(edit), "--out", str(scene), "--brand", "pixel",
        "--look", "sala-servidor-fria", "--room", "rack:sala-servidor:R1", "--cast", "R1=leon")
    for word, do in (("esbarra", "flicker"), ("para", "off"), ("Pixel", "on")):
        _py("-m", "scene3d.author", "event", "--document", str(scene), "--room", "rack", "--do", do,
            "--target", "teto-fluorescente", "--word", word)
    _py("-m", "scene3d.validate", "document", str(scene))
    _py("-m", "scene3d.sheet", str(scene), "--provisorio")
    assert (scene.parent / "scene-ficha.html").is_file()

    # rascunho por sala (N1) and one adjustment as a revision
    _py("-m", "scene3d.boards", "--document", str(scene), "--words", str(words), "--profile", "N1",
        "--out", str(out / "cena" / "pranchas"), env=env)
    n1 = json.loads((out / "cena" / "pranchas" / "boards-N1.json").read_text(encoding="utf-8"))
    assert Path(n1["boards"]["R1"]).is_file() and n1["takes"]["rack"]["person"] is not None
    r = _py("-m", "scene3d.author", "set", "--document", str(scene), "--room", "rack", "--path", "props/carrinho/at",
            "--value", "[-0.95, 0.0, -2.25]")
    assert "~ /rooms/rack/props/carrinho/at" in r.stdout
    assert (scene.parent / "revisoes" / "scene.r004.json").is_file()

    # edit.json: the room as a scene3d source, then the ad's build renders it (N6)
    _py("-m", "scene3d.author", "attach", "--document", str(scene), "--edit", str(edit), "--profile", "N6")
    work = out / "anuncio" / "work"
    first = _py(str(BUILD), str(edit), "--work", str(work), "--no-whisper", "--allow-synthetic-words",
                "--overwrite", env=env)
    log = first.stdout + first.stderr
    assert "scene3d: " in log and "source SALA: sala ->" in log
    mp4 = Path(json.loads(edit.read_text(encoding="utf-8"))["output"])
    assert mp4.is_file()
    import adlib  # noqa: E402  (the ad's scripts are on sys.path through scene3d.person.adlink)
    ed = adlib.load_edit(edit)
    side = json.loads(ed.sources["SALA"].path.with_suffix(".render.json").read_text(encoding="utf-8"))
    assert side["profile"]["id"] == "N6" and side["profile"]["range"] == [0, ed.take("R1").frames]
    assert [c["take"] for c in side["chunks"]] == ["R1"]

    # a second build: the Cenário 3D cache answers, the room video is the same file
    stamp = ed.sources["SALA"].path.stat().st_mtime_ns
    second = _py(str(BUILD), str(edit), "--work", str(work), "--no-whisper", "--allow-synthetic-words",
                 "--overwrite", "--stages", "base", env=env)
    assert "tudo do cache" in second.stdout + second.stderr
    assert ed.sources["SALA"].path.stat().st_mtime_ns == stamp
