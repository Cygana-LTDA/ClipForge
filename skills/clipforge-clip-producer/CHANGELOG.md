# Changelog

- **1.3.0 (2026-12-23, one composed clip).** The Skill now starts by separating a composed clip from a batch of simple cuts, which always ended in the blurred background. `references/composed-clip.md` and `scripts/compose_clip.py` make a whole clip from one `clipforge.clip-montage` document. Caption colours are chosen for each video over its own frames, and the contrast warning is explained.

- **1.2.0 (2026-12-23, appearance in the helper).** `--background`, `--number`, `--title` and `--progress` reach the API for intervals and candidates. Nothing is sent for what was not chosen, so old batches keep their request id.

- **1.1.0 (2026-12-23, appearance is a choice).** Caption style, background, badge, title and bar come from the channel, through the shared step in `canais/README.md`. Without a choice, the cut looks as before.

- **1.0.0 (2026-12-18, reestruturação das Skills).** Shorter `description` (467 → ~300 characters); first version number recorded in the frontmatter.
