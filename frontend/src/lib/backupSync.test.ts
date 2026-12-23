import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getSessionId } from '../api/session.ts'
import type { Backup } from '../api/types.ts'
import { jsonResponse, mockApi, sampleProfile } from '../test/mockApi.ts'
import { clearBackup, loadBackup, saveBackup } from './backupStore.ts'
import { prepareData, resetStartForTests, startBackupSync, timing } from './backupSync.ts'
import { notifyDataChanged } from './dataChanged.ts'

const EMPTY: Backup = { version: 1, saved_at: '2026-12-23T05:00:00Z', profile: null, jobs: [] }
const WITH_DATA: Backup = { ...EMPTY, profile: sampleProfile }
const NEWER: Backup = { ...EMPTY, saved_at: '2026-12-24T05:00:00Z', profile: { ...sampleProfile, achievements: [] } }

const serverHolds = (backup: Backup) => ({ 'GET /api/session/export': () => jsonResponse(backup) })
const restoreOk = () => new Response(null, { status: 204 })

describe('start-up', () => {
  beforeEach(async () => {
    localStorage.clear()
    resetStartForTests()
    await clearBackup()
  })

  it('keeps a fresh copy when the server has data', async () => {
    mockApi(serverHolds(WITH_DATA))

    const result = await prepareData()

    expect(result.restored).toBeNull()
    expect(await loadBackup(getSessionId())).toEqual(WITH_DATA)
  })

  it('replaces an older copy with what the server holds now', async () => {
    await saveBackup(getSessionId(), WITH_DATA)
    mockApi(serverHolds(NEWER))

    await prepareData()

    expect(await loadBackup(getSessionId())).toEqual(NEWER)
  })

  it('puts the copy back when the server forgot everything', async () => {
    await saveBackup(getSessionId(), WITH_DATA)
    const { calls } = mockApi({ ...serverHolds(EMPTY), 'PUT /api/session/restore': restoreOk })

    const result = await prepareData()

    expect(result.restored).toEqual(WITH_DATA)
    const restore = calls.find((call) => call.method === 'PUT')
    expect(JSON.parse(restore?.body as string)).toEqual(WITH_DATA)
  })

  it('does nothing when neither the server nor the browser has anything', async () => {
    const { calls } = mockApi(serverHolds(EMPTY))

    expect((await prepareData()).restored).toBeNull()
    expect(calls.filter((call) => call.method === 'PUT')).toHaveLength(0)
    expect(await loadBackup(getSessionId())).toBeNull()
  })

  it('does not use a copy that was made for another browser id', async () => {
    await saveBackup('someone-elses-id', WITH_DATA)
    const { calls } = mockApi(serverHolds(EMPTY))

    expect((await prepareData()).restored).toBeNull()
    expect(calls.filter((call) => call.method === 'PUT')).toHaveLength(0)
  })

  it('treats an empty copy as no copy', async () => {
    await saveBackup(getSessionId(), EMPTY)
    const { calls } = mockApi(serverHolds(EMPTY))

    expect((await prepareData()).restored).toBeNull()
    expect(calls.filter((call) => call.method === 'PUT')).toHaveLength(0)
  })

  it('leaves the copy alone and says nothing was restored when the server refuses (it has newer data)', async () => {
    await saveBackup(getSessionId(), WITH_DATA)
    mockApi({
      ...serverHolds(EMPTY),
      'PUT /api/session/restore': () => jsonResponse({ detail: 'This browser already has saved data.' }, 409),
    })

    expect((await prepareData()).restored).toBeNull()
    expect(await loadBackup(getSessionId())).toEqual(WITH_DATA)
  })

  it('opens the app as usual when the server cannot be reached for good', async () => {
    timing.stopRetryingAfterMs = 0
    await saveBackup(getSessionId(), WITH_DATA)
    mockApi({
      'GET /api/session/export': () => {
        throw new TypeError('Failed to fetch')
      },
    })

    expect((await prepareData()).restored).toBeNull()
    expect(await loadBackup(getSessionId())).toEqual(WITH_DATA)
  })

  it('keeps trying while the server wakes up, then puts the copy back', async () => {
    timing.retryDelayMs = 1
    await saveBackup(getSessionId(), WITH_DATA)
    let asked = 0
    const { calls } = mockApi({
      'GET /api/session/export': () => {
        asked += 1
        if (asked === 1) throw new TypeError('Failed to fetch') // the sleeping server's proxy answers without CORS headers
        if (asked === 2) return jsonResponse({ detail: 'Bad gateway' }, 502)
        return jsonResponse(EMPTY)
      },
      'PUT /api/session/restore': restoreOk,
    })

    const result = await prepareData()

    expect(result.restored).toEqual(WITH_DATA)
    expect(asked).toBe(3)
    expect(calls.filter((call) => call.method === 'PUT')).toHaveLength(1)
  })

  it('tries the restore again when the server drops out in the middle of it', async () => {
    timing.retryDelayMs = 1
    await saveBackup(getSessionId(), WITH_DATA)
    let puts = 0
    mockApi({
      ...serverHolds(EMPTY),
      'PUT /api/session/restore': () => {
        puts += 1
        return puts === 1 ? jsonResponse({ detail: 'Service unavailable' }, 503) : restoreOk()
      },
    })

    expect((await prepareData()).restored).toEqual(WITH_DATA)
    expect(puts).toBe(2)
  })

  it('does not keep retrying when the server refuses the request itself', async () => {
    timing.retryDelayMs = 1
    await saveBackup(getSessionId(), WITH_DATA)
    const { calls } = mockApi({ 'GET /api/session/export': () => jsonResponse({ detail: 'Too many requests' }, 429) })

    expect((await prepareData()).restored).toBeNull()
    expect(calls.filter((call) => call.path === '/api/session/export')).toHaveLength(1)
  })

  it('runs only once, however many times it is asked', async () => {
    const { calls } = mockApi(serverHolds(WITH_DATA))

    await Promise.all([prepareData(), prepareData()])

    expect(calls.filter((call) => call.path === '/api/session/export')).toHaveLength(1)
  })
})

