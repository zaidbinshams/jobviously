// Quick checks in the browser, so an obviously wrong file never has to be uploaded.
// The backend checks again: these limits match backend/app/services/pdf_extract.py and resume_file.py.

export const MAX_RESUME_BYTES = 5 * 1024 * 1024

/** What the file chooser offers: PDFs, and pictures (a scan or a photo of a printed resume). */
export const RESUME_ACCEPT = 'application/pdf,.pdf,image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp'

const PICTURE_EXTENSIONS = ['.png', '.jpg', '.jpeg', '.webp']
const PICTURE_TYPES = ['image/png', 'image/jpeg', 'image/webp']

function isPdf(file: File): boolean {
  return file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf')
}

function isPicture(file: File): boolean {
  const name = file.name.toLowerCase()
  return PICTURE_TYPES.includes(file.type) || PICTURE_EXTENSIONS.some((extension) => name.endsWith(extension))
}

/** A sentence explaining what is wrong with the file, or null if it can be uploaded. */
export function validateResumeFile(file: File): string | null {
  const pdf = isPdf(file)
  if (!pdf && !isPicture(file)) {
    return 'That file is not a PDF or a picture. Choose your resume as a .pdf, .png, .jpg or .webp file.'
  }
  if (file.size === 0) return 'That file is empty.'
  if (file.size > MAX_RESUME_BYTES) return `That ${pdf ? 'PDF' : 'picture'} is larger than 5 MB.`
  return null
}