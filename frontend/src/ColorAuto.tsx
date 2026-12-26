import { useEffect, useState } from 'react'
import { ColorControl } from './ColorControl'
import ColorWork from './ColorWork'
import type { MarkSource } from './ColorMarker'
import ColorReference from './ColorReference'
import { acceptable, confidenceText, differenceText, MOST_PAIRS, pairName, statusNames, tenths, wasChanged } from './sequenceColorAuto'
import type { Conversion, Found, Marks, Pair, Task } from './sequenceColorAuto'
import { ADJUST, changeLayer, controlName, curveChoices, layerTitle, written } from './sequenceColor'
import type { ColorCapabilities, ColorLayer, Grade } from './sequenceColor'
import { usesPerson } from './sequenceColorMask'
import { FACE, PERSON, hasOther } from './useColorAuto'
import type { ColorAutoState, MarkPane, Place } from './useColorAuto'
import { timeOf } from './useSegmentWork'
import type { SegmentWork } from './useSegmentWork'

type Props = {
  auto: ColorAutoState; known: ColorCapabilities; segmentId: string
  /** Every segment as the person knows it. `refusal`: why it cannot be measured. */
  segments: { id: string; title: string; refusal: string | null }[]
  /** The picture of a segment of this sequence. */
  sourceOf: (id: string) => MarkSource
  /** The colour of the whole sequence, as it is written in the document. */
  over: string | null
  onAccept: (found: Found[]) => void
  /** Converts the recording in these segments and measures again. */
  onConvert: (conversion: ColorLayer, ids: string[]) => void
  /** The windows that the layers of this segment already have, for the skin. */
  windows: { area: string; title: string }[]
  /** How long the segment is, in frames, for the time of the readings. */
  length: number; work: SegmentWork
  /** The person of the segment on the screen was not cut out yet. */
  uncut: boolean; onCut: () => void
  /** Where the camera is chosen, for a recording that may be Log. */
  onCamera: () => void
}

const tasks: Record<Task, { button: string; title: string; about: string; measure: string }> = {
  auto: { button: 'Corrigir (Auto Color)', title: 'Corrigir branco e luz (Auto Color)', about: 'Mede cada trecho e propõe números para o branco, a luz e o contraste. Uma imagem boa não recebe nada.', measure: 'Medir e propor' },
  match: { button: 'Igualar (Color Match)', title: 'Igualar a cor de outro trecho (Color Match)', about: 'Aproxima a cor dos trechos marcados da cor do trecho que você disser que está certo, deste projeto ou de outro.', measure: 'Comparar e propor' },
  skin: { button: 'Acertar a pele', title: 'Acertar a pele', about: 'Você marca a pele, e o programa propõe o branco que a deixa natural. Não há uma cor de pele certa: se ela já está boa, nada é proposto.', measure: 'Medir e propor' },
}

/** The automatic colour (docs/index.html#cor-tela): it measures and proposes, and the person accepts, changes or throws away. */
export default function ColorAuto(props: Props) {
  const { auto } = props
  const { task, run, found, error } = auto
  if (!task) return <section className="color-auto" aria-label="Automático">
    <header><h3>Automático</h3><small>Propõe números. Nada muda até você aceitar</small></header>
    <div className="color-row">{(Object.keys(tasks) as Task[]).map(key =>
      <button key={key} type="button" className="mini-button" title={tasks[key].about} onClick={() => auto.open(key)}>{tasks[key].button}</button>)}</div>
  </section>
  return <section className="color-auto is-open" aria-label={tasks[task].title}>
    <header><h3>{tasks[task].title}</h3><button type="button" className="mini-button" onClick={auto.close}>Voltar às camadas</button></header>
    {!found.length && <p className="color-note">{tasks[task].about}</p>}
    {error && <p className="color-bad" role="alert">{error}</p>}
    {run ? <Running {...props} /> : found.length ? <Results {...props} /> : task === 'skin' ? <SkinForm {...props} /> : <Form {...props} />}
  </section>
}

