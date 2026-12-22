import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { CustomLayout, Job, TailoredResume, Tailoring } from '../api/types.ts'
import { MAX_LAYOUT_BYTES } from '../lib/layoutFile.ts'
import { jsonResponse, mockApi } from '../test/mockApi.ts'
import { renderApp } from '../test/renderApp.tsx'

const job: Job = {
  id: 'job000000001',
  title: 'Backend Engineer',
  company: 'Acme',
  text: 'We are hiring a backend engineer who knows Python, FastAPI and SQL well.',
  created_at: '2026-12-21T10:00:00Z',
  updated_at: '2026-12-21T10:00:00Z',
}

const resume: TailoredResume = {
  overview: '',
  experience: [
    {
      id: 'ex000001',
      heading: 'Software Engineer, Analytical Engines Ltd',
      meta: 'May 2024 – Jul 2024',
      moved_from: null,
      bullets: [{ id: 'bu000001', text: 'Built the first compiler.', original: 'Built the first compiler.', changed: false, reason: '' }],
    },
  ],
  additional_experience: [],
  leadership: [],
  projects: [],
  skill_groups: [],
  job_skills: [],
  achievements: [],
  certifications: [],
  dropped: [],
  rejected: [],
  warnings: [],
}

const saved: Tailoring = { id: 't0000000001', job_id: job.id, created_at: '2026-12-22T10:00:00Z', resume }

const mine: CustomLayout = {
  name: 'resume.tex',
  created_at: '2026-12-22T11:00:00Z',
  pages: 2,
  notes: ['Removed \\input{glyphtounicode} and \\pdfgentounicode=1. They only help pdfTeX.'],
  left_out: [],
}

let clicked: { href: string; download: string }[] = []

beforeEach(() => {
  clicked = []
  URL.createObjectURL = vi.fn(() => 'blob:resume')
  URL.revokeObjectURL = vi.fn()
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    clicked.push({ href: this.href, download: this.download })
  })
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

function pdf(pages = 1, filename = 'Jane Doe resume.pdf') {
  return () =>
    new Response('%PDF-1.5', {
      headers: { 'Content-Type': 'application/pdf', 'X-Page-Count': String(pages), 'Content-Disposition': `attachment; filename="${filename}"` },
    })
}

function open(overrides: Record<string, () => Response | Promise<Response>> = {}) {
  return mockApi({
    'GET /api/jobs/:id': () => jsonResponse(job),
    'GET /api/jobs/:id/tailoring': () => jsonResponse(saved),
    ...overrides,
  })
}

const texFile = (name = 'resume.tex', content = '\\documentclass{article}\\begin{document}Hi\\end{document}') =>
  new File([content], name, { type: 'application/x-tex' })

const page = '/jobs/job000000001/tailored'
const classicRadio = () => screen.getByRole('radio', { name: 'Jobviously’s layout' })

