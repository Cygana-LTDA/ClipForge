import { useEffect, useRef, useState } from 'react'
import ToolIcon from '../sequence/tools/ToolIcon'
import ColorAuto from './ColorAuto'
import ColorMore, { Recorded } from './ColorMore'
import type { GroupName } from './ColorMore'
import ColorOld from './ColorOld'
import ColorSimple from './ColorSimple'
import { autoTasks } from './sequenceColorAuto'
import { usesPerson } from './sequenceColorMask'
import { ADJUST, asConversion, changeLayer, isOn, layerTitle, putEffect } from './sequenceColor'
import type { ColorDesk } from './useColorDesk'

/** The right of the area Cor (docs/index.html#cor-tela): whose colour it is, the four simple controls, and the rest closed under them. */
export default function ColorAdjust({ desk }: { desk: ColorDesk }) {
  const { whole, asksWhole, segment, hand, refused, auto, known, target, grade, blocked, recording, conversions, layer } = desk
  const [more, setMore] = useState(false)
  const [open, setOpen] = useState<GroupName[]>([])
  const onOpen = (name: GroupName, on: boolean) => { if (on) setMore(true); setOpen(now => (on ? [...now.filter(item => item !== name), name] : now.filter(item => item !== name))) }
  const index = desk.sequence.segments.findIndex(item => item.id === segment.id)
  const undecided = !whole && !conversions.length && Boolean(recording.value?.hint || recording.error)
  // The adjustment that the controls move, when it is not the one of the whole picture.
  const other = layer && layer.type === ADJUST && layer === target && (layer.mask || layer !== desk.base) ? layer : undefined
  const cleaned = refused?.layer && asConversion(refused.layer, known)
  const person = layer && desk.over.uncut && isOn(layer) && usesPerson(layer.mask)
  // What takes the place of the controls begins at its top, wherever the button for it was.
  const top = useRef<HTMLDivElement>(null)
  const { task } = auto
  useEffect(() => { if (task) top.current?.scrollIntoView({ block: 'start' }) }, [task])
  /** From a measure that found out that the recording asks for it. The keyboard goes along. */
  const toCamera = () => {
    auto.close()
    if (!undecided) onOpen('convert', true)
    requestAnimationFrame(() => {
      const list = top.current?.querySelector<HTMLSelectElement>('.color-camera')
      list?.closest('details:not(.color-group)')?.setAttribute('open', '')
      list?.focus()
    })
  }
  return <div className="color-adjust" ref={top} inert={Boolean(auto.marking)}>
    <div className="color-scope" role="group" aria-label="De quem é a cor">
      <button type="button" aria-pressed={!asksWhole} title="Clique num trecho da linha do tempo para mudar a cor dele" onClick={() => desk.setWhole(false)}>Este trecho</button>
      <button type="button" aria-pressed={asksWhole} onClick={() => desk.setWhole(true)}>O vídeo inteiro</button>
    </div>
    <header><h3 title={whole ? undefined : segment.label}>{whole ? 'O vídeo inteiro' : `Trecho ${index + 1} · ${segment.label}`}</h3>
      {!whole && !auto.task && !desk.hasOld && !desk.blind && <button type="button" className="mini-button color-by-itself" disabled={Boolean(blocked) || desk.busy} title={`${autoTasks.auto.about} ${autoTasks.auto.technical}`} onClick={() => auto.open('auto')}><ToolIcon name="wand" />Corrigir sozinho</button>}
      {(whole || desk.outside) && <p>{whole ? 'Entra por cima da cor de cada trecho. Não alcança textos, gráficos nem B-roll.' + (desk.old && desk.measuring ? ' O trecho na tela usa brilho e contraste antigos, que esta comparação não mostra.' : '') : 'O vídeo está em outro momento. Ao mexer aqui, ele vem para este trecho.'}</p>}</header>
    {desk.waitsFor && <div className="color-card is-warning" role="alert"><p>Você ainda está {whole ? 'no vídeo inteiro' : `no trecho ${desk.numbered(segment.id)}`}. Ir para {desk.waitsFor} descarta {desk.unfinished}.</p>
      <div className="color-row">{auto.ready.length > 0 && <button type="button" className="primary" disabled={desk.busy} onClick={() => void desk.accept(auto.ready)}>Aceitar e ir</button>}<button type="button" className="secondary" onClick={desk.leave}>Descartar e ir</button></div></div>}
    {desk.error && <p role="alert" className="color-bad">{desk.error}</p>}
    {hand.error && <p role="alert" className="color-bad">{hand.error}</p>}
    {blocked && <p className="color-card is-warning" role="status">{blocked}</p>}
    {desk.blind ? <p>Este trecho não tem imagem na montagem, só som.</p> : <fieldset className="color-fields" disabled={Boolean(blocked) || desk.busy} aria-label="Ajustes de cor">
      {desk.old && desk.settings && !whole && <ColorOld settings={desk.settings} left={desk.leftOld} onLeave={desk.leaveOld} />}
      {!desk.hasOld && <>
        {refused && refused.layer?.type !== 'color-warper' && <div className="color-refusal" role="alert"><p>{refused.text}</p>
          <div className="color-row">
            {refused.layer && refused.layer !== layer && !auto.task && <button type="button" className="mini-button" onClick={() => { onOpen('all', true); desk.choose(refused.layer!.id) }}>Ver esse ajuste</button>}
            {cleaned && cleaned.left.length > 0 && <button type="button" className="mini-button" onClick={() => desk.put(changeLayer(grade, refused.layer!.id, () => cleaned.layer))}>Tirar {cleaned.left.join(', ')}</button>}
            {refused.halation && <button type="button" className="mini-button" onClick={() => desk.put(putEffect(grade, 'halation', undefined))}>Desligar o halo</button>}
            {hand.held && <button type="button" className="mini-button" onClick={() => hand.hand.drop()}>Voltar à última cor aceita</button>}</div></div>}
        {undecided && !auto.task && <Recorded desk={desk} onFiles={() => onOpen('files', true)} />}
        {auto.task ? <ColorAuto auto={auto} known={known} segmentId={desk.segmentId!} segments={desk.measured} sourceOf={desk.markSource} over={desk.wholeSaved && JSON.stringify(desk.wholeSaved)} busy={desk.busy} onAccept={found => void desk.accept(found)}
          onConvert={(conversion, ids) => void desk.convertAndMeasure(conversion, ids)} onCamera={toCamera}
          windows={desk.windows} length={desk.span.length} work={desk.work} uncut={desk.over.uncut} onCut={() => void desk.over.cut()} /> : <>
          {other && <div className="color-card"><p>Mudando só <strong>«{layerTitle(other)}»</strong>{other.mask ? ', numa parte da imagem' : ''}.</p>
            <div className="color-row"><button type="button" className="mini-button" onClick={() => desk.choose('')}>Voltar à imagem inteira</button></div></div>}
          <ColorSimple editing={desk.editingOf(target)} specs={known.types[ADJUST].values} />
          {desk.said.length > 0 && <ul className="color-notices" role="status" aria-label="Avisos sobre a cor">{desk.said.map((notice, position) => {
            const about = grade.layers.find(item => item.id === notice.layerId)
            return <li key={position}>{about && `${layerTitle(about)}: `}{notice.message}</li>
          })}</ul>}
          {desk.growth && <p className="color-warning" role="status">{desk.growth}</p>}
          {person && !open.includes('part') && <p className="color-note">Falta recortar a pessoa. <button type="button" className="mini-button" onClick={() => onOpen('part', true)}>Ver</button></p>}
          <button type="button" className="secondary color-more" aria-expanded={more} onClick={() => setMore(!more)}><ToolIcon name="mixer" />Mais controles</button>
          {more && <ColorMore desk={desk} open={open} onOpen={onOpen} canExport={!refused && !desk.busy} />}
        </>}
      </>}
    </fieldset>}
  </div>
}
