import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import { getSessionId } from '../api/session.ts'
import type { Backup } from '../api/types.ts'
import { clearBackup, saveBackup } from '../lib/backupStore.ts'
import { resetStartForTests } from '../lib/backupSync.ts'
import { jsonResponse, mockApi, sampleProfile } from '../test/mockApi.ts'
import Boot from './Boot.tsx'

const EMPTY: Backup = { version: 1, saved_at: '2026-12-23T05:00:00Z', profile: null, jobs: [] }
const WITH_DATA: Backup = { ...EMPTY, profile: sampleProfile }

describe('opening the app', () => {
  beforeEach(async () => {
    localStorage.clear()
    resetStartForTests()
    await clearBackup()
  })

  it('shows a waiting message, then the app', async () => {
    mockApi({ 'GET /api/session/export': () => jsonResponse(WITH_DATA) })
    render(
      <Boot>
        <p>The app</p>
      </Boot>,
    )

    expect(screen.getByText('Starting Jobviously…')).toBeInTheDocument()
    expect(await screen.findByText('The app')).toBeInTheDocument()
    expect(screen.queryByText('Your data was put back.')).not.toBeInTheDocument()
  })

  it('opens the app even when the server cannot be reached', async () => {
    mockApi({
      'GET /api/session/export': () => {
        throw new TypeError('Failed to fetch')
      },
    })
    render(
      <Boot>
        <p>The app</p>
      </Boot>,
    )

    expect(await screen.findByText('The app')).toBeInTheDocument()
  })

  it('says so once when the browser’s copy was put back, and the note can be dismissed', async () => {
    await saveBackup(getSessionId(), WITH_DATA)
    mockApi({
      'GET /api/session/export': () => jsonResponse(EMPTY),
      'PUT /api/session/restore': () => new Response(null, { status: 204 }),
    })
    render(
      <Boot>
        <p>The app</p>
      </Boot>,
    )

    expect(await screen.findByText('Your data was put back.')).toBeInTheDocument()
    expect(screen.getByText(/upload it again: layouts are not copied/)).toBeInTheDocument()
    expect(screen.getByText('The app')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Dismiss' }))

    expect(screen.queryByText('Your data was put back.')).not.toBeInTheDocument()
    expect(screen.getByText('The app')).toBeInTheDocument()
  })
})