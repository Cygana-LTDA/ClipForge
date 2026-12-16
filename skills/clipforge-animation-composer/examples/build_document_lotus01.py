"""Writes document.json (clipforge.animation-document v2) for Lotus Squad 01 from the approved narrative, the
Whisper transcript (word indexes = temporal authority), the composer's align proposal and the project assets
in composer-state.json. Step 4 of the clipforge-animation-composer Skill, written as code so every revision is
reproducible and an adjustment by named scene is a change of one entry of SCENES below.

Usage: python build_document_lotus01.py <work-dir> [--music TRACK_ID] [--music-volume 0.18]
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
# The Skill's helper: next to this examples/ folder, or found from a copy inside the repository (e.g. artifacts/.../work/).
_SCRIPTS = next((d for d in [HERE.parent / "scripts", *(p / "skills" / "clipforge-animation-composer" / "scripts" for p in HERE.parents)]
                 if (d / "composer.py").is_file()), None)
if _SCRIPTS is None:
    sys.exit("composer.py not found: run this from the repository (skills/clipforge-animation-composer/scripts)")
sys.path.insert(0, str(_SCRIPTS))
import composer  # noqa: E402  (frame rules of the contract)

PHASES = ["bounce", "fault", "trace", "mismatch", "fix", "merge", "close"]
PHASE_PROPS = {"fault": "fault", "trace": "trace", "fix": "fix", "merge": "merge", "close": "close"}
TAIL = 50  # end card after the last word: ~1.7 s (organic: 1.5-2.5 s)


def norm(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9-]+", "", text)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("work")
    ap.add_argument("--music")
    ap.add_argument("--music-volume", type=float, default=0.18)
    args = ap.parse_args()
    work = Path(args.work)
    words = composer.load_transcript(work / "transcript.json")
    align = json.loads((work / "align.json").read_text(encoding="utf-8"))
    narration = json.loads((work / "audio-narration.json").read_text(encoding="utf-8"))
    state = json.loads((work / "composer-state.json").read_text(encoding="utf-8"))
    duration_ms = json.loads((work / "transcript.json").read_text(encoding="utf-8"))["durationMilliseconds"]
    assets = state["assets"]

    ranges = [(a["wordStart"], a["wordEnd"]) for a in align]

    def w(scene: int, text: str, nth: int = 0) -> int:
        """Absolute index of the nth word `text` inside scene `scene` (1-based, as in the script)."""
        lo, hi = ranges[scene - 1]
        hits = [x["index"] for x in words[lo:hi + 1] if norm(x["text"]) == norm(text)]
        if len(hits) <= nth:
            raise SystemExit(f"cena {scene}: palavra '{text}' não está na transcrição ({[x['text'] for x in words[lo:hi + 1]]})")
        return hits[nth]

    story = {
        "patient": {"label": "Caixa", "icon": "register", "status": "Parou"},
        "parties": [{"label": "Internet", "icon": "globe"}, {"label": "Sistema", "icon": "code"}, {"label": "Técnico", "icon": "laptop"}],
        "fault": {"party": "party1", "zoom": 1.5, "circleAtWord": w(6, "meio")},
        "trace": {"device": "router", "target": "printer", "newLabel": "192.168.1.23", "oldLabel": "192.168.0.50", "blamed": "party2",
                  "drawAtWord": w(7, "roteador"), "typeAtWord": w(7, "endereco"), "selectAtWord": w(8, "antigo")},
        "fix": {"stamp": "Resolvido", "atWord": w(9, "funcionar")},
        "merge": {
            "members": [
                {"label": "Rede", "sub": "AtomX", "icon": "router", "atWord": w(10, "rede")},
                {"label": "Software", "sub": "Cygana", "icon": "code", "atWord": w(10, "software")},
                {"label": "Reparo", "sub": "Shiva Labs", "icon": "cpu", "atWord": w(10, "reparo")},
                {"label": "Suporte", "sub": "Pixel", "icon": "user", "atWord": w(10, "suporte")},
            ],
            "ringAtWord": w(10, "sistema"),
        },
        "close": {"logo": assets["logo"], "word": "Lotus", "sub": "Squad", "url": "lotussquad.com"},
        "backdrop": assets["fundo"],
    }
    ticket = "Chamado"
    problem, brand = "gray600", "accent"

    # name, phase, per-scene props, caption keywords (scene, word), caption color
    SCENES = [
        ("Gancho – caixa parado", "bounce", {"overline": "Caixa parou", "ticket": {"text": ticket, "at": "patient"}, "hops": [{"to": "party1"}],
                                             "clock": {"from": "17:32", "to": "17:40"}}, [(1, "outro")], problem),
        ("Escalada – internet", "bounce", {"overline": "Caixa parou", "ticket": {"text": ticket, "at": "party1"},
                                           "hops": [{"to": "party2", "say": "É o sistema.", "atWord": w(2, "diz")}],
                                           "clock": {"from": "17:40", "to": "17:52"}}, [(2, "sistema")], problem),
        ("Escalada – sistema", "bounce", {"overline": "Caixa parou", "ticket": {"text": ticket, "at": "party2"},
                                          "hops": [{"to": "party3", "say": "É o computador.", "atWord": w(3, "diz")}],
                                          "queue": {"from": 0, "to": 2}, "clock": {"from": "17:52", "to": "18:05"}}, [(3, "computador")], problem),
        ("Escalada – formata", "bounce", {"overline": "Caixa parou", "ticket": {"text": ticket, "at": "party3"},
                                          "hops": [{"to": "party1", "say": "Formata que resolve.", "atWord": w(4, "manda")}],
                                          "reopened": {"from": 0, "to": 1}, "queue": {"from": 2, "to": 2}, "clock": {"from": "18:05", "to": "18:18"}},
         [(4, "formatar")], problem),
        ("Escalada – fila", "bounce", {"overline": "Caixa parou", "ticket": {"text": ticket, "at": "party1"},
                                       "hops": [{"to": "party2"}, {"to": "party3"}], "accelerate": 0.6, "settle": True,
                                       "reopened": {"from": 1, "to": 3}, "queue": {"from": 2, "to": 7}, "clock": {"from": "18:18", "to": "18:55"}},
         [(5, "cresce")], problem),
        ("Virada – no meio", "fault", {"overline": "No meio do caminho", "reopened": {"from": 3, "to": 3}, "queue": {"from": 7, "to": 7},
                                       "clock": {"from": "18:55", "to": "18:58"}}, [(6, "meio")], problem),
        ("Ação – segue o fio", "trace", {"overline": "No meio do caminho", "reopened": {"from": 3, "to": 3}, "queue": {"from": 7, "to": 7},
                                         "clock": {"from": "18:58", "to": "19:00"}}, [(7, "endereco")], problem),
        ("Ação – endereço antigo", "mismatch", {"overline": "No meio do caminho", "reopened": {"from": 3, "to": 3}, "queue": {"from": 7, "to": 7},
                                                "clock": {"from": "19:00", "to": "19:02"}}, [(8, "antigo")], problem),
        ("Solução – caixa volta", "fix", {"overline": "Um ajuste", "reopened": {"from": 3, "to": 3}, "queue": {"from": 7, "to": 7},
                                          "clock": {"from": "19:02", "to": "19:02"}}, [(9, "funcionar")], brand),
        # Adjustment of revision 4 (preview of revision 3, frame 884): with the ring on «sistema» it was still ~80% drawn
        # at the cut; on «chamado» («um chamado só») it closes ~45 frames before the end card.
        ("Marca – um time", "merge", {"overline": "Um time só", "reopened": {"from": 3, "to": 3}, "clock": {"from": "19:02", "to": "19:02"},
                                      "merge": {**story["merge"], "ringAtWord": w(10, "chamado")}},
         [(10, "juntos"), (10, "sistema")], brand),
        ("Fecho – envio", "close", {}, [(11, "empurra")], brand),
    ]

    scenes = []
    for i, (name, phase, own, keywords, color) in enumerate(SCENES):
        assert align[i]["name"] == name, (align[i]["name"], name)
        # Each scene carries only the story props its phase (and the phases before it) can show: the validator's
        # text.reading_speed counts every text value of the props, shown or not, so the merge members and the end card
        # would inflate the count of the opening scenes. Cumulative, so the last frame of a phase is still the first
        # frame of the next (the template's continuity rule).
        shown = {"patient", "parties", "backdrop"} | {k for k, since in PHASE_PROPS.items() if PHASES.index(phase) >= PHASES.index(since)}
        if phase != "close":
            shown.discard("close")
        props = {"phase": phase, **{k: v for k, v in json.loads(json.dumps(story)).items() if k in shown}, **own}
        props.setdefault("ticket", {"text": ticket})
        if i < 9:
            props["tag"] = "Situação ilustrativa"
        props["caption"] = {"mode": "pill", "y": 1310, "maxWords": 3, "keywordColor": color,
                            "keywords": [w(s, word) for s, word in keywords]}
        if i < len(SCENES) - 1:
            timing = {"wordStart": align[i]["wordStart"], "wordEnd": align[i]["wordEnd"]}
        else:
            previous = words[align[i - 1]["wordEnd"]]
            previous_end = composer.word_end_frame(previous["start"], previous["end"])
            audio_end = -(-int(duration_ms) * composer.FPS // 1000)
            timing = {"durationFrames": audio_end + TAIL - previous_end}
        scenes.append({"id": f"1f6a0000-0000-4000-8000-{i + 1:012d}", "name": name, "kind": "template",
                       "template": {"id": "flow.handoff", "version": 1}, "timing": timing, "props": props})

    audio = {"narration": narration}
    if args.music:
        audio["music"] = {"trackId": args.music, "volume": args.music_volume, "duckUnderSpeech": True, "startSeconds": 0}
    doc = {"contract": "clipforge.animation-document", "version": 2, "width": 1080, "height": 1920, "fps": 30, "brand": "lotus",
           "audio": audio, "scenes": scenes}
    (work / "document.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"document.json: {len(scenes)} cenas, música {args.music or '-'}")


if __name__ == "__main__":
    main()
