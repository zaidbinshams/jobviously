import { useApiHealth } from './hooks/useApiHealth.ts'

const STATUS_TEXT = {
  checking: 'Checking the server…',
  connected: 'Connected to the server',
  unreachable: "Can't reach the server",
} as const

export default function App() {
  const { status, recheck } = useApiHealth()

  return (
    <>
      <header className="app-header">
        <a className="wordmark" href="/">
          Jobviously
        </a>
      </header>

      <main className="desk">
        <article className="sheet">
          <h1 className="sheet-title">A resume that fits each job.</h1>
          <p className="sheet-lead">
            Paste a job description, see how you match, and get a one-page resume
            tailored to it. Everything on it comes from your own profile.
          </p>

          <section className="status" aria-label="Server connection">
            <p className="status-line" role="status" data-state={status}>
              <span className="status-dot" aria-hidden="true" />
              {STATUS_TEXT[status]}
            </p>

            {status === 'unreachable' && (
              <>
                <p className="status-hint">
                  Start it from the backend folder with{' '}
                  <code>uvicorn app.main:app --reload</code>, then check again.
                </p>
                <button className="button" type="button" onClick={recheck}>
                  Check again
                </button>
              </>
            )}
          </section>
        </article>
      </main>
    </>
  )
}