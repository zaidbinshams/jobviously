import { useEffect, useRef, useState } from 'react'
import { useBlocker } from 'react-router'
import type { JobFileSource, JobInput } from '../api/types.ts'
import {
  JOB_COMPANY_MAX,
  JOB_TITLE_MAX,
  describeCount,
  validateJob,
} from '../lib/jobLimits.ts'
import ConfirmDialog from './ConfirmDialog.tsx'
import { TextField } from './fields.tsx'
import Icon from './Icon.tsx'
import JobFilePicker from './JobFilePicker.tsx'

type Props = {
  heading: string
  lead: string
  initial: JobInput
  saving: boolean
  /** Why the last save failed, if it did. */
  error?: string
  onSave: (input: JobInput) => void
  onCancel: () => void
}

const trimmed = (input: JobInput): JobInput => ({
  title: input.title.trim(),
  company: input.company.trim(),
  text: input.text.trim(),
})

/** Title, company and the pasted job description. Used for adding a new job and editing a saved one. */
export default function JobForm({ heading, lead, initial, saving, error, onSave, onCancel }: Props) {
  const [title, setTitle] = useState(initial.title)
  const [company, setCompany] = useState(initial.company)
  const [text, setText] = useState(initial.text)
  // Problems are shown only after the first attempt to save, so a fresh form is not covered in red.
  const [showProblems, setShowProblems] = useState(false)
  const [confirmingDiscard, setConfirmingDiscard] = useState(false)
  // Text read from an uploaded file that is waiting for the user to agree to replace what they typed.
  const [offered, setOffered] = useState<{ text: string; fileName: string; readBy: JobFileSource } | null>(null)
  const [fileNote, setFileNote] = useState<{ fileName: string; readBy: JobFileSource }>()

  // Set once the user has chosen to throw their changes away, so leaving does not ask a second time.
  const leaving = useRef(false)

  const input = { title, company, text }
  const problems = validateJob(input)
  const dirty = JSON.stringify(trimmed(input)) !== JSON.stringify(trimmed(initial))

  // Following a link (the Profile tab, the browser's Back button) with typed changes asks first. While a save
  // is under way (`saving`) the form lets the move to the analysis page through.
  const blocker = useBlocker(
    ({ currentLocation, nextLocation }) =>
      dirty && !saving && !leaving.current && currentLocation.pathname !== nextLocation.pathname,
  )
  const asking = confirmingDiscard || blocker.state === 'blocked'

  useEffect(() => {
    if (!dirty) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])

  const save = () => {
    if (Object.keys(problems).length > 0) {
      setShowProblems(true)
      return
    }
    onSave(trimmed(input))
  }

  const cancel = () => {
    if (dirty) setConfirmingDiscard(true)
    else onCancel()
  }

  const applyFileText = (fileText: string, fileName: string, readBy: JobFileSource) => {
    setText(fileText)
    setFileNote({ fileName, readBy })
    setOffered(null)
  }

  // Text already in the box is never replaced without asking.
  const receiveFileText = (fileText: string, fileName: string, readBy: JobFileSource) => {
    if (text.trim() === '') applyFileText(fileText, fileName, readBy)
    else setOffered({ text: fileText, fileName, readBy })
  }

  const shown = showProblems ? problems : {}

  return (
    <article className="sheet">
      <h1 className="sheet-title">{heading}</h1>
      <p className="sheet-lead">{lead}</p>

      <div className="editor">
        <div className="field-row">
          <TextField label="Job title" value={title} onChange={setTitle} error={shown.title} />
          <TextField label="Company" value={company} onChange={setCompany} error={shown.company} />
        </div>
        <JobFilePicker onText={receiveFileText} />
        {fileNote?.readBy === 'text' && (
          <p className="field-hint file-note" role="status">
            Read {fileNote.fileName}. Check the text below before you save.
          </p>
        )}
        {fileNote && fileNote.readBy !== 'text' && (
          <div className="notice notice--warn" role="status">
            <Icon name="warning" />
            <div className="notice-body">
              <p>
                {fileNote.readBy === 'ai'
                  ? `AI read ${fileNote.fileName}, and it can misread words, numbers and names.`
                  : `${fileNote.fileName} was read as a picture, which can mix up letters (an I and an l, say) and drop spaces.`}{' '}
                Check every line below before you save.
              </p>
            </div>
          </div>
        )}
        <TextField
          label="Job description"
          multiline
          rows={14}
          value={text}
          onChange={setText}
          error={shown.text}
          hint={describeCount(text)}
        />
        <p className="field-hint form-note">
          Titles can be up to {JOB_TITLE_MAX} characters and company names up to {JOB_COMPANY_MAX}.
        </p>

        {error && (
          <div className="notice notice--error" role="alert">
            <Icon name="error" />
            <div className="notice-body">
              <p>{error}</p>
            </div>
          </div>
        )}

        <div className="screen-actions">
          <button className="button" type="button" disabled={saving} onClick={save}>
            {saving ? 'Saving…' : 'Save job'}
          </button>
          <button className="button button--quiet" type="button" disabled={saving} onClick={cancel}>
            Cancel
          </button>
        </div>
      </div>

      {offered && (
        <ConfirmDialog
          title="Replace the description?"
          message={`The text from ${offered.fileName} will replace what is in the description box now.`}
          keepLabel="Keep my text"
          confirmLabel="Use the file's text"
          onKeep={() => setOffered(null)}
          onConfirm={() => applyFileText(offered.text, offered.fileName, offered.readBy)}
        />
      )}

      {asking && (
        <ConfirmDialog
          title="Discard your changes?"
          message="This job will stay as it was when you last saved it."
          keepLabel="Keep editing"
          confirmLabel="Discard changes"
          onKeep={() => {
            setConfirmingDiscard(false)
            if (blocker.state === 'blocked') blocker.reset()
          }}
          onConfirm={() => {
            if (blocker.state === 'blocked') {
              blocker.proceed()
            } else {
              leaving.current = true
              onCancel()
            }
          }}
        />
      )}
    </article>
  )
}