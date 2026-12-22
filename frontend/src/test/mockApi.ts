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

type Handler = (request: { body: unknown; params: Record<string, string> }) => Response | Promise<Response>

/** Keys look like "GET /api/profile" or "PUT /api/jobs/:id" (":id" matches one path segment). */
type Routes = Record<string, Handler>

const defaultRoutes: Routes = {
  'GET /api/health': () => jsonResponse({ status: 'ok', app: 'Jobviously' }),
  'GET /api/profile': () => jsonResponse({ detail: 'No profile saved yet.' }, 404),
  'GET /api/jobs': () => jsonResponse([]),
  'GET /api/layout': () => jsonResponse({ custom: null }),
}

function compile(key: string) {
  const [method, path] = key.split(' ')
  const names: string[] = []
  const pattern = path.replace(/:[A-Za-z]+/g, (match) => {
    names.push(match.slice(1))
    return '([^/]+)'
  })
  return { method, regex: new RegExp(`^${pattern}$`), names, handlerKey: key }
}

/**
 * Replace fetch with a fake backend. Pass a handler for each route a test cares about;
 * health defaults to "up", the profile to "nothing saved yet", the job list to empty and the uploaded layout to "none".
 * `calls` records every request, so tests can check what the page sent.
 */
export function mockApi(routes: Routes = {}) {
  const handlers = { ...defaultRoutes, ...routes }
  const compiled = Object.keys(handlers).map(compile)
  const calls: { method: string; path: string; body: unknown }[] = []

  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: string, init?: RequestInit) => {
      const method = init?.method ?? 'GET'
      const path = String(input)
      const body = init?.body
      calls.push({ method, path, body })

      // Routes match on the path alone; `calls` keeps the whole address, query included.
      const pathOnly = path.split('?')[0]
      for (const route of compiled) {
        if (route.method !== method) continue
        const match = route.regex.exec(pathOnly)
        if (!match) continue
        const params = Object.fromEntries(route.names.map((name, i) => [name, decodeURIComponent(match[i + 1])]))
        return handlers[route.handlerKey]({ body, params })
      }
      throw new Error(`Unexpected request: ${method} ${path}`)
    }),
  )

  return { calls }
}