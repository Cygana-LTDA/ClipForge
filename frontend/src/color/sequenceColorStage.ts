/**
 * The picture with its colour, in the browser (docs/index.html#cor-tela). The server makes the tables and this only applies them, with the same
 * tetrahedra of the `lut3d` of FFmpeg, so that the preview and the render agree. It imports nothing: tests/sequenceColorStage.test.ts runs this
 * very file in a real browser against FFmpeg.
 */
export type StageTable = { size: number; values: Float32Array }
/** How much of a step enters at each point, in grey, as large as the recording or smaller. */
export type StageMask = { image: TexImageSource; width: number; height: number }
/**
 * Tables that go together. With a mask or a strength they are mixed with the picture that was there; without one, they take its place. `keeps`: the picture
 * that arrives at this step is the one that `fromBase` reads from here on. No tables at all change nothing.
 */
export type StageStep = { tables: StageTable[]; fromBase?: boolean; keeps?: boolean; mask?: StageMask; strength?: number }
type Side = readonly (StageTable | StageStep)[]
/** The same with the places of the textures, and of the strength among the numbers. */
type Drawn = { tables: number[]; fromBase: boolean; keeps: boolean; mask: number; share: number }
/** More textures than the card reads at once. The server draws such a picture. */
export class TooManyTextures extends Error {}
/** `split`: from 0 to 1, what is to the left of it shows as before. 0 is all with the new colour, 1 is all as before. */
export type StageView = { split: number; clipping: boolean }

const VERTEX = `#version 300 es
out vec2 place;
void main() {
  vec2 corner = vec2(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0);
  place = vec2(corner.x + 1.0, 1.0 - corner.y) / 2.0;
  gl_Position = vec4(corner, 0.0, 1.0);
}`

const lines = (side: Drawn[]) => side.map(({ tables, fromBase, keeps, mask, share }) => {
  const through = (name: string) => tables.map(index => `${name} = graded(table${index}, ${name});`).join(' ')
  // Between steps that mix, everything is cut to 0 and 1, as the render does.
  const keep = keeps ? 'base = clamp(value, 0.0, 1.0); ' : ''
  if (share < 0 && !fromBase) return keep + through('value')
  if (share < 0) return `${keep}value = base; ${through('value')}`
  return `${keep}value = clamp(value, 0.0, 1.0); made = ${fromBase ? 'base' : 'value'}; ${through('made')} value = mix(value, clamp(made, 0.0, 1.0), share${share}${mask < 0 ? '' : ` * covered(mask${mask})`});`
}).join('\n    ')

/**
 * One sampler a table: GLSL ES has no index that changes inside a loop for them. Read point by point, so no filter of floats is needed. `after` and
 * `before`: what each side goes through, in order.
 */
