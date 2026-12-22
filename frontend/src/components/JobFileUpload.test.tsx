import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { jsonResponse, mockApi } from '../test/mockApi.ts'
import { renderApp } from '../test/renderApp.tsx'

const posting = 'Backend Engineer at Acme. We use Python and FastAPI to build APIs.'

afterEach(() => {
  vi.unstubAllGlobals()
})

const textFile = (name = 'job.txt', content = posting) => new File([content], name, { type: 'text/plain' })

describe('Uploading a job description file', () => {
  it('fills the description with the text of the file, and says to check it', async () => {
    const user = userEvent.setup()
    const { calls } = mockApi({ 'POST /api/jobs/extract-text': () => jsonResponse({ text: posting }) })
    renderApp('/jobs/new')

    await user.upload(await screen.findByLabelText('Upload a PDF or text file'), textFile())

    expect(await screen.findByLabelText('Job description')).toHaveValue(posting)
    expect(screen.getByText('Read job.txt. Check the text below before you save.')).toBeInTheDocument()
    const upload = calls.find((call) => call.path === '/api/jobs/extract-text')
    expect(upload?.method).toBe('POST')
    // Reading a file saves nothing.
    expect(calls.some((call) => call.path === '/api/jobs' && call.method === 'POST')).toBe(false)
  })

  it('does not replace text the user typed without asking', async () => {
    const user = userEvent.setup()
    mockApi({ 'POST /api/jobs/extract-text': () => jsonResponse({ text: posting }) })
    renderApp('/jobs/new')

    await user.type(await screen.findByLabelText('Job description'), 'My own notes about the role')
    await user.upload(screen.getByLabelText('Upload a PDF or text file'), textFile())

    const dialog = await screen.findByRole('dialog', { name: 'Replace the description?' })
    await user.click(within(dialog).getByRole('button', { name: 'Keep my text' }))
    expect(screen.getByLabelText('Job description')).toHaveValue('My own notes about the role')

    await user.upload(screen.getByLabelText('Upload a PDF or text file'), textFile())
    await user.click(
      within(await screen.findByRole('dialog', { name: 'Replace the description?' })).getByRole('button', {
        name: "Use the file's text",
      }),
    )
    expect(screen.getByLabelText('Job description')).toHaveValue(posting)
  })

  it('shows the reason when the server cannot read the file', async () => {
    const user = userEvent.setup()
    mockApi({
      'POST /api/jobs/extract-text': () =>
        jsonResponse({ detail: 'This PDF looks scanned (no selectable text). Paste the job description instead.' }, 422),
    })
    renderApp('/jobs/new')

    await user.upload(await screen.findByLabelText('Upload a PDF or text file'), new File(['x'], 'scan.pdf', { type: 'application/pdf' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('looks scanned')
    expect(screen.getByLabelText('Job description')).toHaveValue('')
  })

  it('refuses an unsuitable file without sending it', async () => {
    const user = userEvent.setup({ applyAccept: false })
    const { calls } = mockApi()
    renderApp('/jobs/new')

    await user.upload(await screen.findByLabelText('Upload a PDF or text file'), new File(['x'], 'job.docx'))

    expect(await screen.findByRole('alert')).toHaveTextContent('Word files')
    expect(calls.some((call) => call.path === '/api/jobs/extract-text')).toBe(false)
  })

  it('counts as an unsaved change, so leaving asks first', async () => {
    const user = userEvent.setup()
    mockApi({ 'POST /api/jobs/extract-text': () => jsonResponse({ text: posting }) })
    renderApp('/jobs/new')

    await user.upload(await screen.findByLabelText('Upload a PDF or text file'), textFile())
    await screen.findByText(/Check the text below/)
    await user.click(screen.getByRole('button', { name: 'Cancel' }))

    expect(screen.getByRole('dialog', { name: 'Discard your changes?' })).toBeInTheDocument()
  })
})