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
  'radar': 'projects',
  'opportunities': 'shared',
  'planning': 'shared opportunities radar',
  'production/base': 'shared',
  'production/editorial': 'shared',
  'audio/narration': 'shared production/base',
  'production/assets': 'shared production/base',
  'production/timeline': 'shared',
  'production/publication': 'shared',
  'production': 'shared production/base production/editorial audio/narration production/assets production/timeline production/publication',
  'clip': 'shared',
  'sequence/base': 'shared animation',
  'sequence/tools': 'sequence/base',
  'sequence/desk': 'shared sequence/base sequence/tools',
  'color': 'shared animation sequence/base sequence/tools',
  'sequence/captions': 'shared sequence/base',
  'sequence/framing': 'shared sequence/base sequence/tools',
  'audio/sequence': 'shared sequence/base',
  'sequence/overlays': 'shared animation sequence/base',
  'sequence/finish': 'shared sequence/base sequence/tools color sequence/captions sequence/framing audio/sequence',
  'sequence/review': 'shared sequence/base sequence/tools sequence/desk sequence/captions sequence/framing audio/sequence',
  'sequence/timeline': 'shared animation sequence/base sequence/tools sequence/desk audio/sequence',
  'sequence/stage': 'shared sequence/base sequence/tools sequence/desk color sequence/captions sequence/framing audio/sequence sequence/timeline',
  'sequence/changes': 'shared sequence/base sequence/desk sequence/captions sequence/framing audio/sequence sequence/overlays sequence/finish',
  'sequence/options': 'shared animation sequence/base sequence/tools sequence/desk sequence/captions sequence/framing audio/sequence sequence/finish sequence/timeline',
  'sequence': 'shared animation sequence/base sequence/tools sequence/desk color sequence/captions sequence/framing audio/sequence sequence/overlays sequence/review sequence/timeline sequence/stage sequence/changes sequence/options',
  'editing/source': 'shared',
  'editing/cuts': 'shared clip',
  'editing/desk': 'shared sequence/tools sequence/desk editing/cuts',
  'editing/ad': 'shared sequence/base sequence/tools sequence/timeline sequence/stage editing/desk',
  'editing': 'shared clip sequence sequence/desk editing/source editing/cuts editing/desk editing/ad',
}
/** The document of the sequence holds what each part writes in it, so its base reads their types, and only with `import type`: nothing of them runs there. */
const ONLY_TYPES: Record<string, string> = {
  'sequence/base': 'color sequence/captions sequence/framing audio/sequence sequence/finish',
}
/** Who may read the code of the animation engine (animation/src, also by its name `@clipforge/animation`). */
const ENGINE_READERS = 'shared animation sequence/base sequence/stage'
/** Who may read the painter of the carousel (carousel/canvas.mjs), the one the video is drawn with. Nothing else outside src/ is imported. */
const PAINTER_READERS = 'motion'

/**
 * The colour is a part of its own (docs/index.html#cor-codigo): what crosses the border of src/color is written here, both ways:
 * which file of the rest takes what from it, and what it takes from each module. ColorBoundaryTests.cs does the same for the API.
 * Only the imports are read.
 */
