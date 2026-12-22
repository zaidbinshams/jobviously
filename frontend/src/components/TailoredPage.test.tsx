import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Job, TailoredResume, Tailoring, TailoringSummary } from '../api/types.ts'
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
  overview: 'Put the API work first.',
  experience: [
    {
      id: 'ex000001',
      heading: 'Software Engineer, Analytical Engines Ltd',
      meta: 'May 2024 – Jul 2024 · Remote',
      moved_from: null,
      bullets: [
        { id: 'bu000001', text: 'Built the first compiler.', original: 'Built the first compiler.', changed: false, reason: '' },
        {
          id: 'bu000002',
          text: 'Built a compiler with FastAPI tooling.',
          original: 'Built a compiler.',
          changed: true,
          reason: 'Puts the API tooling first.',
        },
      ],
    },
  ],
  additional_experience: [
    {
      id: 'ad000001',
      heading: 'Content Writer, Daily Blog',
      meta: 'Sep 2022 – Present',
      moved_from: 'experience',
      bullets: [],
    },
  ],
  leadership: [],
  projects: [
    { id: 'pr000001', heading: 'Difference Engine', meta: 'Python, FastAPI', moved_from: null, bullets: [] },
  ],
  skill_groups: [{ category: 'Languages', skills: ['Python', 'TypeScript'] }],
  job_skills: ['Kubernetes'],
  achievements: ['Won the national maths prize.'],
  certifications: [],
  dropped: [
    { section: 'Skills', label: 'Java (Languages)' },
    { section: 'Projects', label: 'Chess Bot' },
  ],
  rejected: [],
  warnings: [],
}

const saved: Tailoring = { id: 't0000000001', job_id: job.id, created_at: '2026-12-22T10:00:00Z', resume }

let clicked: { href: string; download: string }[] = []

