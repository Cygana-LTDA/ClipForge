"""Build a vertical ad from edit.json (schema clipforge.vertical-ad-edit v1).

Stages (default: all, in order):
  words    transcribe each take without VAD, align it to the verified take text, correct the first
           and last word with the audio energy, write words.json, timing.js and captions.js
  overlay  assemble the UI layer folder: template + brand kit + the video's timeline.js
  base     graded video plate: intro black, takes (HDR->SDR, grade, reframe, per-take zoom), end black
  audio    voice (per-take loudness match + clean-up chain), music (drop on an anchor, ending splice),
           synthesized SFX, sidechain ducking and two-pass loudnorm
  frames   render the UI layer to PNG frames with alpha (renderer/frames.js, needs npm install once)
  compose  base + glitch windows + UI layer + mix -> output MP4 (BT.709 tagged) and cover PNG

usage: .venv/Scripts/python.exe skills/clipforge-vertical-ad/scripts/build.py EDIT.json --work DIR
       [--stages words,overlay,...] [--workers 4] [--overwrite]
The output path in edit.json is never overwritten unless --overwrite is given (deliveries are
numbered: 002, 003, ...).
"""
import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

import adlib
import sfx as sfxlib

STAGES = ["words", "overlay", "base", "audio", "frames", "compose"]
REPO = adlib.SKILL_DIR.parents[1]


def repo_path(p: str) -> Path:
    """Delivery paths in edit.json are relative to the repository root (e.g. Clips/<project>/...)."""
    q = Path(p)
    return q if q.is_absolute() else REPO / q


def loudness(path: Path) -> float:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.findall(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", r.stderr)
    if not m:
        raise RuntimeError(f"could not measure loudness of {path}")
    return float(m[-1])


# ------------------------------------------------------------------ words / captions

def stage_words(ed: adlib.Edit, work: Path):
    d = ed.data
    hot = d.get("hotwords", "")
    cap = d.get("captions", {})
    max_words = int(cap.get("maxWords", 3))
    all_words = {}
    for k in ed.takes:
        wav = adlib.extract_wav(str(ed.rel(d["source"])), work / f"take_{k.id}16k.wav", k.start, k.end - k.start)
        a, sr = adlib.read_wav(wav)
        ww = adlib.transcribe(a, hot, d.get("language", "pt"))
        if not ww:
            raise RuntimeError(f"take {k.id}: no speech recognized")
        tokens = adlib.parse_marked_text(k.text) if k.text else [{"text": w["text"], "kw": False, "group": None} for w in ww]
        extra_kw = {adlib.norm(x) for x in next(t for t in d["takes"] if t["id"] == k.id).get("keywords", [])}
        for t in tokens:
            t["kw"] = t["kw"] or adlib.norm(t["text"]) in extra_kw
        al = adlib.align_text(ww, tokens)
        on, off = adlib.speech_edges(a, sr, thr=-38.0)
        if on is not None and abs(on - al[0]["start"]) < 0.6:
            al[0]["start"] = on            # Whisper starts the first word early
        if off is not None and abs(off - al[-1]["end"]) < 1.0:
            al[-1]["end"] = off            # ... and stretches the last one
        prev = -1.0
        for w in al:                       # keep onsets strictly increasing after alignment
            w["start"] = max(w["start"], prev + 0.02); prev = w["start"]
            w["end"] = max(w["end"], w["start"] + 0.05)
            w["start"] += k.out; w["end"] += k.out
        if al[-1]["end"] > k.out_end + 0.01:
            adlib.log(f"! take {k.id}: speech runs to {al[-1]['end']:.2f}, past the take end {k.out_end:.2f}")
        k.words = al
        all_words[k.id] = al
        heard = " ".join(w["text"] for w in ww)
        adlib.log(f"take {k.id} out {k.out:.3f}-{k.out_end:.3f}  whisper: {heard}")

    # caption groups: '|' breaks in the take text win; otherwise greedy <= maxWords, breaking at
    # punctuation. Groups never cross a sentence end or a take boundary.
    problem_until = adlib.resolve(ed, cap["problemUntil"]) if cap.get("problemUntil") else -1
    groups = []
    for k in ed.takes:
        cur = []
        def flush():
            if cur:
                groups.append({"take": k.id, "words": list(cur)}); cur.clear()
        for i, w in enumerate(k.words):
            if cur and w.get("group") is not None and w["group"] != cur[-1].get("group"):
                flush()
            cur.append(w)
            if w.get("group") is None and (len(cur) >= max_words or re.search(r"[.!?,;:]$", w["text"])):
                flush()
            elif w.get("group") is not None and re.search(r"[.!?]$", w["text"]) and i + 1 < len(k.words) and k.words[i + 1].get("group") == w["group"]:
                flush()            # a sentence end inside a marked group still closes it
        flush()
    caps = []
    for i, g in enumerate(groups):
        k = ed.take(g["take"])
        start = g["words"][0]["start"]
        nxt = groups[i + 1] if i + 1 < len(groups) else None
        end = nxt["words"][0]["start"] if nxt and nxt["take"] == g["take"] else k.out_end
        caps.append({"w": [[w["text"], round(w["start"], 3)] for w in g["words"]],
                     "k": [j for j, w in enumerate(g["words"]) if w["kw"]],
                     "c": "g" if start < problem_until else "p", "end": round(min(end, ed.end_card), 3)})
    timing = {
        "fps": ed.fps, "frames": ed.total_frames, "intro": ed.intro, "endCard": round(ed.end_card, 4), "total": round(ed.total, 4),
        "takes": [{"id": k.id, "out": round(k.out, 4), "end": round(k.out_end, 4), "src": [k.start, round(k.end, 4)], "zoom": k.zoom} for k in ed.takes],
        "words": {kid: [[w["text"], round(w["start"], 3), round(w["end"], 3)] for w in ws] for kid, ws in all_words.items()},
        "glitch": [[round(adlib.resolve(ed, g["at"]) - g.get("before", 0.0), 3), round(adlib.resolve(ed, g["at"]) + g.get("after", 0.3), 3)] for g in d.get("glitch", [])],
    }
    (work / "words.json").write_text(json.dumps(timing["words"], ensure_ascii=False, indent=1), encoding="utf-8")
    adlib.write_js(work / "timing.js", "TIMING", timing)
    adlib.write_js(work / "captions.js", "CAPS", caps)
    adlib.log("captions: " + " | ".join(" ".join(w[0] for w in c["w"]) for c in caps))


def load_timing(ed: adlib.Edit, work: Path):
    t = json.loads((work / "timing.js").read_text(encoding="utf-8").split("=", 1)[1].rstrip().rstrip(";"))
    for k in ed.takes:
        k.words = [{"text": w[0], "start": w[1], "end": w[2]} for w in t["words"][k.id]]
    return t


# ------------------------------------------------------------------ overlay folder

def hex_rgb(h):
    h = h.lstrip("#"); return ",".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))


