import { useState } from 'react'
import type { FormEvent } from 'react'
import { chosenAppearance, classicAppearance } from '../../clip/clipAppearance'
import ClipAppearanceFields from '../../clip/ClipAppearanceFields'
import { request } from '../../shared/projectMedia'
import type { CaptionStyle, CaptionStyleOptions, Project } from '../../shared/projectMedia'
import { captionStyles, clipCount } from './cutNames'

const defaultCaptionOptions: CaptionStyleOptions = { fontName: 'Arial', textColor: '#FFFFFF', highlightColor: '#FFE800', fontSize: 68, position: 'bottom' }
const json = (body: unknown): RequestInit => ({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

function CaptionStylePreview({ style, options }: { style: CaptionStyle; options: CaptionStyleOptions }) {
  const custom = style === 'custom' ? {
    color: options.textColor, fontFamily: options.fontName, fontSize: Math.max(12, (options.fontSize ?? 68) / 3),
    top: options.position === 'top' ? '18%' : options.position === 'center' ? '48%' : undefined,
    bottom: options.position === 'bottom' ? '15%' : undefined,
  } : undefined
  return <div className={'caption-style-preview style-' + style}>
    <span style={custom}>LEGENDAS <b style={custom ? { color: options.highlightColor } : undefined}>DINÂMICAS</b></span>
  </div>
}

export default function NewCutForm({ project, busy, run, onCreated: refresh, onMessage: setMessage, onError: setError }: {
  project: Project; busy: boolean; run: (action: () => Promise<void>) => Promise<void>; onCreated: () => Promise<void>
  onMessage: (text: string) => void; onError: (text: string) => void
}) {
  const path = '/projects/' + project.id
  const [captionStyle, setCaptionStyle] = useState<CaptionStyle>('karaoke')
  const [captionOptions, setCaptionOptions] = useState(defaultCaptionOptions)
  const [appearance, setAppearance] = useState(classicAppearance)

  async function createClip(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    const caption = { subtitlesEnabled: true, captionStyle, captionStyleOptions: captionStyle === 'custom' ? captionOptions : null,
      appearance: chosenAppearance(appearance) ?? null }
    await run(async () => {
      const batch = String(data.get('batch') ?? '').trim()
      if (batch) {
        const clips = batch.split(/\r?\n/).filter(line => line.trim()).map((line, index) => {
          const [start, end, ...title] = line.split('|').map(value => value.trim())
          if (!start || !end || !Number.isFinite(Number(start)) || !Number.isFinite(Number(end)))
            throw new Error('Linha ' + (index + 1) + ' inválida. Use início | fim | título opcional.')
          return { title: title.join(' | ') || null, startSeconds: Number(start), endSeconds: Number(end), ...caption }
        })
        const result = await request<{ clips: unknown[]; failures: unknown[] }>(path + '/clips/batch', json({ clips }))
        setMessage(clipCount(result.clips.length) + (result.clips.length === 1 ? ' enviado' : ' enviados') + ' para renderização.')
        if (result.failures.length) setError(clipCount(result.failures.length) + (result.failures.length === 1 ? ' do lote não pôde ser criado.' : ' do lote não puderam ser criados.'))
      } else {
        await request(path + '/clips', json({
          title: data.get('title') || null, startSeconds: Number(data.get('start')), endSeconds: Number(data.get('end')), ...caption,
        }))
        setMessage('Corte criado e enviado para renderização.')
      }
      form.reset()
      await refresh()
    })
  }

  return <section className="card clip-form" id="editing-cut" tabIndex={-1} aria-labelledby="editing-cut-title">
    <div><h2 id="editing-cut-title">Novo corte</h2><p>Cortes criados entram na fila de renderização local.</p></div>
    <form onSubmit={createClip}>
      <label>Título opcional<input name="title" placeholder="Gerado pela transcrição quando vazio" /></label>
      {/* Milliseconds, as the batch and the editor of the cut take them: FFmpeg receives three decimals. */}
      <label>Início (segundos)<input name="start" type="number" min="0" max={project.durationSeconds} step="0.001" defaultValue="0" required /></label>
      <label>Fim (segundos)<input name="end" type="number" min="0.1" max={project.durationSeconds} step="0.001" defaultValue={Math.floor(Math.min(60, project.durationSeconds) * 10) / 10} required /></label>
      <label>Layout da legenda<select value={captionStyle} onChange={event => setCaptionStyle(event.target.value as CaptionStyle)}>
        {(Object.keys(captionStyles) as CaptionStyle[]).map(style => <option key={style} value={style}>{captionStyles[style]}</option>)}
      </select></label>
      <div className="caption-preset-preview"><CaptionStylePreview style={captionStyle} options={captionOptions} /><small>Prévia do layout selecionado</small></div>
      {captionStyle === 'custom' && <div className="caption-custom-options">
        <label>Fonte<input value={captionOptions.fontName} maxLength={60} onChange={event => setCaptionOptions(value => ({ ...value, fontName: event.target.value }))} /></label>
        <label>Texto<input type="color" value={captionOptions.textColor} onChange={event => setCaptionOptions(value => ({ ...value, textColor: event.target.value }))} /></label>
        <label>Destaque<input type="color" value={captionOptions.highlightColor} onChange={event => setCaptionOptions(value => ({ ...value, highlightColor: event.target.value }))} /></label>
        <label>Tamanho<input type="number" min="32" max="100" value={captionOptions.fontSize} onChange={event => setCaptionOptions(value => ({ ...value, fontSize: Number(event.target.value) }))} /></label>
        <label>Posição<select value={captionOptions.position} onChange={event => setCaptionOptions(value => ({ ...value, position: event.target.value as CaptionStyleOptions['position'] }))}>
          <option value="top">Topo</option><option value="center">Centro</option><option value="bottom">Inferior</option>
        </select></label>
      </div>}
      <ClipAppearanceFields value={appearance} onChange={setAppearance} />
      <label className="batch-input">Criar em lote <small>Uma linha por corte: início | fim | título opcional</small>
        <textarea name="batch" rows={4} placeholder={'0 | 28 | Abertura\n42.5 | 75 | Virada'} />
      </label>
      <span className="automatic-features">Legendas animadas com destaque de palavras</span>
      <button className="primary" disabled={busy}>Criar e renderizar</button>
    </form>
  </section>
}
