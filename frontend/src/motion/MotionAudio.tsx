import type { ChangeEvent } from 'react'
import NumberField from './NumberField'
import type { Asset, AudioTrack } from './types'

export default function MotionAudio({ audio, assets, duration, change, attach, upload }: {
  audio?: AudioTrack | null; assets: Asset[]; duration: number; change: (track: AudioTrack) => void
  attach: (asset?: Asset) => void; upload: (event: ChangeEvent<HTMLInputElement>) => void
}) {
  const tracks = assets.filter(asset => asset.kind === 'audio')
  const source = tracks.find(asset => asset.id === audio?.assetId)
  const span = audio ? audio.endFrame - audio.startFrame : 0
  function resize(startFrame: number, endFrame: number) {
    if (!audio) return
    const length = endFrame - startFrame
    const fadeInFrames = Math.min(audio.fadeInFrames, length)
    change({ ...audio, startFrame, endFrame, fadeInFrames, fadeOutFrames: Math.min(audio.fadeOutFrames, length - fadeInFrames) })
  }
  return <section className="motion-audio" aria-labelledby="motion-audio-title">
    <h2 id="motion-audio-title">Trilha de áudio</h2>
    <div className="motion-scene-create">
      <label>Importar áudio local<input type="file" accept=".mp3,.wav,.m4a,audio/mpeg,audio/wav,audio/mp4" onChange={upload} /></label>
      {tracks.length > 0 && <label>Arquivo da trilha<select value={audio?.assetId ?? ''} onChange={event => attach(tracks.find(asset => asset.id === event.target.value))}>
        <option value="">Sem trilha</option>{tracks.map(asset => <option key={asset.id} value={asset.id}>{asset.name}</option>)}
      </select></label>}
    </div>
    {audio && source && <div className="motion-scene-settings">
      <NumberField label="Entrada da trilha (quadro)" min={Math.max(0, audio.endFrame - (source.durationFrames - audio.sourceStartFrame))}
        max={audio.endFrame - 1} value={audio.startFrame} onChange={start => resize(start, audio.endFrame)} />
      <NumberField label="Saída da trilha (quadro)" min={audio.startFrame + 1}
        max={Math.min(duration, audio.startFrame + source.durationFrames - audio.sourceStartFrame)}
        value={audio.endFrame} onChange={end => resize(audio.startFrame, end)} />
      <NumberField label="Recorte na fonte (quadro)" min={0} max={source.durationFrames - span} value={audio.sourceStartFrame}
        onChange={sourceStartFrame => change({ ...audio, sourceStartFrame })} />
      <NumberField label="Volume (%)" min={0} max={100} value={Math.round(audio.volume * 100)}
        onChange={value => change({ ...audio, volume: value / 100 })} />
      <NumberField label="Fade de entrada (quadros)" min={0} max={span - audio.fadeOutFrames} value={audio.fadeInFrames}
        onChange={fadeInFrames => change({ ...audio, fadeInFrames })} />
      <NumberField label="Fade de saída (quadros)" min={0} max={span - audio.fadeInFrames} value={audio.fadeOutFrames}
        onChange={fadeOutFrames => change({ ...audio, fadeOutFrames })} />
    </div>}
  </section>
}
