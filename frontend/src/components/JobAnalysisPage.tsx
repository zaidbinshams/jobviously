import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { ApiError } from '../api/client.ts'
import { describeError } from '../api/errors.ts'
import { addSkillToProfile, chooseForSkill, getJob, getJobAnalysis } from '../api/jobs.ts'
import type { Job, JobAnalysis, KeywordMatch, SkillChoice } from '../api/types.ts'
import { useAppContext } from '../appContext.ts'
import ConfirmDialog from './ConfirmDialog.tsx'
import Icon from './Icon.tsx'

type State =
  | { status: 'loading' }
  | { status: 'failed'; message: string }
  | { status: 'no-profile'; job: Job }
  | { status: 'ready'; job: Job; analysis: JobAnalysis }

type Actions = {
  /** True while a request is under way: every button waits, so decisions cannot overlap. */
  busy: boolean
  /** False while the Profile screen has unsaved changes, which adding a skill would overwrite. */
  canAddToProfile: boolean
  onChoose: (skill: string, choice: SkillChoice | null) => void
  onAdd: (skill: string) => void
}

function statusOf(skill: KeywordMatch): string {
  if (skill.in_profile) return 'In your profile'
  if (skill.choice === 'this_job') return 'Added for this job'
  if (skill.choice === 'ignored') return 'Ignored'
  return 'Not in your profile'
}

function SkillRow({ skill, busy, canAddToProfile, onChoose, onAdd }: { skill: KeywordMatch } & Actions) {
  const covered = skill.in_profile || skill.choice === 'this_job'
  const addButton = (
    <button
      className="button button--quiet button--small"
      type="button"
      disabled={busy || !canAddToProfile}
      aria-label={`Add ${skill.name} to your profile`}
      onClick={() => onAdd(skill.name)}
    >
      Add to profile
    </button>
  )
  const undoButton = (
    <button
      className="button button--quiet button--small"
      type="button"
      disabled={busy}
      aria-label={`Undo the choice for ${skill.name}`}
      onClick={() => onChoose(skill.name, null)}
    >
      Undo
    </button>
  )

  return (
    <li className="skill-row" data-found={covered} data-choice={skill.choice ?? undefined}>
      <Icon name={covered ? 'check' : 'warning'} />
      <div>
        <p className="skill-name">
          {skill.name}
          <span className="skill-status">{statusOf(skill)}</span>
        </p>
        {skill.in_profile && <p className="skill-evidence">{skill.evidence.join(' · ')}</p>}
        {skill.choice === 'this_job' && (
          <p className="skill-evidence">Used on this job’s resume only. Your profile is unchanged.</p>
        )}
        {skill.choice === 'ignored' && <p className="skill-evidence">Left out of this job’s resume.</p>}
        {!skill.in_profile && (
          <div className="skill-actions">
            {skill.choice === null && (
              <>
                {addButton}
                <button
                  className="button button--quiet button--small"
                  type="button"
                  disabled={busy}
                  aria-label={`Use ${skill.name} for this job only`}
                  onClick={() => onChoose(skill.name, 'this_job')}
                >
                  This job only
                </button>
                <button
                  className="button button--quiet button--small"
                  type="button"
                  disabled={busy}
                  aria-label={`Ignore ${skill.name}`}
                  onClick={() => onChoose(skill.name, 'ignored')}
                >
                  Ignore
                </button>
              </>
            )}
            {skill.choice === 'this_job' && (
              <>
                {addButton}
                {undoButton}
              </>
            )}
            {skill.choice === 'ignored' && undoButton}
          </div>
        )}
      </div>
    </li>
  )
}

