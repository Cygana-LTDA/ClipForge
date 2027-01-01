# One composed clip

The script `compose_clip.py` sends it to `/api/projects/{id}/sequence/montage/preview` and `/montage/apply`. One JSON document, `clipforge.clip-montage` v1, describes the whole clip in seconds of the original. The API checks it, writes one version of the project's sequence or nothing, and renders it. There is no script to write. The optional `format: "horizontal"` makes a lying video ([rule](../../../docs/index.html#formato-sequencia)). There, write `x` and `y` in every caption and title style: the values filled in for you are the vertical ones ([measures](../../../docs/index.html#texto-deitado)).

Contents: [Style first](#style-first) · [1. Source](#1-source) · [2. Speech](#2-speech) · [3. Look](#3-look) · [4. Document](#4-document) · [5. Simulate, save, look](#5-simulate-save-look) · [6. Export and check](#6-export-and-check) · [When something is off](#when-something-is-off)

## Style first

Opening, order, rhythm, length, framing, captions, titles, volume and ending come from the channel file or are built with the user in the [shared step](../../../canais/README.md). The small test here is **one segment of the clip**, or about 5 s of it when it has a single one. If the user did not choose something that changes the result, ask; do not fill it in quietly.

**Where `x` and `y` point.** On a title they are the **centre** of the block: half of its height goes above `y`. On a caption `y` is the **bottom** of the block, which grows upward with a second line. In both, `x` is the middle of the block when it is centred (its left or right edge with `align` `left` or `right`).

The program does fill in what a caption or title leaves out: font, size, outline, shadow and position. Those values are the program's, not the user's: write each field yourself. They are listed in the `style` row of [`#api-montagem-clipe`](../../../docs/index.html#api-montagem-clipe).

## 1. Source

Check the API and settle the project first.

| Situation | Route |
|---|---|
| The recording is on this computer | `POST /api/projects/local` with its full path. It is read in place, never copied, changed or deleted. |
| It is a link and only part of it matters | `POST /api/downloads` with `startSeconds` and `endSeconds`. Needs the user's authorization for that link ([baixar-por-link.md](baixar-por-link.md)). Second zero of the project is the beginning of the downloaded file. |
| The project exists | Use it. |

Rules and fields: [`#fonte-local`](../../../docs/index.html#fonte-local), [`#fonte-intervalo`](../../../docs/index.html#fonte-intervalo).

## 2. Speech

Captions and cuts tied to speech need the project's transcript: `POST /api/projects/{id}/transcribe`, then follow the job. The words, with their global indexes and seconds, come from `GET /api/projects/{id}/analysis-package`, which also brings the `revisionId` and `contentHash` the document asks for. Never write a word time by hand. A clip without captions and cut only by seconds needs no transcript.

The first transcription always covers the whole file: a three-hour recording is transcribed entirely to caption half a minute, and holds the machine queue meanwhile. Say so before starting. From a link, download only the interval (section 1). A file on this computer has no such option: use it whole, or ask the user for a shorter copy.

**Names.** Before transcribing, list the names Whisper will not know (people, teams, places) and send them with the request: `{"names": ["…"]}`. Only the ones it gets wrong, 20 at most. They stay with the project. Check them anyway: a name that sounds like a common one may stay wrong.

**A stretch that reads badly** can be heard again alone, with a larger model: `{"pieces": [{"startSeconds": 30, "endSeconds": 45}]}`. It makes a new revision and the word indexes change, so do it before writing the document. Compare the two texts: the larger model is not always better, above all with numbers. Fields and limits: [`#transcricao`](../../../docs/index.html#transcricao).

Captions of quiet speech may still come early: check the first word after each pause. Listen for what the transcript misses: music, shouting and two people at once. A wrong word is corrected in the document (`captions.replace`), which keeps its time. The same field writes the caption in another language, with limits: [legenda em outro idioma](../../clipforge-editorial-editing/references/legenda-e-titulo.md#legenda-em-outro-idioma).

## 3. Look

See the original before deciding a window. Start with the shot map of each segment: where the camera cuts, which faces are there and a proposed window for each shot, with a sheet of pictures to check at a glance. Ask for exactly the seconds of the segment; `--aspect 1080:608` is a 608-pixel strip of a `split`.

```powershell
& .venv\Scripts\python.exe skills/clipforge-clips-from-video/scripts/shot_map.py --project-id "<project-id>" --from 1323 --to 1348 --out mapa
```

The same map, without the script: `GET /api/projects/{id}/source-shots?from=&to=&aspect=`. Each `view` it prints goes straight into `view`, `top` or `bottom`; for a segment with several shots, join their points in order. It is a proposal and knows only faces: open `folha.jpg`, correct what it got wrong, and choose yourself where there is no face, where the object matters more, or who stays when it says someone is outside ([`#mapa-planos`](../../../docs/index.html#mapa-planos)). For another moment, `GET /api/projects/{id}/source-frame?seconds=` returns one frame.

| Layout | Shows | Costs |
|---|---|---|
| none, or `fit` | The whole picture, on a blurred or black background | The picture gets small on a phone |
| `full-screen` | One window that fills the screen and may travel | Loses the sides |
| `split` | Two places of the same moment, one above the other | Each gets half the height |
| `camera-game` | A small camera from the corner above, the rest of the screen below | Needs the exact rectangle of the camera |

Any of them may be the right one, and one clip may mix them. What the footage needs and the user chose decides, not this table. Leaving `layout` out is a choice too: it gives the blurred background.

**In a horizontal clip** the parts stand side by side: `split` takes `left`, `right` and `dividerX`, and `camera-game` takes `cameraWidth` and `cameraSide`. `fit` needs its `background` written. A recording that is not 16:9 needs `original`, which says whether it fills the screen or is shown whole and over what: ask the user ([`#montagem-deitada`](../../../docs/index.html#montagem-deitada), [`#original-deitado`](../../../docs/index.html#original-deitado)).

Two people in one wide picture can share the screen (`split`), or take turns in `full-screen`, one segment for each turn of speech. The transcript does not say who is speaking: look at the frames and listen.

To follow a person, use several points in the window, on the seconds where they move; between points the window travels. When the camera cuts inside a segment, the window must jump with it: write the second of the cut in the new point and `"curve": "hold"` in the one before it. The shot map already writes both. On the screen, **Edição → Zoom → Câmera que passeia** lets a person drag the window over the video, and **Seguir a pessoa** proposes the points ([`#seguir-pessoa`](../../../docs/index.html#seguir-pessoa)).

## 4. Document

Fields, limits and two very different examples: [`#api-montagem-clipe`](../../../docs/index.html#api-montagem-clipe). Rules of each layout: [`#montagem-clipe`](../../../docs/index.html#montagem-clipe). The shape:

```json
{
  "contract": "clipforge.clip-montage", "version": 1, "expectedCurrentRevisionId": null, "name": "…",
  "transcript": { "revisionId": "…", "contentHash": "…" },
  "segments": [ { "startSeconds": 0, "endSeconds": 0, "layout": { "kind": "…" } } ],
  "captions": {}, "titles": [], "volume": {}
}
```

`captions`, `titles`, `volume` and `music` are optional: without them there are none. `highlight.box` draws a box around the spoken word and `highlight.scale` makes it grow; both are options ([`#legenda-caixa`](../../../docs/index.html#legenda-caixa)). So are `endAtSentence: true`, which closes the block where the sentence ends, and `breakBefore: [indexes]`, the words that start a block ([`#legenda-quebra`](../../../docs/index.html#legenda-quebra)). Text stays inside the safe area of the destination. Without one in the channel file, the program measures from (64, 220) to (900, 1520) of the 1080 × 1920 picture, so centred text sits at `x` 482, not 540, and `y` is the bottom of the caption.

**Movement is a choice.** Framing points and titles take a `curve`, simple or with a rhythm ([`#ritmo-edicao`](../../../docs/index.html#ritmo-edicao)). A title stands still without `keys`; with them it may come from outside the screen, if it crosses the margin in up to 24 frames and stops inside ([`#titulo-movimento`](../../../docs/index.html#titulo-movimento)). Offer it, never add it unasked.

**Colours are chosen for each video, looking at the frame.** No colour is the house default, and neither is the one of the last clip. Take the frames where the captions will sit and propose two or three sets that differ in more than hue. Each one must stand out from that frame and belong with the channel's brand; say why it does. Show them on the frames themselves, one folder each, with `--frames` and without `--apply`: no version is saved. The user picks. The API warns when a word fades into its box or the caption into the picture ([`#legenda-contraste`](../../../docs/index.html#legenda-contraste)); it never changes a colour.

**Sound.** Ask which loudness the destination wants, and whether to touch it at all: without `volume` the recording keeps its own level, and the number in an example is not advice. The ending is only the last segment and its fade.

**Music is a choice, never a default.** Without `music` the clip only has the sound of the recording. With it, one local file goes under the speech and can go down while someone talks. Use only a file the user named and authorized: nothing is searched or downloaded. Import it first and write its `assetId` in the document. How to import, choose and check it: [`clipforge-editorial-editing`](../../clipforge-editorial-editing/references/musica-sob-a-fala.md) (in Portuguese).

Save the document outside Git, in the channel's work folder or in `artifacts/`. The API does not keep it.

## 5. Simulate, save, look

```powershell
& .venv\Scripts\python.exe skills/clipforge-clips-from-video/scripts/compose_clip.py clipe.json --project-id "<project-id>" --frames quadros
& .venv\Scripts\python.exe skills/clipforge-clips-from-video/scripts/compose_clip.py clipe.json --project-id "<project-id>" --apply --frames quadros
```

The first line saves no version: it lists the segments and the warnings and, with `--frames`, writes three finished frames of every segment; `--at 0,1.5,8` picks other moments. Without the script, `POST /api/projects/{id}/sequence/montage/preview/frames?frames=0,45,90` answers finished frames of the same document ([`#api-montagem-clipe`](../../../docs/index.html#api-montagem-clipe)). An error names the field and what to do; fix them all at once. The second one saves the version and takes the frames from it. Look at each frame: face and object inside, caption not over them, nothing cut at the divider. To change something, edit the document, put the version the helper printed in `expectedCurrentRevisionId` and run it again. The earlier version stays in the history.

**Several clips of one project.** A project has one sequence, so each saved clip takes the place of the one before. Simulating works even when `expectedCurrentRevisionId` is old: the answer brings `stale`, with the current version, and saving that document is still refused. To save over the current version without editing the JSON, add `--replace-current` to `--apply`, only when replacing it is what the user wants: nothing does it on its own. The earlier version stays in the history. Running the same command again writes nothing when the current version already is that document: it says so and goes on, to the frames or to the export.

To test one segment in motion, write a second document with only that segment and export it (section 6). It becomes a version too, and the whole clip then replaces it.

## 6. Export and check

Add `--export <new name>.mp4`. The render waits in the machine queue. With `volume.loudness` in the document, the helper also brings the finished sound to that level and prints the measure. The file is saved even when the goal is not met, and then a line `aviso volume:` says which of the two failed (loudness or peak), with the numbers and what to try. The exit code is still 0: read the lines, and take the warning to the user.

Watch the MP4 at phone size and listen to it: every cut, the first and last second, the caption against the speech. Tell the user what you saw and heard and what you could not check. Exporting is not publishing.

A long original can then give its space back: keep the used stretches and, only if the user asks for it and confirms, release the original ([`#fonte-trechos`](../../../docs/index.html#fonte-trechos)).

## When something is off

| Sign | Do |
|---|---|
| 409 | Someone saved another version. Read it before replacing it. |
| `aviso versão:` in a simulation | Another version was saved after the one in the JSON. The simulation is good; `--apply` alone will be refused (section 5). |
| `aviso volume:` | Say the numbers to the user. The line says what moves that case: with the peak ceiling in the way, a higher target changes nothing. |
| `camera-game` refused because the camera appears in the game | Move or shrink the game window, or the camera would show twice. |
| Warning that a cut drops a word | Move the cut to the edge of the word, or cut by `words`. |
| Warning that a colour almost vanishes | Look at the frame it names. Offer another colour, an outline or another height; the user may also keep it. |
| Warning that a title or the caption covers a face | Look at the frame of the seconds it names. Change the height, the time or the window, or keep it if the user wants it so. Only a few frames are looked at: no warning is not a guarantee. |
| `faces-not-checked` | The face model is not on this computer. The line says the command that installs it: ask the user before downloading. |
| The person leaves the window | Add a point where they leave, or shorten the segment. |
| A small correction in a finished clip | Use the [editorial editing Skill](../../clipforge-editorial-editing/SKILL.md): the clip is an ordinary sequence. A segment there only gets shorter. |
| The clip cuts off speech that has to come back | Change the seconds in the document and apply it again, or see [the three ways](../../clipforge-editorial-editing/references/corte-ou-sequencia.md#trazer-de-volta-uma-fala-cortada) (in Portuguese). |
| The JSON of the clip is lost, or nobody knows which clip it is | [Read it back from the saved version](../../clipforge-editorial-editing/references/corte-ou-sequencia.md#o-json-do-clipe-montado-se-perdeu), or [find it by date](../../clipforge-editorial-editing/references/corte-ou-sequencia.md#achar-o-clipe-de-ontem) (in Portuguese). |
