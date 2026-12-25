// The scaffold (scripts/new-template.ts): id validation, refusal to overwrite, the marker edits and the shape of what it
// generates. Everything runs on a temporary copy of the files it edits; nothing is ever written to the repository.
import { after, before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { cpSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { stripTypeScriptTypes } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { lintSource } from '../scripts/lib/determinism.ts';
import { applyPlan, askFormat, describePlan, FORMAT_CHOICES, insertAboveMarker, insertManifestTestId, parseArgs, planScaffold, ScaffoldError, SKELETONS, skeletonFor, validateId, type Kind } from '../scripts/new-template.ts';
import { frameFormat, type FrameFormatName } from '../src/frame-formats.ts';
import type { AnimationManifest, CatalogEntry } from '../src/manifest/types.ts';
import { validateManifest } from '../src/manifest/validate-manifest.ts';
import { validateDocument } from '../src/validate/document.ts';
import { exampleContext } from './helpers/example-context.ts';
import { packageRoot } from './helpers/fixtures.ts';

/** Files the scaffold reads or edits, copied from the real package so a drifting marker fails here. */
const SHARED = ['src/catalog/entries.ts', 'src/catalog/components.ts', 'src/catalog/define.ts', 'src/manifest/types.ts', 'src/elements/media/shared.ts', 'src/elements/media/motion.ts', 'src/time/easing.ts', 'src/time/interpolate.ts', 'tests/golden/run.ts', 'tests/manifest.test.ts'];

function listManifests(dir: string): string[] {
  const out: string[] = [];
  for (const name of readdirSync(dir)) {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) out.push(...listManifests(full));
    else if (name.endsWith('manifest.ts')) out.push(full);
  }
  return out;
}

function tree(root: string): string[] {
  const out: string[] = [];
  const walk = (dir: string) => {
    for (const name of readdirSync(dir)) {
      const full = join(dir, name);
      if (statSync(full).isDirectory()) walk(full);
      else out.push(full.slice(root.length + 1).replaceAll('\\', '/'));
    }
  };
  walk(root);
  return out.sort();
}

let scratch: string;
let counter = 0;
before(() => {
  scratch = mkdtempSync(join(tmpdir(), 'clipforge-scaffold-test-'));
});
after(() => rmSync(scratch, { recursive: true, force: true }));

/** A fresh copy of the editable part of the package: manifests (for the id scan) plus the shared files. */
function freshRoot(): string {
  const root = join(scratch, `root-${counter++}`);
  for (const dir of ['src/templates', 'src/elements']) {
    for (const file of listManifests(join(packageRoot, dir))) {
      const target = join(root, file.slice(packageRoot.length + 1));
      mkdirSync(dirname(target), { recursive: true });
      cpSync(file, target);
    }
  }
  return sharedRoot(root);
}

/** Only the shared files: enough for whoever does not test the scan of the ids, and much faster to copy. */
function sharedRoot(root = join(scratch, `root-${counter++}`)): string {
  for (const file of SHARED) {
    const target = join(root, file);
    mkdirSync(dirname(target), { recursive: true });
    cpSync(join(packageRoot, file), target);
  }
  return root;
}

describe('scaffold placeholders', () => {
  // Deliberately red right after `npm run new` until the author writes the real description and comments: a catalog
  // entry described as "[scaffold]" would otherwise reach the Studio form and the Git history.
  test('no scaffold placeholder survives in the package', () => {
    const marker = '[scaffold]';
    const hits: string[] = [];
    const walk = (dir: string) => {
      for (const name of readdirSync(dir)) {
        const full = join(dir, name);
        if (statSync(full).isDirectory()) walk(full);
        else if (/\.(ts|tsx|json)$/.test(name) && !full.endsWith('new-template.test.ts') && readFileSync(full, 'utf8').includes(marker)) hits.push(full.slice(packageRoot.length + 1));
      }
    };
    for (const dir of ['src/templates', 'src/elements', 'tests', 'examples']) walk(join(packageRoot, dir));
    assert.deepEqual(hits, [], 'troque o texto "[scaffold]" pelo conteúdo real (references/new-template.md, seção 2)');
  });
});

describe('id validation', () => {
  test('accepts group.name in lowercase with hyphens', () => {
    for (const id of ['weather.scene', 'label.pulse-tag', 'a1.b2']) assert.doesNotThrow(() => validateId(id));
  });

  test('rejects anything else', () => {
    for (const id of ['', 'weather', 'Weather.scene', 'weather.Scene', 'weather.scene.extra', 'weather..scene', '1weather.scene', 'weather.3d', 'weather.-scene', 'weather.scene-', 'we ather.scene', 'weather_x.scene', '../x.scene']) {
      assert.throws(() => validateId(id), ScaffoldError, id);
    }
  });
});

describe('marker edits', () => {
  test('inserts above the marker with its indentation, keeping the line endings', () => {
    const lf = 'a\n  // scaffold:x (note)\nb\n';
    assert.equal(insertAboveMarker(lf, 'x', ['one', 'two']), 'a\n  one\n  two\n  // scaffold:x (note)\nb\n');
    const crlf = 'a\r\n// scaffold:x\r\nb\r\n';
    assert.equal(insertAboveMarker(crlf, 'x', ['one']), 'a\r\none\r\n// scaffold:x\r\nb\r\n');
    assert.equal(insertAboveMarker('no marker here', 'x', ['one']), null);
  });

  test('keeps the manifest test list in the manifest order', () => {
    const text = ["const a = manifest.templates.map((t) => `${t.id}@${t.version}`),", '      [', "        'a.one@1',", "        'z.last@1',", "        'z.last@2',", '      ],'].join('\n');
    const next = insertManifestTestId(text, 'm.middle@1')!;
    assert.deepEqual(next.match(/'([^']+)'/g), ["'a.one@1'", "'m.middle@1'", "'z.last@1'", "'z.last@2'"]);
    assert.equal(insertManifestTestId('nothing', 'm.middle@1'), null);
  });

  test('the real shared files still carry every marker the scaffold needs', () => {
    const need: Record<string, string[]> = {
      'src/catalog/entries.ts': ['scaffold:imports', 'scaffold:templates', 'scaffold:elements'],
      'src/catalog/components.ts': ['scaffold:imports', 'scaffold:templates', 'scaffold:elements'],
      'tests/golden/run.ts': ['scaffold:suites', 'scaffold:suite-docs'],
    };
    for (const [file, markers] of Object.entries(need)) {
      const text = readFileSync(join(packageRoot, file), 'utf8');
      for (const marker of markers) assert.ok(text.includes(`// ${marker}`), `${file} perdeu ${marker}`);
    }
  });
});

describe('planning refuses what it must not touch', () => {
  test('an id that already exists, as template or as element', () => {
    const root = freshRoot();
    assert.throws(() => planScaffold('template', 'keyword-pill.scene', root, 'vertical'), /já existe no catálogo/);
    assert.throws(() => planScaffold('element', 'text.pill', root, 'vertical'), /já existe no catálogo/);
    assert.throws(() => planScaffold('element', 'keyword-pill.scene', root, 'vertical'), /já existe no catálogo/);
  });

  test('an existing file, without writing anything', () => {
    const root = freshRoot();
    const test = join(root, 'tests/weather-scene.test.ts');
    writeFileSync(test, '// mine\n');
    const before = tree(root);
    assert.throws(() => planScaffold('template', 'weather.scene', root, 'vertical'), /não sobrescrevo/);
    assert.deepEqual(tree(root), before);
    assert.equal(readFileSync(test, 'utf8'), '// mine\n');
  });

  test('planning alone writes nothing', () => {
    const root = freshRoot();
    const before = tree(root);
    const plan = planScaffold('template', 'weather.scene', root, 'vertical');
    assert.ok(plan.files.length === 5 && plan.edits.length === 4);
    assert.deepEqual(tree(root), before);
    assert.ok(describePlan(plan).every((line) => /^(cria|edita|MANUAL) /.test(line)));
  });

  test('a second run for the same id is refused', () => {
    const root = freshRoot();
    applyPlan(planScaffold('template', 'weather.scene', root, 'vertical'), root);
    assert.throws(() => planScaffold('template', 'weather.scene', root, 'vertical'), /já existe no catálogo/);
  });

  test('a short component name already taken gets the group prefix, a hopeless clash is refused', () => {
    const root = freshRoot();
    // `story.countdown` exists, so `weather.countdown` cannot be named Countdown.
    assert.equal(planScaffold('template', 'weather.countdown', root, 'vertical').names.component, 'WeatherCountdown');
    // Both candidates taken: pretend the long one exists too.
    const components = join(root, 'src/catalog/components.ts');
    writeFileSync(components, readFileSync(components, 'utf8') + "\nimport { WeatherCountdown } from './x.ts';\n");
    assert.throws(() => planScaffold('template', 'weather.countdown', root, 'vertical'), /já existem/);
  });

  test('a missing marker becomes a manual instruction, not a crash or a guess', () => {
    const root = freshRoot();
    const entries = join(root, 'src/catalog/entries.ts');
    writeFileSync(entries, readFileSync(entries, 'utf8').replaceAll('// scaffold:templates', '// removed'));
    const plan = planScaffold('template', 'weather.scene', root, 'vertical');
    assert.equal(plan.manual.length, 1);
    assert.match(plan.manual[0], /entries\.ts/);
    assert.ok(!plan.edits.some((edit) => edit.path.endsWith('entries.ts')));
  });
});

describe('applying a template', () => {
  let root: string;
  before(() => {
    root = freshRoot();
    applyPlan(planScaffold('template', 'weather.scene', root, 'vertical'), root);
  });

  test('writes the files and registers the entry above each marker', () => {
    for (const file of ['src/templates/weather/scene/manifest.ts', 'src/templates/weather/scene/Weather.tsx', 'src/templates/weather/scene/logic.ts', 'tests/weather-scene.test.ts', 'examples/weather-scene-demo.json']) {
      assert.ok(existsSync(join(root, file)), file);
    }
    const entries = readFileSync(join(root, 'src/catalog/entries.ts'), 'utf8');
    assert.match(entries, /import \{ weatherEntry \} from '\.\.\/templates\/weather\/scene\/manifest\.ts';\r?\n\/\/ scaffold:imports/);
    assert.match(entries, /weatherEntry,\r?\n\s+\/\/ scaffold:templates/);
    const components = readFileSync(join(root, 'src/catalog/components.ts'), 'utf8');
    assert.match(components, /import \{ Weather \} from '\.\.\/templates\/weather\/scene\/Weather\.tsx';/);
    assert.match(components, /\[weatherEntry, Weather\],\r?\n\s+\/\/ scaffold:templates/);
    const run = readFileSync(join(root, 'tests/golden/run.ts'), 'utf8');
    assert.match(run, /'weather-scene': \{ frames: \[0, 6, 12, 30, 60, 89\], hashes: 'weather-scene\.hashes\.json', doc: 'weather-scene-demo\.json' \},\r?\n\s+\/\/ scaffold:suites/);
    assert.match(run, /\/\/   weather-scene +examples\/weather-scene-demo\.json\r?\n\/\/ scaffold:suite-docs/);
    assert.ok(!existsSync(join(root, 'tests/golden/weather-scene.hashes.json')), 'hashes are recorded on the GPU machine, never invented');
  });

  test('keeps the expected template list of the manifest test sorted', () => {
    const text = readFileSync(join(root, 'tests/manifest.test.ts'), 'utf8');
    const ids = [...text.matchAll(/^\s+'([a-z0-9.-]+@\d+)',$/gm)].map((m) => m[1]);
    assert.ok(ids.includes('weather.scene@1'));
    assert.deepEqual(ids, [...ids].sort((a, b) => (a.split('@')[0] === b.split('@')[0] ? Number(a.split('@')[1]) - Number(b.split('@')[1]) : a < b ? -1 : 1)));
  });

  test('the generated entry passes the manifest validator and the example is a valid document shape', async () => {
    const entry = (await import(`file:///${join(root, 'src/templates/weather/scene/manifest.ts').replaceAll('\\', '/')}`)).weatherEntry as CatalogEntry;
    const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
    manifest.templates.push(JSON.parse(JSON.stringify(entry)));
    assert.deepEqual(validateManifest(manifest).issues, []);
    const example = JSON.parse(readFileSync(join(root, 'examples/weather-scene-demo.json'), 'utf8'));
    assert.equal(example.scenes[0].template.id, 'weather.scene');
    assert.match(example.scenes[0].id, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  });

  test('every generated .ts file parses (a syntax slip in a template string would only show up in the next author\'s run)', () => {
    for (const file of ['src/templates/weather/scene/manifest.ts', 'src/templates/weather/scene/logic.ts', 'tests/weather-scene.test.ts']) {
      assert.doesNotThrow(() => stripTypeScriptTypes(readFileSync(join(root, file), 'utf8')), file);
    }
  });

  test('the generated component is marked for the lint and uses no forbidden time source', () => {
    const component = readFileSync(join(root, 'src/templates/weather/scene/Weather.tsx'), 'utf8');
    assert.match(component, /textMark\(\{ prop: '\/title'/);
    assert.match(component, /useFrame\(\)/);
    // The safe area comes from the lint (it changed on 15/12/2026), never from numbers copied into the scaffold.
    assert.match(component, /import \{ CONSERVATIVE_MARGINS \} from '\.\.\/\.\.\/\.\.\/lint\/math\.ts';/);
    assert.doesNotMatch(component, /top: 290/);
    for (const file of ['Weather.tsx', 'logic.ts']) {
      assert.doesNotMatch(readFileSync(join(root, 'src/templates/weather/scene', file), 'utf8'), /Date\.now|Math\.random|setTimeout|requestAnimationFrame|transition:/);
    }
  });
});

describe('applying an element', () => {
  test('every generated .ts file parses', () => {
    const root = freshRoot();
    applyPlan(planScaffold('element', 'label.pulse-tag', root, 'vertical'), root);
    for (const file of ['src/elements/label/pulse-tag/manifest.ts', 'src/elements/label/pulse-tag/logic.ts', 'tests/label-pulse-tag.test.ts']) {
      assert.doesNotThrow(() => stripTypeScriptTypes(readFileSync(join(root, file), 'utf8')), file);
    }
  });

  test('registers under the elements markers and leaves the template list alone', () => {
    const root = freshRoot();
    const manifestTestBefore = readFileSync(join(root, 'tests/manifest.test.ts'), 'utf8');
    const plan = planScaffold('element', 'label.pulse-tag', root, 'vertical');
    assert.equal(plan.edits.length, 3);
    applyPlan(plan, root);
    assert.equal(readFileSync(join(root, 'tests/manifest.test.ts'), 'utf8'), manifestTestBefore);
    assert.match(readFileSync(join(root, 'src/catalog/entries.ts'), 'utf8'), /pulseTagEntry,\r?\n\s+\/\/ scaffold:elements/);
    assert.match(readFileSync(join(root, 'src/catalog/components.ts'), 'utf8'), /\[pulseTagEntry, PulseTag\],\r?\n\s+\/\/ scaffold:elements/);
    const example = JSON.parse(readFileSync(join(root, 'examples/label-pulse-tag-demo.json'), 'utf8'));
    assert.equal(example.scenes[0].kind, 'layers');
    assert.deepEqual(example.scenes[0].layers.map((layer: { element: { id: string } }) => layer.element.id), ['basic.solid', 'label.pulse-tag']);
  });

  test('the group decides the starting point: only the text one has a text prop, and --skeleton wins', async () => {
    const root = freshRoot();
    const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
    const cases = [['label.pulse-tag', undefined, 'text'], ['media.framed', undefined, 'media'], ['texture.dots', undefined, 'shape'], ['media.caption-box', 'text', 'text'], ['label.badge-dot', 'shape', 'shape']] as const;
    for (const [id, asked, expected] of cases) {
      assert.equal(asked ?? skeletonFor(id), expected);
      const plan = planScaffold('element', id, root, 'vertical', asked);
      applyPlan(plan, root);
      for (const { path, content } of plan.files) if (path.endsWith('.ts')) assert.doesNotThrow(() => stripTypeScriptTypes(content), path);
      const entry = (await import(`file:///${join(root, plan.names.folder, 'manifest.ts').replaceAll('\\', '/')}`))[plan.names.entryVar] as CatalogEntry;
      const types = Object.values(entry.props).map((prop) => prop.type);
      assert.deepEqual([types.includes('text'), types.includes('asset')], [expected === 'text', expected === 'media'], id);
      manifest.elements.push(JSON.parse(JSON.stringify(entry)));
    }
    assert.deepEqual(validateManifest(manifest).issues, []);
    assert.throws(() => planScaffold('template', 'weather.scene', root, 'vertical', 'media'), /só vale para elemento/);
  });
});

describe('the screen of the piece', () => {
  // Every skeleton for each choice: the entry is accepted by the manifest, and each example is a document of its format that uses it.
  const skeletons: [Kind, string][] = [['template', 'weather.scene'], ['element', 'label.pulse-tag'], ['element', 'media.framed'], ['element', 'texture.dots']];
  const screens: Record<(typeof FORMAT_CHOICES)[number], FrameFormatName[]> = { vertical: ['vertical'], horizontal: ['horizontal'], both: ['vertical', 'horizontal'] };

  for (const choice of FORMAT_CHOICES) {
    test(`--format ${choice}: sizes, examples and suites of the format, for every skeleton`, async () => {
      const root = sharedRoot();
      const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
      for (const [kind, id] of skeletons) {
        const plan = planScaffold(kind, id, root, choice);
        applyPlan(plan, root);
        for (const { path, content } of plan.files) if (path.endsWith('.ts')) assert.doesNotThrow(() => stripTypeScriptTypes(content), path);
        for (const { path, content } of plan.files) if (/\.tsx?$/.test(path)) assert.deepEqual(lintSource(content, path, path.replace(/^src\//, '')), [], path);
        const entry = (await import(`file:///${join(root, plan.names.folder, 'manifest.ts').replaceAll('\\', '/')}`))[plan.names.entryVar] as CatalogEntry;
        assert.deepEqual(entry.constraints.sizes, screens[choice].map((name) => ({ width: frameFormat(name).width, height: frameFormat(name).height })));
        manifest[kind === 'template' ? 'templates' : 'elements'].push(JSON.parse(JSON.stringify(entry)));

        const suites = screens[choice].map((name) => (name === 'horizontal' ? `horizontal-${plan.names.slug}` : plan.names.slug));
        assert.deepEqual(plan.files.filter(({ path }) => path.startsWith('examples/')).map(({ path }) => path), suites.map((suite) => `examples/${suite}-demo.json`));
        const run = readFileSync(join(root, 'tests/golden/run.ts'), 'utf8');
        const own = [...run.matchAll(/^ +'([\w-]+)': \{.*doc: '([\w.-]+)' \},$/gm)].filter(([, suite]) => suite.endsWith(plan.names.slug));
        assert.deepEqual(own.map(([, suite, doc]) => [suite, doc]), suites.map((suite) => [suite, `${suite}-demo.json`]));
      }
      assert.deepEqual(validateManifest(manifest).issues, []);
      const context = exampleContext(manifest);
      for (const file of readdirSync(join(root, 'examples'))) {
        const { composition, issues } = validateDocument(readFileSync(join(root, 'examples', file), 'utf8'), context);
        assert.deepEqual(issues, [], file);
        assert.equal(composition!.width, frameFormat(file.startsWith('horizontal-') ? 'horizontal' : 'vertical').width, file);
      }
    });
  }

  test('no screen leaves a transform on a resting text, and the horizontal one reads the screen', () => {
    const root = sharedRoot();
    const component = (choice: (typeof FORMAT_CHOICES)[number]) => planScaffold('template', 'weather.scene', root, choice).files.find(({ path }) => path.endsWith('.tsx'))!.content;
    for (const choice of FORMAT_CHOICES) assert.match(component(choice), /\.\.\.\(titleY !== 0 && \{ transform/);
    for (const choice of ['horizontal', 'both'] as const) {
      assert.match(component(choice), /textArea, captionArea \} = useScreen\(\)/);
      assert.doesNotMatch(component(choice), /1080|1920/);
    }
    assert.match(component('both'), /horizontal\n +\? \{/);
    assert.doesNotMatch(component('horizontal'), /CONSERVATIVE_MARGINS/);
    assert.doesNotMatch(component('vertical'), /useScreen/);
  });

  test('whoever is at the terminal answers, and no answer is taken as a default', async () => {
    const answering = (...lines: (string | null)[]) => async () => lines.shift() ?? null;
    for (const [line, choice] of [['v', 'vertical'], ['Horizontal ', 'horizontal'], ['both', 'both'], ['as duas', 'both']] as const) assert.equal(await askFormat(answering(line)), choice);
    assert.equal(await askFormat(answering('', 'quadrado', 'h')), 'horizontal');
    await assert.rejects(askFormat(answering('', null)), /nada foi criado/);
  });

  test('with nobody to ask, the command stops with the three options and writes nothing', () => {
    const root = sharedRoot();
    const before = tree(root);
    const { status, stdout, stderr } = spawnSync(process.execPath, [join(packageRoot, 'scripts/new-template.ts'), 'template', 'weather.scene', '--root', root], { encoding: 'utf8', input: 'v\n' });
    assert.equal(status, 1);
    assert.equal(stdout, '');
    for (const choice of FORMAT_CHOICES) assert.ok(stderr.includes(`--format ${choice} `), choice);
    assert.deepEqual(tree(root), before);
  });
});

describe('command line', () => {
  test('--help wins over everything, and a wrong option says what is accepted', () => {
    assert.equal(parseArgs(['--help']), 'help');
    assert.equal(parseArgs(['element', 'x', '--help']), 'help');
    assert.throws(() => parseArgs([]), /uso: npm run new/);
    assert.throws(() => parseArgs(['--nope']), /opção desconhecida: --nope/);
    for (const wrong of [['--skeleton'], ['--skeleton', 'x']]) assert.throws(() => parseArgs(['element', 'a.b', ...wrong]), new RegExp(SKELETONS.join(', ')));
    for (const wrong of [['--format'], ['--format', 'quadrado']]) assert.throws(() => parseArgs(['element', 'a.b', ...wrong]), new RegExp(FORMAT_CHOICES.join(', ')));
    const args = parseArgs(['element', 'a.b', '--skeleton', 'media', '--format', 'both', '--dry-run']);
    assert.ok(args !== 'help' && args.dryRun && args.skeleton === 'media' && args.format === 'both' && args.id === 'a.b');
    const silent = parseArgs(['element', 'a.b']);
    assert.ok(silent !== 'help' && silent.format === undefined);
  });
});
