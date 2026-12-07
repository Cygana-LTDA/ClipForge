"""paperedit.py: the paper-edit table (2026-12-07, Pixel «O chamado que todo T.I. recebe»)."""
import json

import paperedit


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
