"""Installs a Whisper model in the Hugging Face cache of this machine, where the transcriptions look for it.

The narration never downloads one: this command is the user's explicit request, and the only one that does it for them.

usage: & .venv/Scripts/python.exe worker/transcription/install_model.py small
"""
from __future__ import annotations

import sys


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0].startswith("-"):
        print("uso: install_model.py MODELO   (small e medium entendem português; small.en, só inglês)", file=sys.stderr)
        return 2
    from faster_whisper import download_model

    print(f"baixando o modelo Whisper «{argv[0]}» de huggingface.co…", flush=True)
    try:
        folder = download_model(argv[0])
    except Exception as error:                           # an unknown name, or no network: the reason, not the trace
        print(f"não instalado: {error}", file=sys.stderr)
        return 1
    print(f"instalado em {folder}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
