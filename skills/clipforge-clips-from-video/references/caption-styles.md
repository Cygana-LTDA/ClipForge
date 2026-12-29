# Cut appearance

ClipForge burns ASS captions into a 1080×1920 render.

## Background, badge, title and bar

They are separate from the caption style, and each one turns off by itself. The creation route takes the optional `appearance`:

```json
{"background": "blur", "showNumber": true, "showTitle": true, "showProgress": true}
```

`background` is `blur` or `full-screen`, which fills the screen and loses the sides. Without `appearance` the cut comes out with all of them, as cuts always did; never pick a value the user did not choose. Repeating a `requestId` with another appearance is refused. In the helper: `--background`, `--[no-]number`, `--[no-]title` and `--[no-]progress`; what is not given is not sent. If the running API does not know the field, tell the user: "today the program always draws this". A saved cut keeps the appearance of its revision.

## Caption styles

None is the recommended one; `karaoke` is only what the API uses when the field is missing.

| Style | What it looks like |
|---|---|
| `karaoke` | White words with cumulative yellow timing highlight. |
| `minimal` | Smaller white copy, subtle fade, no visible color shift. |
| `tiktok` | Centered social caption with dark backing and pink timed highlight. |
| `gaming` | Larger impact, green highlight, slight rotation/pop. |
| `mrbeast` | Large uppercase copy, yellow highlight, stronger scale animation. |
| `clean` | Compact lower caption with restrained outline and fade. |
| `custom` | User-controlled font, text/highlight colors, size, and vertical position. |

None of them draws a box that follows the spoken word; `tiktok` has a fixed dark backing. [Where that box exists](../../clipforge-editorial-editing/references/corte-ou-sequencia.md#caixa-na-palavra-falada).

`custom` constraints:

- `fontName`: letters, digits, spaces, `_`, or `-`, maximum 60 characters. FFmpeg/libass falls back when the font is not installed.
- `textColor` and `highlightColor`: `#RRGGBB`.
- `fontSize`: 32–100.
- `position`: `top`, `center`, or `bottom`.

Use the creation form for a visual preset preview. The non-destructive editor stores style changes inside the new edit revision and automatically schedules a replacement render.
