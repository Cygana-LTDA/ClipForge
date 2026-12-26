import { useRef, useState } from 'react'
import { importLut, putStyle, reasonOf, retireLut, retireStyle } from './sequenceColorApi'
import type { ColorLut, ColorStyle } from './sequenceColorApi'
import type { ColorLibraryState } from './useColorLibrary'
import { applyStyle, controlName, effectNames, isConversion, isOnEffect, layerTitle, styleOf } from './sequenceColor'
import type { ColorCapabilities, ColorLayer, Grade } from './sequenceColor'
import { placedLayers } from './sequenceColorMask'

type Props = {
  library: ColorLibraryState; grade: Grade; known: ColorCapabilities; offset: number
  /** The colour of the whole sequence takes no conversion: that is of each segment. */
  whole: boolean; maxStyleName: number; maxFileBytes: number
  onApply: (grade: Grade) => void; onUse: (layer: Omit<ColorLayer, 'id'>) => void
}

/** What the person keeps on this computer for every video (docs/index.html#cor-tela): saved styles and imported tables. */
export default function ColorLibrary(props: Props) {
  const { library } = props
  return <>
    {library.error && <div className="color-refusal" role="alert"><p>{library.error}</p><button type="button" className="mini-button" onClick={() => void library.reload()}>Tentar de novo</button></div>}
    <Styles {...props} />
    <Luts {...props} />
  </>
}

/** One request at a time, with its answer in words. */
function useAct(reload: () => Promise<void>) {
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState<{ text: string; bad: boolean }>({ text: '', bad: false })
  async function act(run: () => Promise<string>): Promise<boolean> {
    setBusy(true)
    setNote({ text: '', bad: false })
    try {
      const text = await run()
      await reload()
      setNote({ text, bad: false })
      return true
    } catch (reason) {
      setNote({ text: reasonOf(reason), bad: true })
      return false
    } finally { setBusy(false) }
  }
  const say = note.text && <p className={note.bad ? 'color-bad' : 'color-note'} role={note.bad ? 'alert' : 'status'}>{note.text}</p>
  return { busy, act, say, tell: (text: string, bad = false) => setNote({ text, bad }) }
}

