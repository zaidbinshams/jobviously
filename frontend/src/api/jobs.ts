import { apiRequest } from './client.ts'
import type { Job, JobAnalysis, JobFileText, JobInput, JobSummary } from './types.ts'

/** This browser's saved jobs, newest first, without the description text. */
export function listJobs(signal?: AbortSignal): Promise<JobSummary[]> {
  return apiRequest<JobSummary[]>('/api/jobs', { signal })
}

export function getJob(id: string, signal?: AbortSignal): Promise<Job> {
  return apiRequest<Job>(`/api/jobs/${encodeURIComponent(id)}`, { signal })
}

export function createJob(input: JobInput): Promise<Job> {
  return apiRequest<Job>('/api/jobs', { method: 'POST', body: JSON.stringify(input) })
}

export function updateJob(id: string, input: JobInput): Promise<Job> {
  return apiRequest<Job>(`/api/jobs/${encodeURIComponent(id)}`, {
    method: 'PUT',
    body: JSON.stringify(input),
  })
}

export function deleteJob(id: string): Promise<void> {
  return apiRequest<void>(`/api/jobs/${encodeURIComponent(id)}`, { method: 'DELETE' })
}

/** How the saved profile matches this job: score, and which of its skills are found or missing. */
export function getJobAnalysis(id: string, signal?: AbortSignal): Promise<JobAnalysis> {
  return apiRequest<JobAnalysis>(`/api/jobs/${encodeURIComponent(id)}/analysis`, { signal })
}

/** Read the text out of an uploaded PDF or text file. Nothing is saved: the text is for the form. */
export function extractJobText(file: File, signal?: AbortSignal): Promise<JobFileText> {
  const body = new FormData()
  body.append('file', file)
  // No Content-Type header here: the browser adds the right one for file uploads.
  return apiRequest<JobFileText>('/api/jobs/extract-text', { method: 'POST', body, signal })
}