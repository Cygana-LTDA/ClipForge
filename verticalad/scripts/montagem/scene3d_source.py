"""Sources of kind "scene3d": the room rendered by `python -m scene3d.render`, its mattes, its credits and whether it is
still good.
"""
import contextlib
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_files
import adlib
import scheduler
from layer_plan import LayerPlan, layer_plans
from media import media_cache, media_tools
from media.safe_write import write_json
from render_lock import render_turn

# sources.<id>.kind "scene3d" (F5 of the Cenário 3D, docs/index.html#cenario-3d-anuncio;
# references/edit-json-fontes.md «Fonte scene3d»): a room the build renders with `python -m
# scene3d.render` before the first render stage of a run (base, frames, compose or the --range render;
# base is the one that reads the picture). The room video serves the main edit and every hook (scene3d_versions). The source video starts at frame 0
# of the scene (the start of its first covered take) and runs to the last frame a take of any version
# shows, so picture.start keeps its meaning of "seconds of the source". The Cenário 3D renders and caches
# one chunk per take (take hash + profile + versions): asking it again on every build is cheap when
# nothing changed, and a changed room re-renders only its own take. The scene is always timed by the MAIN
# edit (--edit) and its words.json: the edit's word indexes are the temporal authority
# (docs/index.html#cenario-3d-regras); a hook never re-times it (scene3d_hook_check).
SCENE3D_RESULT_SCHEMA = "clipforge.scene3d-render-result"
SCENE3D_CANCEL_GRACE_S = 30.0       # _run_scene3d: time the render gets to clean up after a Ctrl+C


def scene3d_uses(ed: adlib.Edit, sid: str) -> bool:
    return any(k.video_source == sid or any(ly["source"] == sid for ly in k.layers or []) for k in ed.takes)


def _scene3d_lib():
    """The Cenário 3D's pure-Python validator (repository root `scene3d/`), imported only when an edit
    has a scene3d source: edits without one never load it."""
    if str(ad_files.REPO) not in sys.path:
        sys.path.insert(0, str(ad_files.REPO))
    from scene3d.validate.document import validate_file
    from scene3d.validate.edit import load_edit as load_scene_edit
    return validate_file, load_scene_edit


def resolve_scene3d(ed: adlib.Edit, sid: str):
    """The scene of source `sid` validated against THIS edit (the time authority). Raises ValueError with
    the validator's issues; returns scene3d's ResolvedScene."""
    validate_file, load_scene_edit = _scene3d_lib()
    s = ed.sources[sid]
    doc = s.scene3d["document"]
    if not doc.is_file():
        raise FileNotFoundError(f"sources.{sid}.document: {doc} not found")
    res = validate_file(doc, edit=load_scene_edit(ed.path))
    if not res.valid:
        lines = "; ".join(i.line() for i in res.issues if i.severity == "error")
        raise ValueError(f"sources.{sid}: o documento de cena {doc} é inválido contra este edit: {lines}")
    return res.resolved


def scene3d_frames(ed: adlib.Edit, sid: str, scene) -> int:
    """End frame (exclusive) of the scene the takes show, checked against the scene. A take the scene
    covers (timing.takes) must show its own place in the scene, in real time: its words drive the room's
    events, so picture.start is the take's start in the scene (scene3d.author attach writes it) and a
    freeze or a speed ramp there is refused. Other takes may show any part of the scene."""
    fps = ed.fps
    starts = {k.id: k.start_frame - scene.scene_start_frame for k in scene.edit.takes if k.id in scene.covered_takes}
    end = 0
    for i, k in enumerate(ed.takes):
        if k.video_source == sid:
            first = int(round(k.video_start * fps))
            if k.id in starts:
                if k.video_freeze or k.video_ramp:
                    raise ValueError(f"take {k.id}: picture.freeze/speed on scene3d source {sid}: the take is in the "
                                     "scene, whose room follows its words in real time")
                if abs(first - starts[k.id]) > 1:
                    raise ValueError(f"take {k.id}: picture.start {k.video_start:.3f} s, but take {k.id} starts at "
                                     f"{starts[k.id] / fps:.3f} s of scene {sid} (frame {starts[k.id]}); "
                                     "write the take's place in the scene (scene3d.author attach)")
            if i == 0 and k.video_start < ed.lead - 1e-9:
                raise ValueError(f"take {k.id}: the intro videoLead ({ed.lead} s) would start before frame 0 of scene {sid}")
            if k.video_freeze:
                e = first + 1
            elif k.video_ramp:
                e = int(math.ceil(k.video_ramp["end"] * fps - 1e-6))
            else:
                e = first + k.frames
            end = max(end, e)
        for ly in k.layers or []:
            if ly["source"] == sid:
                end = max(end, int(round(ly["start"] * fps)) + k.frames)
    if end > scene.total_frames:
        raise ValueError(f"sources.{sid}: the takes show the scene up to frame {end}, but it has {scene.total_frames} "
                         f"({scene.total_frames / fps:.2f} s)")
    return end


