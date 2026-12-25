"""quick_media.py: the shortcuts of these tests stay in these tests."""
import os
from pathlib import Path

import pytest

import adlib
import quick_media


def test_a_delivery_never_hears_of_the_shortcuts():
    module = adlib.MODULE_DIR
    program = [p for folder in ("scripts", "renderer", "covers") for p in (module / folder).rglob("*")
               if p.suffix in (".py", ".js", ".cjs") and "node_modules" not in p.parts]
    assert program and not [p.name for p in program if "quick_media" in p.read_text(encoding="utf-8")]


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
