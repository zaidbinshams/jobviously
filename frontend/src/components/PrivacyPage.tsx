import { useState } from 'react'
import { eraseMyData } from '../api/account.ts'
import { describeError } from '../api/errors.ts'
import { restartApp } from '../lib/reload.ts'
import ConfirmDialog from './ConfirmDialog.tsx'
import Icon from './Icon.tsx'

/** What Jobviously keeps, who sees it, and how to erase it. Reached from the link at the bottom of every page. */
export default function PrivacyPage() {
  const [confirming, setConfirming] = useState(false)
  const [erasing, setErasing] = useState(false)
  const [error, setError] = useState<string>()

  const erase = async () => {
    setConfirming(false)
    setErasing(true)
    setError(undefined)
    try {
      await eraseMyData()
      restartApp()
    } catch (problem) {
      setErasing(false)
      setError(describeError(problem))
    }
  }

  return (
    <article className="sheet prose">
      <h1 className="sheet-title">Privacy</h1>
      <p className="sheet-lead">
        Jobviously has no accounts. Here is what it keeps, who can see it, and how to erase it.
      </p>

      <h2>What is saved</h2>
      <p>
        Your profile, your jobs, the tailored resumes you make and a resume layout you upload are saved on the
        server. They are tied to a random code kept in this browser, not to your name or email. Anyone with the
        same code in their browser sees the same data, and nobody else does.
      </p>
      <p>
        The files you upload (resume, job description, layout) are read and then dropped. Only the text and
        the profile built from them are kept.
      </p>
      <p>
        This demo saves it in a database hosted by Turso, a cloud database company. It stays there until you
        erase it with the button on this page. If you clear this site’s data in your browser first, the random
        code is lost, and with it the way to erase what is on the server.
      </p>
      <p>
        As a backup, this browser also keeps its own copy of your profile, jobs and tailored resumes in its site
        storage (IndexedDB). The copy stays on this device. If the server ever loses your data, the copy is
        put back the next time you open Jobviously. A resume layout you uploaded is not copied, so upload it
        again. Clearing this site’s data in your browser removes the copy.
      </p>

      <h2>What is sent to Google</h2>
      <p>
        To read a resume, structure a profile and reword bullets, Jobviously sends the text (or, for a
        picture Jobviously can’t read itself, the picture) to Google’s Gemini API. This demo uses Gemini’s
        free tier. Google’s terms for the free tier say:
      </p>
      <ul>
        <li>what you send, and the answers, can be used to improve Google’s products and machine learning;</li>
        <li>
          people at Google may read it (after it is separated from the account that sent it);
        </li>
        <li>
          you should not send sensitive, confidential or personal information. A resume has your name and
          contact details, so only upload one you are happy to share on those terms. Leave out ID numbers
          and your home address;
        </li>
        <li>
          the free tier is for people aged 18 or over, and Google does not allow it for services used from
          the European Economic Area, Switzerland or the United Kingdom.
        </li>
      </ul>
      <p>
        If any of that rules you out, don’t use this demo. Run your own copy with your own Gemini key instead;
        the README explains how.
      </p>

      <h2>What is not kept</h2>
      <p>
        There are no ads and no analytics. To stop one person from using up the free allowance, the server
        counts requests per visitor address in memory, for up to a day. The count is not written to disk.
      </p>
      <p>
        The pages are served by Cloudflare and the server runs on Render, and both may keep their own ordinary
        request logs. The page’s fonts are loaded from Google Fonts, so Google also sees your address and browser
        details when the page opens.
      </p>

      <h2>Erase everything</h2>
      <p>
        This deletes your profile, all your jobs and tailored resumes and your layout from the server and
        deletes this browser’s copy, then gives this browser a new random code. It can’t be undone.
      </p>

      {error && (
        <div className="notice notice--error" role="alert">
          <Icon name="error" />
          <div className="notice-body">
            <p>{error}</p>
          </div>
        </div>
      )}

      <div className="screen-actions">
        <button className="button button--danger" type="button" disabled={erasing} onClick={() => setConfirming(true)}>
          {erasing ? 'Deleting…' : 'Delete all my data'}
        </button>
      </div>

      {confirming && (
        <ConfirmDialog
          title="Delete all your data?"
          message="Your profile, jobs, tailored resumes and layout will be erased from the server and from this browser. This can’t be undone."
          keepLabel="Keep my data"
          confirmLabel="Delete everything"
          onKeep={() => setConfirming(false)}
          onConfirm={erase}
        />
      )}
    </article>
  )
}