describe('Choosing a layout', () => {
  it('starts on Jobviously’s layout, with no uploaded layout to choose', async () => {
    open()
    renderApp(page)

    expect(await screen.findByRole('group', { name: 'Layout' })).toBeInTheDocument()
    expect(classicRadio()).toBeChecked()
    expect(screen.getByRole('radio', { name: /My layout \(upload a \.tex file first\)/ })).toBeDisabled()
    expect(screen.getByLabelText('Upload my .tex file')).toBeInTheDocument()
    expect(screen.getByText(/sends the file once to Gemini/)).toBeInTheDocument()
  })

  it('offers an uploaded layout without switching to it, and says what to know about it', async () => {
    open({
      'GET /api/layout': () =>
        jsonResponse({ custom: { ...mine, left_out: ['Certifications'], notes: [...mine.notes, 'This layout does not show: grade (Education).'] } }),
    })
    renderApp(page)

    const radio = await screen.findByRole('radio', { name: 'My layout (resume.tex)' })
    expect(radio).toBeEnabled()
    expect(radio).not.toBeChecked()
    expect(classicRadio()).toBeChecked()
    expect(screen.getByText(/takes 2 pages in this layout/)).toBeInTheDocument()
    expect(screen.getByText(/Your layout has no place for: Certifications\. They will not appear in the PDF/)).toBeInTheDocument()
    expect(screen.getByText(/Removed \\input\{glyphtounicode\}/)).toBeInTheDocument()
    expect(screen.getByText('This layout does not show: grade (Education).')).toBeInTheDocument()
    expect(screen.getByLabelText('Replace my layout')).toBeInTheDocument()
  })

  it('downloads in Jobviously’s layout unless the other one is picked', async () => {
    const user = userEvent.setup()
    const { calls } = open({ 'GET /api/layout': () => jsonResponse({ custom: mine }), 'GET /api/jobs/:id/tailoring/pdf': pdf(1) })
    renderApp(page)

    await user.click(await screen.findByRole('button', { name: 'Download PDF' }))
    await screen.findByText('The PDF fits on one page.')
    await user.click(screen.getByRole('radio', { name: 'My layout (resume.tex)' }))
    await user.click(screen.getByRole('button', { name: 'Download PDF' }))

    const asked = calls.filter((call) => call.path.includes('/tailoring/pdf')).map((call) => call.path)
    expect(asked).toEqual(['/api/jobs/job000000001/tailoring/pdf', '/api/jobs/job000000001/tailoring/pdf?layout=mine'])
  })

  it('downloads the LaTeX in the chosen layout too', async () => {
    const user = userEvent.setup()
    const { calls } = open({
      'GET /api/layout': () => jsonResponse({ custom: mine }),
      'GET /api/jobs/:id/tailoring/latex': () =>
        new Response('\\documentclass{article}', { headers: { 'Content-Disposition': 'attachment; filename="Jane Doe resume.tex"' } }),
    })
    renderApp(page)

    await user.click(await screen.findByRole('radio', { name: 'My layout (resume.tex)' }))
    await user.click(screen.getByRole('button', { name: 'Download LaTeX' }))

    await waitFor(() => expect(clicked).toEqual([{ href: 'blob:resume', download: 'Jane Doe resume.tex' }]))
    expect(calls.some((call) => call.path === '/api/jobs/job000000001/tailoring/latex?layout=mine')).toBe(true)
  })

  it('forgets the page count of the last PDF when the layout changes', async () => {
    const user = userEvent.setup()
    open({ 'GET /api/layout': () => jsonResponse({ custom: mine }), 'GET /api/jobs/:id/tailoring/pdf': pdf(2) })
    renderApp(page)

    await user.click(await screen.findByRole('button', { name: 'Download PDF' }))
    expect(await screen.findByText(/The PDF is 2 pages long/)).toBeInTheDocument()
    await user.click(screen.getByRole('radio', { name: 'My layout (resume.tex)' }))

    expect(screen.queryByText(/The PDF is 2 pages long/)).not.toBeInTheDocument()
  })
})

