"""The plate of each take: which are ready in the shared cache, which have to be encoded and with what command."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_files
import adcolor
import adlib
import plate_filters
import reuse_report
import scene_mask
import scheduler
import speed_ramp
from build_cache import other_code
from layer_plan import layer_plans, normalized_size, wants_tonemap
from media import media_cache, media_tools
from media.keys import file_stamp, input_key, tool_stamp


def check_v2_sources(ed: adlib.Edit) -> dict:
    """Probe every v2 source once: {source id: probe}. Fails before any encode when a file is
    missing or a take's crop does not fit its normalized, scaled plate (FFmpeg would only say
    'Invalid too big or non positive size')."""
    probes = {}
    for sid, s in ed.sources.items():
        if not any(k.video_source == sid for k in ed.takes):
            continue
        if not s.path.is_file():
            raise FileNotFoundError(f"sources.{sid}: {s.path} not found")
        p = probes[sid] = media_tools.probe_source(str(s.path))
        nw, nh = normalized_size(p["width"], p["height"])
        media_tools.log(f"source {sid}: {p['width']}x{p['height']} @ {p['fps']:.2f} fps{' HDR' if p['hdr'] else ''} -> {nw}x{nh} @ {ed.fps}")
        if p["audioStart"] is not None and abs(p["videoStart"] - p["audioStart"]) > 0.001:
            # both streams are cut at the same file time, so the file's own A/V sync is kept; a
            # gap here usually means a remuxed/concatenated file whose take times were measured
            # elsewhere (the Pixel concat started its video 0.0433 s late)
            media_tools.log(f"! source {sid}: video starts at {p['videoStart']:.4f} s, audio at {p['audioStart']:.4f} s; "
                            "take times must be read in this file's timeline")
    for k in ed.takes:
        p = probes[k.video_source]           # the plate is cut from the picture source when there is one
        nw, nh = normalized_size(p["width"], p["height"])
        sc, cx, cy = float(k.frame["scale"]), int(k.frame["cropX"]), int(k.frame["cropY"])
        sw, sh = int(nw * sc), int(nh * sc)
        if cx + 1080 > sw or cy + 1920 > sh:
            raise ValueError(f"take {k.id}: crop 1080x1920 at ({cx},{cy}) does not fit the {sw}x{sh} plate "
                             f"(source {k.video_source} normalized to {nw}x{nh}, scale {sc}); raise frame.scale or lower cropX/cropY")
    return probes


def take_colour(ed: adlib.Edit, i: int, k: adlib.Take, tonemap: bool) -> adcolor.Colour:
    """The colour of the plate of take `i`."""
    document = adcolor.is_document(ed.data.get("grade"))
    lead = int(round(ed.lead * ed.fps)) if i == 0 else 0
    # the frames of the ad this plate shows, the intro lead included: what the keys of a grade count
    shown = {"clock": int(round(k.out * ed.fps)) - lead, "count": k.frames + lead} if document else {}
    colour = adcolor.plate(ed, k, tonemap, split=bool(k.layers), **shown)
    if colour.moving and k.video_ramp:
        # the ramp picks frames out of the filtered ones, so a colour that follows the ad goes over the picked sequence
        colour = adcolor.plate(ed, k, tonemap, split=True, **shown)
    return colour


def build_plates(ed: adlib.Edit, work: Path, cache: Path | None, outs: dict[int, Path]) -> None:
    """Encode (or take from <cache>/plate-*.mp4) the plate of every take whose index is in `outs`,
    written to outs[index]. The first take of the edit carries the intro lead. Shared by stage_base
    (every take, into <work>/v_<id>.mp4) and the range preview (only the takes the range touches,
    into its own folder), so a preview shows exactly the plates a full build would use."""
    for i, k, src, key_args, encode in plate_jobs(ed, work, set(outs)):
        out = outs[i]
        if cache is None:
            out.unlink(missing_ok=True)      # may still be a hard link to a cache entry
            encode(out)
            reuse_report.note(k.id, "plate", "processed", "sem cache")
            continue
        cid, cached, legacy = plate_paths(src, key_args, cache)
        if media_cache.has_file(cached):
            media_tools.log(f"take {k.id}: plate from cache")
            reuse_report.note(k.id, "plate", "shared")
            scheduler.note_reused()                    # it may be the heavy one (4K HDR), whatever is left to encode
        elif file_stamp(legacy) is not None:
            media_cache.adopt(legacy, cached)
            media_tools.log(f"take {k.id}: plate from cache (pasta, promovida ao compartilhado)")
            reuse_report.note(k.id, "plate", "legacy")
            scheduler.note_reused()
        else:
            reason = plate_miss_reason(cid)
            # out can still be a hard link to a previous grade. Never let FFmpeg truncate it.
            tmp = media_cache.temp_for(cached)
            try:
                encode(tmp)
                media_cache.publish(tmp, cached)
            finally:
                tmp.unlink(missing_ok=True)
            reuse_report.note(k.id, "plate", "processed", reason)
        ad_files.link_or_copy(cached, out)


def plate_paths(src: str, key_args: list, cache: Path) -> tuple[str, Path, Path]:
    """(source content id, shared entry, legacy per-folder entry) of a plate. Shared key: the source
    CONTENT instead of its path, and the path itself masked in the arguments, so a copied or renamed
    raw hits; every other argument stays in the key."""
    cid = media_cache.source_id(src)
    cached = media_cache.entry("plates", cid, input_key("plate-v2", ad_files.SHARED_KEY, tool_stamp("ffmpeg"), cid,
                                                        ["<source>" if a == src else a for a in key_args]), ".mp4")
    legacy = cache / f"plate-{input_key('plate-v2', tool_stamp('ffmpeg'), file_stamp(Path(src)), key_args)}.mp4"
    return cid, cached, legacy


def plate_miss_reason(cid: str) -> str:
    return "corte, enquadramento ou cor novos" if media_cache.has_entries("plates", cid) else "fonte nova"


def plate_jobs(ed: adlib.Edit, work: Path, indexes: set[int]):
    """(index, take, picture file, cache key arguments, encode(dst)) of the plates of the takes in
    `indexes`: build_plates encodes or reuses them, build.py --plan only looks their keys up."""
    adcolor.check(ed)
    probes = check_v2_sources(ed) if ed.version >= 2 else {}
    lead_frames = int(round(ed.lead * ed.fps))
    hdr_cache: dict[str, bool] = {}

    def hdr_of(k: adlib.Take) -> bool:
        if k.video_source in probes:
            return probes[k.video_source]["hdr"]
        if k.video_source not in hdr_cache:
            hdr_cache[k.video_source] = media_tools.is_hdr(ad_files.take_picture(k))
        return hdr_cache[k.video_source]

    for i, k in enumerate(ed.takes):
        if i not in indexes:
            continue
        src = ad_files.take_picture(k)
        lf = lead_frames if i == 0 else 0
        ramp = k.video_ramp
        tonemap = wants_tonemap(k.video_tonemap, lambda: hdr_of(k))
        colour = take_colour(ed, i, k, tonemap)
        post_look = ""
        if colour.moving and ramp:
            post_look = ",".join(plate_filters.finish_filters(ed, k, colour))
            vf = ",".join(plate_filters.reframe_filters(ed, k, colour) + ["setsar=1"])
        else:
            vf = plate_filters.take_video_filter(ed, k, tonemap, colour=colour)
        if k.video_freeze or k.video_ramp:
            # freeze: hold the frame at picture.start (the intro lead shows it too, no earlier frame;
            # the loop repeats the one processed frame until -frames:v). Ramp: the lead is the
            # start of the slow part, so the ramp spans the take plus the lead.
            lf_seek = 0.0
            if k.video_freeze and not colour.moving:
                vf += "," + plate_filters.FREEZE_LOOP
        else:
            lf_seek = lf / ed.fps
        # takes[].redact acts on the finished 1080x1920 frame (after the freeze loop too); a ramp
        # applies it to its assembled sequence instead (ramp_plate post_vf). Empty without redact,
        # so the plate arguments and cache keys of edits without it are unchanged.
        redact_vf = plate_filters.redact_filter(k, lf, ed.fps, plate_filters.redact_fill_color(ed)) if k.redact else ""
        # -ss before -i seeks in the take's own file timeline (format start_time added by FFmpeg);
        # -frames:v counts OUTPUT frames, so after the fps filter the take has exactly k.frames
        # (+ the intro lead) frames whatever the source frame rate.
        args = ["-ss", f"{k.video_start - lf_seek:.4f}", "-i", src, "-frames:v", str(k.frames + lf),
                "-vf", f"{vf},{redact_vf}" if redact_vf and not ramp else vf,
                "-an", *plate_filters.PLATE_X264]
        plans = layer_plans(ed, k, k.frames + lf, lf) if k.layers else []
        front = scene_mask.take_mask(ed, k) if plans else None
        if plans:
            # takes[].layers: one filter_complex with the take's image and the layer inputs (the
            # ramp is refused at load). Without layers the arguments are the ones above, unchanged.
            graph = plate_filters.layered_graph(ed, k, tonemap, plans, redact_vf, front, colour)
            args = ["-ss", f"{k.video_start - lf_seek:.4f}", "-i", src, *[a for p in plans for a in p.inputs],
                    *(front.inputs(ed.fps) if front else []),
                    "-filter_complex", graph, "-map", "[v]", "-frames:v", str(k.frames + lf),
                    "-an", *plate_filters.PLATE_X264]
        # plates are cached by their exact FFmpeg arguments and source file (hooks reuse the body)
        key_args = args + ([f"{speed_ramp.RAMP_PLATE_VERSION}:{speed_ramp.RAMP_FPS}", ramp,
                             *other_code(speed_ramp.code_ramp(), speed_ramp.RAMP_OF_ALWAYS)] if ramp else [])
        if redact_vf and ramp:
            key_args += [f"redact:{redact_vf}"]
        if post_look:
            key_args += [f"cor:{post_look}"]
        post_vf = ",".join(v for v in (post_look, redact_vf) if v)
        if plans:
            # layer files enter the key by content (an automatic matte by its request), never by path
            key_args += [plate_filters.LAYER_PLATE_VERSION, [p.identity(k) for p in plans]]
            if any(p.contact for p in plans):        # only when on: the keys of every other plate are unchanged
                key_args += [[p.contact_identity() for p in plans if p.contact]]
            if any(p.light for p in plans):
                key_args += [[p.light.identity() for p in plans if p.light]]
            if front:
                key_args += [front.identity()]

        def encode(dst: Path, k=k, src=src, vf=vf, args=args, ramp=ramp, lf=lf, post_vf=post_vf, plans=plans,
                   front=front):
            if ramp:
                speed_ramp.ramp_plate(ed, k, src, vf, k.frames + lf, ramp, work / f"ramp_{k.id}", dst, post_vf=post_vf)
            elif plans:
                files = {scene_mask.TOKEN: str(front.file())} if front else {}
                for p in plans:
                    files.update(p.resolve(work))
                media_tools.run(["ffmpeg", "-v", "error", "-y", *[files.get(a, a) for a in args], str(dst)])
            else:
                media_tools.run(["ffmpeg", "-v", "error", "-y", *args, str(dst)])

        yield i, k, src, key_args, encode
