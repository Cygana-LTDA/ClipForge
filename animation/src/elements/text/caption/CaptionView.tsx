/**
 * Caption drawing for one frame. Everything here is a function of the
 * absolute frame and the chunk computed by chunks.ts; no state, no
 * measurement. Each word is its own text box marked for the layout lint
 * (role `caption`), so the contrast rule judges every color it is drawn in
 * (spoken white and upcoming gray in `progressive`, the keyword pill in
 * `pill`).
 */

import type { CSSProperties } from 'react';
import type { ResolvedWord } from '../../../composition/types.ts';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark, type TextMark } from '../../../runtime/text-marks.ts';
import { Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { selectionReveal } from '../selection-box/geometry.ts';
import { SelectionOutline } from '../selection-box/SelectionOutline.tsx';
import { useTitleFace } from '../shared/face.ts';
import { repaintKey } from '../shared/repaint.ts';
import { displayWord, type CaptionCase, type CaptionChunk, type CaptionMode } from './chunks.ts';
import { CAPTION_MODE_STYLE, CAPTION_SIDE_INSET, CAPTION_WORD_GAP, punchFontSize, WIDE_CAPTION, WIDE_CAPTION_SIZE, wideCaptionLines } from './layout.ts';

export interface CaptionColors {
  text: string;
  keyword: string;
  upcoming: string;
  /** Background, for the hollow SelectionBox handles. */
  background: string;
  /** Letters inside the pill of a keyword. */
  keywordText: string;
}

export interface CaptionViewProps {
  chunk: CaptionChunk | null;
  /** Absolute frame (the words' frames are absolute). */
  frame: number;
  mode: CaptionMode;
  keywords: ReadonlySet<number>;
  textCase: CaptionCase;
  y?: number;
  size?: number;
  colors: CaptionColors;
  fontFamily: string;
  /** Mark of every word: prop that produces the text (the mode) and the one that places it (y). */
  mark: TextMark;
}

/** Hard outline for punch: 8 offsets of black plus a drop shadow (no -webkit-text-stroke, which eats the glyph). */
const PUNCH_SHADOW = [
  [-5, 0],
  [5, 0],
  [0, -5],
  [0, 5],
  [-4, -4],
  [4, -4],
  [-4, 4],
  [4, 4],
]
  .map(([x, y]) => `${x}px ${y}px 0 #000`)
  .concat('0 10px 0 rgba(0,0,0,0.55)')
  .join(', ');

// Hard (unblurred) shadow: a blurred text-shadow came out different depending on the
// previous frame drawn (seek order) in chrome-headless-shell, breaking the double-render
// determinism of docs/index.html#animacao-pacote. Keep text shadows at blur 0.
const SOFT_SHADOW = '0 4px 0 rgba(0,0,0,0.7)';

/** Entrance of a chunk at `t` frames after it appears (pure, exported for tests). */
export function chunkEntrance(mode: CaptionMode, t: number): { scale: number; opacity: number; dy: number } {
  switch (mode) {
    case 'punch':
      return { scale: interpolate(t, [0, 5], [0.8, 1], { easing: Easing.out(Easing.back(2.2)) }), opacity: 1, dy: 0 };
    case 'pill':
      return { scale: 1, opacity: interpolate(t, [0, 4], [0, 1]), dy: interpolate(t, [0, 5], [14, 0], { easing: Easing.out(Easing.cubic) }) };
    case 'minimal':
      return { scale: 1, opacity: interpolate(t, [0, 4], [0, 1]), dy: 0 };
    case 'progressive':
      return { scale: 1, opacity: 1, dy: 0 };
  }
}

/** Scale of the keyword pill `t` frames after its word starts (hidden before). */
export function keywordPillScale(t: number): number {
  return t < 0 ? 0 : interpolate(t, [0, 5], [0.85, 1], { easing: Easing.out(Easing.back(2)) });
}

function wordStyle(mode: CaptionMode, word: ResolvedWord, frame: number, keyword: boolean, colors: CaptionColors): CSSProperties {
  switch (mode) {
    case 'punch':
      return { color: keyword ? colors.keyword : colors.text, textShadow: PUNCH_SHADOW };
    case 'minimal':
      // Flat, no shadow (§8.1). A shadow under the thin weight-300 glyphs came out
      // different with the seek order, breaking double-render determinism.
      return { color: keyword ? colors.keyword : colors.text };
    case 'pill': {
      const t = frame - word.startFrame;
      if (!keyword || t < 0) return { color: colors.text, textShadow: SOFT_SHADOW };
      return {
        color: colors.keywordText,
        background: colors.keyword,
        borderRadius: '0.6em',
        padding: '0.04em 0.3em 0.1em',
        transform: `scale(${keywordPillScale(t).toFixed(5)})`,
      };
    }
    case 'progressive':
      return { color: frame >= word.startFrame ? colors.text : colors.upcoming };
  }
}

export function CaptionView({ chunk, frame, mode, keywords, textCase, y, size, colors, fontFamily, mark }: CaptionViewProps) {
  const { horizontal } = useScreen();
  const face = useTitleFace();
  if (!chunk) return null;
  const style = CAPTION_MODE_STYLE[mode];
  const texts = chunk.words.map((word) => displayWord(word.text, mode, textCase));
  const entrance = chunkEntrance(mode, frame - chunk.showFrom);
  const drawWord = (word: ResolvedWord, i: number) => {
    const keyword = keywords.has(word.index);
    const reveal = mode === 'progressive' && keyword ? selectionReveal(frame - word.startFrame, 5) : null;
    const pill = mode === 'pill' && keyword ? keywordPillScale(frame - word.startFrame) : 1;
    return (
      <span key={repaintKey(horizontal, word.index, pill) ?? word.index} {...textMark(mark)} style={{ position: 'relative', display: 'inline-block', ...wordStyle(mode, word, frame, keyword, colors) }}>
        {texts[i]}
        {reveal?.visible && (
          <SelectionOutline key={repaintKey(horizontal, reveal.scale, reveal.opacity)} color={colors.keyword} pad={10} scale={reveal.scale} opacity={reveal.opacity} handles handleFill={colors.background} />
        )}
      </span>
    );
  };
  const letterSpacing = mode === 'minimal' ? '0.01em' : '-0.01em';
  if (horizontal) {
    const marked = new Set(chunk.words.flatMap((word, i) => (keywords.has(word.index) ? [i] : [])));
    const wide = wideCaptionLines(face, mode, texts, marked, size ?? WIDE_CAPTION_SIZE[mode]);
    const moving = entrance.dy !== 0 || entrance.scale !== 1;
    return (
      <div
        key={repaintKey(horizontal, entrance.opacity, entrance.dy, entrance.scale)}
        style={{
          position: 'absolute',
          left: WIDE_CAPTION.x - WIDE_CAPTION.width / 2,
          top: (y ?? WIDE_CAPTION.y) - WIDE_CAPTION.height / 2,
          width: WIDE_CAPTION.width,
          height: WIDE_CAPTION.height,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          fontFamily,
          fontSize: wide.size,
          fontWeight: style.weight,
          lineHeight: style.lineHeight,
          letterSpacing,
          whiteSpace: 'nowrap',
          ...(entrance.opacity < 1 && { opacity: entrance.opacity }),
          ...(moving && { transform: `translateY(${entrance.dy.toFixed(3)}px) scale(${entrance.scale.toFixed(5)})` }),
        }}
      >
        {wide.lines.map((line) => (
          <div key={line[0]} style={{ display: 'flex', alignItems: 'baseline', columnGap: `${CAPTION_WORD_GAP}em` }}>
            {line.map((i) => drawWord(chunk.words[i], i))}
          </div>
        ))}
      </div>
    );
  }
  const fontSize = mode === 'punch' ? punchFontSize(texts.join(' '), size ?? style.size) : (size ?? style.size);
  return (
    <div
      style={{
        position: 'absolute',
        left: CAPTION_SIDE_INSET,
        right: CAPTION_SIDE_INSET,
        top: y ?? style.y,
        display: 'flex',
        flexWrap: mode === 'punch' ? 'nowrap' : 'wrap',
        justifyContent: 'center',
        alignItems: 'baseline',
        columnGap: `${CAPTION_WORD_GAP}em`,
        fontFamily,
        fontSize,
        fontWeight: style.weight,
        lineHeight: style.lineHeight,
        letterSpacing,
        whiteSpace: 'nowrap',
        opacity: entrance.opacity,
        transform: `translateY(-50%) translateY(${entrance.dy.toFixed(3)}px) scale(${entrance.scale.toFixed(5)})`,
      }}
    >
      {chunk.words.map(drawWord)}
    </div>
  );
}
