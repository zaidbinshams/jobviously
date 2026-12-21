import { apiRequest } from './client.ts'
import type { Job, JobAnalysis, JobInput, JobSummary } from './types.ts'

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