"""Módulo comum dos carrosséis em motion do ClipForge (nasceu do padrão da Lotus, 10/12/2026).

Reúne o que os scripts dos carrosséis copiavam de pasta em pasta: chamadas à API local
(`req`, `upload`, espera do job), tokens de movimento, camadas (`text`, `pill`, `shape`, `image`),
componentes de marca (`overline`, `translation_card`,
`cabecalho_item`, `assinatura`, `ilustracao_camada`), tabela de tempos pela fórmula do padrão,
BPM da trilha pelos cortes, PNG de quadro, prancha, render, download dos cards, conferência de
área segura e a pasta de entrega em `Clips\\Prontos`. Um carrossel novo fica só com `CARDS`, `FMT`
e `build()` num script curto que chama `executar()` (modelo em `exemplo_carrossel.py`).

Regras que valem para todos os carrosséis:

- Tempo por card = 1,0 s + máx(1,5 s; caracteres ÷ 15), arredondado para cima em 0,5 s, mínimo 3,0 s.
  A capa, o fecho e o piso da virada entram como mínimos fixos (`minimos`).
- Contagem de caracteres (regra de 10/12/2026): sem aspas («» “” "" ‘’), sem sobretítulo e sem
  rótulo («Tradução:», «QUINTO LUGAR»...). Quebras de linha contam como um espaço.
- Estilo é escolha: outro canal passa um `Canal` no lugar do nome do braço (ou `destino=`, uma pasta
  dele) e um `Tema` próprio, com fonte e cores, que são obrigatórias, e rótulo, entrada, brilho e grade. O perfil
  da Lotus está em `TEMA_ECOSSISTEMA` e não muda: o script de um carrossel que já existe dá o mesmo documento.
- Pasta de entrega: `<Clips>\\Prontos\\<pasta do braço>\\<Prefixo> - <Título> (carrossel motion)`,
  nunca em `Clips\\Testes`. No topo só o MP4 9:16 e `capa.jpg`; `feed-4x5\\` com os cards;
  `trabalho\\` com documentos, planos, pranchas, estado e `conferencia\\`; `scripts\\` com o script
  do carrossel e os fundos.
- Campos opcionais do motor (cor `#RRGGBBAA`, `strokeColor`/`strokeWidth` em shape e pill,
  `letterSpacing` em text e pill) só entram no documento quando o chamador os passa: sem eles o
  documento é o mesmo que o motor atual já aceita.

A API fica em `CLIPFORGE_MOTION_API` (padrão `http://127.0.0.1:5187/api`). Conferência e render
usam `ffmpeg`/`ffprobe` no PATH e numpy (rode com o Python do .venv do ClipForge).
"""
from __future__ import annotations

import json
import math
import mimetypes
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.request
import uuid
import zlib
from dataclasses import dataclass, replace
from fractions import Fraction
from pathlib import Path
from typing import Callable, Iterable, NamedTuple

import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO = SCRIPTS_DIR.parents[2]                       # skills/clipforge-motion-composer/scripts -> raiz
BRANDS = REPO / "skills" / "clipforge-vertical-ad" / "brands"
API_PADRAO = "http://127.0.0.1:5187/api"
FPS = 30

# ---------------------------------------------------------------- tokens de movimento (seção «Movimento»)
SLIDE = 10              # deslize de entrada dos cards do miolo, em quadros
SEC_AT, STAGGER = 10, 4 # entrada dos elementos secundários e escalonamento entre eles
RISE_F, RISE_DY = 9, 24 # subida: duração em quadros e deslocamento em px
PULSE_F = 12            # pulso de 1,05 na pílula
LIMITE_CAMADAS, LIMITE_CENAS, LIMITE_QUADROS = 24, 12, 900
COR_FIEL = "bt709"      # `color` do documento: o MP4 guarda a cor pedida; sem o campo, a conversão antiga

# Zonas seguras do padrão por formato (x0, y0, x1, y1).
ZONAS_9X16 = [(120, 288, 960, 840), (120, 840, 780, 1248)]
ZONAS_4X5 = [(80, 80, 1000, 1270)]
ZONAS_PADRAO = {"9x16": ZONAS_9X16, "4x5": ZONAS_4X5}

# ---------------------------------------------------------------- pasta de entrega
SUFIXO = " (carrossel motion)"
PRONTOS = "Prontos"
PROIBIDA = "Testes"
TRABALHO, CONFERENCIA, SCRIPTS = "trabalho", "conferencia", "scripts"
FEED = "feed-4x5"
# chave normalizada -> (pasta em Clips\Prontos, prefixo do nome)
BRACOS = {
    "irisac": ("Irisac", "IRISAC"),
    "shiva": ("Shiva", "Shiva Labs"),
    "shivalabs": ("Shiva", "Shiva Labs"),
    "atomx": ("AtomX", "AtomX"),
    "pixel": ("Pixel", "Pixel"),
    "cygana": ("Cygana", "Cygana"),
}
_INVALIDOS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


@dataclass(frozen=True)
class Canal:
    """Um canal fora da lista de braços: pasta em `Clips\\Prontos`, prefixo do nome (padrão: a pasta) e tema."""
    pasta: str
    prefixo: str | None = None
    tema: "Tema | None" = None

    def __post_init__(self):
        for nome in (self.pasta, self.prefixo or self.pasta):
            if not str(nome).strip(" .") or _INVALIDOS.search(str(nome)) or str(nome) != str(nome).strip(" ."):
                raise ValueError(f"canal com nome inválido para pasta: {nome!r}")


