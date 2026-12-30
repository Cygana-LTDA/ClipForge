import { oldColors, written } from './sequenceColor'
import type { VideoFinish } from '../sequence/base/sequenceAssembly'

const oldNames: Record<string, string> = { brightness: 'brilho', contrast: 'contraste', saturation: 'saturação' }
const oldText = (settings: VideoFinish) => oldColors.filter(name => settings.keys?.[name]).map(name => {
  const points = settings.keys![name]
  return `${oldNames[name]} ${points.length > 1 ? `de ${written(points[0].value)} a ${written(points[points.length - 1].value)}` : written(points[0].value)}`
}).join(', ')

/** The brightness, contrast and saturation from before the layers (docs/index.html#cor-tela). They do not go along with the new colour: it is one or the other. */
export default function ColorOld({ settings, left, onLeave }: { settings: VideoFinish; left: boolean; onLeave: () => void }) {
  if (left) return <p className="color-note">Antes: {oldText(settings)}. Saem quando você fizer o primeiro ajuste novo.</p>
  return <section className="color-card">
    <h4>Este trecho usa os controles antigos</h4>
    <p>Ele tem {oldText(settings)}. O ajuste novo trabalha com a luz de outro jeito e começa do zero: não existe um número que dê a mesma imagem.</p>
    <p>Nada muda no vídeo até você fazer o primeiro ajuste novo. Se preferir, deixe como está.</p>
    <div className="color-row"><button type="button" className="primary" onClick={onLeave}>Passar para o ajuste novo</button></div>
  </section>
}
