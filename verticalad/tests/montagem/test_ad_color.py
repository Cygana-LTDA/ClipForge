"""`grade` as a clipforge.grade (docs/index.html#cor-anuncio): one place decides the colour, an ad with a look of its own keeps every
argument of FFmpeg, and the new colour is the one of the Core, converted once."""
import json
import re
import shutil
import subprocess
import sys

import numpy as np
import pytest

import ad_grade
import adcolor
import adlib
import adpaths
import base_stage
import cached_blocks
import color_preview
import cover_frames
import layer_plan
import module_home
import paperedit
import plate_commands as plates
import plate_filters
import range_preview
import scene_light
import scene_mask
import scene_move
import sheet
import speed_ramp
import take_plates
from media import matte
from media import media_tools

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")
LIGHT = {"id": "luz", "type": "adjust", "values": {"exposure": 0.4, "saturation": 1.2}}
HLG = {"id": "hdr", "type": "hdr", "options": {"transfer": "hlg"}}
MASK = {"parts": [{"id": "rosto", "type": "ellipse"}]}
LOG = {"id": "log", "type": "log", "options": {"profile": "s-log3-cine"}}
RISING = {"id": "sobe", "type": "adjust", "keys": {"exposure": [{"frame": 0, "value": 0}, {"frame": 30, "value": 1}]}}


def grade(*layers, **more) -> dict:
    return {"version": 1, "mathVersion": 1, "layers": list(layers), **more}


def table(name: str, size: int = 65) -> str:
    return f"cor-{name.encode().hex():0<32}-{size}.cube"


CONVERSION, LOOK, WHOLE = table("conversao", 129), table("cor"), table("inteira", 129)
MOVING = "cor-" + "e" * 32 + "-36.f32"


@pytest.fixture
def fake_program(monkeypatch):
    """The answers of the program without the program: the layers say which tables there are."""
    asked = []

    def ask(args, doc):
        asked.append((args, doc))
        layers = doc["layers"]
        first = next((ly for ly in layers if ly["type"] in ("hdr", "log")), None)
        conversion = first and {"layerId": first["id"], "type": first["type"], "expects": next(iter(first["options"].values())),
                               "fromLog": first["type"] == "log"}
        if args[0] == "validate":
            return {"signature": "s", "animated": False, "acts": True, "notices": [], **({"conversion": conversion} if conversion else {})}
        part = args[args.index("--part") + 1]
        look = [ly for ly in layers if ly is not first]
        count = int(args[args.index("--frames") + 1].split(":")[1])
        still = lambda name, size=65: {"file": name, "size": size, "tables": 0, "ready": True}
        stages = [still(CONVERSION, 129)] if part != "look" and first else []
        if part != "conversion" and look:
            if count > 1 and any("keys" in ly for ly in look):
                stages.append({"file": MOVING, "size": 36, "tables": 31, "side": 216, "times": "N+0", "ready": False})
            else:
                stages = [still(WHOLE, 129)] if stages else [still(LOOK)]
        return {"signature": "s", "animated": False, "stages": stages, "notices": [], **({"conversion": conversion} if conversion else {})}
    monkeypatch.setattr(adcolor, "ask", ask)
    monkeypatch.setattr(adcolor, "program", lambda: (None, "programa"))
    return asked


def ad(tmp_path, monkeypatch, look: dict, shape: str = "plain", tonemap: str = "off", both: bool = False, **marks):
    """An ad whose recording says `marks` about its colour; with `both`, the picture of the site does too."""
    plates.fake_probes(monkeypatch, hdr=bool(marks.get("transfer")))
    monkeypatch.setattr(adcolor, "marks_of", lambda path: adcolor.Marks(**{"matrix": "bt709", **({} if path.stem == "site" and not both else marks)}))
    doc = plates.document({"grade": look}, plates.SHAPES[shape], tonemap)
    if both:
        doc["sources"]["site"]["tonemap"] = tonemap
    return plates.load(tmp_path, doc)


def text(ed) -> str:
    return " ".join(str(a) for a in plates.arguments(ed))


# ------------------------------------------------------------------ nothing old changes

GOLDEN = json.loads((module_home.MODULE_DIR / "tests" / "fixtures" / "edit-v2" / "plate-commands.json").read_text(encoding="utf-8"))["commands"]


def test_an_ad_with_a_look_of_its_own_keeps_every_argument_of_ffmpeg(tmp_path, monkeypatch):
    plates.fake_probes(monkeypatch)
    # The program is out of reach in this test: no look of the ad may ask for it.
    made = {name: plates.arguments(plates.load(tmp_path / str(i), doc)) for i, (name, doc) in enumerate(plates.variants())}
    assert made == GOLDEN


def test_the_same_ad_keeps_what_the_other_tools_draw(tmp_path, monkeypatch):
    plates.fake_probes(monkeypatch)
    ed = plates.load(tmp_path, plates.document(plates.LOOKS["adjusted"], {}, "on"))
    k, old = ed.takes[0], ad_grade.grade_filter(ed.data["grade"])
    assert adcolor.plate(ed, k, True) == adcolor.Colour(media_tools.TONEMAP_HDR, old)
    assert adcolor.layer(ed, ed.sources["cam"], True, "x") == adcolor.Colour(media_tools.TONEMAP_HDR, "")
    assert adcolor.identity(ed) == adcolor.finished(ed.data["grade"], ed.path) == old
    assert paperedit.thumb_filter(ed, k, True) == f"{plate_filters.take_video_filter(ed, k, True)},scale={paperedit.THUMB_W}:{paperedit.THUMB_H}:flags=bicubic"
    assert matte.normalize_vf(30, (1080, 1920), True) == f"fps=30,scale=1080:1920:flags=lanczos,{media_tools.TONEMAP_HDR}"
    adcolor.check(ed)


# ------------------------------------------------------------------ the contract

def test_a_clipforge_grade_is_accepted_with_the_vignette_of_the_ad():
    doc = grade(LIGHT, vignette=0.5)
    ad_grade.validate_grade(doc)
    assert adlib.apply_defaults({"grade": doc, "defaults": "neutral"})["grade"] == doc
    assert adcolor.split_document(doc) == (grade(LIGHT), 0.5)
    with pytest.raises(ValueError, match="adcolor"):
        ad_grade.grade_filter(doc)


@pytest.mark.parametrize("doc,message", [
    (grade(LIGHT, preset="neutral"), "mistura .* preset"),
    (grade(LIGHT, exposure=0.2, contrast=1.1), "mistura .*exposure.*contrast"),
    (grade(LIGHT, brilho=1), "unknown field.*brilho"),
    (grade(LIGHT, vignette=2), "vignette"),
    (grade(LIGHT, halation={}), "não desenha halo \\(halation\\)"),
    (grade(LIGHT, halation={"enabled": True}, grain={"values": {"amount": 40}}), "halo .* nem grão de filme \\(grain\\)"),
    (grade(LIGHT, halation={"enabled": False}, grain={"enabled": True}), "não desenha grão"),
    (grade(LIGHT, grain=True), "grain must be an object"),
    (grade({**LIGHT, "mask": MASK}), "não desenha máscara \\(mask\\), e a camada " + LIGHT["id"]),
    (grade({**LIGHT, "enabled": True, "name": "Rosto", "mask": MASK}), "a camada Rosto tem uma"),
    ({"version": 1, "layers": []}, "mathVersion"),
    ({"version": True, "mathVersion": 1, "layers": []}, "version"),
    ({"version": 1, "mathVersion": 1, "layers": {}}, "layers"),
])
def test_a_grade_mixed_or_incomplete_is_refused_at_load(doc, message):
    with pytest.raises(ValueError, match=message):
        ad_grade.validate_grade(doc)


