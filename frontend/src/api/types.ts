// Types for the data the backend sends and receives.
//
// They mirror the Pydantic models in backend/app/schemas/profile.py. Because the
// types are written by hand, src/api/types.test.ts compares the field names below
// with docs/openapi.json (generated from the backend), so a mismatch fails a test
// instead of surfacing later as a confusing bug.

export type Source = 'resume' | 'user_added'

type Item = {
  id: string
  source: Source
}

export type Link = {
  label: string
  url: string
}

export type Bullet = Item & {
  text: string
}

export type Contact = {
  name: string
  email: string
  phone: string
  location: string
  links: Link[]
}

export type Education = Item & {
  institution: string
  degree: string
  start: string
  end: string
  grade: string
}

/** Used for `experience`, `additional_experience` and `leadership`. */
export type Experience = Item & {
  company: string
  role: string
  location: string
  start: string
  end: string
  bullets: Bullet[]
}

export type Project = Item & {
  name: string
  tech: string[]
  links: Link[]
  bullets: Bullet[]
}

export type Skill = Item & {
  name: string
}

export type SkillGroup = Item & {
  category: string
  skills: Skill[]
}

export type Achievement = Item & {
  text: string
}

export type Certification = Item & {
  name: string
  issuer: string
  date: string
  link: string
}

export type Profile = {
  contact: Contact
  education: Education[]
  experience: Experience[]
  additional_experience: Experience[]
  leadership: Experience[]
  projects: Project[]
  skill_groups: SkillGroup[]
  achievements: Achievement[]
  certifications: Certification[]
}

/** What the import endpoint returns: a draft to review, plus anything worth double-checking. */
export type ProfileImportResult = {
  profile: Profile
  warnings: string[]
  /** How the resume was read. "ocr" and "ai" mean it came from a scan or photo and may contain misread words. */
  read_by: JobFileSource
}

/** A saved job, as shown in the list (no description text). */
export type JobSummary = {
  id: string
  title: string
  company: string
  created_at: string
  updated_at: string
}

export type Job = JobSummary & {
  text: string
}

/** What the user fills in when saving or editing a job. */
export type JobInput = {
  title: string
  company: string
  text: string
}

/** How the text of an uploaded file was read: straight from the file, by OCR, or by AI. */
export type JobFileSource = 'text' | 'ocr' | 'ai'

/** The text read from an uploaded job description file. */
export type JobFileText = {
  text: string
  /** Where the text came from. "ocr" and "ai" mean it was read from a picture and may contain mistakes. */
  read_by: JobFileSource
}

/** What the user decided about a skill the profile lacks: use it on this job's resume only, or leave it out. */
export type SkillChoice = 'this_job' | 'ignored'

/** One skill a job asks for, and whether the saved profile shows it. */
export type KeywordMatch = {
  name: string
  importance: 'required' | 'preferred'
  mentions: number
  in_profile: boolean
  evidence: string[]
  /** The user's decision for this job, for a skill the profile lacks. null until they decide. */
  choice: SkillChoice | null
}

/** Decide what to do with a missing skill for one job. A choice of null undoes an earlier decision. */
export type SkillChoiceInput = {
  skill: string
  choice: SkillChoice | null
}

/** A skill, by the name Jobviously shows for it. */
export type SkillInput = {
  skill: string
}

export type JobAnalysis = {
  job_id: string
  /** 0-100, or null when no known skills were found in the description. */
  score: number | null
  keywords: KeywordMatch[]
  matched_count: number
  total_count: number
}

/** One bullet of a tailored resume. `original` is what the profile says, so any rewording can be compared with it. */
export type TailoredBullet = {
  id: string
  text: string
  original: string
  changed: boolean
  /** Why the wording changed. Empty when it did not. */
  reason: string
  /** True when the bullet is not in the same place, among the kept bullets, as in the profile. Missing in older results. */
  reordered?: boolean
}

/** A role or a project in a tailored resume. */
export type TailoredEntry = {
  id: string
  heading: string
  /** Dates and place for a role, or the technologies of a project. May be empty. */
  meta: string
  bullets: TailoredBullet[]
  /** Set when tailoring moved a role from one list to the other. */
  moved_from: 'experience' | 'additional_experience' | null
  /** True when the entry is not in the same place, among the kept entries, as in the profile. Missing in older results. */
  reordered?: boolean
}

