"""GPU engine supervision with a fake engine: validation, hang retry, failure cleanup and untrusted output."""

import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "narration"))
import narrate  # noqa: E402
import gpu_supervisor as supervisor  # noqa: E402

FAKE_ENGINE = Path(__file__).resolve().parent / "fakes" / "fake_gpu_engine.py"
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="Requires FFmpeg")


@pytest.fixture
def workspace(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    return work


@pytest.fixture
def model(tmp_path):
    folder = tmp_path / "voxcpm2"
    folder.mkdir()
    (folder / "config.json").write_text("{}", encoding="utf-8")
    return folder


def command(workspace, model, count=2, **overrides):
    base = {
        "action": "render-batch", "engine": "voxcpm2", "language": "pt-br", "modelPath": str(model),
        "voice": {"mode": "design", "description": "Um narrador brasileiro caloroso."}, "style": None,
        "items": [{"text": f"Parágrafo {index + 1}. Tem 2 frases!", "output": str(workspace / f"p{index}.wav"), "seed": 7}
                  for index in range(count)],
        "runtime": {"deviceName": "RX 9060 XT", "hipVisibleDevices": "0", "generationTimeoutSeconds": 2,
                    "loadTimeoutSeconds": 5, "cfgValue": 2.0, "inferenceTimesteps": 10},
        "ffmpeg": "ffmpeg",
    }
    base.update(overrides)
    return base


def run(workspace, model, monkeypatch, behavior="ok", **overrides):
    monkeypatch.setenv("FAKE_GPU_BEHAVIOR", behavior)
    monkeypatch.setenv("FAKE_GPU_STATE", str(workspace.parent / "fake-state"))
    monkeypatch.setenv("FAKE_GPU_ENV_LOG", str(workspace.parent / "env.jsonl"))
    events = []
    result = supervisor.render_batch(command(workspace, model, **overrides), workspace, engine_script=FAKE_ENGINE,
                                     emit=events.append)
    return result, events


def leftovers(workspace):
    return sorted(path.name for path in workspace.iterdir())


@needs_ffmpeg
def test_batch_renders_every_paragraph_with_progress_and_pinned_environment(workspace, model, monkeypatch):
    result, events = run(workspace, model, monkeypatch)
    assert [event["completed"] for event in events] == [1, 2]
    assert [row["sampleRate"] for row in result["items"]] == [24_000, 24_000]
    assert all(row["frames"] == narrate.measure(workspace / f"p{index}.wav")["frames"] for index, row in enumerate(result["items"]))
    assert result["engine"]["items"][0]["seed"] == 7 and result["engine"]["items"][0]["sentences"] == 2
    # The fake engine writes 48 kHz like VoxCPM2; the delivered segments are 24 kHz with half the frames.
    assert result["engine"]["items"][0]["sampleRate"] == 48_000
    assert result["items"][0]["frames"] == 24_000 * 2 // 5
    assert leftovers(workspace) == ["p0.wav", "p1.wav"]
    environment = json.loads((workspace.parent / "env.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert environment == {"HIP_VISIBLE_DEVICES": "0", "PYTORCH_HIP_ALLOC_CONF": "expandable_segments:True", "HF_HUB_OFFLINE": "1"}


@needs_ffmpeg
def test_a_hang_is_killed_and_the_paragraph_retried_once_in_a_fresh_process(workspace, model, monkeypatch):
    result, events = run(workspace, model, monkeypatch, behavior="hang-once:1")
    assert len(result["engine"]["loads"]) == 2
    assert [event["completed"] for event in events] == [1, 2]
    assert leftovers(workspace) == ["p0.wav", "p1.wav"]


@needs_ffmpeg
def test_a_failed_paragraph_is_retried_once(workspace, model, monkeypatch):
    result, _ = run(workspace, model, monkeypatch, behavior="fail-once:0")
    assert len(result["engine"]["loads"]) == 2
    assert leftovers(workspace) == ["p0.wav", "p1.wav"]


@needs_ffmpeg
def test_a_second_hang_fails_the_batch_and_deletes_every_file_it_wrote(workspace, model, monkeypatch):
    with pytest.raises(supervisor.NarrationError, match="failed twice"):
        run(workspace, model, monkeypatch, behavior="hang-always:1")
    assert leftovers(workspace) == []


@needs_ffmpeg
def test_a_crashing_engine_counts_as_a_failure(workspace, model, monkeypatch):
    with pytest.raises(supervisor.NarrationError, match="crash"):
        run(workspace, model, monkeypatch, behavior="crash:0")
    assert leftovers(workspace) == []


def test_load_failure_is_not_retried(workspace, model, monkeypatch):
    with pytest.raises(supervisor.NarrationError, match="expected GPU"):
        run(workspace, model, monkeypatch, behavior="load-fail")
    assert leftovers(workspace) == []


@needs_ffmpeg
def test_untrusted_engine_lines_are_ignored(workspace, model, monkeypatch):
    result, _ = run(workspace, model, monkeypatch, behavior="junk")
    assert len(result["items"]) == 2


def test_parse_event_accepts_only_known_well_formed_events():
    assert supervisor.parse_event('{"event": "ready"}') == {"event": "ready"}
    assert supervisor.parse_event('{"event": "item-done", "item": 0, "frames": 10}')["frames"] == 10
    for line in ('hello', '{"event": "rm -rf"}', '{"event": "item-done", "item": "0", "frames": 10}',
                 '{"event": "item-done", "item": 0, "frames": -1}', '{"event": "gen-start", "item": true}', '[1]'):
        assert supervisor.parse_event(line) is None


@pytest.mark.parametrize("change, message", [
    ({"language": "es-es"}, "Unsupported"),
    ({"voice": {"mode": "magic"}}, "Invalid voice"),
    ({"voice": {"mode": "clone", "reference": {"wav": "missing.wav", "text": "oi"}}}, "reference WAV"),
    ({"style": "x" * 301}, "style"),
    ({"engine": "chatterbox"}, "Unknown GPU engine"),
    ({"voice": {"mode": "custom", "speaker": "Ryan"}}, "Invalid voice"),
    ({"runtime": {"deviceName": "RX", "hipVisibleDevices": "0; rm", "generationTimeoutSeconds": 2,
                  "loadTimeoutSeconds": 5, "cfgValue": 2.0, "inferenceTimesteps": 10}}, "HIP"),
    ({"runtime": {"deviceName": "RX", "hipVisibleDevices": "0", "generationTimeoutSeconds": 2,
                  "loadTimeoutSeconds": 5, "cfgValue": 50, "inferenceTimesteps": 10}}, "cfgValue"),
])
def test_invalid_commands_are_rejected_before_any_process_starts(workspace, model, change, message):
    with pytest.raises(supervisor.NarrationError, match=message):
        supervisor.validate(command(workspace, model, **change), workspace)


def test_outputs_must_be_new_files_inside_the_workspace(workspace, model, tmp_path):
    outside = command(workspace, model)
    outside["items"][0]["output"] = str(tmp_path / "elsewhere.wav")
    with pytest.raises(supervisor.NarrationError, match="workspace"):
        supervisor.validate(outside, workspace)
    (workspace / "p0.wav").write_bytes(b"old")
    with pytest.raises(supervisor.NarrationError, match="workspace"):
        supervisor.validate(command(workspace, model), workspace)


def test_clone_rejects_style_and_items_need_a_seed(workspace, model, tmp_path):
    reference = tmp_path / "reference.wav"
    reference.write_bytes(b"RIFF")
    clone = {"mode": "clone", "reference": {"wav": str(reference), "text": "Olá, tudo bem?"}}
    with pytest.raises(supervisor.NarrationError, match="style"):
        supervisor.validate(command(workspace, model, voice=clone, style="animado"), workspace)
    plan = supervisor.validate(command(workspace, model, voice=clone), workspace)
    assert plan["voice"]["reference"]["text"] == "Olá, tudo bem?"
    assert plan["engine"] == "voxcpm2"
    assert [sentence["pauseAfterMs"] for sentence in plan["items"][0]["sentences"]] == [250, 0]
    unseeded = command(workspace, model)
    unseeded["items"][0]["seed"] = None
    with pytest.raises(supervisor.NarrationError, match="seed"):
        supervisor.validate(unseeded, workspace)


def test_narrate_routes_engines_to_their_actions(tmp_path):
    with pytest.raises(ValueError, match="Kokoro"):
        narrate.render({"engine": "qwen"}, tmp_path / "x.wav")
    with pytest.raises(ValueError, match="GPU"):
        narrate.render_batch({"engine": "kokoro"}, tmp_path)


def test_each_engine_validates_its_own_voice_modes_and_settings(workspace, model):
    qwen_runtime = {"deviceName": "RX 9060 XT", "hipVisibleDevices": "0", "generationTimeoutSeconds": 2,
                    "loadTimeoutSeconds": 5, "attention": "sdpa", "maxNewTokens": 2048}
    plan = supervisor.validate(command(workspace, model, engine="qwen", voice={"mode": "custom", "speaker": "Ryan"},
                                       language="en-us", runtime=qwen_runtime), workspace)
    assert plan["voice"] == {"mode": "custom", "speaker": "Ryan"}
    assert plan["runtime"]["attention"] == "sdpa" and "cfgValue" not in plan["runtime"]
    with pytest.raises(supervisor.NarrationError, match="attention"):
        supervisor.validate(command(workspace, model, engine="qwen", runtime={**qwen_runtime, "attention": "flash_attention_2"}),
                            workspace)
    voxcpm = supervisor.validate(command(workspace, model), workspace)
    assert voxcpm["runtime"]["inferenceTimesteps"] == 10 and "attention" not in voxcpm["runtime"]
