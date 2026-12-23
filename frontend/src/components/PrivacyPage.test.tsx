import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getSessionId } from '../api/session.ts'
import * as reload from '../lib/reload.ts'
import { jsonResponse, mockApi } from '../test/mockApi.ts'
import { renderApp } from '../test/renderApp.tsx'

const erased = () => new Response(null, { status: 204 })

describe('the privacy page', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.spyOn(reload, 'restartApp').mockImplementation(() => {})
  })

  it('is reached from the link at the bottom of every page', async () => {
    mockApi()
    renderApp('/jobs')

    await userEvent.click(await screen.findByRole('link', { name: 'Privacy and your data' }))

    expect(await screen.findByRole('heading', { name: 'Privacy', level: 1 })).toBeInTheDocument()
  })

  it('says what is saved and what Google’s free tier means for it', async () => {
    mockApi()
    renderApp('/privacy')

    expect(await screen.findByText(/tied to a random code kept in this browser/)).toBeInTheDocument()
    expect(screen.getByText(/can be used to improve Google’s products/)).toBeInTheDocument()
    expect(screen.getByText(/people at Google may read it/)).toBeInTheDocument()
    expect(screen.getByText(/European Economic Area, Switzerland or the United Kingdom/)).toBeInTheDocument()
    expect(screen.getByText(/aged 18 or over/)).toBeInTheDocument()
  })

  it('says who else sees a visit: the hosts and Google Fonts', async () => {
    mockApi()
    renderApp('/privacy')

    expect(await screen.findByText(/fonts are loaded from Google Fonts/)).toBeInTheDocument()
    expect(screen.getByText(/served by Cloudflare and the server runs on Render/)).toBeInTheDocument()
  })

  it('says the browser keeps its own copy, and that deleting removes it too', async () => {
    mockApi()
    renderApp('/privacy')

    expect(await screen.findByText(/this browser also keeps its own copy/)).toBeInTheDocument()
    expect(screen.getByText(/deletes this browser’s copy/)).toBeInTheDocument()
  })

  it('erases everything only after a confirmation, then starts the app again with a new code', async () => {
    const before = getSessionId()
    const { calls } = mockApi({ 'DELETE /api/session': erased })
    renderApp('/privacy')

    await userEvent.click(await screen.findByRole('button', { name: 'Delete all my data' }))
    expect(calls.some((call) => call.method === 'DELETE')).toBe(false)

    const dialog = screen.getByRole('dialog')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Delete everything' }))

    await waitFor(() => expect(reload.restartApp).toHaveBeenCalledTimes(1))
    expect(calls.filter((call) => call.method === 'DELETE')).toHaveLength(1)
    expect(getSessionId()).not.toBe(before)
  })

  it('does nothing when the confirmation is declined', async () => {
    const before = getSessionId()
    const { calls } = mockApi({ 'DELETE /api/session': erased })
    renderApp('/privacy')

    await userEvent.click(await screen.findByRole('button', { name: 'Delete all my data' }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Keep my data' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(calls.some((call) => call.method === 'DELETE')).toBe(false)
    expect(reload.restartApp).not.toHaveBeenCalled()
    expect(getSessionId()).toBe(before)
  })

  it('shows the problem and keeps the data when the server could not erase it', async () => {
    const before = getSessionId()
    mockApi({ 'DELETE /api/session': () => jsonResponse({ detail: 'The server is busy.' }, 503) })
    renderApp('/privacy')

    await userEvent.click(await screen.findByRole('button', { name: 'Delete all my data' }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Delete everything' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('The server is busy.')
    expect(reload.restartApp).not.toHaveBeenCalled()
    expect(getSessionId()).toBe(before)
    expect(screen.getByRole('button', { name: 'Delete all my data' })).toBeEnabled()
  })
})