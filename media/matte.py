"""Recorte (fundo removido) de um trecho de vídeo ou de uma foto, com Robust Video Matting em ONNX na CPU.

O comando e a prévia são verticalad/scripts/recorte/matte.py. Quem usa daqui: o build do anúncio, o Cenário 3D e a máscara de pessoa da
Edição (worker/matting/person.py). A API leva uma cópia deste arquivo (ClipForge.Api.csproj): um import novo no topo precisa de lugar nela.

Vídeo: grava no cache compartilhado (media_cache, tipo `mattes`) o primeiro plano estimado
(`fgr`, yuv444p BT.709) e a máscara (`pha`, cinza) do trecho, quadro a quadro no fps de saída, e
um `matte.json` (fonte, intervalo, quadros, cortes de pausa, aquecimento, s/quadro). Com --out,
liga os três arquivos em PASTA (fgr.mp4, pha.mp4, matte.json), que é o que `takes[].layers[].matte`
aceita como pasta. Sem --start e --end, o trecho é o arquivo inteiro. O mesmo trecho pedido de novo, por esta linha ou pelo build (`"matte": "auto"`),
sai do cache: a chave é o conteúdo do bruto, o intervalo, o modelo e os parâmetros.

Foto (--still): PNG RGBA (cor do fgr do RVM, alfa com os níveis de --levels), para a capa
(covers/cover.js `cutout`). Aceita HEIC do iPhone: a grade de blocos é montada pelo FFmpeg antes
de qualquer filtro (FFmpeg 9.1 recusa um -vf numa grade).

Por que assim (Cygana, react «site feito por IA», 07/12):
- O quadro é normalizado como as fontes do edit v2 (rotação do decoder, fps, largura 1080 lanczos
  e o TONEMAP_HDR do media_tools para HLG/PQ, nessa ordem), para o recorte ter a mesma cor e escala da
  tomada com fundo.
- O RVM é recorrente: os estados r1..r4 levam o contexto de um quadro ao seguinte e tiram o tremor
  da máscara. O decode começa `--warmup` s antes do trecho e descarta esses quadros. O aquecimento
  nunca atravessa um corte de pausa (iPhone com iOS 18+ junta os pedaços de uma gravação pausada num
  arquivo só): o estado de um pedaço vazaria no seguinte. Um corte DENTRO do trecho zera o estado.
  Um quadro sem histórico (logo depois de um corte, ou no início do arquivo) passa SETTLE_PASSES
  vezes pela rede antes de valer, como a foto parada.
- Um bruto de 24 qps vira 30 repetindo quadros, e cada cópia passava pela rede: o estado recorrente
  avançava sem imagem nova e a borda tremia na cópia. Um quadro de entrada idêntico ao anterior
  reaproveita a saída anterior (a rede não roda e o estado não avança). O `matte.json` diz a conversão
  (`fpsConversion`) e quantos quadros do trecho são cópia (`duplicatedFrames`).
- Subir MATTE_VERSION não refaz o que já existe: um recorte pronto do mesmo pedido, feito pela versão
  anterior, continua valendo (matte_key), porque uma peça aprovada com `"matte": "auto"` não pode
  mudar sozinha no build seguinte. --renew refaz de propósito, e a partir daí vale o novo.
- Os cortes saem do `scdet` do FFmpeg (limiar 8; na IMG_0252 um corte só apareceu com 3) ou da
  lista em --cuts.
- `--ratio 0.25` é o recomendado pelos autores para 1080p. Numa foto, a frente A da Cygana chegou a
  um recorte limpo com 0.18 e níveis 170,240.

Modelo e licença: o RVM (PeterL1n/RobustVideoMatting) é GPL-3.0. O arquivo do modelo NUNCA vai para
o Git (`*.onnx` está no .gitignore): ele é lido de --model, da variável CLIPFORGE_RVM_MODEL ou de
~/.cache/clipforge/rvm/rvm_mobilenetv3_fp32.onnx (o lugar antigo, dentro da checkout em
artifacts/vertical-ad/_models/rvm/, ainda é lido). O SHA-256 é conferido com MODELS a cada uso; outro
arquivo é erro, salvo com --allow-unknown-model (ou CLIPFORGE_RVM_ALLOW_UNKNOWN=1), para teste. Este
script só carrega o modelo em tempo de execução, como dado; não copia nem altera código do RVM.
--download baixa o arquivo da release oficial v1.0.0, confere o SHA-256 e o grava no lugar padrão
(só quando pedido).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import numpy as np

from media import media_cache, media_tools
from media.keys import input_key, tool_stamp
from media.safe_write import new_temp

MODEL_NAME = "rvm_mobilenetv3_fp32.onnx"
MODEL_ENV = "CLIPFORGE_RVM_MODEL"
UNKNOWN_ENV = "CLIPFORGE_RVM_ALLOW_UNKNOWN"
MODEL_DIR = Path.home() / ".cache" / "clipforge" / "rvm"
LEGACY_MODEL_SUBDIR = Path("artifacts") / "vertical-ad" / "_models" / "rvm"     # inside a checkout, before 12/2026
RELEASE_URL = "https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/"
MODEL_URL = RELEASE_URL + MODEL_NAME
# SHA-256 of the release file (the copy used for the Cygana react of 07/12)
MODEL_SHA256 = "88d4531297118f595bf2fd60f6f566aec2e559393802d1f436c380f0cbbd2828"
# The models a matte may be made with: short name -> (file, SHA-256). The default is MobileNetV3; the
# ResNet50 file is the one compared with it on 18/12 (0.30 s against 0.20 s per frame on the desktop).
MODELS = {"mobilenetv3": (MODEL_NAME, MODEL_SHA256),
          "resnet50": ("rvm_resnet50_fp32.onnx", "25db300fcb6ee27f941a1b52c97856e8d1f13c7f35817f81a612f89af0e8a85c")}
MODEL_LICENSE = "GPL-3.0 (PeterL1n/RobustVideoMatting); o modelo fica fora do Git"

# Reuse was chosen over cutting at the native fps, which would change matte.json, the build and the render. It saves
# passes through the network; it does not reduce the tremor of the edge.
MATTE_VERSION = "matte-v2"            # v2: a repeated input frame reuses the previous output
PREVIOUS_VERSIONS = ("matte-v1",)     # finished mattes of these keep serving the same request (matte_key)
STILL_VERSION = "matte-v1"            # a photo has no repeated frames: its result did not change
MATTE_SCHEMA = "clipforge.vertical-ad-matte"
FPS = 30
WIDTH = 1080
DEFAULT_RATIO = 0.25
DEFAULT_WARMUP = 1.0
CUT_THRESHOLD = 8.0
SETTLE_PASSES = 4          # passes of a frame without history (after a cut, start of the file)
STILL_PASSES = 6           # matte_still.py of the Cygana cover (frente A)
STILL_LEVELS = (120, 235)  # alpha levels of the approved plates (08/12)
SCAN_WIDTH = 270           # scdet runs on a small copy: the score is a mean difference, not size bound
_SCD = re.compile(r"lavfi\.scd\.time=(-?\d+(?:\.\d*)?)")


class ModelMissing(FileNotFoundError):
    pass


class ModelUnknown(ModelMissing):
    """The file is there but its SHA-256 is not in MODELS (readers treat it as no usable model)."""


# ------------------------------------------------------------------ model

def model_dirs() -> list[Path]:
    """The machine folder, then the old folder of this checkout and of the main one (read only)."""
    return [MODEL_DIR, *(c / LEGACY_MODEL_SUBDIR for c in media_cache.legacy_checkouts())]


def find_model(explicit: str | os.PathLike | None = None) -> Path:
    """--model (a file or a short name of MODELS), else $CLIPFORGE_RVM_MODEL, else <MODEL_NAME> in
    model_dirs(). Only finds the file: known_model checks its SHA-256."""
    how, name = "o lugar padrão", MODEL_NAME
    if explicit is not None and str(explicit) in MODELS:
        how, name, p = f"--model {explicit}", MODELS[str(explicit)][0], None
    elif explicit:
        p, how = Path(explicit), "--model"
    elif os.environ.get(MODEL_ENV):
        p, how = Path(os.environ[MODEL_ENV]), MODEL_ENV
    else:
        p = None
    if p is None:
        p = next((d / name for d in model_dirs() if (d / name).is_file()), MODEL_DIR / name)
    if not p.is_file():
        raise ModelMissing(f"modelo RVM não encontrado em {p} ({how}). Coloque {name} em {MODEL_DIR}, "
                           f"aponte {MODEL_ENV} para ele ou rode matte.py --download (release oficial; "
                           f"{MODEL_LICENSE}).")
    return p


def known_model(path: Path) -> str:
    """Content id of the model, which must be in MODELS (or $CLIPFORGE_RVM_ALLOW_UNKNOWN=1, for tests):
    a model runs only from pinned weights. The hash is memoized per file version by source_id."""
    cid = media_cache.source_id(path)
    if cid.split(":", 1)[-1] not in {sha for _, sha in MODELS.values()} and os.environ.get(UNKNOWN_ENV) != "1":
        raise ModelUnknown(f"{path}: {cid} não é um modelo RVM conhecido ({', '.join(n for n, _ in MODELS.values())}). "
                           f"O arquivo está corrompido ou é outro; para um teste, use --allow-unknown-model "
                           f"(ou {UNKNOWN_ENV}=1).")
    return cid


def download_model(dest: Path | None = None, url: str = MODEL_URL, sha256: str = MODEL_SHA256) -> Path:
    """Download the official release file, check its SHA-256 and publish it atomically. Only on
    explicit request (--download); the build and the tests never download anything."""
    name = url.rsplit("/", 1)[-1]
    if dest is None:
        dest = next((d / name for d in model_dirs() if (d / name).is_file()), MODEL_DIR / name)
    dest = Path(dest)
    if dest.is_file():
        return dest
    tmp = new_temp(dest.parent, f".{dest.name}.", ".part")
    try:
        h = hashlib.sha256()
        with urllib.request.urlopen(url, timeout=60) as r, open(tmp, "wb") as f:
            while chunk := r.read(1 << 20):
                h.update(chunk)
                f.write(chunk)
        if h.hexdigest() != sha256:
            raise RuntimeError(f"{url}: SHA-256 {h.hexdigest()} diferente do esperado {sha256}; arquivo descartado")
        os.replace(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)
    media_tools.log(f"modelo RVM baixado em {dest} ({MODEL_LICENSE})")
    return dest


def _session(model: Path):
    """The ONNX session (monkeypatched by the tests that run without the model)."""
    import onnxruntime as ort
    return ort.InferenceSession(str(model), providers=["CPUExecutionProvider"])


class Rvm:
    """Recurrent RVM: step() takes an HxWx3 uint8 RGB frame, returns (fgr HxWx3 uint8, pha HxW uint8)."""

    def __init__(self, session, ratio: float):
        self.session = session
        self.ratio = np.array([ratio], dtype=np.float32)
        self.reset()

    def reset(self) -> None:
        self.rec = [np.zeros([1, 1, 1, 1], dtype=np.float32)] * 4

    def step(self, rgb: np.ndarray, passes: int = 1) -> tuple[np.ndarray, np.ndarray]:
        src = rgb.astype(np.float32).transpose(2, 0, 1)[None] / 255.0
        for _ in range(max(1, passes)):
            fgr, pha, *self.rec = self.session.run(None, {"src": src, "r1i": self.rec[0], "r2i": self.rec[1],
                                                          "r3i": self.rec[2], "r4i": self.rec[3],
                                                          "downsample_ratio": self.ratio})
        f = (np.clip(fgr[0].transpose(1, 2, 0), 0, 1) * 255 + 0.5).astype(np.uint8)
        p = (np.clip(pha[0, 0], 0, 1) * 255 + 0.5).astype(np.uint8)
        return f, p


# ------------------------------------------------------------------ frames, cuts and warm-up

def normalize_vf(fps: int, size: tuple[int, int], tonemap: bool, convert: str = "") -> str:
    """The v2 source normalization of build.py (fps, width 1080 lanczos, then the HDR tonemap or
    `convert`, the conversion of the ad's grade), with the height written out (frame_size) so the raw frame size is known exactly."""
    return ",".join([f"fps={fps}", f"scale={size[0]}:{size[1]}:flags=lanczos", *media_tools.to_sdr(tonemap, convert)])


def frame_size(src: str | Path, width: int = WIDTH) -> tuple[int, int]:
    p = media_tools.probe_source(str(src))
    return width, int(round(p["height"] * width / p["width"] / 2.0)) * 2


def detect_cuts(src: str | Path, t0: float, t1: float, threshold: float = CUT_THRESHOLD) -> list[float]:
    """Scene cuts (file seconds) in [t0, t1] by FFmpeg scdet: the joints of a paused iPhone recording
    show as a jump of the picture. A cut is the time of the first frame after it."""
    t0 = max(0.0, t0)
    if t1 <= t0:
        return []
    r = media_tools.run(["ffmpeg", "-hide_banner", "-nostats", "-v", "info", "-ss", f"{t0:.4f}", "-t", f"{t1 - t0:.4f}",
                         "-i", str(src), "-an", "-vf",
                         f"scale={SCAN_WIDTH}:-2,scdet=threshold={threshold:g},metadata=print:key=lavfi.scd.time",
                         "-f", "null", "-"])
    return sorted({round(t0 + float(m.group(1)), 4) for m in _SCD.finditer(r.stderr or "")})


def warm_frames(start: float, warmup: float, cuts: list[float], fps: int = FPS) -> int:
    """Frames of warm-up before `start`: up to `warmup` s, never before the file start nor across a
    cut at or before `start`. Whole output frames, so the kept frames fall on the plate's grid."""
    lo = max(0.0, start - warmup)
    for c in cuts:
        if lo < c <= start + 1e-6:
            lo = c
    return max(0, int(np.floor((start - lo) * fps + 1e-6)))


def _encoder(path: Path, size: tuple[int, int], fps: int, pix_in: str, pix_out: str) -> subprocess.Popen:
    w, h = size
    color = (["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709", "-color_primaries", "bt709",
              "-color_trc", "bt709"] if pix_in == "rgb24" else [])
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", pix_in, "-s", f"{w}x{h}",
                             "-r", str(fps), "-i", "-", *color, "-c:v", "libx264", "-preset", "medium", "-crf", "12",
                             "-profile:v", "high444", "-pix_fmt", pix_out, str(path)], stdin=subprocess.PIPE)


