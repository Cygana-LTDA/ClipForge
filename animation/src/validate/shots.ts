/**
 * A shot of a room that does not say when it starts, told before the render (docs/index.html#animacao-validacao): from the
 * version that takes `at` or `atWord` on, the schema asks for neither, and only the first shot may go without both (it
 * starts at frame 0). The render refuses the others in its first frame (`shotStarts`). C# twin: AnimationShotCheck.
 */
import type { CatalogEntry } from '../manifest/types.ts';
import type { IssueList } from './issues.ts';

export const SHOT_WITHOUT_START = 'props.shots.start_missing';

/** `props` as written in the document; what the schema refuses is skipped here, it has its own error. */
export function checkShots(entry: CatalogEntry, props: Record<string, unknown>, path: string, scene: string | undefined, issues: IssueList): void {
  const schema = entry.props.shots;
  const fields = schema?.type === 'list' && schema.of.type === 'object' ? schema.of.fields : {};
  if (!fields.at || fields.at.required || !fields.atWord || !Array.isArray(props.shots)) return;
  props.shots.forEach((shot, i) => {
    if (i === 0 || shot === null || typeof shot !== 'object' || Array.isArray(shot) || 'at' in shot || 'atWord' in shot) return;
    issues.error(SHOT_WITHOUT_START, `${path}/shots/${i}/at`, `Na cena "${scene ?? 'sem nome'}", a tomada ${i + 1} de ${entry.id} (shots/${i}) não diz quando começa.`, {
      hint: 'Escreva at (quadro, contado do começo da camada) ou atWord (índice da palavra). Só a primeira tomada pode ficar sem os dois.',
    });
  });
}
