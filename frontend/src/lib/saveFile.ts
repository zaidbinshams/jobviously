import type { Download } from '../api/client.ts'

/** Hand a downloaded file to the browser as if the user had clicked a download link. */
export function saveFile(file: Download, fallbackName: string) {
  const url = URL.createObjectURL(file.blob)
  const link = document.createElement('a')
  link.href = url
  link.download = file.filename ?? fallbackName
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}