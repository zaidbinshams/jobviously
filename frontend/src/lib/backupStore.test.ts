import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { Backup } from '../api/types.ts'
import { clearBackup, loadBackup, saveBackup } from './backupStore.ts'

const backup = (title: string): Backup => ({
  version: 1,
  saved_at: '2026-12-23T05:00:00Z',
  profile: null,
  jobs: [
    {
      id: 'abc123456789',
      title,
      company: '',
      text: 'x'.repeat(40),
      created_at: '2026-12-22T05:00:00Z',
      updated_at: '2026-12-22T05:00:00Z',
      skill_choices: {},
      tailorings: [],
    },
  ],
})

describe('the browser’s saved copy', () => {
  beforeEach(async () => {
    await clearBackup()
  })

  it('gives back what was saved, for the same session', async () => {
    expect(await saveBackup('session-aaaa', backup('Backend'))).toBe(true)

    expect(await loadBackup('session-aaaa')).toEqual(backup('Backend'))
  })

  it('has nothing before anything was saved', async () => {
    expect(await loadBackup('session-aaaa')).toBeNull()
  })

  it('keeps only the latest copy', async () => {
    await saveBackup('session-aaaa', backup('First'))
    await saveBackup('session-aaaa', backup('Second'))

    expect((await loadBackup('session-aaaa'))?.jobs[0].title).toBe('Second')
  })

  it('never hands a copy to a different session id', async () => {
    await saveBackup('session-aaaa', backup('Mine'))

    expect(await loadBackup('session-bbbb')).toBeNull()
  })

  it('forgets the copy when cleared', async () => {
    await saveBackup('session-aaaa', backup('Mine'))

    await clearBackup()

    expect(await loadBackup('session-aaaa')).toBeNull()
  })

  it('does nothing, and does not throw, when the browser has no IndexedDB', async () => {
    vi.stubGlobal('indexedDB', undefined)

    expect(await saveBackup('session-aaaa', backup('Mine'))).toBe(false)
    expect(await loadBackup('session-aaaa')).toBeNull()
    await expect(clearBackup()).resolves.toBeUndefined()
  })
})