function SkillGroup({ title, skills, ...actions }: { title: string; skills: KeywordMatch[] } & Actions) {
  if (skills.length === 0) return null
  // What is missing comes first, because that is the part to act on. The sort keeps the
  // most-mentioned skills first within each half. Deciding about a skill does not move it,
  // so the list stays put while you work down it.
  const ordered = [...skills].sort((a, b) => Number(a.in_profile) - Number(b.in_profile))
  return (
    <section className="skill-group" aria-label={title}>
      <h2 className="section-title">{title}</h2>
      <ul className="skill-list">
        {ordered.map((skill) => (
          <SkillRow key={skill.name} skill={skill} {...actions} />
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
  const { profileEditing, reloadProfile } = useAppContext()
  // Deciding about a skill: a request under way, what went wrong, what just happened, and which skill
  // the user is being asked to confirm adding to their profile.
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState<string>()
  const [notice, setNotice] = useState<string>()
  const [confirming, setConfirming] = useState<string | null>(null)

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

  /** Send one decision to the server and show the new analysis it sends back. */
  const decide = async (send: () => Promise<JobAnalysis>, done?: string, afterwards?: () => void) => {
    setBusy(true)
    setActionError(undefined)
    setNotice(undefined)
    try {
      const analysis = await send()
      setState((current) => (current.status === 'ready' ? { ...current, analysis } : current))
      setNotice(done)
      afterwards?.()
    } catch (failure) {
      setActionError(describeError(failure))
    } finally {
      setBusy(false)
    }
  }

  const choose = (skill: string, choice: SkillChoice | null) => void decide(() => chooseForSkill(jobId, skill, choice))

  const addToProfile = (skill: string) => {
    setConfirming(null)
    void decide(
      () => addSkillToProfile(jobId, skill),
      `Added ${skill} to your profile, under “Other skills”. You can move or remove it on the Profile screen.`,
      // The Profile screen keeps its own copy of the profile, so tell it to fetch the new one.
      reloadProfile,
    )
  }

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
  const actions = { busy, canAddToProfile: !profileEditing, onChoose: choose, onAdd: setConfirming }
  const addedForJob = analysis.keywords.filter((skill) => skill.choice === 'this_job').length
  const hasGaps = analysis.keywords.some((skill) => !skill.in_profile)

  return (
    <article className="sheet">
      {header}

      <div className="screen-actions">
        <Link className="button" to={`/jobs/${job.id}/tailored`}>
          Tailor my resume
        </Link>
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
              {addedForJob === 0
                ? `Your profile shows ${analysis.matched_count} of the ${analysis.total_count} skills this job asks for.`
                : `Your profile and the skills you added for this job cover ${analysis.matched_count} of the ${analysis.total_count} skills this job asks for.`}{' '}
              Required skills count double.
            </p>
          </section>
          {notice && (
            <div className="notice notice--ok" role="status">
              <Icon name="check" />
              <div className="notice-body">
                <p>{notice}</p>
              </div>
            </div>
          )}
          {actionError && (
            <div className="notice notice--error" role="alert">
              <Icon name="error" />
              <div className="notice-body">
                <p>{actionError}</p>
              </div>
            </div>
          )}
          {hasGaps && (
            <p className="fine-print">
              For each skill you don’t have yet, choose what Jobviously may do. Only add skills you really have: they can
              appear on your resume.
              {profileEditing && ' Save or cancel your unsaved changes on the Profile screen before adding skills to your profile.'}
            </p>
          )}
          <SkillGroup title="Required skills" skills={required} {...actions} />
          <SkillGroup title="Preferred skills" skills={preferred} {...actions} />
          <p className="fine-print">
            Skills are matched by name from a built-in list, so a skill the job describes in other words may not appear here.
          </p>
        </>
      )}

      {confirming && (
        <ConfirmDialog
          title={`Add ${confirming} to your profile?`}
          message="Only add skills you really have. Jobviously can put this skill on your resumes for this and other jobs. You can remove it later on the Profile screen."
          keepLabel="Cancel"
          confirmLabel="Add to profile"
          onKeep={() => setConfirming(null)}
          onConfirm={() => addToProfile(confirming)}
        />
      )}
    </article>
  )
}