def _chave_braco(braco: str) -> str:
    s = unicodedata.normalize("NFKD", str(braco)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def braco_info(braco: "str | Canal") -> tuple[str, str]:
    """(pasta em Clips\\Prontos, prefixo) do braço. Aceita «Shiva», «Shiva Labs», «IRISAC», «irisac»...
    Um `Canal` traz a pasta e o prefixo dele. Nome desconhecido: ValueError, para um erro de digitação não
    criar uma pasta nova."""
    if isinstance(braco, Canal):
        return braco.pasta, braco.prefixo or braco.pasta
    k = _chave_braco(braco)
    if k not in BRACOS:
        conhecidos = ", ".join(sorted({p for p, _ in BRACOS.values()}))
        raise ValueError(f"braço desconhecido: {braco!r} (use {conhecidos}; outro canal: mb.Canal(\"Pasta\"))")
    return BRACOS[k]


def raiz_clips() -> Path:
    """`CLIPFORGE_CLIPS` ou, sem ela, `<raiz do repositório>\\Clips`. A pasta precisa existir."""
    env = os.environ.get("CLIPFORGE_CLIPS")
    raiz = Path(env) if env else REPO / "Clips"
    if not raiz.is_dir():
        raise FileNotFoundError(f"pasta Clips não encontrada: {raiz} (defina CLIPFORGE_CLIPS)")
    return raiz.resolve()


def nome_pasta(braco: "str | Canal", titulo: str) -> str:
    """«<Prefixo> - <Título> (carrossel motion)», com o título validado como nome de pasta."""
    _, prefixo = braco_info(braco)
    t = " ".join(str(titulo).split()).strip(" .")
    if not t:
        raise ValueError("título vazio")
    if _INVALIDOS.search(t) or t in (".", ".."):
        raise ValueError(f"título com caractere inválido para nome de pasta: {titulo!r}")
    if t.lower().endswith(SUFIXO.strip().lower()):
        t = t[: -len(SUFIXO.strip())].rstrip()
    return f"{prefixo} - {t}{SUFIXO}"


def pasta_entrega(braco: "str | Canal", titulo: str, clips: Path | None = None, criar: bool = True) -> Path:
    """`<Clips>\\Prontos\\<pasta do braço>\\<Prefixo> - <Título> (carrossel motion)`, criada (com a pasta
    do braço, se faltar). Nunca devolve um caminho dentro de `Clips\\Testes` nem fora de `Prontos`."""
    pasta_braco, _ = braco_info(braco)
    raiz = Path(clips).resolve() if clips is not None else raiz_clips()
    prontos = (raiz / PRONTOS).resolve()
    destino = (prontos / pasta_braco / nome_pasta(braco, titulo)).resolve()
    if destino.parent.parent != prontos:
        raise ValueError(f"pasta de entrega fora de {prontos}: {destino}")
    if any(p.lower() == PROIBIDA.lower() for p in destino.parts):
        raise ValueError(f"pasta de entrega dentro de «{PROIBIDA}»: {destino} (carrossel vai para Clips\\{PRONTOS})")
    if criar:
        destino.mkdir(parents=True, exist_ok=True)
    return destino


@dataclass(frozen=True)
class Pastas:
    """Organização da pasta de entrega. No topo só o MP4 9:16 e `capa.jpg`."""
    raiz: Path

    @property
    def slug(self) -> str:
        n = self.raiz.name
        return n[: -len(SUFIXO)] if n.endswith(SUFIXO) else n

    @property
    def trabalho(self) -> Path:
        return self.raiz / TRABALHO

    @property
    def conferencia(self) -> Path:
        return self.trabalho / CONFERENCIA

    @property
    def scripts(self) -> Path:
        return self.raiz / SCRIPTS

    @property
    def anteriores(self) -> Path:
        return self.trabalho / "anteriores"

    @property
    def capa(self) -> Path:
        return self.raiz / "capa.jpg"

    @property
    def estado(self) -> Path:
        return self.trabalho / "assets.json"

    @property
    def formatos(self) -> Path:
        return self.trabalho / "formatos.json"

    def feed(self, fmt: str = "4x5") -> Path:
        return self.raiz / f"feed-{fmt}"

    def mp4(self, versao: int, fmt: str = "9x16") -> Path:
        return self.raiz / f"{self.slug} - {fmt} (v{versao}).mp4"

    def fundo(self, fmt: str) -> Path:
        return self.scripts / f"fundo-{fmt}.png"

    def documento(self, fmt: str) -> Path:
        return self.trabalho / f"document-{fmt}.json"

    def plano(self, fmt: str, versao: int) -> Path:
        return self.trabalho / f"plan-{fmt}-v{versao}.json"

    def prancha(self, fmt: str, tag: str) -> Path:
        return self.trabalho / f"prancha-{fmt}-{tag}.png"

    def card(self, fmt: str, indice: int, versao: int) -> Path:
        return self.feed(fmt) / f"card-{indice:02d}-v{versao}.mp4"

    def criar(self) -> "Pastas":
        for p in (self.raiz, self.trabalho, self.conferencia, self.scripts):
            p.mkdir(parents=True, exist_ok=True)
        return self

    @classmethod
    def de(cls, braco: "str | Canal", titulo: str, clips: Path | None = None) -> "Pastas":
        return cls(pasta_entrega(braco, titulo, clips)).criar()


# ---------------------------------------------------------------- tema (paleta e tipografia)
_COR = re.compile(r"^#[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?$")


def cor(hexa: str, alfa: float | None = None) -> str:
    """Valida `#RRGGBB`/`#RRGGBBAA`; com `alfa` (0 a 1) devolve `#RRGGBBAA` (só no motor com alfa)."""
    if not isinstance(hexa, str) or not _COR.match(hexa):
        raise ValueError(f"cor inválida: {hexa!r} (use #RRGGBB ou #RRGGBBAA)")
    if alfa is None:
        return hexa
    if not 0 <= alfa <= 1:
        raise ValueError(f"alfa fora de 0 a 1: {alfa}")
    return hexa[:7] + f"{round(alfa * 255):02X}"


def misturar(frente: str, fundo: str, alfa: float) -> str:
    """Cor sólida equivalente a `frente` com opacidade `alfa` sobre `fundo` (para o motor sem alfa)."""
    f = [int(cor(frente)[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(cor(fundo)[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{int(bb + (ff - bb) * alfa + 0.5):02X}" for ff, bb in zip(f, b))


@dataclass(frozen=True)
class Tema:
    """Aparência de um carrossel. As cores e a fonte não têm valor de fábrica: um neutro só serviria num tipo de fundo
    (texto claro some em fundo claro), e a falta passaria calada. O que é enfeite vem desligado. Para partir de um
    tema pronto e mudar pouco, use `definir_tema(TEMA_..., destaque="#...")`."""
    fonte: str = ""
    peso_titulo: int = 600
    peso_texto: int = 400
    fundo: str = ""
    texto: str = ""
    destaque: str = ""             # sobretítulo e pílula comum
    acao: str = ""                 # pílula de ação
    tinta: str = ""                # texto sobre a pílula comum
    branco: str = ""               # a 3 % e 10 %, forma o cartão translúcido
    cinza: str = ""                # rótulo e rodapé
    grafite: str = ""
    brilho: str = ""               # cor do brilho do fundo
    curvas: bool = False           # curvas no lugar da grade do fundo
    grade: int = 0                 # passo da grade do fundo, em px; 0 não desenha
    alfa_brilho: int = 0           # força do brilho do fundo, de 0 (sem brilho) a 255
    rotulo: str | None = None      # rótulo do `translation_card`; None não desenha
    # entrada dos elementos secundários: nome de ENTRADAS ou uma função (x, y) -> quadros-chave
    entrada: "str | Callable[[float, float], list[dict]]" = "sobe"

    def __post_init__(self):
        faltam = [c for c in ("fonte", "fundo", "texto", "destaque", "acao", "tinta", "branco", "cinza", "grafite",
                              "brilho") if not getattr(self, c)]
        if faltam:
            raise ValueError(f"Tema sem {', '.join(faltam)}: diga a fonte e as cores do canal")

    @property
    def fonte_titulo(self) -> dict:
        return {"fontFamily": self.fonte, "fontWeight": self.peso_titulo}


# Paleta comum da Lotus e dos braços (manual 2027 da Shiva Labs) e tipografia dos kits. Escrita por inteiro só aqui.
TEMA_ECOSSISTEMA = Tema(fonte="Exo 2", peso_titulo=600, peso_texto=400, fundo="#0A0A0A", texto="#DDDDDD",
                        destaque="#EB7B88", acao="#BE1622", tinta="#0A0A0A", branco="#FFFFFF", cinza="#AAAAAA",
                        grafite="#272727", brilho="#BE1622", curvas=False, grade=72, alfa_brilho=80,
                        rotulo="Tradução:", entrada="sobe")
# Só cores do manual do IRISAC, nunca o vermelho nem os cinzas da Lotus: Cinza 200 no texto,
# Cinza 400 no rodapé e Grafite IRISAC (manual 2027, Neutros e apoio; correção de 21/12/2026).
TEMA_IRISAC = replace(TEMA_ECOSSISTEMA, fonte="Urbanist", peso_titulo=700, peso_texto=600, destaque="#F07A8D",
                      acao="#DA4A61", brilho="#DA4A61", texto="#D6D6DA", cinza="#A3A3A8", grafite="#131314",
                      curvas=True)
TEMAS = {"Shiva": TEMA_ECOSSISTEMA, "Irisac": TEMA_IRISAC, "Pixel": TEMA_ECOSSISTEMA,
         "Cygana": TEMA_ECOSSISTEMA, "AtomX": TEMA_ECOSSISTEMA}
TEMA = TEMA_ECOSSISTEMA


def definir_tema(tema: Tema | None = None, **mudancas) -> Tema:
    """Troca o tema usado pelos helpers (`definir_tema(TEMA_IRISAC)` ou `definir_tema(destaque=...)`)."""
    global TEMA
    TEMA = replace(tema or TEMA, **mudancas)
    return TEMA


def tema_do_braco(braco: "str | Canal") -> Tema:
    if isinstance(braco, Canal):
        if braco.tema is None:
            raise ValueError(f"o canal {braco.pasta!r} não tem tema: passe tema=mb.Tema(...) com as cores e a fonte dele")
        return braco.tema
    return TEMAS[braco_info(braco)[0]]


# ---------------------------------------------------------------- API local
class ErroApi(RuntimeError):
    pass


def api_base() -> str:
    return os.environ.get("CLIPFORGE_MOTION_API", API_PADRAO).rstrip("/")


def req(method: str, path: str, body=None, headers: dict | None = None, raw: bool = False, timeout: float = 600):
    """Chamada à API do motion. JSON por padrão; `raw=True` devolve bytes. Erro HTTP: ErroApi."""
    data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
    h = {"Content-Type": "application/json"} if body is not None and not isinstance(body, bytes) else {}
    h.update(headers or {})
    r = urllib.request.Request(api_base() + path, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            out = resp.read()
            return out if raw else (json.loads(out) if out else None)
    except urllib.error.HTTPError as e:
        raise ErroApi(f"{method} {path} -> {e.code}: {e.read().decode('utf-8', 'replace')}") from None
    except urllib.error.URLError as e:
        raise ErroApi(f"{method} {path}: API do motion fora do ar em {api_base()} ({e.reason})") from None


def upload(project: str, path: Path, name: str | None = None) -> str:
    """Sobe um arquivo local para o projeto e devolve o `assetId` (SVG vira PNG no upload)."""
    path = Path(path)
    boundary = uuid.uuid4().hex
    ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name or path.name}\"\r\n"
            f"Content-Type: {ctype}\r\n\r\n").encode() + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    return req("POST", f"/motion/projects/{project}/assets", body,
               {"Content-Type": f"multipart/form-data; boundary={boundary}"})["id"]


def esperar_job(job_id: str, intervalo: float = 5.0, limite: float = 1800) -> dict:
    """Acompanha o job até `completed`, `failed` ou `cancelled` (ErroApi se não terminar no limite)."""
    t0 = time.time()
    job = req("GET", f"/jobs/{job_id}")
    while job["status"] not in ("completed", "failed", "cancelled"):
        if time.time() - t0 > limite:
            raise ErroApi(f"job {job_id} sem terminar em {limite:.0f} s (status {job['status']})")
        time.sleep(intervalo)
        job = req("GET", f"/jobs/{job_id}")
    return job


def revisao_atual(pid: str) -> tuple[str, dict]:
    ws = req("GET", f"/motion/projects/{pid}")
    return ws["project"]["revisionId"], ws["document"]


def quadro_png(pid: str, rev: str, quadro: int) -> bytes:
    return req("GET", f"/motion/projects/{pid}/revisions/{rev}/frames/{quadro}", raw=True)


def baixar_cards(job_id: str, destino: Path, versao: int) -> list[dict]:
    """Baixa os cards do export v2 (`card-NN-vN.mp4` e `card-NN-vN-ultimo-quadro.png`)."""
    destino.mkdir(parents=True, exist_ok=True)
    cards = req("GET", f"/motion/renders/{job_id}/cards")
    for c in cards:
        i = c["index"]
        (destino / f"card-{i:02d}-v{versao}.mp4").write_bytes(req("GET", c["video"].removeprefix("/api"), raw=True))
        (destino / f"card-{i:02d}-v{versao}-ultimo-quadro.png").write_bytes(
            req("GET", c["poster"].removeprefix("/api"), raw=True))
    return cards


# ---------------------------------------------------------------- quadros-chave
def key(frame: int, x: float, y: float, scale: float = 1.0, opacity: float = 1.0, easing: str = "ease-out") -> dict:
    return {"frame": frame, "x": round(x, 2), "y": round(y, 2), "scale": scale, "opacity": opacity, "easing": easing}


def static(x: float, y: float) -> list[dict]:
    return [key(0, x, y, 1, 1, "linear")]


def rise(x: float, y: float) -> list[dict]:
    """Entrada secundária: sobe RISE_DY px e aparece em RISE_F quadros."""
    return [key(0, x, y + RISE_DY, 1, 0, "linear"), key(RISE_F, x, y, 1, 1, "ease-out")]


def aparece(x: float, y: float) -> list[dict]:
    """Entrada sem deslocamento: só a opacidade, em RISE_F quadros."""
    return [key(0, x, y, 1, 0, "linear"), key(RISE_F, x, y, 1, 1, "ease-out")]


ENTRADAS = {"sobe": rise, "aparece": aparece, "parada": static}


def entrada(x: float, y: float) -> list[dict]:
    """Quadros-chave da entrada secundária que o tema pede (`Tema.entrada`)."""
    e = TEMA.entrada
    if callable(e):
        return e(x, y)
    if e not in ENTRADAS:
        raise ValueError(f"entrada desconhecida: {e!r} (use {', '.join(ENTRADAS)} ou uma função)")
    return ENTRADAS[e](x, y)


def pulse(x: float, y: float, at: int) -> list[dict]:
    """Pulso de 1,05 em PULSE_F quadros a partir do quadro `at` (visível desde o quadro 0)."""
    h = PULSE_F // 2
    return [key(0, x, y, 1, 1, "linear"), key(at, x, y, 1, 1, "linear"),
            key(at + h, x, y, 1.05, 1, "ease-in-out"), key(at + PULSE_F, x, y, 1, 1, "ease-in-out")]


def punch(x: float, y: float) -> list[dict]:
    """Punch da virada: entra em 1,14, recua a 0,97 e assenta em 13 quadros."""
    return [key(0, x, y, 1.14, 1, "linear"), key(8, x, y, 0.97, 1, "ease-out"), key(13, x, y, 1, 1, "ease-in-out")]


# ---------------------------------------------------------------- camadas
def _checar_cores(d: dict) -> None:
    for k in ("fill", "color", "strokeColor"):
        if d.get(k) is not None:
            cor(d[k])


def layer(name: str, kind: str, start: int, end: int, w: float, h: float, keys: list[dict], fill: str | None = None,
          radius: int = 0, font: int = 60, text: str | None = None, asset: str | None = None, **style) -> dict:
    """Camada do documento v2. Campos de estilo com valor None são omitidos (o motor atual recusa o
    que não conhece; `strokeColor`, `strokeWidth` e `letterSpacing` só saem quando passados)."""
    d = {"id": str(uuid.uuid4()), "name": name, "kind": kind, "startFrame": int(start), "endFrame": int(end),
         "width": int(round(w)), "height": int(round(h)), "fill": fill or TEMA.branco, "radius": int(radius),
         "fontSize": int(font), "sourceStartFrame": 0, "keys": keys}
    d.update({k: v for k, v in style.items() if v is not None})
    if text is not None:
        d["text"] = text
    if asset is not None:
        d["assetId"] = asset
    _checar_cores(d)
    return d


def altura_texto(size: int, linhas: int = 1) -> int:
    """Uma linha de folga: o motor corta sem aviso o texto que passa da caixa."""
    return round((linhas + 1) * 1.2 * size)


def text(name: str, start: int, end: int, x: float, y: float, w: float, size: int, value: str,
         keys: list[dict] | None = None, fill: str | None = None, letter_spacing: float | None = None, **style) -> dict:
    """Texto com a fonte do tema (peso do título por padrão; passe `fontWeight` para o do texto)."""
    h = altura_texto(size, value.count("\n") + 1)
    return layer(name, "text", start, end, w, h, keys or static(x, y), fill=fill or TEMA.texto, font=size,
                 text=value, **(TEMA.fonte_titulo | {"letterSpacing": letter_spacing} | style))


def pill_h(size: int) -> int:
    return round(size * 1.8)


def pill(name: str, value: str, x: float, y: float, w: float, size: int, start: int, end: int,
         keys: list[dict] | None = None, fill: str | None = None, color: str | None = None, pad: float = 0.32,
         stroke_color: str | None = None, stroke_width: float | None = None,
         letter_spacing: float | None = None, **style) -> dict:
    """Pílula com âncora 0 / 0,5: o punch e o pulso crescem para a direita e não saem da área segura."""
    h = pill_h(size)
    return layer(name, "pill", start, end, w, h, keys or static(x, y), fill=fill or TEMA.destaque,
                 radius=round(h * 0.5), font=size, text=value, color=color or TEMA.tinta,
                 padding=round(size * pad), align="left", anchorX=0, anchorY=0.5,
                 **(TEMA.fonte_titulo | {"strokeColor": stroke_color, "strokeWidth": stroke_width,
                                         "letterSpacing": letter_spacing} | style))


def shape(name: str, start: int, end: int, x: float, y: float, w: float, h: float, fill: str, radius: int = 0,
          keys: list[dict] | None = None, stroke_color: str | None = None, stroke_width: float | None = None) -> dict:
    return layer(name, "shape", start, end, w, h, keys or static(x, y), fill=fill, radius=radius,
                 strokeColor=stroke_color, strokeWidth=stroke_width)


def image(name: str, start: int, end: int, x: float, y: float, w: float, h: float, asset: str,
          keys: list[dict] | None = None) -> dict:
    return layer(name, "image", start, end, w, h, keys or static(x, y), asset=asset)


def background(a: dict, d: int) -> dict:
    """Fundo da marca do formato (asset `fundo`, tamanho W × H de `a`)."""
    return image("Fundo", 0, d, 0, 0, a.get("W", 1080), a["H"], a["fundo"])


# ---------------------------------------------------------------- componentes de marca
def overline(f: dict, d: int, value: str, y: float | None = None, start: int = 0, fill: str | None = None,
             letter_spacing: float | None = None, size: int = 32, estrela: str | None = None) -> list[dict]:
    """Sobretítulo do manual: traço curto (40 × 4) + caixa alta em 32 px na cor de destaque, parado.
    `letter_spacing` só vai para o motor que aceita `letterSpacing`. `estrela` (IRISAC): asset da estrela do
    logotipo (`ilustracao.estrela_irisac`), que entra no lugar do traço, como manda o manual dele. É opção, e não
    regra do tema, para o script de um carrossel já aprovado continuar dando o mesmo documento."""
    y = f["HEAD"] if y is None else y
    x, c = f["X"], fill or TEMA.destaque
    meio = y + round(size * 0.56) + 2
    marca = (image("Sobretítulo: estrela", start, d, x, meio - 20, 40, 40, estrela) if estrela
             else shape("Sobretítulo: traço", start, d, x, y + round(size * 0.56), 40, 4, c, 2))
    return [marca,
            text(f"Sobretítulo: {value}", start, d, x + 56, y, f.get("TW", 840) - 56, size, value.upper(), fill=c,
                 letter_spacing=letter_spacing)]


DO_TEMA = "\0tema"          # «use o que o tema diz»: None já quer dizer «sem rótulo»


def translation_card(f: dict, d: int, lines: str, keyword: str | None = None, start: int = SEC_AT,
                     punch_kw: bool = False, rotulo: str | None = DO_TEMA, size: int = 64,
                     linhas_min: int = 2, translucido: bool = False, alfa_fundo: float = 0.03,
                     alfa_borda: float = 0.10, borda: int = 2, raio: int = 24) -> list[dict]:
    """Card translúcido do manual (fundo branco a 3 %, borda a 10 %, cantos de 24 px) com rótulo e texto.

    Padrão: duas formas sólidas (borda e fundo misturados sobre o fundo do tema), que o motor atual
    desenha. `translucido=True` usa uma forma só com `#RRGGBBAA` e `strokeColor`/`strokeWidth`
    (motor com alfa e contorno). Entra no quadro `start` com a entrada do tema (texto com STAGGER); com
    `start=0` fica parado desde o quadro 0 (virada). `keyword` vira pílula abaixo do texto. O rótulo vem do
    tema (`Tema.rotulo`); `rotulo=None` tira só neste card."""
    rotulo = TEMA.rotulo if rotulo == DO_TEMA else rotulo
    X, y0, w = f["X"], f["CARD_Y"], f["CW"]
    pad, lab = 40, (40 if rotulo else 0)
    lh = round(size * 1.2)
    n = lines.count("\n") + 1
    gap = 16 if rotulo else 0
    inner = lab + gap + n * lh + (pill_h(72) + 8 if keyword else 0)
    h = max(pad * 2 + lab + gap + linhas_min * lh, pad * 2 + inner)
    mv = static if start == 0 else entrada
    t2 = start if start == 0 else start + STAGGER
    if translucido:
        L = [shape("Card", start, d, X, y0, w, h, cor(TEMA.branco, alfa_fundo), raio, mv(X, y0),
                   stroke_color=cor(TEMA.branco, alfa_borda), stroke_width=borda)]
    else:
        L = [shape("Card: borda", start, d, X, y0, w, h, misturar(TEMA.branco, TEMA.fundo, alfa_borda), raio, mv(X, y0)),
             shape("Card: fundo", start, d, X + borda, y0 + borda, w - 2 * borda, h - 2 * borda,
                   misturar(TEMA.branco, TEMA.fundo, alfa_fundo), raio - borda, mv(X + borda, y0 + borda))]
    if rotulo:
        L.append(text(rotulo, start, d, X + pad, y0 + pad, w - 2 * pad, lab, rotulo, fill=TEMA.cinza,
                      keys=mv(X + pad, y0 + pad)))
    ty = y0 + pad + lab + gap
    L.append(text("Tradução", t2, d, X + pad, ty, w - 2 * pad, size, lines, keys=mv(X + pad, ty),
                  fontWeight=TEMA.peso_texto))
    if keyword:
        py = ty + n * lh + 8
        keys = punch(X + pad, py) if punch_kw else mv(X + pad, py)
        L.append(pill(f"Pílula: {keyword}", keyword, X + pad, py, w - 2 * pad, 72, t2, d, keys))
    return L


# ---------------------------------------------------------------- cards ilustrados (padrão de 14/12/2026)
# O Leon pediu em 14/12/2026, no carrossel da AtomX «Ninguém acha o cabo?»: ilustração em todo card («só texto
# fica paia»), boas práticas do manual da marca e prévia antes do render. As ilustrações são HTML/SVG feitas
# por `ilustracao.py` (PNG 2x pelo Chrome headless, card translúcido do manual, fundo transparente).
ILUS_W = 660            # largura de desenho das ilustrações, em px (o PNG sai em 2x)
ILUS_9X16 = dict(IMG_Y=852, IMG_W=640)   # zona de conteúdo: com a subida de 24 px, a base fica até y 1.244
ILUS_4X5 = dict(IMG_Y=690, IMG_W=760)


def ilustracao_camada(f: dict, d: int, asset: str, y: float, altura_desenho: int = 380, nome: str = "Ilustração",
                      start: int = SEC_AT + STAGGER, w: float | None = None) -> dict:
    """Camada da ilustração (PNG de `ilustracao.py`, desenhado com ILUS_W de largura) na largura `f["IMG_W"]`.

    Entra com os secundários (quadro 14), como o tema pede. Com `start=0` (capa e virada) fica parada desde o quadro 0. Confira
    que `y + altura + RISE_DY` cabe na área segura: a base passa da zona durante a subida."""
    w = f["IMG_W"] if w is None else w
    h = round(w * altura_desenho / ILUS_W)
    keys = static(f["X"], y) if start == 0 else entrada(f["X"], y)
    return image(nome, start, d, f["X"], y, w, h, asset, keys=keys)


def cabecalho_item(f: dict, d: int, numero: str | int, sobre: str, letter_spacing: float | None = 8,
                   y: float | None = None) -> list[dict]:
    """Número do item («01») como pílula secundária do manual (fundo branco a 3 %, contorno branco a 25 %,
    número em rosa) na linha do sobretítulo, e o sobretítulo espaçado ao lado. Libera a zona de conteúdo
    para a ilustração. `y` padrão: `f["NUM_Y"]` (288 no 9:16, 88 no 4:5)."""
    y = f["NUM_Y"] if y is None else y
    num = str(numero).zfill(2)
    L = [pill(f"Número {num}", num, f["X"], y, 200, 40, 0, d, fill=cor(TEMA.branco, 0.03), color=TEMA.destaque,
              stroke_color=cor(TEMA.branco, 0.25), stroke_width=2)]
    return L + overline(dict(f, X=f["X"] + 96, TW=f.get("TW", 840) - 96), d, sobre, y + 18,
                        letter_spacing=letter_spacing)


def assinatura(f: dict, d: int, logo_asset: str, logo_ar: float, y: float, slogan: str, site: str,
               logo_h: int = 96, w: float | None = None) -> list[dict]:
    """Assinatura do fecho num card translúcido do manual (branco a 3 %, borda a 10 %, cantos de 24 px):
    logotipo vertical à esquerda (`logo_h` ≥ 80 px, o mínimo dos manuais) com 40 px de respiro, slogan
    e site à direita. Tudo parado desde o quadro 0."""
    X, w = f["X"], (f.get("CW", 660) if w is None else w)
    lw = round(logo_h * logo_ar)
    tx = X + 40 + lw + 32
    tw = w - (tx - X) - 20
    return [shape("Card da assinatura", 0, d, X, y, w, logo_h + 80, cor(TEMA.branco, 0.03), 24,
                  stroke_color=cor(TEMA.branco, 0.10), stroke_width=2),
            image("Logo", 0, d, X + 40, y + 40, lw, logo_h, logo_asset),
            text("Slogan", 0, d, tx, y + 50, tw, 36, slogan, fill=TEMA.texto, fontWeight=TEMA.peso_texto),
            text("Site", 0, d, tx, y + 100, tw, 36, site, fill=TEMA.cinza, fontWeight=TEMA.peso_texto)]


# ---------------------------------------------------------------- documento
def cena(nome: str, quadros: int, transicao: str, camadas: list[dict], fundo: str | None = None,
         quadros_transicao: int | None = None) -> dict:
    """Cena v2: `cut` sem quadros de transição; `slide`/`fade` com SLIDE quadros por padrão."""
    if transicao not in ("cut", "slide", "fade"):
        raise ValueError(f"transição inválida: {transicao!r}")
    tf = 0 if transicao == "cut" else (SLIDE if quadros_transicao is None else quadros_transicao)
    if len(camadas) > LIMITE_CAMADAS:
        raise ValueError(f"cena «{nome}» com {len(camadas)} camadas (o motor aceita {LIMITE_CAMADAS})")
    return {"id": str(uuid.uuid4()), "name": nome, "durationFrames": int(quadros), "background": fundo or TEMA.fundo,
            "layers": camadas, "transition": transicao, "transitionFrames": tf}


def documento(f: dict, cenas: list[dict], trilha: str | None = None, fundo: str | None = None,
              audio: dict | None = None) -> dict:
    """Documento v2 com cenas. A trilha (assetId) cobre o vídeo inteiro, em volume 1 e sem fades; `audio` troca
    qualquer campo dela (`volume`, `fadeInFrames`, `fadeOutFrames`, `startFrame`, `sourceStartFrame`...)."""
    if not 1 <= len(cenas) <= LIMITE_CENAS:
        raise ValueError(f"{len(cenas)} cenas (o motor aceita de 1 a {LIMITE_CENAS})")
    total = sum(c["durationFrames"] for c in cenas)
    if total > LIMITE_QUADROS:
        raise ValueError(f"{total} quadros (o motor aceita até {LIMITE_QUADROS}, {LIMITE_QUADROS // FPS} s: "
                         f"corte cards ou divida em dois carrosséis)")
    doc = {"contract": "clipforge.motion-document", "version": 2, "durationFrames": total,
           "background": fundo or TEMA.fundo, "layers": [], "width": f["W"], "height": f["H"], "scenes": cenas}
    if trilha:
        doc["audio"] = {"assetId": trilha, "startFrame": 0, "endFrame": total, "sourceStartFrame": 0,
                        "volume": 1.0, "fadeInFrames": 0, "fadeOutFrames": 0} | (audio or {})
    return doc


def documento_semente(f: dict) -> dict:
    """Documento mínimo para criar o projeto antes de subir a mídia. Projeto novo nasce com `color`: o MP4 sai
    com a cor pedida (`salvar_revisao` mantém o campo nas revisões seguintes)."""
    return documento(f, [cena("Cena 1", 30, "cut", [])]) | {"color": COR_FIEL}


# ---------------------------------------------------------------- tempos
class Card(NamedTuple):
    """Linha de CARDS: nome, texto contado, quadros e transição de entrada (`cut`, `slide`, `fade`)."""
    nome: str
    texto: str
    quadros: int
    transicao: str = "cut"


ASPAS = "«»“”\"‘’„‟‹›"


def contar_caracteres(texto: str, ignorar: Iterable[str] = ()) -> int:
    """Caracteres lidos no card: sem aspas, sem sobretítulo e sem rótulo (passe-os em `ignorar`).
    Quebras de linha e espaços repetidos contam como um espaço."""
    t = texto
    for s in sorted((s for s in ignorar if s), key=len, reverse=True):
        t = t.replace(s, " ")
    t = t.translate({ord(c): None for c in ASPAS})
    return len(" ".join(t.split()))


def tempo_formula(chars: int) -> float:
    """1,0 s + máx(1,5 s; caracteres ÷ 15), para cima em 0,5 s, mínimo 3,0 s."""
    s = 1.0 + max(1.5, chars / 15)
    return max(3.0, math.ceil(round(s * 2, 9)) / 2)


def tempo_card(texto: str, minimo: float = 0.0, ignorar: Iterable[str] = ()) -> float:
    return max(tempo_formula(contar_caracteres(texto, ignorar)), minimo)


def quadros_para(texto: str, minimo: float = 0.0, ignorar: Iterable[str] = (), fps: int = FPS) -> int:
    """Quadros que o card precisa pela fórmula (ou pelo mínimo fixo, se maior)."""
    return int(round(tempo_card(texto, minimo, ignorar) * fps))


def tabela_tempos(cards: list, minimos: dict | None = None, ignorar: Iterable[str] = (), fps: int = FPS) -> list[dict]:
    """Uma linha por card: caracteres, fórmula, mínimo fixo, tempo no vídeo e se está ok.
    `minimos` = {índice: segundos} (capa 3,5 s, piso da virada 4,0 s, fecho 3,0 s...)."""
    minimos, ignorar = minimos or {}, tuple(ignorar)
    linhas = []
    for i, c in enumerate(cards):
        nome, texto, quadros = c[0], c[1], c[2]
        n = contar_caracteres(texto, ignorar)
        formula = tempo_formula(n)
        precisa = max(formula, minimos.get(i, 0.0))
        linhas.append({"nome": nome, "caracteres": n, "formula": formula, "minimo": minimos.get(i),
                       "precisa": precisa, "video": quadros / fps, "ok": quadros / fps >= precisa - 1e-9})
    return linhas


def leitura(cards: list, minimos: dict | None = None, ignorar: Iterable[str] = (), fps: int = FPS) -> bool:
    """Imprime a tabela de tempos e o BPM da trilha; devolve False se algum card está curto."""
    linhas = tabela_tempos(cards, minimos, ignorar, fps)
    print("card | caracteres | fórmula | no vídeo")
    for r in linhas:
        extra = f" (mínimo {r['minimo']:.1f} s)" if r["minimo"] else ""
        print(f"{r['nome']} | {r['caracteres']} | {r['precisa']:.1f} s{extra} | {r['video']:.1f} s "
              f"{'ok' if r['ok'] else 'CURTO'}")
    total = sum(c[2] for c in cards)
    print(f"total {total} quadros = {total / fps:g} s")
    print(resumo_bpm(cards, fps=fps))
    return all(r["ok"] for r in linhas)


def cortes(cards: list, fps: int = FPS) -> dict:
    """Tempos (s) dos cortes secos depois da capa, a virada (o primeiro), o fecho (o último) e o total."""
    t, secos = 0, []
    for i, c in enumerate(cards):
        if i > 0 and (c[3] if len(c) > 3 else "cut") == "cut":
            secos.append(Fraction(t, fps))
        t += c[2]
    if not secos:
        raise ValueError("nenhum corte seco depois da capa: não há virada para a trilha")
    return {"cortes": secos, "virada": secos[0], "fecho": secos[-1], "total": Fraction(t, fps)}


def bpm_para_cortes(cards: list, lo: float = 90, hi: float = 170, fps: int = FPS) -> list[float]:
    """BPMs (de `lo` a `hi`) em que a virada e o fim caem numa linha de compasso e todos os cortes
    secos caem na batida. É a mesma conta do `musicgen.py --cuts`."""
    c = cortes(cards, fps)
    span = c["total"] - c["virada"]
    ok = []
    for bars in range(1, 65):
        bar = span / bars
        bpm = Fraction(240) / bar
        if lo <= bpm <= hi and all(((x - c["virada"]) / (bar / 4)).denominator == 1 for x in c["cortes"]):
            ok.append(float(bpm))
    return sorted(ok)


def _s(x) -> str:
    return f"{float(x):g}"


def resumo_bpm(cards: list, lo: float = 90, hi: float = 170, fps: int = FPS) -> str:
    try:
        c = cortes(cards, fps)
    except ValueError as e:
        return f"trilha: {e}"
    ok = bpm_para_cortes(cards, lo, hi, fps)
    lista = ", ".join(f"{b:g}" for b in ok) or "nenhum (ajuste a duração de um card)"
    cuts = ",".join(_s(x) for x in c["cortes"])
    return (f"trilha: virada {_s(c['virada'])} s, fecho {_s(c['fecho'])} s, total {_s(c['total'])} s; "
            f"BPM com os cortes na batida ({lo:g}-{hi:g}): {lista}\n"
            f"  musicgen.py --mood <mood> --duration {_s(c['total'])} --drop-at {_s(c['virada'])} "
            f"--cuts {cuts} --hit-at {_s(c['fecho'])} --register")


# ---------------------------------------------------------------- imagens e conferência
def png_tamanho(path: Path) -> tuple[int, int]:
    """(largura, altura) lidas do cabeçalho IHDR do PNG."""
    with open(path, "rb") as fh:
        head = fh.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        raise ValueError(f"{path}: não é PNG")
    return struct.unpack(">II", head[16:24])


def salvar_png(path: Path, rgb: np.ndarray) -> Path:
    """Grava um PNG RGB de 8 bits (sem dependências além de numpy e zlib)."""
    a = np.ascontiguousarray(np.clip(rgb, 0, 255).astype(np.uint8))
    h, w = a.shape[:2]
    if a.ndim != 3 or a.shape[2] != 3:
        raise ValueError("salvar_png espera uma matriz (altura, largura, 3)")
    raw = np.hstack([np.zeros((h, 1), np.uint8), a.reshape(h, w * 3)]).tobytes()

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    path = Path(path)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    return path


def png_rgb(path: Path, w: int | None = None, h: int | None = None) -> np.ndarray:
    """Imagem (PNG, JPG...) como matriz (h, w, 3) int16, decodificada pelo ffmpeg."""
    if w is None or h is None:
        w, h = png_tamanho(path)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8)[: w * h * 3].reshape(h, w, 3).astype(np.int16)


def mascara_fora(w: int, h: int, zonas: Iterable[tuple[int, int, int, int]]) -> np.ndarray:
    """True onde fica FORA das zonas seguras (x0, y0, x1, y1; x1 e y1 exclusivos)."""
    m = np.ones((h, w), bool)
    for x0, y0, x1, y1 in zonas:
        m[y0:y1, x0:x1] = False
    return m


def tinta(img: np.ndarray, fundo: np.ndarray, limiar: int = 18) -> np.ndarray:
    """Pixels que diferem do fundo (texto, pílula, card, logotipo) por mais de `limiar` num canal."""
    return np.abs(img.astype(np.int16) - fundo.astype(np.int16)).max(axis=2) > limiar


def caixa(ink: np.ndarray) -> tuple[int, int, int, int] | None:
    ys, xs = np.nonzero(ink)
    return (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())) if len(xs) else None


def fora_da_area(img: np.ndarray, fundo: np.ndarray, zonas, limiar: int = 18) -> tuple[int, tuple | None]:
    """(pixels de tinta fora das zonas seguras, caixa de toda a tinta) de um quadro."""
    ink = tinta(img, fundo, limiar)
    h, w = ink.shape
    return int((ink & mascara_fora(w, h, zonas)).sum()), caixa(ink)


def outside_safe(png: Path, fundo_png: Path, zonas, limiar: int = 18) -> tuple[int, tuple | None]:
    """`fora_da_area` lendo o PNG do quadro e o PNG do fundo."""
    w, h = png_tamanho(fundo_png)
    return fora_da_area(png_rgb(png, w, h), png_rgb(fundo_png, w, h), zonas, limiar)


def quadros_do_video(mp4: Path, w: int, h: int):
    """Gera cada quadro do vídeo como (h, w, 3) int16 (ffmpeg em pipe)."""
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(mp4), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         stdout=subprocess.PIPE)
    n = w * h * 3
    try:
        while True:
            b = p.stdout.read(n)
            if len(b) < n:
                break
            yield np.frombuffer(b, np.uint8).reshape(h, w, 3).astype(np.int16)
    finally:
        p.stdout.close()
        p.wait()


def varrer_video(mp4: Path, fundo_png: Path, zonas, pular: Iterable[int] = (), limiar: int = 24) -> dict:
    """Área segura quadro a quadro contra o PNG do fundo. `pular` = quadros de transição (o card entra
    de fora de propósito). -> {quadros, pior: (px, quadro), quadro0: caixa da tinta no quadro 0}."""
    w, h = png_tamanho(fundo_png)
    bg = png_rgb(fundo_png, w, h)
    mask = mascara_fora(w, h, zonas)
    pular = set(pular)
    pior, q0, n = (0, -1), None, 0
    for i, img in enumerate(quadros_do_video(mp4, w, h)):
        n += 1
        ink = tinta(img, bg, limiar)
        if i == 0:
            q0 = caixa(ink)
        if i in pular:
            continue
        bad = int((ink & mask).sum())
        if bad > pior[0]:
            pior = (bad, i)
    return {"quadros": n, "pior": pior, "quadro0": q0}


def quadros_de_transicao(doc: dict) -> set[int]:
    """Quadros do vídeo único em que uma cena entra com slide/fade."""
    out, t = set(), 0
    for s in doc["scenes"]:
        if s.get("transition") in ("slide", "fade"):
            out.update(range(t, t + int(s.get("transitionFrames") or 0)))
        t += s["durationFrames"]
    return out


def loudness(mp4: Path) -> tuple[float, float]:
    """(LUFS integrados, pico real em dBTP) pelo filtro ebur128 do ffmpeg."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(mp4), "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    s = r[r.rfind("Summary:"):]
    m_i = re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", s)
    m_p = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", s)
    if not m_i or not m_p:
        raise RuntimeError(f"{mp4}: ebur128 sem resumo (o arquivo tem áudio?)")
    return float(m_i.group(1)), float(m_p.group(1))


ALVO_LUFS, TOLERANCIA_LUFS, MAX_DBTP = -14.0, 1.0, -1.0


def avaliar_som(lufs: float, dbtp: float, alvo: float = ALVO_LUFS, tol: float = TOLERANCIA_LUFS,
                max_tp: float = MAX_DBTP) -> list[str]:
    """Problemas de som: LUFS fora de alvo ± tol, pico real acima de max_tp. Lista vazia = ok."""
    out = []
    if not abs(lufs - alvo) <= tol:
        out.append(f"loudness {lufs:g} LUFS fora de {alvo:g} ± {tol:g}")
    if dbtp > max_tp:
        out.append(f"pico real {dbtp:g} dBTP acima de {max_tp:g}")
    return out


def guias(src: Path, dst: Path, zonas) -> None:
    """Cópia do quadro com as zonas seguras em ciano."""
    boxes = ",".join(f"drawbox=x={x0}:y={y0}:w={x1 - x0}:h={y1 - y0}:color=0x00FFFF@0.8:t=3" for x0, y0, x1, y1 in zonas)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf", boxes, str(dst)], check=True)


# ---------------------------------------------------------------- estado, quadros e render
def ler_estado(pastas: Pastas) -> dict:
    return json.loads(pastas.estado.read_text(encoding="utf-8")) if pastas.estado.exists() else {}


def salvar_estado(pastas: Pastas, st: dict) -> None:
    pastas.trabalho.mkdir(parents=True, exist_ok=True)
    pastas.estado.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def salvar_formatos(pastas: Pastas, fmt: dict) -> None:
    """`trabalho\\formatos.json`: tamanho, zonas seguras e áudio de cada formato (lido pelo verificar.py)."""
    dados = {k: {"W": f["W"], "H": f["H"], "safe": [list(z) for z in f["safe"]], "audio": bool(f.get("audio"))}
             for k, f in fmt.items()}
    pastas.formatos.write_text(json.dumps(dados, indent=1), encoding="utf-8")


def frames(pastas: Pastas, nome_fmt: str, f: dict, pid: str, rev: str, doc: dict, tag: str) -> list[str]:
    """PNGs de conferência (início, fim do deslize, quadro 28 e último de cada cena), relatório de área
    segura e prancha com as guias. Devolve as linhas do relatório."""
    out = pastas.conferencia / nome_fmt
    out.mkdir(parents=True, exist_ok=True)
    fundo = pastas.fundo(nome_fmt)
    start, files, report = 0, [], []
    for i, scene in enumerate(doc["scenes"], start=1):
        d = scene["durationFrames"]
        tf = int(scene.get("transitionFrames") or 0) if scene.get("transition") in ("slide", "fade") else 0
        for label, q in (("a", start), ("b", start + tf), ("c", start + min(28, d - 1)), ("d", start + d - 1)):
            p = out / f"{tag}-card{i:02d}{label}-q{q:03d}.png"
            p.write_bytes(quadro_png(pid, rev, q))
            if label != "a" or not tf:
                n, box = outside_safe(p, fundo, f["safe"])
                report.append(f"card {i} q{q:03d}: fora da área segura = {n} px; caixa da tinta = {box}")
            if label in ("b", "d"):
                g = out / f"{tag}-card{i:02d}{label}-guias.png"
                guias(p, g, f["safe"])
                files.append(g)
        start += d
    (out / f"{tag}-area-segura.txt").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))
    lst = out / f"{tag}-lista.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in files), encoding="utf-8")
    largura = 270
    scale = f"{largura}:{round(largura * f['H'] / f['W'])}"
    sheet = pastas.prancha(nome_fmt, tag)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-vf",
                    f"scale={scale},pad=iw+8:ih+8:4:4:color=#555555,tile={len(doc['scenes'])}x2",
                    "-frames:v", "1", str(sheet)], check=True)
    print("prancha", sheet)
    return report


def _aposentar(pastas: Pastas, nome_fmt: str) -> None:
    """Move os MP4 de versões anteriores do topo para `trabalho\\anteriores` (no topo fica só o último)."""
    for p in pastas.raiz.glob(f"{glob_escape(pastas.slug)} - {nome_fmt} (v*).mp4"):
        pastas.anteriores.mkdir(parents=True, exist_ok=True)
        shutil.move(str(p), str(pastas.anteriores / p.name))


def glob_escape(s: str) -> str:
    return re.sub(r"([\[\]*?])", r"[\1]", s)


def render(pastas: Pastas, nome_fmt: str, f: dict, pid: str, rev: str) -> dict:
    """Renderiza a revisão e baixa: com áudio, o MP4 no topo e a capa (quadro 0) em `capa.jpg`; sem
    áudio, os cards em `feed-<fmt>\\` e o vídeo inteiro (só para conferência) em `trabalho\\`."""
    job = req("POST", f"/motion/projects/{pid}/revisions/{rev}/render")
    t0 = time.time()
    job = esperar_job(job["id"]) if job["status"] not in ("completed",) else job
    jid = job["id"]
    print(nome_fmt, "job", jid, job["status"], f"{time.time() - t0:.0f}s", job.get("errorMessage") or "")
    if job["status"] != "completed":
        raise ErroApi(f"render {nome_fmt} terminou em {job['status']}: {job.get('errorMessage') or ''}")
    st = ler_estado(pastas)
    n = st.setdefault("renders", {}).get(nome_fmt, 0) + 1
    st["renders"][nome_fmt] = n
    salvar_estado(pastas, st)
    video = req("GET", f"/motion/renders/{jid}", raw=True)
    if f.get("audio"):
        _aposentar(pastas, nome_fmt)
        pastas.mp4(n, nome_fmt).write_bytes(video)
        png = pastas.trabalho / f"capa-v{n}.png"
        png.write_bytes(quadro_png(pid, rev, 0))
        jpg = pastas.trabalho / f"capa-v{n}.jpg"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(png), "-q:v", "2", str(jpg)], check=True)
        shutil.copyfile(jpg, pastas.capa)
        saida = pastas.mp4(n, nome_fmt)
    else:
        saida = pastas.trabalho / f"carrossel-{nome_fmt}-v{n}.mp4"
        saida.write_bytes(video)
        for c in baixar_cards(jid, pastas.feed(nome_fmt), n):
            print("card", c["index"], c["name"], c["durationFrames"], "quadros")
    plano = {"project": pid, "revision": rev, "job": jid, "render": n, "arquivo": saida.name}
    pastas.plano(nome_fmt, n).write_text(json.dumps(plano, indent=1), encoding="utf-8")
    print("salvo", saida)
    return plano


def salvar_revisao(pastas: Pastas, nome_fmt: str, pid: str, esperado: str, doc: dict,
                   atual: dict | None = None) -> str:
    """Salva `doc` como nova revisão. `color` acompanha o projeto, e não o script: um carrossel que nasceu com o
    campo continua com ele, e um antigo não o ganha ao ser revisado (peça aprovada não muda de aparência). Um
    `color` posto pelo próprio `build()` vale. `atual` é o documento vigente; sem ele, a API é consultada."""
    if "color" not in doc:
        cor = (revisao_atual(pid)[1] if atual is None else atual).get("color")
        doc = doc | ({"color": cor} if cor else {})
    pastas.documento(nome_fmt).write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    saved = req("PUT", f"/motion/projects/{pid}", {"expectedRevisionId": esperado, "document": doc})
    rev = saved["project"]["revisionId"]
    print(nome_fmt, "revisão", rev, "quadros", doc["durationFrames"])
    return rev


# ---------------------------------------------------------------- fluxo completo
def _copiar_script(pastas: Pastas, script: Path | None) -> None:
    if script is None or not script.is_file():
        return
    alvo = pastas.scripts / script.name
    if alvo.resolve() != script.resolve() and (not alvo.exists() or alvo.read_bytes() != script.read_bytes()):
        shutil.copyfile(script, alvo)
        print("script copiado para", alvo)


def garantir_fundo(pastas: Pastas, nome_fmt: str, f: dict, cor_brilho: str | None,
                   pronto: Path | None = None) -> Path:
    """Gera `scripts\\fundo-<fmt>.png` com o brilho na cor da marca se ainda não existir, ou copia o PNG
    `pronto` do canal, que precisa ter o tamanho do formato. O PNG de um carrossel que já existe nunca é
    refeito: peça aprovada não muda quando o padrão muda."""
    p = pastas.fundo(nome_fmt)
    if not p.exists() and pronto is not None:
        if png_tamanho(Path(pronto)) != (f["W"], f["H"]):
            raise ValueError(f"fundo {pronto} com {png_tamanho(Path(pronto))} px; o formato {nome_fmt} pede "
                             f"{f['W']} × {f['H']}")
        shutil.copyfile(pronto, p)
        print("fundo copiado", p)
    if not p.exists():
        if str(SCRIPTS_DIR) not in sys.path:
            sys.path.insert(0, str(SCRIPTS_DIR))
        import fundo_marca
        fundo_marca.gerar(p, f["W"], f["H"], cor_brilho or TEMA.brilho, base=TEMA.fundo, curvas=TEMA.curvas,
                          grade=TEMA.grade, alfa=TEMA.alfa_brilho)
        print("fundo gerado", p)
    return p


USO = """uso: python <carrossel>.py [tempos | create | revise [tag] | frames [tag] | render] [--aceitar-curto]
  tempos   só imprime a tabela de tempos e o comando da trilha (sem API e sem criar a pasta)
  create   cria os projetos, sobe fundo, mídias e trilha, salva e tira os quadros (rev1)
  revise   nova revisão de todos os formatos (expectedRevisionId) e quadros
  frames   só os quadros da revisão vigente
  render   renderiza todos e baixa MP4, capa e cards"""


def executar(*, braco: "str | Canal", titulo: str, cards: list, fmt: dict, build: Callable[[str, dict], dict],
             midias: dict | None = None, trilha: Path | None = None, minimos: dict | None = None,
             ignorar: Iterable[str] = (), cor_brilho: str | None = None, argv: list[str] | None = None,
             script: Path | None | bool = None, clips: Path | None = None, destino: Path | None = None,
             fundos: dict | None = None) -> int:
    """Fluxo de um carrossel: pasta de entrega, tabela de tempos, fundos, projetos, revisões, quadros e render.

    `build(nome_fmt, a)` devolve o documento; `a` traz `project`, `fundo`, os assetIds de `midias`
    ({nome: caminho}), `trilha` (formatos com áudio), `W` e `H`. `fmt` = {nome: {W, H, safe, audio, ...}}.
    `braco` é o nome de um braço da Lotus ou um `Canal`. `destino` põe a entrega numa pasta escolhida, fora de
    `Clips\\Prontos`. `fundos` = {formato: PNG do canal} no lugar do fundo gerado.
    `script`: o arquivo do carrossel, copiado para `scripts\\` (padrão: o script em execução; False não copia)."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    argv = list(sys.argv[1:] if argv is None else argv)
    aceitar = "--aceitar-curto" in argv
    argv = [a for a in argv if a != "--aceitar-curto"]
    if argv and argv[0] in ("-h", "--help"):
        print(USO)
        return 0
    cmd = argv[0] if argv else "create"
    tag = argv[1] if len(argv) > 1 else "rev"
    if cmd not in ("tempos", "create", "revise", "frames", "render"):
        print(USO, file=sys.stderr)
        return 2
    if cmd == "tempos":
        return 0 if leitura(cards, minimos, ignorar) else 1
    # Só vale se o script não escolheu um tema: `definir_tema` troca TEMA por uma cópia. Sem isto, o canal que o esquece
    # sairia com o tema inicial do módulo, que é o da Lotus.
    if isinstance(braco, Canal) and TEMA is TEMA_ECOSSISTEMA:
        definir_tema(tema_do_braco(braco))
    pastas = Pastas(Path(destino).resolve() if destino else pasta_entrega(braco, titulo, clips)).criar()
    print("pasta de entrega:", pastas.raiz)
    if script is None and getattr(sys.modules.get("__main__"), "__file__", None):
        script = Path(sys.modules["__main__"].__file__).resolve()
    if script:
        _copiar_script(pastas, Path(script))
    if not leitura(cards, minimos, ignorar) and not aceitar:
        print("card mais curto que a fórmula: ajuste CARDS (ou rode com --aceitar-curto)", file=sys.stderr)
        return 2
    salvar_formatos(pastas, fmt)
    st = ler_estado(pastas)
    try:
        if cmd == "create":
            for nome_fmt, f in fmt.items():
                if nome_fmt in st:
                    print(f"{nome_fmt}: projeto já criado ({st[nome_fmt]['project']}); use revise", file=sys.stderr)
                    continue
                fundo = garantir_fundo(pastas, nome_fmt, f, cor_brilho, (fundos or {}).get(nome_fmt))
                label = {"9x16": "9:16", "4x5": "feed 4:5"}.get(nome_fmt, nome_fmt)
                semente = documento_semente(f)
                created = req("POST", "/motion/projects", {"name": f"{pastas.slug} ({label})", "document": semente})
                pid = created["project"]["id"]
                a = {"project": pid, "fundo": upload(pid, fundo)}
                for nome, caminho in (midias or {}).items():
                    a[nome] = upload(pid, Path(caminho))
                if f.get("audio") and trilha:
                    a["trilha"] = upload(pid, Path(trilha), "trilha" + Path(trilha).suffix.lower())
                st[nome_fmt] = a
                salvar_estado(pastas, st)
                doc = build(nome_fmt, a | {"W": f["W"], "H": f["H"]})
                rev = salvar_revisao(pastas, nome_fmt, pid, created["project"]["revisionId"], doc, semente)
                frames(pastas, nome_fmt, f, pid, rev, doc, "rev1")
            return 0
        for nome_fmt, f in fmt.items():
            if nome_fmt not in st:
                print(f"{nome_fmt}: sem projeto em {pastas.estado}; rode create", file=sys.stderr)
                return 2
            pid = st[nome_fmt]["project"]
            if cmd == "revise":
                esperado, atual = revisao_atual(pid)
                doc = build(nome_fmt, st[nome_fmt] | {"W": f["W"], "H": f["H"]})
                rev = salvar_revisao(pastas, nome_fmt, pid, esperado, doc, atual)
                frames(pastas, nome_fmt, f, pid, rev, doc, tag)
            elif cmd == "frames":
                rev, doc = revisao_atual(pid)
                frames(pastas, nome_fmt, f, pid, rev, doc, tag)
            else:
                rev, _ = revisao_atual(pid)
                render(pastas, nome_fmt, f, pid, rev)
    except ErroApi as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0
