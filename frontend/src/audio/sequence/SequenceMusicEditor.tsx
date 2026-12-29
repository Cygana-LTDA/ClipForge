import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import Problem from '../../sequence/base/Problem'
import { API, request } from '../../shared/projectMedia'
import type { Operation, SequenceDocument } from '../../sequence/base/sequenceAssembly'
import SequenceAssetImport, { AssetCredits } from '../../sequence/base/SequenceAssetImport'
import { assetSeconds, currentMusic, musicProblem, musicSeconds, musicStart, readMusic, withoutWords } from './sequenceMusic'
import { NumberSlider } from '../../sequence/base/NumberField'
import { useLiveForm } from '../../sequence/base/useLiveForm'
import { useOpening } from '../../sequence/base/useOpening'
import { secondsOf } from '../../sequence/base/sequenceTime'
import { useMarker } from '../../sequence/base/usePlayhead'
import type { MusicAsset, MusicBed, MusicCapabilities, MusicOperation } from './sequenceMusic'

/** Music under the speech: one authorized file, chosen here and heard the same in the preview and in the MP4. Always optional. */
export default function SequenceMusicEditor({ path, document, capabilities, batch, canStage }: {
  path: string; document: SequenceDocument; capabilities?: MusicCapabilities; batch: Operation[]; canStage: boolean
}) {
  const catalog = `${path}/music-assets`
  const music = currentMusic(document, batch)
  const [assets, setAssets] = useState<MusicAsset[] | null>(null)
  const [error, setError] = useState('')
  const [picked, setPicked] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    void request<MusicAsset[]>(catalog, { signal: controller.signal })
      .then(result => { setAssets(previous => [...new Map([...(previous ?? []), ...result].map(item => [item.id, item])).values()]); setError('') })
      .catch((reason: Error) => { if (!controller.signal.aborted) setError(reason.message) })
    return () => controller.abort()
  }, [catalog])

  const asset = assets?.find(item => item.id === (picked || music?.assetId))
  const takeOut = useRef<HTMLFormElement>(null)
  const live = useLiveForm(takeOut, { read: () => null, on: false })
  return <div className="sequence-broll sequence-music">
    <p>Opcional. A mesma música sai na escuta e no vídeo final. Só entra arquivo deste computador que você autorizar.</p>
    {!assets && !error && <p role="status">Carregando as músicas do projeto…</p>}
    {assets?.length === 0 && <p>Nenhuma música neste projeto. Importe um arquivo abaixo.</p>}
    {!!assets?.length && capabilities && document.durationFrames > 0 && <>
      <label>Música
        <select value={asset?.id ?? ''} onChange={event => setPicked(event.target.value)}>
          <option value="">Escolha uma música</option>
          {assets.map(item => <option key={item.id} value={item.id}>{item.credit.title} · {item.credit.creator} · {musicSeconds(assetSeconds(item))}</option>)}
        </select>
      </label>
      {asset && <MusicForm key={asset.id} source={`${API}${catalog}/${asset.id}/content`}
        asset={asset} music={music} document={document} capabilities={capabilities} batch={batch} canStage={canStage} />}
    </>}
    {music && <button type="button" className="secondary" disabled={!canStage} onClick={() => void live.keep({ op: 'delete-music' })}>Tirar a música</button>}
    <SequenceAssetImport<MusicAsset> catalog={catalog} fileLabel="Arquivo de música" titleLabel="Nome da música"
      accept={(capabilities?.formats ?? ['wav', 'flac', 'mp3', 'm4a']).map(format => `.${format}`).join()}
      onImported={result => { setAssets(previous => [...(previous ?? []).filter(item => item.id !== result.id), result]); setPicked(result.id) }} />
    {(error || live.problem) && <Problem>{error || live.problem}</Problem>}
  </div>
}

