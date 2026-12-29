# API of the simple cuts

Base URL: `http://127.0.0.1:5187/api`.

Relevant endpoints:

- `GET /health`: local availability.
- `GET /projects`: project discovery.
- `GET /projects/{projectId}`: project, duration, transcript state, clips, and clip render state.
- `GET /projects/{projectId}/analyses`: candidate batches.
- `GET /analyses/{analysisId}`: one batch, with its state and counts.
- `GET /analyses/{analysisId}/candidates`: reviewed candidates and eligibility fields.
- `PUT /candidates/{candidateId}/review`: approving a candidate also promotes it and schedules render. Send `state`, boundaries, `captionStyle`, and optional `captionStyleOptions`.
- `POST /candidates/{candidateId}/promote`: idempotent compatibility endpoint; accepts subtitle/style settings and ensures render is scheduled.
- `POST /projects/{projectId}/clips`: creates one explicit interval and schedules render.
- `POST /projects/{projectId}/clips/batch`: prepares 1–100 explicit intervals as a pipeline and returns `clips`, `jobs`, and per-item `failures`. Each successful item is persisted and can start rendering before later items finish preparation. Send a stable `requestId` to make retries idempotent.
- `GET /jobs/{jobId}`: render status for batch-created clips.
- `GET /clips/{clipId}/download`: the finished MP4, with the title as the file name. `GET /clips/{clipId}/preview` plays the same file in a page. Both answer 404 while there is no render.
- `POST /clips/{clipId}/render`: renders the cut again as it is now, after a failed or cancelled job. Creating, promoting and saving an edit already do it.

Creation payload fields:

```json
{
  "title": "Optional title",
  "startSeconds": 12.5,
  "endSeconds": 39.8,
  "subtitlesEnabled": true,
  "captionStyle": "custom",
  "captionStyleOptions": {
    "fontName": "Montserrat",
    "textColor": "#FFFFFF",
    "highlightColor": "#39FF88",
    "fontSize": 72,
    "position": "center"
  }
}
```

`appearance` is optional, here and in the candidate review and promotion: `{"background": "blur" | "full-screen", "showNumber": true, "showTitle": true, "showProgress": true}`. Without it the cut keeps the classic look: blurred background, badge, title box and bar. `full-screen` fills the screen and loses the sides. Never choose a value on your own. Rule: [`#aparencia-corte`](../../../docs/index.html#aparencia-corte).

Batch envelope:

```json
{
  "requestId": "stable-client-operation-id",
  "clips": []
}
```

The server validates intervals, assigns the sequence number, derives missing metadata from the transcript, persists style settings and the render job together, and writes the final file beneath `Clips\{Project Name}`. `GET /jobs/{jobId}` includes persisted per-stage timings. A completed render has passed existence, size, duration, stream decoding, 1080×1920/60 fps, H.264/AAC, and ASS caption/style checks.
