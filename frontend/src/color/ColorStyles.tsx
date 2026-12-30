import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { ColourCards } from './colorCards'
import type { ColorDesk } from './useColorDesk'
import { putStyle, retireStyle } from './sequenceColorApi'
import type { ColorStyle } from './sequenceColorApi'
import { useAct } from './useAct'
import { wordsOf } from './sequenceColorHand'
import { brought, readyStyles, withoutStyle, withStyle } from './sequenceColorStyles'
import { applyStyle, effectNames, isConversion, isOnEffect, layerTitle, layerTypeNames, styleOf } from './sequenceColor'
import type { Grade } from './sequenceColor'
import { placedLayers } from './sequenceColorMask'

/** The left of the area Cor (docs/index.html#cor-tela): every style on a frame of the video itself. One click puts it on, and «Sem estilo» takes it off. */
export default function ColorStyles({ desk, cards }: { desk: ColorDesk; cards: ColourCards | null }) {
  const { grade, style, library, offered: known, span, whole, under, wholeSaved, hand, playing, shown, blocked, hasOld, blind } = desk
  const list = useRef<HTMLDivElement>(null)
  const [note, setNote] = useState('')
  const [failed, setFailed] = useState<ReadonlySet<string>>(new Set())
  const onFailed = useCallback((id: string, on: boolean) => setFailed(now => { if (now.has(id) === on) return now; const next = new Set(now); if (on) next.add(id); else next.delete(id); return next }), [])
  const quiet = shown && !playing && (!hand.held || Boolean(hand.refusal)) && !blind
  // Only after the hand rests: a drag changes the colour of every card at each move.
  useEffect(() => {
    if (!cards) return
    if (!quiet) { cards.pause(true); return }
    const wait = setTimeout(() => cards.pause(false), 250)
    return () => clearTimeout(wait)
  }, [cards, quiet])
  const colours = useCallback((colour: Grade) => {
    const text = wordsOf(colour)
    return whole ? { segment: under && JSON.stringify(under), sequence: text } : { segment: text, sequence: wholeSaved && JSON.stringify(wholeSaved) }
  }, [whole, under, wholeSaved])
  // The cards are of the colour that is saved: with the hand on a control they wait, and nothing here is made again.
  const [base, setBase] = useState({ grade, style })
  if (!hand.held && (base.grade !== grade || base.style !== style)) setBase({ grade, style })
  const ready = useMemo(() => readyStyles(known).map(type => ({ type, look: withStyle(base.grade, base.style, { type }, span.offset, known) })), [known, base, span.offset])
  const kept = useMemo(() => (library.styles ?? []).map(item => ({ item, look: refusalOf(item, whole, known) ?? withStyle(base.grade, base.style, { kept: item.grade }, span.offset, known) })), [library.styles, whole, known, base, span.offset])
  const plain = useMemo(() => withoutStyle(base.grade, base.style), [base])
  function apply(next: Grade | string, name: string, placed = false) {
    if (typeof next === 'string') { setNote(next); return }
    setNote(placed ? `«${name}» vale numa parte da imagem: confira se ela caiu no lugar certo.` : '')
    desk.choose('')
    desk.put(next)
  }
  const off = Boolean(blocked) || hasOld || blind
  return <div className="color-styles" ref={list}>
    <header><h3>Estilos de cor</h3><p>O mesmo quadro do seu vídeo em cada estilo.</p></header>
    {note && <p className="color-note" role="status">{note}</p>}
    {failed.size > 0 && <div className="color-refusal" role="alert"><p>{failed.size === 1 ? 'Um estilo ficou' : `${failed.size} estilos ficaram`} sem o quadro do vídeo. Eles funcionam mesmo assim.</p>
      <button type="button" className="mini-button" onClick={() => { cards?.retry(); desk.askAgain() }}>Tentar de novo</button></div>}
    <ul className="color-cards">
      <li><StyleCard id="none" cards={cards} onFailed={onFailed} colours={colours(plain)} name="Sem estilo" about="A cor sem nenhum estilo por cima." on={!style} disabled={off} onChoose={() => { if (style) apply(withoutStyle(grade, style), '') }} /></li>
      {ready.map(({ type, look }) => <li key={type}><StyleCard id={type} cards={cards} onFailed={onFailed} colours={typeof look === 'string' ? null : colours(look)} name={layerTypeNames[type].name} technical={layerTypeNames[type].english} about={layerTypeNames[type].about}
        on={style?.type === type} disabled={off} refusal={typeof look === 'string' ? look : ''} onChoose={() => { if (style?.type !== type) apply(withStyle(grade, style, { type }, span.offset, known), layerTypeNames[type].name) }} /></li>)}
    </ul>
    <section aria-label="Estilos guardados" className="color-kept">
      <h4>Guardados por você</h4>
      {library.error && <div className="color-refusal" role="alert"><p>{library.error}</p><button type="button" className="mini-button" onClick={() => void library.reload()}>Tentar de novo</button></div>}
      {library.styles && !library.styles.length && <p className="color-note">Nenhum ainda. Guarde aqui um ajuste de que você gostou, para usar em outros vídeos.</p>}
      {kept.length > 0 && <ul className="color-cards">{kept.map(({ item, look }) => <li key={item.id}>
        <StyleCard id={item.id} cards={cards} onFailed={onFailed} colours={typeof look === 'string' ? null : colours(look)} name={item.name} about={contentsOf(item)} on={style?.kept === item.id} disabled={off} refusal={typeof look === 'string' ? look : ''}
          onChoose={() => { if (style?.kept !== item.id) apply(withStyle(grade, style, { kept: item.grade }, span.offset, known), item.name, placedLayers(item.grade).length > 0) }} />
        <Manage desk={desk} item={item} usable={!off && typeof look !== 'string'} onApply={next => apply(next, item.name, placedLayers(item.grade).length > 0)} /></li>)}</ul>}
      <Keep desk={desk} />
    </section>
  </div>
}