function MusicForm({ source, asset, music, document, capabilities, batch, canStage }: {
  source: string; asset: MusicAsset; music?: MusicBed; document: SequenceDocument; capabilities: MusicCapabilities; batch: Operation[]
  canStage: boolean
}) {
  const duration = secondsOf(document.durationFrames)
  const track = assetSeconds(asset)
  const [typed, setTyped] = useState<Partial<Fields>>({})
  const marker = useMarker(0, document.durationFrames - 1, 0, Object.keys(typed).length > 0)
  const short = document.durationFrames - marker < 60
  const base: MusicBed = music ?? {
    assetId: asset.id, startFrame: marker, endFrame: document.durationFrames, fromSeconds: 0, gainDb: musicStart.gainDb,
    fadeInFrames: short ? 0 : musicStart.fadeInSeconds * 30, fadeOutFrames: short ? 0 : musicStart.fadeOutSeconds * 30,
  }
  // What nobody touched follows the version, and what the person changed stays when another one arrives.
  const values: Fields = { ...fieldsOf(base), ...typed }
  const fields = new FormData()
  fields.set('assetId', asset.id)
  for (const [name, value] of Object.entries(values)) if (value !== false) fields.set(name, value === true ? 'on' : value)
  const draft = readMusic(fields) as MusicOperation & MusicBed
  const wordless = withoutWords(document, draft, batch)
  const refused = draft.duckDb !== undefined && wordless.length > 0
  const problem = musicProblem(draft, track, document.durationFrames)

  const form = useRef<HTMLFormElement>(null)
  // The settings of the music that is there are heard at once. Another file only comes in by the button.
  const placed = music?.assetId === asset.id
  const held = useOpening(asset.id).held && placed
  /** What was written when each change was let go. Its answer only frees that: a field written since then is still the person's. */
  const sent = useRef(new WeakMap<Operation, Partial<Fields>>())
  const live = useLiveForm(form, {
    read() { sent.current.set(draft, typed); return problem || refused ? null : draft }, on: placed && !held,
    onKept(step) {
      const gone = sent.current.get(step)
      setTyped(now => Object.fromEntries(Object.entries(now).filter(([name, value]) => value !== gone?.[name as keyof Fields])))
    },
  })
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (placed) live.settle()
    else if (canStage && !problem && !refused) { sent.current.set(draft, typed); await live.keep(draft) }
  }
  function change({ target }: ChangeEvent<HTMLInputElement>) {
    const name = target.name as keyof Fields
    const value = target.type === 'checkbox' ? target.checked : target.value
    const { [name]: _, ...others } = typed
    setTyped(value === fieldsOf(base)[name] ? others : { ...others, [name]: value })
  }
  const seconds = (label: string, name: keyof Fields, max: number) =>
    <label>{label}<input type="number" name={name} required step="any" min={0} max={max} value={String(values[name])} onChange={change} /></label>

  return <form ref={form} className="sequence-form" onSubmit={event => void submit(event)}>
    <fieldset disabled={!canStage || held}>
      <audio controls preload="metadata" src={source} aria-label={`Ouvir ${asset.credit.title}`} />
      <AssetCredits credit={asset.credit} />
      <div className="assembly-pair">
        {seconds('Começa no vídeo em (segundos)', 'start', duration)}
        {seconds('Termina no vídeo em (segundos)', 'end', duration)}
        {seconds('Entrar a partir de que segundo da música', 'from', track)}
        <div className="number-field"><label>Volume da música (dB)<input type="number" name="gain" required step="any" min={capabilities.minGainDb} max={capabilities.maxGainDb}
          value={values.gain} onChange={change} /></label>
          <NumberSlider label="Volume da música" min={capabilities.minGainDb} max={capabilities.maxGainDb} value={Number(values.gain)} onChange={gain => setTyped({ ...typed, gain: String(gain) })} /></div>
        {seconds('Entrada suave (segundos)', 'fadeIn', duration)}
        {seconds('Saída suave (segundos)', 'fadeOut', duration)}
      </div>
      <p>No volume, 0 é o som do arquivo como veio, e números negativos deixam mais baixo.</p>
      <label className="assembly-check"><input type="checkbox" name="loop" checked={values.loop} onChange={change} />Repetir a música se ela acabar antes</label>
      <label className="assembly-check"><input type="checkbox" name="duck" checked={values.duck} onChange={change} />
        Baixar a música quando alguém fala</label>
      {values.duck && <div className="number-field"><label>Quanto baixar durante a fala (dB)<input type="number" name="duckDb" required step="any"
        min={capabilities.minDuckDb} max={capabilities.maxDuckDb} value={values.duckDb} onChange={change} /></label>
        <NumberSlider label="Quanto baixar durante a fala" min={capabilities.minDuckDb} max={capabilities.maxDuckDb} value={Number(values.duckDb)} onChange={duckDb => setTyped({ ...typed, duckDb: String(duckDb) })} /></div>}
      {refused && <p role="alert">Não dá para baixar a música sozinha aqui: ela segue as palavras da transcrição, e {wordless.length === 1
        ? 'este trecho não tem transcrição' : 'estes trechos não têm transcrição'}: {wordless.map(segment => `«${segment.label}»`).join(', ')}.
        Use «Legendar pela fala» {wordless.length === 1 ? 'nele' : 'neles'} ou desmarque essa opção. O volume escolhido acima continua valendo.</p>}
      {problem && <p role="alert">{problem}</p>}
      {live.problem && <p role="alert">{live.problem}</p>}
      {placed ? <p className="form-live">Muda na hora e já fica gravado. «Desfazer» volta.</p>
        : <button type="submit" className="primary" disabled={Boolean(problem) || refused}>{music ? 'Trocar a música' : 'Pôr a música'}</button>}
    </fieldset>
  </form>
}

/** The fields as they are written, by name. */
type Fields = Record<'start' | 'end' | 'from' | 'gain' | 'fadeIn' | 'fadeOut' | 'duckDb', string> & Record<'loop' | 'duck', boolean>
const fieldsOf = (music: MusicBed): Fields => ({
  start: String(secondsOf(music.startFrame)), end: String(secondsOf(music.endFrame)), from: String(music.fromSeconds), gain: String(music.gainDb),
  fadeIn: String(secondsOf(music.fadeInFrames)), fadeOut: String(secondsOf(music.fadeOutFrames)),
  loop: Boolean(music.loop), duck: music.duckDb !== undefined, duckDb: String(music.duckDb || musicStart.duckDb),
})
