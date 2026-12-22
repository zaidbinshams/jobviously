import { describe, expect, it } from 'vitest'
import { MAX_JOB_PDF_BYTES, MAX_JOB_TEXT_BYTES, validateJobFile } from './jobFile.ts'

const file = (name: string, size = 100, type = '') => {
  const made = new File(['x'], name, { type })
  Object.defineProperty(made, 'size', { value: size })
  return made
}

describe('validateJobFile', () => {
  it('accepts PDFs and text files', () => {
    expect(validateJobFile(file('posting.pdf', 100, 'application/pdf'))).toBeNull()
    expect(validateJobFile(file('POSTING.PDF'))).toBeNull()
    expect(validateJobFile(file('job.txt'))).toBeNull()
    expect(validateJobFile(file('job.md'))).toBeNull()
  })

  it('explains that Word files are not supported yet', () => {
    expect(validateJobFile(file('job.docx'))).toMatch(/Word files/)
    expect(validateJobFile(file('job.DOC'))).toMatch(/Word files/)
  })

  it('rejects other kinds of file', () => {
    expect(validateJobFile(file('job.png'))).toMatch(/PDF or a plain text/)
    expect(validateJobFile(file('job'))).toMatch(/PDF or a plain text/)
  })

  it('rejects an empty file', () => {
    expect(validateJobFile(file('job.txt', 0))).toBe('That file is empty.')
  })

  it('has a different size limit for PDFs and text files', () => {
    expect(validateJobFile(file('a.pdf', MAX_JOB_PDF_BYTES))).toBeNull()
    expect(validateJobFile(file('a.pdf', MAX_JOB_PDF_BYTES + 1))).toBe('That PDF is larger than 5 MB.')
    expect(validateJobFile(file('a.txt', MAX_JOB_TEXT_BYTES))).toBeNull()
    expect(validateJobFile(file('a.txt', MAX_JOB_TEXT_BYTES + 1))).toBe('That text file is larger than 1 MB.')
  })
})