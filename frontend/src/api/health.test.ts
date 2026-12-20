import { describe, expect, it, vi } from 'vitest'
import { fetchHealth } from './health.ts'

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('fetchHealth', () => {
  it('returns the backend health when the request succeeds', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ status: 'ok', app: 'Jobviously' }))
    vi.stubGlobal('fetch', fetchMock)

    await expect(fetchHealth()).resolves.toEqual({ status: 'ok', app: 'Jobviously' })
    expect(fetchMock).toHaveBeenCalledWith('/api/health', { signal: undefined })
  })

  it('rejects when the backend answers with an error status', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({}, 503)))

    await expect(fetchHealth()).rejects.toThrow('HTTP 503')
  })

  it('rejects when the backend cannot be reached', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))

    await expect(fetchHealth()).rejects.toThrow('Failed to fetch')
  })
})