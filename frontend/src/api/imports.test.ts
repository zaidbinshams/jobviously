import { describe, expect, it, vi } from 'vitest'
import { importProfile } from './imports.ts'
import { sampleProfile } from '../test/mockApi.ts'

describe('importProfile', () => {
  it('uploads the file as a form and returns the draft', async () => {
    const result = { profile: sampleProfile, warnings: ['Phone not found in your resume: 123'] }
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(result), { status: 200, headers: { 'Content-Type': 'application/json' } }),
    )
    vi.stubGlobal('fetch', fetchMock)

    const file = new File(['%PDF'], 'resume.pdf', { type: 'application/pdf' })
    await expect(importProfile(file)).resolves.toEqual(result)

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/profile/import')
    expect(init.method).toBe('POST')
    expect(init.body).toBeInstanceOf(FormData)
    expect(init.body.get('file')).toHaveProperty('name', 'resume.pdf')
    // The browser must choose the multipart Content-Type itself (it adds the boundary).
    expect(new Headers(init.headers).has('Content-Type')).toBe(false)
    expect(new Headers(init.headers).get('X-Session-Id')).toMatch(/^[A-Za-z0-9_-]{8,64}$/)
  })
})