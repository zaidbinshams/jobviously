import { useEffect, useRef, useState } from 'react'
import { describeError } from '../api/errors.ts'
import { extractJobText } from '../api/jobs.ts'
import { validateJobFile } from '../lib/jobFile.ts'

type Props = {
  /** Called with the text read from the chosen file. */
  onText: (text: string, fileName: string) => void
}

/** A button that reads the text out of a PDF or .txt file, to fill the job description. */
export default function JobFilePicker({ onText }: Props) {
  const [reading, setReading] = useState(false)
  const [error, setError] = useState<string>()
  const controller = useRef<AbortController | null>(null)

  // Stop waiting for a file if the form is closed while it is still being read.
  useEffect(() => () => controller.current?.abort(), [])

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
      const { text } = await extractJobText(file, signal)
      if (!signal.aborted) onText(text, file.name)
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
          accept=".pdf,.txt,.text,.md,application/pdf,text/plain"
          disabled={reading}
          onChange={(event) => {
            const file = event.target.files?.[0]
            // Clear the input so choosing the same file again still counts as a change.
            event.target.value = ''
            if (file) void choose(file)
          }}
        />
        {reading ? 'Reading the file…' : 'Upload a PDF or text file'}
      </label>
      <span className="field-hint">Or paste the text below. Up to 5 MB.</span>
      {error && (
        <p className="field-error file-pick-error" role="alert">
          {error}
        </p>
      )}
    </div>
  )
}