def stage_overlay(ed: adlib.Edit, work: Path):
    d = ed.data
    ov = work / "overlay"; ov.mkdir(exist_ok=True)
    tpl = adlib.SKILL_DIR / "template"
    for f in ("overlay.html", "engine.js"):
        shutil.copy2(tpl / f, ov / f)
    brand_dir = adlib.SKILL_DIR / "brands" / d["brand"]
    b = json.loads((brand_dir / "brand.json").read_text(encoding="utf-8"))
    for key, name in (("vertical", "logo-vertical.svg"), ("symbol", "logo-symbol.svg")):
        shutil.copy2(brand_dir / b["logos"][key], ov / name)
    font = brand_dir / b["font"]["file"]
    shutil.copy2(font, ov / font.name)
    c = b["colors"]
    css = [f"@font-face{{font-family:'BrandFont';src:url('{font.name}') format('truetype');font-weight:100 900}}",
           ":root{--font:'BrandFont';" + "".join(f"--{k}:{v};--{k}Rgb:{hex_rgb(v)};" for k, v in c.items()) + "}"]
    (ov / "brand.css").write_text("\n".join(css) + "\n", encoding="utf-8")
    for f in ("timing.js", "captions.js"):
        shutil.copy2(work / f, ov / f)
    shutil.copy2(ed.rel(d["overlay"]["timeline"]), ov / "timeline.js")
    adlib.log(f"overlay folder ready: {ov}")


# ------------------------------------------------------------------ base plate

