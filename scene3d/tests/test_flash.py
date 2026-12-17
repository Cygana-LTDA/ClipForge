"""Flash rule (scene3d.lint.flash): same numbers as the animation engine, the detector, the N0
forecast from light events, the WCAG-safe flicker and the check on a rendered MP4."""
import re
import shutil
import subprocess

import pytest

from scene3d.builder import plan
from scene3d.lint import flash
from scene3d.lint.geometry import predicted_luminance

from .conftest import ROOT

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg no PATH")


def test_same_numbers_as_the_animation_engine():
    src = (ROOT / "animation" / "src" / "lint" / "motion.ts").read_text(encoding="utf-8")

    def const(name):
        return float(re.search(rf"export const {name} = ([0-9.]+);", src).group(1))
    assert flash.FLASH_DELTA == const("FLASH_DELTA")
    assert flash.FLASH_DARK_LIMIT == const("FLASH_DARK_LIMIT")
    assert flash.FLASH_FIELD_PX == const("FLASH_FIELD_PX")
    assert flash.FLASH_AREA_FRACTION == const("FLASH_AREA_FRACTION")
    assert flash.MAX_FLASHES_PER_SECOND == const("MAX_FLASHES_PER_SECOND")
    assert flash.BLOCK_LAYOUT_PX == const("MOTION_BLOCK") / const("MOTION_SCALE")


def _series(values, fps=30):
    det = flash.FlashDetector(fps)
    for k, v in enumerate(values):
        det.add(k, [v])
    return det


def test_blackouts_too_fast_and_one_blackout_ok():
    lit, black = 0.25, 0.0
    one = [lit] * 30 + [black] * 15 + [lit] * 30
    assert _series(one).too_many() is None
    # four cuts to black inside one second: eight transitions, four flashes
    fast = [lit] * 10 + ([black, black, lit, lit] * 4) + [lit] * 10
    w = _series(fast).too_many()
    assert w is not None and w.flashes == 4
    # small dips (< FLASH_DELTA) are not flashes
    assert _series([0.25, 0.2] * 30).worst_window() is None
    # bright on bright (both sides above the dark limit) is not a flash
    assert _series([0.95, 0.83] * 30).worst_window() is None


def test_area_rule_needs_a_quarter_of_the_field():
    # 27 x 48 blocks of 40 px (the rendered grid); a flash in a 4 x 4 corner is under 25% of a field
    cols, rows = 27, 48
    det = flash.FlashDetector(30)
    for k in range(30):
        v = 0.0 if k % 2 else 0.5
        det.add(k, [v if (x < 4 and y < 4) else 0.3 for y in range(rows) for x in range(cols)], cols, rows)
    assert det.worst_window() is None
    det = flash.FlashDetector(30)
    for k in range(30):
        v = 0.0 if k % 2 else 0.5
        det.add(k, [v if (x < 15 and y < 15) else 0.3 for y in range(rows) for x in range(cols)], cols, rows)
    assert det.too_many() is not None


def test_flicker_pattern_never_breaks_the_rule():
    for seed in range(40):
        for frames in (6, 18, 45, 90):
            levels = plan.flicker_pattern(seed, "teto", frames)
            det = _series([0.25 * v for v in levels])
            assert det.too_many() is None, (seed, frames)


def test_forecast_from_light_events(context):
    from scene3d.validate.document import validate_document
    from .conftest import FIXTURES, load_json
    doc = load_json(FIXTURES / "documents" / "valid" / "three-rooms.json")
    scene = validate_document(doc, edit=context["edit"], library=context["library"]).resolved
    corridor = next(r for r in scene.rooms if r.id == "corredor")
    series = predicted_luminance(scene, corridor, context["words"])
    assert len(series) == corridor.frames and series[30:45] == [0.0] * 15 and series[0] > 0.0
    # without the words an anchored event cannot be forecast: None, never a guess
    office = next(r for r in scene.rooms if r.id == "escritorio")     # "off" on a word of R2
    assert predicted_luminance(scene, office, None) is None
    assert len(predicted_luminance(scene, office, context["words"])) == office.frames


@needs_ffmpeg
def test_rendered_mp4_check(tmp_path):
    from scene3d.render import flashcheck
    mp4 = tmp_path / "flash.mp4"
    # 2 s of grey with black flashes 4 times per second (the rule's failure), 64x112
    expr = "if(lt(mod(N\\,8)\\,4)\\,120\\,0)"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=108x192:r=30:d=2",
                    "-vf", f"format=gray,geq=lum='{expr}',format=yuv420p", "-c:v", "libx264", "-qp", "0",
                    str(mp4)], check=True)
    res = flashcheck.check_mp4(mp4, 60)
    assert not res["ok"] and res["worst"]["flashes"] > flash.MAX_FLASHES_PER_SECOND
    calm = tmp_path / "calm.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=108x192:r=30:d=2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(calm)], check=True)
    assert flashcheck.check_mp4(calm, 60) == {"ok": True, "maxPerSecond": 3, "worst": None, "transitions": []}
