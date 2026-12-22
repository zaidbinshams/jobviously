import { describe, expect, it } from 'vitest'
import { describeChanges, fitNotice } from './fitNotice.ts'

describe('describeChanges', () => {
  it('lists what was tightened in plain words', () => {
    expect(describeChanges(['lists'])).toBe('list spacing')
    expect(describeChanges(['lists', 'lines'])).toBe('list spacing and line spacing')
    expect(describeChanges(['lists', 'lines', 'margins', 'font'])).toBe(
      'list spacing, line spacing, margins (never below 0.4 in) and the font size by one step (never below 10 pt)',
    )
  })

  it('leaves out words it does not know', () => {
    expect(describeChanges(['lists', 'something-new'])).toBe('list spacing')
    expect(describeChanges([])).toBe('')
  })
})

describe('fitNotice', () => {
  const built = (pages: number, fitChanges: string[] = [], overflowLines: number | null = null) => ({ pages, fitChanges, overflowLines })

  it('is plain good news when nothing had to be tightened', () => {
    expect(fitNotice(built(1), true)).toEqual({ ok: true, message: 'The PDF fits on one page.', detail: null })
  })

  it('says what was tightened to get onto one page, and that the words are untouched', () => {
    const notice = fitNotice(built(1, ['lists', 'lines']), true)

    expect(notice.ok).toBe(true)
    expect(notice.detail).toBe('To fit it, Jobviously tightened list spacing and line spacing. Your words were not changed.')
  })

  it('offers fitting when it is switched off and the PDF is too long', () => {
    const notice = fitNotice(built(2), false)

    expect(notice).toEqual({
      ok: false,
      message: 'The PDF is 2 pages long.',
      detail: 'Tick “Fit to one page” to tighten the spacing automatically.',
    })
  })

  it('says how much is over when tightening was not enough', () => {
    const notice = fitNotice(built(2, ['lists', 'lines', 'margins'], 3), true)

    expect(notice.ok).toBe(false)
    expect(notice.detail).toContain('Even after tightening list spacing, line spacing and margins (never below 0.4 in), it does not fit.')
    expect(notice.detail).toContain('About 3 lines are over.')
    expect(notice.detail).toContain('Shorten something')
  })

  it('uses the singular for one line, and copes with no count', () => {
    expect(fitNotice(built(2, ['lists'], 1), true).detail).toContain('About 1 line is over.')
    expect(fitNotice(built(2, [], null), true).detail).toContain('Even after tightening the spacing, it does not fit. Some of it is still over.')
  })
})