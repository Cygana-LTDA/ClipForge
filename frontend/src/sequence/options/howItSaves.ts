import type { Operation } from '../base/sequenceAssembly'

/**
 * How the form of an operation is saved (docs/index.html#palco-editado).
 * `live`: a setting of something that is there. The stage follows the hand, and letting go saves it.
 * `tried`: it does something new each time. The stage shows what it would do, and the button does it at once.
 * `at once`: the same, for what has nothing to show before.
 * `list`: exact times, which are put together and saved as one version by «Aplicar». The timeline does the same by hand, at once.
 */
export type Way = 'live' | 'tried' | 'at once' | 'list'
const ways: Partial<Record<Operation['op'], Way>> = {
  'finish-video': 'live', 'finish-audio': 'live', 'finish-text': 'live', 'mix-track': 'live', 'put-title': 'live', 'put-caption': 'live', 'layout-caption': 'live',
  captions: 'live', fade: 'live', route: 'live', zoom: 'tried', 'word-captions': 'tried', 'delete-title': 'at once', 'delete-caption': 'at once', 'add-track': 'at once',
}
export const howItSaves = (op: Operation['op']): Way => ways[op] ?? 'list'