beforeEach(() => {
  clicked = []
  // jsdom cannot make object URLs or follow download links, so stand in for both.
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

function pdf(pages: number, filename = 'Jane Doe resume.pdf', extra: Record<string, string> = {}) {
  return () =>
    new Response('%PDF-1.5', {
      headers: {
        'Content-Type': 'application/pdf',
        'X-Page-Count': String(pages),
        'Content-Disposition': `attachment; filename="${filename}"`,
        ...extra,
      },
    })
}

function open(overrides: NonNullable<Parameters<typeof mockApi>[0]> = {}) {
  return mockApi({
    'GET /api/jobs/:id': () => jsonResponse(job),
    'GET /api/jobs/:id/tailoring': () => jsonResponse(saved),
    ...overrides,
  })
}

const none = () => jsonResponse({ detail: 'This job has no tailored resume yet.' }, 404)

describe('Tailored resume page', () => {
  it('shows the saved result as plain text, section by section', async () => {
    open()
    renderApp('/jobs/job000000001/tailored')

    expect(await screen.findByRole('heading', { name: 'Resume for Backend Engineer' })).toBeInTheDocument()
    expect(screen.getByText(/Put the API work first\./)).toBeInTheDocument()
    expect(screen.getByText(/not part of the resume/)).toBeInTheDocument()
    const experience = screen.getByRole('region', { name: 'Experience' })
    expect(within(experience).getByText('Software Engineer, Analytical Engines Ltd')).toBeInTheDocument()
    expect(within(experience).getByText('May 2024 – Jul 2024 · Remote')).toBeInTheDocument()
    expect(within(experience).getByText('Built the first compiler.')).toBeInTheDocument()
    expect(within(screen.getByRole('region', { name: 'Projects' })).getByText('Difference Engine')).toBeInTheDocument()
    expect(within(screen.getByRole('region', { name: 'Achievements' })).getByText('Won the national maths prize.')).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Certifications' })).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Leadership' })).not.toBeInTheDocument()
  })

  it('shows what was reworded, why, and what the profile says', async () => {
    open()
    renderApp('/jobs/job000000001/tailored')

    const reworded = (await screen.findByText(/Puts the API tooling first\./)).closest('li')!
    expect(reworded).toHaveTextContent('Built a compiler [added: with FastAPI tooling].')
    expect(screen.getByText('Your profile says: Built a compiler.')).toBeInTheDocument()
    // An unchanged bullet shows no "reworded" note.
    expect(screen.getAllByText(/Reworded\./)).toHaveLength(1)
  })

  describe('what changed', () => {
    it('marks the words the AI added in a reworded bullet, and leaves unchanged bullets alone', async () => {
      open()
      renderApp('/jobs/job000000001/tailored')

      const added = (await screen.findByText(/with FastAPI tooling/)).closest('ins')!
      expect(added).toHaveClass('diff-added')
      expect(added).toHaveTextContent('[added: with FastAPI tooling]')
      expect(document.querySelectorAll('ins, del')).toHaveLength(1)
      expect(screen.getByText('Built the first compiler.').closest('li')).toHaveAttribute('data-changed', 'false')
    })

    it('marks the words the AI took out', async () => {
      const changed = structuredClone(resume)
      changed.experience[0].bullets[1] = { ...changed.experience[0].bullets[1], text: 'Built a tool.', original: 'Built a compiler.' }
      open({ 'GET /api/jobs/:id/tailoring': () => jsonResponse({ ...saved, resume: changed }) })
      renderApp('/jobs/job000000001/tailored')

      const removed = (await screen.findByText(/compiler/, { selector: 'del' }))
      expect(removed).toHaveClass('diff-removed')
      expect(removed).toHaveTextContent('[removed: compiler]')
      expect(document.querySelector('ins')).toHaveTextContent('[added: tool]')
    })

    it('can be switched off, which shows the plain new wording', async () => {
      open()
      renderApp('/jobs/job000000001/tailored')

      const box = await screen.findByRole('checkbox', { name: 'Highlight changes' })
      expect(box).toBeChecked()
      await userEvent.click(box)

      expect(document.querySelectorAll('ins, del')).toHaveLength(0)
      expect(screen.getByText('Built a compiler with FastAPI tooling.')).toBeInTheDocument()
      // The original and the reason stay either way.
      expect(screen.getByText('Your profile says: Built a compiler.')).toBeInTheDocument()
      expect(screen.getByText(/Puts the API tooling first\./)).toBeInTheDocument()
    })

    it('offers no highlight switch when nothing was reworded', async () => {
      const plain = structuredClone(resume)
      plain.experience[0].bullets = [plain.experience[0].bullets[0]]
      open({ 'GET /api/jobs/:id/tailoring': () => jsonResponse({ ...saved, resume: plain }) })
      renderApp('/jobs/job000000001/tailored')

      await screen.findByText(/No bullet was reworded/)
      expect(screen.queryByRole('checkbox', { name: 'Highlight changes' })).not.toBeInTheDocument()
    })

    it('says in one sentence what differs from the profile', async () => {
      open()
      renderApp('/jobs/job000000001/tailored')

      expect(await screen.findByText('Compared with your profile: 1 bullet reworded, 2 items left out.')).toBeInTheDocument()
    })

    it('says where the order differs from the profile', async () => {
      const reordered = structuredClone(resume)
      reordered.projects[0].reordered = true
      reordered.experience[0].bullets[0].reordered = true
      reordered.experience[0].bullets[1].reordered = true
      open({ 'GET /api/jobs/:id/tailoring': () => jsonResponse({ ...saved, resume: reordered }) })
      renderApp('/jobs/job000000001/tailored')

      const projects = await screen.findByRole('region', { name: 'Projects' })
      expect(within(projects).getByText('Placed in a different order than in your profile')).toBeInTheDocument()
      const experience = screen.getByRole('region', { name: 'Experience' })
      expect(within(experience).getByText('The bullets are in a different order than in your profile')).toBeInTheDocument()
      expect(
        screen.getByText(/1 role or project in a different order/),
      ).toBeInTheDocument()
    })

    it('says nothing about order for a result saved before order was tracked', async () => {
      open()
      renderApp('/jobs/job000000001/tailored')

      await screen.findByText(/Compared with your profile/)
      expect(screen.queryByText(/different order/)).not.toBeInTheDocument()
    })
  })

  it('counts the reworded bullets and says what was checked and what was not', async () => {
    open()
    renderApp('/jobs/job000000001/tailored')

    expect(await screen.findByText(/1 bullet was reworded by AI/)).toBeInTheDocument()
    expect(screen.getByText(/adds no new number, name or skill/)).toBeInTheDocument()
    expect(screen.getByText(/cannot judge meaning/)).toBeInTheDocument()
  })

  it('shows a refused rewording with the original that was kept and why it was refused', async () => {
    const refused = {
      ...saved,
      resume: {
        ...resume,
        rejected: [
          {
            entry: 'Software Engineer, Analytical Engines Ltd',
            original: 'Built the first compiler.',
            proposed: 'Built the first compiler used by 40 teams on AWS.',
            problems: ['adds “40” (a number the original does not have)', 'names “AWS”, which the original and its role or project do not mention'],
          },
        ],
      },
    }
    open({ 'GET /api/jobs/:id/tailoring': () => jsonResponse(refused) })
    renderApp('/jobs/job000000001/tailored')

    const section = await screen.findByRole('region', { name: 'Rejected rewordings' })
    expect(within(section).getByText('Kept: Built the first compiler.')).toBeInTheDocument()
    expect(within(section).getByText('The AI proposed: Built the first compiler used by 40 teams on AWS.')).toBeInTheDocument()
    expect(within(section).getByText(/It adds “40”/)).toBeInTheDocument()
    expect(within(section).getByText(/It names “AWS”/)).toBeInTheDocument()
  })

  it('shows no refused-rewordings section when nothing was refused', async () => {
    open()
    renderApp('/jobs/job000000001/tailored')

    await screen.findByRole('region', { name: 'Experience' })
    expect(screen.queryByRole('region', { name: 'Rejected rewordings' })).not.toBeInTheDocument()
  })

  it('says so when nothing was reworded', async () => {
    const plain = { ...saved, resume: { ...resume, experience: [{ ...resume.experience[0], bullets: [resume.experience[0].bullets[0]] }] } }
    open({ 'GET /api/jobs/:id/tailoring': () => jsonResponse(plain) })
    renderApp('/jobs/job000000001/tailored')

    expect(await screen.findByText(/No bullet was reworded/)).toBeInTheDocument()
  })

  it('shows a role that moved to Additional experience, and the skills added for this job only', async () => {
    open()
    renderApp('/jobs/job000000001/tailored')

    const additional = await screen.findByRole('region', { name: 'Additional experience' })
    expect(within(additional).getByText('Content Writer, Daily Blog')).toBeInTheDocument()
    expect(within(additional).getByText('Moved down to Additional experience')).toBeInTheDocument()
    const skills = screen.getByRole('region', { name: 'Skills' })
    expect(within(skills).getByText('Python, TypeScript')).toBeInTheDocument()
    expect(within(skills).getByText('Added for this job only')).toBeInTheDocument()
    expect(within(skills).getByText('Kubernetes')).toBeInTheDocument()
  })

  it('lists what was left out, and says it is still in the profile', async () => {
    open()
    renderApp('/jobs/job000000001/tailored')

    const left = await screen.findByRole('region', { name: 'Left out' })
    expect(within(left).getByText('Chess Bot')).toBeInTheDocument()
    expect(within(left).getByText('Java (Languages)')).toBeInTheDocument()
    expect(within(left).getByText(/Nothing was deleted/)).toBeInTheDocument()
  })

  it('shows what the AI named that could not be used', async () => {
    const warned = { ...saved, resume: { ...resume, warnings: ['Gemini named a role “ghost” that is not in your profile. It was skipped.'] } }
    open({ 'GET /api/jobs/:id/tailoring': () => jsonResponse(warned) })
    renderApp('/jobs/job000000001/tailored')

    expect(await screen.findByText(/named a role “ghost”/)).toBeInTheDocument()
  })

  it('offers to tailor when there is no result yet, and shows it when it arrives', async () => {
    const { calls } = open({
      'GET /api/jobs/:id/tailoring': none,
      'POST /api/jobs/:id/tailor': () => jsonResponse(saved, 201),
    })
    renderApp('/jobs/job000000001/tailored')

    await userEvent.click(await screen.findByRole('button', { name: 'Tailor my resume' }))

    expect(await screen.findByRole('region', { name: 'Experience' })).toBeInTheDocument()
    expect(calls.some((call) => call.method === 'POST' && call.path === '/api/jobs/job000000001/tailor')).toBe(true)
    expect(screen.getByRole('button', { name: 'Tailor again' })).toBeInTheDocument()
    expect(screen.getByText('Tailoring again saves a new version. Your earlier versions are kept.')).toBeInTheDocument()
  })

  it('shows progress while the AI works', async () => {
    let finish: (response: Response) => void = () => {}
    const pending = new Promise<Response>((resolve) => {
      finish = resolve
    })
    open({ 'GET /api/jobs/:id/tailoring': none, 'POST /api/jobs/:id/tailor': () => pending as never })
    renderApp('/jobs/job000000001/tailored')

    await userEvent.click(await screen.findByRole('button', { name: 'Tailor my resume' }))

    expect(await screen.findByText('Tailoring your resume…')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Tailor my resume' })).not.toBeInTheDocument()
    finish(jsonResponse(saved, 201))
    expect(await screen.findByRole('region', { name: 'Experience' })).toBeInTheDocument()
  })

  it('keeps the earlier result and shows the reason when tailoring fails', async () => {
    open({ 'POST /api/jobs/:id/tailor': () => jsonResponse({ detail: 'Gemini is temporarily unavailable (HTTP 503). Please try again in a minute.' }, 503) })
    renderApp('/jobs/job000000001/tailored')

    await userEvent.click(await screen.findByRole('button', { name: 'Tailor again' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('temporarily unavailable')
    expect(screen.getByRole('region', { name: 'Experience' })).toBeInTheDocument()
  })

  it('sends someone with no saved profile to the Profile screen', async () => {
    open({
      'GET /api/jobs/:id/tailoring': none,
      'POST /api/jobs/:id/tailor': () => jsonResponse({ detail: 'Import and save your profile first, then analyze a job.' }, 409),
    })
    renderApp('/jobs/job000000001/tailored')

    await userEvent.click(await screen.findByRole('button', { name: 'Tailor my resume' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('save your profile first')
    expect(screen.getByRole('link', { name: 'Go to your profile' })).toHaveAttribute('href', '/profile')
  })

  it('offers a way back when the job cannot be opened', async () => {
    open({ 'GET /api/jobs/:id': () => jsonResponse({ detail: 'Job not found.' }, 404) })
    renderApp('/jobs/job000000001/tailored')

    expect(await screen.findByText('Job not found.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to jobs' })).toHaveAttribute('href', '/jobs')
  })

  it('links back to the job', async () => {
    open()
    renderApp('/jobs/job000000001/tailored')

    expect(await screen.findByRole('link', { name: 'Back to Backend Engineer' })).toHaveAttribute('href', '/jobs/job000000001')
  })

  describe('saved versions', () => {
    const older: Tailoring = {
      ...saved,
      id: 't0000000000',
      created_at: '2026-12-21T10:00:00Z',
      resume: { ...resume, overview: 'Older note.', achievements: ['Older award.'] },
    }
    const summaries: TailoringSummary[] = [
      { id: saved.id, job_id: job.id, created_at: saved.created_at, bullets_reworded: 1, overview: resume.overview },
      { id: older.id, job_id: job.id, created_at: older.created_at, bullets_reworded: 0, overview: 'Older note.' },
    ]
    const withVersions = (overrides: NonNullable<Parameters<typeof mockApi>[0]> = {}) =>
      open({
        'GET /api/jobs/:id/tailorings': () => jsonResponse(summaries),
        'GET /api/jobs/:id/tailorings/:tid': ({ params }) => jsonResponse(params.tid === older.id ? older : saved),
        'DELETE /api/jobs/:id/tailorings/:tid': () => new Response(null, { status: 204 }),
        ...overrides,
      })

    it('lists the versions newest first, marks the latest and the one on screen, and says how many bullets were reworded', async () => {
      withVersions()
      renderApp('/jobs/job000000001/tailored')

      const list = await screen.findByRole('region', { name: 'Versions' })
      const buttons = within(list).getAllByRole('button', { pressed: undefined }).filter((b) => b.classList.contains('version-button'))
      expect(buttons).toHaveLength(2)
      expect(buttons[0]).toHaveTextContent(/\(latest\)/)
      expect(buttons[0]).toHaveTextContent('1 bullet reworded')
      expect(buttons[1]).toHaveTextContent('No bullets reworded')
      expect(buttons[0]).toHaveAttribute('aria-pressed', 'true')
      expect(buttons[1]).toHaveAttribute('aria-pressed', 'false')
      expect(within(list).getByText(/keeps the latest 10/)).toBeInTheDocument()
    })

    it('shows no list while there is only one version', async () => {
      open({ 'GET /api/jobs/:id/tailorings': () => jsonResponse([summaries[0]]) })
      renderApp('/jobs/job000000001/tailored')

      await screen.findByRole('region', { name: 'Experience' })
      expect(screen.queryByRole('region', { name: 'Versions' })).not.toBeInTheDocument()
    })

    it('still shows the latest result when the list of versions cannot be read', async () => {
      open({ 'GET /api/jobs/:id/tailorings': () => jsonResponse({ detail: 'Something went wrong.' }, 500) })
      renderApp('/jobs/job000000001/tailored')

      expect(await screen.findByRole('region', { name: 'Experience' })).toBeInTheDocument()
      expect(screen.queryByRole('region', { name: 'Versions' })).not.toBeInTheDocument()
    })

    it('opens an earlier version, and says it is not the latest', async () => {
      withVersions()
      renderApp('/jobs/job000000001/tailored')

      const list = await screen.findByRole('region', { name: 'Versions' })
      expect(screen.queryByText(/This is an older version/)).not.toBeInTheDocument()
      await userEvent.click(within(list).getByRole('button', { name: /No bullets reworded/ }))

      expect(await screen.findByText('Older award.')).toBeInTheDocument()
      expect(screen.getByText(/This is an older version, made on/)).toBeInTheDocument()
      expect(within(list).getByRole('button', { name: /No bullets reworded/ })).toHaveAttribute('aria-pressed', 'true')
      // Back to the latest: the warning goes.
      await userEvent.click(within(list).getByRole('button', { name: /\(latest\)/ }))
      expect(await screen.findByText('Won the national maths prize.')).toBeInTheDocument()
      expect(screen.queryByText(/This is an older version/)).not.toBeInTheDocument()
    })

    it('downloads the version on screen: an older one is named, the latest is not', async () => {
      const { calls } = withVersions({ 'GET /api/jobs/:id/tailoring/pdf': pdf(1) })
      renderApp('/jobs/job000000001/tailored')

      await userEvent.click(await screen.findByRole('button', { name: 'Download PDF' }))
      await screen.findByText('The PDF fits on one page.')
      await userEvent.click(within(screen.getByRole('region', { name: 'Versions' })).getByRole('button', { name: /No bullets reworded/ }))
      await screen.findByText(/This is an older version/)
      await userEvent.click(screen.getByRole('button', { name: 'Download PDF' }))
      await screen.findByText('The PDF fits on one page.')

      const pdfCalls = calls.filter((call) => call.path.includes('/tailoring/pdf')).map((call) => call.path)
      expect(pdfCalls).toEqual([
        '/api/jobs/job000000001/tailoring/pdf',
        '/api/jobs/job000000001/tailoring/pdf?version=t0000000000',
      ])
    })

    it('asks before deleting, and keeps the version when the answer is no', async () => {
      const { calls } = withVersions()
      renderApp('/jobs/job000000001/tailored')

      await userEvent.click(await screen.findByRole('button', { name: 'Delete this version' }))
      expect(screen.getByText(/Delete the version from .*\? This cannot be undone\./)).toBeInTheDocument()
      await userEvent.click(screen.getByRole('button', { name: 'Keep it' }))

      expect(screen.getByRole('button', { name: 'Delete this version' })).toBeInTheDocument()
      expect(calls.some((call) => call.method === 'DELETE')).toBe(false)
    })

    it('deletes the version on screen and shows the next one', async () => {
      const { calls } = withVersions()
      renderApp('/jobs/job000000001/tailored')

      await userEvent.click(await screen.findByRole('button', { name: 'Delete this version' }))
      await userEvent.click(screen.getByRole('button', { name: 'Yes, delete it' }))

      expect(await screen.findByText('Older award.')).toBeInTheDocument()
      expect(calls.some((call) => call.method === 'DELETE' && call.path === '/api/jobs/job000000001/tailorings/t0000000001')).toBe(true)
      // One version is left, so there is no list to choose from.
      expect(screen.queryByRole('region', { name: 'Versions' })).not.toBeInTheDocument()
    })

    it('shows why a version could not be opened, and keeps what was on screen', async () => {
      withVersions({ 'GET /api/jobs/:id/tailorings/:tid': () => jsonResponse({ detail: 'This job has no saved version with that id.' }, 404) })
      renderApp('/jobs/job000000001/tailored')

      const list = await screen.findByRole('region', { name: 'Versions' })
      await userEvent.click(within(list).getByRole('button', { name: /No bullets reworded/ }))

      expect(await screen.findByText('This job has no saved version with that id.')).toBeInTheDocument()
      expect(screen.getByText('Won the national maths prize.')).toBeInTheDocument()
    })

    it('adds the new version to the list when the job is tailored again', async () => {
      const fresh: Tailoring = { ...saved, id: 't0000000002', created_at: '2026-12-23T09:00:00Z' }
      const grown: TailoringSummary[] = [
        { ...summaries[0], id: fresh.id, created_at: fresh.created_at },
        ...summaries,
      ]
      let tailored = false
      withVersions({
        'POST /api/jobs/:id/tailor': () => {
          tailored = true
          return jsonResponse(fresh, 201)
        },
        'GET /api/jobs/:id/tailorings': () => jsonResponse(tailored ? grown : summaries),
      })
      renderApp('/jobs/job000000001/tailored')

      await userEvent.click(await screen.findByRole('button', { name: 'Tailor again' }))

      await waitFor(() => {
        const list = screen.getByRole('region', { name: 'Versions' })
        expect(within(list).getAllByRole('button').filter((b) => b.classList.contains('version-button'))).toHaveLength(3)
      })
    })
  })

  describe('downloads', () => {
    it('downloads the PDF under the name the server suggests, and says it fits on one page', async () => {
      const { calls } = open({ 'GET /api/jobs/:id/tailoring/pdf': pdf(1) })
      renderApp('/jobs/job000000001/tailored')

      await userEvent.click(await screen.findByRole('button', { name: 'Download PDF' }))

      expect(await screen.findByText('The PDF fits on one page.')).toBeInTheDocument()
      expect(calls.some((call) => call.path === '/api/jobs/job000000001/tailoring/pdf')).toBe(true)
      expect(clicked).toEqual([{ href: 'blob:resume', download: 'Jane Doe resume.pdf' }])
      expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:resume')
    })

    it('warns when the PDF is longer than one page', async () => {
      open({ 'GET /api/jobs/:id/tailoring/pdf': pdf(2) })
      renderApp('/jobs/job000000001/tailored')

      await userEvent.click(await screen.findByRole('button', { name: 'Download PDF' }))

      expect(await screen.findByText(/The PDF is 2 pages long/)).toBeInTheDocument()
    })

    describe('fitting on one page', () => {
      const download = async () => userEvent.click(await screen.findByRole('button', { name: 'Download PDF' }))

      it('is on by default, and says it never changes the words', async () => {
        open()
        renderApp('/jobs/job000000001/tailored')

        expect(await screen.findByRole('checkbox', { name: 'Fit to one page' })).toBeChecked()
        expect(screen.getByText(/It never changes your words/)).toBeInTheDocument()
      })

      it('asks for no extra option while it is on, and says nothing about tightening when nothing was tightened', async () => {
        const { calls } = open({ 'GET /api/jobs/:id/tailoring/pdf': pdf(1) })
        renderApp('/jobs/job000000001/tailored')

        await download()

        expect(await screen.findByText('The PDF fits on one page.')).toBeInTheDocument()
        expect(screen.queryByText(/tightened/)).not.toBeInTheDocument()
        expect(calls.some((call) => call.path === '/api/jobs/job000000001/tailoring/pdf')).toBe(true)
      })

      it('says what was tightened to make the PDF fit', async () => {
        open({ 'GET /api/jobs/:id/tailoring/pdf': pdf(1, 'Jane Doe resume.pdf', { 'X-Fit-Changes': 'lists,lines,margins' }) })
        renderApp('/jobs/job000000001/tailored')

        await download()

        expect(await screen.findByText('The PDF fits on one page.')).toBeInTheDocument()
        expect(
          screen.getByText('To fit it, Jobviously tightened list spacing, line spacing and margins (never below 0.4 in). Your words were not changed.'),
        ).toBeInTheDocument()
      })

      it('says how many lines are over when tightening was not enough', async () => {
        open({ 'GET /api/jobs/:id/tailoring/pdf': pdf(2, 'Jane Doe resume.pdf', { 'X-Fit-Changes': 'lists,lines,margins', 'X-Overflow-Lines': '3' }) })
        renderApp('/jobs/job000000001/tailored')

        await download()

        expect(await screen.findByText('The PDF is 2 pages long.')).toBeInTheDocument()
        expect(screen.getByText(/it does not fit\. About 3 lines are over\. Shorten something/)).toBeInTheDocument()
      })

      it('can be switched off, and then offers to turn it on when the PDF is too long', async () => {
        const { calls } = open({ 'GET /api/jobs/:id/tailoring/pdf': pdf(2) })
        renderApp('/jobs/job000000001/tailored')

        await userEvent.click(await screen.findByRole('checkbox', { name: 'Fit to one page' }))
        await download()

        expect(await screen.findByText('Tick “Fit to one page” to tighten the spacing automatically.')).toBeInTheDocument()
        expect(calls.some((call) => call.path === '/api/jobs/job000000001/tailoring/pdf?fit=false')).toBe(true)
      })

      it('sends the choice with the LaTeX download too', async () => {
        const { calls } = open({
          'GET /api/jobs/:id/tailoring/latex': () => new Response('\\documentclass{article}', { headers: { 'Content-Disposition': 'attachment; filename="Jane Doe resume.tex"' } }),
        })
        renderApp('/jobs/job000000001/tailored')

        await userEvent.click(await screen.findByRole('checkbox', { name: 'Fit to one page' }))
        await userEvent.click(screen.getByRole('button', { name: 'Download LaTeX' }))

        await vi.waitFor(() => expect(calls.some((call) => call.path === '/api/jobs/job000000001/tailoring/latex?fit=false')).toBe(true))
      })

      it('forgets what it said about the last PDF when the choice changes', async () => {
        open({ 'GET /api/jobs/:id/tailoring/pdf': pdf(2) })
        renderApp('/jobs/job000000001/tailored')

        await download()
        expect(await screen.findByText('The PDF is 2 pages long.')).toBeInTheDocument()
        await userEvent.click(screen.getByRole('checkbox', { name: 'Fit to one page' }))

        expect(screen.queryByText('The PDF is 2 pages long.')).not.toBeInTheDocument()
      })
    })

    it('downloads the LaTeX source', async () => {
      open({
        'GET /api/jobs/:id/tailoring/latex': () =>
          new Response('\\documentclass{article}', {
            headers: { 'Content-Type': 'application/x-tex', 'Content-Disposition': 'attachment; filename="Jane Doe resume.tex"' },
          }),
      })
      renderApp('/jobs/job000000001/tailored')

      await userEvent.click(await screen.findByRole('button', { name: 'Download LaTeX' }))

      await vi.waitFor(() => expect(clicked).toEqual([{ href: 'blob:resume', download: 'Jane Doe resume.tex' }]))
    })

    it('shows why the PDF could not be built, and leaves the buttons usable', async () => {
      open({
        'GET /api/jobs/:id/tailoring/pdf': () =>
          jsonResponse({ detail: 'PDF export needs Tectonic (or TeX Live) installed on the server. See the README for how to install it.' }, 503),
      })
      renderApp('/jobs/job000000001/tailored')

      await userEvent.click(await screen.findByRole('button', { name: 'Download PDF' }))

      expect(await screen.findByRole('alert')).toHaveTextContent('needs Tectonic')
      expect(screen.getByRole('button', { name: 'Download PDF' })).toBeEnabled()
      expect(clicked).toEqual([])
    })

    it('shows progress while the PDF is built', async () => {
      let finish: (response: Response) => void = () => {}
      const pending = new Promise<Response>((resolve) => {
        finish = resolve
      })
      open({ 'GET /api/jobs/:id/tailoring/pdf': () => pending as never })
      renderApp('/jobs/job000000001/tailored')

      await userEvent.click(await screen.findByRole('button', { name: 'Download PDF' }))

      expect(await screen.findByRole('button', { name: 'Building the PDF…' })).toBeDisabled()
      expect(screen.getByRole('button', { name: 'Download LaTeX' })).toBeDisabled()
      finish(pdf(1)())
      expect(await screen.findByText('The PDF fits on one page.')).toBeInTheDocument()
    })

    it('offers no download until a resume has been tailored', async () => {
      open({ 'GET /api/jobs/:id/tailoring': none })
      renderApp('/jobs/job000000001/tailored')

      await screen.findByRole('button', { name: 'Tailor my resume' })
      expect(screen.queryByRole('button', { name: 'Download PDF' })).not.toBeInTheDocument()
    })
  })
})