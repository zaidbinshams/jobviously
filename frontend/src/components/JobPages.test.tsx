import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Job, JobAnalysis } from '../api/types.ts'
import { jsonResponse, mockApi } from '../test/mockApi.ts'
import { renderApp } from '../test/renderApp.tsx'

const longText = 'We are hiring a backend engineer who knows Python, FastAPI and SQL well.'

const stored: Job = {
  id: 'job000000001',
  title: 'Backend Engineer',
  company: 'Acme',
  text: longText,
  created_at: '2026-12-21T10:00:00Z',
  updated_at: '2026-12-21T10:00:00Z',
}

const analysis: JobAnalysis = {
  job_id: stored.id,
  score: 67,
  keywords: [
    { name: 'Python', importance: 'required', mentions: 1, in_profile: true, evidence: ['Skills: Languages'], choice: null },
    { name: 'SQL', importance: 'required', mentions: 1, in_profile: false, evidence: [], choice: null },
  ],
  matched_count: 1,
  total_count: 2,
}

const analysisRoutes = {
  'GET /api/jobs/:id': () => jsonResponse(stored),
  'GET /api/jobs/:id/analysis': () => jsonResponse(analysis),
}

afterEach(() => {
  vi.unstubAllGlobals()
})

async function fillNewJob(user: ReturnType<typeof userEvent.setup>) {
  await user.type(await screen.findByLabelText('Job title'), '  Backend Engineer ')
  await user.type(screen.getByLabelText('Company'), 'Acme')
  await user.type(screen.getByLabelText('Job description'), longText)
}

describe('Add a job', () => {
  it('saves the job and lands straight on its analysis', async () => {
    const user = userEvent.setup()
    const { calls } = mockApi({
      ...analysisRoutes,
      'POST /api/jobs': ({ body }) => jsonResponse({ ...stored, ...JSON.parse(body as string) }, 201),
    })
    const router = renderApp('/jobs/new')

    await fillNewJob(user)
    await user.click(screen.getByRole('button', { name: 'Save job' }))

    expect(await screen.findByRole('heading', { name: 'Backend Engineer' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/jobs/job000000001')
    // The form is replaced in the history, so Back does not return to it.
    expect(router.state.historyAction).toBe('REPLACE')
    expect(await screen.findByText(/percent match/)).toBeInTheDocument()
    const post = calls.find((call) => call.method === 'POST')
    expect(JSON.parse(post?.body as string)).toEqual({ title: 'Backend Engineer', company: 'Acme', text: longText })
  })

  it('shows what is missing and sends nothing', async () => {
    const user = userEvent.setup()
    const { calls } = mockApi()
    renderApp('/jobs/new')

    expect(screen.queryByText('Enter a job title.')).not.toBeInTheDocument()
    await user.type(await screen.findByLabelText('Job description'), 'too short')
    await user.click(screen.getByRole('button', { name: 'Save job' }))

    expect(screen.getByText('Enter a job title.')).toBeInTheDocument()
    expect(screen.getByText(/only 9 characters/)).toBeInTheDocument()
    expect(screen.getByLabelText('Job title')).toBeInvalid()
    expect(calls.some((call) => call.method === 'POST')).toBe(false)
  })

  it('keeps the form and explains when the server refuses', async () => {
    const user = userEvent.setup()
    mockApi({
      'POST /api/jobs': () => jsonResponse({ detail: 'You can save up to 50 jobs. Delete one to add another.' }, 409),
    })
    const router = renderApp('/jobs/new')

    await fillNewJob(user)
    await user.click(screen.getByRole('button', { name: 'Save job' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('You can save up to 50 jobs')
    // What was typed is still there, so nothing has to be typed again.
    expect(screen.getByLabelText('Job title')).toHaveValue('  Backend Engineer ')
    expect(router.state.location.pathname).toBe('/jobs/new')
  })

  it('leaves an untouched form without asking', async () => {
    const user = userEvent.setup()
    mockApi()
    const router = renderApp('/jobs/new')

    await user.click(await screen.findByRole('button', { name: 'Cancel' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/jobs')
  })

  it('asks before throwing away typed changes when you press Cancel', async () => {
    const user = userEvent.setup()
    mockApi()
    const router = renderApp('/jobs/new')

    await user.type(await screen.findByLabelText('Job title'), 'Backend')
    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    await user.click(
      within(screen.getByRole('dialog', { name: 'Discard your changes?' })).getByRole('button', {
        name: 'Keep editing',
      }),
    )
    expect(screen.getByLabelText('Job title')).toHaveValue('Backend')
    expect(router.state.location.pathname).toBe('/jobs/new')

    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    await user.click(
      within(screen.getByRole('dialog', { name: 'Discard your changes?' })).getByRole('button', {
        name: 'Discard changes',
      }),
    )
    expect(await screen.findByRole('heading', { name: 'Jobs' })).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('asks before leaving through the Profile tab with typed changes', async () => {
    const user = userEvent.setup()
    mockApi()
    const router = renderApp('/jobs/new')
    const nav = screen.getByRole('navigation', { name: 'Main' })

    await user.type(await screen.findByLabelText('Job title'), 'Backend')
    await user.click(within(nav).getByRole('link', { name: 'Profile' }))

    const dialog = screen.getByRole('dialog', { name: 'Discard your changes?' })
    await user.click(within(dialog).getByRole('button', { name: 'Keep editing' }))
    expect(router.state.location.pathname).toBe('/jobs/new')
    expect(screen.getByLabelText('Job title')).toHaveValue('Backend')

    await user.click(within(nav).getByRole('link', { name: 'Profile' }))
    await user.click(
      within(screen.getByRole('dialog', { name: 'Discard your changes?' })).getByRole('button', {
        name: 'Discard changes',
      }),
    )
    expect(router.state.location.pathname).toBe('/profile')
  })
})

describe('Edit a job', () => {
  it('loads the full description, saves, and shows the new analysis', async () => {
    const user = userEvent.setup()
    const { calls } = mockApi({
      ...analysisRoutes,
      'PUT /api/jobs/:id': ({ body, params }) =>
        jsonResponse({ ...stored, id: params.id, ...JSON.parse(body as string) }),
    })
    const router = renderApp('/jobs/job000000001/edit')

    expect(await screen.findByLabelText('Job description')).toHaveValue(longText)
    const title = screen.getByLabelText('Job title')
    await user.clear(title)
    await user.type(title, 'Platform Engineer')
    await user.click(screen.getByRole('button', { name: 'Save job' }))

    expect(await screen.findByText(/percent match/)).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/jobs/job000000001')
    const put = calls.find((call) => call.method === 'PUT')
    expect(put?.path).toBe('/api/jobs/job000000001')
    expect(JSON.parse(put?.body as string).title).toBe('Platform Engineer')
  })

  it('goes back to the analysis when cancelled without changes', async () => {
    const user = userEvent.setup()
    mockApi(analysisRoutes)
    const router = renderApp('/jobs/job000000001/edit')

    await user.click(await screen.findByRole('button', { name: 'Cancel' }))

    expect(router.state.location.pathname).toBe('/jobs/job000000001')
  })

  it('explains when the job cannot be loaded, and offers a way back', async () => {
    const user = userEvent.setup()
    mockApi({ 'GET /api/jobs/:id': () => jsonResponse({ detail: 'Job not found.' }, 404) })
    const router = renderApp('/jobs/gone/edit')

    expect(await screen.findByText('Job not found.')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Back to jobs' }))
    expect(router.state.location.pathname).toBe('/jobs')
  })
})