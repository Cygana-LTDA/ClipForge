"""Tests for scripts/composer.py. The HTTP side runs against an in-process fake of the animation API,
so nothing here needs the real API, a GPU or the network."""
import json
import re
from pathlib import Path

import pytest

import composer


# ---------------------------------------------------------------- narrative and pace

def narrative(*scenes, **extra):
    base = {"title": "T", "language": "pt-BR", "scenes": list(scenes)}
    base.update(extra)
    return base


def scene(name, narration, **extra):
    return {"name": name, "beat": "b", "narration": narration, "visual": "v", **extra}


def write(tmp_path, name, data):
    path = tmp_path / name
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def test_load_narrative_rejects_repeated_scene_names(tmp_path):
    path = write(tmp_path, "n.json", narrative(scene("A", "Oi."), scene("A", "Tchau.")))
    with pytest.raises(composer.ComposerError, match="repetido"):
        composer.load_narrative(path)


def test_load_narrative_reports_every_problem_at_once(tmp_path):
    path = write(tmp_path, "n.json", {"title": "", "language": "fr", "scenes": [{"name": "A"}]})
    with pytest.raises(composer.ComposerError) as err:
        composer.load_narrative(path)
    text = str(err.value)
    assert "title" in text and "language" in text and "scenes[0].narration" in text


def test_pace_counts_words_and_flags_digits_long_hook_and_missing_sentence_end(tmp_path):
    long_hook = "Um dois três quatro cinco seis sete oito nove dez."
    data = narrative(scene("Gancho", long_hook), scene("Dados", "Foram 12 casos de teste sem ponto final"))
    rows, warnings = composer.pace_rows(data, 2.7)
    assert [r["words"] for r in rows] == [10, 8]
    joined = "\n".join(warnings)
    assert "gancho" in joined and "dígitos" in joined and "fim de frase" in joined


def test_pace_warns_about_equal_sentence_lengths_and_short_total():
    s = "Uma frase com cinco palavras."
    data = narrative(scene("A", f"{s} {s}"), scene("B", f"{s} {s}"))
    _, warnings = composer.pace_rows(data)
    assert any("mesmo tamanho" in w for w in warnings)
    assert any("abaixo de 15 s" in w for w in warnings)


def test_pace_scene_over_six_seconds_needs_a_visual_event():
    text = " ".join(["palavra"] * 20) + "."
    _, warnings = composer.pace_rows(narrative(scene("Longa", text)), 2.7)
    assert any("acima de 6 s" in w for w in warnings)


def test_pace_references_are_changed_or_turned_off_by_the_narrative(tmp_path):
    slow = scene("Mar", " ".join(["onda"] * 60) + ".")
    data = narrative(slow, pace={"openingSeconds": None, "sceneSeconds": None, "totalSeconds": [10, 120]})
    assert composer.pace_rows(data, 2.0)[1] == []
    assert any("abaixo de 90 s" in w for w in composer.pace_rows(narrative(slow, pace={"totalSeconds": [90, 120]}), 2.0)[1])
    with pytest.raises(composer.ComposerError, match="pace"):
        composer.load_narrative(write(tmp_path, "n.json", narrative(slow, pace={"gancho": 3})))


def test_table_prints_markdown_with_totals(tmp_path, capsys):
    path = write(tmp_path, "n.json", narrative(scene("Gancho", "Você nunca viu o Sol de agora.")))
    assert composer.main(["table", str(path)]) == 0
    out = capsys.readouterr().out
    assert "| 1 | Gancho |" in out and "Total: 7 palavras" in out


# ------------------------------------------------------------------ frames and words

def test_frame_rules_match_the_contract_examples():
    # docs: a word ending at 3.35 s closes at frame 101; 5.00 s is exactly frame 150; 8.31 s is frame 250.
    assert composer.frame_ceil(3.35) == 101
    assert composer.frame_ceil(5.0) == 150
    assert composer.frame_ceil(8.31) == 250
    assert composer.frame_floor(3.35) == 100


def test_zero_length_word_takes_one_frame():
    assert composer.word_end_frame(1.0, 1.0) == 31
    assert composer.word_end_frame(2.51, 2.51) == 76


