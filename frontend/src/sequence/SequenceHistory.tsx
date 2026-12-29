import type { RevisionInfo } from './base/sequenceAssembly'
import { revisionLink } from './sequenceVersions'

/** Every version ever saved, the newest where the API puts it. */
export default function SequenceHistory({ projectId, versions, viewed, current, busy, onSelect }: {
  projectId: string; versions: RevisionInfo[]; viewed: string; current: string | null; busy: boolean; onSelect: (id: string) => void
}) {
  const numberOf = (id: string) => versions.find(version => version.id === id)?.number ?? '—'
  return <div className="sequence-history">
    {versions.length > 0 && viewed !== current && <a href={revisionLink(projectId)}>Abrir a versão atual</a>}
    <ol aria-label="Versões gravadas">
      {versions.map(version => <li key={version.id}>
        <a href={revisionLink(projectId, version.id)} aria-current={version.id === viewed ? 'true' : undefined}>v{version.number} · {version.name}</a>
        <small>{version.restoredFromRevisionId ? `Volta à v${numberOf(version.restoredFromRevisionId)}`
          : version.parentRevisionId ? `Veio da v${numberOf(version.parentRevisionId)}` : 'A primeira'}</small>
        {version.id === current ? <span className="sequence-current">Atual</span> :
          <button type="button" className="mini-button" disabled={busy} aria-label={`Voltar à versão ${version.number}`} onClick={() => onSelect(version.id)}>Voltar a esta</button>}
      </li>)}
    </ol>
    {!versions.length && <p>Nada gravado ainda.</p>}
  </div>
}
