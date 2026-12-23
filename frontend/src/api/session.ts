// Each browser gets a random, anonymous session id. The backend uses it to keep
// that browser's profile separate from everyone else's (there are no accounts).
//
// It must match the backend rule: 8 to 64 characters from A-Z a-z 0-9 _ -

const STORAGE_KEY = 'jobviously.sessionId'
const VALID_ID = /^[A-Za-z0-9_-]{8,64}$/

let memoryId: string | null = null

function newSessionId(): string {
  if (typeof crypto.randomUUID === 'function') return crypto.randomUUID()
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('')
}

/** The id for this browser: loaded from storage, or created and saved the first time. */
export function getSessionId(): string {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved && VALID_ID.test(saved)) return saved
    const created = newSessionId()
    localStorage.setItem(STORAGE_KEY, created)
    return created
  } catch {
    // Storage can be blocked (private windows, strict settings). The profile then
    // lasts only until the tab is closed, but the app keeps working.
    memoryId ??= newSessionId()
    return memoryId
  }
}

/** Forget this browser's id, so the next call to getSessionId makes a fresh one. */
export function forgetSessionId(): void {
  memoryId = null
  try {
    localStorage.removeItem(STORAGE_KEY)
  } catch {
    // Storage is blocked: there was nothing saved to remove.
  }
}