def stage_base(ed: adlib.Edit, work: Path):
    d = ed.data
    src = str(ed.rel(d["source"]))
    fr = d["frame"]
    scale, cx, cy = float(fr.get("scale", 1.2)), int(fr.get("cropX", 0)), int(fr.get("cropY", 220))
    fx, fy = fr.get("face", [648, 690])
    vf = []
    if d.get("tonemap", "auto") == "on" or (d.get("tonemap", "auto") == "auto" and adlib.is_hdr(src)):
        vf.append(adlib.TONEMAP_HDR)
    # the source is decoded with its rotation applied (1080x1920 for the iPhone take)
    vf += [f"scale=iw*{scale}:ih*{scale}:flags=lanczos", f"crop=1080:1920:{cx}:{cy}", adlib.GRADES[d.get("grade", "lotus-dark")],
           "unsharp=5:5:0.4", f"fps={ed.fps}"]
    lead_frames = int(round(ed.lead * ed.fps))
    parts = []
    for i, k in enumerate(ed.takes):
        lf = lead_frames if i == 0 else 0
        out = work / f"v_{k.id}.mp4"
        zf = []
        if abs(k.zoom - 1.0) > 1e-3:
            # punch-in centred on the face so the face stays put while the frame changes size
            w, h = int(round(1080 * k.zoom / 2) * 2), int(round(1920 * k.zoom / 2) * 2)
            zf = [f"scale={w}:{h}:flags=lanczos", f"crop=1080:1920:{int(fx * k.zoom - fx)}:{int(fy * k.zoom - fy)}"]
        adlib.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{k.start - lf / ed.fps:.4f}", "-i", src, "-frames:v", str(k.frames + lf),
                   "-vf", ",".join(vf + zf + ["setsar=1"]), "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", str(out)])
        parts.append(out)
    inputs, filt = [], []
    n_intro = ed.intro_frames - lead_frames
    inputs += ["-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r={ed.fps}:d={n_intro / ed.fps + 1}"]
    for p in parts:
        inputs += ["-i", str(p)]
    inputs += ["-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r={ed.fps}:d={ed.end_frames / ed.fps + 1}"]
    n = len(parts)
    filt.append(f"[0]format=yuv420p,setsar=1,trim=end_frame={n_intro}[s0]")
    for i in range(n):
        filt.append(f"[{i + 1}]setsar=1[s{i + 1}]")
    filt.append(f"[{n + 1}]format=yuv420p,setsar=1,trim=end_frame={ed.end_frames}[s{n + 1}]")
    filt.append("".join(f"[s{i}]" for i in range(n + 2)) + f"concat=n={n + 2}:v=1:a=0,fps={ed.fps}[v]")
    adlib.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "[v]",
               "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", str(work / "base.mp4")])
    frames = int(adlib.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(work / "base.mp4")]).stdout.strip())
    if frames != ed.total_frames:
        raise RuntimeError(f"base.mp4 has {frames} frames, expected {ed.total_frames}")
    adlib.log(f"base.mp4: {frames} frames")


# ------------------------------------------------------------------ audio

