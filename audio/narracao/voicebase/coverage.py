"""Confere o roteiro de gravação antes de o usuário gravar: sons do pt-BR, numeração e os conjuntos.

A detecção de som é ortográfica (regras sobre a grafia), não fonética: serve para achar lacuna no
roteiro, não para transcrever. Onde a grafia não decide (os quatro sons do «x», o «u» de «qu»/«gu»),
valem listas de radicais conhecidos. As regras do roteiro (quantas frases, teste reservado, leituras
em dobro) são as de docs/index.html#animacao-voz.
"""
from __future__ import annotations

import re
import unicodedata

FORMAT = "clipforge.voice-recording-script"
VERSION = 1
STYLES = ("neutro", "animado", "serio", "pergunta", "enfase", "anuncio")
STYLE_LABELS = {
    "neutro": "Neutro/narrativo", "animado": "Animado", "serio": "Sério/explicativo",
    "pergunta": "Pergunta", "enfase": "Ênfase", "anuncio": "Anúncio/CTA",
}
POSITIONS = ("inicio", "meio", "fim")
SENTENCE_RANGE = (140, 160)
PER_STYLE_RANGE = (20, 30)
TEST_SENTENCES = 20
STRONG_SENTENCES = 40
FOREIGN_WORDS = 10
# Ritmo de conversa (150 palavras por minuto); só estima a duração para o equilíbrio de tamanhos.
WORDS_PER_SECOND = 2.5
SHORT_WORDS = 8
LONG_WORDS = 30
MAX_WORDS = 40
REFERENCE_WORDS = (35, 55)

VOWELS = "aeiouáéíóúâêôãõà"
_NOT_NASAL_NEXT = f"[^{VOWELS}h]"
_V = f"[{VOWELS}]"


def _nasal(letters: str) -> str:
    return f"{letters}(?=m[pb])|{letters}(?=n{_NOT_NASAL_NEXT})|{letters}(?=[mn]$)"