def words_of(texts, step=0.4):
    return [{"index": i, "text": t, "start": i * step, "end": (i + 1) * step} for i, t in enumerate(texts)]


def test_align_maps_scenes_even_when_whisper_respells_words():
    data = narrative(scene("A", "Você nunca viu o Sol. Ele chega com oito minutos de atraso."),
                     scene("B", "Parece ao vivo, mas não é."))
    heard = ["Você", "nunca", "viu", "o", "sol.", "Ele", "chega", "com", "8", "minutos", "de", "atraso.",
             "Parece", "ao", "vivo,", "mas", "não", "é."]
    result = composer.align_scenes(data, words_of(heard))
    assert (result[0]["wordStart"], result[0]["wordEnd"]) == (0, 11)
    assert (result[1]["wordStart"], result[1]["wordEnd"]) == (12, 17)
    assert result[0]["note"] == "" and result[1]["note"] == ""


def test_align_flags_a_scene_end_that_is_not_a_sentence_end():
    data = narrative(scene("A", "Um dois três quatro."), scene("B", "Cinco seis."))
    heard = ["Um", "dois", "três", "quatro", "cinco", "seis."]  # Whisper dropped the period
    result = composer.align_scenes(data, words_of(heard))
    assert "fim de frase" in result[0]["note"]


def test_align_reports_scene_without_any_match():
    data = narrative(scene("A", "Um dois."), scene("B", "Xyzzy plugh."))
    result = composer.align_scenes(data, words_of(["Um", "dois."]))
    assert result[1]["wordStart"] is None


# ------------------------------------------------------------ production documents

def test_script_document_is_free_unless_the_narrative_names_a_section_kind():
    free = composer.build_script_document(narrative(scene("A", "Um."), scene("B", "Dois.")), {})
    assert free["structure"] == "free" and [s["kind"] for s in free["sections"]] == ["section", "section"]


def test_script_document_maps_scenes_to_sections_and_claims():
    data = narrative(
        scene("S1", "Um. Dois.", claims=["c"], sectionKind="hook"), scene("S2", "Três."), scene("S3", "Quatro."), scene("S4", "Cinco."),
        sources=[{"id": "s", "title": "T", "url": "https://x.test", "accessedAt": "2026-12-15"}],
        claims=[{"id": "c", "text": "fato", "evidence": [{"source": "s", "excerpt": "x"}]}],
        glossary=[{"term": "Sol", "pronunciation": "sou"}])
    research, claim_ids = composer.build_research_document(data)
    doc = composer.build_script_document(data, claim_ids)
    assert [s["kind"] for s in doc["sections"]] == ["hook", "development", "payoff", "conclusion"]
    assert "structure" not in doc
    first = doc["sections"][0]["paragraphs"]
    assert [p["text"] for p in first] == ["Um.", "Dois."]
    assert all(p["kind"] == "factual" and p["claimIds"] == [claim_ids["c"]] for p in first)
    assert doc["sections"][1]["paragraphs"][0]["kind"] == "editorial"
    assert research["claims"][0]["classification"] == "verified"
    assert research["claims"][0]["evidence"][0]["sourceId"] == research["sources"][0]["id"]
    assert doc["glossary"] == [{"term": "Sol", "pronunciation": "sou"}]


def test_narrate_refuses_without_scratch_approve(tmp_path, capsys):
    path = write(tmp_path, "n.json", narrative(scene("A", "Oi.")))
    assert composer.main(["narrate", str(path), "--out", str(tmp_path / "o")]) == 2
    assert "--scratch-approve" in capsys.readouterr().err


CATALOG = [
    {"id": "kokoro-fp32", "voices": ["am_michael", "bf_emma"], "languages": ["en-us", "en-gb"], "defaultVoices": {"en-us": "am_michael"}},
    {"id": "voxcpm2-clone", "voices": ["voxcpm2:clone-user"], "languages": ["pt-br"], "defaultVoices": {"pt-br": "voxcpm2:clone-user"}},
    {"id": "voxcpm2-design", "voices": ["voxcpm2:designed-ptbr"], "languages": ["pt-br"], "supportsStyle": True},
    {"id": "qwen3-tts-1.7b-base", "voices": [], "languages": ["pt-br"], "unavailableVoices": {"qwen:clone-user": "sem referência"}}]


