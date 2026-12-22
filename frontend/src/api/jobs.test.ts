import { describe, expect, it, vi } from 'vitest'
import { ApiError } from './client.ts'
import {
  createJob,
  deleteJob,
  deleteTailoring,
  downloadResumeLatex,
  downloadResumePdf,
  extractJobText,
  getJob,
  getTailoring,
  getTailoringVersion,
  listJobs,
  listTailorings,
  tailorJob,
  updateJob,
} from './jobs.ts'
import type { Job } from './types.ts'

const job: Job = {
  id: 'abc123def456',
  title: 'Backend Engineer',
  company: 'Acme',
  text: 'We need someone who knows Python and FastAPI well.',
  created_at: '2026-12-21T05:00:00Z',
  updated_at: '2026-12-21T05:00:00Z',
}
const input = { title: job.title, company: job.company, text: job.text }

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

function stub(response: Response) {
  const fetchMock = vi.fn().mockResolvedValue(response)
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

describe('jobs API', () => {
  it('lists jobs', async () => {
    const fetchMock = stub(json([job]))

    await expect(listJobs()).resolves.toEqual([job])
    expect(fetchMock.mock.calls[0][0]).toBe('/api/jobs')
  })

  it('gets one job', async () => {
    const fetchMock = stub(json(job))

    await expect(getJob(job.id)).resolves.toEqual(job)
    expect(fetchMock.mock.calls[0][0]).toBe('/api/jobs/abc123def456')
  })

  it('creates a job with POST and a JSON body', async () => {
    const fetchMock = stub(json(job, 201))

    await expect(createJob(input)).resolves.toEqual(job)

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/jobs')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual(input)
    expect(new Headers(init.headers).get('X-Session-Id')).toMatch(/^[A-Za-z0-9_-]{8,64}$/)
  })

  it('updates a job with PUT', async () => {
    const fetchMock = stub(json(job))

    await updateJob(job.id, input)

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/jobs/abc123def456')
    expect(init.method).toBe('PUT')
  })

  it('deletes a job and copes with the empty 204 answer', async () => {
    const fetchMock = stub(new Response(null, { status: 204 }))

    await expect(deleteJob(job.id)).resolves.toBeUndefined()
    expect(fetchMock.mock.calls[0][1].method).toBe('DELETE')
  })

  it('turns an error answer into an ApiError with the backend message', async () => {
    stub(json({ detail: 'You can save up to 50 jobs. Delete one to add another.' }, 409))

    const failure = await createJob(input).catch((error: unknown) => error)

    expect(failure).toBeInstanceOf(ApiError)
    expect(failure).toMatchObject({ status: 409, message: 'You can save up to 50 jobs. Delete one to add another.' })
  })

  it('sends an uploaded file as form data and gets its text back', async () => {
    const fetchMock = stub(json({ text: 'Backend Engineer. We use Python.', read_by: 'text' }))
    const file = new File(['Backend Engineer. We use Python.'], 'job.txt', { type: 'text/plain' })

    await expect(extractJobText(file)).resolves.toEqual({ text: 'Backend Engineer. We use Python.', read_by: 'text' })

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/jobs/extract-text')
    expect(init.method).toBe('POST')
    expect(init.body).toBeInstanceOf(FormData)
    expect((init.body as FormData).get('file')).toBeInstanceOf(File)
    // The browser sets the multipart header itself, with the boundary.
    expect(new Headers(init.headers).get('Content-Type')).toBeNull()
  })

  it('reads the saved tailored resume of a job', async () => {
    const fetchMock = stub(json({ id: 't1', job_id: job.id }))

    await expect(getTailoring(job.id)).resolves.toEqual({ id: 't1', job_id: job.id })
    expect(fetchMock.mock.calls[0][0]).toBe('/api/jobs/abc123def456/tailoring')
  })

  it('reports a job with no tailored resume as a 404', async () => {
    stub(json({ detail: 'This job has no tailored resume yet.' }, 404))

    await expect(getTailoring(job.id)).rejects.toMatchObject({ status: 404 })
  })

  it('lists the saved versions of a job', async () => {
    const versions = [{ id: 't2', job_id: job.id, created_at: '2026-12-22T10:00:00Z', bullets_reworded: 1, overview: '' }]
    const fetchMock = stub(json(versions))

    await expect(listTailorings(job.id)).resolves.toEqual(versions)
    expect(fetchMock.mock.calls[0][0]).toBe('/api/jobs/abc123def456/tailorings')
  })

  it('opens one saved version', async () => {
    const fetchMock = stub(json({ id: 't1', job_id: job.id }))

    await expect(getTailoringVersion(job.id, 't1')).resolves.toEqual({ id: 't1', job_id: job.id })
    expect(fetchMock.mock.calls[0][0]).toBe('/api/jobs/abc123def456/tailorings/t1')
  })

  it('deletes one saved version', async () => {
    const fetchMock = stub(new Response(null, { status: 204 }))

    await expect(deleteTailoring(job.id, 't1')).resolves.toBeUndefined()
    expect(fetchMock.mock.calls[0][0]).toBe('/api/jobs/abc123def456/tailorings/t1')
    expect(fetchMock.mock.calls[0][1].method).toBe('DELETE')
  })

  it('downloads a chosen version by naming it, and the latest with no extra query', async () => {
    const fetchMock = vi.fn<typeof fetch>(async () => new Response('x'))
    vi.stubGlobal('fetch', fetchMock)

    await downloadResumePdf(job.id, 'classic', true, 't1')
    await downloadResumeLatex(job.id, 'mine', false, 't1')
    await downloadResumePdf(job.id)

    expect(fetchMock.mock.calls.map((call) => call[0])).toEqual([
      '/api/jobs/abc123def456/tailoring/pdf?version=t1',
      '/api/jobs/abc123def456/tailoring/latex?version=t1&layout=mine&fit=false',
      '/api/jobs/abc123def456/tailoring/pdf',
    ])
  })

  it('asks for a tailored resume with a POST', async () => {
    const fetchMock = stub(json({ id: 't2', job_id: job.id }, 201))

    await expect(tailorJob(job.id)).resolves.toEqual({ id: 't2', job_id: job.id })
    expect(fetchMock.mock.calls[0][0]).toBe('/api/jobs/abc123def456/tailor')
    expect(fetchMock.mock.calls[0][1].method).toBe('POST')
  })

  it('downloads the PDF with its suggested name and page count', async () => {
    const fetchMock = stub(
      new Response('%PDF', {
        headers: { 'X-Page-Count': '1', 'Content-Disposition': 'attachment; filename="Jane Doe resume.pdf"' },
      }),
    )

    const file = await downloadResumePdf(job.id)

    expect(fetchMock.mock.calls[0][0]).toBe('/api/jobs/abc123def456/tailoring/pdf')
    expect(file.filename).toBe('Jane Doe resume.pdf')
    expect(file.pages).toBe(1)
    expect(await file.blob.text()).toBe('%PDF')
  })

  it('copes with a download that names no file and gives no page count', async () => {
    stub(new Response('x'))

    await expect(downloadResumeLatex(job.id)).resolves.toMatchObject({ filename: null, pages: null })
  })

  it('reports why a download failed', async () => {
    stub(json({ detail: 'This job has no tailored resume yet.' }, 404))

    await expect(downloadResumePdf(job.id)).rejects.toMatchObject({ status: 404, message: 'This job has no tailored resume yet.' })
  })

  it('asks for the uploaded layout by name, and for Jobviously\'s layout with no extra query', async () => {
    const fetchMock = vi.fn<typeof fetch>(async () => new Response('x')) // a new response each time: a body can be read once
    vi.stubGlobal('fetch', fetchMock)

    await downloadResumePdf(job.id, 'mine')
    await downloadResumeLatex(job.id, 'mine')
    await downloadResumePdf(job.id, 'classic')

    expect(fetchMock.mock.calls.map((call) => call[0])).toEqual([
      '/api/jobs/abc123def456/tailoring/pdf?layout=mine',
      '/api/jobs/abc123def456/tailoring/latex?layout=mine',
      '/api/jobs/abc123def456/tailoring/pdf',
    ])
  })

  it('asks for fitting to be switched off, with or without the uploaded layout', async () => {
    const fetchMock = vi.fn<typeof fetch>(async () => new Response('x'))
    vi.stubGlobal('fetch', fetchMock)

    await downloadResumePdf(job.id, 'classic', false)
    await downloadResumeLatex(job.id, 'mine', false)
    await downloadResumePdf(job.id, 'classic', true)

    expect(fetchMock.mock.calls.map((call) => call[0])).toEqual([
      '/api/jobs/abc123def456/tailoring/pdf?fit=false',
      '/api/jobs/abc123def456/tailoring/latex?layout=mine&fit=false',
      '/api/jobs/abc123def456/tailoring/pdf',
    ])
  })

  it('reads what was tightened and how many lines were over from the headers', async () => {
    stub(new Response('%PDF', { headers: { 'X-Page-Count': '2', 'X-Fit-Changes': 'lists,lines', 'X-Overflow-Lines': '5' } }))

    await expect(downloadResumePdf(job.id)).resolves.toMatchObject({ pages: 2, fitChanges: ['lists', 'lines'], overflowLines: 5 })
  })

  it('has nothing to report when the headers are absent or odd', async () => {
    stub(new Response('%PDF', { headers: { 'X-Page-Count': '1', 'X-Overflow-Lines': 'lots' } }))

    await expect(downloadResumePdf(job.id)).resolves.toMatchObject({ fitChanges: [], overflowLines: null })
  })
})