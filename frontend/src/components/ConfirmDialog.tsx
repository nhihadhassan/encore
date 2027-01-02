import { useEffect, useRef } from 'react'

/** Asked before something is removed. Cancel has the focus, so Enter never destroys by accident. */
export function ConfirmDialog({ title, message, action, onConfirm, onCancel }: {
  title: string
  message: string
  action: string
  onConfirm: () => void
  onCancel: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    if (!dialog.current?.open) dialog.current?.showModal()
  }, [])
  return (
    <dialog ref={dialog} className="confirm-dialog stage-surface" aria-labelledby="confirm-title" onCancel={(event) => { event.preventDefault(); onCancel() }}>
      <h2 id="confirm-title">{title}</h2>
      <p>{message}</p>
      <div>
        <button type="button" className="button button-secondary" autoFocus onClick={onCancel}>Keep it</button>
        <button type="button" className="button button-primary" onClick={onConfirm}>{action}</button>
      </div>
    </dialog>
  )
}
