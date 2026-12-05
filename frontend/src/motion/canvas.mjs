export const WIDTH = 1080
export const HEIGHT = 1920
export const FPS = 30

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

// Preview and export use this frame function with the same document and logical pixel grid.
export async function paintFrame(canvas, composition, frame, assets) {
  const context = canvas.getContext('2d', { alpha: false })
  context.setTransform(canvas.width / WIDTH, 0, 0, canvas.height / HEIGHT, 0, 0)
  context.fillStyle = composition.background
  context.fillRect(0, 0, WIDTH, HEIGHT)
  for (const layer of composition.layers) {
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
