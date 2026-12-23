import { beforeEach, describe, expect, it } from 'vitest'
import { jsonResponse, mockApi } from '../test/mockApi.ts'
import { clearBackup, loadBackup, saveBackup } from '../lib/backupStore.ts'
import { eraseMyData } from './account.ts'
import { getSessionId } from './session.ts'

describe('eraseMyData', () => {
  beforeEach(async () => {
    localStorage.clear()
    await clearBackup()
  })

  it('asks the server to erase this browser’s data, as this browser', async () => {
    const id = getSessionId()
    const { calls } = mockApi({ 'DELETE /api/session': () => new Response(null, { status: 204 }) })

    await eraseMyData()

    expect(calls).toEqual([{ method: 'DELETE', path: '/api/session', body: undefined }])
    expect(localStorage.getItem('jobviously.sessionId')).toBeNull()
    expect(getSessionId()).not.toBe(id)
  })

  it('also deletes this browser’s saved copy, so it cannot bring the data back', async () => {
    const id = getSessionId()
    await saveBackup(id, { version: 1, saved_at: '2026-12-23T05:00:00Z', profile: null, jobs: [] })
    mockApi({ 'DELETE /api/session': () => new Response(null, { status: 204 }) })

    await eraseMyData()

    expect(await loadBackup(id)).toBeNull()
  })

  it('keeps the browser’s id when the server could not erase', async () => {
    const id = getSessionId()
    mockApi({ 'DELETE /api/session': () => jsonResponse({ detail: 'Server busy.' }, 503) })

    await expect(eraseMyData()).rejects.toThrow('Server busy.')

    expect(getSessionId()).toBe(id)
  })

  it('keeps the saved copy when the server could not erase', async () => {
    const id = getSessionId()
    const backup = { version: 1, saved_at: '2026-12-23T05:00:00Z', profile: null, jobs: [] }
    await saveBackup(id, backup)
    mockApi({ 'DELETE /api/session': () => jsonResponse({ detail: 'Server busy.' }, 503) })

    await expect(eraseMyData()).rejects.toThrow()

    expect(await loadBackup(id)).toEqual(backup)
  })
})