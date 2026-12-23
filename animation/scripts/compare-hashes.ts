// Compares only the frames of two hash files (`render:example --hashes`, or a golden suite).
//
//   npm run compare:hashes -- <a.json> <b.json>
//
// Exit code: 0 when the frames are the same, 1 when some frame differs or exists in one file only, 2 for a setup problem.
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { ExampleError, runTool } from './lib/example-error.ts';
import { compareFrameHashes, readFrameHashes } from './lib/frame-hashes.ts';

runTool(() => {
  const files = process.argv.slice(2).map((file) => resolve(file));
  if (files.length !== 2 || files.includes(resolve('--help'))) throw new ExampleError('uso: npm run compare:hashes -- <a.json> <b.json>');
  for (const file of files) if (!existsSync(file)) throw new ExampleError(`arquivo não encontrado: ${file}`);
  const { compared, different, onlyFirst, onlySecond } = compareFrameHashes(readFrameHashes(files[0]), readFrameHashes(files[1]));
  console.log(different.length === 0 ? `${compared} quadros em comum, todos iguais` : `${different.length} de ${compared} quadros diferentes: ${different.join(', ')}`);
  if (onlyFirst.length > 0) console.log(`só no primeiro: ${onlyFirst.join(', ')}`);
  if (onlySecond.length > 0) console.log(`só no segundo: ${onlySecond.join(', ')}`);
  return different.length + onlyFirst.length + onlySecond.length === 0 ? 0 : 1;
});
