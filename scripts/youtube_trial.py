"""One short download from YouTube through the API, away from the real database and folders.

usage:
  python scripts/youtube_trial.py URL --start 10 --end 20 --authorization "canal próprio"

Run it after updating yt-dlp (README.md, «Atualizar uma instalação»), with a link its owner allowed. The API of this
worktree starts on a temporary copy (scripts/dev_server.py). The piece goes to a folder of its own in artifacts/, ffprobe
reads it there, and everything is deleted at the end.
YTDLP_PYTHON names another Python to try a version before it reaches the shared .venv.

Exit code: 0 it downloaded; 1 it failed; 3 YouTube refused, which proves nothing about the version. It never tries again.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
REFUSED = 3
# The start of the message the API gives when YouTube refuses (YtDlpFailures.cs).
REFUSAL = "O YouTube recusou"


def call(url: str, body: dict | None = None) -> dict:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=240) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as error:
        try:
            return {"error": json.load(error)["error"]}
        except (ValueError, KeyError, TypeError):
            return {"error": f"a API respondeu {error.code}"}


def verdict(message: str) -> int:
    refused = message.startswith(REFUSAL)
    print(("NÃO VALIDADO: " if refused else "FALHOU: ") + message)
    return REFUSED if refused else 1


def probe(file: Path) -> tuple[float, list[str]]:
    """Seconds and the kinds of stream, read from the file itself and not from what the API says of it."""
    found = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                                       "-of", "json", str(file)], capture_output=True, text=True, encoding="utf-8",
                                      check=True).stdout)
    return float(found["format"]["duration"]), [stream["codec_type"] for stream in found["streams"]]


def trial(api: str, folder: Path, options: argparse.Namespace, pause: float = 1.0) -> int:
    for item in call(f"{api}/downloads/dependencies"):
        if item["name"] == "yt-dlp":
            print(f"yt-dlp {item['version']}")
    job = call(f"{api}/downloads", {"url": options.url, "quality": options.quality, "authorizationConfirmed": True,
                                    "authorizationType": options.authorization, "startSeconds": options.start,
                                    "endSeconds": options.end})
    if "error" in job:
        return without_leftovers(folder, verdict(job["error"]))
    while job["status"] in ("queued", "running"):
        time.sleep(pause)
        job = call(f"{api}/jobs/{job['id']}")
        if "error" in job:
            return verdict(job["error"])
    if job["status"] != "completed":
        return without_leftovers(folder, verdict(job.get("errorMessage") or job["status"]))
    videos = sorted(folder.glob("*.mp4"))
    if len(videos) != 1:
        return verdict(f"era para haver um MP4 e há {len(videos)}")
    asked = options.end - options.start
    got, streams = probe(videos[0])
    print(f"ffprobe: {got:.1f} s, faixas {', '.join(streams)}, {videos[0].stat().st_size / 1e6:.1f} MB")
    if not {"video", "audio"} <= set(streams):
        return verdict("falta a imagem ou o som")
    # The file starts at the keyframe before the request (docs/index.html#fonte-intervalo), so it may be longer.
    if not asked - 1 <= got <= asked + 15:
        return verdict(f"foram pedidos {asked:.1f} s e o arquivo tem {got:.1f} s")
    print("BAIXOU: o trecho chegou pela API")
    return 0


def without_leftovers(folder: Path, code: int) -> int:
    """The message says that nothing was downloaded: look."""
    left = [item.name for item in folder.rglob("*") if item.is_file()]
    print(f"sobrou no destino: {', '.join(left)}" if left else "nada ficou no destino")
    return 1 if left else code


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(description="Baixa um trecho curto do YouTube pela API, longe do banco real.")
    ap.add_argument("url", help="link autorizado")
    ap.add_argument("--start", type=float, required=True, help="início, em segundos do vídeo")
    ap.add_argument("--end", type=float, required=True, help="fim, em segundos do vídeo (até 60 s depois)")
    ap.add_argument("--authorization", required=True, help="de onde vem a autorização para este link")
    ap.add_argument("--quality", default="360p", help="qualidade (padrão 360p)")
    ap.add_argument("--api", help="uso interno: a API temporária já aberta")
    ap.add_argument("--folder", type=Path, help="uso interno: onde essa API grava os vídeos")
    options = ap.parse_args(argv)
    if not 1 <= options.end - options.start <= 60:
        ap.error("o trecho precisa ter de 1 a 60 segundos")
    if options.api:
        return trial(options.api, options.folder, options)
    (REPO / "artifacts").mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="youtube-trial-", dir=REPO / "artifacts"))
    env = {**os.environ, "Youtube__DownloadDirectory": str(folder), "Youtube__DownloadTempRoot": str(folder / "partials")}
    if chosen := env.get("YTDLP_PYTHON"):
        env["Youtube__Executable"] = str(Path(chosen).resolve())
    here = Path(__file__).resolve()
    try:
        return subprocess.run([sys.executable, str(here.with_name("dev_server.py")), "api", "--minutes", "15", "--",
                               sys.executable, str(here), *argv, "--folder", str(folder), "--api", "{api}"], env=env).returncode
    finally:
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
