import { describe, expect, it } from 'vitest'
import { MAX_LAYOUT_BYTES, validateLayoutFile } from './layoutFile.ts'

const file = (name: string, size = 100) => new File(['x'.repeat(size)], name)

describe('validateLayoutFile', () => {
  it('accepts a .tex file, whatever the case of the extension', () => {
    expect(validateLayoutFile(file('resume.tex'))).toBeNull()
    expect(validateLayoutFile(file('My Resume.TEX'))).toBeNull()
  })

  it('explains that only LaTeX source works', () => {
    expect(validateLayoutFile(file('resume.pdf'))).toMatch(/ends in \.tex/)
    expect(validateLayoutFile(file('resume.docx'))).toMatch(/ends in \.tex/)
    expect(validateLayoutFile(file('resume'))).toMatch(/ends in \.tex/)
  })

  it('refuses an empty file and one that is too big', () => {
    expect(validateLayoutFile(file('resume.tex', 0))).toBe('That file is empty.')
    expect(validateLayoutFile(file('resume.tex', MAX_LAYOUT_BYTES + 1))).toMatch(/larger than 150 KB/)
    expect(validateLayoutFile(file('resume.tex', MAX_LAYOUT_BYTES))).toBeNull()
  })
})