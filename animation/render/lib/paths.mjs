// Path rules shared by input validation and the page network allow-list.
// Pure (no filesystem access): `pathApi` is injectable so the Windows rules are
// tested on any OS.
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const defaultApi = process.platform === 'win32' ? path.win32 : path.posix;

// Absolute in the strict sense. On Windows "\foo" counts as absolute for
// path.isAbsolute but depends on the current drive; the contract requires a
// drive letter or a UNC share so the API and the renderer agree on the file.
export function isStrictAbsolute(value, pathApi = defaultApi) {
  if (typeof value !== 'string' || value.length === 0 || value.includes('\0')) return false;
  if (pathApi === path.win32) return /^[A-Za-z]:[\\/]/.test(value) || /^[\\/]{2}[^\\/]+[\\/][^\\/]+/.test(value);
  return pathApi.isAbsolute(value);
}

// True when `child` is `root` itself or lies under it. path.win32.relative
// compares case-insensitively, as NTFS does. A sibling such as "C:\a-b" is not
// inside "C:\a" (the relative path starts with "..").
export function isInside(child, root, pathApi = defaultApi) {
  const relative = pathApi.relative(pathApi.resolve(root), pathApi.resolve(child));
  if (relative === '') return true;
  if (pathApi.isAbsolute(relative)) return false; // other drive
  return relative !== '..' && !relative.startsWith('..' + pathApi.sep) && !relative.startsWith('../');
}

export function isInsideAny(child, roots, pathApi = defaultApi) {
  return roots.some(root => isInside(child, root, pathApi));
}

export function samePath(a, b, pathApi = defaultApi) {
  return pathApi.relative(pathApi.resolve(a), pathApi.resolve(b)) === '';
}

// A drive or filesystem root as an allowed root would expose every file.
export function isFilesystemRoot(value, pathApi = defaultApi) {
  const resolved = pathApi.resolve(value);
  return pathApi.parse(resolved).root.replace(/[\\/]+$/, '') === resolved.replace(/[\\/]+$/, '');
}

// Page network allow-list (docs/index.html#animacao-render-input, allowedRoots):
// only file:// URLs inside an allowed root and data: URLs pass. Anything else,
// including http(s), ws, blob from another origin and file:// outside the roots,
// fails the request and the render. Query and fragment of a file URL are ignored
// by fileURLToPath, which matches how Chromium resolves the file.
export function checkRequestUrl(url, roots, pathApi = defaultApi) {
  const text = String(url ?? '');
  if (text.startsWith('data:')) return { allowed: true };
  let parsed;
  try {
    parsed = new URL(text);
  } catch {
    return { allowed: false, reason: 'URL inválida' };
  }
  if (parsed.protocol !== 'file:') return { allowed: false, reason: 'esquema ' + parsed.protocol + ' não é permitido' };
  let filePath;
  try {
    filePath = fileURLToPath(parsed, { windows: pathApi === path.win32 });
  } catch {
    return { allowed: false, reason: 'URL file:// inválida' };
  }
  if (!isInsideAny(filePath, roots, pathApi)) return { allowed: false, reason: 'arquivo fora de allowedRoots', path: filePath };
  return { allowed: true, path: filePath };
}
