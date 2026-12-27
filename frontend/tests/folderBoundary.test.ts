import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { posix } from 'node:path'
import test from 'node:test'

/** What stays loose in src/: the entry of the site and the frame around every page. */
const ENTRY = 'App.css App.tsx Workspace.css Workspace.tsx index.css main.tsx'
/**
 * The folders of src/ (docs/index.html#tela-pastas) and what each one may take from. The order is the direction: a folder only takes from
 * the ones written above it, so there is never a circle. The files of the entry take from any of them.
 */
const FOLDERS: Record<string, string> = {
  'shared': '',
  'projects': 'shared',
  'library': 'shared',
  'motion': 'shared',
  'animation': 'shared',
  'verticalad': 'shared',
  'radar': 'projects',
  'opportunities': 'shared',
  'planning': 'shared opportunities radar',
  'production/base': 'shared',
  'production/editorial': 'shared',
  'production/narration': 'shared production/base',
  'production/assets': 'shared production/base',
  'production/timeline': 'shared',
  'production/publication': 'shared',
  'production': 'shared production/base production/editorial production/narration production/assets production/timeline production/publication',
  'clip': 'shared',
  'sequence/base': 'shared animation',
  'color': 'shared animation sequence/base',
  'sequence/captions': 'shared sequence/base',
  'sequence/framing': 'shared sequence/base',
  'sequence/sound': 'shared sequence/base',
  'sequence/overlays': 'shared animation sequence/base',
  'sequence/finish': 'shared sequence/base color sequence/captions sequence/framing sequence/sound',
  'sequence/review': 'shared sequence/base sequence/captions sequence/framing sequence/sound',
  'sequence': 'shared animation sequence/base color sequence/captions sequence/framing sequence/sound sequence/overlays sequence/finish sequence/review',
  'editing': 'shared clip sequence',
}
/** The document of the sequence holds what each part writes in it, so its base reads their types, and only with `import type`: nothing of them runs there. */
const ONLY_TYPES: Record<string, string> = {
  'sequence/base': 'color sequence/captions sequence/framing sequence/sound sequence/finish',
}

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
  'sequence/base/sequenceEasing': 'progress',
}

type Link = { from: string; module: string; names: string[]; types: boolean }

