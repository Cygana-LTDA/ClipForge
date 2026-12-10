// Default 9:16 frame. Documents without width/height keep it, so older revisions paint unchanged.
export const WIDTH = 1080
export const HEIGHT = 1920
export const FPS = 30
export const AUDIO_RATE = 48000
export const FRAME_SIZES = [[1080, 1920], [1080, 1350], [1080, 1080]]
// Local brand-kit fonts (skills/clipforge-vertical-ad/brands/*/fonts). Arial is the system default.
export const FONT_FAMILIES = ['Arial', 'Exo 2', 'Urbanist']

export function frameSize(composition) {
  return { width: composition.width ?? WIDTH, height: composition.height ?? HEIGHT }
}

// Registers each brand font once. `source` is a URL (preview) or the font bytes (export).
// Both files are variable fonts, so one face covers every weight from 100 to 900.
export async function loadFonts(sources) {
  for (const { family, source } of sources) {
    if (family === 'Arial' || [...document.fonts].some(face => face.family.replace(/"/g, '') === family)) continue
    const face = new FontFace(family, typeof source === 'string' ? 'url("' + source + '")' : source, { weight: '100 900' })
    document.fonts.add(await face.load())
  }
}

export function usedFonts(composition) {
  const layers = (composition.scenes ?? []).flatMap(scene => scene.layers).concat(composition.layers)
  return [...new Set(layers.map(layer => layer.fontFamily).filter(family => family && family !== 'Arial'))]
}

// 48 kHz is divisible by 30 fps, so the export has an exact sample for every edit boundary.
export function audioPlan(composition) {
  if (!composition.audio) return null
  const audio = composition.audio
  const samples = AUDIO_RATE / FPS
  return {
    start: audio.startFrame * samples,
    length: (audio.endFrame - audio.startFrame) * samples,
    source: audio.sourceStartFrame * samples,
    volume: audio.volume,
    fadeIn: audio.fadeInFrames * samples,
    fadeOut: audio.fadeOutFrames * samples,
    total: composition.durationFrames * samples,
  }
}

export function audioVolumeAt(plan, sample) {
  const elapsed = sample - plan.start
  if (elapsed < 0 || elapsed >= plan.length) return 0
  const input = plan.fadeIn ? Math.min(1, elapsed / plan.fadeIn) : 1
  const output = plan.fadeOut ? Math.min(1, (plan.length - elapsed) / plan.fadeOut) : 1
  return plan.volume * Math.min(input, output)
}

export function activeSceneAt(composition, frame) {
  let start = 0
  const scenes = composition.scenes ?? []
  for (const [index, scene] of scenes.entries()) {
    const end = start + scene.durationFrames
    if (frame >= start && frame < end) return { scene, previous: scenes[index - 1], relative: frame - start }
    start = end
  }
  return null
}

function ratioFor(ratio, easing) {
  if (easing === 'ease-out') return 1 - (1 - ratio) ** 3
  if (easing === 'ease-in-out') return ratio * ratio * (3 - 2 * ratio)
  return ratio
}

export function transformAt(keys, frame) {
  const next = keys.findIndex(key => key.frame > frame)
  if (next === 0) return keys[0]
  if (next < 0) return keys[keys.length - 1]
  const from = keys[next - 1]
  const to = keys[next]
  const ratio = ratioFor((frame - from.frame) / (to.frame - from.frame), to.easing)
  return {
    x: from.x + (to.x - from.x) * ratio,
    y: from.y + (to.y - from.y) * ratio,
    scale: from.scale + (to.scale - from.scale) * ratio,
    opacity: from.opacity + (to.opacity - from.opacity) * ratio,
  }
}

function waitFor(media, event, start) {
  return new Promise((resolve, reject) => {
    const cleanup = () => {
      clearTimeout(timeout)
      media.removeEventListener(event, complete)
      media.removeEventListener('error', fail)
    }
    const complete = () => { cleanup(); resolve() }
    const fail = () => { cleanup(); reject(new Error('Não foi possível abrir o arquivo visual.')) }
    const timeout = setTimeout(fail, 15000)
    media.addEventListener(event, complete, { once: true })
    media.addEventListener('error', fail, { once: true })
    start()
  })
}

export async function loadMedia(kind, url, cors = true) {
  if (kind === 'image') {
    const image = new Image()
    if (cors) image.crossOrigin = 'anonymous'
    image.src = url
    await image.decode()
    return image
  }
  const video = document.createElement('video')
  if (cors) video.crossOrigin = 'anonymous'
  video.preload = 'auto'
  video.muted = true
  await waitFor(video, 'loadeddata', () => { video.src = url })
  return video
}

function fontFor(layer) {
  const family = layer.fontFamily && layer.fontFamily !== 'Arial' ? '"' + layer.fontFamily + '", ' : ''
  return (layer.fontWeight ?? 700) + ' ' + layer.fontSize + 'px ' + family + 'Arial, sans-serif'
}

// Sets the layer's extra space between letters and returns it in pixels. The canvas adds it after
// every character, the last one included, so measured widths carry one extra gap at the end.
// Without the field the context is left alone and the text paints exactly as before.
function spacingFor(context, layer) {
  const spacing = layer.letterSpacing ?? 0
  if (!spacing || !('letterSpacing' in context)) return 0
  context.letterSpacing = spacing + 'px'
  return spacing
}

// Visible advance of a line: the trailing gap after the last letter does not count.
function lineWidth(context, line, spacing) {
  return context.measureText(line).width - (line ? spacing : 0)
}

function wrapLines(context, text, width, spacing = 0) {
  const lines = []
  for (const paragraph of text.split('\n')) {
    let line = ''
    for (const word of paragraph.split(/\s+/)) {
      const next = line ? line + ' ' + word : word
      if (line && lineWidth(context, next, spacing) > width) {
        lines.push(line)
        line = word
      } else line = next
    }
    lines.push(line)
  }
  return lines
}

function drawText(context, layer) {
  context.font = fontFor(layer)
  const spacing = spacingFor(context, layer)
  context.textBaseline = 'top'
  context.textAlign = layer.align ?? 'left'
  const lineHeight = layer.fontSize * 1.2
  // Center and right alignment place the trailing gap too, so it is shifted back out of the line.
  const x = layer.align === 'center' ? (layer.width + spacing) / 2 : layer.align === 'right' ? layer.width + spacing : 0
  wrapLines(context, layer.text ?? '', layer.width, spacing)
    .forEach((line, index) => context.fillText(line, x, index * lineHeight, layer.width + spacing))
}

// A pill fits its background to the measured text, so no width table is needed per font.
// It is aligned horizontally inside the layer box and centered vertically in it, which lets a
// centered anchor scale the pill around its own middle.
export function pillBox(context, layer) {
  context.font = fontFor(layer)
  const spacing = spacingFor(context, layer)
  const padX = layer.padding ?? Math.round(layer.fontSize * 0.6)
  const padY = Math.round(padX / 2)
  const inner = Math.max(1, layer.width - 2 * padX)
  const lines = wrapLines(context, layer.text ?? '', inner, spacing)
  const textWidth = Math.min(inner, Math.max(0, ...lines.map(line => lineWidth(context, line, spacing))))
  const lineHeight = layer.fontSize * 1.2
  const width = Math.min(layer.width, Math.ceil(textWidth) + 2 * padX)
  const height = Math.ceil(lines.length * lineHeight) + 2 * padY
  const x = layer.align === 'center' ? (layer.width - width) / 2 : layer.align === 'right' ? layer.width - width : 0
  return { x, y: (layer.height - height) / 2, width, height, padX, padY, lines, lineHeight, spacing }
}

// The outline sits inside the rounded box: the current path is clipped and stroked at twice the
// width, so the inner half follows the corner radius and the box keeps its size.
function strokeInside(context, layer) {
  if (!layer.strokeWidth || !layer.strokeColor) return
  context.save()
  context.clip()
  context.lineWidth = layer.strokeWidth * 2
  context.strokeStyle = layer.strokeColor
  context.stroke()
  context.restore()
}

function drawPill(context, layer) {
  const box = pillBox(context, layer)
  context.beginPath()
  context.roundRect(box.x, box.y, box.width, box.height, Math.min(layer.radius, box.height / 2, box.width / 2))
  context.fillStyle = layer.fill
  context.fill()
  strokeInside(context, layer)
  context.fillStyle = layer.color ?? '#ffffff'
  context.textBaseline = 'alphabetic'
  context.textAlign = 'center'
  // Center capitals optically: the baseline sits half a cap height below the middle of each line.
  const cap = context.measureText('H').actualBoundingBoxAscent
  // The trailing letter gap is shifted out so spaced text stays centered on the pill.
  box.lines.forEach((line, index) => context.fillText(line, box.x + (box.width + box.spacing) / 2,
    box.y + box.padY + index * box.lineHeight + (box.lineHeight + cap) / 2, box.width - 2 * box.padX + box.spacing))
}

function cover(context, media, layer) {
  const width = media.videoWidth ?? media.naturalWidth
  const height = media.videoHeight ?? media.naturalHeight
  const scale = Math.max(layer.width / width, layer.height / height)
  const sourceWidth = layer.width / scale
  const sourceHeight = layer.height / scale
  context.drawImage(media, (width - sourceWidth) / 2, (height - sourceHeight) / 2,
    sourceWidth, sourceHeight, 0, 0, layer.width, layer.height)
}

async function paintScene(canvas, size, background, layers, frame, assets) {
  const context = canvas.getContext('2d', { alpha: false })
  context.setTransform(canvas.width / size.width, 0, 0, canvas.height / size.height, 0, 0)
  context.fillStyle = background
  context.fillRect(0, 0, size.width, size.height)
  for (const layer of layers) {
    if (frame < layer.startFrame || frame >= layer.endFrame) continue
    const relative = frame - layer.startFrame
    const transform = transformAt(layer.keys, relative)
    if (transform.opacity === 0) continue
    const media = layer.assetId && assets.get(layer.assetId)
    if (layer.kind === 'video' && media) {
      const time = (layer.sourceStartFrame + relative) / FPS
      if (Math.abs(media.currentTime - time) > 0.001)
        await waitFor(media, 'seeked', () => { media.currentTime = time })
    }
    context.save()
    // x/y always place the unscaled top-left corner; the anchor only moves the scale pivot.
    // Without an anchor the pivot is the corner, exactly as before the field existed.
    const anchorX = (layer.anchorX ?? 0) * layer.width
    const anchorY = (layer.anchorY ?? 0) * layer.height
    context.translate(transform.x + anchorX, transform.y + anchorY)
    context.scale(transform.scale, transform.scale)
    context.translate(-anchorX, -anchorY)
    context.globalAlpha = transform.opacity
    if (layer.kind === 'pill') {
      drawPill(context, layer)
      context.restore()
      continue
    }
    context.fillStyle = layer.fill
    context.beginPath()
    context.roundRect(0, 0, layer.width, layer.height, layer.radius)
    context.clip()
    if (layer.kind === 'text') drawText(context, layer)
    else if (media) cover(context, media, layer)
    else if (layer.kind === 'shape') {
      context.fillRect(0, 0, layer.width, layer.height)
      strokeInside(context, layer)
    }
    context.restore()
  }
}

const transitionBuffers = new WeakMap()
function buffersFor(canvas) {
  let buffers = transitionBuffers.get(canvas)
  // The preview canvas changes size with the frame format, so stale buffers are replaced.
  if (!buffers || buffers[0].width !== canvas.width || buffers[0].height !== canvas.height) {
    buffers = [new OffscreenCanvas(canvas.width, canvas.height), new OffscreenCanvas(canvas.width, canvas.height)]
    transitionBuffers.set(canvas, buffers)
  }
  return buffers
}

// A carousel card is its scene painted on its own: the entry transition is replaced by a cut,
// so each exported card starts clean. Outside transitions it equals the full-video frame.
export function paintSceneFrame(canvas, composition, scene, relative, assets) {
  return paintScene(canvas, frameSize(composition), scene.background, scene.layers, relative, assets)
}

// Preview and export share exactly the same scene and transition painter.
export async function paintFrame(canvas, composition, frame, assets) {
  const size = frameSize(composition)
  const active = activeSceneAt(composition, frame)
  if (!active) return paintScene(canvas, size, composition.background, composition.layers, frame, assets)
  const { scene, previous, relative } = active
  if (relative >= scene.transitionFrames || scene.transition === 'cut')
    return paintScene(canvas, size, scene.background, scene.layers, relative, assets)

  // A transition begins on the incoming card. Hold the last outgoing frame instead of
  // overlapping durations, so reordering keeps the sequence and audio clock intact.
  const [from, to] = buffersFor(canvas)
  await paintScene(from, size, previous?.background ?? composition.background, previous?.layers ?? [], (previous?.durationFrames ?? 1) - 1, assets)
  await paintScene(to, size, scene.background, scene.layers, relative, assets)
  const context = canvas.getContext('2d', { alpha: false })
  const progress = relative / (scene.transitionFrames - 1)
  context.setTransform(1, 0, 0, 1, 0, 0)
  context.drawImage(from, 0, 0)
  if (scene.transition === 'slide') context.drawImage(to, Math.round(canvas.width * (1 - ratioFor(progress, 'ease-in-out'))), 0)
  else {
    context.globalAlpha = progress
    context.drawImage(to, 0, 0)
    context.globalAlpha = 1
  }
}
