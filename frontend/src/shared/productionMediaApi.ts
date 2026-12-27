export const productionMediaApi = (import.meta.env.VITE_CLIPFORGE_API_URL || 'http://127.0.0.1:5187/api').replace(/\/$/, '')

export class ProductionApiError extends Error {
  readonly status: number
  readonly code?: string

  constructor(status: number, code: string | undefined, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

export function productionMediaError(error: unknown) {
  if (error instanceof DOMException && error.name === 'TimeoutError') return 'A API local excedeu o tempo de resposta.'
  if (error instanceof TypeError) return 'Não foi possível acessar a API local.'
  return error instanceof Error ? error.message : 'A operação não pôde ser concluída.'
}

export function isDefinitiveMediaError(error: unknown) {
  return error instanceof ProductionApiError && error.status >= 400 && error.status < 500
    && ![408, 425, 429].includes(error.status)
}

export async function mediaRequest<T>(path: string, options?: RequestInit, milliseconds = 15_000): Promise<T> {
  const deadline = AbortSignal.timeout(milliseconds)
  const signal = options?.signal ? AbortSignal.any([options.signal, deadline]) : deadline
  const response = await fetch(`${productionMediaApi}${path}`, { ...options, signal })
  if (!response.ok) {
    const error = await response.json().catch(() => ({})) as { error?: string; code?: string; detail?: string }
    throw new ProductionApiError(response.status, error.code, error.error ?? error.detail ?? `A API local retornou ${response.status}.`)
  }
  return response.json() as Promise<T>
}

export function mediaPost<T>(path: string, value: object, key?: string, signal?: AbortSignal, milliseconds?: number) {
  const headers = new Headers({ 'Content-Type': 'application/json' })
  if (key) headers.set('Idempotency-Key', key)
  return mediaRequest<T>(path, { method: 'POST', headers, body: JSON.stringify(value), signal }, milliseconds)
}

export function compactSeconds(ms: number) {
  const seconds = ms / 1000
  if (seconds < 60) return `${seconds.toLocaleString('pt-BR', { maximumFractionDigits: 1 })} s`
  return `${Math.floor(seconds / 60)} min ${Math.floor(seconds % 60)} s`
}
