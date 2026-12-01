import { useEffect, useState } from 'react'
import type { CSSProperties } from 'react'
import { clock, decibels, readSpeakerMap, seconds, skillPaths, verticalAdError } from './verticalAdsApi'
import type { SpeakerMap, VerticalAdDetail } from './verticalAdsApi'

const speakerLabels = { presenter: 'Apresentador', offscreen: 'Ditado (fora de quadro)' }
const gazeLabels = { camera: 'olhando a câmera', away: 'olhando para o lado', unknown: 'olhar indefinido' }
const methodLabels: Record<string, string> = { manual: 'manual', edit: 'do edit.json', auto: 'automático', none: 'sem rosto' }

/** Legacy maps (batch of 30/11) predate `floorDb`, `split`, `face` and gaze. */
function isLegacy(map: SpeakerMap) {
  if (map.sourceVersion != null) return map.sourceVersion === 0
  return map.legacy === true || map.version === 0 || (map.schema == null && map.floorDb == null && map.split == null)
}

const baseName = (path: string) => path.split(/[\\/]/).pop()?.toLowerCase() ?? ''

function tickStep(scale: number) {
  return [0.5, 1, 2, 5, 10, 30].find(step => step * scale >= 80) ?? 60
}

export default function VerticalAdVoices({ ad }: { ad: VerticalAdDetail }) {
  const [map, setMap] = useState<SpeakerMap | null>()
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)
  const [scale, setScale] = useState(120)

  useEffect(() => {
    const controller = new AbortController()
    readSpeakerMap(ad.slug, controller.signal).then(value => {
      if (!controller.signal.aborted) { setMap(value); setError('') }
    }).catch((failure: unknown) => { if (!controller.signal.aborted) setError(verticalAdError(failure)) })
    return () => controller.abort()
  }, [ad.slug, reload])

  const heading = <div className="production-media-heading">
    <h2>Mapa de vozes</h2>
    <button type="button" className="production-button" disabled={map === undefined && !error}
      onClick={() => { setMap(undefined); setError(''); setReload(value => value + 1) }}>Atualizar mapa</button>
  </div>

  if (error) return <div className="va-section">{heading}<p className="production-feedback is-error" role="alert">{error}</p></div>
  if (map === undefined) return <div className="va-section">{heading}<p className="production-feedback" role="status">Lendo speakers.json…</p></div>
  if (map === null) return <div className="va-section">{heading}
    <div className="production-empty">
      <p>Este workspace não tem mapa de vozes. O bruto pode conter ditado fora de quadro, e o mapa separa a voz do apresentador pelo nível de cada palavra. Gere o mapa a partir do bruto:</p>
      <pre className="va-command">python skills/clipforge-vertical-ad/scripts/speakers.py &lt;bruto&gt; --work {skillPaths(ad).work} [--floor -30] [--face x,y]</pre>
      <p>O arquivo <code>speakers.json</code> fica na pasta de trabalho{skillPaths(ad).known ? '' : ' (build/ quando existe build/timing.js; senão, a pasta do anúncio)'}.</p>
    </div>
  </div>

  const legacy = isLegacy(map)
  const times = [...map.words, ...map.phrases, ...map.regions].flatMap(entry => [entry.start, entry.end])
  const start = Math.max(0, Math.floor((times.length ? Math.min(...times) : 0) - 0.5))
  const end = Math.ceil((times.length ? Math.max(...times) : 1) + 0.5)
  // Take ranges are raw-source seconds too, so they are drawn only for the source this map analysed.
  const takes = ad.takes.filter(take => {
    if (!map.source || take.end <= start || take.start >= end) return false
    const source = ad.sources.find(entry => entry.id === take.source) ?? (ad.sources.length === 1 ? ad.sources[0] : undefined)
    return !!source && baseName(source.file) === baseName(map.source)
  })
  const width = Math.max(1, (end - start) * scale)
  const x = (time: number) => (time - start) * scale
  const span = (from: number, to: number): CSSProperties => ({ left: x(from), width: Math.max(2, (to - from) * scale) })
  const step = tickStep(scale)
  const ticks = Array.from({ length: Math.floor((end - start) / step) + 1 }, (_, index) => start + index * step)
  const hasGaze = map.words.some(word => word.gaze)
  // The detector often leaves every word as `unknown`; the legend only lists values actually present.
  const gazeCamera = map.words.some(word => word.gaze === 'camera')
  const gazeAway = map.words.some(word => word.gaze === 'away')
  const gazeDetected = gazeCamera || gazeAway
  const hasStrips = map.phrases.some(phrase => phrase.gazeStrip || phrase.gazeStripUrl)
  const presenter = map.words.filter(word => word.speaker === 'presenter').length
  const offscreen = map.words.length - presenter
  // The level scale follows the map (legacy maps sit around -40 dB) but always shows the threshold and the floor.
  const levels = [...map.words.map(word => word.db), map.threshold, map.floorDb].filter((value): value is number => value != null)
  // Clamped so a silent word (around -100 dB) does not flatten every other bar.
  const dbFloor = Math.max(-60, Math.floor((levels.length ? Math.min(...levels) : -50) - 3))
  const dbCeiling = Math.min(0, Math.max(dbFloor + 10, Math.ceil((levels.length ? Math.max(...levels) : -5) + 3)))
  const level = (db: number | null) => db == null ? 0 : Math.min(1, Math.max(0, (db - dbFloor) / (dbCeiling - dbFloor)))
  const lineTop = (db: number) => `${(1 - level(db)) * 100}%`

  return <div className="va-section va-voices">
    {heading}
    {legacy && <p className="production-feedback va-warning" role="note">Mapa legado (v0, lote de 30/11): não tem piso, separação de vozes (<code>split</code>), rosto nem olhar. Gere de novo com <code>speakers.py</code> para obter o formato v1.</p>}
    <dl className="va-facts">
      <div className="is-wide"><dt>Fonte analisada</dt><dd><code>{map.source ?? '—'}</code>{map.path && <span className="va-muted va-block">Mapa: {map.path}</span>}</dd></div>
      <div><dt>Limiar entre vozes</dt><dd>{decibels(map.threshold)}</dd></div>
      <div><dt>Piso</dt><dd>{decibels(map.floorDb)}</dd></div>
      <div><dt>Duas vozes (split)</dt><dd>{map.split == null ? '—' : map.split ? 'Sim' : 'Não'}</dd></div>
      <div><dt>Rosto</dt><dd>{map.face ? `${map.face.x != null && map.face.y != null ? `${map.face.x}, ${map.face.y} · ` : ''}${methodLabels[map.face.method] ?? map.face.method}` : '—'}</dd></div>
      <div><dt>Palavras</dt><dd>{presenter} do apresentador · {offscreen} do ditado</dd></div>
      {map.language && <div><dt>Idioma</dt><dd>{map.language}</dd></div>}
    </dl>
    {map.split === false && <p className="va-note">Só uma voz ficou acima do piso, então todas as palavras foram atribuídas ao apresentador.</p>}
    {map.words.length === 0 ? <p className="production-empty">O mapa não tem palavras transcritas.</p> : <>
      <div className="va-legend" aria-hidden="true">
        <span><i className="va-swatch" data-speaker="presenter" />Apresentador</span>
        <span><i className="va-swatch" data-speaker="offscreen" />Ditado (fora de quadro)</span>
        <span><i className="va-line-key" data-line="threshold" />Limiar</span>
        {map.floorDb != null && <span><i className="va-line-key" data-line="floor" />Piso</span>}
        {gazeCamera && <span><i className="va-swatch" data-gaze="camera" />Olhar na câmera</span>}
        {gazeAway && <span><i className="va-swatch" data-gaze="away" />Olhar para o lado</span>}
        {hasGaze && map.words.some(word => word.gaze === 'unknown') && gazeDetected && <span><i className="va-swatch" data-gaze="unknown" />Olhar indefinido</span>}
      </div>
      {hasGaze && !gazeDetected && <p className="va-note">Olhar não detectado automaticamente — confira as tiras{hasStrips ? ' na tabela de frases' : ''}.</p>}
      <label className="va-zoom">Zoom da linha do tempo
        <input type="range" min={40} max={400} step={10} value={scale} onChange={event => setScale(Number(event.target.value))}
          aria-valuetext={`${scale} pixels por segundo`} />
      </label>
      <div className="va-timeline-wrap">
      <ul className="va-lane-labels" aria-hidden="true">
        <li className="va-axis">Tempo</li><li className="va-words">Palavras</li><li className="va-levels">Nível</li>
        {hasGaze && <li className="va-gaze">Olhar</li>}
        {map.regions.length > 0 && <li className="va-regions">Regiões</li>}
        {takes.length > 0 && <li className="va-take-lane">Trechos</li>}
      </ul>
      <div className="va-timeline" role="region" aria-label={`Linha do tempo de vozes do bruto: ${presenter} palavras do apresentador e ${offscreen} do ditado. Role na horizontal.`} tabIndex={0}>
        <div className="va-lanes" style={{ width }} aria-hidden="true">
          <div className="va-lane va-axis">{ticks.map(tick => <span key={tick} style={{ left: x(tick) }}>{clock(tick)}</span>)}</div>
          <div className="va-lane va-words">{map.words.map((word, index) => <span key={index} className="va-word" data-speaker={word.speaker} style={span(word.start, word.end)}
            title={`${word.text} · ${seconds(word.start)}–${seconds(word.end)} · ${decibels(word.db)} · ${speakerLabels[word.speaker]}`}>{word.text}</span>)}</div>
          <div className="va-lane va-levels">
            {map.words.map((word, index) => <span key={index} className="va-level" data-speaker={word.speaker}
              style={{ ...span(word.start, word.end), height: `${level(word.db) * 100}%` }} />)}
            {map.threshold != null && <span className="va-line" data-line="threshold" style={{ top: lineTop(map.threshold) }} />}
            {map.floorDb != null && <span className="va-line" data-line="floor" style={{ top: lineTop(map.floorDb) }} />}
          </div>
          {hasGaze && <div className="va-lane va-gaze">{map.words.map((word, index) => word.gaze && <span key={index} data-gaze={word.gaze} style={span(word.start, word.end)}
            title={gazeLabels[word.gaze]} />)}</div>}
          {map.regions.length > 0 && <div className="va-lane va-regions">{map.regions.map((region, index) => <span key={index} style={span(region.start, region.end)}
            title={`${seconds(region.start)}–${seconds(region.end)} · p85 ${decibels(region.p85)}`}>
            {region.p85 != null ? `p85 ${decibels(region.p85)}` : 'região'}</span>)}</div>}
          {takes.length > 0 && <div className="va-lane va-take-lane">{takes.map(take => <span key={take.id} style={span(take.start, take.end)}>{take.id}</span>)}</div>}
        </div>
      </div>
      </div>
      <p className="va-muted">Tempo em segundos do bruto. Nível de {dbFloor} a {dbCeiling} dB por palavra; passe o mouse sobre uma palavra para ver tempo e nível. A tabela de frases abaixo traz os mesmos dados em texto.</p>
    </>}
    <h3 className="va-subheading">Frases</h3>
    {map.phrases.length === 0 ? <p className="production-empty">O mapa não tem frases.</p>
      : <div className="va-table-scroll"><table className="va-table">
        <thead><tr><th scope="col">Voz</th><th scope="col">Início</th><th scope="col">Fim</th><th scope="col">Texto</th><th scope="col">Nível</th>
          {hasStrips && <th scope="col">Tira de olhar</th>}</tr></thead>
        <tbody>{map.phrases.map((phrase, index) => <tr key={index}>
          <td className="va-num"><span className="va-speaker" data-speaker={phrase.speaker}>{speakerLabels[phrase.speaker]}</span></td>
          <td className="va-num">{seconds(phrase.start)}</td><td className="va-num">{seconds(phrase.end)}</td><td>{phrase.text}</td>
          <td className="va-num">{decibels(phrase.db)}</td>
          {hasStrips && <td className="va-strip-cell">{phrase.gazeStripUrl
            ? <a href={phrase.gazeStripUrl} target="_blank" rel="noopener" title={phrase.gazeStrip ?? undefined}
              aria-label={`Abrir em tamanho real a tira de olhar da frase de ${seconds(phrase.start)} a ${seconds(phrase.end)}`}>
              <img className="va-strip" src={phrase.gazeStripUrl} loading="lazy" decoding="async"
                alt={`Quadros do apresentador entre ${seconds(phrase.start)} e ${seconds(phrase.end)}: “${phrase.text}”`} /></a>
            : phrase.gazeStrip ? <span className="va-muted" title={phrase.gazeStrip}>Tira indisponível</span> : '—'}</td>}
        </tr>)}</tbody>
      </table></div>}
  </div>
}
