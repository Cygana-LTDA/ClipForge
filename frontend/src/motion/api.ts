export const API = (import.meta.env.VITE_CLIPFORGE_API_URL || 'http://127.0.0.1:5187/api').replace(/\/$/, '')

export async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(API + path, options)
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body.error ?? 'Falha na API local (' + response.status + ').')
  }
  return response.json() as Promise<T>
}

export function json(method: 'POST' | 'PUT', payload: unknown): RequestInit {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }
}
