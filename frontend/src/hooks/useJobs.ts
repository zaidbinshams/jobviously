import { useEffect, useState } from 'react'
import { describeError } from '../api/errors.ts'
import { createJob, deleteJob, listJobs, updateJob } from '../api/jobs.ts'
import type { Job, JobInput, JobSummary } from '../api/types.ts'

type LoadState = { status: 'loading' } | { status: 'failed'; message: string } | { status: 'ready' }

/** A job without its (long) description text, the way the list shows it. */
function toSummary({ text: _text, ...summary }: Job): JobSummary {
  return summary
}

/** The saved jobs: loads the list once, and keeps it up to date as jobs are added, changed or deleted. */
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

  // These throw when the backend refuses, so the screen can show the reason next to the form.
  const add = async (input: JobInput) => {
    const job = await createJob(input)
    setJobs((current) => [toSummary(job), ...current])
  }

  const change = async (id: string, input: JobInput) => {
    const job = await updateJob(id, input)
    setJobs((current) => current.map((existing) => (existing.id === id ? toSummary(job) : existing)))
  }

  const remove = async (id: string) => {
    await deleteJob(id)
    setJobs((current) => current.filter((existing) => existing.id !== id))
  }

  return { load, retry, jobs, add, change, remove }
}