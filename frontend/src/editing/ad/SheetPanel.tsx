import { verticalAdPreviewUrl } from './adApi'
import type { VerticalAdDetail } from './adApi'
import { Trouble } from './AdParts'
import AgentCommand from './AgentCommand'
import type { Sheet } from './useSheet'

/** The sheet of frames, in the place of the video. */
export function SheetView({ ad, sheet: { state, readAgain } }: { ad: VerticalAdDetail; sheet: Sheet }) {
  if (state.status === 'loading') return <p role="status">Abrindo a folha de quadros…</p>
  if (state.status === 'error') return <Trouble said={state.said} onAgain={readAgain} />
  if (state.status === 'missing') return <p>Este anúncio ainda não tem folha de quadros.</p>
  return <div className="ad-sheet" tabIndex={0} role="group" aria-label="Folha de quadros"><img src={state.url} alt={`Quadros do anúncio ${ad.title}, do começo ao fim`} /></div>
}

export function SheetShelf() {
  return <p>A folha mostra quadros do anúncio inteiro de uma vez. Com ela você confere enquadramento e legendas antes mesmo de o vídeo ficar pronto.</p>
}

export function SheetOptions({ ad, sheet: { state, reading, readAgain } }: { ad: VerticalAdDetail; sheet: Sheet }) {
  return <>
    <h3>Folha de quadros</h3>
    {state.status === 'ready' && <><a href={verticalAdPreviewUrl(ad.slug)} target="_blank" rel="noreferrer">Abrir em tamanho real</a>
      <p className="ad-muted">{(state.size / 1024 / 1024).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} MB</p></>}
    {state.status === 'missing' && <><p>Peça ao agente: «faça a folha de quadros deste anúncio».</p><AgentCommand ad={ad} of="sheet" /></>}
    <button type="button" className="secondary" aria-disabled={reading || undefined} onClick={() => { if (!reading) readAgain() }}>Atualizar folha</button>
  </>
}