def _trio(folder: Path, key: str) -> dict[str, Path]:
    return {"fgr": folder / f"{key}.fgr.mp4", "pha": folder / f"{key}.pha.mp4", "json": folder / f"{key}.json"}


def _entry_paths(cid: str, key: str) -> dict[str, Path]:
    """Where a new matte is published: always under the current root."""
    return _trio(media_cache.source_folders("mattes", cid)[0], key)


def matte_key(src: str | Path, start: float, frames: int, *, fps: int = FPS, width: int = WIDTH, tonemap: bool = False,
              ratio: float = DEFAULT_RATIO, warmup: float = DEFAULT_WARMUP, cut_threshold: float = CUT_THRESHOLD,
              cuts: list[float] | None = None, model: Path | None = None, renew: bool = False,
              convert: str = "") -> tuple[str, str, Path]:
    """(source content id, cache key, model path) of a video matte request. The key depends only on
    the request (the detected cuts follow from it), so build.py can look a plate up without running
    the network or scdet.

    Every reader (the build's plates, the room's shadow, the caption check) finds an "auto" matte by
    this key, so this is where a new MATTE_VERSION must not silently replace the matte of an approved
    piece: with no matte of the current version, a finished one of a previous version for the same
    request answers with ITS key, and the plate and the room keep their hashes. A matte of the current
    version only exists beside an old one after `renew`, so it wins from then on."""
    model = find_model(model)
    model_id = known_model(model)
    cid = media_cache.source_id(src)

    def key_of(version: str) -> str:
        return input_key(version, cid, f"{start:.4f}", frames, fps, width, bool(tonemap), ratio, warmup,
                         ["cuts", cuts] if cuts is not None else ["scdet", cut_threshold], SETTLE_PASSES,
                         model_id, tool_stamp("ffmpeg"), *([["convert", convert]] if convert else []))
    key = key_of(MATTE_VERSION)
    if not renew and cached_matte(cid, key) is None:
        for version in PREVIOUS_VERSIONS:
            if cached_matte(cid, old := key_of(version)) is not None:
                return cid, old, model
    return cid, key, model


