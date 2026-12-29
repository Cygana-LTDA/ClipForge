import type { RevisionInfo } from './base/sequenceAssembly'
import { revisionLink } from './sequenceVersions'

/** Every version ever saved, the newest where the API puts it. The ones that only went back and forth are folded: what was edited is what is looked for here. */
export default function SequenceHistory({ projectId, versions, viewed, current, busy, onSelect }: {
  projectId: string; versions: RevisionInfo[]; viewed: string; current: string | null; busy: boolean; onSelect: (id: string) => void
}) {
  const numberOf = (id: string) => versions.find(version => version.id === id)?.number ?? '—'
  const line = (version: RevisionInfo) => <li key={version.id}>
    <a href={revisionLink(projectId, version.id)} aria-current={version.id === viewed ? 'true' : undefined}>v{version.number} · {version.name}</a>
    <small>{version.restoredFromRevisionId ? `Volta à v${numberOf(version.restoredFromRevisionId)}`
      : version.parentRevisionId ? `Veio da v${numberOf(version.parentRevisionId)}` : 'A primeira'}</small>
    {version.id === current ? <span className="sequence-current">Atual</span> :
      <button type="button" className="mini-button" disabled={busy} aria-label={`Voltar à versão ${version.number}`} onClick={() => onSelect(version.id)}>Voltar a esta</button>}
  </li>
  return <div className="sequence-history">
    {versions.length > 0 && viewed !== current && <a href={revisionLink(projectId)}>Abrir a versão atual</a>}
    <ol aria-label="Versões gravadas">
      {grouped(versions).map(group => !group[0].restoredFromRevisionId ? line(group[0]) :
        // The oldest of the group is always in it, however many come after.
        <li key={group.at(-1)!.id} className="sequence-restored">
          <details open={viewed !== current && group.some(({ id }) => id === viewed)}>
            <summary>Desfazer e refazer · {group.length === 1 ? '1 versão' : `${group.length} versões`}{group[0].id === current && <span className="sequence-current">Atual: {group[0].name}</span>}</summary>
            <ol>{group.map(line)}</ol>
          </details>
        </li>)}
    </ol>
    {!versions.length && <p>Nada gravado ainda.</p>}
  </div>
}

/** Versions in a row that undo and redo made are together; any other one is alone. */
function grouped(versions: RevisionInfo[]) {
  const groups: RevisionInfo[][] = []
  for (const version of versions) {
    const last = groups.at(-1)
    if (version.restoredFromRevisionId && last?.[0].restoredFromRevisionId) last.push(version)
    else groups.push([version])
  }
  return groups
}
