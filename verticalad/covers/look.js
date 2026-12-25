// The look of a cover that capa.json may choose, in the file or in one of `covers`. Each absent field is the
// approved state of 04/12/2026, and the page of a cover without any of them does not change by a byte.
// - title: {color, size, minSize, weight, case, lineHeight, letterSpacing, shadow: "none"}
// - pillInk: "#RRGGBB"
// - backgroundColor: "#RRGGBB", under the photo
// - shade: "none" or {color, top, bottom, edges}: the dark gradients; each strength is 0 (off) to 1 (today's)
// - edge: "none" or "#RRGGBB", the thin line at y 1060
// - textArea: {left, right, align}, margins in px; the title shrinks to fit between them
// - logoAlign: "left" | "center" | "right", inside the same margins when it is not centred
// The safe areas are not a rule of this file: cover.js only warns.
const HEX = /^#[0-9A-Fa-f]{6}$/;
const FIELDS = ['title', 'pillInk', 'backgroundColor', 'shade', 'edge', 'textArea', 'logoAlign'];
const ALIGN = ['left', 'center', 'right'];
const CASE = { upper: 'uppercase', lower: 'lowercase', none: 'none' };

const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)).join(',');

function fail(where, rule, got) { throw new Error(`capa.json ${where} ${rule}, veio ${JSON.stringify(got)}`); }
function color(v, where) { if (typeof v !== 'string' || !HEX.test(v)) fail(where, 'deve ser "#RRGGBB"', v); return v; }
function number(v, where, lo, hi) {
  if (typeof v !== 'number' || !(v >= lo && v <= hi)) fail(where, `deve ser um número de ${lo} a ${hi}`, v);
  return v;
}
function one(v, where, names) { if (!names.includes(v)) fail(where, `deve ser ${names.join(', ')}`, v); return v; }
function object(v, where, keys) {
  if (!v || typeof v !== 'object' || Array.isArray(v)) fail(where, `deve ser um objeto {${keys.join(', ')}}`, v);
  const extra = Object.keys(v).filter(k => !keys.includes(k));
  if (extra.length) fail(where, `aceita ${keys.join(', ')}`, extra);
  return v;
}

/** CSS pieces and numbers of one cover: `c` wins over `cfg` (the whole file), field by field. */
function look(c, cfg = {}) {
  const o = {};
  for (const k of FIELDS) { const v = c[k] !== undefined ? c[k] : cfg[k]; if (v !== undefined) o[k] = v; }

  const t = o.title === undefined ? {} : object(o.title, 'title',
    ['color', 'size', 'minSize', 'weight', 'case', 'lineHeight', 'letterSpacing', 'shadow']);
  // 1 to 1080 px: no letter wider than the canvas; 100-900 is what @font-face declares
  const size = t.size === undefined ? 124 : number(t.size, 'title.size', 1, 1080);
  const minSize = t.minSize === undefined ? Math.min(80, size) : number(t.minSize, 'title.minSize', 1, size);
  const ink = t.color === undefined ? '#fff' : color(t.color, 'title.color');
  const weight = t.weight === undefined ? 800 : number(t.weight, 'title.weight', 100, 900);
  const lineHeight = t.lineHeight === undefined ? 1.12 : number(t.lineHeight, 'title.lineHeight', 0.5, 3);
  const spacing = t.letterSpacing === undefined ? -1 : number(t.letterSpacing, 'title.letterSpacing', -100, 100);
  if (t.shadow !== undefined) one(t.shadow, 'title.shadow', ['none']);
  const letters = t.case === undefined ? '' : ` text-transform: ${CASE[one(t.case, 'title.case', Object.keys(CASE))]};`;

  const paper = o.backgroundColor === undefined ? '#0A0A0A' : color(o.backgroundColor, 'backgroundColor');
  let shade = '';
  if (o.shade !== 'none') {
    const s = o.shade === undefined ? {} : object(o.shade, 'shade', ['color', 'top', 'bottom', 'edges']);
    const tone = s.color === undefined ? paper : color(s.color, 'shade.color');
    const part = k => (s[k] === undefined ? 1 : number(s[k], `shade.${k}`, 0, 1));
    // the alphas are text, so that a cover at full strength keeps the approved page as it was written
    const a = (v, k) => `rgba(${rgb(tone)},${part(k) === 1 ? v : +(v * part(k)).toFixed(3)})`;
    const solid = part('bottom') === 1 ? tone : a('1', 'bottom');
    shade = ` background:
  linear-gradient(to bottom, ${a('.96', 'top')} 0, ${a('.82', 'top')} 260px, ${a('.35', 'top')} 480px, ${a('0', 'top')} 620px),
  linear-gradient(to top, ${solid} 0, ${a('.97', 'bottom')} 420px, ${a('.80', 'bottom')} 700px, ${a('.25', 'bottom')} 960px, ${a('0', 'bottom')} 1080px),
  radial-gradient(ellipse 140% 70% at 50% 45%, ${a('0', 'edges')} 55%, ${a('.55', 'edges')} 100%);`;
  }
  const line = o.edge === 'none' ? null : rgb(o.edge === undefined ? '#FFFFFF' : color(o.edge, 'edge'));

  const area = o.textArea === undefined ? {} : object(o.textArea, 'textArea', ['left', 'right', 'align']);
  const left = area.left === undefined ? 140 : number(area.left, 'textArea.left', 0, 1079);
  const right = area.right === undefined ? 140 : number(area.right, 'textArea.right', 0, 1079);
  if (left + right >= 1080) fail('textArea', 'não deixa largura para o texto (left + right < 1080)', area);
  const align = area.align === undefined ? 'center' : one(area.align, 'textArea.align', ALIGN);
  const logo = o.logoAlign === undefined ? 'center' : one(o.logoAlign, 'logoAlign', ALIGN);

  return {
    paper, shade, left, right, align, width: 1080 - left - right, size, minSize,
    title: `color: ${ink}; font-weight: ${weight}; font-size: ${size}px; line-height: ${lineHeight}; letter-spacing: ${spacing}px;${letters}`,
    titleShadow: t.shadow === 'none' ? 'none' : '0 6px 28px rgba(0,0,0,.65)',
    pillInk: o.pillInk === undefined ? '#fff' : color(o.pillInk, 'pillInk'),
    edge: line === null ? 'none' : `linear-gradient(90deg, rgba(${line},0), rgba(${line},.35) 50%, rgba(${line},0))`,
    logoBox: logo === 'center' ? 'left: 0; right: 0;' : `left: ${left}px; right: ${right}px;`,
    logoAlign: { left: 'flex-start', center: 'center', right: 'flex-end' }[logo],
  };
}

module.exports = { look, FIELDS };
