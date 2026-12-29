"""Music catalog and "swap the track without re-rendering the video" (item 5).

  scan   measure every track in Clips/_trilhas (duration, BPM, drop) and create/update
         catalogo.json (clipforge.track-catalog v1; additive fields origin, platforms, approved,
         outroAt). Tracks made by code (audio/comandos/climas.py: "Origem: gerada por código" in the note) keep the
         exact BPM / drop / outro the generator wrote in the note; the measurement is only logged.
         Every entry gets measureCheck (additive): the verdict of assess() on the measurement
         (concorda / dobra / metade / não aplicável / não verificado / ambíguo / DIVERGE per
         tempo and drop, plus lowConfidence when only listening can decide).
  apply  rebuild music.wav + mix.wav for another licensed track and remux the already rendered
         video with -c:v copy (no frame is re-encoded). The drop lands on --drop-on, else the
         edit's music.dropOn, else the track's anchor (dropOn), else the last take.

usage:
  .venv/Scripts/python.exe verticalad/scripts/trilha/music.py scan [--dir Clips/_trilhas]
  .venv/Scripts/python.exe verticalad/scripts/trilha/music.py apply EDIT.json --work DIR
       --track <id|file> [--drop-on ANCHOR] [--drop-at SEC] --output OUT.mp4 [--json] [--dir Clips/_trilhas]

Safety rules (see docs/index.html and the ARQUITETURA notes of item 5):
- scan never deletes, moves or rewrites audio files or licence notes; it only writes catalogo.json
  (atomic tmp + replace) and keeps entries whose file disappeared.
- apply never overwrites OUT (exit 2) and refuses a track without a licence note: the catalog is
  the record of what the user licensed, so a track without a note is never mixed in.
- apply writes OUT through a hidden partial file that is removed on failure, Ctrl+C, SIGTERM or
  SIGBREAK. A hard kill (TerminateProcess) cannot run cleanup; the next apply for the same OUT
  removes that stale partial (it is always our own ".<name>.partial.mp4").
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_files  # noqa: E402
import adlib  # noqa: E402
import audio  # noqa: E402
from media import media_tools  # noqa: E402
from media.safe_write import write_json  # noqa: E402

STEMS_SCHEMA = "clipforge.vertical-ad-stems"


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def progress(n: int) -> None:
    print(f"PROGRESS {int(n)}", flush=True)


def cmd_scan(args) -> int:
    folder = Path(args.dir).resolve() if args.dir else ad_files.TRACKS
    if not folder.is_dir():
        raise SystemExit(f"folder not found: {folder}")
    audio.scan_tracks(folder, progress)
    return 0


# ---------------------------------------------------------------- apply

def resolve_track(spec: str, folder: Path, drop_at: float | None) -> dict:
    """-> {id, path, licenseNote, bpm, dropAt}; refuses tracks without a licence note."""
    p = Path(spec)
    looks_like_file = p.suffix.lower() in audio.AUDIO_EXT or os.sep in spec or "/" in spec
    if looks_like_file:
        p = p.resolve()
        if not p.is_file():
            raise SystemExit(f"track file not found: {p}")
        folder = p.parent
        tid = p.stem
    else:
        tid = spec
    cpath = folder / audio.CATALOG_NAME
    entry = None
    if cpath.exists():
        entry = next((t for t in audio.load_catalog(cpath)["tracks"] if t["id"] == tid), None)
    if entry is None and not looks_like_file:
        raise SystemExit(f"track '{tid}' is not in {cpath}; run music.py scan first")
    path = folder / entry["file"] if entry else p
    if not path.is_file():
        raise SystemExit(f"track file not found: {path}")
    note = None
    if entry and entry.get("licenseNote"):
        note = folder / entry["licenseNote"]
        if not note.is_file():
            raise SystemExit(f"track '{tid}': licence note {note.name} listed in the catalog is missing")
    elif entry is None:
        note = audio.find_note(path)
    if note is None:
        raise SystemExit(f"track '{tid}' has no licence note (licenseNote null): it cannot be applied. "
                         "Only music the user licensed goes into a delivery.")
    bpm = entry.get("bpm") if entry else None
    da = drop_at if drop_at is not None else (entry.get("dropAt") if entry else None)
    if da is None:
        m = audio.analyze_track(path)
        bpm, da = bpm or m["bpm"], m["dropAt"]
        media_tools.log(f"{tid}: not in a catalog, measured now: {bpm} BPM, drop {da} s")
    if not isinstance(da, (int, float)) or da < 0:
        raise SystemExit(f"track '{tid}': invalid dropAt {da!r}")
    meta = audio.parse_note(note.read_text(encoding="utf-8", errors="replace"))
    origin = entry.get("origin", meta["origin"]) if entry else meta["origin"]
    approved = entry.get("approved", meta["approved"]) if entry else meta["approved"]
    if origin == "generated" and approved is not True:
        media_tools.log(f"! {tid}: faixa gerada por código ainda sem aprovação na nota; ouça e aprove antes de entregar")
    drop_on = (entry.get("dropOn") if entry else None) or meta.get("dropOn")
    return {"id": tid, "path": path, "licenseNote": note.name, "bpm": bpm, "dropAt": float(da),
            "origin": origin, "approved": approved, "dropOn": drop_on}


def drop_anchor(ed, cli: str | None, track: dict) -> tuple[str, str]:
    """(anchor, where it came from) for the drop: --drop-on > the edit's music.dropOn > the anchor
    of the track (its note / catalog dropOn, written by musicgen --edit) > the last take (CTA).
    IRISAC «O desconto das duas» (09/12): a track generated with --drop-on R5:30 fell back to the
    last take in apply and stopped with «music.dropAt is earlier than the anchor»."""
    music = ed.data.get("music") or {}
    if cli:
        return cli, "--drop-on"
    if music.get("dropOn"):
        return music["dropOn"], "music.dropOn do edit"
    if track.get("dropOn"):
        return track["dropOn"], "âncora da faixa"
    return ed.takes[-1].id, "último trecho"


def load_stems(work: Path) -> dict | None:
    sp = work / "stems" / "stems.json"
    if not sp.exists():
        return None
    s = json.loads(sp.read_text(encoding="utf-8"))
    if s.get("schema") != STEMS_SCHEMA or s.get("version") != 1:
        raise SystemExit(f"{sp}: not a {STEMS_SCHEMA} v1 document")
    for k in ("video", "voice", "sfx"):
        if not isinstance(s.get(k), str):
            raise SystemExit(f"{sp}: missing '{k}'")
    return s


def update_stems(work: Path, before: dict, *, output: Path, mdir: Path, track_id: str, mix: dict) -> bool:
    """After a remix is in place, point <work>/stems/stems.json at it, so review.py (which reviews the
    manifest's `output`) reviews the remix and not the previous delivery (Shiva Switch parte 2, 09/12;
    known gap of 1.4.0). Additive fields (still clipforge.vertical-ad-stems v1): `music` and
    `mixAudio` (work-relative music and mix of `output`; without them they are music.wav and mix.wav),
    `apply` (the apply.json) and `trackId`; `mix` becomes the settings of this mix. video, voice, sfx,
    fps, frames, total and createdAt stay. A fresh build rewrites the whole manifest (without the
    additive fields). The manifest is replaced atomically; nothing is done when it changed since the
    apply started (a build in between) and the delivery files are never touched."""
    now = load_stems(work)
    if now is None or any(now.get(k) != before.get(k) for k in ("video", "voice", "sfx", "frames", "total", "createdAt")):
        media_tools.log("! stems/stems.json mudou durante o apply; manifesto mantido (revise a remixagem com --video)")
        return False
    rel = lambda p: Path(os.path.relpath(p, work)).as_posix()
    import ad_sound
    now.update({"output": str(Path(output).resolve()), "music": rel(mdir / "music.wav"), "mixAudio": rel(mdir / "mix.wav"),
                "apply": rel(mdir / "apply.json"), "trackId": track_id,
                "mix": {k: mix[k] for k in ad_sound.MIX_DEFAULTS if k in mix}, "remixedAt": now_iso()})
    sp = work / "stems" / "stems.json"
    write_json(sp, now, indent=1, end="\n")
    return True


def mux(video: Path, sound: Path, out: Path) -> None:
    """Fallback for ad_delivery.mux_delivery (same settings) while build.py does not expose it: video
    bitstream copied untouched, AAC 256k/48 kHz, +faststart, -shortest."""
    audio.run_killable(["ffmpeg", "-v", "error", "-n", "-i", str(video), "-i", str(sound), "-map", "0:v:0", "-map", "1:a:0",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest",
         "-movflags", "+faststart", "-f", "mp4", str(out)])


def video_md5(path: Path) -> str:
    r = audio.run_killable(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-c", "copy", "-f", "md5", "-"])
    return r.stdout.strip().split("=", 1)[-1]


def cmd_apply(args) -> int:
    # imported here: scan must keep working while the files of the build are being edited
    import ad_delivery
    import ad_sound
    import ad_timing

    t0 = time.monotonic()
    out = Path(args.output).resolve()
    partial = out.with_name(f".{out.stem}.partial{out.suffix or '.mp4'}")
    if out.exists():
        print(f"error: {out} already exists; deliveries are never overwritten, pick a new name", file=sys.stderr)
        return 2
    audio.install_signal_handlers()
    progress(0)
    ed = adlib.load_edit(args.edit, hook=args.hook) if getattr(args, "hook", None) else adlib.load_edit(args.edit)
    work = Path(args.work).resolve()
    if not (work / "timing.js").exists():
        raise SystemExit(f"{work / 'timing.js'} not found: run the build first (anchors need the word timings)")
    ad_timing.load_timing(ed, work)
    folder = Path(args.dir).resolve() if args.dir else ad_files.TRACKS
    tr = resolve_track(args.track, folder, args.drop_at)

    stems = load_stems(work)
    if stems:
        video = work / stems["video"]; voice = work / stems["voice"]; sfx = work / stems["sfx"]
        if abs(float(stems.get("total", ed.total)) - ed.total) > 0.5 / ed.fps:
            raise SystemExit(f"stems.json total {stems.get('total')} != edit total {ed.total:.4f}: the edit changed after the render")
    else:
        # workspaces rendered before stems existed: the delivered MP4 is the video source (-map 0:v)
        video = ad_delivery.delivered_path(ed); voice = work / "voice.wav"; sfx = work / "sfx.wav"
    for p in (video, voice, sfx):
        if not p.is_file():
            raise SystemExit(f"missing input: {p}")
    if video.resolve() == out:
        raise SystemExit("output must differ from the source video")
    vdur = audio.probe_duration(video)
    if abs(vdur - ed.total) > 0.1:
        raise SystemExit(f"video lasts {vdur:.3f} s but the edit says {ed.total:.3f} s: refusing to remix out of sync")

    m_edit = ed.data.get("music") or {}
    drop_on_spec, drop_on_from = drop_anchor(ed, args.drop_on, tr)
    try:
        drop_on = adlib.resolve(ed, drop_on_spec)
    except (KeyError, IndexError, ValueError) as e:
        if drop_on_from != "âncora da faixa":
            raise
        raise SystemExit(f"the track's drop anchor {drop_on_spec!r} ({tr['licenseNote']}) does not resolve in this edit: "
                         f"{e}; pass --drop-on") from None
    ad_sound.warn_old_sound(work)
    media_tools.log(f"virada em {drop_on_spec} ({drop_on:.3f} s; âncora: {drop_on_from})")
    m = {"file": str(tr["path"]), "dropAt": tr["dropAt"], "dropOn": drop_on_spec}
    if tr["bpm"]:
        m["bpm"] = tr["bpm"]
    # an ending splice is in seconds of ONE track: reuse it only when the edit's music is this track
    if m_edit.get("ending") and m_edit.get("file") and ed.rel(m_edit["file"]).resolve() == tr["path"].resolve():
        m["ending"] = m_edit["ending"]
    mdir = work / "music" / tr["id"]
    mdir.mkdir(parents=True, exist_ok=True)
    progress(10)
    try:
        if partial.exists():
            partial.unlink()           # stale partial from a hard-killed earlier run (always ours)
        ad_sound.stage_music(ed, m, mdir)
        progress(35)
        mix = ad_sound.mix_settings(ed.data)
        # same graph and two-pass loudnorm as a fresh build (audio.mix_tracks is the only copy);
        # `run` keeps FFmpeg killable on cancel
        audio.mix_tracks(voice, mdir / "music.wav", sfx, mix, mdir / "mix.wav", run=audio.run_killable, on_measured=lambda: progress(60))
        progress(80)
        # one mux for builds and remixes: a delivery with a new track is muxed exactly like the original
        getattr(ad_delivery, "mux_delivery", mux)(video, mdir / "mix.wav", partial)
        progress(90)
        _, lufs, tp = audio.ebur128(partial)
        same = video_md5(partial) == video_md5(video)
        if not same:
            raise RuntimeError("remux changed the video packets; refusing the output")
        # os.rename refuses an existing target on Windows; the link+unlink path does the same on POSIX
        if os.name == "nt":
            os.rename(partial, out)
        else:
            os.link(partial, out); partial.unlink()
    except BaseException:
        if partial.exists():
            partial.unlink()
        raise
    # the remix is now the last delivery of this folder: review.py follows stems.json `output`
    stems_updated = False
    if stems:
        try:
            stems_updated = update_stems(work, stems, output=out, mdir=mdir, track_id=tr["id"], mix=mix)
        except (OSError, ValueError, SystemExit) as e:      # the delivery is done; only the receipt failed
            media_tools.log(f"! stems/stems.json não atualizado ({e}); revise a remixagem com --video")
    elapsed = time.monotonic() - t0
    res = {"output": str(out), "lufs": lufs, "truePeak": tp, "trackId": tr["id"], "dropOn": round(drop_on, 3), "dropAt": tr["dropAt"]}
    manifest = {**res, "dropOnAnchor": drop_on_spec, "dropOnFrom": drop_on_from, "trackStart": round(tr["dropAt"] - drop_on, 3), "bpm": tr["bpm"],
                "licenseNote": tr["licenseNote"], "origin": tr["origin"], "approved": tr["approved"], "edit": str(ed.path), "video": str(video), "videoSource": "stems" if stems else "delivered",
                "stemsUpdated": stems_updated, "mix": mix, "videoPacketsIdentical": same, "seconds": round(elapsed, 2), "createdAt": now_iso()}
    write_json(mdir / "apply.json", manifest, indent=2, end="\n")
    media_tools.log(f"wrote {out} ({lufs} LUFS, TP {tp} dBFS, {elapsed:.1f} s, video packets identical)")
    progress(100)
    if args.json:
        print(json.dumps(res, ensure_ascii=False), flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("--dir", help="track folder (default Clips/_trilhas)")
    a = sub.add_parser("apply")
    a.add_argument("edit", help="edit.json of the video")
    a.add_argument("--work", required=True, help="work folder of the build (timing and voice track)")
    a.add_argument("--track", required=True, help="catalog id or audio file (needs '<id> - licença.txt' beside it)")
    a.add_argument("--drop-on", help="anchor where the drop lands (default: music.dropOn of the edit, else the "
                                     "track's anchor from its note, else the last take)")
    a.add_argument("--drop-at", type=float, help="second of the drop in the track (default: catalog)")
    a.add_argument("--output", required=True, help="new video with the track")
    a.add_argument("--json", action="store_true",
                   help="print the result as one JSON line at the end (read by the app)")
    a.add_argument("--dir", help="catalog folder for track ids (default Clips/_trilhas)")
    a.add_argument("--hook", help="hook version (edit.json hooks[]): its timing; pass --work WORK/hooks/<id>")
    args = ap.parse_args()
    # the app reads stdout as UTF-8 (PROGRESS lines, the --json line, Portuguese file names)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        return cmd_scan(args) if args.cmd == "scan" else cmd_apply(args)
    except (KeyboardInterrupt, audio.Cancelled) as e:
        print(f"cancelled ({e or 'Ctrl+C'}); partial output removed", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
