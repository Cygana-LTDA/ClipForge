"""The F2 pilot end to end, outside Git: a workspace made from the versioned pilot
(scene3d/pilots/pixel-escritorio) plus a recording, then the preview ladder N1 -> N3 -> N4 with
boards, the N6 draft and the ad assembled over it (docs/index.html#cenario-3d-piloto).

    python -m scene3d.person.pilot --out PASTA [--audio VOZ.wav --transcript transcript.json]
                                   [--levels N1,N3,N4] [--no-n6] [--no-ad] [--prepare-only]
    python -m scene3d.person.pilot --out PASTA --recording VIDEO [--matte PASTA] [--start S --end E]
                                   [--edit EDIT.json] [--document SCENE.json] [--take R1]
                                   [--words WORDS.json|synthetic] [--levels ...] [--no-n6] [--prepare-only]

- Without --recording the picture of the person is the synthetic one (scene3d/person/synthetic.py).
- With --recording she is the one filmed (scene3d/person/recording.py): the edit (the pilot's copy in
  PASTA, or the user's with --edit, kept as a revision) points at that file and shows the room, and the
  ladder runs with her cut-out. The ad is not built; the command to build it is printed.
- Without --audio the voice is synthetic too and the words are evenly spaced (the E2E test).
- With --audio and --transcript (the narration draft of the pilot and its Whisper transcript from
  the production pipeline, `transcript.json` of `composer.py narrate`), the take carries that
  voice: the take lasts until the last heard word plus TAIL_S, the word times of the scene
  (events anchored to words, words.json, N2/N6) and of the ad come from that transcript (the time
  authority; never from the script text), and the ad's own words cache is filled with it, so the
  ad does not transcribe again with another model.

--prepare-only writes the workspace and stops (the Skill clipforge-scene3d then writes its own scene
document with scene3d.author and climbs the ladder itself). It writes no copy of the pilot's scene.json:
the Skill's document lives in <PASTA>/cena/scene.json, and a second scene.json next to the edit, never
rendered, only invited editing the wrong one (F5 pending item).

Everything is written under PASTA (the workspace edit.json, scene.json, words.json, the recording,
the renders and the ad), except the user's edit.json with --edit; the versioned pilot keeps its
fictitious edit. The audio and the recording are only read.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from scene3d.validate import registry as R
from scene3d.validate.issues import loads_strict, read_text

from . import adlink, synthetic

ROOT = Path(__file__).resolve().parents[2]
PILOT = ROOT / "scene3d" / "pilots" / "pixel-escritorio"
TAKE = "R1"
TAIL_S = 0.45            # after the last heard word: the breath out, then the cut


def _transcript_words(path: Path) -> list[tuple[str, float, float]]:
    data = loads_strict(read_text(Path(path)))
    words = data["words"] if isinstance(data, dict) else data
    return [(w["text"], float(w["startSeconds"]), float(w["endSeconds"])) for w in words]


def prepare(out: Path, *, audio: Path | None = None, transcript: Path | None = None, pilot: Path = PILOT,
            with_scene: bool = True, log=print) -> dict:
    """Writes the workspace; returns {"scene", "edit", "words", "recording", "takeSeconds", "vaCache"}.

    `with_scene` False (--prepare-only, the Skill's E2E) leaves out the workspace copy of the pilot's
    scene document ("scene" is None): only ladder() renders that copy."""
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    va_cache = out / "va-cache"
    os.environ["CLIPFORGE_VA_CACHE_DIR"] = str(va_cache)     # the ad's caches of this workspace only
    scene = loads_strict(read_text(pilot / "scene.json"))
    edit = loads_strict(read_text(pilot / "edit.json"))
    take = next(t for t in edit["takes"] if t["id"] == TAKE)
    room = next(r for r in scene["rooms"] if r.get("take") == TAKE)
    person = room["cast"][0]
    heard = _transcript_words(transcript) if transcript else None
    seconds = round(heard[-1][2] + TAIL_S, 3) if heard else round(take["end"] - take["start"], 3)
    seconds = round(round(seconds * R.FRAME["fps"]) / R.FRAME["fps"], 4)
    rec = synthetic.make_recording(out / "gravacao", scene["camera"], person["mark"],
                                   float(person.get("height", R.TYPICAL_PERSON_HEIGHT_M)), seconds, take["text"],
                                   audio=audio, words=heard)
    # the workspace edit: the versioned pilot's, pointing at the recording, timed by it
    edit["title"] = edit["title"] + (" [voz: rascunho de narração]" if audio else " [voz sintética]")
    edit["sources"]["CAM"]["file"] = "gravacao/raw.mp4"
    edit["sources"]["SALA"]["file"] = "render/sala-N6.mp4"
    take["start"], take["end"] = rec["takeStart"], rec["takeEnd"]
    take["layers"][0]["matte"] = "gravacao/matte"
    edit["output"] = str((out / "anuncio" / "piloto.mp4").resolve())
    adlink.start_edit(edit, out / "edit.json")
    (out / "edit.json").write_text(json.dumps(edit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    shutil.copyfile(pilot / "timeline.js", out / "timeline.js")
    scene["timing"]["edit"] = "edit.json"
    scene["title"] = scene["title"] + " [espaço de trabalho]"
    if with_scene:
        (out / "scene.json").write_text(json.dumps(scene, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # words: Whisper words relative to the take audio, aligned to the take text's tokens like the
    # ad does (speech.align_text), so words.json has one entry per token of the text
    media_cache = adlink.media_cache()
    speech = adlink.speech()
    take_speech = adlink.take_speech()
    ww = [{"text": w["text"], "start": float(w["start"]), "end": float(w["end"]), "p": float(w.get("probability", 0.95))}
          for w in json.loads((out / "gravacao" / "whisper.json").read_text(encoding="utf-8"))]
    ed = adlink.adlib().load_edit(str(out / "edit.json"))
    k = next(t for t in ed.takes if t.id == TAKE)
    shared, meta = take_speech.shared_words(k, ed.data.get("hotwords", ""), ed.data.get("language", "pt"))
    # without a transcript the times were spaced from the text: the mark keeps them out of an approval and
    # of the ad's delivery, in the shared cache (the build reads it) and in words.json
    mark = {} if heard else {"synthetic": True}
    media_cache.write_entry_json(shared, {**meta, **mark, "words": ww})
    al = speech.align_text(ww, speech.parse_marked_text(k.text))
    words = {**mark, TAKE: [[w["text"], round(k.out + w["start"], 4), round(k.out + w["end"], 4)] for w in al]}
    (out / "words.json").write_text(json.dumps(words, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    info = {"scene": str(out / "scene.json") if with_scene else None, "edit": str(out / "edit.json"),
            "words": str(out / "words.json"),
            "recording": rec["raw"], "takeSeconds": seconds, "vaCache": str(va_cache),
            "voice": "narração (rascunho)" if audio else "sintética", "heard": " ".join(w[0] for w in heard) if heard else None}
    (out / "pilot.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    log(f"piloto: take {TAKE} com {seconds:.2f} s, voz {info['voice']}")
    return info


def ladder(info: dict, out: Path, levels=("N1", "N3", "N4"), n6: bool = True, ad: bool = True, log=print) -> dict:
    """Boards for each level (each one a round: the next has before/after of the previous), then the
    N6 draft with its guides video, and the ad built over the N6 room."""
    from scene3d.boards.run import make_boards
    out = Path(out).resolve()
    times: dict = {}
    reports: dict = {}
    before = None
    for lv in list(levels) + (["N6"] if n6 else []):
        t0 = time.monotonic()
        rep = make_boards(Path(info["scene"]), lv, out / "pranchas", words=Path(info["words"]) if info["words"] else None,
                          edit=Path(info["edit"]), before=before, video=(lv == "N6"), log=log)
        times[lv] = round(time.monotonic() - t0, 1)
        reports[lv] = rep
        before = out / "pranchas" / f"boards-{lv}.json"
        log(f"{lv}: {times[lv]} s")
    if n6 and ad:
        mp4 = Path(reports["N6"]["mp4"])
        dest = out / "render" / "sala-N6.mp4"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(mp4, dest)
        t0 = time.monotonic()
        env = {**os.environ, "CLIPFORGE_VA_CACHE_DIR": info["vaCache"]}
        run = subprocess.run([sys.executable, str(adlink.SCRIPTS / "montagem" / "build.py"), info["edit"], "--work",
                              str(out / "anuncio" / "work"), "--no-whisper", "--overwrite",
                              *([] if info["heard"] else ["--allow-synthetic-words"])], env=env, cwd=str(ROOT),
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
        times["anuncio"] = round(time.monotonic() - t0, 1)
        (out / "anuncio").mkdir(parents=True, exist_ok=True)
        (out / "anuncio" / "build.log").write_text(run.stdout + "\n" + run.stderr, encoding="utf-8")
        if run.returncode != 0:
            raise RuntimeError(f"build do anúncio falhou (veja {out / 'anuncio' / 'build.log'}): {run.stderr[-600:]}")
        log(f"anúncio: {times['anuncio']} s -> {out / 'anuncio' / 'piloto.mp4'}")
    result = {"times": times, "boards": {lv: {"boards": r["boards"], "piece": r["piece"], "video": r.get("video")}
                                         for lv, r in reports.items()}}
    (out / "ladder.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return result


def _with_recording(a) -> int:
    from scene3d.validate.edit import EditError
    from scene3d.validate.issues import StrictJsonError, ValidationFailed

    from . import recording
    if a.audio or a.transcript:
        print("erro: a gravação já tem a voz dela: --audio e --transcript são do boneco sintético", file=sys.stderr)
        return 2
    levels = [x for x in a.levels.split(",") if x]
    try:
        info = recording.prepare(a.out, a.recording, pilot=PILOT, take=a.take, matte=a.matte, start=a.start, end=a.end,
                                 edit=a.edit, document=a.document, words=a.words)
    except (EditError, StrictJsonError, ValidationFailed, ValueError, OSError, RuntimeError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    if a.prepare_only:
        print(json.dumps(info, ensure_ascii=False, indent=1))
    else:
        print(json.dumps(ladder(info, a.out, levels, n6=not a.no_n6, ad=False), ensure_ascii=False, indent=1))
    recording.next_steps(info, a.take)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scene3d.person.pilot", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True, metavar="PASTA", help="espaço de trabalho, fora do Git")
    ap.add_argument("--audio", type=Path, metavar="VOZ.wav", help="voz do boneco sintético (com --transcript)")
    ap.add_argument("--transcript", type=Path, metavar="TRANSCRIPT.json", help="transcrição do --audio")
    ap.add_argument("--recording", type=Path, metavar="VIDEO", help="gravação real, no lugar do boneco sintético")
    ap.add_argument("--matte", type=Path, metavar="PASTA",
                    help="recorte já pronto dessa gravação (matte.py --out); sem ele, vale o cache do anúncio")
    ap.add_argument("--start", type=float, metavar="S", help="início do trecho na gravação")
    ap.add_argument("--end", type=float, metavar="S", help="fim do trecho na gravação")
    ap.add_argument("--edit", type=Path, metavar="EDIT.json", help="usa e altera este edit (o anterior vai para revisoes/)")
    ap.add_argument("--document", type=Path, metavar="SCENE.json", help="usa esta cena, sem alterá-la, no lugar da do piloto")
    ap.add_argument("--take", default=TAKE, metavar="TAKE", help=f"take da pessoa (padrão {TAKE})")
    ap.add_argument("--words", metavar="WORDS.json|synthetic",
                    help="tempos das palavras: o arquivo do build do anúncio, ou synthetic (espaçadas pelo texto)")
    ap.add_argument("--levels", default="N1,N3,N4", metavar="N1,N3", help="níveis das pranchas (padrão N1,N3,N4)")
    ap.add_argument("--no-n6", action="store_true", help="para antes do rascunho N6")
    ap.add_argument("--no-ad", action="store_true", help="não monta o anúncio por cima da sala")
    ap.add_argument("--prepare-only", action="store_true", help="só grava o espaço de trabalho")
    a = ap.parse_args(argv)
    if a.recording:
        return _with_recording(a)
    extra = [f"--{n}" for n in ("matte", "start", "end", "edit", "document", "words") if getattr(a, n) is not None]
    if extra:
        print(f"erro: {', '.join(extra)} só com --recording", file=sys.stderr)
        return 2
    if bool(a.audio) != bool(a.transcript):
        print("erro: --audio e --transcript andam juntos (a transcrição é a autoridade de tempo da voz)", file=sys.stderr)
        return 2
    info = prepare(a.out, audio=a.audio, transcript=a.transcript, with_scene=not a.prepare_only)
    if a.prepare_only:
        print(json.dumps(info, ensure_ascii=False, indent=1))
        return 0
    res = ladder(info, a.out, [x for x in a.levels.split(",") if x], n6=not a.no_n6, ad=not a.no_ad)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