const contentsOf = ({ grade }: ColorStyle) => [...grade.layers.map(layerTitle), ...(['halation', 'grain'] as const).filter(name => isOnEffect(grade, name)).map(name => effectNames[name].title)].join(', ')

/** Why a saved style cannot be used here, or null. */
function refusalOf(style: ColorStyle, whole: boolean, known: ColorDesk['known']) {
  if (style.missingTables.length) {
    const names = style.grade.layers.filter(layer => style.missingTables.includes(layer.options?.table ?? '')).map(layer => `«${layerTitle(layer)}»`)
    return `Falta neste computador o arquivo de cor ${[...new Set(names)].join(', ')}. Importe de novo em «Arquivos de cor».`
  }
  if (!whole) return null
  return style.grade.layers.some(layer => isConversion(layer, known)) ? 'Este estilo converte a gravação, e isso se faz em cada trecho.' :
    style.grade.layers.some(({ mask }) => mask) ? 'Este estilo vale numa parte da imagem, que muda de um trecho para outro. Use em cada trecho.' : null
}

function StyleCard({ id, cards, onFailed, colours, name, technical, about, on, disabled, refusal = '', onChoose }: {
  id: string; cards: ColourCards | null; onFailed: (id: string, on: boolean) => void; colours: { segment: string | null; sequence: string | null } | null; name: string; technical?: string; about: string; on: boolean; disabled: boolean; refusal?: string; onChoose: () => void
}) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const [state, setState] = useState<'waiting' | 'ready' | 'failed'>('waiting')
  const [segment, sequence] = [colours?.segment ?? null, colours?.sequence ?? null]
  const drawable = colours !== null
  useEffect(() => { if (cards && drawable) cards.put(id, canvas.current!, { segment, sequence }, setState) }, [cards, id, segment, sequence, drawable])
  const bad = drawable && state === 'failed'
  useEffect(() => { onFailed(id, bad); return () => onFailed(id, false) }, [onFailed, id, bad])
  useEffect(() => {
    if (!cards) return
    const watch = new IntersectionObserver(entries => cards.see(id, entries.at(-1)!.isIntersecting))
    watch.observe(canvas.current!)
    return () => { watch.disconnect(); cards.take(id) }
  }, [cards, id])
  return <button type="button" className="tool-card color-style" data-style={id} data-state={drawable ? state : 'failed'} aria-pressed={on} disabled={disabled || Boolean(refusal)} onClick={onChoose}>
    <canvas ref={canvas} width={320} height={180} aria-hidden="true" />
    <span className="tool-card-name">{name}</span>
    <small>{refusal || about}{technical && <i className="color-technical"> {technical}</i>}</small>
  </button>
}

