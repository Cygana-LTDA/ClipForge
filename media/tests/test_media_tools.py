"""media_tools.py: the names of the tables of colour in a command, whose maker the tools do not know, and the count that ffprobe gives."""
import subprocess

import pytest

from media import media_tools

NAMED = "lut3d=file=<cor-0123456789abcdef0123456789abcdef-0.cube>"


@pytest.fixture
def ran(monkeypatch):
    """The commands that reached FFmpeg. None runs."""
    commands = []
    monkeypatch.setattr(media_tools.subprocess, "run", lambda cmd, **_: commands.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", ""))
    return commands


def test_a_colour_nobody_signed_up_for_is_refused_and_ffmpeg_does_not_start(ran, monkeypatch):
    monkeypatch.setattr(media_tools, "_fill_colours", None)
    with pytest.raises(RuntimeError, match="importa adcolor"):
        media_tools.run(["ffmpeg", "-i", "a.mp4", "-vf", NAMED, "b.mp4"])
    with pytest.raises(RuntimeError, match="importa adcolor"):
        media_tools.with_colours(NAMED)
    assert ran == []
    media_tools.run(["ffmpeg", "-i", "a.mp4", "b.mp4"])        # without a name nobody is needed
    assert ran == [["ffmpeg", "-i", "a.mp4", "b.mp4"]]


def test_who_signed_up_gives_the_command_that_runs(ran, monkeypatch):
    monkeypatch.setattr(media_tools, "_fill_colours", None)
    asked = []
    media_tools.fill_colours_with(lambda command: asked.append(command) or ["ffmpeg", "pronto"])
    media_tools.run(["ffmpeg", "-vf", NAMED])
    media_tools.run(["ffmpeg", "-vf", "null"])
    assert asked == [["ffmpeg", "-vf", NAMED]] and ran == [["ffmpeg", "pronto"], ["ffmpeg", "-vf", "null"]]


def test_probe_count_reads_the_trailing_comma_of_ffprobe_9():
    assert media_tools.probe_count("96\n") == media_tools.probe_count("96,\n") == 96
    with pytest.raises(ValueError):
        media_tools.probe_count("N/A\n")