function Running({ auto, segments }: Props) {
  const { done, total, id, since } = auto.run!
  const [now, setNow] = useState(since)
  useEffect(() => {
    const clock = setInterval(() => setNow(Date.now()), 500)
    return () => clearInterval(clock)
  }, [])
  return <div className="color-running">
    <p role="status">Lendo {total > 1 ? `o trecho ${done + 1} de ${total}: ` : ''}{segments.find(item => item.id === id)?.title}</p>
    <progress aria-label="Leitura da gravação" max={total} {...(total > 1 && { value: done })} />
    <div className="color-row"><button type="button" className="secondary" onClick={auto.cancel}>Cancelar</button>
      <p className="color-note">{Math.max(0, Math.round((now - since) / 1000))} s. Cada trecho leva de 1 a 30 segundos, conforme a gravação.</p></div>
  </div>
}

/** The marks of the white and of the skin in one segment. `kept`: the name under which they are kept, when it is not the id. */
function MarkButtons({ auto, title, id, kept = id, source, names = ['neutral', 'skin'] }: { auto: ColorAutoState; title: string; id: string; kept?: string; source?: MarkSource; names?: (keyof Marks)[] }) {
  const words = {
    neutral: { button: 'Branco ou cinza', title: 'Marque algo que devia ser branco ou cinza', about: 'Um papel, uma parede branca ou um cartão cinza, sem brilho estourado.' },
    skin: { button: 'Pele', title: 'Marque a pele', about: 'Testa ou bochecha, sem sombra dura nem brilho.' },
  }
  const marks = auto.marks[kept] ?? {}
  const put = (next: Marks) => auto.setMarks({ ...auto.marks, [kept]: next })
  return <div className="color-row">{names.map(name => <span key={name} className="color-mark-button">
    <button type="button" className="mini-button" aria-label={`${marks[name] ? 'Mudar a marca' : 'Marcar'}: ${words[name].button}, ${title}`} aria-pressed={Boolean(marks[name])}
      onClick={() => auto.setMarking({ title: words[name].title, about: words[name].about, panes: [{ segmentId: id, title, region: marks[name], source }],
        onDone: ([region]) => { put({ ...marks, [name]: region }); auto.setMarking(null) } })}>{marks[name] ? '✓ ' : ''}{words[name].button}</button>
    {marks[name] && <button type="button" className="mini-button" aria-label={`Tirar a marca: ${words[name].button}, ${title}`} title="Tirar a marca" onClick={() => put({ ...marks, [name]: undefined })}>×</button>}
  </span>)}</div>
}

function Form({ auto, known, segments, segmentId, sourceOf, over }: Props) {
  const { task, targets, reference, away, pairs } = auto
  const [place, setPlace] = useState<Place>(away || !hasOther(segments, segmentId) ? 'away' : 'here')
  const match = task === 'match'
  const able = segments.filter(({ refusal }) => !refusal)
  const changes = ({ id }: { id: string }) => !match || Boolean(away) || id !== reference
  const offered = segments.filter(changes)
  const every = able.filter(changes).map(({ id }) => id)
  const all = every.length > 0 && every.every(id => targets.includes(id))
  const waits = match && !reference ? 'Escolha o trecho que está com a cor certa.' : targets.length ? '' : 'Marque pelo menos um trecho.'
  const skins = targets.some(id => pairs[id]?.some(({ subject }) => subject !== 'same-thing'))
  return <>
    {match && <ColorReference auto={auto} place={place} onPlace={setPlace} segments={segments} segmentId={segmentId} known={known} over={over} sourceOf={sourceOf} />}
    {match && reference && !skins && <div className="color-card">
      <p><strong>Há gente na imagem? Marque a pele.</strong> Sem isso, a imagem inteira pode ficar mais parecida e o rosto, pior. É opcional.</p>
    </div>}
    <fieldset className="color-targets"><legend>{match ? 'Quais trechos mudam' : 'Quais trechos medir'}</legend>
      {every.length > 1 && <label className="assembly-check"><input type="checkbox" checked={all} onChange={() => auto.setTargets(all ? [] : every)} /><span>Todos</span></label>}
      <ul>{offered.map(({ id, title, refusal }) => <li key={id}>
        <label className="assembly-check"><input type="checkbox" checked={targets.includes(id)} disabled={Boolean(refusal)}
          onChange={event => auto.setTargets(event.target.checked ? [...targets, id] : targets.filter(other => other !== id))} />
          <span>{title}{id === segmentId && <small> (este)</small>}{refusal && <small> ({refusal})</small>}</span></label>
        {targets.includes(id) && (!match ? <MarkButtons auto={auto} id={id} title={title} /> : reference && <Pairs auto={auto} id={id} segments={segments} />)}
      </li>)}</ul>
    </fieldset>
    {!match && <p className="color-note">As marcas são opcionais. Marque algo branco ou cinza quando a luz for colorida, e a pele quando houver gente.</p>}
    {match && reference && <p className="color-note">Marque de duas a seis coisas paradas que aparecem nos dois trechos, em luz parecida. Sem marcas, a comparação usa a imagem inteira, e só serve para enquadramentos parecidos.</p>}
    <div className="color-row"><button type="button" className="primary" disabled={Boolean(waits)} onClick={() => void auto.measure()}>{tasks[task!].measure}</button>
      {waits && <p className="color-note">{waits}</p>}</div>
  </>
}

