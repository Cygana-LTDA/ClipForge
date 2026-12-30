import { useRef, useState } from 'react'
import { importLut, retireLut } from './sequenceColorApi'
import type { ColorLut } from './sequenceColorApi'
import { useAct } from './useAct'
import type { ColorLibraryState } from './useColorLibrary'
import { choiceName, controlName } from './sequenceColor'
import type { ColorCapabilities, ColorLayer, Grade } from './sequenceColor'

type Props = {
  library: ColorLibraryState; grade: Grade; known: ColorCapabilities
  /** The colour of the whole sequence takes no conversion: that is of each segment. */
  whole: boolean; maxFileBytes: number
  onUse: (layer: Omit<ColorLayer, 'id'>) => void
}

/** The files of colour of other programs that this computer keeps for every video (docs/index.html#cor-tela). */
export default function ColorFiles({ library, known, whole, maxFileBytes, onUse, grade }: Props) {
  const { busy, act, say, tell } = useAct(library.reload)
  const [importing, setImporting] = useState(false)
  if (!known.types.lut) return null
  const full = grade.layers.length >= known.maxLayers
  const use = (lut: ColorLut) => {
    onUse({ type: 'lut', options: { table: lut.sha256, role: lut.role, expects: lut.expects, produces: lut.produces }, name: lut.title.slice(0, known.maxLayerName).trim() })
    tell(`«${lut.title}» entrou na cor.`)
  }
  return <section className="color-shelf" aria-label="Arquivos de cor">
    <p className="color-note">Uma cor feita em outro programa, num arquivo .cube.</p>
    {!importing && <button type="button" className="secondary" onClick={() => setImporting(true)}>Importar um arquivo .cube</button>}
    {importing && <ImportForm known={known} busy={busy} maxFileBytes={maxFileBytes} onCancel={() => setImporting(false)} onImport={async (file, answers) => {
      const done = await act(async () => { const lut = await importLut(file, answers); return [`«${lut.title}» importado.`, ...lut.notes].join(' ') })
      if (done) setImporting(false)
    }} />}
    {say}
    {library.luts && !library.luts.length && !importing && <p className="color-note">Nenhum arquivo importado ainda.</p>}
    <ul>{library.luts?.map(lut => {
      const reason = whole && lut.role === 'technical' ? 'Este arquivo converte a gravação, e isso se faz em cada trecho.' : full ? `São no máximo ${known.maxLayers} ajustes.` : null
      return <li key={lut.sha256}>
        <strong>{lut.title}</strong>
        <small>{controlName(lut.role)} · espera {controlName(lut.expects)} e entrega {controlName(lut.produces)}</small>
        <small>De {lut.creator} · {lut.license} · {lut.fileName}</small>
        {reason && <p className="color-note">{reason}</p>}
        <div className="color-row">
          <button type="button" className="mini-button" disabled={Boolean(reason)} aria-label={`Usar «${lut.title}»`} onClick={() => use(lut)}>Usar</button>
          <button type="button" className="mini-button" disabled={busy} aria-label={`Retirar «${lut.title}» da lista`} onClick={() => {
            if (window.confirm(`Retirar «${lut.title}» da lista? O arquivo fica guardado, e os vídeos que a usam não mudam.`)) void act(async () => { await retireLut(lut.sha256); return `«${lut.title}» retirado da lista.` })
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
  const spaces = (choices: string[] | null) => [...(choices ?? [])].sort((a, b) => Number(b === 'unknown') - Number(a === 'unknown')).map(choice => <option key={choice} value={choice}>{choiceName(choice)}</option>)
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
    <fieldset><legend>Para que ele serve</legend>
      {(role.choices ?? []).map(choice => <label key={choice} className="assembly-check"><input type="radio" name="role" value={choice} required /><span>{choiceName(choice)}</span></label>)}
    </fieldset>
    <label>Que cor ele espera receber<select name="expects" required defaultValue=""><option value="" disabled>Escolha…</option>{spaces(expects.choices)}</select></label>
    <label>Que cor ele entrega<select name="produces" required defaultValue=""><option value="" disabled>Escolha…</option>{spaces(produces.choices)}</select></label>
    <p className="color-note">Costuma estar no nome do arquivo ou na página de onde ele veio. Se não souber, escolha «Não sei».</p>
    <details><summary>Endereço e restrições (opcional)</summary>
      <label>Página de onde veio<input type="url" name="sourceUrl" maxLength={2048} /></label>
      <label>O que a licença proíbe<input name="restrictions" maxLength={300} /></label></details>
    <label className="assembly-check"><input type="checkbox" name="authorized" required /><span>Tenho autorização para usar este arquivo nos meus vídeos</span></label>
    {problem && <p className="color-bad" role="alert">{problem}</p>}
    <div className="color-row"><button type="submit" className="primary" disabled={busy}>{busy ? 'Importando…' : 'Importar'}</button>
      <button type="button" className="secondary" disabled={busy} onClick={onCancel}>Cancelar</button></div>
  </form>
}
