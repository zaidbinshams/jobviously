import { useState } from 'react'
import { Link } from 'react-router'
import { describeError } from '../api/errors.ts'
import type { JobSummary } from '../api/types.ts'
import { useJobs } from '../hooks/useJobs.ts'
import { formatDate } from '../lib/dates.ts'
import ConfirmDialog from './ConfirmDialog.tsx'
import Icon from './Icon.tsx'

const jobLabel = (job: { title: string; company: string }) =>
  job.company ? `${job.title} at ${job.company}` : job.title

/** The Jobs tab: the saved jobs. Each one opens its analysis; jobs can also be edited or deleted here. */
export default function JobsList() {
  const jobs = useJobs()
  const [deleting, setDeleting] = useState<JobSummary | null>(null)
  const [deleteError, setDeleteError] = useState<string>()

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
      <p className="sheet-lead">The job descriptions you are applying to. Open one to see how your profile matches it.</p>

      {deleteError && (
        <div className="notice notice--error" role="alert">
          <Icon name="error" />
          <div className="notice-body">
            <p>{deleteError}</p>
          </div>
        </div>
      )}

      <div className="screen-actions">
        <Link className="button" to="/jobs/new">
          Add a job
        </Link>
      </div>

      {jobs.jobs.length === 0 ? (
        <p className="empty-note">No jobs yet. Paste a job description to get started.</p>
      ) : (
        <ul className="job-list">
          {jobs.jobs.map((job) => (
            <li className="job-row" key={job.id}>
              <div className="job-info">
                <p className="job-title">
                  <Link className="job-link" to={`/jobs/${job.id}`}>
                    {job.title}
                  </Link>
                </p>
                <p className="job-meta">
                  {job.company && <span>{job.company}</span>}
                  <span>Added {formatDate(job.created_at)}</span>
                </p>
              </div>
              <div className="job-actions">
                <Link
                  className="button button--small"
                  to={`/jobs/${job.id}`}
                  aria-label={`Analyze ${jobLabel(job)}`}
                >
                  Analyze
                </Link>
                <Link
                  className="button button--quiet button--small"
                  to={`/jobs/${job.id}/edit`}
                  aria-label={`Edit ${jobLabel(job)}`}
                >
                  Edit
                </Link>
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