import { useEffect, useState } from 'react'
import type { Experience, Profile } from '../api/types.ts'
import {
  EXPERIENCE_ORDER,
  EXPERIENCE_SECTIONS,
  cleanProfile,
  moveExperience,
  newAchievement,
  newCertification,
  newEducation,
  newExperience,
  newProject,
  newSkill,
  newSkillGroup,
  removeAt,
  replaceAt,
  sameProfile,
  type ExperienceSectionKey,
} from '../lib/profileEdit.ts'
import ConfirmDialog from './ConfirmDialog.tsx'
import { AddButton, BulletsEditor, EntryCard, LinksEditor, TagsField, TextField } from './fields.tsx'
import Icon from './Icon.tsx'

type Props = {
  /** The saved profile being edited. It is never changed here: edits live in a copy. */
  initial: Profile
  saving: boolean
  /** Why the last save failed, if it did. */
  error?: string
  onSave: (profile: Profile) => void
  onCancel: () => void
}

type ExperienceBlockProps = {
  sectionKey: ExperienceSectionKey
  items: Experience[]
  onChange: (items: Experience[]) => void
  onMove: (id: string, to: ExperienceSectionKey) => void
}

function ExperienceBlock({ sectionKey, items, onChange, onMove }: ExperienceBlockProps) {
  const section = EXPERIENCE_SECTIONS[sectionKey]
  const change = (index: number, patch: Partial<Experience>) =>
    onChange(replaceAt(items, index, { ...items[index], ...patch }))

  return (
    <section className="editor-section" aria-label={section.label}>
      <h2 className="editor-section-title">{section.label}</h2>
      {items.map((item, index) => {
        const title = item.role || item.company ? [item.role, item.company].filter(Boolean).join(', ') : section.emptyTitle
        return (
          <EntryCard
            key={item.id}
            title={title}
            onRemove={() => onChange(removeAt(items, index))}
            actions={
              <select
                className="move-select"
                aria-label={`Move ${title} to`}
                value=""
                onChange={(event) => onMove(item.id, event.target.value as ExperienceSectionKey)}
              >
                <option value="">Move to…</option>
                {EXPERIENCE_ORDER.filter((key) => key !== sectionKey).map((key) => (
                  <option key={key} value={key}>
                    {EXPERIENCE_SECTIONS[key].label}
                  </option>
                ))}
              </select>
            }
          >
            <div className="field-row">
              <TextField label="Role" value={item.role} onChange={(role) => change(index, { role })} />
              <TextField label="Company" value={item.company} onChange={(company) => change(index, { company })} />
            </div>
            <div className="field-row">
              <TextField label="Location" value={item.location} onChange={(location) => change(index, { location })} />
              <TextField label="Start" value={item.start} onChange={(start) => change(index, { start })} />
              <TextField label="End" value={item.end} onChange={(end) => change(index, { end })} />
            </div>
            <BulletsEditor bullets={item.bullets} onChange={(bullets) => change(index, { bullets })} />
          </EntryCard>
        )
      })}
      <AddButton onClick={() => onChange([...items, newExperience()])}>{section.addLabel}</AddButton>
    </section>
  )
}