def test_the_users_own_voice_only_narrates_with_the_users_request(fake):
    fake.routes[("GET", "/api/narration-models")] = lambda p, b: (200, CATALOG)
    api = composer.Api(fake.base)
    with pytest.raises(composer.ComposerError) as err:              # no choice: never the clone that is the API's default
        composer.choose_voice(api, narrative(scene("A", "Oi.")), None)
    assert "voxcpm2:designed-ptbr (aceita estilo)" in str(err.value) and "am_michael" not in str(err.value)
    clone = narrative(scene("A", "Oi."), voice={"modelId": "voxcpm2-clone", "voice": "voxcpm2:clone-user"})
    with pytest.raises(composer.ComposerError, match="--owner-voice"):
        composer.choose_voice(api, clone, None)
    assert composer.choose_voice(api, clone, "usa a minha voz neste")["voice"] == "voxcpm2:clone-user"
    other = narrative(scene("A", "Oi."), voice={"modelId": "voxcpm2-design", "voice": "voxcpm2:designed-ptbr", "style": "calma"})
    assert composer.choose_voice(api, other, None) == other["voice"]
    english = {**narrative(scene("A", "Hi.")), "language": "en"}
    assert composer.choose_voice(api, english, None) == {"modelId": "kokoro-fp32", "voice": "am_michael"}


def test_narrate_without_a_voice_creates_nothing(tmp_path, fake, capsys):
    fake.routes[("GET", "/api/narration-models")] = lambda p, b: (200, CATALOG)
    path = write(tmp_path, "n.json", narrative(scene("A", "Oi."), sources=[{"id": "s"}], claims=[{"id": "c"}]))
    assert composer.main(["narrate", str(path), "--out", str(tmp_path / "o"), "--api", fake.base, "--scratch-approve"]) == 2
    assert "voz do próprio usuário" in capsys.readouterr().err
    assert [c[0] for c in fake.calls] == ["GET"]


def test_voices_lists_the_language_and_why_one_is_missing(fake, capsys):
    fake.routes[("GET", "/api/narration-models")] = lambda p, b: (200, CATALOG)
    assert composer.main(["voices", "--api", fake.base]) == 0
    out = capsys.readouterr().out
    assert "voxcpm2:designed-ptbr" in out and "qwen:clone-user (sem referência)" in out and "bf_emma" not in out


# ------------------------------------------------------------- scene change guard

def doc(*named, **root):
    return {"contract": "clipforge.animation-document", "width": 1080, "height": 1920, "scenes": [{"name": n, "props": p} for n, p in named], **root}


def test_changed_scenes_reports_only_what_differs():
    old = doc(("A", 1), ("B", 2))
    assert composer.changed_scenes(old, doc(("A", 1), ("B", 3))) == (["B"], [])
    assert composer.changed_scenes(old, doc(("A", 1), ("B", 2), audio={"x": 1})) == ([], ["audio"])
    assert composer.changed_scenes(old, doc(("B", 2), ("A", 1)))[0] == ["(ordem das cenas)"]


def test_diff_command_lists_changed_scenes(tmp_path, capsys):
    a = write(tmp_path, "a.json", doc(("A", 1), ("B", 2)))
    b = write(tmp_path, "b.json", doc(("A", 1), ("B", 3), audio={"x": 1}))
    assert composer.main(["diff", str(a), str(b)]) == 0
    out = capsys.readouterr().out
    assert "cenas diferentes: B" in out and "raiz diferentes: audio" in out


def test_check_probe_flags_each_mismatch():
    good = {"width": 1080, "height": 1920, "videoCodec": "h264", "frameRate": "30/1", "frames": 90,
            "audioStreams": 1, "audioCodec": "aac", "audioSampleRate": 48000}
    assert composer.check_probe(good, (1080, 1920), 90, True) == []
    bad = dict(good, width=720, frames=89, audioStreams=0)
    problems = composer.check_probe(bad, (1080, 1920), 90, True)
    assert len(problems) == 3
    assert composer.check_probe(dict(good, width=720, height=1280), (720, 1280), 90, False) == []


@pytest.mark.parametrize("document, draft, delivery", [((1080, 1920), (720, 1280), (1080, 1920)),
                                                       ((1920, 1080), (1280, 720), (1920, 1080))])
