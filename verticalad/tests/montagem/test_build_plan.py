"""build.py --plan (brief section 2): before a build, say which stages, Whisper takes, plates,
--blocks blocks and UI frames it would redo, from the same receipts and cache keys. The plan
renders and transcribes nothing, takes no render or Whisper turn and writes only
<work>/.build-cache/plan.json; a real build right after it must do what it said (reused x redone),
before and after a caption change in one take. Chromium is replaced by the fake frames.js of
test_build_blocks; FFmpeg runs for real on its small synthetic edit."""
import json
import re
import shutil
from pathlib import Path

import pytest

import build
import speech
import take_speech
from media import media_cache
from test_build_blocks import built, cli, setup, write_edit  # noqa: F401 (built and setup are fixtures)

pytestmark = [pytest.mark.render,
              pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="needs FFmpeg")]


def snapshot(*roots: Path) -> dict:
    out = {}
    for root in roots:
        for p in root.rglob("*") if root.is_dir() else ():
            if p.is_file():
                st = p.stat()
                out[str(p)] = (st.st_size, st.st_mtime_ns)
    return out


def plan(monkeypatch, capsys, tmp: Path, edit: Path, work: Path, out: Path, calls: list, *extra) -> tuple[dict, str]:
    """build.py --plan, checking that it transcribes, renders, queues and writes nothing but plan.json."""
    roots = (tmp, media_cache.root())
    before, frames_calls = snapshot(*roots), list(calls)

    def forbidden(*a, **k):
        raise AssertionError("--plan must not transcribe or take a render turn")

    with monkeypatch.context() as m:
        m.setattr(speech, "transcribe", forbidden)
        m.setattr(build, "BuildTurns", forbidden)
        m.setattr(build, "workspace_lock", forbidden)
        log = cli(monkeypatch, capsys, edit, work, out, "--plan", *extra)
    path = work / ".build-cache" / "plan.json"
    after = snapshot(*roots)
    changed = {p for p in set(before) | set(after) if before.get(p) != after.get(p)}
    assert changed == {str(path)}, sorted(changed)
    assert calls == frames_calls
    assert "nada foi renderizado nem transcrito" in log
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert doc["versions"][0]["version"] == "main"
    return doc["versions"][0]["stages"], log


def did(log: str) -> dict:
    """reuse x redo of each heavy stage, from the build log."""
    return {
        "base": "reuse" if "base: montagem de imagem reaproveitada" in log else "redo" if "base: reconstruindo" in log else None,
        "audio": "reuse" if "audio: voz, trilha, efeitos e mix reaproveitados" in log else
                 "redo" if "audio: reconstruindo" in log else None,
        "frames": "reuse" if "quadros de interface reaproveitados" in log else "redo" if "frames: renderizando" in log else None,
        "compose": "reuse" if "compose: imagem final reaproveitada" in log else "redo" if "compose:" in log else None,
    }


def reuse_items(work: Path, section: str) -> dict:
    doc = json.loads((work / ".build-cache" / "reuse.json").read_text(encoding="utf-8"))
    return {i["take"]: i["status"] for i in doc["sections"][section]["items"]}


def check_matches(stages: dict, log: str) -> None:
    for st, action in did(log).items():
        planned = stages[st]["action"]
        assert planned == "depends" or planned == action, (st, planned, action)


def test_plan_matches_the_build_before_and_after_a_caption_change(setup, monkeypatch, capsys):
    tmp, calls = setup
    edit, work = write_edit(tmp), tmp / "build"

    # Fresh folder: every take needs Whisper, so what follows the words depends on them.
    stages, log = plan(monkeypatch, capsys, tmp, edit, work, tmp / "001.mp4", calls)
    assert stages["words"]["whisper"] == ["R1", "R2", "R3"]
    assert [t["why"] for t in stages["words"]["takes"]] == ["fonte nova"] * 3
    assert stages["base"]["action"] == "redo" and "sem recibo" in stages["base"]["why"]
    assert [(p["take"], p["status"]) for p in stages["base"]["plates"]] == [("R1", "encode"), ("R2", "encode"), ("R3", "encode")]
    assert [p["why"] for p in stages["base"]["plates"]] == ["fonte nova"] + ["corte, enquadramento ou cor novos"] * 2
    assert stages["overlay"]["dependsOn"] == "words (Whisper em R1, R2, R3)"
    assert {stages[s]["action"] for s in ("audio", "frames", "compose")} == {"depends"}
    assert "Whisper: R1, R2, R3" in log and "depende de words (Whisper em R1, R2, R3)" in log
    built = cli(monkeypatch, capsys, edit, work, tmp / "001.mp4")
    check_matches(stages, built)
    assert set(reuse_items(work, "words").values()) == {"processed"}
    assert reuse_items(work, "plates") == {"R1": "processed", "R2": "processed", "R3": "processed"}
    times = json.loads((work / ".build-cache" / "times.json").read_text(encoding="utf-8"))
    assert set(times) == {"base", "audio", "frames", "compose"} and times["frames"]["frames"] == 111

    # Nothing changed: everything is reused and the delivery is only remuxed.
    stages, log = plan(monkeypatch, capsys, tmp, edit, work, tmp / "002.mp4", calls)
    assert stages["words"]["whisper"] == [] and {t["status"] for t in stages["words"]["takes"]} == {"shared"}
    assert {stages[s]["action"] for s in ("base", "audio", "frames", "compose")} == {"reuse"}
    assert "estimativa: ~0 s" in log
    built = cli(monkeypatch, capsys, edit, work, tmp / "002.mp4")
    assert did(built) == {"base": "reuse", "audio": "reuse", "frames": "reuse", "compose": "reuse"}

    # One take's caption changes: no Whisper, same picture and sound, new UI frames and final encode.
    write_edit(tmp, R2={"text": "Ei"})
    stages, log = plan(monkeypatch, capsys, tmp, edit, work, tmp / "003.mp4", calls)
    assert stages["words"]["whisper"] == []
    assert {s: stages[s]["action"] for s in ("base", "audio", "frames", "compose")} == \
        {"base": "reuse", "audio": "reuse", "frames": "redo", "compose": "redo"}
    assert "pasta overlay" in stages["frames"]["why"] and stages["compose"]["why"] == "os quadros de interface serão refeitos"
    assert set(stages["compose"]) >= {"output", "remux"} and "frames ~" in log and "compose ~" in log
    built = cli(monkeypatch, capsys, edit, work, tmp / "003.mp4")
    assert did(built) == {"base": "reuse", "audio": "reuse", "frames": "redo", "compose": "redo"}

    # An existing delivery stops compose: the plan says so before the build fails.
    stages, log = plan(monkeypatch, capsys, tmp, edit, work, tmp / "003.mp4", calls)
    assert "--overwrite" in stages["compose"]["error"] and "! a entrega já existe" in log


