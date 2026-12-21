import { describe, expect, it } from 'vitest'
import { formatDate } from './dates.ts'

describe('formatDate', () => {
  it('writes a short readable date', () => {
    // Noon UTC is the same calendar day in every time zone from UTC-11 to UTC+11.
    expect(formatDate('2026-12-21T12:00:00Z')).toBe('21 Dec 2026')
  })

  it('returns nothing for something that is not a date', () => {
    expect(formatDate('not a date')).toBe('')
  })
})