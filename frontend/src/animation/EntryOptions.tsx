import type { CatalogEntry } from '@clipforge/animation'
import type { FrameFormat } from '../shared/frameFormats'
import { groupEntries } from './documentFormat'
import { entryKey } from './documentModel'

const screens = { vertical: 'tela em pé', horizontal: 'tela deitada' }
const onlyOther = { vertical: 'só na tela deitada', horizontal: 'só na tela em pé' }

type Props = { entries: readonly CatalogEntry[]; format: FrameFormat }

const label = (entry: CatalogEntry) => entry.name + ' · ' + entryKey(entry)

/**
 * The options of a list of templates or elements. What has no arrangement for the screen of the animation stays in the
 * list, disabled, under the reason: it exists, and it is not a fault of the document.
 */
export function EntryOptions({ entries, format }: Props) {
  const { available, olderVersion, otherScreen } = groupEntries(entries, format)
  const disabled = (reason: string, list: CatalogEntry[]) => list.length > 0 && <optgroup label={reason}>
    {list.map(entry => <option key={entryKey(entry)} value={entryKey(entry)} disabled>{label(entry)}</option>)}
  </optgroup>
  return <>
    {available.map(entry => <option key={entryKey(entry)} value={entryKey(entry)}>{label(entry)}</option>)}
    {disabled('Indisponível: ' + onlyOther[format.name], otherScreen)}
    {disabled('Versão antiga, ' + onlyOther[format.name], olderVersion)}
  </>
}

/** The same reason outside the list, which a phone shows closed. Nothing when every entry can be used. */
export function UnavailableNote({ entries, format, one, many }: Props & { one: string; many: string }) {
  const { available, otherScreen } = groupEntries(entries, format)
  // By id: two versions of one element are one thing for who reads.
  const count = new Set(otherScreen.map(entry => entry.id)).size
  if (!count) return null
  return <span className="animation-muted">
    {count} {count === 1 ? one + ' aparece desativado: ainda não foi desenhado' : many + ' aparecem desativados: ainda não foram desenhados'} para a {screens[format.name]}.
    {available.length === 0 && ' Nenhum pode ser usado nesta animação por enquanto.'}
  </span>
}
