import { describe, expect, it } from 'vitest'
import { sampleProfile } from '../test/mockApi.ts'
import {
  cleanProfile,
  moveExperience,
  newBullet,
  newEducation,
  newExperience,
  newId,
  removeAt,
  replaceAt,
  sameProfile,
  splitList,
} from './profileEdit.ts'

describe('new items', () => {
  it('get a short id and are tagged as added by the user', () => {
    const bullet = newBullet('Did a thing')
    expect(bullet.id).toMatch(/^[0-9a-f]{8}$/)
    expect(bullet.source).toBe('user_added')
    expect(newExperience().source).toBe('user_added')
    expect(newEducation().source).toBe('user_added')
  })

  it('get different ids', () => {
    expect(newId()).not.toBe(newId())
  })
})

describe('list helpers', () => {
  it('replaceAt and removeAt return new lists', () => {
    const list = ['a', 'b', 'c']
    expect(replaceAt(list, 1, 'x')).toEqual(['a', 'x', 'c'])
    expect(removeAt(list, 0)).toEqual(['b', 'c'])
    expect(list).toEqual(['a', 'b', 'c'])
  })

  it('splitList splits on commas and ignores blanks', () => {
    expect(splitList(' Python, FastAPI ,, SQL, ')).toEqual(['Python', 'FastAPI', 'SQL'])
    expect(splitList('')).toEqual([])
  })
})

describe('moveExperience', () => {
  const id = sampleProfile.experience[0].id

  it('moves an item unchanged to another section', () => {
    const moved = moveExperience(sampleProfile, 'experience', id, 'additional_experience')
    expect(moved.experience).toEqual([])
    expect(moved.additional_experience).toEqual([sampleProfile.experience[0]])
    // The original is not modified.
    expect(sampleProfile.experience).toHaveLength(1)
  })

  it('does nothing for an unknown id or the same section', () => {
    expect(moveExperience(sampleProfile, 'experience', 'nope', 'leadership')).toBe(sampleProfile)
    expect(moveExperience(sampleProfile, 'experience', id, 'experience')).toBe(sampleProfile)
  })
})

describe('cleanProfile', () => {
  it('leaves an already clean profile as it is', () => {
    expect(cleanProfile(sampleProfile)).toEqual(sampleProfile)
  })

  it('drops blank leftovers and trims spacing', () => {
    const messy = {
      ...sampleProfile,
      contact: { ...sampleProfile.contact, name: '  Ada Lovelace ', links: [{ label: 'x', url: '  ' }] },
      education: [...sampleProfile.education, newEducation()],
      experience: [
        {
          ...sampleProfile.experience[0],
          role: ' Software Engineer ',
          bullets: [...sampleProfile.experience[0].bullets, newBullet('   ')],
        },
        newExperience(),
      ],
    }

    const clean = cleanProfile(messy)

    expect(clean.contact.name).toBe('Ada Lovelace')
    expect(clean.contact.links).toEqual([])
    expect(clean.education).toEqual(sampleProfile.education)
    expect(clean.experience).toEqual(sampleProfile.experience)
  })

  it('keeps the id and source of items the user edited', () => {
    const edited = {
      ...sampleProfile,
      experience: [{ ...sampleProfile.experience[0], company: 'New Co' }],
    }
    const [item] = cleanProfile(edited).experience
    expect(item.id).toBe(sampleProfile.experience[0].id)
    expect(item.source).toBe('resume')
    expect(item.company).toBe('New Co')
  })
})

describe('sameProfile', () => {
  it('ignores blank items the user added but did not fill in', () => {
    const withBlank = { ...sampleProfile, education: [...sampleProfile.education, newEducation()] }
    expect(sameProfile(withBlank, sampleProfile)).toBe(true)
  })

  it('notices a real change', () => {
    const changed = { ...sampleProfile, contact: { ...sampleProfile.contact, name: 'Ada King' } }
    expect(sameProfile(changed, sampleProfile)).toBe(false)
  })
})