/** The pairs of one segment: what was marked in it and in the one of reference. */
function Pairs({ auto, id, segments }: { auto: ColorAutoState; id: string; segments: Props['segments'] }) {
  const { reference, away, pairs } = auto
  const list = pairs[id] ?? []
  const title = (segment: string) => segments.find(item => item.id === segment)!.title
  const put = (next: Pair[]) => auto.setPairs({ ...pairs, [id]: next })
  function mark(index: number, skin = false) {
    const now = list[index]
    // What was marked for another segment is probably what the person will mark here too.
    const like = now ?? Object.values(pairs).map(other => other[index]).find(other => other && (other.subject !== 'same-thing') === skin && !list.some(({ name }) => name === other.name))
    const taken = list.filter((_, position) => position !== index).map(({ name }) => name)
    const subject = like?.subject ?? (skin ? 'same-person' : 'same-thing')
    const panes: MarkPane[] = [{ segmentId: reference, title: `Cor certa: ${away ? `${away.title}, de ${away.project}` : title(reference)}`, region: like?.reference, source: away?.source }, { segmentId: id, title: `Vai mudar: ${title(id)}`, region: now?.shot }]
    auto.setMarking({
      title: skin ? 'Marque a pele nos dois trechos' : 'Marque a mesma coisa nos dois trechos', about: skin ? 'Testa ou bochecha, sem sombra dura nem brilho.' : 'Algo parado, em luz parecida.', panes,
      pair: { subject, name: like && like.name !== pairName(subject, taken) ? like.name : '', taken },
      onDone: ([from, shot], chosen) => { put([...list.slice(0, index), { ...chosen, reference: from, shot }, ...list.slice(index + 1)]); auto.setMarking(null) },
    })
  }
  return <div className="color-pairs">
    {list.length > 0 && <ul>{list.map((pair, index) => <li key={pair.name}>
      <button type="button" className="mini-button" aria-pressed="true" aria-label={`Mudar a marca ${pair.name}, ${title(id)}`} onClick={() => mark(index, pair.subject !== 'same-thing')}>✓ {pair.name}</button>
      <button type="button" className="mini-button" aria-label={`Tirar a marca ${pair.name}, ${title(id)}`} title="Tirar a marca" onClick={() => put(list.filter((_, position) => position !== index))}>×</button></li>)}</ul>}
    <div className="color-row">
      <button type="button" className="mini-button" disabled={list.length >= MOST_PAIRS} aria-label={`Marcar a pele, ${title(id)}`} onClick={() => mark(list.length, true)}>Marcar a pele</button>
      <button type="button" className="mini-button" disabled={list.length >= MOST_PAIRS} aria-label={`Marcar outra coisa, ${title(id)}`} onClick={() => mark(list.length)}>Marcar outra coisa</button>
    </div>
  </div>
}

