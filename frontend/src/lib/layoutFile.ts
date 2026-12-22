// Quick checks in the browser, so an obviously wrong file never has to be uploaded.
// The backend checks again: this limit matches MAX_SOURCE_BYTES in backend/app/services/layout_source.py.

export const MAX_LAYOUT_BYTES = 150_000

/** What the file picker offers. */
export const LAYOUT_FILE_ACCEPT = '.tex,application/x-tex,text/x-tex'

/** A sentence explaining what is wrong with the file, or null if it can be uploaded. */
export function validateLayoutFile(file: File): string | null {
  if (!file.name.toLowerCase().endsWith('.tex')) {
    return 'Upload the LaTeX source of your resume, a file that ends in .tex. A PDF cannot be turned into a layout.'
  }
  if (file.size === 0) return 'That file is empty.'
  if (file.size > MAX_LAYOUT_BYTES) return `That file is larger than ${MAX_LAYOUT_BYTES / 1000} KB. A resume is far smaller.`
  return null
}