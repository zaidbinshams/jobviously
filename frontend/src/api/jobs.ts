import { apiDownload, apiRequest, type Download } from './client.ts'
import type { Job, JobAnalysis, JobFileText, JobInput, JobSummary, LayoutChoice, SkillChoice, Tailoring, TailoringSummary } from './types.ts'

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

/** The latest tailored resume saved for this job. Rejects with a 404 ApiError when there is none yet. */
export function getTailoring(jobId: string, signal?: AbortSignal): Promise<Tailoring> {
  return apiRequest<Tailoring>(`/api/jobs/${encodeURIComponent(jobId)}/tailoring`, { signal })
}

/** Every saved version of this job's tailored resume, newest first. Empty when the job was never tailored. */
export function listTailorings(jobId: string, signal?: AbortSignal): Promise<TailoringSummary[]> {
  return apiRequest<TailoringSummary[]>(`/api/jobs/${encodeURIComponent(jobId)}/tailorings`, { signal })
}

/** One saved version. Rejects with a 404 ApiError when the job has no version with that id. */
export function getTailoringVersion(jobId: string, tailoringId: string, signal?: AbortSignal): Promise<Tailoring> {
  return apiRequest<Tailoring>(`/api/jobs/${encodeURIComponent(jobId)}/tailorings/${encodeURIComponent(tailoringId)}`, {
    signal,
  })
}

/** Delete one saved version. The other versions and the profile are not touched. */
export function deleteTailoring(jobId: string, tailoringId: string): Promise<void> {
  return apiRequest<void>(`/api/jobs/${encodeURIComponent(jobId)}/tailorings/${encodeURIComponent(tailoringId)}`, {
    method: 'DELETE',
  })
}

/** Ask the AI to tailor the saved profile to this job. Takes up to a minute, and is saved as a new version. */
export function tailorJob(jobId: string): Promise<Tailoring> {
  return apiRequest<Tailoring>(`/api/jobs/${encodeURIComponent(jobId)}/tailor`, { method: 'POST' })
}

/**
 * What the download asks for besides the resume itself. Jobviously's own layout and fitting on one page are the
 * defaults and need no query; the user's uploaded layout, fitting switched off, or an earlier version are asked for by name.
 */
function downloadQuery(layout: LayoutChoice, fit: boolean, version?: string): string {
  const params = new URLSearchParams()
  if (version) params.set('version', version)
  if (layout === 'mine') params.set('layout', 'mine')
  if (!fit) params.set('fit', 'false')
  const query = params.toString()
  return query ? `?${query}` : ''
}

/**
 * The tailored resume as a PDF (built on the server). `pages` says how long it came out. With `fit` on, a resume
 * that is too long is tightened (spacing only) until it fits on one page, and `fitChanges` says what was tightened.
 */
export function downloadResumePdf(
  jobId: string,
  layout: LayoutChoice = 'classic',
  fit = true,
  version?: string,
): Promise<Download> {
  return apiDownload(`/api/jobs/${encodeURIComponent(jobId)}/tailoring/pdf${downloadQuery(layout, fit, version)}`)
}

/** The tailored resume as LaTeX source: the same source the PDF is built from, tightened too when `fit` is on. */
export function downloadResumeLatex(
  jobId: string,
  layout: LayoutChoice = 'classic',
  fit = true,
  version?: string,
): Promise<Download> {
  return apiDownload(`/api/jobs/${encodeURIComponent(jobId)}/tailoring/latex${downloadQuery(layout, fit, version)}`)
}