def test_a_halo_and_a_grain_that_are_off_pass():
    ad_grade.validate_grade(grade(LIGHT, halation={"enabled": False, "values": {"strength": 40}}, grain={"enabled": False}))


def test_a_mask_passes_on_a_layer_that_is_off():
    ad_grade.validate_grade(grade(LIGHT, {**LIGHT, "id": "rosto", "enabled": False, "mask": MASK}))


def test_skill_and_core_read_the_same_fixtures(tmp_path):
    folder = module_home.MODULE_DIR.parent / "backend" / "tests" / "ClipForge.Core.Tests" / "Fixtures" / "vertical-ad"
    assert adcolor.is_document(adlib.load_edit(folder / "edit-v2-color-document.json").data["grade"])
    wrong = sorted(folder.glob("edit-v2-invalid-color-document-*.json"))
    assert len(wrong) == 5
    for path in wrong:
        with pytest.raises(ValueError, match="grade"):
            adlib.load_edit(path)


# ------------------------------------------------------------------ one conversion, never two and never none

def test_a_recording_the_grade_converts_does_not_pass_through_the_old_tone_mapping(tmp_path, monkeypatch, fake_program):
    made = text(ad(tmp_path, monkeypatch, grade(HLG, LIGHT), tonemap="auto", matrix="bt2020nc", transfer="hlg"))
    assert WHOLE in made and "tonemap=" not in made and "eq=" not in made
    assert "out_color_matrix=bt709" in made and "colorspace=bt709" in made
    # in the place of the grade: after the frame is cut, before the sharpening
    assert made.index("crop=1080:1920") < made.index(WHOLE) < made.index("unsharp")


def test_a_grade_that_converts_nothing_keeps_the_old_tone_mapping(tmp_path, monkeypatch, fake_program):
    made = text(ad(tmp_path, monkeypatch, grade(LIGHT), tonemap="auto", matrix="bt2020nc", transfer="hlg"))
    assert made.count(media_tools.TONEMAP_HDR) == 1 and made.index("tonemap=") < made.index(LOOK)


@pytest.mark.parametrize("layers,tonemap,transfer,message", [
    ([HLG, LIGHT], "off", "hlg", "ninguém a converteria"),
    ([LIGHT], "off", "pq", "ninguém a converteria"),
    ([HLG, LIGHT], "auto", "pq", "PQ e o grade converte de HLG"),
    ([LOG, LIGHT], "auto", "hlg", "HLG e o grade converte de S-LOG3"),
    ([HLG, LIGHT], "auto", "", "nenhuma fonte do vídeo"),
    ([LOG, LIGHT], "off", "", "nenhuma fonte do vídeo"),
])
def test_converting_twice_or_not_at_all_stops_the_build(tmp_path, monkeypatch, fake_program, layers, tonemap, transfer, message):
    ed = ad(tmp_path, monkeypatch, grade(*layers), tonemap=tonemap, transfer=transfer)
    with pytest.raises(ValueError, match=message):
        plates.arguments(ed)


@pytest.mark.parametrize("layer,marks,read", [
    (LOG, {"matrix": "", "silent": True}, "bt709"), (LOG, {"matrix": "bt2020nc"}, ""), (LOG, {"matrix": ""}, ""),
    (HLG, {"matrix": "", "silent": True}, "bt2020"), (HLG, {"matrix": "bt2020nc", "transfer": "hlg"}, "")])
@pytest.mark.parametrize("shape", ["plain", "layers"])
def test_a_recording_that_names_no_matrix_is_read_as_the_edicao_reads_it(tmp_path, monkeypatch, fake_program, layer, marks, read, shape):
    made = text(ad(tmp_path, monkeypatch, grade(layer, LIGHT), shape, "auto" if layer is LOG or "transfer" in marks else "on", **marks))
    before = made[:made.index(WHOLE if shape == "plain" else CONVERSION)]
    assert before[before.rindex("scale=flags=bicubic"):].startswith("scale=flags=bicubic" + (f":in_color_matrix={read}," if read else ",format"))


def test_a_log_grade_converts_what_was_filmed_and_no_screen(tmp_path, monkeypatch, fake_program):
    ed = ad(tmp_path, monkeypatch, grade(LOG, LIGHT), "layers", "auto")
    ed.sources["site"].kind, ed.sources["site"].tonemap = "screen", "auto"
    screen, person = adcolor.layer(ed, ed.sources["site"], False, "a"), adcolor.layer(ed, ed.sources["cam"], False, "b")
    assert (screen.under, screen.convert) == ("", "")
    assert CONVERSION in person.under and person.convert == person.under


# ------------------------------------------------------------------ the take and the person cut out of it

def test_the_person_is_converted_as_the_take_and_the_look_covers_both(tmp_path, monkeypatch, fake_program):
    ed = ad(tmp_path, monkeypatch, grade(HLG, LIGHT, vignette=0.5), "layers", "auto", both=True, matrix="bt2020nc", transfer="hlg")
    asked = []
    monkeypatch.setattr(matte, "matte_key", lambda *a, **k: asked.append(k) or ("fonte", "recorte", None))
    made = text(ed)
    # the picture under everything and the layer without a cut-out, each with the same table; the cut-out asks for it too
    assert made.count(CONVERSION) == 2 and "tonemap=" not in made
    assert {CONVERSION in k["convert"] for k in asked} == {True}
    assert made.count(LOOK) == 1 and made.rindex("overlay=") < made.index(LOOK) < made.index("vignette=") < made.index("unsharp")
    assert matte.normalize_vf(30, (1080, 1920), True, asked[0]["convert"]) == f"fps=30,scale=1080:1920:flags=lanczos,{asked[0]['convert']}"


def test_a_folder_cut_out_with_another_conversion_is_refused(tmp_path, monkeypatch, fake_program):
    ed = ad(tmp_path, monkeypatch, grade(HLG, LIGHT), "layers", "auto", transfer="hlg")
    info = {"fps": 30, "start": 0.0, "frames": 900, "width": 1080, "height": 1920, "source": str(tmp_path / "cam.mp4")}
    monkeypatch.setattr(matte, "read_matte_folder", lambda folder: {"fgr": tmp_path / "cam.mp4", "pha": tmp_path / "cam.mp4", "info": info})
    ed.takes[0].layers[0]["matte"] = "recorte"
    with pytest.raises(ValueError, match="matte.py --edit edit.json"):
        plates.arguments(ed)
    info["conversion"] = adcolor.layer(ed, ed.sources["cam"], True, "cam0").convert
    plates.arguments(ed)


def test_a_picture_marked_otherwise_enters_the_mix_as_bt709(tmp_path, monkeypatch, fake_program):
    ed = ad(tmp_path, monkeypatch, grade(LIGHT), "layers", matrix="smpte170m")
    assert adcolor.layer(ed, ed.sources["cam"], False, "x").under == adcolor.back("bt709")
    assert adcolor.layer(ed, ed.sources["site"], False, "x").under == ""


# ------------------------------------------------------------------ a colour that moves

def test_the_keys_count_the_frames_of_the_ad(tmp_path, monkeypatch, fake_program):
    ed = ad(tmp_path, monkeypatch, grade(RISING))
    made = text(ed)
    k = ed.takes[0]
    first = round(k.out * 30) - 3                       # videoLead 0.1 s
    assert [a[a.index("--frames") + 1] for a, _ in fake_program if "--frames" in a and a[a.index("--part") + 1] == "look"][-1] == f"{first}:{k.frames + 3}"
    assert f"movie=filename=<{MOVING}>:f=rawvideo" in made and "haldclut=interp=tetrahedral" in made
    # one picture alone takes one table, of its own frame
    paperedit.thumb_filter(ed, k, False, clock=12)
    assert fake_program[-1][0][fake_program[-1][0].index("--frames") + 1] == "12:1"