def test_the_expected_size_comes_from_the_document(document, draft, delivery):
    summary = dict(zip(("width", "height"), document))
    assert (composer.profile_size(summary, "draft"), composer.profile_size(summary, "delivery")) == (draft, delivery)


def test_a_document_of_no_known_format_is_said_not_guessed():
    with pytest.raises(composer.ComposerError, match="1080x1080"):
        composer.profile_size({"width": 1080, "height": 1080}, "delivery")


# ------------------------------------------------------- against the fake API (conftest.py)

PNG = b"\x89PNG\r\n\x1a\nfake"


PROJECT = "11111111-1111-4111-8111-111111111111"
REV = "22222222-2222-4222-8222-222222222222"
BASE = f"/api/animation/projects/{PROJECT}"
SUMMARY = {"durationFrames": 120, "durationSeconds": 4, "fps": 30, "narration": True,
           "scenes": [{"index": 0, "name": "Gancho — o Sol", "template": {"id": "story.hook-reveal", "version": 1},
                       "startFrame": 0, "endFrame": 60, "middleFrame": 29},
                      {"index": 1, "name": "Fecho", "template": {"id": "story.hook-reveal", "version": 1},
                       "startFrame": 60, "endFrame": 120, "middleFrame": 89}]}


def state_file(tmp_path, fake, revision=REV):
    path = tmp_path / "composer-state.json"
    path.write_text(json.dumps({"api": fake.base, "projectId": PROJECT, "revisionId": revision}), encoding="utf-8")
    return str(path)


def test_save_validates_then_saves_and_records_the_revision(tmp_path, fake, capsys):
    document = tmp_path / "d.json"
    document.write_bytes(json.dumps(doc(("A", 1)), ensure_ascii=False).encode("utf-8"))
    fake.routes[("GET", BASE)] = lambda p, b: (200, {"project": {"currentRevisionId": None}})
    fake.routes[("POST", "/api/animation/validate")] = lambda p, b: (200, {"valid": True, "issues": [], "summary": SUMMARY})
    fake.routes[("POST", f"{BASE}/revisions")] = lambda p, b: (201, {"created": True, "revision": {"id": REV, "number": 1}, "summary": SUMMARY})
    state = tmp_path / "composer-state.json"
    assert composer.main(["save", str(document), "--project", PROJECT, "--api", fake.base, "--state", str(state)]) == 0
    saved = [c for c in fake.calls if c[0] == "POST" and c[1].startswith(f"{BASE}/revisions")][0]
    assert saved[1].endswith("expectedCurrentRevisionId=none")
    assert saved[2] == document.read_bytes()  # the bytes go out exactly as written
    assert json.loads(state.read_text())["revisionId"] == REV
    assert "revisão 1" in capsys.readouterr().out


def test_save_stops_on_invalid_document_and_writes_nothing(tmp_path, fake, capsys):
    document = tmp_path / "d.json"
    document.write_text("{}", encoding="utf-8")
    fake.routes[("GET", BASE)] = lambda p, b: (200, {"project": {"currentRevisionId": REV}})
    fake.routes[("POST", "/api/animation/validate")] = lambda p, b: (200, {"valid": False, "issues": [
        {"severity": "error", "code": "props.required", "path": "/scenes/0/props/hook", "message": "falta"}]})
    state = state_file(tmp_path, fake)
    assert composer.main(["save", str(document), "--state", state]) == 1
    assert not any(c[1].startswith(f"{BASE}/revisions?") for c in fake.calls if c[0] == "POST")
    assert "props.required" in capsys.readouterr().out


def test_save_only_scene_refuses_changes_outside_the_named_scene(tmp_path, fake, capsys):
    old = doc(("A", 1), ("B", 2))
    fake.routes[("GET", BASE)] = lambda p, b: (200, {"project": {"currentRevisionId": REV}})
    fake.routes[("GET", f"{BASE}/revisions/{REV}/document")] = lambda p, b: (200, old)
    document = tmp_path / "d.json"
    document.write_text(json.dumps(doc(("A", 9), ("B", 3))), encoding="utf-8")
    state = state_file(tmp_path, fake)
    assert composer.main(["save", str(document), "--state", state, "--only-scene", "A"]) == 2
    assert "B" in capsys.readouterr().err
    assert not any(c[1].endswith("/validate") for c in fake.calls)


