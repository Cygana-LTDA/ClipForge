import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useOptionalDataSeries } from '../../../runtime/data.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { FootnoteView, WideFootnote } from './FootnoteView.tsx';
import { sourceFootnoteEntry, type SourceFootnoteProps } from './manifest.ts';
import { footnoteText } from './text.ts';

/** label.source-footnote v1 — static. */
export function SourceFootnote({ props }: { props: SourceFootnoteProps }) {
  const Note = useScreen().horizontal ? WideFootnote : FootnoteView;
  const series = useOptionalDataSeries(props.text === undefined ? props.dataRef : undefined);
  const color = useColor(props.color);
  const family = useFontFamily('body');
  const text = props.text ?? (series ? footnoteText(series.source, props.lang) : undefined);
  if (text === undefined) return null;
  return (
    <Note text={text} top={props.top} size={props.size} color={color} fontFamily={family}
      mark={{ prop: props.text !== undefined ? '/text' : '/dataRef', role: 'secondary', maxLines: sourceFootnoteEntry.props.text.maxLines }}
    />
  );
}
