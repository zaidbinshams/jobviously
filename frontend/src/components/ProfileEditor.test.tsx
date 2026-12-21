import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Profile } from '../api/types.ts'
import { sampleProfile } from '../test/mockApi.ts'
import ProfileEditor from './ProfileEditor.tsx'

function setup(initial: Profile = sampleProfile) {
  const onSave = vi.fn()
  const onCancel = vi.fn()
  const user = userEvent.setup()
  render(<ProfileEditor initial={initial} saving={false} onSave={onSave} onCancel={onCancel} />)
  return { user, onSave, onCancel }
}

/** The profile that was passed to onSave. */
function saved(onSave: ReturnType<typeof vi.fn>): Profile {
  return onSave.mock.calls[0][0] as Profile
}

const jobGroup = () => screen.getByRole('group', { name: 'Software Engineer, Analytical Engines Ltd' })

afterEach(() => {
  vi.restoreAllMocks()
})

describe('ProfileEditor', () => {
  it('fills the form with the saved profile', () => {
    setup()

    expect(screen.getByLabelText('Full name')).toHaveValue('Ada Lovelace')
    expect(screen.getByLabelText('Email')).toHaveValue('ada@example.com')
    expect(within(jobGroup()).getByLabelText('Role')).toHaveValue('Software Engineer')
    expect(within(jobGroup()).getByLabelText('Bullet 1')).toHaveValue('Built the first compiler.')
    expect(screen.getByLabelText('Skill names')).toHaveValue('Python, TypeScript')
  })

  it('cannot be saved until something changes', async () => {
    const { user } = setup()

    expect(screen.getByRole('button', { name: 'Save changes' })).toBeDisabled()
    await user.type(screen.getByLabelText('Phone'), '0')
    expect(screen.getByRole('button', { name: 'Save changes' })).toBeEnabled()
    expect(screen.getByText('Unsaved changes')).toBeInTheDocument()
  })

  it('saves an edited field and keeps the item id and source', async () => {
    const { user, onSave } = setup()

    const role = within(jobGroup()).getByLabelText('Role')
    await user.clear(role)
    await user.type(role, 'Senior Engineer')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))

    const [job] = saved(onSave).experience
    expect(job.role).toBe('Senior Engineer')
    expect(job.id).toBe(sampleProfile.experience[0].id)
    expect(job.source).toBe('resume')
  })

  it('tags a bullet added by the user as user_added', async () => {
    const { user, onSave } = setup()

    await user.click(within(jobGroup()).getByRole('button', { name: 'Add bullet' }))
    await user.type(within(jobGroup()).getByLabelText('Bullet 2'), 'Led a team of three.')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))

    const bullets = saved(onSave).experience[0].bullets
    expect(bullets).toHaveLength(2)
    expect(bullets[0].source).toBe('resume')
    expect(bullets[1]).toMatchObject({ text: 'Led a team of three.', source: 'user_added' })
  })

  it('adds a whole new entry, tagged user_added', async () => {
    const { user, onSave } = setup()

    await user.click(screen.getByRole('button', { name: 'Add experience' }))
    const fresh = screen.getByRole('group', { name: 'New experience' })
    await user.type(within(fresh).getByLabelText('Role'), 'Tutor')
    await user.type(within(fresh).getByLabelText('Company'), 'Math Club')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))

    const items = saved(onSave).experience
    expect(items).toHaveLength(2)
    expect(items[1]).toMatchObject({ role: 'Tutor', company: 'Math Club', source: 'user_added' })
  })

  it('does not count an empty new entry as a change, and does not save it', async () => {
    const { user } = setup()

    await user.click(screen.getByRole('button', { name: 'Add education' }))

    expect(screen.getByRole('group', { name: 'New education' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Save changes' })).toBeDisabled()
  })

  it('removes an item', async () => {
    const { user, onSave } = setup()

    await user.click(screen.getByRole('button', { name: 'Remove Difference Engine' }))
    await user.click(screen.getByRole('button', { name: 'Save changes' }))

    expect(saved(onSave).projects).toEqual([])
  })

  it('moves a job to Additional experience without changing it', async () => {
    const { user, onSave } = setup()

    await user.selectOptions(
      within(jobGroup()).getByLabelText(/Move .* to/),
      'Additional experience',
    )

    const additional = screen.getByRole('region', { name: 'Additional experience' })
    expect(within(additional).getByRole('group', { name: /Software Engineer/ })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Save changes' }))
    const result = saved(onSave)
    expect(result.experience).toEqual([])
    expect(result.additional_experience).toEqual(sampleProfile.experience)
  })

  it('keeps the ids of existing skills when the list is edited', async () => {
    const { user, onSave } = setup()

    await user.type(screen.getByLabelText('Skill names'), ', SQL')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))

    const [group] = saved(onSave).skill_groups
    expect(group.skills.map((skill) => skill.name)).toEqual(['Python', 'TypeScript', 'SQL'])
    expect(group.skills[0].id).toBe('sk000001')
    expect(group.skills[2].source).toBe('user_added')
  })

  it('lets a comma be typed and deleted in a list', async () => {
    const { user } = setup()

    const technologies = screen.getByLabelText('Technologies')
    await user.type(technologies, ',')
    expect(technologies).toHaveValue('Python, FastAPI,')
    await user.type(technologies, '{Backspace}')
    expect(technologies).toHaveValue('Python, FastAPI')
  })

  it('cancels straight away when nothing changed', async () => {
    const { user, onCancel } = setup()

    await user.click(screen.getByRole('button', { name: 'Cancel' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(onCancel).toHaveBeenCalledOnce()
  })

  it('asks in its own dialog before throwing away changes, and keeping them works', async () => {
    const browserConfirm = vi.spyOn(window, 'confirm')
    const { user, onCancel } = setup()

    await user.type(screen.getByLabelText('Full name'), ' King')
    await user.click(screen.getByRole('button', { name: 'Cancel' }))

    const dialog = screen.getByRole('dialog', { name: 'Discard your changes?' })
    expect(browserConfirm).not.toHaveBeenCalled()
    // The safe choice has the focus.
    expect(within(dialog).getByRole('button', { name: 'Keep editing' })).toHaveFocus()

    await user.click(within(dialog).getByRole('button', { name: 'Keep editing' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(onCancel).not.toHaveBeenCalled()
    // The typed text is still there, and the focus is back on the button that opened the dialog.
    expect(screen.getByLabelText('Full name')).toHaveValue('Ada Lovelace King')
    expect(screen.getByRole('button', { name: 'Cancel' })).toHaveFocus()
  })

  it('discards the changes when the user confirms', async () => {
    const { user, onCancel } = setup()

    await user.type(screen.getByLabelText('Full name'), ' King')
    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    await user.click(screen.getByRole('button', { name: 'Discard changes' }))

    expect(onCancel).toHaveBeenCalledOnce()
  })

  it('warns before the tab is closed while there are unsaved changes', async () => {
    const { user } = setup()

    const before = new Event('beforeunload', { cancelable: true })
    window.dispatchEvent(before)
    expect(before.defaultPrevented).toBe(false)

    await user.type(screen.getByLabelText('Full name'), ' King')
    const after = new Event('beforeunload', { cancelable: true })
    window.dispatchEvent(after)
    expect(after.defaultPrevented).toBe(true)
  })

  it('shows the reason when saving failed', () => {
    render(
      <ProfileEditor
        initial={sampleProfile}
        saving={false}
        error="Database is locked."
        onSave={vi.fn()}
        onCancel={vi.fn()}
      />,
    )

    expect(screen.getByRole('alert')).toHaveTextContent('Database is locked.')
  })
})