def test_preview_downloads_the_middle_frame_of_the_named_scene_only(tmp_path, fake, capsys):
    fake.routes[("GET", f"{BASE}/revisions/{REV}/document")] = lambda p, b: (200, doc(("A", 1)))
    fake.routes[("POST", "/api/animation/validate")] = lambda p, b: (200, {"valid": True, "issues": [], "summary": SUMMARY})
    fake.routes[("GET", f"{BASE}/revisions/{REV}/frames/89")] = lambda p, b: (200, PNG)
    fake.routes[("GET", f"{BASE}/revisions/{REV}/contact-sheet")] = lambda p, b: (200, PNG)
    out = tmp_path / "prev"
    state = state_file(tmp_path, fake)
    assert composer.main(["preview", "--state", state, "--out", str(out), "--scene", "Fecho", "--sheet"]) == 0
    names = sorted(p.name for p in out.iterdir())
    assert names == ["02-fecho-f89.png", f"contact-sheet-r{REV[:8]}.png"]
    assert (out / "02-fecho-f89.png").read_bytes() == PNG


def test_preview_rejects_unknown_scene_name(tmp_path, fake, capsys):
    fake.routes[("GET", f"{BASE}/revisions/{REV}/document")] = lambda p, b: (200, doc(("A", 1)))
    fake.routes[("POST", "/api/animation/validate")] = lambda p, b: (200, {"valid": True, "issues": [], "summary": SUMMARY})
    state = state_file(tmp_path, fake)
    assert composer.main(["preview", "--state", state, "--out", str(tmp_path / "p"), "--scene", "Nope"]) == 2
    assert "Nope" in capsys.readouterr().err


def test_lint_exit_code_follows_errors(tmp_path, fake, capsys):
    state = state_file(tmp_path, fake)
    fake.routes[("POST", f"{BASE}/revisions/{REV}/lint")] = lambda p, b: (200, {
        "blocking": False, "errors": 0, "warnings": 1, "layoutFrames": 5, "motionFrames": 9,
        "issues": [{"severity": "warning", "code": "lint.safe_area.conservative", "frame": 29, "path": "x", "message": "m"}]})
    assert composer.main(["lint", "--state", state]) == 0
    assert "lint.safe_area.conservative quadro 29" in capsys.readouterr().out
    fake.routes[("POST", f"{BASE}/revisions/{REV}/lint")] = lambda p, b: (200, {
        "blocking": True, "errors": 1, "warnings": 0, "issues": [{"severity": "error", "code": "lint.contrast.low", "frame": 3}]})
    assert composer.main(["lint", "--state", state]) == 1


JOB = "00000000-0000-4000-8000-0000000000aa"


def test_lint_waits_for_the_job_of_the_queue_and_reads_the_result(tmp_path, fake, capsys):
    answers = [(202, {"job": {"id": JOB, "status": "queued", "progress": 0}}), (200, {"blocking": False, "errors": 0, "warnings": 0, "issues": []})]
    fake.routes[("POST", f"{BASE}/revisions/{REV}/lint")] = lambda p, b: answers.pop(0)
    fake.routes[("GET", f"/api/animation/renders/{JOB}/wait")] = lambda p, b: (200, {"job": {"id": JOB, "status": "completed", "progress": 100}})
    assert composer.main(["lint", "--state", state_file(tmp_path, fake)]) == 0
    assert "0 erros" in capsys.readouterr().out
    assert not answers


def test_delivery_refused_by_the_lint_of_its_own_job_lists_the_same_issues(tmp_path, fake, capsys):
    fake.routes[("GET", f"{BASE}/revisions/{REV}/document")] = lambda p, b: (200, doc(("A", 1)))
    fake.routes[("POST", "/api/animation/validate")] = lambda p, b: (200, {"valid": True, "issues": [], "summary": SUMMARY})
    fake.routes[("POST", f"{BASE}/revisions/{REV}/renders")] = lambda p, b: (202, {"job": {"id": JOB, "status": "queued", "progress": 0}})
    fake.routes[("GET", f"/api/animation/renders/{JOB}/wait")] = lambda p, b: (200, {
        "job": {"id": JOB, "status": "failed", "progress": 10}, "failure": {"code": "animation.lint_blocking", "message": "x"},
        "lint": {"blocking": True, "issues": [{"severity": "error", "code": "lint.contrast.low", "frame": 3, "path": "/scenes/0"}]}})
    assert composer.main(["render", "--state", state_file(tmp_path, fake), "--profile", "delivery", "--out", str(tmp_path / "x.mp4")]) == 1
    assert "lint.contrast.low quadro 3" in capsys.readouterr().err


