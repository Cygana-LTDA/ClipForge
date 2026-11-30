"""Viewer-side review of a built vertical ad. Writes PNG sheets into WORK/review and prints checks.

- sheet.png: 2 fps contact sheet with the Reels-covered zones tinted red (top 220 px, bottom
  420 px, right-hand action column), to check legibility and overlap;
- cuts.png: the 16 frames around every take boundary (head turns toward the director, jump cuts);
- compare.png: reference frames next to ours at --compare times (optional);
- loudness/true peak, frame count, BT.709 tags;
- re-transcribes voice.wav and diffs it against the approved take texts, so dictation or a wrong
  take cannot slip into the delivery unnoticed.

usage: .venv/Scripts/python.exe skills/clipforge-vertical-ad/scripts/review.py EDIT.json --work DIR
       [--video OUT.mp4] [--reference REF.mp4 --compare 2.5:7.0,8.6:5.6]
"""
import argparse
import difflib
import json
import re
import subprocess
from pathlib import Path

import adlib
from build import repo_path, load_timing

MASK = ("drawbox=x=0:y=0:w=1080:h=220:color=red@0.28:t=fill,drawbox=x=0:y=1500:w=1080:h=420:color=red@0.28:t=fill,"
        "drawbox=x=940:y=1000:w=140:h=500:color=red@0.28:t=fill")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("edit")
    ap.add_argument("--work", required=True)
    ap.add_argument("--video")
    ap.add_argument("--reference")
    ap.add_argument("--compare", default="", help="pairs REF_T:OUR_T separated by commas")
    args = ap.parse_args()
    ed = adlib.load_edit(args.edit)
    work = Path(args.work).resolve()
    rv = work / "review"; rv.mkdir(exist_ok=True)
    video = Path(args.video) if args.video else repo_path(ed.data["output"])
    load_timing(ed, work)
    problems = []

    info = adlib.ffprobe_json(str(video))
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    frames = int(adlib.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(video)]).stdout.strip())
    adlib.log(f"video {v['width']}x{v['height']} {v.get('r_frame_rate')} frames={frames} (expected {ed.total_frames}) primaries={v.get('color_primaries')}")
    if (v["width"], v["height"]) != (1080, 1920):
        problems.append("output is not 1080x1920")
    if frames != ed.total_frames:
        problems.append("frame count differs from edit.json")
    if v.get("color_primaries") != "bt709":
        problems.append("missing BT.709 tag")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    lufs = float(re.findall(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", r.stderr)[-1]); peak = float(re.findall(r"Peak:\s+(-?\d+(?:\.\d+)?) dBFS", r.stderr)[-1])
    adlib.log(f"loudness {lufs} LUFS, true peak {peak} dBFS (target {ed.data.get('mix', {}).get('lufs', -14)} / <= -1)")
    if abs(lufs - ed.data.get("mix", {}).get("lufs", -14)) > 1.0 or peak > -0.8:
        problems.append("loudness/peak outside target")

    n = int(ed.total * 2)
    rows = (n + 7) // 8
    adlib.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", f"fps=2,{MASK},scale=240:-1,tile=8x{rows}", "-frames:v", "1", str(rv / "sheet.png")])
    sel = "+".join(f"between(n\\,{int(round(k.out_end * ed.fps)) - 8}\\,{int(round(k.out_end * ed.fps)) + 7})" for k in ed.takes)
    adlib.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", f"select='{sel}',scale=150:-1,tile=16x{len(ed.takes)}", "-fps_mode", "vfr", "-frames:v", "1", str(rv / "cuts.png")])
    if args.reference and args.compare:
        ins, filt, lay = [], [], []
        pairs = [p.split(":") for p in args.compare.split(",")]
        for i, (rt, ot) in enumerate(pairs):
            ins += ["-ss", rt, "-i", args.reference, "-ss", ot, "-i", str(video)]
            filt += [f"[{2 * i}]scale=300:-1[r{i}]", f"[{2 * i + 1}]scale=300:-1[o{i}]"]
            lay += [f"[r{i}]", f"[o{i}]"]
        xs = "|".join(f"{300 * j}_0" for j in range(len(lay)))
        adlib.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(filt) + ";" + "".join(lay) + f"xstack=inputs={len(lay)}:layout={xs}",
                   "-frames:v", "1", str(rv / "compare.png")])

    # voice check: what is actually spoken must be the approved presenter text, nothing else
    a, sr = adlib.read_wav(adlib.extract_wav(str(work / "voice.wav"), rv / "voice16k.wav"))
    heard = " ".join(w["text"] for w in adlib.transcribe(a, ed.data.get("hotwords", ""), ed.data.get("language", "pt")))
    expected = " ".join(k.text.replace("|", " ").replace("*", "") for k in ed.takes)
    ratio = difflib.SequenceMatcher(a=adlib.norm(heard), b=adlib.norm(expected)).ratio()
    adlib.log(f"voice heard   : {heard}\nvoice expected: {expected}\nsimilarity {ratio:.2f}")
    if ratio < 0.8:
        problems.append("voice track differs from the approved take texts (dictation or wrong take?)")
    report = {"video": str(video), "frames": frames, "lufs": lufs, "truePeak": peak, "voiceSimilarity": round(ratio, 3), "problems": problems,
              "sheets": [str(rv / f) for f in ("sheet.png", "cuts.png", "compare.png") if (rv / f).exists()]}
    (rv / "review.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    adlib.log("\n" + ("OK: no automatic problems. Now LOOK at the sheets (gaze, overlap, safe zones) before delivering." if not problems else
                      "PROBLEMS:\n- " + "\n- ".join(problems)))
    adlib.log("sheets: " + ", ".join(report["sheets"]))


if __name__ == "__main__":
    main()