def stage_audio(ed: adlib.Edit, work: Path):
    d = ed.data
    src = str(ed.rel(d["source"]))
    load_timing(ed, work)
    mix = d.get("mix", {})
    # voice: every take matched to -20 LUFS first (the IRISAC CTA take was 15 dB louder than others)
    chains, ins = [], []
    for i, k in enumerate(ed.takes):
        w = adlib.extract_wav(src, work / f"a_{k.id}.wav", k.start, k.end - k.start, sr=48000)
        g = -20.0 - loudness(w)
        ins += ["-i", str(w)]
        dur = k.frames / ed.fps
        chains.append(f"[{i}]volume={g:.2f}dB,afade=t=in:d=0.01,afade=t=out:st={dur - 0.02:.4f}:d=0.02[t{i}]")
    n = len(ed.takes)
    chains.append(f"anullsrc=r=48000:cl=mono,atrim=0:{ed.intro:.4f}[si];anullsrc=r=48000:cl=mono,atrim=0:{ed.end_frames / ed.fps:.4f}[se]")
    chain = ("highpass=f=85,afftdn=nr=12:nf=-40:tn=1,equalizer=f=220:t=q:w=1.0:g=-2,equalizer=f=3200:t=q:w=1.2:g=2.5,"
             "equalizer=f=9000:t=h:g=1.5,agate=threshold=0.012:ratio=2:attack=5:release=180:range=0.35,"
             "acompressor=threshold=-20dB:ratio=3:attack=6:release=90:makeup=2,alimiter=limit=0.9:level=false")
    chains.append("[si]" + "".join(f"[t{i}]" for i in range(n)) + f"[se]concat=n={n + 2}:v=0:a=1,{chain},atrim=0:{ed.total:.4f}[v]")
    adlib.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(chains), "-map", "[v]", "-ar", "48000", "-c:a", "pcm_s16le", str(work / "voice.wav")])

    # music is optional: without a licensed track (e.g. the user adds music later in the publishing
    # app) render a silent music.wav so the mix keeps the same three-input graph and loudness target.
    m = d.get("music")
    if not m:
        adlib.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                   "-t", f"{ed.total:.4f}", "-c:a", "pcm_s16le", str(work / "music.wav")])
        adlib.log("music: none in edit.json, silent music.wav (voice + sfx only)")
    else:
        stage_music(ed, m, work)

    # sfx
    evs = []
    for ev in d.get("sfx", []):
        at = adlib.resolve(ed, ev["at"]); until = adlib.resolve(ed, ev["until"]) if "until" in ev else None
        for t, x in sfxlib.expand(ev, at, until):
            evs.append((t, x, float(ev.get("pan", 0))))
    sfxlib.render(evs, ed.total, str(work / "sfx.wav"))

    # mix: music ducked by the voice (~15-18 dB under speech), two-pass loudnorm
    lufs, tp = float(mix.get("lufs", -14)), float(mix.get("truePeak", -1.5))
    fc = (f"[0]pan=stereo|c0=c0|c1=c0,asplit=2[v1][vsc];[1]volume={mix.get('musicDb', -5)}dB[mus];"
          f"[mus][vsc]sidechaincompress=threshold={mix.get('duckThreshold', 0.022)}:ratio={mix.get('duckRatio', 4.5)}:attack=25:release=400:knee=6[duck];"
          f"[2]volume={mix.get('sfxDb', -3)}dB[fx];[v1][duck][fx]amix=inputs=3:normalize=0")
    ins = ["-i", str(work / "voice.wav"), "-i", str(work / "music.wav"), "-i", str(work / "sfx.wav")]
    r = subprocess.run(["ffmpeg", "-hide_banner", *ins, "-filter_complex", f"{fc},loudnorm=I={lufs}:TP={tp}:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    j = json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    adlib.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex",
               f"{fc},loudnorm=I={lufs}:TP={tp}:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}"
               f":measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,aresample=48000",
               "-c:a", "pcm_s16le", str(work / "mix.wav")])
    adlib.log(f"mix.wav: {loudness(work / 'mix.wav'):.1f} LUFS (target {lufs})")


def stage_music(ed: adlib.Edit, m: dict, work: Path):
    # music: start so the track's drop lands on an anchor word; splice the track ending (bar-aligned
    # when bpm is given) so the video ends on a real musical ending instead of a fade.
    mfile = str(ed.rel(m["file"]))
    drop_on = adlib.resolve(ed, m["dropOn"])
    start = float(m["dropAt"]) - drop_on
    if start < 0:
        raise ValueError("music.dropAt is earlier than the anchor: pick a later drop or an earlier anchor")
    end_cfg = m.get("ending")
    filt = [f"[0]atrim={start:.3f}:{start + ed.total + 1:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.06"]
    if end_cfg:
        xf = adlib.resolve(ed, end_cfg["at"])
        es = float(end_cfg["start"])
        if m.get("bpm"):
            bar = 4 * 60 / float(m["bpm"]); pos = start + xf
            es = pos + round((es - pos) / bar) * bar
        filt[0] += f",afade=t=out:st={xf:.3f}:d=0.55[m1]"
        filt.append(f"[0]atrim={es:.3f}:{es + ed.total:.3f},asetpts=PTS-STARTPTS,volume={end_cfg.get('gainDb', 0)}dB,afade=t=in:d=0.4,"
                    f"afade=t=out:st={end_cfg.get('fadeOutAfter', 3.4)}:d={end_cfg.get('fadeDur', 0.6)},adelay={int(xf * 1000)}|{int(xf * 1000)}[m2]")
        filt.append(f"[m1][m2]amix=inputs=2:normalize=0,atrim=0:{ed.total:.4f},aresample=48000[m]")
        adlib.log(f"music: start {start:.2f}s, ending splice at {xf:.2f}s from track {es:.2f}s")
    else:
        filt[0] += f",afade=t=out:st={ed.total - 1.0:.3f}:d=1.0,atrim=0:{ed.total:.4f},aresample=48000[m]"
    adlib.run(["ffmpeg", "-v", "error", "-y", "-i", mfile, "-filter_complex", ";".join(filt), "-map", "[m]", "-c:a", "pcm_s16le", str(work / "music.wav")])


