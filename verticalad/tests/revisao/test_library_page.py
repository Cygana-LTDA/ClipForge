"""The command the library asks for the pictures of the interface scenes and of the captions (scripts/revisao/library_page.py)."""
import json
import os
import shutil
import subprocess
import sys

import pytest

import module_home
import quick_media

PAGE = module_home.MODULE_DIR / "scripts" / "revisao" / "library_page.py"


@pytest.mark.skipif(not shutil.which("node") or not shutil.which("ffmpeg") or not (os.environ.get(quick_media.ENV) or quick_media.common_chrome())
                    or not (module_home.MODULE_DIR / "renderer" / "node_modules" / "puppeteer-core").exists(),
                    reason="needs node, FFmpeg, Chrome and the renderer's node_modules")
def test_each_item_asked_for_becomes_a_picture_with_its_name_on_a_line(tmp_path):
    r = subprocess.run([sys.executable, str(PAGE), "--out", str(tmp_path / "out"), "--item", "element/chat", "--item", "caption/caixa"],
                       cwd=tmp_path, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    said = {line["item"]: line.get("file") for line in map(json.loads, r.stdout.splitlines())}
    assert said == {"element/chat": str(tmp_path / "out/element-chat.jpg"), "caption/caixa": str(tmp_path / "out/caption-caixa.jpg")}
    assert all((tmp_path / "out" / name).read_bytes().startswith(b"\xff\xd8") for name in ("element-chat.jpg", "caption-caixa.jpg"))
