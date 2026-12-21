import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Job } from '../api/types.ts'
import { jsonResponse, mockApi } from '../test/mockApi.ts'
import { renderApp } from '../test/renderApp.tsx'

const stored: Job = {
  id: 'job000000001',
  title: 'Backend Engineer',
  company: 'Acme',
  text: 'We are hiring a backend engineer who knows Python, FastAPI and SQL well.',
  created_at: '2026-12-21T10:00:00Z',
  updated_at: '2026-12-21T10:00:00Z',
}
const { text: _text, ...storedSummary } = stored

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('Jobs list', () => {
  it('invites you to add a job when there are none', async () => {
    mockApi()
    renderApp('/jobs')

    expect(await screen.findByText('No jobs yet. Paste a job description to get started.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Add a job' })).toHaveAttribute('href', '/jobs/new')
  })

  it('lists saved jobs with company and date, each linking to its analysis', async () => {
    mockApi({ 'GET /api/jobs': () => jsonResponse([storedSummary]) })
    renderApp('/jobs')

    expect(await screen.findByRole('link', { name: 'Backend Engineer' })).toHaveAttribute('href', '/jobs/job000000001')
    expect(screen.getByText('Acme')).toBeInTheDocument()
    expect(screen.getByText('Added 21 Dec 2026')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Analyze Backend Engineer at Acme' })).toHaveAttribute(
      'href',
      '/jobs/job000000001',
    )
    expect(screen.getByRole('link', { name: 'Edit Backend Engineer at Acme' })).toHaveAttribute(
      'href',
      '/jobs/job000000001/edit',
    )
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
    renderApp('/jobs')

    expect(await screen.findByText('Couldn’t load your jobs')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText('No jobs yet. Paste a job description to get started.')).toBeInTheDocument()
  })

  it('asks before deleting, and deletes when confirmed', async () => {
    const user = userEvent.setup()
    const { calls } = mockApi({
      'GET /api/jobs': () => jsonResponse([storedSummary]),
      'DELETE /api/jobs/:id': () => new Response(null, { status: 204 }),
    })
    renderApp('/jobs')

    await user.click(await screen.findByRole('button', { name: 'Delete Backend Engineer at Acme' }))
    const dialog = screen.getByRole('dialog', { name: 'Delete this job?' })
    await user.click(within(dialog).getByRole('button', { name: 'Keep job' }))
    expect(screen.getByText('Backend Engineer')).toBeInTheDocument()
    expect(calls.some((call) => call.method === 'DELETE')).toBe(false)

    await user.click(screen.getByRole('button', { name: 'Delete Backend Engineer at Acme' }))
    await user.click(
      within(screen.getByRole('dialog', { name: 'Delete this job?' })).getByRole('button', { name: 'Delete job' }),
    )

    expect(await screen.findByText('No jobs yet. Paste a job description to get started.')).toBeInTheDocument()
    expect(calls.filter((call) => call.method === 'DELETE')).toHaveLength(1)
  })

  it('says why a delete failed and keeps the job', async () => {
    const user = userEvent.setup()
    mockApi({
      'GET /api/jobs': () => jsonResponse([storedSummary]),
      'DELETE /api/jobs/:id': () => jsonResponse({ detail: 'Job not found.' }, 404),
    })
    renderApp('/jobs')

    await user.click(await screen.findByRole('button', { name: 'Delete Backend Engineer at Acme' }))
    await user.click(
      within(screen.getByRole('dialog', { name: 'Delete this job?' })).getByRole('button', { name: 'Delete job' }),
    )

    expect(await screen.findByRole('alert')).toHaveTextContent('Job not found.')
    expect(screen.getByText('Backend Engineer')).toBeInTheDocument()
  })
})