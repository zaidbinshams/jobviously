import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Profile } from '../api/types.ts'
import { sampleProfile } from '../test/mockApi.ts'
import ProfileView from './ProfileView.tsx'

describe('ProfileView', () => {
  it('shows the sections that have content', () => {
    render(<ProfileView profile={sampleProfile} />)

    expect(screen.getByText('Ada Lovelace')).toBeInTheDocument()
    expect(screen.getByText('ada@example.com')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'GitHub' })).toHaveAttribute('href', 'https://github.com/ada')
    expect(screen.getByText('Software Engineer, Analytical Engines Ltd')).toBeInTheDocument()
    expect(screen.getByText('May 2024 – Jul 2024')).toBeInTheDocument()
    expect(screen.getByText('Built the first compiler.')).toBeInTheDocument()
    expect(screen.getByText('Python, TypeScript')).toBeInTheDocument()
    for (const name of ['Education', 'Experience', 'Projects', 'Skills', 'Achievements']) {
      expect(screen.getByRole('heading', { name })).toBeInTheDocument()
    }
  })

  it('leaves out sections that are empty', () => {
    render(<ProfileView profile={sampleProfile} />)

    for (const name of ['Additional experience', 'Leadership', 'Certifications']) {
      expect(screen.queryByRole('heading', { name })).not.toBeInTheDocument()
    }
  })

  it('does not turn an unsafe link from a PDF into a clickable link', () => {
    const profile: Profile = {
      ...sampleProfile,
      contact: {
        ...sampleProfile.contact,
        links: [{ label: 'Click me', url: 'javascript:alert(1)' }],
      },
    }
    render(<ProfileView profile={profile} />)

    expect(screen.getByText('Click me')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Click me' })).not.toBeInTheDocument()
  })

  it('shows one date when only one is known', () => {
    const profile: Profile = {
      ...sampleProfile,
      experience: [{ ...sampleProfile.experience[0], start: 'May 2024', end: '' }],
    }
    render(<ProfileView profile={profile} />)

    expect(screen.getByText('May 2024')).toBeInTheDocument()
  })
})