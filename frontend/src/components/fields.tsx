// Small building blocks for the profile editor: labelled inputs, entry cards, and
// the lists of bullets and links that appear in several places.

import { useId, useState, type ReactNode } from 'react'
import type { Bullet, Link } from '../api/types.ts'
import { newBullet, newLink, removeAt, replaceAt, splitList } from '../lib/profileEdit.ts'

type TextFieldProps = {
  label: string
  value: string
  onChange: (value: string) => void
  multiline?: boolean
  /** How many lines a multiline field shows before it scrolls. */
  rows?: number
  type?: 'text' | 'email' | 'tel' | 'url'
  /** Shown in red under the field; takes the place of the hint. */
  error?: string
  /** A short note under the field, for example a character count. */
  hint?: string
}

export function TextField({
  label,
  value,
  onChange,
  multiline = false,
  rows = 2,
  type = 'text',
  error,
  hint,
}: TextFieldProps) {
  const id = useId()
  const noteId = `${id}-note`
  const note = error ?? hint
  const shared = {
    id,
    value,
    'aria-invalid': error ? true : undefined,
    'aria-describedby': note ? noteId : undefined,
  }
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {multiline ? (
        <textarea {...shared} rows={rows} onChange={(event) => onChange(event.target.value)} />
      ) : (
        <input {...shared} type={type} onChange={(event) => onChange(event.target.value)} />
      )}
      {note && (
        <span id={noteId} className={error ? 'field-error' : 'field-hint'}>
          {note}
        </span>
      )}
    </div>
  )
}

type TagsFieldProps = {
  label: string
  value: string[]
  onChange: (value: string[]) => void
  hint?: string
}

/**
 * A list typed as "Python, FastAPI, SQL". It keeps the text exactly as typed (so a comma can be
 * typed and deleted normally) and tells the parent the cleaned-up list after every keystroke.
 */
export function TagsField({ label, value, onChange, hint = 'Separate with commas.' }: TagsFieldProps) {
  const id = useId()
  const [text, setText] = useState(value.join(', '))
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="text"
        value={text}
        onChange={(event) => {
          setText(event.target.value)
          onChange(splitList(event.target.value))
        }}
      />
      <span className="field-hint">{hint}</span>
    </div>
  )
}

type EntryCardProps = {
  title: string
  onRemove: () => void
  children: ReactNode
  /** Extra controls shown next to the Remove button (for example "Move to"). */
  actions?: ReactNode
}

/** One item of a section (a job, a project...) in a bordered box with a Remove button. */
export function EntryCard({ title, onRemove, children, actions }: EntryCardProps) {
  return (
    <fieldset className="entry">
      <legend>{title}</legend>
      {children}
      <div className="entry-actions">
        <div className="entry-actions-extra">{actions}</div>
        <button
          className="button button--quiet button--small"
          type="button"
          aria-label={`Remove ${title}`}
          onClick={onRemove}
        >
          Remove
        </button>
      </div>
    </fieldset>
  )
}

export function AddButton({ children, onClick }: { children: ReactNode; onClick: () => void }) {
  return (
    <button className="button button--quiet button--small add-button" type="button" onClick={onClick}>
      {children}
    </button>
  )
}

export function BulletsEditor({ bullets, onChange }: { bullets: Bullet[]; onChange: (bullets: Bullet[]) => void }) {
  return (
    <div className="subsection">
      {bullets.map((bullet, index) => (
        <div className="row" key={bullet.id}>
          <TextField
            label={`Bullet ${index + 1}`}
            multiline
            value={bullet.text}
            onChange={(text) => onChange(replaceAt(bullets, index, { ...bullet, text }))}
          />
          <button
            className="button button--quiet button--small"
            type="button"
            aria-label={`Remove bullet ${index + 1}`}
            onClick={() => onChange(removeAt(bullets, index))}
          >
            Remove
          </button>
        </div>
      ))}
      <AddButton onClick={() => onChange([...bullets, newBullet()])}>Add bullet</AddButton>
    </div>
  )
}

export function LinksEditor({ links, onChange }: { links: Link[]; onChange: (links: Link[]) => void }) {
  return (
    <div className="subsection">
      {links.map((link, index) => (
        <div className="row" key={index}>
          <div className="field-row">
            <TextField
              label={`Link ${index + 1} label`}
              value={link.label}
              onChange={(label) => onChange(replaceAt(links, index, { ...link, label }))}
            />
            <TextField
              label={`Link ${index + 1} address`}
              type="url"
              value={link.url}
              onChange={(url) => onChange(replaceAt(links, index, { ...link, url }))}
            />
          </div>
          <button
            className="button button--quiet button--small"
            type="button"
            aria-label={`Remove link ${index + 1}`}
            onClick={() => onChange(removeAt(links, index))}
          >
            Remove
          </button>
        </div>
      ))}
      <AddButton onClick={() => onChange([...links, newLink()])}>Add link</AddButton>
    </div>
  )
}