/** Form for changing every part of the saved profile. Nothing is saved until "Save changes". */
export default function ProfileEditor({ initial, saving, error, onSave, onCancel }: Props) {
  const [draft, setDraft] = useState<Profile>(initial)
  const [confirmingDiscard, setConfirmingDiscard] = useState(false)
  const dirty = !sameProfile(draft, initial)

  // Ask the browser to warn before the tab is closed or reloaded with unsaved changes.
  useEffect(() => {
    if (!dirty) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])

  const set = <K extends keyof Profile>(key: K, value: Profile[K]) =>
    setDraft((current) => ({ ...current, [key]: value }))

  const cancel = () => {
    if (dirty) setConfirmingDiscard(true)
    else onCancel()
  }

  const { contact } = draft

  return (
    <div className="editor">
      <section className="editor-section" aria-label="Contact">
        <h2 className="editor-section-title">Contact</h2>
        <div className="field-row">
          <TextField
            label="Full name"
            value={contact.name}
            onChange={(name) => set('contact', { ...contact, name })}
          />
          <TextField
            label="Email"
            type="email"
            value={contact.email}
            onChange={(email) => set('contact', { ...contact, email })}
          />
        </div>
        <div className="field-row">
          <TextField
            label="Phone"
            type="tel"
            value={contact.phone}
            onChange={(phone) => set('contact', { ...contact, phone })}
          />
          <TextField
            label="Location"
            value={contact.location}
            onChange={(location) => set('contact', { ...contact, location })}
          />
        </div>
        <LinksEditor links={contact.links} onChange={(links) => set('contact', { ...contact, links })} />
      </section>

      <section className="editor-section" aria-label="Education">
        <h2 className="editor-section-title">Education</h2>
        {draft.education.map((item, index) => {
          const change = (patch: Partial<typeof item>) =>
            set('education', replaceAt(draft.education, index, { ...item, ...patch }))
          return (
            <EntryCard
              key={item.id}
              title={item.institution || 'New education'}
              onRemove={() => set('education', removeAt(draft.education, index))}
            >
              <div className="field-row">
                <TextField label="Institution" value={item.institution} onChange={(institution) => change({ institution })} />
                <TextField label="Degree" value={item.degree} onChange={(degree) => change({ degree })} />
              </div>
              <div className="field-row">
                <TextField label="Start" value={item.start} onChange={(start) => change({ start })} />
                <TextField label="End" value={item.end} onChange={(end) => change({ end })} />
                <TextField label="Grade" value={item.grade} onChange={(grade) => change({ grade })} />
              </div>
            </EntryCard>
          )
        })}
        <AddButton onClick={() => set('education', [...draft.education, newEducation()])}>Add education</AddButton>
      </section>

      {EXPERIENCE_ORDER.map((key) => (
        <ExperienceBlock
          key={key}
          sectionKey={key}
          items={draft[key]}
          onChange={(items) => set(key, items)}
          onMove={(id, to) => setDraft((current) => moveExperience(current, key, id, to))}
        />
      ))}

      <section className="editor-section" aria-label="Projects">
        <h2 className="editor-section-title">Projects</h2>
        {draft.projects.map((item, index) => {
          const change = (patch: Partial<typeof item>) =>
            set('projects', replaceAt(draft.projects, index, { ...item, ...patch }))
          return (
            <EntryCard
              key={item.id}
              title={item.name || 'New project'}
              onRemove={() => set('projects', removeAt(draft.projects, index))}
            >
              <TextField label="Project name" value={item.name} onChange={(name) => change({ name })} />
              <TagsField label="Technologies" value={item.tech} onChange={(tech) => change({ tech })} />
              <LinksEditor links={item.links} onChange={(links) => change({ links })} />
              <BulletsEditor bullets={item.bullets} onChange={(bullets) => change({ bullets })} />
            </EntryCard>
          )
        })}
        <AddButton onClick={() => set('projects', [...draft.projects, newProject()])}>Add project</AddButton>
      </section>

      <section className="editor-section" aria-label="Skills">
        <h2 className="editor-section-title">Skills</h2>
        {draft.skill_groups.map((group, index) => (
          <EntryCard
            key={group.id}
            title={group.category || 'New skill group'}
            onRemove={() => set('skill_groups', removeAt(draft.skill_groups, index))}
          >
            <TextField
              label="Group name"
              value={group.category}
              onChange={(category) => set('skill_groups', replaceAt(draft.skill_groups, index, { ...group, category }))}
            />
            <TagsField
              label="Skill names"
              value={group.skills.map((skill) => skill.name)}
              onChange={(names) =>
                set(
                  'skill_groups',
                  replaceAt(draft.skill_groups, index, {
                    ...group,
                    // Keep each existing skill's id and source; only brand-new names get new ids.
                    skills: names.map((name, i) => (group.skills[i] ? { ...group.skills[i], name } : newSkill(name))),
                  }),
                )
              }
            />
          </EntryCard>
        ))}
        <AddButton onClick={() => set('skill_groups', [...draft.skill_groups, newSkillGroup()])}>
          Add skill group
        </AddButton>
      </section>

      <section className="editor-section" aria-label="Achievements">
        <h2 className="editor-section-title">Achievements</h2>
        {draft.achievements.map((item, index) => (
          <div className="row" key={item.id}>
            <TextField
              label={`Achievement ${index + 1}`}
              multiline
              value={item.text}
              onChange={(text) => set('achievements', replaceAt(draft.achievements, index, { ...item, text }))}
            />
            <button
              className="button button--quiet button--small"
              type="button"
              aria-label={`Remove achievement ${index + 1}`}
              onClick={() => set('achievements', removeAt(draft.achievements, index))}
            >
              Remove
            </button>
          </div>
        ))}
        <AddButton onClick={() => set('achievements', [...draft.achievements, newAchievement()])}>
          Add achievement
        </AddButton>
      </section>

      <section className="editor-section" aria-label="Certifications">
        <h2 className="editor-section-title">Certifications</h2>
        {draft.certifications.map((item, index) => {
          const change = (patch: Partial<typeof item>) =>
            set('certifications', replaceAt(draft.certifications, index, { ...item, ...patch }))
          return (
            <EntryCard
              key={item.id}
              title={item.name || 'New certification'}
              onRemove={() => set('certifications', removeAt(draft.certifications, index))}
            >
              <TextField label="Certification name" value={item.name} onChange={(name) => change({ name })} />
              <div className="field-row">
                <TextField label="Issuer" value={item.issuer} onChange={(issuer) => change({ issuer })} />
                <TextField label="Date" value={item.date} onChange={(date) => change({ date })} />
              </div>
              <TextField label="Certificate link" type="url" value={item.link} onChange={(link) => change({ link })} />
            </EntryCard>
          )
        })}
        <AddButton onClick={() => set('certifications', [...draft.certifications, newCertification()])}>
          Add certification
        </AddButton>
      </section>

      {error && (
        <div className="notice notice--error" role="alert">
          <Icon name="error" />
          <div className="notice-body">
            <p>{error}</p>
          </div>
        </div>
      )}

      <div className="editor-bar">
        <button className="button" type="button" disabled={!dirty || saving} onClick={() => onSave(cleanProfile(draft))}>
          {saving ? 'Saving…' : 'Save changes'}
        </button>
        <button className="button button--quiet" type="button" disabled={saving} onClick={cancel}>
          Cancel
        </button>
        {dirty && !saving && <span className="editor-status">Unsaved changes</span>}
      </div>

      {confirmingDiscard && (
        <ConfirmDialog
          title="Discard your changes?"
          message="Your profile will stay as it was when you last saved it."
          keepLabel="Keep editing"
          confirmLabel="Discard changes"
          onKeep={() => setConfirmingDiscard(false)}
          onConfirm={onCancel}
        />
      )}
    </div>
  )
}