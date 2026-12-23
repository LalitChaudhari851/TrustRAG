import { useLayoutEffect, useRef, useState } from "react"
import { useQueryClient } from "@tanstack/react-query"
import { Modal } from "@/components/ui/modal"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/features/auth/context"
import { ThreadUnavailable, errorText, type Summary } from "@/api/access"

export function DeleteConversation({
  item,
  close,
  removed,
}: {
  item: Summary
  close: () => void
  removed: () => void
}) {
  const { connection } = useAuth()
  const client = useQueryClient()
  const [error, setError] = useState("")
  const [pending, setPending] = useState(false)
  const active = useRef<AbortController>()
  useLayoutEffect(
    () => () => {
      active.current?.abort()
    },
    [],
  )
  async function confirm() {
    if (!connection || pending) return
    const controller = new AbortController()
    active.current = controller
    setPending(true)
    setError("")
    try {
      await connection.remove(item.id, controller.signal)
    } catch (error) {
      if (controller.signal.aborted) return
      if (!(error instanceof ThreadUnavailable)) {
        setError(errorText(error))
        setPending(false)
        return
      }
    }
    const queryKey = ["threads", connection.generation]
    await client.cancelQueries({ queryKey })
    if (controller.signal.aborted) return
    client.setQueryData<Summary[]>(queryKey, (old) =>
      old?.filter((thread) => thread.id !== item.id),
    )
    client.removeQueries({ queryKey: ["conversation", connection.generation, item.id] })
    removed()
    void client.invalidateQueries({ queryKey })
  }
  return (
    <Modal
      position="center"
      label="Delete conversation"
      close={() => {
        if (!pending) close()
      }}
    >
      <div className="conversation-form">
        <h2>Delete conversation?</h2>
        <p>
          This will remove <strong dir="auto">{item.title || "Untitled conversation"}</strong> and
          its messages and feedback. You cannot undo this action.
        </p>
        {error && <p role="alert">{error}</p>}
        <div>
          <Button variant="outline" onClick={close} disabled={pending}>
            Cancel
          </Button>
          <Button className="confirm-delete" disabled={pending} onClick={() => void confirm()}>
            {pending ? "Deleting…" : "Delete conversation"}
          </Button>
        </div>
      </div>
    </Modal>
  )
}
