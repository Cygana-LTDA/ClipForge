"""The sound of the ad: voice (level per take + clean-up chain), music (drop on an anchor, ending splice), sound effects,
ducking and the two-pass loudness. music.py remixes with the same functions.
"""
import hashlib
import io
import json
import math
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_timing
import adlib
import media_cache
import media_tools
import sfx as sfxlib
import sfxfile
import speech
import take_speech
import track_catalog
from build_cache import StageReceipt, code_digest, file_stamp, input_key, other_code, tool_stamp
from safe_write import write_text

# Mix defaults shared by stage_audio and the stems manifest (music.py remixes with the same values).
# musicDb -11 puts the ducked music ~19-21 dB under the voice (measured on the approved voices with
# the lote track; research 2026-12-02: 18-25 dB). It was -5 (13-15 dB) until 2026-12-02; edits that
# set mix.musicDb keep their level.
MIX_DEFAULTS = {"lufs": -14, "truePeak": -1.5, "musicDb": -11, "sfxDb": -3, "duckThreshold": 0.022, "duckRatio": 4.5}


def mix_settings(d: dict) -> dict:
    """The edit's `mix` block with the defaults filled in (values keep their JSON types)."""
    return {**MIX_DEFAULTS, **(d.get("mix") or {})}


def loudness_command(path: Path) -> list[str]:
    return ["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128", "-f", "null", "-"]