def cached_matte(cid: str, key: str) -> dict | None:
    for folder in media_cache.source_folders("mattes", cid):
        paths = _trio(folder, key)
        if not all(media_cache.has_file(p) for p in paths.values()):
            continue
        try:
            info = json.loads(paths["json"].read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError):
            continue
        return {**paths, "info": info, "cached": True}
    return None


def other_mattes(cid: str, start: float, frames: int, fps: int = FPS) -> list[dict]:
    """matte.json of the finished cache entries of the same source content that cover the interval,
    whatever their model or parameters: what a reader that found no matte can offer instead."""
    found, slack = [], 0.5 / fps
    for folder in media_cache.source_folders("mattes", cid):
        for p in sorted(folder.glob("*.json")) if folder.is_dir() else ():
            hit = cached_matte(cid, p.stem)
            info = hit["info"] if hit else None
            if not isinstance(info, dict) or info.get("sourceId") != cid:
                continue
            try:
                if (int(info["fps"]) == fps and float(info["start"]) <= start + slack
                        and float(info["start"]) + int(info["frames"]) / fps >= start + frames / fps - slack):
                    found.append(info)
            except (KeyError, TypeError, ValueError):
                continue
    return found


def other_mattes_hint(src: str | Path, start: float, frames: int, fps: int = FPS) -> str:
    """Portuguese sentence with other_mattes of a request that has no matte ("" when there is none)."""
    try:
        found = other_mattes(media_cache.source_id(src), start, frames, fps)
    except OSError:
        return ""
    if not found:
        return ""
    each = sorted({f"{i.get('model', 'modelo não anotado')} (razão {i.get('ratio', '?')}, "
                   f"{float(i['start']):.2f}-{float(i['start']) + int(i['frames']) / fps:.2f} s)" for i in found})
    return ("há recorte do mesmo trecho feito com outro modelo ou parâmetro: " + "; ".join(each)
            + f". Para usá-lo, aponte {MODEL_ENV} para o mesmo modelo ou gere a pasta com matte.py --model ... --out")


