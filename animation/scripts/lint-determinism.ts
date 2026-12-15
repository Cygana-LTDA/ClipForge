// Usage: npm run lint:determinism
// Exit 0 when clean, 1 with one `file:line:column  rule  message` per finding.
// Escape hatch (needs a reason, reviewed in Git):
//   // determinism-allow <rule-id>: <why this is safe>
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { RULES, formatFinding, lintTree } from './lib/determinism.ts';

const packageRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const findings = lintTree(join(packageRoot, 'src'), packageRoot);
if (findings.length === 0) {
  console.log(`determinism lint: ok (${RULES.length} regras em src/)`);
} else {
  for (const finding of findings) console.error(formatFinding(finding));
  console.error(`\ndeterminism lint: ${findings.length} ocorrência(s).`);
  process.exitCode = 1;
}
