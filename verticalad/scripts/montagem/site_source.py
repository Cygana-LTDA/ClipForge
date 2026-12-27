"""Sources of kind "site": a web page recorded by renderer/site.cjs into the shared cache."""
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_files
import adlib
import media_cache
import media_tools
import module_home

SITE_TAIL = 0.5          # seconds recorded past the last frame a take shows (and 1 s past the last scroll key)


def site_uses(ed: adlib.Edit, sid: str) -> bool:
    """True when a take shows source `sid`, as its picture or as one of its takes[].layers."""
    return any(k.video_source == sid or any(ly["source"] == sid for ly in k.layers or []) for k in ed.takes)


def site_needed_seconds(ed: adlib.Edit, sid: str) -> float:
    """Seconds of the site recording the takes show: the end of every picture and of every
    takes[].layers entry taken from `sid` (a layer runs at real speed from its start for the take)."""
    end = 0.0
    for k in ed.takes:
        for ly in k.layers or []:
            if ly["source"] == sid:
                end = max(end, ly["start"] + k.frames / ed.fps)
        if k.video_source != sid:
            continue
        start = k.video_start
        if k.video_freeze:
            e = start
        elif k.video_ramp:
            e = k.video_ramp["end"]
        else:
            e = start + k.frames / ed.fps
        end = max(end, e)
    return end


def site_spec(ed: adlib.Edit, sid: str) -> dict:
    s = ed.sources[sid]
    last_key = max(float(k["t"]) for k in s.site["scroll"])
    duration = float(math.ceil(max(last_key + 1.0, site_needed_seconds(ed, sid) + SITE_TAIL)))
    return {**s.site, "out": s.path.name, "duration": duration, "fps": ed.fps, "overwrite": True}


def ensure_sites(ed: adlib.Edit) -> None:
    """sources.<id>.kind "site": records every site the takes show with renderer/site.cjs into the
    shared media cache (adlib.site_video_path), before the stages that read it (base cuts the plate
    from the video, overlay hands its scroll.json to the page). site.cjs skips a recording whose spec,
    duration and local files did not change; another build recording it is waited for."""
    renderer = module_home.MODULE_DIR / "renderer"
    site_js = renderer / "site.cjs"
    for sid, s in ed.sources.items():
        if s.kind != "site" or not site_uses(ed, sid):
            continue
        # sets NODE_PATH in a git worktree, for the node children below (`hash`, in site_status, loads no module)
        if not module_home.renderer_ready(renderer):
            raise RuntimeError(f"sources.{sid}: {module_home.renderer_missing(renderer)}")
        s.path.parent.mkdir(parents=True, exist_ok=True)
        ad_files.adopt_old_video(s.path, ".scroll.json")
        spec_file = s.path.with_suffix(".spec.json")
        tmp = spec_file.with_name(f"{spec_file.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(site_spec(ed, sid), ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, spec_file)
        for attempt in range(2):
            r = subprocess.run(["node", str(site_js), "scroll", str(spec_file)], capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            if r.returncode == 2 and attempt == 0:          # another build is recording it: wait, then check again
                media_tools.log(f"source {sid}: site em gravação por outro build; aguardando")
                subprocess.run(["node", str(site_js), "wait", str(site_scroll_json(s.path)), "--timeout", "900"],
                               capture_output=True, text=True)
                continue
            break
        if r.returncode != 0:
            raise RuntimeError(f"sources.{sid}: site.cjs scroll failed ({r.returncode}): {(r.stderr or r.stdout)[-800:]}")
        media_tools.log(f"source {sid}: site {s.site['url']} -> {s.path} ({r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ''})")


def site_scroll_json(video: Path) -> Path:
    return video.with_name(video.stem + ".scroll.json")


def site_status(ed: adlib.Edit) -> list[dict]:
    """build.py --plan: whether ensure_sites would record each site the takes show, by the same test
    as site.cjs scroll (spec hash from `site.cjs hash`, frame count, video size, local files)."""
    import hashlib
    import tempfile
    out = []
    site_js = module_home.MODULE_DIR / "renderer" / "site.cjs"
    for sid, s in ed.sources.items():
        if s.kind != "site" or not site_uses(ed, sid):
            continue
        video = s.path if s.path.is_file() else media_cache.lookup(Path("site") / s.path.name)   # adopt_old_video
        spec, sj = site_spec(ed, sid), site_scroll_json(video)
        item = {"source": sid, "status": "record", "file": str(video)}
        out.append(item)
        if not (video.is_file() and sj.is_file()) or s.path.with_name(s.path.name + ".part").exists():
            item["why"] = "rolagem ainda não gravada"
            continue
        try:
            doc = json.loads(sj.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            item["why"] = "scroll.json ilegível"
            continue
        with tempfile.TemporaryDirectory(prefix="clipforge-site-") as tmp:
            f = Path(tmp) / "spec.json"
            f.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run(["node", str(site_js), "hash", str(f)], capture_output=True, text=True)
        def changed(path: str, digest: str) -> bool:
            try:
                return hashlib.sha256(Path(path).read_bytes()).hexdigest() != digest
            except OSError:
                return True
        if r.returncode != 0 or doc.get("specHash") != r.stdout.strip():
            item["why"] = "spec ou duração mudou"
        elif doc.get("frames") != round(spec["duration"] * spec["fps"]) or (doc.get("video") or {}).get("bytes") != video.stat().st_size:
            item["why"] = "vídeo incompleto ou de outra duração"
        elif any(changed(p, h) for p, h in (doc.get("files") or {}).items()):
            item["why"] = "arquivo local da página mudou"
        else:
            item["status"], item["why"] = "reuse", "spec, duração e arquivos conferem"
    return out
