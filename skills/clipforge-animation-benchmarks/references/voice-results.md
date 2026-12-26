# Voice benchmark results (F0)

Conteúdo:

- [Machine and runtime](#machine-and-runtime)
- [Inputs](#inputs)
- [Versions and downloads](#versions-and-downloads)
- [What ran](#what-ran)
- [Objective metrics](#objective-metrics)
- [Criterion check (objective part)](#criterion-check-objective-part)
- [Preliminary objective ranking (before listening)](#preliminary-objective-ranking-before-listening)
- [Clone caveat](#clone-caveat)
- [Listening material](#listening-material)

Status: objective measurements complete (11/12/2026); human listening scores
pending.

Objective measurements of the voice test plan of
`docs/index.html#animacao-voz`, run on 10–11/12/2026. Human listening scores are
**pending** until at least three listeners per language score the blind
panel. How to rerun everything: [voice-workflow.md](voice-workflow.md).

## Machine and runtime

- Ryzen 5 7600X, 16 GB RAM, Radeon RX 9060 XT 8 GB (gfx1200, driver
  32.0.32029.2010) plus the Ryzen iGPU (driver 32.0.21045.29003), Windows 11
  Pro 26300. Smart App Control already off (`VerifiedAndReputablePolicyState = 0`);
  `LongPathsEnabled = 0`, but the venv paths under `%USERPROFILE%\.cache`
  installed and ran without the `subst` drive that Marco 0 needed.
- PyTorch `2.15.0+rocm10.2.0` (HIP 7.17.26434) from AMD's official index
  `https://stable.repo.amd.com/rocm/whl-next/`, with `torchaudio
  2.11.1+rocm10.2.0`. With `HIP_VISIBLE_DEVICES=0` only the RX is visible
  (`torch.cuda.device_count() == 1`, name checked by the worker).
- Section 9 fixes applied from the start: SDPA attention (no FlashAttention 2),
  fp16 (Qwen and VoxCPM2), `torch.backends.cudnn.enabled = False`, the RX
  pinned, 120 s per-generation hang limit enforced from a supervisor process.
- Whisper: faster-whisper 1.2.1 with the pipeline settings of
  `worker/transcription/transcribe.py` (CPU int8, beam 5, batched 8, VAD,
  word timestamps). English: `small.en` (configured `Worker:WhisperModel`).
  pt-BR: `small`, language `pt` (the product has no pt-BR transcription
  setting yet; `small` is the worker default).

## Inputs

- Corpus `artifacts/animation-f0/voice/corpus.json`, SHA-256
  `3091c0dc004ecf0042dff4871b94c2cae35948942ba99427a428186ba0592301`:
  30 sentences per language (10 narrative, 5 emotion/character, 5 numbers,
  5 long, 5 hooks of 3–8 words). Numbers, dates, R$, ordinals, times, units
  and acronyms are expanded by `worker/narration/normalize_ptbr.py` / `normalize_en.py`;
  each sentence keeps `raw`, the TTS `text` and the scoring `reference`.
- 3 seeds per sentence per voice (seeds 1–3), plus a determinism probe
  (1 narrative, 1 numbers, 1 hook re-generated with seed 1 at the end of the
  run). Clips normalized to −16 LUFS (gain, plus a peak limiter at −1.5 dBFS
  only when needed; `peakLimited` recorded per clip).
- Clone reference: the user's own voice, consent given, private benchmark
  only. **8.5 s, WhatsApp Opus ~18 kbps mono** (`sourceSha256
  e33dd092…f785`), converted to 24 kHz WAV (`c89f3f48…5ede`). Above the 3 s
  minimum but **below the ideal 10–20 s clean recording**; it is casual speech,
  not narration, and its transcript comes from Whisper (mean word probability
  0.81: "Que eu estou sem o Diamba? Eu estou querendo só voltar embora, tá
  ligando?"), so the clone results understate what a proper reference would
  give. An earlier 2.2 s version was never used.
- Voice design description (Qwen VoiceDesign and VoxCPM2), pt-BR: "A warm,
  natural Brazilian Portuguese male narrator in his early thirties, native
  accent from Sao Paulo, medium-low pitch, relaxed and confident, clear
  diction, engaging storytelling pace for short social videos, friendly and
  human, not robotic and not an exaggerated radio announcer." English: the
  same with "American English" and no accent clause. Full text in
  `scripts/voice/voices.json`.

## Versions and downloads

Downloads approved by the user on 10/12/2026. Model files pinned to a
repository revision; every LFS file matched the SHA-256 published by Hugging
Face. Full list with per-file size and hash:
`%USERPROFILE%\.cache\clipforge\voice-bench\models\provenance.json`.

| Model | Repository @ revision | License | Size | Main weight SHA-256 |
|---|---|---|---|---|
| Qwen3-TTS 1.7B CustomVoice | `Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice@0c0e3051` | Apache-2.0 | 4.3 GiB | `38b1d597…2f5137` (model), `836b7b35…71258` (speech tokenizer) |
| Qwen3-TTS 1.7B VoiceDesign | `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign@5ecdb673` | Apache-2.0 | 4.3 GiB | `391e8db2…0522` |
| Qwen3-TTS 1.7B Base | `Qwen/Qwen3-TTS-12Hz-1.7B-Base@fd4b2543` | Apache-2.0 | 4.3 GiB | `38fc7fc5…cb857c` |
| Chatterbox Multilingual V3 | `ResembleAI/chatterbox@5bb1f6ee` | MIT | 3.0 GiB | `5abca832…05953` (t3_mtl23ls_v3), `4a46190f…ce6c2cb` (s3gen_v3), `f0921cab…f63c` (ve), `6552d705…f4e` (conds) |
| Chatterbox pt-BR finetune | `ResembleAI/Chatterbox-Multilingual-pt-br@b3952f18` | MIT | 2.0 GiB | `074aaf65…7cbb6c` (t3_pt_br) |
| VoxCPM2 | `openbmb/VoxCPM2@7936080b` | Apache-2.0 | 4.6 GiB | `f7f964cf…06891d` (model), `94b5d51e…94bf1` (audiovae) |
| Piper pt_BR faber medium | `rhasspy/piper-voices@b955d4c0` | MIT | 60 MiB | `75e913eb…8ffc` |
| Kokoro v1.0 (fp32, as product) | Marco 0 copy | Apache-2.0 | 337 MiB | `beb0d184…df3a` (onnx), `bca610b8…f7d` (voices) |

| Wheel | Source | Size | SHA-256 |
|---|---|---|---|
| torch 2.15.0+rocm10.2.0 cp312 win_amd64 | stable.repo.amd.com | 112 MiB | `d00bdcd0847f2108245656e3476fde6710ab4507071a68ac714023c59bd5fe12` |
| amd-torch-device-gfx12-0 2.15.0+rocm10.2.0 | stable.repo.amd.com | 164 MiB | `9c30fcc00dfc98a59fe332bcf8be049cb5220e28064ec38a3a0d34b0c2e4b7d6` |
| amd-torch-device-gfx1200 2.15.0+rocm10.2.0 | stable.repo.amd.com | 48 MiB | `9e45bd208f0107ac15825106c15dd987034374e5ea56de387bb4369389629317` |
| rocm-sdk-core 10.2.0 | stable.repo.amd.com | 791 MiB | `29bee175603f9fee6824027adf227a994be77e34d398f1700a817cbd17aa722f` |
| rocm-sdk-libraries 10.2.0 | stable.repo.amd.com | 119 MiB | `68371e193500750f3b6b5f441097457c15204dc6edccd6dc808e8aa40c9d0ca6` |
| rocm-sdk-device-gfx1200 10.2.0 | stable.repo.amd.com | 373 MiB | `7f1145898c2c7789c96696dcfa7fba2b94326e97fdbfb677ddc6ac6b11c4d3d0` |
| torchaudio 2.11.1+rocm10.2.0 | stable.repo.amd.com | 2 MiB | `e12d026782b1ce67292a8001dcbbb6b6789e8e705f8dcec2e188516dfe4dc726` |
| qwen-tts 0.1.1 | PyPI | 111 KiB | `11a290d8dabc7ef91a90c54478c8ab19b3edb1d85c0882313721892bdc4af15d` |
| voxcpm 2.0.3 | PyPI | 86 KiB | `24da58a30d094a9e9a7ead450ae9cffda0d31eaeba620b61ad99179dd87e486b` |
| chatterbox-tts 0.1.7 | PyPI | 106 KiB | `83782500e3ad4e7c919132e9d7eb8755f29f57c5bde5ec48c655ca23a4eb113c` |
| resemble-perth 1.0.1 | PyPI | — | `65e9c37531b1a128a4a56226b75dece4521683cf3611b0b2a5ffe234f00c9342` |
| transformers 4.57.3 / 5.2.0 | PyPI | — | `c77d353a…7003f4` / `9ecaf243…54b4` |
| piper-tts 1.9.0 abi3 win_amd64 | PyPI | 33 MiB | `58f34a4fb6e95f9a114edde28c3bce238e241e867ccebae0ac56f760f2e6d0f8` |
| kokoro-onnx 0.6.0, onnxruntime 1.32.0, num2words 0.5.14 | PyPI | — | `ebbac0ce…adc6a`, `efe74569…c0c40`, `1c8e5b00…db33d` |

Every other dependency with its URL and hash: `voice-bench\logs\pip-report-*.json`.

## What ran

All seven systems loaded and generated on this machine. **Qwen3-TTS no
longer hangs**: with the section 9 fixes the 1.7B models ran 372
generations on the RX (ROCm 10.2, PyTorch 2.15) without a single hang or
crash, against three hangs out of three attempts for the 0.6B in Marco 0.

| System | Voices | Path | Result |
|---|---|---|---|
| Qwen3-TTS 1.7B | Ryan, Aiden (en, CustomVoice); designed pt-BR narrator (VoiceDesign); clone of the user (Base, ICL mode) | PyTorch ROCm, fp16, SDPA, cuDNN off | ran; 0 hangs / 0 crashes / 0 errors |
| Chatterbox Multilingual V3 | built-in voice (en); pt-BR finetune with the built-in voice and with the clone | PyTorch ROCm, fp32 | ran; 1 hang (clone, runaway generation); Perth watermark on every clip; project retired in Aug 2026 |
| VoxCPM2 | designed narrator (pt-BR, en); clone of the user ("ultimate cloning") | PyTorch ROCm, fp16 forced (checkpoint asks bf16), `optimize=False` (no Triton on Windows) | ran; 0 failures; fills the 8 GB card |
| Kokoro 82M (anchor) | am_michael, af_heart, pm_alex, pf_dora | ONNX CPU (as product) | ran |
| Piper pt_BR faber medium (anchor) | faber | ONNX CPU | ran |

The GGUF/qwentts.cpp path A was out of scope and not attempted (path B worked).
Chatterbox V3 is not loadable by `chatterbox-tts 0.1.7` as released; the
adapter assembles it from the package classes (T3 multilingual config +
`s3gen_v3` with `strict=False`, as the official demo does; the two missing
keys are the tokenizer's computed mel-filter and window buffers).

1,395 generations: 15 voices × 30 sentences × 3 seeds plus 45 determinism
repeats; 1,394 audio clips (one hang), all normalized and transcribed.

## Objective metrics

WER/CER: micro-averaged over the 90 clips of each voice, pipeline Whisper,
both sides through the same normalizer (`textmetrics.py`). Whisper
disagreement is diagnostic, not proof of a TTS defect. RTF = generation time
/ audio time, warm = every generation except the first after a model load,
aggregated over the run. VRAM = PyTorch's peak *reserved* memory (caching
allocator), RAM = worker process-tree peak RSS. Determinism = the three
seed-1 probes regenerated at the end of the run with an identical PCM hash.
Machine CPU = mean total CPU during the run, sampled every 10 s.

### pt-BR

| Voice | System | Kind | Clips ok | Hang/crash/error | WER | CER | RTF cold (median) | RTF warm (main run) | RTF warm (quiet re-time) | Peak VRAM reserved (MiB) | Peak RAM (MiB) | Determinism | Load (s) | Machine CPU (mean %) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen-design-pt | Qwen3-TTS 1.7B VoiceDesign | design | 90/90 | 0/0/0 | **2.09%** | 0.49% | 2.73 | 1.48 | — | 5,766 | 4,339 | 3/3 | 20.9 | 21 |
| qwen-clone-pt | Qwen3-TTS 1.7B Base | clone | 90/90 | 0/0/0 | **1.86%** | 0.54% | 1.90 | 1.49 | — | 11,134 ¹ | 4,394 | 3/3 | 30.4 | 20 |
| vox-design-pt | VoxCPM2 | design | 90/90 | 0/0/0 | 3.25% | 1.25% | 3.79 | **0.93** | **0.91** | 9,452 ¹ | 9,700 | 2/3 ² | 62.1 | 20 |
| vox-clone-pt | VoxCPM2 | clone | 90/90 | 0/0/0 | 3.25% | 1.09% | — | **0.96** | 1.03 | 9,452 ¹ | 9,700 | 3/3 | 62.1 | 20 |
| cbx-ptbr-default | Chatterbox pt-BR finetune | builtin | 90/90 | 0/0/0 | 15.97% ³ | 9.32% | 1.16 | 1.30 ⁴ | **0.93** | 6,918 | 5,197 | 3/3 | 44.2 | 38 ⁴ |
| cbx-ptbr-clone | Chatterbox pt-BR finetune | clone | 89/90 | **1**/0/0 | 10.19% ³ | 4.61% | 1.27 | 1.38 ⁴ | 1.00 | 6,918 | 5,197 | 3/3 | 44.2 | 38 ⁴ |
| kokoro-pm_alex | Kokoro (anchor) | anchor | 90/90 | 0/0/0 | 0.75% | 0.26% | — | 0.20 (CPU) | — | — | 1,333 | 0/3 ⁵ | 1.1 | — |
| kokoro-pf_dora | Kokoro (anchor) | anchor | 90/90 | 0/0/0 | 0.70% | 0.25% | — | 0.19 (CPU) | — | — | 1,333 | 0/3 ⁵ | 1.1 | — |
| piper-faber | Piper (anchor) | anchor | 90/90 | 0/0/0 | 3.95% | 1.40% | 0.03 | 0.03 (CPU) | — | — | 685 | 0/3 ⁵ | 0.5 | — |

### English

| Voice | System | Kind | Clips ok | Hang/crash/error | WER | CER | RTF cold (median) | RTF warm (main run) | RTF warm (quiet re-time) | Peak VRAM reserved (MiB) | Peak RAM (MiB) | Determinism | Load (s) | Machine CPU (mean %) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen-ryan | Qwen3-TTS 1.7B CustomVoice | builtin | 90/90 | 0/0/0 | 1.09% | 0.72% | 2.35 | 1.41 | 1.38 (1.16 with AOTriton ⁶) | 6,232 | 4,335 | 3/3 | 21.9 | not sampled ⁷ |
| qwen-aiden | Qwen3-TTS 1.7B CustomVoice | builtin | 90/90 | 0/0/0 | 0.30% | 0.23% | — | 1.45 | — | 6,232 | 4,335 | 3/3 | 21.9 | not sampled ⁷ |
| cbx-v3-en | Chatterbox Multilingual V3 | builtin | 90/90 | 0/0/0 | 0.48% | 0.37% | 2.03 | 1.23 ⁴ | **0.95** | 4,424 | 4,799 | 3/3 | 49.6 | 25 |
| vox-design-en | VoxCPM2 | design | 90/90 | 0/0/0 | 0.30% | 0.19% | — | **0.90** | 1.04 | 9,452 ¹ | 9,700 | 3/3 | 62.1 | 20 |
| kokoro-am_michael | Kokoro (anchor) | anchor | 90/90 | 0/0/0 | 0.18% | 0.03% | 0.24 | 0.21 (CPU) | — | — | 1,333 | 0/3 ⁵ | 1.1 | — |
| kokoro-af_heart | Kokoro (anchor) | anchor | 90/90 | 0/0/0 | 0.24% | 0.12% | — | 0.21 (CPU) | — | — | 1,333 | 0/3 ⁵ | 1.1 | — |

Notes:

1. Reserved VRAM above the card's 8,144 MiB means the caching allocator grew
   into Windows shared memory (the device reported 8,144/8,144 MiB in use).
   Live tensors peaked far lower: Qwen clone 5.3 GB, VoxCPM2 6.1–6.4 GB.
   VoxCPM2 exceeded 8,144 MiB reserved on 217 of 279 clips (from the long
   pt-BR sentences onward, as the pool grew within the process); Qwen clone
   on 44/93 clips (long ICL contexts). Chatterbox and the other Qwen voices
   stayed below. RTF did not
   collapse, but either model leaves no VRAM for a concurrent Chromium render.
   Untested mitigations: `torch.cuda.empty_cache()` between clips or
   `PYTORCH_HIP_ALLOC_CONF=expandable_segments:True`.
2. Only the very first generation after the model load differed from its
   repeat (same length); the other 8 VoxCPM2 probes were bit-identical.
3. Chatterbox pt-BR "runs away" on some lines: after the sentence it keeps
   babbling until the 1,000-token cap (e.g. `pt-e01` seed 1: 40 s of audio for
   a 4 s sentence; clone `pt-e01` seed 2: 34.6 s, seed 3 exceeded 120 s and is
   the recorded hang). WER by category for the built-in voice: emotion 74.9%,
   narrative 16.5%, long 7.8%, numbers 4.4%, hooks 3.3%. The built-in
   conditioning voice is the base model's English speaker reading Portuguese.
4. Contaminated main-run timing: other agents' builds/tests (dotnet testhost,
   Python, FFmpeg) ran during the Chatterbox runs (pt-BR group mean 38%, p90
   58% CPU; available RAM fell to ~3 GB). The quiet re-time (10 sentences
   per language, seed 1, machine mean 22% CPU dominated by the TTS worker) is
   the representative figure for every system near RTF 1.
5. Kokoro repeats have identical length and differ only at −44 to −46 dB RMS
   (vocoder noise in the ONNX graph; inaudible). Piper repeats differ in
   duration (stochastic duration predictor): genuinely different takes.
6. Exploratory: `TORCH_ROCM_AOTRITON_ENABLE_EXPERIMENTAL=1` (AMD's experimental
   flash/mem-efficient SDPA kernels, an environment variable of the process
   only) lowered Qwen's warm RTF from 1.38 to 1.16 on the same 20 sentences.
   Output quality with that flag was not evaluated.
7. The CPU sampler started after the Qwen CustomVoice and anchor runs; the
   render benchmark agent had already finished, and the Qwen RTF matched the
   later quiet re-time (1.38 vs 1.41).

Per-category WER, loudness and CPU context per voice:
`artifacts/animation-f0/voice/results/voice-metrics.json` (re-time:
`voice-retime/results/`, AOTriton: `voice-retime-aotriton/results/`).

Loudness: every clip normalized to −16 LUFS (−16.0 to −16.3); the peak
limiter engaged on most clips of every system (Kokoro 93/93), because their
true peaks sit 15–18 dB above integrated loudness.

Known ASR artifacts kept in the numbers: Whisper sometimes prints
"$300 billion" for "three hundred billion" (one inserted "dollars" in
`en-x05`), and the English Kokoro voices say "A I" so that Whisper hears "I".
WER cannot see naturalness: Kokoro's pt-BR voices score 0.7% WER while the
plan already rates their phonetics as weak.

## Criterion check (objective part)

Section 9: human score ≥ Kokoro + 0.5, WER ≤ 3 %, RTF ≤ 1 on the GPU.

| Voice | WER ≤ 3 % | RTF ≤ 1 (quiet) | Human |
|---|---|---|---|
| qwen-design-pt | yes (2.09%) | no (1.48; 1.16 with AOTriton) | pending |
| qwen-clone-pt | yes (1.86%) | no (1.49) | pending |
| vox-design-pt | no, marginal (3.25%) | yes (0.91–0.93) | pending |
| vox-clone-pt | no, marginal (3.25%) | borderline (0.96–1.03) | pending |
| cbx-ptbr-default | no (15.97%) | yes (0.93) | pending |
| cbx-ptbr-clone | no (10.19%, 1 hang) | borderline (1.00) | pending |
| qwen-ryan / qwen-aiden | yes (1.09% / 0.30%) | no (1.38–1.45) | pending |
| cbx-v3-en | yes (0.48%) | yes (0.95) | pending |
| vox-design-en | yes (0.30%) | borderline (0.90 main, 1.04 quiet) | pending |

No pt-BR candidate passes both objective gates as measured. Qwen fails only
the RTF gate, by about 40–50% (16% after the experimental kernel flag); for
offline narration, RTF 1.5 means about 90 s to synthesize a 60 s voice-over.
Whether that gate is binding is a user decision.

## Preliminary objective ranking (before listening)

pt-BR:

1. **Qwen3-TTS 1.7B (designed voice or clone)**: lowest WER among the
   candidates, deterministic, zero failures in all 372 Qwen generations, ~5.3 GB live
   VRAM; too slow for the RTF gate.
2. **VoxCPM2**: meets RTF, WER slightly above 3% (hook errors 8.9–18.9%),
   designed voice varies between seeds by design, saturates the 8 GB card.
3. **Chatterbox pt-BR finetune**: fast enough, but runaway babbling on
   emotional lines (WER 10–16%) and one hang; watermark; retired upstream.

English: VoxCPM2 designed voice and Chatterbox V3 (both WER ≤ 0.5%, RTF ≈ 1),
then Qwen Ryan/Aiden (WER ≤ 1.1%, most robust, RTF ~1.4). Kokoro remains the
fastest and most intelligible anchor; the panel decides naturalness.

## Clone caveat

All clone numbers come from an 8.5 s WhatsApp voice note (Opus ~18 kbps,
casual speech, Whisper transcript). This is above the minimum but below the
recommended 10–20 s clean narration-style recording, and it limits timbre
similarity and prosody for Qwen (ICL), VoxCPM2 and Chatterbox alike. Re-run
only the clone voices with a better reference as described in
[voice-workflow.md](voice-workflow.md#re-running-only-the-clones-with-a-better-reference).

## Listening material

- Blind panel, pt-BR (9 voices × 8 sentences = 72 clips, panel ID
  `bdc4dbf01a80`): `artifacts/animation-f0/voice/panel/pt-BR/index.html`
- Blind panel, English (6 voices × 8 sentences = 48 clips, panel ID
  `7792569ff972`): `artifacts/animation-f0/voice/panel/en/index.html`
- Answer keys (do not show listeners): `artifacts/animation-f0/voice/panel-key/`
- Non-blind browse page with every clip (all voices, seeds and repeats, with
  RTF, WER and transcript): `artifacts/animation-f0/voice/browse.html`
- Aggregation: `aggregate_scores.py --key ... --scorecards ... --metrics ...`
  (see the workflow). Human scores: **pending** (≥ 3 native listeners for pt-BR).

Generated audio is kept in full: raw model output in `voice/raw/<voice>/`,
−16 LUFS copies in `voice/clips/<voice>/`, smoke and re-time clips in
`voice-smoke/`, `voice-retime/` and `voice-retime-aotriton/`.
