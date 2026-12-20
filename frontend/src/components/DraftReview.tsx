import type { SaveState } from '../hooks/useProfileWorkspace.ts'
import type { Profile } from '../api/types.ts'
import Icon from './Icon.tsx'
import ProfileView from './ProfileView.tsx'

type Props = {
  fileName: string
  profile: Profile
  warnings: string[]
  saveState: SaveState
  onSave: () => void
  onDiscard: () => void
}

export default function DraftReview({ fileName, profile, warnings, saveState, onSave, onDiscard }: Props) {
  const saving = saveState.status === 'saving'

  return (
    <article className="sheet">
      <h1 className="sheet-title">Check your draft</h1>
      <p className="sheet-lead">
        This is what we read from {fileName}. Nothing is saved until you choose Save profile.
      </p>

      {warnings.length > 0 && (
        <div className="notice notice--warn">
          <Icon name="warning" />
          <div className="notice-body">
            <p>These could not be matched to your resume text, so check them:</p>
            <ul>
              {warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {saveState.status === 'failed' && (
        <div className="notice notice--error" role="alert">
          <Icon name="error" />
          <div className="notice-body">
            <p>{saveState.message}</p>
          </div>
        </div>
      )}

      <div className="screen-actions">
        <button className="button" type="button" onClick={onSave} disabled={saving}>
          {saving ? 'Saving…' : 'Save profile'}
        </button>
        <button className="button button--quiet" type="button" onClick={onDiscard} disabled={saving}>
          Discard draft
        </button>
      </div>

      <ProfileView profile={profile} />
    </article>
  )
}