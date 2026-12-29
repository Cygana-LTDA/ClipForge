"""Recorte (fundo removido) de um trecho de vídeo ou de uma foto, com Robust Video Matting em ONNX na CPU.

Uso (da raiz do repositório):
    python verticalad/scripts/recorte/matte.py <bruto> [--start S] [--end E] [--out PASTA]
        [--warmup 1.0] [--ratio 0.25] [--cuts auto|none|56.23,62.30] [--cut-threshold 8]
        [--tonemap auto|on|off] [--model ARQ.onnx|mobilenetv3|resnet50] [--download] [--renew]
        [--preview [--compare PASTA]]
    python verticalad/scripts/recorte/matte.py <pasta do recorte> --preview [--compare PASTA]
    python verticalad/scripts/recorte/matte.py --still <foto> --out recorte.png
        [--ratio 0.25] [--passes 6] [--levels 120,235] [--overwrite]

Vídeo: grava no cache compartilhado (media_cache, tipo `mattes`) o primeiro plano estimado
(`fgr`, yuv444p BT.709) e a máscara (`pha`, cinza) do trecho, quadro a quadro no fps de saída, e
um `matte.json` (fonte, intervalo, quadros, cortes de pausa, aquecimento, s/quadro). Com --out,
liga os três arquivos em PASTA (fgr.mp4, pha.mp4, matte.json), que é o que `takes[].layers[].matte`
aceita como pasta. Sem --start e --end, o trecho é o arquivo inteiro. O mesmo trecho pedido de novo, por esta linha ou pelo build (`"matte": "auto"`),
sai do cache: a chave é o conteúdo do bruto, o intervalo, o modelo e os parâmetros.

Prévia (--preview): grava em PASTA `previa.mp4` (o recorte sobre xadrez e sobre cinza, lado a lado) e
`previa.png` (seis quadros). Com --compare, os dois recortes aparecem lado a lado, no trecho comum.

Foto (--still): PNG RGBA (cor do fgr do RVM, alfa com os níveis de --levels), para a capa
(covers/cover.js `cutout`). Aceita HEIC do iPhone: a grade de blocos é montada pelo FFmpeg antes
de qualquer filtro (FFmpeg 9.1 recusa um -vf numa grade).

A rede, os modelos aceitos, a chave do cache e o porquê de cada escolha estão em media/matte.py, que serve também ao Cenário 3D e à Edição.
O modelo (RVM, GPL-3.0) nunca vai para o Git. --download baixa o arquivo da release oficial v1.0.0, confere o SHA-256 e o grava no lugar
padrão (só quando pedido); --allow-unknown-model aceita outro arquivo, só para teste.
"""
from __future__ import annotations

import argparse
import contextlib
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
from media import matte as cutout  # noqa: E402
from media import media_tools  # noqa: E402

JOB_KIND = "matte"         # job-resources.json row; a machine whose table lacks it gives the whole machine

# ------------------------------------------------------------------ preview

PANEL_W = 540
PREVIEW_FRAMES = 6


def _panels(j: int, first: int, frames: int, fps: int, size: tuple[int, int], label: str, font: str) -> str:
    """Filter chain of one matte (inputs 2j and 2j+1) over a checkerboard and over mid grey -> [p<j>].
    The two backgrounds together show a halo of either brightness and what is only half cut."""
    w, h = size
    cut = f"trim=start_frame={first}:end_frame={first + frames},setpts=PTS-STARTPTS"
    still = "trim=end_frame=1,loop=loop=-1:size=1:start=0"
    text = label.replace("\\", "/").replace("'", "’").replace(":", "\\:").replace("%", "\\%")
    draw = (f",drawtext={font}text='{text}':x=12:y=12:fontsize=22:fontcolor=white:borderw=3:bordercolor=black"
            if font else "")            # drawtext crashes without a font file (no fontconfig on Windows)
    return (f"[{2 * j}:v]{cut},format=yuv444p[f{j}];[{2 * j + 1}:v]{cut},format=gray[a{j}];"
            f"[f{j}][a{j}]alphamerge,format=yuva444p,scale={w}:{h}:flags=lanczos,split[c{j}][d{j}];"
            f"color=c=black:s={w}x{h}:r={fps},format=gray,geq=lum='if(mod(floor(X/27)+floor(Y/27),2),200,120)',"
            f"{still},format=yuv444p[x{j}];color=c=0x808080:s={w}x{h}:r={fps},{still},format=yuv444p[g{j}];"
            f"[x{j}][c{j}]overlay=format=yuv444:shortest=1[o{j}];[g{j}][d{j}]overlay=format=yuv444:shortest=1[q{j}];"
            f"[o{j}][q{j}]hstack{draw}[p{j}]")


