"""The narrative.json of the composer: what each scene may say, its checks and its pace.

A scene is spoken or silent. Spoken: `narration` (one paragraph per sentence, no pause, as always) or `paragraphs`, which
says where the voice breaks and how long it waits. Silent: `durationSeconds`, for a scene, or a whole piece, without speech.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

# At the end of sys.path, as formats/__init__.py asks: nothing at the root may win over the standard library.
if (_ROOT := str(Path(__file__).resolve().parents[3])) not in sys.path:
    sys.path.append(_ROOT)
import formats  # noqa: E402

# A cautious pt-BR planning pace: real takes went from 2.5 to 3.5 words/s, depending on the voice and the text.
# `wordsPerSecond` in the narrative replaces it; recalibrate with the first real narration.
DEFAULT_WPS = 2.7
# References the table compares with, never rules: `pace` in narrative.json changes or turns off (null) each one.
DEFAULT_PACE: dict[str, Any] = {"openingSeconds": 3.0, "sceneSeconds": 6.0, "totalSeconds": [15, 45], "variedSentences": True}
# The limit of the script contract (EnglishScriptValidation): the API refuses a longer pause.
MAX_PAUSE_MS = 10_000
# The largest seed the API takes (docs/index.html#animacao-voz).
MAX_SEED = 2**31 - 1
# The longest document of the engine, a horizontal one. The engine has the last word.
MAX_SCENE_SECONDS = formats.get("horizontal").max_frames // formats.get("horizontal").fps
# Where a source comes from when it is not a page of the internet (docs/index.html#contratos), and how a person reads it.
SOURCE_NAMES = {"document": "documento", "calculation": "conta própria"}


class ComposerError(Exception):
    """A problem the agent can fix; printed without a traceback."""


_WORD = re.compile(r"[\w'’\-]+", re.UNICODE)


def tokens(text: str) -> list[str]:
    return _WORD.findall(text)


def norm_token(token: str) -> str:
    token = unicodedata.normalize("NFD", token.lower())
    token = "".join(c for c in token if unicodedata.category(c) != "Mn")
    return re.sub(r"[^\w]", "", token)


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.?!…])\s+", text.strip())
    return [p for p in parts if p]


def is_silent(scene: dict[str, Any]) -> bool:
    return scene.get("durationSeconds") is not None


def spoken_scenes(narrative: dict[str, Any]) -> list[dict[str, Any]]:
    return [scene for scene in narrative["scenes"] if not is_silent(scene)]


def paragraphs_of(scene: dict[str, Any]) -> list[dict[str, Any]]:
    """[{text, pauseAfterMilliseconds}] as the script receives them, with the `seed` of the voice where one was chosen."""
    if is_silent(scene):
        return []
    written = scene.get("paragraphs")
    if written is None:
        return [{"text": sentence, "pauseAfterMilliseconds": 0} for sentence in sentences(scene["narration"])]
    return [{"text": p.strip(), "pauseAfterMilliseconds": 0} if isinstance(p, str)
            else {"text": p["text"].strip(), "pauseAfterMilliseconds": p.get("pauseAfterMilliseconds", 0),
                  **({"seed": p["seed"]} if p.get("seed") is not None else {})} for p in written]


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _paragraph_problems(label: str, written: Any) -> list[str]:
    if not isinstance(written, list) or not written:
        return [f"{label}.paragraphs precisa ter ao menos um parágrafo"]
    problems = []
    for i, item in enumerate(written):
        where = f"{label}.paragraphs[{i}]"
        text = item if isinstance(item, str) else item.get("text") if isinstance(item, dict) else None
        if not isinstance(text, str) or not text.strip():
            problems.append(f"{where} precisa ser um texto, ou {{ \"text\": …, \"pauseAfterMilliseconds\": … }}")
        if not isinstance(item, dict):
            continue
        if extra := sorted(set(item) - {"text", "pauseAfterMilliseconds", "seed"}):
            problems.append(f"{where} não conhece {', '.join(extra)}")
        pause = item.get("pauseAfterMilliseconds", 0)
        if not isinstance(pause, int) or isinstance(pause, bool) or not 0 <= pause <= MAX_PAUSE_MS:
            problems.append(f"{where}.pauseAfterMilliseconds vai de 0 a {MAX_PAUSE_MS}, em número inteiro")
        seed = item.get("seed", 0)
        if not isinstance(seed, int) or isinstance(seed, bool) or not 0 <= seed <= MAX_SEED:
            problems.append(f"{where}.seed vai de 0 a {MAX_SEED}, em número inteiro")
    return problems


def _speech_problems(label: str, scene: dict[str, Any]) -> list[str]:
    if is_silent(scene):
        seconds = scene["durationSeconds"]
        problems = [] if _is_number(seconds) and 0 < seconds <= MAX_SCENE_SECONDS else [
            f"{label}.durationSeconds precisa ser um número maior que 0, até {MAX_SCENE_SECONDS}"]
        if scene.get("narration") or scene.get("paragraphs") is not None:
            problems.append(f"{label} tem fala e durationSeconds: a duração da cena falada vem da transcrição; "
                            "durationSeconds é só da cena sem fala")
        return problems
    if scene.get("paragraphs") is None:
        spoken = scene.get("narration")
        return [] if isinstance(spoken, str) and spoken.strip() else [
            f"{label}.narration ausente (cena sem fala: diga durationSeconds)"]
    if scene.get("narration") is not None:
        return [f"{label} tem narration e paragraphs: use só um, para a fala não ter dois textos"]
    return _paragraph_problems(label, scene["paragraphs"])


def source_problems(label: str, source: Any) -> list[str]:
    """Only the sources that say an `origin`; a page of the internet is checked by the API, as before."""
    if not isinstance(source, dict) or source.get("origin") is None:
        return []
    problems = []
    if source["origin"] not in tuple(SOURCE_NAMES):      # a list or an object has no hash, and the file may bring one
        problems.append(f"{label}.origin aceita {' ou '.join(SOURCE_NAMES)}; página da internet não leva origin")
    if source.get("url") is not None:
        problems.append(f"{label} tem origin e url: com página da internet, tire origin")
    if not isinstance(source.get("note"), str) or not source["note"].strip():
        problems.append(f"{label}.note ausente: diga qual é o documento e onde ele está, ou a conta feita")
    return problems


def load_narrative(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    problems: list[str] = []
    if not isinstance(data, dict):
        raise ComposerError("narrative.json precisa ser um objeto.")
    for key in ("title", "language"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            problems.append(f"campo '{key}' ausente")
    if data.get("language") not in ("pt-BR", "en"):
        problems.append("language precisa ser 'pt-BR' ou 'en'")
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        problems.append("scenes precisa ter ao menos uma cena")
        scenes = []
    seen: set[str] = set()
    for i, scene in enumerate(scenes):
        label = f"scenes[{i}]"
        if not isinstance(scene, dict):
            problems.append(f"{label} precisa ser objeto")
            continue
        for key in ("name", "beat", "visual"):
            if not isinstance(scene.get(key), str) or not scene[key].strip():
                problems.append(f"{label}.{key} ausente")
        problems += _speech_problems(label, scene)
        name = scene.get("name")
        if isinstance(name, str):
            if name in seen:
                problems.append(f"{label}.name repetido: '{name}' (os ajustes são pedidos pelo nome)")
            seen.add(name)
            if len(name) > 80:
                problems.append(f"{label}.name passa de 80 caracteres")
    pace = data.get("pace", {})
    if not isinstance(pace, dict) or set(pace) - set(DEFAULT_PACE):
        problems.append(f"pace aceita só {', '.join(DEFAULT_PACE)}")
    elif (total := pace.get("totalSeconds")) is not None and not (isinstance(total, list) and len(total) == 2):
        problems.append("pace.totalSeconds precisa ser [mínimo, máximo] ou null")
    voice = data.get("voice")
    if voice is not None and not (isinstance(voice, dict) and all(isinstance(voice.get(k), str) and voice[k].strip()
                                                                   for k in ("modelId", "voice"))):
        problems.append("voice precisa de 'modelId' e 'voice' (veja composer.py voices)")
    for i, source in enumerate(data.get("sources") or []):
        problems += source_problems(f"sources[{i}]", source)
    if problems:
        raise ComposerError("narrative.json inválido:\n  " + "\n  ".join(problems))
    for scene in scenes:
        if is_silent(scene):
            scene["narration"] = ""
        elif scene.get("paragraphs") is not None:
            scene["narration"] = " ".join(p["text"] for p in paragraphs_of(scene))
    return data


def _silent_warnings(scenes: list[dict[str, Any]]) -> list[str]:
    """The narration is one audio from frame 0: a silent scene only fits where the voice waits."""
    if all(is_silent(scene) for scene in scenes):
        return []
    warnings = []
    waiting = 0.0
    for i, scene in enumerate(scenes):
        if not is_silent(scene):
            waiting = paragraphs_of(scene)[-1]["pauseAfterMilliseconds"] / 1000
            continue
        if not any(not is_silent(later) for later in scenes[i + 1:]):
            break                                       # after the last word there is no voice to run into
        if i == 0 or all(is_silent(before) for before in scenes[:i]):
            warnings.append(f"'{scene['name']}': a narração começa no quadro 0, então a peça falada não abre com cena sem fala.")
            continue
        waiting -= scene["durationSeconds"]
        if waiting < -1e-9:
            warnings.append(f"'{scene['name']}': a voz não espera {scene['durationSeconds']:g} s antes da próxima cena falada; "
                            "ponha essa espera no pauseAfterMilliseconds do último parágrafo antes dela.")
    return warnings


def pace_rows(narrative: dict[str, Any], wps: float | None = None) -> tuple[list[dict[str, Any]], list[str]]:
    wps = float(wps or narrative.get("wordsPerSecond") or DEFAULT_WPS)
    pace = {**DEFAULT_PACE, **narrative.get("pace", {})}
    rows: list[dict[str, Any]] = []
    warnings: list[str] = []
    for i, scene in enumerate(narrative["scenes"]):
        silent = is_silent(scene)
        words = 0 if silent else len(tokens(scene["narration"]))
        seconds = float(scene["durationSeconds"]) if silent else words / wps
        rows.append({"index": i, "name": scene["name"], "beat": scene["beat"], "words": words,
                     "seconds": round(seconds, 1), "scene": scene})
        if not silent and re.search(r"\d", scene["narration"]):
            warnings.append(f"'{scene['name']}': a narração tem dígitos; número, data, hora, moeda e porcentagem são "
                            "lidos, mas sinais como × ÷ / = − ² precisam ir por extenso.")
        if pace["sceneSeconds"] and seconds > pace["sceneSeconds"]:
            warnings.append(f"'{scene['name']}': {seconds:.1f} s; acima de {pace['sceneSeconds']:g} s, veja se o estilo quer a cena "
                            "parada ou um evento visual no meio.")
        if not silent and scene["narration"].strip()[-1] not in ".?!…":
            warnings.append(f"'{scene['name']}': a narração não termina em fim de frase (o corte da cena cai no meio de palavra).")
        if scene.get("sources") is None and re.search(r"\d", scene.get("onScreenText", "")) and not scene.get("claims"):
            warnings.append(f"'{scene['name']}': o texto na tela tem número, mas a cena não cita 'claims' com fonte.")
    warnings += _silent_warnings(narrative["scenes"])
    first = [] if is_silent(narrative["scenes"][0]) else sentences(narrative["scenes"][0]["narration"])
    limit = round(pace["openingSeconds"] * wps) if pace["openingSeconds"] else None
    if first and limit and len(tokens(first[0])) > limit:
        warnings.append(f"gancho: a primeira frase tem {len(tokens(first[0]))} palavras (~{len(tokens(first[0])) / wps:.1f} s); "
                        f"a referência é {pace['openingSeconds']:g} s (~{limit} palavras); abertura lenta é escolha do estilo.")
    total = total_seconds(narrative, wps)
    low, high = pace["totalSeconds"] or (0, float("inf"))
    if total < low:
        warnings.append(f"total {total:.0f} s: abaixo de {low:g} s; confirme que é a duração combinada.")
    elif total > high:
        warnings.append(f"total {total:.0f} s: acima de {high:g} s; confirme que é a duração combinada.")
    lengths = [len(tokens(s)) for r in rows for s in sentences(r["scene"]["narration"]) if not is_silent(r["scene"])]
    if pace["variedSentences"] and len(lengths) >= 4 and len(set(lengths)) == 1:
        warnings.append("todas as frases têm o mesmo tamanho: se não for de propósito, varie.")
    return rows, warnings


def total_seconds(narrative: dict[str, Any], wps: float) -> float:
    """The speech, plus the waits that were written, or the silent scenes that fill them, whichever is longer."""
    spoken = sum(len(tokens(scene["narration"])) for scene in spoken_scenes(narrative)) / wps
    waits = sum(p["pauseAfterMilliseconds"] for scene in spoken_scenes(narrative) for p in paragraphs_of(scene)) / 1000
    return spoken + max(waits, sum(scene["durationSeconds"] for scene in narrative["scenes"] if is_silent(scene)))


def pause_lines(narrative: dict[str, Any]) -> list[str]:
    """What `paragraphs` chose, for the table: the spoken text of the table stays exactly what will be read."""
    lines = []
    for scene in narrative["scenes"]:
        if scene.get("paragraphs") is not None:
            parts = [f"«{p['text']}»" + (f" espera {p['pauseAfterMilliseconds']} ms" if p["pauseAfterMilliseconds"] else "")
                     for p in paragraphs_of(scene)]
            lines.append(f"{scene['name']}: " + " · ".join(parts))
    return lines
