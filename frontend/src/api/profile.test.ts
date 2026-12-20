import { describe, expect, it, vi } from 'vitest'
import { ApiError } from './client.ts'
import { getProfile, saveProfile } from './profile.ts'
import type { Profile } from './types.ts'

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

const emptyProfile: Profile = {
  contact: { name: 'Ada', email: '', phone: '', location: '', links: [] },
  education: [],
  experience: [],
  additional_experience: [],
  leadership: [],
  projects: [],
  skill_groups: [],
  achievements: [],
  certifications: [],
}

describe('getProfile', () => {
  it('returns the profile and sends the session id header', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(emptyProfile))
    vi.stubGlobal('fetch', fetchMock)

    await expect(getProfile()).resolves.toEqual(emptyProfile)

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/profile')
    expect(new Headers(init.headers).get('X-Session-Id')).toMatch(/^[A-Za-z0-9_-]{8,64}$/)
  })

  it('returns null when no profile has been saved yet', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ detail: 'No profile saved yet.' }, 404)))

    await expect(getProfile()).resolves.toBeNull()
  })

  it('throws an ApiError with the backend message for other failures', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ detail: 'Database is locked.' }, 500)))

    const failure = await getProfile().catch((error: unknown) => error)
    expect(failure).toBeInstanceOf(ApiError)
    expect(failure).toMatchObject({ status: 500, message: 'Database is locked.' })
  })

  it('reads the first problem from a validation error', async () => {
    const detail = [{ loc: ['header', 'x-session-id'], msg: 'String should match pattern' }]
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ detail }, 422)))

    await expect(getProfile()).rejects.toMatchObject({ status: 422, message: 'String should match pattern' })
  })

  it('does not hide a network failure', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))

    await expect(getProfile()).rejects.toThrow('Failed to fetch')
  })
})

describe('saveProfile', () => {
  it('sends the profile as JSON with PUT and returns what the server stored', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(emptyProfile))
    vi.stubGlobal('fetch', fetchMock)

    await expect(saveProfile(emptyProfile)).resolves.toEqual(emptyProfile)

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/profile')
    expect(init.method).toBe('PUT')
    expect(JSON.parse(init.body)).toEqual(emptyProfile)
    expect(new Headers(init.headers).get('Content-Type')).toBe('application/json')
  })
})