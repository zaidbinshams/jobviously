import { getSessionId } from './session.ts'

// In development this is empty and the Vite proxy forwards /api to the backend.
// In production it is the public backend URL (set VITE_API_BASE_URL).
const API_BASE: string = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

export function apiUrl(path: string): string {
  return `${API_BASE}${path}`
}

/** A request the backend answered with an error. `status` is the HTTP status code. */
export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

/** Turn the backend's `detail` (text, or a list of validation problems) into one sentence. */
function describeDetail(detail: unknown, status: number): string {
  if (typeof detail === 'string' && detail) return detail
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { msg?: unknown }
    if (typeof first?.msg === 'string') return first.msg
  }
  return `Request failed (HTTP ${status})`
}

/**
 * Call the backend as this browser's session and return the parsed JSON.
 * Throws ApiError when the backend answers with an error status.
 */
export async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('X-Session-Id', getSessionId())
  if (typeof init.body === 'string') headers.set('Content-Type', 'application/json')

  const response = await fetch(apiUrl(path), { ...init, headers })
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { detail?: unknown } | null
    throw new ApiError(response.status, describeDetail(body?.detail, response.status))
  }
  // A successful delete answers 204 with no body.
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}