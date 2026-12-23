"""The narration voices a profile may ask for: the GPU voices named in the API and the Kokoro voices.

The user's voice has only its card: owner `usuario`, no path and nothing read from voices/."""
from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

from ..contract import FREE, USER, item
from ..paths import main_checkout, written
from . import Export, tags

MODULE = "voices"
ENGINES = "backend/src/ClipForge.Api/Services/Narration/NarrationEngines.cs"
SETTINGS = "backend/src/ClipForge.Api/appsettings.json"
MODELS = "skills/clipforge-animation-benchmarks/scripts/voice/models.json"
KOKORO = "models/kokoro/voices-v1.0.bin"
KOKORO_LICENSE = "Apache-2.0"           # skills/clipforge-animation-benchmarks/references/voice-results.md
ENGINE = {"voxcpm2": ("VoxCPM2", "voxcpm2"), "qwen": ("Qwen3-TTS", "qwen3-tts-1.7b-customvoice")}
KOKORO_VOICE = re.compile(r"([ab])([fm])_(\w+)")        # what NarrationWorker accepts: English only


def _kokoro_file(root: Path) -> Path:
    return main_checkout(root) / KOKORO


def inputs(root: Path) -> list[Path]:
    return [root / ENGINES, root / SETTINGS, root / MODELS, _kokoro_file(root)]


def _gpu_voice(voice: str, licenses: dict, default: bool) -> dict:
    engine, name = voice.split(":")
    label, model = ENGINE[engine]
    if name.startswith("clone-"):
        return item(MODULE, "voice", voice, f"Voz do usuário ({label})", owner=USER,
                    summary="clone da voz do usuário, em pt-BR; só quando o usuário pede, para um vídeo próprio",
                    tags=tags("pt-br", label, "padrão" if default else ""), license="voz de uma pessoa, usada com o consentimento dela")
    designed = name.startswith("designed-")
    return item(MODULE, "voice", voice, f"Narrador desenhado ({label})" if designed else f"{name.capitalize()} ({label})",
                summary="voz criada por descrição, em pt-BR" if designed else "voz pronta do modelo, em inglês",
                tags=tags("pt-br" if designed else "en", label, "padrão" if default else ""), owner=FREE,
                license=licenses[model], source=ENGINES)


def _kokoro_voice(voice: str) -> dict:
    accent, sex, name = KOKORO_VOICE.fullmatch(voice).groups()
    return item(MODULE, "voice", voice, f"{name.capitalize()} (Kokoro)", owner=FREE, license=KOKORO_LICENSE, source=SETTINGS,
                summary=f"voz {'feminina' if sex == 'f' else 'masculina'} em inglês {'americano' if accent == 'a' else 'britânico'}",
                tags=["en", "Kokoro"])


def export(root: Path) -> Export:
    names = re.findall(r'public const string \w+ = "((?:voxcpm2|qwen):[a-z0-9-]+)"', (root / ENGINES).read_text(encoding="utf-8-sig"))
    if not names:
        raise ValueError(f"nenhuma voz encontrada em {ENGINES}: a forma do arquivo mudou")
    licenses = {m["id"]: m["license"] for m in json.loads((root / MODELS).read_text(encoding="utf-8"))["models"]}
    settings = json.loads((root / SETTINGS).read_text(encoding="utf-8-sig"))["Narration"]["DefaultVoices"]
    defaults = {v["Voice"] for v in settings.values()}
    out = Export([_gpu_voice(v, licenses, v in defaults) for v in dict.fromkeys(names)])
    kokoro, path = {v for v in defaults if KOKORO_VOICE.fullmatch(v)}, _kokoro_file(root)
    if path.is_file():
        with zipfile.ZipFile(path) as z:
            kokoro |= {n[:-4] for n in z.namelist() if n.endswith(".npy") and KOKORO_VOICE.fullmatch(n[:-4])}
    else:
        out.notices.append(f"vozes do Kokoro: {written(path, root)} não existe nesta máquina; só a voz padrão aparece")
    for v in sorted(kokoro):
        card = _kokoro_voice(v)
        out.items.append({**card, "tags": tags(*card["tags"], "padrão" if v in defaults else "")})
    return out