const USED_BY_THE_REST: Record<string, string> = {
  'sequence/base/sequenceAssembly.ts < color/sequenceColor': 'ColorCapabilities Grade',
  'sequence/SequenceEditor.tsx < color/ColorArea': 'ColorArea',
  'sequence/SequenceEditor.tsx < color/sequenceColor': 'batchBlocksColor',
  // The colour that is still in the hand: the area Cor puts it there, and the stage draws with it.
  'sequence/SequenceEditor.tsx < color/colorOnStage': 'ColourOnStage',
  'sequence/stage/EditedStage.tsx < color/colorOnStage': 'ColourOnStage',
  'sequence/stage/stagePlayer.ts < color/colorOnStage': 'ColourOnStage',
  'sequence/stage/stageColour.ts < color/colorOnStage': 'HeldColour',
  'sequence/finish/SequenceFinishFields.tsx < color/sequenceColor': 'videoClock',
  'sequence/finish/VideoFields.tsx < color/sequenceColor': 'oldColors',
  'sequence/base/sequenceFinishForm.ts < color/sequenceColor': 'Grade',
  // The stage plays the edited video with the colour of the area Cor: the same tables, masks and shader.
  'sequence/stage/stagePlan.ts < color/sequenceColor': 'cutFinish',
  'sequence/stage/stageNotices.ts < color/sequenceColor': 'Grade isOnEffect',
  'sequence/stage/stagePlayer.ts < color/sequenceColor': 'ColorCapabilities',
  'sequence/stage/stageColour.ts < color/sequenceColor': 'ColorCapabilities Grade gradeText partClock',
  'sequence/stage/stageColour.ts < color/sequenceColorApi': 'tablesOf',
  // The same reading that offers the conversion in the area Cor says that the stage has to show the numbers of the file.
  'sequence/stage/useStageParts.ts < color/sequenceColorApi': 'readRecording',
  'sequence/stage/stageColour.ts < color/sequenceColorLive': 'lastOnes',
  'sequence/stage/stageColour.ts < color/sequenceColorMask': 'maskAsk',
  'sequence/stage/stageColour.ts < color/sequenceColorStage': 'ColorStage StageMask StageStep StageTable',
  'sequence/stage/stageColour.ts < color/sequenceColorSteps': 'gradeSteps readMask',
}
const USED_BY_THE_COLOR: Record<string, string> = {
  'sequence/base/SequenceCurveField': 'SequenceCurveField',
  'sequence/base/sequenceAssembly': 'AssemblyEntry FinishCapabilities FinishKey FinishKeys FinishParameter Operation RevisionInfo SequenceDocument SequenceRevision VideoFinish',
  'shared/DragHandle': 'BoxPlace DragHandle',
  'animation/documentHistory': 'gestureOf',
  'shared/isTyped': 'isTyped',
  'shared/latestOnly': 'latestOnly',
  'shared/plainReason': 'plainReason',
  'shared/projectMedia': 'API Project RequestError isRefusal request requestResponse',
  'sequence/base/sequenceFinishForm': 'CurrentFinish currentFinish',
  'sequence/base/useSequenceScreen': 'useSequenceScreen',
  'sequence/base/sequenceReviewApi': 'ReviewJob jsonPost reviewIsActive reviewStatusText',
  'shared/navigation': 'keepWork projectPath staysOnPage',
  'sequence/base/sequenceEasing': 'sampleKeys',
  // Where a face was lost is said with the times of the ruler, which have one home.
  'sequence/base/sequenceTime': 'spanText',
  // The same icons as the tools of the other areas.
  'sequence/tools/ToolIcon': 'ToolIcon',
  'sequence/tools/toolIcons': 'ToolIconName',
}

type Link = { from: string; module: string; names: string[]; types: boolean }

const ENGINE = '../../animation/src/'
const CAROUSEL = '../../carousel/'
const PAINTER = CAROUSEL + 'canvas.mjs'
/** The lines that are only a comment say «import (…)» too. One in the middle of the code stays, and is refused. */
const withoutProse = (source: string) => source.replace(/^\s*(?:\/\/|\*(?!\/)|\/\*(?!.*\*\/)).*$/gm, '')

/** The imports of a file of src/, and what it exports again, with the module from src/ and without its extension. */
function links(from: string, source: string): Link[] {
  const ours = /(?:import|export)\s*(type\s+)?([^'"();]*?)\s*(?:from\s*)?['"](\.[^'"]*|@clipforge\/animation)['"]|import\s*\(\s*['"](\.[^'"]*|@clipforge\/animation)['"]/g
  return [...source.matchAll(ours)].map(([, types, names, still, late]) => ({
    from,
    module: (still ?? late).startsWith('@') ? ENGINE + 'index' : posix.join(posix.dirname(from), still ?? late).replace(/\.tsx?$/, ''),
    names: names?.replace(/\b(type|\w+ as)\s/g, '').match(/[\w*]+/g) ?? ['*'],
    types: Boolean(types),
  }))
}

