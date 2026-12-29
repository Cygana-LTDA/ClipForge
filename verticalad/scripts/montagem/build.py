"""Build a vertical ad from edit.json (schema clipforge.vertical-ad-edit v1 or v2).

v1 has one raw `source` and one `frame`; v2 names a raw file per take (`sources` + takes[].source)
and may override `frame` per take. Take times are always seconds of the take's own raw file.

Stages (default: all, in order):
  words    transcribe each take without VAD, align it to the verified take text, correct the first
           and last word with the audio energy, write words.json, timing.js, captions.js and captions.json
           (captions.dropBackground: background voice (audio/analisar/voz_de_fundo.py) stays out of captions.js only)
  overlay  assemble the UI layer folder: the whole template/ folder + brand kit (brand.css, with the
           optional per-video `colors` overrides) + the video's timeline.js and optional scene.html /
           scene.css (`overlay.html` / `overlay.css` in edit.json)
  base     graded video plate: intro black, takes (HDR->SDR, grade, reframe, per-take zoom), end black;
           in v2 every source is first normalized to 1080 px wide at the output fps
  audio    voice (per-take loudness match + clean-up chain), music (drop on an anchor, ending splice),
           synthesized SFX, sidechain ducking and two-pass loudnorm
  frames   render the UI layer to PNG frames with alpha (renderer/frames.js, needs npm install once)
  compose  base + glitch windows + UI layer -> stems/video.mp4 (BT.709 tagged, no audio), then the
           delivered MP4 = remux of that video + mix.wav (AAC), stems/stems.json
           (clipforge.vertical-ad-stems v1) and the cover PNG

usage: .venv/Scripts/python.exe verticalad/scripts/montagem/build.py EDIT.json --work DIR
       [--stages words,overlay,...] [--workers 2] [--output OUT.mp4] [--cover-output CAPA.png]
       [--overwrite] [--hook main,B,C] [--range A:B] [--cache-dir DIR] [--no-whisper]
       [--blocks | --no-blocks]
A relative `output` / `cover.output` starts at the edit.json folder, like every path of the document
(until 2026-12-24 it started at the repository root: a file found there is named in a warning and
left alone). The output path in edit.json is never overwritten unless --overwrite is given (deliveries are
numbered: 002, 003, ...). --output / --cover-output replace `output` / `cover.output` of edit.json
(paths relative to the current directory); the overwrite refusal applies to them as well.

--range A:B (seconds or anchors: 0:5, R1:R2+1.0, R1:word..end) previews only that interval of the
output timeline in DIR/preview/range-<a>-<b>.mp4: words/overlay/audio run as usual, base/frames/
compose render just the interval (range_preview.py). It never writes the delivery.

Shared cache (media_cache.py): Whisper words, take audio (16 and 48 kHz) and take plates live in
one machine-local cache shared by every work folder, `~/.cache/clipforge/vertical-ad/` (override:
--cache-dir or $CLIPFORGE_VA_CACHE_DIR). Keys are the source CONTENT (full SHA-256, memoized per
file version), the take interval and the processing settings, so a sibling edit of the same raws,
a hook or a copied/renamed raw reuse them; a modified raw misses. Entries of the old per-folder
DIR/cache/ still hit and are promoted. The words stage and the plates end with a reuse summary
("palavras reaproveitadas: R1, R2 (cache compartilhado) · transcritas: R3 (início novo)"), also
written to DIR/.build-cache/reuse.json. --no-whisper runs the words stage from cached words only
and fails naming the takes that need Whisper (it can run outside the Whisper queue).

--blocks (default off; CLIPFORGE_VERTICAL_AD_BLOCKS=1 turns it on, --no-blocks off): base and compose
by cached blocks (intro, each take cut every BLOCK_SECONDS, end card) in DIR/cache/blocks/, joined by
stream copy. A change re-encodes only the blocks whose plate, UI frames or glitch changed; the others
are copied bit for bit. The delivered bytes differ from the single pass, which stays the default so
an approved edit re-rendered as before is byte-identical (cached_blocks.py).

Stage outputs are written under temp names and moved into place at the end (plates in the cache,
blocks, base.mp4, ov/ + rects.json + frames-sigs.json, stems/ and the delivery); blocks, base.mp4,
ov/ and the videos are also checked for their frame count first, so an interrupted build leaves
the previous files in place.

Hooks (edit.json hooks[]): every hook is one more delivery, `<output> - <id>.mp4`, built in
DIR/hooks/<id>/ after the main version. --hook picks the versions to build (`main` = the edit
without hooks; default: main and every hook). A hook reuses the main build: Whisper words and
take plates come from the shared cache, and the frames stage copies every UI frame whose rendered
DOM is identical to one of the main render (frames-sigs.json), so a title-only hook re-renders
just the opening frames.

This file only reads the command and calls the stages in order. Each subject has a file of its own beside it
(docs/index.html#anuncio-arquivos), and another script imports that file, never this one.
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_delivery
import ad_sound
import adcolor
import adlib
import base_stage
import build_stages
import cached_blocks
import compose_stage
import overlay_folder
import range_preview
import scene3d_source
import site_source
import take_speech
import ui_frames
import words_stage
from build_cache import workspace_lock
from media import media_cache, media_tools
from media.keys import file_stamp
from render_lock import BuildTurns, LONG, SHORT


def main():
    ap = argparse.ArgumentParser(description="Build a vertical ad (base, audio, UI and delivery) from its edit.json.")
    ap.add_argument("edit", help="edit.json of the video (clipforge.vertical-ad-edit v1 or v2)")
    ap.add_argument("--work", required=True,
                    help="work folder of this video, e.g. artifacts/vertical-ad/<slug>; reuse it to rebuild only what changed")
    ap.add_argument("--stages", default=",".join(build_stages.STAGES),
                    help="stages to run, comma-separated (default: %(default)s); words may load Whisper: "
                         "run it through whisper_lock.py")
    ap.add_argument("--workers", type=int, default=2,
                    help="browser pages that render the UI frames in parallel (default: %(default)s)")
    ap.add_argument("--overwrite", action="store_true",
                    help="replace an existing delivery; without it the build refuses (deliveries get new names)")
    ap.add_argument("--output", help="delivered MP4; overrides edit.json output")
    ap.add_argument("--cover-output", help="cover PNG; overrides edit.json cover.output")
    ap.add_argument("--hook", help="versions to build: main and/or hook ids, comma-separated (default: main + every hook)")
    ap.add_argument("--cache-dir", help="shared cache of words, take audio and plates (default: $CLIPFORGE_VA_CACHE_DIR, "
                                        "else ~/.cache/clipforge/vertical-ad); an empty folder gives a build without cache")
    ap.add_argument("--no-whisper", action="store_true",
                    help="words stage from cached words only: fails listing the takes that need Whisper, never loads it")
    ap.add_argument("--redo-words", metavar="TAKES",
                    help="take ids, comma-separated, whose cached Whisper words are transcribed again and replaced "
                         "(a wrong word or time in the cache); needs the words stage and the Whisper queue")
    ap.add_argument("--allow-synthetic-words", action="store_true",
                    help="drafts only: let compose write an MP4 whose words were spaced from the text, not transcribed "
                         "(words.json synthetic: true); a room at N7 is refused anyway")
    ap.add_argument("--range", help="preview only A:B of the output timeline (seconds or anchors, e.g. 0:5 or R1:R2+1.0) "
                                    "into <work>/preview/range-<a>-<b>.mp4; base/frames/compose render just that interval")
    ap.add_argument("--plan", action="store_true",
                    help="only say what the build would redo (stages, Whisper per take, plates, --blocks blocks, UI "
                         "frames) and why, from the same receipts and cache keys: renders and transcribes nothing, takes "
                         "no render or Whisper turn and writes only <work>/.build-cache/plan.json")
    ap.add_argument("--blocks", action=argparse.BooleanOptionalAction, default=None,
                    help="base and compose by cached blocks: a change re-encodes only the blocks it touches "
                         f"(default: off, or on with {cached_blocks.BLOCKS_ENV}=1; the delivered bytes differ from the single pass)")
    args = ap.parse_args()
    if args.cache_dir:
        media_cache.set_root(args.cache_dir)
    if args.blocks is None:
        args.blocks = cached_blocks.blocks_default()
    main_ed = adlib.load_edit(args.edit)
    root = Path(args.work).resolve(); root.mkdir(parents=True, exist_ok=True)
    versions = select_versions(main_ed, args.hook)
    if (args.output or args.cover_output) and len(versions) > 1:
        raise SystemExit("--output/--cover-output name one delivery: pass --hook with a single version")
    if args.range is not None:
        if len(versions) > 1:
            raise SystemExit("--range previews one version: pass --hook main or --hook <id>")
        if args.output or args.cover_output:
            raise SystemExit("--range writes <work>/preview/range-<a>-<b>.mp4; it takes no --output/--cover-output")
    stages = [s.strip() for s in args.stages.split(",") if s.strip()]
    for st in stages:
        if st not in build_stages.STAGES:
            raise SystemExit(f"unknown stage {st}")
    if args.redo_words is not None:
        take_speech.set_redo(main_ed, [t.strip() for t in args.redo_words.split(",") if t.strip()], stages, args.no_whisper)
    if args.plan:
        if args.range is not None:
            raise SystemExit("--plan describes the full build; it takes no --range")
        import buildplan
        buildplan.main(main_ed, root, versions, stages, args)
        return
    # The workspace lock protects incremental state for the whole build. The render slot limits
    # heavy stages across workspaces and is taken per stage (render_lock.BuildTurns), so a short
    # --range preview can run between two stages of a long build; a --range job is short.
    per_version = len(build_stages.RENDER_STAGES.intersection(stages))
    if args.range is not None:
        per_version = min(per_version, 1)    # base/frames/compose become one range render
    turns = BuildTurns(root.name, SHORT if args.range is not None else LONG, render_turns=per_version * len(versions))
    try:
        with workspace_lock(root), turns:
            run_build(main_ed, root, versions, stages, args, turns)
    except take_speech.WordsNotCached as e:
        raise SystemExit(f"--no-whisper: {e}. Rode a etapa words pela fila do Whisper:\n  {take_speech.whisper_command(args.edit, args.work, len(e.takes))}")
    finally:
        if turns.stages:
            media_tools.log(f"tempos: {turns.summary()}")


def run_build(main_ed: adlib.Edit, root: Path, versions: list[str], stages: list[str], args,
              turns: BuildTurns | None = None) -> None:
    turns = turns or BuildTurns()             # no description: times only, no render slot
    # <root>/cache is the per-folder cache of builds before the shared one: still read (legacy
    # entries hit and are promoted), never written for words, audio and plates (those go to
    # media_cache.root()). Only --blocks writes there, in <root>/cache/blocks/: blocks are made of
    # this workspace's UI frames, and hooks share them through the root.
    cache = root / "cache"
    cache_only = bool(getattr(args, "no_whisper", False))
    # --blocks reaches stage_base/stage_compose only when on, so a call without it keeps the
    # historical signatures (tests replace stage_base with a 3-argument stand-in).
    block_mode = {"blocks": True} if getattr(args, "blocks", False) else {}
    compose_cache = {"cache": cache} if block_mode else {}
    # sources.<id>.kind "scene3d": rendered once per run, with the main edit and its words.json, right
    # before the FIRST RENDER STAGE of the run, whichever it is (base, frames or compose, in the order
    # --stages gives), never only before base: after the first render turn the build keeps a queue seat
    # between stages (BuildTurns), and a room asked from behind that seat would wait for the build itself
    # (ensure_scene3d). A run without base (--stages frames,compose) still leaves the room video at the
    # source's path, the file the tools after a build read (color_preview.py, layout_test.py, capface.py);
    # a run without a render stage (words, overlay) never asks for it. Hooks show the same room video.
    # "rendered": what ensure_scene3d returned (with the CC BY credits of each room, written next to
    # every delivery after compose); a stand-in that returns None leaves no credits.
    scenes = {"done": not any(s.kind == "scene3d" for s in main_ed.sources.values()), "rendered": []}

    def scenes_ready() -> None:
        if not scenes["done"]:
            scenes["done"] = True
            scenes["rendered"] = scene3d_source.ensure_scene3d(main_ed, root / "words.json") or []

    def refuse_synthetic(ed: adlib.Edit, work: Path, asked: list[str]) -> None:
        why = build_stages.synthetic_refusal(ed, work, asked, bool(getattr(args, "allow_synthetic_words", False)))
        if why:
            raise SystemExit(why)

    warned: set[str] = set()
    for v in versions:
        ed = main_ed if v == "main" else adlib.load_edit(args.edit, hook=v)
        work = root if v == "main" else root / "hooks" / v
        work.mkdir(parents=True, exist_ok=True)
        label = "" if v == "main" else f" [hook {v}]"
        media_tools.log(f"{ed.data.get('title')}{label}: {len(ed.takes)} takes, {ed.total_frames} frames ({ed.total:.2f} s)")
        adcolor.check(ed)                # before Whisper and any render: a wrong colour costs nothing
        if "base" in stages:
            for warning in adcolor.log_warnings(ed):
                if warning not in warned:                    # a hook shows the same recordings
                    warned.add(warning)
                    media_tools.log(f"! cor: {warning}")
        if "compose" in stages and getattr(args, "range", None) is None:
            for warning in ad_delivery.old_delivery_warnings(ed, args.output, args.cover_output):
                media_tools.log(f"! {warning}")
        if any(s.kind == "site" for s in ed.sources.values()) and set(stages) & {"overlay", "base", "frames", "compose"}:
            site_source.ensure_sites(ed)
        preview_range = getattr(args, "range", None)
        if preview_range is not None:
            # --range: words, overlay and audio run as usual (cached); base, frames and compose
            # become one render of the interval, which never touches the full-video outputs
            for st in stages:
                if st in build_stages.RENDER_STAGES:
                    continue
                media_tools.log(f"--- {st}{label}")
                turns.begin(f"{st}{label}", render=False)
                {"words": lambda: words_stage.words_and_width(ed, work, cache, cache_only), "overlay": lambda: overlay_folder.stage_overlay(ed, work),
                 "audio": lambda: ad_sound.audio_with_reuse(ed, work, cache)}[st]()
                turns.end()
            if build_stages.RENDER_STAGES.intersection(stages):
                refuse_synthetic(ed, work, ["base"])          # a preview is no delivery: only an N7 room is refused
                scenes_ready()
                media_tools.log(f"--- range {preview_range}{label}")
                turns.begin(f"range {preview_range}{label}", render=True)
                started = time.perf_counter()
                range_preview.render_range(ed, work, cache, preview_range, args.workers)
                turns.end()
                media_tools.log(f"range{label}: {time.perf_counter() - started:.2f} s")
            continue
        for st in stages:
            if st in build_stages.RENDER_STAGES:
                refuse_synthetic(ed, work, stages)
                scenes_ready()
            media_tools.log(f"--- {st}{label}")
            turns.begin(f"{st}{label}", render=st in build_stages.RENDER_STAGES)
            receipt_before = file_stamp(work / ".build-cache" / f"{st}.json")
            started = time.perf_counter()
            if st == "words":
                words_stage.words_and_width(ed, work, cache, cache_only)
            elif st == "overlay":
                overlay_folder.stage_overlay(ed, work)
            elif st == "base":
                base_stage.stage_base(ed, work, cache, **block_mode)
            elif st == "audio":
                ad_sound.audio_with_reuse(ed, work, cache)
            elif st == "frames":
                # hooks copy the main version's identical frames; with --blocks the main version
                # copies its own previous ones (frames.js checks page code and browser first)
                ui_frames.stage_frames(ed, work, args.workers, reuse=root if v != "main" else (work if block_mode else None))
            elif st == "compose":
                compose_stage.stage_compose(ed, work, args.overwrite, args.output, args.cover_output, **block_mode, **compose_cache)
                if scenes["rendered"]:
                    scene3d_source.write_scene3d_credits(ed, ad_delivery.output_paths(ed, args.output, args.cover_output)[0], scenes["rendered"])
            turns.end()
            elapsed = time.perf_counter() - started
            build_stages.note_stage_time(work, st, receipt_before, elapsed, ed.total_frames, bool(block_mode))
            media_tools.log(f"{st}{label}: {elapsed:.2f} s")


def select_versions(ed: adlib.Edit, spec: str | None) -> list[str]:
    """['main', <hook ids>...] in edit order, filtered by --hook (unknown ids are errors)."""
    allv = ["main", *ed.hook_ids]
    if not spec:
        return allv
    want = [x.strip() for x in spec.split(",") if x.strip()]
    unknown = [x for x in want if x not in allv]
    if unknown:
        raise SystemExit(f"--hook: unknown version(s) {', '.join(unknown)}; this edit has {', '.join(allv)}")
    return [v for v in allv if v in want]


if __name__ == "__main__":
    main()
