import { act, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Job, JobAnalysis } from '../api/types.ts'
import { jsonResponse, mockApi, sampleProfile } from '../test/mockApi.ts'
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
    { name: 'Python', importance: 'required', mentions: 2, in_profile: true, evidence: ['Skills: Languages', 'Project: Jobviously'], choice: null },
    { name: 'Kubernetes', importance: 'required', mentions: 1, in_profile: false, evidence: [], choice: null },
    { name: 'Docker', importance: 'preferred', mentions: 1, in_profile: true, evidence: ['Project: Jobviously'], choice: null },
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

  it('links to the tailored resume of the job', async () => {
    open()
    renderApp('/jobs/job000000001')

    expect(await screen.findByRole('link', { name: 'Tailor my resume' })).toHaveAttribute('href', '/jobs/job000000001/tailored')
  })
  
  it('offers three choices for each missing skill, and none for a skill the profile shows', async () => {
    open()
    renderApp('/jobs/job000000001')

    expect(await screen.findByRole('button', { name: 'Add Kubernetes to your profile' })).toBeEnabled()
    expect(screen.getByRole('button', { name: 'Use Kubernetes for this job only' })).toBeEnabled()
    expect(screen.getByRole('button', { name: 'Ignore Kubernetes' })).toBeEnabled()
    expect(screen.queryByRole('button', { name: /Python/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Docker/ })).not.toBeInTheDocument()
  })

  it('adds a skill for this job only, and shows the new score', async () => {
    const user = userEvent.setup()
    const { calls } = open({
      'PUT /api/jobs/:id/skill-choice': () =>
        jsonResponse({
          ...analysis,
          score: 100,
          matched_count: 3,
          keywords: analysis.keywords.map((k) => (k.name === 'Kubernetes' ? { ...k, choice: 'this_job' } : k)),
        }),
    })
    renderApp('/jobs/job000000001')

    await user.click(await screen.findByRole('button', { name: 'Use Kubernetes for this job only' }))

    const row = (await screen.findByText('Added for this job')).closest('li')!
    expect(row).toHaveTextContent('Kubernetes')
    expect(row).toHaveTextContent('Your profile is unchanged')
    expect(within(screen.getByRole('region', { name: 'Match score' })).getByText(/100/)).toBeInTheDocument()
    expect(screen.getByText(/the skills you added for this job cover 3 of the 3/)).toBeInTheDocument()
    const sent = calls.find((call) => call.path === '/api/jobs/job000000001/skill-choice')
    expect(sent?.method).toBe('PUT')
    expect(JSON.parse(sent?.body as string)).toEqual({ skill: 'Kubernetes', choice: 'this_job' })
    // The profile itself was not touched.
    expect(calls.some((call) => call.path.includes('add-skill-to-profile'))).toBe(false)
  })

  it('ignores a skill, and can undo that', async () => {
    const user = userEvent.setup()
    const replies = [
      { ...analysis, keywords: analysis.keywords.map((k) => (k.name === 'Kubernetes' ? { ...k, choice: 'ignored' } : k)) },
      analysis,
    ]
    const { calls } = open({ 'PUT /api/jobs/:id/skill-choice': () => jsonResponse(replies.shift()) })
    renderApp('/jobs/job000000001')

    await user.click(await screen.findByRole('button', { name: 'Ignore Kubernetes' }))
    const row = (await screen.findByText('Ignored')).closest('li')!
    expect(row).toHaveTextContent('Left out of this job’s resume')
    expect(screen.queryByRole('button', { name: 'Add Kubernetes to your profile' })).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Undo the choice for Kubernetes' }))

    expect(await screen.findByRole('button', { name: 'Ignore Kubernetes' })).toBeInTheDocument()
    const bodies = calls.filter((call) => call.path.endsWith('/skill-choice')).map((call) => JSON.parse(call.body as string))
    expect(bodies).toEqual([
      { skill: 'Kubernetes', choice: 'ignored' },
      { skill: 'Kubernetes', choice: null },
    ])
  })

  it('asks before adding a skill to the profile, and adds nothing if the user cancels', async () => {
    const user = userEvent.setup()
    const { calls } = open()
    renderApp('/jobs/job000000001')

    await user.click(await screen.findByRole('button', { name: 'Add Kubernetes to your profile' }))
    const dialog = await screen.findByRole('dialog', { name: 'Add Kubernetes to your profile?' })
    expect(dialog).toHaveTextContent('Only add skills you really have')
    await user.click(within(dialog).getByRole('button', { name: 'Cancel' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(calls.some((call) => call.path.includes('add-skill-to-profile'))).toBe(false)
  })

  it('adds the skill to the profile for good once confirmed, and the Profile screen shows it', async () => {
    const user = userEvent.setup()
    let added = false
    const profileWithSkill = {
      ...sampleProfile,
      skill_groups: [
        ...sampleProfile.skill_groups,
        {
          id: 'sg000002',
          source: 'user_added' as const,
          category: 'Other skills',
          skills: [{ id: 'sk000009', source: 'user_added' as const, name: 'Kubernetes' }],
        },
      ],
    }
    const { calls } = open({
      'GET /api/profile': () => jsonResponse(added ? profileWithSkill : sampleProfile),
      'POST /api/jobs/:id/add-skill-to-profile': () => {
        added = true
        return jsonResponse({
          ...analysis,
          score: 100,
          matched_count: 3,
          keywords: analysis.keywords.map((k) =>
            k.name === 'Kubernetes' ? { ...k, in_profile: true, evidence: ['Skills: Other skills'] } : k,
          ),
        })
      },
    })
    renderApp('/jobs/job000000001')

    await user.click(await screen.findByRole('button', { name: 'Add Kubernetes to your profile' }))
    await user.click(
      within(await screen.findByRole('dialog', { name: 'Add Kubernetes to your profile?' })).getByRole('button', {
        name: 'Add to profile',
      }),
    )

    expect(await screen.findByText(/Added Kubernetes to your profile, under “Other skills”/)).toBeInTheDocument()
    const row = screen.getByText('Kubernetes', { selector: '.skill-name' }).closest('li')!
    expect(row).toHaveTextContent('In your profile')
    expect(row).toHaveTextContent('Skills: Other skills')
    const sent = calls.find((call) => call.path.endsWith('/add-skill-to-profile'))
    expect(JSON.parse(sent?.body as string)).toEqual({ skill: 'Kubernetes' })

    // The Profile screen fetched the profile again, so it shows the new skill and will not overwrite it.
    await user.click(screen.getByRole('link', { name: 'Profile' }))
    expect(await screen.findByText('Other skills')).toBeVisible()
    expect(calls.filter((call) => call.method === 'GET' && call.path === '/api/profile').length).toBeGreaterThanOrEqual(2)
  })

  it('keeps the skill list as it was and explains when the server refuses', async () => {
    const user = userEvent.setup()
    open({ 'PUT /api/jobs/:id/skill-choice': () => jsonResponse({ detail: 'Your profile already shows that skill.' }, 422) })
    renderApp('/jobs/job000000001')

    await user.click(await screen.findByRole('button', { name: 'Ignore Kubernetes' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Your profile already shows that skill.')
    expect(screen.getByRole('button', { name: 'Ignore Kubernetes' })).toBeEnabled()
    expect(screen.queryByText('Ignored')).not.toBeInTheDocument()
  })

  it('will not add to the profile while the Profile screen has unsaved changes', async () => {
    const user = userEvent.setup()
    open({ 'GET /api/profile': () => jsonResponse(sampleProfile) })
    const router = renderApp('/profile')

    await user.click(await screen.findByRole('button', { name: 'Edit profile' }))
    await act(() => router.navigate('/jobs/job000000001'))

    expect(await screen.findByRole('button', { name: 'Add Kubernetes to your profile' })).toBeDisabled()
    expect(screen.getByText(/Save or cancel your unsaved changes/)).toBeInTheDocument()
    // The choices that do not touch the profile still work.
    expect(screen.getByRole('button', { name: 'Ignore Kubernetes' })).toBeEnabled()
  })
})