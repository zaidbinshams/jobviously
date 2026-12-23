/** Open the app again from the start, as if the page had just been visited. Kept apart so tests can replace it. */
export function restartApp(): void {
  window.location.assign('/')
}