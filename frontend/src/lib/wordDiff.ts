/** What happened to a stretch of words: kept, put in by the new wording, or taken out of the old wording. */
export type DiffKind = 'same' | 'added' | 'removed'

export type DiffPart = { kind: DiffKind; text: string }

type Token = { text: string; spaceBefore: boolean }

/** Past this many comparisons, show the whole old text as removed and the whole new text as added. */
const MAX_COMPARISONS = 40_000

// A word keeps dots, hyphens and slashes inside it ("Node.js", "CI/CD") and a trailing + or # ("C++", "C#").
// Every other character is a token of its own, so a changed full stop is shown as a change of the full stop.
const TOKEN = /[\p{L}\p{N}]+(?:['’.+#/-][\p{L}\p{N}]+)*[+#]*|[^\s\p{L}\p{N}]/gu

function tokens(text: string): Token[] {
  const found: Token[] = []
  let end = 0
  for (const match of text.matchAll(TOKEN)) {
    found.push({ text: match[0], spaceBefore: found.length > 0 && match.index > end })
    end = match.index + match[0].length
  }
  return found
}

function join(list: Token[]): string {
  return list.map((token, index) => (token.spaceBefore && index > 0 ? ' ' : '') + token.text).join('')
}

/**
 * Compare two wordings word by word, so the reader sees exactly what the AI changed.
 * The result always reads back as the old text (same + removed) and as the new text (same + added).
 * Spaces and line breaks do not count as changes.
 */
export function diffWords(before: string, after: string): DiffPart[] {
  const a = tokens(before)
  const b = tokens(after)
  if (a.length * b.length > MAX_COMPARISONS) {
    return [
      ...(a.length > 0 ? [{ kind: 'removed' as const, text: join(a) }] : []),
      ...(b.length > 0 ? [{ kind: 'added' as const, text: join(b) }] : []),
    ]
  }

  // lengths[i][j]: how many tokens a.slice(i) and b.slice(j) have in common, in order.
  const lengths = Array.from({ length: a.length + 1 }, () => new Array<number>(b.length + 1).fill(0))
  for (let i = a.length - 1; i >= 0; i--) {
    for (let j = b.length - 1; j >= 0; j--) {
      lengths[i][j] = a[i].text === b[j].text ? lengths[i + 1][j + 1] + 1 : Math.max(lengths[i + 1][j], lengths[i][j + 1])
    }
  }

  const parts: DiffPart[] = []
  const push = (kind: DiffKind, token: Token, first: boolean, forceSpace = false) => {
    // The first token of the whole text never starts with a space.
    const text = ((token.spaceBefore || forceSpace) && !first ? ' ' : '') + token.text
    const last = parts[parts.length - 1]
    if (last && last.kind === kind) last.text += text
    else parts.push({ kind, text })
  }

  let i = 0
  let j = 0
  let removed: Token[] = []
  let added: Token[] = []
  // Inside one changed stretch, show what went out first and then what came in.
  const flush = () => {
    removed.forEach((token) => push('removed', token, parts.length === 0 && token === removed[0]))
    added.forEach((token) => push('added', token, parts.length === 0 && token === added[0], removed.length > 0 && token === added[0]))
    removed = []
    added = []
  }
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i].text === b[j].text) {
      flush()
      push('same', b[j], parts.length === 0)
      i++
      j++
    } else if (j >= b.length || (i < a.length && lengths[i + 1][j] >= lengths[i][j + 1])) {
      removed.push(a[i++])
    } else {
      added.push(b[j++])
    }
  }
  flush()
  return parts
}