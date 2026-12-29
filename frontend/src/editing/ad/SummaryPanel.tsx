import { seconds } from './adApi'
import type { VerticalAdDetail } from './adApi'
import { baseName } from './adMusic'
import { Technical } from './AdParts'

export function SummaryShelf({ ad }: { ad: VerticalAdDetail }) {
  const colors = Object.entries(ad.colors ?? {})
  return <>
    <dl className="ad-facts">
      <div><dt>Marca</dt><dd>{ad.brand}</dd></div>
      <div><dt>Duração</dt><dd>{ad.timeline ? seconds(ad.timeline.total) : '—'}</dd></div>
      <div><dt>Vídeo</dt><dd>{ad.output.exists ? 'pronto' : 'ainda não montado'}</dd></div>
      <div><dt>Gravações</dt><dd>{ad.sources.length}</dd></div>
      <div><dt>Música</dt><dd>{ad.music ? baseName(ad.music.file) : 'sem música, só voz e efeitos'}</dd></div>
      <div><dt>Partes do vídeo</dt><dd>{ad.stemsError ? <span data-bad>não podem ser lidas</span> : !ad.stems ? 'não foram guardadas'
        : ad.stems.videoExists === false ? <span data-bad>falta a imagem sem som</span> : 'guardadas, dá para trocar só a música'}</dd></div>
    </dl>
    <h3>Cores deste vídeo</h3>
    {colors.length ? <ul className="ad-colors">{colors.map(([name, value]) => <li key={name}><i style={{ background: value }} />{name}</li>)}</ul> : <p>As cores são as da marca.</p>}
  </>
}

export function SummaryOptions({ ad }: { ad: VerticalAdDetail }) {
  return <>
    <h3>{ad.title}</h3>
    <p>Quem monta este anúncio é o agente. Aqui você ouve, decide, escolhe a música e confere.</p>
    <Technical><dl>
      <div><dt>Pasta do anúncio</dt><dd>{ad.slug}</dd></div>
      {ad.workPath && <div><dt>Pasta de trabalho</dt><dd>{ad.workPath}</dd></div>}
      <div><dt>Arquivo do vídeo</dt><dd>{ad.output.path ?? 'sem caminho no edit.json'}</dd></div>
      <div><dt>Plano</dt><dd>edit.json v{ad.version} · {ad.version >= 2 ? 'fonte por trecho' : 'fonte única'} · {ad.fps} quadros por segundo</dd></div>
      <div><dt>Partes (stems)</dt><dd>{ad.stemsError ?? (ad.stems ? `${ad.stems.frames ?? '—'} quadros · ${seconds(ad.stems.total)}` : 'não há: o vídeo vem do MP4 entregue')}</dd></div>
      {ad.music?.dropOn && <div><dt>Virada da música</dt><dd>{ad.music.dropOn}</dd></div>}
      {Object.entries(ad.colors ?? {}).map(([name, value]) => <div key={name}><dt>Cor {name}</dt><dd>{value}</dd></div>)}
    </dl></Technical>
  </>
}
