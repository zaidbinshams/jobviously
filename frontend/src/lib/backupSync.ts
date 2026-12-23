// Keeps the browser's saved copy of the user's data up to date, and puts it back when the server forgot it.
//
// The server (SQLite) is always the source of truth. The copy exists for one situation: a free server that
// sleeps or is redeployed can lose its database, and the user should not lose their profile because of that.

import { exportBackup, restoreBackup } from '../api/backup.ts'
import { ApiError } from '../api/client.ts'
import { getSessionId } from '../api/session.ts'
import type { Backup } from '../api/types.ts'
import { loadBackup, saveBackup } from './backupStore.ts'
import { onDataChanged } from './dataChanged.ts'

/** How long after the last change to wait before copying, so a burst of edits makes one copy. */
const COPY_DELAY_MS = 2000

/** How long to wait for the server at start-up before showing the app anyway (a sleeping free server is slow). */
export const START_TIMEOUT_MS = 90_000

export function isEmpty(backup: Backup): boolean {
  return backup.profile === null && backup.jobs.length === 0
}

export type StartResult = {
  /** The copy that was put back on the server, when the server had forgotten everything. Otherwise null. */
  restored: Backup | null
}

let starting: Promise<StartResult> | null = null

/**
 * Run once when the app opens, before it shows anything:
 * - if the server has data, keep a fresh copy of it in this browser;
 * - if the server has nothing but this browser has a copy, put the copy back.
 * Never throws: when anything fails, the app simply opens as it would have without a copy.
 */
export function prepareData(): Promise<StartResult> {
  starting ??= run()
  return starting
}

async function run(): Promise<StartResult> {
  const nothing: StartResult = { restored: null }
  try {
    const sessionId = getSessionId()
    const onServer = await exportBackup()
    if (!isEmpty(onServer)) {
      await saveBackup(sessionId, onServer)
      return nothing
    }

    const copy = await loadBackup(sessionId)
    if (copy === null || isEmpty(copy)) return nothing
    try {
      await restoreBackup(copy)
    } catch (error) {
      // 409: the server got data in the meantime, which is newer than the copy. Anything else: leave the copy alone.
      if (!(error instanceof ApiError)) throw error
      return nothing
    }
    return { restored: copy }
  } catch {
    return nothing
  }
}

/** Test helper: forget that start-up already ran. */
export function resetStartForTests(): void {
  starting = null
}

/**
 * From now on, copy the server's data into this browser a moment after every change.
 * An empty server never overwrites the copy: the only way to empty it is "Delete all my data", which clears it too.
 * Returns a function that stops copying.
 */
export function startBackupSync(): () => void {
  let timer: ReturnType<typeof setTimeout> | undefined
  let stopped = false

  const copyNow = async () => {
    try {
      const sessionId = getSessionId()
      const onServer = await exportBackup()
      if (!stopped && !isEmpty(onServer)) await saveBackup(sessionId, onServer)
    } catch {
      // The server could not be reached: keep the older copy, and try again after the next change.
    }
  }

  const stopListening = onDataChanged(() => {
    clearTimeout(timer)
    timer = setTimeout(() => void copyNow(), COPY_DELAY_MS)
  })

  return () => {
    stopped = true
    clearTimeout(timer)
    stopListening()
  }
}