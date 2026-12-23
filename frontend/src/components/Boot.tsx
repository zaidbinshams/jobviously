import { Fragment, useEffect, useState, type ReactNode } from 'react'
import { prepareData, startBackupSync, timing, type StartResult } from '../lib/backupSync.ts'
import { formatDate } from '../lib/dates.ts'
import Icon from './Icon.tsx'

type State = { status: 'starting' } | { status: 'ready'; restored: StartResult['restored'] }

/**
 * Wraps the whole app. It first checks that the server still has this browser's data (and puts the browser's
 * saved copy back if it does not), then shows the app. If the server is slow to answer, it shows the app
 * anyway after a while, so a sleeping free server never leaves a blank page. The check keeps going in the
 * background: if the copy is put back after the app is already showing, the app is rebuilt so it shows the data.
 */
export default function Boot({ children }: { children: ReactNode }) {
  const [state, setState] = useState<State>({ status: 'starting' })
  const [dismissed, setDismissed] = useState(false)
  const [round, setRound] = useState(0)

  useEffect(() => {
    let live = true
    let appShown = false
    const giveUp = setTimeout(() => {
      if (!live) return
      appShown = true
      setState({ status: 'ready', restored: null })
    }, timing.startTimeoutMs)
    void prepareData().then((result) => {
      clearTimeout(giveUp)
      if (!live) return
      setState({ status: 'ready', restored: result.restored })
      // The app was already showing an empty profile: build it again so it loads the restored data.
      if (appShown && result.restored) setRound((n) => n + 1)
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
          <p>If the server was reset while you were away, your saved data is put back automatically.</p>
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
      <Fragment key={round}>{children}</Fragment>
    </>
  )
}