function SkinForm({ auto, known, segments, segmentId, sourceOf, over, windows, length, work }: Props) {
  const { reference, referenceMarks, away, marks } = auto
  const [place, setPlace] = useState<Place>(away ? 'away' : reference ? 'here' : 'none')
  const title = (id: string) => segments.find(item => item.id === id)!.title
  // Who said that there is another shot is not measured without it in silence.
  const waits = !marks[segmentId]?.skin ? 'Marque a pele para começar.' : place === 'none' ? '' : !reference ? 'Escolha o trecho com a pele certa, ou «Não usar outro trecho».'
    : marks[referenceMarks]?.skin ? '' : 'Falta marcar a pele no outro trecho.'
  return <>
    <div><strong>1. A pele neste trecho</strong><MarkButtons auto={auto} id={segmentId} title={title(segmentId)} names={['skin']} /></div>
    <div><strong>2. Algo branco ou cinza</strong> <small>(se houver, o branco fica mais seguro)</small><MarkButtons auto={auto} id={segmentId} title={title(segmentId)} names={['neutral']} /></div>
    <ColorReference auto={auto} place={place} onPlace={setPlace} skin segments={segments} segmentId={segmentId} known={known} over={over} sourceOf={sourceOf} />
    {reference && <div><MarkButtons auto={auto} id={reference} kept={referenceMarks} title={away ? `${away.title}, de ${away.project}` : title(reference)} source={away?.source} names={['skin']} />
      <p className="color-note">Só vale para a mesma pessoa. Com outra, a pele de alguém mudaria de tom.</p></div>}
    <fieldset className="color-targets"><legend><strong>4. Onde a pele pode mudar</strong></legend>
      <label className="assembly-check"><input type="radio" name="skin-area" checked={auto.area === PERSON} onChange={() => auto.setArea(PERSON)} />
        <span>Na pessoa inteira<small> rosto, braços e mãos, sem o fundo. Recortar a pessoa vem depois da proposta e leva {timeOf('person-mask', length)}</small></span></label>
      <label className="assembly-check"><input type="radio" name="skin-area" checked={auto.area === FACE} onChange={() => auto.setArea(FACE)} />
        <span>Só no rosto<small> a janela segue o rosto. Acontece antes da medida e leva {timeOf('mask-follow', length)}, mais a espera na fila</small></span></label>
      {windows.map(({ area, title: words }) => <label key={area} className="assembly-check"><input type="radio" name="skin-area" checked={auto.area === area} onChange={() => auto.setArea(area)} />
        <span>Na janela de {words}<small> já desenhada neste trecho</small></span></label>)}
    </fieldset>
    <ColorWork mode="mask-follow" work={work} />
    <div className="color-row"><button type="button" className="primary" disabled={Boolean(waits) || Boolean(work.work)} onClick={() => void auto.measure()}>{tasks.skin.measure}</button>
      {waits && <p className="color-note">{waits}</p>}</div>
  </>
}