export type TailoredSkillGroup = {
  category: string
  skills: string[]
}

/** Something in the profile that a tailored resume leaves out. */
export type DroppedItem = {
  section: string
  label: string
}

/** A rewording the AI proposed that Jobviously refused because it added something new. The original was kept. */
export type RejectedRewording = {
  /** The role or project the bullet belongs to. */
  entry: string
  original: string
  proposed: string
  /** What the proposed wording added, as short phrases such as "adds “40” (a number the original does not have)". */
  problems: string[]
}

export type TailoredResume = {
  overview: string
  experience: TailoredEntry[]
  additional_experience: TailoredEntry[]
  leadership: TailoredEntry[]
  projects: TailoredEntry[]
  skill_groups: TailoredSkillGroup[]
  /** Skills the user added for this job only. They are not in the profile. */
  job_skills: string[]
  achievements: string[]
  certifications: string[]
  dropped: DroppedItem[]
  /** Rewordings that were refused. The bullet shows its original wording instead. */
  rejected: RejectedRewording[]
  /** Things in the AI's answer that could not be used, for example an item that is not in the profile. */
  warnings: string[]
}

/** A saved tailored resume for one job. */
export type Tailoring = {
  id: string
  job_id: string
  created_at: string
  resume: TailoredResume
}

/** One line of a job's list of saved versions. */
export type TailoringSummary = {
  id: string
  job_id: string
  created_at: string
  /** How many bullets the AI reworded in this version. */
  bullets_reworded: number
  /** The AI's own note on what it emphasised. May be empty. */
  overview: string
}

/** One saved version of a tailored resume, inside a backup. */
export type BackupTailoring = {
  id: string
  created_at: string
  resume: TailoredResume
}

/** A saved job with its skill choices and tailored versions, inside a backup. */
export type BackupJob = {
  id: string
  title: string
  company: string
  text: string
  created_at: string
  updated_at: string
  skill_choices: Record<string, SkillChoice>
  /** Oldest first. */
  tailorings: BackupTailoring[]
}

/** Everything restorable about one browser's data: the copy the server hands out and takes back. */
export type Backup = {
  version: number
  saved_at: string
  profile: Profile | null
  /** Oldest first. */
  jobs: BackupJob[]
}

/** A resume layout the user uploaded as LaTeX. The template made from it stays on the server. */
export type CustomLayout = {
  /** The name of the file that was uploaded. */
  name: string
  created_at: string
  /** How many pages the whole profile takes in this layout. */
  pages: number
  /** Things worth knowing: what was changed in the file, and details the layout does not show. */
  notes: string[]
  /** Sections of the profile that this layout has no place for. */
  left_out: string[]
}

export type LayoutStatus = {
  custom: CustomLayout | null
}

/** Which layout a PDF or LaTeX download uses: Jobviously's own, or the one the user uploaded. */
export type LayoutChoice = 'classic' | 'mine'

