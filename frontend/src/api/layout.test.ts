import { afterEach, describe, expect, it, vi } from 'vitest'
import { downloadLayoutPreview, getLayout, removeLayout, uploadLayout } from './layout.ts'
import type { CustomLayout } from './types.ts'

const layout: CustomLayout = {
  name: 'resume.tex',
  created_at: '2026-12-22T10:00:00Z',
  pages: 1,
  notes: [],
  left_out: [],
}

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

function stub(response: Response) {
  const fetchMock = vi.fn().mockResolvedValue(response)
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('layout API', () => {
  it('asks which layout was uploaded', async () => {
    const fetchMock = stub(json({ custom: layout }))

    await expect(getLayout()).resolves.toEqual({ custom: layout })

    expect(fetchMock.mock.calls[0][0]).toBe('/api/layout')
  })

  it('uploads the file as form data and returns the layout', async () => {
    const fetchMock = stub(json(layout, 201))
    const file = new File(['\\documentclass{article}'], 'resume.tex')

    await expect(uploadLayout(file)).resolves.toEqual(layout)

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/layout')
    expect(init.method).toBe('POST')
    expect(init.body).toBeInstanceOf(FormData)
    expect((init.body as FormData).get('file')).toBeInstanceOf(File)
    // The browser sets the multipart header itself, with its boundary.
    expect(new Headers(init.headers).has('Content-Type')).toBe(false)
  })

  it('reports why a file was refused', async () => {
    stub(json({ detail: 'Your file uses \\input, which Jobviously does not allow.' }, 422))

    await expect(uploadLayout(new File(['x'], 'resume.tex'))).rejects.toMatchObject({
      status: 422,
      message: 'Your file uses \\input, which Jobviously does not allow.',
    })
  })

  it('removes the layout', async () => {
    const fetchMock = stub(new Response(null, { status: 204 }))

    await expect(removeLayout()).resolves.toBeUndefined()

    expect(fetchMock.mock.calls[0][1].method).toBe('DELETE')
  })

  it('downloads the preview with its page count', async () => {
    const fetchMock = stub(
      new Response('%PDF', {
        headers: { 'X-Page-Count': '2', 'Content-Disposition': 'attachment; filename="Jane Doe layout preview.pdf"' },
      }),
    )

    const file = await downloadLayoutPreview()

    expect(fetchMock.mock.calls[0][0]).toBe('/api/layout/preview')
    expect(file.filename).toBe('Jane Doe layout preview.pdf')
    expect(file.pages).toBe(2)
  })
})