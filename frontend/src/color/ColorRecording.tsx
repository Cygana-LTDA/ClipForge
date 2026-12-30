import { useId, useState } from 'react'
import { reasonOf } from './sequenceColorApi'
import type { RecordingColor } from './sequenceColorApi'
import { controlName, layerTitle } from './sequenceColor'
import type { ColorLayer } from './sequenceColor'

/** What was read from the file, or why it was not. Neither while it is being read. */
export type Recording = { value?: RecordingColor; error?: unknown }

/** The one profile without a public formula (`GradeLogProfiles.NeedsTable` in C#): only the table of its maker converts it. */
const NEEDS_TABLE = 'd-log-m'

const curves: Record<string, string> = { 'arib-std-b67': 'HLG', smpte2084: 'PQ', bt709: 'BT.709', vlog: 'V-Log', 'iec61966-2-1': 'sRGB' }
function saysOf({ transfer, primaries, bitDepth, make, model, maxContentLight }: RecordingColor['source']) {
  const camera = [make, model && make && model.startsWith(make) ? model.slice(make.length).trim() : model].filter(Boolean).join(' ')
  return [`Curva: ${transfer ? curves[transfer] ?? transfer : 'o arquivo não diz'}`, `Cores: ${primaries ? primaries.replace(/^bt(\d+)$/, 'BT.$1') : 'o arquivo não diz'}`,
    ...(bitDepth ? [`${bitDepth} bits`] : []), ...(camera ? [`Câmera: ${camera}`] : []), ...(maxContentLight ? [`Pico de luz: ${maxContentLight} nits`] : [])].join(' · ')
}

/**
 * How the recording was made and the conversion ready to be accepted (docs/index.html#cor-tela). For HDR the file declares it, and Log is only a
 * guess: the person says which camera it was, and nothing is converted before a click.
 */
export default function ColorRecording({ recording, conversions, others, skipped, onAll, onConvert, onRetry, onLibrary }: {
  recording: Recording; conversions: ColorLayer[]
  /** How many other segments of this recording can take the conversion, and the ones that cannot, with the reason. */
  others: number; skipped: string[]
  /** Takes the conversion of this segment to the others. */
  onAll: () => void
  onConvert: (layer: ColorLayer, all: boolean) => void
  onRetry: () => void; onLibrary: () => void
}) {
  const [profile, setProfile] = useState('')
  const id = useId()
  const { value, error } = recording
  if (error) return <div className="color-card"><p role="alert">Não deu para ler como esta gravação foi feita. {reasonOf(error)}</p><div className="color-row"><button type="button" className="mini-button" onClick={onRetry}>Tentar de novo</button></div></div>
  if (!value) return <p className="color-note" role="status">Lendo como a gravação foi feita…</p>
  const { hint, source, layers, logLayers } = value
  const left = skipped.length > 0 && <details className="color-skipped"><summary>{skipped.length === 1 ? '1 trecho fica' : `${skipped.length} trechos ficam`} de fora</summary><ul>{skipped.map(line => <li key={line}>{line}</li>)}</ul></details>
  if (conversions.length) return <div className="color-card is-quiet">
    <p>A gravação é convertida para vídeo comum em «{layerTitle(conversions[0])}», antes dos outros ajustes.</p>
    {others > 0 && <div className="color-row"><button type="button" className="secondary" onClick={onAll}>Converter também {others === 1 ? 'o outro trecho' : `os outros ${others} trechos`}</button><small>Só a conversão: o resto da cor de cada um fica como está.</small></div>}
    {others > 0 && left}
  </div>

  const accept = (layer: ColorLayer | undefined) => <div className="color-row">
    {others > 0 && <button type="button" className="primary" disabled={!layer} onClick={() => onConvert(layer!, true)}>Converter {others === 1 ? 'os 2 trechos' : `os ${others + 1} trechos`}</button>}
    <button type="button" className={others ? 'secondary' : 'primary'} disabled={!layer} onClick={() => onConvert(layer!, false)}>{others ? 'Só este trecho' : 'Converter este trecho'}</button>
  </div>
  const suggested = hint?.type === 'log' ? hint.profiles : []
  const rest = [NEEDS_TABLE, ...logLayers.map(layer => layer.options!.profile)].filter(name => !suggested.includes(name)).sort((a, b) => controlName(a).localeCompare(controlName(b)))
  const cameras = <>
    <label htmlFor={id}>Câmera e perfil da gravação</label>
    <select id={id} className="color-camera" value={profile} onChange={event => setProfile(event.target.value)}>
      <option value="">Escolha…</option>
      {suggested.length > 0 && <optgroup label="Mais prováveis">{suggested.map(name => <option key={name} value={name}>{controlName(name)}</option>)}</optgroup>}
      <optgroup label={suggested.length ? 'Outras' : 'Todas'}>{rest.map(name => <option key={name} value={name}>{controlName(name)}</option>)}</optgroup>
    </select>
    {profile === NEEDS_TABLE ? <>
      <p>A DJI não publicou a fórmula do D-Log M. Use o arquivo de cor (LUT) que ela oferece no site dela: importe e diga que ele converte a gravação.</p>
      <div className="color-row"><button type="button" className="secondary" onClick={onLibrary}>Ir para «Arquivos de cor»</button></div>
    </> : accept(logLayers.find(layer => layer.options?.profile === profile))}
  </>
  const says = <p className="color-note">O arquivo informa: {saysOf(source)}.</p>
  if (!hint) return <details className="color-card is-quiet"><summary>A imagem está cinzenta, sem contraste? <small className="color-technical">Log</small></summary>
    <p>Nada no arquivo pede conversão. Mas algumas câmeras gravam num perfil cinzento (Log): se foi assim, diga qual foi a câmera.</p>{says}{cameras}</details>
  return <section className="color-card" aria-label="Conversão da gravação">
    <h3>{hint.type === 'hdr' ? 'Esta gravação é HDR e precisa ser convertida' : 'Esta gravação parece pedir conversão (Log)'}</h3>
    <p>{hint.reason}</p>
    <p>{hint.type === 'hdr' ? 'O vídeo final é de cor comum. Sem converter, as cores saem lavadas.' : 'Log guarda mais luz e aparece cinzento até ser convertido. Só você sabe qual perfil estava ligado na câmera.'} Nada muda até você aceitar.</p>
    {says}
    {hint.type === 'hdr' ? accept(layers[0]) : cameras}
    {others > 0 && left}
  </section>
}
