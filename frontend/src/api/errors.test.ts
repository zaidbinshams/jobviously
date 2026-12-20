import { describe, expect, it } from 'vitest'
import { ApiError } from './client.ts'
import { describeError } from './errors.ts'

describe('describeError', () => {
  it('shows the backend message as written', () => {
    expect(describeError(new ApiError(422, 'That file is not a PDF.'))).toBe('That file is not a PDF.')
  })

  it('explains an unreachable server', () => {
    expect(describeError(new TypeError('Failed to fetch'))).toMatch(/Can't reach the server/)
  })

  it('has a fallback for anything else', () => {
    expect(describeError('boom')).toBe('Something went wrong. Please try again.')
  })
})