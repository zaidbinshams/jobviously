import { describe, expect, it } from 'vitest'
import { formatDate, formatDateTime } from './dates.ts'

describe('formatDate', () => {
  it('writes a short readable date', () => {
    // Noon UTC is the same calendar day in every time zone from UTC-11 to UTC+11.
    expect(formatDate('2026-12-21T12:00:00Z')).toBe('21 Dec 2026')
  })

  it('returns nothing for something that is not a date', () => {
    expect(formatDate('not a date')).toBe('')
  })
})

describe('formatDateTime', () => {
  it('writes the date and the time of day', () => {
    // The time depends on the viewer's time zone, so only the shape is checked.
    expect(formatDateTime('2026-12-21T12:00:00Z')).toMatch(/^(20|21|22) Dec 2026, \d{2}:\d{2}$/)
  })

  it('returns nothing for something that is not a date', () => {
    expect(formatDateTime('not a date')).toBe('')
  })
})