import { Fragment } from 'react'
import { seconds } from './adApi'
import type { VerticalAdDetail, VerticalAdFrame, VerticalAdSource, VerticalAdTake } from './adApi'
import { Technical } from './AdParts'

const decimal = (value: number | null | undefined, digits = 2) => value == null ? '—' : value.toLocaleString('pt-BR', { maximumFractionDigits: digits })

/** In the take text, `|` breaks a caption group and `*` marks the keyword shown in the pill. */
function CaptionText({ text }: { text: string | null }) {
  if (!text) return <span className="ad-muted">sem legenda</span>
  return <span className="ad-caption">{text.split('|').map((group, groupIndex) => <span key={groupIndex}>
    {group.split(/(\*[^\s|*]+)/).filter(Boolean).map((part, index) => part.startsWith('*') ? <strong key={index}>{part.slice(1)}</strong> : <Fragment key={index}>{part}</Fragment>)}
  </span>)}</span>
}

function framing(take: VerticalAdTake, global: VerticalAdFrame | null | undefined) {
  // The API already sends the effective framing; the global frame only fills fields it left out.
  const frame = { ...(global ?? {}), ...Object.fromEntries(Object.entries(take.frame ?? {}).filter(([, value]) => value != null)) } as VerticalAdFrame
  const parts = [
    frame.scale != null && `escala ${decimal(frame.scale)}×`,
    (frame.cropX != null || frame.cropY != null) && `recorte ${decimal(frame.cropX, 0)}, ${decimal(frame.cropY, 0)}`,
    frame.face && `rosto ${frame.face[0]}, ${frame.face[1]}`,
  ].filter(Boolean)
  return parts.length ? parts.join(' · ') : '—'
}

const sourceOf = (ad: VerticalAdDetail, take: VerticalAdTake) => ad.sources.find(source => source.id === take.source) ?? (ad.sources.length === 1 ? ad.sources[0] : undefined)
/** A source the API refuses to look for (a network path) is not reported as missing. */
const situation = (source: VerticalAdSource) => source.verified === false ? 'não deu para conferir' : source.exists ? 'encontrada' : 'não encontrada'

export function TakesShelf({ ad, chosen, onChoose }: { ad: VerticalAdDetail; chosen: string; onChoose: (take: VerticalAdTake) => void }) {
  const missing = ad.sources.filter(source => !source.exists && source.verified !== false)
  const spoken = ad.takes.reduce((sum, take) => sum + Math.max(0, take.end - take.start), 0)
  return <>
    {missing.length > 0 && <p role="alert">{missing.length === 1 ? 'Uma gravação não foi encontrada' : `${missing.length} gravações não foram encontradas`}. O vídeo só pode ser montado de novo quando o arquivo voltar ao lugar.</p>}
    <h3>{ad.takes.length === 1 ? '1 trecho' : `${ad.takes.length} trechos`} <small>{seconds(spoken)} de gravação</small></h3>
    {!ad.takes.length ? <p>O plano deste anúncio ainda não tem trechos.</p> : <ol className="ad-list" aria-label="Trechos">{ad.takes.map(take => <li key={take.id}>
      <button type="button" aria-current={take.id === chosen ? 'true' : undefined} onClick={() => onChoose(take)}>
        <small><b>{take.id}</b> {seconds(take.end - take.start)}{take.out != null && ` · no vídeo em ${seconds(take.out)}`}</small>
        <CaptionText text={take.text} />
      </button></li>)}</ol>}
    <h3>Gravações</h3>
    {!ad.sources.length ? <p>O plano não diz de que gravação os trechos saem.</p> : <ul className="ad-list" aria-label="Gravações">{ad.sources.map(source => <li key={source.id} className="ad-source">
      <small><b>{source.id}</b> <span data-bad={(source.verified !== false && !source.exists) || undefined}>{situation(source)}</span></small>
      <span>{source.file.split(/[\\/]/).pop()}</span>
      <small>Usada em: {ad.takes.filter(take => sourceOf(ad, take)?.id === source.id).map(take => take.id).join(', ') || 'nenhum trecho'}</small>
    </li>)}</ul>}
  </>
}

export function TakesOptions({ ad, chosen }: { ad: VerticalAdDetail; chosen: string }) {
  const take = ad.takes.find(entry => entry.id === chosen)
  const source = take && sourceOf(ad, take)
  return <>
    {!take ? <p>Escolha um trecho na lista ou na linha do tempo.</p> : <>
      <h3>Trecho {take.id}</h3>
      <CaptionText text={take.text} />
      <dl className="ad-facts">
        <div><dt>Gravação</dt><dd>{source ? <>{source.id}{!source.exists && ` (${situation(source)})`}</> : take.source ?? '—'}</dd></div>
        <div><dt>Começa na gravação</dt><dd>{seconds(take.start)}</dd></div>
        <div><dt>Termina na gravação</dt><dd>{seconds(take.end)}</dd></div>
        <div><dt>Duração</dt><dd>{seconds(take.end - take.start)}</dd></div>
        <div><dt>No vídeo</dt><dd>{take.out != null && take.outEnd != null ? `${seconds(take.out)} a ${seconds(take.outEnd)}` : 'ainda não montado'}</dd></div>
        <div><dt>Aproximação</dt><dd>{take.zoom == null ? '—' : `${decimal(take.zoom)}×`}</dd></div>
        <div><dt>Enquadramento</dt><dd>{take.frameOverride ? 'próprio deste trecho' : 'o mesmo do anúncio'}</dd></div>
      </dl>
      <p className="ad-muted">Para mudar este trecho, peça ao agente.</p>
    </>}
    <Technical>
      {take && <p>Enquadramento: {framing(take, ad.frame)}</p>}
      <p>{ad.version >= 2 ? 'Cada trecho escolhe a sua gravação, que é posta em 1080 px de largura antes da escala e do recorte.' : 'Todos os trechos saem de uma gravação só, e a escala parte do tamanho original dela.'}</p>
      {ad.sources.map(entry => <p key={entry.id}>{entry.id}: <code>{entry.file}</code>{entry.unverifiedReason && ` (${entry.unverifiedReason})`}</p>)}
    </Technical>
  </>
}
