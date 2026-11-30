"""Map who speaks where in a raw take: presenter (lavalier, loud) vs off-camera voices (dictation).

Lotus recordings include the director dictating each line before the presenter repeats it. Only the
presenter may appear in the edit. This script transcribes the whole file WITHOUT VAD, measures the
level of every word and labels it with a two-cluster threshold (IRISAC pilot: presenter ~ -20 dB,
dictation ~ -32 dB). Treat the labels as evidence to confirm with takes.py and the gaze strips,
not as a final decision.

usage: .venv/Scripts/python.exe skills/clipforge-vertical-ad/scripts/speakers.py SOURCE --work DIR
       [--threshold -27] [--hotwords "IRISAC fila recado"]
"""
import argparse
import json
from pathlib import Path

import adlib


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("--work", required=True)
    ap.add_argument("--threshold", type=float, default=None, help="dB per word separating presenter from off-camera")
    ap.add_argument("--hotwords", default="")
    ap.add_argument("--language", default="pt")
    args = ap.parse_args()

    work = Path(args.work); work.mkdir(parents=True, exist_ok=True)
    wav = adlib.extract_wav(args.source, work / "source16k.wav")
    a, sr = adlib.read_wav(wav)
    adlib.log(f"transcribing {len(a) / sr:.1f} s without VAD (faster-whisper medium)...")
    words = adlib.transcribe(a, args.hotwords, args.language)
    adlib.word_levels(words, a, sr)
    thr = args.threshold if args.threshold is not None else adlib.two_cluster_threshold([w["db"] for w in words])
    for w in words:
        w["speaker"] = "presenter" if w["db"] >= thr else "offscreen"

    # phrases: consecutive words with the same label and gaps < 0.8 s
    phrases = []
    for w in words:
        if phrases and phrases[-1]["speaker"] == w["speaker"] and w["start"] - phrases[-1]["end"] < 0.8:
            p = phrases[-1]; p["end"] = w["end"]; p["text"] += " " + w["text"]; p["dbs"].append(w["db"])
        else:
            phrases.append({"speaker": w["speaker"], "start": w["start"], "end": w["end"], "text": w["text"], "dbs": [w["db"]]})
    for p in phrases:
        dbs = p.pop("dbs")
        p["db"] = round(sum(dbs) / len(dbs), 1)

    regions = adlib.speech_regions(a, sr)
    out = {"source": args.source, "threshold": round(thr, 1), "phrases": phrases, "regions": regions, "words": words}
    (work / "speakers.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    adlib.log(f"\nthreshold {thr:.1f} dB  (P = presenter, d = off-camera)\n")
    for p in phrases:
        tag = "P" if p["speaker"] == "presenter" else "d"
        adlib.log(f"{tag} {p['start']:7.2f}-{p['end']:7.2f}  {p['db']:6.1f} dB  {p['text']}")
    adlib.log("\nenergy regions (p85 dB): " + "  ".join(f"{r['start']}-{r['end']}({r['p85']})" for r in regions))
    adlib.log(f"\nwrote {work / 'speakers.json'}. Confirm candidate ranges with takes.py (words, edges, gaze).")


if __name__ == "__main__":
    main()
