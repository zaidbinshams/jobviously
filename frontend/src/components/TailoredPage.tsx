import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { ApiError } from '../api/client.ts'
import { describeError } from '../api/errors.ts'
import {
  deleteTailoring,
  downloadResumeLatex,
  downloadResumePdf,
  getJob,
  getTailoring,
  getTailoringVersion,
  listTailorings,
  tailorJob,
} from '../api/jobs.ts'
import type {
  Job,
  LayoutChoice,
  TailoredBullet,
  TailoredEntry,
  TailoredResume,
  Tailoring,
  TailoringSummary,
} from '../api/types.ts'
import { formatDateTime } from '../lib/dates.ts'
import { fitNotice } from '../lib/fitNotice.ts'
import { saveFile } from '../lib/saveFile.ts'
import { differences, summaryText, versionSummary } from '../lib/tailoredSummary.ts'
import { diffWords } from '../lib/wordDiff.ts'
import Icon from './Icon.tsx'
import LayoutPicker from './LayoutPicker.tsx'

type State =
  | { status: 'loading' }
  | { status: 'failed'; message: string }
  // `tailoring` is the version on screen. `versions` lists every saved version, newest first.
  | { status: 'ready'; job: Job; tailoring: Tailoring | null; versions: TailoringSummary[] }

// `moved_from` is where the role is saved in the profile, so the note says where it went.
const MOVED_NOTE = {
  experience: 'Moved down to Additional experience',
  additional_experience: 'Moved up from Additional experience',
} as const

const REORDERED_NOTE = 'Placed in a different order than in your profile'

/** A reworded bullet with the changes marked: what the AI put in, and what it took out. */
function Marked({ bullet }: { bullet: TailoredBullet }) {
  return (
    <p>
      {diffWords(bullet.original, bullet.text).map((part, index) =>
        part.kind === 'same' ? (
          <span key={index}>{part.text}</span>
        ) : part.kind === 'added' ? (
          <ins className="diff-added" key={index}>
            <span className="visually-hidden"> [added: </span>
            {part.text}
            <span className="visually-hidden">]</span>
          </ins>
        ) : (
          <del className="diff-removed" key={index}>
            <span className="visually-hidden"> [removed: </span>
            {part.text}
            <span className="visually-hidden">]</span>
          </del>
        ),
      )}
    </p>
  )
}

function Bullet({ bullet, highlight }: { bullet: TailoredBullet; highlight: boolean }) {
  return (
    <li className="tailored-bullet" data-changed={bullet.changed}>
      {bullet.changed && highlight ? <Marked bullet={bullet} /> : <p>{bullet.text}</p>}
      {bullet.changed && (
        <>
          <p className="tailored-note">
            <strong>Reworded.</strong> {bullet.reason || 'No reason was given.'}
          </p>
          <p className="tailored-note">Your profile says: {bullet.original}</p>
        </>
      )}
    </li>
  )
}

function Entry({ entry, highlight }: { entry: TailoredEntry; highlight: boolean }) {
  return (
    <li className="tailored-entry">
      <p className="tailored-heading">{entry.heading}</p>
      {entry.meta && <p className="tailored-meta">{entry.meta}</p>}
      {entry.moved_from && <p className="tailored-note">{MOVED_NOTE[entry.moved_from]}</p>}
      {entry.reordered && <p className="tailored-note">{REORDERED_NOTE}</p>}
      {entry.bullets.some((bullet) => bullet.reordered) && (
        <p className="tailored-note">The bullets are in a different order than in your profile</p>
      )}
      {entry.bullets.length > 0 && (
        <ul className="tailored-bullets">
          {entry.bullets.map((bullet) => (
            <Bullet key={bullet.id} bullet={bullet} highlight={highlight} />
          ))}
        </ul>
      )}
    </li>
  )
}

function Entries({ title, entries, highlight }: { title: string; entries: TailoredEntry[]; highlight: boolean }) {
  if (entries.length === 0) return null
  return (
    <section className="tailored-section" aria-label={title}>
      <h2 className="section-title">{title}</h2>
      <ul className="tailored-list">
        {entries.map((entry) => (
          <Entry key={entry.id} entry={entry} highlight={highlight} />
        ))}
      </ul>
    </section>
  )
}

function TextList({ title, items }: { title: string; items: string[] }) {
  if (items.length === 0) return null
  return (
    <section className="tailored-section" aria-label={title}>
      <h2 className="section-title">{title}</h2>
      <ul className="tailored-bullets">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </section>
  )
}

