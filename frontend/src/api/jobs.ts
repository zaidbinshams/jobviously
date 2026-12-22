import { apiDownload, apiRequest, type Download } from './client.ts'
import type { Job, JobAnalysis, JobFileText, JobInput, JobSummary, LayoutChoice, SkillChoice, Tailoring } from './types.ts'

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

/** Use a missing skill for this job only ("this_job"), leave it out ("ignored"), or undo (null). */
export function chooseForSkill(jobId: string, skill: string, choice: SkillChoice | null): Promise<JobAnalysis> {
  return apiRequest<JobAnalysis>(`/api/jobs/${encodeURIComponent(jobId)}/skill-choice`, {
    method: 'PUT',
    body: JSON.stringify({ skill, choice }),
  })
}

/** Add a missing skill to the saved profile for good. */
export function addSkillToProfile(jobId: string, skill: string): Promise<JobAnalysis> {
  return apiRequest<JobAnalysis>(`/api/jobs/${encodeURIComponent(jobId)}/add-skill-to-profile`, {
    method: 'POST',
    body: JSON.stringify({ skill }),
  })
}

/** The tailored resume saved for this job. Rejects with a 404 ApiError when there is none yet. */
export function getTailoring(jobId: string, signal?: AbortSignal): Promise<Tailoring> {
  return apiRequest<Tailoring>(`/api/jobs/${encodeURIComponent(jobId)}/tailoring`, { signal })
}

/** Ask the AI to tailor the saved profile to this job. Takes up to a minute, and replaces an earlier result. */
export function tailorJob(jobId: string): Promise<Tailoring> {
  return apiRequest<Tailoring>(`/api/jobs/${encodeURIComponent(jobId)}/tailor`, { method: 'POST' })
}

/** Jobviously's own layout needs no query; the user's uploaded layout is asked for by name. */
function layoutQuery(layout: LayoutChoice): string {
  return layout === 'mine' ? '?layout=mine' : ''
}

/** The tailored resume as a PDF (built on the server). `pages` says how long it came out. */
export function downloadResumePdf(jobId: string, layout: LayoutChoice = 'classic'): Promise<Download> {
  return apiDownload(`/api/jobs/${encodeURIComponent(jobId)}/tailoring/pdf${layoutQuery(layout)}`)
}

/** The tailored resume as LaTeX source. */
export function downloadResumeLatex(jobId: string, layout: LayoutChoice = 'classic'): Promise<Download> {
  return apiDownload(`/api/jobs/${encodeURIComponent(jobId)}/tailoring/latex${layoutQuery(layout)}`)
}