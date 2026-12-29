"""The base stage: intro black, the plates of the takes and end black in base.mp4, with the receipt that says when it is
still good.
"""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_files
import adcolor
import adlib
import cached_blocks
import contact_shadow
import plate_filters
import reuse_report
import scene_light
import scene_mask
import scene_move
import scheduler
import speed_ramp
import take_plates
from build_cache import StageReceipt, code_digest
from layer_plan import invented_layers, take_contact_shadows, wants_tonemap
from media import media_tools
from media.keys import file_stamp, input_key, tool_stamp


def layer_stamps(ed: adlib.Edit, k: adlib.Take) -> list:
    """File stamps of what the layers of a take read (source, matte folder files), for the base key."""
    out = []
    for ly in k.layers or []:
        out.append(file_stamp(ed.sources[ly["source"]].path))
        if ly["matte"] and ly["matte"] != "auto":
            folder = ed.rel(ly["matte"])
            out += [file_stamp(folder / n) for n in ("fgr.mp4", "pha.mp4", "matte.json")]
    return out


def colour_key(ed: adlib.Edit):
    """The colour in the key of the base. A clipforge.grade enters with the filters that draw it in each take and layer, where a table is named by
    its content: a program that makes the same tables keeps the base, and one that makes others does not. An ad with a look of its own, and no
    takes[].grade, keeps the key of always."""
    said = adcolor.identity(ed)
    if not adcolor.is_document(ed.data.get("grade")):
        if not any(k.grade for k in ed.takes):
            return said
        said = [said]

    def tonemap(source: adlib.Source, asked: str) -> bool:
        return wants_tonemap(asked, lambda: bool(adcolor.marks_of(source.path).transfer))

    def drawn(i: int, k: adlib.Take) -> list | None:
        shown = [ed.sources[sid] for sid in (k.video_source, *(ly["source"] for ly in k.layers or []))]
        if not all(s.path.is_file() for s in shown):
            return None                                # its stamp is empty too, and the stage that reads it says what is missing
        colour = take_plates.take_colour(ed, i, k, tonemap(shown[0], k.video_tonemap))
        return [colour.under, colour.look, [adcolor.layer(ed, s, tonemap(s, s.tonemap), f"cam{n}").under for n, s in enumerate(shown[1:])]]
    return [*said, [drawn(i, k) for i, k in enumerate(ed.takes)]]


# The digest of code_filters() when every base on disk was made. It is not a version: never write a new one here. Whoever changes a filter
# leaves it as it is, the key of the base changes by itself and the old bases are made again. The one exception is code_filters() starting to
# look at a filter that did not change: the digest is another, the pictures are the same, and the new digest is written here. That holds only while
# no filter was ever changed, TODAY equal to ALWAYS in test_code_in_keys.py: after a change, a new digest here makes the old files count again.
FILTERS_OF_ALWAYS = "f711e0f8f7ec9d3ec37a192bfd2d6f0a7e88e174c29e00909ca70dd13b82e09c"
# The same of code_person(). It is apart because only an ad with a person cut out (takes[].layers) has it in the key; so is the change of speed.
PERSON_OF_ALWAYS = "28e27d344df3737c38876546dbd0d59040da9bd6f0caed8543a3b8e3a8e34ba3"


def code_filters() -> str:
    """The filters of the base that are written in the code and that edit.json does not choose, as drawn for an invented take: the cut, the
    sharpening, the zoom, the tone mapping, the redaction, the joining of the plates, in one pass or in blocks, and the compression of both."""
    key = {"at": 0, "box": [10, 20, 300, 400]}
    k = SimpleNamespace(frame=adlib.FRAME_DEFAULTS, zoom=1.1, video_freeze=True, redact=[{"mode": "blur", "keys": [key]}, {"mode": "fill", "keys": [key]}])
    colour = adcolor.Colour("<under>", "<look>", moving=True)
    drawn = [media_tools.TONEMAP_HDR, plate_filters.redact_filter(k, 0, 30),
             *(plate_filters.plate_join(SimpleNamespace(data={"grade": grade})) for grade in ("neutral", {"layers": []}))]
    for version in (1, 2):
        ed = SimpleNamespace(version=version, fps=30)
        drawn += [plate_filters.reframe_filters(ed, k, colour), plate_filters.finish_filters(ed, k, colour)]
    plates = [Path("<plate 0>"), Path("<plate 1>")]
    for end_frames in (0, 30):
        ed = SimpleNamespace(fps=30, intro_frames=15, lead=0.1, end_frames=end_frames, data={"grade": "neutral"})
        drawn.append(base_command(ed, plates, Path("<base>")))
    drawn += [*cached_blocks.drawn_blocks(), plate_filters.PLATE_X264]
    drawn += [cached_blocks.join_line("<block>", 30, 30), cached_blocks.join_command(Path("<list>"), [], Path("<base>"))]
    return code_digest(drawn)


def code_person() -> str:
    """How the code puts a person cut out over the picture, drawn like code_filters()."""
    k = SimpleNamespace(frame=adlib.FRAME_DEFAULTS, zoom=1.1, video_freeze=True, redact=[])
    # the mask of the room (`front`) is only asked whether it is there
    return code_digest([plate_filters.LAYER_PLATE_VERSION, *(
        plate_filters.layered_graph(SimpleNamespace(version=2, fps=30), k, False, invented_layers(full), "<redact>", front=full,
                                    colour=adcolor.Colour("<under>", "<look>", moving=True)) for full in (True, False))])


