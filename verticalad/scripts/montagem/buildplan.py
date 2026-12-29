"""build.py --plan: what a build would redo, and why, before running it (brief section 2).

The plan computes the same receipts and cache keys the stages use (build.py), without rendering or
transcribing, without a render turn or a Whisper turn, and writes only <work>/.build-cache/plan.json.

The words and overlay stages have no receipt: they always run and are cheap when Whisper is cached.
To key the later stages exactly as the build will, the plan runs both dry in a temp folder of the
system: the words stage from the cached words and 16 kHz audio only, the overlay stage into a copy
of the current overlay folder. What only an earlier stage can tell is reported as "depende de X"
instead of being guessed: the timing of a take that still needs Whisper (audio anchors, overlay,
frames), the bytes of a plate still to be encoded (its --blocks base block), the UI PNGs of a frames
render (the --blocks compose blocks and how many frames frames.js copies by signature).

Times: build.py records in <work>/.build-cache/times.json how long the last rebuild of base, audio,
frames and compose took; the estimate scales it by the frame count. Whisper has no time basis.
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_delivery
import ad_sound
import ad_timing
import adlib
import audio
import base_stage
import build_stages
import cached_blocks
import compose_stage
import final_video
import overlay_folder
import scene3d_source
import site_source
import take_plates
import take_speech
import ui_frames
import words_stage
from media import media_cache, media_tools
from media.keys import file_stamp
from media.safe_write import write_json

PLAN_FILE = "plan.json"
PLAN_VERSION = 1
ACTION = {"run": "roda", "reuse": "reaproveita", "redo": "refaz", "depends": "depende",
          "check": "confere no build"}   # check: a scene3d room, whose per-take cache only its render knows
STATUS = {"shared": "cache compartilhado", "legacy": "cache antigo da pasta", "planned": "feito antes neste build",
          "whisper": "Whisper", "encode": "codificar", "extract": "extrair", "none": "sem fala",
          "reuse": "reaproveitado", "depends": "depende"}


@contextlib.contextmanager
def quiet():
    """The dry stages log as in a build; the plan prints only its own summary."""
    with contextlib.redirect_stdout(io.StringIO()):
        yield


def receipt_why(receipt, inputs: str) -> str:
    try:
        saved = json.loads(receipt.path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return "sem recibo (primeira vez nesta pasta ou etapa interrompida)"
    if not isinstance(saved, dict) or saved.get("key") != receipt.key:
        return f"entradas mudaram ({inputs})"
    return "arquivos de saída mudaram ou sumiram"


class Plan:
    def __init__(self, root: Path, args, stages: list[str]):
        self.root = root
        self.args = args
        self.stages = stages
        self.cache = root / "cache"
        self.blocks = bool(getattr(args, "blocks", False))
        # entries this build would make before a later version needs them (hooks share the body)
        self.planned_words: dict[Path, str] = {}
        self.planned_plates: dict[Path, str] = {}
        self.planned_sources: set[str] = set()     # sources with a plate this build would encode
        self.planned_blocks: dict[Path, str] = {}
        self.planned_frames: set[Path] = set()
        self.rng_known = True          # sfx are synthesised in sequence across versions

    # ------------------------------------------------------------------ words / overlay

    def words(self, ed: adlib.Edit, v: str, tmp: Path) -> tuple[dict, str | None]:
        """(plan item, None when the dry run wrote tmp/timing.js and captions.js, else why not)."""
        d = ed.data
        hot, lang = d.get("hotwords", ""), d.get("language", "pt")
        takes, whisper = [], []
        for k in ed.takes:
            if k.audio != "voice":
                takes.append({"take": k.id, "status": "none", "why": f"sem fala ({k.audio})"})
                continue
            words, status = take_speech.lookup_words(k, hot, lang, self.cache, promote=False)
            if words is not None:
                takes.append({"take": k.id, "status": status})
                continue
            entry, meta = take_speech.shared_words(k, hot, lang)
            if entry in self.planned_words:
                takes.append({"take": k.id, "status": "planned", "why": f"transcrita antes neste build ({self.planned_words[entry]})"})
            else:
                self.planned_words[entry] = v
                takes.append({"take": k.id, "status": "whisper",
                              "why": take_speech.words_reason(k, entry, meta)})
            whisper.append(k.id)
        item = {"action": "run", "why": "etapa sem recibo: reescreve timing.js e captions.js a cada build",
                "takes": takes, "whisper": [t["take"] for t in takes if t["status"] == "whisper"]}
        if whisper:
            return item, f"words (Whisper em {', '.join(whisper)})"
        pcm = {}
        for k in ed.takes:
            if k.audio == "voice":
                pcm[k.id], _ = take_speech.cached_take_pcm(k, audio.SR_FALA, self.cache)
        missing = [kid for kid, f in pcm.items() if f is None]
        if missing:
            return item, f"words (áudio 16 kHz fora do cache: {', '.join(missing)})"
        try:
            with quiet():
                words_stage.write_words(ed, tmp, self.cache, take_wav=lambda k: pcm[k.id],
                                        take_words=lambda k, a: take_speech.lookup_words(k, hot, lang, self.cache, promote=False)[0])
        except Exception as e:  # the build would stop here too: say so instead of planning past it
            item["error"] = f"a etapa words falharia: {e}"
            return item, "words (a etapa falharia)"
        return item, None

    def overlay(self, ed: adlib.Edit, work: Path, timing_dir: Path | None, tmp: Path,
                words_dep: str | None) -> tuple[dict, Path | None, str | None]:
        """(plan item, overlay folder the frames receipt would key, or None and why)."""
        item = {"action": "run", "why": "etapa sem recibo: monta a pasta overlay a cada build"}
        if timing_dir is None:
            item["dependsOn"] = words_dep
            return item, None, words_dep
        dry = tmp / "overlay-work"
        dry.mkdir()
        # a copy of the current folder: the stage writes over it and leaves extra files in place
        if (work / "overlay").is_dir():
            shutil.copytree(work / "overlay", dry / "overlay")
        for name in ("timing.js", "captions.js"):
            shutil.copy2(timing_dir / name, dry / name)
        try:
            with quiet():
                overlay_folder.stage_overlay(ed, dry, fit_captions=False)
        except Exception as e:
            item["error"] = f"a etapa overlay falharia: {e}"
            return item, None, "overlay (a etapa falharia)"
        if (ed.data.get("captions") or {}).get("fitSafe") is True:
            dep = "overlay (captions.fitSafe mede as legendas no navegador)"
            item["dependsOn"] = dep
            return item, None, dep
        return item, dry / "overlay", None

    # ------------------------------------------------------------------ base

    def base(self, ed: adlib.Edit, v: str, work: Path) -> tuple[dict, list[dict] | None]:
        """(plan item, base segments for the compose blocks: keys None where still unknown)."""
        receipt = base_stage.base_receipt(ed, work, self.blocks)
        manifest = cached_blocks.load_base_blocks(ed, work) if self.blocks else None
        matches = receipt.matches()
        if matches and (not self.blocks or manifest is not None):
            return {"action": "reuse", "why": "recibo confere"}, manifest
        why = ("blocos da base fora do cache" if matches else
               receipt_why(receipt, "fontes, cortes, enquadramento, cor, redact, camadas ou ffmpeg"))
        plates, files = [], {}
        with quiet():
            jobs = list(take_plates.plate_jobs(ed, work, set(range(len(ed.takes)))))
        for i, k, src, key_args, _ in jobs:
            cid, cached, legacy = take_plates.plate_paths(src, key_args, self.cache)
            files[i] = None
            if media_cache.has_file(cached):
                plates.append({"take": k.id, "status": "shared"})
                files[i] = cached
            elif file_stamp(legacy) is not None:
                plates.append({"take": k.id, "status": "legacy"})
                files[i] = legacy
            elif cached in self.planned_plates:
                plates.append({"take": k.id, "status": "planned", "why": f"codificada antes neste build ({self.planned_plates[cached]})"})
            else:
                self.planned_plates[cached] = v
                # as in build_plates, which asks after the earlier plates of the build were published
                reason = "corte, enquadramento ou cor novos" if cid in self.planned_sources else take_plates.plate_miss_reason(cid)
                self.planned_sources.add(cid)
                plates.append({"take": k.id, "status": "encode", "why": reason})
        item = {"action": "redo", "why": why, "plates": plates}
        if not self.blocks:
            return item, None
        folder = cached_blocks.blocks_folder(work, self.cache, create=False)
        segments, blocks = [], []
        for seg, start, n in cached_blocks.base_segments(ed):
            if n == 0:
                continue
            label = cached_blocks.segment_label(ed, seg)
            key = path = None
            if isinstance(seg, int) and files[seg] is None:
                blocks.append({"segment": label, "frames": n, "status": "depends",
                               "dependsOn": f"base (placa {label} ainda a codificar)"})
            else:
                _, _, key = cached_blocks.base_block(ed, seg, n, files[seg] if isinstance(seg, int) else None)
                path = folder / f"base-{key}.mp4"
                if cached_blocks.cached_block(path, n) is not None:
                    blocks.append({"segment": label, "frames": n, "status": "reuse"})
                elif path in self.planned_blocks:
                    blocks.append({"segment": label, "frames": n, "status": "planned"})
                else:
                    self.planned_blocks[path] = v
                    blocks.append({"segment": label, "frames": n, "status": "encode"})
            segments.append({"segment": label, "start": start, "frames": n, "key": key,
                             "file": str(path) if path else None})
        item["blocks"] = blocks
        return item, segments

    # ------------------------------------------------------------------ audio / frames / compose

    def audio(self, ed: adlib.Edit, work: Path, timing_dep: str | None) -> dict:
        if timing_dep is not None or not self.rng_known:
            # effects are synthesised in sequence over the versions: a version the plan cannot
            # key also hides the sample hashes of the next ones
            self.rng_known = False
            return {"action": "depends", "dependsOn": timing_dep or "audio de uma versão anterior (efeitos em sequência)"}
        with quiet():
            *_, receipt = ad_sound.audio_inputs(ed, work, self.cache)
        if receipt.matches():
            return {"action": "reuse", "why": "recibo confere"}
        pcm = []
        for k in ed.takes:
            _, status = take_speech.cached_take_pcm(k, 48000, self.cache)
            pcm.append({"take": k.id, "status": status or "extract"})
        return {"action": "redo", "why": receipt_why(receipt, "cortes, âncoras, trilha, efeitos ou mix"), "pcm": pcm}

    def frames(self, ed: adlib.Edit, v: str, work: Path, overlay_dir: Path | None, dep: str | None) -> dict:
        total = ed.total_frames
        if overlay_dir is None:
            return {"action": "depends", "dependsOn": dep, "frames": total}
        receipt = ui_frames.frames_receipt(ed, work, overlay=overlay_dir)
        complete = len(list((work / "ov").glob("o_*.png"))) == total
        if complete and receipt.matches():
            return {"action": "reuse", "why": "recibo confere", "frames": total}
        why = receipt_why(receipt, "pasta overlay, renderizador, node ou navegador") if complete or not receipt.path.is_file() \
            else "quadros ausentes em ov/"
        item = {"action": "redo", "why": why, "frames": total}
        reuse = self.root if v != "main" else (work if self.blocks else None)
        if reuse is not None and (((reuse / "frames-sigs.json").is_file() and (reuse / "ov").is_dir())
                                  or reuse in self.planned_frames):
            item["reuseFrom"] = str(reuse / "ov")
            item["reuseDependsOn"] = "frames (frames.js compara as assinaturas de cada quadro no navegador)"
        self.planned_frames.add(work)
        return item

    def compose(self, ed: adlib.Edit, v: str, work: Path, timing: dict | None, timing_dep: str | None,
                base: dict | None, segments: list[dict] | None, frames: dict | None) -> dict:
        out, _ = ad_delivery.output_paths(ed, self.args.output, self.args.cover_output)
        item = {"output": str(out), "remux": True}
        warnings = ad_delivery.old_delivery_warnings(ed, self.args.output, self.args.cover_output)
        if warnings:
            item["warnings"] = warnings
        if out.exists() and not self.args.overwrite:
            item["error"] = "a entrega já existe: o compose para; dê outro nome ou passe --overwrite"
        if timing is None:
            return {**item, "action": "depends", "dependsOn": timing_dep}
        if base is not None and base["action"] == "depends":
            return {**item, "action": "depends", "dependsOn": base["dependsOn"]}
        base_redo = base is not None and base["action"] == "redo"
        frames_action = frames["action"] if frames is not None else "reuse"
        if self.blocks:
            if base is None or base["action"] == "reuse":
                segments = cached_blocks.load_base_blocks(ed, work)
            if segments is None:
                item["note"] = "base.mp4 não foi montada por blocos para esta edição: codificação única"
            else:
                return {**item, **self.compose_blocks(ed, v, work, timing, segments, frames_action, frames)}
        if base_redo:
            return {**item, "action": "redo", "why": "base.mp4 será refeita"}
        if frames_action == "redo":
            return {**item, "action": "redo", "why": "os quadros de interface serão refeitos"}
        if frames_action == "depends":
            return {**item, "action": "depends", "dependsOn": frames["dependsOn"]}
        receipt = compose_stage.compose_receipt(ed, work, timing, None)
        if receipt.matches():
            return {**item, "action": "reuse", "why": "recibo confere: só o remux da entrega"}
        return {**item, "action": "redo", "why": receipt_why(receipt, "base.mp4, quadros de interface, glitch ou ffmpeg")}

    def compose_blocks(self, ed, v, work, timing, segments, frames_action, frames) -> dict:
        digests = None
        if frames_action == "reuse":
            names = [work / "ov" / f"o_{i:04d}.png" for i in range(ed.total_frames)]
            if all(p.is_file() for p in names):
                with ThreadPoolExecutor(max_workers=8) as pool:
                    digests = list(pool.map(cached_blocks.file_digest, names))
        plan = final_video.compose_blocks(ed, segments, digests, timing, cached_blocks.blocks_folder(work, self.cache, create=False))
        blocks, keys_known = [], True
        for b in plan:
            n = b["f1"] - b["f0"]
            entry = {"block": b["label"], "frames": [b["f0"], b["f1"] - 1]}
            if b["key"] is None:
                keys_known = False
                seg = next(s for s in segments if s["start"] <= b["f0"] < s["start"] + s["frames"])
                entry.update(status="depends", dependsOn=(f"base (bloco {seg['segment']})" if seg["key"] is None else
                                                          (frames or {}).get("dependsOn") or "frames (quadros de interface a renderizar)"))
            elif cached_blocks.cached_block(b["file"], n) is not None:
                entry["status"] = "reuse"
            elif b["file"] in self.planned_blocks:
                entry["status"] = "planned"
            else:
                self.planned_blocks[b["file"]] = v
                entry["status"] = "encode"
            blocks.append(entry)
        statuses = {e["status"] for e in blocks}
        if "encode" in statuses:
            out = {"action": "redo", "why": "blocos a recodificar"}
        elif not keys_known:
            out = {"action": "depends", "dependsOn": next(e["dependsOn"] for e in blocks if e["status"] == "depends")}
        elif compose_stage.compose_receipt(ed, work, timing, plan).matches():
            out = {"action": "reuse", "why": "recibo confere: só o remux da entrega"}
        else:
            out = {"action": "redo", "why": "todos os blocos em cache: só a junção"}
        return {**out, "blocks": blocks}

    # ------------------------------------------------------------------ versions

    def version(self, ed: adlib.Edit, v: str, work: Path, tmp: Path) -> dict:
        tmp.mkdir(parents=True)
        st = self.stages
        out: dict = {}
        timing_dir, timing_dep = None, None
        if "words" in st:
            out["words"], timing_dep = self.words(ed, v, tmp)
            timing_dir = tmp if timing_dep is None else None
        elif (work / "timing.js").is_file() and (work / "captions.js").is_file():
            timing_dir = work
        else:
            timing_dep = "words (timing.js ausente nesta pasta)"
        overlay_dir, overlay_dep = None, None
        # sources.<id>.kind "site": ensure_sites records them before overlay and base read the video and
        # its scroll.json; a recording to make leaves both depending on it
        sites = site_source.site_status(ed) if set(st) & {"overlay", "base", "frames", "compose"} else []
        site_dep = None
        if sites:
            todo = [x for x in sites if x["status"] == "record"]
            out["sites"] = {"action": "redo" if todo else "reuse", "sites": sites,
                            "why": "; ".join(f"{x['source']}: {x['why']}" for x in todo or sites)}
            if todo:
                site_dep = f"site ({', '.join(x['source'] for x in todo)} a gravar)"
        if site_dep and "overlay" in st:
            out["overlay"], overlay_dep = {"action": "depends", "dependsOn": site_dep}, site_dep
        elif "overlay" in st:
            out["overlay"], overlay_dir, overlay_dep = self.overlay(ed, work, timing_dir, tmp, timing_dep)
        elif (work / "overlay").is_dir():
            overlay_dir = work / "overlay"
        else:
            overlay_dep = "overlay (pasta ausente)"
        # sources.<id>.kind "scene3d": scene3d_source.ensure_scene3d asks the Cenário 3D render before the first
        # render stage of the run (base, frames or compose); only that render knows its per-take cache, so
        # an existing room video is a «check», a missing one a render base depends on
        scenes = scene3d_source.scene3d_status(ed) if build_stages.RENDER_STAGES.intersection(st) else []
        if scenes:
            todo = [x for x in scenes if x["status"] == "render"]
            out["scene3d"] = {"action": "redo" if todo else "check", "scenes": scenes,
                              "why": "; ".join(f"{x['source']}: {x['why']}" for x in scenes)}
            if todo and not site_dep:
                site_dep = f"scene3d ({', '.join(x['source'] for x in todo)} a renderizar)"
        timing = ad_timing.load_timing(ed, timing_dir) if timing_dir is not None else None
        base = segments = frames = None
        if "base" in st and site_dep:
            out["base"] = base = {"action": "depends", "dependsOn": site_dep}
        elif "base" in st:
            out["base"], segments = self.base(ed, v, work)
            base = out["base"]
        if "audio" in st:
            out["audio"] = self.audio(ed, work, timing_dep)
        if "frames" in st:
            out["frames"] = frames = self.frames(ed, v, work, overlay_dir, overlay_dep)
        if "compose" in st:
            out["compose"] = self.compose(ed, v, work, timing, timing_dep, base, segments, frames)
        refused = build_stages.synthetic_refusal(ed, timing_dir or work, st, bool(getattr(self.args, "allow_synthetic_words", False)))
        if refused:
            out[next(s for s in ("compose", "frames", "base") if s in out)]["error"] = refused
        return {"version": v, "work": str(work), "stages": out, "estimate": estimate(work, ed, out)}


def estimate(work: Path, ed: adlib.Edit, stages: dict) -> dict:
    """Rough seconds from the last rebuild of each stage in this folder, scaled by the frame count."""
    try:
        times = json.loads((work / ".build-cache" / build_stages.TIMES_FILE).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        times = {}
    if not isinstance(times, dict):
        times = {}
    redo, maybe, missing = {}, {}, []
    for st, item in stages.items():
        if st not in build_stages.TIMED_STAGES or item.get("action") not in ("redo", "depends"):
            continue
        t = times.get(st)
        if not isinstance(t, dict) or not t.get("seconds") or not t.get("frames"):
            missing.append(st)
            continue
        seconds = round(float(t["seconds"]) * ed.total_frames / int(t["frames"]), 1)
        (redo if item["action"] == "redo" else maybe)[st] = seconds
    return {"seconds": round(sum(redo.values()), 1), "stages": redo, "ifDepends": maybe, "noBasis": missing,
            "whisperTakes": len((stages.get("words") or {}).get("whisper") or [])}


def plan_build(main_ed: adlib.Edit, root: Path, versions: list[str], stages: list[str], args) -> dict:
    plan = Plan(root, args, stages)
    doc = {"version": PLAN_VERSION, "edit": str(Path(args.edit).resolve()), "work": str(root),
           "stages": stages, "blocks": plan.blocks, "cacheDir": str(media_cache.root()), "versions": []}
    with media_cache.read_only(), tempfile.TemporaryDirectory(prefix="clipforge-plan-") as tmp:
        for v in versions:
            ed = main_ed if v == "main" else adlib.load_edit(args.edit, hook=v)
            work = root if v == "main" else root / "hooks" / v
            doc["versions"].append(plan.version(ed, v, work, Path(tmp) / v))
    return doc


def _takes(items: list[dict]) -> str:
    return ", ".join(f"{i['take']} {STATUS[i['status']]}" + (f" ({i['why']})" if i.get("why") and i["status"] != "none" else "")
                     for i in items)


def summary(doc: dict, path: Path) -> list[str]:
    lines = [f"plano do build: nada foi renderizado nem transcrito (salvo em {path})"]
    for ver in doc["versions"]:
        lines.append(f"[{ver['version']}] {ver['work']}")
        for st, item in ver["stages"].items():
            if item["action"] == "depends":
                lines.append(f"  {st}: depende de {item['dependsOn']}")
            else:
                lines.append(f"  {st}: {ACTION[item['action']]}" + (f" ({item['why']})" if item.get("why") else ""))
            if st == "words":
                lines.append(f"    Whisper: {', '.join(item['whisper']) or 'nenhuma tomada'}; {_takes(item['takes'])}")
            if item.get("error") and st != "compose":
                lines.append(f"    ! {item['error']}")
            if item.get("dependsOn") and item["action"] == "run":
                lines.append(f"    o resultado depende de {item['dependsOn']}")
            if item.get("plates"):
                lines.append(f"    placas: {_takes(item['plates'])}")
            if item.get("blocks"):
                lines.append("    blocos: " + ", ".join(
                    f"{b.get('segment') or b.get('block')} {STATUS[b['status']]}" for b in item["blocks"]))
            if item.get("pcm"):
                lines.append(f"    áudio 48 kHz: {_takes(item['pcm'])}")
            if st == "frames" and item["action"] in ("redo", "depends"):
                reuse = f"; reaproveita por assinatura os quadros iguais de {item['reuseFrom']}: quantos depende de frames" \
                    if item.get("reuseFrom") else ""
                lines.append(f"    {item['frames']} quadros de interface{reuse}")
            if st == "compose":
                if item.get("note"):
                    lines.append(f"    {item['note']}")
                if item.get("error"):
                    lines.append(f"    ! {item['error']}")
                lines += [f"    ! {w}" for w in item.get("warnings", [])]
                lines.append(f"    remux da entrega: {item['output']}")
        est = ver["estimate"]
        parts = [f"{st} ~{s:.0f} s" for st, s in est["stages"].items()]
        text = f"  estimativa: ~{est['seconds']:.0f} s" + (f" ({', '.join(parts)})" if parts else "")
        if est["ifDepends"]:
            text += "; se as etapas pendentes refizerem: + " + ", ".join(f"{st} ~{s:.0f} s" for st, s in est["ifDepends"].items())
        if est["noBasis"]:
            text += f"; sem base de tempo: {', '.join(est['noBasis'])}"
        if est["whisperTakes"]:
            text += f"; mais o Whisper de {est['whisperTakes']} tomada(s), sem base de tempo"
        lines.append(text + " (última reconstrução de cada etapa nesta pasta)")
    return lines


def main(main_ed: adlib.Edit, root: Path, versions: list[str], stages: list[str], args) -> dict:
    doc = plan_build(main_ed, root, versions, stages, args)
    path = root / ".build-cache" / PLAN_FILE
    write_json(path, doc)
    for line in summary(doc, path):
        media_tools.log(line)
    return doc