/** Everything else that a saved style does, out of the way of the click that puts it on. */
function Manage({ desk, item, usable, onApply }: { desk: ColorDesk; item: ColorStyle; usable: boolean; onApply: (next: Grade | string) => void }) {
  const { grade, library, known, span, capabilities } = desk
  const { busy, act, say } = useAct(library.reload)
  const [name, setName] = useState<string | null>(null)
  return <details className="color-manage"><summary aria-label={`Mais sobre «${item.name}»`}>Mais</summary>
    <div className="color-row">
      <button type="button" className="mini-button" disabled={!usable} title="O que já está na cor fica" onClick={() => onApply(applyStyle(grade, brought(item.grade), 'add', span.offset, known))}>Somar ao que já está</button>
      <button type="button" className="mini-button" disabled={!usable} title="Tira tudo o que está na cor. A conversão da gravação fica" onClick={() => onApply(applyStyle(grade, brought(item.grade), 'replace', span.offset, known))}>Pôr no lugar de tudo</button>
      <button type="button" className="mini-button" disabled={busy} onClick={() => setName(item.name)}>Trocar o nome</button>
      <button type="button" className="mini-button" disabled={busy} onClick={() => {
        if (window.confirm(`Retirar o estilo «${item.name}» da lista? Os vídeos que já o usaram ficam como estão.`)) void act(async () => { await retireStyle(item.id); return '' })
      }}>Retirar da lista</button>
    </div>
    {name !== null && <form className="color-save" onSubmit={event => { event.preventDefault(); void act(async () => { await putStyle(item.id, { name: name.trim() }); setName(null); return 'Nome trocado.' }) }}>
      <label>Novo nome<input autoFocus value={name} maxLength={capabilities.gradeUse?.style.maxName ?? 80} required onChange={event => setName(event.target.value)} /></label>
      <button type="submit" className="secondary" disabled={busy || !name.trim()}>Trocar</button>
      <button type="button" className="mini-button" onClick={() => setName(null)}>Cancelar</button></form>}
    {say}
  </details>
}

function Keep({ desk }: { desk: ColorDesk }) {
  const { grade, library, known, span, conversions, capabilities } = desk
  const [name, setName] = useState('')
  const [converting, setConverting] = useState(false)
  const { busy, act, say } = useAct(library.reload)
  const save = () => act(async () => {
    const style = styleOf(grade, span.offset, converting && conversions.length > 0, known)
    if (typeof style === 'string') throw new Error(style)
    await putStyle(crypto.randomUUID(), { name: name.trim(), grade: style })
    setName('')
    return `«${name.trim()}» guardado.`
  })
  return <form className="color-save" onSubmit={event => { event.preventDefault(); void save() }}>
    <label>Guardar a cor de agora com o nome<input value={name} maxLength={capabilities.gradeUse?.style.maxName ?? 80} required onChange={event => setName(event.target.value)} /></label>
    <button type="submit" className="secondary" disabled={busy || !name.trim()}>Guardar</button>
    {conversions.length > 0 && <label className="assembly-check"><input type="checkbox" checked={converting} onChange={event => setConverting(event.target.checked)} />
      <span>Guardar também a conversão da gravação<small> (só serve para gravações do mesmo tipo)</small></span></label>}
    {say}
  </form>
}