def scene3d_versions(ed: adlib.Edit) -> list[adlib.Edit]:
    """The main edit and every hook it declares (adlib.hook_data), whichever --hook selects: the room
    video is one file per document, edit and profile (adlib.scene3d_video_path) shared by all versions,
    so it must reach the last frame ANY version shows, and its length must not depend on the selection
    (a `--hook dor` build would otherwise cut the video a later main build needs)."""
    return [ed, *(adlib.load_edit(ed.path, hook=h) for h in ed.hook_ids)]


def scene3d_hook_check(main: adlib.Edit, hook: adlib.Edit, sid: str, scene) -> None:
    """A hook replaces opening takes keeping their ids (adlib.validate_hooks). The room is timed by the
    MAIN edit and its words.json (the time authority, docs/index.html#cenario-3d-regras): a take the
    scene covers follows the words of the main edit's take of that id. A hook whose take of that id
    shows the room but cuts other raw seconds (another source, start or end) would show the room's
    events at the main take's words, not at the words heard in the hook: refused, never re-timed."""
    by_id = {k.id: k for k in main.takes}
    for k in hook.takes:
        if k.id not in scene.covered_takes or k.id not in by_id:
            continue
        if not (k.video_source == sid or any(ly["source"] == sid for ly in k.layers or [])):
            continue
        m = by_id[k.id]
        if (k.source, round(k.start, 3), round(k.end, 3)) != (m.source, round(m.start, 3), round(m.end, 3)):
            raise ValueError(f"hook {hook.hook['id']}: take {k.id} shows scene {sid}, whose room follows the words of the "
                             f"main edit's take {k.id} ({m.source} {m.start:.3f}-{m.end:.3f} s), but the hook cuts "
                             f"{k.source} {k.start:.3f}-{k.end:.3f} s; show another source in this hook's take or give the "
                             "hook a take the scene does not cover")


def scene3d_render_dir(s: adlib.Source) -> Path:
    return s.path.with_name(s.path.stem)


def scene3d_command(ed: adlib.Edit, sid: str, end: int, words: Path | None) -> list[str]:
    s = ed.sources[sid]
    cmd = [sys.executable, "-m", "scene3d.render", "--document", str(s.scene3d["document"]),
           "--profile", s.scene3d["profile"], "--range", f"0:{end}", "--edit", str(ed.path),
           "--out", str(scene3d_render_dir(s))]
    if words is not None:
        cmd += ["--words", str(words)]
    return cmd


@contextlib.contextmanager
def _matte_turn(plan: "LayerPlan", what: str):
    """The machine turn of a matte made outside the build's render stages; none when the cache answers.

    Also none inside a turn this process (or whisper_lock.py, its parent) already holds: the matte's
    row asks for every slot and counts as the whole machine, so asking for the slots the held turn
    lacks would wait for that very turn to end. It then runs in the held turn, as in stage_base."""
    import matte
    import scheduler
    from media import matte as mattelib
    cid, key, _ = plan.matte_key()
    if scheduler.holding_turn() or mattelib.cached_matte(cid, key):
        yield
        return
    with render_turn(what, kind=matte.JOB_KIND):
        if mattelib.cached_matte(cid, key):     # another build made it while this one waited
            scheduler.note_reused()
        yield


def _scene3d_auto_mattes(ed: adlib.Edit, sid: str, scene) -> None:
    """An "auto" layer matte (matte.py, the shared cache base uses) of a take the scene covers is made
    before the room renders: the room casts the person's shadow from that alpha (scene3d/person), so
    without it the first build would render the room without the shadow and the next one with it."""
    lead = int(round(ed.lead * ed.fps))
    for i, k in enumerate(ed.takes):
        if k.video_source != sid or k.id not in scene.covered_takes or not k.layers:
            continue
        lf = lead if i == 0 else 0
        for plan in layer_plans(ed, k, k.frames + lf, lf):
            if plan.matte == "auto":
                media_tools.log(f"take {k.id}: recorte automático antes do render da sala {sid}")
                with _matte_turn(plan, f"recorte do take {k.id} para a sala {sid}: {ed.path.parent.name}"):
                    plan.resolve()


