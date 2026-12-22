// The sentences the tailored page shows after a PDF has been built, from what the server reported.

const CHANGE_WORDS: Record<string, string> = {
  lists: 'list spacing',
  lines: 'line spacing',
  margins: 'margins (never below 0.4 in)',
  font: 'the font size by one step (never below 10 pt)',
}

/** 'list spacing, line spacing and margins (never below 0.4 in)'. Words the app does not know are left out. */
export function describeChanges(changes: string[]): string {
  const words = changes.map((change) => CHANGE_WORDS[change]).filter((word): word is string => Boolean(word))
  if (words.length <= 1) return words.join('')
  return `${words.slice(0, -1).join(', ')} and ${words[words.length - 1]}`
}

export type FitNotice = { ok: boolean; message: string; detail: string | null }

type Built = { pages: number; fitChanges: string[]; overflowLines: number | null }

/** What to tell the person about the PDF they just got. `fit` is whether fitting was switched on for it. */
export function fitNotice(built: Built, fit: boolean): FitNotice {
  const tightened = describeChanges(built.fitChanges)
  if (built.pages === 1) {
    return {
      ok: true,
      message: 'The PDF fits on one page.',
      detail: tightened ? `To fit it, Jobviously tightened ${tightened}. Your words were not changed.` : null,
    }
  }
  const message = `The PDF is ${built.pages} pages long.`
  if (!fit) return { ok: false, message, detail: 'Tick “Fit to one page” to tighten the spacing automatically.' }
  const over = built.overflowLines
    ? `About ${built.overflowLines} ${built.overflowLines === 1 ? 'line is' : 'lines are'} over.`
    : 'Some of it is still over.'
  return {
    ok: false,
    message,
    detail:
      `Even after tightening ${tightened || 'the spacing'}, it does not fit. ${over} ` +
      'Shorten something, for example the least relevant bullets, and download again.',
  }
}