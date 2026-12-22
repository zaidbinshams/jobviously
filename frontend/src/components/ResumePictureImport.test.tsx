import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { MAX_RESUME_BYTES } from '../lib/resumeFile.ts'
import { jsonResponse, mockApi, sampleProfile } from '../test/mockApi.ts'
import { renderApp } from '../test/renderApp.tsx'

const picture = (name = 'scan.png', type = 'image/png') => new File(['not really a picture'], name, { type })

describe('Importing a scan or a photo of a resume', () => {
  it('offers pictures as well as PDFs in the file chooser', async () => {
    mockApi()
    renderApp()

    const input = await screen.findByLabelText(/upload your resume/i)
    const accept = input.getAttribute('accept') ?? ''
    expect(accept).toContain('application/pdf')
    expect(accept).toContain('image/png')
    expect(accept).toContain('image/jpeg')
    expect(accept).toContain('image/webp')
    expect(screen.getByText(/a scan or photo of your resume/i)).toBeInTheDocument()
  })

  it('uploads the picture and warns that OCR can mix up letters, without saving anything', async () => {
    const user = userEvent.setup()
    const api = mockApi({
      'POST /api/profile/import': () => jsonResponse({ profile: sampleProfile, warnings: [], read_by: 'ocr' }),
    })
    renderApp()

    await user.upload(await screen.findByLabelText(/upload your resume/i), picture())

    expect(await screen.findByRole('heading', { name: 'Check your draft' })).toBeInTheDocument()
    expect(screen.getByText(/scan\.png was read as a picture/)).toHaveTextContent(
      'Check every section below before you save',
    )
    const upload = api.calls.find((call) => call.path === '/api/profile/import')
    const form = upload?.body
    expect(form).toBeInstanceOf(FormData)
    expect((form as FormData).get('file')).toHaveProperty('name', 'scan.png')
    expect(api.calls.some((call) => call.method === 'PUT')).toBe(false)
  })

  it('says so when AI read the picture', async () => {
    const user = userEvent.setup()
    mockApi({
      'POST /api/profile/import': () => jsonResponse({ profile: sampleProfile, warnings: [], read_by: 'ai' }),
    })
    renderApp()

    await user.upload(await screen.findByLabelText(/upload your resume/i), picture('photo.jpg', 'image/jpeg'))

    expect(await screen.findByText(/AI read photo\.jpg from a picture/)).toBeInTheDocument()
  })

  it('shows no picture warning for a PDF with real text', async () => {
    const user = userEvent.setup()
    mockApi({
      'POST /api/profile/import': () => jsonResponse({ profile: sampleProfile, warnings: [], read_by: 'text' }),
    })
    renderApp()

    await user.upload(
      await screen.findByLabelText(/upload your resume/i),
      new File(['%PDF-1.4 fake'], 'resume.pdf', { type: 'application/pdf' }),
    )

    expect(await screen.findByRole('heading', { name: 'Check your draft' })).toBeInTheDocument()
    expect(screen.queryByText(/from a picture|read as a picture/)).not.toBeInTheDocument()
  })

  it('keeps the usual list of things to check next to the picture warning', async () => {
    const user = userEvent.setup()
    mockApi({
      'POST /api/profile/import': () =>
        jsonResponse({
          profile: sampleProfile,
          warnings: ['Email not found in your resume: ada@example.com'],
          read_by: 'ocr',
        }),
    })
    renderApp()

    await user.upload(await screen.findByLabelText(/upload your resume/i), picture())

    expect(await screen.findByText(/Email not found in your resume/)).toBeInTheDocument()
    expect(screen.getByText(/read as a picture/)).toBeInTheDocument()
  })

  it('rejects a picture over 5 MB without contacting the backend', async () => {
    const user = userEvent.setup()
    const api = mockApi()
    renderApp()

    const big = new File([new Uint8Array(MAX_RESUME_BYTES + 1)], 'big.png', { type: 'image/png' })
    await user.upload(await screen.findByLabelText(/upload your resume/i), big)

    expect(await screen.findByRole('alert')).toHaveTextContent('That picture is larger than 5 MB.')
    expect(api.calls.some((call) => call.path === '/api/profile/import')).toBe(false)
  })

  it('shows the backend message when nothing could be read from a picture', async () => {
    const user = userEvent.setup()
    mockApi({
      'POST /api/profile/import': () =>
        jsonResponse({ detail: 'Could not find any readable text in that file. Try a clearer scan or photo.' }, 422),
    })
    renderApp()

    await user.upload(await screen.findByLabelText(/upload your resume/i), picture())

    expect(await screen.findByRole('alert')).toHaveTextContent('Try a clearer scan or photo')
  })
})