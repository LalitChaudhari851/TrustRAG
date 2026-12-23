import { useLayoutEffect, useRef, type ReactNode } from "react"
import { X } from "lucide-react"
import { Button } from "./button"

export function Modal({
  label,
  position,
  close,
  children,
}: {
  label: string
  position: "left" | "right" | "center"
  close: () => void
  children: ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useLayoutEffect(() => {
    const dialog = ref.current!
    const trigger = document.activeElement
    dialog.showModal()
    return () => {
      dialog.close()
      if (trigger instanceof HTMLElement && trigger.isConnected)
        trigger.focus({ preventScroll: true })
    }
  }, [])
  return (
    <dialog
      ref={ref}
      className={"modal " + position}
      aria-label={label}
      onCancel={(event) => {
        event.preventDefault()
        close()
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) close()
      }}
    >
      <div className="modal-inner">
        <Button
          className="dismiss"
          size="icon"
          variant="ghost"
          aria-label={"Close " + label}
          onClick={close}
        >
          <X aria-hidden />
        </Button>
        {children}
      </div>
    </dialog>
  )
}
