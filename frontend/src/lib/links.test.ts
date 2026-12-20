import { describe, expect, it } from 'vitest'
import { safeHref } from './links.ts'

describe('safeHref', () => {
  it('allows web and email links', () => {
    expect(safeHref('https://github.com/ada')).toBe('https://github.com/ada')
    expect(safeHref('http://example.com')).toBe('http://example.com')
    expect(safeHref('mailto:ada@example.com')).toBe('mailto:ada@example.com')
  })

  it('blocks anything that could run code or is not a full URL', () => {
    expect(safeHref('javascript:alert(1)')).toBeNull()
    expect(safeHref('data:text/html,<b>x</b>')).toBeNull()
    expect(safeHref('github.com/ada')).toBeNull()
    expect(safeHref('')).toBeNull()
  })
})