function Styles({ library, grade, known, offset, whole, maxStyleName, onApply }: Props) {
  const [name, setName] = useState('')
  const [converting, setConverting] = useState(false)
  const [renaming, setRenaming] = useState<{ id: string; name: string } | null>(null)
  const { busy, act, say, tell } = useAct(library.reload)
  const hasConversion = grade.layers.some(layer => isConversion(layer, known))
  const save = () => act(async () => {
    const style = styleOf(grade, offset, converting && hasConversion, known)
    if (typeof style === 'string') throw new Error(style)
    await putStyle(crypto.randomUUID(), { name: name.trim(), grade: style })
    setName('')
    return `«${name.trim()}» guardado.`
  })
  const apply = (style: ColorStyle, how: 'add' | 'replace') => {
    const next = applyStyle(grade, style.grade, how, offset, known)
    if (typeof next === 'string') { tell(next, true); return }
    onApply(next)
    tell(`«${style.name}» aplicado: as camadas dele foram copiadas para cá.${placedLayers(style.grade).length ? ' Ele traz máscara: confira se ela caiu no lugar certo da imagem.' : ''}`)
  }
  const rename = () => act(async () => {
    await putStyle(renaming!.id, { name: renaming!.name.trim() })
    setRenaming(null)
    return 'Nome trocado.'
  })
  /** Why this one cannot be used here, or null. */
  const refusal = (style: ColorStyle) => {
    if (style.missingTables.length) {
      const names = style.grade.layers.filter(layer => style.missingTables.includes(layer.options?.table ?? '')).map(layer => `«${layerTitle(layer)}»`)
      return `Falta neste computador a LUT ${[...new Set(names)].join(', ')}. Importe o arquivo dela de novo, aqui embaixo, para usar este estilo.`
    }
    if (!whole) return null
    return style.grade.layers.some(layer => isConversion(layer, known)) ? 'Este estilo converte a gravação, e isso se faz em cada trecho.' :
      style.grade.layers.some(({ mask }) => mask) ? 'Este estilo tem máscara, que age numa parte da imagem. O lugar muda de um trecho para outro, então aplique dentro de cada trecho.' : null
  }
  return <section className="color-shelf" aria-label="Estilos salvos">
    <h3>Estilos salvos</h3>
    <p className="color-note">Aplicar copia as camadas para este ajuste. Mudar ou retirar o estilo depois não muda nenhum vídeo.</p>
    <form className="color-save" onSubmit={event => { event.preventDefault(); void save() }}>
      <label>Guardar o ajuste atual com o nome<input value={name} maxLength={maxStyleName} required onChange={event => setName(event.target.value)} /></label>
      <button type="submit" className="secondary" disabled={busy || !name.trim()}>Guardar</button>
      {hasConversion && <label className="assembly-check"><input type="checkbox" checked={converting} onChange={event => setConverting(event.target.checked)} />
        <span>Guardar também a conversão da gravação<small> (só serve para gravações do mesmo tipo)</small></span></label>}
    </form>
    {say}
    {library.styles && !library.styles.length && <p className="color-note">Nenhum estilo guardado ainda.</p>}
    <ul>{library.styles?.map(style => {
      const reason = refusal(style)
      return <li key={style.id}>
        {renaming?.id === style.id ? <form className="color-save" onSubmit={event => { event.preventDefault(); void rename() }}>
          <label>Novo nome<input autoFocus value={renaming.name} maxLength={maxStyleName} required onChange={event => setRenaming({ ...renaming, name: event.target.value })} /></label>
          <button type="submit" className="secondary" disabled={busy || !renaming.name.trim()}>Trocar</button>
          <button type="button" className="mini-button" onClick={() => setRenaming(null)}>Cancelar</button></form>
          : <strong>{style.name}</strong>}
        <small>{[...style.grade.layers.map(layerTitle), ...(['halation', 'grain'] as const).filter(name => isOnEffect(style.grade, name)).map(name => effectNames[name].title)].join(', ')}</small>
        {reason && <p className="color-bad">{reason}</p>}
        <div className="color-row">
          <button type="button" className="mini-button" disabled={Boolean(reason)} aria-label={`Somar «${style.name}» às camadas`} title="As camadas que já existem ficam" onClick={() => apply(style, 'add')}>Somar às camadas</button>
          <button type="button" className="mini-button" disabled={Boolean(reason)} aria-label={`Trocar as camadas por «${style.name}»`} title="Tira as camadas que existem. A conversão da gravação fica" onClick={() => apply(style, 'replace')}>Trocar as camadas</button>
          <button type="button" className="mini-button" disabled={busy} aria-label={`Renomear «${style.name}»`} onClick={() => setRenaming({ id: style.id, name: style.name })}>Renomear</button>
          <button type="button" className="mini-button" disabled={busy} aria-label={`Retirar «${style.name}»`} onClick={() => {
            if (window.confirm(`Retirar o estilo «${style.name}» da lista? Os vídeos que já o usaram ficam como estão.`)) void act(async () => { await retireStyle(style.id); return `«${style.name}» retirado da lista.` })
          }}>Retirar</button>
        </div>
      </li>
    })}</ul>
  </section>
}

function Luts({ library, known, whole, maxFileBytes, onUse, grade }: Props) {
  const { busy, act, say, tell } = useAct(library.reload)
  const [importing, setImporting] = useState(false)
  if (!known.types.lut) return null
  const full = grade.layers.length >= known.maxLayers
  const use = (lut: ColorLut) => {
    onUse({ type: 'lut', options: { table: lut.sha256, role: lut.role, expects: lut.expects, produces: lut.produces }, name: lut.title.slice(0, known.maxLayerName).trim() })
    tell(`«${lut.title}» entrou como camada.`)
  }
  return <section className="color-shelf" aria-label="LUTs importadas">
    <h3>LUTs importadas</h3>
    <p className="color-note">Uma LUT é uma tabela de cor feita em outro programa, num arquivo .cube.</p>
    {!importing && <button type="button" className="secondary" onClick={() => setImporting(true)}>Importar um arquivo .cube</button>}
    {importing && <ImportForm known={known} busy={busy} maxFileBytes={maxFileBytes} onCancel={() => setImporting(false)} onImport={async (file, answers) => {
      const done = await act(async () => { const lut = await importLut(file, answers); return [`«${lut.title}» importada.`, ...lut.notes].join(' ') })
      if (done) setImporting(false)
    }} />}
    {say}
    {library.luts && !library.luts.length && !importing && <p className="color-note">Nenhuma LUT importada ainda.</p>}
    <ul>{library.luts?.map(lut => {
      const reason = whole && lut.role === 'technical' ? 'Uma LUT técnica converte a gravação, e isso se faz em cada trecho.' : full ? `São no máximo ${known.maxLayers} camadas.` : null
      return <li key={lut.sha256}>
        <strong>{lut.title}</strong>
        <small>{controlName(lut.role)} · espera {controlName(lut.expects)} e entrega {controlName(lut.produces)}</small>
        <small>De {lut.creator} · {lut.license} · {lut.fileName}</small>
        {reason && <p className="color-note">{reason}</p>}
        <div className="color-row">
          <button type="button" className="mini-button" disabled={Boolean(reason)} aria-label={`Usar a LUT «${lut.title}»`} onClick={() => use(lut)}>Usar como camada</button>
          <button type="button" className="mini-button" disabled={busy} aria-label={`Retirar a LUT «${lut.title}» da lista`} onClick={() => {
            if (window.confirm(`Retirar a LUT «${lut.title}» da lista? O arquivo fica guardado, e os vídeos que a usam não mudam.`)) void act(async () => { await retireLut(lut.sha256); return `«${lut.title}» retirada da lista.` })
          }}>Retirar da lista</button>
        </div>
      </li>
    })}</ul>
  </section>
}

