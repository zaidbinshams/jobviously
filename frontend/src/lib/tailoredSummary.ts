import type { TailoredResume } from '../api/types.ts'

/** What differs between a tailored resume and the profile it came from. */
export type Differences = {
  reworded: number
  bulletsReordered: number
  entriesReordered: number
  leftOut: number
  refused: number
}

export function differences(resume: TailoredResume): Differences {
  const entries = [...resume.experience, ...resume.additional_experience, ...resume.leadership, ...resume.projects]
  const bullets = entries.flatMap((entry) => entry.bullets)
  return {
    reworded: bullets.filter((bullet) => bullet.changed).length,
    bulletsReordered: bullets.filter((bullet) => bullet.reordered).length,
    entriesReordered: entries.filter((entry) => entry.reordered).length,
    leftOut: resume.dropped.length,
    refused: resume.rejected.length,
  }
}

/** One sentence naming what differs from the profile, or "" when nothing does. */
export function summaryText(found: Differences): string {
  const parts: string[] = []
  if (found.reworded > 0) parts.push(`${found.reworded} ${found.reworded === 1 ? 'bullet' : 'bullets'} reworded`)
  if (found.bulletsReordered > 0) {
    parts.push(`${found.bulletsReordered} ${found.bulletsReordered === 1 ? 'bullet' : 'bullets'} in a different order`)
  }
  if (found.entriesReordered > 0) {
    parts.push(
      `${found.entriesReordered} ${found.entriesReordered === 1 ? 'role or project' : 'roles or projects'} in a different order`,
    )
  }
  if (found.leftOut > 0) parts.push(`${found.leftOut} ${found.leftOut === 1 ? 'item' : 'items'} left out`)
  if (found.refused > 0) parts.push(`${found.refused} ${found.refused === 1 ? 'rewording' : 'rewordings'} refused`)
  return parts.length === 0 ? '' : `Compared with your profile: ${parts.join(', ')}.`
}