import { useEffect, useState } from 'react'
import { fetchHealth } from '../api/health.ts'

export type HealthStatus = 'checking' | 'connected' | 'unreachable'

/** Checks the backend when the component mounts, and again whenever `recheck` is called. */
export function useApiHealth() {
  // Starts as 'checking', because the first check begins as soon as we mount.
  const [status, setStatus] = useState<HealthStatus>('checking')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    fetchHealth(controller.signal)
      .then(() => setStatus('connected'))
      .catch(() => {
        // An aborted request means this effect was replaced: ignore it.
        if (!controller.signal.aborted) setStatus('unreachable')
      })
    return () => controller.abort()
  }, [attempt])

  const recheck = () => {
    setStatus('checking')
    setAttempt((count) => count + 1)
  }

  return { status, recheck }
}