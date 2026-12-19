# Marco 0 baseline: scope, metrics, accepted results and exit gate

What a Marco 0 run must cover, what counts as a pass, and what was measured when the baseline was accepted (2026-11-28). Production changes never come from this Skill; it only supplies evidence.

## Objectives

- Measure Kokoro ONNX on CPU with English voices.
- Measure Qwen3-TTS 0.6B on the RX 9060 XT with PyTorch/ROCm on Windows.
- Compare Kokoro ONNX and Qwen3-TTS on the same paragraphs (pronunciation, rhythm, consistency between segments).
- Render a disposable ten-scene video with narration, music and captions.
- Check the Google Trends RSS per region.
- Confirm vidIQ authentication, balance, tools and real costs (optional for the MVP).
- Validate Pexels and Pixabay search, download and provenance.
- Measure memory when TTS, FFmpeg and Whisper run separately (never together).

## Voice corpus

- At least 30 minutes of English text, kept as one fixed set for future regressions.
- News, storytelling, numbers, dates, proper names and acronyms.
- Short, medium and long segments; emotionally neutral and dramatic sentences.

## Minimum metrics

- Load time, real-time factor, peak RAM and VRAM, model and cache size.
- Stability over a long generation.
- Omissions, repetitions and invented words.
- Timbre and loudness consistency between segments.
- Blind human rating of naturalness, clarity, rhythm and credibility. Until a reviewer actually scores the clips, the voice quality gate stays pending.

## Candidates

- Kokoro ONNX: `af_heart`, `af_bella`, `bf_emma` and the best male voices found in the test.
- Qwen3-TTS 0.6B CustomVoice: `Ryan` and `Aiden`.
- Chatterbox only as a comparative experiment: the project is archived and never a main dependency.

## Accepted baseline (2026-11-28)

- **Corpus:** 99 segments, 4,841 words, 32m16s of estimated reading.
- **Kokoro ONNX on CPU** with `af_heart`: 35m52s generated, RTF 0.226, peak 1,680 MiB RAM. Model plus voices file: 337 MiB. Load 0.71 s. Loudness spread between segments: 0.16 dBFS. Four Kokoro voices measured on 12 common segments. After a blind listening of five passages per voice, the operator approved sample `V01` (`am_michael`) as an acceptable English baseline voice. The definitive voice choice belongs to the narration stage, not to Marco 0.
- **Qwen3-TTS 0.6B:** PyTorch 2.13 with ROCm 10.2 recognised the RX 9060 XT on Windows and ran an FP16 kernel. The checkpoint loaded, but three attempts (interrupted at 172 s, 260 s and 93 s) produced no WAV for the first paragraph. Peak observed: 2,640 MiB RAM. The Qwen RTF, VRAM peak during generation and the Ryan/Aiden comparison were never measured here. The run used an environment isolated from the main worker. Later GPU narration work is documented in `skills/clipforge-animation-benchmarks/references/voice-results.md`.
- **FFmpeg:** a 4m20s MP4 with ten synthetic scenes, narration, music and 123 burned-in captions was generated and decoded; isolated peak 339 MiB RAM.
- **Whisper small CPU/int8:** 25.58 s alone, peak 1,480 MiB. The 7.82% divergence from the reference text is a recognition diagnostic that guides listening, not ground truth.
- **Google Trends RSS:** BR, GB and US answered with ten items per region.
- **Provider policies** for Pexels, Pixabay and vidIQ are in [provider-policies.md](provider-policies.md). Authenticated calls depend on credentials; stock downloads stay subject to per-asset authorization. vidIQ is optional for the MVP.

## Exit gate

- At least one model produces acceptable English speech without exhausting the machine.
- The multiscene video is reproducible and decodable.
- Limits and policies of the external sources are recorded.
- No dependency was added to the main worker environment.

## External references

- Google Trends API alpha: <https://developers.google.com/search/apis/trends>
- vidIQ MCP: <https://support.vidiq.com/en/articles/15082430-vidiq-mcp>
- AMD ROCm/PyTorch on Windows: <https://rocm.docs.amd.com/projects/radeon-ryzen/en/docs-7.1/docs/compatibility/compatibilityrad/windows/windows_compatibility.html>
- Kokoro ONNX: <https://github.com/thewh1teagle/kokoro-onnx> and voices: <https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md>
- Qwen3-TTS: <https://github.com/QwenLM/Qwen3-TTS>
- Chatterbox: <https://github.com/resemble-ai/chatterbox>
- Pexels API: <https://www.pexels.com/api/documentation/> · Pixabay API: <https://pixabay.com/api/docs/>
