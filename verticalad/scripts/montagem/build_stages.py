"""The names of the build stages, how long each rebuild took and what the delivery refuses."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adlib
import scene3d_source
import take_speech
from media.keys import file_stamp
from media.safe_write import write_json

STAGES = ["words", "overlay", "base", "audio", "frames", "compose"]
RENDER_STAGES = {"base", "frames", "compose"}


def synthetic_refusal(ed: adlib.Edit, work: Path, stages: list[str], allowed: bool) -> str | None:
    """Why these stages must not run over synthetic words, or None. A room at N7 (the delivery profile)
    is refused always: its events would follow times nobody said. A finished MP4 needs
    --allow-synthetic-words, which only a draft has a reason to pass."""
    if not take_speech.words_file_synthetic(work):
        return None
    rooms = [sid for sid, s in ed.sources.items() if s.kind == "scene3d" and s.scene3d["profile"] == "N7" and scene3d_source.scene3d_uses(ed, sid)]
    if rooms and RENDER_STAGES.intersection(stages):
        return (f"as palavras são sintéticas (words.json com synthetic: true) e a sala {', '.join(rooms)} está em N7, o perfil "
                "de entrega: grave a fala e rode a etapa words, ou use um perfil de prévia")
    if "compose" in stages and not allowed:
        return ("as palavras são sintéticas (words.json com synthetic: true): o vídeo não pode ser entregue. Grave a fala e "
                "rode a etapa words; para um rascunho, passe --allow-synthetic-words")
    return None


TIMES_FILE = "times.json"
TIMED_STAGES = ("base", "audio", "frames", "compose")


def note_stage_time(work: Path, stage: str, receipt_before, seconds: float, frames: int, blocks: bool) -> None:
    """<work>/.build-cache/times.json: how long the last REBUILD of each heavy stage took (the stage
    saved a new receipt; a reuse does not count), the time basis of build.py --plan."""
    if stage not in TIMED_STAGES:
        return
    after = file_stamp(work / ".build-cache" / f"{stage}.json")
    if after is None or after == receipt_before:
        return
    path = work / ".build-cache" / TIMES_FILE
    try:
        times = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(times, dict):
            times = {}
    except (OSError, UnicodeError, ValueError):
        times = {}
    times[stage] = {"seconds": round(seconds, 2), "frames": frames, "blocks": blocks,
                    "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    write_json(path, times)
