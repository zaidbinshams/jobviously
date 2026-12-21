import { describe, expect, it } from 'vitest'
import { JOB_TEXT_MAX, describeCount, validateJob } from './jobLimits.ts'

const text = 'We need a backend engineer who knows Python and FastAPI.'
const valid = { title: 'Backend Engineer', company: 'Acme', text }

describe('validateJob', () => {
  it('accepts a normal job', () => {
    expect(validateJob(valid)).toEqual({})
  })

  it('does not require a company', () => {
    expect(validateJob({ ...valid, company: '' })).toEqual({})
  })

  it('asks for a title, even if it is only spaces', () => {
    expect(validateJob({ ...valid, title: '   ' }).title).toBe('Enter a job title.')
  })

  it('asks for the description, and explains when it is too short', () => {
    expect(validateJob({ ...valid, text: '' }).text).toBe('Paste the job description.')
    expect(validateJob({ ...valid, text: 'Hiring a dev.' }).text).toMatch(/only 13 characters/)
  })

  it('counts without the spaces around the text, like the backend', () => {
    expect(validateJob({ ...valid, text: `   ${'x'.repeat(29)}   ` }).text).toBeDefined()
    expect(validateJob({ ...valid, text: `   ${'x'.repeat(30)}   ` }).text).toBeUndefined()
  })

  it('rejects a description over the limit, and accepts one at the limit', () => {
    expect(validateJob({ ...valid, text: 'x'.repeat(JOB_TEXT_MAX) })).toEqual({})
    expect(validateJob({ ...valid, text: 'x'.repeat(JOB_TEXT_MAX + 1) }).text).toMatch(/limit is 20,000/)
  })

  it('rejects an over-long title', () => {
    expect(validateJob({ ...valid, title: 'x'.repeat(121) }).title).toMatch(/120/)
  })
})

describe('describeCount', () => {
  it('shows how much of the limit is used', () => {
    expect(describeCount('x'.repeat(1234))).toBe('1,234 of 20,000 characters')
  })
})