def _run_scene3d(cmd: list[str], env: dict) -> None:
    """Runs the Cenário 3D render, logging its lines (a room can take minutes). Its exit codes: 0 ok,
    1 render failed, 2 invalid input, 130 cancelled (its partial files are already removed).

    The child writes UTF-8 (PYTHONIOENCODING), and each line is re-encoded to this process's own stdout
    encoding with replacement before logging: when the build's stdout is a pipe on Windows it is cp1252,
    and one character it cannot encode (an arrow, a U+FFFD) would otherwise abort the build mid-render."""
    env = {**env, "PYTHONIOENCODING": "utf-8"}
    proc = subprocess.Popen(cmd, cwd=str(ad_files.REPO), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace")
    out_enc = getattr(sys.stdout, "encoding", None) or "utf-8"
    tail: list[str] = []
    try:
        for line in proc.stdout:
            line = line.rstrip().encode(out_enc, errors="replace").decode(out_enc, errors="replace")
            tail = (tail + [line])[-20:]
            media_tools.log(f"  scene3d: {line}")
        code = proc.wait()
    except KeyboardInterrupt:
        # A console Ctrl+C reaches the render too (same console): it kills its Blender, removes its partial
        # files and gives its queue turn back, then exits 130 (scene3d/render/__main__.py). Terminating it at
        # once (TerminateProcess) would cut that cleanup and leave Blender rendering on the GPU outside the
        # queue, so the build waits for it; only a render still alive after the grace period is terminated.
        try:
            proc.wait(timeout=SCENE3D_CANCEL_GRACE_S)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait()
        raise
    if code != 0:
        raise RuntimeError(f"scene3d render failed ({code}): " + " | ".join(tail[-6:]))


def ensure_scene3d(ed: adlib.Edit, words: Path | None) -> list[dict]:
    """Renders every scene3d source the takes show (scene3d.render, through the machine's render queue
    and the Cenário 3D cache) and leaves its video at the source's path (adlib.scene3d_video_path).

    Called once per build, with the MAIN edit and its words.json, before the first render stage: the
    build holds no render turn or queue seat then, so the render's own turns cannot wait behind this
    build (a seat held between two render stages would block a younger long job: BuildTurns). Hooks
    reuse the same video, which reaches the last frame any version shows (scene3d_versions; every hook
    is checked like the main edit, plus scene3d_hook_check). The render's output is untrusted process
    output: its manifest must name this profile and range, its SHA-256 must match the file and ffprobe
    must count the frames."""
    done = []
    versions = scene3d_versions(ed)
    for sid, s in ed.sources.items():
        if s.kind != "scene3d" or not any(scene3d_uses(v, sid) for v in versions):
            continue
        scene = resolve_scene3d(ed, sid)
        end = 0
        for v in versions:
            if v is not ed:
                scene3d_hook_check(ed, v, sid, scene)
            if scene3d_uses(v, sid):
                end = max(end, scene3d_frames(v, sid, scene))
                _scene3d_auto_mattes(v, sid, scene)
        cmd = scene3d_command(ed, sid, end, words if words is not None and words.is_file() else None)
        media_tools.log(f"source {sid}: cena {s.scene3d['document'].name}, perfil {s.scene3d['profile']}, quadros 0-{end}")
        ad_files.adopt_old_video(s.path)
        env = dict(os.environ)
        if media_cache.root() != media_cache.DEFAULT_DIR:
            # only an explicit folder is passed on: naming the default one would turn off the old cache
            # folders in the render (media_cache.legacy_roots), and the room would miss an old matte
            env[media_cache.ENV] = str(media_cache.root())
        _run_scene3d(cmd, env)
        stem = f"{s.scene3d['document'].stem}-{s.scene3d['profile']}" + ("" if end == scene.total_frames else f"-0-{end}")
        mp4 = scene3d_render_dir(s) / f"{stem}.mp4"
        try:
            manifest = json.loads(mp4.with_suffix(".json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise RuntimeError(f"sources.{sid}: scene3d manifest unreadable next to {mp4}: {e}") from None
        prof = manifest.get("profile") or {}
        if (manifest.get("schema") != SCENE3D_RESULT_SCHEMA or prof.get("id") != s.scene3d["profile"]
                or prof.get("range") != [0, end] or Path(str(manifest.get("mp4"))).resolve() != mp4.resolve()):
            raise RuntimeError(f"sources.{sid}: the scene3d manifest {mp4.with_suffix('.json')} does not describe "
                               f"profile {s.scene3d['profile']} frames 0-{end}")
        if manifest.get("cleanPlate"):       # the room without the person's shadow and card: a working image
            raise RuntimeError(f"sources.{sid}: {mp4} é uma prancha limpa (--clean-plate), nunca fonte do anúncio")
        digest = hashlib.sha256(mp4.read_bytes()).hexdigest()
        if digest != manifest.get("sha256"):
            raise RuntimeError(f"sources.{sid}: {mp4} does not match the SHA-256 of its manifest")
        frames = ad_files.count_frames(mp4)
        if frames != end:
            raise RuntimeError(f"sources.{sid}: {mp4} has {frames} frames, expected {end}")
        current = hashlib.sha256(s.path.read_bytes()).hexdigest() if s.path.is_file() else None
        if current != digest:
            # replaced only when the pixels changed, so an unchanged room keeps the base receipt's stamp
            s.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = media_cache.temp_for(s.path)
            try:
                shutil.copyfile(mp4, tmp)
                os.replace(tmp, s.path)
            finally:
                tmp.unlink(missing_ok=True)
        write_json(s.path.with_suffix(".render.json"), {**manifest, "source": sid, "edit": str(ed.path)})
        rendered = [c.get("take") or c.get("room") for c in manifest.get("chunks", []) if not c.get("cached")]
        media_tools.log(f"source {sid}: sala -> {s.path} ({'refeitos: ' + ', '.join(rendered) if rendered else 'tudo do cache'}"
                        f"{'' if current != digest else ', vídeo igual ao anterior'})")
        done.append({"source": sid, "frames": end, "sha256": digest, "rendered": rendered,
                     "profile": s.scene3d["profile"], "credits": scene3d_credits(scene)})
    return done


def scene3d_credits(scene) -> list[dict]:
    """Credits of the CC BY assets the room shows (scene3d/library/credits.py), from the scene the build
    itself validated: never read back from the render's output, which is untrusted process output."""
    _scene3d_lib()                       # puts the repository root on sys.path
    from scene3d.library.credits import credit_entries, scene_asset_ids
    return credit_entries(scene.library, scene_asset_ids(scene))


def write_scene3d_credits(ed: adlib.Edit, delivery: Path, done: list[dict]) -> Path | None:
    """`<delivery>.creditos.txt` next to the ad when its rooms use CC BY assets (decision of the user,
    19/12/2026: the credit goes in the post's description). The file is ready to paste; publishing stays
    the user's. Deliveries get new names, so each one gets its own credits file. A delivery at N7 warns."""
    _scene3d_lib()                       # puts the repository root on sys.path
    from scene3d.library.credits import write_credits
    entries, seen = [], set()
    for d in done or []:
        for e in d.get("credits") or []:
            if e["asset"] not in seen:
                seen.add(e["asset"])
                entries.append(e)
    if not entries:
        return None
    path = write_credits(delivery.with_name(delivery.stem + ".creditos.txt"), entries)
    level = "entrega N7" if any(d.get("profile") == "N7" for d in done) else "rascunho"
    media_tools.log(f"! crédito pendente ({level}): {len(entries)} asset(s) CC BY na sala; cole {path} na descrição do post")
    return path


def scene3d_status(ed: adlib.Edit) -> list[dict]:
    """build.py --plan: what the build would do for each scene3d source, without rendering. Only the
    Cenário 3D's render knows whether its per-take cache still holds every chunk, so a source whose
    video exists is reported as «check» (the render is asked again and reuses its cache)."""
    out = []
    for sid, s in ed.sources.items():
        if s.kind != "scene3d" or not scene3d_uses(ed, sid):
            continue
        if not s.path.is_file():
            out.append({"source": sid, "status": "render", "file": str(s.path), "why": "sala ainda não renderizada"})
        else:
            out.append({"source": sid, "status": "check", "file": str(s.path),
                        "why": "o render do Cenário 3D confere o cache por take (só refaz o take que mudou)"})
    return out
