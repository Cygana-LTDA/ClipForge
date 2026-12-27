import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { posix } from 'node:path'
import test from 'node:test'

/**
 * The colour is a part of its own (docs/index.html#cor-codigo): what crosses the border of src/color is written here, both ways:
 * which file of the rest takes what from it, and what it takes from each module. ColorBoundaryTests.cs does the same for the API.
 * Only the imports are read.
 */
const USED_BY_THE_REST: Record<string, string> = {
  'sequence/base/sequenceAssembly.ts < color/sequenceColor': 'ColorCapabilities Grade',
  'sequence/SequenceAssemblyEditor.tsx < color/SequenceColorSection': 'SequenceColorSection',
  'sequence/finish/SequenceFinishFields.tsx < color/sequenceColor': 'oldColors videoClock',
  'sequence/base/sequenceFinishForm.ts < color/sequenceColor': 'Grade',
}
const USED_BY_THE_COLOR: Record<string, string> = {
  'sequence/base/SequenceCurveField': 'SequenceCurveField',
  'sequence/base/sequenceAssembly': 'AssemblyEntry FinishCapabilities FinishKey FinishKeys FinishParameter Operation RevisionInfo SequenceDocument SequenceRevision VideoFinish',
  'shared/DragHandle': 'BoxPlace DragHandle',
  'animation/documentHistory': 'gestureOf isTyped record redo seal startHistory undo',
  'shared/projectMedia': 'API Project RequestError isRefusal request requestResponse',
  'sequence/base/sequenceFinishForm': 'CurrentFinish currentFinish',
  'sequence/base/useSequenceScreen': 'useSequenceScreen',
  'sequence/base/sequenceReviewApi': 'ReviewJob jsonPost reviewIsActive reviewStatusText',
  'shared/navigation': 'projectPath',
  'sequence/framing/sequenceFraming': 'progress',
}

type Link = { from: string; module: string; names: string[] }

/** The imports of a file of src/, and what it exports again, with the module from src/ and without its extension. */
function links(from: string, source: string): Link[] {
  const relative = /(?:import|export)\s*(?:type\s+)?([^'"();]*?)\s*(?:from\s*)?['"](\.[^'"]*)['"]|import\(\s*['"](\.[^'"]*)['"]/g
  return [...source.matchAll(relative)].map(([, names, still, late]) => ({
    from,
    module: posix.join(posix.dirname(from), still ?? late).replace(/\.tsx?$/, ''),
    names: names?.replace(/\b(type|\w+ as)\s/g, '').match(/[\w*]+/g) ?? ['*'],
  }))
}

/** {«file < module», or the module alone when the colour asks: names} of what one side takes from the other. */
function crossing(all: Link[], fromTheColor: boolean) {
  const found: Record<string, string> = {}
  const inside = (name: string) => name.startsWith('color/')
  for (const { from, module, names } of all.filter(link => inside(link.from) === fromTheColor && inside(link.module) !== fromTheColor)) {
    const key = fromTheColor ? module : `${from} < ${module}`
    found[key] = [...new Set([...(found[key]?.split(' ') ?? []), ...names])].sort().join(' ')
  }
  return found
}

const pairs = (list: Record<string, string>) => Object.entries(list).flatMap(([module, names]) => names.split(' ').map(name => `${module}: ${name}`))

test('the colour and the rest of the screen only take from each other what is listed', () => {
  const src = new URL('../src/', import.meta.url)
  const files = (readdirSync(src, { recursive: true }) as string[]).map(name => name.replaceAll('\\', '/')).filter(name => /\.tsx?$/.test(name))
  assert.ok(files.filter(name => name.startsWith('color/')).length > 10, 'a pasta da cor mudou de lugar: atualize este teste')
  const all = files.flatMap(name => links(name, readFileSync(new URL(name, src), 'utf8')))
  for (const [list, listed, fromTheColor] of [['USED_BY_THE_REST', USED_BY_THE_REST, false], ['USED_BY_THE_COLOR', USED_BY_THE_COLOR, true]] as const) {
    const [known, now] = [pairs(listed), pairs(crossing(all, fromTheColor))]
    const [added, gone] = [now.filter(link => !known.includes(link)), known.filter(link => !now.includes(link))]
    assert.deepEqual(added, [], 'Ligação nova entre a cor e o resto da tela. Prefira pedir pelo que já está ligado. Se ela for mesmo '
      + `necessária, acrescente em ${list} (colorBoundary.test.ts) e diga o porquê no commit, para a revisão ver:\n${added.join('\n')}`)
    assert.deepEqual(gone, [], `Ligação que acabou: tire de ${list}, para ela não voltar sem ninguém ver:\n${gone.join('\n')}`)
  }
})

test('every way of importing is seen', () => {
  const source = `import Panel, { type A, b as c } from './color/panel'\nimport type { D } from "./color/d.ts"\nimport './color/x.css'\nconst E = lazy(() => import('./color/late'))\nimport { z } from 'react'\nexport * from './color/all'`
  assert.deepEqual(crossing(links('Editor.tsx', source), false),
    { 'Editor.tsx < color/panel': 'A Panel c', 'Editor.tsx < color/d': 'D', 'Editor.tsx < color/x.css': '*', 'Editor.tsx < color/late': '*', 'Editor.tsx < color/all': '*' })
  assert.deepEqual(crossing(links('color/a.ts', "import { q } from '../sequence.ts'\nimport { own } from './own'"), true), { sequence: 'q' })
})
