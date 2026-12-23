import { beforeEach, describe, expect, it } from 'vitest'
import { jsonResponse, mockApi } from '../test/mockApi.ts'
import { eraseMyData } from './account.ts'
import { getSessionId } from './session.ts'

describe('eraseMyData', () => {
  beforeEach(() => localStorage.clear())

  it('asks the server to erase this browser’s data, as this browser', async () => {
    const id = getSessionId()
    const { calls } = mockApi({ 'DELETE /api/session': () => new Response(null, { status: 204 }) })

    await eraseMyData()

    expect(calls).toEqual([{ method: 'DELETE', path: '/api/session', body: undefined }])
    expect(localStorage.getItem('jobviously.sessionId')).toBeNull()
    expect(getSessionId()).not.toBe(id)
  })

  it('keeps the browser’s id when the server could not erase', async () => {
    const id = getSessionId()
    mockApi({ 'DELETE /api/session': () => jsonResponse({ detail: 'Server busy.' }, 503) })

    await expect(eraseMyData()).rejects.toThrow('Server busy.')

    expect(getSessionId()).toBe(id)
  })
})