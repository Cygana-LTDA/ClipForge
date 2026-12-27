"""quick_media.py: the shortcuts of these tests stay in these tests."""
import os
import subprocess
from pathlib import Path

import pytest

import cached_blocks
import final_video
import module_home
import quick_media


def test_a_delivery_never_hears_of_the_shortcuts():
    module = module_home.MODULE_DIR
    program = [p for folder in ("scripts", "renderer", "covers") for p in (module / folder).rglob("*")
               if p.suffix in (".py", ".js", ".cjs") and "node_modules" not in p.parts]
    assert program and not [p.name for p in program if "quick_media" in p.read_text(encoding="utf-8")]
    # what the program asks for is untouched, also while the shortcut is on
    assert subprocess.Popen is quick_media.Popen
    assert final_video.X264_FINAL[-6:] == ["-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p"]
    assert cached_blocks.BASE_X264[2:6] == ["-preset", "medium", "-crf", "12"]


def test_final_quality_opens_the_real_processes(final_quality):
    assert subprocess.Popen is not quick_media.Popen


def test_only_a_slow_h264_encode_is_hurried():
    final = ["ffmpeg", "-i", "a.mp4", *final_video.X264_FINAL, "o.mp4"]
    quick = quick_media.hurried(final)
    assert [a for a in quick if a not in quick_media.HURRY] == [a for a in final if a not in ("-preset", "slow")]
    assert "slow" not in quick and quick[quick.index("-crf") + 1] == "17"
    bare = quick_media.hurried(["ffmpeg", "-i", "a", "-c:v", "libx264", "o.mp4"])
    assert bare == ["ffmpeg", "-i", "a", "-c:v", "libx264", *quick_media.HURRY, "o.mp4"]
    for same in (["ffmpeg", "-c:v", "libx264", "-preset", "veryfast", "o"], ["ffmpeg", "-c:v", "libx264", "-qp", "0", "o"],
                 ["ffmpeg", "-c:v", "ffv1", "o"], ["ffprobe", "-preset", "slow"], ["node", "libx264"], "ffmpeg -c:v libx264", []):
        assert quick_media.hurried(same) == same


def test_the_test_browser_is_optional_and_a_choice_wins(monkeypatch, tmp_path):
    monkeypatch.setenv(quick_media.ENV, "escolhido")
    assert quick_media.use_test_browser(tmp_path) is None and os.environ[quick_media.ENV] == "escolhido"
    monkeypatch.delenv(quick_media.ENV)
    assert "Chrome comum" in quick_media.use_test_browser(None) and quick_media.ENV not in os.environ
    assert quick_media.use_test_browser(tmp_path) is None and os.environ[quick_media.ENV] == str(tmp_path)


def test_everyday_browser_leaves_the_search_to_the_program(everyday_browser):
    assert quick_media.ENV not in os.environ


@pytest.mark.skipif(quick_media.ENV not in os.environ, reason="no test browser on this machine")
def test_the_page_tests_got_a_browser_that_exists():
    assert Path(os.environ[quick_media.ENV]).is_file()
