import { apiUrl } from './client.ts'

export type Health = {
  status: string
  app: string
}

/** Ask the backend whether it is up. Rejects if it cannot be reached or is unwell. */
export async function fetchHealth(signal?: AbortSignal): Promise<Health> {
  const response = await fetch(apiUrl('/api/health'), { signal })
  if (!response.ok) {
    throw new Error(`Health check failed (HTTP ${response.status})`)
  }
  return (await response.json()) as Health
}