# ------------------------------------------------------------------ frames / compose

def stage_frames(ed: adlib.Edit, work: Path, workers: int):
    renderer = adlib.SKILL_DIR / "renderer"
    if not (renderer / "node_modules" / "puppeteer-core").exists():
        raise RuntimeError(f"run once: npm install --prefix \"{renderer}\"")
    ov = work / "ov"
    if ov.exists():
        shutil.rmtree(ov)
    subprocess.run(["node", str(renderer / "frames.js"), str(work / "overlay" / "overlay.html"), str(ov), "--fps", str(ed.fps),
                    "--frames", str(ed.total_frames), "--workers", str(workers)], check=True)
    n = len(list(ov.glob("o_*.png")))
    if n != ed.total_frames:
        raise RuntimeError(f"rendered {n} frames, expected {ed.total_frames}")


def stage_compose(ed: adlib.Edit, work: Path, overwrite: bool):
    d = ed.data
    out = repo_path(d["output"])
    if out.exists() and not overwrite:
        raise FileExistsError(f"{out} exists; deliveries are numbered, pick a new name or pass --overwrite")
    out.parent.mkdir(parents=True, exist_ok=True)
    t = load_timing(ed, work)
    gl = "+".join(f"between(t,{a},{b})" for a, b in t["glitch"]) or "0"
    tmp = work / "final_untagged.mp4"
    adlib.run(["ffmpeg", "-v", "error", "-y", "-i", str(work / "base.mp4"), "-framerate", str(ed.fps), "-start_number", "0",
               "-i", str(work / "ov" / "o_%04d.png"), "-i", str(work / "mix.wav"), "-filter_complex",
               f"[0]rgbashift=rh=-14:bh=14:rv=4:enable='{gl}',noise=alls=18:allf=t:enable='{gl}'[b];[b][1]overlay=format=auto:eof_action=pass,format=yuv420p[v]",
               "-map", "[v]", "-map", "2:a", "-r", str(ed.fps), "-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", "17",
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest", str(tmp)])
    # tag BT.709 in the bitstream (the x264 options alone left primaries "unknown")
    adlib.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-c", "copy", "-bsf:v",
               "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1", "-movflags", "+faststart", str(out)])
    tmp.unlink()
    cover = d.get("cover")
    if cover:
        cpath = repo_path(cover["output"])
        if not cpath.exists() or overwrite:
            frame = int(round(adlib.resolve(ed, cover["at"]) * ed.fps))
            adlib.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-vf", f"select=eq(n\\,{frame})", "-frames:v", "1", str(cpath)])
    adlib.log(f"wrote {out}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("edit")
    ap.add_argument("--work", required=True)
    ap.add_argument("--stages", default=",".join(STAGES))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()
    ed = adlib.load_edit(args.edit)
    work = Path(args.work).resolve(); work.mkdir(parents=True, exist_ok=True)
    adlib.log(f"{ed.data.get('title')}: {len(ed.takes)} takes, {ed.total_frames} frames ({ed.total:.2f} s)")
    for st in [s.strip() for s in args.stages.split(",") if s.strip()]:
        if st not in STAGES:
            raise SystemExit(f"unknown stage {st}")
        adlib.log(f"--- {st}")
        if st == "words":
            stage_words(ed, work)
        elif st == "overlay":
            stage_overlay(ed, work)
        elif st == "base":
            stage_base(ed, work)
        elif st == "audio":
            stage_audio(ed, work)
        elif st == "frames":
            stage_frames(ed, work, args.workers)
        elif st == "compose":
            stage_compose(ed, work, args.overwrite)


if __name__ == "__main__":
    main()
