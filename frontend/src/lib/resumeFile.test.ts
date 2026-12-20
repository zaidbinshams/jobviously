import { describe, expect, it } from 'vitest'
import { MAX_RESUME_BYTES, validateResumeFile } from './resumeFile.ts'

describe('validateResumeFile', () => {
  it('accepts a PDF', () => {
    expect(validateResumeFile(new File(['x'], 'cv.pdf', { type: 'application/pdf' }))).toBeNull()
  })

  it('accepts a .pdf file the browser did not label with a type', () => {
    expect(validateResumeFile(new File(['x'], 'CV.PDF'))).toBeNull()
  })

  it('rejects other file types', () => {
    expect(validateResumeFile(new File(['x'], 'cv.docx'))).toMatch(/not a PDF/)
  })

  it('rejects an empty file', () => {
    expect(validateResumeFile(new File([], 'cv.pdf', { type: 'application/pdf' }))).toMatch(/empty/)
  })

  it('rejects a file over the 5 MB limit', () => {
    const big = new File([new Uint8Array(MAX_RESUME_BYTES + 1)], 'cv.pdf', { type: 'application/pdf' })
    expect(validateResumeFile(big)).toMatch(/5 MB/)
  })
})