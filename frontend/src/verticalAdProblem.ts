// Only text here: frontend/tests runs this file directly in Node, without the bundler.

type ProblemDetail = string | { message?: string; path?: string }
export type Problem = { code?: string; error?: string; title?: string; detail?: string; errors?: ProblemDetail[] | Record<string, ProblemDetail[] | ProblemDetail> }

export function problemMessage(status: number, problem: Problem) {
  const main = problem.error ?? problem.detail ?? problem.title ?? `A API local retornou ${status}.`
  // `errors` is either a list of contract errors ({ code, path, message }) or a field map (validation problem).
  const entries = Array.isArray(problem.errors) ? problem.errors : Object.values(problem.errors ?? {}).flat()
  const details = entries.flatMap(entry => {
    const { path, message } = typeof entry === 'string' ? { path: undefined, message: entry } : entry ?? {}
    // An invalid document answers with its first error already in the main text, as "path message".
    if (!message || main.includes(path ? `${path} ${message}` : message)) return []
    return [path ? `${path}: ${message}` : message]
  })
  return details.length ? `${main} ${details.slice(0, 5).join(' ')}${details.length > 5 ? ' …' : ''}` : main
}