// `Record<keyof T, true>` makes TypeScript insist that every field of the type is
// listed here, and nothing else. The test then checks these lists against the API.
export const SCHEMA_FIELDS = {
  Profile: {
    contact: true,
    education: true,
    experience: true,
    additional_experience: true,
    leadership: true,
    projects: true,
    skill_groups: true,
    achievements: true,
    certifications: true,
  } satisfies Record<keyof Profile, true>,
  ProfileImportResult: {
    profile: true,
    warnings: true,
    read_by: true,
  } satisfies Record<keyof ProfileImportResult, true>,
  JobSummary: {
    id: true,
    title: true,
    company: true,
    created_at: true,
    updated_at: true,
  } satisfies Record<keyof JobSummary, true>,
  Job: {
    id: true,
    title: true,
    company: true,
    created_at: true,
    updated_at: true,
    text: true,
  } satisfies Record<keyof Job, true>,
  JobInput: {
    title: true,
    company: true,
    text: true,
  } satisfies Record<keyof JobInput, true>,
  JobFileText: {
    text: true,
    read_by: true,
  } satisfies Record<keyof JobFileText, true>,
  KeywordMatch: {
    name: true,
    importance: true,
    mentions: true,
    in_profile: true,
    evidence: true,
    choice: true,
  } satisfies Record<keyof KeywordMatch, true>,
  JobAnalysis: {
    job_id: true,
    score: true,
    keywords: true,
    matched_count: true,
    total_count: true,
  } satisfies Record<keyof JobAnalysis, true>,
  TailoredBullet: {
    id: true,
    text: true,
    original: true,
    changed: true,
    reason: true,
    reordered: true,
  } satisfies Record<keyof TailoredBullet, true>,
  TailoredEntry: {
    id: true,
    heading: true,
    meta: true,
    bullets: true,
    moved_from: true,
    reordered: true,
  } satisfies Record<keyof TailoredEntry, true>,
  TailoredSkillGroup: {
    category: true,
    skills: true,
  } satisfies Record<keyof TailoredSkillGroup, true>,
  DroppedItem: {
    section: true,
    label: true,
  } satisfies Record<keyof DroppedItem, true>,
  RejectedRewording: {
    entry: true,
    original: true,
    proposed: true,
    problems: true,
  } satisfies Record<keyof RejectedRewording, true>,
  TailoredResume: {
    overview: true,
    experience: true,
    additional_experience: true,
    leadership: true,
    projects: true,
    skill_groups: true,
    job_skills: true,
    achievements: true,
    certifications: true,
    dropped: true,
    rejected: true,
    warnings: true,
  } satisfies Record<keyof TailoredResume, true>,
  Tailoring: {
    id: true,
    job_id: true,
    created_at: true,
    resume: true,
  } satisfies Record<keyof Tailoring, true>,
  TailoringSummary: {
    id: true,
    job_id: true,
    created_at: true,
    bullets_reworded: true,
    overview: true,
  } satisfies Record<keyof TailoringSummary, true>,
  Backup: {
    version: true,
    saved_at: true,
    profile: true,
    jobs: true,
  } satisfies Record<keyof Backup, true>,
  BackupJob: {
    id: true,
    title: true,
    company: true,
    text: true,
    created_at: true,
    updated_at: true,
    skill_choices: true,
    tailorings: true,
  } satisfies Record<keyof BackupJob, true>,
  BackupTailoring: {
    id: true,
    created_at: true,
    resume: true,
  } satisfies Record<keyof BackupTailoring, true>,
  CustomLayout: {
    name: true,
    created_at: true,
    pages: true,
    notes: true,
    left_out: true,
  } satisfies Record<keyof CustomLayout, true>,
  LayoutStatus: {
    custom: true,
  } satisfies Record<keyof LayoutStatus, true>,
  SkillChoiceInput: {
    skill: true,
    choice: true,
  } satisfies Record<keyof SkillChoiceInput, true>,
  SkillInput: {
    skill: true,
  } satisfies Record<keyof SkillInput, true>,  
  Contact: {
    name: true,
    email: true,
    phone: true,
    location: true,
    links: true,
  } satisfies Record<keyof Contact, true>,
  Link: { label: true, url: true } satisfies Record<keyof Link, true>,
  Bullet: { id: true, source: true, text: true } satisfies Record<keyof Bullet, true>,
  Education: {
    id: true,
    source: true,
    institution: true,
    degree: true,
    start: true,
    end: true,
    grade: true,
  } satisfies Record<keyof Education, true>,
  Experience: {
    id: true,
    source: true,
    company: true,
    role: true,
    location: true,
    start: true,
    end: true,
    bullets: true,
  } satisfies Record<keyof Experience, true>,
  Project: {
    id: true,
    source: true,
    name: true,
    tech: true,
    links: true,
    bullets: true,
  } satisfies Record<keyof Project, true>,
  Skill: { id: true, source: true, name: true } satisfies Record<keyof Skill, true>,
  SkillGroup: {
    id: true,
    source: true,
    category: true,
    skills: true,
  } satisfies Record<keyof SkillGroup, true>,
  Achievement: { id: true, source: true, text: true } satisfies Record<keyof Achievement, true>,
  Certification: {
    id: true,
    source: true,
    name: true,
    issuer: true,
    date: true,
    link: true,
  } satisfies Record<keyof Certification, true>,
} as const