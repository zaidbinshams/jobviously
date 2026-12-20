const SAFE_PROTOCOLS = new Set(['http:', 'https:', 'mailto:'])

/**
 * The URL if it is safe to make clickable, otherwise null. Links come from a PDF,
 * so something like `javascript:...` must never become a real link.
 */
export function safeHref(url: string): string | null {
  try {
    return SAFE_PROTOCOLS.has(new URL(url).protocol) ? url : null
  } catch {
    return null
  }
}