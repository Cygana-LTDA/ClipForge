import { useEffect, useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import Problem from '../../sequence/base/Problem'
import { API, request } from '../../shared/projectMedia'
import type { Operation, SequenceDocument } from '../../sequence/base/sequenceAssembly'
import SequenceAssetImport, { AssetCredits } from '../../sequence/base/SequenceAssetImport'
import { assetSeconds, currentMusic, musicProblem, musicSeconds, musicStart, readMusic, withoutWords } from './sequenceMusic'
import { secondsOf } from '../../sequence/base/sequenceTime'
import { useMarker } from '../../sequence/base/usePlayhead'
import type { MusicAsset, MusicBed, MusicCapabilities, MusicOperation } from './sequenceMusic'

/** Music under the speech: one authorized file, chosen here and heard the same in the preview and in the MP4. Always optional. */
export default function SequenceMusicEditor({ path, document, capabilities, batch, canStage, onStage }: {
  path: string; document: SequenceDocument; capabilities?: MusicCapabilities; batch: Operation[]; canStage: boolean
  onStage: (operation: MusicOperation) => void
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
      {asset && <MusicForm key={`${asset.id}:${JSON.stringify(music)}:${document.durationFrames}`} source={`${API}${catalog}/${asset.id}/content`}
        asset={asset} music={music} document={document} capabilities={capabilities} batch={batch} canStage={canStage} onStage={onStage} />}
    </>}
    {music && <button type="button" className="secondary" disabled={!canStage} onClick={() => onStage({ op: 'delete-music' })}>Tirar a música</button>}
    <SequenceAssetImport<MusicAsset> catalog={catalog} fileLabel="Arquivo de música" titleLabel="Nome da música"
      accept={(capabilities?.formats ?? ['wav', 'flac', 'mp3', 'm4a']).map(format => `.${format}`).join()}
      onImported={result => { setAssets(previous => [...(previous ?? []).filter(item => item.id !== result.id), result]); setPicked(result.id) }} />
    {error && <Problem>{error}</Problem>}
  </div>
}

function MusicForm({ source, asset, music, document, capabilities, batch, canStage, onStage }: {
  source: string; asset: MusicAsset; music?: MusicBed; document: SequenceDocument; capabilities: MusicCapabilities; batch: Operation[]
  canStage: boolean; onStage: (operation: MusicOperation) => void
}) {
  const duration = secondsOf(document.durationFrames)
  const track = assetSeconds(asset)
  const marker = useMarker(0, document.durationFrames - 1, 0)
  const short = document.durationFrames - marker < 60
  const [draft, setDraft] = useState<MusicBed>(() => music ?? {
    assetId: asset.id, startFrame: marker, endFrame: document.durationFrames, fromSeconds: 0, gainDb: musicStart.gainDb,
    fadeInFrames: short ? 0 : musicStart.fadeInSeconds * 30, fadeOutFrames: short ? 0 : musicStart.fadeOutSeconds * 30,
  })
  const wordless = withoutWords(document, draft, batch)
  const refused = draft.duckDb !== undefined && wordless.length > 0
  const problem = musicProblem(draft, track, document.durationFrames)
  const read = (form: HTMLFormElement) => readMusic(new FormData(form)) as MusicOperation & MusicBed

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (canStage && !problem && !refused) onStage(read(event.currentTarget))
  }

  // The fields keep what is typed; the draft only follows them, to say at once what does not fit.
  return <form className="sequence-form" onSubmit={submit} onChange={(event: ChangeEvent<HTMLFormElement>) => setDraft(read(event.currentTarget))}>
    <fieldset disabled={!canStage}>
      <input type="hidden" name="assetId" value={asset.id} />
      <audio controls preload="metadata" src={source} aria-label={`Ouvir ${asset.credit.title}`} />
      <AssetCredits credit={asset.credit} />
      <div className="assembly-pair">
        <Seconds label="Começa no vídeo em (segundos)" name="start" max={duration} initial={secondsOf(draft.startFrame)} />
        <Seconds label="Termina no vídeo em (segundos)" name="end" max={duration} initial={secondsOf(draft.endFrame)} />
        <Seconds label="Entrar a partir de que segundo da música" name="from" max={track} initial={draft.fromSeconds} />
        <label>Volume da música (dB)<input type="number" name="gain" required step="any" min={capabilities.minGainDb} max={capabilities.maxGainDb}
          defaultValue={draft.gainDb} /></label>
        <Seconds label="Entrada suave (segundos)" name="fadeIn" max={duration} initial={secondsOf(draft.fadeInFrames)} />
        <Seconds label="Saída suave (segundos)" name="fadeOut" max={duration} initial={secondsOf(draft.fadeOutFrames)} />
      </div>
      <p>No volume, 0 é o som do arquivo como veio, e números negativos deixam mais baixo.</p>
      <label className="assembly-check"><input type="checkbox" name="loop" defaultChecked={draft.loop} />Repetir a música se ela acabar antes</label>
      <label className="assembly-check"><input type="checkbox" name="duck" defaultChecked={draft.duckDb !== undefined} />
        Baixar a música quando alguém fala</label>
      {draft.duckDb !== undefined && <label>Quanto baixar durante a fala (dB)<input type="number" name="duckDb" required step="any"
        min={capabilities.minDuckDb} max={capabilities.maxDuckDb} defaultValue={draft.duckDb || musicStart.duckDb} /></label>}
      {refused && <p role="alert">Não dá para baixar a música sozinha aqui: ela segue as palavras da transcrição, e {wordless.length === 1
        ? 'este trecho não tem transcrição' : 'estes trechos não têm transcrição'}: {wordless.map(segment => `«${segment.label}»`).join(', ')}.
        Use «Legendar pela fala» {wordless.length === 1 ? 'nele' : 'neles'} ou desmarque essa opção. O volume escolhido acima continua valendo.</p>}
      {problem && <p role="alert">{problem}</p>}
      <button type="submit" className="primary" disabled={Boolean(problem) || refused}>{music ? 'Usar estes ajustes' : 'Pôr a música'}</button>
    </fieldset>
  </form>
}

function Seconds({ label, name, max, initial }: { label: string; name: string; max: number; initial: number }) {
  return <label>{label}<input type="number" name={name} required step="any" min={0} max={max} defaultValue={initial} /></label>
}
