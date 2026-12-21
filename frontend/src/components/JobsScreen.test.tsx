import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Job } from '../api/types.ts'
import { jsonResponse, mockApi } from '../test/mockApi.ts'
import JobsScreen from './JobsScreen.tsx'

const longText = 'We are hiring a backend engineer who knows Python, FastAPI and SQL well.'

const stored: Job = {
  id: 'job000000001',
  title: 'Backend Engineer',
  company: 'Acme',
  text: longText,
  created_at: '2026-12-21T10:00:00Z',
  updated_at: '2026-12-21T10:00:00Z',
}
const { text: _text, ...storedSummary } = stored

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('JobsScreen', () => {
  it('invites you to add a job when there are none', async () => {
    mockApi()
    render(<JobsScreen />)

    expect(await screen.findByText('No jobs yet. Paste a job description to get started.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Add a job' })).toBeInTheDocument()
  })

  it('lists saved jobs with company and date', async () => {
    mockApi({ 'GET /api/jobs': () => jsonResponse([storedSummary]) })
    render(<JobsScreen />)

    expect(await screen.findByText('Backend Engineer')).toBeInTheDocument()
    expect(screen.getByText('Acme')).toBeInTheDocument()
    expect(screen.getByText('Added 21 Dec 2026')).toBeInTheDocument()
  })

  it('offers a retry when the list cannot be loaded', async () => {
    const user = userEvent.setup()
    let attempts = 0
    mockApi({
      'GET /api/jobs': () => {
        attempts += 1
        return attempts === 1 ? jsonResponse({ detail: 'Server error' }, 500) : jsonResponse([])
      },
    })
    render(<JobsScreen />)

    expect(await screen.findByText('Couldn’t load your jobs')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText('No jobs yet. Paste a job description to get started.')).toBeInTheDocument()
  })

  it('adds a job and shows it in the list', async () => {
    const user = userEvent.setup()
    const { calls } = mockApi({
      'POST /api/jobs': ({ body }) => jsonResponse({ ...stored, ...JSON.parse(body as string) }, 201),
    })
    render(<JobsScreen />)

    await user.click(await screen.findByRole('button', { name: 'Add a job' }))
    await user.type(screen.getByLabelText('Job title'), '  Backend Engineer ')
    await user.type(screen.getByLabelText('Company'), 'Acme')
    await user.type(screen.getByLabelText('Job description'), longText)
    await user.click(screen.getByRole('button', { name: 'Save job' }))

    expect(await screen.findByRole('heading', { name: 'Jobs' })).toBeInTheDocument()
    expect(screen.getByText('Backend Engineer')).toBeInTheDocument()
    const post = calls.find((call) => call.method === 'POST')
    expect(JSON.parse(post?.body as string)).toEqual({
      title: 'Backend Engineer',
      company: 'Acme',
      text: longText,
    })
  })

  it('shows what is missing and sends nothing', async () => {
    const user = userEvent.setup()
    const { calls } = mockApi()
    render(<JobsScreen />)

    await user.click(await screen.findByRole('button', { name: 'Add a job' }))
    expect(screen.queryByText('Enter a job title.')).not.toBeInTheDocument()
    await user.type(screen.getByLabelText('Job description'), 'too short')
    await user.click(screen.getByRole('button', { name: 'Save job' }))

    expect(screen.getByText('Enter a job title.')).toBeInTheDocument()
    expect(screen.getByText(/only 9 characters/)).toBeInTheDocument()
    expect(screen.getByLabelText('Job title')).toBeInvalid()
    expect(calls.some((call) => call.method === 'POST')).toBe(false)
  })

  it('keeps the form and explains when the server refuses', async () => {
    const user = userEvent.setup()
    mockApi({
      'POST /api/jobs': () =>
        jsonResponse({ detail: 'You can save up to 50 jobs. Delete one to add another.' }, 409),
    })
    render(<JobsScreen />)

    await user.click(await screen.findByRole('button', { name: 'Add a job' }))
    await user.type(screen.getByLabelText('Job title'), 'Backend Engineer')
    await user.type(screen.getByLabelText('Job description'), longText)
    await user.click(screen.getByRole('button', { name: 'Save job' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('You can save up to 50 jobs')
    expect(screen.getByLabelText('Job title')).toHaveValue('Backend Engineer')
  })

  it('edits a job, loading its full description first', async () => {
    const user = userEvent.setup()
    const { calls } = mockApi({
      'GET /api/jobs': () => jsonResponse([storedSummary]),
      'GET /api/jobs/:id': () => jsonResponse(stored),
      'PUT /api/jobs/:id': ({ body, params }) =>
        jsonResponse({ ...stored, id: params.id, ...JSON.parse(body as string) }),
    })
    render(<JobsScreen />)

    await user.click(await screen.findByRole('button', { name: 'Edit Backend Engineer at Acme' }))
    expect(await screen.findByLabelText('Job description')).toHaveValue(longText)
    const title = screen.getByLabelText('Job title')
    await user.clear(title)
    await user.type(title, 'Platform Engineer')
    await user.click(screen.getByRole('button', { name: 'Save job' }))

    expect(await screen.findByText('Platform Engineer')).toBeInTheDocument()
    const put = calls.find((call) => call.method === 'PUT')
    expect(put?.path).toBe('/api/jobs/job000000001')
    expect(JSON.parse(put?.body as string).title).toBe('Platform Engineer')
  })

  it('asks before deleting, and deletes when confirmed', async () => {
    const user = userEvent.setup()
    const { calls } = mockApi({
      'GET /api/jobs': () => jsonResponse([storedSummary]),
      'DELETE /api/jobs/:id': () => new Response(null, { status: 204 }),
    })
    render(<JobsScreen />)

    await user.click(await screen.findByRole('button', { name: 'Delete Backend Engineer at Acme' }))
    const dialog = screen.getByRole('dialog', { name: 'Delete this job?' })
    await user.click(within(dialog).getByRole('button', { name: 'Keep job' }))
    expect(screen.getByText('Backend Engineer')).toBeInTheDocument()
    expect(calls.some((call) => call.method === 'DELETE')).toBe(false)

    await user.click(screen.getByRole('button', { name: 'Delete Backend Engineer at Acme' }))
    await user.click(
      within(screen.getByRole('dialog', { name: 'Delete this job?' })).getByRole('button', {
        name: 'Delete job',
      }),
    )

    expect(await screen.findByText('No jobs yet. Paste a job description to get started.')).toBeInTheDocument()
    expect(calls.filter((call) => call.method === 'DELETE')).toHaveLength(1)
  })

  it('asks before throwing away typed changes', async () => {
    const user = userEvent.setup()
    mockApi()
    render(<JobsScreen />)

    await user.click(await screen.findByRole('button', { name: 'Add a job' }))
    await user.type(screen.getByLabelText('Job title'), 'Backend')
    await user.click(screen.getByRole('button', { name: 'Cancel' }))

    const dialog = screen.getByRole('dialog', { name: 'Discard your changes?' })
    await user.click(within(dialog).getByRole('button', { name: 'Keep editing' }))
    expect(screen.getByLabelText('Job title')).toHaveValue('Backend')

    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    await user.click(
      within(screen.getByRole('dialog', { name: 'Discard your changes?' })).getByRole('button', {
        name: 'Discard changes',
      }),
    )
    expect(await screen.findByRole('heading', { name: 'Jobs' })).toBeInTheDocument()
  })

  it('leaves an untouched form without asking', async () => {
    const user = userEvent.setup()
    mockApi()
    render(<JobsScreen />)

    await user.click(await screen.findByRole('button', { name: 'Add a job' }))
    await user.click(screen.getByRole('button', { name: 'Cancel' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Jobs' })).toBeInTheDocument()
  })
})