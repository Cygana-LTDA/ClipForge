import type { Asset, Composition, Key, Layer } from './types'

export function newLayer(kind: Layer['kind'], duration: number, asset?: Asset): Layer {
  return {
    id: crypto.randomUUID(), name: asset?.name.slice(0, 80) ?? (kind === 'text' ? 'Texto' : 'Forma'), kind,
    startFrame: 0, endFrame: kind === 'video' && asset ? Math.min(duration, asset.durationFrames) : duration,
    width: kind === 'text' ? 850 : 600, height: kind === 'text' ? 240 : 640, fill: kind === 'text' ? '#ffffff' : '#2846e8',
    radius: kind === 'text' ? 0 : 42, fontSize: 88, text: kind === 'text' ? 'Edite seu texto' : undefined,
    assetId: asset?.id, sourceStartFrame: 0,
    keys: [{ frame: 0, x: 110, y: 440, scale: 1, opacity: 1, easing: 'linear' }],
  }
}

export const blankComposition = (): Composition => ({
  contract: 'clipforge.motion-document', version: 1, durationFrames: 180, background: '#11182b', layers: [],
})

export function exampleComposition(): Composition {
  const doc = blankComposition()
  const card = newLayer('shape', doc.durationFrames)
  const title = newLayer('text', doc.durationFrames)
  const message = newLayer('text', doc.durationFrames)
  const enter = (layer: Layer, x: number, y: number): Key[] => [
    { ...layer.keys[0], x, y: y + 100, opacity: 0 },
    { ...layer.keys[0], frame: 20, x, y, easing: 'ease-out' },
  ]
  doc.layers = [
    { ...title, name: 'Título', text: 'Cada ideia\ntem movimento', fontSize: 104, height: 260, keys: enter(title, 110, 270) },
    { ...card, name: 'Cartão', startFrame: 24, width: 860, height: 460, radius: 64, keys: enter(card, 110, 690) },
    { ...message, name: 'Texto do cartão', startFrame: 34, width: 705, height: 250, text: 'Uma cena.\nVárias camadas.', fontSize: 74,
      keys: enter(message, 190, 805) },
  ]
  return doc
}