function Results(props: Props) {
  const { auto, segments, onAccept } = props
  const { found, looking, ready, refused } = auto
  const title = (id: string) => segments.find(item => item.id === id)?.title
  const many = found.length > 1
  const proposed = found.some(({ grade }) => grade)
  return <>
    {many && <ul className="color-found" aria-label="Trechos medidos">{found.map(item => {
      const { segmentId: id, status, confidence } = item.answer
      return <li key={id} data-chosen={item === looking || undefined}>
        <input type="checkbox" aria-label={`Aceitar a proposta de ${title(id)}`} disabled={!item.grade || auto.stale(item)} checked={ready.includes(item)}
          onChange={event => auto.setRefused(event.target.checked ? refused.filter(other => other !== id) : [...refused, id])} />
        <button type="button" aria-pressed={item === looking} onClick={() => auto.look(id)}>{title(id)}<small>{statusNames[status]}{item.grade && ` · ${confidenceText(confidence).toLowerCase()}`}</small></button></li>
    })}</ul>}
    {looking && <Answer {...props} item={looking} key={looking.answer.segmentId} alone={!many} />}
    <div className="color-row color-decide">
      {proposed && <button type="button" className="primary" disabled={!ready.length} onClick={() => onAccept(ready)}>{many ? `Aceitar em ${ready.length} ${ready.length === 1 ? 'trecho' : 'trechos'}` : 'Aceitar'}</button>}
      <button type="button" className="secondary" onClick={auto.close}>{proposed ? 'Descartar' : 'Fechar'}</button>
      <button type="button" className="mini-button" onClick={auto.back}>Mudar as marcas</button>
      {found.some(item => item.answer.status === 'failed' || auto.stale(item)) && <button type="button" className="mini-button" onClick={() => void auto.measure()}>Medir de novo</button>}
    </div>
    {proposed && <p className="color-note">Aceitar cria uma camada comum: dá para mudar, desligar, apagar ou desfazer. O vídeo só muda quando você gravar.</p>}
  </>
}

function Answer({ auto, known, segments, item, alone, onConvert, onCamera, uncut, onCut, work, length }: Props & { item: Found; alone: boolean }) {
  const { answer, grade } = item
  const { segmentId: id, status, problem, notes, conversion, regions, difference } = answer
  const { values } = known.types[ADJUST]
  const layers = acceptable(item)
  const changed = wasChanged(item)
  const title = segments.find(segment => segment.id === id)?.title
  return <div className="color-answer">
    <p role="status"><strong>{alone ? statusNames[status] : `${title}: ${statusNames[status].toLowerCase()}`}</strong>{grade && ` · ${confidenceText(answer.confidence).toLowerCase()}`}</p>
    {auto.stale(item) && <p className="color-bad" role="alert">A cor mudou depois da medida, e estes números já não valem. Meça de novo.</p>}
    {problem && <p className="color-bad" role="alert">{problem}</p>}
    {grade && <p className="color-note">Na imagem, à esquerda da linha está como hoje e à direita, com a proposta.</p>}
    {status === 'needs-conversion' && conversion ? <Convert auto={auto} conversion={conversion} onConvert={onConvert} onCamera={onCamera} /> :
      conversion?.hint && <div className="color-card is-warning"><p><strong>A gravação pode ser Log.</strong> Se for, escolha a câmera e converta antes: sem isso, estes números não servem.</p>
        <div className="color-row"><button type="button" className="secondary" onClick={onCamera}>Escolher a câmera</button></div></div>}
    {status === 'not-comparable' && <div className="color-card is-warning"><p>Os dois trechos mostram a cena de jeitos diferentes. Marque a mesma coisa nos dois para o programa ter o que comparar.</p>
      <div className="color-row"><button type="button" className="secondary" onClick={auto.back}>Marcar nos dois trechos</button></div></div>}
    {grade && layers.some(({ mask }) => usesPerson(mask)) && (uncut || work.work?.mode === 'person-mask') && <div className="color-card">
      <p><strong>Para ver a pele mudar, falta recortar a pessoa.</strong> Leva {timeOf('person-mask', length)}, mais a espera na fila, e é uma vez só. Dá para aceitar antes: a camada fica pronta e o recorte pode vir depois.</p>
      <ColorWork mode="person-mask" work={work} />
      {work.work?.mode !== 'person-mask' && <div className="color-row"><button type="button" className="secondary" disabled={Boolean(work.work)} onClick={onCut}>Recortar a pessoa</button></div>}</div>}
    {layers.map(layer => {
      const { controls } = answer.layers.find(entry => entry.layer.id === layer.id)!
      const change = (next: ColorLayer) => auto.change(id, changeLayer(grade as Grade, layer.id, () => next))
      return <ul key={layer.id} className="color-reasons" aria-label={`Números de ${layerTitle(layer)}`}>{controls.map(({ name, value, reason, confidence }) => <li key={name}>
        {values[name] ? <ColorControl layer={layer} clock={0} change={change} canMove={false} name={name} spec={values[name]} /> : <strong>{curveChoices[name]?.name ?? controlName(name)}: {written(value)}{name.startsWith('hue') && '°'}</strong>}
        <p className="color-note">{reason} {confidenceText(confidence)}.{values[name] && (layer.values?.[name] ?? values[name].default) !== value && ` Você mudou: a proposta era ${written(value)}.`}</p></li>)}</ul>
    })}
    {/* Always: what could not be decided and what was assumed. The server also speaks to who has no screen, and here the reading is a button. */}
    {notes.length > 0 && <ul className="color-notices" aria-label="O que você precisa saber">{notes.map(note => <li key={note}>{note.replace('Peça a revisão person-mask do trecho antes de ver o quadro', 'Recorte a pessoa antes de ver a imagem')}</li>)}</ul>}
    {(difference || regions.length > 0) && <Compared regions={regions} difference={difference} proposed={Boolean(grade)} changed={changed} />}
  </div>
}

