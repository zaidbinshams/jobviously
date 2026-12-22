import { useEffect, useRef, useState } from 'react'
import { describeError } from '../api/errors.ts'
import { downloadLayoutPreview, getLayout, removeLayout, uploadLayout } from '../api/layout.ts'
import type { CustomLayout, LayoutChoice } from '../api/types.ts'
import { LAYOUT_FILE_ACCEPT, validateLayoutFile } from '../lib/layoutFile.ts'
import { saveFile } from '../lib/saveFile.ts'
import Icon from './Icon.tsx'

type Props = {
  choice: LayoutChoice
  onChoice: (choice: LayoutChoice) => void
}

type Status = { state: 'loading' } | { state: 'failed'; message: string } | { state: 'ready'; custom: CustomLayout | null }

/** After this long, say why it is taking a while: the AI reads the file and the PDF is built to check it. */
const SLOW_AFTER_MS = 8000

/** Choose which layout the resume is made in: Jobviously's own, or one uploaded as a LaTeX file. */
export default function LayoutPicker({ choice, onChoice }: Props) {
  const [status, setStatus] = useState<Status>({ state: 'loading' })
  const [busy, setBusy] = useState<'upload' | 'preview' | 'remove' | null>(null)
  const [slow, setSlow] = useState(false)
  const [error, setError] = useState<string>()
  const controller = useRef<AbortController | null>(null)

  useEffect(() => {
    const load = new AbortController()
    getLayout(load.signal).then(
      ({ custom }) => setStatus({ state: 'ready', custom }),
      (failure) => {
        if (!load.signal.aborted) setStatus({ state: 'failed', message: describeError(failure) })
      },
    )
    return () => {
      load.abort()
      controller.current?.abort() // stop waiting for an upload if the page is left
    }
  }, [])

  useEffect(() => {
    if (busy !== 'upload') return
    const timer = setTimeout(() => setSlow(true), SLOW_AFTER_MS)
    return () => {
      clearTimeout(timer)
      setSlow(false)
    }
  }, [busy])

  const custom = status.state === 'ready' ? status.custom : null

  const choose = async (file: File) => {
    const problem = validateLayoutFile(file)
    if (problem) {
      setError(problem)
      return
    }
    setError(undefined)
    setBusy('upload')
    controller.current = new AbortController()
    const { signal } = controller.current
    try {
      const uploaded = await uploadLayout(file, signal)
      if (signal.aborted) return
      setStatus({ state: 'ready', custom: uploaded })
      onChoice('mine')
    } catch (failure) {
      if (!signal.aborted) setError(describeError(failure))
    } finally {
      if (!signal.aborted) setBusy(null)
    }
  }

  const remove = async () => {
    setError(undefined)
    setBusy('remove')
    try {
      await removeLayout()
      setStatus({ state: 'ready', custom: null })
      if (choice === 'mine') onChoice('classic')
    } catch (failure) {
      setError(describeError(failure))
    } finally {
      setBusy(null)
    }
  }

  const preview = async () => {
    setError(undefined)
    setBusy('preview')
    try {
      saveFile(await downloadLayoutPreview(), 'layout preview.pdf')
    } catch (failure) {
      setError(describeError(failure))
    } finally {
      setBusy(null)
    }
  }

  return (
    <fieldset className="layout-choice">
      <legend>Layout</legend>
      <label className="layout-option">
        <input type="radio" name="layout" checked={choice === 'classic'} onChange={() => onChoice('classic')} />
        <span>Jobviously’s layout</span>
      </label>
      <label className="layout-option">
        <input type="radio" name="layout" checked={choice === 'mine'} disabled={!custom} onChange={() => onChoice('mine')} />
        <span>{custom ? `My layout (${custom.name})` : 'My layout (upload a .tex file first)'}</span>
      </label>

      {status.state === 'failed' && (
        <p className="field-error" role="alert">
          Couldn’t check for your uploaded layout. {status.message}
        </p>
      )}

      {custom && (
        <div className="layout-details">
          <p className="fine-print">
            Your whole profile takes {custom.pages} {custom.pages === 1 ? 'page' : 'pages'} in this layout. A tailored
            resume has less in it.
          </p>
          {custom.left_out.length > 0 && (
            <div className="notice notice--warn">
              <Icon name="warning" />
              <div className="notice-body">
                <p>
                  Your layout has no place for: {custom.left_out.join(', ')}. They will not appear in the PDF. To include
                  them, add a section for them to your .tex file and upload it again.
                </p>
              </div>
            </div>
          )}
          {custom.notes.length > 0 && (
            <ul className="layout-notes">
              {custom.notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="file-pick">
        <label className="button button--quiet button--small">
          <input
            className="visually-hidden"
            type="file"
            accept={LAYOUT_FILE_ACCEPT}
            disabled={busy !== null}
            onChange={(event) => {
              const file = event.target.files?.[0]
              // Clear the input so choosing the same file again still counts as a change.
              event.target.value = ''
              if (file) void choose(file)
            }}
          />
          {busy === 'upload' ? 'Reading your file…' : custom ? 'Replace my layout' : 'Upload my .tex file'}
        </label>
        {custom && (
          <>
            <button className="button button--quiet button--small" type="button" disabled={busy !== null} onClick={() => void preview()}>
              {busy === 'preview' ? 'Building the preview…' : 'Download a preview'}
            </button>
            <button className="button button--quiet button--small" type="button" disabled={busy !== null} onClick={() => void remove()}>
              Remove my layout
            </button>
          </>
        )}
      </div>
      {busy === null && (
        <p className="field-hint">
          {custom
            ? 'The preview is your profile in your layout. Compare it with your original resume. '
            : 'Upload the LaTeX source of your own resume (a .tex file). '}
          Uploading sends the file once to Gemini (Google’s AI), which makes a template from it. Jobviously then checks the
          template with your profile.
        </p>
      )}
      {busy === 'upload' && (
        <p className="field-hint" role="status">
          {slow
            ? 'Still working. The AI reads your file and a PDF is built to check it, so this can take up to a minute.'
            : 'Reading your layout. This usually takes under 30 seconds.'}
        </p>
      )}
      {error && (
        <p className="field-error" role="alert">
          {error}
        </p>
      )}
    </fieldset>
  )
}