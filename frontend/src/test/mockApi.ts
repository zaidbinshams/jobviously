import { vi } from 'vitest'
import type { Profile } from '../api/types.ts'

export function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

export const sampleProfile: Profile = {
  contact: {
    name: 'Ada Lovelace',
    email: 'ada@example.com',
    phone: '+44 1234 567890',
    location: 'London',
    links: [{ label: 'GitHub', url: 'https://github.com/ada' }],
  },
  education: [
    {
      id: 'ed000001',
      source: 'resume',
      institution: 'University of London',
      degree: 'B.Sc. Mathematics',
      start: '2012',
      end: '2015',
      grade: '9.1 CGPA',
    },
  ],
  experience: [
    {
      id: 'ex000001',
      source: 'resume',
      company: 'Analytical Engines Ltd',
      role: 'Software Engineer',
      location: 'Remote',
      start: 'May 2024',
      end: 'Jul 2024',
      bullets: [{ id: 'bu000001', source: 'resume', text: 'Built the first compiler.' }],
    },
  ],
  additional_experience: [],
  leadership: [],
  projects: [
    {
      id: 'pr000001',
      source: 'resume',
      name: 'Difference Engine',
      tech: ['Python', 'FastAPI'],
      links: [],
      bullets: [{ id: 'bu000002', source: 'resume', text: 'Computed Bernoulli numbers.' }],
    },
  ],
  skill_groups: [
    {
      id: 'sg000001',
      source: 'resume',
      category: 'Languages',
      skills: [
        { id: 'sk000001', source: 'resume', name: 'Python' },
        { id: 'sk000002', source: 'resume', name: 'TypeScript' },
      ],
    },
  ],
  achievements: [{ id: 'ac000001', source: 'resume', text: 'Won the national maths prize.' }],
  certifications: [],
}

type Handler = (request: { body: unknown }) => Response | Promise<Response>

type Routes = Partial<
  Record<'GET /api/health' | 'GET /api/profile' | 'PUT /api/profile' | 'POST /api/profile/import', Handler>
>

const defaultRoutes: Routes = {
  'GET /api/health': () => jsonResponse({ status: 'ok', app: 'Jobviously' }),
  'GET /api/profile': () => jsonResponse({ detail: 'No profile saved yet.' }, 404),
}

/**
 * Replace fetch with a fake backend. Pass a handler for each route a test cares about;
 * health defaults to "up" and the profile defaults to "nothing saved yet".
 * `calls` records every request, so tests can check what the page sent.
 */
export function mockApi(routes: Routes = {}) {
  const handlers = { ...defaultRoutes, ...routes }
  const calls: { method: string; path: string; body: unknown }[] = []

  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: string, init?: RequestInit) => {
      const method = init?.method ?? 'GET'
      const path = String(input)
      const body = init?.body
      calls.push({ method, path, body })

      const handler = handlers[`${method} ${path}` as keyof Routes]
      if (!handler) throw new Error(`Unexpected request: ${method} ${path}`)
      return handler({ body })
    }),
  )

  return { calls }
}