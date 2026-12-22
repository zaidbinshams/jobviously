import { describe, expect, it } from 'vitest'
import { MAX_RESUME_BYTES, validateResumeFile } from './resumeFile.ts'

describe('validateResumeFile', () => {
  it('accepts a PDF', () => {
    expect(validateResumeFile(new File(['x'], 'cv.pdf', { type: 'application/pdf' }))).toBeNull()
  })

  it('accepts a .pdf file the browser did not label with a type', () => {
    expect(validateResumeFile(new File(['x'], 'CV.PDF'))).toBeNull()
  })

  it.each([
    ['cv.png', 'image/png'],
    ['cv.jpg', 'image/jpeg'],
    ['cv.jpeg', 'image/jpeg'],
    ['cv.webp', 'image/webp'],
  ])('accepts a picture of a resume (%s)', (name, type) => {
    expect(validateResumeFile(new File(['x'], name, { type }))).toBeNull()
  })

  it('accepts a picture the browser did not label with a type', () => {
    expect(validateResumeFile(new File(['x'], 'Scan.JPG'))).toBeNull()
  })

  it('rejects other file types and says which are allowed', () => {
    expect(validateResumeFile(new File(['x'], 'cv.docx'))).toMatch(/not a PDF or a picture/)
    expect(validateResumeFile(new File(['x'], 'cv.docx'))).toMatch(/\.pdf, \.png, \.jpg or \.webp/)
  })

  it('rejects an empty file', () => {
    expect(validateResumeFile(new File([], 'cv.pdf', { type: 'application/pdf' }))).toMatch(/empty/)
  })

  it('rejects a PDF over the 5 MB limit', () => {
    const big = new File([new Uint8Array(MAX_RESUME_BYTES + 1)], 'cv.pdf', { type: 'application/pdf' })
    expect(validateResumeFile(big)).toBe('That PDF is larger than 5 MB.')
  })

  it('rejects a picture over the 5 MB limit', () => {
    const big = new File([new Uint8Array(MAX_RESUME_BYTES + 1)], 'cv.png', { type: 'image/png' })
    expect(validateResumeFile(big)).toBe('That picture is larger than 5 MB.')
  })
})