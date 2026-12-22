import type { SaveState } from '../hooks/useProfileWorkspace.ts'
import type { JobFileSource, Profile } from '../api/types.ts'
import Icon from './Icon.tsx'
import ProfileView from './ProfileView.tsx'

type Props = {
  fileName: string
  profile: Profile
  warnings: string[]
  /** "ocr" or "ai" when the resume was a scan or photo, so the text may have been misread. */
  readBy: JobFileSource
  saveState: SaveState
  onSave: () => void
  onDiscard: () => void
}

export default function DraftReview({ fileName, profile, warnings, readBy, saveState, onSave, onDiscard }: Props) {
  const saving = saveState.status === 'saving'

  return (
    <article className="sheet">
      <h1 className="sheet-title">Check your draft</h1>
      <p className="sheet-lead">
        This is what we read from {fileName}. Nothing is saved until you choose Save profile.
      </p>

      {(readBy === 'ocr' || readBy === 'ai') && (
        <div className="notice notice--warn" role="status">
          <Icon name="warning" />
          <div className="notice-body">
            <p>
              {readBy === 'ai'
                ? `AI read ${fileName} from a picture, and it can misread words, numbers, names and links.`
                : `${fileName} was read as a picture, which can mix up letters (an I and an l, say), drop spaces and lose links.`}{' '}
              Check every section below before you save. Links shown only as a word, such as GitHub, are not in the
              picture, so add them when you edit your profile.
            </p>
          </div>
        </div>
      )}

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