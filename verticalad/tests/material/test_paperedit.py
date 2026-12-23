"""paperedit.py: the paper-edit table (2026-12-07, Pixel «O chamado que todo T.I. recebe») and its
frames, roles, notes sidecar and skit note (2026-12-09, brief §1)."""
import json
import re
import shutil
import subprocess

import pytest

import adlib
import paperedit

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="needs FFmpeg")


def workspace(tmp_path, words=True):
    doc = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "Teste <chamado>", "brand": "pixel",
           "sources": {"CLI": {"file": "cli.mov"}, "TI": {"file": "ti.mov"}},
           "fps": 30, "intro": {"seconds": 0.0}, "variant": "organic", "endCard": "none",
           "takes": [
               {"id": "R1", "source": "CLI", "start": 1.0, "end": 3.0, "text": "Oi,|me *ajuda",
                "picture": {"source": "TI", "start": 0.0, "end": 0.5, "speed": {"from": 0.1}}},
               {"id": "R2", "source": "TI", "start": 0.5, "end": 2.0, "text": "Qual o *computador?", "zoom": 1.2},
               {"id": "B1", "source": "TI", "start": 3.0, "end": 4.0, "text": "", "audio": "ambient"}],
           "overlay": {"timeline": "timeline.js"}, "output": "unused.mp4"}
    (tmp_path / "edit.json").write_text(json.dumps(doc), encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    if words:
        (work / "words.json").write_text(json.dumps({
            "R1": [["Oi,", 0.1, 0.4], ["me", 0.5, 0.6], ["ajuda", 0.6, 1.0]],
            "R2": [["Qual", 2.1, 2.3], ["computador?", 2.3, 2.9]],          # "o" not heard: speech != caption
            "B1": []}), encoding="utf-8")
    return tmp_path / "edit.json", work


def test_rows_show_picture_voice_speech_and_flags(tmp_path):
    edit, work = workspace(tmp_path)
    assert paperedit.main([str(edit), "--work", str(work), "--roles", "TI=T.I., CLI=Cliente"]) == 0
    md = (work / "paper-edit.md").read_text(encoding="utf-8")
    r1, r2, b1 = [line for line in md.splitlines() if line.startswith("| ") and not line.startswith("| #")]
    assert "TI (T.I.) a partir de 0.00 s, rampa 0.1x → 1x" in r1 and "CLI (Cliente) 1.00–3.00 s" in r1
    assert "Oi, / me **ajuda**" in r1 and "corte: a imagem de TI (T.I.) sobre a voz de CLI (Cliente)" in r1
    assert "fala ≠ legenda" not in r1                                      # punctuation, | and * ignored
    assert "fala ≠ legenda" in r2 and "zoom 1.2" in r2 and "TI (T.I.) (a mesma tomada)" in r2
    assert "som ambiente" in b1 and "fala" not in b1.split("|")[-2]
    assert "sem cartão final" in md
    page = (work / "paper-edit.html").read_text(encoding="utf-8")
    assert "Teste &lt;chamado&gt;" in page and "<b>computador?</b>" in page and 'class="warn"' in page


def test_without_words_it_says_how_to_get_them(tmp_path):
    edit, work = workspace(tmp_path, words=False)
    out = tmp_path / "saida"
    assert paperedit.main([str(edit), "--work", str(work), "--format", "md", "--out-dir", str(out)]) == 0
    md = (out / "paper-edit.md").read_text(encoding="utf-8")
    assert "build.py --stages words" in md and "fala ≠ legenda" not in md
    assert not (out / "paper-edit.html").exists() and not list(work.iterdir())   # nothing written in work


# ------------------------------------------------------------------ frames from the raws (2026-12-09)

RED, BLUE, GREEN, YELLOW = (208, 32, 32), (32, 48, 208), (32, 192, 32), (224, 224, 32)


def _hex(c):
    return "0x%02x%02x%02x" % c


def _encode(out, source, extra=()):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", source, "-c:v", "libx264", "-preset",
                    "ultrafast", "-g", "15", "-pix_fmt", "yuv420p", *extra, str(out)], check=True)