# código -> (rótulo, mínimo de palavras no texto gravado, regex sobre a palavra)
PATTERNS: dict[str, tuple[str, int, str]] = {
    "vogal-nasal-a": ("«ã», «an», «am» nasal", 3, r"ã(?![oe])|â(?=[mn])|" + _nasal("a")),
    "vogal-nasal-e": ("«en», «em» nasal", 3, r"ê(?=[mn])|" + _nasal("[eé]")),
    "vogal-nasal-i": ("«in», «im»", 3, _nasal("[ií]")),
    "vogal-nasal-o": ("«õ», «on», «om»", 3, r"õ(?!e)|ô(?=[mn])|" + _nasal("[oó]")),
    "vogal-nasal-u": ("«un», «um»", 3, _nasal("[uú]")),
    "ditongo-ao": ("«ão» e «am» final", 5, r"ão|am$"),
    "ditongo-nasal-oe": ("«õe», «ãe»", 2, r"õe|ãe"),
    "final-em": ("«em», «ém», «ens» no fim", 3, r"(em|ém|ens|éns)$"),
    "ditongo-ai": ("«ai»", 3, r"ai(?![mn])"),
    "ditongo-ei": ("«ei», «éi»", 3, r"[eé]i(?![mn])"),
    "ditongo-oi": ("«oi», «ói»", 3, r"[oó]i(?![mn])"),
    "ditongo-ui": ("«ui»", 2, r"(?<![qg])ui(?![mn])"),
    "ditongo-au": ("«au»", 3, r"au"),
    "ditongo-eu": ("«eu», «éu»", 3, r"[eé]u"),
    "ditongo-ou": ("«ou»", 3, r"ou"),
    "ditongo-iu": ("«iu»", 2, r"iu"),
    "vogal-e-aberta": ("«é»", 3, r"é"),
    "vogal-e-fechada": ("«ê»", 3, r"ê"),
    "vogal-o-aberta": ("«ó»", 3, r"ó"),
    "vogal-o-fechada": ("«ô»", 2, r"ô"),
    "p": ("p", 5, r"p"),
    "b": ("b", 5, r"b"),
    "t": ("t", 5, r"t(?=[aáâãouóôõúrl])"),
    "d": ("d", 5, r"d(?=[aáâãouóôõúrl])"),
    "t-antes-de-i": ("«ti», «te» final (tch)", 5, r"t(?=[ií]|e$|es$)"),
    "d-antes-de-i": ("«di», «de» final (dj)", 5, r"d(?=[ií]|e$|es$)"),
    "k": ("«ca», «co», «cu», «qu»", 5, r"c(?=[aáâãouóôõúrl])|qu|k"),
    "g-duro": ("«ga», «go», «gu»", 5, r"g(?=[aáâãouóôõúrl])"),
    "f": ("f", 5, r"f"),
    "v": ("v", 5, r"v"),
    "m": ("m", 5, rf"(?:^|(?<={_V}))m(?={_V})"),
    "n": ("n", 5, rf"(?:^|(?<={_V}))n(?={_V})"),
    "lh": ("«lh»", 5, r"lh"),
    "nh": ("«nh»", 5, r"nh"),
    "ch": ("«ch»", 3, r"ch"),
    "j": ("«j», «ge», «gi»", 5, r"j|g(?=[eéêií])"),
    "s-inicial": ("«s» no começo", 5, r"^s"),
    "s-final": ("«s» no fim", 5, r"s$"),
    "s-entre-vogais": ("«s» entre vogais (z)", 3, rf"(?<={_V})s(?={_V})"),
    "ss-c": ("«ss», «ç», «ce», «ci»", 5, r"ss|ç|c(?=[eéêií])"),
    "z": ("«z»", 3, rf"z(?={_V})"),
    "z-final": ("«z» no fim", 2, r"z$"),
    "r-inicial": ("«r» no começo (forte)", 5, r"^r"),
    "rr": ("«rr»", 3, r"rr"),
    "r-brando": ("«r» entre vogais", 5, rf"(?<={_V})r(?={_V})"),
    "r-fim-de-silaba": ("«r» no fim de sílaba", 5, rf"r(?=$|[^{VOWELS}rh])"),
    "r-encontro": ("«pr», «br», «tr»...", 5, r"[pbtdcgfv]r"),
    "l-encontro": ("«pl», «bl», «cl»...", 3, r"[pbtcgf]l"),
    "l-fim-de-silaba": ("«l» no fim de sílaba", 3, rf"l(?=$|[^{VOWELS}lh])"),
}

# O «u» pronunciado de «qu»/«gu» não se deduz da grafia sem trema.
_QU_SPOKEN = ("quatro", "quando", "quase", "qualidade", "qual", "quais", "quant", "água", "aguar", "guard",
              "língua", "lingua", "frequen", "cinquen", "tranquil", "consequen", "sequência", "sequencia")
# código -> (rótulo, mínimo, radicais)
STEMS: dict[str, tuple[str, int, tuple[str, ...]]] = {
    "x-como-ch": ("«x» com som de «ch»", 3, ("xícara", "caix", "peix", "baix", "abaix", "deix", "mex", "puxa",
                                             "lixo", "roxo", "bruxa", "xadrez", "enxerg", "faix", "relax",
                                             "queix", "xarope", "abacaxi", "enxa", "encaix")),
    "x-como-ks": ("«x» com som de «ks»", 2, ("táxi", "fix", "flexí", "sexo", "tóxic", "oxig", "complex",
                                             "conex", "anex", "reflex", "látex", "tórax", "fluxo", "box")),
    "x-como-z": ("«x» com som de «z»", 2, ("exame", "exemplo", "exat", "êxito", "execut", "exist", "exig",
                                           "exib", "exerc", "exager")),
    "x-como-s": ("«x» com som de «s»", 2, ("próxim", "máxim", "auxíli", "trouxe", "texto", "expor", "expli",
                                           "extra", "sext", "experi", "excel", "extern", "expert", "expand")),
    "u-pronunciado": ("«qu»/«gu» com «u» falado", 2, _QU_SPOKEN),
}
WORD = re.compile(r"[a-zà-öø-ÿ]+(?:-[a-zà-öø-ÿ]+)*", re.IGNORECASE)


def words(text: str) -> list[str]:
    return [match.group(0).lower() for match in WORD.finditer(unicodedata.normalize("NFC", text))]


