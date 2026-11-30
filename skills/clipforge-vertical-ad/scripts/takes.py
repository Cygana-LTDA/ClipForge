"""Inspect candidate presenter takes before writing them into edit.json.

For each START:END range (seconds in the raw file, give ~0.5 s of slack around the speech) it:
- transcribes the isolated range without VAD (word timings are more precise than a whole-file pass);
- measures each word's level and flags words below the presenter threshold (off-camera voice);
- finds the real speech onset/offset from the energy envelope and suggests cut points with
  silence margins, warning when the margin would include another voice;
- writes a gaze strip (4 fps face crops) so you can confirm the presenter looks at the camera.

usage: .venv/Scripts/python.exe skills/clipforge-vertical-ad/scripts/takes.py SOURCE --work DIR
       59.5:64.5 82.3:86.2 [--threshold -27] [--hotwords "IRISAC"]
"""
import argparse
import json
from pathlib import Path

import adlib


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("ranges", nargs="+")
    ap.add_argument("--work", required=True)
    ap.add_argument("--threshold", type=float, default=-27.0)
    ap.add_argument("--margin", type=float, default=0.3, help="silence kept before/after the speech")
    ap.add_argument("--hotwords", default="")
    ap.add_argument("--language", default="pt")
    args = ap.parse_args()

    work = Path(args.work); (work / "gaze").mkdir(parents=True, exist_ok=True)
    full = work / "source16k.wav"
    if not full.exists():
        adlib.extract_wav(args.source, full)
    a, sr = adlib.read_wav(full)
    report = []
    for rng in args.ranges:
        t0, t1 = map(float, rng.split(":"))
        clip = a[int(t0 * sr):int(t1 * sr)]
        words = adlib.transcribe(clip, args.hotwords, args.language)
        for w in words:
            w["start"] += t0; w["end"] += t0
        adlib.word_levels(words, a, sr)
        on, off = adlib.speech_edges(clip, sr, thr=-38.0)
        item = {"range": rng, "words": words}
        if on is None:
            item["warning"] = "no speech above -38 dB"
        else:
            on += t0; off += t0
            # look for other speech just outside the presenter's phrase (dictation before/after)
            env = adlib.envelope(a, sr, 0.01)
            def loud(x0, x1):
                seg = env[max(0, int(x0 * 100)):max(0, int(x1 * 100))]
                return bool(len(seg)) and float(seg.max()) > -40
            s = on - args.margin; e = off + args.margin
            warn = []
            if loud(s, on - 0.05):
                warn.append("speech inside the lead-in margin: shrink it or check for dictation")
            if loud(off + 0.05, e):
                warn.append("speech inside the tail margin: shrink it or check for dictation")
            low = [w["text"] for w in words if w["db"] < args.threshold]
            if low:
                warn.append(f"words below {args.threshold} dB (possible off-camera voice): {' '.join(low)}")
            item.update({"onset": round(on, 2), "offset": round(off, 2), "suggestStart": round(s, 2), "suggestEnd": round(e, 2), "warnings": warn})
        strip = work / "gaze" / f"gaze_{t0:.1f}-{t1:.1f}.png"
        n = max(1, int((t1 - t0) * 4))
        adlib.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0}", "-t", f"{t1 - t0}", "-i", args.source, "-vf",
                   f"fps=4,crop=iw*0.5:ih*0.2:iw*0.25:ih*0.3,scale=128:-1,tile={n}x1", "-frames:v", "1", str(strip)])
        item["gaze"] = str(strip)
        report.append(item)
        adlib.log(f"\n== {rng}")
        adlib.log("   " + " ".join(f"{w['text']}[{w['start']:.2f} {w['db']:.0f}]" for w in words))
        if "onset" in item:
            adlib.log(f"   speech {item['onset']}-{item['offset']}  -> suggested take {item['suggestStart']}-{item['suggestEnd']}")
        for wmsg in item.get("warnings", []) + ([item["warning"]] if "warning" in item else []):
            adlib.log("   ! " + wmsg)
        adlib.log(f"   gaze strip: {strip}")
    (work / "takes.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
