import { beforeEach, describe, expect, it, vi } from 'vitest'

// The module keeps a fallback id in memory, so load a fresh copy for every test.
async function loadGetSessionId() {
  vi.resetModules()
  return (await import('./session.ts')).getSessionId
}

const BACKEND_RULE = /^[A-Za-z0-9_-]{8,64}$/

describe('getSessionId', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('creates an id the backend will accept', async () => {
    const getSessionId = await loadGetSessionId()
    expect(getSessionId()).toMatch(BACKEND_RULE)
  })

  it('returns the same id every time, including after a reload', async () => {
    const first = (await loadGetSessionId())()
    const second = (await loadGetSessionId())()
    expect(second).toBe(first)
  })

  it('replaces a saved id that the backend would reject', async () => {
    localStorage.setItem('jobviously.sessionId', 'bad id!')
    const id = (await loadGetSessionId())()
    expect(id).toMatch(BACKEND_RULE)
    expect(id).not.toBe('bad id!')
  })

  it('still works when browser storage is blocked', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    const getSessionId = await loadGetSessionId()
    const id = getSessionId()
    expect(id).toMatch(BACKEND_RULE)
    expect(getSessionId()).toBe(id)
    vi.restoreAllMocks()
  })
})

describe('forgetSessionId', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('makes the next id a new one', async () => {
    vi.resetModules()
    const session = await import('./session.ts')
    const first = session.getSessionId()

    session.forgetSessionId()

    expect(localStorage.getItem('jobviously.sessionId')).toBeNull()
    expect(session.getSessionId()).not.toBe(first)
  })
})