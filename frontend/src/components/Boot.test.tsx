import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useEffect } from 'react'
import { beforeEach, describe, expect, it } from 'vitest'
import { getSessionId } from '../api/session.ts'
import type { Backup } from '../api/types.ts'
import { clearBackup, saveBackup } from '../lib/backupStore.ts'
import { resetStartForTests, timing } from '../lib/backupSync.ts'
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
    timing.stopRetryingAfterMs = 0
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

  it('rebuilds the app when the copy is put back after the app was already showing', async () => {
    timing.startTimeoutMs = 30
    timing.retryDelayMs = 40
    await saveBackup(getSessionId(), WITH_DATA)
    let asked = 0
    mockApi({
      'GET /api/session/export': () => {
        asked += 1
        if (asked < 3) throw new TypeError('Failed to fetch')
        return jsonResponse(EMPTY)
      },
      'PUT /api/session/restore': () => new Response(null, { status: 204 }),
    })
    let builds = 0
    function Probe() {
      useEffect(() => {
        builds += 1
      }, [])
      return <p>The app</p>
    }

    render(
      <Boot>
        <Probe />
      </Boot>,
    )

    expect(await screen.findByText('The app')).toBeInTheDocument()
    expect(screen.queryByText('Your data was put back.')).not.toBeInTheDocument()
    expect(await screen.findByText('Your data was put back.')).toBeInTheDocument()
    expect(builds).toBe(2)
  })

  it('tells people their data will be put back while it waits', () => {
    mockApi({ 'GET /api/session/export': () => new Promise<Response>(() => {}) })
    render(
      <Boot>
        <p>The app</p>
      </Boot>,
    )

    expect(screen.getByText(/saved data is put back automatically/)).toBeInTheDocument()
  })
})