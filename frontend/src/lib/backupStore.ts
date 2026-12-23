// The browser's own saved copy of the user's data, kept in IndexedDB (built into every browser, and roomy
// enough for many jobs and resumes, unlike localStorage). Every function is safe to call when IndexedDB is
// unavailable (private windows, blocked storage): it just does nothing, and the app works without a copy.

import type { Backup } from '../api/types.ts'

const DB_NAME = 'jobviously'
const STORE = 'backups'
const KEY = 'latest'

type Stored = {
  /** The browser's anonymous id when the copy was made. A copy made for another id is never used. */
  sessionId: string
  backup: Backup
}

function openDatabase(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === 'undefined') {
      reject(new Error('IndexedDB is not available'))
      return
    }
    const request = indexedDB.open(DB_NAME, 1)
    request.onupgradeneeded = () => request.result.createObjectStore(STORE)
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error ?? new Error('Could not open the database'))
    request.onblocked = () => reject(new Error('The database is blocked'))
  })
}

/** Run one request on the store, close the database afterwards and give back the result. */
async function run<T>(mode: IDBTransactionMode, action: (store: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const database = await openDatabase()
  try {
    return await new Promise<T>((resolve, reject) => {
      const transaction = database.transaction(STORE, mode)
      const request = action(transaction.objectStore(STORE))
      transaction.oncomplete = () => resolve(request.result)
      transaction.onerror = () => reject(transaction.error ?? new Error('The database request failed'))
      transaction.onabort = () => reject(transaction.error ?? new Error('The database request was cancelled'))
    })
  } finally {
    database.close()
  }
}

/** Keep this copy as the latest one for this browser. Returns false if it could not be saved. */
export async function saveBackup(sessionId: string, backup: Backup): Promise<boolean> {
  try {
    await run('readwrite', (store) => store.put({ sessionId, backup } satisfies Stored, KEY))
    return true
  } catch {
    return false
  }
}

/** The latest copy made for this session id, or null if there is none (or it belongs to another id). */
export async function loadBackup(sessionId: string): Promise<Backup | null> {
  try {
    const stored = await run<Stored | undefined>('readonly', (store) => store.get(KEY))
    return stored && stored.sessionId === sessionId ? stored.backup : null
  } catch {
    return null
  }
}

/** Forget the saved copy. */
export async function clearBackup(): Promise<void> {
  try {
    await run('readwrite', (store) => store.delete(KEY))
  } catch {
    // Nothing was saved, or storage is blocked: either way there is no copy left to remove.
  }
}