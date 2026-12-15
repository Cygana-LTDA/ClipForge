import { textMark } from '../../runtime/text-marks.ts';
import { hookTokens } from '../keyword-pill/hook.ts';

export const KEYWORD_YELLOW = '#FFD60A';

/**
 * Wrapped centered statement shared by the story.* structures; `keyword` words come out in yellow. No text-shadow: these texts fade in and out,
 * and translucent text with a shadow breaks the double-render determinism (see keyword-pill/KeywordPill.tsx).
 * Contrast comes from the dim layer of the B-roll.
 */
export function Statement({ source, size, color, keywordColor, family, mark }: { source: string; size: number; color: string; keywordColor: string; family: string; mark: { prop: string; place?: string; maxLines: number } }) {
  const tokens = hookTokens(source);
  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'center', alignItems: 'baseline', columnGap: '0.26em', rowGap: '0.1em', fontFamily: family, fontSize: size, fontWeight: 900, lineHeight: 1.08, letterSpacing: '-0.01em', textAlign: 'center' }}>
      {tokens.map((token, index) =>
        token.kind === 'break' ? (
          <div key={index} style={{ flexBasis: '100%', height: 0 }} />
        ) : (
          <span key={index} {...textMark(mark)} style={{ color: token.keyword ? keywordColor : color }}>
            {token.text}
          </span>
        ),
      )}
    </div>
  );
}
