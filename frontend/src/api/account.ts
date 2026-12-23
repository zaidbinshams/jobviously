import { apiRequest } from './client.ts'
import { forgetSessionId } from './session.ts'

/**
 * Erase everything the server keeps for this browser (profile, jobs, tailored resumes, layout), then forget
 * this browser's anonymous id so the next visit starts clean. The id is forgotten only after the server
 * confirmed, so a failed request leaves everything as it was.
 */
export async function eraseMyData(): Promise<void> {
  await apiRequest<void>('/api/session', { method: 'DELETE' })
  forgetSessionId()
}