/** What the file does not say and only the person knows. Nothing comes chosen, and «Não sei» is an answer. */
function ImportForm({ known, busy, maxFileBytes, onImport, onCancel }: {
  known: ColorCapabilities; busy: boolean; maxFileBytes: number; onImport: (file: File, answers: Record<string, string | boolean | null>) => Promise<void>; onCancel: () => void
}) {
  const title = useRef<HTMLInputElement>(null)
  const [problem, setProblem] = useState('')
  const { role, expects, produces } = known.types.lut.options
  const spaces = (choices: string[] | null) => [...(choices ?? [])].sort((a, b) => Number(b === 'unknown') - Number(a === 'unknown')).map(choice => <option key={choice} value={choice}>{controlName(choice)}</option>)
  return <form className="color-import" onSubmit={event => {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const text = (name: string) => String(data.get(name) ?? '').trim()
    const file = data.get('file') as File
    if (file.size > maxFileBytes) { setProblem(`O arquivo tem mais de ${Math.floor(maxFileBytes / 2 ** 20)} MB, o limite daqui.`); return }
    setProblem('')
    void onImport(file, {
      title: text('title'), creator: text('creator'), license: text('license'), authorization: text('authorization'), authorized: data.has('authorized'),
      sourceUrl: text('sourceUrl') || null, restrictions: text('restrictions') || null, accessedAt: new Date().toISOString().slice(0, 10),
      role: text('role'), expects: text('expects'), produces: text('produces'),
    })
  }}>
    <label>Arquivo<input type="file" name="file" accept=".cube" required onChange={event => {
      const name = event.target.files?.[0]?.name.replace(/\.cube$/i, '').replace(/[_-]+/g, ' ').trim()
      if (name && title.current && !title.current.value) title.current.value = name
    }} /></label>
    <label>Nome<input ref={title} name="title" maxLength={200} required /></label>
    <label>Quem fez<input name="creator" maxLength={200} required placeholder="A pessoa, a loja ou a marca da câmera" /></label>
    <label>Licença<input name="license" maxLength={300} required placeholder="Ex.: comprada para uso comercial, gratuita da marca" /></label>
    <label>Por que você pode usar<input name="authorization" maxLength={300} required placeholder="Ex.: comprei em 12/03, recibo no e-mail" /></label>
    <fieldset><legend>Para que ela serve</legend>
      {(role.choices ?? []).map(choice => <label key={choice} className="assembly-check"><input type="radio" name="role" value={choice} required /><span>{controlName(choice)}</span></label>)}
    </fieldset>
    <label>Que cor ela espera receber<select name="expects" required defaultValue=""><option value="" disabled>Escolha…</option>{spaces(expects.choices)}</select></label>
    <label>Que cor ela entrega<select name="produces" required defaultValue=""><option value="" disabled>Escolha…</option>{spaces(produces.choices)}</select></label>
    <p className="color-note">Costuma estar no nome do arquivo ou na página de onde ela veio. Se não souber, escolha «Não sei».</p>
    <details><summary>Endereço e restrições (opcional)</summary>
      <label>Página de onde veio<input type="url" name="sourceUrl" maxLength={2048} /></label>
      <label>O que a licença proíbe<input name="restrictions" maxLength={300} /></label></details>
    <label className="assembly-check"><input type="checkbox" name="authorized" required /><span>Tenho autorização para usar esta LUT nos meus vídeos</span></label>
    {problem && <p className="color-bad" role="alert">{problem}</p>}
    <div className="color-row"><button type="submit" className="primary" disabled={busy}>{busy ? 'Importando…' : 'Importar'}</button>
      <button type="button" className="secondary" disabled={busy} onClick={onCancel}>Cancelar</button></div>
  </form>
}