const fragment = (tables: number, masks: number, shares: number, after: Drawn[], before: Drawn[]) => `#version 300 es
precision highp float;
precision highp int;
precision highp sampler2D;
precision highp sampler3D;
in vec2 place;
out vec4 color;
uniform sampler2D picture;
uniform float split;
uniform bool clipping;
${Array.from({ length: tables }, (_, index) => `uniform sampler3D table${index};`).join('\n')}
${Array.from({ length: masks }, (_, index) => `uniform sampler2D mask${index};`).join('\n')}
${Array.from({ length: shares }, (_, index) => `uniform float share${index};`).join('\n')}

float covered(sampler2D mask) {
  ivec2 size = textureSize(mask, 0);
  return texelFetch(mask, min(ivec2(place * vec2(size)), size - 1), 0).r;
}

vec3 graded(sampler3D table, vec3 value) {
  int size = textureSize(table, 0).x;
  // FFmpeg also keeps the place inside the table and lets the answer go past 0 and 1.
  vec3 at = clamp(value, 0.0, 1.0) * float(size - 1);
  ivec3 low = ivec3(at);
  ivec3 high = min(low + 1, size - 1);
  vec3 d = at - vec3(low);
  vec3 first = texelFetch(table, low, 0).rgb;
  vec3 last = texelFetch(table, high, 0).rgb;
  ivec3 b, c;
  float most, middle, least;
  if (d.r > d.g) {
    if (d.g > d.b) { most = d.r; middle = d.g; least = d.b; b = ivec3(high.r, low.g, low.b); c = ivec3(high.r, high.g, low.b); }
    else if (d.r > d.b) { most = d.r; middle = d.b; least = d.g; b = ivec3(high.r, low.g, low.b); c = ivec3(high.r, low.g, high.b); }
    else { most = d.b; middle = d.r; least = d.g; b = ivec3(low.r, low.g, high.b); c = ivec3(high.r, low.g, high.b); }
  } else {
    if (d.b > d.g) { most = d.b; middle = d.g; least = d.r; b = ivec3(low.r, low.g, high.b); c = ivec3(low.r, high.g, high.b); }
    else if (d.b > d.r) { most = d.g; middle = d.b; least = d.r; b = ivec3(low.r, high.g, low.b); c = ivec3(low.r, high.g, high.b); }
    else { most = d.g; middle = d.r; least = d.b; b = ivec3(low.r, high.g, low.b); c = ivec3(high.r, high.g, low.b); }
  }
  return (1.0 - most) * first + (most - middle) * texelFetch(table, b, 0).rgb + (middle - least) * texelFetch(table, c, 0).rgb + least * last;
}

void main() {
  ivec2 size = textureSize(picture, 0);
  vec3 value = texelFetch(picture, min(ivec2(place * vec2(size)), size - 1), 0).rgb;
  vec3 base = value;
  vec3 made;
  if (place.x >= split) {
    ${lines(after)}
  } else {
    ${lines(before)}
  }
  // Only after the last one: what a table left above 1 can still come back in the next.
  value = clamp(value, 0.0, 1.0);
  if (clipping) {
    if (max(value.r, max(value.g, value.b)) > 254.5 / 255.0) value = vec3(1.0, 0.16, 0.12);
    else if (max(value.r, max(value.g, value.b)) < 0.5 / 255.0) value = vec3(0.1, 0.4, 1.0);
  }
  color = vec4(value, 1.0);
}`

export class ColorStage {
  readonly canvas: HTMLCanvasElement
  private readonly gl: WebGL2RenderingContext
  private readonly programs = new Map<string, WebGLProgram>()
  private picture: WebGLTexture | null = null
  private source: TexImageSource | null = null
  private size = { width: 0, height: 0 }
  private sides: { after: Side; before: Side } = { after: [], before: [] }
  private order: { after: Drawn[]; before: Drawn[]; shares: number[] } = { after: [], before: [], shares: [] }
  private textures: { size: number; texture: WebGLTexture; values: Float32Array }[] = []
  private masks: { texture: WebGLTexture; image: TexImageSource }[] = []
  private small: { width: number; height: number; buffer: WebGLFramebuffer; texture: WebGLTexture } | null = null
  private readonly lost: (event: Event) => void
  private readonly restored: () => void

  /** Throws when this browser has no WebGL2. `onLost(false)` says that the card came back and everything was sent again. */
  constructor(canvas: HTMLCanvasElement, onLost: (lost: boolean) => void) {
    this.canvas = canvas
    const gl = canvas.getContext('webgl2', { alpha: false, antialias: false, depth: false, stencil: false, preserveDrawingBuffer: true })
    if (!gl) throw new Error('Este navegador não tem WebGL2.')
    this.gl = gl
    this.lost = event => {
      // Without this the browser never gives the context back.
      event.preventDefault()
      this.programs.clear()
      this.picture = this.small = null
      this.textures = []
      this.masks = []
      onLost(true)
    }
    this.restored = () => {
      if (this.source) this.setPicture(this.source, this.size.width, this.size.height)
      this.setTables(this.sides.after, this.sides.before)
      onLost(false)
    }
    canvas.addEventListener('webglcontextlost', this.lost)
    canvas.addEventListener('webglcontextrestored', this.restored)
  }

  /** The longest side a table may have on this card: 256 is the least that WebGL2 promises. */
  get longestTable() { return this.gl.getParameter(this.gl.MAX_3D_TEXTURE_SIZE) as number }
  get isLost() { return this.gl.isContextLost() }

