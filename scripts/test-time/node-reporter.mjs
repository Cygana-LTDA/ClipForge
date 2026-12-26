// The seconds of each test, one JSON line each, for the time limit of new tests (scripts/time_limit.py). node gives the
// name of a test and its depth; the names above it come from the starts, which arrive in order.
// A test marked `todo` may fail without failing the run.
const said = (error) => String(error?.cause?.message ?? error?.cause ?? error?.message ?? error ?? '').slice(0, 2000);

export default async function* seconds(source) {
  const names = new Map();                      // the files run together: one stack for each
  for await (const { type, data } of source) {
    if (type !== 'test:start' && type !== 'test:pass' && type !== 'test:fail') continue;
    const stack = names.get(data.file) ?? [];
    names.set(data.file, stack);
    stack.length = Math.min(stack.length, data.nesting);
    stack[data.nesting] = data.name;
    if (type === 'test:start' || data.details?.type === 'suite') continue;
    yield JSON.stringify({ file: data.file, path: [...stack], seconds: data.details.duration_ms / 1000, ...(data.skip === undefined || data.skip === false ? {} : { skipped: true }), ...(type === 'test:fail' && !data.todo ? { failed: true, error: said(data.details.error) } : {}) }) + '\n';
  }
}
