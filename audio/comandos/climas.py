"""Música de fundo gerada por código, num clima: de fábrica (tech-pulse, calm-tech, punchy) ou seu, num arquivo.
  python -m audio clima --mood tech-pulse [--bpm 122] [--key A] [--scale minor] [--duration 30 | --bars 16] [--drop-at 5] [--seed 1]
       (--out faixa.wav | --register [--dir pasta] [--id ID]) [--json]
  python -m audio clima --mood-file praia.json --duration 30 --register      o clima inteiro vai na linha «Gerador:» da nota, para refazer a faixa
  python -m audio clima --modelo punchy                                      escreve um clima de fábrica, para copiar e mudar
  python -m audio clima --from-track <id ou faixa.wav> --duration S [--drop-at S] (--out faixa.wav | --register)      a mesma faixa com outra duração
Escala e acordes à escolha: --scale 0,2,3,7,8 (semitons a partir da tônica) e --chords 0,3,0+5+8,1,4,2 (graus da escala, a partir de 0, ou notas somadas).
Clima próprio: { "name": "praia", "base": "calm-tech", "family": "calm-tech", "bpm": 104, "key": "C", "impact": 0 }. base: o clima de fábrica dos campos que
  faltarem; family, opcional: o arranjo de um clima de fábrica (sem ele, introdução, subida, virada e final); cutRange, opcional: a faixa de BPM de --cuts.
Cortes secos na batida: --duration 27 --drop-at 19.5 --cuts 19.5,24 --hit-at 24. --cuts escolhe, na faixa do clima, o BPM em que a virada e o fim caem numa linha
  de compasso e todos os cortes na batida, e diz qual foi; sem --drop-at, a virada é o primeiro corte. --hit-at, repetível, põe um acento nesse segundo.
Sai um WAV estéreo de 48 kHz e 24 bits e, ao lado, «<id> - licença.txt», com o que é preciso para refazer a faixa. --register põe os dois na pasta das faixas
(Clips/_trilhas, se você não disser outra) e a faixa no catálogo. Nada é sobrescrito.
Reajuste (--from-track): os parâmetros vêm da nota da original. Se ela estava aprovada e o andamento mudou até 3%, a aprovação é herdada; senão, fica pendente.
Uma faixa gerada é candidata: ouça inteira e aprove antes de usar numa entrega. Para acertar a duração e a virada com um anúncio: verticalad/scripts/trilha/generate_track.py."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from audio.acervo.catalogo import register
from audio.acervo.geradas import INHERIT_TEMPO, approval_text, default_id, save, save_new, source_track, tempo_keeping_drops
from audio.compor.climas import BPM_HEARD, CUT_RANGE, MOODS, SCALES, bpm_for_cuts, load_mood_file, off_beat, render

NOMES = ("clima",)
FOLDER = Path(__file__).resolve().parents[2] / "Clips" / "_trilhas"


def print_mood(names: list[str]) -> int:
    if len(names) != 1 or names[0] not in MOODS:
        print(f"erro: --modelo leva um clima de fábrica: {', '.join(sorted(MOODS))}", file=sys.stderr)
        return 2
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    fields = {k: v for k, v in MOODS[names[0]].items() if k != "title"}
    print(json.dumps({"name": "meu-clima", "base": names[0], "cutRange": CUT_RANGE[names[0]], **fields}, ensure_ascii=False, indent=1))
    return 0


def main(argv=None, folder: Path | None = None, fit=None) -> int:
    """`folder`: where the tracks are, without --dir. `fit(drop_on, inherited)`: the (duration, drop time, anchor) of a video the track is made
    for, from who knows the video (verticalad/scripts/trilha/generate_track.py)."""
    argv = sys.argv[1:] if argv is None else argv
    argv = argv[1:] if argv[:1] == [*NOMES] else argv
    if argv[:1] == ["--modelo"]:
        return print_mood(argv[1:])
    folder = folder or FOLDER
    ap = argparse.ArgumentParser(prog="python -m audio clima", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mood", choices=sorted(MOODS), help="required unless --mood-file or --from-track")
    ap.add_argument("--mood-file", metavar="JSON",
                    help="clima próprio: name, base (o clima de fábrica dos campos que faltam), family (opcional: o "
                         "arranjo de um clima de fábrica), cutRange e os campos que mudam, com os nomes de MOODS")
    ap.add_argument("--from-track", help="reajuste: id (in --dir) or WAV of an earlier musicgen track; mood, BPM, "
                                         "key, scale and seed come from its note, only duration and drop are new")
    ap.add_argument("--bpm", type=float, help="target tempo (default per mood; nudged with --duration)")
    ap.add_argument("--key", help="tonic, e.g. A, C#, Eb (default per mood)")
    ap.add_argument("--scale", help=f"{', '.join(sorted(SCALES))}, or your own: semitones from the tonic, like 0,2,3,7,8 (default per mood)")
    ap.add_argument("--chords", help="one chord per bar, as many as you like: scale degrees from 0 (the tonic), or notes in "
                                     "semitones from the tonic joined by +, like 0,3,0+5+8,1 (default per mood)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--duration", type=float, help="seconds (default 30); the end falls on a bar line")
    g.add_argument("--bars", type=int, help="length in bars at the exact --bpm")
    ap.add_argument("--drop-at", type=float, help="second of the drop (default 5)")
    ap.add_argument("--seed", type=int, help="default 1")
    ap.add_argument("--drop-on", help="anchor of the drop in a vertical ad, only written to the note (default the original's, with "
                                      "--from-track); verticalad/scripts/trilha/generate_track.py also fits the drop to it")
    out = ap.add_mutually_exclusive_group(required=True)
    out.add_argument("--out", help="WAV path (the licence note is written beside it)")
    out.add_argument("--register", action="store_true", help="write into the track folder and add it to catalogo.json")
    ap.add_argument("--dir", help="track folder for --register (default Clips/_trilhas)")
    ap.add_argument("--id", help="track id / file stem for --register (default musicgen-<mood>-<bpm>bpm-<key>-s<seed>-<dur>s)")
    ap.add_argument("--json", action="store_true", help="print a JSON summary line")
    ap.add_argument("--hit-at", type=float, action="append", metavar="S",
                    help="acento extra (bumbo, prato, palma e impacto) neste segundo, além da virada; repetível "
                         "(ex.: o corte do fecho de um carrossel)")
    ap.add_argument("--cuts", metavar="S,S,...",
                    help="cortes secos que precisam cair na batida: escolhe o BPM na faixa do mood (CUT_RANGE) e "
                         "imprime a escolha; precisa de --duration; sem --drop-at, a virada é o primeiro corte")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    duration, drop_at = args.duration, args.drop_at
    derived = own_mood = None
    if args.mood_file:
        if args.mood:
            ap.error("--mood-file already names the mood: drop --mood")
        try:
            name, own_mood = load_mood_file(Path(args.mood_file))
        except (OSError, ValueError) as e:
            print(f"error: {args.mood_file}: {e}", file=sys.stderr)
            return 2
        if not args.from_track:
            args.mood = name
    if args.from_track:
        given = [f"--{n}" for n in ("mood", "bpm", "key", "scale", "chords", "seed") if getattr(args, n) is not None]
        if given:
            ap.error(f"--from-track takes the parameters from the original's note: drop {', '.join(given)}")
        if args.bars or (duration is None and not fit):
            ap.error("--from-track needs the new length: --duration S, or the edit of a vertical ad (generate_track.py)")
        try:
            derived = source_track(args.from_track, Path(args.dir).resolve() if args.dir else folder)
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        # a changed mood is another sound: the readjusted track would inherit an approval that is not its own
        if derived["moodFile"] != own_mood:
            print(f"error: --mood-file is not the mood of {derived['id']}; the note's 'Gerador:' line has the JSON it was made with"
                  if derived["moodFile"] else f"error: {derived['id']} uses a factory mood: drop --mood-file", file=sys.stderr)
            return 2
        args.mood, args.bpm, args.key, args.scale, args.seed = (derived[k] for k in ("mood", "bpm", "key", "scale", "seed"))
        args.chords = derived.get("chords")
        if drop_at is None and not fit:
            drop_at = derived["dropAt"]
        print(f"reajuste de {derived['id']}: {derived['mood']}, {derived['bpm']} BPM, {derived['key']} {derived['scale']}, "
              f"seed {derived['seed']}; {'aprovada' if derived['approved'] else 'ainda sem aprovação'}", file=sys.stderr)
    elif args.mood is None:
        ap.error("--mood is required (or --mood-file, --from-track)")
    if args.seed is None:
        args.seed = 1
    # the anchor of the drop goes into the note ("Âncora da virada:"), for music.py apply
    anchor = args.drop_on or (derived or {}).get("dropOn")
    if fit:
        if args.bars or duration is not None or drop_at is not None:
            ap.error("the edit sets duration and drop: do not pass --duration/--bars/--drop-at")
        try:
            duration, drop_at, anchor = fit(args.drop_on, (derived or {}).get("dropOn"))
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        print(f"edit: {duration:.3f} s, drop on {anchor} at {drop_at:.3f} s", file=sys.stderr)
    if derived and (args.cuts is not None or args.hit_at):
        ap.error("--from-track keeps the original's sound: drop --cuts/--hit-at")
    cuts = None
    if args.cuts is not None:
        if fit or args.bars:
            ap.error("--cuts picks the tempo from --duration: do not pass --bars nor the edit of a video")
        if duration is None:
            ap.error("--cuts needs --duration")
        try:
            cuts = sorted(float(c) for c in args.cuts.split(",") if c.strip())
        except ValueError:
            ap.error(f"--cuts {args.cuts!r}: use seconds separated by commas, e.g. 19.5,24")
        if not cuts:
            ap.error("--cuts is empty")
        if drop_at is None:
            drop_at = cuts[0]
        lo, hi = CUT_RANGE[args.mood]
        try:
            chosen, fits = bpm_for_cuts(duration, drop_at, cuts, lo, hi, args.bpm or MOODS[args.mood]["bpm"])
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        others = [f"{b:g}" for b in fits if b != chosen]
        print(f"--cuts {', '.join(f'{c:g}' for c in cuts)} s: BPM {chosen:g} (compasso {240 / chosen:g} s, virada "
              f"{drop_at:g} s, fim {duration:g} s; faixa {lo:g}-{hi:g} do {args.mood}"
              f"{'; também servem ' + ', '.join(others) if others else ''})", file=sys.stderr)
        args.bpm = chosen
    try:
        x, info = render(args.mood, bpm=args.bpm, key=args.key, scale=args.scale, chords=args.chords, seed=args.seed,
                         duration=duration, bars=args.bars, drop_at=5.0 if drop_at is None else drop_at,
                         hits=args.hit_at)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if own_mood:
        info["moodFile"] = own_mood
    if cuts:
        info["cuts"] = [round(c, 6) for c in cuts]
    if not BPM_HEARD[0] <= info["bpm"] <= BPM_HEARD[1]:
        print(f"aviso: {info['bpm']:g} BPM fica fora de {BPM_HEARD[0]} a {BPM_HEARD[1]}, a faixa em que os arranjos foram ouvidos; "
              "ouça com atenção", file=sys.stderr)
    if info.get("chordsNotPlayed"):
        print(f"aviso: a faixa é curta para a sequência: {info['chordsNotPlayed']} dos {len(info['progression'])} acordes não tocam",
              file=sys.stderr)
    for t, dist in off_beat(info.get("hits", []), info):
        print(f"aviso: o acento em {t:g} s fica a {1000 * dist:.0f} ms da batida mais próxima "
              f"(BPM {info['bpm']}, virada {info['dropAt']:g} s); use --cuts para alinhar", file=sys.stderr)
    if derived:
        info["derivedFrom"] = derived["id"]
    if anchor:
        info["dropOn"] = anchor
    program = Path(sys.argv[0]).name
    command = " ".join(["python -m audio" if program == "__main__.py" else program, *(a if " " not in a else f'"{a}"' for a in sys.argv[1:])])
    if args.register:
        folder = Path(args.dir).resolve() if args.dir else folder
        if not folder.is_dir():
            print(f"error: track folder not found: {folder}", file=sys.stderr)
            return 2
        wav = folder / f"{args.id or default_id(info)}.wav"
    else:
        wav = Path(args.out).resolve()
        if wav.suffix.lower() != ".wav":
            print("error: --out must end in .wav", file=sys.stderr)
            return 2
        wav.parent.mkdir(parents=True, exist_ok=True)
    try:
        if derived:
            wav, note = save_new(x, info, wav, command, derived)
        else:
            note = save(x, info, wav, command)
    except FileExistsError as e:
        print(f"error: {e} already exists; generated tracks never overwrite files (pick --id/--seed)", file=sys.stderr)
        return 2
    peak = float(np.abs(x).max())
    print(f"wrote {wav} ({info['duration']:.3f} s, {info['bpm']} BPM, {info['key']}, drop {info['dropAt']:.3f} s, "
          f"outro {info['outroAt']:.3f} s, peak {20 * np.log10(peak + 1e-12):.2f} dBFS) + {note.name}", file=sys.stderr)
    if args.register:
        register(folder, [wav])
    if derived:
        print(f"Aprovação: {approval_text(derived, info)}", file=sys.stderr)
        hint = tempo_keeping_drops(derived["bpm"], info["duration"], info["dropAt"])
        if abs(info["bpm"] / derived["bpm"] - 1) > INHERIT_TEMPO and hint:
            print(f"para manter {derived['bpm']} BPM (e herdar a aprovação) com {info['duration']:.3f} s: "
                  f"--drop-at {' ou '.join(f'{d:.3f}' for d in hint)}", file=sys.stderr)
    if args.json:
        print(json.dumps({"file": str(wav), "licenseNote": str(note), "id": wav.stem, **info}, ensure_ascii=False), flush=True)
    print("ouça a faixa inteira antes de usar: uma faixa gerada só entra numa entrega depois da aprovação do usuário", file=sys.stderr)
    return 0
