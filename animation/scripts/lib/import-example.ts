// Saves an example document in a project of the API. The ids of the assets in examples/ exist only in the tests: the API
// gives a new one to each file it imports, and the document is saved with those.
import { ExampleError } from './example-error.ts';

export interface ImportFile {
  /** Id the document uses for it. */
  assetId: string;
  fileName: string;
  read: () => Uint8Array;
}

export interface ImportRequest {
  /** `http://127.0.0.1:5187` or another address of the API. */
  api: string;
  /** The document as text: only the ids change, so the saved revision reads like the file. */
  documentText: string;
  files: readonly ImportFile[];
  /** Name of the new project, or the id of one that exists. */
  project: { name: string } | { id: string };
}

export interface Imported {
  projectId: string;
  revisionId: string;
  revisionNumber: number;
  /** Id of the example and the one the API gave. */
  assets: { fileName: string; from: string; to: string }[];
  warnings: string[];
}

interface Issue {
  severity: string;
  code: string;
  path: string;
  message: string;
}

const lines = (issues: readonly Issue[] = []) => issues.map((issue) => `  ${issue.severity} ${issue.code} ${issue.path}: ${issue.message}`);

export function withAssetIds(text: string, ids: readonly { from: string; to: string }[]): string {
  return ids.reduce((now, { from, to }) => now.replace(new RegExp(from, 'gi'), to), text);
}

export async function importExample({ api, documentText, files, project }: ImportRequest, call: typeof fetch = fetch): Promise<Imported> {
  const base = `${api.replace(/\/+$/, '')}/api/animation`;
  const post = async (route: string, body: string | Uint8Array, type: string) => {
    let response;
    try {
      response = await call(base + route, { method: 'POST', headers: { 'content-type': type }, body: body as BodyInit });
    } catch {
      throw new ExampleError(`a API não respondeu em ${api}. Abra o ClipForge ou passe --api.`);
    }
    const answer = (await response.json().catch(() => ({}))) as any;
    if (!response.ok) throw new ExampleError([`a API recusou ${route} (${response.status} ${answer.code ?? 'sem código'}): ${answer.error ?? ''}`, ...lines(answer.issues)].join('\n'));
    return answer;
  };

  const document = JSON.parse(documentText);
  // Checked before anything is created: these two ids belong to the test data, and no import can make them exist.
  if (document.audio?.narration) throw new ExampleError('este exemplo tem narração, que só existe nos testes. Produza a narração no ClipForge e troque narrationRevisionId, transcriptRevisionId e transcriptContentHash.');
  if (document.audio?.music) throw new ExampleError('este exemplo tem música, que precisa vir da biblioteca do ClipForge. Tire audio.music ou troque a trilha.');

  const projectId: string = 'id' in project ? project.id : (await post('/projects', JSON.stringify({ name: project.name }), 'application/json')).id;
  const assets: Imported['assets'] = [];
  for (const file of files) {
    const { asset } = await post(`/projects/${projectId}/assets?fileName=${encodeURIComponent(file.fileName)}`, file.read(), 'application/octet-stream');
    assets.push({ fileName: file.fileName, from: file.assetId, to: asset.assetId });
  }
  const { revision } = await post(`/projects/${projectId}/revisions`, withAssetIds(documentText, assets), 'application/json');
  return { projectId, revisionId: revision.id, revisionNumber: revision.number, assets, warnings: lines(revision.warnings) };
}
