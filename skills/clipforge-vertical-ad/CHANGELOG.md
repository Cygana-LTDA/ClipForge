# Changelog

## 1.0.0

- First version, packaged from the IRISAC "Quem responde no sábado?" pilot (003, approved 2026-11-30).
- `clipforge.vertical-ad-edit` v1 describes takes, captions, music, SFX, glitch windows and outputs.
- Scripts:
  - `speakers.py`: presenter vs off-camera dictation by word level;
  - `takes.py`: per-take words, edges and gaze strips;
  - `build.py`: words, overlay, base, audio, frames and compose stages;
  - `review.py`: sheets with Reels zones, cuts, reference comparison, loudness, voice re-transcription.
- UI layer: `template/overlay.html` + `engine.js`, with per-video `timeline.js` anchored on words.
- Brand kit `brands/irisac` (logos extracted from the 2027 manual, Urbanist under OFL).
