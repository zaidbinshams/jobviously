import { Link, NavLink, Outlet, useLocation } from 'react-router'
import type { AppContext } from './appContext.ts'
import DraftReview from './components/DraftReview.tsx'
import ImportPanel from './components/ImportPanel.tsx'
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
        readBy={importState.readBy}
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

export default function App() {
  const { status, recheck } = useApiHealth()
  const workspace = useProfileWorkspace()
  const onProfile = useLocation().pathname.startsWith('/profile')

  return (
    <>
      <header className="app-header">
        <Link className="wordmark" to="/">
          Jobviously
        </Link>
        <nav className="main-nav" aria-label="Main">
          <NavLink to="/profile">Profile</NavLink>
          <NavLink to="/jobs">Jobs</NavLink>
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
              The server is not answering. If nobody has used Jobviously for a while, it may still be waking up,
              which can take up to a minute. Wait a moment, then check again.
            </p>
            <button className="button" type="button" onClick={recheck}>
              Check again
            </button>
          </div>
        )}
        {/* The profile screen stays mounted and is only hidden while another page is open, so a
            half-edited profile or an unsaved import draft is still there when you come back. */}
        <div hidden={!onProfile}>
          <Screen workspace={workspace} />
        </div>
        <Outlet
          context={
            {
              profileEditing: workspace.editState.status !== 'idle' || workspace.importState.status === 'draft',
              reloadProfile: workspace.reloadSaved,
            } satisfies AppContext
          }
        />
      </main>

      <footer className="app-footer">
        <Link to="/privacy">Privacy and your data</Link>
      </footer>
    </>
  )
}