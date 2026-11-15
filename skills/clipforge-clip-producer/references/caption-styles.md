# Caption styles

ClipForge burns ASS captions into a 1080×1920 render. Every style keeps the numbered badge, animated title, and progress bar; `--no-subtitles` suppresses spoken captions only.

| Style | Intended effect |
|---|---|
| `karaoke` | White words with cumulative yellow timing highlight; general-purpose default. |
| `minimal` | Smaller white copy, subtle fade, no visible color shift. |
| `tiktok` | Centered social caption with dark backing and pink timed highlight. |
| `gaming` | Larger impact, green highlight, slight rotation/pop. |
| `mrbeast` | Large uppercase copy, yellow highlight, stronger scale animation. |
| `clean` | Compact lower caption with restrained outline and fade. |
| `custom` | User-controlled font, text/highlight colors, size, and vertical position. |

Custom constraints:

- `fontName`: letters, digits, spaces, `_`, or `-`, maximum 60 characters. FFmpeg/libass falls back when the font is not installed.
- `textColor` and `highlightColor`: `#RRGGBB`.
- `fontSize`: 32–100.
- `position`: `top`, `center`, or `bottom`.

Use the creation form for a visual preset preview. The non-destructive editor stores style changes inside the new edit revision and automatically schedules a replacement render.
