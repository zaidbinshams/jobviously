import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import App from './App.tsx'

function healthyResponse() {
  return new Response(JSON.stringify({ status: 'ok', app: 'Jobviously' }), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('App', () => {
  it('shows the product name and what it does', () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(healthyResponse()))
    render(<App />)

    expect(screen.getByRole('link', { name: 'Jobviously' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('A resume that fits each job.')
  })

  it('says it is checking, then that the server is connected', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(healthyResponse()))
    render(<App />)

    expect(screen.getByRole('status')).toHaveTextContent('Checking the server…')
    expect(await screen.findByText('Connected to the server')).toBeInTheDocument()
  })

  it('explains how to start the backend when it cannot be reached', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    render(<App />)

    expect(await screen.findByText("Can't reach the server")).toBeInTheDocument()
    expect(screen.getByText('uvicorn app.main:app --reload')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Check again' })).toBeInTheDocument()
  })

  it('connects after the backend is started and the user checks again', async () => {
    const fetchMock = vi
      .fn()
      .mockRejectedValueOnce(new TypeError('Failed to fetch'))
      .mockResolvedValue(healthyResponse())
    vi.stubGlobal('fetch', fetchMock)
    render(<App />)

    await userEvent.click(await screen.findByRole('button', { name: 'Check again' }))

    expect(await screen.findByText('Connected to the server')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Check again' })).not.toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })
})