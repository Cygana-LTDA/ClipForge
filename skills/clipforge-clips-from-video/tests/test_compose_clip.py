"""The composed-clip helper simulates unless told to save, repeats without duplicating and says what the API refused."""
import base64
import importlib.util
import io
import json
import urllib.error
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "compose_clip.py"
PROJECT = "11111111-1111-4111-8111-111111111111"
SEGMENTS = [{"index": 0, "startSeconds": 5, "endSeconds": 7, "startFrame": 0, "endFrame": 60, "words": 4, "segmentIds": ["s"]}]
WARNINGS = [{"code": "caption-contrast", "message": "A caixa quase some.", "segmentId": "s"}, {"code": "font-missing", "message": "Outra fonte."}]


@pytest.fixture
def clip(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location("compose_clip", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sent = []
    # One sequence, as the API keeps it: the current version is «atual», and each new request adds one on top of it.
    history = [{"id": "atual", "parentRevisionId": "velha", "requestId": None}]

    class Answer(io.BytesIO):
        pass

    def urlopen(request, timeout):
        body = json.loads(request.data) if request.data else None
        path = request.full_url.split("/sequence")[1]
        sent.append((path, body))
        if path == "":
            answer = {"currentRevisionId": run.current, "history": history}
        elif path == "/capabilities":
            answer = {"montage": {"maxStills": 2}}
        elif path.startswith("/montage/preview/frames"):
            asked = path.split("=")[1].split(",")
            answer = {"frames": [{"frame": int(frame), "png": base64.b64encode(b"png").decode()} for frame in asked]}
        elif path.startswith("/montage"):
            if not body.get("segments"):
                problem = {"problems": [{"field": "segments", "message": "Envie de 1 a 50 trechos."}]}
                raise urllib.error.HTTPError(request.full_url, 400, "", {}, io.BytesIO(json.dumps(problem).encode()))
            answer = {"revision": None, "segments": SEGMENTS, "warnings": WARNINGS}
            if path.endswith("apply"):
                saved = next((item for item in history if item["requestId"] == body["requestId"]), None)
                if saved is None:
                    if body["expectedCurrentRevisionId"] not in (None, run.current):
                        raise urllib.error.HTTPError(request.full_url, 409, "", {}, io.BytesIO(b'{"error": "A sequencia mudou."}'))
                    saved = {"id": "r" * len(history), "parentRevisionId": run.current, "requestId": body["requestId"]}
                    history.insert(0, saved)
                    run.current = saved["id"]
                answer["revision"] = {"id": saved["id"], "number": 2 + len(saved["id"])}
            elif body["expectedCurrentRevisionId"] not in (None, "atual"):
                answer["stale"] = {"currentRevisionId": "atual", "message": "Gravar será recusado."}
        elif path.endswith("/reviews"):
            answer = {"id": body["mode"], "status": "queued"}
        elif "/wait" in path:
            answer = {"id": path.split("/")[-2], "status": "completed"}
        elif path.endswith("audio-level/artifact"):
            # The clip that went out quiet and too hot with exit code 0.
            answer = {"profile": {"targetLufs": -14, "toleranceLufs": 1, "maxTruePeakDbtp": -1.5}, "before": {},
                      "measuredAfter": {"integratedLufs": -15.17, "truePeakDbtp": -0.46}, "limit": None,
                      "limiterApplied": True, "afterCheck": {"withinLoudness": False, "withinPeak": False}}
        else:
            return Answer(b"bytes:" + path.encode())
        return Answer(json.dumps(answer).encode())

    monkeypatch.setattr(module.urllib.request, "urlopen", urlopen)

    def run(document, *extra):
        file = tmp_path / "clipe.json"
        file.write_text(json.dumps(document), encoding="utf-8")
        return module.main([str(file), "--project-id", PROJECT, *extra])
    run.history, run.current, run.module = history, "atual", module
    return run, sent, tmp_path


DOCUMENT = {"expectedCurrentRevisionId": None, "segments": [{"startSeconds": 5, "endSeconds": 7}]}


def test_it_only_simulates_and_repeats_with_the_same_id(clip, capsys):
    run, sent, _ = clip
    run(DOCUMENT)
    printed = capsys.readouterr().out
    assert "aviso trecho 0: A caixa quase some." in printed and "aviso texto: Outra fonte." in printed
    run(DOCUMENT, "--apply")
    run({**DOCUMENT, "name": "Outro"})
    assert [path for path, _ in sent] == ["/montage/preview", "/montage/apply", "/montage/preview"]
    first, again, other = [body["requestId"] for _, body in sent]
    assert first == again != other


def test_looks_are_compared_on_simulated_frames_without_a_version(clip):
    run, sent, folder = clip
    run(DOCUMENT, "--frames", str(folder / "azul"), "--at", "0,1.5")
    assert [path for path, _ in sent] == ["/montage/preview", "/capabilities", "/montage/preview/frames?frames=0,45"]
    assert all(body == sent[0][1] for path, body in sent if path != "/capabilities")
    assert sorted(path.name for path in (folder / "azul").iterdir()) == ["simulado-00000.png", "simulado-00045.png"]


def test_a_refusal_names_the_field_and_a_missing_version_is_never_guessed(clip):
    run, sent, _ = clip
    with pytest.raises(SystemExit, match="segments: Envie"):
        run({**DOCUMENT, "segments": []})
    with pytest.raises(SystemExit, match='"atual"'):
        run({"segments": DOCUMENT["segments"]}, "--apply")
    assert [path for path, _ in sent] == ["/montage/preview", ""]


def test_frames_and_the_file_come_from_the_saved_version(clip, capsys):
    run, sent, folder = clip
    run({**DOCUMENT, "volume": {"loudness": {"targetLufs": -14}}}, "--apply", "--frames", str(folder / "q"), "--export", str(folder / "a.mp4"))
    assert [path for path, _ in sent if "frames" in path] == ["/montage/preview/frames?frames=0,30", "/montage/preview/frames?frames=59"]
    printed = capsys.readouterr().out
    assert "aviso volume: o volume ficou em -15,17 LUFS, e o pedido era -14" in printed
    assert "subir o alvo só piora o pico" in printed
    # What the line tells to try is what moves that case: the ceiling, the range of the gain, or the limiter itself.
    low = {"profile": {"targetLufs": -14, "toleranceLufs": 1, "maxTruePeakDbtp": -1.5}, "measuredAfter": {"integratedLufs": -17},
           "afterCheck": {"withinLoudness": False, "withinPeak": True}}
    for cause, said, never in (({"limit": {"reason": "true-peak", "shortfallLu": 3}}, '"limiter": true', "gainDb"),
                               ({"limit": {"reason": "gain-range", "shortfallLu": 3}}, "volume.gainDb", "limiter"),
                               ({"limiterApplied": True}, "targetLufs 1 ou 2 dB", "não muda nada")):
        line, = run.module.volume_warnings({**low, **cause})
        assert said in line and never not in line and "perto de -17" in line
    assert "aviso volume: o pico ficou em -0,46 dBTP, acima do teto de -1,5" in printed
    assert sorted(path.name for path in (folder / "q").iterdir()) == ["v3-00000.png", "v3-00030.png", "v3-00059.png"]
    assert (folder / "a.mp4").read_bytes().endswith(b"audio-level/mp4?download=true")
    with pytest.raises(SystemExit):
        run(DOCUMENT, "--apply", "--export", str(folder / "a.mp4"))
    with pytest.raises(SystemExit):
        run(DOCUMENT, "--export", str(folder / "b.mp4"))


def test_an_old_version_is_said_and_only_replaced_when_asked(clip, capsys):
    run, sent, _ = clip
    old = {**DOCUMENT, "expectedCurrentRevisionId": "velha"}
    run(old)
    assert "Gravar será recusado. Para gravar por cima da atual, use --apply --replace-current." in capsys.readouterr().out
    run(old, "--apply", "--replace-current")
    assert sent[-1][1]["expectedCurrentRevisionId"] == "atual"
    # The same command again is the same version, and another document on top of it is a new one.
    run(old, "--apply", "--replace-current")
    assert [item["id"] for item in run.history] == ["r", "atual"] and "já é deste documento" in capsys.readouterr().out
    run({**old, "name": "Outro"}, "--apply", "--replace-current")
    assert [(item["id"], item["parentRevisionId"]) for item in run.history[:2]] == [("rr", "r"), ("r", "atual")]
    # Back to «atual» on the screen: the same request would only get «r» back, which is not the current version, and write nothing.
    run.current = "atual"
    run(old, "--apply", "--replace-current")
    assert (run.history[0]["id"], run.history[0]["parentRevisionId"], run.current) == ("rrr", "atual", "rrr")
    assert "gravado por cima" in capsys.readouterr().out
    run(old, "--apply", "--replace-current")
    assert len(run.history) == 4 and "já é deste documento" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        run(old, "--replace-current")


def test_the_plain_export_is_kept_when_the_document_sets_no_loudness(clip):
    run, sent, folder = clip
    run(DOCUMENT, "--apply", "--export", str(folder / "a.mp4"))
    assert (folder / "a.mp4").read_bytes() == b"bytes:/revisions/r/reviews/export/artifact"
    assert not any(body and body.get("mode") == "audio-level" for _, body in sent)
