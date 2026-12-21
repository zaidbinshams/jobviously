import { useEffect, useState } from 'react'
import { describeError } from '../api/errors.ts'
import { deleteJob, listJobs } from '../api/jobs.ts'
import type { JobSummary } from '../api/types.ts'

type LoadState = { status: 'loading' } | { status: 'failed'; message: string } | { status: 'ready' }

/** The saved jobs for the list: loads them once, and drops a job from the list when it is deleted. */
export function useJobs() {
  const [load, setLoad] = useState<LoadState>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)
  const [jobs, setJobs] = useState<JobSummary[]>([])

  useEffect(() => {
    const controller = new AbortController()
    listJobs(controller.signal)
      .then((list) => {
        setJobs(list)
        setLoad({ status: 'ready' })
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setLoad({ status: 'failed', message: describeError(error) })
      })
    return () => controller.abort()
  }, [attempt])

  const retry = () => {
    setLoad({ status: 'loading' })
    setAttempt((count) => count + 1)
  }

  // Throws when the backend refuses, so the screen can show the reason.
  const remove = async (id: string) => {
    await deleteJob(id)
    setJobs((current) => current.filter((existing) => existing.id !== id))
  }

  return { load, retry, jobs, remove }
}