"""Where the camera cuts in a stretch of the original, where the faces are and a window for each shot. See references/composed-clip.md, section 3."""

from __future__ import annotations

import argparse
import base64
import json
import uuid
from pathlib import Path
from urllib.parse import urlencode

from compose_clip import call     # beside this file: the same API, the same way of saying what it refused


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mapa de planos de um intervalo do original, com uma janela proposta para cada um. Não grava nada no projeto.")
    parser.add_argument("--project-id", required=True, type=uuid.UUID)
    parser.add_argument("--from", dest="start", required=True, type=float, metavar="SEGUNDO")
    parser.add_argument("--to", dest="end", required=True, type=float, metavar="SEGUNDO")
    parser.add_argument("--aspect", default="9:16", metavar="LARGURA:ALTURA", help="A parte da tela: 9:16 é a tela em pé inteira; 1080:608, uma faixa de 608 de altura.")
    parser.add_argument("--out", required=True, type=Path, metavar="PASTA", help="Recebe planos.json e folha.jpg (nunca sobrescreve).")
    parser.add_argument("--api", default="http://127.0.0.1:5187/api")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    sheet, listed = args.out / "folha.jpg", args.out / "planos.json"
    if sheet.exists() or listed.exists():
        parser.error(f"{args.out} já tem um mapa. Use outra pasta.")
    answer = call(f"{args.api.rstrip('/')}/projects/{args.project_id}/source-shots?" + urlencode({"from": args.start, "to": args.end, "aspect": args.aspect}), timeout=180)
    sheet.write_bytes(base64.b64decode(answer.pop("sheet")))
    listed.write_text(json.dumps(answer, ensure_ascii=False, indent=1), encoding="utf-8")
    for shot in answer["shots"]:
        print(f"plano {shot['number']}: {shot['startSeconds']} a {shot['endSeconds']} s. {shot['message']}\n  {json.dumps(shot['view'], ensure_ascii=False)}")
    if answer.get("facesProblem"):
        print(f"aviso rosto: {answer['facesProblem']}")
    print(f"folha: {sheet.resolve()}\nplanos: {listed.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
