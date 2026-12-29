"""overlay.color of edit.json: the matrix that turns the interface colours into video. The cases are shared with the Core
(VerticalAdEditOverlayBrowserTests.cs). An approved video never changes colour by itself: without the field, the graph and
the cache keys are, letter by letter, the ones of before it."""
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

import adlib
import cached_blocks
import compose_stage
import final_video
from media import media_tools
from media.keys import file_stamp, input_key, tool_stamp
from test_build_compose import FPS, H, W, make_workspace, pytestmark, write_png  # noqa: F401 (needs FFmpeg)

CASES = json.loads((Path(__file__).parents[1] / "fixtures" / "overlay" / "color.json").read_text(encoding="utf-8"))["cases"]
RED, PLATE = (0xBE, 0x16, 0x22), "0x2C6E91"           # a saturated red, where the old matrix errs most; a plate colour the wrong matrix would move
# What build.py passed to FFmpeg before the field (single pass, and a block of frames 2 to 9 with a glitch at 3).
OLD_PASS = ("[0]rgbashift=rh=-14:bh=14:rv=4:enable='0',noise=alls=18:allf=t:enable='0'[b];"
            "[b][1]overlay=format=auto:eof_action=pass,format=yuv420p[v]")
OLD_BLOCK = ("[0]trim=start_frame=2:end_frame=9,setpts=PTS-STARTPTS,rgbashift=rh=-14:bh=14:rv=4:enable='between(n,3,3)',"
             "noise=alls=18:allf=t:enable='between(n,3,3)'[b];[b][1]overlay=format=auto:eof_action=pass,format=yuv420p[v]")


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["name"])
def test_the_field_is_bt709_or_absent(case):
    doc = {"overlay": {"timeline": "t.js", **({"color": case["value"]} if "value" in case else {})}}
    if case["valid"]:
        adlib.validate_optional_fields(doc)
    else:
        with pytest.raises(ValueError, match='overlay.color must be "bt709"'):
            adlib.validate_optional_fields(doc)


def test_without_the_field_the_graph_and_the_keys_are_the_old_ones(tmp_path):
    assert final_video.compose_graph("0", None) == OLD_PASS
    assert final_video.compose_block_filter(2, 9, [3]) == OLD_BLOCK
    ed, work = make_workspace(tmp_path)
    timing = {"glitch": []}
    segments = [{"segment": "R1", "start": 0, "frames": ed.total_frames, "key": "k", "file": "b.mp4"}]
    old = input_key("compose-v1", tool_stamp("ffmpeg"), ed.fps, ed.total_frames, [], final_video.X264_FINAL, final_video.BT709_BSF,
                          file_stamp(work / "base.mp4"), [file_stamp(p) for p in sorted((work / "ov").glob("o_*.png"))])
    keys = {}
    for color in (None, "bt709"):
        ed.data["overlay"] = {"timeline": "timeline.js", **({"color": color} if color else {})}
        block = final_video.compose_blocks(ed, segments, ["d"] * ed.total_frames, timing, tmp_path)[0]
        keys[color] = compose_stage.compose_receipt(ed, work, timing, None).key, block["key"]
        assert ("setparams" in block["filter"]) == bool(color)
    assert keys[None][0] == old and not set(keys[None]) & set(keys["bt709"])


def patch(path, x: int) -> np.ndarray:
    """The colour a player shows in one flat area of the first frame (the matrix the file declares)."""
    matrix = media_tools.ffprobe_json(str(path))["streams"][0].get("color_space", "bt709")
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1", "-vf",
                        f"scale=in_color_matrix={matrix}:in_range=tv,format=gbrp,format=rgb24", "-f", "rawvideo", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, W, 3)[H // 2, x].astype(int)


def stored(path) -> np.ndarray:
    """Y, U and V as written in the file, in the camera half."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1", "-vf", "format=yuv444p", "-f", "rawvideo", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(3, H, W)[:, H // 2, 3 * W // 4].astype(int)


def test_with_the_field_the_colour_is_the_one_asked_and_the_plate_does_not_move(tmp_path):
    n, ov, base = 3, tmp_path / "ov", tmp_path / "base.mp4"
    ov.mkdir()
    pixels = np.zeros((H, W, 4), np.uint8)
    pixels[:, :W // 2] = (*RED, 255)                  # left half interface, right half camera
    for i in range(n):
        write_png(ov / f"o_{i:04d}.png", pixels)
    media_tools.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={PLATE}:s={W}x{H}:r={FPS}", "-frames:v", str(n),
                     *cached_blocks.BASE_X264, "-bsf:v", cached_blocks.BASE_VUI_BSF, str(base)])
    old = final_video.encode_video(base, ov, FPS, [], tmp_path / "old.mp4")
    new = final_video.encode_video(base, ov, FPS, [], tmp_path / "new.mp4", color="bt709")
    # the blocks and the single pass are the same graph; one block is encoded here as encode_blocks does
    block = tmp_path / "block.mp4"
    media_tools.run(["ffmpeg", "-v", "error", "-y", "-i", str(base), "-framerate", str(FPS), "-i", str(ov / "o_%04d.png"), "-filter_complex",
                     final_video.compose_block_filter(0, n, [], "bt709"), "-map", "[v]", *final_video.X264_FINAL, "-bsf:v", final_video.BT709_BSF, str(block)])
    left = W // 4
    assert abs(patch(old, left) - RED).max() > 10     # the defect the field exists for
    for video in (new, block):
        assert abs(patch(video, left) - RED).max() <= 3
        assert abs(stored(video) - stored(base)).max() <= 1        # one step: the trip through 8-bit RGB
