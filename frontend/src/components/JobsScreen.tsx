import { useEffect, useState } from 'react'
import { describeError } from '../api/errors.ts'
import { getJob } from '../api/jobs.ts'
import type { Job, JobInput, JobSummary } from '../api/types.ts'
import { useJobs } from '../hooks/useJobs.ts'
import { formatDate } from '../lib/dates.ts'
import ConfirmDialog from './ConfirmDialog.tsx'
import Icon from './Icon.tsx'
import JobForm from './JobForm.tsx'

type Mode = { kind: 'list' } | { kind: 'new' } | { kind: 'edit'; id: string }

const EMPTY_JOB: JobInput = { title: '', company: '', text: '' }

const jobLabel = (job: { title: string; company: string }) =>
  job.company ? `${job.title} at ${job.company}` : job.title

type EditJobProps = {
  id: string
  saving: boolean
  error?: string
  onSave: (input: JobInput) => void
  onCancel: () => void
}

/** Fetches one saved job (the list does not carry the description text) and shows it in the form. */
function EditJob({ id, saving, error, onSave, onCancel }: EditJobProps) {
  const [state, setState] = useState<
    { status: 'loading' } | { status: 'failed'; message: string } | { status: 'ready'; job: Job }
  >({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    getJob(id, controller.signal)
      .then((job) => setState({ status: 'ready', job }))
      .catch((failure: unknown) => {
        if (!controller.signal.aborted) setState({ status: 'failed', message: describeError(failure) })
      })
    return () => controller.abort()
  }, [id, attempt])

  if (state.status === 'ready') {
    return (
      <JobForm
        heading="Edit job"
        lead="Changes are saved only when you choose Save job."
        initial={{ title: state.job.title, company: state.job.company, text: state.job.text }}
        saving={saving}
        error={error}
        onSave={onSave}
        onCancel={onCancel}
      />
    )
  }

  return (
    <article className="sheet">
      {state.status === 'loading' ? (
        <p className="sheet-lead">Loading the job…</p>
      ) : (
        <>
          <h1 className="sheet-title">Couldn’t load this job</h1>
          <p className="sheet-lead">{state.message}</p>
          <div className="screen-actions">
            <button
              className="button"
              type="button"
              onClick={() => {
                setState({ status: 'loading' })
                setAttempt((count) => count + 1)
              }}
            >
              Try again
            </button>
            <button className="button button--quiet" type="button" onClick={onCancel}>
              Back to jobs
            </button>
          </div>
        </>
      )}
    </article>
  )
}

/** The Jobs tab: the list of saved jobs, and adding, editing and deleting them. */
export default function JobsScreen() {
  const jobs = useJobs()
  const [mode, setMode] = useState<Mode>({ kind: 'list' })
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string>()
  const [deleting, setDeleting] = useState<JobSummary | null>(null)
  const [deleteError, setDeleteError] = useState<string>()

  const backToList = () => {
    setMode({ kind: 'list' })
    setSaveError(undefined)
  }

  const save = async (input: JobInput) => {
    setSaving(true)
    setSaveError(undefined)
    try {
      if (mode.kind === 'edit') await jobs.change(mode.id, input)
      else await jobs.add(input)
      backToList()
    } catch (error) {
      setSaveError(describeError(error))
    } finally {
      setSaving(false)
    }
  }

  const confirmDelete = async () => {
    if (!deleting) return
    try {
      await jobs.remove(deleting.id)
      setDeleteError(undefined)
    } catch (error) {
      setDeleteError(describeError(error))
    }
    setDeleting(null)
  }

  if (mode.kind === 'new') {
    return (
      <JobForm
        heading="Add a job"
        lead="Paste the job description from the posting. Jobviously will compare it with your profile."
        initial={EMPTY_JOB}
        saving={saving}
        error={saveError}
        onSave={save}
        onCancel={backToList}
      />
    )
  }

  if (mode.kind === 'edit') {
    return <EditJob id={mode.id} saving={saving} error={saveError} onSave={save} onCancel={backToList} />
  }

  if (jobs.load.status === 'loading') {
    return (
      <article className="sheet">
        <p className="sheet-lead">Loading your jobs…</p>
      </article>
    )
  }

  if (jobs.load.status === 'failed') {
    return (
      <article className="sheet">
        <h1 className="sheet-title">Couldn’t load your jobs</h1>
        <p className="sheet-lead">{jobs.load.message}</p>
        <div className="screen-actions">
          <button className="button" type="button" onClick={jobs.retry}>
            Try again
          </button>
        </div>
      </article>
    )
  }

  return (
    <article className="sheet">
      <h1 className="sheet-title">Jobs</h1>
      <p className="sheet-lead">The job descriptions you are applying to.</p>

      {deleteError && (
        <div className="notice notice--error" role="alert">
          <Icon name="error" />
          <div className="notice-body">
            <p>{deleteError}</p>
          </div>
        </div>
      )}

      <div className="screen-actions">
        <button className="button" type="button" onClick={() => setMode({ kind: 'new' })}>
          Add a job
        </button>
      </div>

      {jobs.jobs.length === 0 ? (
        <p className="empty-note">No jobs yet. Paste a job description to get started.</p>
      ) : (
        <ul className="job-list">
          {jobs.jobs.map((job) => (
            <li className="job-row" key={job.id}>
              <div className="job-info">
                <p className="job-title">{job.title}</p>
                <p className="job-meta">
                  {job.company && <span>{job.company}</span>}
                  <span>Added {formatDate(job.created_at)}</span>
                </p>
              </div>
              <div className="job-actions">
                <button
                  className="button button--quiet button--small"
                  type="button"
                  aria-label={`Edit ${jobLabel(job)}`}
                  onClick={() => setMode({ kind: 'edit', id: job.id })}
                >
                  Edit
                </button>
                <button
                  className="button button--quiet button--small"
                  type="button"
                  aria-label={`Delete ${jobLabel(job)}`}
                  onClick={() => setDeleting(job)}
                >
                  Delete
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}

      {deleting && (
        <ConfirmDialog
          title="Delete this job?"
          message={`“${jobLabel(deleting)}” will be removed. This can’t be undone.`}
          keepLabel="Keep job"
          confirmLabel="Delete job"
          onKeep={() => setDeleting(null)}
          onConfirm={confirmDelete}
        />
      )}
    </article>
  )
}