/** The imports of a file of src/, and what it exports again, with the module from src/ and without its extension. */
function links(from: string, source: string): Link[] {
  const relative = /(?:import|export)\s*(type\s+)?([^'"();]*?)\s*(?:from\s*)?['"](\.[^'"]*)['"]|import\(\s*['"](\.[^'"]*)['"]/g
  return [...source.matchAll(relative)].map(([, types, names, still, late]) => ({
    from,
    module: posix.join(posix.dirname(from), still ?? late).replace(/\.tsx?$/, ''),
    names: names?.replace(/\b(type|\w+ as)\s/g, '').match(/[\w*]+/g) ?? ['*'],
    types: Boolean(types),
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

const folderOf = (name: string) => posix.dirname(name)
const words = (list?: string) => list?.split(' ').filter(Boolean) ?? []

/** Everything out of place among these files and imports, each with what to do about it. */
function outOfPlace(names: string[], all: Link[]) {
  const problems: string[] = []
  const order = Object.keys(FOLDERS)
  for (const name of names) {
    if (folderOf(name) === '.' && !words(ENTRY).includes(name))
      problems.push(`${name} está solto na raiz de src: leve para a pasta do assunto dele, ou para shared se mais de um assunto usa.`)
    else if (folderOf(name) !== '.' && !order.includes(folderOf(name)))
      problems.push(`${name} está numa pasta que não está em FOLDERS: use uma das que existem ou acrescente a pasta nova, abaixo das que ela usa.`)
  }
  const [used, usedTypes] = [new Set<string>(), new Set<string>()]
  for (const { from, module, types } of all) {
    const [mine, other] = [folderOf(from), folderOf(module)]
    if (mine === '.' || mine === other || other.startsWith('..') || !order.includes(mine)) continue
    if (other === '.') problems.push(`${from} importa ${module}, que é da entrada do site: leve o que ele precisa para shared.`)
    else if (words(FOLDERS[mine]).includes(other)) used.add(`${mine} < ${other}`)
    else if (types && words(ONLY_TYPES[mine]).includes(other)) usedTypes.add(`${mine} < ${other}`)
    else problems.push(`${from} importa ${module}, e ${mine} não pode usar ${other}. ` + (words(ONLY_TYPES[mine]).includes(other)
      ? 'Daí só entram tipos, com «import type»: leve a função para a pasta de quem a chama.'
      : order.indexOf(other) < order.indexOf(mine) ? `Se for mesmo necessário, acrescente ${other} na linha de ${mine} em FOLDERS e diga o porquê no commit.`
        : `${other} vem depois e formaria um círculo: leve o que os dois usam para uma pasta acima (shared, ou a base do assunto).`))
  }
  for (const [list, listed, seen] of [['FOLDERS', FOLDERS, used], ['ONLY_TYPES', ONLY_TYPES, usedTypes]] as const)
    for (const [mine, others] of Object.entries(listed)) for (const other of words(others)) {
      if (list === 'FOLDERS' && order.indexOf(other) >= order.indexOf(mine)) problems.push(`Em FOLDERS, ${mine} usa ${other}, que não está acima dela: seria um círculo.`)
      if (!seen.has(`${mine} < ${other}`)) problems.push(`${mine} não usa mais ${other}: tire de ${list}, para a ligação não voltar sem ninguém ver.`)
    }
  return problems
}

const src = new URL('../src/', import.meta.url)
const files = (readdirSync(src, { recursive: true }) as string[]).map(name => name.replaceAll('\\', '/')).filter(name => posix.extname(name))
const everyLink = files.filter(name => /\.(tsx?|mjs)$/.test(name)).flatMap(name => links(name, readFileSync(new URL(name, src), 'utf8')))

test('each file is in the folder of its subject, and the folders only depend one way', () => {
  // The pictures have no code and no direction.
  assert.deepEqual(outOfPlace(files.filter(name => folderOf(name) !== 'assets'), everyLink), [])
})

test('a loose file, an unknown folder and a forbidden import are refused, each with what to do', () => {
  const refused = (name: string, source = '') => {
    // Among the real imports, but only what is said of this file: another one out of place is for the test above.
    const problems = outOfPlace([name], [...everyLink, ...links(name, source)]).filter(problem => problem.startsWith(name + ' '))
    assert.equal(problems.length, 1, problems.join('\n'))
    return problems[0]
  }
  assert.match(refused('sequenceNew.ts'), /solto na raiz de src: leve para a pasta do assunto/)
  assert.match(refused('captions/new.ts'), /não está em FOLDERS/)
  assert.match(refused('shared/new.ts', "import { a } from '../clip/clipEdits'"), /shared não pode usar clip.*círculo/)
  assert.match(refused('verticalad/new.tsx', "import type { A } from '../projects/downloadBatchApi'"), /acrescente projects na linha de verticalad/)
  assert.match(refused('sequence/base/new.ts', "import { a } from '../sound/sequenceMusic'"), /só entram tipos/)
  assert.match(refused('clip/new.tsx', "import '../App.css'"), /da entrada do site/)
  assert.throws(() => refused('main.tsx', "import './color/x'"), 'the entry takes from any folder')
})

const pairs = (list: Record<string, string>) => Object.entries(list).flatMap(([module, names]) => names.split(' ').map(name => `${module}: ${name}`))

test('the colour and the rest of the screen only take from each other what is listed', () => {
  assert.ok(files.filter(name => name.startsWith('color/')).length > 10, 'a pasta da cor mudou de lugar: atualize este teste')
  for (const [list, listed, fromTheColor] of [['USED_BY_THE_REST', USED_BY_THE_REST, false], ['USED_BY_THE_COLOR', USED_BY_THE_COLOR, true]] as const) {
    const [known, now] = [pairs(listed), pairs(crossing(everyLink, fromTheColor))]
    const [added, gone] = [now.filter(link => !known.includes(link)), known.filter(link => !now.includes(link))]
    assert.deepEqual(added, [], 'Ligação nova entre a cor e o resto da tela. Prefira pedir pelo que já está ligado. Se ela for mesmo '
      + `necessária, acrescente em ${list} (folderBoundary.test.ts) e diga o porquê no commit, para a revisão ver:\n${added.join('\n')}`)
    assert.deepEqual(gone, [], `Ligação que acabou: tire de ${list}, para ela não voltar sem ninguém ver:\n${gone.join('\n')}`)
  }
})

test('every way of importing is seen', () => {
  const source = `import Panel, { type A, b as c } from './color/panel'\nimport type { D } from "./color/d.ts"\nimport './color/x.css'\nconst E = lazy(() => import('./color/late'))\nimport { z } from 'react'\nexport * from './color/all'`
  assert.deepEqual(crossing(links('Editor.tsx', source), false),
    { 'Editor.tsx < color/panel': 'A Panel c', 'Editor.tsx < color/d': 'D', 'Editor.tsx < color/x.css': '*', 'Editor.tsx < color/late': '*', 'Editor.tsx < color/all': '*' })
  assert.deepEqual(crossing(links('color/a.ts', "import { q } from '../sequence.ts'\nimport { own } from './own'"), true), { sequence: 'q' })
})
