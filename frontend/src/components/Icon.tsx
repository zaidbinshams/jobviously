// A few small line icons, drawn inline so the app needs no icon font or library.

const PATHS = {
  upload: 'M12 16V4m0 0L7.5 8.5M12 4l4.5 4.5M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3',
  warning: 'M12 4 3 20h18L12 4zM12 10v4M12 17.2v.1',
  check: 'M5 12.5l4.5 4.5L19 7.5',
  error: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7.5v5M12 15.7v.1',
} as const

export type IconName = keyof typeof PATHS

/** Decorative: the words next to it carry the meaning, so screen readers skip it. */
export default function Icon({ name }: { name: IconName }) {
  return (
    <svg
      className="icon"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={PATHS[name]} />
    </svg>
  )
}