import { useEffect, useState, type ReactNode } from 'react'
import { prepareData, startBackupSync, START_TIMEOUT_MS, type StartResult } from '../lib/backupSync.ts'
import { formatDate } from '../lib/dates.ts'
import Icon from './Icon.tsx'

type State = { status: 'starting' } | { status: 'ready'; restored: StartResult['restored'] }

/**
 * Wraps the whole app. It first checks that the server still has this browser's data (and puts the browser's
 * saved copy back if it does not), then shows the app. If the server is slow to answer, it shows the app
 * anyway after a while, so a sleeping free server never leaves a blank page.
 */
export default function Boot({ children }: { children: ReactNode }) {
  const [state, setState] = useState<State>({ status: 'starting' })
  const [dismissed, setDismissed] = useState(false)

  useEffect(() => {
    let live = true
    const giveUp = setTimeout(() => live && setState({ status: 'ready', restored: null }), START_TIMEOUT_MS)
    void prepareData().then((result) => {
      clearTimeout(giveUp)
      if (live) setState({ status: 'ready', restored: result.restored })
    })
    const stopSync = startBackupSync()
    return () => {
      live = false
      clearTimeout(giveUp)
      stopSync()
    }
  }, [])

  if (state.status === 'starting') {
    return (
      <main className="desk">
        <article className="sheet">
          <p className="sheet-lead">Starting Jobviously…</p>
          <p>The free server sleeps when nobody is using it, so the first visit in a while can take up to a minute.</p>
        </article>
      </main>
    )
  }

  const restored = state.restored
  return (
    <>
      {restored && !dismissed && (
        <div className="restore-notice notice notice--ok" role="status">
          <Icon name="check" />
          <div className="notice-body">
            <p>
              <strong>Your data was put back.</strong> The server had been reset, so Jobviously restored your
              profile, jobs and tailored resumes from the copy this browser kept (saved{' '}
              {formatDate(restored.saved_at)}). If you had uploaded a resume layout, upload it again: layouts are
              not copied.
            </p>
            <button className="button button--quiet" type="button" onClick={() => setDismissed(true)}>
              Dismiss
            </button>
          </div>
        </div>
      )}
      {children}
    </>
  )
}