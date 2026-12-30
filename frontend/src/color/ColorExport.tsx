import { useEffect, useState } from 'react'
import { makeCube, readNotices, reasonOf } from './sequenceColorApi'
import type { ColorNotice } from './sequenceColorApi'
import { isOn, layerTitle } from './sequenceColor'
import type { Grade } from './sequenceColor'
import { placedLayers } from './sequenceColorMask'

/** The colour on the screen as a `.cube` for other programs, with what such a file cannot take (docs/index.html#cor-tela). */
export default function ColorExport({ path, grade, clock, frame, sizes, name, disabled }: {
  path: string; grade: Grade | null; clock: number; frame: number; sizes: number[]
  /** For the name of the file. */
  name: string; disabled: boolean
}) {
  const [size, setSize] = useState(sizes.includes(33) ? 33 : sizes[0])
  const [answer, setAnswer] = useState<{ of: string; notices: ColorNotice[]; error: string } | null>(null)
  const [confirmed, setConfirmed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState({ text: '', bad: false })
  const on = grade?.layers.filter(isOn) ?? []
  const imported = on.some(layer => layer.type === 'lut')
  const moving = on.some(layer => layer.keys)
  // A table only knows colours: a place of the picture does not fit in it.
  const placed = placedLayers(grade).filter(isOn)
  const text = on.length && !placed.length ? JSON.stringify(grade) : ''
  const asked = `${size} ${text}`
  useEffect(() => {
    if (!text) return
    const controller = new AbortController()
    // The loss of an imported table is measured, which takes a while: only after the hand stops.
    const wait = setTimeout(() => {
      readNotices(path, JSON.parse(text) as Grade, controller.signal, size).then(found => setAnswer({ of: asked, notices: found.export, error: '' }),
        (reason: unknown) => { if (!controller.signal.aborted) setAnswer({ of: asked, notices: [], error: reasonOf(reason, JSON.parse(text) as Grade) }) })
    }, 300)
    return () => { clearTimeout(wait); controller.abort() }
  }, [path, text, size, asked])
  const ready = answer?.of === asked
  const title = (id: string | null) => grade?.layers.filter(layer => layer.id === id).map(layer => `${layerTitle(layer)}: `)[0] ?? ''
  async function save() {
    setBusy(true)
    setNote({ text: '', bad: false })
    try {
      const url = URL.createObjectURL(await makeCube(path, grade!, clock, size, confirmed))
      const link = Object.assign(document.createElement('a'), { href: url, download: `${name}.cube` })
      link.click()
      // The browser reads the address after the click.
      setTimeout(() => URL.revokeObjectURL(url), 10_000)
      setNote({ text: `${name}.cube foi para a pasta de downloads do navegador.`, bad: false })
    } catch (reason) { setNote({ text: reasonOf(reason, grade), bad: true }) }
    setBusy(false)
  }
  return <section className="color-shelf" aria-label="Exportar a cor">
        <p className="color-note">Leva esta cor para outro programa de edição, do jeito que está na tela, num arquivo .cube.</p>
    {placed.length ? <p>Um arquivo .cube não guarda lugar na imagem. {placed.map(layer => `«${layerTitle(layer)}»`).join(' e ')} {placed.length === 1 ? 'vale' : 'valem'} só numa parte: desligue {placed.length === 1 ? 'esse ajuste' : 'esses ajustes'} em «Tudo o que está aplicado» para levar o resto.</p> : !text ? <p>Não há cor para levar: nenhum ajuste está ligado.</p> : <>
      <label>Tamanho da tabela<select value={size} onChange={event => setSize(Number(event.target.value))}>
        {sizes.map(points => <option key={points} value={points}>{points} pontos{{ 17: ' (leve, menos precisa)', 33: ' (a maioria dos programas lê)', 65: ' (mais precisa)', 129: ' (para conversões; poucos programas leem)' }[points]}</option>)}
      </select></label>
      {moving && <p>A cor se move. O arquivo leva a do quadro {frame}, que está na tela.</p>}
      {!ready ? <p className="color-note" role="status">Conferindo o que fica de fora…</p> : answer.error ? <p className="color-bad" role="alert">{answer.error}</p> : answer.notices.length > 0 ? <>
        <p>O que saber antes:</p><ul className="color-notices">{answer.notices.map((notice, index) => <li key={index}>{title(notice.layerId)}{notice.code === 'animation' ? 'A mudança com o tempo não vai: o arquivo guarda um momento só.' : notice.message}</li>)}</ul></>
        : <p className="color-note">Nada fica de fora: a tabela leva a cor inteira.</p>}
      {imported && <label className="assembly-check"><input type="checkbox" checked={confirmed} onChange={event => setConfirmed(event.target.checked)} />
        <span>Conferi: a licença do arquivo de cor importado deixa repassar o resultado</span></label>}
      <button type="button" className="secondary" disabled={disabled || busy || !ready || (imported && !confirmed)} onClick={() => void save()}>{busy ? 'Exportando…' : 'Exportar .cube'}</button>
    </>}
    {note.text && <p className={note.bad ? 'color-bad' : 'color-note'} role={note.bad ? 'alert' : 'status'}>{note.text}</p>}
  </section>
}
