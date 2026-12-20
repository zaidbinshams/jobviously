import { apiRequest } from './client.ts'
import type { ProfileImportResult } from './types.ts'

/**
 * Send a resume PDF to the backend and get back a draft profile to review.
 * Nothing is saved by this call. Gemini does the reading, so it can take a while.
 */
export function importProfile(file: File, signal?: AbortSignal): Promise<ProfileImportResult> {
  const body = new FormData()
  body.append('file', file)
  // No Content-Type header here: the browser adds the right one for file uploads.
  return apiRequest<ProfileImportResult>('/api/profile/import', { method: 'POST', body, signal })
}