@pytest.fixture(scope="module")
def raws(tmp_path_factory):
    """Solid colours per source, so a thumbnail tells which source and which time it came from."""
    if not shutil.which("ffmpeg"):
        pytest.skip("needs FFmpeg")
    d = tmp_path_factory.mktemp("raws")
    _encode(d / "a.mp4", f"color=c={_hex(RED)}:s=1080x1920:r=30:d=4")
    _encode(d / "b.mp4", f"color=c={_hex(BLUE)}:s=1080x1920:r=30:d=4")
    # green until 2 s, then yellow: the entry and the last frame of a take across 2 s differ
    _encode(d / "c.mp4", f"color=c={_hex(GREEN)}:s=1080x1920:r=30:d=4,"
                         f"drawbox=x=0:y=0:w=iw:h=ih:color={_hex(YELLOW)}:t=fill:enable='gte(t,2)'")
    # HLG-tagged 60 fps source (small, to keep the test fast): its thumbnail goes through the tonemap
    _encode(d / "hdr.mp4", "testsrc2=s=720x1280:r=60:d=2",
            ["-color_trc", "arib-std-b67", "-color_primaries", "bt2020", "-colorspace", "bt2020nc"])
    return d


def frames_edit(tmp_path, raws, **over):
    doc = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "Esquete", "brand": "pixel",
           "sources": {"A": {"file": str(raws / "a.mp4")}, "B": {"file": str(raws / "b.mp4")},
                       "C": {"file": str(raws / "c.mp4")}, "H": {"file": str(raws / "hdr.mp4")}},
           "frame": {"scale": 1.0, "cropX": 0, "cropY": 0, "face": [540, 960]},
           "fps": 30, "intro": {"seconds": 0.0}, "variant": "organic", "endCard": "none",
           "takes": [
               {"id": "R1", "source": "A", "start": 0.5, "end": 2.0, "text": "Me ajuda",
                "picture": {"source": "B", "start": 0.5}},
               {"id": "R2", "source": "B", "start": 0.5, "end": 2.0, "text": "Qual computador?"},
               {"id": "R3", "source": "C", "start": 1.0, "end": 3.0, "text": "Desde ontem"},
               {"id": "R4", "source": "A", "start": 0.2, "end": 1.2, "text": "Nada",
                "picture": {"source": "B", "start": 1.0, "freeze": True}},
               {"id": "R5", "source": "A", "start": 1.0, "end": 3.0, "text": "Oi",
                "picture": {"source": "B", "start": 0.0, "end": 0.5, "speed": {"from": 0.1}}},
               {"id": "B1", "source": "H", "start": 0.2, "end": 1.0, "audio": "ambient"}],
           "overlay": {"timeline": "timeline.js"}, "output": "unused.mp4"}
    doc.update(over)
    (tmp_path / "edit.json").write_text(json.dumps(doc), encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return tmp_path / "edit.json", work


def mean_rgb(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", "scale=1:1:flags=area", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return tuple(raw[:3])


def near(c, ref):
    """Same dominant colour: the grade (lotus-dark by default) shifts the levels, not the hue."""
    def kind(x):
        r, g, b = x
        return "yellow" if min(r, g) > b + 60 else max((r, "red"), (g, "green"), (b, "blue"))[1]
    return kind(c) == kind(ref)


def size_of(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return tuple(int(x) for x in out.split(","))


@needs_ffmpeg
def test_frames_come_from_the_raws_with_the_take_picture_and_are_cached(tmp_path, raws, monkeypatch):
    edit, work = frames_edit(tmp_path, raws)
    assert not list(work.iterdir())                       # no base.mp4, no words.json, no plates
    assert paperedit.main([str(edit), "--work", str(work), "--roles", "A=Cliente,B=T.I."]) == 0
    ed = adlib.load_edit(edit)
    shots, _, stats = paperedit.make_thumbnails(ed, work / "paper-edit")
    assert stats == {"cached": 16, "decoded": 0, "failed": 0}   # 5 takes x 3 frames + 1 freeze
    for row in shots.values():
        for s in row:
            assert s.path.is_file() and size_of(s.path) == (360, 640)     # the 9:16 frame of the delivery
    assert all(near(mean_rgb(s.path), BLUE) for s in shots["R1"])        # cutaway: the picture source, not A
    assert all(near(mean_rgb(s.path), BLUE) for s in shots["R5"])        # ramp over B
    assert [s.label for s in shots["R4"]] == ["congelado"] and near(mean_rgb(shots["R4"][0].path), BLUE)
    r3 = shots["R3"]
    assert [s.label for s in r3] == ["entrada", "meio", "saída"]
    assert near(mean_rgb(r3[0].path), GREEN) and near(mean_rgb(r3[2].path), YELLOW)
    assert len(shots["B1"]) == 3                                         # HLG source: tonemapped, not failed

    md = (work / "paper-edit.md").read_text(encoding="utf-8")
    page = (work / "paper-edit.html").read_text(encoding="utf-8")
    entry = shots["R1"][0].path.name
    assert f"![R1 entrada](paper-edit/{entry})" in md and f'<img src="paper-edit/{entry}"' in page
    w, h = size_of(work / "paper-edit.png")
    assert w > 3 * 162 and h > 6 * 300                                   # one row per take under the header
    assert "| T.I. (B) | Cliente (A) |" in md                           # R1: who appears, who speaks

    # second run: every thumbnail from the cache, nothing decoded, the files untouched
    stamps = {p.name: p.stat().st_mtime_ns for p in (work / "paper-edit").iterdir()}
    monkeypatch.setattr(paperedit, "extract_thumb", lambda *a: pytest.fail("decoded again"))
    assert paperedit.main([str(edit), "--work", str(work), "--roles", "A=Cliente,B=T.I."]) == 0
    assert {p.name: p.stat().st_mtime_ns for p in (work / "paper-edit").iterdir()} == stamps


@needs_ffmpeg
def test_a_changed_take_decodes_only_its_frames_and_the_prune_spares_other_files(tmp_path, raws):
    edit, work = frames_edit(tmp_path, raws)
    folder = work / "paper-edit"
    paperedit.make_thumbnails(adlib.load_edit(edit), folder, count=1)
    mine = folder / ("ab" * 12 + ".jpg")
    mine.write_bytes(b"old")
    theirs = folder / "notas.jpg"
    theirs.write_bytes(b"keep")
    doc = json.loads(edit.read_text(encoding="utf-8"))
    doc["takes"][2]["zoom"] = 1.2
    edit.write_text(json.dumps(doc), encoding="utf-8")
    _, _, stats = paperedit.make_thumbnails(adlib.load_edit(edit), folder, count=1)
    assert stats == {"cached": 5, "decoded": 1, "failed": 0}
    assert not mine.exists() and theirs.read_bytes() == b"keep"
    # 6 entries, 5 files: R1 (picture B at 0.5 s) and R2 (B from 0.5 s) show the same frame
    assert len([p for p in folder.iterdir() if paperedit.THUMB_NAME.match(p.name)]) == 5


@needs_ffmpeg
def test_a_frame_that_does_not_fit_is_a_warning_and_the_rest_still_show(tmp_path, raws):
    edit, work = frames_edit(tmp_path, raws)
    doc = json.loads(edit.read_text(encoding="utf-8"))
    doc["takes"][1]["frame"] = {"cropX": 400}
    edit.write_text(json.dumps(doc), encoding="utf-8")
    assert paperedit.main([str(edit), "--work", str(work), "--frames", "1", "--format", "md"]) == 0
    md = (work / "paper-edit.md").read_text(encoding="utf-8")
    r2 = next(line for line in md.splitlines() if line.startswith("| 2 |"))
    assert "enquadramento não cabe" in r2 and "sem quadro" in r2
    assert md.count("![") == 5


def test_frame_times_follow_the_plate(tmp_path):
    edit, _ = frames_edit(tmp_path, tmp_path, intro={"seconds": 0.1, "videoLead": 0.1})
    ed = adlib.load_edit(edit)
    r1, r2, r3, r4, r5, _ = ed.takes
    assert paperedit.frame_times(ed, r2, False) == [("entrada", 0.5), ("meio", 0.5 + 22 / 30), ("saída", 0.5 + 44 / 30)]
    assert paperedit.frame_times(ed, r1, True)[0] == ("entrada", 0.5)    # the lead plays before the entry frame
    assert paperedit.frame_times(ed, r4, False) == [("congelado", 1.0)]
    assert paperedit.frame_times(ed, r3, False, 1) == [("entrada", 1.0)]
    # ramp: the source time of each output frame; as the first take, the stretch includes the lead
    times = adlib.ramp_times(r5.frames, 30, 0.5, 0.1, 1.0)
    assert paperedit.frame_times(ed, r5, False) == [("entrada", times[0]), ("meio", times[30]), ("saída", times[59])]
    lead = adlib.ramp_times(r5.frames + 3, 30, 0.5, 0.1, 1.0)
    assert paperedit.frame_times(ed, r5, True)[0] == ("entrada", lead[3])


def test_missing_raws_leave_the_table_and_say_why(tmp_path):
    edit, work = workspace(tmp_path)
    assert paperedit.main([str(edit), "--work", str(work), "--format", "both"]) == 0
    md = (work / "paper-edit.md").read_text(encoding="utf-8")
    assert "sem quadro (arquivo não encontrado: ti.mov)" in md and "Quadros: 9 sem imagem" in md
    assert not (work / "paper-edit").exists()


# ------------------------------------------------------------------ notes sidecar and skit note

def notes_ws(tmp_path, notes=None, name="paper-notes.json"):
    edit, work = workspace(tmp_path)
    if notes is not None:
        (tmp_path / name).write_text(json.dumps(notes, ensure_ascii=False), encoding="utf-8")
    return edit, work


@pytest.mark.parametrize("notes, message", [
    ([], "JSON object"),
    ({"papeis": {}}, "unknown key(s) papeis"),
    ({"version": 2}, "version 2"),
    ({"roles": {"XX": "Cliente"}}, "roles.XX is not a source"),
    ({"roles": {"TI": ""}}, "roles.TI must be a non-empty string"),
    ({"takes": {"R9": {"script": "x"}}}, "takes.R9 is not a take"),
    ({"takes": {"R1": {"roteiro": "x"}}}, "unknown key(s) roteiro"),
    ({"takes": {"R1": {"script": 3}}}, "takes.R1.script must be a non-empty string"),
    ({"note": {"cast": "x", "bastidor": []}}, "note has unknown key(s) bastidor"),
    ({"note": {"outtakes": [{"why": "sem fonte"}]}}, "note.outtakes[0] must be a string or"),
    ({"note": {"changes": "uma só"}}, "note.changes must be a list"),
])
def test_sidecar_errors_are_reported_not_repaired(tmp_path, notes, message):
    edit, work = notes_ws(tmp_path, notes)
    with pytest.raises(ValueError, match=re.escape(message)):
        paperedit.load_notes(adlib.load_edit(edit))
    assert paperedit.main([str(edit), "--work", str(work), "--frames", "0"]) == 2
    assert [p.name for p in work.iterdir()] == ["words.json"]           # nothing written


def test_sidecar_lookup(tmp_path):
    edit, _ = notes_ws(tmp_path)
    ed = adlib.load_edit(edit)
    assert paperedit.load_notes(ed) == (paperedit.EMPTY_NOTES, None)
    (tmp_path / "paper-notes.json").write_text('{"roles": {"TI": "T.I."}}', encoding="utf-8")
    (tmp_path / "edit.paper-notes.json").write_text('{"roles": {"TI": "Suporte"}}', encoding="utf-8")
    notes, path = paperedit.load_notes(ed)
    assert path.name == "edit.paper-notes.json" and notes["roles"] == {"TI": "Suporte"}
    with pytest.raises(ValueError, match="file not found"):
        paperedit.load_notes(ed, str(tmp_path / "nada.json"))


def test_skit_note_says_who_speaks_over_whom_and_what_was_left_out(tmp_path):
    notes = {"roles": {"CLI": "Cliente", "TI": "T.I."},
             "takes": {"R1": {"script": "CLIENTE: Oi, me ajuda", "action": "atende o telefone"},
                       "R2": {"script": "T.I.: Qual computador?", "speaks": "T.I. (Leon)"}},
             "note": {"text": "Gravado em 06/12", "cast": "Leon faz os dois papéis; a Elen só empresta a voz",
                      "outtakes": ["IMG_0221: Leon olha a Elen gravar", {"source": "TI", "why": "bastidor?"}],
                      "changes": ["A versão 2 do chamado não foi gravada"]}}
    edit, work = notes_ws(tmp_path, notes)
    (work / "ingest.json").write_text(json.dumps({
        "schema": "clipforge.vertical-ad-ingest", "version": 1, "root": str(tmp_path),
        "pitch": {"split": True, "threshold": 200},
        "takes": [{"name": "cli.mov", "file": str(tmp_path / "cli.mov"), "speech": True,
                   "words": [{"text": "Oi", "start": 1.1, "end": 1.4, "f0": 262, "voice": "high"},
                             {"text": "ajuda", "start": 1.5, "end": 2.0, "f0": 255, "voice": "high"}]},
                  {"name": "ti.mov", "file": str(tmp_path / "ti.mov"), "speech": True,
                   "words": [{"text": "Qual", "start": 0.6, "end": 0.9, "f0": 140, "voice": "low"}]},
                  {"name": "extra.mov", "file": str(tmp_path / "extra.mov"), "speech": False, "words": []}]}),
        encoding="utf-8")
    assert paperedit.main([str(edit), "--work", str(work), "--roles", "CLI=Cliente (telefone)", "--frames", "0"]) == 0
    md = (work / "paper-edit.md").read_text(encoding="utf-8")
    note = md.split("## Bilhete do esquete")[1].split("| #")[0]
    assert "- Gravado em 06/12" in note
    assert "- T.I.: TI" in note and "- Cliente (telefone): CLI" in note        # --roles wins over the sidecar
    assert "Leon faz os dois papéis" in note
    assert ("- R1: a fala de Cliente (telefone) (CLI) vai sobre T.I. (TI): atende o telefone reagindo, "
            "em rampa 0.1x → 1x") in note
    assert "- R2: T.I. (Leon) fala no próprio plano" in note
    assert "- B1: plano sem fala de T.I. (TI) (som ambiente)" in note
    assert "- voz aguda: R1 (Cliente (telefone) (CLI))" in note and "- voz grave: R2 (T.I. (TI))" in note
    assert "- IMG_0221: Leon olha a Elen gravar" in note
    assert "- ⚠ TI está marcado como bastidor e entra na montagem" in note
    assert "tomadas do ingest fora da montagem: extra.mov" in note
    assert "- A versão 2 do chamado não foi gravada" in note
    assert "sem momento do roteiro: B1" in note
    r1 = next(line for line in md.splitlines() if line.startswith("| 1 |"))
    assert "| CLIENTE: Oi, me ajuda |" in r1 and "Cliente (telefone) (CLI), voz aguda, ~262 Hz" in r1
    page = (work / "paper-edit.html").read_text(encoding="utf-8")
    assert "<h2>Bilhete do esquete</h2>" in page and '<li class="warn">TI está marcado' in page
    assert (work / "paper-edit.png").is_file() == bool(shutil.which("ffmpeg"))


def test_offscreen_voice_over_its_own_shot_is_flagged(tmp_path):
    edit, work = workspace(tmp_path)
    (work / "speakers.json").write_text(json.dumps({
        "schema": "clipforge.speaker-map", "version": 1, "source": str(tmp_path / "ti.mov"),
        "words": [{"text": "Qual", "start": 0.6, "end": 0.9, "speaker": "offscreen"},
                  {"text": "computador", "start": 1.0, "end": 1.6, "speaker": "offscreen"}]}), encoding="utf-8")
    assert paperedit.main([str(edit), "--work", str(work), "--frames", "0", "--format", "md"]) == 0
    md = (work / "paper-edit.md").read_text(encoding="utf-8")
    r2 = next(line for line in md.splitlines() if line.startswith("| 2 |"))
    assert "| TI, fora de quadro |" in r2 and "voz de fora de quadro sobre o próprio plano" in r2
    assert "Evidência de voz: speakers.json." in md


def test_a_single_presenter_edit_has_no_skit_note(tmp_path):
    edit, work = workspace(tmp_path)
    doc = json.loads(edit.read_text(encoding="utf-8"))
    del doc["takes"][0]["picture"]
    edit.write_text(json.dumps(doc), encoding="utf-8")
    assert paperedit.main([str(edit), "--work", str(work), "--frames", "0", "--format", "md"]) == 0
    assert "Bilhete" not in (work / "paper-edit.md").read_text(encoding="utf-8")


def test_malformed_evidence_is_ignored(tmp_path, capsys):
    edit, work = workspace(tmp_path)
    (work / "ingest.json").write_text('{"schema": "clipforge.vertical-ad-ingest", "takes": [{"nofile": 1}]}',
                                      encoding="utf-8")
    assert paperedit.main([str(edit), "--work", str(work), "--frames", "0", "--format", "md"]) == 0
    assert "ingest.json: ignorado" in capsys.readouterr().out