def test_a_held_picture_is_repeated_before_the_colour_that_moves(tmp_path, monkeypatch, fake_program):
    made = text(ad(tmp_path, monkeypatch, grade(RISING), "freeze"))
    assert made.count(plate_filters.FREEZE_LOOP) == 1 and made.index(plate_filters.FREEZE_LOOP) < made.index("movie=")
    made = text(ad(tmp_path, monkeypatch, grade(LIGHT), "freeze"))
    assert made.count(plate_filters.FREEZE_LOOP) == 1 and made.index(LOOK) < made.index(plate_filters.FREEZE_LOOP)
    made = text(ad(tmp_path, monkeypatch, grade(RISING), "layers-freeze"))
    assert plate_filters.FREEZE_LOOP in made.split("[b0]")[0] and plate_filters.FREEZE_LOOP not in made[made.rindex("overlay="):]


def test_a_colour_that_moves_goes_over_the_frames_a_ramp_picked(tmp_path, monkeypatch, fake_program):
    ed = ad(tmp_path, monkeypatch, grade(RISING), "slow")
    seen = {}
    monkeypatch.setattr(speed_ramp, "ramp_plate", lambda ed, k, src, vf, frames, ramp, tmp, dst, post_vf="": seen.update(vf=vf, post=post_vf))
    next(iter(take_plates.plate_jobs(ed, tmp_path, {0})))[4](tmp_path / "x.mp4")
    assert "movie=" not in seen["vf"] and "movie=" in seen["post"] and seen["post"].index("movie=") < seen["post"].index("unsharp")


def test_the_filters_of_ffmpeg_are_the_ones_of_the_edicao():
    """GradeGraph.cs writes the same filters in C#, and SequenceGradeTests reads the same example: whoever changes one of the two changes the example, and
    the other side fails."""
    example = json.loads((module_home.MODULE_DIR.parent / "backend/tests/ClipForge.Api.Tests/Fixtures/color-filter.json").read_text(encoding="utf-8"))
    still = {"stages": [{"file": LOOK, "size": 65, "tables": 0}]}
    for matrix, back in example["back"].items():
        assert adcolor.through(still, 30, "x", matrix).startswith(f"{example['still']},{back},setparams=".replace("{table}", f"<{LOOK}>"))
    assert adcolor.through(still, 30, "x", "bt709", "bt709").startswith(example["stillFromLog"].replace("{table}", f"<{LOOK}>") + ",")

    moving = example["moving"]
    picture, tables, joined = adcolor.through({"stages": [{"file": MOVING, "size": 36, "tables": 6, "side": 216, "times": "N+0"}]}, 30, "x", "bt709").split(";")
    assert picture.endswith(f",{moving['picture']}[x0q]")
    assert f"pixel_format={moving['tablesFormat']}\\:" in tables and tables.endswith(moving["tablesClock"].replace("{times}", "N+0") + "[x0t]")
    assert joined == f"[x0q][x0t]{moving['apply']},{adcolor.back('bt709')}"


# ------------------------------------------------------------------ names, files and the program

def test_keys_name_the_table_and_ffmpeg_gets_its_path(tmp_path, monkeypatch, fake_program):
    ed = ad(tmp_path, monkeypatch, grade(LIGHT))
    made = plates.arguments(ed)
    assert str(tmp_path) not in json.dumps(made)
    path = adcolor.tables_folder() / LOOK
    with pytest.raises(RuntimeError, match="não gravou"):
        adcolor.ready(made[made.index("-vf") + 1])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("tabela")
    ready = adcolor.ready(made)
    assert f"lut3d=file={media_tools.ff_value(str(path))}:interp=tetrahedral" in ready[ready.index("-vf") + 1]
    assert not any("<cor-" in str(a) for a in ready)
    with pytest.raises(RuntimeError, match="ninguém pediu"):
        adcolor.ready(f"lut3d=file=<{table('outra')}>")


def negative(name: str) -> str:
    """A table on the disk that turns a picture into its negative, and the filter that names it."""
    corners = [f"{1 - r} {1 - g} {1 - b}" for b in (0, 1) for g in (0, 1) for r in (0, 1)]
    path = adcolor.tables_folder() / table(name, 2)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("LUT_3D_SIZE 2\n" + "\n".join(corners) + "\n", encoding="utf-8")
    return f"lut3d=file=<{path.name}>"


