import { ApiError } from './client.ts'

/** One plain sentence to show the user for anything that went wrong while calling the backend. */
export function describeError(error: unknown): string {
  // The backend writes its messages for people ("That file is not a PDF."), so show them as they are.
  if (error instanceof ApiError) return error.message
  // fetch() rejects with a TypeError when the server cannot be reached at all.
  if (error instanceof TypeError) return "Can't reach the server. Start the backend and try again."
  return 'Something went wrong. Please try again.'
}