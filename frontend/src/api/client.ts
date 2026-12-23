import { notifyDataChanged } from '../lib/dataChanged.ts'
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

/** Send a request as this browser's session. Throws ApiError when the backend answers with an error status. */
async function send(path: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers)
  headers.set('X-Session-Id', getSessionId())
  if (typeof init.body === 'string') headers.set('Content-Type', 'application/json')

  const response = await fetch(apiUrl(path), { ...init, headers })
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { detail?: unknown } | null
    throw new ApiError(response.status, describeDetail(body?.detail, response.status))
  }
  // Anything but a read may have changed what the server keeps, so the browser's saved copy is due an update.
  if ((init.method ?? 'GET').toUpperCase() !== 'GET') notifyDataChanged(path)
  return response
}

/**
 * Call the backend as this browser's session and return the parsed JSON.
 * Throws ApiError when the backend answers with an error status.
 */
export async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await send(path, init)
  // A successful delete answers 204 with no body.
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

/**
 * A file the backend sent, with the name and page count it suggested (when it gave them) and, for a resume,
 * what was tightened to fit it on one page and how many lines were still over.
 */
export type Download = {
  blob: Blob
  filename: string | null
  pages: number | null
  /** Words such as 'lists', 'lines', 'margins' and 'font'. Empty when nothing was tightened. */
  fitChanges: string[]
  /** Lines on the pages after the first, when the resume still did not fit. */
  overflowLines: number | null
}

/** Fetch a file (such as a PDF) as this browser's session. */
export async function apiDownload(path: string, init: RequestInit = {}): Promise<Download> {
  const response = await send(path, init)
  const disposition = response.headers.get('Content-Disposition') ?? ''
  const pages = Number(response.headers.get('X-Page-Count'))
  const overflow = Number(response.headers.get('X-Overflow-Lines'))
  return {
    blob: await response.blob(),
    filename: /filename="([^"]+)"/.exec(disposition)?.[1] ?? null,
    pages: Number.isInteger(pages) && pages > 0 ? pages : null,
    fitChanges: (response.headers.get('X-Fit-Changes') ?? '').split(',').filter(Boolean),
    overflowLines: Number.isInteger(overflow) && overflow > 0 ? overflow : null,
  }
}