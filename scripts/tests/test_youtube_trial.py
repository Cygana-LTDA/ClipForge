"""scripts/youtube_trial.py against a fake API: nothing here reaches the network or starts the real one."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import youtube_trial  # noqa: E402

DONE = {"id": "1", "status": "completed", "projectId": "p"}
REFUSAL = "O YouTube recusou este pedido agora."


def run(monkeypatch, folder, job, seconds=12.0, streams=("video", "audio")):
    sent = []

    def call(url, body=None):
        if body is not None:
            sent.append(body)
            return job if "error" in job else {"id": "1", "status": "queued"}
        return [{"name": "yt-dlp", "version": "2026.12.12"}] if url.endswith("/dependencies") else job
    monkeypatch.setattr(youtube_trial, "call", call)
    monkeypatch.setattr(youtube_trial, "probe", lambda _: (seconds, list(streams)))
    monkeypatch.setattr(youtube_trial.time, "sleep", lambda _: None)
    code = youtube_trial.main(["https://youtu.be/abc", "--start", "10", "--end", "20", "--authorization", "teste",
                               "--folder", str(folder), "--api", "http://api"])
    assert len(sent) == 1                               # it never insists
    return code, sent[0]


def test_a_piece_that_arrives_is_a_success(monkeypatch, capsys, tmp_path):
    (tmp_path / "abc.mp4").write_bytes(b"x")
    code, sent = run(monkeypatch, tmp_path, DONE)
    assert code == 0 and "BAIXOU" in capsys.readouterr().out
    assert (sent["startSeconds"], sent["endSeconds"], sent["authorizationType"]) == (10, 20, "teste")


@pytest.mark.parametrize(("seconds", "streams"), [(600.0, ("video", "audio")), (12.0, ("video",))])
def test_the_whole_video_or_a_silent_one_is_a_failure(monkeypatch, tmp_path, seconds, streams):
    (tmp_path / "abc.mp4").write_bytes(b"x")
    assert run(monkeypatch, tmp_path, DONE, seconds, streams)[0] == 1


@pytest.mark.parametrize(("job", "code", "word"), [
    ({"error": REFUSAL}, 3, "NÃO VALIDADO"),
    ({"id": "1", "status": "failed", "errorMessage": REFUSAL}, 3, "NÃO VALIDADO"),
    ({"id": "1", "status": "failed", "errorMessage": "outra coisa"}, 1, "FALHOU"),
])
def test_a_refusal_is_not_a_failure_of_the_version(monkeypatch, capsys, tmp_path, job, code, word):
    assert run(monkeypatch, tmp_path, job)[0] == code
    out = capsys.readouterr().out
    assert word in out and "nada ficou" in out


def test_a_partial_left_behind_is_a_failure(monkeypatch, tmp_path):
    (tmp_path / "abc.mp4.part").write_bytes(b"x")
    assert run(monkeypatch, tmp_path, {"error": REFUSAL})[0] == 1


def test_a_long_piece_is_refused_before_anything_starts():
    with pytest.raises(SystemExit):
        youtube_trial.main(["https://youtu.be/abc", "--start", "0", "--end", "600", "--authorization", "teste"])