def plain(text: str) -> str:
    """A frase como se lê, sem a marcação de ênfase."""
    return text.replace("*", "")


def _term_index(tokens: list[str], term: str) -> int | None:
    parts = words(term)
    for index in range(len(tokens) - len(parts) + 1):
        if tokens[index:index + len(parts)] == parts:
            return index
    return None


def position_of(text: str, term: str) -> str | None:
    """«inicio», «meio» ou «fim», pela posição do termo na frase; None se ele não está nela."""
    tokens = words(text)
    index = _term_index(tokens, term)
    if index is None:
        return None
    if index <= 1:
        return "inicio"
    if index + len(words(term)) >= len(tokens) - 1:
        return "fim"
    return "meio"


def sound_counts(texts: list[str], ignore: list[str] = ()) -> dict[str, int]:
    """Quantas palavras de cada som aparecem. `ignore`: estrangeirismos, cuja grafia não é pt-BR
    («switch» tem «ch» escrito e não prova o som em português)."""
    ignored = {word for term in ignore for word in words(term)}
    tokens = [token for text in texts for word in words(text) if word not in ignored for token in word.split("-")]
    counts = {code: sum(1 for word in tokens if re.search(pattern, word)) for code, (_, _, pattern) in PATTERNS.items()}
    for code, (_, _, stems) in STEMS.items():
        counts[code] = sum(1 for word in tokens if word.startswith(stems))
    return counts


def missing_sounds(counts: dict[str, int]) -> list[str]:
    rules = {code: (rule[0], rule[1]) for code, rule in [*PATTERNS.items(), *STEMS.items()]}
    return [f"som «{label}» ({code}): {counts.get(code, 0)} palavra(s), mínimo {minimum}"
            for code, (label, minimum) in rules.items() if counts.get(code, 0) < minimum]


def recorded_texts(script: dict) -> list[str]:
    """O que pode servir de referência ou de base: tudo menos o conjunto de teste reservado."""
    return ([item["text"] for item in script["sentences"] if not item.get("test")]
            + [item["text"] for item in script["references"]])


