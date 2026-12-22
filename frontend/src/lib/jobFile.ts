// Quick checks in the browser, so an obviously wrong file never has to be uploaded.
// The backend checks again: these limits match backend/app/services/job_file.py.

export const MAX_JOB_FILE_BYTES = 5 * 1024 * 1024 // PDFs, Word files and images
export const MAX_JOB_TEXT_BYTES = 1024 * 1024

/** What the file picker offers. */
export const JOB_FILE_ACCEPT =
  '.pdf,.docx,.txt,.text,.md,.png,.jpg,.jpeg,.webp,application/pdf,text/plain,image/png,image/jpeg,image/webp'

const TEXT_EXTENSIONS = ['.txt', '.text', '.md']
const IMAGE_EXTENSIONS = ['.png', '.jpg', '.jpeg', '.webp']
const OLD_WORD_EXTENSIONS = ['.doc', '.rtf', '.odt', '.pages']

const endsWithAny = (name: string, extensions: string[]) =>
  extensions.some((extension) => name.endsWith(extension))

/** A sentence explaining what is wrong with the file, or null if it can be uploaded. */
export function validateJobFile(file: File): string | null {
  const name = file.name.toLowerCase()
  const isPdf = file.type === 'application/pdf' || name.endsWith('.pdf')
  const isWord = name.endsWith('.docx')
  const isImage = file.type.startsWith('image/') || endsWithAny(name, IMAGE_EXTENSIONS)
  const isText = endsWithAny(name, TEXT_EXTENSIONS)

  if (endsWithAny(name, OLD_WORD_EXTENSIONS)) {
    return 'Old-style Word files (.doc), .rtf and .odt are not supported. In Word, use Save As and choose .docx or PDF, or paste the text.'
  }
  if (!isPdf && !isWord && !isImage && !isText) {
    return 'Upload a PDF, Word (.docx), text (.txt) or image (.png, .jpg) file, or paste the job description.'
  }
  if (file.size === 0) return 'That file is empty.'
  if (isText && file.size > MAX_JOB_TEXT_BYTES) return 'That text file is larger than 1 MB.'
  if (!isText && file.size > MAX_JOB_FILE_BYTES) {
    const kind = isPdf ? 'PDF' : isWord ? 'Word file' : 'image'
    return `That ${kind} is larger than 5 MB.`
  }
  return null
}