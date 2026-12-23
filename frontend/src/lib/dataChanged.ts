// A tiny announcement board: the API client says "something was saved or deleted", and the browser's
// backup (lib/backupSync.ts) listens. This keeps the two apart, so no screen has to know about backups.

type Listener = () => void

const listeners = new Set<Listener>()

/** Call this when a request that may have changed the server's data has succeeded. */
export function notifyDataChanged(path: string): void {
  // Erasing and restoring are handled by their own code, and must not trigger a new copy.
  if (path.startsWith('/api/session')) return
  for (const listener of listeners) listener()
}

/** Run `listener` after every such request. Returns a function that stops listening. */
export function onDataChanged(listener: Listener): () => void {
  listeners.add(listener)
  return () => listeners.delete(listener)
}