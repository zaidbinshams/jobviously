// In development this is empty and the Vite proxy forwards /api to the backend.
// In production it is the public backend URL (set VITE_API_BASE_URL).
const API_BASE: string = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

export type Health = {
  status: string
  app: string
}

/** Ask the backend whether it is up. Rejects if it cannot be reached or is unwell. */
export async function fetchHealth(signal?: AbortSignal): Promise<Health> {
  const response = await fetch(`${API_BASE}/api/health`, { signal })
  if (!response.ok) {
    throw new Error(`Health check failed (HTTP ${response.status})`)
  }
  return (await response.json()) as Health
}