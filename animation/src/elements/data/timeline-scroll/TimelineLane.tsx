import { useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCardStyle } from '../../shared/card.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { fitLines, fitSize, placeWords } from '../../text/shared/glyphs.ts';
import { LANE_SLOTS, laneOutside, laneStart } from './logic.ts';
import type { TimelineScrollProps } from './manifest.ts';

const GAP = 54;
/** Two cards alone do not stretch over the whole screen. */
const WIDEST = 760;
const PAD = 32;
const LINE = 8;
const NODE = 36;
const CURRENT_NODE = 52;
/** From the line to the top of the card. */
const STEM = 66;
const TITLE = { size: 128, line: 1.1 };
const TEXT = { size: 48, least: 40, line: 1.2, gap: 16, maxLines: 3 };

const wordsOf = (text: string) => text.split(/\s+/u).filter((word) => word !== '');

/**
 * data.timeline-scroll on the horizontal: the line runs from left to right and each card hangs from its node. Up to
 * three cards at a time; with more, the line goes on past the edge of the screen.
 */
export function TimelineLane({ props, position, current }: { props: TimelineScrollProps; position: number; current: number }) {
  const { width: screen, textArea } = useScreen();
  const surface = useSurface();
  const face = useTitleFace();
  const card = useCardStyle();
  const display = useFontFamily('display');
  const body = useFontFamily('body');
  const count = props.items.length;
  const slots = Math.min(LANE_SLOTS, count);
  const width = Math.min(WIDEST, Math.floor((textArea.right - textArea.left - (slots - 1) * GAP) / slots));
  const pitch = width + GAP;
  const inner = width - 2 * PAD;

  // One size for every title and one for every text. The title face, heavier, never measures less than the body.
  const titleSize = Math.min(...props.items.map(({ title }) => fitSize(face, title, inner, TITLE.size)));
  const texts = props.items.flatMap(({ text }) => (text === undefined ? [] : [wordsOf(text)]));
  const textSize = Math.min(TEXT.size, ...texts.map((words) => fitLines(face, words, inner, TEXT.maxLines, TEXT.size, TEXT.least)));
  const textLines = Math.max(0, ...texts.map((words) => placeWords(face, words, textSize, inner).length));
  const height = Math.round(2 * PAD + titleSize * TITLE.line + (textLines === 0 ? 0 : TEXT.gap + textLines * textSize * TEXT.line));

  const lineY = Math.round(props.y - (CURRENT_NODE / 2 + STEM + height) / 2 + CURRENT_NODE / 2);
  const cardTop = lineY + STEM;
  const start = laneStart(position, count);
  const centerOf = (item: number) => screen / 2 + (item - start - (slots - 1) / 2) * pitch;
  const clamp = (x: number) => Math.max(0, Math.min(screen, x));
  const from = clamp(centerOf(0));
  const px = (value: number) => Number(value.toFixed(3));
  const bar = (to: number, color: string) => <div style={{ position: 'absolute', left: px(from), top: lineY - LINE / 2, width: px(Math.max(0, clamp(to) - from)), height: LINE, background: color }} />;
  return (
    <>
      {bar(centerOf(count - 1), surface.track)}
      {/* The part already travelled ends where the camera is. */}
      {bar(centerOf(position), surface.outline)}
      {props.items.map((item, index) => {
        const x = centerOf(index);
        const outside = laneOutside(index, start, count);
        if (outside >= 1) return null;
        const active = index === current;
        const full = active && props.current === 'block';
        const node = active ? CURRENT_NODE : NODE;
        const color = index <= current ? surface.outline : surface.track;
        // Text is only drawn while it is inside the text area: past its padding, the card goes on alone.
        const written = outside * pitch <= PAD;
        return (
          <div key={index}>
            <div style={{ position: 'absolute', left: px(x - node / 2), top: lineY - node / 2, width: node, height: node, borderRadius: node, background: color }} />
            <div style={{ position: 'absolute', left: px(x - LINE / 2), top: lineY, width: LINE, height: STEM, background: color }} />
            <div style={{ position: 'absolute', left: px(x - width / 2), top: cardTop, width, height, boxSizing: 'border-box', padding: PAD, display: 'flex', flexDirection: 'column', gap: TEXT.gap, ...card, ...(full ? { background: surface.block.fill } : {}), ...(outside > 0 ? { opacity: px(1 - outside) } : {}) }}>
              {written && (
                <div {...textMark({ prop: `/items/${index}/title`, place: '/y', maxLines: 1 })} style={{ fontFamily: display, fontWeight: face.weight, fontSize: titleSize, lineHeight: TITLE.line, color: full ? surface.block.ink : active ? surface.card.accent : surface.card.ink, whiteSpace: 'nowrap' }}>
                  {item.title}
                </div>
              )}
              {written && item.text !== undefined && (
                <div {...textMark({ prop: `/items/${index}/text`, place: '/y', maxLines: TEXT.maxLines })} style={{ fontFamily: body, fontWeight: 500, fontSize: textSize, lineHeight: TEXT.line, color: full ? surface.block.ink : surface.card.inkSoft }}>
                  {item.text}
                </div>
              )}
            </div>
          </div>
        );
      })}
      <FullFrameGuard />
    </>
  );
}