describe('copying after changes', () => {
  beforeEach(async () => {
    localStorage.clear()
    await clearBackup()
    vi.useFakeTimers({ shouldAdvanceTime: true })
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('copies once, a moment after a burst of changes', async () => {
    const { calls } = mockApi(serverHolds(WITH_DATA))
    const stop = startBackupSync()

    notifyDataChanged('/api/profile')
    notifyDataChanged('/api/jobs')
    notifyDataChanged('/api/jobs/abc/tailor')
    expect(calls).toHaveLength(0)
    await vi.advanceTimersByTimeAsync(2500)

    await vi.waitFor(async () => expect(await loadBackup(getSessionId())).toEqual(WITH_DATA))
    expect(calls.filter((call) => call.path === '/api/session/export')).toHaveLength(1)
    stop()
  })

  it('never replaces the copy with an empty server', async () => {
    await saveBackup(getSessionId(), WITH_DATA)
    mockApi(serverHolds(EMPTY))
    const stop = startBackupSync()

    notifyDataChanged('/api/jobs/abc')
    await vi.advanceTimersByTimeAsync(2500)

    expect(await loadBackup(getSessionId())).toEqual(WITH_DATA)
    stop()
  })

  it('ignores erasing and restoring, which handle the copy themselves', async () => {
    const { calls } = mockApi(serverHolds(WITH_DATA))
    const stop = startBackupSync()

    notifyDataChanged('/api/session')
    notifyDataChanged('/api/session/restore')
    await vi.advanceTimersByTimeAsync(5000)

    expect(calls).toHaveLength(0)
    stop()
  })

  it('stops copying when told to', async () => {
    const { calls } = mockApi(serverHolds(WITH_DATA))
    const stop = startBackupSync()

    notifyDataChanged('/api/profile')
    stop()
    await vi.advanceTimersByTimeAsync(5000)

    expect(calls).toHaveLength(0)
  })

  it('keeps the older copy when the server cannot be reached', async () => {
    await saveBackup(getSessionId(), WITH_DATA)
    mockApi({
      'GET /api/session/export': () => {
        throw new TypeError('Failed to fetch')
      },
    })
    const stop = startBackupSync()

    notifyDataChanged('/api/profile')
    await vi.advanceTimersByTimeAsync(2500)

    expect(await loadBackup(getSessionId())).toEqual(WITH_DATA)
    stop()
  })
})