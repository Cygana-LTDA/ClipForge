"""Gera o roteiro que o usuário lê, a partir da fonte de frases (um JSON fora do Git).

A fonte não é versionada porque é o texto que vira áudio do usuário. O gerador nunca escreve por cima de
um roteiro que já existe: o usuário marca o que gravou e preenche a tabela de pronúncia, e regerar
apagaria isso.
"""
from __future__ import annotations

import csv
import json
import shutil
import uuid
from pathlib import Path

from . import coverage

# Sessões de gravação: neutro e anúncio primeiro porque servem a quase todas as peças, então uma
# gravação interrompida já é útil.
SESSIONS = (("neutro", "anuncio"), ("animado", "serio"), ("pergunta", "enfase"))
_NAMESPACE = uuid.UUID("6f0f0d6e-7a0b-4d55-9c39-2f7f4f0b9a11")
# Ordem obrigatória de um roteiro importado (clipforge.script-import): 4 blocos, um de cada tipo.
_SECTIONS = ("hook", "development", "payoff", "conclusion")


def load(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def reading_text(text: str) -> str:
    """O `.txt` que acompanha o WAV: exatamente o que se diz, sem marcação."""
    return coverage.plain(text).strip() + "\n"


def recordings(script: dict) -> list[tuple[str, str]]:
    """(caminho do WAV relativo a voices/pt-BR, texto lido) de tudo o que tem texto."""
    files: list[tuple[str, str]] = []
    for item in script["sentences"]:
        number = item["id"].rsplit("-", 1)[1]
        if item.get("test"):
            files.append((f"teste/{item['id']}.wav", item["text"]))
            if item.get("realPair"):
                files.append((f"teste/{item['id']}-2.wav", item["text"]))
        else:
            files.append((f"amostras/{item['style']}/{number}.wav", item["text"]))
            if item.get("strong"):
                files.append((f"amostras/{item['style']}/{number}-forte.wav", item["text"]))
    files += [(f"referencias/{item['style']}-v1.wav", item["text"]) for item in script["references"]]
    files += [(f"ancoras/sessao-{number}.wav", script["anchor"]) for number in range(1, len(SESSIONS) + 1)]
    return [(path, reading_text(text).strip()) for path, text in files]


def session_sequence(script: dict) -> list[tuple[str, str | None]]:
    """(caminho, texto) na ordem em que o roteiro manda ler; texto None no ruído de sala e nas respirações."""
    text = dict(recordings(script))
    items: list[tuple[str, str | None]] = []
    for number, styles in enumerate(SESSIONS, 1):
        paths = [f"referencias/{style}-v1.wav" for style in styles]
        for style in styles:
            for item in (entry for entry in script["sentences"] if entry["style"] == style):
                number_in_style = item["id"].rsplit("-", 1)[1]
                if item.get("test"):
                    paths.append(f"teste/{item['id']}.wav")
                else:
                    paths.append(f"amostras/{style}/{number_in_style}.wav")
                    if item.get("strong"):
                        paths.append(f"amostras/{style}/{number_in_style}-forte.wav")
        if number == 2:
            paths += [f"teste/{item['id']}-2.wav" for item in script["sentences"] if item.get("realPair")]
        items.append((f"ruido-de-sala/sessao-{number}.wav", None))
        items += [(path, text[path]) for path in [f"ancoras/sessao-{number}.wav", *paths]]
    return items + [(f"respiracoes/{number:02d}.wav", None) for number in range(1, script.get("breaths", 0) + 1)]


def evaluation_document(script: dict) -> dict:
    """O `document` de um clipforge.script-import v2 com as frases reservadas, um parágrafo cada.

    A avaliação gera só por um roteiro aprovado na API (nunca direto no motor), então o conjunto de
    teste precisa virar um roteiro; o usuário o importa e aprova.
    """
    tests = [item for item in script["sentences"] if item.get("test")]
    size, remainder = divmod(len(tests), len(_SECTIONS))
    sections, start = [], 0
    for index, kind in enumerate(_SECTIONS):
        chunk = tests[start:start + size + (index < remainder)]
        start += len(chunk)
        sections.append({
            "id": str(uuid.uuid5(_NAMESPACE, kind)), "title": f"Teste de voz {index + 1}", "kind": kind,
            "paragraphs": [{"id": str(uuid.uuid5(_NAMESPACE, item["id"])), "text": reading_text(item["text"]).strip(),
                            "kind": "editorial", "claimIds": [], "pauseAfterMilliseconds": 500} for item in chunk],
        })
    return {"title": "Avaliação da voz clonada", "language": "pt-BR", "sections": sections, "glossary": []}


def _underline(item: dict) -> str:
    text = item["text"]
    while "*" in text:
        text = text.replace("*", "<u>", 1).replace("*", "</u>", 1)
    foreign = item.get("foreign")
    if foreign:
        start = text.lower().find(foreign["word"].lower())
        if start >= 0:
            end = start + len(foreign["word"])
            text = f"{text[:start]}<u>{text[start:end]}</u>{text[end:]}"
    return text


def _line(item: dict) -> str:
    number = item["id"].rsplit("-", 1)[1]
    if item.get("test"):
        return f"- [ ] `teste/{item['id']}.wav` **[TESTE]** {_underline(item)}"
    line = f"- [ ] `amostras/{item['style']}/{number}.wav` {_underline(item)}"
    if item.get("strong"):
        line += f"  \n  ↳ **de novo, um pouco mais forte:** `amostras/{item['style']}/{number}-forte.wav`"
    return line


def _session(script: dict, number: int, styles: tuple[str, ...]) -> list[str]:
    labels = " e ".join(coverage.STYLE_LABELS[style] for style in styles)
    by_style = {item["style"]: item for item in script["references"]}
    lines = [
        f"## Sessão {number}: {labels}", "",
        f"**1. Silêncio da sala** ({script['roomToneSeconds']} s, sem se mexer nem falar):", "",
        f"- [ ] `ruido-de-sala/sessao-{number}.wav`", "",
        "**2. Âncora** (a mesma frase em todas as sessões, no seu tom normal):", "",
        f"- [ ] `ancoras/sessao-{number}.wav` {script['anchor']}", "",
        "**3. Textos de referência** (cada um de uma vez só, 15 a 20 s; são os candidatos à voz clonada, "
        "então capriche e termine limpo):", "",
    ]
    for style in styles:
        lines += [f"- [ ] `referencias/{style}-v1.wav` ({coverage.STYLE_LABELS[style]})", "",
                  f"  > {coverage.plain(by_style[style]['text'])}", ""]
    for index, style in enumerate(styles, 4):
        lines += [f"**{index}. Estilo {coverage.STYLE_LABELS[style]}.** {script['styleNotes'][style]}", ""]
        lines += [_line(item) for item in script["sentences"] if item["style"] == style]
        lines.append("")
    return lines


def markdown(script: dict) -> str:
    tests = [item for item in script["sentences"] if item.get("test")]
    pairs = [item for item in tests if item.get("realPair")]
    strong = sum(bool(item.get("strong")) for item in script["sentences"])
    minutes = coverage.estimated_minutes(script)
    lines = [
        "# Roteiro de gravação da voz", "",
        f"{len(script['sentences'])} frases ({strong} lidas duas vezes, {len(tests)} reservadas para teste), "
        f"6 textos de referência e {script['breaths']} respirações. São cerca de **{minutes:.0f} min de fala**; "
        "com pausas, erros e salvamento, conte de 1h15 a 2h no total. A Sessão 1 sozinha já é útil.", "",
        "## Preparo (5 minutos)", "",
        "- **Sala:** pequena e com tecido (armário de roupas, cortina, cobertor). Ar-condicionado, ventilador e "
        "notificações do computador desligados.",
        "- **Microfone:** USB ou dinâmico, com anti-pop, a 15 a 20 cm da boca, um pouco de lado. O mesmo microfone, "
        "a mesma sala e a mesma distância em todas as sessões.",
        "- **Formato:** WAV, **48 000 Hz, 24 bits, mono**. Nada de MP3, Opus ou gravação pelo WhatsApp.",
        "- **Windows sem processamento:** Configurações > Sistema > Som > seu microfone > «Aprimoramentos de "
        "áudio»: **Desligado**. No Painel de Controle de Som clássico, aba Gravação > Propriedades do microfone, "
        "desmarque os aprimoramentos, se houver. No app do fabricante do microfone, desligue redução de ruído, "
        "ganho automático, gate e equalizador.",
        "- **Nível:** fale a frase-âncora e ajuste o ganho para os picos ficarem perto de **-6 dBFS** e nunca "
        "encostarem em 0. A fala em si fica em torno de -23 a -18 dBFS de média (RMS).",
        "- **Dica para ir rápido (Audacity, se você já tiver):** taxa do projeto 48000 e trilha mono, grave o bloco "
        "inteiro sem parar e marque cada leitura com um rótulo (selecione o trecho com cerca de 0,3 s de silêncio "
        "antes e depois e tecle Ctrl+B). O rótulo é o nome do arquivo sem a pasta (`01`, `01-forte`, `neutro-05`). "
        "Depois use Arquivo > Exportar > Exportar múltiplos, por rótulos, em «WAV assinado 24 bits PCM», um estilo "
        "por vez, na pasta dele, e mova os de teste (os que começam pelo nome do estilo) para `teste/`.", "",
        "## Onde salvar", "",
        "Tudo dentro de `voices/pt-BR/` do projeto (a pasta é ignorada pelo Git; não mande os arquivos para lugar "
        "nenhum). O nome de cada arquivo está ao lado da frase. Não precisa criar os `.txt`: eles já vêm prontos "
        "do roteiro. Grave os originais e deixe-os como saíram, sem cortar o volume, limpar ou converter.", "",
        "## Como ler", "",
        "- Fale para uma pessoa, não para o microfone. Sem sussurrar e sem forçar o grave.",
        "- Cerca de 0,3 s de silêncio antes e depois de cada leitura. **Não inspire no fim**, nem estale a boca: "
        "o fim do arquivo de referência influencia o começo da fala gerada. Respire à vontade entre uma e outra.",
        "- Errou, engasgou ou trocou uma palavra: grave de novo. O texto precisa ser exatamente o que foi dito.",
        "- Frase com **[TESTE]** vai para `teste/`, nunca para `amostras/`: ela mede a voz e não pode servir de "
        "referência. Leia como as outras.",
        "- Sublinhado no estilo Ênfase: é a palavra que leva a força. Nos outros estilos, o sublinhado é um "
        "estrangeirismo (veja a tabela abaixo).",
        "- Ordem: comece pela Sessão 1. As outras podem ficar para outro dia, no mesmo horário e com a voz "
        "descansada.", "",
        "## Estrangeirismos", "",
        "**Diga do jeito que você fala no dia a dia.** A pronúncia da tabela é só uma sugestão para o caso de dúvida; "
        "se você fala diferente, vale a sua. Em `pronuncia.csv`, anote como quer **ouvir** cada uma na narração.", "",
        "| Palavra | Sugestão |", "|---|---|",
    ]
    lines += [f"| {term} | {script['pronunciations'].get(term, '')} |" for term in script["foreignWords"]]
    lines += ["", "Cada uma aparece em 3 frases, no começo, no meio e no fim.", ""]
    for number, styles in enumerate(SESSIONS, 1):
        lines += _session(script, number, styles)
        if number == 2:
            lines += [
                "**6. Repetição (só na Sessão 2 ou depois):** leia de novo, do mesmo jeito, estas frases de teste da "
                "Sessão 1. A comparação entre as duas leituras reais diz o máximo que a voz gerada pode se parecer "
                "com a sua.", "",
            ]
            lines += [f"- [ ] `teste/{item['id']}-2.wav` {coverage.plain(item['text'])}" for item in pairs]
            lines.append("")
    lines += [
        f"## Respirações ({script['breaths']}, sem falar)", "",
        "Uma por arquivo, em `respiracoes/`, com um pouco de silêncio antes e depois:", "",
        "- [ ] `respiracoes/01.wav` a `06.wav`: pelo nariz, curtas",
        "- [ ] `respiracoes/07.wav` a `12.wav`: pela boca, curtas",
        "- [ ] `respiracoes/13.wav` a `18.wav`: pela boca, médias, como antes de uma frase longa", "",
        "## Nomes de clientes e produtos (opcional)", "",
        "Se a narração vai dizer algum nome seu, acrescente-o no fim de `pronuncia.csv` e grave 3 frases suas com ele "
        "(no começo, no meio e no fim) em `amostras/nomes/01.wav`, `02.wav` e `03.wav`, cada uma com um `.txt` ao "
        "lado com o texto exato.", "",
    ]
    return "\n".join(lines)


def generate(source: Path, output: Path) -> dict:
    script = load(source)
    problems = coverage.validate(script)
    if problems:
        raise ValueError("Roteiro com problemas:\n- " + "\n- ".join(problems))
    output = Path(output)
    targets = [output / name for name in ("roteiro.md", "roteiro.json", "pronuncia.csv",
                                          "avaliacao-documento.json", "textos")]
    existing = [path.name for path in targets if path.exists()]
    if existing:
        raise FileExistsError(f"Já existe {', '.join(existing)} em {output}; gere numa pasta nova.")
    output.mkdir(parents=True, exist_ok=True)
    (output / "roteiro.md").write_text(markdown(script), encoding="utf-8")
    shutil.copyfile(source, output / "roteiro.json")
    with (output / "pronuncia.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(["palavra", "sugestão", "como quero ouvir", "observação"])
        writer.writerows([term, script["pronunciations"].get(term, ""), "", ""] for term in script["foreignWords"])
    for relative, text in recordings(script):
        _write(output / "textos" / Path(relative).with_suffix(".txt"), text + "\n")
    _write(output / "avaliacao-documento.json",
           json.dumps(evaluation_document(script), ensure_ascii=False, indent=2) + "\n")
    return {"sentences": len(script["sentences"]), "test": sum(bool(i.get("test")) for i in script["sentences"]),
            "minutes": round(coverage.estimated_minutes(script), 1), "files": len(recordings(script)),
            "output": str(output)}


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
