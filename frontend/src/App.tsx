import { useState } from 'react'
import DraftReview from './components/DraftReview.tsx'
import ImportPanel from './components/ImportPanel.tsx'
import JobsScreen from './components/JobsScreen.tsx'
import ProfileEditor from './components/ProfileEditor.tsx'
import ProfileView from './components/ProfileView.tsx'
import { useApiHealth } from './hooks/useApiHealth.ts'
import { useProfileWorkspace, type Workspace } from './hooks/useProfileWorkspace.ts'

const STATUS_TEXT = {
  checking: 'Checking the server…',
  connected: 'Connected to the server',
  unreachable: "Can't reach the server",
} as const

function Screen({ workspace }: { workspace: Workspace }) {
  const { load, saved, importState, saveState, editState } = workspace

  if (load.status === 'loading') {
    return (
      <article className="sheet">
        <p className="sheet-lead">Loading your profile…</p>
      </article>
    )
  }

  if (load.status === 'failed') {
    return (
      <article className="sheet">
        <h1 className="sheet-title">Couldn’t load your profile</h1>
        <p className="sheet-lead">{load.message}</p>
        <div className="screen-actions">
          <button className="button" type="button" onClick={workspace.retryLoad}>
            Try again
          </button>
        </div>
      </article>
    )
  }

  if (importState.status === 'draft') {
    return (
      <DraftReview
        fileName={importState.fileName}
        profile={importState.profile}
        warnings={importState.warnings}
        saveState={saveState}
        onSave={workspace.saveDraft}
        onDiscard={workspace.backToProfile}
      />
    )
  }

  if (saved === null || importState.status !== 'idle') {
    return (
      <ImportPanel
        variant={saved === null ? 'first' : 'replace'}
        workingOn={importState.status === 'working' ? importState.fileName : undefined}
        error={importState.status === 'failed' ? importState.message : undefined}
        onFile={workspace.startImport}
        onCancel={saved === null ? undefined : workspace.backToProfile}
      />
    )
  }

  if (editState.status !== 'idle') {
    return (
      <article className="sheet">
        <h1 className="sheet-title">Edit your profile</h1>
        <p className="sheet-lead">Changes are saved only when you choose Save changes.</p>
        <ProfileEditor
          initial={saved}
          saving={editState.status === 'saving'}
          error={editState.status === 'failed' ? editState.message : undefined}
          onSave={workspace.saveEdits}
          onCancel={workspace.cancelEdit}
        />
      </article>
    )
  }

  return (
    <article className="sheet">
      <h1 className="sheet-title">Your profile</h1>
      <p className="sheet-lead">
        Every resume Jobviously makes is built only from what is saved here.
      </p>
      <div className="screen-actions">
        <button className="button" type="button" onClick={workspace.startEdit}>
          Edit profile
        </button>
        <button className="button button--quiet" type="button" onClick={workspace.chooseImport}>
          Import a different resume
        </button>
      </div>
      <ProfileView profile={saved} />
    </article>
  )
}

type View = 'profile' | 'jobs'

const VIEWS: { id: View; label: string }[] = [
  { id: 'profile', label: 'Profile' },
  { id: 'jobs', label: 'Jobs' },
]

export default function App() {
  const { status, recheck } = useApiHealth()
  const workspace = useProfileWorkspace()
  const [view, setView] = useState<View>('profile')

  return (
    <>
      <header className="app-header">
        <a className="wordmark" href="/">
          Jobviously
        </a>
        <nav className="main-nav" aria-label="Main">
          {VIEWS.map((item) => (
            <button
              key={item.id}
              type="button"
              aria-current={view === item.id ? 'page' : undefined}
              onClick={() => setView(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>
        <p className="status-line" role="status" data-state={status}>
          <span className="status-dot" aria-hidden="true" />
          {STATUS_TEXT[status]}
        </p>
      </header>

      <main className="desk">
        {status === 'unreachable' && (
          <div className="banner">
            <p className="banner-text">
              Start it from the backend folder with <code>uvicorn app.main:app --reload</code>, then
              check again.
            </p>
            <button className="button" type="button" onClick={recheck}>
              Check again
            </button>
          </div>
        )}
        {/* Both screens stay mounted and one is hidden, so switching tabs never loses
            what you were typing or a draft you had not saved yet. */}
        <div hidden={view !== 'profile'}>
          <Screen workspace={workspace} />
        </div>
        <div hidden={view !== 'jobs'}>
          <JobsScreen />
        </div>
      </main>
    </>
  )
}