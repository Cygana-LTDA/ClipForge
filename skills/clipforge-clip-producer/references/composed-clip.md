# One composed clip from a stream or a long recording

One JSON document, `clipforge.clip-montage` v1, describes the whole vertical clip in seconds of the original. The API checks it, writes one version of the project's sequence or nothing, and renders it. There is no script to write.

Contents: [Style first](#style-first) · [1. Source](#1-source) · [2. Speech](#2-speech) · [3. Look](#3-look) · [4. Document](#4-document) · [5. Simulate, save, look](#5-simulate-save-look) · [6. Export and check](#6-export-and-check) · [When something is off](#when-something-is-off)

## Style first

Opening, order, rhythm, length, framing, captions, titles, volume and ending come from the channel file or are built with the user in the [shared step](../../../canais/README.md). The small test here is **one segment of the clip**, exported. The program has no default for any of them: a field you leave out means what the documentation says, and nothing else. If the user did not choose something that changes the result, ask; do not fill it in quietly.

## 1. Source

| Situation | Route |
|---|---|
| The recording is on this computer | `POST /api/projects/local` with its full path. It is read in place, never copied, changed or deleted. |
| It is a link and only part of it matters | `POST /api/downloads` with `startSeconds` and `endSeconds`. Needs the user's authorization for that link, like any download. Second zero of the project is the beginning of the downloaded file. |
| The project exists | Use it. |

Rules and fields: [`#fonte-local`](../../../docs/index.html#fonte-local), [`#fonte-intervalo`](../../../docs/index.html#fonte-intervalo).

## 2. Speech

Captions and cuts tied to speech need the project's transcript: `POST /api/projects/{id}/transcribe`, then follow the job. The words, with their global indexes and seconds, come from `GET /api/projects/{id}/analysis-package`, which also brings the `revisionId` and `contentHash` the document asks for. Never write a word time by hand. A clip without captions and cut only by seconds needs no transcript.

Listen for what the transcript misses: music, shouting and two people at once. A wrong word is corrected in the document (`captions.replace`), which keeps its time.

## 3. Look

See the original before deciding a window: `GET /api/projects/{id}/source-frame?seconds=` returns one frame. Take a few along every segment, more where someone moves. Note, as fractions of the picture, where the face, the hands, the object or the game is.

| Layout | Shows | Costs |
|---|---|---|
| none, or `fit` | The whole picture, on a blurred or black background | The picture gets small on a phone |
| `full-screen` | One window that fills the screen and may travel | Loses the sides |
| `split` | Two places of the same moment, one above the other | Each gets half the height |
| `camera-game` | The streamer's camera above, the game below | Needs the exact rectangle of the camera |

Any of them may be the right one, and one clip may mix them. What the footage needs and the user chose decides, not this table. Leaving `layout` out is a choice too: it gives the blurred background.

To follow a person, use several points in the window, on the seconds where they move; between points the window travels. On the screen, **Edição → Compor e tratar imagem → Enquadramento que se move na fonte** lets a person drag the window over the video, and **Reenquadramento assistido** proposes the points ([`#seguir-pessoa`](../../../docs/index.html#seguir-pessoa)).

## 4. Document

Fields, limits and a full example: [`#api-montagem-clipe`](../../../docs/index.html#api-montagem-clipe). Rules of each layout: [`#montagem-clipe`](../../../docs/index.html#montagem-clipe). The shape:

```json
{
  "contract": "clipforge.clip-montage", "version": 1, "expectedCurrentRevisionId": null, "name": "…",
  "transcript": { "revisionId": "…", "contentHash": "…" },
  "segments": [ { "startSeconds": 0, "endSeconds": 0, "layout": { "kind": "…" } } ],
  "captions": {}, "titles": [], "volume": {}
}
```

`captions`, `titles` and `volume` are optional: without them there are none. `highlight.box` draws a box around the spoken word and `highlight.scale` makes it grow; both are options ([`#legenda-caixa`](../../../docs/index.html#legenda-caixa)). Text stays inside the safe area of the destination.

**Colours are chosen for each video, looking at the frame.** No colour is the house default, and neither is the one of the last clip. Take the frames where the captions will sit, propose two or three sets that differ from each other and show them on those frames (`--frames`), not on a flat background: for example dark letters in a pale blue box, white letters in a deep green one, or no box and a coral word. The user picks. The API warns when a word fades into its box or the caption into the picture ([`#legenda-contraste`](../../../docs/index.html#legenda-contraste)); it never changes a colour.

 Save the document in the project's own work folder, outside Git.

## 5. Simulate, save, look

```powershell
& .venv\Scripts\python.exe skills/clipforge-clip-producer/scripts/compose_clip.py clipe.json --project-id "<project-id>"
& .venv\Scripts\python.exe skills/clipforge-clip-producer/scripts/compose_clip.py clipe.json --project-id "<project-id>" --apply --frames quadros
```

The first line writes nothing and lists the segments and the warnings. An error names the field and what to do; fix them all at once. The second one saves the version and three finished frames of every segment; `--at 0,1.5,8` picks other moments. Look at each frame: face and object inside, caption not over them, nothing cut at the divider. To change something, edit the document, put the version the helper printed in `expectedCurrentRevisionId` and run it again. The earlier version stays in the history.

## 6. Export and check

Add `--export <new name>.mp4`. The render waits in the machine queue. With `volume.loudness` in the document, the helper also brings the finished sound to that level and prints the measure.

Watch the MP4 at phone size and listen to it: every cut, the first and last second, the caption against the speech. Tell the user what you saw and heard and what you could not check. Exporting is not publishing.

A long original can then give its space back: keep the used stretches and, only if the user asks for it and confirms, release the original ([`#fonte-trechos`](../../../docs/index.html#fonte-trechos)).

## When something is off

| Sign | Do |
|---|---|
| 409 | Someone saved another version. Read it before replacing it. |
| `camera-game` refused because the camera appears in the game | Move or shrink the game window, or the camera would show twice. |
| Warning that a cut drops a word | Move the cut to the edge of the word, or cut by `words`. |
| Warning that a colour almost vanishes | Look at the frame it names. Offer another colour, an outline or another height; the user may also keep it. |
| The person leaves the window | Add a point where they leave, or shorten the segment. |
| A small correction in a finished clip | Use the [editorial editing Skill](../../clipforge-editorial-editing/SKILL.md): the clip is an ordinary sequence. |