def preview(folder: Path, compare: Path | None = None, overwrite: bool = False) -> dict:
    """`previa.mp4` and `previa.png` in `folder` (a matte.py --out folder): the cut-out without the
    layer's `alpha` and `feather`. With `compare`, both mattes over the seconds they share."""
    folder = Path(folder)
    mattes = [cutout.read_matte_folder(folder)] + ([cutout.read_matte_folder(compare)] if compare else [])
    infos = [m["info"] for m in mattes]
    fps = int(infos[0]["fps"])
    if compare:
        if int(infos[1]["fps"]) != fps or infos[0].get("sourceId") != infos[1].get("sourceId"):
            raise ValueError(f"--compare: {compare} é de outro bruto ou de outro qps; compare recortes da mesma gravação")
    begins = [int(round(float(i["start"]) * fps)) for i in infos]
    lo, hi = max(begins), min(b + int(i["frames"]) for b, i in zip(begins, infos))
    if hi <= lo:
        raise ValueError(f"--compare: {folder} e {compare} não têm nenhum segundo em comum")
    out = {"mp4": folder / "previa.mp4", "png": folder / "previa.png"}
    taken = [p.name for p in out.values() if p.exists()]
    if taken and not overwrite:
        raise FileExistsError(f"{folder}: já tem {', '.join(taken)}; use --overwrite")
    import preview as ad_preview                    # the ad's font lookup (imported late: it loads the build)
    path = ad_preview.find_font()
    font = ad_preview.ff_font(path) if path else ""
    n, inputs, graph = hi - lo, [], []
    for j, (m, i, b) in enumerate(zip(mattes, infos, begins)):
        w, h = media_tools.probe_source(str(m["pha"]))["width"], media_tools.probe_source(str(m["pha"]))["height"]
        inputs += ["-i", str(m["fgr"]), "-i", str(m["pha"])]
        graph.append(_panels(j, lo - b, n, fps, (PANEL_W, int(round(h * PANEL_W / w / 2)) * 2),
                             f"{m['json'].parent.name} · {i.get('model', '?')}", font))
    graph.append("[p0][p1]hstack,format=yuv420p[v]" if compare else "[p0]format=yuv420p[v]")
    tmp = {k: p.with_name(f".{p.stem}.partial{p.suffix}") for k, p in out.items()}
    try:
        media_tools.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(graph), "-map", "[v]",
                         "-frames:v", str(n), "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", str(tmp["mp4"])])
        shots = min(PREVIEW_FRAMES, n)
        picks = sorted({int((s + 0.5) * n / shots) for s in range(shots)})
        columns = min(len(picks), 2 if compare else 3)
        rows = -(-len(picks) // columns)
        chosen = "+".join(f"eq(n\\,{p})" for p in picks)
        media_tools.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp["mp4"]), "-vf",
                         f"select='{chosen}',tile={columns}x{rows}", "-frames:v", "1",
                         "-update", "1", str(tmp["png"])])
        for k, p in out.items():
            os.replace(tmp[k], p)
    finally:
        for t in tmp.values():
            t.unlink(missing_ok=True)
    return {**out, "frames": n, "start": lo / fps}


# ------------------------------------------------------------------ CLI

