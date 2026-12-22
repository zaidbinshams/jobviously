import { useEffect, useState } from 'react'
import { RESUME_ACCEPT } from '../lib/resumeFile.ts'
import Icon from './Icon.tsx'

type Props = {
  /** 'first' is the very first visit; 'replace' is importing again over a saved profile. */
  variant: 'first' | 'replace'
  /** Set while the backend is reading a file. */
  workingOn?: string
  /** Set when the last attempt failed. */
  error?: string
  onFile: (file: File) => void
  /** Only given when there is a saved profile to go back to. */
  onCancel?: () => void
}

/** After this long, tell the user why it is still going. Gemini sometimes needs a few tries. */
const SLOW_AFTER_MS = 8000

function WorkingNotice({ fileName }: { fileName: string }) {
  const [slow, setSlow] = useState(false)

  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), SLOW_AFTER_MS)
    return () => clearTimeout(timer)
  }, [])

  return (
    <div className="working" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      <div>
        <p className="working-title">Reading {fileName}…</p>
        <p className="working-note">
          {slow
            ? 'Still working. The AI service sometimes needs a few tries, so this can take up to a minute.'
            : 'This usually takes 10 to 20 seconds.'}
        </p>
      </div>
    </div>
  )
}

export default function ImportPanel({ variant, workingOn, error, onFile, onCancel }: Props) {
  const [dragging, setDragging] = useState(false)

  return (
    <article className="sheet">
      {variant === 'first' ? (
        <>
          <h1 className="sheet-title">A resume that fits each job.</h1>
          <p className="sheet-lead">
            Paste a job description, see how you match, and get a one-page resume tailored to it.
            Everything on it comes from your own profile. Start by importing your current resume.
          </p>
        </>
      ) : (
        <>
          <h1 className="sheet-title">Import a different resume</h1>
          <p className="sheet-lead">
            Your saved profile stays as it is until you save the new draft.
          </p>
        </>
      )}

      {error && (
        <div className="notice notice--error" role="alert">
          <Icon name="error" />
          <div className="notice-body">
            <p>{error}</p>
          </div>
        </div>
      )}

      {workingOn ? (
        <WorkingNotice fileName={workingOn} />
      ) : (
        <label
          className={dragging ? 'dropzone dropzone--over' : 'dropzone'}
          onDragOver={(event) => {
            event.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault()
            setDragging(false)
            const file = event.dataTransfer.files[0]
            if (file) onFile(file)
          }}
        >
          <input
            className="visually-hidden"
            type="file"
            accept={RESUME_ACCEPT}
            onChange={(event) => {
              const file = event.target.files?.[0]
              // Clear the input so choosing the same file again still counts as a change.
              event.target.value = ''
              if (file) onFile(file)
            }}
          />
          <Icon name="upload" />
          <span className="dropzone-title">Upload your resume</span>
          <span className="dropzone-hint">Drop a PDF, or a scan or photo of your resume, here, or choose one. Up to 5 MB, and 5 pages for a PDF.</span>
        </label>
      )}

      {onCancel && !workingOn && (
        <div className="screen-actions">
          <button className="button button--quiet" type="button" onClick={onCancel}>
            Back to my profile
          </button>
        </div>
      )}
    </article>
  )
}