@needs_ffmpeg
def test_who_runs_ffmpeg_puts_the_table_in_the_place_of_its_name(tmp_path):
    """media_tools.run and the cut-out: with the name left in the command FFmpeg looks for a file called «<cor-…>»."""
    light, dark = tmp_path / "claro.png", tmp_path / "escuro.png"
    media_tools.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0xe0e0e0:s=16x16", "-frames:v", "1", str(light)])
    media_tools.run(["ffmpeg", "-v", "error", "-i", str(light), "-vf", negative("negativo"), "-frames:v", "1", str(dark)])
    shown = subprocess.run(["ffmpeg", "-v", "error", "-i", str(dark), "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    assert {round(v / 10) for v in shown} == {3}


def test_who_imports_the_colour_of_the_ad_is_signed_up_in_the_tools():
    """In a program of its own: here another test may have imported it."""
    code = f"import sys; sys.path.insert(0, {str(adpaths.SCRIPTS)!r}); import adpaths, adcolor; from media import media_tools; print(media_tools._fill_colours is adcolor.ready)"
    assert subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip() == "True"


@needs_ffmpeg
def test_the_cut_out_reads_the_recording_through_the_table_of_the_grade(tmp_path, monkeypatch):
    seen = []

    class Network:
        def run(self, _, feeds):
            seen.append(float(feeds["src"].mean()))
            _, _, h, w = feeds["src"].shape
            return [feeds["src"], np.ones((1, 1, h, w), np.float32), *(np.zeros((1, 1, 1, 1), np.float32) for _ in range(4))]
    model = tmp_path / "rvm.onnx"
    model.write_bytes(b"x")
    monkeypatch.setenv(matte.MODEL_ENV, str(model))
    monkeypatch.setenv("CLIPFORGE_RVM_ALLOW_UNKNOWN", "1")
    monkeypatch.setattr(matte, "_session", lambda _: Network())
    raw = tmp_path / "claro.mp4"
    media_tools.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0xe0e0e0:s=64x64:r=30:d=0.5", "-pix_fmt", "yuv420p", str(raw)])
    for convert in ("", negative("recorte")):
        matte.matte_frames(raw, 0.1, 3, width=64, warmup=0.0, cuts=[], convert=convert, log=lambda *_: None)
    assert seen[0] > 0.8 and seen[-1] < 0.2


def test_an_answer_is_kept_until_the_table_goes(tmp_path, monkeypatch, fake_program):
    adcolor.tables(grade(LIGHT), None, "look")
    (adcolor.tables_folder()).mkdir(parents=True, exist_ok=True)
    (adcolor.tables_folder() / LOOK).write_text("tabela")
    before = len(fake_program)
    adcolor.tables(grade(LIGHT), None, "look")
    adcolor.tables(grade(LIGHT), None, "look", clock=90, count=60)       # nothing moves: the same table in every take
    assert len(fake_program) == before
    (adcolor.tables_folder() / LOOK).unlink()
    adcolor.tables(grade(LIGHT), None, "look")
    assert len(fake_program) == before + 1


@pytest.mark.parametrize("stage", [{"file": "../fora.cube", "size": 65, "tables": 0}, {"file": MOVING, "size": 36, "tables": 3, "side": 216, "times": "N'[x]"}])
def test_what_the_program_says_is_checked_before_it_enters_a_filter(monkeypatch, stage):
    monkeypatch.setattr(adcolor, "program", lambda: (None, "programa"))
    monkeypatch.setattr(adcolor, "ask", lambda args, doc: {"stages": [stage]})
    with pytest.raises(RuntimeError, match="não entendi"):
        adcolor.tables(grade(LIGHT), None, "look")


@pytest.mark.parametrize("field,value", [("kind", "screen"), ("tonemap", "on")])
def test_a_source_that_changes_what_is_converted_makes_the_base_again(tmp_path, monkeypatch, fake_program, field, value):
    """The person's layer has a source of its own, and what the edit says of it decides whether the grade converts it."""
    def key(look):
        ed = ad(tmp_path, monkeypatch, look, "layers", "auto")
        site = ed.sources["site"]
        site.kind, site.tonemap = "camera", "auto"
        before = base_stage.base_receipt(ed, tmp_path).key
        setattr(site, field, value)
        return before, base_stage.base_receipt(ed, tmp_path).key
    before, after = key(grade(LOG, LIGHT))
    assert before != after
    before, after = key(plates.LOOKS["adjusted"]["grade"])
    assert before == after                              # the receipts of the ads made before stay


@pytest.mark.parametrize("layers,shape,made", [
    ((LIGHT,), "plain", LOOK), ((HLG, LIGHT), "plain", WHOLE), ((HLG, LIGHT), "layers", CONVERSION), ((HLG, LIGHT), "layers", LOOK), ((RISING,), "plain", MOVING), ((RISING,), "slow", MOVING)])
def test_the_base_is_kept_by_the_tables_and_not_by_the_version_of_the_program(tmp_path, monkeypatch, fake_program, layers, shape, made):
    """Another program that makes the same tables keeps the base, and one that makes another table of the same grade does not."""
    ed = ad(tmp_path, monkeypatch, grade(*layers), shape, "auto", **({"matrix": "bt2020nc", "transfer": "hlg"} if HLG in layers else {}))
    before = base_stage.base_receipt(ed, tmp_path).key
    monkeypatch.setattr(adcolor, "program", lambda: (None, "outro programa"))
    assert base_stage.base_receipt(ed, tmp_path).key == before
    answer = adcolor.ask
    monkeypatch.setattr(adcolor, "ask", lambda args, doc: json.loads(json.dumps(answer(args, doc)).replace(made, made.replace("0", "1") if "0" in made else made.replace("e", "f"))))
    monkeypatch.setattr(adcolor, "program", lambda: (None, "mais um programa"))
    assert base_stage.base_receipt(ed, tmp_path).key != before


def test_a_technical_table_that_is_missing_stops_the_build_at_the_check(tmp_path, monkeypatch, color_program):
    lut = {"id": "tecnica", "type": "lut", "options": {"table": "b" * 64, "role": "technical", "expects": "s-log3-cine", "produces": "bt709"}}
    ed = ad(tmp_path, monkeypatch, grade(lut, LIGHT), tonemap="auto", matrix="", silent=True)
    with pytest.raises(ValueError, match="b{8}"):
        adcolor.check(ed)


def test_without_dotnet_the_message_says_what_to_install(monkeypatch, tmp_path):
    monkeypatch.delenv(adcolor.PROGRAM_ENV)
    monkeypatch.setattr(adcolor, "PROGRAM_DIR", tmp_path)
    monkeypatch.setattr(adcolor.shutil, "which", lambda name: None)
    with pytest.raises(RuntimeError, match="SDK do .NET 10"):
        adcolor.program()


def test_the_program_follows_its_source_and_not_the_end_of_the_lines(tmp_path):
    for folder in adcolor.PROGRAM_SOURCES:
        (tmp_path / folder / "obj").mkdir(parents=True)
        (tmp_path / folder / "a.cs").write_bytes(b"um\ndois\n")
        (tmp_path / folder / "obj" / "gerado.cs").write_text("x")
    first = adcolor.source_id(tmp_path)
    (tmp_path / adcolor.PROGRAM_SOURCES[1] / "a.cs").write_bytes(b"um\r\ndois\r\n")
    (tmp_path / adcolor.PROGRAM_SOURCES[1] / "obj" / "gerado.cs").write_text("y")
    assert adcolor.source_id(tmp_path) == first
    (tmp_path / adcolor.PROGRAM_SOURCES[1] / "a.cs").write_bytes(b"um\ntres\n")
    assert adcolor.source_id(tmp_path) != first


def test_the_sheet_of_a_recording_shows_the_conversion_of_the_ad(tmp_path, monkeypatch, fake_program):
    ed = ad(tmp_path, monkeypatch, grade(HLG, LIGHT), tonemap="auto", transfer="hlg")
    convert = adcolor.raw(ed.path, tmp_path / "cam.mp4", True)
    assert CONVERSION in convert and LOOK not in convert
    made = sheet.frame_filters((1080, 1920), True, 0, 4, tmp_path / "f.ttf", None, 270, convert)
    assert convert in made and media_tools.TONEMAP_HDR not in made


# ------------------------------------------------------------------ the frames of a cover

def cover(monkeypatch, ed, *args: str, source: str = "cam.mp4") -> tuple[int, list[list[str]]]:
    """(exit code, the commands of FFmpeg, with <pasta> for the folder) of cover_frames.py over a source of an ad."""
    made = []
    monkeypatch.setattr(media_tools, "ffprobe_json", lambda path: {"format": {"duration": "9.0"}})
    monkeypatch.setattr(media_tools, "run", lambda cmd, **_: made.append([str(a).replace("\\", "/").replace(ed.path.parent.as_posix(), "<pasta>") for a in cmd]))
    code = cover_frames.main([str(ed.path.parent / source), "--out", str(ed.path.parent / "capa"), *args])
    return code, made


BT2446A = "libplacebo=tonemapping=bt.2446a:colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv:format=yuv420p"


@pytest.mark.parametrize("transfer,vf", [("hlg", BT2446A), ("", "null")])
@pytest.mark.parametrize("look", ["lotus-dark", {"preset": "neutral", "exposure": 0.3, "vignette": 0.5}])
def test_the_cover_of_an_ad_with_a_look_of_its_own_keeps_every_argument_of_ffmpeg(tmp_path, monkeypatch, look, transfer, vf):
    # The program is out of reach in this test, as in the one of the plates.
    for i, more in enumerate(([], ["--edit"])):
        ed = ad(tmp_path / str(i), monkeypatch, look, tonemap="auto", transfer=transfer)
        named = more and [*more, str(ed.path)]
        assert cover(monkeypatch, ed, "--pick", "0.8", *named) == (0, [
            ["ffmpeg", "-v", "error", "-ss", "0.800", "-i", "<pasta>/cam.mp4", "-frames:v", "1", "-vf", vf, "<pasta>/capa/rosto-0.8s.png"]])
        assert cover(monkeypatch, ed, "--from", "1", "--to", "2", "--count", "2", *named) == (0, [
            *(["ffmpeg", "-v", "error", "-y", "-ss", f"{n + 1}.000", "-i", "<pasta>/cam.mp4", "-frames:v", "1", "-vf", f"{vf},scale=270:-2",
               f"<pasta>/capa/_cell0{n}.png"] for n in range(2)),
            ["ffmpeg", "-v", "error", "-y", "-i", "<pasta>/capa/_cell00.png", "-i", "<pasta>/capa/_cell01.png", "-filter_complex",
             "xstack=inputs=2:layout=0_0|w0_0:fill=black", "<pasta>/capa/prancha.jpg"]])
        info = json.loads((ed.path.parent / "capa" / "prancha.json").read_text(encoding="utf-8"))
        assert list(info) == ["source", "hdr", "columns", "rows", "times"]


def test_the_cover_asks_for_the_colour_of_the_ad(tmp_path, monkeypatch, fake_program, capsys):
    ed = ad(tmp_path, monkeypatch, grade(HLG, LIGHT, vignette=0.5), tonemap="auto", matrix="bt2020nc", transfer="hlg")
    code, ((*_, vf, _),) = cover(monkeypatch, ed, "--pick", "0.8", "--edit", str(ed.path))
    # Conversion and look in one table, as in the plate; the vignette belongs to the frame of the video.
    assert code == 0 and vf.count("lut3d") == 1 and WHOLE in vf and "tonemap" not in vf and "vignette" not in vf
    # Without a conversion in the grade, the recording takes the tone mapping of the ad, not the one of the old covers.
    old = ad(tmp_path / "b", monkeypatch, grade(LIGHT), tonemap="auto", matrix="bt2020nc", transfer="hlg")
    _, cells = cover(monkeypatch, old, "--from", "0", "--to", "1", "--count", "2", "--edit", str(old.path))
    assert all(cell[-2].startswith(media_tools.TONEMAP_HDR + ",") and LOOK in cell[-2] and cell[-2].endswith(",scale=270:-2") for cell in cells[:2])
    assert cover(monkeypatch, ed, "--pick", "1", "--edit", str(ed.path), source="base.mp4") == (2, [])
    assert "tire o --edit" in capsys.readouterr().err
    wrong = ad(tmp_path / "c", monkeypatch, grade(LOG, HLG), tonemap="auto", matrix="bt2020nc", transfer="hlg")
    assert cover(monkeypatch, wrong, "--pick", "1", "--edit", str(wrong.path)) == (2, [])
    assert "HLG" in capsys.readouterr().err


@pytest.mark.parametrize("shape,second,frame", [
    ("plain", 0.5, 6), ("plain", 1.0, 21), ("plain", 0.42, 4), ("plain", 1.46, 35), ("plain", 1.6, None), ("plain", 0.2, None),
    ("freeze", 0.0, 6), ("slow", 0.0, 3), ("slow", 0.68, 35), ("slow", 0.8, None)])
def test_the_cover_of_a_colour_that_moves_has_the_one_of_its_instant(tmp_path, monkeypatch, fake_program, capsys, shape, second, frame):
    """The take shows 0.5 to 1.5 s of the camera from frame 6 on, after an intro that shows the 3 frames before it; the site is shown at half the speed, those 3 frames too."""
    ed = ad(tmp_path, monkeypatch, grade(RISING), shape)
    source = "cam" if shape == "plain" else "site"
    assert cover_frames.shown_at(ed, source, second) == frame
    fake_program.clear()
    code, _ = cover(monkeypatch, ed, "--pick", str(second), "--edit", str(ed.path), source=f"{source}.mp4")
    asked = [args[args.index("--frames") + 1] for args, _ in fake_program if args[0] == "tables"]
    assert code == 0 and f"{30 if frame is None else frame}:1" in asked
    assert ("não aparece no vídeo" in capsys.readouterr().out) == (frame is None)


def test_the_real_program_refuses_a_wrong_layer_in_portuguese(color_program):
    with pytest.raises(ValueError, match="luz.*exposure"):
        adcolor.described(grade({**LIGHT, "values": {"exposure": 99}}))


# ------------------------------------------------------------------ the colour itself, in FFmpeg

W, H = 1080, 1920
CELL = 120


def patches() -> np.ndarray:
    """A frame of flat squares, each with its own colour."""
    rng = np.random.default_rng(7)
    small = rng.random((H // CELL, W // CELL, 3))
    small[:3] = np.linspace(0, 1, 27).reshape(3, 9)[..., None]         # greys
    return np.repeat(np.repeat(small, CELL, 0), CELL, 1)


def record(path, rgb: np.ndarray, tags: str, pix: str, matrix: str, frames: int = 4) -> None:
    raw = (rgb * 65535 + 0.5).astype("<u2").tobytes() * frames
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
                    "-vf", f"scale=out_color_matrix={matrix}:out_range=tv,format={pix},setparams={tags}", "-c:v", "ffv1", str(path)], input=raw, check=True)


WEIGHTS = {"bt709": (.2126, .0722), "bt2020": (.2627, .0593)}


def levels(path, pix: str = "yuv420p") -> np.ndarray:
    """Y, Cb and Cr of each square of the first frame, in levels of 8 bits, as the file has them: read here, because `scale` adds an error of
    its own. The middle of a square, averaged: on the way to 8 bits FFmpeg spreads what is between two levels over the neighbours."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", pix, "-"],
                         capture_output=True, check=True).stdout
    frame = np.frombuffer(raw, "<u2").astype(float) / 4 if pix.endswith("10le") else np.frombuffer(raw, np.uint8).astype(float)
    out = []
    for plane, side in ((frame[:W * H], 1), (frame[W * H:W * H * 5 // 4], 2), (frame[W * H * 5 // 4:], 2)):
        cell = CELL // side
        cells = plane.reshape(H // CELL, cell, W // CELL, cell)
        out.append(cells[:, cell // 4:-cell // 4, :, cell // 4:-cell // 4].mean((1, 3)))
    return np.stack(out, -1)


def rgb_of(coded: np.ndarray, matrix: str) -> np.ndarray:
    y, u, v = (coded[..., 0] - 16) / 219, (coded[..., 1] - 128) / 224, (coded[..., 2] - 128) / 224
    kr, kb = WEIGHTS[matrix]
    red, blue = y + 2 * (1 - kr) * v, y + 2 * (1 - kb) * u
    return np.stack([red, (y - kr * red - kb * blue) / (1 - kr - kb), blue], -1)


def coded_of(rgb: np.ndarray) -> np.ndarray:
    kr, kb = WEIGHTS["bt709"]
    red, green, blue = np.moveaxis(np.clip(rgb, 0, 1), -1, 0)
    y = kr * red + (1 - kr - kb) * green + kb * blue
    return np.stack([16 + 219 * y, 128 + 112 * (blue - y) / (1 - kb), 128 + 112 * (red - y) / (1 - kr)], -1)


def sample(cube, colours: np.ndarray) -> np.ndarray:
    """A .cube of the Core at `colours`, between its points as GradeTable.Sample does: with tetrahedra."""
    text_ = cube.read_text(encoding="utf-8")
    size = int(re.search(r"LUT_3D_SIZE (\d+)", text_)[1])
    body = text_[re.search(r"^[-0-9.]+ [-0-9.]+ [-0-9.]+$", text_, re.M).start():]
    values = np.fromstring(body, sep=" ", dtype=np.float32).reshape(size, size, size, 3)      # blue, green, red
    out = []
    for c in colours.reshape(-1, 3):
        at = np.clip(c, 0, 1) * (size - 1)
        low = np.minimum(at.astype(int), size - 2)
        part = at - low
        corner, now = low.copy(), values[tuple(low[::-1])].astype(float)
        for axis in np.argsort(-part, kind="stable"):
            step = corner.copy()
            step[axis] += 1
            now = now + part[axis] * (values[tuple(step[::-1])] - values[tuple(corner[::-1])])
            corner = step
        out.append(now)
    return np.array(out).reshape(colours.shape)


def real(folder, look: dict, shape: dict | None = None, tonemap: str = "auto"):
    return plates.load(folder, plates.document({"grade": look}, {"start": 0.0, "end": 0.1, **(shape or {})}, tonemap) | {"intro": {"seconds": 0.0, "videoLead": 0}})


def draw(ed, folder, name: str):
    """The plate of the only take, by the command of the build, kept without loss: x264 moves a flat colour by up to 0.3 of a level more, and by
    how much depends on its threads."""
    out, run = folder / f"{name}.mkv", media_tools.run
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(media_tools, "run", lambda args, *a, **k: run(
            [*args[:args.index("libx264")], "ffv1", "-pix_fmt", "yuv420p", args[-1]] if "libx264" in args else args, *a, **k))
        take_plates.build_plates(ed, folder / "work", None, {0: out})
    return levels(out)


@pytest.fixture(scope="module")
def tables_of_the_module(tmp_path_factory):
    return tmp_path_factory.mktemp("tabelas")


@pytest.fixture
def real_tables(color_program, tables_of_the_module, monkeypatch):
    """The real program, with the tables of the tests below kept from one to the next."""
    monkeypatch.setattr(adcolor, "tables_folder", lambda: tables_of_the_module)


@pytest.fixture(scope="module")
def drawn():
    return {}


@pytest.fixture
def plain_plates(drawn):
    """(the ad, the levels of its plate) of a take without layers, drawn once for the two tests that look at it."""
    def make(folder, layers, tags, pix, matrix):
        record(folder / "cam.mkv", patches(), tags, pix, matrix)
        shutil.move(folder / "cam.mkv", folder / "cam.mp4")
        ed = real(folder, grade(*layers))
        if matrix not in drawn:
            drawn[matrix] = draw(ed, folder, "placa")
        return ed, drawn[matrix]
    return make


SDR_TAGS = "range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709"
HLG_TAGS = "range=tv:colorspace=bt2020nc:color_primaries=bt2020:color_trc=arib-std-b67"


@needs_ffmpeg
@pytest.mark.render
@pytest.mark.parametrize("layers,tags,pix,matrix", [([LIGHT], SDR_TAGS, "yuv420p", "bt709"), ([HLG, LIGHT], HLG_TAGS, "yuv420p10le", "bt2020")],
                         ids=["ordinary", "hlg"])
def test_the_plate_has_the_colour_of_the_core(tmp_path, real_tables, plain_plates, layers, tags, pix, matrix):
    ed, made = plain_plates(tmp_path, layers, tags, pix, matrix)
    name, = adcolor.TOKEN.findall(" ".join(str(a) for a in plates.arguments(ed)))
    expected = coded_of(sample(adcolor.tables_folder() / name, rgb_of(levels(tmp_path / "cam.mp4", pix), matrix)))
    assert np.abs(made - expected).max() <= 2


@needs_ffmpeg
@pytest.mark.render
@pytest.mark.parametrize("layers,tags,pix,matrix", [([LIGHT], SDR_TAGS, "yuv420p", "bt709"), ([HLG, LIGHT], HLG_TAGS, "yuv420p10le", "bt2020")],
                         ids=["ordinary", "hlg"])
def test_the_cover_and_the_plate_have_the_same_colour(tmp_path, real_tables, plain_plates, layers, tags, pix, matrix):
    ed, made = plain_plates(tmp_path, layers, tags, pix, matrix)
    assert cover_frames.main([str(tmp_path / "cam.mp4"), "--out", str(tmp_path), "--pick", "0", "--edit", str(ed.path)]) == 0
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(tmp_path / "rosto-0s.png"), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    middle = np.frombuffer(raw, np.uint8).reshape(H, W, 3)[CELL // 2::CELL, CELL // 2::CELL] / 255
    # The PNG has only the colours of the screen: what the plate codes past them is compared clipped, as a player shows it.
    assert np.abs(middle - np.clip(rgb_of(made, "bt709"), 0, 1)).max() * 255 <= 2.5


@needs_ffmpeg
@pytest.mark.render
@pytest.mark.parametrize("layers,tags,pix,matrix", [([LIGHT], SDR_TAGS, "yuv420p", "bt709"), ([HLG, LIGHT], HLG_TAGS, "yuv420p10le", "bt2020")],
                         ids=["ordinary", "hlg"])
def test_the_person_and_the_take_have_the_same_colour(tmp_path, monkeypatch, real_tables, plain_plates, layers, tags, pix, matrix):
    _, alone = plain_plates(tmp_path, layers, tags, pix, matrix)
    shutil.copy(tmp_path / "cam.mp4", tmp_path / "site.mp4")
    # The same recording under and as the person, who covers the right half: the network is not what is tested.
    doc_shape = {"layers": [{"source": "cam", "matte": "auto", "start": 0.0}]}
    ed = real(tmp_path, grade(*layers), doc_shape)

    def cut_out(src, start, frames, *, fps, tonemap, warmup, convert=""):
        vf = media_tools.with_colours(matte.normalize_vf(fps, (W, H), tonemap, convert)) + ",format=rgb24"
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-vf", vf, "-frames:v", str(frames), "-f", "rawvideo", "-"],
                             capture_output=True, check=True).stdout
        alpha = np.zeros((H, W), np.uint8)
        alpha[:, W // 2:] = 255
        for name, data, pix_in, pix_out in (("fgr", raw, "rgb24", "yuv444p"), ("pha", alpha.tobytes() * frames, "gray", "gray")):
            encoder = matte._encoder(tmp_path / f"{name}.mp4", (W, H), fps, pix_in, pix_out)
            encoder.communicate(data)
        return {"fgr": tmp_path / "fgr.mp4", "pha": tmp_path / "pha.mp4"}
    monkeypatch.setattr(matte, "matte_frames", cut_out)
    monkeypatch.setattr(matte, "matte_key", lambda *a, **k: ("fonte", "recorte", None))
    apart = np.delete(np.abs(draw(ed, tmp_path, "com") - alone), W // CELL // 2, 1)       # the square the cut-out ends in is of both
    # A take with layers passes through 8 bits once more before the look, and the cut-out goes to RGB of 8 bits and back for the network: that
    # trip is most of the difference (about one level darker, before the look).
    assert apart.max() <= 3 and apart.mean() <= 0.5


@needs_ffmpeg
@pytest.mark.render
@pytest.mark.parametrize("way", ["single", "blocks", "range"])
def test_the_base_keeps_the_colour_of_the_plate(tmp_path, monkeypatch, fake_program, way):
    """The black of the opening names no matrix: joined to it, a plate was converted, and the ad left some levels away from its own plate."""
    (tmp_path / "cam.mp4").touch()
    ed, plate = real(tmp_path, grade(LIGHT), tonemap="off"), tmp_path / "placa.mkv"
    record(plate, patches(), SDR_TAGS, "yuv420p", "bt709", ed.takes[0].frames)
    monkeypatch.setattr(take_plates, "build_plates", lambda _ed, _work, _cache, outs: [shutil.copy(plate, out) for out in outs.values()])
    if way == "range":
        base = range_preview.range_base(ed, tmp_path, None, 0, 1, tmp_path)
    else:
        base_stage.stage_base(ed, tmp_path, None, blocks=way == "blocks")
        base = tmp_path / "base.mp4"
    assert np.abs(levels(base) - levels(plate)).max() <= 1       # the 0.3 of x264, and its luck with the noise of the 8 bits


# ------------------------------------------------------------------ a recording in Log that nothing converts

SONY = {"streams": [{"codec_type": "video", "pix_fmt": "yuv422p10le"}], "format": {"tags": {"major_brand": "XAVC"}}}


def filmed(tmp_path, monkeypatch, look, probe, tonemap="auto"):
    ed = ad(tmp_path, monkeypatch, look, tonemap=tonemap)
    ed.sources["cam"].path.touch()
    monkeypatch.setattr(media_tools, "ffprobe_json", lambda path: probe)
    adcolor._hint.cache_clear()
    return ed


# what the warning says to do, which is not the same for every grade
SWAP, ADD, CONVERT = "Troque o grade inteiro por um ajuste de cor da área Edição", "ponha no grade, antes das outras camadas", "Converta a gravação antes"


@pytest.mark.parametrize("look,tonemap,way", [
    ({"preset": "neutral"}, "auto", SWAP), ({"preset": "neutral"}, "off", SWAP), ({"preset": "neutral"}, "on", None), (grade(LIGHT), "auto", ADD),
    (grade(LOG, LIGHT), "auto", None), (grade(LOG, LIGHT), "off", None), (grade(HLG, LIGHT), "auto", CONVERT)])
def test_a_recording_that_seems_log_is_told_only_when_nothing_converts_it(tmp_path, monkeypatch, fake_program, look, tonemap, way):
    told, answer = {"type": "log", "reason": "A câmera é Sony.", "profiles": [{"name": "s-log3", "label": "Sony S-Log3"}]}, adcolor.ask
    ed = filmed(tmp_path, monkeypatch, look, SONY, tonemap)
    before = base_stage.base_receipt(ed, tmp_path).key, repr(ed)
    monkeypatch.setattr(adcolor, "ask", lambda args, doc: told if args[0] == "hint" else answer(args, doc))
    said = adcolor.log_warnings(ed)
    assert len(said) == (way is not None)
    if way:
        assert "cam" in said[0] and "parece ser Log. A câmera é Sony." in said[0] and "É só um aviso" in said[0] and "Se não for, não mude nada." in said[0]
        assert [w for w in (SWAP, ADD, CONVERT) if w in said[0]] == [way] and ("Sony S-Log3 (s-log3)" in said[0]) == (way != CONVERT)
    assert (base_stage.base_receipt(ed, tmp_path).key, repr(ed)) == before


def test_the_question_about_log_never_stops_the_ad(tmp_path, monkeypatch):
    ed = filmed(tmp_path, monkeypatch, {"preset": "neutral"}, SONY)               # the program is out of reach here
    said, = adcolor.log_warnings(ed)
    assert said.startswith("não deu para conferir se a gravação cam") and "\n" not in said
    for ordinary in ({"pix_fmt": "yuv420p"}, {"pix_fmt": "yuv420p10le", "color_transfer": "bt709"}, {"pix_fmt": "yuv420p10le", "color_transfer": "smpte2084"}):
        ed = filmed(tmp_path, monkeypatch, {"preset": "neutral"}, {"streams": [{"codec_type": "video", **ordinary}]})
        assert adcolor.log_warnings(ed) == []                                     # nobody asks, so the program is not made for it


def test_the_program_tells_log_as_the_edition_does(tmp_path, monkeypatch, color_program):
    said, = adcolor.log_warnings(filmed(tmp_path, monkeypatch, {"preset": "neutral"}, SONY))
    assert "e a câmera é Sony, que tem o S-Log3." in said and "(s-log3-cine)" in said


def test_nobody_asks_only_about_what_the_edition_never_calls_log():
    """The two lists repeat a rule of the Core to save a question. ColorProgramTests.cs asks the program about every value of the same file."""
    shared = json.loads((adcolor.REPO / "backend/tests/ClipForge.Core.Tests/Fixtures/vertical-ad/never-log.json").read_text(encoding="utf-8"))
    assert (sorted(adcolor.NO_DOUBT), sorted(adcolor.EIGHT_BITS)) == (sorted(shared["transfers"]), sorted(shared["pixelFormats"]))
    assert not any(adcolor.in_doubt({"pix_fmt": "yuv420p10le", "color_transfer": t}) for t in shared["transfers"])
    assert not any(adcolor.in_doubt({"pix_fmt": p}) for p in shared["pixelFormats"])
    assert adcolor.in_doubt({"pix_fmt": "yuv420p", "color_transfer": "vlog"}) and adcolor.in_doubt({"pix_fmt": "yuv420p10le"})


@pytest.mark.parametrize("blocks", [False, True])
def test_a_filter_changed_in_the_code_makes_the_bases_again(tmp_path, monkeypatch, blocks):
    """What draws the base and is not in the edit: whoever changes it would be served the picture of before. That none
    changes by accident is in test_code_in_keys.py."""
    alone, cut_out = (ad(tmp_path / shape, monkeypatch, {"preset": "neutral"}, shape) for shape in ("plain", "layers"))
    def key(ed):
        return base_stage.base_receipt(ed, tmp_path, blocks).key
    before, before_alone, seen_ = key(cut_out), key(alone), []
    everybody = [(plate_filters, "plate_join"), (plate_filters, "finish_filters")]
    # How the person is laid over the picture: an ad without one is not made again because of it.
    changes = [*everybody, (plate_filters, "layered_graph"), (layer_plan.LayerPlan, "chain"),
               (layer_plan.LayerPlan, "contact_chain"), (layer_plan, "feather_mask"), (scene_light, "chain"), (scene_move, "full_frame"),
               (scene_move.LayerMove, "filter"), (scene_mask, "merge_chain")]
    for owner, name in changes:          # whatever each one writes today, with a piece more
        writes = getattr(owner, name)

        def other(*a, **more):
            text = writes(*a, **more)
            seen_.append(name) if text else None
            return [*text, "<another>"] if isinstance(text, list) else text and f"{text}<another>"
        with monkeypatch.context() as m:
            m.setattr(owner, name, other)
            assert key(cut_out) != before and seen_ and seen_[-1] == name, name
            assert (key(alone) != before_alone) == ((owner, name) in everybody), name
    assert (key(cut_out), key(alone)) == (before, before_alone)


def test_an_ad_with_a_look_of_its_own_keeps_the_joint_it_had(tmp_path, monkeypatch):
    ed = ad(tmp_path, monkeypatch, {"preset": "neutral"})
    assert plate_filters.plate_join(ed) == "setsar=1"
    assert "[1]setsar=1[s1];" in cached_blocks.base_block(ed, 0, 3, tmp_path / "cam.mp4")[1]


@needs_ffmpeg
def test_a_moving_colour_uses_the_table_of_each_frame(tmp_path, monkeypatch, color_program):
    moves = {"id": "sobe", "type": "adjust", "keys": {"exposure": [{"frame": 2, "value": 0}, {"frame": 6, "value": 2}]}}
    answer = adcolor.tables(grade(moves), None, "look", 0, 10)
    vf = adcolor.ready(adcolor.through(answer, 30, "t", "bt709"))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0x404040:s=64x64:r=30:d=0.3333", "-vf", vf + ",format=gray",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    levels = np.frombuffer(raw, np.uint8).reshape(-1, 64, 64)[:, 32, 32].astype(int)
    assert len(levels) == 10 and len(set(levels[:3])) == 1 and len(set(levels[6:])) == 1
    assert all(b > a for a, b in zip(levels[2:6], levels[3:7]))


def test_the_preview_shows_the_recording_converted_beside_the_look(tmp_path, monkeypatch, fake_program):
    ed = ad(tmp_path, monkeypatch, grade(HLG, LIGHT), tonemap="auto", transfer="hlg")
    k, seen_ = ed.takes[0], []
    monkeypatch.setattr(adcolor, "ready", lambda graph: seen_.append(graph) or graph)
    monkeypatch.setattr(color_preview.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, bytes(color_preview.HEIGHT * color_preview.WIDTH * 6), b""))
    color_preview.sample_pair(ed, k, 1.0, True)
    left, right = seen_[0].split(";[raw_right]")
    assert CONVERSION in left and WHOLE not in left and WHOLE in right and "tonemap=" not in seen_[0]


# ------------------------------------------------------------------ takes[].grade

TWO = [{"id": "R1", "source": "cam", "start": 0.0, "end": 0.1, "text": "olha"}, {"id": "R2", "source": "cam", "start": 0.0, "end": 0.1, "text": "isso"}]
WARM = {"id": "luz", "type": "adjust", "values": {"exposure": -0.5, "temperature": 30}}


def two_takes(folder, look, own: dict | None = None, tonemap: str = "auto", shape: dict | None = None):
    """An ad with two takes of the same recording; the second one has `own` as its grade."""
    takes = [{**TWO[0], **(shape or {})}, {**TWO[1], **(shape or {}), **({"grade": own} if own else {})}]
    return plates.load(folder, plates.document({"grade": look}, {}, tonemap) | {"intro": {"seconds": 0.0, "videoLead": 0}, "takes": takes})


def plate_texts(ed) -> list[str]:
    names = {str(s.path): f"<{sid}>" for sid, s in ed.sources.items()}
    return [" ".join(names.get(a, a) for a in key if isinstance(a, str)) for _, _, _, key, _ in take_plates.plate_jobs(ed, ed.path.parent / "work", {0, 1})]


@pytest.mark.parametrize("shape", ["plain", "zoom", "freeze", "slow", "layers"])
@pytest.mark.parametrize("look", ["lotus-dark", grade(LIGHT), grade(HLG, LIGHT, vignette=0.3), grade(RISING)], ids=["look", "document", "hlg", "moving"])
def test_the_grade_of_a_take_changes_only_its_plate(tmp_path, monkeypatch, fake_program, look, shape):
    marks = {"matrix": "bt2020nc", "transfer": "hlg"} if HLG in (look["layers"] if isinstance(look, dict) else []) else {"matrix": "bt709"}
    plates.fake_probes(monkeypatch, hdr="transfer" in marks)
    monkeypatch.setattr(base_stage, "tool_stamp", lambda *a, **k: "ffmpeg")          # looked for on the disk at every key, and the same in both
    monkeypatch.setattr(adcolor, "marks_of", lambda path: adcolor.Marks(**(marks if path.stem == "cam" else {"matrix": "bt709"})))
    if shape == "slow":
        look_shape = {"picture": {"source": "site", "start": 0.0, "end": 0.07, "speed": {"from": 0.5}}}
    else:
        look_shape = plates.SHAPES[shape]
    if "transfer" in marks and "picture" in look_shape:        # a look that converts HLG needs a picture recorded in HLG
        look_shape = {"picture": {**look_shape["picture"], "source": "cam"}}
    bare, own = (two_takes(tmp_path, look, g, shape=look_shape) for g in (None, grade(WARM)))       # one folder: only the grade tells them apart
    (first, second), (same, changed) = plate_texts(bare), plate_texts(own)
    assert first == same and second != changed
    # The table of the take is there once more than before, and every filter of the ad is still there.
    assert len(adcolor.TOKEN.findall(changed)) > len(adcolor.TOKEN.findall(second)) or WHOLE in second and CONVERSION in changed
    assert base_stage.base_receipt(bare, tmp_path).key != base_stage.base_receipt(own, tmp_path).key


def test_the_correction_of_a_take_enters_between_the_conversion_and_the_look(tmp_path, monkeypatch, fake_program):
    plates.fake_probes(monkeypatch, hdr=True)
    monkeypatch.setattr(adcolor, "marks_of", lambda path: adcolor.Marks("bt2020nc", "hlg"))
    own = {"id": "tomada", "type": "adjust", "keys": None, "values": {"exposure": 1}}
    answer = adcolor.ask
    monkeypatch.setattr(adcolor, "ask", lambda args, doc: json.loads(json.dumps(answer(args, doc)).replace(LOOK, table("tomada"))) if doc["layers"][0]["id"] == "tomada" else answer(args, doc))
    ed = two_takes(tmp_path, grade(HLG, LIGHT), grade(own))
    colour = adcolor.plate(ed, ed.takes[1], True)
    assert adcolor.TOKEN.findall(colour.look) == [CONVERSION, table("tomada"), LOOK] and colour.look.count("format=yuv420p") == 1
    # With a look of the ad, the conversion of always comes first and the filters of the look after.
    ed = two_takes(tmp_path / "b", "lotus-dark", grade(own))
    colour = adcolor.plate(ed, ed.takes[1], True)
    assert colour.under == media_tools.TONEMAP_HDR and adcolor.TOKEN.findall(colour.look) == [table("tomada")] and colour.look.endswith("," + ad_grade.GRADES["lotus-dark"])
    # What the preview shows as «before» is the recording alone.
    assert "lut3d" not in adcolor.plate(ed, ed.takes[1], True, grade=adcolor.NO_LOOK).look


def test_the_grade_of_a_take_is_checked_by_the_core_before_anything_is_rendered(tmp_path, monkeypatch, color_program):
    plates.fake_probes(monkeypatch)
    monkeypatch.setattr(adcolor, "marks_of", lambda path: adcolor.Marks("bt709"))
    with pytest.raises(ValueError, match="exposure"):
        adcolor.check(two_takes(tmp_path, "neutral", grade({**LIGHT, "values": {"exposure": 99}})))
    adcolor.check(two_takes(tmp_path / "b", "neutral", grade(LIGHT)))


def test_the_cover_of_a_take_with_its_own_grade_has_that_colour(tmp_path, monkeypatch, fake_program):
    ed = two_takes(tmp_path, grade(LIGHT), tonemap="off")
    monkeypatch.setattr(adcolor, "marks_of", lambda path: adcolor.Marks("bt709"))
    ed.takes[0].grade = grade(WARM)
    monkeypatch.setattr(adlib, "load_edit", lambda path: ed)
    _, ((*_, inside, _),) = cover(monkeypatch, ed, "--pick", "0.05", "--edit", str(ed.path))
    _, ((*_, outside, _),) = cover(monkeypatch, ed, "--pick", "5", "--edit", str(ed.path))
    assert (inside.count("lut3d"), outside.count("lut3d")) == (2, 1)


@needs_ffmpeg
@pytest.mark.render
@pytest.mark.parametrize("look", ["neutral", grade(LIGHT)], ids=["look", "document"])
def test_the_take_with_a_grade_is_drawn_with_it_and_the_other_as_before(tmp_path, real_tables, look):
    record(tmp_path / "cam.mkv", patches(), SDR_TAGS, "yuv420p", "bt709")
    shutil.move(tmp_path / "cam.mkv", tmp_path / "cam.mp4")

    def both(own):
        ed, run = two_takes(tmp_path, look, own), media_tools.run
        outs = {i: tmp_path / f"{'com' if own else 'sem'}{i}.mkv" for i in (0, 1)}
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(media_tools, "run", lambda args, *a, **k: run([*args[:args.index("libx264")], "ffv1", "-pix_fmt", "yuv420p", args[-1]] if "libx264" in args else args, *a, **k))
            take_plates.build_plates(ed, tmp_path / "work", None, outs)
        return ed, [levels(outs[i]) for i in (0, 1)]
    (_, (one, two)), (ed, (first, second)) = both(None), both(grade(WARM))
    assert np.array_equal(one, two) and np.array_equal(first, one)
    assert np.abs(second - two).max() > 20
    if isinstance(look, dict):          # the tables of the take and of the ad, one after the other
        own, general = adcolor.TOKEN.findall(adcolor.plate(ed, ed.takes[1], False).look)
        source = rgb_of(levels(tmp_path / "cam.mp4"), "bt709")
        expected = coded_of(sample(adcolor.tables_folder() / general, sample(adcolor.tables_folder() / own, source)))
        assert np.abs(second - expected).max() <= 2
