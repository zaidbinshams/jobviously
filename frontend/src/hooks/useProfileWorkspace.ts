import { useEffect, useRef, useState } from 'react'
import { describeError } from '../api/errors.ts'
import { importProfile } from '../api/imports.ts'
import { getProfile, saveProfile } from '../api/profile.ts'
import type { JobFileSource, Profile } from '../api/types.ts'
import { validateResumeFile } from '../lib/resumeFile.ts'

type LoadState = { status: 'loading' } | { status: 'failed'; message: string } | { status: 'ready' }

export type ImportState =
  | { status: 'idle' }
  /** The user asked to import a new resume while one is already saved. */
  | { status: 'choosing' }
  | { status: 'working'; fileName: string }
  | { status: 'failed'; message: string }
  | { status: 'draft'; fileName: string; profile: Profile; warnings: string[]; readBy: JobFileSource }

export type SaveState =
  | { status: 'idle' }
  | { status: 'saving' }
  | { status: 'failed'; message: string }

export type EditState =
  | { status: 'idle' }
  | { status: 'editing' }
  | { status: 'saving' }
  | { status: 'failed'; message: string }

/**
 * Everything the main screen needs: the saved profile, and the import -> review -> save flow.
 * The draft is kept apart from the saved profile until the user chooses to save it.
 */
export function useProfileWorkspace() {
  const [load, setLoad] = useState<LoadState>({ status: 'loading' })
  const [loadAttempt, setLoadAttempt] = useState(0)
  const [saved, setSaved] = useState<Profile | null>(null)
  const [importState, setImportState] = useState<ImportState>({ status: 'idle' })
  const [saveState, setSaveState] = useState<SaveState>({ status: 'idle' })
  const [editState, setEditState] = useState<EditState>({ status: 'idle' })
  const importAbort = useRef<AbortController | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    getProfile(controller.signal)
      .then((profile) => {
        setSaved(profile)
        setLoad({ status: 'ready' })
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setLoad({ status: 'failed', message: describeError(error) })
      })
    return () => controller.abort()
  }, [loadAttempt])

  // Stop waiting for an import if the page is closed or replaced.
  useEffect(() => () => importAbort.current?.abort(), [])

  const retryLoad = () => {
    setLoad({ status: 'loading' })
    setLoadAttempt((count) => count + 1)
  }

  /** Fetch the saved profile again, because a change was made to it outside the Profile screen. */
  const reloadSaved = () => {
    getProfile()
      .then(setSaved)
      // If it cannot be fetched, show the usual "couldn't load" screen rather than keep an out-of-date profile.
      .catch((error: unknown) => setLoad({ status: 'failed', message: describeError(error) }))
  }

  const startImport = (file: File) => {
    const problem = validateResumeFile(file)
    if (problem) {
      setImportState({ status: 'failed', message: problem })
      return
    }

    importAbort.current?.abort()
    const controller = new AbortController()
    importAbort.current = controller

    setImportState({ status: 'working', fileName: file.name })
    importProfile(file, controller.signal)
      .then((result) => {
        if (controller.signal.aborted) return
        setSaveState({ status: 'idle' })
        setImportState({
          status: 'draft',
          fileName: file.name,
          profile: result.profile,
          warnings: result.warnings,
          readBy: result.read_by,
        })
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setImportState({ status: 'failed', message: describeError(error) })
        }
      })
  }

  const chooseImport = () => setImportState({ status: 'choosing' })

  /** Leave the import screen or throw the draft away. The saved profile is untouched. */
  const backToProfile = () => {
    setSaveState({ status: 'idle' })
    setImportState({ status: 'idle' })
  }

  const saveDraft = () => {
    if (importState.status !== 'draft') return
    setSaveState({ status: 'saving' })
    saveProfile(importState.profile)
      .then((stored) => {
        setSaved(stored)
        setSaveState({ status: 'idle' })
        setImportState({ status: 'idle' })
      })
      .catch((error: unknown) => {
        setSaveState({ status: 'failed', message: describeError(error) })
      })
  }

  const startEdit = () => setEditState({ status: 'editing' })

  const cancelEdit = () => setEditState({ status: 'idle' })

  /** Save the edited profile. On failure the editor stays open so nothing typed is lost. */
  const saveEdits = (profile: Profile) => {
    setEditState({ status: 'saving' })
    saveProfile(profile)
      .then((stored) => {
        setSaved(stored)
        setEditState({ status: 'idle' })
      })
      .catch((error: unknown) => {
        setEditState({ status: 'failed', message: describeError(error) })
      })
  }

  return {
    load,
    retryLoad,
    reloadSaved,
    saved,
    importState,
    saveState,
    editState,
    startImport,
    chooseImport,
    backToProfile,
    saveDraft,
    startEdit,
    cancelEdit,
    saveEdits,
  }
}

export type Workspace = ReturnType<typeof useProfileWorkspace>