function Convert({ auto, conversion, onConvert, onCamera }: { auto: ColorAutoState; conversion: Conversion; onConvert: Props['onConvert']; onCamera: () => void }) {
  // Every segment comes from the same recording, so the ones that were asked for need the same.
  const ids = [...new Set([...auto.targets, ...(auto.task !== 'auto' && auto.reference && !auto.away ? [auto.reference] : [])])]
  const layer = conversion.hint?.type === 'hdr' ? conversion.layers[0] : undefined
  return <div className="color-card"><p>Sem converter para cor comum, a medida sairia errada.{ids.length > 1 && ` Os ${ids.length} trechos envolvidos recebem a conversão.`}</p>
    <div className="color-row">{layer ? <button type="button" className="primary" onClick={() => onConvert(layer, ids)}>Converter e medir de novo</button>
      : <button type="button" className="secondary" onClick={onCamera}>Escolher a câmera</button>}</div></div>
}

const paint = (rgb: number[]) => `rgb(${rgb.map(Math.round).join(' ')})`
const partNames: Record<string, string> = { neutral: 'Branco ou cinza', skin: 'Pele' }

/** The mean colour of each mark, today and with the proposal, beside the one of reference. */
function Compared({ regions, difference, proposed, changed }: { regions: Found['answer']['regions']; difference?: Found['answer']['difference']; proposed: boolean; changed: boolean }) {
  const lines = regions.map(region => ({ ...region, said: region.difference && differenceText(region.difference) }))
  const title = proposed ? 'Quanto mudou' : difference ? 'Quanto os dois trechos diferem' : 'O que foi medido'
  const worse = proposed && lines.some(({ said, subject }) => said?.worse && subject === 'same-person')
  return <section className="color-compared" aria-label={title}>
    <h4>{title}{changed && <small> (com os números da proposta, sem as suas mudanças)</small>}</h4>
    {worse && <p className="color-bad" role="alert">A pele marcada ficou mais longe da referência. Confira o rosto antes de aceitar.</p>}
    {difference && <p>No todo, {proposed ? differenceText(difference).text : `diferença de ${tenths(difference.before)}`}. <small>Perto de 2, o olho já vê lado a lado.</small></p>}
    <ul>{lines.map(({ name, before, after, reference, said, subject }) => <li key={name}>
      <span className="color-swatches" aria-hidden="true"><i style={{ background: paint(before) }} title="Hoje" />{proposed && <i style={{ background: paint(after) }} title="Com a proposta" />}{reference && <i style={{ background: paint(reference) }} title="Cor certa" />}</span>
      <span>{partNames[name] ?? name}{said ? proposed ? `: ${said.text}` : `: diferença de ${tenths(regions.find(region => region.name === name)!.difference!.before)}` : subject === 'different-people' ? ': pessoas diferentes, fora da conta' : ''}</span></li>)}</ul>
    {regions.length > 0 && <p className="color-note">Os quadradinhos: hoje{proposed && ', com a proposta'}{regions.some(({ reference }) => reference) && ' e a cor certa'}.</p>}
  </section>
}
