---
name: clipforge-milestone-zero-benchmarks
description: Run or resume ClipForge Marco 0 proof-of-concept benchmarks for local TTS, isolated memory use, disposable multiscene rendering, and read-only external-source validation. Use for the Marco 0 baseline of the narrative production mode; do not change production code, public contracts, the worker environment, protected user media, or publish/download stock assets without explicit authorization.
metadata:
  version: "0.2.0"
---

# ClipForge Marco 0 benchmarks

Investigate the Marco 0 baseline in disposable environments and report measured facts separately from documentation claims. Read `AGENTS.md`, `docs/index.html`, [references/baseline.md](references/baseline.md) (objectives, corpus, metrics, accepted results and exit gate), and [references/validation-scenarios.md](references/validation-scenarios.md) before applying a run. Recheck the dated provider constraints in [references/provider-policies.md](references/provider-policies.md) before any external apply action.

## Scope and authority

- Treat the work as a proof of concept. Do not change runtime code, schemas, contracts, databases, production configuration, or `worker/requirements.txt`.
- Never write to `data/`, `Clips/`, `videos/`, or `pacotes/`. Put environments, model caches, media, logs, and results under the ignored `artifacts/milestone-0/` root unless the user supplies another safe location.
- Public documentation and RSS GET requests are read-only. Authenticated provider search consumes quota and requires an already available credential. Stock-media download additionally requires explicit authorization for the named benchmark run; it never authorizes incorporation into ClipForge or publication.
- Model and wheel downloads are allowed only in apply mode and only into the isolated artifact root. Record source URLs, versions, sizes, and SHA-256 hashes.
- Do not install or upgrade GPU drivers, the HIP SDK, system packages, or the main worker environment. Stop the GPU PoC if the installed driver/framework pair is unsupported or if free memory is unsafe.
- Never expose credential values, cookies, account identifiers, or paid-provider content in logs. Report only presence, authentication outcome, quota/balance fields returned for the current account, and documented/observed costs.

## Modes

Default to `dry-run`: inventory the machine, inspect existing artifacts and credentials by name, list planned network/download actions, estimate disk use, and identify human gates. `apply` may create isolated artifacts and make the previously listed read-only calls. Provider downloads remain a separate authorization gate even in apply mode.

The benchmark scripts are deterministic helpers, not production workers:

- `generate_voice_corpus.py` materializes the fixed English regression corpus and refuses a conflicting existing corpus unless `--force` is supplied;
- `benchmark_kokoro.py` resumes from per-segment WAV fragments and replaces only derived aggregate files;
- `benchmark_qwen.py` probes FP16 on the AMD GPU, then measures Ryan and Aiden on a pinned local model snapshot and the same corpus prefix as Kokoro;
- `render_multiscene.py` creates synthetic scene media and validates the final MP4 without using user media. Supply the SRT from a separate Whisper run to burn in narration captions;
- `check_sources.py` checks regional Trends RSS and optionally authenticated stock search. `--download-stock-assets` is the explicit stock-download boundary.
- `run_measured_process.py` records process-tree peak RSS for one non-overlapping external worker, including Whisper.
- `compare_transcript.py` computes diagnostic insertions, deletions, substitutions, and WER against a known corpus prefix without treating ASR as ground truth.
- `build_listening_review.py` prepares a local browser listening panel, a scorecard, and a separate answer key. Preserve the scorecard on repeat runs and reveal the key only after the reviewer scores the clips.

## Workflow

1. Capture `git status`, OS, CPU, RAM, GPU name/VRAM/driver, free disk, tool versions, relevant cache sizes, and credential variable names without values.
2. Reuse `artifacts/milestone-0/` when its manifest and input hashes match. A completed output with a matching SHA-256 is success; do not generate a duplicate. Preserve partial results and record why a stage stopped.
3. Materialize a corpus of at least 30 estimated minutes containing news, storytelling, numbers, dates, names, acronyms, varied lengths, and neutral/dramatic delivery. Keep the corpus hash stable for later regressions.
4. Run one heavy process at a time. Benchmark Kokoro on CPU first. Measure load time, generated duration, wall time, RTF, peak RSS, model/cache size, failures, and segment volume consistency. Human listening scores remain pending until a blind review is actually performed.
5. Evaluate Qwen3-TTS only against the installed AMD driver and an official Windows PyTorch/ROCm wheel. Record `torch.cuda.is_available()`, reported device, FP16 probe result, allocation, and Ryan/Aiden generation for the same corpus passages. Start with a short passage and a recorded token cap. Extend to the 12-segment prefix if runtime is practical. Follow the [run commands](references/validation-scenarios.md#repeatable-run-commands) and keep each model-generation measurement separate.
6. Run Whisper only after the TTS process exits. Measure its load/transcription peak RSS separately and use its transcript as diagnostic evidence for omissions and repetitions. Human listening is required to attribute any disagreement to TTS.
7. Use the generated narration and its SRT for the ten-scene disposable render, after Whisper exits. Create synthetic visuals and music, then validate decode, duration, video/audio streams, and a captioned frame. Record FFmpeg peak RSS separately.
8. Validate Trends RSS for at least two regions. For Pexels and Pixabay, record authentication, quota headers, one search result's provenance fields, and—only when separately authorized—one isolated download plus hash. For vidIQ, use an available official integration; otherwise report authentication, balance, tools, and real cost as blocked rather than guessing.
9. Prepare the listening panel. Report the voice quality gate as pending until the reviewer submits results. Produce a final matrix for every objective and exit gate with evidence paths, measured values, limitations, and the exact safe resume command.

## Recovery and idempotency

- Resume at the first missing or hash-mismatched artifact. Never delete a model cache or valid fragment to restart a run.
- If a process is interrupted, keep completed fragments and write the failure beside the stage. Re-running the same command must skip matching fragments and rebuild only derived aggregates.
- Before retrying an authenticated call, inspect the previous response metadata. Retry once only for a clearly transient failure with a known non-committed outcome; never work around rate limits.
- Reject incompatible model/corpus versions explicitly. Do not silently convert, repair, or relabel them.
- Stop on user cancellation, thermal/memory pressure, missing authorization, account charges not already approved, or a non-transient provider error. Report partial results and a resume point.

This Skill does not authorize production adoption. Passing Marco 0 only supplies evidence for later decisions about the narrative production mode.
