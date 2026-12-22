import { describe, expect, it } from 'vitest'
import { diffWords, type DiffPart } from './wordDiff.ts'

const text = (parts: DiffPart[], ...kinds: DiffPart['kind'][]) =>
  parts
    .filter((part) => kinds.includes(part.kind))
    .map((part) => part.text)
    .join('')

describe('diffWords', () => {
  it('shows one part for identical wording', () => {
    expect(diffWords('Built a compiler.', 'Built a compiler.')).toEqual([{ kind: 'same', text: 'Built a compiler.' }])
  })

  it('marks the words that were added', () => {
    expect(diffWords('Built a compiler.', 'Built a compiler with FastAPI tooling.')).toEqual([
      { kind: 'same', text: 'Built a compiler' },
      { kind: 'added', text: ' with FastAPI tooling' },
      { kind: 'same', text: '.' },
    ])
  })

  it('marks the words that were taken out', () => {
    expect(diffWords('Built a small compiler.', 'Built a compiler.')).toEqual([
      { kind: 'same', text: 'Built a' },
      { kind: 'removed', text: ' small' },
      { kind: 'same', text: ' compiler.' },
    ])
  })

  it('shows what went out before what came in', () => {
    expect(diffWords('Wrote tests for the API', 'Wrote tests for the service')).toEqual([
      { kind: 'same', text: 'Wrote tests for the' },
      { kind: 'removed', text: ' API' },
      { kind: 'added', text: ' service' },
    ])
  })

  it('shows a changed full stop as a change', () => {
    const parts = diffWords('Led the team.', 'Led the team')
    expect(parts.some((part) => part.kind === 'removed' && part.text === '.')).toBe(true)
  })

  it('keeps words like Node.js, CI/CD and C++ in one piece', () => {
    const parts = diffWords('Used Node.js and C++ in CI/CD.', 'Used Node.js and C++ for CI/CD.')
    expect(parts.filter((part) => part.kind !== 'same').map((part) => part.text)).toEqual([' in', ' for'])
  })

  it('reads back as the old text and as the new text', () => {
    const before = 'Led a team of four to ship the dashboard, cutting load time by 30%.'
    const after = 'Led four engineers to ship the dashboard and cut load time by 30%.'
    const parts = diffWords(before, after)
    expect(text(parts, 'same', 'removed')).toBe(before)
    expect(text(parts, 'same', 'added')).toBe(after)
  })

  it('does not count spaces or line breaks as a change', () => {
    expect(diffWords('Built  a\ncompiler', 'Built a compiler')).toEqual([{ kind: 'same', text: 'Built a compiler' }])
  })

  it('handles an empty side', () => {
    expect(diffWords('', 'New text')).toEqual([{ kind: 'added', text: 'New text' }])
    expect(diffWords('Old text', '')).toEqual([{ kind: 'removed', text: 'Old text' }])
    expect(diffWords('', '')).toEqual([])
  })

  it('falls back to the whole old and new text when they are too long to compare quickly', () => {
    const before = Array.from({ length: 300 }, (_, n) => `old${n}`).join(' ')
    const after = Array.from({ length: 300 }, (_, n) => `new${n}`).join(' ')
    expect(diffWords(before, after)).toEqual([
      { kind: 'removed', text: before },
      { kind: 'added', text: after },
    ])
  })
})