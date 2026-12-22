import { apiDownload, apiRequest, type Download } from './client.ts'
import type { CustomLayout, LayoutStatus } from './types.ts'

/** The layout this browser uploaded, if any. */
export function getLayout(signal?: AbortSignal): Promise<LayoutStatus> {
  return apiRequest<LayoutStatus>('/api/layout', { signal })
}

/**
 * Send the LaTeX source of a resume. The server turns it into a template, checks it against the saved
 * profile and builds a PDF before saving anything. It can take up to a minute, and replaces an earlier layout.
 */
export function uploadLayout(file: File, signal?: AbortSignal): Promise<CustomLayout> {
  const body = new FormData()
  body.append('file', file)
  // No Content-Type header here: the browser adds the right one for file uploads.
  return apiRequest<CustomLayout>('/api/layout', { method: 'POST', body, signal })
}

/** Remove the uploaded layout. Jobviously's own layout is always available. */
export function removeLayout(): Promise<void> {
  return apiRequest<void>('/api/layout', { method: 'DELETE' })
}

/** A PDF of the whole saved profile in the uploaded layout, to compare with the original resume. */
export function downloadLayoutPreview(): Promise<Download> {
  return apiDownload('/api/layout/preview')
}