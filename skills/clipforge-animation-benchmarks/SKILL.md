---
name: clipforge-animation-benchmarks
description: Mede no desktop de render as escolhas do motor de animação (GPU do Chrome, captura, formato de quadro, workers, codificador AMF) e da voz. Use só para refazer as medições depois de trocar driver, Chrome, máquina ou modelo; não renderiza peças nem muda código de produto.
metadata:
  version: "0.1.12"
  requests: "mede de novo a velocidade do render; troquei o driver da placa, confere; compara as vozes às cegas"
  creates: "no: só mede; não faz peça nem muda produto"
  why-own-skill: "Não é capítulo de clipforge-animation-engine: roda programas pesados de medição que ninguém usa para fazer uma peça."
---

# Benchmarks do motor de animação (F0)

Measures, on the render desktop, the choices the animation engine depends on, and records the numbers in [references/render-results.md](references/render-results.md). Before applying a run, read only these sections: `docs/index.html#animacao-principios`, `docs/index.html#animacao-renderer`, `docs/index.html#animacao-render-input` and `docs/index.html#animacao-voz`. The latest results and recommendations are in the results file; rerun only to refresh them (new Chrome build, new driver, new machine).

## Scope and authority

- Proof of concept only: no product code (`backend/`, `frontend/`, `worker/`, `animation/`), no motion-carousel file, no contract.
- Never write to `data/`, `Clips/`, `videos/` or `pacotes/`. Raw outputs go to `artifacts/animation-f0/render/` in the main checkout (git-ignored; override with `CLIPFORGE_F0_RENDER_OUT`). Large temporary files (lossless references, AMF chunks) go to `%TEMP%` and are deleted by the scripts.
- Never change Windows graphics settings, BIOS, drivers or any system setting. GPU selection is done with Chromium flags only; if flags stop selecting the RX, report it and ask the user.
- Downloads: only the pinned npm packages and the pinned `chrome-headless-shell`, both through `scripts/render/setup-browser.mjs`/`npm ci`. The browser lives in `%USERPROFILE%\.cache\clipforge\chrome-headless-shell\` (outside OneDrive) and is never committed or bundled. A new browser build is a new download: ask the user first and record version, URL, size and SHA-256 (the setup script writes them to `browser.json`).
- Scenes are synthetic and deterministic (`scenes/scene.html?scene=typical|heavy`): every animated value comes from `window.__clipforge.seek(frame)`; no `Date`, `Math.random`, timers, rAF or free CSS animation; fonts are local Windows fonts loaded with `FontFace`; requests other than `file:`/`data:` are failed by CDP `Fetch` and a dead proxy.

## Setup (once per machine)

Run from the repository root:

```powershell
npm ci --prefix skills/clipforge-animation-benchmarks/scripts/render --ignore-scripts
node skills/clipforge-animation-benchmarks/scripts/render/setup-browser.mjs          # dry-run: plan only
node skills/clipforge-animation-benchmarks/scripts/render/setup-browser.mjs --apply  # downloads once
```

Requirements: Node 26, FFmpeg/ffprobe on `PATH` with `libx264`, `h264_amf`, `ssim`, `psnr` and `libvmaf`, Windows PowerShell 5.1.

## Measurement lock

Measured commands (`capture`, `workers`, `encode`, `stability`) take an exclusive lock shared with the voice benchmarks: `%USERPROFILE%\.cache\clipforge\animation-f0\heavy-measure.lock`, created atomically (`wx`) with `{owner: "render", pid, startedAt}`. While another owner holds it the script waits, checking every 30 s (set `CLIPFORGE_F0_LOCK_POLL_MS=500` when the voice runs are active: they re-take the lock between short chunks and a 30 s poll can wait forever); a lock older than 3 h is reported as stale and is never removed automatically (ask the user); only the lock of a process that no longer exists is removed. The lock is released at the end, on failure and on Ctrl+C. Under `scheduler.py --measure` the lock is already held for the command (`CLIPFORGE_HEAVY_MEASURE_HELD`): the script runs inside it and leaves it in place. `inventory`, `gpu`, `legibility` and dry-runs do not take it. Run long commands in the background.

## Commands

All commands default to dry-run (print the plan, launch nothing). Add `--apply` to measure. Each applied command writes `<artifacts>/<command>/<timestamp>.json` and `latest.json`.

```powershell
$b = 'skills/clipforge-animation-benchmarks/scripts/render/bench.mjs'
node $b inventory --apply                                  # machine, versions, DXGI adapters + LUIDs, lock state
node $b gpu --apply                                        # item 1   (~1 min)
node $b capture --apply --frames 60                        # items 2-3 (~5 min)
node $b capture --apply --frames 15 --flags gpu-graphite   # item 2 evidence of the Graphite slow path (~15 min)
node $b legibility --apply                                 # item 3: SSIM of text crops (~2 min, CPU)
node $b workers --apply                                    # item 4: 1/3/4/5/6/8 workers x typical/heavy (~10 min)
node $b workers --apply --flags software --counts 1,3,5    # item 5: CPU-only path (~10 min)
node $b encode --apply                                     # item 6 (~15 min)
node $b stability --apply --minutes 10                     # item 7 (~12 min)
node skills/clipforge-animation-benchmarks/scripts/render/summarize.mjs   # Markdown tables from every latest.json
```

`legibility` reads the frames saved by the last `capture`; after a report is written the frames are pruned to a few samples, so run `capture` again before `legibility`. Update `references/render-results.md` with the `summarize.mjs` tables, keeping measured facts apart from estimates.

Flag sets (`lib/browser.mjs`): `gpu` = `--use-angle=d3d11 --enable-gpu-rasterization --ignore-gpu-blocklist --disable-features=SkiaGraphite`; `gpu-luid` adds `--use-adapter-luid=<HighPart>,<LowPart>` in decimal from DXGI; `gpu-graphite` drops the Graphite switch (slow path, evidence only); `software` = `--disable-gpu --disable-gpu-compositing`. Every set also gets `--disable-lcd-text`, network blocking and the deterministic-compositing switches.

Useful options: `--scenes typical,heavy`, `--methods beginFrame,screenshot`, `--counts 1,5`, `--flags gpu|gpu-graphite|gpu-luid|software|default`, `--method beginFrame|screenshot`, `--format jpeg|png`, `--quality 92`, `--optimize`, `--typical-frames 600`, `--heavy-frames 300`, `--load-workers 5`, `--workers 5`, `--profile draft|delivery`.

What each one measures:

1. **gpu:** for each flag set (`default`, `gpu-graphite`, `gpu`, `gpu-luid-rx`, `gpu-luid-igpu`, `software`, `swiftshader`) the `WEBGL_debug_renderer_info` strings, `SystemInfo.getInfo` feature status and the cumulative GPU-engine running time per adapter LUID of the browser's process tree (proof of which adapter did the work). LUIDs come from `dxgi-adapters.ps1`.
2. **capture:** one browser per scene and method; for PNG, JPEG q80 and q92, each with and without `optimizeForSpeed`: seek, capture and total ms per frame at 1080x1920, frame size, determinism (same frame twice, SHA-256), and a 720x1280 draft (scale 2/3) timing. Saves three frames per configuration plus text crop rectangles for item 3.
3. **legibility:** SSIM of every saved frame against the lossless PNG, for the full frame and each text crop, in `yuv444p` and in the pipeline's `yuv420p` BT.709 limited range.
4. **workers:** N separate `worker.mjs` processes, each with its own headless-shell and page and a contiguous frame range, released together after warm-up. Summed fps, CPU (all cores), system RAM, browser working set, RX/iGPU 3D and VRAM use (`gpu-sampler.ps1`).
5. **workers --flags software:** the same curve with `--disable-gpu --disable-gpu-compositing`.
6. **encode:** lossless FFV1 references (10 s of each scene at 1080x1920 and at the 720x1280 draft scale); delivery `libx264 slow crf18`, then `h264_amf`, `libx264 veryfast` and `libx264 slow` at the delivery bitrate, and the two draft profiles of §6.11 plus x264 veryfast at the AMF draft bitrate. Encode fps idle and again while 5 capture workers run; SSIM, PSNR and VMAF against the reference, with frames paired by index (`settb=1/30,setpts=N`), never by timestamp.
7. **stability:** N workers, each piping JPEG frames into its own `h264_amf` FFmpeg in 300-frame chunks, for M minutes; watchdog kills everything after 60 s without progress and records a hang; kept chunks are fully decoded and probed; System event log entries from Display/AMD/dxgkrnl/LiveKernelEvent during the run are listed.

## Tests

Offline, no browser, GPU or FFmpeg:

```powershell
node --test "skills/clipforge-animation-benchmarks/tests/render/*.test.mjs"
```

They cover statistics, worker frame-range splitting, DXGI/LUID parsing and the Chromium LUID format, GPU counter parsing, FFmpeg SSIM/PSNR/VMAF/progress/probe parsing, encoder argument builders and the lock.

## Recovery

- A failed configuration is recorded with its error and the run continues; rerun only that command (and scene with `--scenes`).
- If a run is killed, check the lock file: if its `pid` is gone and the owner is `render`, delete it by hand after confirming no benchmark is running.
- Orphaned `chrome-headless-shell.exe` or `ffmpeg.exe` from an interrupted run can be listed with `Get-Process chrome-headless-shell, ffmpeg`; stop only the ones started by this Skill.

## Voice benchmarks

The voice half of F0 (TTS candidates, blind listening, WER, RTF) is documented in [references/voice-workflow.md](references/voice-workflow.md).

This Skill does not authorize production adoption; it supplies evidence for the decisions recorded in `docs/index.html#animacao-principios` and `#animacao-renderer`; a decision that changes goes into that section.
