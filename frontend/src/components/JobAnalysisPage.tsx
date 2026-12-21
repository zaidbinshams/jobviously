import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { ApiError } from '../api/client.ts'
import { describeError } from '../api/errors.ts'
import { getJob, getJobAnalysis } from '../api/jobs.ts'
import type { Job, JobAnalysis, KeywordMatch } from '../api/types.ts'
import Icon from './Icon.tsx'

type State =
  | { status: 'loading' }
  | { status: 'failed'; message: string }
  | { status: 'no-profile'; job: Job }
  | { status: 'ready'; job: Job; analysis: JobAnalysis }

function SkillGroup({ title, skills }: { title: string; skills: KeywordMatch[] }) {
  if (skills.length === 0) return null
  // What is missing comes first, because that is the part to act on. The sort keeps the
  // most-mentioned skills first within each half.
  const ordered = [...skills].sort((a, b) => Number(a.in_profile) - Number(b.in_profile))
  return (
    <section className="skill-group" aria-label={title}>
      <h2 className="section-title">{title}</h2>
      <ul className="skill-list">
        {ordered.map((skill) => (
          <li className="skill-row" key={skill.name} data-found={skill.in_profile}>
            <Icon name={skill.in_profile ? 'check' : 'warning'} />
            <div>
              <p className="skill-name">
                {skill.name}
                <span className="skill-status">{skill.in_profile ? 'In your profile' : 'Not in your profile'}</span>
              </p>
              {skill.in_profile && <p className="skill-evidence">{skill.evidence.join(' · ')}</p>}
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}

/** One job: how well the saved profile matches what it asks for. */
export default function JobAnalysisPage() {
  const { jobId = '' } = useParams()
  // A new key starts from scratch when the address changes from one job to another.
  return <Analysis key={jobId} jobId={jobId} />
}

function Analysis({ jobId }: { jobId: string }) {
  const [state, setState] = useState<State>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    Promise.allSettled([getJob(jobId, signal), getJobAnalysis(jobId, signal)]).then(
      ([job, analysis]) => {
        if (signal.aborted) return
        if (job.status === 'rejected') {
          setState({ status: 'failed', message: describeError(job.reason) })
        } else if (analysis.status === 'rejected') {
          const reason: unknown = analysis.reason
          if (reason instanceof ApiError && reason.status === 409) {
            setState({ status: 'no-profile', job: job.value })
          } else {
            setState({ status: 'failed', message: describeError(reason) })
          }
        } else {
          setState({ status: 'ready', job: job.value, analysis: analysis.value })
        }
      },
    )
    return () => controller.abort()
  }, [jobId, attempt])

  if (state.status === 'loading') {
    return (
      <article className="sheet">
        <p className="sheet-lead">Comparing the job with your profile…</p>
      </article>
    )
  }

  if (state.status === 'failed') {
    return (
      <article className="sheet">
        <h1 className="sheet-title">Couldn’t open this job</h1>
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
          <Link className="button button--quiet" to="/jobs">
            Back to jobs
          </Link>
        </div>
      </article>
    )
  }

  const { job } = state
  const header = (
    <>
      <p className="crumb">
        <Link to="/jobs">Back to jobs</Link>
      </p>
      <h1 className="sheet-title">{job.title}</h1>
      {job.company && <p className="sheet-lead">{job.company}</p>}
    </>
  )

  if (state.status === 'no-profile') {
    return (
      <article className="sheet">
        {header}
        <div className="notice notice--warn">
          <Icon name="warning" />
          <div className="notice-body">
            <p>Jobviously needs your profile to compare it with this job. Import your resume and save your profile first.</p>
          </div>
        </div>
        <div className="screen-actions">
          <Link className="button" to="/profile">
            Go to your profile
          </Link>
        </div>
      </article>
    )
  }

  const { analysis } = state
  const required = analysis.keywords.filter((skill) => skill.importance === 'required')
  const preferred = analysis.keywords.filter((skill) => skill.importance === 'preferred')

  return (
    <article className="sheet">
      {header}

      <div className="screen-actions">
        <Link className="button button--quiet" to={`/jobs/${job.id}/edit`}>
          Edit job
        </Link>
      </div>

      {analysis.score === null ? (
        <div className="notice notice--warn">
          <Icon name="warning" />
          <div className="notice-body">
            <p>
              Jobviously found no skills it recognises in this description, so there is no score. Check that you pasted the
              whole posting, including the requirements.
            </p>
          </div>
        </div>
      ) : (
        <>
          <section className="score" aria-label="Match score">
            <p className="score-value">
              {analysis.score}
              <span aria-hidden="true">%</span>
              <span className="visually-hidden"> percent match</span>
            </p>
            <p className="score-note">
              Your profile shows {analysis.matched_count} of the {analysis.total_count} skills this job asks for. Required
              skills count double.
            </p>
          </section>
          <SkillGroup title="Required skills" skills={required} />
          <SkillGroup title="Preferred skills" skills={preferred} />
          <p className="fine-print">
            Skills are matched by name from a built-in list, so a skill the job describes in other words may not appear here.
          </p>
        </>
      )}
    </article>
  )
}