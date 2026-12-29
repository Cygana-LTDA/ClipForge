"""A força de um som: o volume de um arquivo, pelo FFmpeg, e a conta por trechos, que dá o mesmo que o som inteiro."""
from __future__ import annotations
import json,re,subprocess
from pathlib import Path
import numpy as np
from audio.base.ffmpeg import roda
from audio.base.sinal import SR
def db(x): return 10**(x/20)
def rms(x):
    """A força de um som, sem contar o silêncio. x = as amostras ou os pedaços delas, em ordem (cortes)."""
    p=SR//20; Q=[]
    for y in [x] if isinstance(x,np.ndarray) else x:
        n=len(y)//p
        if n: Q.append((y[:n*p].reshape(n,-1)**2).mean(1))
    q=np.concatenate(Q) if Q else (y**2).mean(keepdims=True); q=q[q>max(q.max()*1e-3,1e-10)]; return float(np.sqrt(q.mean())) if len(q) else 0.
PEDACO=SR*10      # múltiplo do vigésimo de segundo de rms: assim a conta em pedaços é a mesma, bit a bit, do som inteiro
def cortes(n): return [(a,min(n,a+PEDACO)) for a in range(0,n,PEDACO)]
def volume(a):
    """(LUFS, dBTP) de um arquivo."""
    d=measured(roda('ffmpeg','-hide_banner','-nostats','-i',a,'-map','0:a:0','-af','loudnorm=print_format=json','-f','null','-').stderr.decode('utf-8','replace')); return float(d['input_i']),float(d['input_tp'])


def measured(said: str) -> dict:
    """What loudnorm measured, in the text that FFmpeg wrote: the last JSON of it. The values are texts, as they came."""
    return json.loads(said[said.rindex("{"):said.rindex("}") + 1])


def _integrated(said: str) -> float | None:
    """The LUFS of the whole sound in the text of ebur128: the last one, because it also writes one per moment."""
    found = re.findall(r"I: +(-?\d+(?:\.\d+)?) LUFS", said)
    return float(found[-1]) if found else None


def loudness_command(path: Path, *flags: str) -> list[str]:
    """The text of this command is in the fingerprint of every finished ad (SOUND_OF_ALWAYS in ad_sound.py): `flags` is for who asks for one more."""
    return ["ffmpeg", "-hide_banner", *flags, "-i", str(path), "-af", "ebur128", "-f", "null", "-"]


def loudness(path: Path, *flags: str) -> float:
    r = subprocess.run(loudness_command(path, *flags), capture_output=True, text=True, encoding="utf-8", errors="replace")
    lufs = _integrated(r.stderr)
    if lufs is None:
        raise RuntimeError(f"could not measure loudness of {path}")
    return lufs


def ebur128(path: Path, extra: str = "") -> tuple[list[tuple[float, float]], float | None, float | None]:
    """Momentary loudness series (t, M) plus integrated LUFS and true peak from FFmpeg's ebur128."""
    af = "ebur128=peak=true" + (f",{extra}" if extra else "")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", af, "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"ebur128 failed on {path}:\n{r.stderr[-1500:]}")
    series = [(float(t), float(m)) for t, m in re.findall(r"t: *([\d.]+)\s+TARGET:\S+\s+LUFS\s+M: *(-?[\d.]+)", r.stderr)]
    p = re.findall(r"Peak:\s+(-?(?:\d+(?:\.\d+)?|inf)) dBFS", r.stderr)
    return series, _integrated(r.stderr), (float(p[-1]) if p else None)