/** The ways of importing that `links` cannot follow, each with how to write it. */
function unreadable(name: string, source: string) {
  const problems: string[] = []
  if (/\bimport\s*\((?!\s*(?:'[^'\n]+'|"[^"\n]+")\s*\))/.test(source))
    problems.push(`${name} tem um import() que esta conferência não lê: escreva import('../pasta/arquivo'), com o caminho inteiro entre aspas e sem crase, variável ou comentário dentro.`)
  // Files that are not code, such as the fonts of the brands, may come by a pattern from outside src/. Code may not: its folder would not be seen.
  const patterns = source.split('import.meta.glob').slice(1).map(after => /^(?:<[^(]*>)?\(\s*(?:\[([^\]`]*)\]|('[^']*'|"[^"]*"))\s*[,)]/.exec(after))
  const seen = patterns.map(found => (found?.[1] ?? found?.[2])?.match(/'[^']*'|"[^"]*"/g)?.map(text => text.slice(1, -1).replace(/^!/, '')) ?? [])
  if (seen.some(list => !list.length || list.some(path => !path.startsWith('.') || !posix.join(posix.dirname(name), path).startsWith('../') || [ENGINE, CAROUSEL].some(code => posix.join(posix.dirname(name), path).startsWith(code)))))
    problems.push(`${name} usa import.meta.glob para achar código, e esta conferência não sabe o que ele traz: escreva um import para cada arquivo.`)
  return problems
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

type Rules = { folders: Record<string, string>; onlyTypes: Record<string, string>; engine: string; painter: string }

/** Everything out of place among these files, each with what to do about it. */
function outOfPlace(sources: Record<string, string>, { folders, onlyTypes, engine, painter }: Rules) {
  const order = Object.keys(folders)
  // The code outside src/ that the screen reads, each with who may.
  const outside = [
    { list: 'ENGINE_READERS', allowed: words(engine), is: (module: string) => module.startsWith(ENGINE), what: 'o motor de animação (animation/src)', short: 'animation/src', seen: new Set<string>() },
    { list: 'PAINTER_READERS', allowed: words(painter), is: (module: string) => module === PAINTER, what: 'o desenhista do carrossel (carousel/canvas.mjs)', short: 'carousel/canvas.mjs', seen: new Set<string>() },
  ]
  const problems = Object.entries(sources).flatMap(([name, source]) => unreadable(name, source))
  for (const name of Object.keys(sources)) {
    if (folderOf(name) === '.' && !words(ENTRY).includes(name))
      problems.push(`${name} está solto na raiz de src: leve para a pasta do assunto dele, ou para shared se mais de um assunto usa.`)
    else if (folderOf(name) !== '.' && !order.includes(folderOf(name)))
      problems.push(`${name} está numa pasta que não está em FOLDERS: use uma das que existem ou acrescente a pasta nova, abaixo das que ela usa.`)
  }
  const [used, usedTypes] = [new Set<string>(), new Set<string>()]
  for (const { from, module, types } of Object.entries(sources).flatMap(([name, source]) => links(name, source))) {
    const [mine, other] = [folderOf(from), folderOf(module)]
    const there = outside.find(({ is }) => is(module))
    if (module.startsWith('../') && !there) {
      problems.push(`${from} importa ${module}, que fica fora de src: daí só se lê ${outside.map(({ short }) => short).join(' e ')}. Peça o dado pela API ou leve o que é da tela para uma pasta de src.`)
      continue
    }
    if (mine === '.' || mine === other || !order.includes(mine)) continue
    if (there) {
      there.seen.add(mine)
      if (!there.allowed.includes(mine)) problems.push(`${from} lê ${there.what}, e ${mine} não está em ${there.list}: `
        + `use o que ${there.allowed.join(', ')} já oferecem ou, se for mesmo necessário, acrescente ${mine} em ${there.list} e diga o porquê no commit.`)
    }
    else if (other === '.') problems.push(`${from} importa ${module}, que é da entrada do site: leve o que ele precisa para shared.`)
    else if (words(folders[mine]).includes(other)) used.add(`${mine} < ${other}`)
    else if (types && words(onlyTypes[mine]).includes(other)) usedTypes.add(`${mine} < ${other}`)
    else problems.push(`${from} importa ${module}, e ${mine} não pode usar ${other}. ` + (words(onlyTypes[mine]).includes(other)
      ? 'Daí só entram tipos, com «import type»: leve a função para a pasta de quem a chama.'
      : order.indexOf(other) < order.indexOf(mine) ? `Se for mesmo necessário, acrescente ${other} na linha de ${mine} em FOLDERS e diga o porquê no commit.`
        : `${other} vem depois e formaria um círculo: leve o que os dois usam para uma pasta acima (shared, ou a base do assunto).`))
  }
  for (const [list, listed, seen] of [['FOLDERS', folders, used], ['ONLY_TYPES', onlyTypes, usedTypes]] as const)
    for (const [mine, others] of Object.entries(listed)) for (const other of words(others)) {
      if (list === 'FOLDERS' && order.indexOf(other) >= order.indexOf(mine)) problems.push(`Em FOLDERS, ${mine} usa ${other}, que não está acima dela: seria um círculo.`)
      if (!seen.has(`${mine} < ${other}`)) problems.push(`${mine} não usa mais ${other}: tire de ${list}, para a ligação não voltar sem ninguém ver.`)
    }
  for (const { list, allowed, short, seen } of outside) for (const mine of allowed)
    if (!seen.has(mine)) problems.push(`${mine} não lê mais ${short}: tire de ${list}, para a ligação não voltar sem ninguém ver.`)
  return problems
}

const src = new URL('../src/', import.meta.url)
const files = (readdirSync(src, { recursive: true }) as string[]).map(name => name.replaceAll('\\', '/')).filter(name => posix.extname(name))
const sources = Object.fromEntries(files.map(name => [name, /\.(tsx?|mjs)$/.test(name) ? withoutProse(readFileSync(new URL(name, src), 'utf8')) : '']))

test('each file is in the folder of its subject, and the folders only depend one way', () => {
  assert.deepEqual(outOfPlace(sources, { folders: FOLDERS, onlyTypes: ONLY_TYPES, engine: ENGINE_READERS, painter: PAINTER_READERS }), [])
})

test('what is out of place is refused with what to do, and doing it is enough', () => {
  // Folders invented for this test: the real lists change, and these examples do not follow them.
  const rules: Rules = { folders: { common: '', news: 'common', base: 'common', part: 'common base', shop: 'common' }, onlyTypes: { base: 'part' }, engine: 'common', painter: '' }
  const site = {
    'main.tsx': "import './shop/page'",
    'common/api.ts': "import { a } from '@clipforge/animation'",
    'news/list.ts': "import { a } from '../common/api'",
    'base/document.ts': "import { a } from '../common/api'\nimport type { P } from '../part/sound'",
    'part/sound.ts': "import { a } from '../common/api'\nimport { d } from '../base/document'",
    'shop/page.tsx': "import { a } from '../common/api'\nconst fonts = import.meta.glob(['../../../skills/*/fonts/*.ttf'], { query: '?url' })",
  }
  const problems = (more: Record<string, string>, other: Partial<Rules> = {}) => outOfPlace({ ...site, ...more }, { ...rules, ...other })
  const refused = (name: string, source: string, why: RegExp) => {
    const found = problems({ [name]: source })
    assert.equal(found.length, 1, `${name}: ${source}\n${found.join('\n')}`)
    assert.match(found[0], why)
  }
  assert.deepEqual(problems({}), [])
  refused('loose.ts', '', /solto na raiz de src: leve para a pasta do assunto/)
  refused('other/new.ts', '', /não está em FOLDERS/)
  refused('common/new.ts', "import { a } from '../news/list'", /common não pode usar news.*círculo/)
  refused('base/new.ts', "import { a } from '../part/sound'", /só entram tipos/)
  refused('shop/new.tsx', "import '../App.css'", /da entrada do site/)

  const news = { 'shop/new.tsx': "import type { A } from '../news/list'" }
  refused('shop/new.tsx', news['shop/new.tsx'], /acrescente news na linha de shop/)
  assert.deepEqual(problems(news, { folders: { ...rules.folders, shop: 'common news' } }), [])
  assert.match(problems({}, { folders: { ...rules.folders, shop: 'common news' } }).join(), /shop não usa mais news: tire de FOLDERS/)

  for (const engine of ["import { a } from '../../../animation/src/time/curve.ts'", "import type { A } from '@clipforge/animation'"]) {
    refused('shop/new.tsx', engine, /acrescente shop em ENGINE_READERS/)
    assert.deepEqual(problems({ 'shop/new.tsx': engine }, { engine: 'common shop' }), [])
  }
  assert.match(problems({}, { engine: 'common shop' }).join(), /shop não lê mais animation\/src/)
  refused('shop/new.tsx', "import data from '../../../formats/formats.json'", /fora de src: daí só se lê animation\/src/)

  // The painter of the carousel: only who is listed, and only that file of the module.
  for (const painter of ["import { paintFrame } from '../../../carousel/canvas.mjs'", "export type { Scene } from '../../../carousel/canvas.mjs'"]) {
    refused('shop/new.tsx', painter, /acrescente shop em PAINTER_READERS/)
    assert.deepEqual(problems({ 'shop/new.tsx': painter }, { painter: 'shop' }), [])
  }
  assert.match(problems({}, { painter: 'shop' }).join(), /shop não lê mais carousel\/canvas\.mjs: tire de PAINTER_READERS/)
  refused('shop/new.tsx', "import render from '../../../carousel/motion.cjs'", /fora de src: daí só se lê/)

  for (const late of ['import(`../news/list`)', "import(/* @vite-ignore */ '../news/list')", 'import(name)', 'import (`../news/list`)'])
    refused('shop/new.tsx', late, /escreva import\('\.\.\/pasta\/arquivo'\)/)
  refused('shop/new.tsx', withoutProse("/**\n * It is an import (`a`).\n */\nimport (/* late */ '../news/list')"), /sem crase, variável ou comentário/)
  assert.deepEqual(problems({ 'shop/new.tsx': withoutProse(' * An import (`a`).\n// import(b)') }), [])
  assert.deepEqual(problems({ 'shop/new.tsx': "const Late = lazy(() => import('../common/api'))" }), [])
  for (const glob of ["('../news/*')", "<Page>(['../../../skills/*.ttf', '../news/*.ts'])", '(`../news/*`)', "('/src/news/*')", "('../../../animation/src/*.ts')", "('../../../carousel/*.mjs')"])
    refused('shop/new.tsx', 'import.meta.glob' + glob, /escreva um import para cada arquivo/)
})

const pairs = (list: Record<string, string>) => Object.entries(list).flatMap(([module, names]) => names.split(' ').map(name => `${module}: ${name}`))

test('the colour and the rest of the screen only take from each other what is listed', () => {
  const everyLink = Object.entries(sources).flatMap(([name, source]) => links(name, source))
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