def base_command(ed: adlib.Edit, parts: list[Path], out: Path) -> list[str]:
    """base.mp4 in a single pass: the black of the intro, less the frames the first plate brings (its lead), the plates and the black of the end card."""
    inputs, filt = [], []
    n_intro = ed.intro_frames - int(round(ed.lead * ed.fps))
    inputs += ["-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r={ed.fps}:d={n_intro / ed.fps + 1}"]
    for p in parts:
        inputs += ["-i", str(p)]
    n = len(parts)
    filt.append(f"[0]format=yuv420p,setsar=1,trim=end_frame={n_intro}[s0]")
    for i in range(n):
        filt.append(f"[{i + 1}]{plate_filters.plate_join(ed)}[s{i + 1}]")
    if ed.end_frames:
        inputs += ["-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r={ed.fps}:d={ed.end_frames / ed.fps + 1}"]
        filt.append(f"[{n + 1}]format=yuv420p,setsar=1,trim=end_frame={ed.end_frames}[s{n + 1}]")
    segs = n + 2 if ed.end_frames else n + 1      # endCard "none": the last take is the last frame
    filt.append("".join(f"[s{i}]" for i in range(segs)) + f"concat=n={segs}:v=1:a=0,fps={ed.fps}[v]")
    return ["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "[v]", *cached_blocks.BASE_X264, str(out)]


def base_receipt(ed: adlib.Edit, work: Path, blocks: bool = False) -> StageReceipt:
    """Receipt of base.mp4 and the take plates in <work> (stage_base; build.py --plan reads it too)."""
    lead_frames = int(round(ed.lead * ed.fps))
    key = input_key("base-blocks-v1" if blocks else "base-v1", tool_stamp("ffmpeg"), ed.version, ed.fps, ed.intro_frames, lead_frames,
                    ed.end_frames, ed.total_frames, colour_key(ed),
                    [[k.id, file_stamp(Path(ad_files.take_source(k))), k.start, k.frames, k.frame, k.zoom, k.tonemap]
                     + ([k.picture, file_stamp(Path(ad_files.take_picture(k)))] if k.picture else [])
                     # only when present, so the base key of edits without redact is unchanged
                     + ([{"redact": k.redact, "fill": plate_filters.redact_fill_color(ed)}] if k.redact else [])
                     + ([{"layers": k.layers, "files": layer_stamps(ed, k)}] if k.layers else [])
                     + ([{"contact": [contact_shadow.VERSION, contacts]}] if any(contacts := take_contact_shadows(ed, k)) else [])
                     + ([{"light": light}] if any(light := [p and p.identity() for p in scene_light.take_lights(
                         ed, k, k.frames, 0)]) else [])
                     + ([{"front": front.identity()}] if (front := scene_mask.take_mask(ed, k)) else [])
                     + ([{"move": move}] if any(move := [m and m.filter() for m in scene_move.take_moves(ed, k, 0)]) else [])
                     for k in ed.takes],
                    # only when a filter of the code is another one, and the ad has it: until then every key stays as it was
                    *([{"filters": filters}] if (filters := code_filters()) != FILTERS_OF_ALWAYS else []),
                    *([{"person": person}] if any(k.layers for k in ed.takes) and (person := code_person()) != PERSON_OF_ALWAYS else []),
                    *([{"ramp": ramp}] if any(k.video_ramp for k in ed.takes) and (ramp := speed_ramp.code_ramp()) != speed_ramp.RAMP_OF_ALWAYS else []))
    outputs = [work / "base.mp4", *[work / f"v_{k.id}.mp4" for k in ed.takes]]
    return StageReceipt(work, "base", key, outputs + ([work / cached_blocks.BASE_BLOCKS_MANIFEST] if blocks else []))


def stage_base(ed: adlib.Edit, work: Path, cache: Path | None = None, blocks: bool = False):
    """base.mp4 = intro black + take plates + end black. Single pass (default): one concat-filter
    encode of the whole timeline. `blocks` (build.py --blocks): one cached encode per segment, joined
    by stream copy (base_from_blocks), so a changed plate re-encodes only its own segment."""
    output = work / "base.mp4"
    parts = [work / f"v_{k.id}.mp4" for k in ed.takes]
    manifest = work / cached_blocks.BASE_BLOCKS_MANIFEST
    receipt = None
    if cache is not None:
        receipt = base_receipt(ed, work, blocks)
        # block mode also needs the segment files compose reads (cache/blocks may have been deleted)
        if receipt.matches() and (not blocks or cached_blocks.load_base_blocks(ed, work) is not None):
            media_tools.log("base: montagem de imagem reaproveitada")
            scheduler.note_reused()
            return
        receipt.invalidate()
        media_tools.log("base: reconstruindo montagem de imagem" + (" por blocos" if blocks else ""))
    # The manifest describes the segments of a block-built base.mp4; it must never outlive it.
    manifest.unlink(missing_ok=True)
    with reuse_report.reuse_scope(work, "plates", media_tools.log):
        take_plates.build_plates(ed, work, cache, dict(enumerate(parts)))
    if blocks:
        cached_blocks.base_from_blocks(ed, work, cache, parts, output)
        if receipt:
            receipt.save()
        return
    target = ad_files.temp_sibling(output) if receipt else output
    try:
        media_tools.run(base_command(ed, parts, target))
        frames = media_tools.probe_count(media_tools.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
                                                          "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0",
                                                          str(target)]).stdout)
        if frames != ed.total_frames:
            raise RuntimeError(f"base.mp4 has {frames} frames, expected {ed.total_frames}")
        if receipt:
            os.replace(target, output)
            receipt.save()
    finally:
        if receipt:
            target.unlink(missing_ok=True)
    media_tools.log(f"base.mp4: {frames} frames")
