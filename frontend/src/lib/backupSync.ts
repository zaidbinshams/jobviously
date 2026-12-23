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

/**
 * Waiting times, in one place so tests can shorten them.
 * - startTimeoutMs: how long the opening screen waits for the server before showing the app anyway.
 * - retryDelayMs: pause between tries while the server is still waking up.
 * - stopRetryingAfterMs: when to stop trying to reach the server for good.
 */
export const timing = { startTimeoutMs: 90_000, retryDelayMs: 3000, stopRetryingAfterMs: 10 * 60_000 }
const DEFAULT_TIMING = { ...timing }

export function isEmpty(backup: Backup): boolean {
  return backup.profile === null && backup.jobs.length === 0
}

export type StartResult = {
  /** The copy that was put back on the server, when the server had forgotten everything. Otherwise null. */
  restored: Backup | null
}

let starting: Promise<StartResult> | null = null
/** Changes when a test resets start-up, so a retry loop left over from an earlier test stops. */
let generation = 0

/**
 * Run once when the app opens, before it shows anything:
 * - if the server has data, keep a fresh copy of it in this browser;
 * - if the server has nothing but this browser has a copy, put the copy back.
 * While a sleeping free server is still waking up it keeps trying (a woken server answers within about a minute),
 * so the copy is put back as soon as the server is reachable, however long that takes.
 * Never throws: when anything else fails, the app simply opens as it would have without a copy.
 */
export function prepareData(): Promise<StartResult> {
  starting ??= run()
  return starting
}

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms))

/** True when the server could not be reached or was not ready (a sleeping server answers 502/503/504 or nothing). */
function serverIsWaking(error: unknown): boolean {
  if (error instanceof ApiError) return error.status >= 500
  return error instanceof TypeError // fetch could not connect (this includes answers the browser blocked)
}

async function run(): Promise<StartResult> {
  const mine = generation
  const stopAt = Date.now() + timing.stopRetryingAfterMs
  for (;;) {
    try {
      return await attempt()
    } catch (error) {
      if (!serverIsWaking(error) || Date.now() >= stopAt) return { restored: null }
      await sleep(timing.retryDelayMs)
      if (mine !== generation) return { restored: null }
    }
  }
}

async function attempt(): Promise<StartResult> {
  const nothing: StartResult = { restored: null }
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
    // 409: the server got data in the meantime, which is newer than the copy: leave the copy alone.
    if (error instanceof ApiError && error.status === 409) return nothing
    throw error
  }
  return { restored: copy }
}

/** Test helper: forget that start-up already ran, and use the normal waiting times again. */
export function resetStartForTests(): void {
  starting = null
  generation += 1
  Object.assign(timing, DEFAULT_TIMING)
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