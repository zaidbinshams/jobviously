// The same limits the backend enforces (backend/app/schemas/jobs.py), checked in the browser first
// so the user gets a clear message before anything is sent.

import type { JobInput } from '../api/types.ts'

export const JOB_TITLE_MAX = 120
export const JOB_COMPANY_MAX = 120
export const JOB_TEXT_MIN = 30
export const JOB_TEXT_MAX = 20_000

export type JobErrors = { title?: string; company?: string; text?: string }

const formatCount = (count: number) => count.toLocaleString('en-US')

/** What is wrong with the job, field by field. An empty object means it can be saved. */
export function validateJob(input: JobInput): JobErrors {
  const title = input.title.trim()
  const company = input.company.trim()
  const text = input.text.trim()
  const errors: JobErrors = {}

  if (title === '') errors.title = 'Enter a job title.'
  else if (title.length > JOB_TITLE_MAX) errors.title = `Use ${JOB_TITLE_MAX} characters or fewer.`

  if (company.length > JOB_COMPANY_MAX) errors.company = `Use ${JOB_COMPANY_MAX} characters or fewer.`

  if (text === '') {
    errors.text = 'Paste the job description.'
  } else if (text.length < JOB_TEXT_MIN) {
    errors.text = `That is only ${formatCount(text.length)} characters. Paste the full job description (at least ${JOB_TEXT_MIN}).`
  } else if (text.length > JOB_TEXT_MAX) {
    errors.text = `That is ${formatCount(text.length)} characters, and the limit is ${formatCount(JOB_TEXT_MAX)}. Remove sections that are not about the role, such as legal notices.`
  }

  return errors
}

export const describeCount = (text: string) =>
  `${formatCount(text.trim().length)} of ${formatCount(JOB_TEXT_MAX)} characters`