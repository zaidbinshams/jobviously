import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import App from './App.tsx'
import { jsonResponse, mockApi, sampleProfile } from './test/mockApi.ts'

const healthy = () => jsonResponse({ status: 'ok', app: 'Jobviously' })

function resumePdf() {
  return new File(['%PDF-1.4 fake'], 'resume.pdf', { type: 'application/pdf' })
}

describe('server status', () => {
  it('says it is checking, then that the server is connected', async () => {
    mockApi()
    render(<App />)

    expect(screen.getByRole('status')).toHaveTextContent('Checking the server…')
    expect(await screen.findByText('Connected to the server')).toBeInTheDocument()
  })

  it('explains how to start the backend when it cannot be reached', async () => {
    mockApi({
      'GET /api/health': () => {
        throw new TypeError('Failed to fetch')
      },
    })
    render(<App />)

    expect(await screen.findByText("Can't reach the server")).toBeInTheDocument()
    expect(screen.getByText('uvicorn app.main:app --reload')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Check again' })).toBeInTheDocument()
  })

  it('connects after the backend is started and the user checks again', async () => {
    let healthChecks = 0
    mockApi({
      'GET /api/health': () => {
        healthChecks += 1
        if (healthChecks === 1) throw new TypeError('Failed to fetch')
        return healthy()
      },
    })
    render(<App />)

    await userEvent.click(await screen.findByRole('button', { name: 'Check again' }))

    expect(await screen.findByText('Connected to the server')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Check again' })).not.toBeInTheDocument()
    expect(healthChecks).toBe(2)
  })
})

describe('first visit', () => {
  it('shows the product pitch and asks for a resume', async () => {
    mockApi()
    render(<App />)

    expect(screen.getByRole('link', { name: 'Jobviously' })).toBeInTheDocument()
    expect(await screen.findByRole('heading', { level: 1 })).toHaveTextContent(
      'A resume that fits each job.',
    )
    expect(screen.getByLabelText(/upload your resume/i)).toBeInTheDocument()
  })

  it('offers to retry when the saved profile cannot be loaded', async () => {
    let attempts = 0
    mockApi({
      'GET /api/profile': () => {
        attempts += 1
        if (attempts === 1) return jsonResponse({ detail: 'Database is locked.' }, 500)
        return jsonResponse({ detail: 'No profile saved yet.' }, 404)
      },
    })
    render(<App />)

    expect(await screen.findByText('Database is locked.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByLabelText(/upload your resume/i)).toBeInTheDocument()
  })
})

describe('saved profile', () => {
  it('shows the saved profile instead of the upload screen', async () => {
    mockApi({ 'GET /api/profile': () => jsonResponse(sampleProfile) })
    render(<App />)

    expect(await screen.findByRole('heading', { name: 'Your profile' })).toBeInTheDocument()
    expect(screen.getByText('Ada Lovelace')).toBeInTheDocument()
    expect(screen.queryByLabelText(/upload your resume/i)).not.toBeInTheDocument()
  })

  it('lets the user go to the import screen and back without losing the profile', async () => {
    mockApi({ 'GET /api/profile': () => jsonResponse(sampleProfile) })
    render(<App />)

    await userEvent.click(await screen.findByRole('button', { name: 'Import a different resume' }))
    expect(screen.getByLabelText(/upload your resume/i)).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Back to my profile' }))
    expect(await screen.findByRole('heading', { name: 'Your profile' })).toBeInTheDocument()
    expect(screen.getByText('Ada Lovelace')).toBeInTheDocument()
  })
})

describe('importing a resume', () => {
  it('shows progress, then the draft with its warnings, and saves only when asked', async () => {
    const user = userEvent.setup()
    let finishImport: (response: Response) => void = () => {}
    const api = mockApi({
      'POST /api/profile/import': () => new Promise<Response>((resolve) => (finishImport = resolve)),
      'PUT /api/profile': ({ body }) => jsonResponse(JSON.parse(body as string)),
    })
    render(<App />)

    await user.upload(await screen.findByLabelText(/upload your resume/i), resumePdf())
    expect(await screen.findByText('Reading resume.pdf…')).toBeInTheDocument()

    finishImport(
      jsonResponse({
        profile: sampleProfile,
        warnings: ['Email not found in your resume: ada@example.com'],
      }),
    )
    expect(await screen.findByRole('heading', { name: 'Check your draft' })).toBeInTheDocument()
    expect(screen.getByText(/Email not found in your resume/)).toBeInTheDocument()
    expect(screen.getByText('Ada Lovelace')).toBeInTheDocument()
    // Reviewing is not saving.
    expect(api.calls.some((call) => call.method === 'PUT')).toBe(false)

    await user.click(screen.getByRole('button', { name: 'Save profile' }))

    expect(await screen.findByRole('heading', { name: 'Your profile' })).toBeInTheDocument()
    const save = api.calls.find((call) => call.method === 'PUT')
    expect(JSON.parse(save?.body as string)).toEqual(sampleProfile)
  })

  it('sends the chosen file to the backend as a form upload', async () => {
    const user = userEvent.setup()
    const api = mockApi({
      'POST /api/profile/import': () => jsonResponse({ profile: sampleProfile, warnings: [] }),
    })
    render(<App />)

    await user.upload(await screen.findByLabelText(/upload your resume/i), resumePdf())
    await screen.findByRole('heading', { name: 'Check your draft' })

    const upload = api.calls.find((call) => call.path === '/api/profile/import')
    const form = upload?.body
    expect(form).toBeInstanceOf(FormData)
    expect((form as FormData).get('file')).toHaveProperty('name', 'resume.pdf')
  })

  it('discarding a draft goes back without saving anything', async () => {
    const user = userEvent.setup()
    const api = mockApi({
      'POST /api/profile/import': () => jsonResponse({ profile: sampleProfile, warnings: [] }),
    })
    render(<App />)

    await user.upload(await screen.findByLabelText(/upload your resume/i), resumePdf())
    await user.click(await screen.findByRole('button', { name: 'Discard draft' }))

    expect(await screen.findByLabelText(/upload your resume/i)).toBeInTheDocument()
    expect(api.calls.some((call) => call.method === 'PUT')).toBe(false)
  })

  it('rejects a file that is not a PDF without contacting the backend', async () => {
    // applyAccept is off so the test can hand over a wrong file, like drag and drop can.
    const user = userEvent.setup({ applyAccept: false })
    const api = mockApi()
    render(<App />)

    const notes = new File(['hello'], 'notes.txt', { type: 'text/plain' })
    await user.upload(await screen.findByLabelText(/upload your resume/i), notes)

    expect(await screen.findByRole('alert')).toHaveTextContent('That file is not a PDF.')
    expect(api.calls.some((call) => call.path === '/api/profile/import')).toBe(false)
  })

  it('shows the backend message when the import fails, and lets the user try again', async () => {
    const user = userEvent.setup()
    mockApi({
      'POST /api/profile/import': () =>
        jsonResponse({ detail: 'This PDF looks scanned (no selectable text).' }, 422),
    })
    render(<App />)

    await user.upload(await screen.findByLabelText(/upload your resume/i), resumePdf())

    expect(await screen.findByRole('alert')).toHaveTextContent('This PDF looks scanned')
    expect(screen.getByLabelText(/upload your resume/i)).toBeInTheDocument()
  })

  it('keeps the draft and shows the problem when saving fails', async () => {
    const user = userEvent.setup()
    mockApi({
      'POST /api/profile/import': () => jsonResponse({ profile: sampleProfile, warnings: [] }),
      'PUT /api/profile': () => jsonResponse({ detail: 'Database is locked.' }, 500),
    })
    render(<App />)

    await user.upload(await screen.findByLabelText(/upload your resume/i), resumePdf())
    await user.click(await screen.findByRole('button', { name: 'Save profile' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Database is locked.')
    expect(screen.getByRole('heading', { name: 'Check your draft' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Save profile' })).toBeEnabled()
  })
})

describe('editing the saved profile', () => {
  it('saves a change and shows the updated profile', async () => {
    const user = userEvent.setup()
    const api = mockApi({
      'GET /api/profile': () => jsonResponse(sampleProfile),
      'PUT /api/profile': ({ body }) => jsonResponse(JSON.parse(body as string)),
    })
    render(<App />)

    await user.click(await screen.findByRole('button', { name: 'Edit profile' }))
    expect(screen.getByRole('heading', { name: 'Edit your profile' })).toBeInTheDocument()

    const name = screen.getByLabelText('Full name')
    await user.clear(name)
    await user.type(name, 'Ada King')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))

    expect(await screen.findByRole('heading', { name: 'Your profile' })).toBeInTheDocument()
    expect(screen.getByText('Ada King')).toBeInTheDocument()
    const put = api.calls.find((call) => call.method === 'PUT')
    expect(JSON.parse(put?.body as string).contact.name).toBe('Ada King')
  })

  it('stays in the editor with the typed text when saving fails', async () => {
    const user = userEvent.setup()
    mockApi({
      'GET /api/profile': () => jsonResponse(sampleProfile),
      'PUT /api/profile': () => jsonResponse({ detail: 'Database is locked.' }, 500),
    })
    render(<App />)

    await user.click(await screen.findByRole('button', { name: 'Edit profile' }))
    await user.type(screen.getByLabelText('Full name'), ' King')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Database is locked.')
    expect(screen.getByLabelText('Full name')).toHaveValue('Ada Lovelace King')
    expect(screen.getByRole('button', { name: 'Save changes' })).toBeEnabled()
  })

  it('cancelling leaves the saved profile as it was', async () => {
    const user = userEvent.setup()
    const api = mockApi({ 'GET /api/profile': () => jsonResponse(sampleProfile) })
    render(<App />)

    await user.click(await screen.findByRole('button', { name: 'Edit profile' }))
    await user.click(screen.getByRole('button', { name: 'Cancel' }))

    expect(await screen.findByRole('heading', { name: 'Your profile' })).toBeInTheDocument()
    expect(screen.getByText('Ada Lovelace')).toBeInTheDocument()
    expect(api.calls.some((call) => call.method === 'PUT')).toBe(false)
  })
})

describe('App navigation', () => {
  it('switches between Profile and Jobs without losing the other tab', async () => {
    const user = userEvent.setup()
    mockApi()
    render(<App />)

    const nav = screen.getByRole('navigation', { name: 'Main' })
    expect(within(nav).getByRole('button', { name: 'Profile' })).toHaveAttribute('aria-current', 'page')

    await user.click(within(nav).getByRole('button', { name: 'Jobs' }))
    expect(within(nav).getByRole('button', { name: 'Jobs' })).toHaveAttribute('aria-current', 'page')
    expect(await screen.findByRole('heading', { name: 'Jobs' })).toBeVisible()

    await user.click(screen.getByRole('button', { name: 'Add a job' }))
    await user.type(screen.getByLabelText('Job title'), 'Half typed')
    await user.click(within(nav).getByRole('button', { name: 'Profile' }))
    expect(screen.queryByLabelText('Job title')).not.toBeVisible()

    await user.click(within(nav).getByRole('button', { name: 'Jobs' }))
    expect(screen.getByLabelText('Job title')).toHaveValue('Half typed')
  })
})