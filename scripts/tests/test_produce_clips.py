"""The clip-producer helper sends the look the user chose, and nothing when they chose none."""
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "skills" / "clipforge-clip-producer" / "scripts" / "produce_clips.py"
PROJECT = "11111111-1111-4111-8111-111111111111"
CANDIDATE = "22222222-2222-4222-8222-222222222222"


@pytest.fixture
def run(monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("produce_clips", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sent = []

    def api(url, method="GET", payload=None, timeout=30):
        if payload is not None:
            sent.append(payload)
        if url.endswith("/health"):
            return 200, {"status": "ok"}
        if url.endswith("/analyses"):
            return 200, [{"id": "a", "candidateCount": 1}]
        if url.endswith("/candidates"):
            return 200, [{"id": CANDIDATE, "isFromCurrentTranscript": True, "deduplicationState": "kept",
                          "rankingState": "selected", "startSeconds": 1, "endSeconds": 9}]
        if url.endswith("/promote"):
            return 200, {"id": "clip"}
        return 200, {"name": "Projeto", "durationSeconds": 60}

    def start(*options):
        sent.clear()
        monkeypatch.setattr(module, "request_json", api)
        monkeypatch.setattr("sys.argv", ["produce_clips.py", "--project-id", PROJECT, *options])
        assert module.main() == 0
        return json.loads(capsys.readouterr().out), list(sent)

    return start


def test_only_the_chosen_look_is_sent(run):
    clip = ("--clip", "1|9|Um", "--apply")
    _, [plain] = run(*clip)
    assert "appearance" not in plain["clips"][0]

    report, [chosen] = run(*clip, "--background", "full-screen", "--no-number")
    assert chosen["clips"][0]["appearance"] == report["appearance"] == {"background": "full-screen", "showNumber": False}
    assert chosen["requestId"] != plain["requestId"]

    # A batch sent before the option existed has to find its own cuts when repeated.
    assert plain["requestId"] == "clipforge-producer-v1:ff5ea134d1c4a1af47e84d785d74cb826624684686d199bde882d4f43487d1b4"


def test_a_candidate_receives_it_in_both_steps(run):
    _, sent = run("--all-eligible", "--apply")
    assert len(sent) == 2 and all("appearance" not in payload for payload in sent)
    _, sent = run("--all-eligible", "--apply", "--no-title", "--progress")
    assert [payload["appearance"] for payload in sent] == [{"showTitle": False, "showProgress": True}] * 2
