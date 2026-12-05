export const WIDTH = 1080
export const HEIGHT = 1920
export const FPS = 30
export const AUDIO_RATE = 48000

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

function drawText(context, layer) {
  context.font = '700 ' + layer.fontSize + 'px Arial, sans-serif'
  context.textBaseline = 'top'
  const lineHeight = layer.fontSize * 1.2
  let y = 0
  for (const paragraph of (layer.text ?? '').split('\n')) {
    let line = ''
    for (const word of paragraph.split(/\s+/)) {
      const next = line ? line + ' ' + word : word
      if (line && context.measureText(next).width > layer.width) {
        context.fillText(line, 0, y, layer.width)
        y += lineHeight
        line = word
      } else line = next
    }
    context.fillText(line, 0, y, layer.width)
    y += lineHeight
  }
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

async function paintScene(canvas, background, layers, frame, assets) {
  const context = canvas.getContext('2d', { alpha: false })
  context.setTransform(canvas.width / WIDTH, 0, 0, canvas.height / HEIGHT, 0, 0)
  context.fillStyle = background
  context.fillRect(0, 0, WIDTH, HEIGHT)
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
    context.translate(transform.x, transform.y)
    context.scale(transform.scale, transform.scale)
    context.globalAlpha = transform.opacity
    context.fillStyle = layer.fill
    context.beginPath()
    context.roundRect(0, 0, layer.width, layer.height, layer.radius)
    context.clip()
    if (layer.kind === 'text') drawText(context, layer)
    else if (media) cover(context, media, layer)
    else if (layer.kind === 'shape') context.fillRect(0, 0, layer.width, layer.height)
    context.restore()
  }
}

const transitionBuffers = new WeakMap()
function buffersFor(canvas) {
  let buffers = transitionBuffers.get(canvas)
  if (!buffers) {
    buffers = [new OffscreenCanvas(canvas.width, canvas.height), new OffscreenCanvas(canvas.width, canvas.height)]
    transitionBuffers.set(canvas, buffers)
  }
  return buffers
}

// Preview and export share exactly the same scene and transition painter.
export async function paintFrame(canvas, composition, frame, assets) {
  const active = activeSceneAt(composition, frame)
  if (!active) return paintScene(canvas, composition.background, composition.layers, frame, assets)
  const { scene, previous, relative } = active
  if (relative >= scene.transitionFrames || scene.transition === 'cut')
    return paintScene(canvas, scene.background, scene.layers, relative, assets)

  // A transition begins on the incoming card. Hold the last outgoing frame instead of
  // overlapping durations, so reordering keeps the sequence and audio clock intact.
  const [from, to] = buffersFor(canvas)
  await paintScene(from, previous?.background ?? composition.background, previous?.layers ?? [], (previous?.durationFrames ?? 1) - 1, assets)
  await paintScene(to, scene.background, scene.layers, relative, assets)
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
