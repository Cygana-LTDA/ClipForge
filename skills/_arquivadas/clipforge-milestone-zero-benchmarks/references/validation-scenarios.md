# Validation scenarios

Use these scenarios when changing the Skill or its helpers. All output belongs under `artifacts/milestone-0/`.

## Clean start

Generate the corpus in an empty artifact root, run a one-segment Kokoro smoke test, render ten synthetic scenes, and check two Trends regions. Confirm that no protected directory or worker dependency changed.

## Resume after interruption

Interrupt Kokoro after at least one segment. Re-run the identical command and confirm that matching segment WAV files are reused while incomplete work resumes.

## Repeat without duplication

Repeat a completed corpus generation and benchmark command. The corpus hash and aggregate output path must remain stable; no second result set or provider download may appear.

## Incompatible input

Change the corpus JSON while retaining the old fragments. The benchmark must reject the mismatch rather than combining revisions.

## Authorization stop

Run source checks without stock credentials and with credentials but without `--download-stock-assets`. Both runs may report/search, but neither may download media. vidIQ account checks remain blocked when no official integration is available.

## Partial result

Make one optional provider unavailable. The final report must preserve successful local and RSS evidence, mark only the unavailable provider blocked, and give a precise resume condition.

## Repeatable run commands

Start at the repository root. Use the paths below with the isolated Python environments and snapshots from the current machine. Run generation, transcription and rendering as separate processes. The comparison uses the first 12 passages of the fixed corpus.

```powershell
$benchRoot = 'artifacts/milestone-0'
$benchScripts = 'skills/clipforge-milestone-zero-benchmarks/scripts'
$kokoroPython = "$benchRoot/envs/kokoro/Scripts/python.exe"
$corpus = "$benchRoot/corpus/voice-corpus.json"

python "$benchScripts/generate_voice_corpus.py" --output-dir "$benchRoot/corpus"
& $kokoroPython "$benchScripts/benchmark_kokoro.py" --model "$benchRoot/models/kokoro/kokoro-v1.0.onnx" --voices "$benchRoot/models/kokoro/voices-v1.0.bin" --corpus $corpus --output-dir "$benchRoot/kokoro-comparison" --max-segments 12 --voice af_heart --voice af_bella --voice bf_emma --voice am_michael
```

For Qwen, use the official Windows ROCm wheels that match the installed driver and GPU. This run uses `qwen-tts==0.1.1` with the ROCm builds of `torch==2.13.0+rocm10.2.0`, `torchvision==0.28.0+rocm10.2.0` and `torchaudio==2.11.0.2+rocm10.2.0`. The package install reports should record the wheel source and hash. A temporary short drive alias pointing to the isolated artifact root avoids Windows path-length errors on ROCm kernel filenames. Use an available letter, then remove the alias with `subst Q: /d` after the benchmark. Keep the model cache in the artifact root. The checkpoint [85e237c12c027371202489a0ec509ded67b5e4b5](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice/tree/85e237c12c027371202489a0ec509ded67b5e4b5) is the fixed comparison input.

```powershell
$qwenPython = 'Q:/q102/Scripts/python.exe'
$qwenSnapshot = "$benchRoot/cache/huggingface/hub/models--Qwen--Qwen3-TTS-12Hz-0.6B-CustomVoice/snapshots/85e237c12c027371202489a0ec509ded67b5e4b5"
& $qwenPython "$benchScripts/benchmark_qwen.py" --probe-only --output-dir "$benchRoot/qwen-rocm-102"
& $qwenPython "$benchScripts/benchmark_qwen.py" --model $qwenSnapshot --corpus $corpus --segment segment-0010 --max-new-tokens 300 --output-dir "$benchRoot/qwen-rocm-102-short"
# Extend to the full matching prefix in a separate output directory when runtime is practical.
& $qwenPython "$benchScripts/benchmark_qwen.py" --model $qwenSnapshot --corpus $corpus --max-segments 12 --output-dir "$benchRoot/qwen-rocm-102-comparison"
```

Run Whisper using an already cached `faster-whisper-small` snapshot. Set `$whisperModel` to the complete local snapshot path. Compare the matching corpus prefix and use the output SRT for the disposable render.

```powershell
$voiceWav = "$benchRoot/kokoro-comparison/af_heart.wav"
& $kokoroPython "$benchScripts/run_measured_process.py" --output "$benchRoot/whisper/measurement.json" -- .venv/Scripts/python.exe worker/transcription/transcribe.py --audio $voiceWav --output-dir "$benchRoot/whisper" --model $whisperModel --device cpu --compute-type int8 --language en
python "$benchScripts/compare_transcript.py" --corpus $corpus --transcript "$benchRoot/whisper/transcript.json" --segments 12 --output "$benchRoot/whisper/diagnostic-wer.json"
& $kokoroPython "$benchScripts/render_multiscene.py" --narration $voiceWav --subtitles "$benchRoot/whisper/transcript.srt" --output-dir "$benchRoot/render-with-music"
```

To prepare a listening review, choose matching passages covering short, dramatic, numbers, acronyms and names. Add each completed voice through `--voice LABEL=FRAGMENT_DIRECTORY`. Use a new output directory to add a provider after the reviewer has started scoring. The scorecard covers naturalness, clarity, rhythm, credibility, timbre, and individual defects. A voice gate requires a human decision based on these recordings. Report observed quality without guessing the reviewer's assessment or conflating ASR substitutions with synthesis errors.

```powershell
& $kokoroPython "$benchScripts/build_listening_review.py" --corpus $corpus --output-dir "$benchRoot/listening-review-kokoro" --seed 7541 --segment segment-0001 --segment segment-0003 --segment segment-0007 --segment segment-0008 --segment segment-0012 --voice "Kokoro af_heart=$benchRoot/kokoro-comparison/fragments/af_heart" --voice "Kokoro af_bella=$benchRoot/kokoro-comparison/fragments/af_bella" --voice "Kokoro bf_emma=$benchRoot/kokoro-comparison/fragments/bf_emma" --voice "Kokoro am_michael=$benchRoot/kokoro-comparison/fragments/am_michael"
```