def validate_structure(script: dict) -> list[str]:
    """Problemas de numeração, conjuntos e texto; lista vazia = pronto para gravar."""
    problems: list[str] = []
    if script.get("format") != FORMAT or script.get("version") != VERSION:
        return [f"formato desconhecido: esperado {FORMAT} versão {VERSION}"]
    sentences = script.get("sentences") or []
    foreign = script.get("foreignWords") or []
    ids = [item.get("id") for item in sentences]
    for duplicate in sorted({i for i in ids if ids.count(i) > 1}):
        problems.append(f"id repetido: {duplicate}")
    for item in sentences:
        if item.get("style") not in STYLES:
            problems.append(f"{item.get('id')}: estilo desconhecido {item.get('style')!r}")
    low, high = PER_STYLE_RANGE
    for style in STYLES:
        own = [item for item in sentences if item.get("style") == style]
        if not low <= len(own) <= high:
            problems.append(f"estilo {style}: {len(own)} frases, esperado de {low} a {high}")
        if [item.get("id") for item in own] != [f"{style}-{number:02d}" for number in range(1, len(own) + 1)]:
            problems.append(f"estilo {style}: a numeração precisa ir de {style}-01 a {style}-{len(own):02d} em ordem")
        if not any(item.get("test") for item in own):
            problems.append(f"estilo {style}: nenhuma frase de teste")
    if not SENTENCE_RANGE[0] <= len(sentences) <= SENTENCE_RANGE[1]:
        problems.append(f"{len(sentences)} frases, esperado de {SENTENCE_RANGE[0]} a {SENTENCE_RANGE[1]}")
    tests = [item for item in sentences if item.get("test")]
    if len(tests) != TEST_SENTENCES:
        problems.append(f"{len(tests)} frases de teste, esperado {TEST_SENTENCES}")
    problems += [f"{item['id']}: frase de teste não tem segunda leitura forte" for item in tests if item.get("strong")]
    strong = sum(1 for item in sentences if item.get("strong"))
    if strong != STRONG_SENTENCES:
        problems.append(f"{strong} frases com leitura forte, esperado {STRONG_SENTENCES}")
    if not any(item.get("realPair") for item in tests):
        problems.append("nenhuma frase de teste marcada para a segunda leitura real (teto real × real)")
    problems += [f"{item['id']}: a segunda leitura real só vale para frase de teste"
                 for item in sentences if item.get("realPair") and not item.get("test")]

    seen: dict[str, str] = {}
    references = script.get("references") or []
    for item in [*sentences, *references]:
        name = item.get("id") or f"referencia-{item.get('style')}"
        text = item.get("text", "")
        if not text.strip():
            problems.append(f"{name}: texto vazio")
            continue
        if re.search(r"\d", text):
            problems.append(f"{name}: escreva números e datas por extenso")
        if "…" in text or "..." in text:
            problems.append(f"{name}: sem reticências (provocam hesitação e respiração)")
        key = " ".join(words(plain(text)))
        if key in seen:
            problems.append(f"{name}: texto repetido de {seen[key]}")
        seen[key] = name
        count = len(words(plain(text)))
        if "id" in item and count > MAX_WORDS:
            problems.append(f"{name}: {count} palavras, máximo {MAX_WORDS}")
        marks = re.findall(r"\*[^*]+\*", text)
        if text.count("*") % 2 or (item.get("style") == "enfase" and "id" in item and len(marks) != 1):
            problems.append(f"{name}: a frase de ênfase marca exatamente um trecho com *asteriscos*")
        if item.get("style") != "enfase" and "*" in text:
            problems.append(f"{name}: só o estilo ênfase marca palavra")
        if item.get("style") == "pergunta" and "?" not in text:
            problems.append(f"{name}: o estilo pergunta precisa de pergunta")
    if sorted(item.get("style", "") for item in references) != sorted(STYLES):
        problems.append("é preciso exatamente um texto de referência por estilo")
    for item in references:
        count = len(words(plain(item.get("text", ""))))
        if not REFERENCE_WORDS[0] <= count <= REFERENCE_WORDS[1]:
            problems.append(f"referencia-{item.get('style')}: {count} palavras, esperado de "
                            f"{REFERENCE_WORDS[0]} a {REFERENCE_WORDS[1]} (15 a 20 s)")
    lengths = [len(words(plain(item.get("text", "")))) for item in sentences]
    if sum(1 for count in lengths if count <= SHORT_WORDS) < 5:
        problems.append(f"menos de 5 frases curtas (até {SHORT_WORDS} palavras)")
    if sum(1 for count in lengths if count >= LONG_WORDS) < 5:
        problems.append(f"menos de 5 frases longas ({LONG_WORDS} palavras ou mais)")

    if len(foreign) != FOREIGN_WORDS or len(set(foreign)) != len(foreign):
        problems.append(f"esperados {FOREIGN_WORDS} estrangeirismos distintos, há {len(set(foreign))}")
    for term in foreign:
        for position in POSITIONS:
            found = [item for item in sentences
                     if item.get("foreign") == {"word": term, "position": position} and not item.get("test")]
            if len(found) != 1:
                problems.append(f"{term}: falta a frase com a palavra no {position} (há {len(found)})")
            elif position_of(plain(found[0]["text"]), term) != position:
                problems.append(f"{found[0]['id']}: «{term}» não está no {position} da frase")
    if not script.get("anchor", "").strip():
        problems.append("falta a frase-âncora das sessões")
    return problems


def validate(script: dict) -> list[str]:
    problems = validate_structure(script)
    if problems and problems[0].startswith("formato desconhecido"):
        return problems
    counts = sound_counts([plain(text) for text in recorded_texts(script)], script.get("foreignWords") or [])
    return problems + missing_sounds(counts)


def estimated_minutes(script: dict) -> float:
    """Fala gravada, contando as segundas leituras (forte e real × real) e as referências."""
    total = sum(len(words(plain(item["text"]))) * (1 + bool(item.get("strong")) + bool(item.get("realPair")))
                for item in script["sentences"])
    total += sum(len(words(plain(item["text"]))) for item in script["references"])
    return total / WORDS_PER_SECOND / 60