  setPicture(source: TexImageSource, width: number, height: number) {
    const { gl } = this
    this.source = source
    const same = this.picture && this.size.width === width && this.size.height === height
    this.size = { width, height }
    if (gl.isContextLost()) return
    if (width > gl.getParameter(gl.MAX_TEXTURE_SIZE) || height > gl.getParameter(gl.MAX_TEXTURE_SIZE)) throw new Error('A imagem é maior do que a placa de vídeo aceita.')
    if (this.canvas.width !== width) this.canvas.width = width
    if (this.canvas.height !== height) this.canvas.height = height
    this.picture ??= this.texture(gl.TEXTURE_2D)
    gl.activeTexture(gl.TEXTURE0)
    gl.bindTexture(gl.TEXTURE_2D, this.picture)
    // The numbers of the file, without a colour profile or an alpha in between.
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE)
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false)
    if (same) gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, gl.RGBA, gl.UNSIGNED_BYTE, source)
    else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, source)
  }

  /** In the order they are applied. None is the picture as it was recorded. `before`: the ones of the other side of the split, where the same table may be too. */
  setTables(after: Side, before: Side = []) {
    const { gl } = this
    const [tables, masks, shares]: [StageTable[], StageMask[], number[]] = [[], [], []]
    const place = <T>(list: T[], item: T, same: (other: T) => boolean) => { const at = list.findIndex(same); return at < 0 ? list.push(item) - 1 : at }
    const drawn = (side: Side): Drawn[] => side.map(item => ('values' in item ? { tables: [item] } : item)).map(({ tables: own, fromBase = false, keeps = false, mask, strength }: StageStep) => ({
      tables: own.map(table => place(tables, table, ({ values }) => values === table.values)), fromBase, keeps, mask: mask ? place(masks, mask, ({ image }) => image === mask.image) : -1,
      share: mask || strength !== undefined ? shares.push(strength ?? 1) - 1 : -1 }))
    const order = { after: drawn(after), before: drawn(before), shares }
    const big = tables.find(({ size }) => size > this.longestTable)
    if (big && !gl.isContextLost()) throw new Error(`A tabela de cor tem ${big.size} pontos de lado, e a placa de vídeo aceita até ${this.longestTable}.`)
    if (!gl.isContextLost() && 1 + tables.length + masks.length > (gl.getParameter(gl.MAX_TEXTURE_IMAGE_UNITS) as number)) throw new TooManyTextures('São camadas com máscara demais para a placa de vídeo juntar.')
    this.sides = { after, before }
    this.order = order
    if (gl.isContextLost()) return
    for (const { texture } of this.masks.splice(masks.length)) gl.deleteTexture(texture)
    masks.forEach(({ image }, index) => {
      if (this.masks[index]?.image === image) return
      gl.activeTexture(gl.TEXTURE0)
      const texture = this.masks[index]?.texture ?? this.texture(gl.TEXTURE_2D)
      gl.bindTexture(gl.TEXTURE_2D, texture)
      gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE)
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false)
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, image)
      this.masks[index] = { texture, image }
    })
    for (const { texture } of this.textures.splice(tables.length)) gl.deleteTexture(texture)
    tables.forEach(({ size, values }, index) => {
      gl.activeTexture(gl.TEXTURE1 + index)
      const kept = this.textures[index]
      // The conversion of a recording has 26 MB and stands still while the other controls move: what the card already has is not sent again.
      if (kept?.values === values) return
      if (kept?.size === size) {
        kept.values = values
        gl.bindTexture(gl.TEXTURE_3D, kept.texture)
        gl.texSubImage3D(gl.TEXTURE_3D, 0, 0, 0, 0, size, size, size, gl.RGB, gl.FLOAT, values)
        return
      }
      if (kept) gl.deleteTexture(kept.texture)
      const texture = this.texture(gl.TEXTURE_3D)
      gl.texImage3D(gl.TEXTURE_3D, 0, gl.RGB32F, size, size, size, 0, gl.RGB, gl.FLOAT, values)
      this.textures[index] = { size, texture, values }
    })
  }

  draw(view: StageView) {
    const { gl, canvas } = this
    if (!this.picture || gl.isContextLost()) return
    gl.bindFramebuffer(gl.FRAMEBUFFER, null)
    this.paint(view, canvas.width, canvas.height)
  }

  /** A copy of the picture for the scopes and the dropper: rows from the bottom, four bytes a pixel. Null while there is no picture. */
  read(graded: boolean, width: number, height: number): Uint8Array<ArrayBuffer> | null {
    const { gl } = this
    if (!this.picture || gl.isContextLost()) return null
    if (this.small?.width !== width || this.small.height !== height) {
      if (this.small) { gl.deleteFramebuffer(this.small.buffer); gl.deleteTexture(this.small.texture) }
      gl.activeTexture(gl.TEXTURE0)
      const texture = this.texture(gl.TEXTURE_2D)
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, width, height, 0, gl.RGBA, gl.UNSIGNED_BYTE, null)
      const buffer = gl.createFramebuffer()
      gl.bindFramebuffer(gl.FRAMEBUFFER, buffer)
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0)
      this.small = { width, height, buffer, texture }
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.small.buffer)
    this.paint({ split: graded ? 0 : 1.1, clipping: false }, width, height)
    const pixels = new Uint8Array(4 * width * height)
    gl.readPixels(0, 0, width, height, gl.RGBA, gl.UNSIGNED_BYTE, pixels)
    gl.bindFramebuffer(gl.FRAMEBUFFER, null)
    return pixels
  }

  close() {
    const { gl, canvas } = this
    canvas.removeEventListener('webglcontextlost', this.lost)
    canvas.removeEventListener('webglcontextrestored', this.restored)
    for (const { texture } of [...this.textures, ...this.masks]) gl.deleteTexture(texture)
    if (this.picture) gl.deleteTexture(this.picture)
    if (this.small) { gl.deleteFramebuffer(this.small.buffer); gl.deleteTexture(this.small.texture) }
    for (const program of this.programs.values()) gl.deleteProgram(program)
    // The browser keeps the canvas in the memory of the card for as long as it likes, and up to 16 of them. Only of one that left the page: React in
    // development closes a stage and makes another on the same canvas, which has one context for life.
    setTimeout(() => { if (!canvas.isConnected) gl.getExtension('WEBGL_lose_context')?.loseContext() })
  }

  private paint({ split, clipping }: StageView, width: number, height: number) {
    const { gl } = this
    const program = this.program()
    gl.useProgram(program)
    gl.activeTexture(gl.TEXTURE0)
    gl.bindTexture(gl.TEXTURE_2D, this.picture)
    gl.uniform1i(gl.getUniformLocation(program, 'picture'), 0)
    this.textures.forEach(({ texture }, index) => {
      gl.activeTexture(gl.TEXTURE1 + index)
      gl.bindTexture(gl.TEXTURE_3D, texture)
      gl.uniform1i(gl.getUniformLocation(program, `table${index}`), 1 + index)
    })
    this.masks.forEach(({ texture }, index) => {
      const unit = 1 + this.textures.length + index
      gl.activeTexture(gl.TEXTURE0 + unit)
      gl.bindTexture(gl.TEXTURE_2D, texture)
      gl.uniform1i(gl.getUniformLocation(program, `mask${index}`), unit)
    })
    this.order.shares.forEach((share, index) => gl.uniform1f(gl.getUniformLocation(program, `share${index}`), share))
    gl.uniform1f(gl.getUniformLocation(program, 'split'), split >= 1 ? 1.1 : split)
    gl.uniform1i(gl.getUniformLocation(program, 'clipping'), clipping ? 1 : 0)
    gl.disable(gl.DITHER)
    gl.viewport(0, 0, width, height)
    gl.drawArrays(gl.TRIANGLES, 0, 3)
  }

  private texture(target: number): WebGLTexture {
    const { gl } = this
    const texture = gl.createTexture()
    gl.bindTexture(target, texture)
    for (const name of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(target, name, gl.NEAREST)
    for (const name of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T, gl.TEXTURE_WRAP_R]) gl.texParameteri(target, name, gl.CLAMP_TO_EDGE)
    return texture
  }

  private program(): WebGLProgram {
    const { gl, order: { after, before, shares } } = this
    const name = JSON.stringify([after, before])
    const known = this.programs.get(name)
    if (known) return known
    const program = gl.createProgram()
    for (const [type, text] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, fragment(this.textures.length, this.masks.length, shares.length, after, before)]] as const) {
      const shader = gl.createShader(type)!
      gl.shaderSource(shader, text)
      gl.compileShader(shader)
      gl.attachShader(program, shader)
      gl.deleteShader(shader)
    }
    gl.linkProgram(program)
    if (!gl.getProgramParameter(program, gl.LINK_STATUS) && !gl.isContextLost()) throw new Error('A placa de vídeo não montou a prévia. ' + (gl.getProgramInfoLog(program) ?? ''))
    this.programs.set(name, program)
    return program
  }
}
