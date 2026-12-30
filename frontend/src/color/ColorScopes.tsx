import { useEffect, useRef, useState } from 'react'
import { brightness, clippedShares, LEVELS, shareText, vectorPlace, vectorscope, waveform } from './sequenceColorScopes'

export type ScopePicture = { pixels: Uint8Array; before: Uint8Array; width: number; height: number }

const SIDE = 128
/** Where the pure colours fall at 75%, as in the test bars, so that the drawing has a north. */
const marks = ([['R', 191, 0, 0], ['Y', 191, 191, 0], ['G', 0, 191, 0], ['C', 0, 191, 191], ['B', 0, 0, 191], ['M', 191, 0, 191]] as const)
  .map(([name, r, g, b]) => ({ name, ...vectorPlace(r, g, b) }))
/** Skin of any tone falls near this line: only the light and the intensity change. */
const SKIN = 123 * Math.PI / 180

/** The waveform and the vectorscope of the picture on the screen, and how much of it has no detail left. `before`: what it is compared with, in words. */
export default function ColorScopes({ picture, before }: { picture: ScopePicture | null; before: string }) {
  const wave = useRef<HTMLCanvasElement>(null)
  const vector = useRef<HTMLCanvasElement>(null)
  const [channels, setChannels] = useState<'luma' | 'rgb'>('luma')
  useEffect(() => {
    const [waves, vectors] = [wave.current?.getContext('2d'), vector.current?.getContext('2d')]
    if (!picture || !waves || !vectors) return
    const { pixels, width, height } = picture
    const count = waveform(pixels, width, height)
    const parts = channels === 'luma' ? [[count.luma, [235, 235, 235]]] as const : [[count.red, [255, 95, 85]], [count.green, [95, 225, 125]], [count.blue, [105, 160, 255]]] as const
    // Side by side, as in the parade: over one another the three hide which channel is out of place.
    const image = waves.createImageData(width * parts.length, LEVELS)
    parts.forEach(([levels, color], part) => {
      for (let level = 0; level < LEVELS; level++) for (let x = 0; x < width; x++) {
        const light = brightness(levels[level * width + x], height / 4)
        const at = 4 * ((LEVELS - 1 - level) * width * parts.length + part * width + x)
        image.data.set([color[0] * light, color[1] * light, color[2] * light, 255], at)
      }
    })
    waves.canvas.width = image.width
    waves.canvas.height = LEVELS
    waves.putImageData(image, 0, 0)

    const places = vectorscope(pixels, SIDE)
    const cloud = vectors.createImageData(SIDE, SIDE)
    places.forEach((many, index) => {
      const light = brightness(many, width * height / 200)
      // Each place in its own colour would need a calculation of colour: white is enough to see where the picture is.
      cloud.data.set([235 * light, 235 * light, 235 * light, 255], 4 * index)
    })
    vectors.canvas.width = vectors.canvas.height = SIDE
    vectors.putImageData(cloud, 0, 0)
  }, [picture, channels])
  const now = picture && clippedShares(picture.pixels)
  const then = picture && clippedShares(picture.before)
  return <div className="color-scopes">
    <figure>
      <figcaption title="Waveform">Claro e escuro <span className="color-row">
        <button type="button" className="mini-button" aria-pressed={channels === 'luma'} onClick={() => setChannels('luma')}>Luz</button>
        <button type="button" className="mini-button" aria-pressed={channels === 'rgb'} onClick={() => setChannels('rgb')}>Três cores</button></span></figcaption>
      <div className="color-wave"><canvas ref={wave} role="img" aria-label="Medida do claro e do escuro: o claro fica em cima, e a esquerda e a direita são as da imagem" /></div>
    </figure>
    <figure>
      <figcaption title="Vectorscope">Cores</figcaption>
      <div className="color-vector"><canvas ref={vector} role="img" aria-label="Medida das cores: em volta está a cor, e longe do centro ela é mais forte" />
        <svg viewBox="-1.05 -1.05 2.1 2.1" aria-hidden="true">
          <circle r="1" /><path d={`M0 0L${Math.cos(SKIN)} ${-Math.sin(SKIN)}`} strokeDasharray=".05 .04" />
          {marks.map(({ name, x, y }) => <text key={name} x={x} y={-y} dy=".05">{name}</text>)}
        </svg></div>
    </figure>
    <p className="color-clipped" aria-live="off">
      <span data-warn={(now && then && now.lights > then.lights + .002) || undefined}>Claro sem detalhe: {now ? shareText(now.lights) : '…'}<small> ({before}: {then ? shareText(then.lights) : '…'})</small></span>
      <span data-warn={(now && then && now.shadows > then.shadows + .002) || undefined}>Escuro sem detalhe: {now ? shareText(now.shadows) : '…'}<small> ({before}: {then ? shareText(then.shadows) : '…'})</small></span>
    </p>
  </div>
}
