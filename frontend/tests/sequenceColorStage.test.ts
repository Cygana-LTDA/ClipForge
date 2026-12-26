import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { stripTypeScriptTypes } from 'node:module'
import { homedir, tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import { pathToFileURL } from 'node:url'

/** The browser with a fixed version that the animation also uses. */
const installed = join(homedir(), '.cache', 'clipforge', 'chrome-headless-shell', 'browser.json')
const browser = process.env.CHROME_PATH ?? (existsSync(installed) ? (JSON.parse(readFileSync(installed, 'utf8')) as { executable: { path: string } }).executable.path : '')

const SIDE = 64
type Color = [number, number, number]
/** A bent table, stronger than any grade, with answers past 0 and 1 when `wild`. */
function table(size: number, bend: (color: Color) => Color) {
  const values = new Float32Array(3 * size ** 3)
  for (let b = 0, at = 0; b < size; b++) for (let g = 0; g < size; g++) for (let r = 0; r < size; r++, at += 3)
    values.set(bend([r, g, b].map(value => value / (size - 1)) as Color), at)
  return { size, values }
}
const wild = table(17, ([r, g, b]) => [1.3 * r ** 1.7 - .1 * b, .15 + .9 * g * (1 - .4 * r), b + .5 * Math.sin(5 * r) * (g - .3)])
const mild = table(9, ([r, g, b]) => [.1 + .8 * g, .9 * r * r + .05, .5 * b + .4 * g])

const cube = ({ size, values }: typeof wild) => `LUT_3D_SIZE ${size}\n` +
  Array.from({ length: size ** 3 }, (_, index) => [...values.subarray(3 * index, 3 * index + 3)].map(value => value.toFixed(7)).join(' ')).join('\n') + '\n'

// Colours all over the cube, its corners and its grey line, always the same ones.
const picture = new Uint8Array(3 * SIDE * SIDE)
for (let index = 0, seed = 7; index < picture.length; index++) {
  seed = (seed * 1103515245 + 12345) % 2147483648
  picture[index] = index < 24 ? 255 * (Math.floor(index / 3) >> index % 3 & 1) : index < 24 + 3 * 256 ? Math.floor((index - 24) / 3) : seed >> 16 & 255
}

test('the picture in the browser has the colours of FFmpeg, with one table and with two in a row', { skip: !browser && 'o navegador da animação não está instalado' }, () => {
  const folder = mkdtempSync(join(tmpdir(), 'clipforge-color-stage-'))
  try {
    writeFileSync(join(folder, 'wild.cube'), cube(wild))
    writeFileSync(join(folder, 'mild.cube'), cube(mild))
    const ffmpeg = (names: string[]) => execFileSync('ffmpeg', ['-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', `${SIDE}x${SIDE}`, '-i', '-',
      '-vf', ['format=gbrp16le', ...names.map(name => `lut3d=file=${name}.cube:interp=tetrahedral`), 'format=rgb24'].join(','), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
    { cwd: folder, input: picture })
    const expected = { one: ffmpeg(['wild']), two: ffmpeg(['mild', 'wild']), first: ffmpeg(['mild']) }

    const module = stripTypeScriptTypes(readFileSync(new URL('../src/color/sequenceColorStage.ts', import.meta.url), 'utf8'))
    const text = (bytes: Uint8Array) => Buffer.from(bytes.buffer, bytes.byteOffset, bytes.byteLength).toString('base64')
    writeFileSync(join(folder, 'page.html'), `<!doctype html><pre id="answer"></pre><script type="module">${module}
      const bytes = value => Uint8Array.from(atob(value), letter => letter.charCodeAt(0))
      const answer = document.querySelector('#answer')
      try {
        const rgb = bytes('${text(picture)}'), data = new ImageData(${SIDE}, ${SIDE})
        for (let index = 0; index < ${SIDE * SIDE}; index++) data.data.set([...rgb.subarray(3 * index, 3 * index + 3), 255], 4 * index)
        const stage = new ColorStage(document.createElement('canvas'), () => {})
        stage.setPicture(data, ${SIDE}, ${SIDE})
        const wild = { size: ${wild.size}, values: new Float32Array(bytes('${text(new Uint8Array(wild.values.buffer))}').buffer) }
        const mild = { size: ${mild.size}, values: new Float32Array(bytes('${text(new Uint8Array(mild.values.buffer))}').buffer) }
        const read = view => {
          stage.draw(view)
          const all = new Uint8Array(4 * ${SIDE * SIDE}), gl = stage.canvas.getContext('webgl2')
          gl.readPixels(0, 0, ${SIDE}, ${SIDE}, gl.RGBA, gl.UNSIGNED_BYTE, all)
          return [...all]
        }
        const after = { split: 0, clipping: false }, out = {}
        stage.setTables([wild]); out.one = read(after); out.small = [...stage.read(true, ${SIDE}, ${SIDE})]
        stage.setTables([mild, wild]); out.two = read(after); out.half = read({ split: .5, clipping: false }); out.before = read({ split: 1, clipping: false })
        stage.setTables([mild, wild], [mild]); out.kept = read({ split: 1, clipping: false })
        // A table of its own on the other side, as the colour of now beside a proposal.
        stage.setTables([mild], [wild]); out.other = read({ split: .5, clipping: false }); stage.setTables([mild, wild])
        // The same table is not sent to the card again, and another one of the same size is.
        const gl = stage.canvas.getContext('webgl2'), sent = []
        for (const name of ['texImage3D', 'texSubImage3D']) { const real = gl[name].bind(gl); gl[name] = (...all) => { sent.push(all[name === 'texImage3D' ? 3 : 5]); real(...all) } }
        stage.setTables([mild, { size: wild.size, values: wild.values.slice() }]); out.again = read(after); out.sent = [...sent]
        // A mask that grows to the right and down, and a second one that is smaller than the picture. The second step reads what was there before the first.
        const grey = (side, value) => { const image = new ImageData(side, side); for (let y = 0; y < side; y++) for (let x = 0; x < side; x++) image.data.set([value(x, y), value(x, y), value(x, y), 255], 4 * (y * side + x)); return { image, width: side, height: side } }
        const slope = grey(${SIDE}, (x, y) => x + 3 * y), half = grey(2, (x, y) => 255 * y)
        stage.setTables([{ tables: [mild], keeps: true, mask: slope, strength: .5 }, { tables: [wild], fromBase: true, mask: half, strength: 1 }]); out.masked = read(after)
        stage.setTables([{ tables: [mild], keeps: true, mask: slope, strength: .5 }, { tables: [], fromBase: false }, { tables: [wild], fromBase: true }]); out.base = read(after)
        try { stage.setTables(Array.from({ length: 200 }, () => ({ tables: [], mask: grey(1, () => 0) }))) } catch (error) { out.crowded = error instanceof TooManyTextures }
        out.stays = read(after)
        out.longest = stage.longestTable
        answer.textContent = JSON.stringify(out)
      } catch (error) { answer.textContent = JSON.stringify({ error: String(error) }) }
    </script>`)
    const page = execFileSync(browser, ['--headless', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--dump-dom', pathToFileURL(join(folder, 'page.html')).href],
      { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 1 << 26 })
    const shown = JSON.parse(/<pre id="answer">(.*?)<\/pre>/s.exec(page)![1]) as Record<'one' | 'two' | 'small' | 'half' | 'before' | 'kept' | 'other' | 'again' | 'sent' | 'masked' | 'base' | 'stays', number[]> & { error?: string; longest: number; crowded?: boolean }
    assert.equal(shown.error, undefined)
    assert.ok(shown.longest >= 256)

    /** The browser reads the rows from the bottom. */
    const farthest = (actual: number[], wanted: Uint8Array, columns = [0, SIDE]) => {
      let most = 0
      for (let y = 0; y < SIDE; y++) for (let x = columns[0]; x < columns[1]; x++) for (let c = 0; c < 3; c++)
        most = Math.max(most, Math.abs(actual[4 * ((SIDE - 1 - y) * SIDE + x) + c] - wanted[3 * (y * SIDE + x) + c]))
      return most
    }
    // FFmpeg spreads the rounding of 16 to 8 bits over the neighbours, so one pixel can be two levels away; the picture as a whole cannot.
    const mean = expected.one.reduce((sum, value, index) => sum + shown.one[4 * ((SIDE - 1 - Math.floor(index / 3 / SIDE)) * SIDE + Math.floor(index / 3) % SIDE) + index % 3] - value, 0) / expected.one.length
    assert.ok(Math.abs(mean) < .3, `média: ${mean}`)
    assert.ok(farthest(shown.one, expected.one) <= 2, `uma tabela: ${farthest(shown.one, expected.one)}`)
    assert.ok(farthest(shown.two, expected.two) <= 2, `duas tabelas: ${farthest(shown.two, expected.two)}`)
    assert.deepEqual(shown.small, shown.one)
    assert.equal(farthest(shown.before, picture), 0)
    assert.ok(farthest(shown.kept, expected.first) <= 2, `a primeira nos dois lados: ${farthest(shown.kept, expected.first)}`)
    assert.ok(farthest(shown.other, expected.one, [0, SIDE / 2]) <= 2 && farthest(shown.other, expected.first, [SIDE / 2, SIDE]) <= 2, 'uma tabela de cada lado')
    assert.deepEqual([shown.sent, shown.again], [[wild.size], shown.two])
    const masked = expected.first.map((made, index) => {
      const [x, y] = [Math.floor(index / 3) % SIDE, Math.floor(index / 3 / SIDE)]
      const first = picture[index] + (made - picture[index]) * .5 * (x + 3 * y) / 255
      return Math.round(y < SIDE / 2 ? first : expected.one[index])
    })
    assert.ok(farthest(shown.masked, masked) <= 2, `com máscara: ${farthest(shown.masked, masked)}`)
    assert.ok(farthest(shown.base, expected.one) <= 2, `lendo a base: ${farthest(shown.base, expected.one)}`)
    // More than the card reads is said, and what was on the screen stays.
    assert.deepEqual([shown.crowded, shown.stays], [true, shown.base])
    assert.equal(farthest(shown.half, picture, [0, SIDE / 2]), 0)
    assert.ok(farthest(shown.half, expected.two, [SIDE / 2, SIDE]) <= 2)
  } finally { rmSync(folder, { recursive: true, force: true, maxRetries: 5 }) }
})
