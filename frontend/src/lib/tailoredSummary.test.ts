import { describe, expect, it } from 'vitest'
import type { TailoredBullet, TailoredEntry, TailoredResume } from '../api/types.ts'
import { differences, summaryText, versionSummary } from './tailoredSummary.ts'

const bullet = (over: Partial<TailoredBullet> = {}): TailoredBullet => ({
  id: 'b',
  text: 't',
  original: 't',
  changed: false,
  reason: '',
  ...over,
})
const entry = (over: Partial<TailoredEntry> = {}): TailoredEntry => ({
  id: 'e',
  heading: 'h',
  meta: '',
  bullets: [],
  moved_from: null,
  ...over,
})
const resume = (over: Partial<TailoredResume> = {}): TailoredResume => ({
  overview: '',
  experience: [],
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
  ...over,
})

describe('differences', () => {
  it('counts across every section, and treats a missing reordered flag as false', () => {
    const found = differences(
      resume({
        experience: [entry({ reordered: true, bullets: [bullet({ changed: true }), bullet({ reordered: true })] })],
        projects: [entry({ bullets: [bullet()] })],
        dropped: [{ section: 'Skills', label: 'Java' }],
        rejected: [{ entry: 'e', original: 'a', proposed: 'b', problems: [] }],
      }),
    )
    expect(found).toEqual({ reworded: 1, bulletsReordered: 1, entriesReordered: 1, leftOut: 1, refused: 1 })
  })
})

describe('summaryText', () => {
  it('is empty when nothing differs', () => {
    expect(summaryText(differences(resume({ experience: [entry({ bullets: [bullet()] })] })))).toBe('')
  })

  it('names only what differs, with the right singular and plural', () => {
    expect(summaryText({ reworded: 1, bulletsReordered: 0, entriesReordered: 0, leftOut: 1, refused: 0 })).toBe(
      'Compared with your profile: 1 bullet reworded, 1 item left out.',
    )
    expect(summaryText({ reworded: 2, bulletsReordered: 3, entriesReordered: 2, leftOut: 4, refused: 2 })).toBe(
      'Compared with your profile: 2 bullets reworded, 3 bullets in a different order, 2 roles or projects in a different order, 4 items left out, 2 rewordings refused.',
    )
  })
})

describe('versionSummary', () => {
  it('makes the list line of a version from the version', () => {
    const made = resume({ overview: 'Put the API work first.', experience: [entry({ bullets: [bullet({ changed: true }), bullet()] })] })

    expect(versionSummary({ id: 't1', job_id: 'j1', created_at: '2026-12-22T10:00:00Z', resume: made })).toEqual({
      id: 't1',
      job_id: 'j1',
      created_at: '2026-12-22T10:00:00Z',
      bullets_reworded: 1,
      overview: 'Put the API work first.',
    })
  })
})