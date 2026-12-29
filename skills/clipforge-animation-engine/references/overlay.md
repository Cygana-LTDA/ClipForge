# Modo overlay: gráfico do motor sobre uma sequência de edição

Use quando o pedido é pôr um gráfico do motor (pílula, chip, número em
destaque, linha de chamada, elementos de mapa com alpha) **por cima de um vídeo
gravado** que está sendo editado na sequência do ClipForge. O motor renderiza
só o trecho gráfico, com fundo transparente e sem áudio; a sequência compõe o
overlay com o FFmpeg. Especificação normativa:
`docs/index.html#animacao-overlay` e `#api-graficos-sequencia`.

## Antes de começar

- O overlay sai de uma **revisão salva**. Escreva o documento com cenas de
  camadas (ou templates) cujas entradas tenham `constraints.alpha: true` no
  manifesto (`GET /api/animation/manifest`). Template ou elemento com alpha
  `false` desenha fundo de quadro inteiro e é recusado. Aceitam alpha os
  elementos que só desenham as próprias formas: `text.*` (pill, número,
  legenda, SelectionBox, faixa de título, texto digitado), `label.*` (chip,
  linha-guia, nota de fonte, selo de acelerado, @handle), `diagram.*`, `map.*`,
  `data.*` (gráfico, contador, paginação, ícone, enxame, escala), `ui.*`
  (mockup, mascote, tabela de specs, CTA, terminal, menu). Não aceitam:
  `basic.*`, `texture.grain`, `media.*` e todos os templates (pintam fundo).
- **Sem áudio.** Revisão com `audio.narration`, `audio.music` ou
  `audio.sonify` é recusada (`overlay.audio_not_allowed`). O som continua o da
  sequência. **Regra decidida** pelo usuário em 15/12/2026: manter a recusa.
  A sequência tem o som da gravação e uma música sob a fala, e mais nada: não
  recebe narração nem efeito sonoro, e B-roll entra mudo. Se o gráfico pede um
  efeito, diga isso antes de montar e aponte onde o ClipForge põe efeito: no
  [anúncio vertical](../../clipforge-vertical-ad/SKILL.md) e na
  [história](../../clipforge-sound-and-music/SKILL.md). Não tente contornar a
  recusa nem mover o áudio da animação para a mixagem.
- **30 fps nos dois lados.** O quadro `k` do trecho é o quadro `fromFrame + k`
  da animação e aparece no quadro `startFrame + k` da sequência. Nada é
  reamostrado. Para alinhar com uma fala da sequência, ache o quadro da palavra
  na transcrição da sequência e escolha `startFrame`; não há timing por
  palavras entre os dois documentos.

- **O mesmo formato dos dois lados.** O overlay sai na tela do documento (1080 ×
  1920 ou 1920 × 1080) e só entra numa sequência igual. Diferente, a sequência
  recusa (`sequence.graphics.size_mismatch`): faça a animação no formato dela.

## Passo a passo pela API

1. Salve a revisão (`POST /api/animation/projects/{id}/revisions`) e confira os
   quadros do trecho em PNG (`/frames/{n}`). O PNG avulso tem fundo da marca;
   o overlay troca só o fundo.
2. Peça o overlay do trecho:

   ```powershell
   $body = @{ profile = 'overlay'; startFrame = 0; endFrame = 90 } | ConvertTo-Json
   $job = Invoke-RestMethod -Method Post -ContentType 'application/json' `
     -Uri "$api/animation/projects/$project/revisions/$revision/renders" -Body $body
   ```

   Idempotente por revisão e trecho: o mesmo pedido devolve o mesmo job, também
   já concluído. Um 422 `animation.overlay_invalid` traz `issues` com `code` e
   `path` (tabela abaixo); corrija o documento ou o trecho e salve outra
   revisão. `startFrame`/`endFrame` em outro perfil é 400.
3. Espere `completed` em `/api/animation/renders/{jobId}/wait`. A fase
   `pack` monta o MOV; a API confere `png`, `rgba`, o tamanho, `30/1`, o
   número de quadros e a ausência de áudio antes de promover
   `overlay.mov`. `/renders/{jobId}/video` serve o MOV (`video/quicktime`).
4. Na sequência, envie `put-graphics` no envelope
   `clipforge.sequence-operations` v1 com os mesmos projeto, revisão e trecho
   (`fromFrame`/`toFrame`), o `startFrame` na saída e, se quiser, `opacity` em
   (0, 1]. Simule em `/operations/preview`, peça a prancha em
   `/operations/preview/graphics/{itemId}` (quadro anterior, primeiro, último e
   posterior) e aplique. A revisão aplicada é `clipforge.sequence-document` v5.

## Códigos

| Código | Caminho | Corrija |
|---|---|---|
| `overlay.range_invalid` | `""` | Trecho vazio, negativo ou além de `durationFrames`. |
| `overlay.fps_mismatch` | `/fps` | A revisão precisa de `fps: 30`. |
| `overlay.audio_not_allowed` | `/audio` | Tire narração, música e Sonify da revisão do overlay. |
| `overlay.alpha_unsupported` | `/scenes/i/template` ou `/scenes/i/layers/j/element` | Troque a entrada por uma com `alpha: true`, ou tire do trecho a camada que desenha fundo (camadas fora do trecho não contam; se ele começa dentro de uma transição, conta o último quadro da cena anterior). |
| `sequence.graphics.overlay_missing` | operação | Renderize o overlay de exatamente esse trecho (ou o MOV mudou depois de fixado). |
| `sequence.graphics.size_mismatch` | operação | A animação é vertical e a sequência é deitada, ou o contrário. Use uma revisão no formato da sequência. |
| `sequence.graphics.position_invalid` | operação | O item precisa caber inteiro na sequência, também depois das outras operações do lote. |
| `sequence.graphics.overlap` | operação | Dois gráficos não podem se sobrepor; até 20 por sequência (`sequence.graphics.limit`). |

Os demais (`id_invalid`, `not_found`, `revision_not_found`, `range_invalid`,
`fps_mismatch`, `opacity_invalid`) estão na tabela da especificação.

## O que conferir na prancha e no MP4

- O gráfico fica acima do vídeo e do B-roll e **abaixo** de legendas e
  títulos da sequência: confira se não cobre a legenda nem um rosto.
- Fora do gráfico (alpha 0) o vídeo é o mesmo da revisão anterior, byte a
  byte; bordas suaves misturam vídeo e gráfico. As cores do gráfico seguem o
  espaço de cor do vídeo (BT.709 nas fontes HD marcadas).
- Para trocar o trecho, renderize o overlay do novo trecho antes de reenviar
  `put-graphics` com o mesmo `id`; `delete-graphics` retira o item, e sem
  gráficos a revisão volta ao formato anterior.