function Skills({ resume }: { resume: TailoredResume }) {
  if (resume.skill_groups.length === 0 && resume.job_skills.length === 0) return null
  return (
    <section className="tailored-section" aria-label="Skills">
      <h2 className="section-title">Skills</h2>
      <dl className="tailored-skills">
        {resume.skill_groups.map((group) => (
          <div key={group.category}>
            <dt>{group.category}</dt>
            <dd>{group.skills.join(', ')}</dd>
          </div>
        ))}
        {resume.job_skills.length > 0 && (
          <div>
            <dt>Added for this job only</dt>
            <dd>{resume.job_skills.join(', ')}</dd>
          </div>
        )}
      </dl>
    </section>
  )
}

function LeftOut({ resume }: { resume: TailoredResume }) {
  if (resume.dropped.length === 0) return null
  return (
    <section className="tailored-section" aria-label="Left out">
      <h2 className="section-title">Left out of this version</h2>
      <p className="fine-print">Still in your profile. Nothing was deleted.</p>
      <ul className="tailored-bullets">
        {resume.dropped.map((item) => (
          <li key={`${item.section}:${item.label}`}>
            <span className="tailored-note">{item.section}:</span> {item.label}
          </li>
        ))}
      </ul>
    </section>
  )
}

function Rejected({ resume }: { resume: TailoredResume }) {
  if (resume.rejected.length === 0) return null
  return (
    <section className="tailored-section" aria-label="Rejected rewordings">
      <h2 className="section-title">Rewordings Jobviously refused</h2>
      <p className="fine-print">
        The AI tried to add something that your profile does not say, so your original wording is used instead.
      </p>
      <ul className="tailored-list">
        {resume.rejected.map((item) => (
          <li className="tailored-entry" key={`${item.entry}:${item.original}`}>
            <p className="tailored-meta">{item.entry}</p>
            <p>Kept: {item.original}</p>
            <p className="tailored-note">The AI proposed: {item.proposed}</p>
            <ul className="tailored-reasons">
              {item.problems.map((problem) => (
                <li key={problem}>It {problem}.</li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
    </section>
  )
}

function Result({ resume }: { resume: TailoredResume }) {
  // Whether reworded bullets show what changed, word by word.
  const [highlight, setHighlight] = useState(true)
  const found = differences(resume)
  const changed = found.reworded
  const summary = summaryText(found)

  return (
    <>
      <div className={changed === 0 ? 'notice notice--ok' : 'notice notice--warn'}>
        <Icon name={changed === 0 ? 'check' : 'warning'} />
        <div className="notice-body">
          <p>
            {changed === 0
              ? 'No bullet was reworded. Everything below is copied from your profile.'
              : `${changed} ${changed === 1 ? 'bullet was' : 'bullets were'} reworded by AI. Jobviously checked that each one adds no new number, name or skill, but it cannot judge meaning, so read each one next to your original.`}
          </p>
        </div>
      </div>
      {resume.warnings.length > 0 && (
        <div className="notice notice--warn" role="status">
          <Icon name="warning" />
          <div className="notice-body">
            <ul>
              {resume.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          </div>
        </div>
      )}
      {summary && <p className="tailored-summary">{summary}</p>}
      {changed > 0 && (
        <>
          <label className="layout-option">
            <input type="checkbox" checked={highlight} onChange={(event) => setHighlight(event.target.checked)} />
            <span>Highlight changes</span>
          </label>
          <p className="field-hint">
            {highlight
              ? 'Words the AI added are underlined. Words it took out are crossed out.'
              : 'Reworded bullets show only their new wording. Your original is under each one.'}
          </p>
        </>
      )}
      <Rejected resume={resume} />
      {resume.overview && <p className="tailored-overview">AI’s note, not part of the resume: {resume.overview}</p>}
      <Entries title="Experience" entries={resume.experience} highlight={highlight} />
      <Entries title="Projects" entries={resume.projects} highlight={highlight} />
      <Entries title="Leadership" entries={resume.leadership} highlight={highlight} />
      <Entries title="Additional experience" entries={resume.additional_experience} highlight={highlight} />
      <Skills resume={resume} />
      <TextList title="Achievements" items={resume.achievements} />
      <TextList title="Certifications" items={resume.certifications} />
      <LeftOut resume={resume} />
    </>
  )
}

/** How many versions of one job the server keeps. Saving another removes the oldest. */
const KEPT_VERSIONS = 10

type VersionsProps = {
  versions: TailoringSummary[]
  /** The version on screen, if any. */
  currentId: string | null
  busy: boolean
  error: string | undefined
  confirming: boolean
  onOpen: (id: string) => void
  onAskDelete: () => void
  onCancelDelete: () => void
  onDelete: () => void
}

/** The saved versions of this job: open one, or delete the one on screen. */
function Versions({ versions, currentId, busy, error, confirming, onOpen, onAskDelete, onCancelDelete, onDelete }: VersionsProps) {
  const current = versions.find((version) => version.id === currentId)
  return (
    <section className="tailored-section" aria-label="Versions">
      <h2 className="section-title">Versions</h2>
      <p className="fine-print">
        Each time you tailor, the result is saved as a new version. Jobviously keeps the latest {KEPT_VERSIONS}.
      </p>
      <ul className="version-list">
        {versions.map((version, index) => (
          <li key={version.id}>
            <button
              className="version-button"
              type="button"
              aria-pressed={version.id === currentId}
              disabled={busy}
              onClick={() => onOpen(version.id)}
            >
              <span className="version-when">
                {formatDateTime(version.created_at)}
                {index === 0 && ' (latest)'}
              </span>
              <span className="version-note">
                {version.bullets_reworded === 0
                  ? 'No bullets reworded'
                  : `${version.bullets_reworded} ${version.bullets_reworded === 1 ? 'bullet' : 'bullets'} reworded`}
              </span>
            </button>
          </li>
        ))}
      </ul>
      {current &&
        (confirming ? (
          <div className="notice notice--warn" role="alert">
            <Icon name="warning" />
            <div className="notice-body">
              <p>Delete the version from {formatDateTime(current.created_at)}? This cannot be undone.</p>
              <div className="screen-actions">
                <button className="button" type="button" disabled={busy} onClick={onDelete}>
                  {busy ? 'Deleting…' : 'Yes, delete it'}
                </button>
                <button className="button button--quiet" type="button" disabled={busy} onClick={onCancelDelete}>
                  Keep it
                </button>
              </div>
            </div>
          </div>
        ) : (
          <div className="screen-actions">
            <button className="button button--quiet" type="button" disabled={busy} onClick={onAskDelete}>
              Delete this version
            </button>
          </div>
        ))}
      {error && (
        <div className="notice notice--error" role="alert">
          <Icon name="error" />
          <div className="notice-body">
            <p>{error}</p>
          </div>
        </div>
      )}
    </section>
  )
}

/** After this long, tell the user why it is still going. Gemini sometimes needs a few tries. */
const SLOW_AFTER_MS = 15_000

function Working() {
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    const timer = window.setTimeout(() => setSlow(true), SLOW_AFTER_MS)
    return () => window.clearTimeout(timer)
  }, [])

  return (
    <div className="working" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      <div>
        <p className="working-title">Tailoring your resume…</p>
        <p className="working-note">
          {slow
            ? 'Still working. The AI service sometimes needs a few tries, so this can take up to a minute.'
            : 'This usually takes 10 to 20 seconds.'}
        </p>
      </div>
    </div>
  )
}

/** The tailored resume of one job, shown as plain text. */
export default function TailoredPage() {
  const { jobId = '' } = useParams()
  return <Tailored key={jobId} jobId={jobId} />
}

/** What came back with the last PDF: how long it is, what was tightened, how many lines were over, and whether fitting was on. */
type Built = { pages: number; fitChanges: string[]; overflowLines: number | null; fit: boolean }

/** What happened when the PDF was built: whether it fits on one page, and what was tightened to get it there. */
function FitMessage({ built }: { built: Built }) {
  const notice = fitNotice(built, built.fit)
  return (
    <div className={notice.ok ? 'notice notice--ok' : 'notice notice--warn'} role="status">
      <Icon name={notice.ok ? 'check' : 'warning'} />
      <div className="notice-body">
        <p>{notice.message}</p>
        {notice.detail && <p>{notice.detail}</p>}
      </div>
    </div>
  )
}

function Tailored({ jobId }: { jobId: string }) {
  const [state, setState] = useState<State>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)
  const [working, setWorking] = useState(false)
  const [tailorError, setTailorError] = useState<string>()
  const [needsProfile, setNeedsProfile] = useState(false)
  // Downloading the PDF or the LaTeX: which one is being made, what went wrong, and how long the last PDF was.
  const [making, setMaking] = useState<'pdf' | 'tex' | null>(null)
  const [downloadError, setDownloadError] = useState<string>()
  const [built, setBuilt] = useState<Built | null>(null)
  // Which layout the downloads use: Jobviously's own unless the user picks the one they uploaded.
  const [layout, setLayout] = useState<LayoutChoice>('classic')
  // Whether a resume that is too long is tightened (spacing only, never the words) until it fits on one page.
  const [fit, setFit] = useState(true)
  // Opening or deleting a saved version: whether it is under way, what went wrong, and whether a delete awaits a yes.
  const [versionBusy, setVersionBusy] = useState(false)
  const [versionError, setVersionError] = useState<string>()
  const [confirmDelete, setConfirmDelete] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    const requests = [getJob(jobId, signal), getTailoring(jobId, signal), listTailorings(jobId, signal)] as const
    Promise.allSettled(requests).then(([job, tailoring, listed]) => {
      if (signal.aborted) return
      // The list of versions is a convenience: without it the page still shows the latest result.
      const versions = listed.status === 'fulfilled' ? listed.value : []
      if (job.status === 'rejected') {
        setState({ status: 'failed', message: describeError(job.reason) })
      } else if (tailoring.status === 'fulfilled') {
        setState({ status: 'ready', job: job.value, tailoring: tailoring.value, versions })
      } else if (tailoring.reason instanceof ApiError && tailoring.reason.status === 404) {
        setState({ status: 'ready', job: job.value, tailoring: null, versions }) // the job exists; nothing tailored yet
      } else {
        setState({ status: 'failed', message: describeError(tailoring.reason) })
      }
    })
    return () => controller.abort()
  }, [jobId, attempt])

  const tailor = async () => {
    setWorking(true)
    setTailorError(undefined)
    setNeedsProfile(false)
    try {
      const tailoring = await tailorJob(jobId)
      // The server's list knows which old version dropped out. If it cannot be read, add the new one to what is shown.
      const listed = await listTailorings(jobId).catch(() => null)
      setState((current) =>
        current.status === 'ready'
          ? { ...current, tailoring, versions: listed ?? [versionSummary(tailoring), ...current.versions] }
          : current,
      )
      setBuilt(null) // what was said about the last PDF belongs to the version that was on screen
      setConfirmDelete(false)
      setVersionError(undefined)
    } catch (failure) {
      setTailorError(describeError(failure))
      setNeedsProfile(failure instanceof ApiError && failure.status === 409)
    } finally {
      setWorking(false)
    }
  }

  // Downloads name the version only when it is not the latest, so the latest keeps its plain address.
  const shown = state.status === 'ready' ? state : null
  const latestId = shown?.versions[0]?.id
  const olderVersionId = shown?.tailoring && latestId && shown.tailoring.id !== latestId ? shown.tailoring.id : undefined

  const openVersion = async (tailoringId: string) => {
    setVersionBusy(true)
    setVersionError(undefined)
    setConfirmDelete(false)
    try {
      const opened = await getTailoringVersion(jobId, tailoringId)
      setState((current) => (current.status === 'ready' ? { ...current, tailoring: opened } : current))
      setBuilt(null)
    } catch (failure) {
      setVersionError(describeError(failure))
    } finally {
      setVersionBusy(false)
    }
  }

  const deleteVersion = async () => {
    if (state.status !== 'ready' || !state.tailoring) return
    const doomed = state.tailoring.id
    const remaining = state.versions.filter((version) => version.id !== doomed)
    setVersionBusy(true)
    setVersionError(undefined)
    try {
      await deleteTailoring(jobId, doomed)
      setConfirmDelete(false)
      setBuilt(null)
      // It is gone. Show the newest of the others, if it can be opened; if not, the list still offers each one.
      setState((current) => (current.status === 'ready' ? { ...current, tailoring: null, versions: remaining } : current))
      if (remaining.length > 0) {
        const next = await getTailoringVersion(jobId, remaining[0].id)
        setState((current) => (current.status === 'ready' ? { ...current, tailoring: next } : current))
      }
    } catch (failure) {
      setVersionError(describeError(failure))
    } finally {
      setVersionBusy(false)
    }
  }

  const download = async (kind: 'pdf' | 'tex') => {
    setMaking(kind)
    setDownloadError(undefined)
    try {
      const file =
        kind === 'pdf'
          ? await downloadResumePdf(jobId, layout, fit, olderVersionId)
          : await downloadResumeLatex(jobId, layout, fit, olderVersionId)
      saveFile(file, kind === 'pdf' ? 'resume.pdf' : 'resume.tex')
      if (kind === 'pdf' && file.pages !== null) {
        setBuilt({ pages: file.pages, fitChanges: file.fitChanges, overflowLines: file.overflowLines, fit })
      }
    } catch (failure) {
      setDownloadError(describeError(failure))
    } finally {
      setMaking(null)
    }
  }

  if (state.status === 'loading') {
    return (
      <article className="sheet">
        <p className="sheet-lead">Opening your tailored resume…</p>
      </article>
    )
  }

  if (state.status === 'failed') {
    return (
      <article className="sheet">
        <h1 className="sheet-title">Couldn’t open this page</h1>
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

  const { job, tailoring, versions } = state
  const olderMade = olderVersionId && tailoring ? formatDateTime(tailoring.created_at) : null
  return (
    <article className="sheet">
      <p className="crumb">
        <Link to={`/jobs/${job.id}`}>Back to {job.title}</Link>
      </p>
      <h1 className="sheet-title">Resume for {job.title}</h1>
      {job.company && <p className="sheet-lead">{job.company}</p>}

      {working ? (
        <Working />
      ) : (
        <>
          {tailorError && (
            <div className="notice notice--error" role="alert">
              <Icon name="error" />
              <div className="notice-body">
                <p>{tailorError}</p>
              </div>
            </div>
          )}
          <div className="screen-actions">
            <button className="button" type="button" onClick={() => void tailor()}>
              {tailoring ? 'Tailor again' : 'Tailor my resume'}
            </button>
            {needsProfile && (
              <Link className="button button--quiet" to="/profile">
                Go to your profile
              </Link>
            )}
          </div>
          {tailoring ? (
            <p className="fine-print">Tailoring again saves a new version. Your earlier versions are kept.</p>
          ) : (
            <p className="fine-print">
              The AI picks and orders what is already in your profile for this job, and may reword some bullets. It cannot
              add anything that is not in your profile. You review the result here, as plain text, before anything else is
              made from it.
            </p>
          )}
        </>
      )}

      {!working && versions.length > 0 && (tailoring === null || versions.length > 1) && (
        <Versions
          versions={versions}
          currentId={tailoring?.id ?? null}
          busy={versionBusy}
          error={versionError}
          confirming={confirmDelete}
          onOpen={(id) => void openVersion(id)}
          onAskDelete={() => setConfirmDelete(true)}
          onCancelDelete={() => setConfirmDelete(false)}
          onDelete={() => void deleteVersion()}
        />
      )}
      {olderMade && !working && (
        <div className="notice notice--warn" role="status">
          <Icon name="warning" />
          <div className="notice-body">
            <p>
              This is an older version, made on {olderMade}. The downloads below use this version, not the latest one.
            </p>
          </div>
        </div>
      )}

      {tailoring && !working && (
        <section className="tailored-section" aria-label="Download">
          <h2 className="section-title">Download</h2>
          <LayoutPicker
            choice={layout}
            onChoice={(choice) => {
              setLayout(choice)
              setBuilt(null) // what was said about the last PDF belongs to the PDF made in the other layout
            }}
          />
          <label className="layout-option">
            <input
              type="checkbox"
              checked={fit}
              onChange={(event) => {
                setFit(event.target.checked)
                setBuilt(null)
              }}
            />
            <span>Fit to one page</span>
          </label>
          <p className="field-hint">
            If the resume is too long, Jobviously tightens the spacing a little until it fits. It never changes your
            words.
          </p>
          <div className="screen-actions">
            <button className="button" type="button" disabled={making !== null} onClick={() => void download('pdf')}>
              {making === 'pdf' ? 'Building the PDF…' : 'Download PDF'}
            </button>
            <button className="button button--quiet" type="button" disabled={making !== null} onClick={() => void download('tex')}>
              Download LaTeX
            </button>
          </div>
          {downloadError && (
            <div className="notice notice--error" role="alert">
              <Icon name="error" />
              <div className="notice-body">
                <p>{downloadError}</p>
              </div>
            </div>
          )}
          {built !== null && <FitMessage built={built} />}
        </section>
      )}
      {tailoring && !working && <Result resume={tailoring.resume} />}
    </article>
  )
}