def fps_conversion(src: str | Path, fps: int) -> dict:
    """How the source reaches the output rate: its average rate (a phone's recording is variable) and
    whether the normalization repeats or drops frames."""
    source = media_tools.probe_source(str(src)).get("fps")
    kind = ("unknown" if not source else "none" if abs(source - fps) <= 0.05 else
            "duplicate" if source < fps else "drop")
    return {"sourceFps": round(float(source), 3) if source else None, "fps": fps, "kind": kind}


def frames_to_end(src: str | Path, start: float, fps: int = FPS) -> int:
    """Output frames from `start` to the end of the video, counted by decoding (container durations
    include the audio and a variable rate makes them wrong by a few frames): seconds of FFmpeg against
    minutes of network."""
    r = media_tools.run(["ffmpeg", "-hide_banner", "-nostats", "-v", "error", "-ss", f"{start:.4f}", "-i", str(src), "-an",
                         "-vf", f"fps={fps},scale=64:-2", "-f", "null", "-progress", "-", "-"])
    counts = re.findall(r"^frame=\s*(\d+)", r.stdout or "", re.M)
    if not counts or int(counts[-1]) < 1:
        raise ValueError(f"{src}: nenhum quadro de vídeo a partir de {start:.2f} s")
    return int(counts[-1])