def test_render_refused_by_lint_gate_returns_1_and_does_not_poll(tmp_path, fake, capsys):
    state = state_file(tmp_path, fake)
    fake.routes[("GET", f"{BASE}/revisions/{REV}/document")] = lambda p, b: (200, doc(("A", 1)))
    fake.routes[("POST", "/api/animation/validate")] = lambda p, b: (200, {"valid": True, "issues": [], "summary": SUMMARY})
    fake.routes[("POST", f"{BASE}/revisions/{REV}/renders")] = lambda p, b: (422, {
        "code": "animation.lint_blocking", "error": "lint com erros", "issues": [{"severity": "error", "code": "lint.contrast.low"}]})
    assert composer.main(["render", "--state", state, "--out", str(tmp_path / "x.mp4")]) == 1
    assert "lint.contrast.low" in capsys.readouterr().err
    assert not (tmp_path / "x.mp4").exists()


@pytest.mark.parametrize("width, height, code", [(1920, 1080, 0), (1080, 1920, 1)])
def test_a_horizontal_delivery_is_checked_with_its_own_size(tmp_path, fake, capsys, monkeypatch, width, height, code):
    monkeypatch.setattr(composer.shutil, "which", lambda name: None)
    job = "33333333-3333-4333-8333-333333333333"
    probe = {"width": width, "height": height, "videoCodec": "h264", "frameRate": "30/1", "frames": 120, "durationSeconds": 4.0,
             "audioStreams": 1, "audioCodec": "aac", "audioSampleRate": 48000}
    fake.routes[("GET", f"{BASE}/revisions/{REV}/document")] = lambda p, b: (200, doc(("A", 1), width=1920, height=1080))
    fake.routes[("POST", "/api/animation/validate")] = lambda p, b: (200, {"valid": True, "issues": [], "summary": SUMMARY})
    fake.routes[("POST", f"{BASE}/revisions/{REV}/renders")] = lambda p, b: (200, {
        "job": {"id": job, "status": "completed"}, "output": {"probe": probe}})
    fake.routes[("GET", f"/api/animation/renders/{job}/video")] = lambda p, b: (200, b"x")
    assert composer.main(["render", "--state", state_file(tmp_path, fake), "--out", str(tmp_path / "x.mp4")]) == code
    assert ("tamanho 1080x1920 (esperado 1920x1080)" in capsys.readouterr().err) == bool(code)


def test_render_waits_downloads_and_checks_the_probe(tmp_path, fake, capsys, monkeypatch):
    monkeypatch.setattr(composer.shutil, "which", lambda name: None)  # no ffprobe/ffmpeg in the test
    state = state_file(tmp_path, fake)
    job = "33333333-3333-4333-8333-333333333333"
    probe = {"width": 1080, "height": 1920, "videoCodec": "h264", "frameRate": "30/1", "frames": 120, "durationSeconds": 4.0,
             "audioStreams": 1, "audioCodec": "aac", "audioSampleRate": 48000}
    waits = iter(["running", "completed"])

    def wait(path, body):
        status = next(waits)
        payload = {"job": {"id": job, "status": status, "stage": "capture", "progress": 50}}
        if status == "completed":
            payload["output"] = {"probe": probe, "encoder": "h264_amf", "audio": {"loudnessLufs": -14}}
        return 200, payload

    fake.routes[("GET", f"{BASE}/revisions/{REV}/document")] = lambda p, b: (200, doc(("A", 1)))
    fake.routes[("POST", "/api/animation/validate")] = lambda p, b: (200, {"valid": True, "issues": [], "summary": SUMMARY})
    fake.routes[("POST", f"{BASE}/revisions/{REV}/renders")] = lambda p, b: (202, {"job": {"id": job, "status": "queued"}})
    fake.routes[("GET", f"/api/animation/renders/{job}/wait")] = wait
    fake.routes[("GET", f"/api/animation/renders/{job}/video")] = lambda p, b: (200, b"mp4-bytes")
    out = tmp_path / "out" / "x.mp4"
    assert composer.main(["render", "--state", state, "--out", str(out)]) == 0
    assert out.read_bytes() == b"mp4-bytes"
    assert json.loads((out.parent / "x.mp4.status.json").read_text(encoding="utf-8"))["job"]["status"] == "completed"
    text = capsys.readouterr().out
    assert "1080x1920" in text and "120 quadros" in text