def blocks_done(log: str) -> tuple[set, set]:
    m = re.search(r"base: \d+ blocos; reaproveitados: ([^;]*); recodificados: ([^;]*);", log)
    reused = set() if m.group(1) == "nenhum" else set(m.group(1).split(", "))
    encoded = set() if m.group(2) == "nenhum" else {x.split(" (")[0] for x in m.group(2).split("; ")}
    return reused, encoded


def test_the_plan_says_which_takes_redo_words_will_hear_again(built, monkeypatch, capsys):
    tmp, calls, _ = built
    monkeypatch.setattr(take_speech, "_redo_takes", frozenset())          # what main() remembers ends with this test
    stages, log = plan(monkeypatch, capsys, tmp, tmp / "edit.json", tmp / "build", tmp / "002.mp4", calls, "--blocks", "--redo-words", "R2")
    assert stages["words"]["whisper"] == ["R2"]
    assert {t["take"]: t.get("why") for t in stages["words"]["takes"]}["R2"] == "pedido em --redo-words"
    assert "R2 Whisper (pedido em --redo-words)" in log
    assert stages["base"]["action"] == "reuse" and {stages[s]["action"] for s in ("audio", "frames", "compose")} == {"depends"}


def test_plan_with_blocks_names_the_plates_and_blocks_a_change_touches(built, monkeypatch, capsys):
    tmp, calls, _ = built
    edit, work = tmp / "edit.json", tmp / "build"

    # Caption fix: base blocks reused; the UI frames are re-rendered (copied by signature where equal),
    # so which compose blocks change depends on the frames.
    write_edit(tmp, R2={"text": "Ei"})
    stages, log = plan(monkeypatch, capsys, tmp, edit, work, tmp / "002.mp4", calls, "--blocks")
    assert stages["base"]["action"] == "reuse" and stages["audio"]["action"] == "reuse"
    assert stages["frames"]["action"] == "redo" and stages["frames"]["reuseFrom"] == str(work.resolve() / "ov")
    assert stages["compose"]["action"] == "depends" and stages["compose"]["dependsOn"].startswith("frames")
    assert {b["status"] for b in stages["compose"]["blocks"]} == {"depends"}
    assert "quantos depende de frames" in log
    built = cli(monkeypatch, capsys, edit, work, tmp / "002.mp4", "--blocks")
    check_matches(stages, built)

    # Right after it, the same edit: every compose block is in the cache and the receipt matches.
    stages, _ = plan(monkeypatch, capsys, tmp, edit, work, tmp / "003.mp4", calls, "--blocks")
    assert {stages[s]["action"] for s in ("base", "audio", "frames", "compose")} == {"reuse"}
    assert {b["status"] for b in stages["compose"]["blocks"]} == {"reuse"}
    built = cli(monkeypatch, capsys, edit, work, tmp / "003.mp4", "--blocks")
    assert did(built) == {"base": "reuse", "audio": "reuse", "frames": "reuse", "compose": "reuse"}

    # A new cut of R2: Whisper for R2 only, its plate and base block are new, the other plates and
    # base blocks come from the cache; everything after the words depends on R2's words.
    write_edit(tmp, R2={"text": "Ei", "end": 1.7})
    stages, log = plan(monkeypatch, capsys, tmp, edit, work, tmp / "004.mp4", calls, "--blocks")
    assert stages["words"]["whisper"] == ["R2"]
    assert next(t for t in stages["words"]["takes"] if t["take"] == "R2")["why"] == "fim novo"
    assert {p["take"]: p["status"] for p in stages["base"]["plates"]} == {"R1": "shared", "R2": "encode", "R3": "shared"}
    blocks = {b["segment"]: b["status"] for b in stages["base"]["blocks"]}
    assert blocks == {"abertura": "reuse", "R1": "reuse", "R2": "depends", "R3": "reuse", "tela final": "reuse"}
    assert {stages[s]["action"] for s in ("audio", "frames", "compose")} == {"depends"}
    built = cli(monkeypatch, capsys, edit, work, tmp / "004.mp4", "--blocks")
    check_matches(stages, built)
    reused, encoded = blocks_done(built)
    assert reused == {s for s, st in blocks.items() if st == "reuse"} and encoded == {"R2"}
    assert reuse_items(work, "words")["R2"] == "processed"
    assert {t: s for t, s in reuse_items(work, "plates").items()} == {"R1": "shared", "R2": "processed", "R3": "shared"}