def loudness(path: Path) -> float:
    r = subprocess.run(loudness_command(path), capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.findall(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", r.stderr)
    if not m:
        raise RuntimeError(f"could not measure loudness of {path}")
    return float(m[-1])


RAW_LEVEL = "volume=0.00dB"


def take_voice_gain(k: adlib.Take, wav: Path, measure=None) -> str:
    """Gain filter of one take on the voice bus. Speech is matched to -20 LUFS (the IRISAC CTA take
    was 15 dB louder than the others). B-roll is not levelled: normalising a clap or room tone to
    speech loudness would blow it up by 30 dB or more, so "ambient" keeps the raw level and "mute"
    silences the take (same duration, so the concat stays frame-exact)."""
    if k.audio == "mute":
        return "volume=0"
    if k.audio == "ambient":
        return RAW_LEVEL
    return f"volume={-20.0 - (measure or loudness)(wav):.2f}dB"


def voice_chain(sync: bool = False, rate: int = 48000) -> str:
    """The treatment of the voice bus. Two of its filters hold the sound back: afftdn two of its steps of rate // 80
    samples, and alimiter its look-ahead of 5 ms. Together, 1439 samples at 48 kHz: the voice came 30 ms after the mouth.

    `sync` (`mix.voiceSync`) gives the time back where it is lost, at any rate, and the sound is otherwise the same: silence
    after the last sample, so nothing is cut at the end, and the first samples of afftdn dropped; alimiter has its own switch.
    It is a choice because a voice that moves changes every video already made (docs/index.html#contratos)."""
    held = 2 * (rate // 80)
    before, after, limiter = (f"apad=pad_len={held},", f"atrim=start_sample={held},asetpts=PTS-STARTPTS,", ":latency=1") if sync else ("",) * 3
    return (f"{before}highpass=f=85,afftdn=nr=12:nf=-40:tn=1,{after}equalizer=f=220:t=q:w=1.0:g=-2,equalizer=f=3200:t=q:w=1.2:g=2.5,"
            "equalizer=f=9000:t=h:g=1.5,agate=threshold=0.012:ratio=2:attack=5:release=180:range=0.35,"
            f"acompressor=threshold=-20dB:ratio=3:attack=6:release=90:makeup=2,alimiter=limit=0.9:level=false{limiter}")


def voice_command(ed: adlib.Edit, takes: list[tuple[int, Path, str]], sync: bool, out: Path) -> list[str]:
    """The voice bus: the takes one after the other, each with (frames, sound, gain), between the silences of the intro and of the end card."""
    chains, ins = [], []
    for i, (frames, w, gain) in enumerate(takes):
        ins += ["-i", str(w)]
        dur = frames / ed.fps
        chains.append(f"[{i}]{gain},afade=t=in:d=0.01,afade=t=out:st={dur - 0.02:.4f}:d=0.02[t{i}]")
    n = len(takes)
    chains.append(f"anullsrc=r=48000:cl=mono,atrim=0:{ed.intro:.4f}[si]" +
                  (f";anullsrc=r=48000:cl=mono,atrim=0:{ed.end_frames / ed.fps:.4f}[se]" if ed.end_frames else ""))
    chain = voice_chain(sync)
    tail, segs = ("[se]", n + 2) if ed.end_frames else ("", n + 1)
    chains.append("[si]" + "".join(f"[t{i}]" for i in range(n)) + f"{tail}concat=n={segs}:v=0:a=1,{chain},atrim=0:{ed.total:.4f}[v]")
    return ["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(chains), "-map", "[v]", "-ar", "48000", "-c:a", "pcm_s16le", str(out)]


def silence_command(seconds: float, out: Path) -> list[str]:
    return ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{seconds:.4f}", "-c:a", "pcm_s16le", str(out)]


def music_command(track: Path, graph: str, out: Path) -> list[str]:
    return ["ffmpeg", "-v", "error", "-y", "-i", str(track), "-filter_complex", graph, "-map", "[m]", "-c:a", "pcm_s16le", str(out)]


# The digest of code_sound() when every sound on disk was made. Like base_stage.FILTERS_OF_ALWAYS: whoever changes a filter leaves it as it is,
# the key changes by itself and the sound is made again; it is only written anew when code_sound() starts to look at something that did not change,
# and only if no filter of the sound was ever changed (TODAY equal to ALWAYS in test_code_in_keys.py).
SOUND_OF_ALWAYS = "9444d41bb909095cabdb790192ba8170ed3e42be3b88bc40843365a6c048d9a0"


def code_sound() -> str:
    """What the code puts in the sound and edit.json does not choose, as drawn for invented takes: the cut, the level and the treatment of the voice,
    the mix, the final loudness and how the effects are added up. The numbers of `mix`, the graph of the track and the samples of each effect are not
    here: the key has them already."""
    where = lambda name: Path(f"<{name}>")
    mix = {"lufs": -10, "truePeak": -1, "musicDb": -5, "sfxDb": -6, "duckThreshold": 0.5, "duckRatio": 2}
    gains = [take_voice_gain(SimpleNamespace(audio=audio), where("take"), lambda _: -30.0) for audio in ("voice", "ambient", "mute")]
    drawn = [take_speech.code_wav(), loudness_command(where("take")), speech.SILENT_PEAK_DB, silence_command(10.0, where("music")),
             music_command(where("track"), "<graph>", where("music"))]
    for end_frames, sync in ((0, False), (30, True)):
        ed = SimpleNamespace(fps=30, intro=0.5, end_frames=end_frames, total=10.0)
        drawn.append(voice_command(ed, [(60, where(f"take {i}"), gain) for i, gain in enumerate(gains)], sync, where("voice")))
    ins, measured = [where("voice"), where("music"), where("sfx")], dict.fromkeys(("input_i", "input_tp", "input_lra", "input_thresh", "target_offset"), "-20.0")
    drawn += [measure_command(ins, mix, 480000), mix_command(ins, mix, 480000, measured, where("mix"))]
    effects = io.BytesIO()
    sfxlib.render([(0.0, np.array([0.5, -0.25]), 0.0), (0.001, np.array([[1.0, 2.0], [0.5, 0.25]]), 0.5)], 0.01, effects)
    return code_digest([*drawn, hashlib.sha256(effects.getvalue()).hexdigest()])


def kept_sound(work: Path) -> Path:
    """Beside the receipts: the code_sound() of the voice and of the effects of the folder. No file means the one of always."""
    return work / ".build-cache" / "sound-code.txt"


def note_sound(work: Path) -> None:
    note, code = kept_sound(work), code_sound()
    if code == SOUND_OF_ALWAYS:
        note.unlink(missing_ok=True)
    else:
        write_text(note, code)


def warn_old_sound(work: Path) -> None:
    """music.py mixes the voice and the effects of the last build. They are the ones of the delivery, so it goes on, and says that a build
    would make them another way."""
    note = kept_sound(work)
    if (note.read_text(encoding="utf-8") if note.is_file() else SOUND_OF_ALWAYS) != code_sound():
        media_tools.log("! a voz e os efeitos desta pasta foram feitos com o tratamento de antes; para usar o de agora, rode o build e troque a trilha depois")


def audio_inputs(ed: adlib.Edit, work: Path, cache: Path | None):
    """(mix, music, track, sfx events, take wavs, receipt or None) of the audio stage. The take words
    must already be loaded (anchors); build.py --plan loads them from its own words dry run."""
    d = ed.data
    mix = mix_settings(d)
    m = d.get("music")
    track = music_track(ed, m) if m else None
    effects = [(ev, adlib.resolve(ed, ev["at"]), adlib.resolve(ed, ev["until"]) if "until" in ev else None)
               for ev in d.get("sfx", [])]
    # The synth's seeded generator is shared by the build and its hooks. Generate effects on
    # a hit too, so later variants keep the same sequence as a full build.
    evs = [(t, x, float(ev.get("pan", 0))) for ev, at, until in effects
           for t, x in ([(at, sfxfile.samples(ed, ev, at, until))] if ev["type"] == "file" else sfxlib.expand(ev, at, until))]
    audio_takes = [work / f"a_{k.id}.wav" for k in ed.takes]
    receipt = None
    if cache is not None:
        # Compare resolved anchors, not the whole timing document, which also changes for text
        # and visual edits that leave the audio graph alone.
        music_inputs = [file_stamp(track["path"]), music_filter(ed, m, track)[0]] if track else None
        sfx_inputs = [[t, pan, hashlib.sha256(samples.tobytes()).hexdigest()] for t, samples, pan in evs]
        key = input_key("audio-v1", tool_stamp("ffmpeg"), ed.fps, ed.intro, ed.end_frames, ed.total,
                        [[k.id, k.frames, take_speech.take_audio_key(k)] + ([k.audio] if k.audio != "voice" else []) for k in ed.takes],
                        mix, music_inputs, sfx_inputs,
                        # only when the code makes another sound: until then every key stays as it was
                        *other_code(code_sound(), SOUND_OF_ALWAYS))
        mix_outputs = [work / f for f in ("voice.wav", "music.wav", "sfx.wav", "mix.wav")]
        receipt = StageReceipt(work, "audio", key, [*audio_takes, *mix_outputs])
    return mix, m, track, evs, audio_takes, receipt


def stage_audio(ed: adlib.Edit, work: Path, cache: Path | None = None):
    ad_timing.load_timing(ed, work)
    mix, m, track, evs, audio_takes, receipt = audio_inputs(ed, work, cache)
    if receipt is not None:
        if receipt.matches():
            if track:
                warn_music_approval(track)
            media_tools.log("audio: voz, trilha, efeitos e mix reaproveitados")
            return
        receipt.invalidate()
        media_tools.log("audio: reconstruindo voz, trilha, efeitos e mix")
    # voice: every speech take matched to -20 LUFS first (take_voice_gain)
    voices = []
    synthetic = take_speech.words_file_synthetic(work)
    for k, out in zip(ed.takes, audio_takes):
        # each take is cut from its own raw file at the same -ss as its video (stage_base), so a
        # take's voice and picture come from the same file timeline (v2: no concat offset to add)
        w = take_speech.extract_take_wav(k, out, 48000, cache)
        if k.audio == "voice" and not take_speech.has_sound(k, w, synthetic):
            media_tools.log(f"! take {k.id} sem som: nível da voz não ajustado (palavras sintéticas)")
            gain = RAW_LEVEL
        else:
            gain = take_voice_gain(k, w)
        voices.append((k.frames, w, gain))
    media_tools.run(voice_command(ed, voices, mix.get("voiceSync") is True, work / "voice.wav"))

    # music is optional: without a licensed track (e.g. the user adds music later in the publishing
    # app) render a silent music.wav so the mix keeps the same three-input graph and loudness target.
    if not m:
        media_tools.run(silence_command(ed.total, work / "music.wav"))
        media_tools.log("music: none in edit.json, silent music.wav (voice + sfx only)")
    else:
        stage_music(ed, m, work, track=track)

    # sfx
    sfxlib.render(evs, ed.total, str(work / "sfx.wav"))

    mix_tracks(work / "voice.wav", work / "music.wav", work / "sfx.wav", mix, work / "mix.wav")
    lufs = float(mix["lufs"])
    media_tools.log(f"mix.wav: {loudness(work / 'mix.wav'):.1f} LUFS (target {lufs})")
    note_sound(work)
    if receipt:
        receipt.save()


def voice_music_filter(mix: dict, inputs: tuple[str, str] = ("[0]", "[1]")) -> str:
    """The voice and ducked-music buses of mix_filter, labelled [v1] (voice, stereo) and [duck]
    (music after the sidechain). They lose their last blocks when an input ends: bus_filter is the
    one to render."""
    return (f"{inputs[0]}pan=stereo|c0=c0|c1=c0,asplit=2[v1][vsc];{inputs[1]}volume={mix['musicDb']}dB[mus];"
            f"[mus][vsc]sidechaincompress=threshold={mix['duckThreshold']}:ratio={mix['duckRatio']}:attack=25:release=400:knee=6[duck]")


def bus_filter(mix: dict, samples: int) -> str:
    """The two buses with exactly `samples` samples each, always the same ones: [voiceBus] and
    [musicBus]. The mix adds them up and review.py renders them apart to measure how far the music
    sits under the voice; loudnorm's second pass is linear, so that gap is the one of the delivery.

    When an input of sidechaincompress ends, the filter drops the blocks of the other input it still
    holds, and how many they are depends on the order FFmpeg reads the inputs: the last 0.09 to
    0.26 s of the mix came out silent in two builds of three (23/12/2026, 120 runs of the same
    files). So the voice and the music go into it with endless silence after them, and each bus is
    cut after it. The rate is pinned where the samples are counted: loudnorm, next in the graph of
    the mix, asks for 192 kHz, and FFmpeg may move that conversion up to the buses, where the same
    count is a quarter of the time."""
    cut = f"aformat=sample_rates=48000,atrim=end_sample={samples}"
    return ("[0]apad[voice];[1]apad[music];" + voice_music_filter(mix, ("[voice]", "[music]")) +
            f";[v1]{cut}[voiceBus];[duck]{cut}[musicBus]")


def mix_filter(mix: dict, samples: int | None = None) -> str:
    """Mix graph: voice (mono -> stereo) + music ducked by the voice + sfx. Inputs: 0 = voice,
    1 = music, 2 = sfx. `mix` values are formatted as given (see mix_settings).

    `samples`: exactly that many samples come out, always the same ones (bus_filter says why)."""
    if samples is None:
        return (voice_music_filter(mix) +
                f";[2]volume={mix['sfxDb']}dB[fx];[v1][duck][fx]amix=inputs=3:normalize=0")
    return (bus_filter(mix, samples) + f";[2]{fixed_length(samples)},volume={mix['sfxDb']}dB[fx];"
            "[voiceBus][musicBus][fx]amix=inputs=3:normalize=0")


def fixed_length(samples: int) -> str:
    """Audio filter: silence up to `samples`, nothing after it."""
    return f"apad=whole_len={samples},atrim=end_sample={samples}"


def wav_samples(path: Path) -> int:
    """Samples per channel of a PCM WAV (its stream duration in 1/sample_rate units)."""
    s = next(x for x in media_tools.ffprobe_json(str(path))["streams"] if x.get("codec_type") == "audio")
    return round(float(Fraction(int(s["duration_ts"])) * Fraction(s["time_base"]) * int(s["sample_rate"])))


def _measure(cmd: list[str]) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"loudnorm measurement failed ({r.returncode}):\n{r.stderr[-2000:]}")
    return r


def measure_command(ins: list[Path], mix: dict, samples: int) -> list[str]:
    """First pass of the loudness: the mix is measured and goes nowhere. `ins`: voice, music, sfx."""
    return ["ffmpeg", "-hide_banner", *[a for p in ins for a in ("-i", str(p))], "-filter_complex",
            f"{mix_filter(mix, samples)},loudnorm=I={float(mix['lufs'])}:TP={float(mix['truePeak'])}:LRA=11:print_format=json", "-f", "null", "-"]


def mix_command(ins: list[Path], mix: dict, samples: int, measured: dict | None, out: Path) -> list[str]:
    """Second pass: the mix brought to the loudness of `mix` by what the first one measured, or left as it is without it."""
    level = "" if measured is None else (
        f"loudnorm=I={float(mix['lufs'])}:TP={float(mix['truePeak'])}:LRA=11:measured_I={measured['input_i']}:measured_TP={measured['input_tp']}:measured_LRA={measured['input_lra']}"
        f":measured_thresh={measured['input_thresh']}:offset={measured['target_offset']}:linear=true,")
    return ["ffmpeg", "-v", "error", "-y", *[a for p in ins for a in ("-i", str(p))], "-filter_complex",
            f"{mix_filter(mix, samples)},{level}aresample=48000,{fixed_length(samples)}", "-c:a", "pcm_s16le", str(out)]


def mix_tracks(voice: Path, music: Path, sfx: Path, mix: dict, out: Path, *, run=None, on_measured=None) -> Path:
    """voice + music + sfx -> `out` (48 kHz s16 stereo WAV) with mix_filter and a two-pass
    loudnorm (pass 1 measures, pass 2 applies linearly) to mix["lufs"] / mix["truePeak"].

    The single implementation for stage_audio and music.py apply: a remix with a new track
    must sound like a fresh build with the same parameters, so the graph lives only here. The mix
    has exactly the length of `voice` (cut at the video's total by stage_audio), and the same
    inputs always give the same samples (tests/test_determinism.py).
    `mix` is completed with MIX_DEFAULTS. `run(cmd)` executes both FFmpeg passes and must return
    an object with text `.stderr` and raise on failure (music.py passes its cancellable runner);
    by default pass 1 uses subprocess.run and pass 2 media_tools.run. `on_measured()` is called between
    the passes (progress reporting)."""
    mix = mix_settings({"mix": mix})
    samples = wav_samples(voice)
    ins = [voice, music, sfx]
    r = (run or _measure)(measure_command(ins, mix, samples))
    j = json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    if on_measured:
        on_measured()
    if not math.isfinite(float(j["input_i"])):
        # nothing sounds (every take mute, no music, no effect): there is no loudness to bring to the
        # target, and loudnorm refuses measured_I=-inf
        media_tools.log("! mixagem sem som nenhum: volume final não ajustado")
        j = None
    (run or media_tools.run)(mix_command(ins, mix, samples, j, out))
    return out


FIT_TOLERANCE = 0.05     # s: a generated track this close to the video length was made for it (musicgen --edit)


def music_track(ed: adlib.Edit, m: dict) -> dict:
    """The track of `music` with its metadata: {path, id, generated, bpm, dropAt, outroAt, duration}.

    `music.file` is a path relative to edit.json, or a catalog id of Clips/_trilhas/catalogo.json
    (no folder, no audio extension). bpm, dropAt and outroAt written in the edit win; missing ones
    come from the catalog entry, then from the licence note (musicgen writes the exact values).
    `generated` is true when the catalog entry or the note says origin "generated" (musicgen)."""
    spec = str(m["file"])
    entry = None
    if Path(spec).suffix.lower() not in track_catalog.AUDIO_EXT and "/" not in spec and "\\" not in spec:
        cpath = track_catalog.DEFAULT_DIR / track_catalog.CATALOG_NAME
        if not cpath.exists():
            raise ValueError(f"music.file {spec!r} is a catalog id but {cpath} does not exist (run music.py scan)")
        entry = next((t for t in track_catalog.load_catalog(cpath)["tracks"] if t["id"] == spec), None)
        if entry is None:
            raise ValueError(f"music.file {spec!r} is not a track of {cpath}")
        path = track_catalog.DEFAULT_DIR / entry["file"]
    else:
        path = ed.rel(spec)
        cpath = path.parent / track_catalog.CATALOG_NAME
        if cpath.exists():
            entry = next((t for t in track_catalog.load_catalog(cpath)["tracks"] if t["id"] == path.stem), None)
    if not path.is_file():
        raise FileNotFoundError(f"music.file: {path} not found")
    from_catalog = entry is not None and "/" not in spec and "\\" not in spec and Path(spec).suffix.lower() not in track_catalog.AUDIO_EXT
    note = track_catalog.find_note(path)
    meta = track_catalog.parse_note(note.read_text(encoding="utf-8", errors="replace")) if note else {}
    entry = entry or {}
    info = {"path": path, "id": entry.get("id", path.stem),
            "generated": "generated" in (entry.get("origin"), meta.get("origin")),
            # same rule as music.py apply: the catalog wins, then the note's "Aprovação:" line
            "approved": entry.get("approved") if entry.get("approved") is not None else meta.get("approved"),
            "duration": float(media_tools.ffprobe_json(str(path))["format"]["duration"])}
    for k in ("bpm", "dropAt", "outroAt"):
        v = m.get(k)
        if v is None and k == "bpm" and not from_catalog:
            info[k] = None             # a file path keeps the historical rule: bar snapping only with music.bpm
            continue
        info[k] = float(v) if v is not None else (entry.get(k) if entry.get(k) is not None else meta.get(k))
    if info["dropAt"] is None:
        raise ValueError(f"music: no dropAt for {path.name} (write music.dropAt or run music.py scan)")
    return info


DROP_ROUNDING_S = 0.002  # dropAt is stored with 3 decimals


def music_filter(ed: adlib.Edit, m: dict, tr: dict) -> tuple[str, str]:
    """(filter_complex for input 0 = the track, log line). The track starts so its drop (dropAt)
    lands on music.dropOn. Endings:
      ending {start, at, ...}  splice the track's real ending at `at` (bar-aligned when bpm is known),
                               the approved behaviour of licensed tracks;
      ending "outro"           generated tracks: the track from outroAt is placed at
                               total - (duration - outroAt), so the final hit lands on the last frame;
                               no bar snapping and no fade (20 ms declick at the joint only);
      no ending                1 s fade-out at the end, except for a generated track whose length
                               already matches the video (musicgen --edit): it ends on its cadence.
    """
    drop_on = adlib.resolve(ed, m["dropOn"])
    start = float(tr["dropAt"]) - drop_on
    # catalogs and licence notes keep dropAt to 3 decimals, so a track generated for this very
    # anchor (musicgen --edit) can sit a fraction of a millisecond before it: that is rounding
    if start < -DROP_ROUNDING_S:
        raise ValueError("music.dropAt is earlier than the anchor: pick a later drop or an earlier anchor")
    start = max(0.0, start)
    end_cfg = m.get("ending")
    head = f"[0]atrim={start:.3f}:{start + ed.total + 1:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.06"
    if end_cfg == "outro":
        if tr.get("outroAt") is None:
            raise ValueError("music.ending \"outro\" needs outroAt (music.outroAt, the catalog or the musicgen note)")
        tail = tr["duration"] - float(tr["outroAt"])
        xf = ed.total - tail
        if xf <= drop_on:
            raise ValueError(f"music.ending outro: the outro ({tail:.2f} s) would start at {xf:.2f} s, before the drop; "
                             "use a longer video or a track with a shorter outro")
        ms = int(round(xf * 1000))
        filt = [head + f",atrim=0:{xf:.4f},afade=t=out:st={xf - 0.02:.4f}:d=0.02[m1]",
                f"[0]atrim={float(tr['outroAt']):.4f},asetpts=PTS-STARTPTS,afade=t=in:d=0.02,adelay={ms}|{ms}[m2]",
                f"[m1][m2]amix=inputs=2:normalize=0,apad,atrim=0:{ed.total:.4f},aresample=48000[m]"]
        return ";".join(filt), f"music: start {start:.2f}s, outro from track {float(tr['outroAt']):.2f}s placed at {xf:.2f}s"
    if isinstance(end_cfg, dict):
        xf = adlib.resolve(ed, end_cfg["at"])
        es = float(end_cfg["start"])
        if tr.get("bpm"):
            bar = 4 * 60 / float(tr["bpm"]); pos = start + xf
            es = pos + round((es - pos) / bar) * bar
        filt = [head + f",afade=t=out:st={xf:.3f}:d=0.55[m1]",
                f"[0]atrim={es:.3f}:{es + ed.total:.3f},asetpts=PTS-STARTPTS,volume={end_cfg.get('gainDb', 0)}dB,afade=t=in:d=0.4,"
                f"afade=t=out:st={end_cfg.get('fadeOutAfter', 3.4)}:d={end_cfg.get('fadeDur', 0.6)},adelay={int(xf * 1000)}|{int(xf * 1000)}[m2]",
                f"[m1][m2]amix=inputs=2:normalize=0,atrim=0:{ed.total:.4f},aresample=48000[m]"]
        return ";".join(filt), f"music: start {start:.2f}s, ending splice at {xf:.2f}s from track {es:.2f}s"
    fitted = tr.get("generated") and abs((tr["duration"] - start) - ed.total) <= FIT_TOLERANCE
    if fitted:
        return (head + f",apad,atrim=0:{ed.total:.4f},aresample=48000[m]",
                f"music: start {start:.2f}s, generated track fitted to the video: no fade, ends on its cadence")
    return head + f",afade=t=out:st={ed.total - 1.0:.3f}:d=1.0,atrim=0:{ed.total:.4f},aresample=48000[m]", f"music: start {start:.2f}s, 1 s fade-out"


def stage_music(ed: adlib.Edit, m: dict, work: Path, track: dict | None = None):
    # music: start so the track's drop lands on an anchor word; end on a real musical ending (a
    # spliced ending, a generated track's outro or its own cadence) instead of a fade when possible.
    tr = track if track is not None else music_track(ed, m)
    fc, msg = music_filter(ed, m, tr)
    media_tools.log(msg)
    warn_music_approval(tr)
    media_tools.run(music_command(tr["path"], fc, work / "music.wav"))


def warn_music_approval(tr: dict):
    # A generated track must be heard and approved by the user before it goes into a delivery
    # (SKILL.md step 5). The build does not refuse it (a listening render is legitimate), but it
    # must say so, like music.py apply does: the Shiva Labs 0212-v2 delivery went out silently.
    if tr["generated"] and tr.get("approved") is not True:
        media_tools.log(f"! {tr['id']}: faixa gerada por código ainda sem aprovação na nota; ouça e aprove antes de entregar")


def audio_with_reuse(ed: adlib.Edit, work: Path, cache: Path | None) -> None:
    """stage_audio + the "audio" section of the reuse report (48 kHz take audio)."""
    with media_cache.reuse_scope(work, "audio", media_tools.log):
        stage_audio(ed, work, cache)
