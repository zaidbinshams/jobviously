import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { describeError } from '../api/errors.ts'
import { createJob, getJob, updateJob } from '../api/jobs.ts'
import type { Job, JobInput } from '../api/types.ts'
import JobForm from './JobForm.tsx'

const EMPTY_JOB: JobInput = { title: '', company: '', text: '' }

/** Saves go straight to the job's analysis, so adding a job is one step: paste, save, see the match. */
function useSaveThenOpen(save: (input: JobInput) => Promise<Job>) {
  const navigate = useNavigate()
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string>()

  const submit = async (input: JobInput) => {
    setSaving(true)
    setError(undefined)
    try {
      const job = await save(input)
      // `saving` stays true on purpose: the form then lets this navigation through without asking.
      // The form is replaced in the history, so Back from the analysis does not return to an empty form.
      void navigate(`/jobs/${job.id}`, { replace: true })
    } catch (failure) {
      setError(describeError(failure))
      setSaving(false)
    }
  }
  return { saving, error, submit }
}

export function NewJobPage() {
  const navigate = useNavigate()
  const { saving, error, submit } = useSaveThenOpen(createJob)

  return (
    <JobForm
      heading="Add a job"
      lead="Paste the job description from the posting. When you save, Jobviously compares it with your profile."
      initial={EMPTY_JOB}
      saving={saving}
      error={error}
      onSave={submit}
      onCancel={() => void navigate('/jobs')}
    />
  )
}

export function EditJobPage() {
  const { jobId = '' } = useParams()
  const navigate = useNavigate()
  const { saving, error, submit } = useSaveThenOpen((input) => updateJob(jobId, input))
  const [state, setState] = useState<
    { status: 'loading' } | { status: 'failed'; message: string } | { status: 'ready'; job: Job }
  >({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    getJob(jobId, controller.signal)
      .then((job) => setState({ status: 'ready', job }))
      .catch((failure: unknown) => {
        if (!controller.signal.aborted) setState({ status: 'failed', message: describeError(failure) })
      })
    return () => controller.abort()
  }, [jobId, attempt])

  if (state.status === 'ready') {
    return (
      <JobForm
        heading="Edit job"
        lead="When you save, the match is worked out again."
        initial={{ title: state.job.title, company: state.job.company, text: state.job.text }}
        saving={saving}
        error={error}
        onSave={submit}
        onCancel={() => void navigate(`/jobs/${jobId}`)}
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
            <button className="button button--quiet" type="button" onClick={() => void navigate('/jobs')}>
              Back to jobs
            </button>
          </div>
        </>
      )}
    </article>
  )
}