def matte_frames(src: str | Path, start: float, frames: int, *, fps: int = FPS, width: int = WIDTH,
                 tonemap: bool = False, ratio: float = DEFAULT_RATIO, warmup: float = DEFAULT_WARMUP,
                 cut_threshold: float = CUT_THRESHOLD, cuts: list[float] | None = None,
                 model: str | os.PathLike | None = None, renew: bool = False, log=media_tools.log, convert: str = "") -> dict:
    """Matte of `frames` output frames of `src` from `start` (file seconds): {"fgr", "pha", "json"
    (cache paths), "info", "cached"}. `cuts` None = scdet over the warm-up and the take. `renew`
    ignores a matte made by a previous MATTE_VERSION (matte_key)."""
    if frames < 1:
        raise ValueError("o recorte precisa de ao menos 1 quadro")
    src = Path(src)
    cid, key, model = matte_key(src, start, frames, fps=fps, width=width, tonemap=tonemap, ratio=ratio, warmup=warmup,
                                cut_threshold=cut_threshold, cuts=cuts, model=model, renew=renew, convert=convert)
    hit = cached_matte(cid, key)
    if hit:
        made = hit["info"].get("matteVersion", PREVIOUS_VERSIONS[0])
        if made != MATTE_VERSION:
            log(f"recorte {src.name} {start:.2f} s: mantido o que já existia ({made}); matte.py --renew refaz")
        return hit
    conversion = fps_conversion(src, fps)
    end = start + frames / fps
    scanned = detect_cuts(src, start - warmup, end, cut_threshold) if cuts is None else sorted(float(c) for c in cuts)
    n_warm = warm_frames(start, warmup, scanned, fps)
    w0 = start - n_warm / fps
    inner = sorted({int(round((c - start) * fps)) for c in scanned if start + 0.5 / fps < c < end - 0.5 / fps})
    size = frame_size(src, width)
    paths = _entry_paths(cid, key)
    tmp = {k: media_cache.temp_for(p) for k, p in paths.items() if k != "json"}
    log(f"recorte {src.name} {start:.2f}-{end:.2f} s ({frames} quadros, aquecimento {n_warm}"
        + (f", cortes em {', '.join(f'{c:.2f}' for c in scanned)} s" if scanned else "")
        + (f", bruto a {conversion['sourceFps']:g} qps: quadros repetidos até {fps}" if conversion["kind"] == "duplicate" else
           f", bruto a {conversion['sourceFps']:g} qps: quadros descartados até {fps}" if conversion["kind"] == "drop" else "")
        + ")")
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{w0:.4f}", "-i", str(src), "-an", "-vf",
                            media_tools.with_colours(f"{normalize_vf(fps, size, tonemap, convert)},format=rgb24"), "-frames:v", str(n_warm + frames),
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    encs = {"fgr": _encoder(tmp["fgr"], size, fps, "rgb24", "yuv444p"), "pha": _encoder(tmp["pha"], size, fps, "gray", "gray")}
    rvm = Rvm(_session(model), ratio)
    fsize = size[0] * size[1] * 3
    i = kept = runs = repeated = 0
    history = 0                       # passes since the state was zeroed
    last_buf = last_out = None
    tic = time.time()
    try:
        while kept < frames:
            buf = dec.stdout.read(fsize)
            if len(buf) < fsize:
                break
            rgb = np.frombuffer(buf, np.uint8).reshape(size[1], size[0], 3)
            # a kept frame without history: the first one when there is no warm-up, or the first one
            # after a pause cut inside the take (the state is zeroed there)
            cut_here = i > n_warm and (i - n_warm) in inner
            if cut_here:
                rvm.reset()
                history = 0
            settle = cut_here or (i == 0 and n_warm == 0)
            same = buf == last_buf
            # A copy of the previous frame (fps conversion) reuses its output: the state must not
            # advance without a new picture. Before SETTLE_PASSES passes it still runs, so a take on a
            # frozen picture settles as it did.
            if same and not cut_here and history >= SETTLE_PASSES:
                fgr, pha = last_out
            else:
                passes = SETTLE_PASSES if settle else 1
                fgr, pha = last_out = rvm.step(rgb, passes)
                history += passes
                runs += 1
            last_buf = buf
            if i >= n_warm:
                repeated += int(same and kept > 0)
                encs["fgr"].stdin.write(fgr.tobytes())
                encs["pha"].stdin.write(pha.tobytes())
                kept += 1
            i += 1
            if i % 30 == 0:
                print(f"PROGRESS {kept}/{frames} ({(time.time() - tic) / i:.2f} s/quadro)", flush=True)
    finally:
        dec.stdout.close()
        dec.wait()
        for e in encs.values():
            if e.stdin:
                try:
                    e.stdin.close()
                except OSError:
                    pass
            e.wait()
    try:
        if kept != frames or any(e.returncode for e in encs.values()):
            raise RuntimeError(f"recorte de {src.name}: {kept} quadros de {frames} (o bruto acaba antes de {end:.2f} s?)")
        spf = (time.time() - tic) / max(1, i)
        info = {"schema": MATTE_SCHEMA, "version": 1, "source": str(src.resolve()), "sourceId": cid,
                "start": round(start, 4), "end": round(end, 4), "fps": fps, "frames": frames, "width": size[0],
                "height": size[1], "tonemap": bool(tonemap), **({"conversion": convert} if convert else {}), "warmupFrames": n_warm, "warmStart": round(w0, 4),
                "cuts": scanned, "innerCuts": [round(start + n / fps, 4) for n in inner], "ratio": ratio,
                "model": model.name, "modelId": media_cache.source_id(model), "secondsPerFrame": round(spf, 3),
                "matteVersion": MATTE_VERSION, "fpsConversion": conversion, "duplicatedFrames": repeated,
                "networkFrames": runs}
        for k in ("fgr", "pha"):
            media_cache.publish(tmp[k], paths[k])
        media_cache.write_entry_json(paths["json"], info)
    finally:
        for t in tmp.values():
            t.unlink(missing_ok=True)
    log(f"recorte pronto: {frames} quadros ({repeated} cópia(s) do anterior), {spf:.2f} s/quadro")
    return {**paths, "info": info, "cached": False}


