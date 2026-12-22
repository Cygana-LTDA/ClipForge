"""Roteiro sintético para os testes do voicebase. Nenhum texto do usuário entra aqui nem em fixture."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worker.narration.voicebase import coverage, script_gen  # noqa: E402

FOREIGN = ["rack", "switch", "cloud", "backup", "Wi-Fi", "firewall", "link", "software", "download", "data center"]
# Poucas palavras que juntas cobrem todos os sons conferidos.
RICH = ("maçã bom atum pensa tinta pão mãe também caixa táxi fixo exame exemplo próximo texto quatro água lenha "
        "milho chuva jeito rosa luz zebra carro para porta prato plano sal viu fui mau meu vou oito cai lei você "
        "avô avó ano dia leite bola")
NAMES = ["um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez", "onze", "doze", "treze",
         "catorze", "quinze", "dezesseis", "dezessete", "dezoito", "dezenove", "vinte", "trinta", "quarenta",
         "cinquenta", "sessenta", "setenta"]
TEST_PER_STYLE = dict(zip(coverage.STYLES, (4, 4, 3, 3, 3, 3)))
STRONG_PER_STYLE = dict(zip(coverage.STYLES, (0, 10, 4, 6, 10, 10)))


def _sentence(style: str, number: int, words: int, body: str | None = None) -> str:
    text = body or " ".join(["palavra"] * words)
    text = f"Frase {style} {NAMES[number - 1]} {text}"
    if style == "enfase":
        text = f"{text} *agora*"
    return text + ("?" if style == "pergunta" else ".")


def script() -> dict:
    sentences = []
    for style_index, style in enumerate(coverage.STYLES):
        strong = STRONG_PER_STYLE[style]
        for number in range(1, 26):
            length = 2 if number == 6 else 30 if number == 7 else 9
            item = {"id": f"{style}-{number:02d}", "style": style, "text": _sentence(style, number, length)}
            if number <= 5:
                # Cada estrangeirismo aparece 3 vezes: início, meio e fim, em estilos diferentes.
                slot = style_index * 5 + number - 1
                word, position = FOREIGN[slot % 10], coverage.POSITIONS[slot // 10]
                item["foreign"] = {"word": word, "position": position}
                filler = f"{style} {NAMES[number - 1]} palavra palavra"
                text = {"inicio": f"O {word} {filler}", "meio": f"Frase {filler} {word} palavra palavra palavra",
                        "fim": f"Frase {filler} no {word}"}[position]
                if style == "enfase":
                    text = f"*Agora* sim, {text}" if position == "fim" else f"{text} *agora* palavra"
                item["text"] = text + ("?" if style == "pergunta" else ".")
            elif number <= 5 + TEST_PER_STYLE[style]:
                item["test"] = True
                if style == "neutro" and number == 8:
                    item["realPair"] = True
            elif number <= 5 + TEST_PER_STYLE[style] + strong:
                item["strong"] = True
            sentences.append(item)
    return {
        "format": coverage.FORMAT, "version": coverage.VERSION, "roomToneSeconds": 30, "breaths": 18,
        "anchor": "Frase âncora sintética.", "styleNotes": {style: "nota" for style in coverage.STYLES},
        "foreignWords": list(FOREIGN), "pronunciations": {},
        "references": [{"style": style, "text": f"Referência {style} {RICH}{'?' if style == 'pergunta' else '.'}"}
                       for style in coverage.STYLES],
        "sentences": sentences,
    }


__all__ = ["FOREIGN", "RICH", "script", "coverage", "script_gen"]
