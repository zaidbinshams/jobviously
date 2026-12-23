import { clearBackup } from '../lib/backupStore.ts'
import { apiRequest } from './client.ts'
import { forgetSessionId } from './session.ts'

/**
 * Erase everything the server keeps for this browser (profile, jobs, tailored resumes, layout), then forget
 * this browser's anonymous id and its saved copy so the next visit starts clean. The id and the copy are
 * removed only after the server confirmed, so a failed request leaves everything as it was.
 */
export async function eraseMyData(): Promise<void> {
  await apiRequest<void>('/api/session', { method: 'DELETE' })
  forgetSessionId()
  // The browser's own saved copy goes too, or it would bring the data back at the next visit.
  await clearBackup()
}