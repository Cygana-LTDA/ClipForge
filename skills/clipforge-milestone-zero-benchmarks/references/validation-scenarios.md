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