describe('Uploading a layout', () => {
  it('sends the file, shows progress, then switches to the new layout', async () => {
    const user = userEvent.setup()
    let finish: (response: Response) => void = () => {}
    const pending = new Promise<Response>((resolve) => {
      finish = resolve
    })
    const { calls } = open({ 'POST /api/layout': () => pending })
    renderApp(page)

    await user.upload(await screen.findByLabelText('Upload my .tex file'), texFile())

    expect(await screen.findByText('Reading your file…')).toBeInTheDocument()
    expect(within(screen.getByRole('group', { name: 'Layout' })).getByRole('status')).toHaveTextContent('Reading your layout')
    expect(screen.getByRole('button', { name: 'Download PDF' })).toBeInTheDocument() // the rest of the page stays usable
    finish(jsonResponse(mine, 201))

    const radio = await screen.findByRole('radio', { name: 'My layout (resume.tex)' })
    expect(radio).toBeChecked()
    expect(screen.getByText(/takes 2 pages in this layout/)).toBeInTheDocument()
    const upload = calls.find((call) => call.method === 'POST' && call.path === '/api/layout')
    expect(upload?.body).toBeInstanceOf(FormData)
    expect((upload!.body as FormData).get('file')).toBeInstanceOf(File)
  })

  it('uses the new layout for the next PDF', async () => {
    const user = userEvent.setup()
    const { calls } = open({ 'POST /api/layout': () => jsonResponse(mine, 201), 'GET /api/jobs/:id/tailoring/pdf': pdf(1) })
    renderApp(page)

    await user.upload(await screen.findByLabelText('Upload my .tex file'), texFile())
    await screen.findByRole('radio', { name: 'My layout (resume.tex)', checked: true })
    await user.click(screen.getByRole('button', { name: 'Download PDF' }))

    await waitFor(() => expect(calls.some((call) => call.path.endsWith('/tailoring/pdf?layout=mine'))).toBe(true))
  })

  it('shows why the server refused the file and keeps what was there', async () => {
    const user = userEvent.setup()
    open({
      'POST /api/layout': () =>
        jsonResponse({ detail: 'Your file uses \\input, which Jobviously does not allow because it can read other files.' }, 422),
    })
    renderApp(page)

    await user.upload(await screen.findByLabelText('Upload my .tex file'), texFile())

    expect(await screen.findByRole('alert')).toHaveTextContent('Your file uses \\input')
    expect(classicRadio()).toBeChecked()
    expect(screen.getByRole('radio', { name: /My layout \(upload a \.tex file first\)/ })).toBeDisabled()
    expect(screen.getByLabelText('Upload my .tex file')).toBeEnabled()
  })

  it('refuses the wrong kind of file in the browser, without sending it', async () => {
    const user = userEvent.setup({ applyAccept: false }) // a person can still choose "all files" in the picker
    const { calls } = open()
    renderApp(page)

    await user.upload(await screen.findByLabelText('Upload my .tex file'), new File(['x'], 'resume.pdf'))

    expect(await screen.findByRole('alert')).toHaveTextContent('ends in .tex')
    expect(calls.some((call) => call.method === 'POST')).toBe(false)
  })

  it('refuses a file that is too big in the browser', async () => {
    const user = userEvent.setup()
    const { calls } = open()
    renderApp(page)

    await user.upload(await screen.findByLabelText('Upload my .tex file'), texFile('resume.tex', 'x'.repeat(MAX_LAYOUT_BYTES + 1)))

    expect(await screen.findByRole('alert')).toHaveTextContent('larger than 150 KB')
    expect(calls.some((call) => call.method === 'POST')).toBe(false)
  })
})

describe('Managing the uploaded layout', () => {
  it('removes it and goes back to Jobviously’s layout', async () => {
    const user = userEvent.setup()
    const { calls } = open({
      'GET /api/layout': () => jsonResponse({ custom: mine }),
      'DELETE /api/layout': () => new Response(null, { status: 204 }),
    })
    renderApp(page)

    await user.click(await screen.findByRole('radio', { name: 'My layout (resume.tex)' }))
    await user.click(screen.getByRole('button', { name: 'Remove my layout' }))

    expect(await screen.findByRole('radio', { name: /upload a \.tex file first/ })).toBeDisabled()
    expect(classicRadio()).toBeChecked()
    expect(calls.some((call) => call.method === 'DELETE' && call.path === '/api/layout')).toBe(true)
    expect(screen.queryByRole('button', { name: 'Remove my layout' })).not.toBeInTheDocument()
  })

  it('downloads a preview of the profile in the uploaded layout', async () => {
    const user = userEvent.setup()
    const { calls } = open({
      'GET /api/layout': () => jsonResponse({ custom: mine }),
      'GET /api/layout/preview': pdf(2, 'Jane Doe layout preview.pdf'),
    })
    renderApp(page)

    await user.click(await screen.findByRole('button', { name: 'Download a preview' }))

    await waitFor(() => expect(clicked).toEqual([{ href: 'blob:resume', download: 'Jane Doe layout preview.pdf' }]))
    expect(calls.some((call) => call.path === '/api/layout/preview')).toBe(true)
  })

  it('shows why a preview could not be built', async () => {
    const user = userEvent.setup()
    open({
      'GET /api/layout': () => jsonResponse({ custom: mine }),
      'GET /api/layout/preview': () => jsonResponse({ detail: 'The LaTeX compiler could not build the PDF: Missing $ inserted.' }, 422),
    })
    renderApp(page)

    await user.click(await screen.findByRole('button', { name: 'Download a preview' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Missing $ inserted')
    expect(clicked).toEqual([])
  })

  it('says so when it cannot find out whether a layout was uploaded, and still offers Jobviously’s', async () => {
    open({ 'GET /api/layout': () => jsonResponse({ detail: 'Something broke.' }, 500) })
    renderApp(page)

    expect(await screen.findByRole('alert')).toHaveTextContent('Couldn’t check for your uploaded layout. Something broke.')
    expect(classicRadio()).toBeChecked()
    expect(screen.getByRole('button', { name: 'Download PDF' })).toBeEnabled()
  })
})