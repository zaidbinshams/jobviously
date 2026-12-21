import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Job, JobAnalysis } from '../api/types.ts'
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

const analysis: JobAnalysis = {
  job_id: job.id,
  score: 56,
  keywords: [
    { name: 'Python', importance: 'required', mentions: 2, in_profile: true, evidence: ['Skills: Languages', 'Project: Jobviously'] },
    { name: 'Kubernetes', importance: 'required', mentions: 1, in_profile: false, evidence: [] },
    { name: 'Docker', importance: 'preferred', mentions: 1, in_profile: true, evidence: ['Project: Jobviously'] },
  ],
  matched_count: 2,
  total_count: 3,
}

afterEach(() => {
  vi.unstubAllGlobals()
})

function open(overrides: Record<string, () => Response> = {}) {
  return mockApi({
    'GET /api/jobs/:id': () => jsonResponse(job),
    'GET /api/jobs/:id/analysis': () => jsonResponse(analysis),
    ...overrides,
  })
}

describe('Job analysis page', () => {
  it('shows the job, the score and the counts', async () => {
    open()
    renderApp('/jobs/job000000001')

    expect(await screen.findByRole('heading', { name: 'Backend Engineer' })).toBeInTheDocument()
    expect(screen.getByText('Acme')).toBeInTheDocument()
    const score = screen.getByRole('region', { name: 'Match score' })
    expect(within(score).getByText(/56/)).toBeInTheDocument()
    expect(within(score).getByText(/2 of the 3 skills/)).toBeInTheDocument()
  })

  it('splits required from preferred skills and puts the missing ones first', async () => {
    open()
    renderApp('/jobs/job000000001')

    const required = await screen.findByRole('region', { name: 'Required skills' })
    const rows = within(required).getAllByRole('listitem')
    expect(rows[0]).toHaveTextContent('Kubernetes')
    expect(rows[0]).toHaveTextContent('Not in your profile')
    expect(rows[1]).toHaveTextContent('Python')
    expect(rows[1]).toHaveTextContent('In your profile')
    expect(rows[1]).toHaveTextContent('Skills: Languages · Project: Jobviously')

    const preferred = screen.getByRole('region', { name: 'Preferred skills' })
    expect(within(preferred).getByText('Docker')).toBeInTheDocument()
  })

  it('leaves out a group that has no skills', async () => {
    open({
      'GET /api/jobs/:id/analysis': () =>
        jsonResponse({ ...analysis, keywords: analysis.keywords.filter((k) => k.importance === 'required') }),
    })
    renderApp('/jobs/job000000001')

    await screen.findByRole('region', { name: 'Required skills' })
    expect(screen.queryByRole('region', { name: 'Preferred skills' })).not.toBeInTheDocument()
  })

  it('explains when no known skills were found, instead of showing a score', async () => {
    open({
      'GET /api/jobs/:id/analysis': () =>
        jsonResponse({ ...analysis, score: null, keywords: [], matched_count: 0, total_count: 0 }),
    })
    renderApp('/jobs/job000000001')

    expect(await screen.findByText(/found no skills it recognises/)).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Match score' })).not.toBeInTheDocument()
  })

  it('asks for a profile first when none is saved', async () => {
    open({
      'GET /api/jobs/:id/analysis': () =>
        jsonResponse({ detail: 'Import and save your profile first, then analyze a job.' }, 409),
    })
    renderApp('/jobs/job000000001')

    expect(await screen.findByRole('heading', { name: 'Backend Engineer' })).toBeInTheDocument()
    expect(screen.getByText(/needs your profile/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Go to your profile' })).toHaveAttribute('href', '/profile')
  })

  it('says so when the job does not exist', async () => {
    mockApi({
      'GET /api/jobs/:id': () => jsonResponse({ detail: 'Job not found.' }, 404),
      'GET /api/jobs/:id/analysis': () => jsonResponse({ detail: 'Job not found.' }, 404),
    })
    renderApp('/jobs/gone')

    expect(await screen.findByText('Job not found.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to jobs' })).toHaveAttribute('href', '/jobs')
  })

  it('offers a retry when the analysis fails', async () => {
    const user = userEvent.setup()
    let attempts = 0
    open({
      'GET /api/jobs/:id/analysis': () => {
        attempts += 1
        return attempts === 1 ? jsonResponse({ detail: 'Server error' }, 500) : jsonResponse(analysis)
      },
    })
    renderApp('/jobs/job000000001')

    expect(await screen.findByText('Couldn’t open this job')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByRole('region', { name: 'Match score' })).toBeInTheDocument()
  })

  it('links to editing the job and back to the list', async () => {
    open()
    renderApp('/jobs/job000000001')

    expect(await screen.findByRole('link', { name: 'Edit job' })).toHaveAttribute('href', '/jobs/job000000001/edit')
    expect(screen.getByRole('link', { name: 'Back to jobs' })).toHaveAttribute('href', '/jobs')
  })
})