def link_into(result: dict, out: Path, overwrite: bool = False) -> Path:
    """fgr.mp4, pha.mp4 and matte.json of a matte_frames result in `out` (a takes[].layers[].matte folder)."""
    out.mkdir(parents=True, exist_ok=True)
    names = {"fgr": "fgr.mp4", "pha": "pha.mp4", "json": "matte.json"}
    if not overwrite:
        taken = [n for n in names.values() if (out / n).exists()]
        if taken:
            raise FileExistsError(f"{out}: já tem {', '.join(taken)}; use --overwrite ou outra pasta")
    for k, n in names.items():
        dst = out / n
        dst.unlink(missing_ok=True)
        try:
            os.link(result[k], dst)
        except OSError:
            shutil.copy2(result[k], dst)
    return out


def read_matte_folder(folder: str | Path) -> dict:
    """matte.json of a matte.py --out folder (or of the lot tool of 07/12), with fgr/pha paths."""
    folder = Path(folder)
    try:
        info = json.loads((folder / "matte.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as e:
        raise FileNotFoundError(f"{folder}: sem matte.json legível ({e}); gere com matte.py --out") from None
    for k in ("start", "frames", "fps"):
        if not isinstance(info.get(k), (int, float)) or isinstance(info.get(k), bool):
            raise ValueError(f"{folder / 'matte.json'}: campo {k} ausente ou inválido")
    paths = {"fgr": folder / "fgr.mp4", "pha": folder / "pha.mp4"}
    for p in paths.values():
        if not p.is_file():
            raise FileNotFoundError(f"{p} não existe")
    return {**paths, "json": folder / "matte.json", "info": info}


# ------------------------------------------------------------------ stills

STILL_EXT = {".heic", ".heif", ".jpg", ".jpeg", ".png", ".webp", ".avif", ".bmp", ".tif", ".tiff"}


def is_still(path: str | Path) -> bool:
    return Path(path).suffix.lower() in STILL_EXT


def still_png(src: str | Path, dst: str | Path) -> Path:
    """Decode a photo to PNG with no filter. An iPhone HEIC is a grid of 512 px HEVC tiles that
    FFmpeg 9.1 assembles itself (stream group), but it refuses any -vf on that grid ("Simple and
    complex filtering cannot be used together") and `-map 0:g:0` gives one tile: decode first,
    filter the PNG afterwards."""
    dst = Path(dst)
    media_tools.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-frames:v", "1", "-update", "1", str(dst)])
    if not media_cache.has_file(dst):
        raise RuntimeError(f"{src}: o FFmpeg não decodificou a foto")
    return dst


def _levels(pha: np.ndarray, levels: tuple[int, int] | None) -> np.ndarray:
    if not levels or tuple(levels) == (0, 255):
        return pha
    lo, hi = levels
    return (np.clip((pha.astype(np.float32) - lo) * 255.0 / (hi - lo), 0, 255) + 0.5).astype(np.uint8)


def matte_still(src: str | Path, *, ratio: float = DEFAULT_RATIO, passes: int = STILL_PASSES,
                levels: tuple[int, int] | None = STILL_LEVELS, width: int = WIDTH,
                model: str | os.PathLike | None = None) -> dict:
    """RGBA PNG (cache path) of a photo cut out: the photo at `width` px, passed `passes` times so the
    recurrent state settles on it, fgr as colour and pha (with `levels`) as alpha."""
    src = Path(src)
    model = find_model(model)
    model_id = known_model(model)
    cid = media_cache.source_id(src)
    lv = list(levels) if levels else None
    key = input_key(STILL_VERSION, "still", cid, width, ratio, passes, lv, model_id, tool_stamp("ffmpeg"))
    dest = media_cache.entry("mattes", cid, key, ".png")
    if media_cache.has_file(dest):
        return {"png": dest, "cached": True}
    with tempfile.TemporaryDirectory(prefix="matte-still-") as d:
        png = still_png(src, Path(d) / "foto.png")
        w0, h0 = (int(v) for v in media_tools.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                               "stream=width,height", "-of", "csv=p=0", str(png)]).stdout.strip().split(",")[:2])
        size = (width, int(round(h0 * width / w0 / 2.0)) * 2)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(png), "-vf",
                              f"scale={size[0]}:{size[1]}:flags=lanczos,format=rgb24", "-f", "rawvideo", "-"],
                             capture_output=True, check=True).stdout
        rgb = np.frombuffer(raw, np.uint8).reshape(size[1], size[0], 3)
        fgr, pha = Rvm(_session(model), ratio).step(rgb, passes)
        rgba = np.dstack([fgr, _levels(pha, levels)])
        tmp = media_cache.temp_for(dest)
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{size[0]}x{size[1]}",
                            "-i", "-", "-frames:v", "1", str(tmp)], input=rgba.tobytes(), check=True)
            media_cache.publish(tmp, dest)
        finally:
            tmp.unlink(missing_ok=True)
    return {"png": dest, "cached": False}
