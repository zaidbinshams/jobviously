import { apiRequest } from './client.ts'
import type { Backup } from './types.ts'

/** Everything the server keeps for this browser, as one snapshot. */
export function exportBackup(signal?: AbortSignal): Promise<Backup> {
  return apiRequest<Backup>('/api/session/export', { signal })
}

/** Put a snapshot back on a server that has nothing saved for this browser. Refused (409) if it has. */
export function restoreBackup(backup: Backup, signal?: AbortSignal): Promise<void> {
  return apiRequest<void>('/api/session/restore', { method: 'PUT', body: JSON.stringify(backup), signal })
}