def _pair(text: str) -> tuple[int, int]:
    try:
        lo, hi = (int(x) for x in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError("use lo,hi (ex.: 120,235)") from None
    if not 0 <= lo < hi <= 255:
        raise argparse.ArgumentTypeError("os níveis vão de 0 a 255, com lo < hi")
    return lo, hi


def _cuts(text: str):
    if text in ("auto", "none"):
        return text
    try:
        return sorted(float(x) for x in text.split(",") if x.strip())
    except ValueError:
        raise argparse.ArgumentTypeError("use auto, none ou segundos separados por vírgula") from None


def _machine_turn(src: str, start: float, frames: int, request: dict):
    """The machine turn of a loose matte (the network fills the CPU for minutes); none when the cache
    already answers. Only the command line asks for it here: build.py runs the matte in the turn of its
    `base` stage or, before a 3D room renders, asks for a `matte` turn itself (scene3d_source._matte_turn)."""
    cid, key, _ = cutout.matte_key(src, start, frames, **request)
    if cutout.cached_matte(cid, key):
        return contextlib.nullcontext()
    import render_lock
    return render_lock.render_turn(f"recorte {Path(src).name} ({frames} quadros)", kind=JOB_KIND)


def _preview_cli(folder: Path, a) -> int:
    p = preview(folder, Path(a.compare) if a.compare else None, a.overwrite)
    print(f"prévia: {p['mp4']} ({p['frames']} quadros a partir de {p['start']:.2f} s) e {p['png']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("source", nargs="?", help="bruto de vídeo, a foto com --still ou, com --preview, a pasta de um recorte pronto")
    ap.add_argument("--still", action="store_true", help="recorte de uma foto parada (PNG RGBA)")
    ap.add_argument("--start", type=float, default=0.0, help="segundos do arquivo (padrão: o começo)")
    ap.add_argument("--end", type=float, help="segundos do arquivo (padrão: o fim)")
    ap.add_argument("--out", help="vídeo: pasta para fgr.mp4/pha.mp4/matte.json; foto: o PNG")
    ap.add_argument("--warmup", type=float, default=cutout.DEFAULT_WARMUP,
                    help=f"segundos antes do trecho só para a rede estabilizar (padrão {cutout.DEFAULT_WARMUP:g})")
    ap.add_argument("--ratio", type=float, default=None, help=f"downsample_ratio do RVM (padrão {cutout.DEFAULT_RATIO})")
    ap.add_argument("--cuts", type=_cuts, default="auto", help="auto (scdet), none ou 56.23,62.30")
    ap.add_argument("--cut-threshold", type=float, default=cutout.CUT_THRESHOLD,
                    help=f"limiar do scdet com --cuts auto (padrão {cutout.CUT_THRESHOLD:g}; menor acha mais cortes)")
    ap.add_argument("--tonemap", choices=media_tools.TONEMAPS, default="auto", help="HDR para SDR: auto olha o bruto")
    ap.add_argument("--edit", metavar="EDIT.json", help="usa a conversão de HDR ou Log do grade deste anúncio, para a pessoa ter a cor da tomada")
    ap.add_argument("--fps", type=int, default=cutout.FPS, help=f"quadros por segundo da saída, o mesmo do edit (padrão {cutout.FPS})")
    ap.add_argument("--passes", type=int, default=cutout.STILL_PASSES, help=f"foto: passadas da rede (padrão {cutout.STILL_PASSES})")
    ap.add_argument("--levels", type=_pair, default=cutout.STILL_LEVELS, help="foto: alfa lo,hi (0,255 desliga)")
    ap.add_argument("--model", help=f"arquivo .onnx ou {', '.join(cutout.MODELS)} (padrão: {cutout.MODEL_ENV} ou {cutout.MODEL_NAME} em {cutout.MODEL_DIR})".replace("%", "%%"))
    ap.add_argument("--allow-unknown-model", action="store_true",
                    help="aceita um modelo fora da tabela de SHA-256 (só para teste)")
    ap.add_argument("--download", action="store_true", help="baixa o modelo da release oficial se faltar (só com o OK do usuário)")
    ap.add_argument("--renew", action="store_true",
                    help="refaz um recorte que existe feito por uma versão anterior; um build com \"matte\": \"auto\" passa a usar o novo")
    ap.add_argument("--preview", action="store_true", help="grava previa.mp4 e previa.png (xadrez e cinza) na pasta do recorte")
    ap.add_argument("--compare", metavar="PASTA", help="com --preview: outro recorte do mesmo bruto, lado a lado")
    ap.add_argument("--overwrite", action="store_true", help="substitui os arquivos de --out e a prévia")
    a = ap.parse_args(argv)
    if a.allow_unknown_model:
        os.environ[cutout.UNKNOWN_ENV] = "1"
    if a.compare and not a.preview:
        ap.error("--compare só vale com --preview")
    if a.download:
        if a.model in cutout.MODELS:
            name, sha = cutout.MODELS[a.model]
            cutout.download_model(None, cutout.RELEASE_URL + name, sha)
        else:
            cutout.download_model(Path(a.model) if a.model else None)
        if not a.source:
            return 0
    if not a.source:
        ap.error("informe o bruto (ou a foto com --still)")
    try:
        if a.still:
            if not a.out:
                ap.error("--still precisa de --out <recorte.png>")
            out = Path(a.out)
            if out.exists() and not a.overwrite:
                print(f"matte: {out} existe; use --overwrite", file=sys.stderr)
                return 2
            r = cutout.matte_still(a.source, ratio=a.ratio or cutout.DEFAULT_RATIO, passes=a.passes, levels=a.levels, model=a.model)
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(r["png"], out)
            print(f"{out} ({'cache' if r['cached'] else 'recortada'})")
            return 0
        if a.preview and Path(a.source).is_dir():
            return _preview_cli(Path(a.source), a)
        if a.preview and not a.out:
            ap.error("--preview precisa de --out (a pasta do recorte), ou da pasta de um recorte pronto no lugar do bruto")
        if a.start < 0 or (a.end is not None and a.end <= a.start):
            ap.error("vídeo: --start não pode ser negativo e --end precisa ser maior que --start")
        hdr = a.tonemap == "on" or (a.tonemap == "auto" and media_tools.is_hdr(a.source))
        cuts = None if a.cuts == "auto" else ([] if a.cuts == "none" else a.cuts)
        frames = cutout.frames_to_end(a.source, a.start, a.fps) if a.end is None else int(round((a.end - a.start) * a.fps))
        request = dict(fps=a.fps, tonemap=hdr, ratio=a.ratio or cutout.DEFAULT_RATIO, warmup=a.warmup,
                       cut_threshold=a.cut_threshold, cuts=cuts, model=a.model, renew=a.renew)
        if a.edit:
            import adcolor
            request["convert"] = adcolor.raw(a.edit, a.source, hdr, a.fps)
        with _machine_turn(a.source, a.start, frames, request) as turn:
            r = cutout.matte_frames(a.source, a.start, frames, **request)
            if turn is not None and r["cached"]:            # another run made it while this one waited
                turn.reused = True
        if a.out:
            cutout.link_into(r, Path(a.out), a.overwrite)
        print(f"ok: {r['info']['frames']} quadros{' (cache)' if r['cached'] else ''} -> {a.out or r['json'].parent}")
        return _preview_cli(Path(a.out), a) if a.preview else 0
    except (FileNotFoundError, FileExistsError, ValueError) as e:
        print(f"matte: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
