# Changelog

## Unreleased

- **1.5.0 (2026-12-25).** Gathers the entries without a version just below, down to the previous version.

- **Layouts in a horizontal clip (2026-12-25).** Parts side by side, and the choice a recording that is not 16:9 needs.
- **Captions and titles in the horizontal (2026-12-24).** They work now, and `x` and `y` have to be written in every style.
- **Horizontal in the composed clip (2026-12-24).** The optional `format` field and what it still refuses.
- **Music in the composed clip (2026-12-24).** The optional `music` field: one authorized local file under the speech. It replaces the note that music had to be added outside ClipForge.
- **Movement in the composed clip (2026-12-24).** Where a curve and the `keys` of a title are written, and that both are offered, never added unasked.

- **1.4.0 (2026-12-23, looks before a version).** Two readers without context tried the composed clip with opposite requests. `--frames` now works on a simulation, so colours are compared before anything is saved. The text says what the program fills in by itself, how to turn a loose time into an interval, what a long transcription costs, and that loudness is asked and music stays outside. The colours used as examples gave way to the criterion.

- **1.3.0 (2026-12-23, one composed clip).** The Skill now starts by separating a composed clip from a batch of simple cuts, which always ended in the blurred background. `references/composed-clip.md` and `scripts/compose_clip.py` make a whole clip from one `clipforge.clip-montage` document. Caption colours are chosen for each video over its own frames, and the contrast warning is explained.

- **1.2.0 (2026-12-23, appearance in the helper).** `--background`, `--number`, `--title` and `--progress` reach the API for intervals and candidates. Nothing is sent for what was not chosen, so old batches keep their request id.

- **1.1.0 (2026-12-23, appearance is a choice).** Caption style, background, badge, title and bar come from the channel, through the shared step in `canais/README.md`. Without a choice, the cut looks as before.

- **1.0.0 (2026-12-18, reestruturação das Skills).** Shorter `description` (467 → ~300 characters); first version number recorded in the frontmatter.
