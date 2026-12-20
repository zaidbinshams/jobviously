// Quick checks in the browser, so an obviously wrong file never has to be uploaded.
// The backend checks again: these limits match backend/app/services/pdf_extract.py.

export const MAX_RESUME_BYTES = 5 * 1024 * 1024

/** A sentence explaining what is wrong with the file, or null if it can be uploaded. */
export function validateResumeFile(file: File): string | null {
  const isPdf = file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf')
  if (!isPdf) return 'That file is not a PDF. Choose your resume as a .pdf file.'
  if (file.size === 0) return 'That file is empty.'
  if (file.size > MAX_RESUME_BYTES) return 'That PDF is larger than 5 MB.'
  return null
}