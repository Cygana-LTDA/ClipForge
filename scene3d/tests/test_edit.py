"""The scene's edit reader agrees with the vertical ad's own loader (adlib.load_edit), which stays the
authority: same take frames, same output starts, one word per token of the take text."""
import sys

import pytest

from scene3d.validate.edit import EditError, load_edit, load_words, parse_edit, text_words

from .conftest import FIXTURES, ROOT, load_json

EDIT = FIXTURES / "edit" / "edit.json"


@pytest.fixture(scope="module")
def adlib():
    scripts = ROOT / "verticalad" / "scripts" / "comum"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    return pytest.importorskip("adlib")


def test_matches_adlib(adlib):
    speech = pytest.importorskip("speech")
    ours = load_edit(EDIT)
    theirs = adlib.load_edit(EDIT)
    assert ours.fps == theirs.fps
    assert ours.intro_frames == theirs.intro_frames
    assert [k.id for k in ours.takes] == [k.id for k in theirs.takes]
    for a, b in zip(ours.takes, theirs.takes):
        assert a.frames == b.frames
        assert a.start_frame == round(b.out * theirs.fps)
        assert a.audio == b.audio
        assert len(a.words) == len(speech.parse_marked_text(b.text) if b.audio == "voice" else [])


def test_takes_and_words():
    ed = load_edit(EDIT)
    assert [(k.id, k.frames, k.start_frame, len(k.words)) for k in ed.takes] == \
        [("R1", 96, 15, 7), ("B1", 45, 111, 0), ("R2", 120, 156, 7)]
    assert ed.take("R2").caption_y == 1300 and ed.take("R1").caption_y == 1180
    assert ed.take("B1").caption_hidden
    assert text_words("O servidor *caiu|de novo") == ["O", "servidor", "caiu", "de", "novo"]


def test_words_relative_to_take():
    ed = load_edit(EDIT)
    w = load_words(FIXTURES / "edit" / "words.json", ed)
    assert w["R1"][3] == pytest.approx(1.30)
    assert w["R2"][6] == pytest.approx(2.40)


def test_words_from_another_revision_refused(tmp_path):
    ed = load_edit(EDIT)
    words = load_json(FIXTURES / "edit" / "words.json")
    words["R1"] = words["R1"][:-1]
    p = tmp_path / "words.json"
    p.write_text(__import__("json").dumps(words), encoding="utf-8")
    with pytest.raises(EditError, match="revisões diferentes"):
        load_words(p, ed)


@pytest.mark.parametrize("mutate, msg", [
    (lambda d: d.update(schema="x"), "schema"),
    (lambda d: d.update(version=3), "version"),
    (lambda d: d["takes"][1].update(id="R1"), "repetido"),
    (lambda d: d["takes"][0].update(end=0.5), "end <= start"),
    (lambda d: d["takes"][1].update(text="fala"), "não tem fala"),
])
def test_edit_errors_are_explicit(mutate, msg):
    d = load_json(EDIT)
    mutate(d)
    with pytest.raises(EditError, match=msg):
        parse_edit(d, EDIT)
