// Plain functions for changing a profile while the user edits it. No React in here,
// so every rule (what a new item looks like, what gets cleaned up on save) is easy to test.

import type {
  Achievement,
  Bullet,
  Certification,
  Education,
  Experience,
  Link,
  Profile,
  Project,
  Skill,
  SkillGroup,
} from '../api/types.ts'

export type ExperienceSectionKey = 'experience' | 'additional_experience' | 'leadership'

export const EXPERIENCE_ORDER: ExperienceSectionKey[] = ['experience', 'additional_experience', 'leadership']

export const EXPERIENCE_SECTIONS: Record<
  ExperienceSectionKey,
  { label: string; addLabel: string; emptyTitle: string }
> = {
  experience: { label: 'Experience', addLabel: 'Add experience', emptyTitle: 'New experience' },
  additional_experience: {
    label: 'Additional experience',
    addLabel: 'Add additional experience',
    emptyTitle: 'New additional experience',
  },
  leadership: { label: 'Leadership', addLabel: 'Add leadership role', emptyTitle: 'New leadership role' },
}

/** A short random id, like the backend makes (8 hex characters). */
export function newId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(4))
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('')
}

// Anything the user adds is tagged 'user_added', so we always know it did not come from the resume.
const added = () => ({ id: newId(), source: 'user_added' as const })

export const newBullet = (text = ''): Bullet => ({ ...added(), text })
export const newLink = (): Link => ({ label: '', url: '' })
export const newSkill = (name = ''): Skill => ({ ...added(), name })
export const newSkillGroup = (): SkillGroup => ({ ...added(), category: '', skills: [] })
export const newAchievement = (): Achievement => ({ ...added(), text: '' })

export const newEducation = (): Education => ({
  ...added(),
  institution: '',
  degree: '',
  start: '',
  end: '',
  grade: '',
})

export const newExperience = (): Experience => ({
  ...added(),
  company: '',
  role: '',
  location: '',
  start: '',
  end: '',
  bullets: [],
})

export const newProject = (): Project => ({ ...added(), name: '', tech: [], links: [], bullets: [] })

export const newCertification = (): Certification => ({
  ...added(),
  name: '',
  issuer: '',
  date: '',
  link: '',
})

export function replaceAt<T>(list: T[], index: number, item: T): T[] {
  return list.map((existing, i) => (i === index ? item : existing))
}

export function removeAt<T>(list: T[], index: number): T[] {
  return list.filter((_, i) => i !== index)
}

/** "Python, FastAPI,  SQL" -> ["Python", "FastAPI", "SQL"] */
export function splitList(text: string): string[] {
  return text
    .split(',')
    .map((part) => part.trim())
    .filter(Boolean)
}

/** Move one item (by id) between Experience, Additional experience and Leadership, unchanged. */
export function moveExperience(
  profile: Profile,
  from: ExperienceSectionKey,
  id: string,
  to: ExperienceSectionKey,
): Profile {
  const item = profile[from].find((candidate) => candidate.id === id)
  if (!item || from === to) return profile
  return {
    ...profile,
    [from]: profile[from].filter((candidate) => candidate.id !== id),
    [to]: [...profile[to], item],
  }
}

const filled = (text: string) => text.trim() !== ''

const cleanBullets = (bullets: Bullet[]): Bullet[] =>
  bullets.filter((bullet) => filled(bullet.text)).map((bullet) => ({ ...bullet, text: bullet.text.trim() }))

const cleanLinks = (links: Link[]): Link[] =>
  links.filter((link) => filled(link.url)).map((link) => ({ label: link.label.trim(), url: link.url.trim() }))

const cleanExperience = (items: Experience[]): Experience[] =>
  items
    .filter((item) => filled(item.company) || filled(item.role))
    .map((item) => ({
      ...item,
      company: item.company.trim(),
      role: item.role.trim(),
      location: item.location.trim(),
      start: item.start.trim(),
      end: item.end.trim(),
      bullets: cleanBullets(item.bullets),
    }))

/**
 * What gets saved: text trimmed, and blank leftovers dropped (an "Add" the user never filled in,
 * an empty bullet, a link with no address). Nothing the user wrote is changed apart from spacing.
 */
export function cleanProfile(profile: Profile): Profile {
  const { contact } = profile
  return {
    contact: {
      name: contact.name.trim(),
      email: contact.email.trim(),
      phone: contact.phone.trim(),
      location: contact.location.trim(),
      links: cleanLinks(contact.links),
    },
    education: profile.education
      .filter((item) => filled(item.institution) || filled(item.degree))
      .map((item) => ({
        ...item,
        institution: item.institution.trim(),
        degree: item.degree.trim(),
        start: item.start.trim(),
        end: item.end.trim(),
        grade: item.grade.trim(),
      })),
    experience: cleanExperience(profile.experience),
    additional_experience: cleanExperience(profile.additional_experience),
    leadership: cleanExperience(profile.leadership),
    projects: profile.projects
      .filter((item) => filled(item.name))
      .map((item) => ({
        ...item,
        name: item.name.trim(),
        tech: item.tech.map((name) => name.trim()).filter(Boolean),
        links: cleanLinks(item.links),
        bullets: cleanBullets(item.bullets),
      })),
    skill_groups: profile.skill_groups
      .map((group) => ({
        ...group,
        category: group.category.trim(),
        skills: group.skills
          .filter((skill) => filled(skill.name))
          .map((skill) => ({ ...skill, name: skill.name.trim() })),
      }))
      .filter((group) => group.category !== '' || group.skills.length > 0),
    achievements: profile.achievements
      .filter((item) => filled(item.text))
      .map((item) => ({ ...item, text: item.text.trim() })),
    certifications: profile.certifications
      .filter((item) => filled(item.name))
      .map((item) => ({
        ...item,
        name: item.name.trim(),
        issuer: item.issuer.trim(),
        date: item.date.trim(),
        link: item.link.trim(),
      })),
  }
}

/** True when saving `a` would store the same thing as `b` (ignoring spacing and blank leftovers). */
export function sameProfile(a: Profile, b: Profile): boolean {
  return JSON.stringify(cleanProfile(a)) === JSON.stringify(cleanProfile(b))
}