def test_render_reports_probe_problems_with_exit_1(tmp_path, fake, capsys, monkeypatch):
    monkeypatch.setattr(composer.shutil, "which", lambda name: None)
    state = state_file(tmp_path, fake)
    job = "33333333-3333-4333-8333-333333333333"
    probe = {"width": 1080, "height": 1920, "videoCodec": "h264", "frameRate": "30/1", "frames": 100, "durationSeconds": 3.3}
    fake.routes[("GET", f"{BASE}/revisions/{REV}/document")] = lambda p, b: (200, doc(("A", 1)))
    fake.routes[("POST", "/api/animation/validate")] = lambda p, b: (200, {"valid": True, "issues": [], "summary": SUMMARY})
    fake.routes[("POST", f"{BASE}/revisions/{REV}/renders")] = lambda p, b: (200, {
        "job": {"id": job, "status": "completed"}, "output": {"probe": probe}})
    fake.routes[("GET", f"/api/animation/renders/{job}/video")] = lambda p, b: (200, b"x")
    assert composer.main(["render", "--state", state, "--out", str(tmp_path / "x.mp4")]) == 1
    err = capsys.readouterr().err
    assert "100 quadros (esperado 120)" in err and "áudio" in err


def test_api_unreachable_gives_an_actionable_message(tmp_path, capsys):
    state = tmp_path / "composer-state.json"
    state.write_text(json.dumps({"api": "http://127.0.0.1:9", "projectId": PROJECT, "revisionId": REV}), encoding="utf-8")
    assert composer.main(["scenes", "--state", str(state)]) == 2
    assert "inacessível" in capsys.readouterr().err


def test_asset_imports_the_bytes_and_keeps_the_id_in_the_state(tmp_path, fake, capsys):
    logo = tmp_path / "lotus-symbol.png"
    logo.write_bytes(PNG)
    asset = {"assetId": "33333333-3333-4333-8333-333333333333", "kind": "image", "bytes": len(PNG)}
    fake.routes[("POST", f"{BASE}/assets")] = lambda p, b: (201, {"asset": asset, "created": True})
    state = state_file(tmp_path, fake)
    assert composer.main(["asset", str(logo), "--state", state, "--name", "logo"]) == 0
    call = [c for c in fake.calls if c[0] == "POST"][0]
    assert call[1].endswith("fileName=lotus-symbol.png") and call[2] == PNG
    assert json.loads(Path(state).read_text())["assets"] == {"logo": asset["assetId"]}
    assert "importado" in capsys.readouterr().out


def test_asset_takes_every_type_the_api_takes(tmp_path, fake):
    source = (Path(__file__).resolve().parents[3] / "backend/src/ClipForge.Api/Services/Animation/AnimationAssetStore.cs").read_text(encoding="utf-8")
    table = source[source.index("Types ="):]
    accepted = set(re.findall(r'\["(\.\w+)"\]', table[:table.index("};")]))
    assert ".json" in accepted and composer.ASSET_EXTENSIONS == accepted
    lottie = tmp_path / "selo.json"
    lottie.write_bytes(b'{"v":"5.7","layers":[]}')
    asset = {"assetId": REV, "kind": "lottie", "bytes": 23}
    fake.routes[("POST", f"{BASE}/assets")] = lambda p, b: (201, {"asset": asset, "created": True})
    assert composer.main(["asset", str(lottie), "--state", state_file(tmp_path, fake)]) == 0
    assert fake.calls[-1][2] == lottie.read_bytes()


