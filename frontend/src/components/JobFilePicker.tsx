import { useEffect, useRef, useState } from 'react'
import { describeError } from '../api/errors.ts'
import { extractJobText } from '../api/jobs.ts'
import type { JobFileSource } from '../api/types.ts'
import { JOB_FILE_ACCEPT, validateJobFile } from '../lib/jobFile.ts'

type Props = {
  /** Called with the text read from the chosen file, and how it was read (scans and photos are less exact). */
  onText: (text: string, fileName: string, readBy: JobFileSource) => void
}

/** After this long, say why it is taking a while: pictures take longer to read. */
const SLOW_AFTER_MS = 4000

/** A button that reads the text out of a PDF, Word, text or image file, to fill the job description. */
export default function JobFilePicker({ onText }: Props) {
  const [reading, setReading] = useState(false)
  const [slow, setSlow] = useState(false)
  const [error, setError] = useState<string>()
  const controller = useRef<AbortController | null>(null)

  // Stop waiting for a file if the form is closed while it is still being read.
  useEffect(() => () => controller.current?.abort(), [])

  useEffect(() => {
    if (!reading) return
    const timer = setTimeout(() => setSlow(true), SLOW_AFTER_MS)
    return () => {
      clearTimeout(timer)
      setSlow(false)
    }
  }, [reading])

  const choose = async (file: File) => {
    const problem = validateJobFile(file)
    if (problem) {
      setError(problem)
      return
    }
    setError(undefined)
    setReading(true)
    controller.current = new AbortController()
    const { signal } = controller.current
    try {
      const { text, read_by } = await extractJobText(file, signal)
      if (!signal.aborted) onText(text, file.name, read_by)
    } catch (failure) {
      if (!signal.aborted) setError(describeError(failure))
    } finally {
      if (!signal.aborted) setReading(false)
    }
  }

  return (
    <div className="file-pick">
      <label className="button button--quiet button--small">
        <input
          className="visually-hidden"
          type="file"
          accept={JOB_FILE_ACCEPT}
          disabled={reading}
          onChange={(event) => {
            const file = event.target.files?.[0]
            // Clear the input so choosing the same file again still counts as a change.
            event.target.value = ''
            if (file) void choose(file)
          }}
        />
        {reading ? 'Reading the file…' : 'Upload a file'}
      </label>
      <span className="field-hint">PDF, Word (.docx), text, or a photo or scan. Or paste the text below.</span>
      {slow && (
        <p className="field-hint file-pick-error" role="status">
          Reading a scan or photo can take up to a minute.
        </p>
      )}
      {error && (
        <p className="field-error file-pick-error" role="alert">
          {error}
        </p>
      )}
    </div>
  )
}