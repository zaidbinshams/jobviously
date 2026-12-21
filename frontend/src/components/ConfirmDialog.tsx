import { useEffect, useId, useRef } from 'react'

type Props = {
  title: string
  message: string
  /** The safe choice: closes the dialog and changes nothing. It has the focus when the dialog opens. */
  keepLabel: string
  /** The choice that throws something away. */
  confirmLabel: string
  onKeep: () => void
  onConfirm: () => void
}

/**
 * A confirmation box in the app's own style, built on the browser's <dialog> element, which
 * provides the dark backdrop, the Escape key, and blocking everything behind it. Render it only
 * while it should be showing.
 */
export default function ConfirmDialog({ title, message, keepLabel, confirmLabel, onKeep, onConfirm }: Props) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const keepRef = useRef<HTMLButtonElement>(null)
  const titleId = useId()

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    // Remember what had the focus (the button that opened this dialog) so we can give it back.
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null
    // Test environments without a real <dialog> fall back to a plain open one.
    if (typeof dialog.showModal === 'function') dialog.showModal()
    else dialog.setAttribute('open', '')
    keepRef.current?.focus()

    return () => {
      if (typeof dialog.close === 'function' && dialog.open) dialog.close()
      opener?.focus()
    }
  }, [])

  return (
    <dialog
      ref={dialogRef}
      className="dialog"
      aria-labelledby={titleId}
      // Escape: the browser fires "cancel". Treat it as "keep".
      onCancel={(event) => {
        event.preventDefault()
        onKeep()
      }}
      // A click on the dark area around the box (the dialog element itself) also means "keep".
      onClick={(event) => {
        if (event.target === event.currentTarget) onKeep()
      }}
    >
      <h2 id={titleId}>{title}</h2>
      <p>{message}</p>
      <div className="dialog-actions">
        <button ref={keepRef} className="button" type="button" onClick={onKeep}>
          {keepLabel}
        </button>
        <button className="button button--danger" type="button" onClick={onConfirm}>
          {confirmLabel}
        </button>
      </div>
    </dialog>
  )
}