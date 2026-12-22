// Quick checks in the browser, so an obviously wrong file never has to be uploaded.
// The backend checks again: these limits match backend/app/services/job_file.py.

export const MAX_JOB_PDF_BYTES = 5 * 1024 * 1024
export const MAX_JOB_TEXT_BYTES = 1024 * 1024

const TEXT_EXTENSIONS = ['.txt', '.text', '.md']
const WORD_EXTENSIONS = ['.doc', '.docx', '.rtf', '.odt', '.pages']

const endsWithAny = (name: string, extensions: string[]) =>
  extensions.some((extension) => name.endsWith(extension))

/** A sentence explaining what is wrong with the file, or null if it can be uploaded. */
export function validateJobFile(file: File): string | null {
  const name = file.name.toLowerCase()
  const isPdf = file.type === 'application/pdf' || name.endsWith('.pdf')

  if (endsWithAny(name, WORD_EXTENSIONS)) {
    return 'Word files (.doc, .docx) are not supported yet. Save the job description as a PDF or a .txt file, or paste the text.'
  }
  if (!isPdf && !endsWithAny(name, TEXT_EXTENSIONS)) {
    return 'Upload a PDF or a plain text (.txt) file, or paste the job description.'
  }
  if (file.size === 0) return 'That file is empty.'
  if (isPdf && file.size > MAX_JOB_PDF_BYTES) return 'That PDF is larger than 5 MB.'
  if (!isPdf && file.size > MAX_JOB_TEXT_BYTES) return 'That text file is larger than 1 MB.'
  return null
}