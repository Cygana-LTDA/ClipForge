import { Fragment } from 'react'
import { seconds } from './verticalAdsApi'
import type { VerticalAdDetail, VerticalAdFrame, VerticalAdTake } from './verticalAdsApi'

const decimal = (value: number | null | undefined, digits = 2) =>
  value == null ? '—' : value.toLocaleString('pt-BR', { maximumFractionDigits: digits })

/** In the take text, `|` breaks a caption group and `*` marks the keyword shown in the pill. */
function CaptionText({ text }: { text: string | null }) {
  if (!text) return <span className="va-muted">sem texto</span>
  return <span className="va-caption">{text.split('|').map((group, groupIndex) => <span key={groupIndex} className="va-caption-group">
    {group.split(/(\*[^\s|*]+)/).filter(Boolean).map((part, index) => part.startsWith('*')
      ? <strong key={index}>{part.slice(1)}</strong> : <Fragment key={index}>{part}</Fragment>)}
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

export default function VerticalAdTakes({ ad }: { ad: VerticalAdDetail }) {
  // An unverified source (UNC/device path the API refuses to probe) is not reported as missing.
  const missing = ad.sources.filter(source => !source.exists && source.verified !== false)
  const sourceOf = (take: VerticalAdTake) => ad.sources.find(source => source.id === take.source) ?? (ad.sources.length === 1 ? ad.sources[0] : undefined)
  const total = ad.takes.reduce((sum, take) => sum + Math.max(0, take.end - take.start), 0)

  return <div className="va-section">
    <div className="production-media-heading">
      <h2>Trechos e fontes</h2>
      <p className="va-muted">{ad.takes.length} trechos · {seconds(total)} de fala · edit v{ad.version}</p>
    </div>
    <p className="va-note">{ad.version >= 2
      ? 'No edit v2 cada trecho escolhe sua fonte, e cada fonte é normalizada para 1080 px de largura antes da escala e do recorte.'
      : 'No edit v1 todos os trechos saem de uma única fonte, e a escala é relativa ao bruto decodificado.'}
      {' '}Início e fim estão em segundos do bruto; “No vídeo” é a posição no MP4 entregue. Para mudar trechos, edite o <code>edit.json</code> e renderize pela Skill.</p>
    {missing.length > 0 && <p className="production-feedback is-error" role="alert">
      {missing.length === 1 ? 'Uma fonte está ausente' : `${missing.length} fontes estão ausentes`}: o build pela Skill vai falhar até o arquivo voltar ao lugar.</p>}
    <h3 className="va-subheading">Fontes</h3>
    {ad.sources.length === 0 ? <p className="production-empty">O edit não declara fontes.</p>
      : <div className="va-table-scroll"><table className="va-table">
        <thead><tr><th scope="col">Fonte</th><th scope="col">Arquivo</th><th scope="col">Situação</th><th scope="col">Trechos</th></tr></thead>
        <tbody>{ad.sources.map(source => <tr key={source.id}>
          <th scope="row">{source.id}</th>
          <td><code className="va-path">{source.file}</code></td>
          <td>{source.verified === false
            ? <span className="va-flag" data-on="warn" title={source.unverifiedReason ?? undefined}>Não verificado{source.unverifiedReason ? `: ${source.unverifiedReason}` : ''}</span>
            : <span className="va-flag" data-on={source.exists}>{source.exists ? 'Encontrado' : 'Arquivo ausente'}</span>}</td>
          <td>{ad.takes.filter(take => sourceOf(take)?.id === source.id).map(take => take.id).join(', ') || '—'}</td>
        </tr>)}</tbody>
      </table></div>}
    <h3 className="va-subheading">Trechos</h3>
    {ad.takes.length === 0 ? <p className="production-empty">O edit não tem trechos.</p>
      : <div className="va-table-scroll"><table className="va-table va-takes">
        <thead><tr><th scope="col">Trecho</th><th scope="col">Fonte</th><th scope="col">Início</th><th scope="col">Fim</th><th scope="col">Duração</th>
          <th scope="col">No vídeo</th><th scope="col">Zoom</th><th scope="col">Texto</th><th scope="col">Enquadramento efetivo</th></tr></thead>
        <tbody>{ad.takes.map(take => {
          const source = sourceOf(take)
          return <tr key={take.id}>
            <th scope="row">{take.id}</th>
            <td>{source ? <>{source.id}{!source.exists && <span className="va-flag va-block" data-on={source.verified === false ? 'warn' : 'false'}>{source.verified === false ? 'não verificado' : 'ausente'}</span>}</> : take.source ?? '—'}</td>
            <td className="va-num">{seconds(take.start)}</td><td className="va-num">{seconds(take.end)}</td>
            <td className="va-num">{seconds(take.end - take.start)}</td>
            <td className="va-num">{take.out != null && take.outEnd != null ? `${seconds(take.out)} → ${seconds(take.outEnd)}` : '—'}</td>
            <td className="va-num">{take.zoom == null ? '—' : `${decimal(take.zoom)}×`}</td>
            <td><CaptionText text={take.text} /></td>
            <td>{framing(take, ad.frame)}{take.frameOverride && <span className="va-flag va-block" data-on="warn">próprio do trecho</span>}</td>
          </tr>
        })}</tbody>
      </table></div>}
  </div>
}
