"""worker/youtube/health.py with a fake yt-dlp and a fake PyPI: no test here reaches the network."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from youtube import health  # noqa: E402

ERRORS = json.loads((Path(__file__).parent / "fixtures" / "ytdlp-errors.json").read_text(encoding="utf-8"))
OUTPUT = {error["case"]: error["output"] for error in ERRORS}
VIDEO = json.dumps({"formats": [{"vcodec": "none"}, {"vcodec": "avc1.4d401f", "height": 720}]})
IMAGES = json.dumps({"formats": [{"vcodec": "none"}]})
PINNED = health.pinned_version(health.REPO / "worker" / "requirements.txt")


@pytest.fixture
def check(monkeypatch, tmp_path):
    """check(answer of yt-dlp, installed=, latest=) -> (exit code, saved state)."""
    state = tmp_path / "data" / "health.json"
    calls = []

    def go(answer, installed=PINNED, latest=PINNED, *extra):
        def run(command, timeout):
            calls.append(command)
            if command[-1] == "--version":
                return 0, installed + "\n", ""
            if isinstance(answer, Exception):
                raise answer
            return answer
        monkeypatch.setattr(health, "run", run)
        monkeypatch.setattr(health, "latest_version", lambda: latest)
        code = health.main(["--state", str(state), "--js-runtime", "node", *extra])
        return code, json.loads(state.read_text(encoding="utf-8"))
    go.calls = calls
    return go


@pytest.mark.parametrize("error", ERRORS, ids=lambda error: error["case"])
def test_real_errors_have_the_same_kind_as_in_the_api(error):
    assert health.classify(error["output"], error["provider"]) == error["kind"]


@pytest.mark.parametrize(("answer", "status", "code"), [
    ((0, VIDEO, ""), "working", 0),
    ((0, IMAGES, ""), "outdated", 1),
    ((0, VIDEO, OUTPUT["broken solver and only images"].splitlines()[1]), "outdated", 1),
    ((1, "", OUTPUT["only images"]), "outdated", 1),
    ((1, "", OUTPUT["bot check, curly apostrophe"]), "refused", 3),
    ((1, "", OUTPUT["no connection"]), "offline", 4),
    (subprocess.TimeoutExpired("yt-dlp", 1), "offline", 4),
    ((1, "", OUTPUT["private video"]), "unknown", 5),
    ((0, "not json", ""), "unknown", 5),
])
def test_one_question_without_media_gives_the_status(check, answer, status, code):
    got, state = check(answer)
    assert (got, state["status"]) == (code, status)
    assert state["checkedAt"] == state["statusAt"] and state["installedVersion"] == PINNED
    questions = [command for command in check.calls if command[-1] == health.VIDEO]
    assert len(questions) == 1 and "--simulate" in questions[0]
    assert not any("cookie" in part or "proxy" in part for part in questions[0])


def test_a_refusal_does_not_erase_what_is_known_of_this_version(check):
    _, broken = check((1, "", OUTPUT["only images"]))
    code, state = check((1, "", OUTPUT["bot check, straight apostrophe"]))
    assert (code, state["status"], state["message"]) == (1, "outdated", broken["message"])
    assert check((1, "", OUTPUT["bot check, straight apostrophe"]), "2099.01.01")[1]["status"] == "refused"
    check((1, "", OUTPUT["only images"]))
    assert check((0, VIDEO, ""))[1]["status"] == "working"


@pytest.mark.parametrize(("installed", "pinned", "latest", "word"), [
    ("2026.12.06", "2026.12.6", "2026.12.6", None),
    ("2026.10.26", "2026.12.12", "2026.12.12", "Esta máquina tem"),
    ("2026.12.12", "2026.12.12", "2027.1.3", "Já existe"),
    ("2026.12.12", "2026.12.12", None, None),
])
def test_versions_are_compared_as_numbers(installed, pinned, latest, word):
    message = health.version_message(installed, pinned, latest)
    assert word in message if word else message is None


def test_the_api_gets_zero_when_the_check_ran(check):
    assert check((1, "", OUTPUT["only images"]), PINNED, PINNED, "--exit-zero")[0] == 0


def test_a_program_that_does_not_open_is_said_without_asking_youtube(check, monkeypatch, tmp_path):
    def run(command, timeout):
        raise FileNotFoundError(command[0])
    monkeypatch.setattr(health, "run", run)
    monkeypatch.setattr(health, "latest_version", lambda: None)
    assert health.main(["--state", str(tmp_path / "state.json")]) == 5
    assert "não abriu" in json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))["message"]
