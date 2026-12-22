import { describe, expect, it } from 'vitest'
import { MAX_JOB_FILE_BYTES, MAX_JOB_TEXT_BYTES, validateJobFile } from './jobFile.ts'

const file = (name: string, size = 100, type = '') => {
  const made = new File(['x'], name, { type })
  Object.defineProperty(made, 'size', { value: size })
  return made
}

describe('validateJobFile', () => {
  it('accepts PDFs, Word files, text files and images', () => {
    expect(validateJobFile(file('posting.pdf', 100, 'application/pdf'))).toBeNull()
    expect(validateJobFile(file('POSTING.PDF'))).toBeNull()
    expect(validateJobFile(file('job.docx'))).toBeNull()
    expect(validateJobFile(file('job.txt'))).toBeNull()
    expect(validateJobFile(file('job.md'))).toBeNull()
    expect(validateJobFile(file('photo.png'))).toBeNull()
    expect(validateJobFile(file('photo.JPG'))).toBeNull()
    expect(validateJobFile(file('photo.webp'))).toBeNull()
    expect(validateJobFile(file('screenshot', 100, 'image/png'))).toBeNull()
  })

  it('explains that old Word files are not supported, and what to do instead', () => {
    expect(validateJobFile(file('job.doc'))).toMatch(/\.docx or PDF/)
    expect(validateJobFile(file('job.RTF'))).toMatch(/\.docx or PDF/)
  })

  it('rejects other kinds of file', () => {
    expect(validateJobFile(file('job.zip'))).toMatch(/Upload a PDF, Word/)
    expect(validateJobFile(file('job'))).toMatch(/Upload a PDF, Word/)
  })

  it('rejects an empty file', () => {
    expect(validateJobFile(file('job.txt', 0))).toBe('That file is empty.')
  })

  it('has the right size limit for each kind of file', () => {
    expect(validateJobFile(file('a.pdf', MAX_JOB_FILE_BYTES))).toBeNull()
    expect(validateJobFile(file('a.pdf', MAX_JOB_FILE_BYTES + 1))).toBe('That PDF is larger than 5 MB.')
    expect(validateJobFile(file('a.docx', MAX_JOB_FILE_BYTES + 1))).toBe('That Word file is larger than 5 MB.')
    expect(validateJobFile(file('a.png', MAX_JOB_FILE_BYTES + 1))).toBe('That image is larger than 5 MB.')
    expect(validateJobFile(file('a.txt', MAX_JOB_TEXT_BYTES))).toBeNull()
    expect(validateJobFile(file('a.txt', MAX_JOB_TEXT_BYTES + 1))).toBe('That text file is larger than 1 MB.')
  })
})