def new_project(fake, valid=True):
    issues = [] if valid else [{"severity": "error", "code": "document.asset.not_found", "path": "/x", "message": "m"}]
    fake.routes[("POST", "/api/animation/validate")] = lambda p, b: (200, {"valid": valid, "issues": issues, "summary": SUMMARY})
    fake.routes[("POST", "/api/animation/projects")] = lambda p, b: (201, {"id": PROJECT})
    fake.routes[("GET", BASE)] = lambda p, b: (200, {"project": {"currentRevisionId": None}})
    fake.routes[("POST", f"{BASE}/revisions")] = lambda p, b: (201, {"revision": {"id": REV, "number": 1}, "created": True, "summary": SUMMARY})


def test_save_makes_the_project_of_a_piece_without_narration(tmp_path, fake, capsys):
    new_project(fake)
    path, state = write(tmp_path, "d.json", doc(("A", 1))), tmp_path / "composer-state.json"
    save = ["save", str(path), "--state", str(state), "--api", fake.base, "--new-project", "Peça muda"]
    assert composer.main(save) == 0
    made = [json.loads(c[2]) for c in fake.calls if c[:2] == ("POST", "/api/animation/projects")]
    assert made == [{"name": "Peça muda"}]
    saved = json.loads(state.read_text())
    assert (saved["projectId"], saved["revisionId"], saved["api"]) == (PROJECT, REV, fake.base)
    assert composer.main(save) == 2                                  # the state has a project already: never a second one
    assert "já tem o projeto" in capsys.readouterr().err


def test_an_invalid_document_creates_no_project(tmp_path, fake, capsys):
    new_project(fake, valid=False)
    path, state = write(tmp_path, "d.json", doc(("A", 1))), tmp_path / "composer-state.json"
    assert composer.main(["save", str(path), "--state", str(state), "--api", fake.base, "--new-project", "X"]) == 1
    assert [c[1] for c in fake.calls] == ["/api/animation/validate"] and not state.exists()
    assert "asset ARQUIVO --new-project" in capsys.readouterr().err


def test_a_project_made_before_a_failure_is_kept_in_the_state(tmp_path, fake):
    new_project(fake)
    fake.routes[("POST", f"{BASE}/revisions")] = lambda p, b: (500, {"code": "x", "error": "falhou"})
    path, state = write(tmp_path, "d.json", doc(("A", 1))), tmp_path / "composer-state.json"
    assert composer.main(["save", str(path), "--state", str(state), "--api", fake.base, "--new-project", "X"]) == 2
    assert json.loads(state.read_text())["projectId"] == PROJECT


def test_asset_can_make_the_project_first(tmp_path, fake):
    new_project(fake)
    asset = {"assetId": REV, "kind": "image", "bytes": 4}
    fake.routes[("POST", f"{BASE}/assets")] = lambda p, b: (201, {"asset": asset, "created": True})
    logo, state = tmp_path / "logo.png", tmp_path / "composer-state.json"
    logo.write_bytes(PNG)
    assert composer.main(["asset", str(logo), "--state", str(state), "--api", fake.base, "--new-project", "X"]) == 0
    saved = json.loads(state.read_text())
    assert saved["projectId"] == PROJECT and saved["assets"] == {"logo": REV}


def test_asset_refuses_a_file_the_engine_does_not_take(tmp_path, fake, capsys):
    other = tmp_path / "notes.txt"
    other.write_text("x", encoding="utf-8")
    assert composer.main(["asset", str(other), "--state", state_file(tmp_path, fake)]) == 2
    assert "não é asset" in capsys.readouterr().err
    assert fake.calls == []


def test_tracks_marks_the_ones_that_can_be_mixed(fake, capsys):
    fake.routes[("GET", "/api/vertical-ads/tracks")] = lambda p, b: (200, {"path": "Clips/_trilhas/catalogo.json", "tracks": [
        {"id": "boa", "title": "Boa", "duration": 30, "fileExists": True, "licenseNoteExists": True, "applicable": True},
        {"id": "sem-nota", "fileExists": True, "licenseNoteExists": False, "applicable": False}]})
    assert composer.main(["tracks", "--api", fake.base]) == 0
    out = capsys.readouterr().out
    assert "1 de 2 faixas usáveis" in out and "ok boa" in out and "-- sem-nota" in out and "sem nota de licença" in out
